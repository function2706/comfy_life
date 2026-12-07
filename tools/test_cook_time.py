"""料理に時間がかかる (S74 = A69) の確認 (一時データ, 画像生成なし).
- 献立ごとの所要時間: 腕前・作り慣れで短く, 初めてはのびる, 二人ぶんは少しのびる
- 自炊: 始めると料理中 (食材はそのとき取り出す) → 作る分がたつと出来上がって食べる (食べた時刻は出来上がり). 料理の枠はそこで終わり,
  食べ終えるまでは場所によらない食事中 (core/body.py の meal_begin. tools/test_mealhold.py)
- やめる: 始めて 5 分未満なら食材は戻る / 途中なら食べず食材は戻らない / 75% 以上なら少し早めに切り上げて食べる
- 料理中はほかのことを始められない (止める言葉は「料理をやめる」). 休んでいる途中からは始められる (休むは先に終える). 電話しながらはできる
- 閉じていた間: 料理中に閉じたら, 出来上がり・食べ終えるまで進んでから閉じていた間の過ごし方に. 終わる前に開いたら続く.
  行動パターンの自炊は, 作る時間ぶん遅れて食べる
- 作ってあげる (お世話の「ご飯を作る」): 始めると相手は待つ (手伝いを申し出ることも) → 時間がたったら, いまの反応と効き目.
  途中でやめれば何も起きない. 相手がもういなければ, 作っただけ

    python tools/test_cook_time.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import body as body_mod, engine, items as items_mod, phonetalk, store  # noqa: E402
from core.items import KITCHEN  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(74)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.items.ps()["items"].update({k: 1 for k in KITCHEN})      # 台所の家電を揃えてから (新しいセーブはガスコンロだけ)
        app.save_settings({"auto_generate": False})
        B, L, I, S, P = app.body, app.life, app.items, app.solo, app.presence
        L.player_state()["money"] = 100000
        st = app.state("hina")
        st["override"] = {"activity": "relax", "label": "くつろぎ", "location": "リビング", "until": 9e12}
        app.set_params({"mood": 70, "sleepiness": 0, "energy": 80, "satiety": 30, "affection": 60, "trust": 60})
        b = B.rec()

        def fill(did, n=1):
            for slot in next(d for d in body_mod.DISHES if d[0] == did)[2]:
                I.add(slot[0] if isinstance(slot, tuple) else slot, n)

        def start(did, now):
            """作り始める (そばの相手に「今はしないで」と言われたら, 言い直す). 始めた記録を返す."""
            for _ in range(20):
                st.pop("ask_out", None)
                r = B.cook(did, now)
                if r.get("started"):
                    return r
                assert r.get("refused"), r
            raise AssertionError("何度言っても料理を始められない")

        def reset():
            if P.rec().get("mode") != "none":
                P.back()
            P.rec().pop("meal", None)            # 食事中 (core/body.py の meal_begin) は次の段に持ち越さない
            I.ps()["items"] = {k: 1 for k in KITCHEN}
            b["satiety"] = 30.0

        # ---- 1. 所要時間: 献立ごと. 腕前・作り慣れで短く, 初めてはのびる, 二人ぶんは少しのびる
        assert all(len(d) == 6 and d[5] > 0 for d in body_mod.DISHES)
        L.player_state()["skills"]["cook"] = 10.0
        b["cooked"] = {}
        first = B.cook_minutes("curry", rand=False)
        b["cooked"]["curry"] = 3
        used = B.cook_minutes("curry", rand=False)
        L.player_state()["skills"]["cook"] = 90.0
        skilled = B.cook_minutes("curry", rand=False)
        two = B.cook_minutes("curry", two=True, rand=False)
        assert first > used > skilled and two > skilled and abs(two / skilled - body_mod.COOK_TWO) < 1e-6, (first, used, skilled, two)
        assert B.cook_minutes("tkg", rand=False) < 5 < B.cook_minutes("nikujaga", rand=False), "卵かけご飯はすぐ・肉じゃがは時間がかかる"
        assert next(d for d in B.dishes() if d["id"] == "curry")["min"] == round(skilled), "食べる画面の目安"
        print("所要時間 (カレー): 初めて %.0f分・作り慣れ %.0f分・腕前90 %.0f分・二人ぶん %.0f分" % (first, used, skilled, two))

        # ---- 2. 自炊: 始める → 出来上がって食べる → 食事中 → 戻る
        L.player_state()["skills"]["cook"] = 30.0
        reset()
        fill("oyakodon")
        t0 = time.time()
        r = start("oyakodon", t0)
        sl = S.cooking()
        assert sl and sl["dish"] == "oyakodon" and sl["used"] and not I.count("chicken"), "始めたときに食材を取り出す"
        need = sl["need"]
        assert "料理中" in P.view(t0)["solo"]["label"] and "親子丼" in P.view(t0)["solo"]["label"], P.view(t0)
        assert P.view(t0)["solo"]["stop"] == "料理をやめる"
        assert "料理をやめる" in app.blocked("solo") and app.blocked("cook") and app.blocked("social"), "料理中はほかのことは始められない"
        for fn in (lambda: B.cook("oyakodon", t0 + 60), lambda: S.start("rest"), lambda: S.start("cook")):
            try:
                fn()
                raise AssertionError("料理中に始められた")
            except ValueError:
                pass
        n_meals = len(b["meals"])
        assert S.cook_tick(t0 + need * 60 - 5) is None and len(b["meals"]) == n_meals, "まだ出来上がらない"
        r = S.cook_tick(t0 + need * 60 + 5)
        assert r and "親子丼" in r["text"], r
        assert abs(b["meals"][-1]["t"] - (t0 + need * 60)) < 1 and b["satiety"] == 30, "食べた時刻は出来上がりの時刻 (お腹は食べ終えてから)"
        m = B.eating(t0 + need * 60 + 5)
        fl = b.get("fill") or []
        assert m and len(fl) == 1 and fl[0]["until"] == m["until"] and fl[0]["gain"]["full"] > 0, (m, fl)      # 食べている間に少しずつ入る
        assert not S.cooking() and P.rec()["mode"] == "none" and m and abs(m["t"] - (t0 + need * 60)) < 1, (P.rec(), m)
        assert "食事" in app.blocked("solo"), app.blocked("solo")
        assert not B.meal_tick(m["until"] - 5)
        assert B.meal_tick(m["until"] + 5)["ended"] and app.blocked("solo") is None and b["satiety"] > 30, "食べ終えてお腹に入る"
        assert P.rec()["beat"] >= t0, "心拍の時刻は戻さない"
        print("自炊:", r)

        # ---- 3. やめる: 5 分未満 = 食材は戻る / 途中 = 食べない・戻らない / 75% 以上 = 早めに切り上げて食べる
        reset()
        fill("curry")
        t0 = time.time()
        start("curry", t0)
        P.rec()["since"] = t0
        ll = P.back(t0 + 120)
        res = S.finish(ll)
        assert "しまった" in res["text"] and I.count("pork") == 1 and len(b["meals"]) == n_meals + 1, (res, I.ps()["items"])
        start("curry", t0)
        sl = S.cooking()
        res = S.finish(P.back(t0 + sl["need"] * 60 * 0.4))
        assert "作りかけ" in res["text"] and not I.count("pork") and len(b["meals"]) == n_meals + 1, res
        fill("curry")
        start("curry", t0)
        sl = S.cooking()
        res = S.finish(P.back(t0 + sl["need"] * 60 * 0.8))
        assert res["ate"] and "早めに切り上げた" in res["text"] and len(b["meals"]) == n_meals + 2, res
        # 画面の「料理をやめる」(come_back) でも同じ. そばの相手の「おかえり」は重ねない
        assert B.eating(), "切り上げて食べた: そこから食事中"
        P.rec().pop("meal", None)
        fill("tkg")
        start("tkg", time.time())
        r = app.come_back()
        assert "しまった" in r["solo"]["text"] and r["entry"].get("mine"), r
        print("やめる: OK")

        # ---- 4. 休んでいる途中からは始められる (休むは先に終える). 電話しながらはできる
        reset()
        fill("toast")
        S.start("rest")
        assert app.blocked("cook") is None
        start("toast", time.time())
        assert S.cooking() and app.doing_now()["kind"] == "cook"
        assert "cook" in phonetalk.NAGARA, "電話しながら料理できる"
        reset()

        # ---- 5. 閉じていた間: 料理中に閉じた → 出来上がり・食べ終えるまで進む / 終わる前に開けば続く
        fill("gyudon")
        t0 = time.time() - 3 * 3600
        start("gyudon", t0)
        sl = S.cooking()
        P.rec()["beat"] = P.rec()["input"] = t0 + 60
        m0 = len(b["meals"])
        g = app.outdoor.check_gap(time.time())
        assert not S.cooking() and len(b["meals"]) == m0 + 1 and abs(b["meals"][m0]["t"] - (t0 + sl["need"] * 60)) < 1, (g, b["meals"][-2:])
        assert g and "牛丼" in g["text"], g
        reset()
        fill("curry")
        t0 = time.time() - 40 * 60
        L.player_state()["skills"]["cook"] = 0.0
        b["cooked"] = {}
        start("curry", t0)
        assert S.cooking()["need"] > 60
        P.rec()["beat"] = P.rec()["input"] = t0 + 60
        app.outdoor.check_gap(time.time())
        assert S.cooking(), "出来上がる前に開いた: 料理は続く"
        reset()
        # 行動パターンの自炊: 作る時間ぶん遅れて食べる
        L.player_state()["skills"]["cook"] = 30.0
        fill("curry")
        t = time.time()
        text, ok = B.routine_meal({"do": "meal", "how": "cook"}, t)
        name = b["meals"][-1]["label"]
        mins = next(d for d in body_mod.DISHES if d[1] == name)[5]
        # 作る時間は 献立の分 × 初めて最大 1.3 × 散らばり 0.7〜1.8 (cook_minutes): 上は 2.34 倍まで
        assert ok and mins * 60 * 0.5 < b["meals"][-1]["t"] - t < mins * 60 * 2.4, (text, b["meals"][-1]["t"] - t)
        print("閉じていた間: OK", g["text"])

        # ---- 6. 作ってあげる: 待つ → 時間がたって反応 / 途中でやめれば何も起きない / 相手がいなければ作っただけ
        reset()
        I.add("cabbage", 3)
        t0 = time.time()
        sat0 = st["params"]["satiety"]
        r = app.act("cook", "hina")
        sl = S.cooking()
        assert sl and sl["for"] == "hina" and not sl["used"] and r["entry"]["action"] in ("_cook_wait", "_cook_help"), r
        assert I.count("cabbage") == 3 and st["params"]["satiety"] == sat0, "作り始めただけ (食材も効き目もまだ)"
        assert S.cook_tick(t0 + 30) is None
        r = S.cook_tick(t0 + sl["need"] * 60 + 5)
        assert r and r["act"]["entry"]["action"] == "cook" and not S.cooking(), r
        fl = st.get("fill") or []
        assert I.count("cabbage") == 2 and len(fl) == 1 and fl[0]["gain"]["satiety"] > 0, ("出来上がって食べてもらった (お腹は食べている間に)", fl)
        body_mod.digest(fl, fl[0]["until"], lambda g, part: app._eat_in(st, g, part))
        assert st["params"]["satiety"] > sat0 and not fl, "食べ終えたら入っている"
        # 手伝いを申し出るのは, 好意 (と献身度・世話焼き) が高いほど. 低ければまず言わない
        helps = {}
        for aff in (95.0, 5.0):
            st["params"]["affection"] = aff
            helps[aff] = sum(S._cook_line("hina", time.time(), "wait")["action"] == "_cook_help" for _ in range(60))
        st["params"]["affection"] = 60.0
        assert helps[95.0] > helps[5.0] + 5, helps
        # 途中でやめる
        st["cooldowns"] = {}
        app.act("cook", "hina")
        sat1 = st["params"]["satiety"]
        r = app.come_back()
        assert "途中でやめた" in r["solo"]["text"] and I.count("cabbage") == 2 and st["params"]["satiety"] == sat1, r
        # のぞきに来る (一度だけ判定. 寂しいほど来やすい)
        st["params"]["loneliness"] = 100.0
        peek = 0
        for _ in range(30):
            st["cooldowns"] = {}
            app.act("cook", "hina")
            sl = S.cooking()
            r = S.cook_tick(sl["t"] + sl["need"] * 40)
            peek += bool(r and r["entry"]["action"] == "_cook_peek")
            assert S.cook_tick(sl["t"] + sl["need"] * 45) is None, "のぞくのは一度だけ"
            S.finish(P.back(sl["t"] + 60))
        assert 3 <= peek <= 25, peek
        # 相手がもういない
        st["cooldowns"] = {}
        app.act("cook", "hina")
        sl = S.cooking()
        keep = app.bonds.company
        app.bonds.company = lambda now=None: []
        try:
            r = S.cook_tick(sl["t"] + sl["need"] * 60 + 5)
        finally:
            app.bonds.company = keep
        assert "もういなかった" in r["text"] and not S.cooking(), r
        # 相手の家・お出かけ中は作れない (いままでどおり)
        print("作ってあげる: のぞきに来た %d / 30" % peek)
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
