"""留守番: 家に招いている相手 (お泊りも) を残して一人で出かけても別れない (core/home.py. 一時データ, 画像生成なし).

- 泊まらずに来ている相手を残して外出 / ジョギング: 別れない. 出た時刻 (with.left_t) を残し, 出ている間は離れている
  (bonds.mode が None・そばにいる人に入らない・外から話しかけられない. 以前は別れて相手が帰っていた. お泊りでは外からも一緒の扱いだった)
- 帰ったら: 少しなら「おかえり」(機嫌は動かない), 長く待たせたら「けっこう待ちましたよ」で機嫌が下がる. 帰宅の記録は 1 本だけ
  (いつもの「戻る」の出迎えと二重にしない). 寝ていれば何も言わない
- いられる時間を過ぎても帰らなければ, 先に帰る (メッセージ・機嫌と好感度). 出先で別の人と会っても, 先に帰る
- 仕事に行く・寝るは, 泊まっていなければ今までどおり別れる. お泊りなら仕事に行っても残り, 帰れば機嫌だけ動く
- 上がってすぐ入り直す (15 分以内に同じ種類の 2 度目): 答えは引き直さず「どうぞ」のまま, 2 度目も返事の記録が出る
- 二人で出かけるのは今までどおり (外で会っているに変わる. left_t は残らない)
- 画面を閉じていた間に帰った / 時間が過ぎた (outdoor.check_gap)

    python tools/test_guest_wait.py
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
from core import engine, store  # noqa: E402
from core import geo as G  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("留守番")
        B = app.bonds
        ids = list(app.chars)
        cid = app.settings["active_character"]
        other = next((c for c in ids if c != cid), None) or app.new_character("ふたりめ")["id"]
        sched = app.scheduled_scene
        sleeping = {"on": False}
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=sleeping["on"])
        st = app.state(cid)
        app.life.player_state()["money"] = 50000
        app.life.player_state()["stamina"] = 100
        from core import home as home_mod
        odds0 = home_mod.Home.out_odds
        fix = {"ans": "ok"}           # ひと言の答えを固定 (None なら見込みどおり). app.home は作り直されることがあるので, クラスに当てる
        home_mod.Home.out_odds = lambda self, *a: ({k: 1.0 if k == fix["ans"] else 0.0 for k in ("ok", "no", "leave")} if fix["ans"] else odds0(self, *a))

        def invite(stay=False):
            if B.with_rec():
                B.end(go_home=False)
            app.presence.declare("none", time.time())
            app.presence.rec()["pos"] = "home:me"
            app.presence.save()
            B.set_stage(cid, "visit")
            B.start(cid, "guest")
            st["override"] = app._guest_override("invite_home", time.time())
            st["cooldowns"] = {}
            app.set_params({"affection": 70, "mood": 70, "trust": 60, "energy": 80}, cid)
            if stay:
                B.with_rec()["stay"] = {"t": time.time()}
                B.with_rec()["until"] = time.time() + 12 * 3600
                st["override"] = None       # 泊まる夜: 来客の一時シーンは切れていて, 場面は stay.scene (寝る時間なら寝ている)
            app.save_state(cid)

        def go_out(kind="out"):
            r = app.solo.start(kind, None, "park")
            assert r.get("started") == kind, r
            w = B.with_rec()
            assert w and w["cid"] == cid and w["mode"] == "guest" and w.get("left_t"), w
            assert B.mode(cid) is None and B.company() == [] and not B.together(cid), (B.mode(cid), B.company())
            assert app.context(app.char(cid), st, engine.datetime.now())["apart"]
            return w

        def back(ago_min):
            w = B.with_rec()
            w["left_t"] = time.time() - ago_min * 60
            app.presence.rec()["since"] = w["left_t"]
            n0 = len(app.log(cid))
            r = app.come_back()
            new = app.log(cid)[n0:]
            return r, new

        # ---- 1. 泊まらずに来ている相手を残して外出: 別れない → 少しで帰る
        invite()
        go_out()
        assert app.out_with() is None
        mood0 = st["params"]["mood"]
        r, new = back(15)
        assert B.mode(cid) == "guest" and not B.with_rec().get("left_t"), B.with_rec()
        assert [e["action"] for e in new] == ["_wait_back"], [e["action"] for e in new]
        assert "おかえり" in new[0]["text"] and abs(st["params"]["mood"] - mood0) < 0.5, (new[0]["text"], mood0, st["params"]["mood"])
        print("短い外出: OK |", new[0]["text"])

        # ---- 2. 長く待たせた: 機嫌が下がる
        invite()
        go_out("jog")
        mood0 = st["params"]["mood"]
        r, new = back(120)
        assert [e["action"] for e in new] == ["_wait_back"], [e["action"] for e in new]
        assert st["params"]["mood"] < mood0 - 3, (mood0, st["params"]["mood"])
        assert app.home.last_key == "home.wait_back_long", app.home.last_key
        print("2 時間待たせた: OK | 機嫌 %.1f → %.1f |" % (mood0, st["params"]["mood"]), new[0]["text"])

        # ---- 3. いられる時間を過ぎた: 先に帰る (出ている間に)
        invite()
        go_out()
        aff0 = st["params"]["affection"]
        B.with_rec()["until"] = time.time() - 1
        n0 = len(app.log(cid))
        app.tick(cid)
        assert B.with_rec() is None, B.with_rec()
        new = app.log(cid)[n0:]
        assert [e["action"] for e in new] == ["_wait_gone"] and "📱" in new[0]["text"], new
        assert st["params"]["affection"] < aff0 and (st.get("override") or {}).get("activity") != "guest"
        r = app.come_back()
        assert B.with_rec() is None
        print("時間切れ: OK |", new[0]["text"])

        # ---- 3b. 時間を過ぎてから帰った (tick より先に帰宅): 先に帰っていた
        invite()
        go_out()
        B.with_rec()["until"] = time.time() - 60
        r, new = back(200)
        assert B.with_rec() is None and [e["action"] for e in new] == ["_wait_gone"], [e["action"] for e in new]
        print("時間を過ぎてから帰宅: OK")

        # ---- 4. 出先で別の人と会った: 先に帰る
        invite()
        go_out()
        B.set_stage(other, "contact")
        B.start(other, "meet")
        assert B.with_rec()["cid"] == other
        assert any(e["action"] == "_wait_gone" for e in app.log(cid)[-2:])
        assert (st.get("override") or {}).get("activity") != "guest"
        B.end(go_home=False)
        print("出先で別の人と会った: OK")

        # ---- 5. 仕事: 泊まっていなければ別れる (寝るも今までどおり別れる. 昼の時計では押せないので, ここでは仕事だけ)
        for aid, ps in (("go_work", "work"),):
            invite()
            app.act(aid, cid)
            assert B.with_rec() is None, (aid, B.with_rec())
            print("%s: OK | 別れる" % aid)
            app.presence.declare("none", time.time())

        # ---- 6. お泊り: 外出しても残る. 寝ている間に帰れば何も言わない
        invite(stay=True)
        go_out()
        sleeping["on"] = True
        r, new = back(60)
        assert B.mode(cid) == "guest" and not B.with_rec().get("left_t")
        assert not any(e["action"] == "_wait_back" for e in new), [e["action"] for e in new]
        sleeping["on"] = False
        print("お泊り・寝ている間に帰った: OK | 記録 %s" % [e["action"] for e in new])

        # ---- 6b. お泊りで仕事に行った: 別れず, 帰ったら出迎えは「仕事から帰る」で機嫌だけ動く
        invite(stay=True)
        app.presence.declare("work", time.time() - 5 * 3600)
        assert B.with_rec().get("left_t") and B.mode(cid) is None
        mood0 = st["params"]["mood"]
        n0 = len(app.log(cid))
        app.come_back()
        new = app.log(cid)[n0:]
        assert not any(e["action"] == "_wait_back" for e in new) and st["params"]["mood"] < mood0, ([e["action"] for e in new], mood0, st["params"]["mood"])
        assert B.mode(cid) == "guest" and not B.with_rec().get("left_t")
        print("お泊り・仕事から帰った: OK | 機嫌 %.1f → %.1f" % (mood0, st["params"]["mood"]))

        # ---- 7. 二人で出かける: 今までどおり外で会っているに. left_t は残らない
        invite()
        G.INSTANT = True
        r = app.act("cafe", cid, opts={"quarrel_ok": True})
        if not r.get("disagree"):
            w = B.with_rec()
            assert w and w["mode"] == "meet" and not w.get("left_t"), w
            print("二人で出かける: OK | meet")
        B.end(go_home=False)
        st["override"] = None

        # ---- 9. 出る前のひと言: いってらっしゃい / 引き止める / 自分も帰る. 入浴中はドア越し. 寝ていれば言わない
        def last_ask():
            return next((e for e in reversed(app.log(cid)) if e["action"] == "_ask_out"), None)

        invite()
        fix["ans"] = "ok"
        n0 = len(app.log(cid))
        go_out()
        e = last_ask()
        assert e and app.log(cid).index(e) >= n0 and app.home.last_key == "home.out_ok", (e, app.home.last_key)
        assert not any(x["action"] == "go_out" for x in app.log(cid)[n0:]), "ひと言のあとに「出かける」の反応を重ねない"
        print("ひと言・いってらっしゃい: OK |", e["text"])
        app.come_back()

        invite()
        fix["ans"] = "no"
        r = app.solo.start("out", None, "park")
        assert r.get("refused") and not r.get("started") and "引き止められて" in r["done"], r
        assert app.presence.rec()["mode"] == "none" and B.mode(cid) == "guest" and not B.with_rec().get("left_t")
        print("ひと言・引き止める: OK |", last_ask()["text"], "|", r["done"])
        r = app.solo.start("walk", None, None)          # 以前の「一人で散歩」も同じ
        assert r.get("refused"), r

        fix["ans"] = "leave"
        r = app.solo.start("out", None, "park")
        assert r.get("started") == "out" and B.with_rec() is None, (r, B.with_rec())
        assert (st.get("override") or {}).get("activity") != "guest"
        print("ひと言・自分も帰る: OK |", last_ask()["text"])
        app.come_back()

        invite()
        fix["ans"] = "ok"
        st["override"] = dict(st["override"], activity="bath", label="入浴中", busy=True)
        go_out()
        assert "浴室のドア越し" in last_ask()["text"], last_ask()["text"]
        print("ひと言・入浴中: OK |", last_ask()["text"])
        app.come_back()

        invite(stay=True)
        sleeping["on"] = True
        n0 = len(app.log(cid))
        go_out()
        assert not any(x["action"] == "_ask_out" for x in app.log(cid)[n0:])
        sleeping["on"] = False
        app.come_back()
        print("ひと言・寝ている: OK | 声をかけずに出る")

        # 見込み: 寂しい・離れるのが苦手 → 引き止めやすい. 機嫌が悪い → 帰りやすい. 泊まりは帰りにくい. 重ねて言うと帰るほうへ
        fix["ans"] = None
        invite()
        w = B.with_rec()
        char = app.char(cid)
        base = app.home.out_odds(char, st, w, time.time())
        app.set_params({"loneliness": 90, "affection": 95}, cid)
        lonely = app.home.out_odds(char, st, w, time.time())
        app.set_params({"loneliness": 20, "affection": 70, "mood": 15}, cid)
        sour = app.home.out_odds(char, st, w, time.time())
        w["stay"] = {"t": time.time()}
        sour_stay = app.home.out_odds(char, st, w, time.time())
        w.pop("stay")
        app.set_params({"loneliness": 90, "affection": 95, "mood": 70}, cid)
        calm = app.home.out_odds(char, st, w, time.time())
        st["ask_out"] = {"t": time.time(), "ans": "no", "group": "out"}
        again = app.home.out_odds(char, st, w, time.time())
        st.pop("ask_out")
        assert lonely["no"] > base["no"] and sour["leave"] > base["leave"] and sour_stay["leave"] < sour["leave"], (base, lonely, sour, sour_stay)
        assert again["leave"] > calm["leave"] and again["no"] < calm["no"], (calm, again)
        assert all(abs(sum(o.values()) - 1) < 1e-9 and min(o.values()) >= 0 for o in (base, lonely, sour, sour_stay, again))
        print("見込み: OK | ふつう %s / 寂しい %s / 機嫌が悪い %s / 泊まり %s / 重ねて %s" % tuple(
            "%d:%d:%d" % tuple(round(o[k] * 100) for k in ("ok", "no", "leave")) for o in (base, lonely, sour, sour_stay, again)))
        # 実際に答えが散らばる (くじ)
        cnt = {"ok": 0, "no": 0, "leave": 0}
        app.set_params({"loneliness": 70, "affection": 85, "mood": 35}, cid)
        for _ in range(60):
            invite()
            app.set_params({"loneliness": 70, "affection": 85, "mood": 35}, cid)
            r = app.solo.start("out", None, "park")
            cnt["no" if r.get("refused") else "leave" if B.with_rec() is None else "ok"] += 1
            if r.get("started"):
                app.come_back()
        assert all(cnt.values()), cnt
        print("くじ 60 回: OK | %s" % cnt)
        fix["ans"] = "ok"

        # ---- 10. 家でする一人のこと (家事など) も, 招いた相手にひと言: どうぞ / 今はしないで / 帰る
        def chores(tell=True):
            st.pop("ask_out", None)
            return app.solo.start("chores", None, None, tell=tell)

        for ans, key in (("ok", "home.busy_ok"), ("no", "home.busy_no"), ("leave", "home.busy_leave")):
            invite()
            fix["ans"] = ans
            r = chores()
            assert app.home.last_key == key, (ans, app.home.last_key)
            assert "家事するね" in last_ask()["text"], last_ask()["text"]
            if ans == "no":
                assert r.get("refused") and "今はしないで" in r["done"] and app.presence.rec()["mode"] == "none", r
            else:
                assert r.get("started") == "chores", r
                assert (B.with_rec() is None) == (ans == "leave"), (ans, B.with_rec())
                app.come_back()
            print("家事・招いた相手 %s: OK | %s" % (ans, last_ask()["text"]))
        fix["ans"] = "ok"

        # ---- 10b. 上がってすぐ入り直す (15 分以内の 2 度目): 答えは引き直さないが, 2 度目も返事の記録が出る (12/13 不具合: 反応がなかった)
        invite()
        st.pop("ask_out", None)
        n0 = len(app.log(cid))
        r1 = app.solo.start("bath", None, None)
        assert r1.get("started") == "bath" and r1.get("done"), r1
        app.come_back()
        fix["ans"] = "no"                       # 2 度目は引き直さない (くじが「今はしないで」でも, さっきの「どうぞ」のまま)
        r2 = app.solo.start("bath", None, None)
        asks = [x for x in app.log(cid)[n0:] if x["action"] == "_ask_out"]
        assert r2.get("started") == "bath" and r2.get("done") and len(asks) == 2, (r2, [x["text"] for x in asks])
        assert app.home.last_key == "home.busy_ok", app.home.last_key
        app.come_back()
        fix["ans"] = "ok"
        print("入り直す・招いた相手: OK |", r2["done"])

        # ---- 11. 声をかけずに始める: 記録もひと言もなく, その間だけ相手の寂しさが募る (好感度が低いほど弱い)
        invite()
        n0 = len(app.log(cid))
        r = chores(tell=False)
        assert r.get("started") == "chores" and not any(e["action"] in ("_ask_out", "go_busy") for e in app.log(cid)[n0:])
        assert app.presence.rec().get("untold") == cid
        char = app.char(cid)
        app.set_params({"affection": 80, "loneliness": 30}, cid)
        u_hi = app.home.untold_lonely(char, st, time.time())
        app.set_params({"affection": 20}, cid)
        u_lo = app.home.untold_lonely(char, st, time.time())
        assert u_hi > u_lo > 0, (u_hi, u_lo)
        app.set_params({"affection": 80, "loneliness": 30}, cid)
        l0 = st["params"]["loneliness"]
        app._step(char, st, engine.datetime.now(), 1.0)
        l_untold = st["params"]["loneliness"] - l0
        app.come_back()
        assert not app.presence.rec().get("untold") and app.home.untold_lonely(char, st, time.time()) == 0
        chores(tell=True)
        app.set_params({"affection": 80, "loneliness": 30}, cid)
        l0 = st["params"]["loneliness"]
        app._step(char, st, engine.datetime.now(), 1.0)
        l_told = st["params"]["loneliness"] - l0
        app.come_back()
        assert l_untold > l_told + 0.5, (l_untold, l_told)
        print("黙って家事: OK | 寂しさ 1 時間で %+.1f（声をかけたら %+.1f）・好感度 80 で %.2f/時, 20 で %.2f/時" % (l_untold, l_told, u_hi, u_lo))

        # 黙って出かけた留守番: 待たせた時間が最初から響く (20 分でも機嫌が下がる)
        invite()
        r = app.solo.start("out", None, "park", tell=False)
        assert B.with_rec().get("left_untold") and B.with_rec().get("left_t")
        mood0 = st["params"]["mood"]
        r, new = back(20)
        assert st["params"]["mood"] < mood0, (mood0, st["params"]["mood"])
        print("黙って出かけた: OK | 20 分で機嫌 %.1f → %.1f" % (mood0, st["params"]["mood"]))

        # ---- 12. 同居相手: どうぞ = いつもの「作業するね」の反応 / 今はしないで. 帰るとは言わない
        if B.with_rec():
            B.end(go_home=False)
        st["override"] = None
        app.presence.declare("none", time.time())
        B.set_stage(cid, "live")
        app.set_params({"affection": 80, "mood": 70, "loneliness": 30}, cid)
        assert B.mode(cid) == "home", B.mode(cid)
        fix["ans"] = "ok"
        n0 = len(app.log(cid))
        r = chores()
        acts = [e["action"] for e in app.log(cid)[n0:]]
        assert r.get("started") == "chores" and "go_busy" in acts and "_ask_out" not in acts, (r, acts)
        app.come_back()
        fix["ans"] = "no"
        r = chores()
        assert r.get("refused") and app.home.last_key == "home.live_busy_no", (r, app.home.last_key)
        r = app.solo.start("out", None, "park")
        assert r.get("refused") and app.home.last_key == "home.live_out_no", (r, app.home.last_key)
        fix["ans"] = None
        app.set_params({"mood": 5, "loneliness": 95, "affection": 99}, cid)
        o = app.home.out_odds(app.char(cid), st, None, time.time(), "home", True)
        assert o["leave"] == 0 and o["no"] > 0, o
        fix["ans"] = "ok"
        app.set_params({"mood": 70, "loneliness": 30}, cid)
        print("同居相手: OK | どうぞは「作業するね」の反応・今はしないで（家事・外出）・帰るとは言わない")

        # 内職も同じ: 今はしないで → 始めない. 黙って始めたら寂しさの印
        fix["ans"] = "no"
        st.pop("ask_out", None)
        r = app.task_start("mines", "easy", tell=True)
        assert r.get("refused") and not app.task_active(), r
        r = app.task_start("mines", "easy", tell=False)
        assert r.get("token") and app.presence.rec().get("untold") == cid, r
        app.tasks.clear()
        app._task_save()
        app.presence.declare("none", time.time())
        fix["ans"] = "ok"
        print("内職: OK | 今はしないで → 始めない・黙って始めたら寂しさの印")

        # ---- 13. 「またね」(席を外す) はなくした. 離れたままのセーブは戻る. 黙って閉じても寂しさは増えない
        assert not any(p0["id"] == "leave" for p0 in app.solo.view()["plain"])
        try:
            app.solo.start("leave")
            raise AssertionError("席を外すが始まった")
        except (ValueError, KeyError):
            pass
        app.presence.rec()["mode"] = "left"
        assert app.presence.rec()["mode"] == "none", "離れたままのセーブは戻る"
        app.presence.rec()["beat"] = time.time() - 3 * 3600
        assert app.presence.at(time.time()) == "gone" and app.presence.effects(time.time()) == {}
        app.presence.rec()["beat"] = time.time()
        B.set_stage(cid, "visit")
        print("またね: OK | なくした・離れたままのセーブは戻る・黙って閉じても寂しさは増えない")

        # ---- 8. 画面を閉じていた間に帰った / 時間が過ぎた
        # 閉じていた間の過ごし方 (オフライン) が無い: 閉じた所から家に帰った → いる時間のうちなら待っていた.
        # オフラインあり: 出先から次の予定へ (家に寄らない) → 先に帰っていた. いる時間を過ぎていても先に帰っていた
        for label, until_after, off in (("帰ったとき待っていた", 6 * 3600, False), ("先に帰っていた", 60, False),
                                        ("オフラインで出先から次へ", 6 * 3600, True)):
            app.save_settings({"offline": {"enabled": off}})
            invite()
            go_out()
            t0 = time.time() - 3 * 3600
            B.with_rec()["left_t"] = t0
            B.with_rec()["until"] = t0 + until_after
            p = app.presence.rec()
            p["since"] = t0
            p["beat"] = t0 + 600
            p.pop("travel", None)
            p["pos"] = "park"
            app.presence.save()
            res = app.outdoor.check_gap()
            assert B.with_rec() is None, (label, B.with_rec())
            text = (res or {}).get("text") or ""
            word = "待っていて" if until_after > 3600 and not off else "先に帰っていた"
            assert word in text, (label, text)
            print("閉じていた間・%s: OK | %s" % (label, text[:80]))

        app.scheduled_scene = sched
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
