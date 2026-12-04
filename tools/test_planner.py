"""あなたの予定 (core/planner.py) と, 画面を閉じていた間の決まる順番 (core/offline.py).

    python tools/test_planner.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import engine, geo, store  # noqa: E402

geo.INSTANT = True          # 移動の時間は tools/test_geo.py で


def at(date, hm):
    return datetime.strptime("%s %s" % (date, hm), "%Y-%m-%d %H:%M").timestamp()


def main():
    random.seed(4)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("予定")
        P, O, L = app.planner, app.offline, app.life
        now = time.time()
        d0 = datetime.fromtimestamp(now)
        tom = (d0 + timedelta(days=1)).strftime("%Y-%m-%d")
        day3 = (d0 + timedelta(days=3)).strftime("%Y-%m-%d")

        # ---- 1. 組める先の日数は段取りのスキルしだい. 何も組んでいなければ今までどおり
        assert not P.active()
        L.player_state()["skills"].update(work=10, budget=10)
        assert P.horizon_days() == 1
        try:
            P.add(day3, "10:00", {"do": "rest"})
            raise AssertionError("先の日まで組めてしまった")
        except ValueError as e:
            assert "まだ組めません" in str(e)
        L.player_state()["skills"].update(work=80, budget=70)
        assert P.horizon_days() == 4
        P.add(day3, "10:00", {"do": "rest"})
        print("組める日数: OK")

        # ---- 2. 過ぎた日の予定は消える
        yday = (d0 - timedelta(days=1)).strftime("%Y-%m-%d")
        P.rec()["items"].append({"id": "old", "date": yday, "at": "10:00", "do": "rest"})
        P.purge(now)
        assert not any(x["id"] == "old" for x in P.rec()["items"])
        P.rec()["items"] = []
        print("過ぎた日の予定: OK")

        # ---- 3. 決まる順番: 予定 → (できなければ) 未指定時コマンド (優先度順. できないものは飛ばす) → 設定の行動パターン → 何もしない
        P.add(tom, "03:00", {"do": "out", "place": "supermarket"})        # 夜中は閉まっている
        P.add(tom, "09:00", {"do": "out", "place": "supermarket"})        # 5 分で次の予定 → 切り上げ (スーパーのふだんの買い物より短い)
        P.add(tom, "09:05", {"do": "chores"})
        P.set_fallback([{"do": "out", "place": "mall"}, {"do": "practice", "skill": "work"}])     # 夜中はモールも閉まっている
        t0, t1 = at(tom, "02:00"), at(tom, "12:00")
        L.player_state()["stamina"] = 100
        rep = O.simulate(t0, t1)
        tl = rep["timeline"]
        first = tl[0]
        # 予定を入れた日は行動パターンを写すので, 最初の予定の前も行動パターンの続き (以前は「予定なし」で未指定時コマンドだった)
        assert first["plan"]["src"] == "plan" and first["plan"]["orig"] == "寝る" and first["do"] == "sleep", first
        night = next(x for x in tl if x["plan"] and x["plan"].get("at") == "03:00")
        assert night["plan"]["src"] == "fallback" and "閉まっていた" in night["plan"]["why"] and night["do"] == "practice", night
        shop = next(x for x in tl if x["plan"] and x["plan"].get("at") == "09:00")
        assert shop["plan"]["src"] == "plan" and shop["plan"]["cut"], shop
        ch = next(x for x in tl if x["plan"] and x["plan"].get("at") == "09:05")
        assert ch["plan"]["src"] == "plan" and ch["do"] == "chores"
        # 未指定時コマンドが無ければ設定の行動パターン. それも無ければ何もしない
        P.set_fallback([])
        P.rec()["items"] = []
        P.add(tom, "03:00", {"do": "out", "place": "supermarket"})
        rep = O.simulate(at(tom, "03:00"), at(tom, "05:00"))
        assert rep["timeline"][0]["plan"]["src"] == "routine", rep["timeline"][0]
        app.save_settings({"offline": {"enabled": False}})
        rep = O.simulate(at(tom, "03:00"), at(tom, "05:00"))
        assert rep and rep["timeline"][0]["plan"]["src"] == "none", rep
        app.save_settings({"offline": {"enabled": True}})
        print("決まる順番・切り上げ: OK")

        # ---- 4. 約束の時刻は約束が先 (組むときもぶつからないように). 閉じていた間に会えば, 良い影響は出にくい
        cid = next(c for c in app.chars if app.bonds.stage(c) != "live")
        app.bonds.set_stage(cid, "contact")
        x = {"id": "ap1", "cid": cid, "t": at(tom, "14:00"), "place": "cafe", "do": "cafe", "by": "me", "status": "set",
             "made": now, "plan": {"cancel_checked": True}}
        app.appoint.all().append(x)
        app.appoint.save()
        try:
            P.add(tom, "14:30", {"do": "rest"})
            raise AssertionError("約束とぶつかる予定を組めた")
        except ValueError as e:
            assert "約束" in str(e)
        P.rec()["items"] = []
        P.add(tom, "13:00", {"do": "out", "place": "park"})
        kinds = [(datetime.fromtimestamp(s).strftime("%H:%M"), k) for s, e, k, _ in P.slots(at(tom, "13:00"), at(tom, "18:00"))]
        assert ("14:00", "appoint") in kinds and kinds[0] == ("13:00", "plan"), kinds
        seen = {}
        real_act = app.act

        def spy(aid, cid=None, dress=None, opts=None):
            seen.update(opts or {})
            return real_act(aid, cid, dress=dress, opts=opts)
        app.act = spy
        rep = O.simulate(at(tom, "13:00"), at(tom, "18:00"))
        app.act = real_act
        ap = next(t for t in rep["timeline"] if t["do"] == "appoint")
        assert app.appoint.get("ap1")["status"] == "met" and seen.get("auto_weak"), (ap, seen)
        # 約束へも移動する: 約束の時刻に着くように前の予定 (公園) を切り上げて出て, 約束のあとは約束の場所から帰る
        # (以前は移動なしで, 14:00 ちょうどまで公園にいて約束の場所に現れていた)
        x.update(status="set", t=at(tom, "14:00"))
        app.appoint.save()
        inst, geo.INSTANT = geo.INSTANT, False
        ev = (geo.EV_DELAY, geo.EV_JAM)
        geo.EV_DELAY = geo.EV_JAM = 0.0
        try:
            L.player_state()["stamina"], L.player_state()["money"] = 100, 50000
            app.presence.rec()["pos"] = "home:me"
            rep = O.simulate(at(tom, "12:30"), at(tom, "18:00"))
        finally:
            geo.INSTANT = inst
            geo.EV_DELAY, geo.EV_JAM = ev
        tl = [(t["do"], t.get("text", ""), t["t"], t["end"]) for t in rep["timeline"]]
        hm = lambda v: datetime.fromtimestamp(v).strftime("%H:%M")      # noqa: E731
        i_ap = next(i for i, y in enumerate(tl) if y[0] == "appoint")
        mv = tl[i_ap - 1]
        assert mv[0] == "move" and "カフェ" in mv[1] and mv[3] <= at(tom, "14:00") + 60, [(a, b, hm(c), hm(d)) for a, b, c, d in tl]
        park = next(y for y in tl if y[0] == "out")
        assert park[3] <= mv[2] + 60, ("公園を切り上げずに約束へ", [(a, b, hm(c), hm(d)) for a, b, c, d in tl])
        assert any(y[0] == "move" and y[1].startswith("カフェ") and "から家へ" in y[1] for y in tl[i_ap:]), ("約束のあと, 約束の場所から帰らない", tl)
        print("約束への移動: OK | 公園 〜%s → %s（%s〜%s）→ 約束 %s" % (hm(park[3]), mv[1][:20], hm(mv[2]), hm(mv[3]), hm(tl[i_ap][2])))
        # 自動で過ごした分は, 良い影響が出にくい (効き目を 4 割に)
        real_realize = app.bonds.realize
        app.bonds.realize = lambda char, st, eff, aid, now, gift=None: (dict(eff), "")
        st = app.state(cid)
        gains = []
        for weak in (False, True):
            st["cooldowns"], st["override"], st["contacts"] = {}, None, []
            app.set_params({"mood": 50}, cid)
            app.act("message", cid, opts={"msg_kind": "thanks", "auto_weak": weak})
            st.pop("msg_pending", None)
            gains.append(st["params"]["mood"] - 50)
        app.bonds.realize = real_realize
        assert gains[1] <= gains[0], gains
        print("約束が先・自動で会う: OK", ap["text"][:30])

        # ---- 5. 画面を開いているとき: 予定の時刻になったら知らせて記録するだけ (何もしない)
        P.rec()["items"] = [{"id": "n1", "date": d0.strftime("%Y-%m-%d"), "at": (d0 - timedelta(minutes=3)).strftime("%H:%M"),
                             "do": "out", "place": "supermarket"}]
        mode0, money0 = app.presence.rec().get("mode"), L.player_state()["money"]
        msgs = P.live(time.time())
        assert msgs and "予定の時刻になった" in msgs[0], msgs
        assert app.presence.rec().get("mode") == mode0 and L.player_state()["money"] == money0, "何もしない"
        assert not P.live(time.time()), "一度だけ"
        assert any("予定の時刻になった" in e["text"] for e in app.solo.mylog()), "記録する"
        print("画面を開いているとき: OK")

        # ---- 6. 自動の応答: 方針どおり (効き目は弱く, 読み違えることも). 方針が無ければ無難な対応
        P.set_auto(street=None)
        assert O._auto_choice("call") == ("nod", False)
        P.set_auto(street="chat")
        picks = [O._auto_choice("call")[0] for _ in range(400)]
        assert 0.6 < picks.count("chat") / 400.0 < 0.9, picks.count("chat")
        assert O._auto_choice("sight")[0] in ("talk", "pass")
        # 弱さ: ばったりの効き目は半分
        app.bonds.realize = lambda char, st, eff, aid, now, gift=None: (dict(eff), "")
        st["params"]["mood"] = 50
        pend = {"kind": "char", "who": cid, "type": "call", "where": "公園", "with": None, "name": "", "t": now}
        app.street._weak = True
        app.street._resolve_char(pend, "chat", True, True, time.time())
        weak_gain = st["params"]["mood"] - 50
        st["params"]["mood"] = 50
        app.street._weak = False
        app.street._resolve_char(pend, "chat", True, False, time.time())
        full_gain = st["params"]["mood"] - 50
        app.bonds.realize = real_realize
        assert 0 < weak_gain < full_gain, (weak_gain, full_gain)
        # 届いたメッセージ: 返事の方針があれば自動で返す (トークに「自動」)
        P.set_auto(street="chat", reply="cheerful")
        app.state(cid)["approach"] = None
        app.presence.eagerness_apart = lambda ctx: 1.5
        app.presence.cfg()["approach_apart_rate_per_hour"] = 50
        out = []
        for _ in range(10):
            app.state(cid)["approach"] = None
            app.state(cid)["ap_last"] = {}
            app.set_params({"boredom": 70, "loneliness": 70, "affection": 60, "mood": 65}, cid)
            out = O._messages(at(tom, "10:00"), at(tom, "16:00"))
            if out:
                break
        assert out and out[0].get("auto_reply"), out
        assert any("自動" in it["text"] for it in app.chat.thread(cid)["items"] if it["who"] == "me")
        print("自動の応答: ばったりの効き目 %.1f / 手で %.1f, 読み違え %.0f%%" % (weak_gain, full_gain, 100 - picks.count("chat") / 4.0))

        # ---- 7. 何も組んでいなければ今までどおり (予定の印は付かない)
        P.rec()["items"], P.rec()["fallback"] = [], []
        P.set_auto(None, None)
        rep = O.simulate(at(tom, "15:00"), at(tom, "20:00"))
        assert rep and not any(t.get("plan") for t in rep["timeline"] if t["do"] != "appoint")
        print("何も組んでいない日: OK")

        copy_and_insert(app, at, tom, day3, now)
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def copy_and_insert(app, at, tom, day3, now):
    """予定を入れた日は行動パターンを写す (時刻ごとの上書き) / 挿入 (着く時刻と長さ. 行き帰りの移動つき, 終わったら元へ) /
    以前のセーブ (写していない) への一度だけの遡及 / まだ写していない日の行 (r:日付:時刻) の書き換え・消し."""
    P, O = app.planner, app.offline
    app.appoint.all()[:] = []
    app.appoint.save()
    wk = O.cfg()["days"][["mon", "tue", "wed", "thu", "fri", "sat", "sun"][datetime.strptime(tom, "%Y-%m-%d").weekday()]]
    routine_at = [b["at"] for b in wk]
    # 1. 1 つ入れると, その曜日の行動パターンを写してから, その時刻を上書き (以前は, その予定が日の終わりまで続いた)
    P.rec()["items"] = []
    P.add(tom, "14:00", {"do": "out", "place": "park"})
    xs = [x for x in P.rec()["items"] if x["date"] == tom]
    assert sorted(set(routine_at) | {"14:00"}) == [x["at"] for x in xs], [x["at"] for x in xs]
    assert all(x.get("copy") for x in xs if x["at"] != "14:00") and not next(x for x in xs if x["at"] == "14:00").get("copy")
    nxt = min(_m(a) for a in routine_at if _m(a) > _m("14:00"))
    sl = [(s, e, k, x) for s, e, k, x in P.slots(at(tom, "14:00"), at(tom, "23:59")) if k == "plan"]
    assert sl[0][3]["at"] == "14:00" and sl[0][1] == at(tom, "%02d:%02d" % divmod(nxt, 60)), "次の行動パターンの行で終わる"
    print("写して上書き: OK", len(xs), "行")
    # 2. まだ写していない日の行 (画面の r:日付:時刻): 消す・書き換えると, その日を写してから
    rows, planned = P.day_rows(day3, now)
    assert not planned and all(r["id"].startswith("r:") for r in rows if r["kind"] == "item")
    r0 = next(r for r in rows if r["kind"] == "item" and r["at"] != "00:00")
    P.remove(r0["id"])
    ats = [x["at"] for x in P.rec()["items"] if x["date"] == day3]
    assert r0["at"] not in ats and len(ats) == len([r for r in rows if r["kind"] == "item"]) - 1, ats
    rows, planned = P.day_rows(day3, now)
    assert planned
    print("まだ写していない日の行: OK")
    # 3. 挿入: 着く時刻と長さ. 終わったらその時刻にしていたことへ戻る (戻る行). 間の予定は上書き. 挿入を消すと戻る行も
    P.rec()["items"] = []
    P.add(tom, "10:00", {"do": "rest"})
    P.add(tom, "16:00", {"do": "chores"})
    # 10〜16 時は自分の予定だけに (写した行動パターンの昼ご飯などが, 挿入の終わりと重なると「戻る」行が要らなくなるので)
    P.rec()["items"] = [x for x in P.rec()["items"] if not (x["date"] == tom and "10:00" < x["at"] < "16:00")]
    pv = P.insert(tom, "11:00", 60, {"do": "out", "place": "mall"}, now=now, dry=True)
    assert [x for x in P.rec()["items"] if x.get("arrive")] == [], "下見では入れない"
    kinds = [(r["kind"], r["at"]) for r in pv["rows"]]
    assert ("item", "11:00") in kinds and ("item", "12:00") in kinds, kinds
    i_ins = kinds.index(("item", "11:00"))
    assert pv["rows"][i_ins - 1]["kind"] == "move" and pv["rows"][i_ins - 1]["to"] == "mall", "行きの移動が前に"
    back = next(r for r in pv["rows"] if r["kind"] == "item" and r["at"] == "12:00")
    assert back["do"] == "rest" and back.get("resume"), back
    P.insert(tom, "11:00", 60, {"do": "out", "place": "mall"}, now=now)
    ins = next(x for x in P.rec()["items"] if x.get("arrive"))
    assert ins["end"] == "12:00" and any(x.get("of") == ins["id"] for x in P.rec()["items"])
    # 閉じていた間: 着く時刻から逆算して出る (家 → モールは時間がかかるので, 11 時より前に家を出る). 移動の時間を本当に使う
    from core import geo as geo_mod
    inst, geo_mod.INSTANT = geo_mod.INSTANT, False
    try:
        rep = O.simulate(at(tom, "10:00"), at(tom, "13:30"))
    finally:
        geo_mod.INSTANT = inst
    tl = rep["timeline"]
    go = next(x for x in tl if x["do"] == "move" and "モール" in x["text"] and x["t"] < at(tom, "11:00"))
    mall = next(x for x in tl if x["do"] == "out")
    assert go["t"] < at(tom, "11:00") - 60 and mall["t"] <= at(tom, "11:00") + 30 * 60, (go, mall)
    assert any(x["do"] == "rest" and x["t"] >= at(tom, "12:00") for x in tl), "終わったら元の予定へ戻る"
    P.remove(ins["id"])
    assert not any(x.get("arrive") or x.get("of") for x in P.rec()["items"]), "挿入を消すと戻る行も"
    # 長すぎる挿入: 間の予定は上書き (消える行を返す). 日をまたぐ・出る時刻が過ぎた・約束にかかるは入れられない
    pv = P.insert(tom, "15:00", 120, {"do": "out", "place": "park"}, now=now, dry=True)
    assert any(r["at"] == "16:00" for r in pv["removed"]), pv["removed"]
    for args, word in (((tom, "23:00", 120), "日をまたいで"), ((tom, "00:10", 15), "過ぎて")):
        try:
            P.insert(args[0], args[1], args[2], {"do": "out", "place": "park"}, now=at(tom, "00:05") if word == "過ぎて" else now, dry=True)
            raise AssertionError("入れられてしまった: " + word)
        except ValueError as e:
            assert word in str(e), e
    # 戻ってからが短い (30 分未満): 戻らずに次の予定へ
    pv = P.insert(tom, "15:00", 45, {"do": "out", "place": "park"}, now=now, dry=True)
    assert any("戻らずに" in n for n in pv["notes"]) and not any(r.get("resume") for r in pv["rows"] if r["kind"] == "item"), pv["notes"]
    print("挿入: OK", go["text"][:30])
    # 4. 以前のセーブ (写していない): 一度だけ, 空いた時刻に写す (同じ時刻は予定のまま. 二度は写さない)
    ps = app.life.player_state()
    ps["plan"] = {"items": [{"id": "o1", "date": tom, "at": "14:00", "do": "out", "place": "park"}], "fallback": [], "auto": {"street": None, "reply": None}}
    xs = [x for x in P.rec()["items"] if x["date"] == tom]
    assert len(xs) == len(set(routine_at) | {"14:00"}) and next(x for x in xs if x["at"] == "14:00")["id"] == "o1"
    n = len(P.rec()["items"])
    assert len(P.rec()["items"]) == n and P.rec()["copied"] == 1
    print("以前のセーブ: OK")


def _m(hm):
    h, m = hm.split(":")
    return int(h) * 60 + int(m)


if __name__ == "__main__":
    main()
