"""Comfy LIFE — ComfyUI 連携の疑似生活アプリ (ローカルサーバ).

    python server.py [--host 127.0.0.1] [--port 8765] [--no-browser]
"""
import argparse
import json
import mimetypes
import os
import socket
import sys
import threading
import time
import traceback
import urllib.parse
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import comfy, defaults_sync, engine, llm, memquiz, patches, store, update  # noqa: E402
from core import facetalk as facetalk_mod  # noqa: E402
from core import msgpick as msgpick_mod  # noqa: E402
from core import nsfwlab  # noqa: E402
from core.trace import brief_args  # noqa: E402

STATIC = os.path.join(store.BASE, "static")
APP = None
SRV = None
RESTART = {"want": False}
RESTART_CODE = 3            # start.bat に「起動し直して」と伝える終了コード (KURASHI_SUPERVISED のとき)


def schedule_restart():
    """サーバを起動し直す (応答を返したあとで止めて, main が起動し直す). 起動し直したほうは, ブラウザを新しく開かない."""
    with open(update.restart_flag_path(), "w", encoding="utf-8") as f:
        f.write(str(time.time()))
    RESTART["want"] = True
    threading.Timer(0.8, SRV.shutdown).start()


def ticker():
    """家の画面を閉じている間も, 相手の側を 1 分おきに進める (設定でオンのとき. core/remote.py)."""
    from core import remote
    while True:
        time.sleep(remote.STEP_SEC)
        try:
            if APP and not RESTART["want"]:
                APP.remote.step()
        except Exception as e:  # noqa: BLE001
            try:
                APP.trace.error("remote.step", "%s: %s" % (type(e).__name__, e), tb=traceback.format_exc().rstrip())
            except Exception:  # noqa: BLE001
                pass


def lab_sync():
    """ラボで直したプロンプトを本体へ (core/nsfwlab.py). ラボの起動: 差分を実際の data/ の持ち帰り待ちへ足す /
    ふだんの起動: 持ち帰り待ちがあれば, 動いたまま取り込む. どちらも押す操作は要らない (12/12 ユーザー)."""
    while True:
        time.sleep(nsfwlab.SYNC_SEC)
        try:
            if not APP or RESTART["want"]:
                continue
            if APP.lab:
                APP.lab.sync()
            elif os.path.exists(store.dpath(nsfwlab.PENDING)):
                with APP.lock:
                    nsfwlab.apply_pending(APP)
        except Exception as e:  # noqa: BLE001
            try:
                APP.trace.error("lab_sync", "%s: %s" % (type(e).__name__, e), tb=traceback.format_exc().rstrip())
            except Exception:  # noqa: BLE001
                pass


def _safe_join(root, rel):
    full = os.path.normpath(os.path.join(root, *[p for p in rel.split("/") if p]))
    if not full.startswith(os.path.normpath(root) + os.sep):
        return None
    return full


def _q(q, k, default=None):
    v = q.get(k)
    return v[0] if v else default


# 一度に使える画面は 1 つ (排他). 画面ごとの目印 (X-Client) のうち, いま使っている画面だけが状態を進め・操作できる.
# 新しく開いた画面 (POST /api/claim) か「こちらで使う」を押した画面が使う側になる. ほかの画面の状態の取得は
# {"inactive": true} だけを返し (在席も知らせない), 操作 (POST) は 409 で断る. 目印の無い呼び出し (テストなど) はそのまま通す.
# サーバを起動し直したら, 最初に来た画面が使う側になる.
# スマホ用の入り口 (/phone. 外から開く用): 目印が phone- で始まる画面は排他の外 (家の画面を取らず, 止められもしない).
# 在席の心拍を送らないので, 開いていても家にいることにはならない (static/app.js の PHONE).
ACTIVE = {"client": None}
PHONE_CLIENT = "phone-"
INACTIVE_MSG = "別の画面で開いています（この画面で使うには「こちらで使う」）"


def gate(method, path, client):
    """排他の判定. 断るなら (応答, 状態コード), 通すなら None."""
    if not client or client.startswith(PHONE_CLIENT):
        return None
    if path == "/api/claim":
        ACTIVE["client"] = client
        return {"ok": True, "client": client}, 200
    if ACTIVE["client"] is None:
        ACTIVE["client"] = client
    if ACTIVE["client"] == client:
        return None
    if method == "GET" and path == "/api/state":
        return {"inactive": True}, 200
    if method == "POST":
        return {"error": INACTIVE_MSG, "inactive": True}, 409
    return None


# あなたの操作として残さない POST (画面が自動で送るもの・書き出しそのもの)
QUIET_POST = ("/api/chat/seen", "/api/offline/ack", "/api/debug/dump", "/api/client_error", "/api/task/move", "/api/task/marks")


def _lab(a):
    if not a.lab:
        raise LookupError("確かめ用の起動ではありません")
    return a.lab


def call_api(method, path, q, body):
    """API を呼んで (応答, 状態コード) を返す. 利用者へのお断り (ValueError: 休憩中・お金が足りない など) は 400 で返し,
    ログは 1 行だけ (トレースバックなし). 見つからないものは 404. 想定外の例外はトレースバックをログに残して 400.
    状態を変える API (POST) は, あなたの操作として判断の記録に 1 行 (時刻・パス・引数の要点・結果)."""
    op = method == "POST" and path not in QUIET_POST
    try:
        res = route(method, path, q, body), 200
        if op:
            APP.trace.op(path, body, "ok")
        return res
    except LookupError as e:
        if op:
            APP.trace.op(path, body, "見つからない: %s" % e)
        return {"error": str(e)}, 404
    except ValueError as e:
        APP.logq.put("%s [INFO] お断り %s %s: %s" % (datetime.now().strftime("%m-%d %H:%M:%S"), method, path, e))
        if op:
            APP.trace.op(path, body, "お断り: %s" % e)
        return {"error": str(e)}, 400
    except Exception as e:  # noqa: BLE001
        tb = traceback.format_exc().rstrip()
        APP.logq.put("%s [API ERROR] %s %s: %s\n%s" % (datetime.now().strftime("%m-%d %H:%M:%S"), method, path, e, tb))
        APP.trace.error("API %s %s" % (method, path), "%s: %s" % (type(e).__name__, e), tb=tb, args=brief_args(body) if body else None)
        if op:
            APP.trace.op(path, body, "エラー: %s" % e)
        return {"error": str(e)}, 400


def route(method, path, q, body):
    a = APP
    cid = (body or {}).get("character") or _q(q, "character")
    if method == "GET":
        if path == "/api/boot":
            return a.boot_view()
        if path == "/api/lab/view":             # NSFW の確かめ用 (tools/nsfw_lab.py で起動したときだけ. core/nsfwlab.py)
            return _lab(a).view(cid)
        if path == "/api/update/check":
            return update.check()
        if path == "/api/version":
            return {"version": update.version()}
        if path == "/api/state":
            return a.state_view(cid, beat=_q(q, "beat") == "1",
                                idle=float(_q(q, "idle")) if _q(q, "idle") not in (None, "") else None)
        if path == "/api/job":
            return a.job_view(_q(q, "id", ""))
        if path == "/api/jobs":
            return a.jobs_view()
        if path == "/api/log":
            return a.log_page(_q(q, "who") or None, int(_q(q, "offset", 0)), int(_q(q, "limit", 60)), _q(q, "images") == "1")
        if path == "/api/album":
            return a.album(cid, _q(q, "key"), _q(q, "path"))
        if path == "/api/gallery/people":       # ギャラリーの「誰の画像か」の選択肢
            return a.gallery_people()
        if path == "/api/prompt":
            return a.prompt_preview(cid)
        if path == "/api/prompt/blocks":          # 🧩 記録の層ごとのプロンプトと書き戻し先
            return a.prompt_blocks(_q(q, "entry", ""), cid)
        if path == "/api/workflow":
            return {"workflow": store.load(store.dpath("workflow.json"))}
        if path == "/api/outfits":
            return a.wardrobe.catalog_view()
        if path == "/api/diary":
            return {"diary": a.solo.diary_list(), "mylog": a.solo.mylog()[-100:]}
        if path == "/api/character":
            c = store.all_characters().get(_q(q, "id", ""))
            if not c:
                raise LookupError("キャラの定義が見つかりません")
            return {"character": c}
        if path == "/api/person":          # 出会ったまだ登録していない人 (people.json) の定義
            return {"character": a.get_person(_q(q, "id", ""))}
        if path == "/api/chats":
            a.deliver_due()             # トークを開いている間も, すぐの返信が届くように
            return {"chats": a.chat.list_view(), "unread": a.chat.unread_total()}
        if path == "/api/chat":
            return a.chat.thread(_q(q, "id", ""))
        if path == "/api/tailnet":              # Tailscale: 入っているか・つながっているか・外向けのアドレス (core/tailnet.py)
            return a.tailnet.view()
        if path == "/api/push/key":             # 通知: 送り主の公開鍵と, 受け取る端末の数 (core/push.py)
            return a.push.view()
        if path == "/api/phone/live":           # 通話中の速い問い合わせ (相手のひとこと・待つ残り秒. 進めるのもここ)
            return {"call": a.call_view(), "ended": a.phonetalk.last_end(), "ring": a.ring_view(),
                    "face": a.face_view(), "face_ended": a.facetalk.last_end(),
                    "intim": a.intim_view(), "intim_ended": a.intimscene.last_end()}
        if path == "/api/phone/news":           # 届いたものの控え (通知から開いたスマホが取りに来る. core/remote.py)
            return {"news": a.remote.news_since(_q(q, "since", 0)), "unread": a.chat.unread_total()}
        if path == "/api/calendar":
            with a.lock:
                return a.calview.month(int(_q(q, "y", "0") or 0), int(_q(q, "m", "0") or 0))
        if path == "/api/persona":
            return a.persona_full(_q(q, "id", ""))
    else:
        b = body or {}
        if path == "/api/act":
            opts = {k: b[k] for k in ("place", "pose", "poses", "pick", "dish", "koi", "kara", "stock") if b.get(k)}
            if b.get("in_talk") or b["action"] in facetalk_mod.PITCH:      # 話しかける (S56): 会話の中なら振る, 外なら会話の始まりに
                return a.face_pitch(b["action"], lambda: a.act(b["action"], cid, opts=opts or None), cid=cid)
            return a.act(b["action"], cid, opts=opts or None)
        if path == "/api/cook/menu":             # 作ってあげる献立の欄 (S55): 二人ぶん作れるか・知っている好物と味付け
            with a.lock:
                return {"menu": a.taste.menu(a.char(cid)["id"])}
        if path == "/api/cook/ask":              # 好きな食べ物を聞く (S55)
            with a.lock:
                return a.taste.ask(a.char(cid)["id"])
        if path == "/api/dress":
            return a.act("_dress", cid, dress=b.get("outfit") or "")
        if path == "/api/game/start":
            return a.face_after(a.games.start(b["game"], cid, b.get("bout")))
        if path == "/api/game/stages":         # 脱ぐ段階の既定 (設定. 空なら定義に戻す)
            return {"stages": a.games.save_default_stages(b.get("stages")), "settings": a.settings}
        if path == "/api/forfeit/ticket":
            return a.forfeit.use_ticket(cid, b.get("req"))
        if path == "/api/game/move":
            return a.games.move(cid, b)
        if path == "/api/game/quit":
            return a.games.quit(cid)
        if path == "/api/free/start":         # 雀荘のフリー卓 (一人で. core/freetable.py)
            return a.freetable.start(b)
        if path == "/api/free/move":          # 返事に卓の様子 (free) を載せる: 画面は全体の取り直し (重い) を待たずに描く
            r = a.freetable.move(b)
            with a.lock:
                r["free"] = a.freetable.view()
            return r
        if path == "/api/free/quit":
            return a.freetable.quit()
        if path == "/api/info":               # 情報タブ (ミニゲームの成績・暮らしの記録)
            return a.info_view()
        if path == "/api/free/stats":
            with a.lock:
                return a.freetable.stats_view(b.get("length"), b.get("rate"))
        if path == "/api/persona/save":
            return {"persona": a.save_persona(b["persona"])}
        if path == "/api/persona/reset":
            return a.reset_persona(b["id"])
        if path == "/api/events/force":
            return {"event": a.force_event(b["id"], cid)}
        if path == "/api/events":
            return {"events": a.save_events(b["events"])}
        if path == "/api/minigames":
            return {"minigames": a.save_minigames(b["minigames"])}
        if path == "/api/presence/back":
            return a.come_back(cid, how=body.get("how") or None)
        if path == "/api/update/apply":          # 取り込んで, 変わったら起動し直す
            r = update.pull()
            if r["ok"] and (r["changed"] or body.get("restart")):
                schedule_restart()
                r["restarting"] = True
            return r
        if path == "/api/update/restart":
            schedule_restart()
            return {"restarting": True}
        if path == "/api/approach":
            return a.answer_approach(b["answer"], cid, b.get("choice"))
        if path == "/api/solo/start":
            return a.face_after(a.solo.start(b["kind"], b.get("skill"), b.get("place"), cid, how=b.get("how"),
                                             tell=b.get("tell", True) is not False))
        if path == "/api/medicine":
            with a.lock:
                return a.body.medicine()
        if path == "/api/meal":
            with a.lock:
                return {"meal": a.body.eat(b["how"], b["id"], n=b.get("n") or 1, eat=b.get("eat", True) is not False)}
        if path == "/api/stock":                  # 作り置き (S77): op = bag (お弁当にしてカバンへ) / unbag (カバンから出す) / drop (捨てる)
            with a.lock:
                op = b.get("op")
                if op == "drop":
                    return a.body.stock_drop(b["id"])
                if op in ("bag", "unbag"):
                    return a.body.stock_bag(b["id"], put=op == "bag")
                raise ValueError("できない操作です")
        if path == "/api/dine/order":             # 店で注文する (S75): pick (id) / auto (おまかせ) / same (相手と同じもの)
            with a.lock:
                return a.dine.order(b.get("id"), how=b.get("how") or "pick")
        if path == "/api/dine/leave":             # 一人で入った店を, 食べ終える前に出る
            with a.lock:
                if not a.dine.solo_now():
                    raise ValueError("いまは店に入っていません")
                return {"left": a.dine.leave(why="leave")}
        if path == "/api/shop/ack":
            return a.solo.shop_ack()
        if path == "/api/shop/more":              # 同じ店で買い足す
            with a.lock:
                return a.solo.shop_more()
        if path == "/api/door/ring":              # 相手の家の前でインターホンを鳴らす (約束なしの訪問の判定はここから)
            return a.solo.door_ring(sorry=bool(body.get("sorry")))
        if path == "/api/door/ack":               # 相手の家の玄関先での知らせを閉じる (F17)
            return a.solo.door_ack()
        if path == "/api/outing/move":            # 一緒に次の場所へ
            return a.outing_move(b.get("to"), b.get("how"), b.get("aid"))
        if path == "/api/timetable":
            return a.geo.transit.timetable(b["id"], b.get("t") or time.time())
        if path == "/api/route":
            return a.geo.route_search(b["to"], b.get("at"), b.get("by", "depart"), b.get("from"))
        if path == "/api/phone/hangup":           # 電話を切る (S8. A23: 相手が寝ていれば, そっと)
            return a.call_end()
        if path == "/api/face/reply":             # 会って話している途中, いまの切れ目に返す (A23 段 4. core/facetalk.py)
            return a.face_reply(b.get("kind"))
        if path == "/api/face/back":              # 話を戻す (S56): 途中になった話・言いかけたこと
            return a.face_back(b.get("pick"))
        if path == "/api/face/think":             # 振る・中身を選び始めた: 返事待ちなら締め切りを少し延ばす (S56)
            return {"face": a.face_think(b.get("n"))}
        if path == "/api/face/end":               # 話を切り上げる
            return {"ended": a.face_end()}
        if path.startswith("/api/lab/"):        # NSFW の確かめ用 (core/nsfwlab.py)
            lab = _lab(a)
            if path == "/api/lab/start":
                return lab.start(cid, b.get("how"))
            if path == "/api/lab/vals":
                return lab.set_vals(cid, b.get("vals") or {})
            if path == "/api/lab/skip":
                return lab.skip()
            if path == "/api/lab/regen":
                return lab.regen()
            if path == "/api/lab/opts":           # 断らない・止める
                return lab.set_opts(b.get("yes"), b.get("pause"))
            if path == "/api/lab/her":            # 相手の手を選ぶ (場面の「あなた / 相手」の切り替え)
                return lab.her_move(b.get("kind"), b.get("arg"), b.get("beat"))
            raise LookupError(path)
        if path == "/api/intim/move":             # 二人で過ごしている場面で選ぶ (A90 段 2. core/intimscene.py). beat: 選んだときの切れ目 (二重に押さない)
            return a.intim_move(b.get("kind"), b.get("arg"), b.get("beat"), b.get("word") or None)
        if path == "/api/phone/reply":            # 通話中, いまの切れ目に返す (A23. core/phonetalk.py)
            return a.call_reply(b.get("kind"))
        if path == "/api/phone/pitch":            # 電話で振る (S84): メッセージの種類の判定を声で・聞く・お金の話
            return a.call_pitch(b.get("kind"), b.get("pick"))
        if path == "/api/phone/back":             # 電話で話を戻す (S84)
            return a.call_back(b.get("pick"))
        if path == "/api/phone/think":            # 電話で振る・中身を選び始めた (S84)
            return {"call": a.call_think(b.get("n"))}
        if path == "/api/ask/say":                # 会って話している途中に, 聞く・お金の話 (S84. core/asktalk.py)
            return a.face_pitch(b["kind"], lambda: a.asktalk.say(b["kind"], cid), cid=cid)
        if path == "/api/phone/answer":           # かかってきた電話に出る / 出ない (A23 段 2. core/ring.py)
            return a.ring_answer(b.get("yes"), how=b.get("how"))
        if path == "/api/phone/ask":              # 「電話していい？」に答える
            return a.ring_ask(b["id"], b.get("yes"))
        if path == "/api/phone/call":
            return a.phone_call(b["id"], b.get("talk"), {k: b[k] for k in ("reason", "consult", "topic") if b.get(k)})
        if path == "/api/travel/doing":
            with a.lock:
                return a.geo.set_doing(b.get("what"))
        if path == "/api/vehicle/fetch":          # 出先に置いた自転車・車を取りに行く (F14)
            with a.lock:
                return a.solo.fetch(b.get("vid"), how=b.get("how"))
        if path == "/api/solo/move":
            with a.lock:
                return a.solo.move(b["place"], how=b.get("how"))
        if path == "/api/diary/write":
            return {"diary": a.solo.write_diary()}
        if path == "/api/items/list":
            return a.items.set_list(b["id"], int(b.get("qty", 0)))
        if path == "/api/items/when":             # 買うものリストの「いつ買う」: any いつでも / cheap 安ければ (A112)
            return a.items.set_when(b["id"], b.get("when", "any"))
        if path == "/api/items/stock":
            return a.items.set_stock(b["id"], int(b.get("qty", 0)))
        if path == "/api/items/bag":             # カバンに入れる (n > 0) / 出す (n < 0). 家にいるときだけ (A59)
            with a.lock:
                return a.items.bag_put(b["id"], int(b.get("n", 0)))
        if path == "/api/items/discard":         # 傷んでいそうな食材を捨てる (いちばん古く見えるまとまり. 家でだけ. S83)
            with a.lock:
                return a.items.discard(b["id"])
        if path == "/api/items/reading":         # 読みかけの本をカバンに入れる / 出す
            with a.lock:
                return a.items.reading_put(bool(b.get("bag")))
        if path == "/api/money/talk":
            return a.moneytalk.respond(b["choice"])
        if path == "/api/quarrel/respond":
            return a.quarrel.respond(b["choice"])
        if path == "/api/aircon/respond":
            return a.aircon.respond(b["choice"])
        if path == "/api/home/aircon":
            return a.home.set_ac(b.get("mode"))
        if path == "/api/ambience/music":
            return a.ambience.you_music(b.get("genre") or "off")
        if path == "/api/ambience/scent":
            return a.ambience.you_scent(b.get("scent") or "off", b.get("how"))
        if path == "/api/ambience/prompt":
            return a.ambience.set_prompt(b.get("on"))
        if path == "/api/ambience/respond":
            return a.ambience.respond(b.get("kind"), b["choice"])
        if path == "/api/chores/share":
            return a.chores.set_share(b["part"], b["who"])
        if path == "/api/chores/respond":
            return a.chores.respond(b["choice"])
        if path == "/api/quals/apply":
            return {"app": a.quals.apply(b["id"])}
        if path == "/api/anniv/say":
            if not b.get("phone"):
                return a.face_pitch(b["kind"], lambda: a.anniv.say(b["kind"], cid), cid=cid)
            return a.anniv.say(b["kind"], cid, phone=bool(b.get("phone")))
        if path == "/api/memo/add":
            return {"memo": a.anniv.memo_add(b.get("date"), b.get("text"), b.get("yearly"))}
        if path == "/api/memo/del":
            return a.anniv.memo_del(b.get("id"))
        if path == "/api/topic/tell":
            return a.face_pitch("talk_topic", lambda: a.topics.tell(b["id"], cid), cid=cid)
            return a.topics.tell(b["id"], cid)
        if path == "/api/topic/send":
            return a.topics.send(b["id"], b.get("to") or cid)
        if path == "/api/gift":
            return a.give_item(b["item"], cid)
        if path == "/api/shop/gift":              # 一緒にいる店で, その場で買って渡す
            return a.buy_for(b["item"], cid)
        if path == "/api/shop/want":              # 一緒にいる店で「何か欲しい？」と聞く
            return a.shopwant.ask(cid)
        if path == "/api/quiz":                 # 謝る・お礼の理由を選ぶ問い (記憶で選ぶ. core/memquiz.py)
            with a.lock:
                return memquiz.ask(a, b["id"], b["kind"], time.time())
        if path == "/api/chat/send":
            return a.chat.send(b["id"], b["kind"], {k: b[k] for k in msgpick_mod.EXTRA_KEYS if b.get(k)} or None)
        if path == "/api/chat/seen":
            return a.chat.mark_seen(b["id"])
        if path == "/api/tailnet":              # Tailscale で外から開けるようにする / やめる
            return a.tailnet.set(bool(b.get("on")))
        if path == "/api/push/subscribe":       # この端末で通知を受け取る
            return a.push.subscribe(b.get("sub"), b.get("ua"))
        if path == "/api/push/unsubscribe":
            return a.push.unsubscribe(b.get("endpoint"))
        if path == "/api/push/test":            # 通知のテスト: 控えに 1 件足して, すぐ合図を送る
            a.remote.add_news("_test", "Comfy LIFE", "通知のテストです（届いています）")
            return {"sent": [list(x) for x in a.push.send_all(force=True)]}
        if path == "/api/offline/ack":
            return a.offline.ack()
        if path == "/api/street":
            return a.street.answer(b["choice"])
        if path == "/api/appoint":
            return a.appoint.propose(b["id"], b["t"], b["place"], b["do"])
        if path == "/api/appoint/answer":
            c = b.get("counter")
            if c:                   # 「別の日時（・行き先）なら」
                return a.appoint.counter(b["id"], c["t"], c.get("place"), c.get("do"))
            return a.appoint.answer(b["id"], bool(b.get("yes")))
        if path == "/api/appoint/change":     # 決まった約束を変えたい (返事は時間差)
            return a.appoint.change(b["id"], b["t"], b.get("place"), b.get("do"))
        if path == "/api/appoint/cancel":     # 決まった約束を取りやめる
            return a.appoint.cancel(b["id"])
        if path == "/api/appoint/now":       # 今から家に行っていい？ (A25. 返事は時間差)
            return a.appoint.ask_now(b["id"])
        if path == "/api/appoint/come_now":  # 今からうちに来ない？ (返事は時間差)
            return a.appoint.come_now(b["id"])
        if path == "/api/appoint/go":
            return a.appoint.go(b["id"])
        if path == "/api/street/join":
            return a.street.join(bool(b.get("yes")))
        if path == "/api/encounter/force":
            return {"encounter": a.encounters.happen("out", stranger=b.get("stranger"))}
        if path == "/api/encounter":
            return a.answer_encounter(bool(b.get("yes")))
        if path == "/api/approach/force":
            return a.force_approach(b["id"], cid)
        if path == "/api/approaches":
            return {"approaches": a.save_approaches(b["approaches"])}
        if path == "/api/money/repay":
            return a.repay(b["to"], int(b.get("amount", 0)), cid)
        if path == "/api/market/trade":
            return a.trade(b["asset"], int(b["qty"]), cid)
        if path == "/api/earn/parttime/go":
            return a.go_parttime(cid)
        if path == "/api/earn/parttime/apply":
            return a.earn_api("apply", b)
        if path == "/api/earn/parttime/quit":
            return a.earn_api("quit", b)
        if path in ("/api/earn/flea", "/api/earn/flea_cancel", "/api/earn/lotto"):
            return a.earn_api(path.rsplit("/", 1)[1], b)
        if path == "/api/earn/gig":
            return a.earn_api("gig", b)
        if path in ("/api/askhelp/start", "/api/askhelp/rest", "/api/askhelp/stop", "/api/askhelp/offer"):
            return getattr(a.askhelp, path.rsplit("/", 1)[1])(b.get("character") or cid)
        if path == "/api/askhelp/pay":
            return a.askhelp.pay(b.get("character") or cid, bool(b.get("yes")))
        if path in ("/api/aim/ask", "/api/aim/more"):       # 何時までいられる？・もう少しいて (A71)
            return getattr(a.aim, path.rsplit("/", 1)[1])(b.get("character") or cid)
        if path == "/api/stay/ask":
            return a.stay.ask(b.get("character") or cid)
        if path == "/api/stay/answer":
            return a.stay.answer(b.get("character") or cid, bool(b.get("yes")))
        if path == "/api/stay/bath":
            return a.stay.bath_ask(b.get("character") or cid)
        if path == "/api/stay/bath_answer":
            return a.stay.bath_answer(b.get("character") or cid, bool(b.get("yes")))
        if path == "/api/visit/give":
            return a.care.give(b.get("character") or cid, b.get("item"))
        if path == "/api/visit/thanks":
            return a.athome.thanks(b.get("character") or cid, bool(b.get("yes")))
        if path in ("/api/visit/start", "/api/visit/rest", "/api/visit/stop"):
            return getattr(a.athome, path.rsplit("/", 1)[1])(b.get("character") or cid)
        if path == "/api/market/order":
            return a.market_order(b["asset"], b.get("side"), int(b.get("qty") or 0), b.get("limit"), b.get("days"))
        if path == "/api/market/cancel":
            return a.market_cancel(b["id"])
        if path == "/api/market/plan":
            return a.market_plan(b.get("asset"), b.get("amount"), b.get("day"), b.get("drop"))
        if path == "/api/task/start":
            return a.task_start(b.get("kind") or "mines", b.get("level") or "easy", cid, tell=b.get("tell", True) is not False)
        if path == "/api/task/resume":
            return a.task_resume(b.get("token"))
        if path == "/api/task/move":
            return a.task_move(b["token"], b.get("move") or {})
        if path == "/api/task/marks":
            return a.task_marks(b["token"], b.get("marks") or {})
        if path == "/api/task/pause":
            return a.task_pause(b["token"], b.get("on", True) is not False)
        if path == "/api/task/finish":
            return a.task_finish(b["token"], cid)
        if path == "/api/image/delete":         # path 1 枚 / paths まとめて (ギャラリーの選択削除)
            return a.delete_images(b["paths"]) if "paths" in b else a.delete_image(b["path"])
        if path == "/api/prompt/blocks/save":     # 🧩 層の書き換えを定義へ書き戻す
            return a.save_prompt_blocks(cid, b.get("items") or [])
        if path == "/api/prompt/trial":           # 🧩 試し描き (保存しない)
            return a.trial(b.get("cid") or cid, b.get("pos"), b.get("neg"), b.get("seed"))
        if path == "/api/reroll":
            return a.reroll(b["entry"], cid)
        if path == "/api/visit":
            return {"result": a.visit(cid)}
        if path == "/api/generate":
            return a.snapshot(cid, b.get("pos"), b.get("neg"), b.get("seed"), b.get("entry"), b.get("parts"))
        if path == "/api/job/cancel":
            return a.cancel_job(b.get("id"), bool(b.get("all")))
        if path == "/api/settings":
            return {"settings": a.save_settings(b["settings"])}
        if path == "/api/character/save":
            return {"character": a.save_character(b["data"])}
        if path == "/api/character/new":
            return {"character": a.new_character(b.get("name"), b.get("copy_from"), b.get("stage") or "contact",
                                                 b.get("pos"), b.get("persona_id"))}
        if path == "/api/character/place":
            return {"character": a.place_character(b["id"], b.get("stage") or "contact")}
        if path == "/api/outfits":
            with a.lock:
                return {"outfits": a.wardrobe.save_all(b["items"])}
        if path == "/api/client_error":         # 画面側 (ブラウザ) のエラー: 判断の記録に (連発はまとめて件数で届く)
            a.trace.add("client", "%s" % (b.get("msg") or "")[:300], src=b.get("src"), line=b.get("line"), col=b.get("col"),
                        stack=(b.get("stack") or "")[:2000], screen=b.get("screen"), count=int(b.get("count") or 1), first=b.get("first"))
            return {"ok": True}
        if path == "/api/charmake/questions":   # キャラメイキング: 質問 (決める値ごとに 1 つ, くじ) といまの値
            with a.lock:
                return {"questions": a.charmake.questions(), "current": a.charmake.current()}
        if path == "/api/charmake/apply":
            with a.lock:
                return a.charmake.apply(b.get("answers") or {})
        if path.startswith("/api/save/"):       # セーブエディタ (設定 → データ): 入れ物の一覧・読む・書く・消す
            with a.lock:
                op = path[len("/api/save/"):]
                if op == "roots":
                    return {"roots": a.saveedit.roots()}
                if op == "get":
                    return a.saveedit.get(b["path"])
                if op == "set":
                    return a.saveedit.set(b["path"], b.get("value"))
                if op == "del":
                    return a.saveedit.delete(b["path"])
        if path == "/api/debug/dump":           # 不具合を報告するときの書き出し (符号化した 1 つのブロック. 中身は画面に出さない)
            with a.lock:
                return a.debugdump.dump(hours=b.get("hours") or 24, day=b.get("day") or None, cid=b.get("cid") or None,
                                        brief=bool(b.get("brief")))
        if path == "/api/plan/add":
            with a.lock:
                return a.planner.add(b["date"], b["at"], b.get("item") or {}, replace=b.get("replace"), dry=bool(b.get("dry")))
        if path == "/api/plan/insert":
            with a.lock:
                return a.planner.insert(b["date"], b["at"], b.get("dur") or 60, b.get("item") or {}, dry=bool(b.get("dry")),
                                        replace=b.get("replace"))
        if path == "/api/plan/remove":
            with a.lock:
                return a.planner.remove(b["id"])
        if path == "/api/plan/fallback":
            with a.lock:
                return a.planner.set_fallback(b.get("items") or [])
        if path == "/api/plan/auto":
            with a.lock:
                return a.planner.set_auto(b.get("street"), b.get("reply"))
        if path == "/api/prompts":              # 組み込みの絵のプロンプト (全体の一覧)
            with a.lock:
                return {"prompts": a.prompts.save_all(b["items"])}
        if path == "/api/newface":              # ランダムな人のくじ (名前・外見・服. 全体の一覧)
            with a.lock:
                return {"newface": a.encounters.save_pools(b["items"])}
        if path == "/api/poses":
            with a.lock:
                return {"poses": a.posing.save_all(b["items"])}
        if path == "/api/outfit/sample":
            return {"job": a.make_sample(b["id"])}
        if path == "/api/person/save":
            return {"character": a.save_person(b["id"], b["data"])}
        if path == "/api/person/icon":
            return {"job": a.make_person_icon(b["id"], force=True)}
        if path == "/api/character/icon":
            return {"job": a.make_icon(b["id"], force=True)}
        if path == "/api/character/delete":
            return a.delete_character(b["id"])
        if path == "/api/target":
            a.set_target(b["id"])
            return {"ok": True}
        if path == "/api/world/create":
            return a.create_world(b.get("name"), b.get("copy_from") or None)
        if path == "/api/world/switch":
            return a.switch_world(b["id"])
        if path == "/api/world/rename":
            return a.rename_world(b["id"], b.get("name"))
        if path == "/api/world/import":
            return a.import_world(b["data"], b.get("name"), bool(b.get("apply_settings")))
        if path == "/api/world/delete":
            return a.delete_world(b["id"])
        if path == "/api/relations":
            return {"relations": a.save_relations(b["id"], b.get("relations") or {})}
        if path == "/api/actions":
            return {"actions": a.save_actions(b["actions"])}
        if path == "/api/params":
            return {"params": a.save_params(b["params"])}
        if path == "/api/world":
            return {"world": a.save_world(b["world"])}
        if path == "/api/workflow":
            return {"placeholders": a.save_workflow(b["workflow"])}
        if path == "/api/state/set":
            a.set_params(b["values"], cid)
            return {"ok": True}
        if path == "/api/state/reset":
            a.reset_state(cid)
            return {"ok": True}
        if path == "/api/cheat/status":
            return a.cheat_view(cid)
        if path == "/api/state/clear_override":
            a.clear_override(cid)
            return {"ok": True}
        if path == "/api/comfy/info":
            return comfy.info(b.get("comfy") or a.settings.get("comfy") or {})
        if path == "/api/llm/test":
            cfg = b.get("llm") or a.settings.get("llm") or {}
            return {"text": llm.chat(cfg, "あなたは短く返事をするアシスタントです。", "「こんにちは」に一言で返して。")}
    raise LookupError("not found: %s %s" % (method, path))


class Handler(BaseHTTPRequestHandler):
    server_version = "kurashi/1.0"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, data, ctype, cache=False):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "max-age=86400" if cache else "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _file(self, full, cache=False):
        if not full or not os.path.isfile(full):
            return self._send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript",):
            ctype += "; charset=utf-8"
        with open(full, "rb") as f:
            self._send(200, f.read(), ctype, cache)

    def _api(self, method):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        body = None
        if method == "POST":
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}") if n else {}
        client = self.headers.get("X-Client")
        APP.via.phone = bool(client and client.startswith(PHONE_CLIENT))     # スマホ用の入り口から: 在席を動かさない (engine.from_phone)
        g = gate(method, u.path, client)
        obj, code = g if g else call_api(method, u.path, q, body)
        self._json(obj, code)

    def do_GET(self):
        p = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
        if p == "/api/world/export":
            return self._export()
        if p == "/api/defaults/export":          # 直した既定の書き出し (S70)
            return self._export_defaults()
        if p == "/api/trial/image":            # 試し描きの画像 (メモリにだけある. ファイルにしない)
            got = APP.trial_image(_q(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query), "id", ""))
            if not got:
                return self._send(404, b"not found", "text/plain")
            return self._send(200, got[0], mimetypes.guess_type("x." + got[1])[0] or "application/octet-stream")
        if p.startswith("/api/"):
            return self._api("GET")
        if p in ("/", "/index.html", "/phone", "/phone/"):
            return self._file(os.path.join(STATIC, "index.html"))
        if p == "/sw.js":                       # 通知を受け取る service worker (範囲をサイト全体にするため, 直下で配る)
            return self._file(os.path.join(STATIC, "sw.js"))
        if p.startswith("/static/"):
            return self._file(_safe_join(STATIC, p[len("/static/"):]))
        if p.startswith("/images/"):
            full = _safe_join(store.dpath("images"), p[len("/images/"):])
            if nsfwlab.REAL and full and not os.path.exists(full):     # 確かめ用の起動: 写していない絵は実際の data/ から読むだけ
                full = _safe_join(os.path.join(nsfwlab.REAL, "images"), p[len("/images/"):])
            return self._file(full, cache=True)
        self._send(404, b"not found", "text/plain")

    def _export(self):
        """セーブの書き出し: zip をそのまま返す (ブラウザが保存する)."""
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        try:
            fname, data = APP.export_world(_q(q, "id") or None, _q(q, "images") == "1", _q(q, "all") == "1")
        except LookupError as e:
            return self._json({"error": str(e)}, 404)
        self.send_response(200)
        self.send_header("Content-Type", "application/zip")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Disposition", "attachment; filename*=UTF-8''%s" % urllib.parse.quote(fname))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _export_defaults(self):
        """直した既定 (既定と違う項目だけ) を 1 つの JSON にして返す (ブラウザが保存する). 開発側で tools/pull_edits.py が読む."""
        doc = defaults_sync.export_doc(update.version() or {})
        data = (json.dumps(doc, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
        fname = "kurashi_edits_%s.json" % datetime.now().strftime("%Y%m%d_%H%M")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Disposition", "attachment; filename=%s" % fname)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path.startswith("/api/"):
            return self._api("POST")
        self._send(404, b"not found", "text/plain")


class Server(ThreadingHTTPServer):
    """同じポートに二つ目を重ねて起動させない (Windows の SO_REUSEADDR は, 使用中のポートにも重ねて bind できてしまう)."""
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):
        """返事の途中でブラウザが接続を閉じた (読み込み直し・起動し直し・タブを閉じた) のは異常ではない: 長いエラーを出さない."""
        if isinstance(sys.exc_info()[1], ConnectionError):
            return
        super().handle_error(request, client_address)


def single_instance(wait=0.0):
    """同じデータ (data/) を使うサーバは一つだけ. ロックを取れたらそのファイルを返す (開いたままにしておく). 取れなければ None.
    二つ目が同じセーブを別々の記憶で書き合わないように (ポートが違っても). wait: 起動し直すとき, 前のサーバが終わるのを待つ秒数."""
    os.makedirs(store.DATA, exist_ok=True)
    end = time.time() + wait
    while True:
        f = open(os.path.join(store.DATA, "server.lock"), "a+")
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return f
        except OSError:
            f.close()
            if time.time() >= end:
                return None
            time.sleep(0.5)


def main():
    global APP, SRV
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT") or 8765))
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    mimetypes.add_type("application/javascript", ".js")
    mimetypes.add_type("text/css", ".css")
    mimetypes.add_type("application/manifest+json", ".webmanifest")
    url = "http://%s:%d/" % ("127.0.0.1" if args.host in ("0.0.0.0", "") else args.host, args.port)
    url_file = os.path.join(store.DATA, "server.url")
    restarted = os.path.exists(update.restart_flag_path())      # 更新・再起動で起動し直した: 前のサーバが終わるのを待つ
    lock = single_instance(wait=20.0 if restarted else 0.0)
    if not lock:                     # もう起動している: そちらを開くだけ (データには触れない)
        try:
            with open(url_file, encoding="utf-8") as f:
                url = f.read().strip() or url
        except OSError:
            pass
        print("Comfy LIFE はもう起動しています: %s （二つ目は起動しません）" % url)
        if not args.no_browser:
            webbrowser.open(url)
        return
    srv = None
    for _ in range(40 if restarted else 1):
        try:
            srv = Server((args.host, args.port), Handler)
            break
        except OSError as e:
            err = e
            time.sleep(0.5)
    if not srv:
        print("ポート %d は使われています（ほかのアプリか、別の Comfy LIFE）: %s" % (args.port, err))
        return
    SRV = srv
    if restarted:
        try:
            os.remove(update.restart_flag_path())
        except OSError:
            pass
    with open(url_file, "w", encoding="utf-8") as f:
        f.write(url)
    patches.run()                 # 緊急パッチ: 更新で届いた一回限りのデータの直し. 状態を読み込む前に当てて, 消す (core/patches.py)
    APP = engine.App()
    if not APP.lab:
        APP.lab_applied = nsfwlab.apply_pending(APP)     # NSFW の確かめ用の起動で直して持ち帰ったプロンプト (core/nsfwlab.py)
    threading.Thread(target=ticker, daemon=True, name="remote-ticker").start()
    threading.Thread(target=lab_sync, daemon=True, name="lab-sync").start()
    APP.tailnet.port = args.port
    threading.Thread(target=APP.tailnet.startup, daemon=True, name="tailnet").start()     # 設定がオンなら, 外向けのアドレスを出し直す
    v = update.version()
    print("Comfy LIFE: %s で%sしました%s (Ctrl+C で終了)" % (url, "起動し直" if restarted else "起動",
                                                    "（%s %s %s）" % (v.get("number") or "", v["commit"], v["date"]) if v else ""))
    if not args.no_browser and not restarted:       # 起動し直したときは, 開いている画面が自分で開き直す
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    if RESTART["want"]:
        srv.server_close()
        lock.close()
        print("Comfy LIFE: 起動し直します…")
        sys.stdout.flush()
        if os.environ.get("KURASHI_SUPERVISED"):     # start.bat が起動し直す (同じ窓のまま)
            os._exit(RESTART_CODE)
        os.execv(sys.executable, [sys.executable] + sys.argv)


if __name__ == "__main__":
    main()
