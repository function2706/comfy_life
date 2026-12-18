"""🧩 プロンプトの層ごとの編集・試し描き・ギャラリーのまとめて削除 (一時データ. 数秒).

1. 記録の層をいまの定義と突き合わせ, 共通 / キャラクター / 時間帯 / 状態 / 行動 / 反応 は書き戻せる (ref),
   服装は書き戻せない (試しだけ). 場面は定義のキー (以前の直書きの予定も既定の文なら) か, キャラの予定の行へ.
2. 書き戻すと定義が変わる (キャラは外見の履歴にも残る). 開いたあとでほかで変わっていた層が 1 つでもあれば, 何も書かない.
   書き戻したあと古い記録を開き直すと, 定義の場所が分かる層はいまの文で出て続けて直せる (反応は文でしか引けないので試しだけ).
   組み込みの行動 (返信の自撮り・写メとそのポーズ・表情 …) は組み込みの絵のプロンプト / ポーズの一覧へ.
   生成し直しで層も記録に残る・離れている相手の記録から新しい記録を作れる・以前の act_prompts を一度だけ移す・直書きが無い.
   段 c (部屋・足元・出会い・顔アイコン・残りの場面・ゲーム・味・服装) も移す前と 1 字も変わらず、core/ 全体に
   タグらしい英語の直書きが無いことを走査する (絵でない書式・語彙だけ許可リスト).
3. まとめて削除: ファイル・索引・記録から消え, 記録の表示中の画像は残った画像へ. 消せないパスが混じれば何も消さない.
4. (--comfy-port N のときだけ) 試し描き: 描けて, 画像ファイル・索引・記録は増えない. メモリの画像は取り出せる.

    python tools/test_promptedit.py
    python tools/mock_comfy.py --port 8189 --delay 0.2   (別ターミナル)
    python tools/test_promptedit.py --comfy-port 8189
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, promptedit, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def first_act(app):
    for a in app.actions:
        rs = [r for r in a.get("reactions") or [] if (r.get("pos") or r.get("neg")) and not r.get("override")]
        if a.get("pos") and rs and sum(1 for r in a["reactions"] if r.get("pos") == rs[0].get("pos") and r.get("neg") == rs[0].get("neg")) == 1:
            return a, rs[0]
    raise AssertionError("行動と反応が見つからない")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--comfy-port", type=int)
    port = ap.parse_args().comfy_port
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False, "prompt": {"prefix_pos": "masterpiece, best quality", "prefix_neg": "lowres"}})
        app.create_world("層")
        cid = app.settings["active_character"]
        # 状態タグを 1 つ必ず効かせる
        params = json.loads(json.dumps(app.params))
        params[0].setdefault("tags", []).append({"when": "%s>=-100000" % params[0]["id"], "label": "テストの印", "pos": "test mark", "neg": "bad mark"})
        app.save_params(params)
        char, st = app.chars[cid], app.state(cid)
        a, r = first_act(app)
        dt = datetime.now()
        pos, neg, parts = app.build_prompt(char, st, dt, a, r)
        e = app._new_entry(cid, time.time(), a, "て", {}, app.scene_at(char, st, dt), dt, pos, neg, parts)
        app.save_log(cid)

        # 1. 突き合わせ
        b = app.prompt_blocks(e["id"])
        by = {p["src"].split(":")[0].strip(): p for p in b["parts"]}
        for k, t in (("共通", "prefix"), ("キャラクター", "char"), ("状態", "tag"), ("行動", "act"), ("反応", "react")):
            assert k in by and (by[k]["ref"] or {}).get("t") == t, (k, by.get(k))
        if "時間帯" in by:
            assert (by["時間帯"]["ref"] or {}).get("t") == "phase", by["時間帯"]
        for k in ("服装", "場面"):
            if k in by:
                assert by[k]["ref"] is None and by[k]["note"], by[k]
        assert b["cid"] == cid and b["pos"] == pos
        # 条件の併記
        assert by["状態"]["cond"] == "%s>=-100000" % params[0]["id"], by["状態"]
        assert by["行動"]["cond"] == (a.get("when") or "いつも"), by["行動"]
        assert by["反応"]["cond"] == (r.get("when") or "ほかに当たらないとき"), by["反応"]
        assert by["共通"]["cond"] == "いつも" and by["キャラクター"]["cond"] == "いつも"
        if "時間帯" in by:
            assert "〜" in by["時間帯"]["cond"], by["時間帯"]
        # 服装の内訳 (区分: 名前). 新しい記録は items を持つ. 組み合わせなら部品ごと
        assert "items" in by["服装"] and by["服装"]["cond"], by["服装"]
        own = app.wardrobe.owned(char)
        top = next(o for o in own if o.get("slot") == "top")
        bot = next(o for o in own if o.get("slot") == "bottom")
        got = app._dress_items(char, {"coord": {"top": top["key"], "bottom": bot["key"]}})
        assert got == ["トップス: " + top["name"], "ボトムス: " + bot["name"]], got
        assert promptedit.cond_of(app, {"src": "服装", "items": got}, None) == "／".join(got)
        assert "残っていません" in promptedit.cond_of(app, {"src": "服装: 普段着"}, None)
        print("服装の内訳:", by["服装"]["cond"], "/ 組み合わせ:", "／".join(got))
        print("突き合わせ: 書き戻せる層 %s / 試しだけ %s: OK" % (
            [p["src"] for p in b["parts"] if p["ref"]], [p["src"] for p in b["parts"] if not p["ref"]]))

        # 2. 書き戻し
        item = lambda k, p2, n2=None: {"ref": by[k]["ref"], "was": {"pos": by[k]["pos"], "neg": by[k]["neg"]},  # noqa: E731
                                       "pos": p2, "neg": by[k]["neg"] if n2 is None else n2}
        hist0 = len(store.all_characters()[cid].get("prompt_history") or [])
        # ほかで変わっていた層が混じれば, 何も書かない
        bad = item("行動", "edited action")
        bad["was"] = {"pos": "別の文", "neg": ""}
        try:
            app.save_prompt_blocks(cid, [item("共通", "edited prefix"), bad])
            raise AssertionError("古い層で保存できてしまった")
        except ValueError:
            pass
        assert app.settings["prompt"]["prefix_pos"] == "masterpiece, best quality", "断ったのに一部書かれた"
        app.save_prompt_blocks(cid, [item("共通", "edited prefix"), item("キャラクター", "1girl, edited look"),
                                     item("状態", "edited mark", "edited bad"), item("行動", "edited action"), item("反応", "edited reaction")])
        app2 = engine.App()           # 保存されたか (読み直して)
        assert app2.settings["prompt"]["prefix_pos"] == "edited prefix" and app2.settings["prompt"]["prefix_neg"] == "lowres"
        c2 = store.all_characters()[cid]
        assert c2["pos"] == "1girl, edited look" and len(c2.get("prompt_history") or []) > hist0
        tg = next(t for t in app2.params[0]["tags"] if t.get("label") == "テストの印")
        assert tg["pos"] == "edited mark" and tg["neg"] == "edited bad"
        a2 = next(x for x in app2.actions if x["id"] == a["id"])
        assert a2["pos"] == "edited action"
        assert sum(1 for x in a2["reactions"] if x.get("pos") == "edited reaction") == 1
        # 書き戻したあと, 古い記録を開き直すと: 定義の場所が分かる層は, いまの文を出して書き戻せる (rec = 記録の文).
        # 反応は文でしか引けないので書き戻せない
        b2 = app.prompt_blocks(e["id"])
        by2 = {p["src"].split(":")[0].strip(): p for p in b2["parts"]}
        for k, want in (("共通", "edited prefix"), ("キャラクター", "1girl, edited look"), ("状態", "edited mark"), ("行動", "edited action")):
            assert by2[k]["ref"] and by2[k]["pos"] == want and by2[k]["rec"]["pos"] == by[k]["pos"], (k, by2[k])
        assert by2["反応"]["ref"] is None, by2["反応"]
        # 開き直した画面 (いまの文) から, 続けて直せる (12/07: 開き直すと元の文に戻り, 保存ボタンが押せなかった)
        app.save_prompt_blocks(cid, [{"ref": by2["行動"]["ref"], "was": {"pos": by2["行動"]["pos"], "neg": by2["行動"]["neg"]},
                                      "pos": "edited action 2", "neg": ""}])
        assert next(x for x in engine.App().actions if x["id"] == a["id"])["pos"] == "edited action 2"
        a2 = next(x for x in app.actions if x["id"] == a["id"])
        # 今の状態から組み立て直せば, 記録の文 = いまの文
        p3 = promptedit.blocks(app, app.build_prompt(app.chars[cid], app.state(cid), dt, a2, next(x for x in a2["reactions"] if x.get("pos") == "edited reaction"))[2], cid, a["id"])
        assert all(p["ref"] and "rec" not in p for p in p3 if p["src"].split(":")[0] in ("共通", "キャラクター", "行動", "反応")), p3
        print("書き戻し (共通・外見と履歴・状態タグ・行動・反応), 古い層では何も書かない, 開き直すといまの文で続けて直せる: OK")

        # 2b. 組み込みの行動 (コマンドの一覧に無い. 文は組み込みの絵のプロンプト core/prompts.py からキーで引く)
        def entry_of(act, apart=False):
            ps, ng, pt = app.build_prompt(app.chars[cid], app.state(cid), dt, act)
            ent = app._new_entry(cid, time.time(), act, "て", {}, app.scene_at(app.chars[cid], app.state(cid), dt), dt, ps, ng, pt)
            if apart:
                ent["apart"] = True
            app.save_log(cid)
            return ent, {p["src"]: p for p in app.prompt_blocks(ent["id"])["parts"]}

        def put(p, pos, neg=None):
            return {"ref": p["ref"], "was": {"pos": p["pos"], "neg": p["neg"]}, "pos": pos, "neg": p["neg"] if neg is None else neg}

        chat = {"id": "_chat", "name": "返信", "icon": "📱", "pkey": "chat_selfie"}
        e_b, pb = entry_of(chat)
        pb = pb["行動: 返信"]
        assert pb["ref"] == {"t": "prompt", "id": "chat_selfie"} and pb["pos"] == app.prompts.get("chat_selfie")["pos"], pb
        app.save_prompt_blocks(cid, [put(pb, "selfie, peace sign", "bad hands")])
        assert engine.App().prompts.get("chat_selfie") == {"pos": "selfie, peace sign", "neg": "bad hands"}   # data/prompts.json に残る
        e_c, pc = entry_of(chat)
        assert "peace sign" in e_c["pos"] and "bad hands" in e_c["neg"] and "holding smartphone" not in e_c["pos"], e_c["pos"]
        # 直す前の記録を開き直しても, いまの文で出て直せる
        pb2 = next(p for p in app.prompt_blocks(e_b["id"])["parts"] if p["src"].startswith("行動"))
        assert pb2["pos"] == "selfie, peace sign" and pb2["ref"] and "holding smartphone" in pb2["rec"]["pos"], pb2
        try:          # 開いたあとでほかで変わった (古い画面) なら断る
            app.save_prompt_blocks(cid, [put(pb, "x")])
            raise AssertionError("古い画面から組み込みの絵を上書きできてしまった")
        except ValueError:
            pass
        print("組み込みの行動 (返信の自撮り): キーで引く・書き戻すと次の絵に効く・開き直してもいまの文・古い画面は断る: OK")

        # 写メ: 写メの層 + ポーズの層 (ポーズの一覧へ) / ポーズなしの層
        pose = next(o for o in app.posing.all("pose") if o.get("pos"))
        photo = {"id": "_photo", "name": "写メ", "icon": "📷", "pkey": "photo", "more": app.posing.layers(pose)}
        e_p, pp = entry_of(photo, apart=True)
        lp, lpose = pp["行動: 写メ"], pp["ポーズ: " + pose["name"]]
        assert lp["ref"] == {"t": "prompt", "id": "photo"} and lpose["ref"] == {"t": "pose", "id": pose["id"]}, (lp, lpose)
        app.save_prompt_blocks(cid, [put(lp, "selfie, looking at viewer"), put(lpose, pose["pos"] + ", wink")])
        app3 = engine.App()
        assert app3.prompts.get("photo")["pos"] == "selfie, looking at viewer" and app3.posing.get(pose["id"])["pos"].endswith(", wink")
        other = next(o for o in app.posing.all("pose") if o.get("pos") and o["id"] != pose["id"])
        e_o, po = entry_of(dict(photo, more=app.posing.layers(other)))         # 別のポーズの写メにも, 直した写メの文が効く
        assert "holding smartphone" not in e_o["pos"] and po["行動: 写メ"]["pos"] == "selfie, looking at viewer", e_o["pos"]
        e_f, pf = entry_of(dict(photo, more=[{"src": "写メ: ポーズなし", "key": "photo_full"}]))
        assert pf["写メ: ポーズなし"]["ref"] == {"t": "prompt", "id": "photo_full"} and "full body" in e_f["pos"], pf
        # 生成し直し (この記録で): 層も記録に残る → 開き直しても描いた文の層
        parts = [dict(p, pos=("selfie, looking at viewer, smile" if p["src"] == "行動: 写メ" else p["pos"])) for p in app.prompt_blocks(e_p["id"])["parts"]]
        app.save_settings({"comfy": {"port": 1}})          # つながらない先でもジョブは積まれる
        app.snapshot(cid, "posX", "negX", None, e_p["id"], parts)
        got = app.find_entry(cid, e_p["id"])
        assert got["pos"] == "posX" and next(p for p in got["parts"] if p["src"] == "行動: 写メ")["pos"] == "selfie, looking at viewer, smile", got["parts"]
        assert all(set(p) <= set(app.PART_KEYS) for p in got["parts"]), got["parts"]
        # 描き終えたら, その記録の絵が置き換わり, トークの写メ (同じ時刻の返事に付く絵) も新しい絵になる. 記録は増えない
        n0 = len(app.log(cid))
        app.chat.add(cid, "her", "見て\n（📷 写真が添えられていた）", kind="her_photo", t=got["t"], selfie=True, entry=got["id"])
        got["selfie"] = True
        rel = "%s/new.png" % cid

        def put(e2):
            e2["image"] = rel
            e2.setdefault("images", []).append({"path": rel, "seed": 7, "pos": "posX", "neg": "negX", "t": time.time()})
        app._job_entry({"cid": cid, "entry": got["id"]}, put)
        th = app.chat.thread(cid)
        ph = next(it["photo"] for it in th["items"] if it.get("photo") and it["photo"]["entry"]["id"] == got["id"])
        assert ph["im"]["path"] == rel and len(app.log(cid)) == n0, ph
        print("写メ: 写メ・ポーズ・ポーズなしの層を書き戻せる・別のポーズにも効く・この内容で生成で層も残り絵が置き換わる（トークの写メも）: OK")

        # 以前の記録 (組み込みの文がコードにあったころ. 層に base): いまの定義か既定の文と同じなら, そのキーへ
        old_part = {"src": "行動: 話している", "pos": "smile, talking, looking at viewer", "neg": "", "base": {"pos": "smile, talking, looking at viewer", "neg": ""}}
        ref, _, _ = promptedit.resolve(app, old_part, cid, "_face")
        assert ref == {"t": "prompt", "id": "face.happy"}, ref
        ref, note, _ = promptedit.resolve(app, {"src": "行動: 写メ", "pos": "selfie, holding smartphone, looking at viewer, full body", "neg": ""}, cid, "_photo")
        assert ref is None and "以前の記録" in note, note
        # 以前の写メの記録は, 開くと写メの層 + ポーズなし / ポーズの層に分かれ, それぞれ直せる (12/07 の実機の記録と同じ形)
        old_photo = [{"src": "行動: 写メ", "pos": "selfie, holding smartphone, looking at viewer, full body", "neg": "",
                      "base": {"pos": "selfie, holding smartphone, looking at viewer, full body", "neg": ""}}]
        sp = promptedit.blocks(app, old_photo, cid, "_photo")
        assert [(x["src"], (x["ref"] or {}).get("id")) for x in sp] == [("行動: 写メ", "photo"), ("写メ: ポーズなし", "photo_full")], sp
        old_pose = [{"src": "行動: 写メ", "pos": "selfie, holding smartphone, looking at viewer, " + other["pos"], "neg": other["neg"]}]
        sp = promptedit.blocks(app, old_pose, cid, "_photo")
        assert [(x["ref"] or {}).get("id") for x in sp] == ["photo", other["id"]], sp
        # 以前の記録で, 出かけていた場面 (大学など) に誤って付いた「足元（家の中）」は外して出す. 家にいた時刻なら残す (12/07)
        feet = [{"src": "場面: 大学で講義中", "pos": "classroom", "neg": ""}, {"src": "足元（家の中）", "pos": "barefoot", "neg": "shoes"}]
        sched = app.scheduled_scene
        for away, want in ((True, ""), (False, "barefoot")):
            app.scheduled_scene = lambda c, d, _a=away: dict(sched(c, d), away=_a, outing=False)    # noqa: E731
            fb = promptedit.blocks(app, feet, cid, "_photo", time.time())[1]
            assert fb["pos"] == want and (fb.get("rec") or {}).get("pos", "barefoot") == "barefoot", (away, fb)
        app.scheduled_scene = sched
        print("以前の記録: 文の合うキーへ・写メ (層が分かれていない) は試しだけ: OK")

        # 以前の上書きの表 (settings の act_prompts. 12/07 の実機と同じ形) を一度だけ移す
        store.save(store.dpath("prompts.json"), store.load(os.path.join(store.DEFAULTS, "prompts.json")))
        mine = store.load(store.dpath("settings.json"), {})
        mine["act_prompts"] = {
            "_chat": [{"from": {"pos": "selfie, holding smartphone, looking at viewer, upper body, smile", "neg": ""},
                       "pos": "selfie, looking at viewer, upper body, smile", "neg": ""}],
            "_photo": [{"from": {"pos": "selfie, holding smartphone, looking at viewer, full body", "neg": ""},
                        "pos": "selfie, looking at viewer, full body", "neg": ""}]}
        store.save(store.dpath("settings.json"), mine)
        app4 = engine.App()
        assert app4.prompts.get("chat_selfie")["pos"] == "selfie, looking at viewer, upper body, smile", app4.prompts.get("chat_selfie")
        assert app4.prompts.get("photo")["pos"] == "selfie, looking at viewer" and app4.prompts.get("photo_full")["pos"] == "full body"
        assert "act_prompts" not in store.load(store.dpath("settings.json"), {}) and "act_prompts" not in app4.settings
        app4.prompts.set("photo", "selfie, edited later", "")
        assert engine.App().prompts.get("photo")["pos"] == "selfie, edited later", "二度目に移し直した"
        print("以前の上書きの表 (act_prompts) を一度だけ移す: OK")

        # コードが使うキーが全部定義にある / 組み込みの行動の dict に文を直書きしていない (12/05 ユーザー「直書きすべきではない」)
        import re
        from core import facetalk
        core_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core")
        src_all = "".join(open(os.path.join(core_dir, f), encoding="utf-8").read() for f in os.listdir(core_dir) if f.endswith(".py"))
        keys = {k for k in re.findall(r'"pkey": "([\w.]+)"', src_all) if not k.endswith(".")}
        keys |= {k for k in re.findall(r'"src": "[^"]*", "key": "([\w.]+)"', src_all) if not k.endswith(".")} | {"favor_done"}     # "intim.fin." + … は後ろが動く (下で数える)
        _fin = json.load(open(os.path.join(store.DEFAULTS, "intimacy.json"), encoding="utf-8"))["body"]["fin"]["outer"]
        keys |= {"intim.fin." + k for k in _fin + ["condom", "vagina", "anus", "mouth", "onahole"]}     # intimscene の c["fin"] に入る値 (S123: 出す所)
        keys |= {"face." + k for k in facetalk.LOOK}
        from core import forfeit as forfeit_mod
        keys |= {"forfeit.skin." + k for k in forfeit_mod.SKIN} | set(forfeit_mod.PHOTO_KEYS)
        keys |= {"forfeit.ticket." + k for k in forfeit_mod.TICKET_REQ if k not in ("date", "secret")}     # date・secret は絵なし (記録だけ)
        keys |= {"forfeit.pose_fallback", "forfeit.pose_embarrassed"}
        ids = {o["id"] for o in store.load(os.path.join(store.DEFAULTS, "prompts.json"))}
        assert keys <= ids, keys - ids
        bad = re.findall(r'\{"id": "_\w+"[^}\n]*"pos": "[a-z(]', src_all)
        assert not bad, bad
        forfeit_src = open(os.path.join(core_dir, "forfeit.py"), encoding="utf-8").read()
        for tag in ("hugging, embrace", "lap pillow", "feeding, holding spoon", "headpat", "making a funny face",
                    "cross-eyed", "cosplay, cat ears", "cooking, kitchen", "massaging shoulders",
                    "posing, showing outfit", "posing, peace sign"):
            assert tag not in forfeit_src, tag
        assert not ({"forfeit.ticket.date", "forfeit.ticket.secret"} & ids), "絵の無い券にキーを作らない"
        # 移しかえで中身を変えない: 定義の文は、移す前に core/forfeit.py に直書きされていた文と 1 字も違わない
        # (secret の文は元のコードでも使われていなかったので、キーにしていない。date は空だった)
        _defs = {o["id"]: o for o in store.load(os.path.join(store.DEFAULTS, "prompts.json"))}
        _want = {"forfeit.skin.hug": "hugging, embrace, close-up, blush",
                 "forfeit.skin.lap": "lap pillow, lying on lap, smile, blush",
                 "forfeit.skin.aan": "feeding, holding spoon, say ah, blush",
                 "forfeit.skin.pat": "headpat, hand on head, blush, smile",
                 "forfeit.photo.1": "making a funny face, silly face, puffed cheeks, tongue out",
                 "forfeit.photo.2": "funny face, cross-eyed, pulling cheeks",
                 "forfeit.photo.3": "cosplay, cat ears, embarrassed, blush, peace sign",
                 "forfeit.ticket.lap": "lap pillow, lying on lap, looking down at viewer, smile",
                 "forfeit.ticket.cook": "cooking, kitchen, apron, smile",
                 "forfeit.ticket.massage": "massaging shoulders, from behind, smile",
                 "forfeit.ticket.dress": "posing, showing outfit, blush",
                 "forfeit.pose_fallback": "posing, peace sign, blush",
                 "forfeit.pose_embarrassed": "embarrassed, blush"}
        assert {k for k in ids if k.startswith("forfeit.")} == set(_want), "forfeit のキーは 13 件"
        for _k, _v in _want.items():
            assert _defs[_k]["pos"] == _v and _defs[_k]["neg"] == "", (_k, _defs[_k])
        # ポーズの予備 + 照れ: 移す前は 1 つの文 "posing, peace sign, blush, embarrassed, blush" で、
        # 組み立ての重複除去 (join_tags) で blush は 1 つになる。層に分けても同じ組み立てになる
        assert engine.join_tags([_want["forfeit.pose_fallback"], _want["forfeit.pose_embarrassed"]]) == \
            engine.join_tags(["posing, peace sign, blush, embarrassed, blush"])
        # 罰ゲームの絵の層: key / pose を持ち、🧩 の書き戻し先が引ける。定義を直せば次の絵に効く (A88)
        from datetime import datetime as _dt
        _char, _st = app4.chars[cid], app4.state(cid)
        _pose = next(o for o in app4.posing.all("pose") if o.get("pos"))
        _act = {"id": "_game_ticket", "name": "券（罰ゲーム）", "pos": "", "neg": "",
                "more": [{"src": "券: 膝枕して", "key": "forfeit.ticket.lap"}] + app4.posing.layers(_pose)
                + [{"src": "罰ゲーム: ポーズの照れ", "key": "forfeit.pose_embarrassed"}]}
        _pos, _neg, _parts = app4.build_prompt(_char, _st, _dt.now(), _act, {"text": "x"})
        _by_src = {p["src"]: p for p in _parts}
        assert _by_src["券: 膝枕して"]["key"] == "forfeit.ticket.lap" and "lap pillow" in _pos, _parts
        assert _by_src["罰ゲーム: ポーズの照れ"]["key"] == "forfeit.pose_embarrassed", _parts
        assert any(p.get("pose") == _pose["id"] for p in _parts), _parts
        for _p in _parts:
            if _p.get("key") or _p.get("pose"):
                _ref, _note, _cur = promptedit.resolve(app4, _p, cid, "_game_ticket")
                assert _ref and _ref["id"] in (_p.get("key"), _p.get("pose")), (_p, _ref)
        app4.prompts.set("forfeit.ticket.lap", "edited lap tag", "")
        _pos2, _n2, _parts2 = app4.build_prompt(_char, _st, _dt.now(), _act, {"text": "x"})
        assert "edited lap tag" in _pos2 and "lap pillow" not in _pos2, _pos2     # 直した定義が効く / 元の文は残らない
        print("罰ゲームの絵の層 (key / pose・書き戻し先・定義の直しが効く): OK")
        print("キーが全部定義にある (%d) / 組み込みの行動に文の直書きが無い: OK" % len(keys))

        # 2b. 場面の文 (A88 段 b: 生活の型・お風呂・寝込み・相手の家・お泊り): 移す前の直書きと 1 字も変わらない
        from core import lifetype
        OLD_SCENE = {   # 移す前 (core/lifetype.py・clean.py・care.py・visit.py・stay.py の直書き) の文
            "scene.sleep": "sleeping, lying on bed, closed eyes, bedroom, blanket",
            "scene.morning": "bathroom, mirror, brushing hair, morning routine",
            "scene.breakfast": "eating breakfast, dining table, toast, coffee cup",
            "scene.lunch": "eating lunch, dining table",
            "scene.cooking": "kitchen, cooking, frying pan",
            "scene.dinner": "eating dinner, dining table, rice bowl, miso soup",
            "scene.bath": "hallway, bathroom door, steam",
            "scene.bath_skip": "bedroom, sitting on bed, tired, pajamas",
            "scene.night": "bedroom, sitting on bed, reading book",
            "scene.errand": "outdoors, shopping street, walking, holding shopping bag",
            "scene.errand_wait": "outdoors, street, cafe, sitting",
            "scene.commute": "outdoors, street, walking, holding bag",
            "scene.ready": "bedroom, getting ready, holding bag",
            "scene.relax": "living room, sitting on sofa, relaxing",
            "scene.sick": "sick, in bed, pajamas, under blanket, flushed face, fever",
            "scene.host": "indoors, at home, relaxed",
            "scene.work.office": "office, sitting at desk, computer, working",
            "scene.work.office_rest": "office, eating lunch, lunch box",
            "scene.work.shop_rest": "break room, sitting, eating, drinking tea",
            "scene.work.night_rest": "break room, sitting, eating, night",
            "scene.work.freelance": "bedroom, sitting at desk, computer, working",
            "scene.class": "classroom, sitting at desk, taking notes",
            "scene.class_rest": "cafeteria, eating lunch",
            "scene.work.shop.supermarket": "supermarket, working, apron, store clerk",
            "scene.work.shop.convenience": "convenience store, working, apron, store clerk",
            "scene.work.shop.drugstore": "drugstore, working, apron, store clerk",
            "scene.work.shop.bookstore": "bookstore, working, apron, store clerk",
            "scene.work.shop.electronics": "electronics store, working, apron, store clerk",
            "scene.work.shop.mall": "shopping mall, clothing store, working, apron, store clerk",
            "scene.work.shop.cafe": "cafe, waitress, working, apron, store clerk",
            "scene.work.shop.family": "family restaurant, waitress, working, apron, store clerk",
            "scene.work.shop.fastfood": "fast food restaurant, counter, working, apron, store clerk",
            "scene.work.shop.restaurant": "restaurant, waitress, working, apron, store clerk",
            "scene.work.shop.generic": "shop, working, apron, store clerk",
            "scene.work.night.supermarket": "supermarket, night, working",
            "scene.work.night.convenience": "convenience store, night, working",
            "scene.work.night.drugstore": "drugstore, night, working",
            "scene.work.night.bookstore": "bookstore, night, working",
            "scene.work.night.electronics": "electronics store, night, working",
            "scene.work.night.mall": "shopping mall, clothing store, night, working",
            "scene.work.night.cafe": "cafe, waitress, night, working",
            "scene.work.night.family": "family restaurant, waitress, night, working",
            "scene.work.night.fastfood": "fast food restaurant, counter, night, working",
            "scene.work.night.restaurant": "restaurant, waitress, night, working",
            "scene.work.night.generic": "workplace, night, working",
            "scene.hobby.drawing": "bedroom, drawing, sketchbook, sitting at desk",
            "scene.hobby.reading": "living room, reading book, sitting on sofa",
            "scene.hobby.game": "bedroom, playing video game, holding controller",
            "scene.hobby.movie": "living room, watching tv, sitting on sofa",
            "scene.hobby.cleaning": "bedroom, cleaning, tidying up",
            "scene.hobby.baking": "kitchen, baking, apron",
            "scene.hobby.music": "bedroom, headphones, listening to music",
            "scene.hobby.stretching": "living room, stretching, yoga mat",
        }
        defs = {o["id"]: o for o in store.load(os.path.join(store.DEFAULTS, "prompts.json"))}
        for k, v in OLD_SCENE.items():
            assert defs[k]["pos"] == v and defs[k]["neg"] == ("smile" if k == "scene.sick" else ""), (k, defs.get(k))
        # 生活の型の全部の場面: 型 × 勤め先の総当たりで、予定の行はキーだけを持ち、引いた文が移す前と同じ
        seen_keys = set()
        for tid in lifetype.TYPES:
            for wp in [None] + list(lifetype.SHIFT_SHOPS) + list(lifetype.SERVICE_SHOPS) + ["supermarket:2", "cafe:2"]:
                for slot in (0, 1, 2, 3):
                    c = {"id": "t", "name": "t", "age": 22, "outfit_outing": "OUT",
                         "life": {"type": tid, "off": [], "slot": slot, "workplace": wp, "chrono": 0, "seed": "t"}}
                    try:
                        rows = lifetype.build(c)
                    except Exception:
                        continue    # 勤め先の無いシフト等 (型と勤め先の合わない組)
                    for r in rows:
                        assert r.get("pkey") in OLD_SCENE and not r["pos"] and not r["neg"], (tid, wp, r)
                        seen_keys.add(r["pkey"])
        assert seen_keys <= set(OLD_SCENE), seen_keys - set(OLD_SCENE)
        assert lifetype.default_activity()["pkey"] == "scene.relax"
        # 場面の解決: キーの行は定義の文に、手で pos を書いた行と以前の形 (直書き) はそのまま (キーで上書きしない)
        sc = app._norm_scene({"activity": "bath", "label": "入浴中", "pkey": "scene.bath"}, char, "schedule")
        assert (sc["pos"], sc["neg"], sc["pkey"]) == (OLD_SCENE["scene.bath"], "", "scene.bath"), sc
        sc = app._norm_scene({"activity": "bath", "label": "入浴中", "pkey": "scene.bath", "pos": "hand written", "neg": "x"}, char, "schedule")
        assert (sc["pos"], sc["neg"], sc["pkey"]) == ("hand written", "x", None), sc
        # 以前の形 (直書き) でも既定の文のままなら定義の場面 (🧩 で書き戻せる. 12/19 「入浴中が直せない」). 上書き (一時シーン) は読み替えない
        sc = app._norm_scene({"activity": "bath", "label": "入浴中", "pos": OLD_SCENE["scene.bath"]}, char, "schedule")
        assert (sc["pos"], sc["pkey"]) == (OLD_SCENE["scene.bath"], "scene.bath"), sc
        sc = app._norm_scene({"activity": "relax", "pos": OLD_SCENE["scene.relax"]}, char, "default")
        assert sc["pkey"] == "scene.relax", sc
        sc = app._norm_scene({"activity": "bath", "label": "入浴中", "pos": OLD_SCENE["scene.bath"]}, char, "override")
        assert sc["pkey"] is None, sc
        sc = app._norm_scene({"activity": "bath", "label": "入浴中", "pos": OLD_SCENE["scene.bath"] + ", x"}, char, "schedule")
        assert sc["pkey"] is None, sc
        for k in OLD_SCENE:     # どのキーも文 1 つで決まる (重なる文が無い)
            assert app.prompts.shipped_key(OLD_SCENE[k], "smile" if k == "scene.sick" else "", "scene.") == k, k
        # 組み立てた絵の文: 場面の層がキーを持ち、文は移す前と同じ。定義を直すと次の絵に効く (🧩 の書き戻し先も定義)
        char2 = dict(char, schedule=[{"days": "all", "from": "00:00", "to": "24:00", "activity": "bath", "label": "入浴中",
                                     "location": "浴室", "pos": "", "neg": "", "pkey": "scene.bath", "effects": {}}],
                     default_activity=lifetype.default_activity())
        pos2, neg2, parts2 = app.build_prompt(char2, st, dt)
        sp = [p for p in parts2 if p["src"].startswith("場面")][0]
        assert sp.get("key") == "scene.bath" and sp["pos"] == OLD_SCENE["scene.bath"] and OLD_SCENE["scene.bath"] in pos2, sp
        assert (promptedit.resolve(app, sp, cid, None)[0] or {}).get("t") == "prompt"
        app.prompts.set("scene.bath", "edited bath", "")
        pos3, _, parts3 = app.build_prompt(char2, st, dt)
        assert "edited bath" in pos3 and OLD_SCENE["scene.bath"] not in pos3, pos3
        app.prompts.set("scene.bath", OLD_SCENE["scene.bath"], "")
        # 寝込み・相手の家・お泊り・お風呂を飛ばす: 重ねた場面もキーと移す前の文
        base = {"activity": "relax", "label": "くつろぎ中", "location": "リビング", "pos": OLD_SCENE["scene.relax"],
                "neg": "", "pkey": "scene.relax", "away": False, "asleep": False, "busy": False, "outing": False}
        sick = app.care.sick_scene(char, {"ill": {"until": time.time() + 3600, "level": 2}}, dict(base), time.time())
        assert (sick["pkey"], sick["pos"], sick["neg"]) == ("scene.sick", OLD_SCENE["scene.sick"], "smile"), sick
        assert app.care.sick_scene(char, {}, dict(base), time.time())["pkey"] == "scene.relax"   # かかっていなければそのまま
        # キャラ固有に手で書いた予定の行 (既定に無い文): 🧩 からその行 (同じ文の行すべて) へ書き戻せる
        import copy as _copy
        orig = _copy.deepcopy(store.all_characters()[cid])
        c3 = _copy.deepcopy(orig)
        row = {"days": "all", "from": "00:00", "to": "24:00", "activity": "bath", "label": "入浴中", "location": "浴室",
               "pos": "hand bath row", "neg": "hand neg", "effects": {}}
        c3["schedule"] = [dict(row), dict(row, days="none", **{"from": "00:00", "to": "00:01"})]
        app.save_character(c3)
        _, _, parts4 = app.build_prompt(app.chars[cid], st, dt)
        sp4 = [p for p in parts4 if p["src"].startswith("場面")][0]
        assert not sp4.get("key") and sp4["pos"] == "hand bath row", sp4
        ref4, note4, cur4 = promptedit.resolve(app, sp4, cid, None)
        assert ref4 == {"t": "sched", "id": cid} and cur4 == {"pos": "hand bath row", "neg": "hand neg"}, (ref4, note4)
        promptedit.save(app, cid, [{"ref": ref4, "was": cur4, "pos": "edited row", "neg": ""}])
        rows4 = store.all_characters()[cid]["schedule"]
        assert all((r["pos"], r["neg"]) == ("edited row", "") for r in rows4), rows4
        pos5, _, _ = app.build_prompt(app.chars[cid], st, dt)
        assert "edited row" in pos5 and "hand bath row" not in pos5, pos5
        try:        # 開いたあとで変わっていた: 何も書かない
            promptedit.save(app, cid, [{"ref": ref4, "was": cur4, "pos": "again", "neg": ""}])
            raise AssertionError("古い文で書き戻せてしまう")
        except ValueError:
            pass
        assert store.all_characters()[cid]["schedule"][0]["pos"] == "edited row"
        app.save_character(orig)
        print("場面の層: 以前の直書きの予定も既定の文なら定義へ / 手で書いた予定の行へ書き戻せる: OK")
        # 直書きが残っていない (対象のモジュール)
        for f in ("lifetype.py", "clean.py", "care.py", "visit.py", "stay.py"):
            src = open(os.path.join(core_dir, f), encoding="utf-8").read()
            for v in OLD_SCENE.values():
                assert v not in src, (f, v)
        print("場面の文 (A88 段 b): %d キーが移す前と 1 字も変わらない / 型×勤め先の総当たり / 定義を直すと効く: OK" % len(OLD_SCENE))

        # 2c. 部屋・足元・出会い・顔アイコン・残りの場面・ゲーム・味・服装 (A88 段 c): 移す前の直書きと 1 字も変わらない
        OLD_C = {   # 移す前に core/*.py に直書きされていた文 (pos, neg)
            "room.music": ("music, speaker, relaxed", ""), "room.incense": ("incense, thin smoke", ""),
            "room.aroma": ("aroma diffuser, mist", ""), "room.tv": ("light from tv screen", ""),
            "feet.bare": ("barefoot", ""), "feet.no_shoes": ("", "shoes, sneakers, boots, high heels, loafers"),
            "icon.face": ("portrait,looking at viewer,simple background,1girl,solo,masterpiece,best quality,amazing quality",
                          "full body,wide shot,multiple views,worst quality,bad quality,(monochrome),3d,(shiny skin:1.2),worst detail,text,logo,cropped,deformed,blurry,sketch,censor"),
            "newface.base": ("1girl, solo", ""), "blush.light": ("light blush", ""), "blush.strong": ("blush", ""),
            "scene.wait_home": ("indoors, at home", ""), "scene.help_arrive": ("indoors, visiting, casual clothes", ""),
            "scene.helping": ("helping each other, indoors", ""),
            "scene.circle_home": ("sitting in living room at home, chatting, holding cup", ""),
            "scene.circle_visit": ("sitting in living room, chatting, holding cup", ""),
            "scene.circle_table": ("sitting at table, restaurant, holding smartphone, casual outing", ""),
            "scene.circle_town": ("sitting at outdoors, town, holding smartphone, casual outing", ""),
            "scene.kitchen": ("cooking, kitchen, apron, stove, frying pan", ""),
            "scene.meal_wait": ("sitting, waiting, looking towards the kitchen", ""),
            "scene.guest_home": ("indoors, apartment, living room", ""),
            "scene.join_out": ("outdoors, walking together, smile", ""),
            "dine.seat": ("waiting in line, standing, shop entrance", ""),
            "dine.order": ("sitting at table, holding menu, reading menu", ""),
            "dine.food": ("sitting at table, chatting, glass of water", ""), "dine.eat": ("eating, food on table", ""),
            "trip.walk": ("walking together side by side, street, outdoors", ""),
            "trip.wait": ("waiting together at a train station platform", ""),
            "trip.ride": ("sitting side by side on a train, train interior, window", ""),
            "trip.stand": ("standing close together in a crowded train, holding straps, train interior", ""),
            "trip.bike": ("riding bicycles together, street, outdoors", ""),
            "trip.car": ("sitting in a car, passenger seat, car interior", ""),
            "trip.taxi": ("sitting in the back seat of a taxi, car interior", ""),
            "favor.move": ("moving day, cardboard boxes, carrying a box together, apartment", ""),
            "favor.clean": ("cleaning the room together, holding a cloth, tidying up, apron, indoors", ""),
            "favor.furniture": ("assembling furniture together, screwdriver, flat-pack parts on the floor, indoors", ""),
            "favor.pc": ("setting up a computer together, desk, looking at monitor, indoors", ""),
            "favor.carry": ("carrying luggage together, bags, indoors", ""),
            "game.speed": ("playing cards, table", ""), "game.poker_show": ("holding cards, showing cards", ""),
            "game.blackjack_dealer": ("holding cards, dealer", ""), "game.hanafuda": ("hanafuda, holding cards", ""),
            "game.doubt": ("playing cards", ""), "game.oldmaid": ("holding cards, joker card", ""),
            "game.face_surprised": ("surprised", ""), "game.face_smile": ("smile", ""),
            "taste.joy": ("eating, happy, smile", ""), "taste.flat": ("eating, calm expression", ""),
            "taste.ok": ("eating, relaxed", ""), "taste.touched": ("eating, awkward smile, gentle eyes", ""),
            "taste.polite": ("eating, forced smile", ""), "taste.honest": ("eating, wry smile", ""),
            "taste.scorn": ("eating, displeased, frown", ""),
            "outfit.apron": ("apron, casual clothes", ""), "outfit.pajamas": ("pajamas", ""),
            "outfit.default": ("casual clothes, knit sweater, long skirt", ""),
            "outfit.sample": ("{outfit}, black hair, straight hair, medium hair, black eyes, looking at viewer, expressionless, full body, contrapposto, simple background, 1girl, solo, masterpiece, best quality, amazing quality", ""),
            "outfit.sample_fill_top": ("plain grey t-shirt", ""), "outfit.sample_fill_bottom": ("plain black long pants", ""),
        }
        assert len(OLD_C) == 58
        for k, (pv, nv) in OLD_C.items():
            assert (defs[k]["pos"], defs[k]["neg"]) == (pv, nv), (k, defs.get(k))
            assert ('"%s"' % k) in src_all or k.split(".")[0] + "." in src_all, ("コードから使われていない定義", k)
        # 再発を防ぐ: core/ にタグらしい英語の文字列が無い (docstring 除外)。許可は絵でないものだけ
        import ast as _ast
        _allow = {   # (ファイル, 文): 理由
            ("comfy.py", "node %s (%s): %s %s"): "ComfyUI のエラー書式",
            ("comfy.py", "%s (node %s %s)"): "ComfyUI のエラー書式",
            ("debugdump.py", "ref: "): "診断出力の見出し", ("debugdump.py", "version: %s"): "診断出力の見出し",
            ("debugdump.py", "world: %s (%s)"): "診断出力の見出し", ("debugdump.py", "now: %s (%d)"): "診断出力の見出し",
            ("debugdump.py", "target: %s"): "診断出力の見出し", ("debugdump.py", "job "): "診断出力の見出し",
            ("debugdump.py", " void"): "診断出力の印",
            ("engine.py", "light blush"): "絵の中の頬の赤さを探す語彙 (出す文は blush.* の定義)",
            ("engine.py", "full-face blush"): "絵の中の頬の赤さを探す語彙 (出す文は blush.* の定義)",
            ("wardrobe.py", "navy blue"): "色の語彙表 (色語の検出と対。COLORS)",
            ("wardrobe.py", "light blue"): "色の語彙表 (色語の検出と対。COLORS)",
        }
        _bad = []
        for _f in sorted(os.listdir(core_dir)):
            if not _f.endswith(".py"):
                continue
            _tree = _ast.parse(open(os.path.join(core_dir, _f), encoding="utf-8").read())
            _docs = set()
            for _n in _ast.walk(_tree):
                if isinstance(_n, (_ast.Module, _ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)):
                    if _n.body and isinstance(_n.body[0], _ast.Expr) and isinstance(_n.body[0].value, _ast.Constant):
                        _docs.add(id(_n.body[0].value))
                # namedtuple の欄の名前 ("frm to hit" など. 盤のゲームの芯) は絵の文でない
                if isinstance(_n, _ast.Call) and getattr(_n.func, "id", getattr(_n.func, "attr", "")) == "namedtuple":
                    _docs.update(id(_a) for _a in _n.args)
            for _n in _ast.walk(_tree):
                if isinstance(_n, _ast.Constant) and isinstance(_n.value, str) and id(_n) not in _docs:
                    _v = _n.value
                    if " " in _v and re.fullmatch(r"[a-z0-9 ,\-_(){}%:.]+", _v) and re.search(r"[a-z]{3}", _v) \
                            and (_f, _v) not in _allow:
                        _bad.append((_f, _n.lineno, _v))
                # 1 語でも pos / neg / act_pos / outfit への直書きは絵の文 (席の位置 bottom / top は絵でない)
                _pairs = []
                if isinstance(_n, _ast.Dict):
                    _pairs = [(k.value, v) for k, v in zip(_n.keys, _n.values)
                              if isinstance(k, _ast.Constant) and k.value in ("pos", "neg", "outfit")]
                elif isinstance(_n, _ast.keyword) and _n.arg in ("pos", "neg", "act_pos", "outfit"):
                    _pairs = [(_n.arg, _n.value)]
                elif isinstance(_n, _ast.Assign):
                    _pairs = [(t.slice.value, _n.value) for t in _n.targets
                              if isinstance(t, _ast.Subscript) and isinstance(t.slice, _ast.Constant)
                              and t.slice.value in ("pos", "neg", "outfit")]
                for _a, _v in _pairs:
                    if isinstance(_v, _ast.Constant) and isinstance(_v.value, str) and _v.value \
                            and re.fullmatch(r"[a-z0-9 ,\-_(){}%:.]+", _v.value) \
                            and (_f, _v.value) not in {("games.py", "bottom"), ("games.py", "top")}:
                        _bad.append((_f, _v.lineno, _a + "=" + _v.value))
        assert not _bad, ("core/ に絵の文の直書きが残っている (定義へ移すこと)", _bad)
        # 部屋: 種類ごとに層が分かれ、キーと移す前の文。合わせた文は今までどおり音楽・香り・テレビの順
        app.bonds.set_stage(cid, "live")
        _amb = app.ambience
        _orig = (_amb.playing, _amb.scent, _amb.watching, _amb.prompt_on)
        _amb.playing = lambda t: True
        _amb.scent = lambda t: {"how": "aroma"}
        _amb.watching = lambda t: True
        _amb.prompt_on = lambda: True
        try:
            _rp = _amb.prompt_parts(char, {}, dt)
            assert [(p["src"], p["key"], p["pos"]) for p in _rp] == [
                ("部屋: 音楽", "room.music", OLD_C["room.music"][0]),
                ("部屋: アロマ", "room.aroma", OLD_C["room.aroma"][0]),
                ("部屋: テレビ", "room.tv", OLD_C["room.tv"][0])], _rp
            assert _amb.prompt_part(char, {}, dt)["pos"] == ", ".join(
                OLD_C[k][0] for k in ("room.music", "room.aroma", "room.tv"))
            for _p in _rp:
                assert (promptedit.resolve(app, _p, cid, None)[0] or {}).get("id") == _p["key"], _p
            _amb.prompt_on = lambda: False        # 設定で外せば出ない (効いてはいけない所)
            assert _amb.prompt_parts(char, {}, dt) == []
        finally:
            _amb.playing, _amb.scent, _amb.watching, _amb.prompt_on = _orig
        # 足元: 裸足と「靴を描かない」が別の層。スリッパでは出ず、脚に何かあれば靴の neg だけ、外では出ない
        _fp = app._feet_parts({"outing": False}, "full body, standing, white blouse")
        assert [(p["key"], p["pos"], p["neg"]) for p in _fp] == [
            ("feet.bare", "barefoot", ""), ("feet.no_shoes", "", OLD_C["feet.no_shoes"][1])], _fp
        assert [p["key"] for p in app._feet_parts({"outing": False}, "full body, white socks")] == ["feet.no_shoes"]
        assert app._feet_parts({"outing": False}, "full body, room slippers") == [{"src": "足元（家の中）", "pos": "", "neg": ""}]
        assert app._feet_parts({"outing": True}, "full body, standing") == []
        assert app._feet_parts({"outing": False}, "upper body, smile") == []
        for _p in _fp:
            assert (promptedit.resolve(app, _p, cid, None)[0] or {}).get("id") == _p["key"], _p
        # 顔アイコン: 設定が空なら定義、設定があればそちらが勝つ。定義を直すと次のアイコンに効く
        _icon_char = dict(char, pos="black hair", neg="lowres")
        app.save_settings({"images": {}})
        assert app.icon_prompt(_icon_char) == (engine.join_tags(["black hair", OLD_C["icon.face"][0]]),
                                               engine.join_tags(["lowres", OLD_C["icon.face"][1]]))
        app.save_settings({"images": {"icon_pos": "my icon", "icon_neg": "my neg"}})
        assert app.icon_prompt(_icon_char) == ("black hair, my icon", "lowres, my neg")
        app.save_settings({"images": {"icon_pos": "", "icon_neg": ""}})   # 空に戻せば定義が効く
        app.prompts.set("icon.face", "edited icon", "edited neg")
        assert app.icon_prompt(_icon_char) == ("black hair, edited icon", "lowres, edited neg")
        app.prompts.set("icon.face", OLD_C["icon.face"][0], OLD_C["icon.face"][1])
        # 服装のキー (okey): 生活の型の行は文を持たず、解決で定義の文になる。手で書いた服装が勝つ
        _rows = [r for tid, wp in (("freelance", None), ("office", None), ("service", "supermarket"), ("night", "convenience"))
                 for r in lifetype.build({"id": "t", "name": "t", "age": 22, "outfit_outing": "OUT",
                                          "life": {"type": tid, "off": [], "slot": 0, "workplace": wp, "chrono": 0, "seed": "t"}})]
        assert _rows and all(not r["outfit"] or r["outfit"] == "OUT" for r in _rows), _rows
        assert {r.get("okey") for r in _rows} == {None, "outfit.apron", "outfit.pajamas"}
        assert app._norm_scene({"activity": "cooking", "okey": "outfit.apron"}, char, "schedule")["outfit"] == OLD_C["outfit.apron"][0]
        assert app._norm_scene({"activity": "cooking", "okey": "outfit.apron", "outfit": "my clothes"}, char, "schedule")["outfit"] == "my clothes"
        assert app._norm_scene({"activity": "sleep", "outfit": "pajamas"}, char, "schedule")["outfit"] == "pajamas"   # 以前の行はそのまま
        # 反応のキー (味の受け止め): 層にキーが付き、定義を直すと効く。キーの無い反応は今までどおり
        _react = {"text": "x", "pos": "", "neg": "", "pkey": "taste.joy"}
        _pos4, _, _parts4 = app.build_prompt(char, st, dt, {"id": "_t", "name": "t", "pos": "", "neg": ""}, _react)
        _rp4 = [p for p in _parts4 if p["src"] == "反応"][0]
        assert _rp4["key"] == "taste.joy" and _rp4["pos"] == OLD_C["taste.joy"][0] and OLD_C["taste.joy"][0] in _pos4, _rp4
        assert (promptedit.resolve(app, _rp4, cid, None)[0] or {}).get("id") == "taste.joy"
        app.prompts.set("taste.joy", "edited taste", "")
        assert "edited taste" in app.build_prompt(char, st, dt, {"id": "_t", "name": "t", "pos": "", "neg": ""}, _react)[0]
        app.prompts.set("taste.joy", OLD_C["taste.joy"][0], "")
        # ゲームの層: キーを持ち、組み立てた文は移す前と同じ並び
        _gact = {"id": "_game", "name": "ゲーム", "pos": "game base", "neg": "",
                 "more": [{"src": "ゲーム: スピード", "key": "game.speed"}]}
        _pos5, _, _parts5 = app.build_prompt(char, st, dt, _gact, {"text": "x"})
        assert engine.join_tags(["game base", OLD_C["game.speed"][0]]) in _pos5 or \
            all(t in _pos5 for t in ("game base", "playing cards", "table")), _pos5
        assert [p for p in _parts5 if p["src"].startswith("ゲーム")][0]["key"] == "game.speed"
        # 移動・手伝いのキー表が全部定義にあり、文が移す前と同じ
        for _kind, _key in list(app.TRIP_KEYS.items()) + list(app.FAVOR_KEYS.items()):
            assert (defs[_key]["pos"], defs[_key]["neg"]) == OLD_C[_key], (_kind, _key)
        assert app.favor_key("unknown") == "scene.helping"
        print("部屋・足元・顔アイコン・服装・反応・ゲーム (A88 段 c): %d キーが移す前と 1 字も変わらない / "
              "core/ に直書きが無い / 定義を直すと効く・設定と手書きが勝つ: OK" % len(OLD_C))

        # 3. まとめて削除
        idir = store.dpath("images", cid)
        os.makedirs(idir, exist_ok=True)
        rels = []
        for i in range(3):
            rel = "%s/t%d.png" % (cid, i)
            open(store.dpath("images", cid, "t%d.png" % i), "wb").write(b"png")
            rels.append(rel)
            app.img_index.setdefault("k", []).append({"path": rel, "seed": i, "t": time.time()})
            e.setdefault("images", []).append({"path": rel, "seed": i, "pos": pos, "neg": neg, "t": time.time()})
        e["image"] = rels[2]
        app.save_log(cid)
        try:
            app.delete_images([rels[0], "a/settings.json"])
            raise AssertionError("消せないパスが通った")
        except ValueError:
            pass
        assert all(os.path.exists(store.dpath("images", *x.split("/"))) for x in rels), "断ったのに消えた"
        r = app.delete_images([rels[1], rels[2], rels[2]])
        assert r["deleted"] == 2
        assert os.path.exists(store.dpath("images", *rels[0].split("/")))
        assert not any(os.path.exists(store.dpath("images", *x.split("/"))) for x in rels[1:])
        assert [im["path"] for im in app.img_index["k"]] == [rels[0]]
        e3 = app.find_entry(cid, e["id"])
        assert [im["path"] for im in e3["images"]] == [rels[0]] and e3["image"] == rels[0], e3
        print("まとめて削除 (ファイル・索引・記録, 表示中の画像は残りへ. 不正なパスで何も消さない): OK")

        # 4. 試し描き
        if port:
            app.save_settings({"comfy": {"port": port, "ckpt": "mock.safetensors"}})
            files0 = sorted(os.listdir(store.dpath("images", cid)))
            idx0 = json.dumps(app.img_index, sort_keys=True)
            log0 = len(app.log(cid))
            jid = app.trial(cid, "1girl, trial", "lowres")["job"]
            for _ in range(200):
                j = app.job_view(jid)
                if j["status"] in ("done", "error"):
                    break
                time.sleep(0.1)
            assert j["status"] == "done" and j["image"] == "trial:" + jid, j
            assert sorted(os.listdir(store.dpath("images", cid))) == files0
            assert json.dumps(app.img_index, sort_keys=True) == idx0 and len(app.log(cid)) == log0
            assert app.trial_image(jid) and app.trial_image(jid)[0]
            try:
                app.trial(cid, "  ", "")
                raise AssertionError("空の Positive で描けてしまった")
            except ValueError:
                pass
            print("試し描き: 描けて, ファイル・索引・記録は増えない: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
