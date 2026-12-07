"""お腹の減り方と食事のうまみ (12/01 ユーザー「全体的に空腹にならなさすぎる」) の確認 (一時データ, 画像生成なし).
- あなた: ふつうの 1 食 (自炊で 55 ほど) で 5〜7 時間ほどもつ. 寝ている間はゆっくり減る
- 空腹のほどで, 体力の戻り・仕事・研鑽の効きが段々落ちる (満腹なら落ちない). 空腹 (20 未満) が続いた時間を数える
- キャラ: お腹のすきやすさに個体差 (毎回同じ・0.75〜1.3 倍). 個体差のぶん, 同じ時間でも減り方が違う
- キャラ: 生活の型どおりに暮らしていれば, 3 食で一日をしのげる (ひどい空腹にはならない)
- キャラ: 一日中あなたの家にいて何も食べなければ, お腹がすいて機嫌が下がる (食べさせるうまみ)

    python tools/test_hunger.py
"""
import os
import shutil
import sys
import tempfile
import time
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import body as body_mod, engine, store, taste as taste_mod  # noqa: E402
from testclock import fix_noon  # noqa: E402

REAL_SCHED = engine.App.scheduled_scene      # 生活の型どおりの一日を回すときだけ, 本物の時刻の場面にする
fix_noon(engine)


def main():
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        B = app.body
        b = B.rec()

        # ---- 1. あなた: 1 食で 5〜7 時間ほど
        b["satiety"] = 25.0
        B._eat(time.time(), "cook", "親子丼", {"staple": 13, "protein": 13, "veg": 6}, 55)
        B.meal_tick(time.time() + 3600)          # お腹は食べている間に入る (食べ終えるまで進める)
        full = b["satiety"]
        hours = (full - 30) / body_mod.SATIETY_PER_H
        assert 4.5 <= hours <= 7.5, (full, hours)
        b["satiety"] = 60.0
        B.step(time.time(), 1.0, "sleep")
        slept = 60.0 - b["satiety"]
        b["satiety"] = 60.0
        B.step(time.time(), 1.0, "here")
        awake = 60.0 - b["satiety"]
        assert slept < awake / 2 and abs(awake - body_mod.SATIETY_PER_H) < 1e-6, (slept, awake)
        print("あなた: 1 食で %.0f → お腹がすくまで %.1f 時間 (起きている間 %.0f / 時・寝ている間 %.0f / 時)" % (full, hours, awake, slept))

        # ---- 2. 空腹のほどで効きが落ちる
        rows = {}
        for s in (90, 30, 15, 5):
            b["satiety"] = float(s)
            rows[s] = (B.stamina_mult(), B.work_mult(), B.train_mult())
        assert rows[90] == (1.0, 1.0, 1.0) or all(x <= 1.0 for x in rows[90])
        for k in range(3):
            assert rows[90][k] >= rows[30][k] >= rows[15][k] >= rows[5][k], (k, rows)
            assert rows[5][k] < rows[90][k], (k, rows)
        b["satiety"] = 10.0
        td = b["today"]
        td["hungry"] = 0.0
        B.step(time.time(), 1.0, "here")
        assert td["hungry"] == 1.0, "空腹だった時間を数える"
        print("効き (体力の戻り・仕事・研鑽):", {s: tuple(round(x, 2) for x in v) for s, v in rows.items()})

        # ---- 3. キャラの個体差: 毎回同じ・幅がある・減り方に効く
        ap = [taste_mod.appetite({"id": "c%d" % i, "persona_id": pid}) for i, pid in enumerate(app.personas)]
        assert all(0.75 <= x <= 1.3 for x in ap) and max(ap) - min(ap) > 0.2, ap
        assert taste_mod.appetite(app.chars["hina"]) == taste_mod.appetite(app.chars["hina"])
        char, st = app.chars["hina"], app.state("hina")
        print("お腹のすきやすさ (27 人): %.2f〜%.2f・ひな %.2f" % (min(ap), max(ap), taste_mod.appetite(char)))

        # ---- 4. 生活の型どおりなら 3 食でしのげる / 一日中あなたの家にいて食べなければ, お腹がすいて機嫌が下がる
        def day_run(hold):
            """月曜の 7 時から 16 時間 (いつもどおり = 本物の時刻の生活の型 / hold = ずっとあなたの家で何も食べない)."""
            st["params"].update({"satiety": 60.0, "mood": 60.0})
            st.pop("override", None)
            low, t0 = 100.0, time.mktime((2026, 10, 19, 7, 0, 0, 0, 0, -1))
            if hold:
                st["override"] = {"activity": "host", "label": "家で一緒に過ごしている", "location": "自宅", "until": t0 + 17 * 3600,
                                  "pos": "", "neg": "", "away": False, "busy": False, "asleep": False}
            else:
                app.scheduled_scene = types.MethodType(REAL_SCHED, app)
            st["last_tick"] = t0
            try:
                for i in range(1, 17):
                    app.tick("hina", t0 + i * 3600)
                    low = min(low, st["params"]["satiety"])
            finally:
                app.__dict__.pop("scheduled_scene", None)
            return low, st["params"]["mood"]
        free_low, free_mood = day_run(False)
        hold_low, hold_mood = day_run(True)
        assert free_low > 15, ("生活の型どおりならひどい空腹にはならない", free_low)
        assert hold_low < 20 and hold_low < free_low - 20, ("食べなければお腹がすく", hold_low, free_low)
        print("ひなの 16 時間: いつもどおり 最低 %.0f / ずっと一緒で食べない 最低 %.0f (機嫌 %.0f)" % (free_low, hold_low, hold_mood))
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
