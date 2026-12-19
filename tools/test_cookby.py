"""ご飯を作ってもらう (S72 = A54 段 2. core/cookby.py) の確認 (一時データ, 画像生成なし).
- 腕前: キャラ・性格から毎回同じ. キャラごとに散らばる (世話焼きほど高めだが, 低い世話焼きもいる). 作るたびに少し伸びる (頭打ち)
- 頼む: 作れる所 (同居の家・来ている・相手の家) だけ. 外・離れていると頼めない (画面で押せる = 頼める の突き合わせ).
  断られることがある. 献身的なほど受けやすい. どの性格も一方向に固定されない (総当たり: 性格 × 受ける / 断る)
- 食材: あなたの家ならあなたの食材を二人ぶん. 無ければ「材料がない」(減らない). 相手の家なら相手の冷蔵庫から (あなたの食材は減らない)
- 料理中: 相手の場面は「料理中」(手が離せない). 重ねて頼めない
- できた: あなたの食事の記録・お腹. 相手もお腹. 帳簿に「相手が尽くした」・お礼の心当たり. 出来ばえは腕で揺れて確定しない
- 途中でいなくなった: 相手は一人で食べ, 機嫌が下がる. あなたは食べない. 閉じる / 開き直す (tick を重ねる) で二重に食べない
- 相手から: 「何か作ろうか？」に応じると必ず作り始める
- 分担 (夕飯): 相手の担当にするかは相手しだい. 担当なら夕方に作る (作らない日もある). あなたの担当で作らなければ気にする /
  作ってあげれば気にしない. 閉じていた間は行動パターンの自炊の代わりに相手のご飯 (その日に一度だけ)
- お礼の手料理 (earn): あなたも食べる

    python tools/test_cookby.py
"""
import os
import random
import shutil
import statistics
import sys
import tempfile
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import body as body_mod, cookby as CB, engine, store  # noqa: E402
from core.items import FOODS, KITCHEN  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(72)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.items.ps()["items"].update({k: 1 for k in KITCHEN})      # 台所の家電を揃えてから (新しいセーブはガスコンロだけ)
        app.save_settings({"auto_generate": False})
        B, I, K, A = app.body, app.items, app.cookby, app.attach
        cid = "hina"
        char, st = app.chars[cid], app.state(cid)
        app.set_params({"mood": 70, "sleepiness": 0, "energy": 80, "satiety": 30, "affection": 70, "trust": 60})
        b = B.rec()

        def stock(n=6):
            I.ps()["items"] = {k: 1 for k in KITCHEN}
            for i in ("rice", "eggs", "chicken", "onion", "negi", "pork", "cabbage", "tofu", "mince", "potato", "carrot", "daikon"):
                I.add(i, n)

        def total():
            return sum(I.ps()["items"].values())

        def ready():
            st.pop("cook_by", None)
            st.pop("cook_by_no", None)
            st["cooldowns"] = {}
            st["params"].update(mood=70, energy=80, satiety=30, affection=70)

        # ---- 1. 腕前: 毎回同じ・キャラごとに散らばる・伸びる
        sk = [CB.base_skill({"id": "c%d" % i, "persona_id": pid, "age": 20 + i % 25}, app.personas[pid].get("traits") or {})
              for i, pid in enumerate(list(app.personas) * 4)]
        assert CB.base_skill(char, app.traits(char)) == CB.base_skill(char, app.traits(char))
        assert max(sk) - min(sk) > 40, (min(sk), max(sk))
        carers = [s for s, pid in zip(sk, list(app.personas) * 4) if app.personas[pid]["traits"].get("carer", 0) >= 0.7]
        others = [s for s, pid in zip(sk, list(app.personas) * 4) if app.personas[pid]["traits"].get("carer", 0) <= 0.2]
        assert statistics.mean(carers) > statistics.mean(others) + 8 and min(carers) < statistics.mean(others) + 15, (carers, others)
        st["cook_n"] = 0
        s0 = K.skill(char, st)
        st["cook_n"] = 10
        s10 = K.skill(char, st)
        st["cook_n"] = 1000
        assert s0 < s10 < K.skill(char, st) <= s0 + CB.GROW + 0.01
        st["cook_n"] = 0
        print("腕前: OK | 散らばり %.0f〜%.0f / 世話焼き平均 %.0f・それ以外 %.0f / ひな %.1f → 10 回 %.1f" % (
            min(sk), max(sk), statistics.mean(carers), statistics.mean(others), s0, s10))

        # ---- 2. 作れる所: 外・離れていると頼めない. 画面の可否と一致
        dt = datetime.now()
        for mode, ok in (("home", True), ("guest", True), ("visit", True), ("meet", False), (None, False)):
            keep = app.bonds.mode
            try:
                app.bonds.mode = lambda c, t=None, m=mode: m
                assert K.place(cid) == ({"home": "mine", "guest": "mine", "visit": "hers"}.get(mode)), mode
                av = app.available(char, st, dt).get("ask_cook") or {}
                assert bool(av.get("ok")) == ok or (mode is None and not av.get("ok")), (mode, av)
            finally:
                app.bonds.mode = keep
        app.bonds.set_stage(cid, "live")
        assert app.bonds.mode(cid) == "home", app.bonds.mode(cid)
        print("作れる所: OK | 同居の家・来ている・相手の家で頼める / 外・離れていると頼めない")

        # ---- 3. 頼む: 断られることがある. 献身的なほど受ける. 食材は二人ぶん
        stock()
        res = {}
        for dev in (95.0, 5.0):
            n_ok = 0
            for _ in range(60):
                ready()
                A.rec(char, st)["devotion"] = dev
                before = total()
                r = app.act("ask_cook", cid)
                if r.get("refused"):
                    assert total() == before, "断られたのに食材が減った"
                else:
                    cb = st["cook_by"]
                    need = next(d for d in body_mod.DISHES if d[0] == cb["did"])[2]
                    assert total() == before - len(cb["used"]) and len(cb["used"]) == 2 * len(need), cb
                    n_ok += 1
                stock()
            res[dev] = n_ok / 60.0
        assert res[95.0] > res[5.0] + 0.2 and res[95.0] < 1.0, res
        print("頼む: OK | 受けた 献身的 %.2f / 自分優先 %.2f (食材は二人ぶん)" % (res[95.0], res[5.0]))

        # 性格の総当たり: どの性格も「必ず受ける / 必ず断る」に固定されない
        keep_char = dict(char)
        fixed = []
        for pid in app.personas:
            char["persona_id"] = pid
            got = set()
            for _ in range(40):                        # 状態はその時々 (機嫌・体力・好意・献身度を散らす)
                ready()
                st["params"].update(mood=random.uniform(20, 90), energy=random.uniform(10, 90), affection=random.uniform(30, 90))
                A.rec(char, st)["devotion"] = random.uniform(20, 80)
                got.add(not app.act("ask_cook", cid).get("refused"))
                stock()
                if len(got) == 2:                      # 両方出たら, その性格は固定されていない (40 回まで回さない)
                    break
            if len(got) < 2:
                fixed.append(pid)
        char.clear()
        char.update(keep_char)
        assert not fixed, fixed
        print("性格の総当たり: OK | %d 性格とも受ける・断るの両方がある" % len(app.personas))

        # 材料がない: 「材料がない」. 減らない
        ready()
        I.ps()["items"] = {k: 1 for k in KITCHEN}
        I.add("rice", 1)
        A.rec(char, st)["devotion"] = 100.0
        got = set()
        for _ in range(20):
            ready()
            r = app.act("ask_cook", cid)
            got.add(r["entry"].get("action"))
            assert r.get("refused") and I.count("rice") == 1
        assert "_cookby_nofood" in got, got
        print("材料がない: OK")

        # ---- 4. 料理中: 場面は「料理中」. 重ねて頼めない. できたら, あなたも食べる
        stock()
        A.rec(char, st)["devotion"] = 100.0
        while True:
            ready()
            if not app.act("ask_cook", cid).get("refused"):
                break
            stock()
        cb = st["cook_by"]
        sc = app.scene_at(char, st, datetime.fromtimestamp(time.time() + 60))
        assert sc["busy"] and "料理中" in sc["label"], sc
        assert not (app.available(char, st, datetime.now()).get("ask_cook") or {}).get("ok"), "料理中に重ねて頼めた"
        try:
            K.ask(cid, invited=True)
            raise AssertionError("料理中に重ねて作り始めた")
        except ValueError:
            pass
        meals0, sat0 = len(b["meals"]), b["satiety"]
        b["satiety"] = 20.0
        st["params"]["satiety"] = 20.0
        later = float(cb["until"]) + 1
        assert K.tick(char, st, later)
        assert "cook_by" not in st and len(b["meals"]) == meals0 + 1 and b["meals"][-1]["how"] == "made", b["meals"][-1]
        fl = st.get("fill") or []
        assert st["params"]["satiety"] == 20.0 and len(fl) == 1 and fl[0]["until"] == B.eating()["until"],             ("相手のお腹も食べ始めには入らず, あなたの食事中に合わせて少しずつ", st["params"]["satiety"], fl)
        B.meal_tick(later + 4 * 3600)                    # あなたのお腹は食べている間に入る
        app._step(char, st, datetime.fromtimestamp(later + 4 * 3600), 300 / 3600.0)      # 相手の分も (5 分ごとの経過で)
        assert "ひなの作った" in b["meals"][-1]["label"] and b["satiety"] > 20 and st["params"]["satiety"] > 20 and not st["fill"]
        assert any(f["what"] == "cook" for f in st.get("favors") or []), st.get("favors")
        assert not K.tick(char, st, later + 10) and len(b["meals"]) == meals0 + 1, "二重に食べた"
        print("できた: OK | %s・お腹 %.0f → %.0f" % (b["meals"][-1]["label"], 20, b["satiety"]))

        # 出来ばえは腕で揺れて確定しない (腕が低いほど失敗しやすい)
        fails = {}
        for n, base in (("low", 5.0), ("high", 80.0)):
            keep_s = K.skill
            K.skill = lambda c, s, v=base: v
            try:
                lv = [K._cooked(char, st, "oyakodon", time.time())[2] for _ in range(300)]
            finally:
                K.skill = keep_s
            fails[n] = lv.count("bad") / 300.0
            assert len(set(lv)) >= 2, (n, set(lv))
        assert fails["low"] > fails["high"] + 0.1, fails
        st["cook_n"] = 0
        print("出来ばえ: OK | 失敗 腕が低い %.2f / 高い %.2f" % (fails["low"], fails["high"]))

        # ---- 5. 途中でいなくなった: 相手は一人で食べ, 機嫌が下がる. あなたは食べない
        stock()
        while True:
            ready()
            if not app.act("ask_cook", cid).get("refused"):
                break
            stock()
        meals0 = len(b["meals"])
        st["params"]["mood"] = 70
        keep = app.bonds.together
        try:
            app.bonds.together = lambda c, t=None: False
            K.tick(char, st, float(st["cook_by"]["until"]) + 1)
        finally:
            app.bonds.together = keep
        assert len(b["meals"]) == meals0 and st["params"]["mood"] < 70, (st["params"]["mood"],)
        print("途中でいなくなった: OK | 機嫌 70 → %.0f" % st["params"]["mood"])

        # ---- 6. 相手の家: 相手の冷蔵庫から (あなたの食材は減らない. 冷蔵庫そのものは test_herfridge)
        keep = app.bonds.mode
        try:
            app.bonds.mode = lambda c, t=None: "visit"
            stock()
            n0 = total()
            K.fridge(char, st)
            st["fridge"]["items"] = {i: 10 for i in FOODS}
            while True:
                ready()
                if not app.act("ask_cook", cid).get("refused"):
                    break
            assert st["cook_by"]["src"] == "hers" and total() == n0 and sum(st["fridge"]["items"].values()) < 10 * len(FOODS)
        finally:
            app.bonds.mode = keep
        st.pop("cook_by", None)
        print("相手の家: OK | 相手の冷蔵庫から・あなたの食材は減らない")

        # ---- 7. 相手から「何か作ろうか？」: 応じれば必ず作る
        stock()
        for _ in range(10):
            ready()
            st["approach"] = None
            b["satiety"] = 20.0
            ctx = app.context(char, st, datetime.now())
            assert ctx["cook_ok"] and ctx["player_hungry"], ctx.get("cook_ok")
            app.force_approach("offer_cook", cid)
            r = app.answer_approach("accept", cid)
            assert "cook_by" in st and not r.get("refused"), r
            stock()
        st.pop("cook_by", None)
        print("相手からの申し出: OK | 応じれば作り始める (10/10)")

        # ---- 8. 分担 (夕飯)
        C = app.chores
        acc = 0
        for _ in range(60):
            st["cook_share"] = "either"
            st["slack"] = 0.0
            acc += C.set_share("cook", "her")["ok"]
        assert 0 < acc < 60, acc
        assert any(x["id"] == "cook" for x in C.view()["share"])
        assert C.set_share("cook", "me")["ok"] and K.share(st) == "me"
        st["cook_share"] = "her"
        C.daily(char, st, time.time())
        assert st.get("cook_plan") and not st.get("cook_check")
        def duty(dev, slack):
            n = 0
            for _ in range(40):
                ready()
                stock()
                A.rec(char, st)["devotion"] = dev
                st["slack"] = slack
                st.pop("cook_day", None)
                st["cook_plan"] = time.time() - 60
                K.tick(char, st, time.time())
                n += "cook_by" in st
                st.pop("cook_by", None)
            return n
        did_n, lazy_n = duty(90.0, 0.0), duty(10.0, 0.8)
        assert did_n > lazy_n + 10 and lazy_n < 40, (did_n, lazy_n)
        st["slack"] = 0.0
        # 遅れて気づいた (閉じていた) ら何もしない
        st.pop("cook_day", None)
        st["cook_plan"] = time.time() - CB.LATE - 60
        K.tick(char, st, time.time())
        assert "cook_by" not in st and not st.get("cook_day")
        print("分担: OK | 引き受けた %d/60・担当の日に作った 献身的 %d/40・自分優先でさぼり癖 %d/40" % (acc, did_n, lazy_n))

        # あなたの担当: 作らなければ気にする / 作ってあげれば気にしない
        st["cook_share"] = "me"
        st["params"]["satiety"] = 30
        st.pop("fed_day", None)
        st["cook_check"] = time.time() - 60
        st["params"]["mood"] = 70
        K.tick(char, st, time.time())
        assert st["params"]["mood"] < 70, st["params"]["mood"]
        K.fed_her(cid, time.time())
        st["cook_check"] = time.time() - 60
        st["params"]["mood"] = 70
        K.tick(char, st, time.time())
        assert st["params"]["mood"] == 70
        print("あなたの担当: OK")

        # 閉じていた間 (行動パターンの自炊): 相手の担当なら相手のご飯を, その日に一度だけ
        st["cook_share"] = "her"
        st.pop("cook_day", None)
        stock()
        t = datetime.now().replace(hour=18, minute=30).timestamp()
        keep = app.bonds.home_together
        keep_p = K._p_duty
        try:
            app.bonds.home_together = lambda c, t=None: True
            K._p_duty = lambda c, s: 1.0
            text, ate = B.routine_meal({"do": "meal", "how": "cook"}, t)
            assert ate and "ひなの作った" in text, text
            text2, _ = B.routine_meal({"do": "meal", "how": "cook"}, t + 600)
            assert "ひなの作った" not in text2, text2
            n0 = total()
            st.pop("cook_day", None)
            text3, _ = B.routine_meal({"do": "meal", "how": "cook"}, datetime.now().replace(hour=12).timestamp())
            assert "ひなの作った" not in text3, "昼は相手の担当の夕飯ではない"
        finally:
            app.bonds.home_together, K._p_duty = keep, keep_p
        print("閉じていた間: OK | %s" % text)

        # ---- 9. お礼の手料理: あなたも食べる
        meals0 = len(b["meals"])
        out = K.thanks_meal(char, st, time.time())
        assert len(b["meals"]) == meals0 + 1 and "ひなの作った" in out, out
        print("お礼の手料理: OK | %s" % out)
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
