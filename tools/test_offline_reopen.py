"""画面を閉じていた間のあとで開いたとき (outdoor.check_gap → offline.simulate):
- 開いた時刻がまだ勤め (仕事・アルバイトのシフト) の途中なら, 家へは帰らず職場・バイト先にいるまま (mode work).
  帰りの移動・運賃は無く, 残業を開いた時刻より先まで先払いしない. 戻ると, 開いてからの分の給料が出る (二重にならない).
  勤めのあとで開けば, これまでどおり家. 開き直し (二度目) で動かない.
- 閉じていた間に来たメッセージ (トークは届いた時刻にさかのぼる) が「観た？」なら, 「返す」に肯定・否定が並び, 返せる
  (以前は待っている働きかけの時刻とずれて文面が見つからず, 出なかった) (一時データ).

    python tools/test_offline_reopen.py
"""
import os
import random
import shutil
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, react, store  # noqa: E402


def ts(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M").timestamp()


def reopen(app, beat, now):
    """beat (最後の心拍) に家で閉じて, now に開いた."""
    P = app.presence
    if P.rec().get("mode") != "none":
        P.back(beat)
    P.rec().update(beat=beat, input=beat, pos="home:me")
    P.save()
    app.life.player_state()["last_tick"] = beat
    return app.outdoor.check_gap(now)


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("開いたとき")
        P, L = app.presence, app.life
        home_lab = "から家へ"

        # ---- 1. 月曜 08:00 に閉じて 11:00 に開いた: 仕事の途中 → 職場にいるまま
        for seed in range(6):                       # 早退・残業のくじが変わっても
            random.seed(seed)
            now = ts("2026-10-12 11:00")
            r = reopen(app, ts("2026-10-12 08:00"), now)
            rep = L.player_state()["offline_report"]
            assert r and r.get("report"), r
            last = rep["timeline"][-1]
            early = any("早退" in n or "抜けた" in n or "休んだ" in n for w in rep["works"] for n in w["notes"])
            if early:                               # 早退した日は, これまでどおり家へ
                assert P.rec()["mode"] == "none" and "still" not in rep, rep["timeline"][-1]
                continue
            assert rep.get("still") == {"do": "work", "place": "office"}, rep.get("still")
            assert last["do"] == "work" and "開いたときも仕事中" in last["text"], last
            assert not any(x["do"] == "move" and home_lab in x["text"] for x in rep["timeline"]), "帰りの移動を組んだ"
            assert all(w["end"] <= now + 1 for w in rep["works"]), "残業を開いた時刻より先まで払った"
            p = P.rec()
            assert p["mode"] == "work" and p["pos"] == "office" and abs(p["arrived"] - now) < 1, p
            assert app.geo.where(now) == "office", app.geo.where(now)
            assert app.outdoor.check_gap(now + 5) is None, "開き直しで動いた"
            assert P.rec()["mode"] == "work"
            m0 = L.player_state()["money"]
            back = app.come_back(at=now + 2 * 3600, quiet=True)
            assert back.get("pay", 0) > 0 and L.player_state()["money"] > m0, back
            print("11:00 に開いた:", last["text"], "/ 戻って", back["text"])
            break
        else:
            raise AssertionError("どの種でも早退した")

        # ---- 1b. 昼休み (勤めの合間の食事) の途中で開いた: このあとも仕事なので職場にいるまま
        now = ts("2026-10-19 12:20")
        reopen(app, ts("2026-10-19 08:00"), now)
        rep = L.player_state()["offline_report"]
        early = any("早退" in n or "抜けた" in n or "休んだ" in n for w in rep["works"] for n in w["notes"])
        if not early:
            assert rep["timeline"][-1]["do"] == "meal" and "休憩中" in rep["timeline"][-1]["text"], rep["timeline"][-1]
            assert rep.get("still") == {"do": "work", "place": "office"} and P.rec()["mode"] == "work" and P.rec()["pos"] == "office", rep.get("still")
            assert not any(x["do"] == "move" and home_lab in x["text"] for x in rep["timeline"])
            print("昼休みに開いた:", rep["timeline"][-1]["text"])
        app.come_back(at=now + 600, quiet=True) if P.rec()["mode"] != "none" else None

        # ---- 1c. 家事の途中で閉じた: 最後の心拍で終えた (開いたあとも続いて, 閉じていた間じゅうしていたことにならない)
        P.declare("busy", ts("2026-10-17 21:00"))
        P.rec()["solo"] = {"kind": "chores", "skill": "dishes", "t": ts("2026-10-17 21:00")}
        P.save()
        beat = ts("2026-10-17 21:30")
        P.rec().update(beat=beat, input=beat)
        L.player_state()["last_tick"] = beat
        g = app.outdoor.check_gap(ts("2026-10-18 09:00"))
        assert P.rec()["mode"] == "none" and not P.rec().get("solo"), P.rec()
        ll = P.rec()["last_left"]
        assert abs(ll["back"] - beat) < 1 and ll["solo"]["kind"] == "chores", ll
        assert g and "家事" in g["text"], g
        print("家事の途中で閉じた:", g["text"][:60])

        # ---- 2. 月曜 08:00 に閉じて 20:00 に開いた: 勤めのあと → 家
        reopen(app, ts("2026-10-13 08:00"), ts("2026-10-13 20:00"))
        rep = L.player_state()["offline_report"]
        assert "still" not in rep and P.rec()["mode"] == "none" and app.geo.where(ts("2026-10-13 20:00")) == "home:me", rep.get("still")
        print("20:00 に開いた: 家")

        # ---- 3. アルバイト: シフト中に開けばバイト先, シフトのあとなら家
        E = app.earn
        ps = L.player_state()
        while not E.apply("book", [{"days": "mon,tue,wed,thu,fri,sat,sun", "from": "10:00", "to": "18:00"}])["ok"]:
            ps.pop("pt_rejected", None)
        from core import offline
        days = {d: [{"at": "00:00", "do": "sleep"}, {"at": "09:00", "do": "parttime"}, {"at": "19:00", "do": "rest"}] for d in offline.DAY_KEYS}
        app.settings.setdefault("offline", {})["days"] = days
        app.settings["offline"]["enabled"] = True
        now = ts("2026-10-14 12:00")
        reopen(app, ts("2026-10-14 08:00"), now)
        rep = L.player_state()["offline_report"]
        p = P.rec()
        assert rep.get("still", {}).get("do") == "parttime", rep["timeline"][-2:]
        assert p["mode"] == "work" and p.get("job") == "parttime" and p["pos"] == "bookstore" and p.get("place") == "bookstore", p
        assert not any(x["do"] == "move" and home_lab in x["text"] for x in rep["timeline"])
        att0 = E.pt()["att"].get("2026-10-14", 0)
        back = app.come_back(at=now + 3600, quiet=True)
        assert back.get("pay", 0) > 0 and "バイト" in back["text"], back
        assert E.pt()["att"]["2026-10-14"] > att0
        print("バイト中に開いた:", rep["timeline"][-1]["text"], "/ 戻って", back["text"])
        reopen(app, ts("2026-10-15 08:00"), ts("2026-10-15 18:30"))      # 18:00 でシフトは終わり (枠は 19:00 まで)
        rep = L.player_state()["offline_report"]
        assert "still" not in rep and P.rec()["mode"] == "none", rep.get("still")
        print("シフトのあとに開いた: 家")

        # ---- 4. 閉じていた間に来た「観た？」: 肯定・否定が並び, 返せる
        cid = next(c for c in app.chars)
        st = app.state(cid)
        t_open = ts("2026-10-16 12:00")
        app.chat.add(cid, "her", "📱『昨日の『ドラマ・ステージ』、観た？』", kind="approach", t=t_open - 900, ap="msg_tv")
        st["approach"] = {"id": "msg_tv", "t": t_open, "until": t_open + 1800, "presence": "gone"}
        g, tg = react.group(app, cid, st, t_open + 60)
        assert g and "re_yes" in g["kinds"] and "re_no" in g["kinds"], g
        assert react.ap_yn(app, cid, st["approach"])
        app.presence._reply(app.chars[cid], st, app.presence.find("msg_tv"), "re_yes", t_open + 60)
        assert st.get("approach") is None
        # 印の無い以前の記録は時刻で (ずれていれば, これまでどおり問いかけとしては見つからない)
        app.chat.add(cid, "her", "📱『昨日の番組、観た？』", kind="approach", t=t_open + 3000)
        assert react.ap_yn(app, cid, {"id": "msg_tv", "t": t_open + 3000.2})
        assert not react.ap_yn(app, cid, {"id": "msg_chat", "t": t_open + 9000}), "ほかの働きかけの文面を拾った"
        print("閉じていた間の「観た？」:", [k for k in g["kinds"] if k in react.YN])
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
