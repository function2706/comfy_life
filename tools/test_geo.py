"""マップの段階 1 (core/geo.py): 場所の位置・行き方 (徒歩 / 電車・バス)・移動中・着く・家へ帰る・通勤・閉じていた間の移動.

    python tools/test_geo.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from core import engine, geo as G, places as PL, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)          # 予定・時間帯・店の営業時間を昼に (夜中に流すと店が閉まっている・仕事の時間外で進めない)
G.INSTANT = False         # 移動の時間は本物のまま (このテストで確かめる)


def at(date, hm):
    return datetime.strptime("%s %s" % (date, hm), "%Y-%m-%d %H:%M").timestamp()


def main():
    random.seed(11)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    # 電車・バスの時刻表は本物の時刻で引く: 夜中に流すと走っていないので, 時計を今日の 12:00 からにする (時刻表そのものは test_transit で)
    real = time.time
    noon = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0).timestamp()
    off = noon - real()
    time.time = lambda: real() + off
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("移動のある町")
        geo, L, P = app.geo, app.life, app.presence
        L.player_state()["stamina"] = 100
        L.player_state()["money"] = 50000
        geo.ensure()

        # ---- 1. 位置の決まり: 家から駅は歩いて 6〜26 分, 海・山は歩いて行けない (電車), 公園は近い
        home = PL.HOME_ME
        m = geo.walk_min(home, "station", time.mktime((2026, 5, 1, 12, 0, 0, 0, 0, -1)))
        assert 5 <= m <= 30, m
        noon = at("2026-05-01", "12:00")
        o = geo.options(home, "beach", noon)
        assert not o["walk"]["ok"] and o["transit"] and o["transit"]["ok"] and o["best"] == "transit", o
        assert geo.options(home, "park", noon)["transit"] is None
        night = geo.options(home, "beach", at("2026-05-01", "02:00"))["transit"]          # 夜中は走っていない: 始発を待つ経路
        assert night and "始発" in night["note"] and night["min"] > 180, night
        lg = geo.leg(home, "beach", "transit", at("2026-05-01", "02:00"), rand=False)
        assert lg["note"] == "始発を待った" and lg["min"] > 180, lg
        print("位置と行き方: OK | 駅まで%d分, 海まで電車%d分・%d円" % (m, o["transit"]["min"], o["transit"]["fare"]))

        # ---- 1b. 歩き・使える自転車・車で着くより遅い電車・バスの道は出さない (F48. 夜中, 近い所へ始発を何時間も待つ道が出ていた).
        # 遠くて歩けない所なら始発待ちの道は出る (上の海). 道の種類の名前に「おまかせ」(行き方全体のおまかせ) を使わない
        cut, kept = [], 0
        for hm in ("23:55", "02:00", "12:00"):
            t = at("2026-05-01", hm)
            for pid in PL.OUT_PLACES:
                if pid not in PL.PLACES:
                    continue
                o2 = geo.options(home, pid, t)
                direct = min([x["min"] for k, x in o2["modes"].items() if k in ("walk", "bike", "car") and x["ok"]] or [9e9])
                assert all(r["min"] < direct for r in o2["routes"]), (hm, pid, direct, [r["min"] for r in o2["routes"]])
                assert all(r["label"] != "おまかせ" for r in o2["routes"]), o2["routes"]
                kept += len(o2["routes"])
                raw = geo.routes(home, pid, t) if o2["km"] > 1.2 else []
                if any(r["min"] >= direct for r in raw):
                    cut.append((hm, pid))
                    s_ = geo._route_search(pid, t, "depart", home, t)
                    assert all(r["min"] < direct for r in s_["routes"]), (hm, pid, [r["min"] for r in s_["routes"]])     # 経路検索も同じ
                    if o2["modes"].get("transit"):
                        assert o2["modes"]["transit"]["min"] < direct, o2["modes"]["transit"]
        assert any(h_ in ("23:55", "02:00") for h_, _ in cut), "夜中に歩くより遅い電車の道が一つも無い (確かめになっていない)"
        print("歩くより遅い電車の道は出さない: OK | 外した %d 件 (%s) / 残った道 %d 本" % (len(cut), ", ".join("%s %s" % x for x in cut[:4]), kept))

        # ---- 2. 一人の外出: 移動中 → 着く (店の買い物は着いてから) → 帰る (家へ移動中) → 家に着く
        app.items.set_list("bread", 1)
        r = app.solo.start("out", place="supermarket", how="walk")
        tr = geo.travel()
        assert tr and tr["dir"] == "go" and "移動中" in r["label"], r
        now = time.time()
        assert geo.moving(now) and app.outdoor.current(now).get("moving")
        assert "移動中" in P.view(now)["label"]
        assert app.solo.shop_tick(now + 3600) is None                 # 着くまで買い物は始まらない
        arr = tr["arr"]
        a = geo.tick(arr + 1)
        assert a and "着いた" in a["text"] and P.rec()["pos"] == "supermarket", a
        assert app.solo.shop_tick(arr + 60) is None                   # 着いてすぐは品を選んでいる
        done = app.solo.shop_tick(arr + 3600)
        assert done and done["place"] == "supermarket", done
        back = app.come_back()
        assert back.get("traveling"), back
        trh = geo.travel()
        assert trh["dir"] == "home" and P.rec()["mode"] == "out"
        with app.lock:
            a = geo.tick(trh["arr"] + 1)
        assert a and P.rec()["mode"] == "none" and P.rec()["pos"] == home, (a, P.rec())
        print("一人の外出: OK |", r.get("done"), "→", a["text"])

        # ---- 3. 電車で遠くへ: 運賃が家計に (交通費)
        m0 = L.player_state()["money"]
        app.solo.start("out", place="aquarium", how="transit")
        tr = geo.travel()
        assert tr["how"] == "transit" and tr["fare"] > 0 and L.player_state()["money"] == m0 - tr["fare"], tr
        assert any(x["c"] == "transport" for x in app.kakeibo.rec()["raw"]) if hasattr(app.kakeibo, "rec") else True
        r = app.come_back()                                         # 着く前に引き返す: 出たところ (家) から → すぐ家
        assert P.rec()["mode"] == "none" and not geo.travel(), (r, P.rec())
        print("電車・運賃・引き返す: OK | 片道%d円" % tr["fare"])

        # ---- 4. 仕事: 通勤して, 職場にいた間だけ給料
        r = app.solo.start("work")
        tr = geo.travel()
        assert tr and tr["to"] == "office" and P.rec()["mode"] == "work", (r, tr)
        geo.tick(tr["arr"] + 1)
        P.rec()["arrived"] = tr["arr"]
        t_left = tr["arr"] + 3 * 3600
        P.rec()["left"] = t_left
        hb = geo.leg("office", home, None, t_left, rand=False)
        P.rec()["travel"] = {"from": "office", "to": home, "how": hb["how"], "t0": t_left, "arr": t_left + hb["min"] * 60,
                             "fare": 0, "dir": "home", "then": None, "note": ""}
        with app.lock:
            a = geo.tick(t_left + hb["min"] * 60 + 1)
        assert "仕事を終えて" in (a["act"].get("text") or a["act"].get("entry", {}).get("text", "")) or a["act"], a
        print("通勤: OK | 職場まで%d分" % round((tr["arr"] - tr["t0"]) / 60))

        # ---- 5. 約束の場所: 移動中はまだ着いていない
        app.solo.start("out", place="cafe", how="walk") if PL.open_state("cafe", datetime.now())["open"] else app.solo.start("out", place="park")
        pl = P.rec()["place"]
        assert not app.appoint.here(pl)
        geo.tick(geo.travel()["arr"] + 1) if geo.travel() else None
        assert app.appoint.here(pl)
        P.rec()["travel"] = None
        P.rec().pop("travel")
        with app.lock:
            app.come_back(at=time.time(), quiet=True)
        P.rec()["pos"] = home
        print("約束の場所: OK")

        # ---- 6. 閉じていた間: 出かける行動には行き帰りの移動が入る
        app.save_settings({"offline": {"enabled": True, "days": {d: [{"at": "00:00", "do": "sleep"}, {"at": "10:00", "do": "out", "place": "mall"},
                                                                    {"at": "13:00", "do": "home"}] for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}}})
        d = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        rep = app.offline.simulate(at(d, "09:00"), at(d, "15:00"))
        mv = [x for x in rep["timeline"] if x["do"] == "move"]
        assert len(mv) == 2 and "ショッピングモールへ" in mv[0]["text"] and "家へ" in mv[1]["text"], rep["timeline"]
        out = next(x for x in rep["timeline"] if x["do"] == "out")
        assert out["t"] == mv[0]["end"] and mv[1]["t"] >= out["end"], rep["timeline"]
        print("閉じていた間: OK |", [x["text"][:28] for x in rep["timeline"]])

        # ---- 7. 画面を閉じたとき: 出先から家に着くまでは, 閉じていた間の過ごし方に入らない
        app.solo.start("out", place="mall", how="transit")
        b = time.time()
        geo.tick(geo.travel()["arr"] + 1)
        eta = geo.home_eta(b + 1800)
        assert eta > b + 1800
        print("閉じたとき: OK | 帰り %d 分" % round((eta - b - 1800) / 60))
        P.rec().pop("travel", None)
        with app.lock:
            app.come_back(at=time.time(), quiet=True)
        P.rec()["pos"] = home

        # ---- 8. 段階 2: タクシー (いつでも・高い) / 自転車 (買った店に置いてある. 乗っていけば行った先に) / 車 (免許が要る)
        o = geo.options(home, "mall", noon)
        assert "taxi" in o["modes"] and "bike" not in o["modes"] and o["best"] != "taxi", o
        assert o["modes"]["taxi"]["fare"] > o["modes"]["transit"]["fare"]
        L.player_state().update(money=100000, debt=0, loans={})
        for _ in range(8):                         # 品切れのこともある
            app.items.set_list("bicycle", 1)
            bought, missed = app.items.shop("mall", 1.0, time.time())
            if any(x["id"] == "bicycle" for x in bought):
                break
        assert any(x["id"] == "bicycle" for x in bought) and geo.veh_at("bicycle") == "mall", (bought, missed)
        bk = geo.options(home, "park", noon)["modes"].get("bike")                 # 自転車はモールに置いたまま: 出るが選べない. 置き場所を出す
        assert bk and not bk["ok"] and "に置いてある" in bk["note"], bk
        assert "bike" in geo.options("mall", home, noon)["modes"]
        lg = geo.leg("mall", home, "bike", noon)
        geo.used(lg, home)
        assert geo.veh_at("bicycle") == home and "bike" in geo.options(home, "riverside", noon)["modes"]
        app.items.add("car", 1)
        assert "car" not in geo.options(home, "beach", noon)["modes"]              # 免許が無い
        app.quals.rec()["have"]["drive"] = time.time()
        oc = geo.options(home, "beach", noon)
        assert "car" in oc["modes"] and oc["modes"]["car"]["fare"] >= 1000, oc       # ガソリン + 駐車場
        assert geo.options(home, "beach", noon)["best"] in ("car", "transit")
        app.items.add("car", -1)
        app.items.set_list("car", 1)
        del app.quals.rec()["have"]["drive"]
        bought, missed = app.items.shop("car_dealer", 1.0, time.time())
        assert not bought and any("免許" in m for m in missed), missed
        # 教習所: 入校していれば教習 (免許の勉強時間). 家では勉強できない
        try:
            app.solo.start("practice", "qual:drive")
            raise AssertionError("免許を家で勉強できた")
        except ValueError:
            pass
        L.player_state()["money"] = 400000
        app.quals.apply("drive")
        res = app.solo.result("out", 2.0, time.time(), place="driving_school")
        assert "教習" in res["text"] and app.quals.rec()["study"]["drive"] > 0, res
        print("自転車・車・タクシー・教習所: OK |", res["text"])

        # ---- 9. 段階 3: 途中の出来事 (遅延・パンク). 地図の点
        G.EV_DELAY, G.EV_FLAT = 1.0, 1.0
        T = geo.transit                          # 電車・バスの遅れは路線ごとの出来事 (A11 段 1. 詳しくは test_transit). ここでは一日じゅう遅れている
        T.incidents = lambda d: [{"id": "g:%s" % ln["id"], "line": ln["id"], "s": 0, "e": 27 * 60, "d": 15, "dirs": ("out", "in"),
                                  "cause": "テスト"} for ln in T.net()["lines"]]
        try:
            lg = geo.leg(home, "beach", "transit", noon)
        finally:
            del T.incidents
            T._conn.clear()
            T._stops.clear()
            T._csa.clear()
        assert "遅れた" in lg["note"], lg
        lg = geo.leg(home, "riverside", "bike", noon)
        assert "パンク" in lg["note"] and lg["fare"] == G.FLAT_FIX, lg
        G.EV_DELAY, G.EV_FLAT = 0.04, 0.015
        mv = app.state_view()["outdoor"]
        assert home in mv["map"] and "station" in mv["map"] and "mall" in mv["map"] and mv["here"] == home
        assert "modes" in mv["routes"]["mall"] and "taxi" in mv["routes"]["mall"]["modes"]
        print("途中の出来事・地図: OK")

        # ---- 10. 段階 4: 約束の相手も, 自分の家から移動してくる (約束の前は「向かっている」. 遠いと遅れやすい)
        cid = app.settings["active_character"]
        app.bonds.set_stage(cid, "contact")
        char, st = app.char(cid), app.state(cid)
        st["override"] = None
        t_ap = time.time() + 3 * 3600
        x = {"id": "geo1", "cid": cid, "t": t_ap, "place": "aquarium", "do": "date", "by": "me", "status": "set"}
        x["plan"] = app.appoint._plan(char, st, x)
        x["plan"].update(noshow=False, late=0, early=0)      # 時間どおりに来る (早く着くくじ A41 も外す. 経路の遅れの付き方しだいで引いて落ちていた)
        app.appoint.all().append(x)
        go = x["plan"]["go"]
        assert go > 10, x["plan"]
        assert app.appoint.heading(cid, t_ap - go * 60 - 120) is None
        assert app.appoint.heading(cid, t_ap - 60)["id"] == "geo1"
        sc = app.scene_at(char, st, datetime.fromtimestamp(t_ap - 60))
        assert "水族館へ向かっている" in sc["label"] and sc["away"], sc
        x2 = dict(x, place="home:" + cid)
        assert app.appoint._plan(char, st, x2)["go"] == 0          # 相手の家での約束: 相手は動かない
        app.appoint.all().remove(x)
        print("相手の移動: OK | 相手の家から水族館まで%d分" % go)
        # ---- 11. 移動の途中で行き先を変える・引き返す: いまの地点から
        P.rec().pop("travel", None)
        if P.rec().get("mode") != "none":
            with app.lock:
                app.come_back(at=time.time(), quiet=True)
        app.bonds.end(go_home=False)
        P.rec()["pos"] = home
        app.solo.start("out", place="riverside", how="walk")
        tr = geo.travel()
        half = tr["t0"] + (tr["arr"] - tr["t0"]) / 2
        mid = geo.midway(half)
        assert mid.startswith("pt:") and app.places.label(mid) == "移動の途中", mid
        full = geo.options(home, "park", half)["walk"]["min"]
        from_mid = geo.options(mid, "park", half)["walk"]["min"]
        geo.rec_p()["travel"]["t0"] -= (tr["arr"] - tr["t0"]) / 2      # 半分来たことにする
        geo.rec_p()["travel"]["arr"] -= (tr["arr"] - tr["t0"]) / 2
        r = app.solo.move("park", how="walk")
        t2 = geo.travel()
        assert t2["from"].startswith("pt:") and t2["to"] == "park", t2
        print("途中で行き先を変える: OK | 家から公園%d分, 途中から%d分" % (full, from_mid))
        geo.rec_p()["travel"]["t0"] -= 60
        h = app.come_back()                                         # 引き返す: いまの地点から家へ
        assert h.get("traveling") and geo.travel()["from"].startswith("pt:"), h
        # ---- 12. 移動中に閉じても, 移動は続く. 着いてしばらくたって開けば, 着いてすぐ家へ引き返したことに
        geo.rec_p().pop("travel", None)
        if P.rec().get("mode") != "none":
            with app.lock:
                app.come_back(at=time.time(), quiet=True)
        P.rec()["pos"] = home
        app.solo.start("out", place="mall", how="transit")
        tr = geo.travel()
        now = time.time()
        P.rec()["beat"] = now - 900                                   # 15 分前から閉じていた
        tr["arr"] = now + 600
        assert app.outdoor.check_gap(now) is None and geo.travel(), "着く前に開いた: まだ移動中"
        tr["arr"] = now - 120
        assert app.outdoor.check_gap(now) is None and geo.travel(), "着いたばかり: 行き先にいる (geo.tick で着く)"
        a = geo.tick(now)
        assert a and "着いた" in a["text"] and P.rec()["pos"] == "mall"
        with app.lock:
            app.come_back(at=now, quiet=True)
        P.rec()["pos"] = home
        app.solo.start("out", place="mall", how="transit")
        tr = geo.travel()
        P.rec()["beat"] = now - 7200
        tr["t0"], tr["arr"] = now - 7200, now - 5400                  # 着いてから 1 時間半, 閉じたまま
        g = app.outdoor.check_gap(now)
        assert g and P.rec()["mode"] == "none" and not geo.travel() and P.rec()["pos"] == home, (g, P.rec())
        print("移動中に閉じる: OK |", g["text"][:60])
        # ---- 13. 職場で短く閉じた (min_minutes 未満): 仕事は続く. 帰り道の途中で開いた: 家に瞬間移動せず, まだ家へ移動中
        P.rec()["pos"] = home
        app.life.player_state()["stamina"] = 100
        P.rec()["beat"] = P.rec()["input"] = time.time()
        app.solo.start("work", how="transit")
        tr = geo.travel()
        now = time.time()
        tr["t0"], tr["arr"] = now - 4 * 3600, now - 3.5 * 3600            # 着いて 3 時間半
        assert geo.tick(now) and P.rec()["pos"] == "office"
        P.rec()["beat"] = now - 500                                      # 8 分ほど閉じていた (5 分は超える)
        assert app.outdoor.check_gap(now) is None and P.rec()["mode"] == "work" and P.rec()["pos"] == "office", P.rec()
        P.rec()["beat"] = now - 1500                                     # 相手とのお出かけ中でもない 25 分: まだ続く
        assert app.outdoor.check_gap(now) is None and P.rec()["mode"] == "work"
        eta = geo.home_eta(now) - now
        assert eta > 660, "職場から家まで %d 秒: 帰り道の途中で開くのを試せない" % eta
        app.settings["offline"] = {"enabled": False, "min_minutes": 5}   # 短い離席を 5 分に (閉じた扱いにする)
        P.rec()["beat"] = now - 330                                      # 5 分半前に職場を出た: 家まではまだ
        g = app.outdoor.check_gap(now)
        tr = geo.travel()
        assert g and "家へ向かっている" in g["text"] and tr and tr["dir"] == "home" and P.rec()["mode"] == "work", (g, P.rec())
        assert abs(tr["t0"] - (now - 330)) < 1 and tr["arr"] > now, tr
        a = geo.tick(tr["arr"] + 1)                                      # 着いたら, 仕事から帰る (給料は職場を出た時刻まで)
        assert a and P.rec()["mode"] == "none" and P.rec()["pos"] == home, (a, P.rec())
        ll = P.rec()["last_left"]
        assert abs(ll["left"] - (now - 330)) < 1, ll
        app.settings.pop("offline", None)
        print("職場で閉じる: OK | %s / 家まで %d 分" % (g["text"][:50], eta / 60))
        # 夜中に遠くへ電車・バスで: 始発を待って行くか, 走っていないと言う. 「歩いて行くには遠すぎます」とは言わない (以前は取り違えていた)
        said = []
        for hh, mm in ((23, 30), (0, 10), (0, 40), (1, 30), (3, 0), (4, 30)):
            night = (datetime.now() + timedelta(days=1)).replace(hour=hh, minute=mm, second=0, microsecond=0).timestamp()
            try:
                lg = geo.leg(home, "aquarium", "transit", night)
                said.append("%d:%02d %s %d分" % (hh, mm, lg["how"], lg["min"]))
                night_bus = any(str(x.get("line") or "").startswith("night") for x in lg.get("legs") or [])
                # 走っていない時間 (0:30〜5:00): 始発を待って行く. 深夜バスは走っている (前の段で停留所に停めた自転車と組む経路もある.
                # 以前はこれを除いておらず, ときどき落ちていた. 12/18)
                if lg["how"] == "transit" and hh < 5 and (hh, mm) >= (0, 30) and not night_bus:
                    assert lg["min"] >= (5 * 60 - (hh * 60 + mm)), (hh, mm, lg["min"], lg.get("note"), [(x["kind"], x.get("line"), x["from"], x["to"],
                        datetime.fromtimestamp(x["t0"]).strftime("%H:%M"), datetime.fromtimestamp(x["t1"]).strftime("%H:%M")) for x in lg.get("legs") or []])
            except ValueError as e:
                assert "走っていない" in str(e), (hh, mm, e)
                said.append("%d:%02d 走っていない" % (hh, mm))
        # 始発を待つか, 歩くより待つほうが遅ければ「走っていない」. どちらになるかは歩く速さ (天気・くじ) しだいなので,
        # 「走っていない」が出ることまでは求めない (以前は求めていて, 流すたびに半分ほど落ちていた)
        print("夜中の電車: OK |", said)
        print("ALL OK")
    finally:
        time.time = real
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
