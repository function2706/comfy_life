"""伝えずにほかのキャラと会ったときの重さを, 会った長さと中身で変える (A115. core/rivalview.py の weight・judge・brief / core/bonds.py の day_mins).

- 同じ相手・同じ伝え方・同じ長さなら, 立ち話 < 用事 < 食事 < 遊び < 家 < 泊まり の順に重さの掛け目 (judge の k) が大きく, 機嫌の下がりも大きい
- 同じ中身なら長いほど大きいが, 頭打ちに近づく (伸びの差が小さくなる)
- 食事・お茶を 90 分なら, いままでと同じ (隠していた 1.5)
- 伝えてあれば, 中身・長さによらず軽い (0.5)
- 一緒にいた時間の記録が無い日は, いままでと同じ (掛け目 1)
- 出先でばったり会って立ち話をすると, 会った中身の記録に立ち話の段が残り, その重さはごく小さい
- 会った量 (bonds.met_mins) は 1 日分の数え方 (day_mins) を足したものと同じ
(一時データ)

    python tools/test_hidden_weight.py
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
from core import engine, rivalview as RV, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(3)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("隠した重さ")
        B, R = app.bonds, app.rivalview
        A = app.settings["active_character"]
        X = app.new_character("みお")["id"]
        ca, sa, sx = app.char(A), app.state(A), app.state(X)
        B.set_stage(A, "visit")
        B.set_stage(X, "visit")
        app.circle.aware = lambda ch, st: ch["id"] == A
        now = time.time()
        day = B.with_day(now - 86400)
        t0 = now - 86400

        def setup(lv, mins, told=None, record=True, form="meet"):
            sa["told_plan"], sa["rview"], sa["jealous"] = {}, {X: {"v": "romance", "t": now, "src": "seen"}}, {}
            sx["met_what"] = {day: {"lv": lv, "t": t0}}
            sx["with_log"] = {}
            if lv == RV.TALK:
                sx["met_what"][day]["talk"] = mins
            elif record:
                sx["with_log"][day] = {form: mins, "awake": 960, "awake_with": mins}
            if told:
                sa["told_plan"][X] = [{"t": t0 - 1800, "what": told}]

        def k_of(*a, **kw):
            setup(*a, **kw)
            return R.judge(ca, sa, X, now)[0]

        # ---- 1. 中身の順 (同じ長さ)
        ks = [k_of(RV.TALK, 90)] + [k_of(lv, 90) for lv in range(5)]
        assert all(a < b for a, b in zip(ks, ks[1:])), ks
        print("中身の順: OK | 立ち話〜泊まり %s" % " < ".join("%.2f" % k for k in ks))

        # 機嫌の下がりも同じ順 (付き合っていない片思い寄りの受け止め. 乱数を使わない)
        drops = []
        for lv in (RV.ERRAND, RV.MEAL, RV.FUN, RV.HOME, RV.STAY):
            setup(lv, 90)
            app.set_params({"mood": 70, "affection": 80, "trust": 60, "loneliness": 30}, A)
            m0 = sa["params"]["mood"]
            B.notice(ca, sa, X, now)
            drops.append(m0 - sa["params"]["mood"])
        assert all(a < b for a, b in zip(drops, drops[1:])), drops
        print("機嫌の下がり: OK | 用事〜泊まり %s" % " < ".join("%.1f" % d for d in drops))

        # ---- 2. 長さ: 長いほど大きく, 頭打ちに近づく
        ls = [k_of(RV.MEAL, m) for m in (15, 45, 90, 180, 360, 720)]
        assert all(a < b for a, b in zip(ls, ls[1:])), ls
        gains = [b - a for a, b in zip(ls[2:], ls[3:])]
        assert all(a > b for a, b in zip(gains, gains[1:])), gains
        assert ls[-1] < RV.K_HID / (1 - 2.718281828 ** -1) + 1e-6, ls
        print("長さ: OK | 食事 15〜720 分 %s" % " < ".join("%.2f" % k for k in ls))

        # ---- 3. 食事 90 分ならいままでと同じ / 記録が無ければいままでと同じ
        assert abs(k_of(RV.MEAL, 90) - RV.K_HID) < 1e-9
        setup(RV.MEAL, 0, record=False)
        assert abs(R.judge(ca, sa, X, now)[0] - RV.K_HID) < 1e-9, "記録が無い日は掛け目 1"
        print("基準: OK | 食事 90 分 = %.2f" % RV.K_HID)

        # ---- 4. 伝えてあれば軽い (中身・長さによらず)
        for lv, what in ((RV.MEAL, "meal"), (RV.STAY, "stay")):
            for m in (30, 600):
                assert k_of(lv, m, told=what) == RV.K_TOLD, (lv, m)
        # 嘘 (軽く言って重かった) は嘘の重さ × 中身と長さ
        kl = k_of(RV.STAY, 600, told="meal")
        assert kl > k_of(RV.STAY, 600) > RV.K_TOLD, kl
        print("伝えてあれば軽い: OK | 嘘 (食事と言って泊まり) %.2f" % kl)

        # ---- 5. 出先の立ち話: 記録に残り, 重さはごく小さい
        sx["met_what"], sx["with_log"] = {}, {}
        sa["told_plan"] = {}
        R.brief(X, sx, now - 3600)
        d = sx["met_what"][B.with_day(now - 3600)]
        assert d["lv"] == RV.TALK and d["talk"] == RV.TALK_MIN, d
        R.brief(X, sx, now - 1800)
        assert sx["met_what"][B.with_day(now - 3600)]["talk"] == 2 * RV.TALK_MIN
        kt = R.judge(ca, sa, X, now)[0]
        assert 0 < kt < 0.2, kt
        # 同じ日に本当に会っていれば, 段はそちらのまま (立ち話は長さに少し足すだけ)
        sx["met_what"] = {day: {"lv": RV.FUN, "t": t0}}
        R.brief(X, sx, t0 + 600)
        assert sx["met_what"][day]["lv"] == RV.FUN
        print("立ち話: OK | 掛け目 %.3f" % kt)

        # ---- 6. 会った量は 1 日分の和と同じ
        sx["with_log"] = {B.with_day(now - i * 86400): {"meet": 60 * i, "visit": 30, "awake": 900, "awake_with": 60 * i + 30} for i in range(1, 5)}
        assert abs(B.met_mins(X, now) - sum(B.day_mins(v) for v in sx["with_log"].values())) < 1e-6
        print("会った量の数え方: OK")

        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
