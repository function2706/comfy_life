"""留守番: 家に招いている相手 (お泊りも) を残して一人で出かけても別れない (core/home.py. 一時データ, 画像生成なし).

- 泊まらずに来ている相手を残して外出 / ジョギング: 別れない. 出た時刻 (with.left_t) を残し, 出ている間は離れている
  (bonds.mode が None・そばにいる人に入らない・外から話しかけられない. 以前は別れて相手が帰っていた. お泊りでは外からも一緒の扱いだった)
- 帰ったら: 少しなら「おかえり」(機嫌は動かない), 長く待たせたら「けっこう待ちましたよ」で機嫌が下がる. 帰宅の記録は 1 本だけ
  (いつもの「戻る」の出迎えと二重にしない). 寝ていれば何も言わない
- いられる時間を過ぎても帰らなければ, 先に帰る (メッセージ・機嫌と好感度). 出先で別の人と会っても, 先に帰る
- 仕事に行く・寝るは, 泊まっていなければ今までどおり別れる. お泊りなら仕事に行っても残り, 帰れば機嫌だけ動く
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
        B, H = app.bonds, app.home
        ids = list(app.chars)
        cid = app.settings["active_character"]
        other = next((c for c in ids if c != cid), None) or app.new_character("ふたりめ")["id"]
        sched = app.scheduled_scene
        sleeping = {"on": False}
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=sleeping["on"])
        st = app.state(cid)
        app.life.player_state()["money"] = 50000
        app.life.player_state()["stamina"] = 100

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
        assert "待ちました" in new[0]["text"], new[0]["text"]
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
