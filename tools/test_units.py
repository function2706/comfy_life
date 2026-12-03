"""回分の品の確認 (12/04): 1 回で丸ごと使っていた洗剤・お茶っ葉・コーヒー豆・風邪薬・クッキーを回分にした.

- 洗剤は家事の時間ぶん減る (1 回分 = 15 分. 端数はくじで平均どおり). 途中で切れたら足りた割合だけはかどり, 文も変わる
- 一緒に掃除も掃除した分だけ (home_clean / 100 時間ぶん). お茶は二人ぶん 2 杯
- 以前のセーブの持ち物・常備数は一度だけ「つ」→ 回分に読み替える (買うものリストは買う単位のまま. 二度は掛けない)
- カバンは 1 つ (回分ぶん) ずつ出し入れ. 大きさは 1 つぶんで数える
- 贈るのは開けていない 1 つ丸ごと (開けかけは画面にも出さず, 渡せない)
- 買えば回分ぶん入る・常備数は回分で数え, 減ったら買う単位 (つ) でリストへ

一時データ, 画像生成なし. セーブを書くのは数十回 (1 分かからない見込み).

    python tools/test_units.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, items, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def fails(f, word):
    try:
        f()
    except ValueError as e:
        assert word in str(e), str(e)
        return True
    return False


def main():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        I, L = app.items, app.life
        ps = L.player_state()
        ps["money"] = 100000
        assert ps.get("unit_v") == items.UNIT_V, "新しいセーブは読み替えない印つき"

        # ---- 1. 洗剤は時間ぶん: 1 時間 = 4 回分. 端数はくじで平均どおり. 途中で切れたら半端
        ps["items"] = {"detergent": 60}
        assert I.use_time("detergent", 1.0) == 1.0 and I.count("detergent") == 56
        ps["items"] = {"detergent": 200}
        n0 = 200
        for _ in range(200):
            I.use_time("detergent", 0.1)              # 6 分 = 0.4 回分
        used = n0 - I.count("detergent")
        assert 60 <= used <= 100, ("平均 0.4 回分 × 200 = 80", used)
        ps["items"] = {"detergent": 2}
        assert I.use_time("detergent", 1.0) == 0.5 and I.count("detergent") == 0
        assert I.use_time("detergent", 1.0) == 0.0
        print("use_time: OK (6 分 × 200 回で %d 回分)" % used)

        # ---- 2. 一人の家事: 文と減り方
        def chores(n, h):
            ps["items"] = {"detergent": n} if n else {}
            app.solo.start("chores")
            app.presence.rec()["since"] -= h * 3600
            return app.come_back()["solo"]["text"]
        t = chores(60, 1.0)
        assert "すっきり" in t and 55 <= I.count("detergent") <= 57, (t, I.count("detergent"))
        t = chores(1, 1.0)
        assert "途中で洗剤が切れて" in t and I.count("detergent") == 0, t
        t = chores(0, 1.0)
        assert "洗剤が切れていて" in t, t
        print("chores: OK", t)

        # ---- 3. 一緒に掃除 (掃除した分) と, お茶 (二人ぶん)
        cid = app.bonds.living()
        assert cid, "最初のワールドは同居から"
        st = app.state(cid)
        st["override"] = {"activity": "relax", "label": "くつろぎ", "location": "リビング", "until": 9e12}
        app.set_params({"mood": 70, "sleepiness": 0, "energy": 80, "satiety": 30, "affection": 70, "trust": 70}, cid)
        ps["items"] = {"detergent": 60, "tea_leaves": 30}
        st["cooldowns"] = {}
        app.act("clean", cid)
        assert 58 <= I.count("detergent") <= 59, ("40 / 100 時間 = 1.6 回分", I.count("detergent"))
        st["cooldowns"] = {}
        e = app.act("tea", cid)["entry"]
        assert I.count("tea_leaves") == 28 and "白湯" not in e["text"], (I.count("tea_leaves"), e["text"])
        ps["items"] = {"tea_leaves": 1}                 # 一杯ぶんしか無ければ, それで淹れる
        st["cooldowns"] = {}
        e = app.act("tea", cid)["entry"]
        assert I.count("tea_leaves") == 0 and "白湯" not in e["text"], e["text"]
        print("together: OK")

        # ---- 4. 以前のセーブの読み替え (一度だけ)
        ps["unit_v"] = 0
        ps["items"] = {"detergent": 2, "cookies": 1, "tea_leaves": 1, "coffee_beans": 1, "incense": 5}
        ps["bag"] = {"cold_medicine": 1}
        ps["stock"] = {"detergent": 1}
        ps["shop_list"] = {"detergent": 1}
        I.ps()
        assert ps["items"] == {"detergent": 120, "cookies": 3, "tea_leaves": 30, "coffee_beans": 20, "incense": 5}, ps["items"]
        assert ps["bag"] == {"cold_medicine": 4} and ps["stock"] == {"detergent": 60} and ps["shop_list"] == {"detergent": 1}
        I.ps()
        assert ps["items"]["detergent"] == 120 and ps["unit_v"] == items.UNIT_V, "二度は掛けない"
        print("retro: OK")

        # ---- 5. カバン: 1 つずつ, 開けかけは有るだけ. 大きさは 1 つぶん
        ps["bag"], ps["bag_bought"] = {}, {}
        ps["items"] = {"detergent": 60, "cookies": 4}
        I.bag_put("detergent", 1)
        assert ps["bag"] == {"detergent": 60} and "detergent" not in ps["items"]
        assert abs(I.bag_load() - 1.0) < 1e-6, I.bag_load()
        I.bag_put("cookies", 1)
        I.bag_put("cookies", 1)
        assert ps["bag"]["cookies"] == 4 and "cookies" not in ps["items"], ps
        I.bag_put("cookies", -1)
        assert ps["bag"]["cookies"] == 1 and ps["items"]["cookies"] == 3
        print("bag: OK")

        # ---- 6. 贈り物: 開けかけは渡せない (画面にも出さない). 1 つ丸ごと渡す
        ps["bag"] = {}
        char = app.char(cid)
        char["persona_id"] = "teinei"
        ps["items"] = {"cookies": 2}
        assert not next(x for x in I.view()["items"] if x["id"] == "cookies")["giftable"]
        assert fails(lambda: app.give_item("cookies", cid), "開けかけ")
        ps["items"] = {"cookies": 5}
        assert next(x for x in I.view()["items"] if x["id"] == "cookies")["giftable"]
        st["cooldowns"], st["gifts"] = {}, []
        app.give_item("cookies", cid)
        assert I.count("cookies") == 2, I.count("cookies")
        print("gift: OK")

        # ---- 7. 買うと回分ぶん. 常備数は回分で, 減ったら買う単位でリストへ
        ps["items"], ps["shop_list"], ps["stock"] = {}, {}, {}
        I.set_list("detergent", 1)
        I.shop("drugstore", 1)
        assert I.count("detergent") in (0, 60), I.count("detergent")      # 品切れなら 0
        ps["items"] = {"detergent": 60}
        I.set_stock("detergent", 60)
        assert "detergent" not in ps["shop_list"]
        I.use_time("detergent", 0.5)
        assert ps["shop_list"].get("detergent") == 1, ps["shop_list"]
        print("buy / stock: OK")

        # ---- 8. 風邪薬は 1 日分ずつ
        ps["items"] = {"cold_medicine": 4}
        app.body.medicine()
        assert I.count("cold_medicine") == 3
        print("medicine: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
