"""NSFW モード (A90 段 1) の個人の値と, 受ける気持ち・相手から誘う頻度の見込みを数える (確かめ用. セーブは書かない).

性格ごとに架空のキャラを多数作り, 次を出す:
- 個人の値 (invite・open + cap・casual) の平均と散らばり (性格の違いより個人で大きく散るか)
- 付き合っていて家に行ける仲・好感度 85・信頼 80・機嫌 60・夜・欲求はその人の落ち着く先, のときの受け方 (eager / shy / reluctant / 断る) の割合
  (慣れ fam が 0 のとき / cap まで届いたとき)
- 相手から誘う重み ask_w からの, 一緒にいる夜 4 時間あたりの見込み回数 → 1 週間あたり (働きかけの抽せん 0.8 回/時 × 候補の中の割合. ほかの候補の重みの合計は 15 と見る)

    python tools/check_intim_spread.py
"""
import os
import random
import shutil
import statistics
import sys
import tempfile
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store  # noqa: E402

OTHERS_W = 15.0
RATE_H = 0.8
EVENING_H = 4.0
N = 150


def main():
    random.seed(1)
    tmp = tempfile.mkdtemp(prefix="kurashi_check_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False, "nsfw": True})
        I = app.intimacy
        app.love.lover = lambda cid: True
        app.love.bold_bonus = lambda char: 10.0
        app.bonds.stage = lambda cid: "visit"
        app.body.clean = lambda: 80.0
        app.regard.get = lambda char, st: {"v": 60, "sure": 0.5}
        print("%-14s %6s %6s %9s %6s | %5s %5s %5s %5s | %5s %5s | %6s %6s %6s" % (
            "性格", "誘う", "sd", "open+cap", "sd", "eager", "shy", "渋々", "断る", "慣0断", "誘0", "週平均", "週0.1未", "週3以上"))
        for pid in sorted(app.personas):
            feels, feels0, weekly = Counter(), Counter(), []
            vs = []
            for i in range(N):
                ch = {"id": "c%d" % i, "persona_id": pid, "age": 25}
                v = I.vals(ch)
                vs.append(v)
                st = {"params": {"affection": 85, "trust": 80, "mood": 60, "energy": 70, "sleepiness": 30, "hygiene": 85,
                                 "health": 100, "stress": 30, "loneliness": 45, "heart": 40}}
                r = I.rec(ch, st)
                r["want"] = v["libido"]
                ctx = {"phase": "night", "staying": False}
                for fam, ctr in ((0.0, feels0), (v["cap"], feels)):
                    r["fam"] = fam
                    for _ in range(6):
                        f = I.feel(ch, st, ctx, 0, record=False)["feel"]
                        ctr["refuse" if f == "angry" else f] += 1
                w = I.ask_w(ch, st, ctx, 0) * 3.0
                weekly.append(7 * RATE_H * EVENING_H * w / (w + OTHERS_W))
            tot, tot0 = sum(feels.values()), sum(feels0.values())
            inv = [v["invite"] for v in vs]
            oc = [v["open"] + v["cap"] for v in vs]
            print("%-14s %6.2f %6.2f %9.2f %6.2f | %4.0f%% %4.0f%% %4.0f%% %4.0f%% | %4.0f%% %4.0f%% | %6.2f %5.0f%% %5.0f%%" % (
                pid, statistics.mean(inv), statistics.pstdev(inv), statistics.mean(oc), statistics.pstdev(oc),
                100.0 * feels["eager"] / tot, 100.0 * feels["shy"] / tot, 100.0 * feels["reluctant"] / tot, 100.0 * feels["refuse"] / tot,
                100.0 * feels0["refuse"] / tot0, 100.0 * sum(1 for x in weekly if x < 0.01) / N,
                statistics.mean(weekly), 100.0 * sum(1 for x in weekly if x < 0.1) / N, 100.0 * sum(1 for x in weekly if x >= 3) / N))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
