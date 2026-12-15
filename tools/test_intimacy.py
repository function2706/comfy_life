"""NSFW モード 段 1 (S101 = A90 段 1. core/intimacy.py・defaults/intimacy.json・actions の intim_invite / intim_press・
approaches の intim_*).

モードがオフなら何も出ない (コマンド・働きかけ・行動と品の一覧・セリフのキー・買うものリスト・値も作らない) /
年齢 19・空・20 の境目 / 出す条件の総当たり (一緒にいる形 × 体調 × ほかの人) と「画面で押せる = 本当にできる」/
開放度の壁 (open + fam が届かなければ, どの点でも受けない) / 慣れ fam は cap を超えない (何十回でも)・下がる道がある /
それでも頼む: 折れるのは壁の内側・angry でない・点が近いときだけ. 窓の外では押せない / 折れなかった代償で動くのは相手の値だけ /
相手から誘う → 断る → 頼み込まれても断れば必ず止まる (場面は始まらない) / 受けたら場面 (段 2 の core/intimscene.py) →
途中でやめる・過ごし終える (体力・清潔・避妊具) / 途中でモードを切る・年齢を変えると場面が終わる / 妊娠に関わる値がどこにも無い /
連絡を絶つと返信が止まる / 個人の値の散らばり (性格の違いより個人で大きく散る・誘わない人も毎日の人もいる).
一時データで. 見込み 1 分ほど.

    python tools/test_intimacy.py
"""
import os
import random
import shutil
import statistics
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, items as items_mod, keys, regard, store  # noqa: E402

DAY = 86400


def with_mode(app, cid, mode):
    app.bonds.wrec()["with"] = {"cid": cid, "mode": mode, "t": time.time() - 60, "until": time.time() + 3 * 3600} if mode else None
    if mode in ("guest", "home", "visit"):
        app.presence.rec()["mode"] = "here"          # 外で会う形を試したあとの「外出」を, 家に戻す


def warm(st, **kw):
    p = st["params"]
    p.update(affection=95, trust=90, mood=80, energy=80, sleepiness=10, hygiene=90, health=100, stress=20)
    p.update(kw)


SEX = "you.genital.vagina.insert"      # 行為の id (〈媒体〉で〈部位〉を〈型〉. S123)


def play_to_condom(app, limit=80):
    """場面を, 脱ぐ → 避妊具を着けて入れる → 避妊具の中で終える まで進める (断られたら頼むのをやめて, ほかの手から). 終わりの結果."""
    S = app.intimscene
    for _ in range(limit):
        v = app.intim_view()
        if not v:
            return S.last_end()
        b = v["beat"]
        if v.get("answers"):
            ids = [x["id"] for x in v["answers"]]
            ans = "drop" if "drop" in ids else "yes" if "yes" in ids else "out" if "out" in ids else ids[0]
            r = app.intim_move("answer", ans, b["id"])
        else:
            o = v["opts"]
            c = S.rec()
            if [x for x in o["fin"] if x["id"] == "condom"]:
                r = app.intim_move("finish", "condom", b["id"])
            elif c.get("act") == SEX:
                rr = app.intimacy.rec(app.chars[c["cid"]], app.state(c["cid"]))
                rr["arousal"] = min(rr["arousal"], 50.0)                  # 確かめたいのはあなたが終えるところ (相手が先に達して終えたがらないように)
                r = app.intim_move("word", None, b["id"], "whisper")     # 終えられるまで, ささやきながら続ける (任せると相手が別の行為へ移ることがある. S125)
            elif o["self"]:
                r = app.intim_move("self", o["self"][0]["id"], b["id"])
            elif [x for x in o["acts"] if x["id"] == SEX + ":cond"]:
                r = app.intim_move("act", SEX + ":cond", b["id"])
            elif o["undress"]:
                r = app.intim_move("undress", o["undress"][0]["id"], b["id"])
            else:
                r = app.intim_move("lead", None, b["id"])
        if r.get("ended"):
            return r["ended"]
    return None


def main():
    random.seed(90)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        cid = app.settings["active_character"]
        char = app.chars[cid]
        char["age"] = 24
        st = app.state(cid)
        I = app.intimacy
        A = {a["id"]: a for a in app.actions}
        now = time.time()
        app.bonds.set_stage(cid, "visit")
        with_mode(app, cid, "guest")
        warm(st)

        # ---- 1. 定義・セリフのキー
        assert A["intim_invite"]["intim"] == "invite" and A["intim_press"]["intim"] == "press"
        assert A["intim_invite"].get("generate") is False and A["intim_press"].get("generate") is False     # 段 1 は絵を作らない
        for k in ("eager", "shy", "reluctant", "invited", "refuse", "angry"):
            assert k in keys.line_keys(A["intim_invite"]["reactions"]), k
        aps = [a for a in app.approaches if a.get("intim")]
        assert {a["id"] for a in aps} == {"intim_ask", "intim_beg", "intim_hint", "intim_hint_night", "intim_msg", "intim_tease_her",
                                         "intim_morning_glow", "intim_morning_quiet", "intim_morning_awkward", "intim_heard"}     # 段 4: 翌朝・噂
        assert all(a.get("generate") is False for a in aps if not a.get("apart"))
        ak = keys.all_keys(app.actions, [], app.approaches)
        for k in ("intim_invite.eager", "intim_press.no", "ap.intim_ask.call", "intim.after_glow", "intim.declined_final"):
            assert k in ak and keys.is_intim(k), k
        assert not keys.is_intim("kiss.eager") and not keys.is_intim("ap.fond_kiss.call")
        for s in ("intim_yes", "intim_no", "intim_pushed", "intim_cut"):
            assert s in regard.SIGNS
        print("定義: OK")

        # ---- 2. モードがオフ: どこにも出ない
        assert not app.settings.get("nsfw")
        av = app.available(char, st, __import__("datetime").datetime.fromtimestamp(now))
        assert not any(k.startswith("intim_") for k in av)
        bv = app.boot_view()
        assert not any(a.get("intim") for a in bv["actions"]) and not any(a.get("intim") for a in bv["approaches"])
        assert not any(c["id"] in items_mod.ADULT for c in bv["catalog"]["items"])
        assert not any(keys.is_intim(k) for k in app.persona_full(char["persona_id"])["keys"])
        for a in aps:
            assert not app.presence._likes_ok(char, st, a, app.context(char, st, __import__("datetime").datetime.fromtimestamp(now)), now)
        try:
            app.act("intim_invite", cid)
            raise AssertionError("オフなのに誘えた")
        except ValueError:
            pass
        try:
            app.items.set_list("condom", 1)
            raise AssertionError("オフなのに避妊具を買うものリストに入れられた")
        except KeyError:
            pass
        st.pop("intim", None)
        app.tick(cid, now + 3 * 3600)
        assert "intim" not in st                      # 値も作らない
        print("オフ: OK (コマンド・働きかけ・一覧・キー・品・値)")

        # ---- 3. 年齢の境目
        app.save_settings({"nsfw": True})
        for age, ok in ((19, False), (None, False), ("", False), ("二十", False), (20, True), ("20", True), (35, True)):
            char["age"] = age
            assert I.eligible(char) == ok and I.shown(char) == ok, (age, I.eligible(char))
        char["age"] = 24
        bv = app.boot_view()
        assert any(a.get("intim") for a in bv["actions"]) and any(c["id"] == "condom" for c in bv["catalog"]["items"])
        print("年齢: OK (19・空・20)")

        # ---- 4. 出す条件の総当たり と 押せる = できる
        import datetime as _dt
        rows = 0
        for mode in (None, "meet", "visit", "guest", "home"):
            for health in (100, 40):
                for other in (False, True):
                    with_mode(app, cid, mode)
                    st["params"]["health"] = health
                    st["override"] = None
                    if mode == "home":
                        app.bonds.set_stage(cid, "live")
                    else:
                        app.bonds.set_stage(cid, "visit")
                    orig = app.bonds.company
                    if other:
                        app.bonds.company = lambda t=None, _c=cid: [_c, "someone"]
                    try:
                        app.tick(cid)                 # 画面と同じく, 描く前に時間を進める (来ている場面が戻る)
                        t = time.time()
                        av = app.available(char, st, _dt.datetime.fromtimestamp(t))
                        shown = "intim_invite" in av
                        cx = app.context(char, st, _dt.datetime.fromtimestamp(t))
                        want = mode in ("visit", "guest", "home") and health >= 50 and not other \
                            and app.bonds.mode(cid, t) in ("visit", "guest", "home") and not cx["asleep"] and not cx["away"]
                        assert shown == want, (mode, health, other, shown, I.offer_why(char, st, t))
                        st.setdefault("intim", I.rec(char, st))
                        I.rec(char, st)["asks"] = []
                        try:
                            app.act("intim_invite", cid)
                            did = True
                        except ValueError:
                            did = False
                        assert did == shown, (mode, health, other, did, I.offer_why(char, st, t, cx))
                        I.rec(char, st).pop("cur", None)
                        I.rec(char, st).pop("refused", None)
                        app.presence.rec().pop("intim", None)          # 受けて始まった場面 (段 2) を片付ける
                        st["override"] = None
                    finally:
                        app.bonds.company = orig
                    rows += 1
        app.bonds.set_stage(cid, "visit")
        with_mode(app, cid, "guest")
        warm(st)
        print("出す条件: OK (%d 通り. 押せる = できる)" % rows)

        # ---- 4b. 酔いの軸 (S86): 泥酔では出ず、ほろ酔いは雰囲気の足し、素面では足さない
        st["sake"] = {"tol": "normal", "like": "like", "habit": "same", "fav": "beer", "stop": 90}
        t = time.time()
        st["drink"] = {"g": 70, "t": t, "peak": 70, "peak_day": ""}
        assert I.offer_why(char, st, t), "泥酔では出さない"
        ctx = app.context(char, st, _dt.datetime.fromtimestamp(t))
        st["drink"] = {"g": 14, "t": t, "peak": 14, "peak_day": ""}
        assert any(k == "ほろ酔い" for k, _ in I.score(char, st, ctx, t)["terms"])
        st["drink"] = {"g": 0, "t": t, "peak": 0, "peak_day": ""}
        assert not any(k == "ほろ酔い" for k, _ in I.score(char, st, ctx, t)["terms"])
        print("酔い: OK (泥酔で出ない・ほろ酔いは足し)")

        # ---- 5. 開放度の壁: どの点でも受けない / 慣れは cap を超えない・下がる道がある
        ctx = app.context(char, st, _dt.datetime.fromtimestamp(time.time()))
        char["intim"] = {"open": 2.5, "cap": 1.0, "casual": 1.0}
        r = I.rec(char, st)
        r.update(fam=0.0, want=100, arousal=100, unmet=100, asks=[], pushed=[], gave_in=[])
        for _ in range(300):
            assert I.feel(char, st, ctx, time.time(), record=False)["feel"] in ("refuse", "angry")
        char["intim"] = {"open": 4.5, "cap": 1.5, "casual": 1.0, "refract": 0.2}
        for i in range(40):                                     # よい経験 (二人とも満ちた) を何十回でも
            I.after(char, st, time.time(), {"feel": "eager", "climax": True, "frac": 1.0, "scene": True})
            assert I.rec(char, st)["fam"] <= 1.5 + 1e-9
        assert I.rec(char, st)["fam"] > 1.0                     # 届く (頭打ち)
        f0 = I.rec(char, st)["fam"]
        I.after(char, st, time.time(), {"feel": "eager", "stop": True, "frac": 0.5, "scene": True})
        assert I.rec(char, st)["fam"] < f0                      # 合図で下がる
        I.rec(char, st)["last"] = time.time() - 30 * DAY
        f1 = I.rec(char, st)["fam"]
        I.daily(char, st, time.time())
        assert I.rec(char, st)["fam"] < f1                      # 間が空くと下がる
        print("壁と慣れ: OK (壁の外は 300 回とも断る・fam <= cap・合図と間で下がる)")

        # ---- 6. それでも頼む: 折れる条件
        r = I.rec(char, st)
        cnt = {}
        cases = {"near": {"kind": "refuse", "score": 40, "need": 52, "wall": False},
                 "far": {"kind": "refuse", "score": 0, "need": 52, "wall": False},
                 "wall": {"kind": "refuse", "score": 60, "need": 52, "wall": True},
                 "angry": {"kind": "angry", "score": 60, "need": 52, "wall": False}}
        for name, rf in cases.items():
            n = 0
            for _ in range(400):
                r["refused"] = dict(rf, t=time.time())
                n += I.press(char, st, time.time())["out"] == "gave_in"
            cnt[name] = n
        assert cnt["far"] == cnt["wall"] == cnt["angry"] == 0 and 0 < cnt["near"] < 400, cnt
        r.pop("refused", None)
        assert not I.press_open(char, st, time.time())
        assert "intim_press" not in app.available(char, st, _dt.datetime.fromtimestamp(time.time()))
        try:
            app.act("intim_press", cid)
            raise AssertionError("窓の外で頼めた")
        except ValueError:
            pass
        r["refused"] = {"t": time.time() - 11 * 60, "kind": "refuse", "score": 50, "need": 52, "wall": False}
        assert not I.press_open(char, st, time.time())          # 10 分を過ぎたら頼めない
        print("それでも頼む: OK (折れる %d/400. 遠い・壁・angry は 0. 窓の外は押せない)" % cnt["near"])

        # ---- 7. 折れなかった代償: 相手の値だけ
        ps = app.life.player_state()
        money0, stam0 = ps["money"], ps.get("stamina", 100)
        keys0 = set(ps)
        warm(st)
        tr0 = st["params"]["trust"]
        random.seed(3)
        note = I.push_no(char, st, {"kind": "angry", "wall": True}, time.time())
        assert st["params"]["trust"] < tr0 and I.rec(char, st)["pushed"]
        ps = app.life.player_state()
        assert ps["money"] == money0 and ps.get("stamina", 100) == stam0 and set(ps) - keys0 <= {"debt", "debt_t"}
        print("折れなかった代償: OK (相手の値だけ%s)" % ("・" + note.replace("\n", " ") if note else ""))

        # ---- 8. 相手から誘う → 断る → 頼み込まれても断れば止まる
        app.bonds.set_stage(cid, "visit")
        with_mode(app, cid, "guest")
        warm(st)
        char["intim"] = {"open": 6, "cap": 3, "casual": 1.0, "dom": 1.0, "invite": 0.9}
        r = I.rec(char, st)
        stopped = begs = 0
        for i in range(30):
            r.update(want=95, unmet=80, pushed=[], you_no=[])
            r.pop("cur", None)
            st["override"] = None
            st["approach"] = None
            app.force_approach("intim_ask", cid)
            app.answer_approach("later", cid)
            ap = st.get("approach") or {}
            if ap.get("id") == "intim_beg":
                begs += 1
                app.answer_approach("later", cid)
            assert not r.get("cur") and (st.get("override") or {}).get("activity") != "intim" and not app.intimscene.active()
            assert not st.get("approach")
            stopped += 1
        assert begs > 0 and r["unmet"] > 0
        print("相手から誘って断る: OK (%d 回とも止まる・頼み込み %d 回)" % (stopped, begs))

        # ---- 9. 受ける → 途中でやめる / 過ごし終える
        r.update(want=80, pushed=[], gave_in=[], asks=[])
        st["override"] = None
        with_mode(app, cid, "guest")
        app.tick(cid)
        app.force_approach("intim_ask", cid)
        res = app.answer_approach("accept", cid)
        assert app.intimscene.active(cid) and st["override"]["activity"] == "intim", res
        assert "end_activity" in app.available(char, st, _dt.datetime.fromtimestamp(time.time()))
        app.act("end_activity", cid)                            # ほかのコマンド (切り上げる): 場面は途中で終わる
        assert not app.intimscene.active() and (st.get("override") or {}).get("activity") != "intim"
        assert any(e.get("action_name") == "二人で過ごした" for e in app.log(cid)[-3:])
        app.life.player_state()["stamina"] = 100.0
        stam0 = app.life.stamina()
        app.items.add("condom", 3)
        n0 = app.items.count("condom")
        char["intim"] = {"open": 9.5, "cap": 3, "casual": 1.0}
        warm(st)
        r.update(want=80, pushed=[], asks=[], ref_until=0)
        app.act("intim_invite", cid)
        if app.intimscene.active():
            ended = play_to_condom(app)
            assert ended and ended["why"] == "fin" and not app.intimscene.active(), ended
            assert (st.get("override") or {}).get("activity") != "intim"
            assert app.life.stamina() < stam0 and app.items.count("condom") == n0 - 1, (app.life.stamina(), stam0, app.items.count("condom"), n0)
            print("受けて過ごす: OK (途中でやめる・最後まで過ごす・体力・避妊具)")
        else:
            print("受けて過ごす: 途中でやめる OK (今回の誘いは断られた)")

        # ---- 10. 途中でモードを切る / 年齢を変える
        for how in ("mode", "age"):
            warm(st)
            r.update(want=80, pushed=[], asks=[], ref_until=0)
            st["override"] = None
            with_mode(app, cid, "guest")
            app.tick(cid)
            app.force_approach("intim_ask", cid)
            app.answer_approach("accept", cid)
            assert app.intimscene.active(cid)
            if how == "mode":
                app.save_settings({"nsfw": False})
            else:
                c2 = dict(char, age=19)
                app.save_character(c2)
                char = app.chars[cid]
            assert not app.intimscene.active() and (st.get("override") or {}).get("activity") != "intim", how
            assert "intim_invite" not in app.available(char, st, _dt.datetime.fromtimestamp(time.time()))
            app.save_settings({"nsfw": True})
            char = dict(app.chars[cid], age=24)
            app.save_character(char)
            char = app.chars[cid]
        print("途中で切る: OK (モード・年齢)")

        # ---- 11. 妊娠に関わる値がどこにも無い・連絡を絶つと返信が止まる
        import json
        blob = json.dumps(st, ensure_ascii=False) + json.dumps(app.life.player_state(), ensure_ascii=False)
        assert "preg" not in blob and "妊娠" not in blob
        I.rec(char, st)["shut_until"] = time.time() + 2 * DAY
        scene = app.scene_at(char, st, _dt.datetime.now())
        d, _, _ = app.reply_delay(char, st, time.time(), scene, app.context(char, st, _dt.datetime.now()))
        assert d >= 2 * DAY - 60
        I.rec(char, st)["shut_until"] = 0
        print("妊娠の値なし・連絡を絶つ: OK")

        # ---- 12. 個人の値の散らばり (性格の違いより個人で大きく散る・誘わない人も, よく誘う人もいる)
        pers = sorted(app.personas)
        by = {}
        for pid in pers:
            vs = [I.vals({"id": "x%d" % i, "persona_id": pid}) for i in range(120)]
            by[pid] = vs
        for k in ("invite", "open", "cap", "casual", "libido"):
            means = [statistics.mean(v[k] for v in vs) for vs in by.values()]
            within = statistics.mean(statistics.pstdev(v[k] for v in vs) for vs in by.values())
            assert statistics.pstdev(means) < within, (k, statistics.pstdev(means), within)
        allv = [v for vs in by.values() for v in vs]
        never = sum(v["invite"] < 0.06 for v in allv) / len(allv)
        often = sum(v["invite"] > 0.7 for v in allv) / len(allv)
        chaste = sum(v["open"] + v["cap"] < 7 for v in allv) / len(allv)
        free = sum(v["open"] >= 7 for v in allv) / len(allv)
        assert 0.08 < never < 0.35 and often > 0.05 and 0.05 < chaste < 0.6 and free > 0.02, (never, often, chaste, free)
        for pid in pers:              # 同じ性格でも, 誘わない人と, よく誘う人がどちらも出る
            assert any(v["invite"] < 0.06 for v in by[pid]) and any(v["invite"] > 0.6 for v in by[pid]), pid
        print("個人の値: OK (誘わない %.0f%%・よく誘う %.0f%%・最後まで届かない %.0f%%・はじめから奔放 %.0f%%)"
              % (never * 100, often * 100, chaste * 100, free * 100))
        print("ALL OK")
    finally:
        try:
            app.shutdown()
        except Exception:      # noqa: BLE001
            pass
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
