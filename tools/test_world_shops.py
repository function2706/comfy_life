"""町のくじの店 (ワールドごとに店の数と場所が変わる) の確認 (一時データ, 画像生成なし).
- くじ: ワールドごとに一度だけ引いて geo.json の shops に残す. 開き直し・再起動・切り替えで引き直さない. 以前のワールドは次に開いたときに一度だけ
- 表: いまのワールドの店だけが行き先の表・一覧 (外出・行動パターン・外食・買って食べる・業種や話題の表) に入る. 切り替えれば入れ替わる
- 位置: 店ごとの基準 (駅・施設・町はずれ) から決まった幅. 前からある場所は動かない
- 店の型: 職場近くは土日休み・24 時間のスーパー・安売り・専門店 (八百屋・肉屋・魚屋・パン屋) の品と値段
- ワールドをまたぐもの: 相手の勤め先・相手からの誘いはどの町にもある店だけ. 行動パターンのほかのワールドの店は「いちばん近い○○」に読む
- 画面で押せる = 本当にできる: 開いている店には出かけられ, 閉まっている店には出かけられない. 食べられる店ではメニューがある

    python tools/test_world_shops.py
"""
import os
import random
import shutil
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import body, engine, geo, items, lifetype, offline, outdoor, places, rumor, solo, store, topics  # noqa: E402

geo.INSTANT = True


def ts(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M").timestamp()


def world_ids(app):
    return set(app.geo.rec().get("shops") or {})


def check_tables(app):
    """いまのワールドの店と, 表・一覧が食い違わない."""
    sh = app.geo.rec()["shops"]
    for bid, w in sh.items():
        k = w["kind"]
        assert bid in places.PLACES and places.kind_of(bid) == k and not places.fixed(bid), bid
        assert bid in places.OUT_PLACES and bid in places.ROUTINE_OUT and bid in outdoor.CHOICES["out"], bid
        assert places.NEAR + k in places.ROUTINE_OUT and k in places.NEAR_KINDS, k
        assert bid not in places.INVITE_PLACES, "くじの店に相手から誘わない"
        assert (bid in body.EAT_OUT_PLACES) == (k in body.EAT_OUT_KINDS) and (bid in body.BUY_PLACES) == (k in body.BUY_KINDS), bid
        assert (bid in offline.MEAL_PLACES["out"]) == (k in body.EAT_OUT_KINDS), bid
        for tbl in (topics.PLACE_TAGS, rumor.PLACE_SECTOR, solo.SHOP_BASE, lifetype.SHOP_POS):
            assert (k in tbl) == (bid in tbl) and tbl.get(bid) == tbl.get(k), (bid, tbl.get(bid))
        assert places.PLACES[bid]["label"].startswith(places.kind_label(k) + "（") and w["name"] in places.PLACES[bid]["label"]
    for k in list(places.PLACES):           # 表にある 2 店目以降は, どの町にもある店か, このワールドのくじの店
        if ":" in k:
            assert k in places.FIXED_BRANCHES or k in sh, k
    for tbl in (topics.PLACE_TAGS, rumor.PLACE_SECTOR, solo.SHOP_BASE, lifetype.SHOP_POS):
        assert all(k in places.PLACES for k in tbl if ":" in k), "ほかのワールドの店が表に残っている"
    v = app.places.view()
    assert all(v["places"][b].get("world") for b in sh) and not any(x.get("world") for k, x in v["places"].items() if k not in sh)


def main():
    random.seed(83)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("町1")
        w1 = store.WORLD
        G = app.geo
        assert "shops" not in G.rec() and not places.WORLD_SHOPS, "くじは路線網ができてから (網を作る時期は変えない)"
        G.transit.net()                     # 初めて移動の道のりを調べる (路線網ができる) → くじ
        sh1 = dict(G.rec()["shops"])
        assert len(sh1) >= 20, len(sh1)
        kinds = {w["kind"] for w in sh1.values()}
        assert {"convenience", "supermarket"} <= kinds, kinds
        assert any(w["at"].startswith("st:") for w in sh1.values()) and any(w["at"] == "office" for w in sh1.values()), "駅と職場のまわり"
        check_tables(app)
        print("draw: OK (%d 店)" % len(sh1))

        # ---- 位置: 店ごとの基準から決まった幅. 駅のまわりの店は, その駅のそば
        dist = lambda a, b: ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
        stations = G.transit.net()["stations"]
        for bid, w in sh1.items():
            xy = G.pt(bid)["xy"]
            bxy = [0.0, 0.0] if w["at"] == "station" else G.pt(w["at"])["xy"]
            d = dist(xy, bxy)
            assert w["lo"] - 0.01 <= d <= w["hi"] + 0.01, (bid, d, w)
            if w["at"].startswith("st:"):
                assert w["at"] in stations and stations[w["at"]]["name"].replace("駅", "") in w["name"], w
        print("positions: OK")

        # ---- 開き直し・再起動: 引き直さない. 位置も動かない
        pts = {k: list(v["xy"]) for k, v in G.rec()["pts"].items()}
        app2 = engine.App()
        assert store.WORLD == w1 and app2.geo.rec()["shops"] == sh1, "再起動で引き直した"
        assert all(app2.geo.rec()["pts"][k]["xy"] == v for k, v in pts.items()), "再起動で位置が動いた"
        app = app2
        G = app.geo
        check_tables(app)

        # ---- 別のワールド: 店が入れ替わる. 戻れば元の店
        app.create_world("町2")
        w2 = store.WORLD
        assert not places.WORLD_SHOPS and not any(b in places.PLACES for b in sh1), "町1 の店が, くじの前の町2 に残っている"
        app.geo.transit.net()
        sh2 = dict(app.geo.rec()["shops"])
        assert sh2 and sh2 != sh1, "ワールドごとに違うくじ"
        check_tables(app)
        only1 = set(sh1) - set(sh2)
        assert only1 and not any(b in places.PLACES for b in only1), "町1 の店が町2 の表に残っている"
        app.switch_world(w1)
        assert app.geo.rec()["shops"] == sh1
        check_tables(app)
        app.switch_world(w2)
        check_tables(app)
        app.switch_world(w1)
        print("worlds: OK")

        # ---- 以前のワールド (くじの前): 次に開いたときに一度だけ. 前からある場所は動かない
        r = app.geo.rec()
        for b in list(r["shops"]):
            r["pts"].pop(b, None)
        old = r.pop("shops")
        app.geo.save()
        keep = {k: list(v["xy"]) for k, v in r["pts"].items()}
        app.geo._cache = None
        app3 = engine.App()
        r3 = app3.geo.rec()
        assert "shops" in r3 and r3["shops"] == old, "同じワールドなら同じくじ"
        assert all(r3["pts"][k]["xy"] == v for k, v in keep.items()), "前からある場所が動いた"
        app = app3
        G = app.geo
        print("retro: OK")

        # ---- 店の型: 職場近くの店は土日休み, 24 時間のスーパー, 安売りは安い, 駅前のスーパーは夜 12 時まで
        sat, mon = datetime(2026, 12, 5, 12, 30), datetime(2026, 12, 7, 12, 30)
        places.apply(dict(places.WORLD_SHOPS, **{
            "teishoku:90": {"kind": "teishoku", "v": "office_meal", "at": "office", "lo": 0.05, "hi": 0.4, "name": "職場近く店"},
            "supermarket:90": {"kind": "supermarket", "v": "super_24h", "at": "station", "lo": 1.0, "hi": 3.0, "name": "24時間店"},
            "supermarket:91": {"kind": "supermarket", "v": "super_discount", "at": "station", "lo": 1.0, "hi": 3.0, "name": "安売りの店"}}))
        try:
            assert not places.open_state("teishoku:90", sat)["open"] and places.open_state("teishoku:90", mon)["open"]
            assert places.hours_label("supermarket:90") == "24時間"
            assert all(places.open_state("supermarket:90", datetime(2026, 12, 7, h, 10))["open"] for h in range(24))
            assert places.open_state("supermarket:2", datetime(2026, 12, 7, 23, 30))["open"]
            assert not places.open_state("supermarket:2", datetime(2026, 12, 7, 0, 30))["open"]
            assert places.price_rate("supermarket:91") < 1.0 < places.price_rate("supermarket:2") and places.price_rate("supermarket:90") > 1.0
            assert not items.sold_at(items.CATALOG["fruit"], "supermarket:91") and items.sold_at(items.CATALOG["rice"], "supermarket:91")
            assert G.parking("supermarket:91") == 0 and G.parking("teishoku:90") == 0, "郊外の店・職場のまわりは駐車場がただ"
        finally:
            places.apply(G.rec()["shops"])
        # 専門店: その分野の品だけ, 安め (パン屋は高め)
        C = items.CATALOG
        assert items.sold_at(C["cabbage"], "greengrocer") and not items.sold_at(C["pork"], "greengrocer")
        assert items.sold_at(C["pork"], "butcher") and items.sold_at(C["saba"], "fishmonger") and items.sold_at(C["bread"], "bakery")
        assert not items.sold_at(C["detergent"], "butcher") and not items.sold_at(C["rice"], "bakery")
        assert places.price_rate("greengrocer") < 1.0 and places.price_rate("butcher") < 1.0 and places.price_rate("bakery") > 1.0
        assert not places.open_state("greengrocer", datetime(2026, 12, 6, 12))["open"], "八百屋は日曜休み"
        assert not places.open_state("butcher", datetime(2026, 12, 7, 19, 30))["open"], "肉屋は夜 7 時まで"
        print("variants: OK")

        # ---- ワールドをまたぐもの: 勤め先と誘いはどの町にもある店だけ
        for i in range(200):
            life = lifetype.decide({"id": "w%d" % i, "name": "w", "age": 22}, {}, type_id="shift")
            assert places.fixed(life["workplace"]), life["workplace"]
        assert all(places.fixed(p) for p in places.INVITE_PLACES)
        # 行動パターン (設定はワールドをまたぐ): ほかのワールドの店は「いちばん近い○○」に読む. このワールドの店はそのまま
        mine = next(b for b, w in G.rec()["shops"].items() if w["kind"] in places.NEAR_KINDS)
        assert offline.normalize({"do": "out", "place": mine})["place"] == mine
        gone = "convenience:999"
        assert offline.normalize({"do": "out", "place": gone})["place"] == "near:convenience"
        assert offline.normalize({"do": "meal", "how": "buy", "place": gone})["place"] == "near:convenience"
        print("cross-world: OK")

        # ---- 画面で押せる = 本当にできる: 開いている店には出かけられ, 閉まっている店には出かけられない. 食べる店はメニューがある
        ps = app.life.player_state()
        ps["money"], ps["stamina"] = 500000, 100
        P = app.presence
        v = app.places.view()
        n_ok = n_ng = 0
        for bid in sorted(G.rec()["shops"])[:40]:
            if P.rec().get("mode") != "none":
                P.back()
            app.geo.rec_p().pop("travel", None)
            app.geo.rec_p()["pos"] = places.HOME_ME
            ps["stamina"] = 100
            ok = v["places"][bid]["open"]
            try:
                app.solo.start("out", place=bid)
                went = app.geo.where() == bid
            except ValueError as e:
                went = False
                assert not ok or "閉" in str(e) or "体力" in str(e) or "移動" in str(e), (bid, str(e))
                if ok:
                    continue
            assert went == ok, (bid, ok, went)
            n_ok += went
            n_ng += not went
            if went and bid in body.EAT_OUT_PLACES:
                import time as _t
                assert app.body.menu(bid, _t.time()), bid
        assert n_ok or n_ng
        print("go: OK (出かけた %d / 閉まっていた %d)" % (n_ok, n_ng))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL OK")


if __name__ == "__main__":
    main()
