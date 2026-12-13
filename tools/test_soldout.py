"""品切れの確認 (一時データ, 画像生成なし. 数秒).
- 品切れは品ごとに一度だけ引く (個数ぶん引かない). 起きやすさは店のやり方 (places.short_rate): ふだん 2%, 安売りの店は高め
- 切れた品は, その日のうちは同じ店で買い足しても切れたまま. 別の店・次の日は別
- 代わりの品は, その日に切れている品を選ばない

    python tools/test_soldout.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import items as items_mod, engine, store, places as places_mod  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    real = random.random
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        I = app.items
        ps = app.life.player_state()
        ps["money"] = 100000
        now = time.time()

        # ---- 1. 起きやすさは店ごと
        assert places_mod.short_rate("supermarket") == places_mod.SHORT_RATE == 0.02
        assert places_mod._shop_def({"v": "super_discount", "name": "x", "at": "station", "lo": 0, "hi": 1})["short"] == 0.05
        print("店ごと: ふつう", places_mod.short_rate("supermarket"), "/ 安売り 0.05")

        # ---- 2. 品ごとに一度だけ: 4 個頼んで, くじは品の数だけ (切れないくじなら 4 個とも買える)
        calls = []
        random.random = lambda: (calls.append(1), 0.99)[1]
        assert not I.sold_out("supermarket", "eggs", now) and len(calls) == 1
        random.random = real
        I.set_list("cabbage", 4)
        random.random = lambda: 0.99         # 切れない. 値段の揺れ (uniform) は real のまま
        b, m = I.shop("supermarket", 0.1, now)
        random.random = real
        assert sum(1 for x in b if x["id"] == "cabbage") == 4 and not m, (b, m)
        print("個数ぶんは引かない: キャベツ 4 個とも買えた")

        # ---- 3. 切れたら, その日は買い足しても切れたまま
        random.random = lambda: 0.0          # 切れる (代わりも探す → 代わりもこのくじで切れる)
        assert I.sold_out("supermarket", "pork", now)
        random.random = lambda: 0.99         # 以後は切れないくじでも
        assert I.sold_out("supermarket", "pork", now), "その日は覚えている"
        assert not I.sold_out("supermarket:2", "pork", now), "別の店は別"
        assert not I.sold_out("supermarket", "pork", now + 86400), "次の日は入荷"
        assert ps["sold_out"]["out"] == [], "日が変われば前の日の記録は消える"
        random.random = real
        print("その日は切れたまま / 別の店・次の日は別")

        # ---- 4. 買い物の中で: 切れた品は買い足しでも買えない. 代わりは切れていない品から
        ps["sold_out"] = {"day": items_mod.datetime.fromtimestamp(now).strftime("%Y-%m-%d"),
                          "out": ["supermarket|salmon", "supermarket|saba"]}
        I.set_list("salmon", 1)
        for _ in range(5):
            b, m = I.shop("supermarket", 0.1, now)
            assert not any(x["id"] == "salmon" for x in b) and any("鮭は品切れ" in x for x in m), (b, m)
            assert not any(x["id"] == "saba" for x in b), "切れている品を代わりにしない"
        print("買い足しても:", m[0])
    finally:
        random.random = real
        shutil.rmtree(tmp, ignore_errors=True)
    print("ok")


if __name__ == "__main__":
    main()
