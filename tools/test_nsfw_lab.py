"""NSFW の確かめ用 (core/nsfwlab.py・tools/nsfw_lab.py・server.py の /api/lab/*・intimacy.score の内訳).

ラボでないとき: App.lab が無い・boot の lab が偽・/api/lab/* は断る (見つからない) /
写し (tools/nsfw_lab.copy_data): 画像はアイコンと索引だけ・鍵とログは写さない・写しの設定は NSFW オン / 外向けのアドレス (Tailscale) オフ・
実際の設定は変えない /
始め方 6 種 (ふだんの判定・乗り気・照れ・渋々・相手から・迫って折れた): 離れていても二人きりにしてから始まる・受け方と誰からが場面に入る・
迫って折れたは渋々の記録が残る・20 歳未満の相手は断る・場面の途中で始め直しても場面は 1 つ /
値を直す: 記録・状態・間柄・付き合い・個人の値 (空で元のくじに戻る)・判定の記録を消す・タグの好き / NG (段 3)・知ったことを消す /
待ちを飛ばす: 相手の番になる /
相手の手を選ぶ (場面の「あなた / 相手」の切り替え): ラボのときだけ出る・出た行為は全部その行為で進む (向きは両方・要る服は外れる)・
いまの行為は出さない・体勢を変えたいと言う → 答える切れ目 (そこでは選べない)・脱ぐ / 脱がせるは全部外れる・行為の前は達するを出さない・
続ける / 達する / 合図 / 終えたい・一覧に無い手と古い切れ目は断る・/api/lab/her /
絵の作り直し: 行為が決まる前は断る・自動生成がオフでも作る / 見る: 見込みの割合の合計が 100 前後・
ゆらぎ 0 の内訳の合計が点と同じ・最後の判定が出る・いまの絵のプロンプトに体勢と一人称の層が入る /
移動は一瞬: ラボの起動でだけ geo.INSTANT が立つ・仕事に出たらすぐ職場・写したセーブの移動の途中もすぐ着く・職場から帰るとすぐ家 /
断らない: 既定はオン・壁で断る判定でも受けて本当の結果を残す・見込みは本当の判定のまま・オフなら断る /
止める: 止めている間は time.time と datetime.now が進まない・起動し直しても止めた時刻のまま・再開したら続きから /
持ち帰り (自動. sync): どの道で直しても (🧩 の保存・組み込みの一覧・キャラ・場面の層 = 行動の一時シーン) 差分で拾う・
持ち帰り待ちは実際の data/ にだけ置く・送ったら基準が進む (同じ分を二度送らない)・届く前に元へ戻した欄は待ちから外す・
届く前にまた直した欄は元の was のまま新しい文に / 取り込み (本体): 取り込んで消す・実際の側でも変わっていた欄は上書きせず飛ばす・
ワールドが違えばワールドの欄は飛ばす・2 回目は何もしない・動いたまま次に送られた分 (was = 前に送った文) も取り込める・
同じ分を二度受け取っても何もしない.
一時データで. 見込み 30 秒.

    python tools/test_nsfw_lab.py
"""
import datetime as _dt_mod
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "tools"))
from core import engine, nsfwlab, promptedit, store  # noqa: E402
from core import geo as geo_mod, places as places_mod  # noqa: E402
import nsfw_lab  # noqa: E402

FAIL = []


def check(ok, msg):
    print(("OK   " if ok else "FAIL ") + msg)
    if not ok:
        FAIL.append(msg)


def other_char(app, not_cid):
    for cid, c in app.chars.items():
        if cid != not_cid:
            return cid
    return None


def main():
    root = tempfile.mkdtemp(prefix="kurashi_test_lab_")
    real, lab = os.path.join(root, "real"), os.path.join(root, "lab")
    try:
        # ---------------------------------------------------------------- 実際の data/ (ふだんの起動)
        store.DATA = real
        app = engine.App()
        check(app.lab is None and app.boot_view()["lab"] is False, "ラボでないとき: App.lab が無く boot の lab は偽")
        import server
        server.APP = app
        _, code = server.call_api("GET", "/api/lab/view", {}, None)
        check(code == 404, "ラボでないとき: /api/lab/view は断る (%s)" % code)
        _, code = server.call_api("POST", "/api/lab/start", {}, {"how": "shy"})
        check(code == 404, "ラボでないとき: /api/lab/start は断る (%s)" % code)
        app.save_settings({"auto_generate": False, "nsfw": False, "remote": {"tailscale": True}})
        cid = app.settings["active_character"]
        for c in app.chars.values():          # 写す前に, 全員を大人に (定義は全体)
            c2 = dict(store.all_characters()[c["id"]], age=24)
            app.save_character(c2)
        os.makedirs(os.path.join(real, "images", "big"), exist_ok=True)
        with open(os.path.join(real, "images", "big", "x.png"), "wb") as f:
            f.write(b"x" * 1000)
        ic = "%s/icon_test.png" % cid
        os.makedirs(os.path.join(real, "images", cid), exist_ok=True)
        with open(os.path.join(real, "images", *ic.split("/")), "wb") as f:
            f.write(b"icon")
        c2 = dict(store.all_characters()[cid], icon=ic)
        app.save_character(c2)
        with open(os.path.join(real, "server.lock"), "w") as f:
            f.write("")
        app = None

        # ---------------------------------------------------------------- 写し
        os.makedirs(lab)
        nsfw_lab.copy_data(real, lab)
        check(os.path.exists(os.path.join(lab, "images", *ic.split("/"))), "写し: アイコンは写す")
        check(not os.path.exists(os.path.join(lab, "images", "big")), "写し: ほかの画像は写さない")
        check(not os.path.exists(os.path.join(lab, "server.lock")), "写し: 鍵は写さない")
        ls = json.load(open(os.path.join(lab, "settings.json"), encoding="utf-8"))
        rs = json.load(open(os.path.join(real, "settings.json"), encoding="utf-8"))
        check(ls.get("nsfw") is True and ls["remote"]["tailscale"] is False, "写し: NSFW オン・外向けのアドレスはオフ")
        check(rs.get("nsfw") is False and rs["remote"]["tailscale"] is True, "写し: 実際の設定は変えない")

        # ---------------------------------------------------------------- ラボの起動
        nsfwlab.LAB, nsfwlab.REAL = True, real
        store.DATA = lab
        app = engine.App()
        server.APP = app
        app._present_image = lambda cid_, e: None          # 絵は作らない (ComfyUI を呼ばない)
        check(app.lab is not None and app.boot_view()["lab"] is True, "ラボ: App.lab がある・boot の lab は真")
        check(os.path.exists(store.dpath(nsfwlab.ORIG)), "ラボ: 起動したときの欄を残す")
        L = app.lab
        oid = other_char(app, cid) or cid
        v = L.view(oid)
        check(v["cid"] == oid and v["people"], "見る: 相手が選べる")
        g = v["guess"]
        check(95 <= sum(g["odds"].values()) <= 105, "見る: 見込みの割合の合計が 100 前後 (%s)" % g["odds"])
        char, st = app.chars[oid], app.state(oid)
        ctx = app.context(char, st, __import__("datetime").datetime.now())
        s = app.intimacy.score(char, st, ctx, time.time(), rng=nsfwlab._Mid())
        check(abs(sum(x for _, x in s["terms"]) - s["score"]) < 1e-6, "内訳: 足すと点と同じ (%.3f / %.3f)" % (sum(x for _, x in s["terms"]), s["score"]))

        # 移動は一瞬 (geo.INSTANT は KURASHI_LAB=nsfw の起動で立つ. 12/12 ユーザー「仕事場から帰るのを待つのが面倒」)
        for env_lab, want in (("nsfw", "True"), ("", "False")):
            res_ = subprocess.run([sys.executable, "-c", "from core import geo; print(geo.INSTANT)"], cwd=BASE,
                                  env=dict(os.environ, KURASHI_LAB=env_lab), capture_output=True, text=True)
            check(res_.stdout.strip() == want, "移動は一瞬: KURASHI_LAB=%r なら INSTANT は %s (%s)" % (env_lab, want, res_.stdout.strip() or res_.stderr[-200:]))
        inst, geo_mod.INSTANT = geo_mod.INSTANT, True
        try:
            app.world["economy"]["work_hours"] = [0, 24]
            app.action("go_work")["when"] = "presence=here|idle|busy"
            app.act("go_work")
            p = app.presence.rec()
            check(p.get("mode") == "work" and not p.get("travel"), "移動は一瞬: 仕事に出たらすぐ職場 (移動中にならない)")
            t0 = time.time()
            p["travel"] = {"from": places_mod.HOME_ME, "to": p.get("pos") or "office", "how": "transit", "t0": t0, "arr": t0 + 3600,
                           "fare": 0, "dir": "go", "then": None, "note": ""}
            app.geo.tick(t0 + 1)
            check(not app.presence.rec().get("travel"), "移動は一瞬: 写したセーブで移動の途中だった分も, 次の心拍で着く")
            app.presence.rec()["since"] -= 3600
            app.come_back()
            p = app.presence.rec()
            check(p.get("mode") not in ("work", "out") and not p.get("travel") and app.geo.where() == places_mod.HOME_ME,
                  "移動は一瞬: 職場から帰るとすぐ家 (%s)" % p.get("mode"))
        finally:
            geo_mod.INSTANT = inst

        # 断らない (既定はオン): 開放度の壁で必ず断る状態でも受ける. 見込み (記録を残さない) は本当の判定のまま
        check(L.yes is True and L.view(oid)["yes"] is True, "断らない: 既定はオン")
        cw = dict(store.all_characters()[oid])
        L.set_vals(oid, {"mine": {"open": 0.0}})
        char, st = app.chars[oid], app.state(oid)
        ctx = app.context(char, st, __import__("datetime").datetime.now())
        s1 = app.intimacy.feel(char, st, ctx, time.time())
        check(s1["feel"] == "shy" and s1.get("lab_forced") in ("refuse", "angry") and app.intimacy.last_judge.get("lab_forced"),
              "断らない: 壁で断る判定を照れながら受けるに変え, 本当の結果を残す (%s / %s)" % (s1["feel"], s1.get("lab_forced")))
        check(L.view(oid)["judge"]["forced"] in ("refuse", "angry"), "断らない: 最後の判定に本当の結果が出る")
        g = L.view(oid)["guess"]["odds"]
        check(set(g) <= {"refuse", "angry"}, "断らない: 見込みの割合は本当の判定のまま (%s)" % g)
        L.set_opts(yes=False)
        s2 = app.intimacy.feel(char, st, ctx, time.time())
        check(s2["feel"] in ("refuse", "angry") and not s2.get("lab_forced"), "断らない: オフなら断る (%s)" % s2["feel"])
        check(json.load(open(store.dpath(nsfwlab.OPTS), encoding="utf-8"))["yes"] is False, "断らない: 切り替えは写しの中に残す")
        L.set_opts(yes=True)
        app.save_character(cw)                # 個人の値を元に
        app.intimacy.rec(char, st)["asks"] = []

        # 止める: 時計 (time.time・datetime.now) が止まる. 再開したら, 止めていた分は無かったことに. 起動し直しても続きから
        r = L.set_opts(pause=True)
        t1 = time.time()
        time.sleep(1.2)
        check(r["paused"] and time.time() == t1 and abs(engine.datetime.now().timestamp() - t1) < 1e-3 and L.view(oid)["paused"],
              "止める: 止めている間は time.time と datetime.now が進まない")
        op = json.load(open(store.dpath(nsfwlab.OPTS), encoding="utf-8"))
        c2 = nsfwlab._Clock(op["off"], op["frozen"])
        check(c2() == t1, "止める: 起動し直しても止めた時刻のまま")
        L.set_opts(pause=False)
        check(0 <= time.time() - t1 < 0.5 and not L.view(oid)["paused"], "止める: 再開したら止めた時刻の続きから (%.2f 秒)" % (time.time() - t1))
        time.sleep(0.3)
        check(time.time() - t1 >= 0.3, "止める: 再開したら進む")

        # 20 歳未満
        young = dict(store.all_characters()[oid], age=17)
        app.save_character(young)
        try:
            L.start(oid, "shy")
            check(False, "20 歳未満の相手は断る")
        except ValueError:
            check(True, "20 歳未満の相手は断る")
        app.save_character(dict(young, age=24))

        # 始め方
        for how, feel, by in (("eager", "eager", "you"), ("shy", "shy", "you"), ("reluctant", "reluctant", "you"),
                              ("her", "eager", "her"), ("gave", "reluctant", "you")):
            app.bonds.end(go_home=False)
            n_gave = len(app.intimacy.rec(app.chars[oid], app.state(oid)).get("gave_in") or [])
            L.start(oid, how)
            c = app.intimscene.rec()
            check(bool(c) and c["cid"] == oid and c["feel"] == feel and c["by"] == by and app.bonds.alone_with(oid),
                  "始める %s: 二人きりで場面が始まる (受け方 %s・%s から)" % (how, c and c.get("feel"), c and c.get("by")))
            if how == "gave":
                check(len(app.intimacy.rec(app.chars[oid], app.state(oid)).get("gave_in") or []) == n_gave + 1, "迫って折れた: 渋々の記録が残る")
        L.start(oid, "shy")
        check(app.intimscene.active(oid), "始め直しても場面は 1 つ")
        app.intimscene.end()
        L.set_vals(oid, {"params": {"affection": 100, "trust": 100, "mood": 100, "energy": 100, "sleepiness": 0}, "rec": {"want": 100},
                         "mine": {"open": 9.0, "casual": 1.0}, "clear": True})
        # ふだんの判定は相手の予定 (寝ている時間) も見るので, 流す時刻に頼らないよう, ラボの時計を次の昼 15 時へ進めてから誘う
        # (12/13: 深夜に流すと「寝ている」で誘えずに落ちていた. 元のコードでも同じ)
        now_dt = engine.datetime.now()
        noon = now_dt.replace(hour=15, minute=0, second=0, microsecond=0)
        if noon <= now_dt:
            noon += _dt_mod.timedelta(days=1)
        L.clock.off -= (noon - now_dt).total_seconds()
        L.set_vals(oid, {"params": {"sleepiness": 0, "energy": 100}})
        r = L.start(oid, "invite")
        check("act" in r, "ふだんの判定で誘う: 本体の行動の結果が返る")
        j = app.lab.view(oid).get("judge")
        check(bool(j) and j["terms"], "最後の判定が内訳つきで出る")

        # 値を直す
        L.set_vals(oid, {"rec": {"want": 33, "fam": 2}, "params": {"mood": 12}, "stage": "visit", "lover": True,
                         "mine": {"libido": 77, "open": None}})
        ch, st = app.chars[oid], app.state(oid)
        vv = app.intimacy.vals(ch)
        check(app.intimacy.rec(ch, st)["want"] == 33 and st["params"]["mood"] == 12 and app.bonds.stage(oid) == "visit"
              and app.love.lover(oid) and vv["libido"] == 77 and "open" not in (ch.get("intim") or {}), "値を直す: 記録・状態・間柄・付き合い・個人の値")
        L.set_vals(oid, {"lover": False, "mine": {"libido": None}})
        check(not app.love.lover(oid) and "libido" not in (app.chars[oid].get("intim") or {}), "値を直す: 付き合いを外す・空で元のくじに戻る")
        L.set_vals(oid, {"clear": True})
        rr = app.intimacy.rec(app.chars[oid], app.state(oid))
        check(not rr.get("asks") and not rr.get("pushed") and not rr.get("refused") and not rr.get("ref_until"), "判定の記録を消す")
        # 段 3: タグの好き / NG を直す・知ったことを消す
        L.set_vals(oid, {"tags": {"anal": "like", "pee": "ng", "nope": "like", "feet": "bad"}})
        ts = app.intimacy.tagset(app.chars[oid])
        tv = {x["k"]: x for x in app.lab.view(oid)["tags"]}
        check(ts["anal"] == "like" and ts["pee"] == "ng" and (app.chars[oid].get("intim") or {}).get("tags") == {"anal": "like", "pee": "ng"}
              and tv["anal"]["set"] and not tv["feet"]["set"], "値を直す: タグの好き / NG (知らない鍵・値は入れない)")
        rr["seen"] = {"anal": "like"}
        rr["asked"] = time.time()
        check(app.lab.view(oid)["tags"] and {x["k"]: x for x in app.lab.view(oid)["tags"]}["anal"]["seen"] == "like", "知っている好き / NG が見える")
        L.set_vals(oid, {"tags": {}, "forget": True})
        rr = app.intimacy.rec(app.chars[oid], app.state(oid))
        check("tags" not in (app.chars[oid].get("intim") or {}) and not rr.get("seen") and not rr.get("asked"), "タグを空でくじに戻す・知ったことを消す")

        # 待ちを飛ばす・絵
        if app.intimscene.active():
            app.intimscene.end()
        L.start(oid, "eager")
        try:
            L.regen()
            check(False, "行為が決まる前の作り直しは断る")
        except ValueError:
            check(True, "行為が決まる前の作り直しは断る")
        c = app.intimscene.rec()
        b0 = c["beat"]["id"]
        L.skip()
        c = app.intimscene.rec()
        check(not c or c["beat"]["id"] != b0, "待ちを飛ばす: 相手の番になって切れ目が変わる")
        if not app.intimscene.active():
            L.start(oid, "eager")
            c = app.intimscene.rec()
        if not c.get("act"):
            opt = next((o for o in app.intimscene.options(app.chars[oid], app.state(oid), c).get("acts") or [] if not o.get("off")), None)
            c["act"] = ((opt or {}).get("id") or next(iter(app.intimscene.acts()))).split(":")[0]     # 入れる組は id の後ろに :cond / :raw
        c["posture"] = c.get("posture") or "sit.sit"
        e = L.regen()
        check(bool(e.get("entry")), "絵の作り直し: 自動生成がオフでも作る")
        sv = L.view(oid)["scene"]
        srcs = [p["src"] for p in (sv.get("prompt") or {}).get("parts") or []]
        check(any(x.startswith("体勢") for x in srcs) and "一人称" in srcs, "いまの絵のプロンプト: 体勢と一人称の層 (%s)" % srcs)
        check(bool(L.view(oid)["trace"]), "判断の記録が出る")

        # ---------------------------------------------------------------- 相手の手を選ぶ (場面の「あなた / 相手」の切り替え. 12/13 ユーザー)
        S_ = app.intimscene
        ps_ = app.life.player_state()

        def fresh(how="eager"):
            ps_["stamina"] = 100.0                      # 一手ごとの疲れで「くたくた」で終わらないように
            L.set_vals(oid, {"params": {"energy": 100}, "rec": {"arousal": 0}})
            L.start(oid, how)
            return S_.rec()

        def her_act(aid, beat):
            """相手の手で行為を選ぶ: ふだんと同じく迫ってくる (応じる / 断る. S125) → 応じる."""
            r = S_.her_move("act", aid, beat)
            if r.get("ended") or not S_.rec():
                return r
            check(S_.rec()["beat"]["kind"] == "offer", "相手の手: 行為は迫る切れ目になる (%s)" % aid) if aid == ho["acts"][0]["id"] else None
            return S_.move("answer", "yes", S_.rec()["beat"]["id"])

        c = fresh()
        ho = (S_.view() or {}).get("her_opts")
        check(bool(ho) and ho["acts"] and ho["undress"] and ho["more"], "相手の手: あなたの番の view に相手の手が出る (ラボのときだけ)")
        nsfwlab.LAB = False
        check("her_opts" not in (S_.view() or {}) and "opts" in (S_.view() or {}), "相手の手: ラボでなければ出さない (あなたの手はそのまま)")
        nsfwlab.LAB = True
        try:
            S_.her_move("act", "no.such.act", c["beat"]["id"])
            check(False, "相手の手: 一覧に無い手は断る")
        except ValueError:
            check(True, "相手の手: 一覧に無い手は断る")
        try:
            S_.her_move("more", "keep", "old_beat")
            check(False, "相手の手: 古い切れ目では断る (二重に押す)")
        except ValueError:
            check(True, "相手の手: 古い切れ目では断る (二重に押す)")
        # 画面で押せる = 本当にできる: 出た行為を全部, その行為で進む (向きの両方. 要る服は脱ぐ / 脱がせる)
        bad, dirs, n_act = [], set(), 0
        t0 = time.time()
        for x in ho["acts"]:
            c = fresh()
            hx = {y["id"] for y in S_.her_options(app.chars[oid], app.state(oid), c)["acts"]}
            if x["id"] not in hx:
                bad.append("%s: 始め直すと出ない" % x["id"])
                continue
            r = her_act(x["id"], c["beat"]["id"])
            c = S_.rec()
            a = S_.acts()[x["id"]]
            if r.get("ended") or not c or c.get("act") != x["id"] or not S_.needs_ok(c, a)                     or not any(e["text"] == S_._fmt(app.chars[oid], "（%s）" % S_.words(c, a, a["her_do"])) for e in c["log"]):
                bad.append("%s: %s" % (x["id"], r.get("ended") or (c or {}).get("act")))
            dirs.add(a["who"])
            n_act += 1
        check(not bad and n_act == len(ho["acts"]), "相手の手: 出た行為 %d 個は全部その行為で進む・要る服は外れている (%s)" % (n_act, bad[:5]))
        check(dirs == {"her", "you"}, "相手の手: 向きは両方 (相手がしてくる / してほしいと導く) (%s)" % dirs)
        print("     （行為の総当たり %.1f 秒）" % (time.time() - t0))
        c = fresh()
        cur = S_.rec()["act"]
        r = her_act(ho["acts"][0]["id"], c["beat"]["id"])
        c = S_.rec()
        hx = S_.her_options(app.chars[oid], app.state(oid), c)
        check(c["act"] not in {y["id"] for y in hx["acts"]}, "相手の手: いまの行為は出さない")
        # 体勢を変えたいと言う → 答える切れ目 (応じる / このままがいい). 答えるところでは相手の手は選べない
        if hx["postures"]:
            p = hx["postures"][0]["id"]
            S_.her_move("posture", p, c["beat"]["id"])
            c = S_.rec()
            check(c["beat"]["kind"] == "ask" and c["beat"]["posture"] == p, "相手の手: 体勢を変えたいと言う → 答える切れ目")
            try:
                S_.her_move("more", "keep", c["beat"]["id"])
                check(False, "相手の手: 答えるところでは選べない")
            except ValueError:
                check(True, "相手の手: 答えるところでは選べない")
            S_.move("answer", "yes", c["beat"]["id"])
            check(S_.rec()["posture"] == p, "相手の手: 応じれば, その体勢になる")
        else:
            check(False, "相手の手: 行為の最中なら体勢の候補が出る (%s)" % c["act"])
        # 脱ぐ / 脱がせる: 出た分は全部
        bad = []
        for x in S_.her_options(app.chars[oid], app.state(oid), fresh())["undress"]:
            c = fresh()
            now_ids = [y["id"] for y in S_.her_options(app.chars[oid], app.state(oid), c)["undress"]]
            if x["id"] not in now_ids:        # 始め直すと服が替わることがある (ワンピース / 上下): その場面に無い候補は飛ばす
                continue
            S_.her_move("undress", x["id"], c["beat"]["id"])
            who, _, part = x["id"].partition(":")
            if S_.rec()[who].get(part):
                bad.append(x["id"])
        check(not bad, "相手の手: 自分で脱ぐ / あなたの服を脱がせる は全部その部品が外れる (%s)" % bad)
        # ほか: 続ける・達する・合図・終えたい
        c = fresh()
        check("climax" not in {y["id"] for y in S_.her_options(app.chars[oid], app.state(oid), c)["more"]}, "相手の手: 行為の前は「達する」を出さない")
        her_act(ho["acts"][0]["id"], c["beat"]["id"])
        c = S_.rec()
        n0 = c["turns"]
        S_.her_move("more", "keep", c["beat"]["id"])
        c = S_.rec()
        check(c["turns"] == n0 + 1 and c["act"] == ho["acts"][0]["id"], "相手の手: このまま続ける → 一手進む")
        S_.her_move("more", "climax", c["beat"]["id"])
        c = S_.rec()
        check(c["her_climax"] == 1, "相手の手: 達する → 相手が達する")
        if c["beat"]["kind"] != "go":
            S_.move("answer", "press", c["beat"]["id"]) if c["beat"]["kind"] == "done" else None
            c = fresh()
            her_act(ho["acts"][0]["id"], c["beat"]["id"])
            c = S_.rec()
        S_.her_move("more", "stop", c["beat"]["id"])
        c = S_.rec()
        check(c["beat"]["kind"] == "stop", "相手の手: やめてと合図する (断らない がオンでも)")
        c = fresh()
        S_.her_move("more", "done", c["beat"]["id"])
        check(S_.rec()["beat"]["kind"] == "done", "相手の手: もう終えたいと言う")
        c = fresh()
        res, code = server.call_api("POST", "/api/lab/her", {}, {"kind": "act", "arg": ho["acts"][0]["id"], "beat": c["beat"]["id"]})
        check(code == 200 and S_.rec()["beat"]["kind"] == "offer" and S_.rec()["beat"]["pick"]["act"] == ho["acts"][0]["id"],
              "相手の手: /api/lab/her から選べる (迫る切れ目になる. %s)" % code)
        app.intimscene.end()

        # ---------------------------------------------------------------- 持ち帰り
        check(L.edits() == [], "直す前: 持ち帰るものは無い (値を直しても・場面を進めても)")
        it = next(x for x in app.prompts.all() if x["id"] == "intim.pov")
        app.prompts.set("intim.pov", it["pos"] + ", lab_pov", it["neg"])
        ref = {"t": "prompt", "id": "intim.posture.missionary"}
        cur = app.prompts.item(ref["id"])
        promptedit.save(app, oid, [{"ref": ref, "was": {"pos": cur["pos"], "neg": cur["neg"]}, "pos": cur["pos"] + ", lab_posture", "neg": cur["neg"]}])
        chd = store.all_characters()[cid]
        promptedit.save(app, cid, [{"ref": {"t": "char", "id": cid}, "was": {"pos": chd.get("pos", ""), "neg": chd.get("neg", "")},
                                    "pos": chd.get("pos", "") + ", lab_char", "neg": chd.get("neg", "")}])
        a0 = app.actions[0]
        promptedit.save(app, oid, [{"ref": {"t": "act", "id": a0["id"]}, "was": {"pos": a0.get("pos", ""), "neg": a0.get("neg", "")},
                                    "pos": "lab_act", "neg": a0.get("neg", "")}])
        # 場面の層 (行動の一時シーン「ベッドに誘う」の定義のまま): 🧩 で書き戻せる・いまの一時シーンにも効く・持ち帰れる (12/12 ユーザー)
        L.start(oid, "shy")
        S_ = app.intimscene
        S_.rec()["act"] = next(iter(S_.acts()))
        char, st = app.chars[oid], app.state(oid)
        pa = S_.pic_act(S_.rec())
        _, _, parts = app.build_prompt(char, st, __import__("datetime").datetime.now(), pa)
        sc = next(b for b in promptedit.blocks(app, parts, oid, pa["id"]) if b["src"].startswith("場面"))
        check(sc["ref"] == {"t": "act_ov", "id": "intim_invite"}, "場面の層: 行動の一時シーンに書き戻せる (%s / %s)" % (sc["ref"], sc["note"]))
        promptedit.save(app, oid, [{"ref": sc["ref"], "was": {"pos": sc["pos"], "neg": sc["neg"]}, "pos": sc["pos"] + ", lab_scene", "neg": sc["neg"]}])
        check("lab_scene" in app.action("intim_invite")["override"]["pos"] and "lab_scene" in app.state(oid)["override"]["pos"],
              "場面の層: 定義と, いま続いている一時シーンの両方が変わる")
        _, _, parts = app.build_prompt(char, app.state(oid), __import__("datetime").datetime.now(), pa)
        sp = next(p for p in parts if p["src"].startswith("場面"))
        check("lab_scene" in sp["pos"] and sp.get("ov") == "intim_invite", "場面の層: 作り直す絵に効き, 続けて直せる")
        labels = [x["label"] for x in L.edits()]
        check(len(labels) == 5 and any(x.startswith("行動の一時シーン") for x in labels), "どの道で直しても差分で拾う (%s)" % labels)
        n = L.sync()
        pend = os.path.join(real, nsfwlab.PENDING)
        check(n == 5 and os.path.exists(pend) and not os.path.exists(store.dpath(nsfwlab.PENDING)), "持ち帰り: 実際の data/ にだけ置く")
        check(L.edits() == [] and L.sync() == 0, "送ったら基準が進む (同じ分を二度送らない)")
        check(len(L.view(oid)["sent"]) == 5, "送ったものがラボの欄に出る")
        app.prompts.set("intim.pov", it["pos"], it["neg"])          # 本体へ届く前に元に戻した
        chd = store.all_characters()[cid]
        promptedit.save(app, cid, [{"ref": {"t": "char", "id": cid}, "was": {"pos": chd["pos"], "neg": chd.get("neg", "")},
                                    "pos": chd["pos"] + ", lab_char2", "neg": chd.get("neg", "")}])     # 届く前にまた直した
        check(L.sync() == 2, "直した 2 欄を送る")
        doc = json.load(open(pend, encoding="utf-8"))
        flat = [x for items in doc["worlds"].values() for x in items]
        ids = [x["ref"].get("id") for x in flat]
        check("intim.pov" not in ids and len(ids) == 4, "届く前に元へ戻した欄は待ちから外す (%s)" % ids)
        xc = next(x for x in flat if x["ref"]["t"] == "char")
        check("lab_char" not in xc["was"]["pos"] and xc["pos"].endswith("lab_char, lab_char2"), "届く前にまた直した欄: 元の was のまま新しい文に")
        # 実際の側でも, 同じ欄を変えていた (キャラ) / ワールドの欄を別のワールドのものにする (行動)
        wid = next(iter(doc["worlds"]))
        items = doc["worlds"][wid]
        acts = [x for x in items if x["ref"]["t"] == "act"]
        doc["worlds"] = {wid: [x for x in items if x["ref"]["t"] != "act"], "w_other": acts}
        json.dump(doc, open(pend, "w", encoding="utf-8"), ensure_ascii=False)
        rc = json.load(open(os.path.join(real, "characters", cid + ".json"), encoding="utf-8"))
        rc["pos"] = rc.get("pos", "") + ", real_edit"
        json.dump(rc, open(os.path.join(real, "characters", cid + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
        app = None

        # ---------------------------------------------------------------- 取り込み (ふだんの起動)
        nsfwlab.LAB, nsfwlab.REAL = False, ""
        store.DATA = real
        app = engine.App()
        out = nsfwlab.apply_pending(app)
        check(len(out["ok"]) == 2 and len(out["skipped"]) == 2, "取り込み: 2 件取り込み 2 件飛ばす (%s)" % out)
        check("lab_scene" in app.action("intim_invite")["override"]["pos"], "取り込み: 場面の層 (行動の一時シーン) も本体に入る")
        check("lab_posture" in app.prompts.item(ref["id"])["pos"], "取り込み: 組み込みのプロンプトに入る")
        check(store.all_characters()[cid]["pos"].endswith("real_edit") and "lab_char" not in store.all_characters()[cid]["pos"],
              "取り込み: 実際の側でも変わっていた欄は上書きしない")
        check(app.action(a0["id"]).get("pos") != "lab_act", "取り込み: ワールドが違えばワールドの欄は飛ばす")
        check(not os.path.exists(pend), "取り込み: 置き場のファイルは消す")
        check(nsfwlab.apply_pending(app) is None, "取り込み: 2 回目は何もしない")
        # 本体が動いたまま, ラボが次の分を送ってきた (was = 前に送った文) / 同じ分をもう一度受け取った
        p1 = app.prompts.item(ref["id"])
        item = {"ref": ref, "label": "組み込み", "was": {"pos": p1["pos"], "neg": p1["neg"]}, "pos": p1["pos"] + ", lab_posture2", "neg": p1["neg"]}
        for _ in range(2):
            json.dump({"worlds": {store.WORLD: [item]}}, open(pend, "w", encoding="utf-8"), ensure_ascii=False)
            out = nsfwlab.apply_pending(app)
            if _ == 0:
                check(out and out["ok"] == ["組み込み"] and "lab_posture2" in app.prompts.item(ref["id"])["pos"], "動いたまま: 次に送られた分も取り込む (%s)" % out)
            else:
                check(out is None and not os.path.exists(pend) and app.prompts.item(ref["id"])["pos"].endswith("lab_posture2"),
                      "同じ分を二度受け取っても何もしない (%s)" % out)
    finally:
        nsfwlab._Clock.uninstall()
        nsfwlab.LAB, nsfwlab.REAL = False, ""
        shutil.rmtree(root, ignore_errors=True)
    print("\n%d 件失敗" % len(FAIL) if FAIL else "\nすべて OK")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
