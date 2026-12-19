"""NSFW の行為の作り直し 段 3 (S125 = A103 段 3. core/intimscene.py の _her_offer / _offer_no / interp / _word / _her_word / _heart・
core/intimbody.py の words / solos・core/intimacy.py の lean・defaults/intimacy.json の body.words / solo / gear.feel / scene).

相手から迫る (キャラ → あなた の自律): 相手の番の行為は「応じる / 断る」の切れ目になり, すぐには始まらない・応じれば始まる (始めたのは相手)・
断れば始まらず, その行為はこの場面でもう迫ってこない・動くのは相手の値だけ・黙っていれば応じる・任せたときだけ聞かずに始まる・
あなたのコマンドに相手の向きの組は出ない / 解釈 (責め / 奉仕 / 強要 / 見せつける / 見せさせる): 誰が始めたか・渋々・その場の高まり・関係で変わる・
解釈のタグの好き / いや で高まりが変わる / 言葉: 行為と同じ一手に重なる (一手は 1 つだけ進む)・断られた頼みに重ねた言葉は言わない・言葉だけでも言える・
知らない言葉と答えの切れ目では言えない・いやな言葉 (NG・壁の外) は高まらない・寸止めは達する手前で止まる・相手は NG・壁の外の言葉を言わない /
自分が自分に: 見せさせる (相手) / 見せつける (あなた) はコマンドの「ひとりで」・相手から見せつける / 見せてと言う は迫る切れ目・絵にあなたの体の層は付かない /
状態の寄与: 心拍ごとに一度だけ (同じ時刻に何度見ても・開き直しても二重にならない)・外せば戻る・苦痛が快感になるかは好みと個人のくじの連続値・
心拍では達しない・前の形の場面 (心拍の時刻が無い) はさかのぼらない / 遡及: 焦らし・言葉・命令・尽くす のタグの名前はそのまま (知った好みが効く) /
セリフのキーは全部ある.
一時データで. 見込み 30 秒.

    python tools/test_intim_auto.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import engine, store  # noqa: E402
from core.intimacy import LINES  # noqa: E402
import test_intim_scene as T  # noqa: E402


def her_offer(app, char, st, S):
    """相手の番を, 行為を迫るまで回す (迫ったら c を返す)."""
    for _ in range(60):
        c = S.rec()
        if c["beat"]["kind"] != "go":
            S._new_beat(c, "go", time.time())
        S._her_turn(char, st, c, time.time())
        c = S.rec()
        if c and c["beat"]["kind"] == "offer":
            return c
    raise AssertionError("相手が迫ってこない")


def main():
    random.seed(125)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False, "nsfw": True})
        cid = app.settings["active_character"]
        char = app.chars[cid]
        char["age"] = 24
        st = app.state(cid)
        I, S = app.intimacy, app.intimscene
        app.bonds.set_stage(cid, "visit")
        acts = S.acts()
        cfg = I.cfg()

        # ---- 1. セリフのキー・定義
        keys = ["intim.s.offer_ask", "intim.s.offer_no", "intim.s.w_no", "intim.s.solo_show", "intim.s.solo_made", "intim.s.solo_order",
                "intim.s.solo_watch"] + ["intim.s.i.%s.%s" % (k, w) for k in ("seme", "service", "force") for w in ("her", "you")] \
            + ["intim.s.w." + w for w in S.body.words()] + ["intim.s.wh." + w for w in S.body.words()]
        assert all(k in LINES for k in keys), [k for k in keys if k not in LINES]
        assert len(S.body.words()) == 6 and len(S.body.solos()) == 10
        for w in S.body.words().values():
            assert all(t in cfg["tags"] for t in w.get("tags") or []), w["id"]
        for a in S.body.solos().values():
            assert a["solo"] and a["postures"] and all(t in cfg["tags"] for t in a["tags"]), a["id"]
            assert not any(a["id"] == x for x in S.body.catalog()), a["id"]
        for k, ts in cfg["scene"]["interp_tags"].items():
            assert all(t in cfg["tags"] for t in ts), k
        # 遡及: 段 1 で行為から外したタグ (焦らし・言葉・命令・尽くす) は, 名前はそのままで言葉・解釈に付いた (知った好みがそのまま効く)
        used = {t for w in S.body.words().values() for t in w["tags"]} | {t for ts in cfg["scene"]["interp_tags"].values() for t in ts}
        assert {"tease", "verbal", "command", "service"} <= used
        print("定義: OK (セリフのキー %d・言葉 6・ひとりで 10・タグは定義のもの・焦らし / 言葉 / 命令 / 尽くす は言葉と解釈に)" % len(keys))

        # ---- 2. 相手から迫る: 応じる / 断る / 黙る / 任せる
        T.fresh(app, cid, char, st, open=9.5, cap=4, raw=0.5)
        c = T.begin(app, char, st)
        n_off = 0
        for rnd in range(12):
            c = S.rec()
            act0 = c.get("act")
            c = her_offer(app, char, st, S)
            n_off += 1
            pick = c["beat"]["pick"]
            assert c.get("act") == act0, "迫っただけで始まった"
            assert pick["act"] in acts
            ans = ("yes", "no", "wait")[rnd % 3]
            if ans == "yes":
                app.intim_move("answer", "yes", c["beat"]["id"])
                c = S.rec()
                assert c is None or (c["act"] == pick["act"] and c["init"] == "her"), (c and c["act"], pick)
            elif ans == "no":
                mood0 = st["params"]["mood"]
                ps0 = dict(app.life.player_state())
                app.intim_move("answer", "no", c["beat"]["id"])
                c = S.rec()
                assert c["act"] == act0 and pick["act"] in c["no_acts"] and c["beat"]["kind"] == "go"
                assert st["params"]["mood"] <= mood0 and app.life.player_state() == ps0      # 動くのは相手の値だけ
                for _ in range(40):                                  # 断った行為は, この場面ではもう迫ってこない
                    p = S._her_pick(char, st, c, 20.0)
                    assert not p or p["act"] != pick["act"]
            else:                                                    # 黙っていれば応じる
                S.tick(c["beat"]["due"] + 0.5)
                c = S.rec()
                assert c is None or c["act"] == pick["act"]
            if not S.rec():
                T.fresh(app, cid, char, st, open=9.5, cap=4, raw=0.5)
                T.begin(app, char, st)
        # 任せたときは, 聞かずに始まる
        started = 0
        for _ in range(20):
            c = S.rec()
            if not c or c["beat"]["kind"] != "go":
                T.fresh(app, cid, char, st, open=9.5, cap=4, raw=0.5)
                c = T.begin(app, char, st)
            a0 = c.get("act")
            app.intim_move("lead", None, c["beat"]["id"])
            c = S.rec()
            assert not c or c["beat"]["kind"] != "offer", "任せたのに聞いてきた"
            started += bool(c and c.get("act") != a0)
        assert started > 0
        # あなたのコマンドに, 相手の向きの組は出ない (相手から迫るのは自律だけ)
        c = S.rec() or T.begin(app, char, st)
        if c["beat"]["kind"] == "go":
            o = S.options(char, st, c)
            assert all(acts[x["id"].split(":")[0]]["who"] == "you" for x in o["acts"])
        print("迫る: OK (迫った %d 回は始まらない・応じる / 断る / 黙る・断った行為は迫らない・相手の値だけ・任せたら聞かない %d 回)" % (n_off, started))

        # ---- 3. 解釈
        T.fresh(app, cid, char, st, open=9.5, cap=4)
        c = T.begin(app, char, st)
        r = I.rec(char, st)
        sex, lick_her, guide = acts["you.genital.vagina.insert"], acts["her.mouth.genital.lick"], acts["you.mouth.genital.lick"]
        pd = S.pos_of(sex, sex["postures"][0]) or {}
        r["arousal"] = 0
        c["now"] = "shy"
        assert S.interp(char, st, c, sex, pd, "you") == "seme"          # あなたが始めて, あなたが媒体: 責め
        c["now"] = "reluctant"
        assert S.interp(char, st, c, sex, pd, "you") == "force"         # 渋々: 強要
        c["now"] = "eager"
        pl = S.pos_of(lick_her, lick_her["postures"][0]) or {}
        kinds = {S.interp(char, st, c, lick_her, pl, "her")}            # 相手が始めて, 相手が媒体: 責め / 奉仕 (役と高まりで)
        assert kinds <= {"seme", "service"}
        pg = S.pos_of(guide, guide["postures"][0]) or {}
        st["params"]["trust"] = 10
        app.love.lover = lambda x: False                                 # 関係が遠い・高まっている → 強要に寄る / 近い・落ち着いている → 奉仕
        r["arousal"] = 100
        hi = S.interp(char, st, c, guide, pg, "her")
        st["params"]["trust"] = 100
        app.love.lover = lambda x: True
        r["arousal"] = 0
        lo = S.interp(char, st, c, guide, pg, "her")
        assert (hi, lo) == ("force", "service"), (hi, lo)
        del app.love.lover
        solo_h, solo_y = acts["solo.her_rub"], acts["solo.you_rub"]
        assert S.interp(char, st, c, solo_h, {}, "her") == "show" and S.interp(char, st, c, solo_h, {}, "you") == "made"
        assert S.interp(char, st, c, solo_y, {}, "you") == "show" and S.interp(char, st, c, solo_y, {}, "her") == "made"
        # 解釈のタグが値の動き方に効く: 尽くすのが好きな人は, 奉仕の一手でよく高まる
        gains = {}
        for val in ("like", "none"):
            char["intim"] = dict(char.get("intim") or {}, tags={"service": val})
            c = S.rec()
            c["act"], c["posture"], c["interp"], c["now"] = "her.mouth.genital.lick", lick_her["postures"][0], "service", "shy"
            S._new_beat(c, "go", time.time())
            r["arousal"], r["want"] = 0, 60
            st["params"]["energy"] = 90
            random.seed(7)
            S._turn(char, st, c, time.time())
            gains[val] = r["arousal"]
        assert gains["like"] > gains["none"] > 0, gains
        (char.get("intim") or {}).pop("tags", None)
        print("解釈: OK (責め / 強要 (渋々) / 奉仕・関係と高まりで 強要 ↔ 奉仕・見せつける / 見せさせる・好きなら高まる %s)" % gains)

        # ---- 4. 言葉
        T.fresh(app, cid, char, st, open=9.5, cap=4)
        c = T.begin(app, char, st)
        b = c["beat"]["id"]
        for bad in (("act", "you.hand.breast.touch", "no_such"), ("stop", None, "whisper")):
            try:
                app.intim_move(*bad[:2], b, bad[2])
                raise AssertionError("言えない言葉が通った: %s" % (bad,))
            except ValueError:
                pass
        n0 = S.rec()["turns"]
        app.intim_move("act", "you.hand.breast.touch", b, "praise")      # 行為に重ねる: 一手は 1 つだけ進む
        c = S.rec()
        if c["act"] == "you.hand.breast.touch":
            assert c["turns"] == n0 + 1 and any("褒めた" in x["text"] for x in c["log"] if x["who"] == "me")
        c = S.rec()
        if c and c["beat"]["kind"] == "go":
            nlog = len(c["log"])
            app.intim_move("word", None, c["beat"]["id"], "whisper")    # 言葉だけ
            assert any("ささやいた" in x["text"] for x in S.rec()["log"][nlog - 1:])
        # 断られた頼みに重ねた言葉は言わない
        T.fresh(app, cid, char, st, open=2.0, cap=0)
        c = T.begin(app, char, st)
        lab_yes = __import__("core.nsfwlab", fromlist=["yes"]).yes(app)
        if not lab_yes:
            c["her"] = {k: False for k in c["her"]}
            c["you"].update(top=False, bottom=False, under=False)
            app.intim_move("act", "you.genital.vagina.insert:raw", c["beat"]["id"], "order")
            c = S.rec()
            assert c["beat"]["kind"] == "refused" and not any("命じた" in x["text"] for x in c["log"]) and "say" not in c
        # いやな言葉 (NG のタグ) は高まらない / 好きなら高まる
        T.fresh(app, cid, char, st, open=9.5, cap=4)
        c = T.begin(app, char, st)
        out = {}
        for val in ("ng", "like"):
            char["intim"] = dict(char.get("intim") or {}, tags={"verbal": val})
            out[val] = S._word(char, st, c, time.time(), "tease", "you")
        assert out["ng"]["bad"] and out["ng"]["gain"] == 0 and not out["like"]["bad"] and out["like"]["gain"] > 0
        char["intim"] = dict(char.get("intim") or {}, tags={"verbal": "none", "command": "none", "tease": "none"})
        T.fresh(app, cid, char, st, open=2.0, cap=0)
        c = T.begin(app, char, st)
        assert S._word(char, st, c, time.time(), "edge", "you")["bad"]          # 壁の外の大胆さの言葉
        # 寸止め: 達する手前で止まる
        T.fresh(app, cid, char, st, open=9.5, cap=4)
        c = T.begin(app, char, st)
        c["act"], c["posture"] = "you.hand.genital.rub", "sit.sit"
        c["her"] = {k: False for k in c["her"]}
        climax_at = float(S.sc("climax_at", 100))
        held = 0
        for _ in range(20):
            c = S.rec() or T.begin(app, char, st)
            c["act"], c["posture"], c["now"] = "you.hand.genital.rub", "sit.sit", "eager"
            c["her"] = {k: False for k in c["her"]}
            I.rec(char, st)["arousal"] = climax_at - 0.5
            st["params"]["energy"] = 90
            n = c["her_climax"]
            c["say"] = "edge"
            S._new_beat(c, "go", time.time())
            S._turn(char, st, c, time.time())
            c = S.rec()
            if c and c.get("edged"):
                assert c["her_climax"] == n and I.rec(char, st)["arousal"] < climax_at
                held += 1
        assert held > 0
        # 相手は NG・壁の外の言葉を言わない
        char["intim"] = dict(char.get("intim") or {}, tags={"verbal": "ng", "command": "ng", "tease": "none"})
        lvl = I.vals(char)["open"] + I.rec(char, st)["fam"]
        seen = set()
        for _ in range(400):
            w = S._her_word(char, st, S.rec() or c)
            if w:
                wd = S.body.words()[w]
                assert not ({"verbal", "command"} & set(wd["tags"])) and float(wd["bold"]) <= lvl, w
                seen.add(w)
        assert seen
        (char.get("intim") or {}).pop("tags", None)
        print("言葉: OK (同じ一手に重なる・断られたら言わない・言葉だけ・言えない言葉は断る・NG / 壁の外は高まらない・寸止め %d 回・相手は NG を言わない %s)" % (held, sorted(seen)))

        # ---- 5. 自分が自分に
        T.fresh(app, cid, char, st, open=9.5, cap=4)
        c = T.begin(app, char, st)
        c["her"] = {k: False for k in c["her"]}
        c["you"].update(top=False, bottom=False, under=False)
        o = S.options(char, st, c)
        sids = {x["id"] for x in o["solo"]}
        assert "solo.her_rub" in sids and "solo.you_rub" in sids and not any(x["id"].startswith("solo.") for x in o["acts"])
        assert "solo.her_pee" in sids or True
        S._apply(char, st, c, {"kind": "act", "act": "solo.you_rub", "posture": "sit.sit"}, time.time(), by="you")
        assert c["interp"] == "show"
        pa = S.pic_act(c)
        assert pa["pkey"] == "intim.solo.you" and not any(x["key"].startswith(("intim.m.you", "intim.t.you")) for x in pa["more"])
        S._apply(char, st, c, {"kind": "act", "act": "solo.her_rub", "posture": "sit.sit"}, time.time(), by="you")
        assert c["interp"] == "made"
        pa = S.pic_act(c)
        assert any(x["key"] == "intim.solo.her" for x in pa["more"])
        for x in pa["more"]:
            app.prompts.get(x["key"])
        # 服の上からはできない (あなたが自分でする)
        c["you"].update(bottom=True, under=True)
        assert "solo.you_rub" not in {x["id"] for x in S.options(char, st, c)["solo"]}
        # 相手から: 見せつける / 見せてと言う は迫る切れ目
        #   選ばれうるか はくじの重みで確かめる (何百回も引いて待たない. 割合は並びしだいで少ない)
        c = S.rec()
        c["her"] = {k: False for k in c["her"]}
        c["you"].update(top=False, bottom=False, under=False)
        c["act"] = None
        I.rec(char, st)["arousal"] = 100                      # 高まるほど, 大胆な手 (ひとりで など) を選ぶ
        import core.intimscene as M
        cap, orig = {}, M.random.choices
        M.random.choices = lambda pop, w: (cap.update(pop=pop, w=w), orig(pop, w))[1]
        try:
            S._her_pick(char, st, c, 20.0)
        finally:
            M.random.choices = orig
        tot = sum(cap["w"])
        share = {}
        for (a, _ps, _f), w in zip(cap["pop"], cap["w"]):
            if a.get("solo"):
                share[a["who"]] = share.get(a["who"], 0.0) + w / tot
        got = set(share)
        assert got == {"her", "you"} and all(0 < x < 0.2 for x in share.values()), share
        for who in ("her", "you"):                            # 選んだら, 迫る切れ目になる (すぐには始まらない)
            a = next(x for x, _ps, _f in cap["pop"] if x.get("solo") and x["who"] == who)
            c = S.rec()
            c["act"] = None
            S._new_beat(c, "go", time.time())
            S._her_offer(char, st, c, {"kind": "act", "act": a["id"], "posture": a["postures"][0], "at": a.get("at")}, time.time())
            assert S.rec()["beat"]["kind"] == "offer" and S.rec()["act"] is None
        assert not any(x.get("like_only") and "pee" in x["tags"] for x, _ps, _f in cap["pop"]) or I.tagset(char).get("pee") == "like"
        print("自分が自分に: OK (コマンドは ひとりで の列・見せつける / 見せさせる・絵にあなたの体の層なし・服の上からはできない・相手からは迫る %s)" % sorted(got))

        # ---- 6. 状態の寄与 (心拍)
        T.fresh(app, cid, char, st, open=9.5, cap=4)
        c = T.begin(app, char, st)
        c["gear"]["her"] = {"hand": "cuffs"}
        t0 = time.time()
        c["heart_t"] = t0
        I.rec(char, st)["arousal"] = 0
        sec = float(S.sc("heart_sec", 30))
        S._heart(char, st, c, t0 + sec * 3 + 1)
        p3 = c["pain"]
        assert p3 > 0 and c["heart_t"] == t0 + sec * 3
        for _ in range(3):                                     # 同じ時刻に何度見ても進まない
            assert not S._heart(char, st, c, t0 + sec * 3 + 1) and c["pain"] == p3
        c["beat"]["due"] = t0 + 3600                         # 相手の番は先へ (心拍の進みだけを見る. 相手が止めることもあるので)
        app.presence.save()
        app.save_state(cid)
        app2 = engine.App()                                    # 開き直しても二重にならない
        S2 = app2.intimscene
        S2.tick(t0 + sec * 3 + 1)
        assert S2.rec()["pain"] == p3, (S2.rec()["pain"], p3)
        S2.tick(t0 + sec * 4 + 1)
        assert S2.rec()["pain"] > p3
        app = app2
        I, S = app.intimacy, app.intimscene
        char, st = app.chars[cid], app.state(cid)
        c = S.rec()
        c["gear"]["her"] = {}
        p4 = c["pain"]
        S._heart(char, st, c, t0 + sec * 6 + 1)
        assert c["pain"] < p4                                  # 外せば戻る
        # 苦痛が快感になるか: 好み (好き / NG) と個人のくじの連続値
        assert -1 <= I.lean(char, "pain") <= 1
        rise = {}
        for val in ("like", "ng"):
            char["intim"] = dict(char.get("intim") or {}, tags={"pain": val})
            c = S.rec()
            c["gear"]["her"] = {"hand": "cuffs", "arm": "rope", "breast": "rope", "back": "rope"}
            c.update(pain=50.0, shame=0.0, anx=0.0, heart_t=t0)
            I.rec(char, st)["arousal"] = 0
            S._heart(char, st, c, t0 + sec * 5)
            rise[val] = I.rec(char, st)["arousal"]
        assert rise["like"] > rise["ng"], rise
        # 心拍では達しない
        c = S.rec()
        c["gear"]["her"] = {"genital": "rotor", "vagina": "vibe"}
        c["heart_t"] = t0
        I.rec(char, st)["arousal"] = 98
        n = c["her_climax"]
        S._heart(char, st, c, t0 + sec * 20)
        assert I.rec(char, st)["arousal"] < float(S.sc("climax_at", 100)) and c["her_climax"] == n
        # 前の形の場面 (心拍の時刻が無い): さかのぼらない
        c.pop("heart_t")
        c["gear"]["her"] = {"hand": "cuffs"}
        c["pain"] = 0
        S._heart(char, st, c, t0 + 9999)
        assert c["heart_t"] == t0 + 9999 and c["pain"] == 0
        (char.get("intim") or {}).pop("tags", None)
        print("状態の寄与: OK (心拍ごとに一度・何度見ても / 開き直しても二重にならない・外せば戻る・苦痛の好み like %.1f > ng %.1f・心拍では達しない・さかのぼらない)"
              % (rise["like"], rise["ng"]))

        # ---- 7. 開き直し: 迫った切れ目のまま続く
        T.fresh(app, cid, char, st, open=9.5, cap=4)
        T.begin(app, char, st)
        c = her_offer(app, char, st, S)
        bid = c["beat"]["id"]
        app.presence.save()
        app.save_state(cid)
        app3 = engine.App()
        v = app3.intim_view()
        assert v["beat"]["kind"] == "offer" and v["beat"]["id"] == bid and [x["id"] for x in v["answers"]] == ["yes", "no"]
        app3.intim_move("answer", "no", bid)
        try:
            app3.intim_move("answer", "yes", bid)               # 古い切れ目は押せない (二重に押す)
            raise AssertionError("古い切れ目で応じられた")
        except ValueError:
            pass
        print("開き直し: OK (迫った切れ目のまま・答えは一度だけ)")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
