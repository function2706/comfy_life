"""言わずにほかのキャラと会ったことを, あとから打ち明ける (A116. core/rivalview.py の confess・judge・k_after・untold_day).

- 同じ会い方で, 伝えてあった < 打ち明けた < 隠していた の順に重さの掛け目 (judge の k) が大きい. 打ち明けたその場の下がりは, 黙っていて気づかれたときより小さい
- 打ち明けるのが遅いほど「隠していた」に近い (連続. すぐなら 1.1)
- 打ち明けた中身より実際が重ければ嘘 (嘘の重さ). 口に出すのは cf_lie
- 気づかれていなければ打ち明けた時点で知る (jealous に残る). もう気づかれていたら重さは動かさず, 機嫌がわずかに戻る (cf_knew)
- あなたとの関係に自覚がなければ, ただの近況 (cf_ok. 何も動かない)
- 前もって伝えた分と取り違えない (会ってすぐ打ち明けても「伝えてあった」にしない). 打ち明けた日は二度目の打ち明けの候補にならない
- メッセージ (読んだときに受け止め) でも会って (コマンド) でも会話の中でも, 同じ記録 (told_plan の after) が残る
(一時データ)

    python tools/test_confess.py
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
from core import engine, facetalk as F, hima as H, rivalview as RV, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(9)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("打ち明ける")
        B, R = app.bonds, app.rivalview
        A = app.settings["active_character"]
        X = app.new_character("みお")["id"]
        ca, sa, sx = app.char(A), app.state(A), app.state(X)
        B.set_stage(A, "visit")
        B.set_stage(X, "visit")
        app.circle.aware = lambda ch, st: ch["id"] == A
        now = time.time()
        t0 = now - 2 * 86400
        day = B.with_day(t0)

        def setup(lv=RV.MEAL, told=None, after=None, mins=90):
            sa["told_plan"], sa["jealous"] = {}, {}
            sa["rview"] = {X: {"v": "romance", "t": now, "src": "seen"}}
            sx["met_what"] = {day: {"lv": lv, "t": t0}}
            sx["with_log"] = {day: {"meet": mins, "awake": 960, "awake_with": mins}}
            if told:
                sa["told_plan"][X] = [{"t": t0 - 1800, "what": told}]
            if after:
                sa["told_plan"].setdefault(X, []).append({"t": after[1], "what": after[0], "after": day})
            app.set_params({"mood": 70, "affection": 80, "trust": 60, "loneliness": 30}, A)

        def k_of(**kw):
            setup(**kw)
            return R.judge(ca, sa, X, now)

        # ---- 1. 伝えてあった < 打ち明けた < 隠していた
        k_told = k_of(told="meal")[0]
        k_soon = k_of(after=("meal", t0 + 3 * 3600))[0]
        k_hid = k_of()[0]
        assert k_told < k_soon < k_hid, (k_told, k_soon, k_hid)
        assert abs(k_soon / R.weight(X, [(day, sx["met_what"][day])]) - R.k_after(3 * 3600)) < 1e-9
        print("掛け目の順: OK | 伝えてあった %.2f < 打ち明けた %.2f < 隠していた %.2f" % (k_told, k_soon, k_hid))

        # ---- 2. 遅いほど隠していたに近い (連続)
        ks = [R.k_after(h * 3600) for h in (0, 6, 24, 72, 240, 2400)]
        assert abs(ks[0] - RV.K_AFTER0) < 1e-9 and all(a < b for a, b in zip(ks, ks[1:])) and ks[-1] < RV.K_HID, ks
        print("遅いほど重い: OK | %s" % " < ".join("%.2f" % k for k in ks))

        # ---- 3. 打ち明けで知る / 機嫌の下がり: 伝えてあった < 打ち明けた < 隠していた
        def drop_confess(lv, what):
            setup(lv=lv)
            random.seed(1)                       # 効き目の散らしをそろえる (3 つを同じ乱数で比べる)
            m0 = sa["params"]["mood"]
            key, ex = R.confess(ca, sa, X, what, now)
            return key, m0 - sa["params"]["mood"]
        key, d_conf = drop_confess(RV.MEAL, "meal")
        assert key == "cf_unaware" and X in sa["jealous"], key
        tp = sa["told_plan"][X][-1]
        assert tp["after"] == day and tp["what"] == "meal", tp
        setup()
        random.seed(1)
        m0 = sa["params"]["mood"]
        B.notice(ca, sa, X, now)
        d_hid = m0 - sa["params"]["mood"]
        setup(told="meal")
        random.seed(1)
        m0 = sa["params"]["mood"]
        B.notice(ca, sa, X, now)
        d_told = m0 - sa["params"]["mood"]
        # 打ち明けると必ず知られるので, その場の重さは軽め (CONFESS_K). 黙っていて気づかれたときより小さい.
        # 伝えてあった / 打ち明けた / 伝えない の遊び方の比べ (時間平均) は tools/check_jealousy.py で数える
        assert 0 < d_conf < d_hid, (d_told, d_conf, d_hid)
        print("機嫌の下がり: OK | 打ち明けた %.1f < 黙っていて気づかれた %.1f (伝えてあって気づかれた %.1f)" % (d_conf, d_hid, d_told))

        # ---- 4. 軽く言って重かったら嘘
        key, d_lie = drop_confess(RV.STAY, "meal")
        assert key == "cf_lie" and R.judge(ca, sa, X, now)[1] == "lie", key
        print("軽く言って重かった: OK | 嘘 %.1f" % d_lie)

        # ---- 5. もう気づかれていた: 重さは動かさず, わずかに戻る
        setup()
        sa["jealous"] = {X: t0 + 3600}
        m0 = sa["params"]["mood"]
        key, _ = R.confess(ca, sa, X, "meal", now)
        assert key == "cf_knew" and 0 < sa["params"]["mood"] - m0 < 3, (key, sa["params"]["mood"] - m0)
        assert sa["jealous"][X] == t0 + 3600, "気づいた時刻は動かさない"
        print("もう気づかれていた: OK | 機嫌 +%.1f" % (sa["params"]["mood"] - m0))

        # ---- 6. 自覚がなければただの近況 / 会った記録が無ければ近況
        app.circle.aware = lambda ch, st: False
        setup()
        app.set_params({"affection": 20}, A)          # 付き合っておらず好意も薄い: あなたを意識していない
        assert not B.aware(A)
        m0 = sa["params"]["mood"]
        assert R.confess(ca, sa, X, "meal", now)[0] == "cf_ok" and sa["params"]["mood"] == m0 and X not in sa["jealous"]
        app.circle.aware = lambda ch, st: ch["id"] == A
        setup()
        sx["met_what"] = {}
        assert R.confess(ca, sa, X, "meal", now)[0] == "cf_ok"
        print("近況として: OK")

        # ---- 7. 取り違えない: 会ってすぐ打ち明けても「伝えてあった」ではない. 打ち明けた日は候補にならない
        setup(after=("meal", t0 + 600))
        assert R._told(sa, X, t0) is None and R.judge(ca, sa, X, now)[0] > k_told
        assert R.untold_day(A, sa, X, now) is None, "打ち明けた日は二度目の候補にならない"
        setup()
        assert R.untold_day(A, sa, X, now)[0] == day
        opt = R.options(A, now, past=True)
        assert [p for p in opt["people"] if p["id"] == X][0]["pre"] == "meal", opt
        print("取り違えない: OK")

        # ---- 8. メッセージ・会って・会話の中で同じ記録
        setup()
        app.chat.send(A, "confess_met", {"who": X, "what": "meal"})
        pend = sa.get("msg_pending") or {}
        assert pend.get("kind") == "confess_met" and pend["meta"]["who"] == X, pend
        app._deliver_due(pend["due"] + 1)
        tp = (sa.get("told_plan") or {}).get(X) or []
        assert tp and tp[-1].get("after") == day, ("メッセージ", tp)
        scd = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(scd(c, d), away=False, busy=False, asleep=False)
        B.start(A, "guest", time.time())
        setup()
        r = app.act("confess_met", A, opts={"pick": "%s|meal" % X})
        assert (sa["told_plan"][X][-1]).get("after") == day and r["entry"]["text"], r["entry"]["text"]
        print("会って: OK | %s" % r["entry"]["text"])
        real_judge = H.judge
        engine.hima_mod.judge = lambda a, c, s, t: (real_judge(a, c, s, t), ("hit", {}))[1]
        setup()
        sa["cooldowns"], sa["hima"] = {}, {}
        app.presence.rec().pop("face", None)
        assert app.act("talk", A).get("face")
        assert "confess_met" in app.facetalk.pitch_ids(ca, sa, app.facetalk.rec()) and "confess_met" in F.PITCH_SAID
        r = app.face_pitch("confess_met", lambda: app.act("confess_met", A, opts={"pick": "%s|meal" % X, "in_talk": True}))
        assert app.facetalk.rec() and not r.get("face_ended") and sa["told_plan"][X][-1].get("after") == day
        print("会話の中で: OK | 話は続く")

        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
