"""移動の途中で行き先を変える (core/geo.py の phase・midway・cut / core/solo.py の move) と, 仕事から寄り道.

- 電車・バス: 駅へ歩く・待つ間はまだ出たところ (運賃は戻る) / 乗っていれば次の駅で降りる (乗った区間だけ払う) / 降りたあとは行き先のそば.
- 職場へ向かう途中に行き先を変える: 仕事には行かず (給料なし), いまの地点からそちらへ.
- 職場で働いたあと: 仕事を終えて (働いた時間ぶん), 家に寄らずにそちらへ. 帰る途中でも同じ.
- 押せない理由 (engine.cond_why) の文.

    python tools/test_redirect.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from core import engine, geo as G, places as PL, store  # noqa: E402
from testclock import fix_noon, run_at  # noqa: E402

fix_noon(engine)
run_at(11)                # 時刻表の電車・バスが走っている平日の昼前 (core/transit.py)
G.INSTANT = False


def shift(app, sec):
    """移動を sec 秒前に始めたことにする (いまの時刻で途中にいるように)."""
    tr = app.geo.travel()
    tr["t0"] -= sec
    tr["arr"] -= sec
    for lg in tr.get("legs") or []:        # 経路の区間も
        lg["t0"] -= sec
        lg["t1"] -= sec


def main():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("寄り道")
        geo, L, P = app.geo, app.life, app.presence
        # run_at で time.time は 11 時にずらしてあるが, 一人の行動の在席の判定 (you_context) は本物の時刻 (datetime.now) で見る.
        # 午後に流すと, 心拍が何時間も前のものとみなされて「いない」扱いになり, 仕事に行けなかった (テスト側の不具合). 心拍の途絶えは見ない
        app.world.setdefault("presence", {})["gone_minutes"] = 10 ** 6
        L.player_state()["stamina"] = 100
        L.player_state()["money"] = 50000
        geo.ensure()
        home = PL.HOME_ME

        # ---- 1. 電車の経路 (core/transit.py の時刻表): 歩いている → 駅で待つ → 乗っている (次の駅で降りる) → 降りて歩く
        with app.lock:
            app.solo.start("out", place="aquarium", how="transit")
        tr = dict(geo.travel())
        legs = tr.get("legs") or []
        assert tr["how"] == "transit" and legs and any(lg["kind"] == "ride" for lg in legs), tr
        mid_of = lambda lg: (lg["t0"] + lg["t1"]) / 2.0                     # noqa: E731
        walk0 = legs[0]
        ride = next(lg for lg in legs if lg["kind"] == "ride")
        last = legs[-1]
        t_pre, t_ride, t_post = mid_of(walk0), ride["t0"] + (ride["t1"] - ride["t0"]) * 0.4, mid_of(last)
        assert geo.midway(t_pre).startswith("pt:")                            # 駅へ歩いている途中
        mid = geo.midway(t_ride)
        line_seq = geo.transit.line(ride["line"])["seq"]
        assert mid in line_seq and mid != ride["from"], (mid, ride)            # 乗っていれば, 次の駅で降りる
        assert mid == "station" or app.places.label(mid) == geo.transit.net()["stations"][mid]["name"], (mid, app.places.label(mid))
        assert geo.midway(t_post).startswith("pt:")
        kinds = [k for k, _, _ in tr["segs"]]
        assert kinds[0] == "walk" and "ride" in kinds, tr["segs"]
        v = geo.view(t_ride)
        assert "→" in v["segs"][v["seg"]]["label"] and v["segs"][v["seg"]]["kind"] == "ride", v["segs"]
        print("区間:", " → ".join("%s %d分" % (t, m) for _, m, t in tr["segs"]))
        assert geo.unused_fare(tr, t_pre) == tr["fare"]
        part = geo.unused_fare(tr, t_ride)
        assert 0 < part < tr["fare"], (part, tr["fare"])
        assert geo.unused_fare(tr, t_post) == 0
        print("電車の経路: OK | 片道%d円, 乗っている途中でやめれば %d円戻る" % (tr["fare"], part))

        # ---- 2. 乗っている途中で行き先を変える: 次の駅で降りて, そこから. 乗らなかった分は戻る
        shift(app, t_ride - time.time())
        part = geo.unused_fare(geo.travel(), time.time())
        m0 = L.player_state()["money"]
        with app.lock:
            r = app.solo.move("mall")
        tr2 = geo.travel()
        assert tr2 and tr2["to"] == "mall" and tr2["from"] in line_seq, tr2
        assert "払わずに済んだ" in (r.get("done") or ""), r
        assert L.player_state()["money"] - m0 == part - tr2["fare"], (L.player_state()["money"] - m0, part, tr2["fare"])
        assert P.rec()["mode"] == "out" and P.rec()["place"] == "mall"
        print("乗っている途中で:", r["done"])

        # 片付け: 家に戻す
        P.rec().pop("travel", None)
        with app.lock:
            P.back(time.time())
        P.rec()["pos"] = home

        # ---- 3. 職場へ向かう途中で行き先を変える: 仕事には行かない (給料なし)
        with app.lock:
            app.solo.start("work")
        tr = geo.travel()
        assert tr and tr["to"] == "office" and P.rec()["mode"] == "work", tr
        shift(app, (tr["arr"] - tr["t0"]) * 0.4)
        m0 = L.player_state()["money"]
        with app.lock:
            r = app.solo.move("park")
        assert P.rec()["mode"] == "out" and geo.travel()["to"] == "park", P.rec()
        assert "仕事に行くのをやめた" in r["solo"]["text"], r["solo"]
        assert L.player_state()["money"] - m0 <= geo.last_refund   # 給料は出ない (運賃が戻るだけ)
        print("通勤の途中で:", r["solo"]["text"], "/", r["done"])
        P.rec().pop("travel", None)
        with app.lock:
            P.back(time.time())
        P.rec()["pos"] = home

        # ---- 4. 職場で 3 時間働いてから: 仕事を終えて, 家に寄らずにそちらへ
        with app.lock:
            app.solo.start("work")
        tr = geo.travel()
        shift(app, (tr["arr"] - tr["t0"]) + 3 * 3600)
        with app.lock:
            geo.tick(time.time())
        assert geo.where() == "office" and P.rec().get("arrived"), P.rec()
        m0 = L.player_state()["money"]
        with app.lock:
            r = app.solo.move("supermarket")
        txt = r["solo"]["text"]
        assert txt.startswith("仕事を終えた（") and "帰った" not in txt, txt
        assert geo.travel()["from"] == "office" and geo.travel()["to"] == "supermarket"
        assert L.player_state()["money"] > m0, "給料が入っていない"
        print("職場から:", txt, "/", r["done"])
        P.rec().pop("travel", None)
        with app.lock:
            P.back(time.time())
        P.rec()["pos"] = home

        # ---- 5. 仕事を終えて帰る途中で: 働いた分はもらって, そちらへ
        with app.lock:
            app.solo.start("work")
        tr = geo.travel()
        shift(app, (tr["arr"] - tr["t0"]) + 2 * 3600)
        with app.lock:
            geo.tick(time.time())
            app.come_back()                       # 家へ向かう (仕事中のまま)
        trh = geo.travel()
        assert trh and trh["dir"] == "home" and P.rec()["mode"] == "work", trh
        shift(app, (trh["arr"] - trh["t0"]) * 0.5)
        m0 = L.player_state()["money"]
        with app.lock:
            r = app.solo.move("convenience")
        assert r["solo"]["text"].startswith("仕事を終えた（"), r["solo"]
        assert L.player_state()["money"] > m0 - 2000
        assert geo.travel()["to"] == "convenience" and P.rec()["mode"] == "out"
        print("帰る途中で:", r["solo"]["text"])
        P.rec().pop("travel", None)
        with app.lock:
            P.back(time.time())
        P.rec()["pos"] = home

        # ---- 5b. 自転車で向かう途中で行き先を変える: その場から自転車で行ける (出たときに行き先へ置いた記録で, 乗れなかった)
        app.items.add("bicycle", 1)
        geo.rec().setdefault("veh", {})["bicycle"] = home
        with app.lock:
            app.solo.start("out", place="park", how="bike")
        tr = geo.travel()
        assert tr and tr["how"] == "bike", tr
        assert geo.veh_at("bicycle", tr["arr"] + 1) == "park"            # 着けば行き先に置いてある
        shift(app, (tr["arr"] - tr["t0"]) * 0.5)
        now = time.time()
        here = geo.where(now)
        assert here.startswith("pt:") and geo.veh_at("bicycle", now) == here, (here, geo.veh_at("bicycle", now))
        ch = geo.choices_view(["mall", "convenience"], now)
        for pid in ("mall", "convenience"):
            b = ch[pid]["modes"].get("bike")
            assert b and (b["ok"] or "遠すぎる" in b["note"]), (pid, b)  # 「自転車は公園に置いてある」で押せない, にならない
        vv = geo.vehicles_view(now)["own"]["bicycle"]
        assert vv["here"] and vv["ok"], vv
        with app.lock:
            app.solo.move("convenience", how="bike")
        tr2 = geo.travel()
        assert tr2["how"] == "bike" and tr2["from"] == here and tr2["to"] == "convenience", tr2
        assert geo.rec()["veh"]["bicycle"] == "convenience"
        print("自転車で向かう途中で: OK | %s から自転車でコンビニへ" % here)

        # ---- 5c. 自転車で向かう途中で歩きに変える: 自転車は押して一緒に行き, 着いた先に置く (以前は道の途中に置き去り)
        P.rec().pop("travel", None)
        P.rec()["pos"] = home
        geo.rec()["veh"]["bicycle"] = home
        with app.lock:
            P.back(time.time())
            app.solo.start("out", place="park", how="bike")
        shift(app, (geo.travel()["arr"] - geo.travel()["t0"]) * 0.5)
        now = time.time()
        here = geo.where(now)
        with app.lock:
            app.solo.move("convenience", how="walk")
        tr3 = geo.travel()
        assert tr3["how"] == "walk" and tr3.get("push") == "bicycle", tr3
        assert geo.rec()["veh"]["bicycle"] == "convenience"                   # 着いた先に置く
        assert [t for _, _, t in tr3["segs"]] == ["自転車を押して歩く"], tr3["segs"]
        shift(app, (tr3["arr"] - tr3["t0"]) * 0.5)
        now = time.time()
        mid2 = geo.where(now)
        assert mid2.startswith("pt:") and mid2 != here and geo.veh_at("bicycle", now) == mid2      # 押している途中は, いっしょにいる
        assert geo.veh_at("bicycle", tr3["arr"] + 1) == "convenience"
        # 押している途中でさらに行き先を変える: 自転車はその地点 (乗っても, また押してもよい)
        with app.lock:
            app.solo.move("mall", how="walk")
        tr4 = geo.travel()
        assert tr4.get("push") == "bicycle" and tr4["from"] == mid2 and geo.rec()["veh"]["bicycle"] == "mall", tr4
        print("押して歩く: OK | %s で降りてコンビニへ → %s でショッピングモールへ" % (here, mid2))
        # 停めてある自転車 (店) から歩いて出ても, 押さない
        P.rec().pop("travel", None)
        P.rec()["pos"] = "mall"
        with app.lock:
            app.solo.move("park", how="walk")
        assert not geo.travel().get("push") and geo.rec()["veh"]["bicycle"] == "mall"

        # ---- 5d. 遡及: 道の途中に残っていた自転車は, いまいる場所 (移動中なら行き先) へ. 乗っている途中は触らない
        geo.rec()["veh"]["bicycle"] = "pt:0.500,0.500"
        assert geo.stray_bike() == "park" and geo.rec()["veh"]["bicycle"] == "park"     # 公園へ歩いている途中
        P.rec().pop("travel", None)
        P.rec()["pos"] = "convenience"
        geo.rec()["veh"]["bicycle"] = "pt:0.500,0.500"
        assert geo.stray_bike() == "convenience"
        assert geo.stray_bike() is None                                            # 道の途中に無ければ何もしない
        print("遡及: OK")
        # 歩いている途中なら, 自転車は置いた所のまま (乗っていない)
        P.rec().pop("travel", None)
        P.rec()["pos"] = "convenience"
        with app.lock:
            app.solo.move("park", how="walk")
        shift(app, (geo.travel()["arr"] - geo.travel()["t0"]) * 0.5)
        now = time.time()
        assert geo.veh_at("bicycle", now) == "convenience"
        b = geo.choices_view(["mall"], now)["mall"]["modes"]["bike"]
        assert not b["ok"] and app.places.label("convenience") in b["note"], b
        print("歩いている途中:", b["note"])
        P.rec().pop("travel", None)
        with app.lock:
            P.back(time.time())
        P.rec()["pos"] = home
        app.items.add("bicycle", -1)

        # ---- 6. 家で仕事モードでなければ, 寄り道はできない (外出していない)
        try:
            app.solo.move("park")
            raise AssertionError("家から move できてしまった")
        except ValueError as e:
            assert "出かけていません" in str(e)

        # ---- 7. 押せない理由の文
        ctx = {"phase": "noon", "hour": 23, "affection": 10, "my_stamina": 5, "mood": 80, "free": False, "asleep": True}
        assert app.cond_why("phase=night|midnight", ctx) == "夜・深夜にできることです"
        assert app.cond_why("phase!=noon", ctx) == "昼はできません"
        assert app.cond_why("hour<21", ctx) == "21時を過ぎたらできません"
        assert app.cond_why("affection>=50", ctx) == "まだそこまでの仲ではありません"
        assert app.cond_why("my_stamina>=20", ctx) == "あなたの体力が足りません"
        assert app.cond_why("free=true", ctx) is None                  # 見れば分かる (相手の様子)
        assert app.cond_why("asleep=false", ctx) is None
        print("押せない理由: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
