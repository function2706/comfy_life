"""嫉妬の作り直し (S78. core/bonds.py の step / notice / rival_w / know_k) が, 現実のラインに収まっているかを数える.

- 友達とだけ付き合っている: A (あなたに自覚あり) と, あなたの友達 X (深い仲だが自覚なし) に週 2 回ほど会う.
  A の機嫌の時間平均を, 嫉妬なし (同じ判定を回し, 気づいた効き目だけを打ち消す. 乱数の消費をそろえないと,
  機嫌の道筋が丸ごと別物になって差が数ではなく偶然になる) と比べる. 目安: 差は ±2 以内.
  参考に, X が恋愛 (自覚あり) のときの差と, 気づいた回数も出す.
  A の好感度は 75 で始める (機嫌の規則「好感度 80 以上で目標 +10」の境目に置くと, 嫉妬で好感度が 1 下がっただけで
  機嫌の目標が 10 落ち, 重さに関係なく差が -8 ほどになる. 境目をまたぐのは実際にも起きる結果だが, 嫉妬の重さは測れない).
- 好意の帯: A から見た X の好意が 低い / ふつう / 高い の帯ごとに, 知っている相手の受け止めの掛け目 (know_k) の平均と散らばり.
  目安: 平均はどの帯もほぼ同じ (差 0.1 以内), 高い帯ほど散らばりが大きい.
- 伝えて会う (A75. core/rivalview.py): X と会う前の晩に毎回「X と遊びに行ってくるね」と伝える遊び方と, 伝えない遊び方で,
  A の機嫌の時間平均を比べる (嫉妬あり. X が友達 / 恋愛). 目安: 伝えるほうが下がらない (伝え損にならない. 差 -0.5 まで).
  会った翌日 (0 時) に「X と遊んでた」と打ち明ける遊び方 (A116) も並べる. 目安: 伝える ≧ 打ち明ける ≧ 伝えない (どれも差 -0.5 まで).

    python tools/check_jealousy.py
    python tools/check_jealousy.py --weeks 4 --runs 3 --seed 7
"""
import argparse
import os
import random
import shutil
import statistics
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store  # noqa: E402

T0 = datetime(2026, 1, 5, 0, 0)             # 月曜
MEET_X = {1: 180, 4: 240}                   # 曜日: X と外で会った分 (週 2 回)
MEET_A = {2: 180, 5: 300}                   # 曜日: A と外で会った分


def mood_run(app, A, X, weeks, jealous, x_romance, seed, tell=False):
    """tell: True = 会う前の晩に伝える / "after" = 会った翌日に打ち明ける (A116) / False = 伝えない."""
    """weeks 週ぶん, A の 5 分刻み (_step) と嫉妬の判定 (bonds.step) を進めて, 機嫌の平均と気づいた回数."""
    random.seed(seed)
    B = app.bonds
    ca, sa, sx = app.char(A), app.state(A), app.state(X)
    sa["params"].update(mood=60, trust=60, stress=20, loneliness=30, boredom=35, affection=75, energy=80, satiety=70, hydration=70)
    sa["jealous"], sa["with_log"], sx["with_log"] = {}, {}, {}
    sa["rview"], sa["told_plan"], sa["told_asks"], sx["met_what"] = {}, {}, [], {}
    app.circle.aware = lambda ch, st: ch["id"] == A or (x_romance and ch["id"] == X)
    app.world.setdefault("bonds", {})["jealousy_per_day"] = 0.6
    real = B.notice
    if not jealous:
        def quiet(char, st, other, t, again=False, k=1.0, say=False):
            keep, rel = dict(st["params"]), dict(app.relation(char["id"], other))
            out = real(char, st, other, t, again, k)
            st["params"].update(keep)
            app.relations.setdefault(char["id"], {})[other] = rel
            return out
        B.notice = quiet
    t = T0.timestamp()
    acc, n = [], 0
    for i in range(weeks * 7 * 288):
        t1 = t + 300
        d0, d1 = datetime.fromtimestamp(t), datetime.fromtimestamp(t1)
        if d0.date() != d1.date():                       # 日ごとに, 会った分を記録に入れる (会う予定は決まった形)
            day = B.with_day(t1 + 12 * 3600)
            for st, plan in ((sx, MEET_X), (sa, MEET_A)):
                m = plan.get(d1.weekday())
                if m:
                    B.with_log(st)[day] = {"meet": m, "awake": 960, "awake_with": m}
                    if st is sx:
                        st.setdefault("met_what", {})[day] = {"lv": 2, "t": t1 + 13 * 3600}      # 遊び
            if MEET_X.get(d1.weekday()) and tell is True:    # 前の晩 (0 時) に伝える
                app.rivalview.tell(ca, sa, X, "fun", t1)
            if MEET_X.get(d0.weekday()) and tell == "after":   # 会った翌日 (0 時) に打ち明ける (A116)
                app.rivalview.confess(ca, sa, X, "fun", t1)
        seen = dict(sa["jealous"])
        app._step(ca, sa, datetime.fromtimestamp(t + 150), 300 / 3600.0)
        B.step(ca, sa, t1, 300 / 3600.0)
        n += sum(1 for k, v in sa["jealous"].items() if seen.get(k) != v)
        if i % 12 == 0:
            acc.append(sa["params"].get("mood", 0))
        t = t1
    B.__dict__.pop("notice", None)
    return statistics.mean(acc), n


def bands(app, A, runs=600):
    rnd = random.Random(11)
    sa = app.state(A)
    out = {}
    for name, lo, hi in (("低い", 0, 34), ("ふつう", 34, 67), ("高い", 67, 100)):
        ks = []
        for i in range(runs):
            o = "x%d" % i
            app.relations.setdefault(A, {})[o] = {"knows": True, "affinity": rnd.uniform(lo, hi)}
            sa["params"]["mood"] = rnd.uniform(20, 85)
            ks.append(app.bonds.know_k(A, o, sa))
            app.relations[A].pop(o)
        out[name] = (statistics.mean(ks), statistics.pstdev(ks))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weeks", type=int, default=4)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    tmp = tempfile.mkdtemp(prefix="kurashi_check_")
    store.DATA = tmp
    ok = True
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("嫉妬の確かめ")
        A = app.settings["active_character"]
        X = app.new_character("みお")["id"]
        app.bonds.set_stage(A, "visit")
        app.bonds.set_stage(X, "visit")
        app.set_params({"affection": 80, "trust": 60}, X)
        print("== 友達とだけ付き合っている (A の機嫌の時間平均. %d 週 × %d 回)" % (a.weeks, a.runs))
        for label, rom in (("友達", False), ("恋愛 (参考)", True)):
            on, off, ns = [], [], []
            for r in range(a.runs):
                m1, n = mood_run(app, A, X, a.weeks, True, rom, a.seed + r)
                m0, _ = mood_run(app, A, X, a.weeks, False, rom, a.seed + r)
                on.append(m1)
                off.append(m0)
                ns.append(n)
            diff = statistics.mean(on) - statistics.mean(off)
            print("  %s: 嫉妬あり %.1f / なし %.1f  差 %+.2f  気づいた回数 %.1f 回 / %d 週" %
                  (label, statistics.mean(on), statistics.mean(off), diff, statistics.mean(ns), a.weeks))
            if not rom and abs(diff) > 2:
                ok = False
                print("  NG: 友達だけで機嫌が 2 より下がる")
        print("== 伝えて会う / 伝えずに会う (嫉妬あり. A の機嫌の時間平均. %d 週 × %d 回)" % (a.weeks, a.runs))
        for label, rom in (("友達", False), ("恋愛", True)):
            yes, aft, no = [], [], []
            for r in range(a.runs):
                yes.append(mood_run(app, A, X, a.weeks, True, rom, a.seed + r, tell=True)[0])
                aft.append(mood_run(app, A, X, a.weeks, True, rom, a.seed + r, tell="after")[0])
                no.append(mood_run(app, A, X, a.weeks, True, rom, a.seed + r, tell=False)[0])
            my, ma, mn = statistics.mean(yes), statistics.mean(aft), statistics.mean(no)
            print("  %s: 伝える %.1f / 打ち明ける %.1f / 伝えない %.1f  差 (伝える−伝えない) %+.2f (打ち明ける−伝えない) %+.2f" % (label, my, ma, mn, my - mn, ma - mn))
            if my - mn < -0.5:
                ok = False
                print("  NG: 伝えるほうが機嫌が下がる (伝え損)")
            if ma - mn < -0.5 or my - ma < -0.5:
                ok = False
                print("  NG: 打ち明けるのが, 伝えないより下がる / 伝えるより上がる")
        print("== 好意の帯ごとの受け止めの掛け目 (知っている相手)")
        b = bands(app, A)
        for k, (m, sd) in b.items():
            print("  %s: 平均 %.3f  散らばり %.3f" % (k, m, sd))
        ms = [m for m, _ in b.values()]
        sds = [sd for _, sd in b.values()]
        if max(ms) - min(ms) > 0.1:
            ok = False
            print("  NG: 帯で平均が違う")
        if not sds[0] < sds[1] < sds[2]:
            ok = False
            print("  NG: 高い帯ほど散らばりが大きい, になっていない")
        print("OK" if ok else "NG")
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
