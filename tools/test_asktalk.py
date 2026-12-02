"""S84 (A80): 電話で振る・会話で聞く (仕事・好きなもの・家族・暮らし向き)・聞きすぎ / 踏み込みすぎ・お金の貸し借り (両方向) (一時データ).

    python tools/test_asktalk.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import engine, asktalk as A, phonetalk as P, store  # noqa: E402
from core.chat import LINES as CHAT_LINES  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(84)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("聞く・貸し借り")
        cid = app.settings["active_character"]
        app.bonds.set_stage(cid, "contact")
        app.bonds.end() if app.bonds.together(cid) else None
        char, st = app.char(cid), app.state(cid)
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=True, busy=False, asleep=False)
        app._call_missed = lambda *a, **k: None
        app.make_icon = lambda *a, **k: None
        AT, PT, L = app.asktalk, app.phonetalk, app.life
        ps = L.player_state()

        def fresh(**p):
            st["contacts"], st["cooldowns"] = [], {}
            st.pop("msg_pending", None)
            st.pop("nori", None)
            st["ask_log"] = []
            app.presence.rec().pop("call", None)
            app.presence.rec().pop("face", None)
            vals = {"mood": 70, "affection": 70, "trust": 65, "boredom": 60, "loneliness": 60, "sleepiness": 10, "energy": 80}
            vals.update(p)
            app.set_params(vals, cid)

        def call():
            r = app.phone_call(cid, "smalltalk")
            assert r.get("call"), r
            return PT.rec()

        # ---- 1. 電話で振る: 仕事の話を聞いても通話は続き, 仕事が知っていることに残る
        fresh()
        c = call()
        st.pop("job_known", None)
        out = app.call_pitch("ask_work")
        assert "call" in out and PT.rec(), out
        jobs = [st["job_known"]]
        assert jobs[0]["text"] == A.JOB_WORD[char["life"]["type"]], jobs
        pv = next(x for x in app.people_view() if x["id"] == cid)
        assert pv["job"]["text"] == jobs[0]["text"] and pv["lent"] == 0, pv["job"]        # 関係性タブに出る
        assert any(x["text"] == "（仕事の話を聞いた）" for x in PT.rec()["log"]), PT.rec()["log"][-3:]
        print("電話で仕事の話: %s → 通話は続く (%d 行)" % (jobs[0]["text"], len(PT.rec()["log"])))

        # ---- 2. メッセージの種類は, 外のメッセージと同じ判定 (chat.reply) を声で通る. トークには残らない
        fresh()
        call()
        seen = []
        real = app.chat.reply
        app.chat.reply = lambda ch, s, kind, now, ctx: (seen.append((kind, ctx.get("_voice"))), real(ch, s, kind, now, ctx))[1]
        n_items = len(app.chat.load(cid)["items"])
        for aid in ("tease", "ask_mood", "comfort", "ask_single"):
            PT.rec().pop("beat", None)
            PT.rec()["next"] = time.time() + 60
            out = app.call_pitch(aid)
            assert "call" in out or "ended" in out, out
            if "ended" in out:
                call()
        app.chat.reply = real
        assert [k for k, v in seen if v] == ["tease", "ask_how", "you_ok", "ask_single"], seen
        assert not [it for it in app.chat.load(cid)["items"][n_items:] if it.get("who") == "her" and it.get("kind") in ("tease", "ask_how", "you_ok")],             "声の会話がトークに残った"
        print("声の判定:", [k for k, _ in seen])
        # 連絡しすぎ・夜中は声では出ない (たくさん連絡していても, 話している最中)
        fresh()
        call()
        st["contacts"] = [time.time() - i for i in range(60)]
        keys = set()
        for _ in range(10):
            PT.rec().pop("beat", None)
            PT.rec()["next"] = time.time() + 60
            r = PT.voice("tease")
            keys.add(r["entry"]["key"])
        assert not keys & {"too_often", "too_often_mild", "late_night", "own_time", "want_space"}, keys
        assert all(("chat." + k) in CHAT_LINES for k in keys), keys

        # ---- 3. 好きなもの・家族: 知っていることが増える
        fresh()
        st["known"] = [k for k in st.get("known") or [] if k.get("kind") != "like"]
        k0 = 0
        key, _, ex = AT.judge(char, st, "ask_like", time.time())
        likes = [k for k in st["known"] if k["kind"] == "like"]
        assert (key == "ask.like" and len(likes) == k0 + 1 and likes[-1]["text"] == ex["genre"]) or key == "ask.like_none", (key, likes)
        r = app.circle.rec(char, st)
        r.setdefault("known", {})
        fam = [x for x in r["people"] if x["kind"] == "family"]
        for x in fam:
            r["known"].pop(x["pid"], None)
        st["ask_log"] = []
        key, _, ex = AT.judge(char, st, "ask_family", time.time())
        if fam:
            assert key in ("ask.family", "ask.shallow"), key
            if key == "ask.family":
                assert any(p in r["known"] for p in (x["pid"] for x in fam)) and ex["who"], ex
        else:
            assert key in ("ask.family_none", "ask.shallow"), key
        print("好きなもの: %s / 家族: %s" % (ex.get("genre", likes[-1]["text"] if likes else "—"), key))

        # ---- 4. 聞きすぎ: 12 時間のうち 3 回目は嫌がる. 2 回目は効きが半分
        fresh()
        now = time.time()
        _, e1, _ = AT.judge(char, st, "ask_work", now)
        _, e2, _ = AT.judge(char, st, "ask_work", now + 60)
        k3, e3, _ = AT.judge(char, st, "ask_work", now + 120)
        assert e2["trust"] == e1["trust"] / 2 and k3 == "ask.much" and e3["mood"] < 0, (e1, e2, k3)
        st["ask_log"] = [now - A.NOSY_SPAN - 10] * 3
        k4, _, _ = AT.judge(char, st, "ask_work", now)
        assert k4 == "ask.work", k4
        print("聞きすぎ: 1 回目 %s / 2 回目 %s / 3 回目 %s" % (e1, e2, k3))

        # ---- 5. 踏み込みすぎ: 浅い仲 (連絡先・好感度 45 未満) でお金・家族を聞くと, ときどき嫌がる. 近い仲では無い
        def shallow_rate(aff, stage):
            app.bonds.set_stage(cid, stage)
            n = 0
            for _ in range(200):
                st["ask_log"] = []
                app.set_params({"affection": aff}, cid)
                k, _, _ = AT.judge(char, st, "ask_money", time.time())
                n += k == "ask.shallow"
            return n / 200.0
        lo, hi = shallow_rate(30, "contact"), shallow_rate(70, "visit")
        assert 0.4 < lo < 0.8 and hi == 0, (lo, hi)
        app.bonds.set_stage(cid, "contact")
        print("踏み込みすぎ: 浅い %.2f / 近い %.2f" % (lo, hi))

        # ---- 6. 暮らし向き: 苦しくて打ち明ける日は理由を言い, 聞いた話になる. 濁す日・言わない日は言わない
        fresh(affection=70)
        app.bonds.set_stage(cid, "visit")
        hm = L.her_money(st)
        hm["a"] = 0
        got = set()
        for how in ("plain", "vague", "none"):
            st["reasons"] = []
            st["ask_log"] = []
            hm["hint"] = {"d": time.strftime("%Y-%m-%d"), "how": how, "tell": "今月ちょっとお金がきびしい" if how != "none" else ""}
            if how != "none":
                L.add_reason(st, "event", "bad", hm["hint"]["tell"], time.time(), told=False, ev="purse_tight")
            k, _, ex = AT.judge(char, st, "ask_money", time.time())
            got.add(k)
            if how == "plain":
                assert k == "ask.money_plain" and ex["tell"] and any(r["told"] for r in st["reasons"]), (k, st["reasons"])
            else:
                assert k == {"vague": "ask.money_vague", "none": "ask.money_fine"}[how], (how, k)
        print("暮らし向き:", sorted(got))

        # ---- 7. 困ってるなら貸そうか: 苦しくて受けられれば貸す (所持金と相手の借りが合う). 困っていなければ動かない
        fresh(affection=85, trust=85, mood=70)
        app.bonds.set_stage(cid, "visit")
        ps.pop("lent_out", None)
        ps["money"] = 100000
        hm["a"] = 0
        amt = AT.lend_amount(char, st)
        assert A.LEND_RANGE[0] <= amt <= A.LEND_RANGE[1] and amt % 1000 == 0, amt
        assert "lend_offer" in AT.available(char, st)
        ok = None
        for _ in range(20):
            ps.pop("lent_out", None)
            ps["money"], hm["a"] = 100000, 0
            k, _, _ = AT.judge(char, st, "lend_offer", time.time())
            if k == "lend.take":
                ok = k
                break
        assert ok, k
        assert ps["money"] == 100000 - amt and hm["a"] == amt and AT.lent(cid) == amt, (ps["money"], hm["a"], AT.lent(cid))
        assert "lend_offer" not in AT.available(char, st) and "ask_repay" in AT.available(char, st)
        hm["a"] = 10 ** 6
        ps2 = dict(ps["lent_out"])
        k, _, _ = (ps.pop("lent_out"), AT.judge(char, st, "lend_offer", time.time()))[1]
        assert k == "lend.fine" and not AT.lent(cid), k
        ps["lent_out"] = ps2
        print("貸す: %s円 → 相手の借り %s円" % (amt, AT.lent(cid)))

        # ---- 8. 返して: 懐が苦しければ待って / 3 日のうちに重ねると不機嫌 / 返せる懐なら全部返る
        hm["a"] = 0
        m0 = ps["money"]
        k1, _, _ = AT.judge(char, st, "ask_repay", time.time())
        k2, e2, _ = AT.judge(char, st, "ask_repay", time.time() + 3600)
        assert k1 == "repay.wait" and k2 == "repay.much" and e2["mood"] < 0, (k1, k2)
        ps["lent_out"][cid]["asks"] = [time.time() - A.REPAY_ASK_SPAN - 10]
        hm["a"] = 10 ** 6
        k3, _, ex = AT.judge(char, st, "ask_repay", time.time())
        assert k3 == "repay.ok" and ps["money"] == m0 + amt and not AT.lent(cid) and hm["a"] == 10 ** 6 - amt, (k3, ps["money"])
        assert "ask_repay" not in AT.available(char, st)
        print("返して: %s → %s → %s (%s円)" % (k1, k2, k3, ex["amount"]))

        # ---- 9. 相手が自分から返す (日締め): 苦しくなくなって, 律儀さしだい. 二重に返さない
        AT.add_lent(char, 8000, time.time() - 5 * 86400)
        hm["a"] = 10 ** 6
        m0 = ps["money"]
        random.seed(1)
        got = None
        for _ in range(60):
            got = AT.daily(char, st, time.time())
            if got:
                break
        assert got == 8000 and ps["money"] == m0 + 8000 and not AT.lent(cid), (got, ps["money"])
        assert AT.daily(char, st, time.time()) is None and ps["money"] == m0 + 8000
        items = app.chat.load(cid)["items"]
        assert any(it.get("kind") == "repay_self" for it in items), items[-3:]
        AT.add_lent(char, 8000, time.time() - 3600)              # 貸したばかり: まだ返さない
        assert AT.daily(char, st, time.time()) is None
        ps.pop("lent_out", None)
        print("自分から返す: %s円 (メッセージで)" % got)

        # ---- 10. 少し貸して (会話): 借りたら loans に残る. 「お金を借りる」コマンドも loans に残る (以前は残っていなかった)
        fresh(affection=85, trust=85)
        app.bonds.set_stage(cid, "visit")
        ps.pop("loans", None)
        hm["a"] = 10 ** 6
        L.lend_chance = lambda *a, **k: 1.0
        m0 = ps["money"]
        k, _, _ = AT.judge(char, st, "borrow_ask", time.time())
        assert k == "borrow.yes" and ps["money"] == m0 + A.BORROW and ps["loans"][cid] == A.BORROW, (k, ps.get("loans"))
        hm["a"] = 1000
        k, _, _ = AT.judge(char, st, "borrow_ask", time.time())
        assert k == "borrow.cant", k
        L.lend_chance = lambda *a, **k: 0.0
        hm["a"] = 10 ** 6
        k, _, _ = AT.judge(char, st, "borrow_ask", time.time())
        assert k == "borrow.no" and ps["loans"][cid] == A.BORROW, k
        app.bonds.start(cid, "guest", time.time())
        st["cooldowns"] = {}
        before = int(ps["loans"].get(cid, 0))
        r = app.act("borrow", cid)
        e = r.get("entry") or {}
        moved = ps["loans"].get(cid, 0) - before
        assert moved in (0, 5000), moved
        if "余裕" not in e.get("text", "") and "ちょっと……" not in e.get("text", ""):
            assert moved == 5000, (moved, e.get("text"))
        app.bonds.end(go_home=False)
        print("借りる: 会話 %s円 / コマンド +%s円 (loans %s円)" % (A.BORROW, moved, ps["loans"].get(cid)))

        # ---- 11. 相手の頼み「お金を貸してほしい」に応じた分は, 相手の借りに付く
        ps.pop("lent_out", None)
        ps["money"] = 100000
        app.bonds.start(cid, "guest", time.time())
        st["request"] = {"id": "x1", "kind": "money", "amount": 6000, "text": "", "t": time.time(), "label": "お金を貸してほしい"}
        st["cooldowns"] = {}
        app.act("_req_yes", cid)
        assert AT.lent(cid) == 6000, ps.get("lent_out")
        app.bonds.end(go_home=False)
        ps.pop("lent_out", None)
        print("頼みに応じた: 相手の借り 6,000円")

        # ---- 12. 押せる = 本当に振れる: 電話の「こちらから振る」を全部押す (中身を選ぶものは最初の候補で)
        fresh(affection=80, trust=80)
        app.bonds.set_stage(cid, "visit")
        app.bonds.end() if app.bonds.together(cid) else None
        hm["a"] = 0
        ps["money"] = 100000
        AT.add_lent(char, 3000, time.time() - 86400)
        from core import memquiz
        app.topics.add("book", "恋愛小説を読んだ話", ["books", "romance"], time.time())
        call()
        v = PT.view(time.time())
        ids = [x["id"] for x in v["pitch_more"]]
        assert set(ids) >= set(P.VOICE) - {"tell_bday"} and "ask_repay" in ids, ids
        assert ("tell_bday" in ids) == bool(app.anniv.my_birthday()), ids      # 誕生日が決まっていなければ出さない
        done = []
        skipped = {x["id"] for x in v["pitch_more"]}
        for x in v["pitch_more"]:
            if x["id"] == "tell_bday" and not app.anniv.my_birthday():
                continue
            if not PT.rec():
                call()
            st["ask_log"] = []
            PT.rec().pop("beat", None)
            PT.rec()["next"] = time.time() + 60
            pick = None
            if x.get("pick") in ("thanks", "apology"):
                q = memquiz.ask(app, cid, x["pick"], time.time())
                if not q.get("choices"):
                    continue
                pick = q["choices"][0]["id"]
            elif x.get("pick") == "consult":
                pick = "health"
            elif x.get("pick") == "topic":
                ts = app.topics.view(cid)
                if not ts:
                    continue
                pick = ts[0]["id"]
            if x["id"] not in [y["id"] for y in PT.view(time.time())["pitch_more"]]:
                continue                                 # 前に押したもので消えた (返してもらった など)
            out = app.call_pitch(x["id"], pick)
            skipped.discard(x["id"])
            assert "call" in out or "ended" in out, (x, out)
            done.append(x["id"])
        print("電話で押せる → 振れた: %d / %d (押さなかった: %s)" % (len(done), len(v["pitch_more"]), sorted(skipped)))
        ps.pop("lent_out", None)

        # ---- 13. 対面でも, 聞く・お金の話は会話の中で振れる (話は続く)
        fresh(affection=80, trust=80)
        app.bonds.start(cid, "guest", time.time())
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=False)
        engine.hima_mod.judge = lambda a, c, s, now: ("hit", {})
        app.act("talk", cid)
        FT = app.facetalk
        assert FT.rec(), "会話が始まらない"
        fv = FT.view(time.time())
        assert [x["id"] for x in fv["pitch_more"]] == AT.available(char, st), fv["pitch_more"]
        for x in fv["pitch_more"]:
            if not FT.rec():
                app.act("talk", cid)
            st["ask_log"] = []
            FT.rec().pop("beat", None)
            FT.rec()["next"] = time.time() + 60
            r = app.face_pitch(x["id"], lambda: AT.say(x["id"], cid), cid=cid)
            assert r.get("face") or r.get("face_ended"), (x, r)
            assert r["entry"]["text"].startswith("（"), r["entry"]["text"]
        print("対面で振れた:", [x["id"] for x in fv["pitch_more"]])

        # ---- 14. 電話で話を戻す: 途中になった話に戻せる (覚えていてくれた)
        app.bonds.end(go_home=False)
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=True, busy=False, asleep=False)
        fresh()
        c = call()
        c.pop("beat", None)
        c["next"] = time.time() + 60
        c["unfinished"] = [{"text": "「駅前のパン屋さんが閉まっちゃって」", "turn": 0, "why": "skip"}]
        v = PT.view(time.time())
        assert v["back"], v
        ok = next(o for o in PT.back_opts(char, st, c) if o["ok"])
        r = app.call_back(ok["id"])
        assert "call" in r and PT.rec()["log"][-1]["text"] in (P.LINES["phone.back_ok"], app.persona_text(char, "phone.back_ok")) \
            or app.persona_text(char, "phone.back_ok"), r
        print("電話で話を戻す: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
