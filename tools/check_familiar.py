"""付き合いの長さの慣れ (A118. core/familiar.py) を数える道具. セーブを書くループは回さず, 式を日ごとに回すだけ (一時データ).

    python tools/check_familiar.py [日数=180]

1. 会う頻度 (毎日 / 3 日ごと / 週 1) × 行き先 (いつも同じ / 5 か所を回す) × 性格で, デート 1・10・30 回目と最後の
   照れ・ドキドキの反応 (blush_k × date_k), 機嫌の上がりの時間平均 (date_k), 好感度の伸び (上がり × gain_k, 小さな失点 × drop_k, 会わない間の冷め).
   → 初めの数回と何十回目に差があること / 同じ所の繰り返しと行き先を変えたデートで差があること / よく会っても損に振れすぎないこと.
2. 好感度が最大近く: 失点 1 回では大きく落ちず, 重なれば下がり, ふだんのデートで戻る (固まらない).
3. 同じ失点の下がり方のばらつき (性格 × 機嫌 × 思われている度): 平均・散らばり・下がらない割合.
新鮮さ (waves) は中央 (50) に固定して, なじみと中身の飽きだけを見る.
"""
import os
import random
import shutil
import statistics as stats
import sys
import tempfile
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from core import engine, store  # noqa: E402

PERSONAS = ("uchiki", "genki", "cool", "tsundere", "ottori", "osananajimi")
BASE_GAIN = 1.2          # ふだんのデート 1 回の好感度の上がり (realize の前)
FAULT = -2.0             # 小さな失点 1 回 (返事が遅い・言い方 など)
FAULT_P = 0.15           # デートのうち, 小さな失点がある割合


def run(app, pid, every, rotate, days, seed):
    rnd = random.Random(seed)
    random.seed(seed)
    fm = app.familiar
    char = dict(app.char(app.settings["active_character"]), persona_id=pid, id="sim_%s_%d" % (pid, seed))
    st = {"params": {"affection": 50.0, "mood": 60.0, "trust": 50.0}, "created": 0}
    t0 = datetime(2027, 1, 1, 12).timestamp()
    cool = float(app.bonds.cfg()["cool_per_day"])
    reacts, moods, last_day = [], [], None
    for d in range(days):
        t = t0 + d * 86400
        day = (datetime(2027, 1, 1) + timedelta(days=d)).date().isoformat()
        if d % every == 0:
            fm.touched(st, last_day, day)
            last_day = day
            key = "place:p%d" % (d // every % 5) if rotate else "place:cafe"
            fm.mark_key(char, st, key, t)
            k = fm.k_of(st, st["date_now"])
            reacts.append(fm.blush_k(char, st, t) * k)
            moods.append(k)
            a = st["params"]["affection"]
            st["params"]["affection"] = min(100.0, a + BASE_GAIN * rnd.uniform(0.5, 1.25) * fm.gain_k(char, st, t))
            if rnd.random() < FAULT_P:
                st["params"]["affection"] = max(0.0, st["params"]["affection"] + FAULT * fm.drop_k(char, st, t))
            fm.add(st, t, 3.0)
        else:
            gap = (t - datetime.fromisoformat(last_day + "T12:00").timestamp()) / 86400.0 if last_day else 0
            st["params"]["affection"] = max(15.0, st["params"]["affection"] - cool * min(1.0, fm.overdue(st, gap)))
    pick = lambda i: reacts[i] if len(reacts) > i else float("nan")      # noqa: E731
    return {"r1": pick(0), "r10": pick(9), "r30": pick(29), "rl": reacts[-1], "mood": stats.mean(moods),
            "aff": st["params"]["affection"], "n": len(reacts), "nz": fm.nazumi(st, t0 + days * 86400)}


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 180
    tmp = tempfile.mkdtemp(prefix="kurashi_check_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("慣れ")
        app.waves.fresh = lambda c, s: 50.0
        print("== 1. 頻度 × 行き先 × 性格 (%d 日. 反応 = 照れ・ドキドキの上がりの掛け目, 機嫌 = 機嫌の上がりの掛け目の平均)" % days)
        print("%-12s %-6s %-6s %4s %6s %6s %6s %6s %6s %6s %5s" % ("性格", "頻度", "行き先", "回", "1回目", "10回目", "30回目", "最後", "機嫌", "好感度", "なじみ"))
        for pid in PERSONAS:
            for every in (1, 3, 7):
                for rotate in (False, True):
                    rs = [run(app, pid, every, rotate, days, s) for s in range(6)]
                    m = {k: stats.mean(r[k] for r in rs) for k in rs[0]}
                    print("%-12s %-6s %-6s %4d %6.2f %6.2f %6.2f %6.2f %6.2f %6.1f %5.2f" % (
                        pid, {1: "毎日", 3: "3日", 7: "週1"}[every], "回す" if rotate else "同じ", m["n"], m["r1"], m["r10"], m["r30"],
                        m["rl"], m["mood"], m["aff"], m["nz"]))
        print("\n== 2. 好感度が最大近く (なじみ 0.8): 失点を重ねる → ふだんのデートで戻す (6 人の平均)")
        for pid in PERSONAS[:3]:
            seq = []
            for s in range(6):
                random.seed(100 + s)
                char = dict(app.char(app.settings["active_character"]), persona_id=pid, id="hi_%s_%d" % (pid, s))
                st = {"params": {"affection": 96.0, "mood": 60.0, "trust": 70.0}, "nazumi": {"h": 200.0, "t": 0}}
                t = datetime(2027, 1, 1, 12).timestamp()
                st["nazumi"]["t"] = t
                row = [st["params"]["affection"]]
                for i in range(6):
                    st["params"]["affection"] = max(0.0, st["params"]["affection"] + FAULT * 2 * app.familiar.drop_k(char, st, t))
                    row.append(st["params"]["affection"])
                for i in range(6):
                    st["params"]["affection"] = min(100.0, st["params"]["affection"] + BASE_GAIN * random.uniform(0.5, 1.25)
                                                    * app.familiar.gain_k(char, st, t))
                    row.append(st["params"]["affection"])
                seq.append(row)
            avg = [stats.mean(r[i] for r in seq) for i in range(len(seq[0]))]
            print("%-12s 始め %.1f → 失点 1 回 %.1f → 6 回 %.1f → デート 6 回 %.1f" % (pid, avg[0], avg[1], avg[6], avg[12]))
        print("\n== 3. 同じ失点 (−2) の下がり方 (性格 × 機嫌 30/60/85 × 思われている度 25/50/80. 各 200 回)")
        for pid in PERSONAS:
            out = []
            for mood in (30, 60, 85):
                for rg in (25, 50, 80):
                    char = dict(app.char(app.settings["active_character"]), persona_id=pid, id="sp_%s" % pid)
                    st = {"params": {"affection": 70.0, "mood": float(mood), "trust": 60.0}}
                    app.regard.rec(char, st)["v"] = float(rg)
                    t = datetime(2027, 1, 1, 12).timestamp()
                    random.seed(7)
                    ks = [app.familiar.drop_k(char, st, t) for _ in range(200)]
                    out += ks
                    if mood == 60 and rg == 50:
                        mid = ks
            print("%-12s 平均 %.2f / 散らばり %.2f / 下がらない %.0f%% (機嫌 60・思われ 50 の平均 %.2f)" % (
                pid, 2 * stats.mean(out), 2 * stats.pstdev(out), 100.0 * sum(1 for k in out if k == 0) / len(out), 2 * stats.mean(mid)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
