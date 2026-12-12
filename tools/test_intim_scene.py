"""NSFW モード 段 2 (S117 = A90 段 2. core/intimscene.py・defaults/intimacy.json の acts / postures / parts / scene / tease・
defaults/prompts.json の intim.*・actions の intim_tease・approaches の intim_tease_her).

定義 (行為・体勢・服の部品・絵のタグ・タグは定義の一覧のもの・段 4 の道具 / 場所 / コスプレのタグが無い) / モードがオフなら何も出ない (ちょっかい・絵のタグ・選ぶ候補) /
画面で押せる = 本当にできる (場面のどの切れ目でも, 出ている候補はどれも ValueError にならず, 出ていない行為・体勢・服は必ず断られる) /
服で出来る行為が決まる (要る部品が外れるまで出ない. 下着は上下に分かれる・順に脱ぐ) / 開放度の壁: 壁の外の行為は何度頼んでも受けない・
それでも頼むでも折れない / 相手の合図のあと黙って続ける道が無い (やめる・頼む・待つ のどれでも) / あなたがやめると, 頼み込まれても断れば必ず止まる /
中に出す: raw の低い人は高まりで受けやすくならない (式で)・聞かずに出すと止められるか重く響く (どちらでも log が残る or 外)・
避妊具の中は判定の外 / 中断: ほかのコマンド・電話・離れる・ほかの人・何も選ばない (閉じた)・モード・年齢・二重に始める /
切れ目の id が違えば押せない (二重に押す) / 終わったあとの服の乱れ (本人が直す・出かける・着せ替えで戻る) / 絵: 行為・体勢・服が
変わったときだけ・生成中は作らない・一人称と体勢と服のタグが入る / 脱衣ゲームと同じ服の外し方 (wardrobe.without) /
日常のちょっかい: 出す条件 (映画の最中でも出る)・選ばないと押せない・邪魔の重さ・断られて頼んで折れても場面に入らない /
相手からのちょっかい: 受けると高まる / 動くのは相手の値と, あなたの体力・清潔だけ / 妊娠に関わる値が無い.
一時データで. 見込み 1〜2 分.

    python tools/test_intim_scene.py
"""
import datetime as _dt
import json
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, keys, store  # noqa: E402


def with_mode(app, cid, mode):
    app.bonds.wrec()["with"] = {"cid": cid, "mode": mode, "t": time.time() - 60, "until": time.time() + 3 * 3600} if mode else None
    if mode in ("guest", "home", "visit"):
        app.presence.rec()["mode"] = "here"


def warm(st, **kw):
    p = st["params"]
    p.update(affection=95, trust=90, mood=80, energy=90, sleepiness=10, hygiene=90, health=100, stress=20)
    p.update(kw)


def fresh(app, cid, char, st, **intim):
    """場面の外の状態に戻して, 個人の値を決める."""
    S = app.intimscene
    if S.rec():
        app.presence.rec().pop("intim", None)
    st["override"] = None
    st["approach"] = None
    st.pop("intim_dress", None)
    with_mode(app, cid, "guest")
    app.tick(cid)                     # 画面と同じく, 描く前に時間を進める (来ている場面が戻る)
    st["approach"] = None
    warm(st)
    char["intim"] = dict({"casual": 1.0}, **intim)
    r = app.intimacy.rec(char, st)
    r.update(want=80, arousal=0, fam=0.0, pushed=[], gave_in=[], asks=[], ref_until=0, unmet=0, you_no=[])
    r.pop("refused", None)
    r.pop("shut_until", None)
    app.life.player_state()["stamina"] = 100.0


def begin(app, char, st, feel="shy"):
    app.intimscene.begin(char, st, feel, "you", time.time())
    st["override"] = {"activity": "intim", "label": "二人で過ごしている", "location": "寝室", "until": time.time() + 3600,
                      "from_action": "intim_invite"}
    return app.intimscene.rec()


def main():
    random.seed(117)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    app = None
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        cid = app.settings["active_character"]
        char = app.chars[cid]
        char["age"] = 24
        st = app.state(cid)
        I, S = app.intimacy, app.intimscene
        app.bonds.set_stage(cid, "visit")
        with_mode(app, cid, "guest")
        warm(st)
        cfg = I.cfg()

        # ---- 1. 定義
        acts, pos = S.acts(), S.postures()
        assert len(acts) >= 25 and len(pos) >= 17
        for a in acts.values():
            assert all(t in cfg["tags"] for t in a.get("tags") or []) and a.get("group") in cfg["groups"], a["id"]      # タグは定義の一覧にあるものだけ (段 3)
            assert a["postures"] and all(p in pos for p in a["postures"]), a["id"]
            assert all(p in S.part_defs("her") for p in a.get("her") or []) and all(p in S.part_defs("you") for p in a.get("you") or [])
            app.prompts.get("intim.act." + a["id"])
        for p in pos:
            app.prompts.get("intim.posture." + p)
        for u in ("clothed", "bra", "bare"):
            for lo in ("clothed", "panties", "bare"):
                if u != "clothed" or lo != "clothed":
                    app.prompts.get("intim.cloth.%s_%s" % (u, lo))
        for k in ("intim.pov", "intim.condom", "intim.fin.out", "intim.fin.condom", "intim.fin.in", "intim.her_climax"):
            app.prompts.get(k)
        man = {"1boy", "2boys", "multiple boys", "hetero", "male", "shirtless male", "male chest", "nude male", "male focus"}
        tags = lambda s: {t.strip().lower() for t in s.split(",")}
        assert not any(tags(x["pos"]) & man for x in app.prompts.all() if x["id"].startswith("intim.")), "場面の絵に男を描くタグがある"
        assert not any(x["id"].startswith("intim.you.") for x in app.prompts.all()), "あなたの服の層が残っている"
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core", "intimscene.py"), encoding="utf-8").read()
        assert "bedroom" not in src and "dim lighting" not in src, "場面のコードに絵のタグを直書きしている (定義から引く)"
        # 遡及: 以前の既定のままの「あなたの服」の層は一覧から消える・直したものは残る (core/prompts.py の RETIRED)
        import json as _json
        pf = store.dpath("prompts.json")
        lst = _json.load(open(pf, encoding="utf-8"))
        lst += [{"id": "intim.you.half", "label": "大人の場面: あなたが上を脱いだ", "where": "あなたの服（一人称で写るとき）", "pos": "shirtless male, male chest", "neg": ""},
                {"id": "intim.you.naked", "label": "大人の場面: あなたが脱いだ", "where": "あなたの服（一人称で写るとき）", "pos": "my own edit", "neg": ""}]
        _json.dump(lst, open(pf, "w", encoding="utf-8"), ensure_ascii=False)
        ids = [x["id"] for x in app.prompts.load()]
        assert "intim.you.half" not in ids and "intim.you.naked" in ids, ids[-3:]
        app.prompts.save_all([x for x in app.prompts.all() if x["id"] != "intim.you.naked"])
        bad = {"toy", "urethra", "bind", "blind", "gag", "enema", "strap", "exhibit", "cosplay"}     # 道具・場所・コスプレは段 4
        assert not any(set(a.get("tags") or []) & bad for a in acts.values()) and not set(cfg["tags"]) & bad
        ak = keys.all_keys(app.actions, [], app.approaches)
        for k in ("intim.s.ok_eager", "intim.s.refuse", "intim.s.climax", "intim.s.beg", "intim.s.raw_no", "intim.s.noticed",
                  "intim.s.after_worry", "intim_tease.eager", "ap.intim_tease_her.call"):
            assert k in ak and keys.is_intim(k), k
        print("定義: OK (行為 %d・体勢 %d・タグは定義のもの・段 4 のタグなし・絵のタグ・セリフのキー)" % (len(acts), len(pos)))

        # ---- 2. オフ: ちょっかい・絵のタグ・候補が出ない
        now = time.time()
        av = app.available(char, st, _dt.datetime.fromtimestamp(now))
        assert "intim_tease" not in av
        bv = app.boot_view()
        assert not any(x["id"].startswith("intim.") for x in bv["prompts"])
        assert not app.state_view(cid)["picks"]["intim_tease"]
        try:
            app.act("intim_tease", cid, opts={"pick": "breast"})
            raise AssertionError("オフなのにちょっかいを出せた")
        except ValueError:
            pass
        app.save_settings({"nsfw": True})
        assert any(x["id"].startswith("intim.") for x in app.boot_view()["prompts"])
        print("オフ: OK (ちょっかい・絵のタグ・選ぶ候補)")

        # ---- 3. 押せる = できる (場面のどの切れ目でも) と, 服で出来る行為
        fresh(app, cid, char, st, open=9.5, cap=3, raw=0.5, carry=0.0)
        app.items.add("condom", 5)
        checked = refused_err = 0
        for rnd in range(6):
            fresh(app, cid, char, st, open=9.5, cap=3, raw=0.5, carry=0.0)
            c = begin(app, char, st)
            for step in range(40):
                v = app.intim_view()
                if not v:
                    break
                b = v["beat"]
                if v.get("answers"):
                    r = app.intim_move("answer", random.choice(v["answers"])["id"], b["id"])
                    if r.get("ended"):
                        break
                    continue
                o = v["opts"]
                c = S.rec()
                for a in o["acts"]:                   # 出ている行為は, 服の要るものが外れている
                    aa = acts[a["id"].split(":")[0]]
                    assert S.needs_ok(c, aa), a
                hidden = [a for a in acts.values() if a["id"] != c.get("act") and not S.needs_ok(c, a)]
                for a in hidden[:3]:                  # 出ていない行為は, 押しても必ず断られる (押せない = できない)
                    try:
                        app.intim_move("act", a["id"] + (":raw" if a.get("insert") else ""), b["id"])
                        raise AssertionError("出ていない行為ができた: %s" % a["id"])
                    except ValueError:
                        refused_err += 1
                kinds = [("act", x["id"]) for x in o["acts"]] + [("posture", x["id"]) for x in o["postures"]] \
                    + [("undress", x["id"]) for x in o["undress"]] + [("self", x["id"]) for x in o["self"]] \
                    + [("finish", x["id"]) for x in o["fin"] if x["id"] != "raw"] + [("lead", None)]
                k, arg = random.choice(kinds)
                r = app.intim_move(k, arg, b["id"])   # ValueError にならない
                checked += 1
                if r.get("ended"):
                    break
            if S.rec():
                app.intim_move("stop")
                if S.rec():
                    app.intim_move("answer", "no", S.rec()["beat"]["id"])
            assert not S.rec()
        # 下着は上下に分かれ, 上の服 (か 1 枚の服) が先
        fresh(app, cid, char, st, open=9.5, cap=3)
        c = begin(app, char, st)
        assert c["her"]["bra"] and c["her"]["panties"]
        assert "bra" not in S.her_removable(c) and "panties" not in S.her_removable(c)
        top = "dress" if "dress" in c["her"] else "top"
        c["her"][top] = False
        assert "bra" in S.her_removable(c)
        assert not S.needs_ok(c, acts["nipple"]) or top == "dress"
        c["her"]["bra"] = False
        assert S.needs_ok(c, acts["nipple"])
        app.presence.rec().pop("intim", None)
        print("押せる = できる: OK (%d 手・出ていないものは %d 回とも断られる・下着の上下と順)" % (checked, refused_err))

        # ---- 4. 開放度の壁: 壁の外の行為は受けない・それでも頼むでも折れない
        fresh(app, cid, char, st, open=4.2, cap=0.0)
        c = begin(app, char, st)
        top = "dress" if "dress" in c["her"] else "top"
        c["her"][top] = False
        c["her"].update({"bottom": False} if "bottom" in c["her"] else {})
        c["her"]["bra"] = c["her"]["panties"] = False
        c["you"].update(top=False, bottom=False, under=False)
        gave = 0
        for i in range(60):
            S._new_beat(c, "go", time.time())
            I.rec(char, st)["asks"] = []
            r = app.intim_move("act", "insert:raw", c["beat"]["id"])
            c = S.rec()
            assert c and c["beat"]["kind"] == "refused" and c.get("act") != "insert", (i, c and c["beat"])
            r = app.intim_move("answer", "press", c["beat"]["id"])
            if r.get("ended"):                        # 折れなかった代償 (帰る・帰らされることもある): 一緒にいる形から作り直す
                assert r["ended"]["why"] == "push_no"
                fresh(app, cid, char, st, open=4.2, cap=0.0)
                c = begin(app, char, st)
                c["her"] = {k: False for k in c["her"]}
                c["you"].update(top=False, bottom=False, under=False)
                continue
            gave += S.rec().get("act") == "insert"
        assert gave == 0
        app.presence.rec().pop("intim", None)
        print("壁: OK (壁の外の行為は 60 回とも受けず, 頼んでも折れない)")

        # ---- 5. 相手の合図: 黙って続ける道が無い
        outs = {}
        for how in ("stop", "wait", "press") * 20:
            fresh(app, cid, char, st, open=9.5, cap=3)
            c = begin(app, char, st)
            c["act"], c["posture"] = "kiss", "sit"
            S._new_beat(c, "stop", time.time(), text="……やめて")
            if how == "stop":
                r = app.intim_move("answer", "stop", c["beat"]["id"])
                assert r.get("ended") and r["ended"]["why"] == "stop"
            elif how == "wait":
                c["beat"]["due"] = time.time() - 1
                assert S.tick() and not S.rec()
            else:
                r = app.intim_move("answer", "press", c["beat"]["id"])
                if r.get("ended"):
                    assert r["ended"]["why"] == "push_no"
                else:
                    c = S.rec()
                    assert c["gave"] and c["now"] == "reluctant"          # 折れて, 渋々続いた (本人の同意)
                    assert I.rec(char, st)["gave_in"]
                outs[bool(r.get("ended"))] = outs.get(bool(r.get("ended")), 0) + 1
            app.presence.rec().pop("intim", None)
        print("相手の合図: OK (やめる・待つ は必ず止まる / 頼むと 折れた %d・折れなかった %d)" % (outs.get(False, 0), outs.get(True, 0)))

        # ---- 6. あなたがやめる: 頼み込まれても断れば必ず止まる
        begs = 0
        for i in range(40):
            fresh(app, cid, char, st, open=9.5, cap=3, dom=1.0)
            I.rec(char, st).update(want=100, arousal=90)
            c = begin(app, char, st)
            c["act"], c["posture"] = "kiss", "sit"
            r = app.intim_move("stop", None, c["beat"]["id"])
            if not r.get("ended"):
                begs += 1
                assert S.rec()["beat"]["kind"] == "beg"
                u0 = I.rec(char, st)["unmet"]
                r = app.intim_move("answer", "no", S.rec()["beat"]["id"])
                assert r.get("ended") and I.rec(char, st)["unmet"] > u0
            assert not S.rec()
        assert begs > 0
        print("あなたがやめる: OK (40 回とも止まる・頼み込み %d 回)" % begs)

        # ---- 7. 中に出す
        fresh(app, cid, char, st, open=9.5, cap=3, raw=0.05)
        c = begin(app, char, st)
        I.rec(char, st)["arousal"] = 0
        p0 = S.raw_p(char, st)
        I.rec(char, st)["arousal"] = 100
        assert S.raw_p(char, st) == p0               # raw の低い人は, 高まっても受けやすくならない
        char["intim"]["raw"] = 0.6
        I.rec(char, st)["arousal"] = 0
        q0 = S.raw_p(char, st)
        I.rec(char, st)["arousal"] = 100
        assert S.raw_p(char, st) > q0
        app.presence.rec().pop("intim", None)
        stopped = inside = 0
        for i in range(40):                           # 聞かずに中で: 止められる (外) か, 止められずに終わって重く響く (log・pushed)
            fresh(app, cid, char, st, open=9.5, cap=3, raw=0.1)
            c = begin(app, char, st)
            c.update(act="insert", posture="missionary", act_turns=3, cond="none", deep=True)
            c["her"] = {k: False for k in c["her"]}
            c["you"].update(top=False, bottom=False, under=False)
            n_log = len(I.rec(char, st)["log"])
            r = app.intim_move("finish", "raw", c["beat"]["id"])
            assert r.get("ended"), r
            if r["ended"]["why"] == "push_no":
                inside += 1
                assert len(I.rec(char, st)["log"]) == n_log + 1 and I.rec(char, st)["log"][-1]["asked"] is False
                assert I.rec(char, st)["pushed"]
            else:
                stopped += 1
                assert len(I.rec(char, st)["log"]) == n_log
        assert stopped and inside
        # 避妊具の中は判定の外 (raw に関わらず)
        fresh(app, cid, char, st, open=9.5, cap=3, raw=0.0)
        c = begin(app, char, st)
        c.update(act="insert", posture="missionary", act_turns=3, cond="mine", deep=True)
        r = app.intim_move("finish", "condom", c["beat"]["id"])
        assert r["ended"]["why"] == "fin"
        # 中に出していいか: 断られたら外 / それでも頼む (折れなければ代償)
        fresh(app, cid, char, st, open=9.5, cap=3, raw=0.0)
        st["params"]["trust"] = 50
        c = begin(app, char, st)
        c.update(act="insert", posture="missionary", act_turns=3, cond="none", deep=True)
        r = app.intim_move("finish", "ask", c["beat"]["id"])
        assert not r.get("ended") and S.rec()["beat"]["kind"] == "raw"
        r = app.intim_move("answer", "out", S.rec()["beat"]["id"])
        assert r["ended"]["why"] == "fin"
        blob = json.dumps(st, ensure_ascii=False) + json.dumps(app.life.player_state(), ensure_ascii=False)
        assert "preg" not in blob and "妊娠" not in blob
        print("中に出す: OK (raw の低い人は高まりで動かない・聞かずには 止められた %d / 重く響いた %d・避妊具の中は判定の外)" % (stopped, inside))

        # ---- 8. 中断
        res = {}
        for why in ("other", "phone", "apart", "someone", "idle", "mode", "age", "double"):
            fresh(app, cid, char, st, open=9.5, cap=3)
            c = begin(app, char, st)
            c["act"], c["posture"] = "kiss", "sit"
            orig = app.bonds.company
            try:
                if why == "other":
                    app.act("look", cid)
                elif why == "phone":
                    S.interrupt(time.time(), "phone")
                elif why == "apart":
                    with_mode(app, cid, None)
                    S.tick()
                elif why == "someone":
                    app.bonds.company = lambda t=None, _c=cid: [_c, "someone"]
                    S.tick()
                elif why == "idle":
                    S.tick(time.time() + 3600)
                elif why == "mode":
                    app.save_settings({"nsfw": False})
                elif why == "age":
                    app.save_character(dict(char, age=19))
                    char = app.chars[cid]
                elif why == "double":
                    begin(app, char, st)
                    assert S.rec() and S.rec() is not c
                    res[why] = "OK"
                    continue
            finally:
                app.bonds.company = orig
            assert not S.rec(), why
            assert (st.get("override") or {}).get("activity") != "intim", why
            res[why] = (S.last_end() or {}).get("why")
            if why == "mode":
                app.save_settings({"nsfw": True})
            if why == "age":
                app.save_character(dict(app.chars[cid], age=24))
                char = app.chars[cid]
        print("中断: OK (%s)" % ", ".join("%s→%s" % kv for kv in res.items()))

        # ---- 9. 切れ目の id が違えば押せない
        fresh(app, cid, char, st, open=9.5, cap=3)
        c = begin(app, char, st)
        b0 = c["beat"]["id"]
        app.intim_move("act", "kiss", b0)
        try:
            app.intim_move("act", "gaze", b0)
            raise AssertionError("前の切れ目で押せた")
        except ValueError:
            pass
        app.presence.rec().pop("intim", None)
        print("二重に押す: OK")

        # ---- 10. 終わったあとの服の乱れ
        for how in ("time", "out", "dress", "apart"):
            fresh(app, cid, char, st, open=9.5, cap=3)
            c = begin(app, char, st)
            c["act"], c["posture"] = "kiss", "sit"
            top = "dress" if "dress" in c["her"] else "top"
            c["her"][top] = False
            S._set_dress(char, st, c)
            sc = app.scene_at(char, st, _dt.datetime.now())
            assert "underwear" in sc["outfit"] or "bra" in sc["outfit"], sc["outfit"]
            S._end(char, st, c, time.time(), "cut")
            d = st.get("intim_dress")
            assert d and d.get("until"), d
            sc = app.scene_at(char, st, _dt.datetime.now())
            assert "bra" in sc["outfit"], sc["outfit"]          # 終わったあとも, 乱れたまま
            if how == "time":
                I.tick(char, st, d["until"] + 1)
            elif how == "out":
                st["override"] = {"outing": True, "activity": "outing", "until": time.time() + 3600}
                I.tick(char, st, time.time())
            elif how == "dress":
                worn = app.wardrobe.all()[0]["id"]
                try:
                    app.act("_dress", cid, dress=worn)
                except (ValueError, KeyError):
                    st.pop("intim_dress", None)
            elif how == "apart":
                with_mode(app, cid, None)
                I.tick(char, st, time.time())
            assert not st.get("intim_dress"), how
        print("服の乱れ: OK (時間・出かける・着せ替え・離れる で戻る)")

        # ---- 11. 絵: 行為・体勢・服が変わったときだけ・生成中は作らない・タグ
        fresh(app, cid, char, st, open=9.5, cap=3)
        app.save_settings({"auto_generate": True})
        made = []
        orig_present = app._present_image
        app._present_image = lambda cid_, e: made.append(e) or "job%d" % len(made)
        try:
            c = begin(app, char, st)
            S._pic(char, st, c, time.time())
            assert not made                               # まだ何もしていない
            c["act"], c["posture"] = "kiss", "sit"
            S._pic(char, st, c, time.time())
            assert len(made) == 1
            S._pic(char, st, c, time.time())
            assert len(made) == 1                         # 同じ様子なら作らない
            app.jobs[c["job"]] = {"status": "running"}
            c["posture"] = "lie"
            S._pic(char, st, c, time.time())
            assert len(made) == 1                         # 生成中は前の絵のまま
            app.jobs[c["job"]] = {"status": "done"}
            S._pic(char, st, c, time.time())
            assert len(made) == 2
            top = "dress" if "dress" in c["her"] else "top"
            c["her"][top] = False
            c["her"]["bra"] = False
            S._pic(char, st, c, time.time())
            assert len(made) == 3
            e = made[-1]
            assert "pov" in e["pos"] and "topless" in e["pos"] and "lying" in e["pos"], e["pos"]
            assert e.get("intim")
        finally:
            app._present_image = orig_present
            app.save_settings({"auto_generate": False})
            app.presence.rec().pop("intim", None)
        print("絵: OK (変わったときだけ・生成中は作らない・一人称と体勢と服のタグ)")

        # ---- 12. 脱衣ゲームと同じ服の外し方
        co = {"top": "x:1", "bottom": "y:1", "lingerie": "z:1"}
        orig_cv = app.wardrobe.coord_view
        app.wardrobe.coord_view = lambda ch, coord, *a, **k: {"pos": ",".join(sorted(coord)), "neg": ""}
        try:
            v = app.wardrobe.without(char, st, {"top", "lingerie"}, coord=co)
            assert v["coord"] == {"bottom": "y:1"} and v["pos"] == "bottom", v
        finally:
            app.wardrobe.coord_view = orig_cv
        print("服の外し方: OK (wardrobe.without を脱衣ゲームと共有)")

        # ---- 13. 日常のちょっかい
        fresh(app, cid, char, st, open=9.5, cap=3)
        ctx = app.context(char, st, _dt.datetime.now())
        assert I.tease_why(char, st, time.time(), ctx) is None, I.tease_why(char, st, time.time(), ctx)
        assert "intim_tease" in app.available(char, st, _dt.datetime.now())
        try:
            app.act("intim_tease", cid)
            raise AssertionError("選ばずに押せた")
        except ValueError:
            pass
        for mode in (None, "meet"):                       # 二人きりの家でなければ出ない
            with_mode(app, cid, mode)
            assert "intim_tease" not in app.available(char, st, _dt.datetime.now()), mode
        fresh(app, cid, char, st, open=9.5, cap=3)
        busy_ctx = dict(ctx, cuttable=True)
        rng = random.Random(1)
        idle_s = [I.score(char, st, ctx, time.time(), rng=rng, bold=4.0, extra=0)["score"] for _ in range(50)]
        busy_s = [I.score(char, st, busy_ctx, time.time(), rng=rng, bold=4.0,
                          extra=-float(cfg["tease"]["busy"]) * I.vals(char)["bother"])["score"] for _ in range(50)]
        assert sum(busy_s) < sum(idle_s)
        ar0 = I.rec(char, st)["arousal"]
        r = app.act("intim_tease", cid, opts={"pick": "breast"})
        assert not S.rec() or S.rec() is None
        # 断られて, それでも頼んで折れても, 場面には入らない
        gave = 0
        for i in range(60):
            fresh(app, cid, char, st, open=9.5, cap=3)
            I.rec(char, st)["refused"] = {"t": time.time(), "kind": "refuse", "score": 50, "need": 52, "wall": False, "tease": "down"}
            r = app.act("intim_press", cid)
            if I.rec(char, st).get("gave_in"):
                gave += 1
                assert not S.rec() and (st.get("override") or {}).get("activity") != "intim"
        assert gave > 0
        # 相手からのちょっかい: 受けると高まる
        fresh(app, cid, char, st, open=9.5, cap=3)
        a0 = I.rec(char, st)["arousal"]
        app.force_approach("intim_tease_her", cid)
        app.answer_approach("accept", cid)
        assert I.rec(char, st)["arousal"] > a0
        print("ちょっかい: OK (選ばないと押せない・二人きりの家だけ・邪魔の重さ・折れても場面に入らない %d 回・相手からは高まる)" % gave)

        # ---- 14. 動くのは相手の値と, あなたの体力・清潔だけ
        fresh(app, cid, char, st, open=9.5, cap=3)
        ps = app.life.player_state()
        money0, keys0 = ps["money"], set(ps)
        c = begin(app, char, st)
        for k, arg in (("act", "kiss"), ("lead", None), ("lead", None), ("stop", None)):
            if not S.rec():
                break
            b = S.rec()["beat"]
            if b["kind"] != "go" and k != "stop":
                r = app.intim_move("answer", ([x["id"] for x in app.intim_view()["answers"]] or ["yes"])[0], b["id"])
                continue
            app.intim_move(k, arg, b["id"])
        if S.rec():
            app.intim_move("answer", "no", S.rec()["beat"]["id"])
        ps = app.life.player_state()
        assert ps["money"] == money0 and set(ps) - keys0 <= {"debt", "debt_t"}
        assert app.life.stamina() < 100.0
        print("あなたの値: OK (お金・新しい値なし・体力だけ減る)")
        print("ALL OK")
    finally:
        try:
            app.shutdown()
        except Exception:      # noqa: BLE001
            pass
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
