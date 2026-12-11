"""費用のある行動で, 誰がいくら払ったかを本文に一行添える (黙ってお金が減ったように見せない).
- その場で払う (移動なし) / 一緒に移動して着いてから払う, のどちらでも, 家計簿に付いた額と本文の一行が合う
- 「買い物に行く」は行き先に着いただけでは払わない (店での買い物・プレゼントは一品ずつ払う) (一時データ).

    python tools/test_pay_line.py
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
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(12)
    inst0 = G.INSTANT
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("払い")
        cid = app.settings["active_character"]
        app.bonds.set_stage(cid, "live")
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=False)
        char, st, L = app.char(cid), app.state(cid), app.life
        name = char.get("name", "")

        # ---- 0. 一行の形
        P = engine.App._pay_line
        assert P(char, {"p": -3000, "a": 0}) == "\n（3,000円はあなたが払った）"
        assert P(char, {"p": 0, "a": -2000}) == "\n（2,000円は%sが払ってくれた）" % name
        assert P(char, {"p": -1000, "a": -1000}) == "\n（2,000円を割り勘にした。あなたは1,000円）"
        assert P(char, {"p": 0, "a": 0}) == ""
        print("一行の形: OK")

        def raw_last():
            return L.player_state()["ledger"]["raw"][-1]

        def check(e, note):
            m = raw_last()
            assert m["n"] == note, (m, note)
            p = -int(m["a"])
            text = e["text"]
            assert ("%s円はあなたが払った" % format(p, ",")) in text or ("あなたは%s円" % format(p, ",")) in text, text
            return text.splitlines()[-1]

        def finish_dine(t=None):
            """店では会計で払う (S75): 注文はおまかせで, 会計まで時刻を進め, 払いの一行の付いた記録を返す."""
            t = t or time.time()
            for _ in range(200):
                d = app.dine.rec()
                if not d:
                    break
                t = max(t + 60, (d.get("next") or t) + 1)
                app.dine.tick(t)
            assert not app.dine.rec(), app.dine.rec()
            return next((x for x in reversed(app.log(cid)) if "円" in (x.get("text") or "").splitlines()[-1]), app.log(cid)[-1])

        def reset():
            st["override"], st["cooldowns"] = None, {}
            L.player_state()["money"] = 100000
            L.her_money(st)["a"] = 100000
            app.set_params({"affection": 80, "mood": 75, "energy": 80, "trust": 70}, cid)

        # ---- 1. その場で払う: 移動なし (行き先へは一瞬で着く)
        G.INSTANT = True
        char["pay_policy"] = "me"
        seen = set()
        for pol in ("me", "split"):
            char["pay_policy"] = pol
            for _ in range(10):
                reset()
                r = app.act("cafe", cid)
                e = finish_dine() if app.dine.rec() else app.log(cid)[-1]
                if "（" in e["text"] and "円" in e["text"].splitlines()[-1]:
                    seen.add(check(e, "カフェに行く（%s）" % name))
                    break
            else:
                raise AssertionError("カフェに一緒に行けない (%s)" % pol)
        print("その場で払う: OK |", " / ".join(sorted(seen)))

        # ---- 2. 一緒に移動して, 着いてから払う
        G.INSTANT = False
        char["pay_policy"] = "me"
        reset()
        app.act("aquarium", cid)
        def land(ov):
            """行きの移動の時刻をずらして, いま着いたことにする (移動は電車・バスなどで時間がかかる)."""
            ov["arr"] = time.time() - 1
            for tr in ov.get("trips") or []:
                if tr["dir"] == "go":
                    d = tr["arr"] - time.time() + 1
                    tr["t0"] -= d
                    tr["arr"] -= d
                    for lg in tr.get("legs") or []:
                        lg["t0"] -= d
                        lg["t1"] -= d

        ov = st["override"]
        land(ov)
        if ov.get("arrive"):
            app._outing_arrived(char, st, ov, time.time())
        ok = None
        for _ in range(10):
            st["cooldowns"] = {}
            r = app.outing_move("cafe")
            if not r.get("refused"):
                ok = r
                break
        assert ok, "次の場所へ一緒に行けない"
        ov = st["override"]
        assert ov.get("arrive") and (ov["arrive"].get("plan") or {}).get("payer") == "me", ov.get("arrive")
        n0 = len(L.player_state()["ledger"]["raw"])
        n0 = len([x for x in L.player_state()["ledger"]["raw"] if x["c"] != "transport"])     # 移動の運賃は数えない
        land(ov)
        e = app._outing_arrived(char, st, ov, time.time())
        if app.dine.rec():                  # 着いたら店に入り, 会計で払う (S75)
            assert len([x for x in L.player_state()["ledger"]["raw"] if x["c"] != "transport"]) == n0, "入っただけでは払わない"
            e = finish_dine()
        assert len([x for x in L.player_state()["ledger"]["raw"] if x["c"] != "transport"]) == n0 + 1, (app.dine.rec(), e.get("text"), L.player_state()["ledger"]["raw"][-2:])
        print("着いてから払う: OK |", check(e, "カフェに行く（%s）" % name))

        # ---- 3. 「買い物に行く」は着いただけでは払わない
        a = next(x for x in app.actions if x["id"] == "shopping")
        assert not a.get("cost") and not a.get("meal_out"), a.get("cost")
        assert not app.appoint.paid(a)
        G.INSTANT = True
        reset()
        n0 = len(L.player_state()["ledger"]["raw"])
        m0 = L.player_state()["money"]
        for _ in range(10):
            st["override"], st["cooldowns"] = None, {}
            app.act("shopping", cid)
            if (st.get("override") or {}).get("activity") == "shopping":
                break
        assert L.player_state()["money"] == m0 and len(L.player_state()["ledger"]["raw"]) == n0, raw_last()
        print("買い物に行く: OK | 行っただけでは払わない")
    finally:
        G.INSTANT = inst0
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL OK")


if __name__ == "__main__":
    main()
