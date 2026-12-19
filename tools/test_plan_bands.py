"""予定の画面の帯 (core/planner.py の day_rows_of) と, 時刻は「そこにいる時間」の決まり (閉じていた間の core/offline.py も同じ).

- 出先へは着く時刻から逆算して出て, 前の帯はそこで切り上げる. 家へは, 家での行動の時刻に出先を出て, 帯は家に着いてから.
- 約束の帯 (約束の時刻から 2 時間) とそこへの移動. 約束にかかった予定は約束のあとに続く (cont).
- 下見 (dry) はセーブを変えず, 新しく入る帯の id (new) を返す. 書き換え (replace) は元の行と, 挿入した行ならあとの「戻る」行も外す.
- 閉じていた間の動き (Offline.simulate) が帯と食い違わない (着く時刻・帰る時刻). 行動パターンだけの日も, 出かける行動は着く時刻.

    python tools/test_plan_bands.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, geo, store  # noqa: E402

geo.INSTANT = False
geo.EV_DELAY = geo.EV_JAM = 0.0           # 電車の遅れ・渋滞のくじは test_geo で


def at(date, hm):
    return datetime.strptime("%s %s" % (date, hm), "%Y-%m-%d %H:%M").timestamp()


def hm(v):
    return datetime.fromtimestamp(v).strftime("%H:%M")


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("予定の帯")
        P, O, L = app.planner, app.offline, app.life
        L.player_state()["skills"].update(work=80, budget=70)
        P.horizon_days = lambda: 14
        d = datetime.now() + timedelta(days=2)
        while d.weekday() < 5:                 # 土日 (行動パターンの仕事に重ならない)
            d += timedelta(days=1)
        day = d.strftime("%Y-%m-%d")

        def put(*rows):
            P.rec()["items"] = [dict(r, id="i%d" % i, date=day) for i, r in enumerate(rows)]
            P.save()

        def band(rows, kind, **kw):
            return next(r for r in rows if r["kind"] == kind and all(r.get(k) == v for k, v in kw.items()))

        # ---- 1. 帯: 出先へは着く時刻に着くように出る. 家へはその時刻に出先を出る
        put({"at": "00:00", "do": "sleep"}, {"at": "10:00", "do": "out", "place": "mall"}, {"at": "14:00", "do": "rest"},
            {"at": "18:00", "do": "out", "place": "park"})
        rows, planned = P.day_rows(day)
        assert planned
        mall = band(rows, "item", place="mall")
        go = rows[rows.index(mall) - 1]
        assert mall["s"] == 600 and mall["e"] == 840 and go["kind"] == "move" and go["e"] == 600 and go["to"] == "mall", (mall, go)
        assert mall["dep"] == go["from_hm"] and band(rows, "item", do="sleep")["e"] == go["s"], "寝る帯は出る時刻まで"
        back = rows[rows.index(mall) + 1]
        rest = band(rows, "item", do="rest")
        assert back["kind"] == "move" and back["s"] == 840 and back["to"] == "home:me" and rest["s"] == back["e"] and rest["from_hm"] > "14:00", (back, rest)
        park = band(rows, "item", place="park")
        go2 = rows[rows.index(park) - 1]
        assert park["s"] == 1080 and go2["e"] == 1080 and rest["e"] == go2["s"], (rest, go2, park)
        assert all(a["e"] <= b["s"] for a, b in zip(rows, rows[1:])), "帯が重なっている"
        print("帯: OK | 寝る〜%s → %s〜10:00 移動 → 10:00–14:00 モール → 14:00〜%s 帰る → 家 〜%s → 公園 18:00" % (
            band(rows, "item", do="sleep")["to_hm"], go["from_hm"], back["to_hm"], rest["to_hm"]))

        # ---- 2. 約束の帯とそこへの移動. 約束にかかった予定は約束のあとに続く
        cid = next(iter(app.chars))
        app.appoint.all().append({"id": "ap1", "cid": cid, "t": at(day, "15:00"), "place": "cafe", "do": "cafe", "by": "me", "status": "set",
                                  "made": time.time(), "plan": {"cancel_checked": True}})
        app.appoint.save()
        rows, _ = P.day_rows(day)
        ap = band(rows, "appoint")
        go3 = rows[rows.index(ap) - 1]
        assert ap["s"] == 900 and ap["e"] == 1020 and go3["kind"] == "move" and go3["e"] == 900 and go3["to"] == "cafe", (go3, ap)
        cont = band(rows, "item", do="rest", cont=True)
        assert cont["s"] >= 1020 and rows[rows.index(cont) - 1]["kind"] == "move", "約束のあと, 家へ帰ってから続き"
        print("約束: OK | %s に出て 15:00–17:00 約束 → 帰って %s から休むの続き" % (go3["from_hm"], cont["from_hm"]))

        # ---- 3. 下見はセーブを変えない. 新しく入る帯の id. 書き換えは元の行と「戻る」行を外す
        before = [dict(x) for x in P.rec()["items"]]
        pv = P.add(day, "12:00", {"do": "out", "place": "park"}, dry=True)
        assert P.rec()["items"] == before, "下見でセーブが変わった"
        new = [r for r in pv["rows"] if r.get("id") in pv["new"]]
        assert len(new) == 1 and new[0]["s"] == 720 and new[0]["place"] == "park", new
        pv = P.insert(day, "11:00", 60, {"do": "out", "place": "park"}, dry=True)
        assert P.rec()["items"] == before and len(pv["new"]) == 2, pv["new"]          # 入れる帯と, 終わったあとの「戻る」
        assert any(r.get("resume") and r["id"] in pv["new"] for r in pv["rows"]), "戻る帯が新しく"
        P.insert(day, "11:00", 60, {"do": "out", "place": "park"})
        ins = next(x for x in P.rec()["items"] if x.get("arrive"))
        assert any(x.get("of") == ins["id"] for x in P.rec()["items"])
        P.add(day, "11:00", {"do": "out", "place": "aquarium"}, replace=ins["id"])          # 終わりを消して書き換える
        assert not any(x["id"] == ins["id"] or x.get("of") == ins["id"] for x in P.rec()["items"]), "書き換えで戻る行が残った"
        aq = next(x for x in P.rec()["items"] if x.get("place") == "aquarium")
        P.insert(day, "11:00", 90, {"do": "out", "place": "park"}, replace=aq["id"])        # 終わりを付けて書き換える
        assert not any(x["id"] == aq["id"] for x in P.rec()["items"]) and any(x.get("arrive") and x["place"] == "park" for x in P.rec()["items"])
        print("下見・書き換え: OK")

        # ---- 4. 閉じていた間も帯と同じ: 着く時刻に着き, 家へはその時刻に出る
        app.appoint.all()[:] = []
        app.appoint.save()
        put({"at": "00:00", "do": "sleep"}, {"at": "10:00", "do": "out", "place": "mall"}, {"at": "14:00", "do": "rest"},
            {"at": "18:00", "do": "out", "place": "park"})
        rows, _ = P.day_rows(day)
        L.player_state()["stamina"], L.player_state()["money"] = 100, 50000
        app.presence.rec()["pos"] = "home:me"
        rep = O.simulate(at(day, "08:00"), at(day, "19:00"))
        mv = [x for x in rep["timeline"] if x["do"] == "move"]
        tl = [(x["do"], hm(x["t"]), hm(x["end"]), x.get("text", "")[:24]) for x in rep["timeline"]]
        to_mall = next(x for x in mv if "ショッピングモールへ" in x["text"])
        home = next(x for x in mv if "ショッピングモールから家へ" in x["text"])
        to_park = next(x for x in mv if x["text"].startswith("公園へ") or "から公園へ" in x["text"])
        # 着く時刻に着く (出る時刻は見込みで逆算. 実際の移動には電車・バスの待ちの揺らぎが入るので, 数分の遅れは許す. 8 回に 2 回ほど 1 分遅れていた)
        assert at(day, "10:00") - 30 * 60 <= to_mall["end"] <= at(day, "10:00") + 5 * 60, tl
        assert abs(home["t"] - at(day, "14:00")) <= 120, ("家へは 14:00 に出る", tl)
        assert at(day, "18:00") - 30 * 60 <= to_park["end"] <= at(day, "18:00") + 60, tl
        b_go = band(rows, "move", to="mall")
        assert abs(to_mall["t"] - at(day, b_go["from_hm"])) <= 15 * 60, ("帯の出る時刻と食い違う", b_go["from_hm"], hm(to_mall["t"]))
        print("閉じていた間: OK | %s に出て %s にモール / %s に出て家へ / %s に公園" % (hm(to_mall["t"]), hm(to_mall["end"]), hm(home["t"]), hm(to_park["end"])))

        # ---- 5. 予定を組んでいない日 (行動パターンだけ) も, 出かける行動は着く時刻
        P.rec()["items"] = []
        P.save()
        wd = datetime.now() + timedelta(days=2)
        while wd.weekday() >= 5:
            wd += timedelta(days=1)
        wday = wd.strftime("%Y-%m-%d")
        key = ("mon", "tue", "wed", "thu", "fri")[wd.weekday()]
        days = app.offline.cfg()["days"]
        days[key] = [{"at": "00:00", "do": "sleep"}, {"at": "07:00", "do": "rest"}, {"at": "09:00", "do": "work"}, {"at": "18:00", "do": "rest"},
                     {"at": "23:00", "do": "sleep"}]
        app.save_settings({"offline": {"enabled": True, "days": days}})
        L.player_state()["stamina"] = 100
        app.presence.rec()["pos"] = "home:me"
        rep = O.simulate(at(wday, "06:00"), at(wday, "10:00"))
        mv = [x for x in rep["timeline"] if x["do"] == "move"]
        assert mv and at(wday, "09:00") - 30 * 60 <= mv[0]["end"] <= at(wday, "09:00") + 60, [(x["do"], hm(x["t"]), hm(x["end"])) for x in rep["timeline"]]
        print("行動パターンだけの日: OK | 仕事 9:00 → %s に出て %s に職場" % (hm(mv[0]["t"]), hm(mv[0]["end"])))
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
