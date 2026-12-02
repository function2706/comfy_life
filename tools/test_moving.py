"""S47 (A51): 相手の引っ越し・家の場所を知っているか・同居の引っ越し (一時データ).

    python tools/test_moving.py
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
from core import engine, moving as M, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


class Fixed:
    """random.random を決め打ちする (中で使う random.randint などはそのまま)."""
    def __init__(self, v):
        self.v, self.r = v, random.random

    def __enter__(self):
        M.random.random = lambda: self.v

    def __exit__(self, *a):
        M.random.random = self.r


def main():
    random.seed(47)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("引っ越し")
        cid = app.settings["active_character"]
        app.bonds.end() if app.bonds.together(cid) else None
        app.bonds.set_stage(cid, "visit")
        char, st = app.char(cid), app.state(cid)
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=True, busy=False, asleep=False)
        app._call_missed = lambda *a, **k: None
        app.make_icon = lambda *a, **k: None
        app.ring.offer = lambda *a, **k: False           # 頼みごとは電話でなくメッセージで (確かめやすく)
        MV, G = app.moving, app.geo
        now = time.time()
        home = "home:" + cid
        app.set_params({"affection": 70, "trust": 70, "mood": 70}, cid)

        # ---- 1. 遡及: 家に行ける仲は知っている / 連絡先は知らない (頼まれごとの約束があれば知っている)
        st.pop("home", None)
        assert MV.knows(cid) and st["home"]["kv"] == 0 and home in app.places.homes()
        other = app.new_character("みお")["id"]
        app.select_character(cid)
        app.bonds.set_stage(other, "contact")
        assert not MV.knows(other) and app.state(other)["home"]["kv"] is None
        print("遡及: OK")

        # ---- 2. 起きやすさ: 年に 0.2〜0.7 回の目安 (性格・暮らし方の倍率込み)
        for ty in ("office", "student"):
            c2 = dict(char, life={"type": ty})
            y = MV.chance(c2, st) * 365
            assert 0.2 <= y <= 0.7, (ty, y)
        n = 0
        for _ in range(4000):                    # 予定中・越して 1 年以内は決めない
            st["home"].update(plan=None, t=now - 10 * 86400)
            st["home"].pop("plan")
            with Fixed(0.0):
                MV.daily(char, st, now)
            n += bool(st["home"].get("plan"))
        assert n == 0, n
        print("起きやすさ: OK | 1 年あたり %.2f 回" % (MV.chance(char, st) * 365))

        # ---- 3. 自分の都合で越す: 予定 → 当日に家が変わる. 話さなければ新しい家は分からない
        st["home"]["t"] = 0
        with Fixed(0.99):                        # 話さない
            p = MV._own(char, st, now)
        assert p["to"] == "new" and not p["told"] and 13 <= (p["t"] - now) / 86400 <= 41
        xy0 = list(G.pt(home)["xy"])
        MV.daily(char, st, p["t"] - 3600)        # 前の日: 何も起きない
        assert MV.plan(cid) and MV.knows(cid)
        MV.daily(char, st, p["t"] + 60)
        MV.daily(char, st, p["t"] + 120)         # 二重に開いても, 二度は越さない
        assert st["home"]["v"] == 1 and not MV.plan(cid) and not MV.knows(cid)
        assert G.pt(home)["xy"] != xy0, "家の点が変わる"
        assert home not in app.places.homes() and not app.appoint.dos_at(cid, home)
        assert app.appoint.now_why(cid) == "家の場所を知りません"
        assert "新しい家の場所は知らない" in MV.view(cid, st, now)
        print("越した: OK | %s" % MV.view(cid, st, now))

        # ---- 4. 聞く: 教える / 濁す / しつこい (会話とメッセージ)
        assert "ask_home" in app.asktalk.available(char, st)
        with Fixed(0.99):
            k, eff, ex = MV.asked(char, st, now)
        assert k == "moving.ask_vague" and not MV.knows(cid)
        with Fixed(0.0):
            k, eff, ex = MV.asked(char, st, now + 3600)
        assert k == "moving.ask_pester" and not MV.knows(cid), "7 日のうちの 2 回目はしつこい"
        st["home"]["asks"] = []
        with Fixed(0.0):
            k, eff, ex = MV.asked(char, st, now)
        assert k == "moving.ask_ok" and MV.knows(cid) and "歩いて" in ex["place"]
        assert home in app.places.homes() and "ask_home" not in app.asktalk.available(char, st)
        t = app.chat.line(char, "moving.ask_ok", ex)
        assert t.startswith("📱『") and ex["place"] in t
        print("聞く: OK | %s" % t)

        def moved(tell=0.99):
            st["home"]["t"] = 0
            with Fixed(tell):
                p = MV._own(char, st, now)
            MV.daily(char, st, p["t"] + 60)
            return p

        # ---- 5. 一緒に家に上がる / 相手から家に誘われる → 知る
        moved()
        assert not MV.knows(cid)
        app.bonds.start(cid, "visit", now)
        assert MV.knows(cid), "一緒に上がれば分かる"
        app.bonds.end(go_home=False)
        moved()
        x = {"id": "t1", "cid": cid, "place": home, "t": now + 86400, "status": "offered"}
        app.appoint._her_home(x, now)
        assert MV.knows(cid), "家に誘われた (場所が添う)"
        print("一緒に上がる・誘われる: OK")

        # ---- 6. 約束の付け替え: 相手の家の約束があれば, 当日に場所を送ってくる
        st["home"]["t"] = 0
        with Fixed(0.99):
            p = MV._own(char, st, now)
        x = {"id": "ap1", "cid": cid, "place": home, "t": p["t"] + 15 * 3600, "do": "visit_home", "by": "me", "status": "set", "made": now}
        app.appoint.all().append(x)
        MV.daily(char, st, p["t"] + 60)
        assert MV.knows(cid) and x["place"] == home
        assert any("新しい家" in it["text"] for it in app.chat.load(cid)["items"] if it["who"] == "her")
        app.appoint.all().remove(x)
        print("約束の付け替え: OK")

        # ---- 7. 手伝いを頼まれて受ける → 当日 10 時の頼まれごと. 受けたまま当日なら知る
        app.earn.favors()[:] = []
        st["home"]["t"] = 0
        with Fixed(0.0):
            p = MV._own(char, st, now)
        assert p["told"] and p.get("help"), p
        fx = app.appoint.find(p["help"])
        assert fx["fkind"] == "move" and fx["t"] == p["t"] + 10 * 3600, fx
        fx["status"] = "set"
        MV.daily(char, st, p["t"] + 60)
        assert MV.knows(cid) and st["home"]["v"] >= 1
        fx["status"] = "cancelled"
        print("手伝い: OK")

        # ---- 8. ランダムな頼まれごとに引っ越しは来ない
        kinds = set()
        app.set_params({"affection": 100}, cid)
        for i in range(300):
            app.earn.favors()[:] = []
            for f in app.earn.favor_offers(now + i) or []:
                kinds.add(f["kind"])
        assert kinds and "move" not in kinds, kinds
        app.earn.favors()[:] = []
        for x in app.appoint.all():               # (試しに来た頼まれごとは流す)
            if x.get("favor") and x["status"] in ("offered", "asked", "set", "waiting"):
                x["status"] = "lapsed"
        app.set_params({"affection": 70}, cid)
        print("頼まれごと: OK | %s" % sorted(kinds))

        # ---- 9. 相手から教えてくれる (日締め. 7 日のうちに交流があれば, ときどき)
        moved()
        st["last_touch"] = now - 3600
        st["home"]["t"] = now                    # (新しい引っ越しを決めない)
        with Fixed(0.0):
            MV.daily(char, st, now)
        assert MV.knows(cid)
        moved()
        st["home"]["t"] = now
        st["last_touch"] = now - 10 * 86400
        with Fixed(0.0):
            MV.daily(char, st, now)
        assert not MV.knows(cid), "ご無沙汰なら教えてこない"
        MV.tell(cid, now)
        print("相手から教える: OK")

        # ---- 10. 同居: 受けたら予定 → 揺らぎ (延びる・取りやめ) → 当日に越してくる
        assert not app.bonds.ctx(cid, st)["move_plan"]
        app.bonds.apply({"bond": "to_live"}, cid, now)
        p = MV.plan(cid)
        assert p["to"] == "me" and app.bonds.stage(cid) == "visit" and app.bonds.ctx(cid, st)["move_plan"]
        assert 2 <= (p["t"] - now) / 86400 <= 22
        t0 = p["t"]
        with Fixed(0.0):
            MV.daily(char, st, now)
        assert p["t"] > t0 and p["delays"] == 1, "延びる"
        app.set_params({"affection": 30}, cid)
        MV.daily(char, st, now)
        assert not MV.plan(cid) and app.bonds.stage(cid) == "visit", "取りやめ"
        app.set_params({"affection": 80}, cid)
        app.bonds.apply({"bond": "to_live"}, cid, now)
        p = MV.plan(cid)
        app.bonds.start(cid, "visit", now)
        MV.daily(char, st, p["t"] + 60)
        assert MV.plan(cid) and app.bonds.stage(cid) == "visit", "相手の家に泊まっている日は翌日に"
        app.bonds.end(go_home=False)
        MV.daily(char, st, p["t"] + 60)
        assert app.bonds.stage(cid) == "live" and not MV.plan(cid) and home not in G.rec()["pts"]
        assert "一緒に住む予定" not in (MV.view(cid, st, now) or "")
        print("越してくる: OK")

        # ---- 11. 同居をやめる: 当日まで同居のまま → 出ていく. 新しい家は知らない
        app.bonds.apply({"bond": "end_live"}, cid, now)
        p = MV.plan(cid)
        assert p["to"] == "out" and app.bonds.stage(cid) == "live" and 1 <= (p["t"] - now) / 86400 <= 6, (p, app.bonds.stage(cid), (p["t"] - now) / 86400)
        assert "出ていく予定" in MV.view(cid, st, now)
        MV.daily(char, st, p["t"] + 60)
        assert app.bonds.stage(cid) == "visit" and not MV.knows(cid) and home in G.rec()["pts"]
        assert home not in app.places.homes()
        # 相手から出ていく (circle): その場で, 家は新しい
        MV.tell(cid, now)
        app.bonds.set_stage(cid, "live", now)
        v0 = st["home"]["v"]
        app.bonds.move_out(cid, now, "contact")
        assert st["home"]["v"] == v0 + 1 and not MV.knows(cid)
        assert app.bonds.stage(cid) == "contact" and not MV.plan(cid)
        print("出ていく: OK")

        # ---- 12. 閉じていた間に当日が来る (時間経過の追いつき)
        app.bonds.set_stage(cid, "visit", now)
        MV.tell(cid, now)
        st["home"]["t"] = 0
        with Fixed(0.99):
            p = MV._own(char, st, now)
        v0 = st["home"]["v"]
        p["t"] = M._midnight(now)                 # 当日の 0 時はもう過ぎている (閉じているあいだに)
        st["last_tick"] = now - 86400
        app.tick(cid)
        assert st["home"]["v"] == v0 + 1 and not MV.plan(cid), (st["home"], p)
        app.tick(cid)
        assert st["home"]["v"] == v0 + 1
        print("閉じていた間: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
