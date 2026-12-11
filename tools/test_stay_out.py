"""お泊り中に一人で外出 (12/06. core/stay.py の「一人で外出」). 一時データ, 画像生成なし. 数秒.

  1. 泊まらずに相手の家に来ている: 一人の外出はできない (画面の out_ok・地図の out_with・本当に始めるか が一致)
  2. 泊まっている: 外出の種類だけ通る (家ですること・家への行き先は通らない). 画面 = 本当にできる を種類ごとに突き合わせ
  3. 声をかけて出る: 相手の家で待つ (left_t). 出ている間は離れている (mode・そばにいる人・out_with・場所). 戻る先は相手の家
  4. 少しで戻る → 「おかえり」(泊めている側のセリフ). 長く待たせる → 機嫌が下がる. 記録は 1 本だけ
  5. 引き止められる → 出ない. 「じゃあ帰ったら」→ 泊まりは終わり, 相手の家から出かける
  6. 朝 (帰る時刻) までに戻らない → 泊まりが終わる (メッセージ). そのあと戻る先は自分の家
  7. 移動に時間がかかるとき: 戻る先は相手の家 (帰り道・着いた文・画面の戻る先の名前). 出先から地図で相手の家を選ぶ = 戻る.
     出先から別の行き先へ移るとき, 家にいる相手に声をかけ直さない (招いた相手の留守番も同じ)
  8. 戻る途中で泊まりが終わった: 相手の家の前に着いただけ (自分の家に瞬間移動しない)
  9. 画面を閉じていた (outdoor.check_gap): 朝より前に戻れていれば泊まりは続く / 開いたのが朝を過ぎていれば泊まって別れた
 10. 開き直し (App を作り直す) でも, 出ていること・戻る先は残る

    python tools/test_stay_out.py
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
from core import solo as solo_mod  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)

OUT_KINDS = set(solo_mod.STEP_OUT_KINDS)


def main():
    random.seed(11)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("お泊りの外出")
        B = app.bonds
        ids = list(app.chars)
        cid = app.settings["active_character"]
        other = next((c for c in ids if c != cid), None) or app.new_character("ふたりめ")["id"]
        sched = app.scheduled_scene
        sleeping = {"on": False}
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=sleeping["on"])
        st = app.state(cid)
        name = app.char(cid).get("name", "")
        app.life.player_state()["money"] = 50000
        app.life.player_state()["stamina"] = 100
        from core import home as home_mod
        odds0 = home_mod.Home.out_odds
        fix = {"ans": "ok"}
        home_mod.Home.out_odds = lambda self, *a: ({k: 1.0 if k == fix["ans"] else 0.0 for k in ("ok", "no", "leave")} if fix["ans"] else odds0(self, *a))
        asks = {"n": 0}
        ask0 = home_mod.Home.ask

        def ask_count(self, *a, **k):
            asks["n"] += 1
            return ask0(self, *a, **k)
        home_mod.Home.ask = ask_count
        HOME = "home:" + cid

        def visit(stay=True):
            G.INSTANT = True
            if B.with_rec():
                B.end(go_home=False)
            app.presence.declare("none", time.time())
            app.presence.rec()["pos"] = HOME
            app.presence.save()
            B.set_stage(cid, "visit")
            B.start(cid, "visit")
            st["override"] = None
            st["cooldowns"] = {}
            app.set_params({"affection": 75, "mood": 70, "trust": 65, "energy": 80}, cid)
            w = B.with_rec()
            w["until"] = time.time() + 12 * 3600
            if stay:
                w["stay"] = {"t": time.time()}
            B.save()
            app.save_state(cid)
            fix["ans"] = "ok"
            return w

        def kinds_ok():
            return {k["id"]: k["out_ok"] for k in app.solo.view()["kinds"]}

        def can_start(kind, place):
            """画面の可否 (blocked と out_ok の組み合わせ. static/app.js の blk) と, 本当に始められるか."""
            v = app.solo.view()
            bl = app.blocked("solo")
            shown = not (bl and not (kinds_ok().get(kind) and bl == v["out_with"]))
            return shown

        # ---- 1. 泊まらずに来ている: 出られない
        visit(stay=False)
        assert "来ている途中" in (app.out_with() or ""), app.out_with()
        assert not any(kinds_ok().values()), kinds_ok()
        assert app.outdoor.view().get("out_with"), "地図でも出られない"
        for kind in sorted(OUT_KINDS):
            assert not can_start(kind, "park")
            try:
                app.solo.start(kind, None, "park" if kind in ("out", "jog") else None)
                raise AssertionError("泊まらずに来ているのに出られた: %s" % kind)
            except ValueError:
                pass
        print("泊まらずに来ている: OK | %s" % app.out_with())

        # ---- 2. 泊まっている: 外出の種類だけ (画面 = 本当にできる)
        visit()
        ok = kinds_ok()
        assert {k for k, v in ok.items() if v} == OUT_KINDS & set(ok), ok
        assert "泊めてもらっています" in app.out_with(), app.out_with()
        assert app.outdoor.view().get("out_with") is None
        for kind, v in ok.items():
            assert can_start(kind, "park") == v, (kind, v)
        for kind in ("read", "rest", "chores"):          # 家ですることは, 相手の家ではしない
            try:
                app.solo.start(kind)
                raise AssertionError("相手の家で家のことを始められた: %s" % kind)
            except ValueError:
                pass
        for pl in ("home:me", HOME):                     # 家への行き先は選べない
            try:
                app.solo.start("out", None, pl)
                raise AssertionError("泊まっている間に家へ出かけられた: %s" % pl)
            except ValueError:
                pass
        wh = app.outdoor.view(time.time()).get("with_home") or {}      # 地図でも, 家は「行く」を押せない (以前は押せて, 押すと断られた)
        assert "home:me" in wh and HOME in wh, wh
        assert B.with_rec() and B.with_rec().get("stay") and not B.with_rec().get("left_t")
        print("泊まっている: 外出の種類だけ OK | 通る %s" % sorted(k for k, v in ok.items() if v))

        # 種類ごとに, 本当に出られて, 出ている間は離れている
        for kind in sorted(OUT_KINDS):
            visit()
            n0 = asks["n"]
            r = app.solo.start(kind, None, "park" if kind in ("out", "jog") else None)
            assert r.get("started") in (kind, "out"), (kind, r)
            assert asks["n"] == n0 + 1, "声をかけてから出る"
            w = B.with_rec()
            assert w and w["mode"] == "visit" and w.get("stay") and w.get("left_t"), w
            assert B.mode(cid) is None and B.company() == [] and not B.together(cid), (B.mode(cid), B.company())
            assert app.out_with() is None and app.activity.out_with() is None
            assert app.geo.base() == HOME and app.geo.where() != HOME, (app.geo.base(), app.geo.where())
            assert app.context(app.char(cid), st, engine.datetime.now())["apart"]
            assert app.presence.view(time.time()).get("base_label") == app.places.label(HOME)
        print("種類ごとに出られる・出ている間は離れている: OK (%d 種)" % len(OUT_KINDS))

        def back(ago_min):
            w = B.with_rec()
            w["left_t"] = time.time() - ago_min * 60
            app.presence.rec()["since"] = w["left_t"]
            n0 = len(app.log(cid))
            r = app.come_back()
            return r, app.log(cid)[n0:]

        # ---- 3〜4. 少しで戻る / 長く待たせる
        visit()
        app.solo.start("walk")
        mood0 = st["params"]["mood"]
        r, new = back(15)
        assert B.mode(cid) == "visit" and not B.with_rec().get("left_t") and B.with_rec().get("stay"), B.with_rec()
        assert [e["action"] for e in new] == ["_wait_back"], [e["action"] for e in new]
        assert app.home.last_key == "home.host_wait_back", app.home.last_key
        assert abs(st["params"]["mood"] - mood0) < 0.5 and app.geo.where() == HOME
        print("少しで戻る: OK |", new[0]["text"])

        visit()
        app.solo.start("jog", None, "park")
        mood0 = st["params"]["mood"]
        r, new = back(150)
        assert [e["action"] for e in new] == ["_wait_back"], [e["action"] for e in new]
        assert app.home.last_key == "home.host_wait_back_long", app.home.last_key
        assert st["params"]["mood"] < mood0 - 3, (mood0, st["params"]["mood"])
        assert "泊まりに来たのに出かけて" in str(st.get("reasons")), "不満の心当たりに残る"
        print("長く待たせた: OK | 機嫌 %.1f → %.1f |" % (mood0, st["params"]["mood"]), new[0]["text"])

        # ---- 5. 引き止め / 「じゃあ帰ったら」
        visit()
        fix["ans"] = "no"
        r = app.solo.start("walk")
        assert r.get("refused") and app.presence.rec()["mode"] == "none" and B.mode(cid) == "visit", r
        assert app.home.last_key == "home.host_out_no", app.home.last_key
        print("引き止められた: OK |", r["text"])
        visit()
        fix["ans"] = "leave"
        r = app.solo.start("walk")
        assert B.with_rec() is None and app.presence.rec()["mode"] == "out", (B.with_rec(), app.presence.rec()["mode"])
        assert app.home.last_key == "home.host_out_leave", app.home.last_key
        assert app.geo.base() == "home:me"
        app.come_back()
        print("じゃあ帰ったら: OK | 泊まりは終わり, 戻る先は自分の家")

        # ---- 6. 朝までに戻らない
        visit()
        app.solo.start("walk")
        aff0 = st["params"]["affection"]
        B.with_rec()["until"] = time.time() - 1
        n0 = len(app.log(cid))
        app.tick(cid)
        assert B.with_rec() is None, B.with_rec()
        new = app.log(cid)[n0:]
        assert [e["action"] for e in new] == ["_wait_gone"] and "📱" in new[0]["text"], new
        assert app.home.last_key == "home.host_wait_gone" and st["params"]["affection"] < aff0
        assert app.geo.base() == "home:me"
        app.come_back()
        print("朝までに戻らない: OK |", new[0]["text"])

        # 朝を過ぎてから戻った (tick より先に)
        visit()
        app.solo.start("walk")
        B.with_rec()["until"] = time.time() - 60
        r, new = back(300)
        assert B.with_rec() is None and [e["action"] for e in new] == ["_wait_gone"], [e["action"] for e in new]
        print("朝を過ぎてから戻った: OK")

        # 出先で別の人と会った: 泊まりは終わる
        visit()
        app.solo.start("walk")
        B.set_stage(other, "contact")
        B.start(other, "meet")
        assert B.with_rec()["cid"] == other and any(e["action"] == "_wait_gone" for e in app.log(cid)[-2:])
        B.end(go_home=False)
        app.presence.declare("none", time.time())
        print("出先で別の人と会った: OK")

        # ---- 7. 移動に時間がかかる: 戻る先は相手の家
        visit()
        G.INSTANT = False
        r = app.solo.start("out", None, "park")
        tr = app.presence.rec().get("travel")
        assert tr and tr["from"] == HOME, tr
        app.geo.tick(tr["arr"] + 1)                     # 公園に着く
        assert app.geo.where() == "park", app.geo.where()
        n0 = asks["n"]
        r = app.solo.move("cafe" if "cafe" in app.places.out_choices() else "mall")    # 出先から別の行き先へ: 声をかけ直さない
        assert asks["n"] == n0, "出先から移るときに, 家の相手へ声をかけ直した"
        tr = app.presence.rec().get("travel")
        app.geo.tick(tr["arr"] + 1)
        r = app.solo.move(HOME)                          # 地図で相手の家を選ぶ = 戻る
        tr = app.presence.rec().get("travel")
        assert tr and tr["dir"] == "home" and tr["to"] == HOME, tr
        tv = app.geo.view()
        assert tv["label"] == app.places.label(HOME), tv["label"]
        assert app.presence.view(time.time()).get("base_label") == app.places.label(HOME)
        try:
            app.come_back()
            raise AssertionError("戻る途中にもう一度戻れた")
        except ValueError as e:
            assert app.places.label(HOME) in str(e), e
        n0 = len(app.log(cid))
        res = app.geo.tick(tr["arr"] + 1)
        assert "戻った" in res["text"] and app.places.label(HOME) in res["text"], res["text"]
        assert B.mode(cid) == "visit" and not B.with_rec().get("left_t") and app.geo.where() == HOME
        assert [e["action"] for e in app.log(cid)[n0:]] == ["_wait_back"], [e["action"] for e in app.log(cid)[n0:]]
        print("移動して戻る: OK |", res["text"])

        # 招いた相手の留守番でも, 出先から移るときに声をかけ直さない (同じ穴)
        if B.with_rec():
            B.end(go_home=False)
        G.INSTANT = True
        app.presence.declare("none", time.time())
        app.presence.rec()["pos"] = "home:me"
        B.start(cid, "guest")
        st["override"] = app._guest_override("invite_home", time.time())
        app.solo.start("out", None, "park")
        n0 = asks["n"]
        app.solo.move("mall")
        assert asks["n"] == n0, "招いた相手に声をかけ直した"
        assert B.with_rec().get("left_t")
        app.come_back()
        print("招いた相手の留守番・出先から移る: OK")

        # ---- 8. 戻る途中で泊まりが終わった: 相手の家の前に着いただけ
        visit()
        G.INSTANT = False
        app.solo.start("out", None, "park")
        app.geo.tick(app.presence.rec()["travel"]["arr"] + 1)
        r = app.come_back()
        tr = app.presence.rec().get("travel")
        assert tr and tr["to"] == HOME
        B.with_rec()["until"] = time.time() - 1
        app.tick(cid)                                    # 朝になった: 泊まりは終わる
        assert B.with_rec() is None
        res = app.geo.tick(tr["arr"] + 1)
        p = app.presence.rec()
        assert p["mode"] == "out" and ((p.get("solo") or {}).get("door") or {}).get("cid") == cid, p
        assert app.geo.where() == HOME, app.geo.where()
        app.presence.declare("none", time.time())
        print("戻る途中で泊まりが終わった: OK |", res.get("text"))

        # ---- 9. 画面を閉じていた
        for case in ("before_morning", "after_morning"):
            visit()
            G.INSTANT = True
            app.solo.start("out", None, "park")
            w = B.with_rec()
            t0 = time.time() - 2 * 3600
            w["left_t"] = t0
            p = app.presence.rec()
            p["since"] = t0
            p["beat"] = t0 + 600
            w["until"] = time.time() + 6 * 3600 if case == "before_morning" else time.time() - 1800
            # 朝は泊まると決めた時刻からも計算し直す (outdoor._with_leave): 朝を過ぎた形にするなら, 決めたのも前の晩に
            w["stay"] = {"t": t0 - 3600 if case == "before_morning" else time.time() - 2 * 86400}
            B.save()
            res = app.outdoor.check_gap()
            if case == "before_morning":
                assert B.with_rec() and B.mode(cid) == "visit" and not B.with_rec().get("left_t"), B.with_rec()
                assert app.presence.rec()["mode"] == "none" and app.geo.where() == HOME
            else:
                assert B.with_rec() is None, B.with_rec()
            print("画面を閉じていた (%s): OK | %s" % (case, (res or {}).get("text")))

        # ---- 10. 開き直し: 出ていること・戻る先が残る
        visit()
        app.solo.start("walk")
        app = engine.App()
        B = app.bonds
        assert B.with_rec().get("left_t") and app.geo.base() == HOME and B.mode(cid) is None
        app.come_back()
        assert B.mode(cid) == "visit" and not B.with_rec().get("left_t")
        print("開き直し: OK")

        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
