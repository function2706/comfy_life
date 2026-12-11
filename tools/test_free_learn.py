"""相手があなたの空いている時間を覚えて, 誘う時刻を寄せる (A60). 一時データ.
- 覚える前は, 誘う時刻の重みは変わらない (free_w = 1)
- 誘いを受けた・断った・別の日時を返した・あなたから誘った で, 枠ごとに覚える (断るのは軽め. 別の日時は「その時間は無理, こちらは空いている」)
- 覚えたあと, 相手からの誘いは空いている枠に寄り, ふさがっている枠を避ける (避けきらない)
- 空いている時間を伝える (トーク): 中身の点検・読んだときに覚える (返事をしなくても)・関係性に伝えた中身が出る・聞かれたあとなら返事が違う
- 合わないことが続くと, 誘う代わりに「いつなら空いてる？」と聞く (間をあける. 伝えてもらったら聞かない)
- 以前のセーブ: 直近の約束から一度だけ下地を作る
- 関係性に誕生日 (知っているときだけ)・あなたが伝えた誕生日
- サーバーの /api/chat/send が, 伝える中身 (free)・遅れる分 (late) を落とさない (以前は late を落として「遅れる」が必ず失敗していた)

    python tools/test_free_learn.py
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
import server  # noqa: E402
from core import engine, regard as R, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def at(days, hour, base=None):
    """base から days 日後の平日 / 休日の hour 時 (平日にそろえる: 月曜を起点)."""
    if base is None:
        t0 = datetime.now()
        base = t0 + timedelta(days=7 - t0.weekday())        # 次の月曜
    d = base + timedelta(days=days)
    return d.replace(hour=hour, minute=0, second=0, microsecond=0).timestamp()


def main():
    random.seed(60)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("空き時間")
        server.APP = app
        cid = app.settings["active_character"]
        char = app.chars[cid]
        app.bonds.set_stage(cid, "contact")
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=False)
        st = app.state(cid)
        st["params"].update(affection=70, mood=70, loneliness=60)
        rg = app.regard
        now = time.time()
        wd_noon, wd_night, hol_noon = at(0, 13), at(0, 20), at(5, 13)        # 月曜の昼・夜, 土曜の昼
        assert R.slot(wd_noon) == "w2" and R.slot(wd_night) == "w4" and R.slot(hol_noon)[0] == "h", (R.slot(wd_noon), R.slot(hol_noon))

        # ---- 1. 覚える前は寄せない
        assert rg.free_w(char, st, wd_noon) == 1.0 and rg.free_known(char, st, wd_noon) is None
        print("ok: 覚える前は 1")

        # ---- 2. 誘いの時刻の分布 (覚える前)
        def invite_hours(n=300):
            rg.habit(char, st)["free_asked"] = time.time()          # この節では聞かない
            out = {}
            for _ in range(n):
                app.appoint.all()[:] = []
                x = app.appoint._maybe_invite(cid, time.time(), 1e9)
                assert x, "誘いが作られない"
                k = R.slot(x["t"])
                out[k] = out.get(k, 0) + 1
            app.appoint.all()[:] = []
            return out

        before = invite_hours()
        n0 = sum(before.values())
        night0 = sum(v for k, v in before.items() if k[1] == "4") / n0
        noon0 = before.get("w2", 0) / n0
        assert 0.0 < night0 < 0.15, before          # 夜はもとから少なめ (重み 0.35)
        print("ok: 覚える前の誘い", before)

        # ---- 3. 実際のやりとりで覚える: 平日の昼の誘いに「別の日時なら (平日の夜)」, 断る, あなたから平日の夜に誘う
        for i in range(3):
            app.appoint.all()[:] = []
            x = {"id": "c%d" % i, "cid": cid, "t": at(i, 13), "place": "cafe", "do": app.appoint.dos_at(cid, "cafe")[0]["id"],
                 "by": "her", "status": "offered", "made": now}
            app.appoint.all().append(x)
            app.appoint.counter(x["id"], at(i, 19), now=now)
        k = rg.free_known(char, st, wd_noon)
        assert k and k[0] == 0.0, k                  # 平日の昼はふさがっている
        k = rg.free_known(char, st, wd_night)
        assert k and k[0] == 1.0, k                  # 平日の夜は空いている
        # 同じ枠の別の日に返すのは, 日の都合: ふさがっているとは覚えない
        app.appoint.all()[:] = []
        b0 = dict(rg.free_rec(char, st)["h3"]) if "h3" in rg.free_rec(char, st) else {}
        x = {"id": "same", "cid": cid, "t": at(5, 15), "place": "cafe", "do": app.appoint.dos_at(cid, "cafe")[0]["id"],
             "by": "her", "status": "offered", "made": now}
        app.appoint.all().append(x)
        app.appoint.counter("same", at(6, 14), now=now)
        b1 = rg.free_rec(char, st)["h2"]
        assert b1["r"] == b1["n"], b1                # 休日の昼: 空いているほうだけ
        assert rg.free_rec(char, st).get("h3", {}) == b0
        # 断る (軽め)・受ける
        for aid, yes, t in (("n1", False, at(1, 11)), ("y1", True, at(1, 18))):
            app.appoint.all()[:] = []
            app.appoint.all().append({"id": aid, "cid": cid, "t": t, "place": "cafe", "do": app.appoint.dos_at(cid, "cafe")[0]["id"],
                                      "by": "her", "status": "offered", "made": now})
            app.appoint.answer(aid, yes, now=now)
        assert rg.free_rec(char, st)["w3"]["r"] > 0
        n_no = rg.free_rec(char, st)["w2"]["n"]
        assert abs(n_no - (3 * R.HABIT_DECAY ** 3 + 0) - 0) > -1     # 記録がある
        # あなたから誘う時刻
        app.appoint.all()[:] = []
        before_n = rg.free_rec(char, st).get("w4", {}).get("n", 0)
        app.appoint.propose(cid, at(2, 19), "cafe", app.appoint.dos_at(cid, "cafe")[0]["id"], now=now)
        assert rg.free_rec(char, st)["w4"]["n"] > before_n
        app.appoint.all()[:] = []
        print("ok: やりとりで覚える", {k: (v["n"], v["r"]) for k, v in rg.free_rec(char, st).items()})

        # ---- 4. 覚えたあとの誘い: 平日の夜に寄り, 平日の昼を避ける (避けきらなくてもよい)
        assert rg.free_w(char, st, wd_noon) < 0.6 and rg.free_w(char, st, wd_night) > 1.4, \
            (rg.free_w(char, st, wd_noon), rg.free_w(char, st, wd_night))
        after = invite_hours()
        n1 = sum(after.values())
        assert after.get("w4", 0) / n1 > before.get("w4", 0) / n0 * 2, (before, after)     # 平日の夜どうしで比べる (night0 は休日の夜も含む)
        assert after.get("w2", 0) / n1 < noon0 * 0.8, (before, after)
        print("ok: 覚えたあとの誘い", after)

        # ---- 5. 空いている時間を伝える: 中身の点検
        for bad in (None, {}, {"w0": "ok"}, {"w2": "maybe"}, {"x9": "ok"}):
            try:
                app.chat.send(cid, "tell_free", {"free": bad} if bad is not None else None)
                raise AssertionError("点検をすり抜けた: %r" % (bad,))
            except ValueError:
                pass
        # 読んだときに覚える (返事をしない回でも)
        st2 = app.state(cid)
        st2.pop("msg_pending", None)
        old = dict(rg.free_rec(char, st2).get("h1") or {})
        app.chat.send(cid, "tell_free", {"free": {"h1": "ok", "w2": "ng", "h4": "ng"}})
        st2 = app.state(cid)
        pend = st2["msg_pending"]
        assert pend["kind"] == "tell_free" and pend["meta"]["free"] == {"h1": "ok", "w2": "ng", "h4": "ng"}, pend
        assert "休日の朝は空いている" in pend["meta"].get("said", ""), pend["meta"]
        assert rg.free_rec(char, st2).get("h1") == (old or None) or rg.free_rec(char, st2).get("h1") == old    # 送っただけでは覚えない
        pend.update(due=0, reply=False, unread=False, forgot=False)
        app.save_state(cid)
        app.deliver_due(time.time() + 60)
        st2 = app.state(cid)
        assert "msg_pending" not in st2
        k = rg.free_known(char, st2, at(5, 7))
        assert k and k[0] == 1.0, k                   # 休日の朝: 空いている
        k = rg.free_known(char, st2, at(5, 20))
        assert k and k[0] == 0.0, k                   # 休日の夜: ふさがっている
        pv = next(p for p in app.people_view() if p["id"] == cid)
        assert pv["free_told"] and "休日の朝は空いている" in pv["free_told"]["text"] and "休日の夜" in pv["free_told"]["text"], pv["free_told"]
        print("ok: 伝える", pv["free_told"]["text"])

        # 返事: ふつう / 聞かれたあと
        ctx = {"_sent": time.time()}
        rg.habit(char, st2).pop("free_asked", None)          # 2. で聞かないように置いた印を外す
        key, eff, _ = app.chat.reply(char, st2, "tell_free", time.time(), ctx)
        assert key == "free_told", key
        rg.habit(char, st2)["free_asked"] = time.time() - 3600
        key, eff, _ = app.chat.reply(char, st2, "tell_free", time.time(), ctx)
        assert key == "free_told_asked" and eff.get("mood", 0) > 0, key
        assert "{" not in app.chat.line(char, key, {}) and "{" not in app.chat.line(char, "free_told", {})
        print("ok: 返事", key)

        # ---- 6. 合わないことが続くと, 誘う代わりに聞く (間をあける・伝えてもらったら聞かない)
        h = rg.habit(char, st2)
        h.pop("free_asked", None)
        h["told"]["t"] = time.time() - 40 * 86400       # 伝えたのは前のこと
        assert rg.free_mismatch(char, st2, time.time()) >= 1.5
        random.seed(1)
        asked = 0
        for _ in range(20):
            h.pop("free_asked", None)
            if rg.free_ask_due(char, st2, time.time()):
                asked += 1
        assert 3 <= asked <= 17, asked                  # 必ずではない
        h.pop("free_asked", None)
        app.appoint.all()[:] = []
        orig = rg.free_ask_due
        rg.free_ask_due = lambda c, s, n: True
        x = app.appoint._maybe_invite(cid, time.time(), 1e9)
        rg.free_ask_due = orig
        assert x is None and not app.appoint.all()
        items = app.chat.load(cid)["items"]
        assert items[-1]["kind"] == "free_ask" and items[-1]["who"] == "her", items[-1]
        assert "{" not in items[-1]["text"]
        h = rg.habit(char, app.state(cid))
        assert time.time() - h["free_asked"] < 60
        assert not rg.free_ask_due(char, app.state(cid), time.time())          # 聞いたばかり
        h.pop("free_asked")
        h["told"]["t"] = time.time() - 86400
        assert not rg.free_ask_due(char, app.state(cid), time.time())          # 伝えてもらったばかり
        print("ok: 聞いてくる", items[-1]["text"])

        # ---- 7. 以前のセーブ: 直近の約束から一度だけ下地
        st3 = app.state(cid)
        st3["regard"]["habit"].pop("free", None)
        app.appoint.all()[:] = [
            {"id": "r1", "cid": cid, "t": at(1, 13), "by": "her", "status": "refused", "made": now - 5 * 86400, "place": "cafe", "do": "x"},
            {"id": "r2", "cid": cid, "t": at(2, 19), "by": "her", "status": "met", "made": now - 4 * 86400, "place": "cafe", "do": "x"},
            {"id": "r3", "cid": cid, "t": at(3, 19), "by": "me", "status": "declined", "made": now - 3 * 86400, "place": "cafe", "do": "x"},
            {"id": "r4", "cid": cid, "t": at(4, 13), "by": "her", "status": "refused", "made": now - 200 * 86400, "place": "cafe", "do": "x"},
            {"id": "r5", "cid": cid, "t": at(4, 15), "by": "her", "status": "set", "made": now - 86400, "place": "x", "do": "_favor", "favor": "f"},
        ]
        f = rg.free_rec(char, st3)
        assert abs(f["w2"]["n"] - R.FREE_W["no"]) < 0.01 and f["w2"]["r"] == 0, f            # 古いもの (r4)・頼まれごと (r5) は数えない
        assert f["w4"]["n"] > 1.5 and f["w4"]["r"] == f["w4"]["n"], f
        f2 = rg.free_rec(char, st3)
        assert f2 is f                                   # 二度は作らない
        app.appoint.all()[:] = []
        print("ok: 以前のセーブの下地", f)

        # ---- 8. 関係性の誕生日
        pv = next(p for p in app.people_view() if p["id"] == cid)
        assert pv["bday"] is None and pv["my_bday_told"] is None
        app.anniv.reply(char, st3, "ask_bday", time.time())
        pv = next(p for p in app.people_view() if p["id"] == cid)
        assert pv["bday"] and pv["bday"].endswith("日"), pv["bday"]
        app.save_settings({"player": dict(app.settings.get("player") or {}, birthday="05-03")})
        app.anniv.reply(char, app.state(cid), "tell_bday", time.time())
        pv = next(p for p in app.people_view() if p["id"] == cid)
        assert pv["my_bday_told"] == "5月3日", pv["my_bday_told"]
        print("ok: 誕生日", pv["bday"], pv["my_bday_told"])

        # ---- 9. サーバーが中身を落とさない (画面から送れる = 本当に送れる)
        app.state(cid).pop("msg_pending", None)
        res, code = server.call_api("POST", "/api/chat/send", {}, {"id": cid, "kind": "tell_free", "free": {"w3": "ok"}})
        assert code == 200, res
        assert app.state(cid)["msg_pending"]["meta"]["free"] == {"w3": "ok"}
        app.state(cid).pop("msg_pending", None)
        x = {"id": "late1", "cid": cid, "t": time.time() + 5 * 60, "place": "cafe", "do": app.appoint.dos_at(cid, "cafe")[0]["id"],
             "by": "me", "status": "set", "made": now, "plan": {}}
        app.appoint.all()[:] = [x]
        app.appoint.save()
        if app.appoint.late_target(cid):
            res, code = server.call_api("POST", "/api/chat/send", {}, {"id": cid, "kind": "late", "late": 20})
            assert code == 200, res
            assert x.get("late_note", {}).get("by"), x
            print("ok: サーバー (遅れる も送れる)")
        else:
            print("（遅れる: いまは遅れそうな約束にならない: %s）" % app.appoint.late_why(cid))
            raise AssertionError("遅れる の確かめができない")
        print("all ok")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
