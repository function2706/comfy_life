"""付き合いが長くなると慣れる (A118. core/familiar.py). 一時データ. くじは見込みの式で確かめる.
- なじみ: 一緒に起きて過ごした時間 (bonds.log_with) で増え, ほとんど戻らない. 寝ている間・離れている間は増えない
- 遡及: 今ある記録 (一緒にいた時間・知り合ってからの日数・家に上がった回数・交流した日) から一度だけ見積もる (二度はしない)
- デートの中身の飽き: その日初めての所で 1 足す (同じ日・同じ所は数えない). 同じ所を続けると date_k が下がり, 初めての所・誕生日・好きな所で戻る
- 照れ・ドキドキの上がり (apply_effects): なじむほど小さく (底あり. 照れやすい人ほど底が高い), 新鮮さが高いと戻る
- 好感度: 上がりはなじみ × 高さで鈍る / 下がり一回ぶんは高いほど少し抑えるが, 平均で鈍らせない. 下がらないこともある
- 見立ての印: なじむほど悪い印は重く, 良い印は小さく
- いつもの会い方: 交流した日の間隔で覚え, 冷め (cool_down)・音沙汰がない (regard.daily) はそれより空いたぶんで始まる
- 「たまには違う所に」: 飽きが溜まっていると言うことがあり, 記録に残る (性格のセリフ)

    python tools/test_familiar.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import engine, store, familiar as fm_mod  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("慣れ")
        cid = app.settings["active_character"]
        char = app.char(cid)
        st = app.state(cid)
        F, B = app.familiar, app.bonds
        now = time.time()

        # ---- 1. なじみ
        st.pop("nazumi", None)
        assert F.nazumi(st, now) == 0
        B.set_stage(cid, "visit")
        B.start(cid, "meet", now)
        B.log_with(cid, st, now, 2.0, False)
        B.log_with(cid, st, now, 2.0, True)            # 寝ている間は数えない
        assert abs(st["nazumi"]["h"] - 2.0) < 1e-6, st["nazumi"]
        B.end(go_home=False)
        B.log_with(cid, st, now, 5.0, False)           # 離れている
        assert abs(st["nazumi"]["h"] - 2.0) < 1e-6
        st["nazumi"] = {"h": 120.0, "t": now}
        n0, n60 = F.nazumi(st, now), F.nazumi(st, now + 60 * 86400)
        assert 0.6 < n0 < 0.65 and n60 > 0.5, (n0, n60)
        print("なじみ: OK (120 時間で %.2f, 60 日会わなくても %.2f)" % (n0, n60))

        # ---- 2. 遡及 (一度だけ)
        s2 = {"params": {"affection": 60}, "created": now - 90 * 86400, "home_fam": {"v": 0.5, "t": now, "n": 6},
              "with_log": {"2026-10-%02d" % d: {"awake_with": 180} for d in range(1, 8)},
              "touch_days": ["2026-10-01", "2026-10-03", "2026-10-05", "2026-10-07"]}
        F.retro(char, s2, now)
        h = s2["nazumi"]["h"]
        assert h > 50 and abs(s2["meet_gap"] - 2.0) < 1e-6, s2
        s2["nazumi"]["h"] = 1.0
        F.retro(char, s2, now)
        assert s2["nazumi"]["h"] == 1.0, "二度は見積もらない"
        print("遡及: OK (なじみの時間 %.0f・いつもの間隔 %.1f 日)" % (h, s2["meet_gap"]))

        # ---- 3. デートの中身の飽き
        s3 = {"params": {"affection": 60, "mood": 60}}
        t = datetime(2027, 3, 3, 12).timestamp()     # 誕生日・記念日でない日
        ks = []
        for d in range(6):
            F.mark_key(char, s3, "place:cafe", t + d * 86400)
            F.mark_key(char, s3, "place:cafe", t + d * 86400 + 3600)      # 同じ日・同じ所は数えない
            ks.append(F.k_of(s3, s3["date_now"]))
        assert ks[0] == 1.0 and all(a > b for a, b in zip(ks, ks[1:])), ks
        F.mark_key(char, s3, "place:zoo", t + 6 * 86400)
        k_new = F.k_of(s3, s3["date_now"])
        assert k_new == 1.0, k_new
        F.mark_key(char, s3, "place:cafe", t + 30 * 86400)              # 間を空ければ戻ってくる
        k_back = F.k_of(s3, s3["date_now"])
        assert k_back > ks[-1], (k_back, ks)
        s3["place_fun"] = {"cafe": 10.0}                                 # 好きな所は飽きにくい
        assert F.k_of(s3, dict(s3["date_now"], prev=5.0)) > F.k_of({"params": {}}, {"key": "place:x", "prev": 5.0})
        print("中身の飽き: OK 同じ店 %s / 初めての所 %.2f / 20 日あけて %.2f" % (["%.2f" % k for k in ks], k_new, k_back))

        # ---- 4. 照れ・ドキドキの掛け目
        app.waves.rec(char, st)["fresh"] = 50.0
        st["nazumi"] = {"h": 0.0, "t": now}
        b0 = F.blush_k(char, st, now)
        st["nazumi"] = {"h": 400.0, "t": now}
        b1 = F.blush_k(char, st, now)
        app.waves.rec(char, st)["fresh"] = 90.0
        b2 = F.blush_k(char, st, now)
        assert b0 == 1.0 and b1 < 0.7 and b2 > b1, (b0, b1, b2)
        shy = {"gain": {"shyness": 1.5}}
        bold = {"gain": {"shyness": 0.5}}
        tr = app.traits
        app.waves.rec(char, st)["fresh"] = 50.0
        app.traits = lambda c, _x=shy: _x
        b_shy = F.blush_k(char, st, now)
        app.traits = lambda c, _x=bold: _x
        b_bold = F.blush_k(char, st, now)
        app.traits = tr
        assert b_shy > b_bold, (b_shy, b_bold)
        print("照れ・ドキドキ: OK はじめ %.2f / なじんで %.2f / 新鮮さが高いと %.2f / 照れやすい人 %.2f・照れにくい人 %.2f" % (b0, b1, b2, b_shy, b_bold))

        # apply_effects に効く: 一緒にいて同じ店のデートが続くと, 照れの上がりが小さい
        B.start(cid, "meet", now)
        oc = app.outing_now
        app.outing_now = lambda n=None: (cid, {"place": "cafe", "outing": True})
        try:
            st["params"]["shyness"] = 10.0
            st.pop("habit", None)
            st["date_now"] = {"day": datetime.fromtimestamp(now).strftime("%Y-%m-%d"), "key": "place:cafe", "prev": 0.0}
            st["nazumi"] = {"h": 0.0, "t": now}
            d_first = app.apply_effects(st, {"shyness": 10}, now).get("shyness", 0)
            st["params"]["shyness"] = 10.0
            st.pop("habit", None)
            st["date_now"]["prev"] = 8.0
            st["nazumi"] = {"h": 300.0, "t": now}
            d_late = app.apply_effects(st, {"shyness": 10}, now).get("shyness", 0)
        finally:
            app.outing_now = oc
        B.end(go_home=False)
        assert d_late < d_first * 0.6, (d_first, d_late)
        print("照れの上がり (apply_effects): はじめ %.1f / なじんで同じ店 %.1f" % (d_first, d_late))

        # ---- 5. 好感度
        s5 = {"params": {"affection": 90.0, "mood": 50.0}, "nazumi": {"h": 0.0, "t": now}}
        g_new = F.gain_k(char, s5, now)
        s5["nazumi"] = {"h": 400.0, "t": now}
        g_old = F.gain_k(char, s5, now)
        s5["params"]["affection"] = 45.0
        g_low = F.gain_k(char, s5, now)
        assert g_new == 1.0 and g_old < 0.65 and g_low > g_old, (g_new, g_old, g_low)
        random.seed(3)
        s5["params"]["affection"] = 60.0
        mid = [F.drop_k(char, s5, now) for _ in range(400)]
        s5["params"]["affection"] = 98.0
        top = [F.drop_k(char, s5, now) for _ in range(400)]
        avg = lambda xs: sum(xs) / len(xs)      # noqa: E731
        assert 0.7 < avg(mid) < 1.4 and avg(top) < avg(mid) and avg(top) > 0.5, (avg(mid), avg(top))
        assert any(k == 0 for k in mid) and max(mid) > 1.5 * min(k for k in mid if k > 0), "散らばり・下がらないこと"
        print("好感度: OK 上がり はじめ %.2f / なじんで高い %.2f / なじんで低い %.2f | 下がり 60 で平均 %.2f・98 で %.2f (下がらない %d/400)"
              % (g_new, g_old, g_low, avg(mid), avg(top), sum(1 for k in mid if k == 0)))

        # ---- 6. 見立ての印
        st["nazumi"] = {"h": 400.0, "t": now}
        assert F.sign_k(st, -1.0, now) > 1.3 and F.sign_k(st, 1.0, now) < 0.8
        print("見立ての印: OK 悪い %.2f / 良い %.2f" % (F.sign_k(st, -1.0, now), F.sign_k(st, 1.0, now)))

        # ---- 7. いつもの会い方: 毎日会う仲は 2 日空いただけで冷め始め, 週 1 の仲は平気
        sd = {}
        for i in range(12):
            F.touched(sd, "2027-01-%02d" % (i + 1), "2027-01-%02d" % (i + 2))
        sw = {}
        for i in range(12):
            F.touched(sw, "2027-01-01", "2027-01-08")
        assert F.overdue(sd, 2.5) > 0.5 and F.overdue(sw, 2.5) == 0 and F.overdue(sw, 10) > 0, (sd, sw)
        st["meet_gap"] = 1.0
        st["last_touch"] = now - 2.5 * 86400
        a0 = st["params"]["affection"] = 70.0
        B.set_stage(cid, "visit")
        B.cool_down(char, st, now, 1.0)
        cooled = a0 - st["params"]["affection"]
        st["meet_gap"] = 7.0
        st["params"]["affection"] = a0
        B.cool_down(char, st, now, 1.0)
        assert cooled > 0 and st["params"]["affection"] == a0, (cooled, st["params"]["affection"])
        print("いつもの会い方: OK 毎日の仲で 2.5 日 → 冷め %.3f/時 / 週 1 の仲 → 冷めない" % cooled)

        # ---- 8. 「たまには違う所に」
        s8 = {"params": {"affection": 60, "mood": 60}, "dtire": {"place:cafe": {"v": 8.0, "t": t}}}
        odds_hi = fm_mod._clamp(fm_mod.WANT_NEW_K * (8.0 - 1.5), 0, 0.4)
        r0 = random.random
        random.random = lambda: 0.0
        try:
            said = F.mark_key(char, s8, "place:cafe", t + 3600)
        finally:
            random.random = r0
        assert said and s8["want_new"]["key"] == "place:cafe" and odds_hi > 0.3
        s9 = {"params": {}, "dtire": {}}
        random.random = lambda: 0.0
        try:
            assert not F.mark_key(char, s9, "place:cafe", t), "初めての所では言わない"
        finally:
            random.random = r0
        e = app.familiar_say(cid, st, now)
        lines = (app.personas.get(char.get("persona_id") or "") or {}).get("lines", {}).get("fam.want_new") or []
        assert e and e["text"] and (e["text"] == fm_mod.LINES["fam.want_new"] or any(x[:6] in e["text"] for x in lines)), e
        print("たまには違う所に: OK (見込み 飽き 8 で %.2f)" % odds_hi)
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
