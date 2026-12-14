"""招いた相手がいるときの料理 (一時データ, 画像生成なし).
以前は, 料理を始めると誰かとすることが全部止まり, 相手からの話しかけも作業中と同じく 1/4 に減り, 応じると料理が途中でやめた扱いになっていた.

- 料理中でも「会話」「見る」の分類のコマンドは押せて (available の ok), 実際にでき (act), 料理は続く
- ふれあい・あそび・移動・お世話などは今までどおり止まる (理由に「料理をやめる」). 押せない = 本当にできない
- 画面に出す止まる理由 (blocked_view の social) は「話す・見ることはできます」と言う
- 相手が話しかけてくる度合い (presence.eagerness) は, 料理中は作業中のように下げない (ふつうの作業中は今までどおり下げる)
- 相手からの話しかけに応じても, 料理は続く
- 料理を終えたあと (食事中) は今までどおり何でも話せる (食べながら話すのはかまわない)

    python tools/test_cook_guest.py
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
from core import engine, solo as solo_mod, store  # noqa: E402
from core import body as body_mod  # noqa: E402
from core.items import KITCHEN  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(11)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("料理と来客")
        app.items.ps()["items"].update({k: 1 for k in KITCHEN})
        B = app.bonds
        cid = app.settings["active_character"]
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=False)
        st = app.state(cid)
        app.life.player_state()["money"] = 50000
        app.life.player_state()["stamina"] = 100
        from core import home as home_mod
        home_mod.Home.out_odds = lambda self, *a: {"ok": 1.0, "no": 0.0, "leave": 0.0}     # 「ちょっとご飯作るね」には「どうぞ」

        def invite():
            app.presence.declare("none", time.time())
            app.presence.rec()["pos"] = "home:me"
            app.presence.save()
            B.set_stage(cid, "visit")
            B.start(cid, "guest")
            st["override"] = app._guest_override("invite_home", time.time())
            st["cooldowns"] = {}
            app.set_params({"affection": 75, "mood": 70, "trust": 60, "energy": 80, "loneliness": 30, "boredom": 30}, cid)
            app.save_state(cid)

        def start_cook():
            for slot in next(d for d in body_mod.DISHES if d[0] == "oyakodon")[2]:
                app.items.add(slot[0] if isinstance(slot, tuple) else slot, 1)
            for _ in range(10):
                st.pop("ask_out", None)
                r = app.body.cook("oyakodon", time.time())
                if r.get("started"):
                    break
            assert app.solo.cooking(), r

        def av():
            return app.available(app.char(cid), app.state(cid), engine.datetime.now())

        invite()
        start_cook()
        assert B.mode(cid) == "guest", "料理を始めても相手は帰らない"
        why = app.blocked_view()["social"]
        assert why and "話す・見ることはできます" in why, why
        a = av()
        cats = {x["id"]: x.get("category") for x in app.actions}
        side = [k for k, v in a.items() if cats.get(k) in solo_mod.COOK_SIDE and v["ok"]]
        assert "talk" in side and "look" in side, side
        for k, v in a.items():               # 会話・見る以外で押せるものは無い (止まる理由は「料理をやめる」)
            if cats.get(k) not in solo_mod.COOK_SIDE and cats.get(k) != "連絡":
                assert not v["ok"], (k, cats.get(k), v)
        blocked_some = [k for k, v in a.items() if cats.get(k) not in solo_mod.COOK_SIDE and "料理をやめる" in (v.get("why") or "")]
        assert {"hug", "game"} & set(blocked_some), blocked_some
        print("押せる: 会話・見る %d 個 | 止まる: %d 個（ハグ・ゲームなど）" % (len(side), len(blocked_some)))

        # 押せる = 本当にできる. 料理は続く
        t_before = app.solo.cooking()["t"]
        for aid in ("talk", "look"):
            st["cooldowns"] = {}
            app.act(aid, cid)
            sl = app.solo.cooking()
            assert sl and sl["t"] == t_before, "%s で料理が止まった" % aid
        # 押せない = 本当にできない
        for aid in blocked_some[:5]:
            try:
                app.act(aid, cid)
                raise AssertionError("料理中に %s ができた" % aid)
            except ValueError as e:
                assert "料理" in str(e), (aid, str(e))
        assert app.solo.cooking(), "止まるコマンドを試しても料理は続いている"
        print("会話・見るをしても料理は続く: OK")

        # 話しかけてくる度合い: 料理中は下げない. ふつうの作業中は今までどおり下げる
        ctx = app.context(app.char(cid), st, engine.datetime.now())
        assert ctx.get("presence") == "busy", ctx.get("presence")
        e_cook = app.presence.eagerness(dict(ctx, absent=1))
        e_free = app.presence.eagerness(dict(ctx, presence="here", absent=1))
        assert abs(e_cook - e_free) < 1e-9, (e_cook, e_free)

        # 相手からの話しかけに応じても, 料理は続く
        st.pop("approach", None)
        st["ap_last"] = {}
        e = app.presence.fire(app.char(cid), st, time.time(), ctx, force="chat")
        assert e and st.get("approach"), "話しかけが出ない"
        app.answer_approach("accept", cid)
        assert app.solo.cooking() and app.solo.cooking()["t"] == t_before, "話しかけに応じたら料理が止まった"
        print("話しかけの度合い: 料理中 %.2f = ふだん %.2f | 応じても料理は続く: OK" % (e_cook, e_free))

        # ふつうの作業中 (休む) は今までどおり下げる
        app.presence.back()
        app.presence.rec().pop("meal", None)
        app.presence.save()
        r = app.solo.start("rest")
        assert r.get("started") == "rest", r
        ctx2 = app.context(app.char(cid), st, engine.datetime.now())
        assert app.presence.eagerness(dict(ctx2, absent=1)) < app.presence.eagerness(dict(ctx2, presence="here", absent=1))
        assert app.blocked("social", app.action("talk")), "休んでいる途中は今までどおり (話しかけると休むのを終える側の作り)"
        print("ふつうの作業中は今までどおり: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
