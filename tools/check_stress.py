"""相手のストレスの 1 週間の推移を, 性格ごと・時期ごとに数える (A61 の数値決め・確かめ用. 数値の調整はしない).

あなたは何もしない (会わない・連絡しない. 間柄は連絡先). 相手の 1 週間を 30 分刻みの時計で進め (engine.tick. 中は 5 分刻み),
時期 (core/waves.py) を ふつう / 忙しい / 落ち込んでいる に固定して, ストレスの中央値・90% 点・最大と,
「ストレス」の印 (65 以上)・機嫌が下がる条件 (60 以上) にいた時間の割合を出す.

    python tools/check_stress.py                      # 全性格 × 3 つの時期, 7 日
    python tools/check_stress.py --days 14 --personas ottori,genki
"""
import argparse
import os
import random
import shutil
import statistics
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import simulate as sim  # noqa: E402
from core import engine, store  # noqa: E402

PERIODS = ("normal", "busy", "down")


def run(app, cid, persona, period, days, t0):
    char, st = app.char(cid), app.state(cid)
    char["persona_id"] = persona
    for p in app.params:
        st["params"][p["id"]] = float(p.get("init", 50))
    st["params"].update(affection=55, trust=50)
    st.pop("override", None)
    st["waves"] = {"p": period, "from": t0, "until": t0 + (days + 5) * 86400, "told": True, "fresh": 60.0, "since": t0}
    st["last_tick"] = t0
    vals = []
    t = t0
    while t < t0 + days * 86400:
        t += 1800
        sim.CLOCK.t = t
        app.tick(cid, t)
        vals.append(float(st["params"]["stress"]))
    return vals


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--personas", default="")
    args = ap.parse_args()
    random.seed(args.seed)
    t0 = sim.ts(sim._REAL_DT(2026, 5, 11), 0, 5)        # 5 月の月曜 (暑さ寒さ・忙しい月の影響が少ない)
    sim.install_clock(t0)
    tmp = tempfile.mkdtemp(prefix="kurashi_stress_")
    store.DATA = tmp
    t_start = time.monotonic()
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("ストレス")
        cid = app.settings["active_character"]
        app.bonds.set_stage(cid, "contact")
        pdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "defaults", "personas")
        pids = sorted(f[:-5] for f in os.listdir(pdir) if f.endswith(".json"))
        if args.personas:
            pids = [p for p in args.personas.split(",") if p in pids]
        print("%-14s %s" % ("性格", "   ".join("%-28s" % ("%s 中央/90%%/最大 60↑ 65↑" % p) for p in PERIODS)))
        summary = {p: [] for p in PERIODS}
        for pid in pids:
            cols = []
            for per in PERIODS:
                v = run(app, cid, pid, per, args.days, t0)
                s = sorted(v)
                med, p90, mx = statistics.median(s), s[int(len(s) * 0.9)], s[-1]
                o60 = sum(1 for x in v if x >= 60) / len(v)
                o65 = sum(1 for x in v if x >= 65) / len(v)
                summary[per].append(med)
                cols.append("%4.0f/%4.0f/%4.0f  %3.0f%% %3.0f%%" % (med, p90, mx, 100 * o60, 100 * o65))
            print("%-14s %s" % (pid, "   ".join("%-28s" % c for c in cols)))
        print("中央値の範囲 (性格どうし): " + "  ".join(
            "%s %.0f〜%.0f" % (p, min(summary[p]), max(summary[p])) for p in PERIODS))
        print("かかった時間 %.0f 秒" % (time.monotonic() - t_start))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
