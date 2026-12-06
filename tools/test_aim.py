"""いられる時間のつもり (A71・S76. core/aim.py).
- 画面: 来ている・相手の家・お出かけ・お泊りの期限は override_until に出ない (映画など過ごし方の残りは出る). お泊りの朝の時刻も出ない
- 決め方: 一律ではない. 疲れていると短め・次の予定 (寝る・出かける) の前で止まる・お出かけも行き先の長さの決め打ちでない
- 揺れ: 疲れれば早まる. 答えたあとに大きくずれたら言い直す (punctual しだい)
- 何時までいられる？: 時刻 / ぼかす / 決めてない. punctual が高いほど時刻で言う. すぐ聞き直すと「さっき言った」
- もう少しいて: まだ先なら「まだ帰らない」/ 予定が迫れば「予定がある」/ いたいなら延びる・くたくたなら断る / 何度も頼むと応じにくい・重い
- 玄関: 時間が来たら「帰るね」を出して待つ. 「もう少しいて」で延びる / 「うん」で別れる / 返事がなければ別れる
- 泊まり: 朝の時刻は相手の起きる時刻から. 「もう少しいて」はできない. 泊まると決まる前に聞いた時刻を, 決まったあとに「さっき言った」で返さない (12/06 の報告). 翌日の時刻は「明日の」
- 画面で押せる = 本当にできる: 状態ごとに aim の view と API を突き合わせる
(一時データ)

    python tools/test_aim.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import aim as AM, engine, geo as G, parting as PT, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)
APPT = {"appointment": "test"}


def main():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    inst, G.INSTANT = G.INSTANT, True
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("いられる時間")
        app.life.player_state()["money"] = 100000
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        B = app.bonds
        B.set_stage(cid, "visit")
        PT.CUT_FIXED = 0.0
        sched = app.scheduled_scene
        plan = {"sleep_at": None, "away_at": None}       # 予定の差し替え (時刻のタイムスタンプ以降は寝る / 出かける)

        def fake(c, d):
            s = dict(sched(c, d), away=False, busy=False, asleep=False)
            t = d.timestamp()
            if plan["sleep_at"] and t >= plan["sleep_at"]:
                s["asleep"] = True
            elif plan["away_at"] and t >= plan["away_at"]:
                s["away"] = True
            return s
        app.scheduled_scene = fake
        for aid in AM.DOOR_AP.values():
            assert app.presence.find(aid), aid

        def reset(**params):
            PT.FIXED = None
            st["cooldowns"], st["override"], st["approach"] = {}, None, None
            for k in ("part_hold", "part_her", "cut"):
                st.pop(k, None)
            if B.mode(cid):
                B.end(go_home=False)
            app.presence.back(time.time())
            app.set_params(dict({"affection": 75, "mood": 75, "energy": 80, "loneliness": 30, "trust": 60, "sleepiness": 0}, **params), cid)

        def come(mode, **params):
            reset(**params)
            now = time.time()
            B.start(cid, mode, now)
            if mode == "guest":
                st["override"] = app._guest_override("invite_home", now)
            return B.with_rec()

        def meet(**params):
            reset(**params)
            app.act("cafe", cid, opts=APPT)
            assert B.mode(cid) == "meet"
            ov = st["override"]
            ov.pop("arrive", None)
            return ov

        def last():
            return app.log_entry(st["last_auto"]["id"], cid)[1] if st.get("last_auto") else None

        def entry_text(r):
            return ((r or {}).get("entry") or {}).get("text", "")

        def tv():
            return app.target_view(cid) if hasattr(app, "target_view") else None

        # ---- 1. 画面に期限が出ない (来ている・相手の家・お出かけ・お泊り). 映画の残りは出る
        for mode in ("guest", "visit"):
            come(mode)
            t = app.person_view(cid)
            assert t.get("override_until") is None, (mode, t.get("override_until"))
            assert (t.get("aim") or {}).get("kind") == mode and t["aim"]["can_more"], t.get("aim")
        come("guest")
        app.act("movie", cid)
        t = app.person_view(cid)
        assert (st.get("override") or {}).get("activity") == "movie" and t.get("override_until"), "映画の残りが出ない"
        meet()
        t = app.person_view(cid)
        assert t.get("override_until") is None and (t.get("aim") or {}).get("kind") == "meet", (t.get("override_until"), t.get("aim"))
        w = come("guest")
        w["stay"] = {"t": time.time()}
        B.save()
        t = app.person_view(cid)
        assert t.get("override_until") is None and "until" not in (t.get("stay") or {}), t.get("stay")
        assert t["aim"]["kind"] == "stay" and not t["aim"]["can_more"], t["aim"]
        print("画面に期限が出ない (来客・相手の家・お出かけ・お泊り), 映画の残りは出る: OK")
        reset()
        assert app.person_view(cid).get("aim") is None, "離れているのに時間の欄が出る"

        # ---- 2. 決め方: 一律でない / 疲れていると短め / 次の予定の前で止まる
        def lens(mode, n=40, **params):
            out = []
            for _ in range(n):
                w = come(mode, **params)
                out.append((float(w["until"]) - float(w["t"])) / 60)
            return out
        fresh, tired = lens("guest"), lens("guest", energy=25, sleepiness=75)
        assert max(fresh) - min(fresh) > 20, ("一律のまま", min(fresh), max(fresh))
        assert sum(tired) / len(tired) < sum(fresh) * 0.75 / len(fresh), (sum(tired) / 40, sum(fresh) / 40)
        plan["sleep_at"] = time.time() + 90 * 60
        near = lens("guest", n=10)
        assert max(near) <= 60 + 1, ("寝る予定を越えた", max(near))
        vis = lens("visit", n=10)
        assert max(vis) <= 75 + 1, ("相手の家: 寝る 15 分前まで", max(vis))
        plan["sleep_at"] = None
        plan["away_at"] = time.time() + 2 * 3600
        near = lens("guest", n=10)
        assert max(near) <= 90 + 1, ("出かける予定を越えた", max(near))
        plan["away_at"] = None
        print("決め方: OK | 元気 %d〜%d 分・疲れ平均 %d 分・予定の前で止まる" % (min(fresh), max(fresh), sum(tired) / len(tired)))

        # お出かけ先も決め打ちでない
        mins = next(float(a["override"]["minutes"]) for a in app.actions if a["id"] == "cafe")
        outs = []
        for _ in range(15):
            ov = meet()
            outs.append(round((float(ov["until"]) - time.time()) / 60))
            assert ov.get("aim", {}).get("hard"), ov.get("aim")
        assert len(set(outs)) > 3, ("お出かけ先の時間が決め打ちのまま", outs, mins)
        print("お出かけ先の時間: OK | %s 分ほど (もとは %s 分)" % (sorted(set(outs))[:6], mins))

        # ---- 3. 何時までいられる？
        for style, key in (("exact", "aim.exact"), ("vague", "aim.vague"), ("none", "aim.none")):
            w = come("guest")
            AM.FIXED_STYLE = style
            r = app.aim.ask(cid)
            AM.FIXED_STYLE = None
            txt = entry_text(r)
            want = app.aim.line(char, key, AM.clock(AM.round_to(w["until"], 900 if app.traits(char).get("punctual", 0.75) >= 0.85 else 1800))
                                if style == "exact" else AM.vague(w["until"]) if style == "vague" else "")
            assert txt == want and "{" not in txt, (style, txt, want)
            assert bool(w.get("aim", {}).get("told")) == (style != "none"), w.get("aim")
            print("聞く (%s): OK | 「%s」" % (style, txt))
            r2 = app.aim.ask(cid)
            if style != "none":
                assert entry_text(r2) == app.aim.line(char, "aim.again", w["aim"]["said"]), entry_text(r2)
        # punctual で答え方が変わる
        tr = app.traits(char)
        old = tr.get("punctual")
        counts = {}
        for pun in (0.95, 0.5):
            tr["punctual"] = pun
            app.traits = (lambda f, p: (lambda c: dict(f(c), punctual=p)))(engine.App.traits.__get__(app), pun)
            c = {"exact": 0, "vague": 0, "none": 0}
            for _ in range(150):
                w = come("guest")
                txt = entry_text(app.aim.ask(cid))
                c["exact" if txt == app.aim.line(char, "aim.exact", AM.clock(AM.round_to(w["until"], 900 if pun >= 0.85 else 1800)))
                  else "none" if txt == app.aim.line(char, "aim.none") else "vague"] += 1
            counts[pun] = c
        del app.traits
        if old is not None:
            tr["punctual"] = old
        assert counts[0.95]["exact"] > counts[0.5]["exact"] * 2 and counts[0.5]["none"] > counts[0.95]["none"], counts
        print("答え方は punctual しだい: OK | %s" % counts)

        # ---- 4. 揺れ: 疲れれば早まる / 答えたあとにずれたら言い直すことがある
        w = come("guest")
        AM.FIXED_STYLE = "exact"
        app.aim.ask(cid)
        AM.FIXED_STYLE = None
        u0 = float(w["until"])
        w["until"] = u0 = max(u0, time.time() + 3 * 3600)
        st["override"]["until"] = u0
        app.set_params({"energy": 20}, cid)
        said = []
        for i in range(4):
            w["aim"]["next"] = 0
            e = app.aim.drift(char, st, time.time())
            if e:
                said.append(e["text"])
        assert float(w["until"]) < u0 - 30 * 60 and st["override"]["until"] == w["until"], (u0, w["until"])
        print("揺れ (疲れて早まる): OK | %d 分早まった・言い直し %s" % ((u0 - float(w["until"])) / 60, said[:1]))

        # ---- 5. もう少しいて
        w = come("guest")
        w["until"] = time.time() + 2 * 3600
        assert app.aim.more(cid)["key"] == "more.still"
        w = come("guest")
        w["until"] = time.time() + 20 * 60
        w["aim"]["hard"] = time.time() + 25 * 60
        assert app.aim.more(cid)["key"] == "more.cant"
        w = come("guest")
        u0 = w["until"] = time.time() + 20 * 60
        w["aim"]["hard"] = time.time() + 6 * 3600
        rnd = random.random
        random.random = lambda: 0.0
        try:
            r = app.aim.more(cid)
        finally:
            random.random = rnd
        assert r["key"] == "more.yes" and w["until"] >= u0 + 30 * 60 - 1 and st["override"]["until"] == w["until"] and w["more"] == 1, (r, w)
        yes_txt = entry_text(r)
        w = come("guest", energy=15)
        w["until"] = time.time() + 20 * 60
        w["aim"]["hard"] = time.time() + 6 * 3600
        assert app.aim.more(cid)["key"] in ("more.no", "more.heavy")
        # 何度も頼むと応じにくい・重い
        heavy = yes = 0
        for _ in range(60):
            w = come("guest")
            w["aim"]["hard"] = time.time() + 8 * 3600
            for _ in range(4):
                w["until"] = time.time() + 20 * 60
                k = app.aim.more(cid)["key"]
            heavy += k == "more.heavy"
            yes += k == "more.yes"
        assert heavy > 0 and yes < 30, (heavy, yes)
        print("もう少しいて: OK | 応じた「%s」・4 回目で応じた %d/60・重い %d/60" % (yes_txt, yes, heavy))

        # ---- 6. 玄関
        for mode, part in (("guest", "see_off"), ("visit", "leave_visit")):
            # 返事がない → 別れる
            w = come(mode)
            w["until"] = time.time() - 1
            if mode == "guest":
                st["override"]["until"] = w["until"]
            app.tick(cid, time.time())
            assert B.mode(cid) == mode and (st.get("approach") or {}).get("id") == AM.DOOR_AP[mode] and w.get("door"), st.get("approach")
            t = app.person_view(cid)
            assert not t["aim"]["can_more"], "玄関では「もう少しいて」は働きかけの返事から"
            door_txt = last()["text"]
            w["until"] = time.time() - 1
            if mode == "guest":
                st["override"]["until"] = w["until"]
            app.tick(cid, time.time())
            assert B.mode(cid) is None, B.mode(cid)
            # 「もう少しいて」で延びる
            w = come(mode)
            w["aim"]["hard"] = time.time() + 6 * 3600
            w["until"] = time.time() - 1
            if mode == "guest":
                st["override"]["until"] = w["until"]
            app.tick(cid, time.time())
            random.random = lambda: 0.0
            try:
                app.answer_approach("later", cid)
            finally:
                random.random = rnd
            w = B.with_rec()
            assert B.mode(cid) == mode and w["until"] > time.time() + 30 * 60 and not w.get("door"), w
            # 予定があれば延びない
            w = come(mode)
            w["aim"]["hard"] = time.time() + 5 * 60
            w["until"] = time.time() - 1
            if mode == "guest":
                st["override"]["until"] = w["until"]
            app.tick(cid, time.time())
            random.random = lambda: 0.0
            try:
                app.answer_approach("later", cid)
            finally:
                random.random = rnd
            assert B.mode(cid) is None, "予定があるのに延びた"
            # 「うん」で別れる
            w = come(mode)
            w["until"] = time.time() - 1
            if mode == "guest":
                st["override"]["until"] = w["until"]
            app.tick(cid, time.time())
            PT.FIXED = "ok"
            app.answer_approach("accept", cid)
            PT.FIXED = None
            assert B.mode(cid) is None, B.mode(cid)
            print("玄関 (%s): OK | 「%s」→ 返事なしで帰る / 引き止めて延びる / 予定があれば帰る / うんで別れる" % (mode, door_txt))
        # お出かけ
        ov = meet()
        ov["until"] = time.time() - 1
        app.tick(cid, time.time())
        assert B.mode(cid) == "meet" and (st.get("approach") or {}).get("id") == "leave_door_meet", st.get("approach")
        random.random = lambda: 0.0
        try:
            app.answer_approach("later", cid)
        finally:
            random.random = rnd
        assert B.mode(cid) == "meet" and st["override"]["until"] > time.time() + 30 * 60, st.get("override")
        print("玄関 (お出かけ): OK | 「%s」" % app.presence.find("leave_door_meet")["text"])

        # ---- 7. お泊り: 朝は起きる時刻から. 寝坊の人は遅く
        reset()
        night = datetime.now().replace(hour=22, minute=0, second=0, microsecond=0).timestamp()
        mor = datetime.fromtimestamp(night + 86400).replace(hour=0).timestamp()
        plan["sleep_at"] = None
        late = []
        for wake in (6, 10):
            app.scheduled_scene = (lambda wk: lambda c, d: dict(sched(c, d), away=False, busy=False,
                                                                 asleep=d.timestamp() < mor + wk * 3600))(wake)
            late.append(app.aim.morning(char, st, night))
            assert mor + wake * 3600 + 30 * 60 <= late[-1] <= mor + 13 * 3600, (wake, datetime.fromtimestamp(late[-1]))
        assert late[1] > late[0]
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=d.timestamp() >= mor + 8 * 3600, busy=False,
                                                asleep=d.timestamp() < mor + 6 * 3600)
        m = app.aim.morning(char, st, night)
        assert m <= mor + 7.5 * 3600 + 1, datetime.fromtimestamp(m)
        app.scheduled_scene = fake
        w = come("guest")
        w["stay"] = {"t": time.time()}
        B.save()
        try:
            app.aim.more(cid)
            raise AssertionError("泊まっているのに「もう少しいて」ができた")
        except ValueError:
            pass
        assert "{" not in entry_text(app.aim.ask(cid))
        # 泊まると決まる前に聞いて, 決まったあとすぐ聞き直す: 朝の時刻で答え直す (「さっき言った」で前の時刻を返さない)
        for mode in ("visit", "guest"):
            w = come(mode)
            AM.FIXED_STYLE = "exact"
            before = entry_text(app.aim.ask(cid))
            app.stay._begin(w, char, time.time())
            w = B.with_rec()
            r = entry_text(app.aim.ask(cid))
            AM.FIXED_STYLE = None
            pun = app.traits(char).get("punctual", 0.75)
            say = "明日の" + AM.clock(AM.round_to(w["until"], 900 if pun >= 0.85 else 1800))
            assert say in r and r != before, (mode, before, r)
            print("泊まりが決まったあと聞き直す (%s): OK | 前「%s」→ 後「%s」" % (mode, before, r))
        # 以前の版で残った記録 (泊まる前の答えが残ったまま, 10 分前にも聞いた): 前の時刻を返さない (12/06 の実機)
        w = B.with_rec()
        w["aim"] = {"said": "9時半", "told": time.time() + 3600, "asked_t": time.time() - 600}
        B.save()
        AM.FIXED_STYLE = "exact"
        r = entry_text(app.aim.ask(cid))
        AM.FIXED_STYLE = None
        assert "明日の" in r and "9時半" not in r, r
        r2 = entry_text(app.aim.ask(cid))                     # 答え直した時刻のままなら「さっき言った通り」
        assert r2 == app.aim.line(char, app.aim.key(w, "stay", "aim.again"), w["aim"]["said"]), r2
        print("以前の版で残った記録: OK | 「%s」→「%s」" % (r, r2))
        print("お泊りの朝: OK | 6 時起き → %s・10 時起き → %s・8 時に出かける → %s" % tuple(
            datetime.fromtimestamp(x).strftime("%H:%M") for x in (late[0], late[1], m)))

        # ---- 8. 画面で押せる = 本当にできる (状態ごと)
        cases = []
        for name, setup in (("離れている", lambda: reset()), ("来客", lambda: come("guest")), ("相手の家", lambda: come("visit")),
                            ("お出かけ", lambda: meet()), ("お泊り", lambda: (come("guest").update(stay={"t": time.time()}), B.save())),
                            ("留守番", lambda: (come("guest").update(left_t=time.time()), B.save())),
                            ("手伝い", lambda: (come("guest").update(help={"label": "片付け", "h": 2}), B.save()))):
            setup()
            v = app.person_view(cid).get("aim")
            for api, shown in (("ask", bool(v)), ("more", bool(v and v["can_more"]))):
                try:
                    getattr(app.aim, api)(cid)
                    ok = True
                except ValueError:
                    ok = False
                assert ok == shown, (name, api, shown, ok)
            cases.append("%s=%s" % (name, "聞く・引き止め" if v and v["can_more"] else "聞く" if v else "なし"))
            want = {"来客": AM.LABEL["guest"], "お泊り": AM.LABEL["guest"], "相手の家": AM.LABEL["host"], "お出かけ": AM.LABEL["meet"]}.get(name)
            if v:
                assert (v["ask_label"], v["more_label"]) == want, (name, v)
        print("押せる = できる: OK | %s" % " / ".join(cases))

        # ---- 9. 場面ごとの言い方: 相手の家では, 帰るのはあなた (迎える側の言い方で答える). 記録の名前もボタンと同じ
        AM.FIXED_STYLE = "none"
        for name, setup, side in (("来客", lambda: come("guest"), "guest"), ("相手の家", lambda: come("visit"), "host"),
                                  ("相手の家に泊まった朝", lambda: (come("visit").update(stay={"t": time.time()}), B.save()), "host")):
            setup()
            e = app.aim.ask(cid)["entry"]
            want = app.aim.line(char, "aim.host.none" if side == "host" else "aim.none")
            assert want in entry_text({"entry": e}) and e["action_name"] == AM.LABEL[side][0], (name, e)
        come("visit")
        w = app.bonds.with_rec()
        w["until"] = time.time() + 3 * 3600
        B.save()
        r = app.aim.more(cid)
        assert r["key"] == "more.host.still" and app.aim.line(char, "more.host.still") in entry_text(r), r
        print("場面ごとの言い方: OK")
    finally:
        AM.FIXED_STYLE = None
        PT.FIXED = None
        PT.CUT_FIXED = None
        G.INSTANT = inst
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL OK")


if __name__ == "__main__":
    main()
