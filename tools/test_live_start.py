"""一緒に住むと決まったその場 (core/bonds.py apply の to_live → _live_start_together. 一時データ, 画像生成なし).
以前の不具合: 家に招いている相手に「一緒に住まない？」と聞いて受けてもらうと, その場で別れて同居相手の形になり,
相手の予定が外出の時間帯だと, 招いていた相手がその場から消えていた (test_state_keep で, 受けてもらえた回だけ落ちていた).
- 予定が外出の時間帯: 家で一緒にいる (「家で一緒に過ごしている」. 元の時間と 2 時間の短い方まで). 過ぎれば予定どおり
- 予定で家にいる時間帯: 上書きしない (家で一緒)
- 相手の家で受けてもらった (以前からの形): 家で一緒になる

    python tools/test_live_start.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store  # noqa: E402
from core import parting as _parting  # noqa: E402
_parting.FIXED = "ok"
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(11)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        real_sched = app.scheduled_scene
        for case in ("away", "home", "visit"):
            app.create_world("同居の始まり " + case)
            B = app.bonds
            B.readiness = lambda *a: 90.0
            cid = "hina"
            char, st = app.char(cid), app.state(cid)
            B.set_stage(cid, "visit")
            app.set_params({"affection": 90, "trust": 90, "mood": 75, "sleepiness": 0, "energy": 80, "health": 90}, cid)
            away = case != "home"
            app.scheduled_scene = lambda c, dt, _a=away: dict(real_sched(c, dt), away=_a, asleep=False, busy=False,
                                                              label="大学" if _a else "くつろぎ中")
            now = time.time()
            B.start(cid, "visit" if case == "visit" else "guest", now)
            B.with_rec()["until"] = now + 5 * 3600
            B.save()
            st["cooldowns"] = {}
            app.act("ask_live", cid)
            assert B.stage(cid) == "live", (case, B.stage(cid))
            assert B.mode(cid) == "home", (case, B.mode(cid), st.get("override"))
            ov = st.get("override") or {}
            if away:
                assert ov.get("activity") == "host" and abs(ov["until"] - (now + 7200)) < 5, ov
                assert B.mode(cid, now + 7200 + 60) is None, "上書きが過ぎれば予定どおり (外出)"
            else:
                assert ov.get("activity") != "host", ov
            print("%s: OK | %s" % (case, app.scene_at(char, st, datetime.fromtimestamp(now + 60))["label"]))
            app.scheduled_scene = real_sched
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
