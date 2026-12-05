"""家で作らずに食べる (作り置き・買ってきたお弁当 / カップ麺) と, 食べ終えるまで食事中になる (F29. 以前は押した瞬間に食べ終わっていた).
- 食べると在席は busy・料理の枠 (cook) が食べ終えた後の形 (ate) で入り, 表示は「食事中」・やめるボタンは「食事を終える」
- 食べる分 (EAT_MIN の一人ぶん) がたつまでは食事中のまま. たったら戻る. 途中で「食事を終える」でも戻り, 二度は食べない
- 休んでいる途中なら休むを終えてから食事中. 家事など別のことの途中なら, 枠は作らない (その場で食べ終えた扱い・家事はそのまま)
- 食事中にもう一つ食べても, 枠は増えず, そのまま
- 閉じて開き直しても食事中は残り, 時刻がたてば戻る
- 出先のお弁当は今までどおり (出先にいる間に食べる. 枠は作らない. tools/test_mealstock.py で確かめる)

    python tools/test_mealhold.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import body as body_mod, engine, items as items_mod, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(29)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("食事中")
        B, I, S, P = app.body, app.items, app.solo, app.presence
        b = B.rec()
        lo, hi = body_mod.EAT_MIN[False]

        def reset():
            if P.rec().get("mode") != "none":
                P.back()
            I.ps()["items"] = {k: 1 for k in items_mod.KITCHEN}
            b["stock"] = []
            b["satiety"] = 20.0
            b["health"] = {"level": 0, "since": None}
            b["today"] = {}

        def curry(n=2):
            return B.stock_add("curry", time.time() - 3600, 0.9, False, [["rice", "potato", "carrot", "onion", "pork"]] * n)

        # ---- 1. 作り置き: 食べると食事中. 食べる分がたつまで続き, たったら戻る
        reset()
        e = curry(2)
        now = time.time()
        r = B.eat("stock", e["sid"], now)
        sl = S.cooking()
        assert "作り置きのカレー" in r["text"] and b["satiety"] > 20 and e["n"] == 1, r
        assert sl and sl.get("ate") == now and lo <= sl["eat"] <= hi and P.rec()["mode"] == "busy", sl
        v = P.view(now + 60)
        assert v["solo"]["label"] == "食事中" and v["solo"]["stop"] == "食事を終える", v
        assert app.doing_now()["label"] == "食事", app.doing_now()
        assert not S.cook_tick(now + (sl["eat"] - 1) * 60) and S.cooking(), "食べ終える前は食事中のまま"
        out = S.cook_tick(now + sl["eat"] * 60 + 5)
        assert out and out.get("ended") and not S.cooking() and P.rec()["mode"] == "none", out
        print("作り置き: 食事中 %.1f 分 → 戻る: OK |" % sl["eat"], r["text"])

        # ---- 2. 食事中にもう一つ: 枠はそのまま (増えない・延びない)
        reset()
        e = curry(2)
        now = time.time()
        B.eat("stock", e["sid"], now)
        sl = dict(S.cooking())
        B.eat("stock", e["sid"], now + 120)
        assert S.cooking() == sl and not b["stock"], (S.cooking(), sl)
        print("食事中にもう一つ: 枠はそのまま: OK")

        # ---- 3. 買ってきたもの (カップ麺): 食事中. 途中で「食事を終える」と戻り, お腹は二度動かない
        reset()
        I.add("cup_noodle", 1)
        now = time.time()
        r = B.eat("item", "cup_noodle", now)
        full = b["satiety"]
        assert S.cooking() and S.cooking()["label"] == "カップ麺" and I.count("cup_noodle") == 0, (S.cooking(), r)
        res = app.come_back(quiet=True)
        assert not S.cooking() and P.rec()["mode"] == "none" and b["satiety"] == full, res
        print("カップ麺: 食事中 → 食事を終える: OK |", r["text"])

        # ---- 4. 休んでいる途中: 休むを終えてから食事中
        reset()
        S.start("rest", tell=False)
        assert (app.doing_now() or {}).get("kind") == "rest", app.doing_now()
        e = curry(1)
        B.eat("stock", e["sid"])
        assert S.cooking() and S.cooking().get("meal"), P.rec()
        print("休んでいる途中: 休むを終えて食事中: OK")

        # ---- 5. 家事の途中: 枠は作らない (その場で食べ終えた扱い). 家事は続く
        reset()
        S.start("chores", tell=False)
        k0 = (P.rec().get("solo") or {}).get("kind")
        assert k0 == "chores", P.rec()
        I.add("bento", 1)
        B.eat("item", "bento")
        assert (P.rec().get("solo") or {}).get("kind") == "chores" and not S.cooking() and I.count("bento") == 0, P.rec()
        print("家事の途中: 食事中にせず家事は続く: OK")

        # ---- 6. 閉じて開き直す: 食事中は残り, 時刻がたてば戻る
        reset()
        e = curry(1)
        now = time.time()
        B.eat("stock", e["sid"], now)
        sl = S.cooking()
        app2 = engine.App()
        sl2 = app2.solo.cooking()
        assert sl2 and sl2["ate"] == sl["ate"] and sl2["eat"] == sl["eat"], sl2
        out = app2.solo.cook_tick(now + sl2["eat"] * 60 + 5)
        assert out and out.get("ended") and app2.presence.rec()["mode"] == "none", out
        print("閉じて開き直す: 食事中が残り, 時刻で戻る: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
