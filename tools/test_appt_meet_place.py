"""約束の場所で会ったお出かけ (1.5.0 の直し):
- 会ったら二人ともその場所にいる: 家からの移動は入らない (移動中にならない・余計な運賃を払わない). 手をつなぐ・移動のコマンドもすぐできる (一時データ)

    python tools/test_appt_meet_place.py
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
from core import engine, geo as G, store  # noqa: E402
from core import parting as _parting  # noqa: E402
_parting.FIXED = "ok"      # 別れぎわは必ず応じる (引き止めは test_parting で)
from testclock import fix_noon  # noqa: E402

fix_noon(engine)
G.INSTANT = False


def main():
    random.seed(8)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("約束の場所")
        cid = app.settings["active_character"]
        app.bonds.set_stage(cid, "contact")
        if app.bonds.with_rec():
            app.bonds.end(go_home=False)
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=False)
        A, B, P, L = app.appoint, app.bonds, app.presence, app.life
        st = app.state(cid)
        app.set_params({"affection": 70, "mood": 70, "energy": 80, "sleepiness": 0}, cid)
        L.player_state()["money"] = 100000

        def make(t, place="aquarium", do="aquarium"):
            x = {"id": "x%d" % random.randint(0, 1 << 30), "cid": cid, "t": t, "place": place, "do": do, "by": "me",
                 "status": "set", "made": t - 86400, "plan": {"noshow": False, "late": 0, "cancel_checked": True}}
            A.all().append(x)
            A.save()
            return x

        def arrive(x):
            A.go(x["id"])
            tr = app.geo.travel()
            if tr:
                with app.lock:
                    app.geo.tick(tr["arr"] + 1)
            for r in app.kakeibo.rec()["raw"]:                   # 向かったときの交通費は, 会うより前 (本当の遊びでは数十分前)
                if r["t"] > time.time() - 600:
                    r["t"] -= 1800
            x["t"] = time.time() - 1
            n0 = len(app.kakeibo.rec()["raw"])
            A.live(time.time())
            assert x["status"] == "met" and B.mode(cid) == "meet", x["status"]
            return [r for r in app.kakeibo.rec()["raw"][n0:] if r["c"] == "transport"]       # 会ったときに払った交通費

        # ---- 1. 直したあと: 会ったらそこにいる. 移動は入らない
        x = make(time.time() + 3600)
        fares = arrive(x)
        ov = st["override"]
        now = time.time()
        assert ov["place"] == "aquarium" and not ov.get("trips") and not app.outing_trip(st, now) and not app.outing_moving(st, now), ov
        assert app.geo.where() == "aquarium"
        assert not fares, fares
        av = app.person_view(cid)["available"]
        assert av["hold_hands"]["ok"] and av["cafe"].get("move_on") and av["cafe"]["ok"], (av["hold_hands"], av["cafe"])
        print("約束の場所で会う: OK | 移動なし・手をつなぐ ○・移動のコマンド ○")
        app.act("go_home", cid)
        for e in app.log(cid):                                   # この 1 回目は, 数時間前のことに (2 回目と取り違えないように)
            e["t"] -= 5 * 3600
        x["t"] -= 5 * 3600
        for r in app.kakeibo.rec()["raw"]:
            r["t"] -= 5 * 3600

        app.scheduled_scene = sched
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
