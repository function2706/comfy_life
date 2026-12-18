"""移動を着く前にやめたときの, 乗り物の置き場所と運賃 (core/presence.py _stop_travel・core/geo.py ride_home. 12/18 の不具合) (一時データ).

乗り物の置き場所は「出たときに行き先へ書く」. 以前は 戻る (presence.back)・別のことを始める (presence.declare) が移動の記録を捨てるだけで,
自転車が行き先に残った (家を出て 4 秒で戻ると自転車だけ相手の家に). 画面を閉じて出先から帰り着いた扱いでも, 自転車が出先に残った.

- 家を出てすぐ戻る (自転車): 自転車は家にある
- 道の途中で戻った扱い (quiet. 閉じていた間など): 自転車は道の途中に残らず, 家に
- 着いたあとで戻る (ふつうに帰る) は, これまでどおり (自転車で帰れば家, 歩いて帰れば店)
- 途中で別のことを始める (declare): 自転車はいまの地点 (そこから出る)
- タクシーで出てすぐ戻る: 走っていない分の運賃が返る
- 自転車で店へ行き, 店にいるまま閉じて家に帰り着いた扱い: 自転車も家に (check_gap)
- 自転車で向かう途中で閉じ, 着いてすぐ家へ引き返した扱い: 自転車も家に

    python tools/test_travel_stop.py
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
from testclock import fix_noon, run_at  # noqa: E402

fix_noon(engine)
run_at(11)
G.INSTANT = False


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False, "offline": {"enabled": False, "min_minutes": 5}})
        app.create_world("取りやめ")
        geo, P = app.geo, app.presence
        app.life.player_state()["stamina"] = 100
        app.items.add("bicycle", 1)
        home, shop = "home:me", "supermarket"

        def go(how, place=shop):
            with app.lock:
                app.solo.start("out", place=place, how=how)
            tr = geo.travel()
            assert tr and tr["how"] == how, tr
            return tr

        def reset():
            P.rec().pop("travel", None)
            if P.rec().get("mode") != "none":
                with app.lock:
                    app.come_back(at=time.time(), quiet=True, arrived=True)
            P.rec()["pos"] = home
            geo.rec().setdefault("veh", {})["bicycle"] = home

        # ---- 1. 家を出て 4 秒で戻る
        reset()
        tr = go("bike")
        assert geo.rec()["veh"]["bicycle"] == shop          # 出たときに行き先へ書く (これまでどおり)
        with app.lock:
            app.come_back(at=tr["t0"] + 4)
        assert P.rec()["mode"] == "none" and not geo.travel()
        assert geo.veh_at("bicycle") == home, geo.rec()["veh"]
        print("家を出てすぐ戻る: OK | 自転車は", geo.veh_at("bicycle"))

        # ---- 2. 道の途中で戻った扱い (quiet): 自転車も家に
        reset()
        tr = go("bike")
        mid = (tr["t0"] + tr["arr"]) / 2
        with app.lock:
            app.come_back(at=mid, quiet=True)
        assert geo.veh_at("bicycle") == home and P.rec()["pos"] == home, (geo.rec()["veh"], P.rec().get("pos"))
        print("途中で戻った扱い: OK")

        # ---- 3. 着いてから帰る: これまでどおり
        reset()
        tr = go("bike")
        with app.lock:
            geo.tick(tr["arr"] + 1)
        assert geo.where() == shop and geo.veh_at("bicycle") == shop
        with app.lock:
            r = app.come_back(how="walk")
        with app.lock:
            geo.tick(geo.travel()["arr"] + 1)
        assert geo.veh_at("bicycle") == shop, "歩いて帰れば自転車は店に"
        print("着いてから歩いて帰る: OK |", r["text"])

        # ---- 4. 途中で別のことを始める: 自転車はいまの地点
        reset()
        tr = go("bike")
        mid = (tr["t0"] + tr["arr"]) / 2
        here = geo.midway(mid)
        with app.lock:
            P.declare("out", mid)
        assert not geo.travel() and geo.rec()["veh"]["bicycle"] == here and P.rec()["pos"] == here, (geo.rec()["veh"], here)
        print("途中で別のことを始める: OK |", here)

        # ---- 5. タクシーで出てすぐ戻る: 運賃が返る
        reset()
        m0 = app.life.player_state()["money"]
        tr = go("taxi", "mall")
        assert tr["fare"] > 0 and app.life.player_state()["money"] < m0
        with app.lock:
            app.come_back(at=tr["t0"] + 4)
        m1 = app.life.player_state()["money"]
        assert m0 - m1 < tr["fare"] * 0.1, (m0, m1, tr["fare"])
        print("タクシーで出てすぐ戻る: OK | 運賃 %d 円のうち %d 円" % (tr["fare"], m0 - m1))

        # ---- 6. 自転車で店に行き, 店にいるまま閉じた: 帰り着いた扱いなら自転車も家に
        reset()
        tr = go("bike")
        with app.lock:
            geo.tick(tr["arr"] + 1)
        now = time.time()
        P.rec()["beat"] = now - 7200
        P.rec()["arrived"] = now - 7300
        with app.lock:
            g = app.outdoor.check_gap(now)
        assert g and P.rec()["mode"] == "none", (g, P.rec())
        assert geo.veh_at("bicycle") == home, geo.rec()["veh"]
        print("店にいるまま閉じた: OK |", g["text"][:50])

        # ---- 7. 自転車で向かう途中で閉じた: 着いてすぐ引き返した扱い. 自転車も家に
        reset()
        tr = go("bike")
        now = time.time()
        P.rec()["beat"] = now - 7200
        tr["t0"], tr["arr"] = now - 7200, now - 6900
        with app.lock:
            g = app.outdoor.check_gap(now)
        assert g and P.rec()["mode"] == "none" and not geo.travel(), (g, P.rec())
        assert geo.veh_at("bicycle") == home, geo.rec()["veh"]
        print("向かう途中で閉じた: OK |", g["text"][:50])
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
