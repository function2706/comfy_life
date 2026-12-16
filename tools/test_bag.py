"""持ち物の家とカバン (A59 段 1. core/items.py): 家では家・カバン・外で買った物の全部, 外ではカバンと外で買った物だけ.
外で使うと買った物 → カバンの順に減る・外で買うと袋に入り家に着いたら片付く (一度だけ)・カバンの上限は家で詰めるときだけ・
カバンの出し入れは家だけ・閉じていた間の家での行動は家の物 (located)・同居相手が焚くお香は家に置いてある物だけ・
乗り物はどこでも数える・フリマは家の物だけ・読みかけの本の置き場所・贈る / 看病の品は外ではカバンと袋から・古いセーブ
(一時データ, 画像生成なし).

    python tools/test_bag.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, items as items_mod, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("カバン")
        I, B = app.items, app.bonds
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        ps = app.life.player_state()
        ps["money"] = 500000
        now = time.time()
        B.set_stage(cid, "visit", now - 86400 * 40)

        def reset(items=None, bag=None, bought=None):
            if B.with_rec():
                B.end(go_home=False)
            app.presence.declare("none", time.time())
            ps["items"], ps["bag"], ps["bag_bought"] = dict(items or {}), dict(bag or {}), dict(bought or {})
            ps.pop("reading", None)

        def go_out(place="cafe"):
            app.presence.declare("out", time.time())
            app.presence.rec()["place"] = place

        PLACES = {
            "家": lambda: None,
            "一人で外出": go_out,
            "仕事": lambda: app.presence.declare("work", time.time()),
            "相手の家": lambda: B.start(cid, "visit", time.time() - 60),
            "外で会っている": lambda: B.start(cid, "meet", time.time() - 60),
            "家に招いている": lambda: B.start(cid, "guest", time.time() - 60),
        }
        HOME = {"家", "家に招いている"}

        # ---- 1. どこで何が数えられるか (居場所 × 置き場所の総当たり)
        for name, enter in PLACES.items():
            reset({"cookies": 2, "bicycle": 1}, {"pudding": 1}, {"cake": 1} if name not in HOME else {})
            enter()
            home = name in HOME
            assert I.home() == home, (name, I.home())
            assert I.count("cookies") == (2 if home else 0), (name, "家の物")
            assert I.count("pudding") == 1, (name, "カバンはどこでも")
            assert I.count("bicycle") == 1, (name, "乗り物は場所に縛られない")
            if not home:
                assert I.count("cake") == 1, (name, "外で買った物")
                assert I.has_kind("sweets") in ("pudding", "cake") and set(I.visible()) == {"pudding", "cake", "bicycle"}, I.visible()
            print("%s: 家 %d / カバン %d / 乗り物 %d" % (name, I.count("cookies"), I.count("pudding"), I.count("bicycle")))
        print("count: OK")

        # ---- 2. 外で使う: 袋 → カバンの順. 足りない分は家から取らない. 外で増えたら袋
        reset({"pudding": 5}, {"pudding": 1}, {"pudding": 2})
        go_out()
        I.add("pudding", -2)
        assert ps["bag_bought"].get("pudding", 0) == 0 and ps["bag"]["pudding"] == 1 and ps["items"]["pudding"] == 5
        I.add("pudding", -3)
        assert "pudding" not in ps["bag"] and ps["items"]["pudding"] == 5, "外では家の物は減らない"
        I.add("cookies", 2)
        assert ps["bag_bought"] == {"cookies": 2} and "cookies" not in ps["items"]
        # 家で使う: 家 → 袋 → カバンの順
        reset({"pudding": 1}, {"pudding": 1})
        I.add("pudding", -1)
        assert "pudding" not in ps["items"] and ps["bag"]["pudding"] == 1
        I.add("pudding", 3)
        assert ps["items"]["pudding"] == 3, "家で増えたら家"
        print("use: OK")

        # ---- 3. 外で買った物は家に着いたら片付く (一度だけ). カバンは出さない
        reset({"cookies": 1}, {"novel": 1})
        go_out("shopping_street")
        I.set_list("cabbage", 2)
        for _ in range(20):                      # 品切れのくじで買えないこともある
            I.set_list("cabbage", 2)
            I.shop("supermarket", 1, time.time())
            if I.count("cabbage"):
                break
        got = I.count("cabbage")
        assert got > 0
        assert ps["bag_bought"].get("cabbage", 0) == got and ps["items"].get("cabbage", 0) == 0
        app.presence.declare("none", time.time())
        for _ in range(3):
            assert I.count("cabbage") == got
        assert ps["bag_bought"] == {} and ps["items"].get("cabbage", 0) == got and ps["bag"] == {"novel": 1}, (ps["items"], ps["bag"])
        print("unpack: OK キャベツ", got)

        # ---- 4. カバンの出し入れ: 家だけ・上限は詰めるときだけ・乗り物は入らない
        reset({"rice": 2, "novel": 5, "bicycle": 1})
        I.bag_put("rice", 1)
        try:
            I.bag_put("rice", 1)
            raise AssertionError("お米 2 つはカバンに入らない")
        except ValueError as e:
            assert "入りません" in str(e)
        for _ in range(4):
            I.bag_put("novel", 1)
        assert I.bag_load() == 10
        for bad in (("novel", 1), ("bicycle", 1)):
            try:
                I.bag_put(*bad)
                raise AssertionError(bad)
            except ValueError:
                pass
        I.bag_put("rice", -1)
        assert ps["items"]["rice"] == 2 and "rice" not in ps["bag"]
        go_out()
        try:
            I.bag_put("novel", -1)
            raise AssertionError("外では出し入れできない")
        except ValueError as e:
            assert "家にいるとき" in str(e)
        I.add("rice", 3)
        assert I.count("rice") == 3, "外で買う分は上限なし"
        v = I.view()
        assert v["at_home"] is False and {x["id"] for x in v["away_home"]} >= {"novel"}, v["away_home"]
        # 持ち物ポップのカバンの帯 (A106): 量と上限が画面へ渡る. 空なら 0 (言葉は画面で)
        assert v["bag_cap"] == items_mod.BAG_CAP and 0 < v["bag_load"] <= v["bag_cap"], (v["bag_load"], v["bag_cap"])
        reset()
        v = I.view()
        assert v["bag_load"] == 0 and v["bag_cap"] == items_mod.BAG_CAP, (v["bag_load"], v["bag_cap"])
        print("bag: OK")

        # ---- 5. 閉じていた間の家での行動は家の物. 同居相手が焚くお香は家に置いてある物だけ
        reset({"cabbage": 3, "incense": 2}, {"aroma_oil": 1})
        go_out()
        assert I.count("cabbage") == 0
        with I.located(True):
            assert I.count("cabbage") == 3 and I.count("aroma_oil") == 1
        with I.located("house"):
            assert I.count("incense") == 2 and I.count("aroma_oil") == 0, "カバンはあなたと一緒に外"
        assert I.count("cabbage") == 0, "囲みを出たら元の居場所"
        from core.ambience import SCENT_LABEL
        app.ambience.scentr.put(list(SCENT_LABEL)[0], cid)
        assert ps["items"].get("incense", 0) == 1 and ps["bag"]["aroma_oil"] == 1, "焚いたのは家のお香"
        app.ambience.stop_scent()
        print("located: OK")

        # ---- 6. フリマは家の物だけ. 戻るのも家
        reset({"plush": 1}, {"game": 1})
        try:
            app.earn.flea_list("game", 6000)
            raise AssertionError("カバンの物は出品しない")
        except ValueError as e:
            assert "家に" in str(e)
        x = app.earn.flea_list("plush", 3000)
        assert "plush" not in ps["items"]
        go_out()
        app.earn.flea_cancel(x["id"])
        assert ps["items"]["plush"] == 1 and "plush" not in ps["bag_bought"], "取り下げた品は家に戻る"
        print("flea: OK")

        # ---- 7. 常備数は置き場所を問わない数で見る
        reset({"eggs": 2}, {"eggs": 2})
        ps["shop_list"] = {}
        I.set_stock("eggs", 4)
        assert "eggs" not in ps["shop_list"], "家とカバンで 4 回分ある"
        I.add("eggs", -1)
        assert ps["shop_list"].get("eggs"), "減って下回ったらリストへ"
        I.set_stock("eggs", 0)
        print("stock: OK")

        # ---- 8. 読みかけの本: 開いた所が置き場所. 外では家に置いた本は読めない. 家でカバンに入れれば読める
        reset({"novel": 1})
        app.topics.read(0.5, time.time())
        assert ps["reading"]["where"] == "home"
        go_out()
        assert not I.reading_here()
        try:
            app.topics.read(0.5, time.time())
            raise AssertionError("家に置いた本は外で読めない")
        except ValueError as e:
            assert "家に置いてある" in str(e)
        app.presence.declare("none", time.time())
        I.reading_put(True)
        go_out()
        assert I.reading_here()
        app.topics.read(0.3, time.time())
        # 外で開いた本はカバン
        reset({}, {"novel": 1})
        go_out()
        app.topics.read(0.5, time.time())
        assert ps["reading"]["where"] == "bag" and "novel" not in ps["bag"]
        # 古い記録 (置き場所なし) はカバン
        ps["reading"].pop("where")
        assert I.reading_here()
        print("reading: OK")

        # ---- 9. 贈る / 看病の品: 外ではカバンと袋から. 家に置いた物は渡せない
        reset({"cookies": 1}, {"pudding": 1})
        B.start(cid, "meet", time.time() - 60)
        st["cooldowns"] = {}
        try:
            app.give_item("cookies", cid)
            raise AssertionError("家に置いたクッキーは渡せない")
        except ValueError as e:
            assert "持っていません" in str(e)
        st["cooldowns"] = {}
        try:                                     # カバンのプリンは「持っている」 (渡せるかは相手の様子しだい)
            app.give_item("pudding", cid)
        except ValueError as e:
            assert "持っていません" not in str(e), e
        B.end(go_home=False)
        app.care.rec  # noqa: B018 - 看病の欄は count を通る (相手の家では家の物が出ない)
        reset({"sports_drink": 1}, {"jelly_drink": 1})
        B.start(cid, "visit", time.time() - 60)
        have = {i for i in items_mod.CATALOG if I.count(i) > 0}
        assert "jelly_drink" in have and "sports_drink" not in have
        print("give: OK")

        # ---- 10. 古いセーブ: カバンの欄が無くても読める (家の物はそのまま)
        reset()
        for k in ("bag", "bag_bought"):
            ps.pop(k, None)
        ps["items"] = {"cookies": 3}
        assert I.count("cookies") == 3 and ps["bag"] == {} and ps["bag_bought"] == {}
        print("legacy: OK")

        # ---- 買うものリストの持ち物の状況 (F33. view の owned): 居場所によらず家とカバンの数. 0 は載らない (画面で 0).
        # 食材は置き場ごとの傷み具合 (4 段). 家にいるときは items の数・言葉と食い違わない
        W = items_mod.FOOD_WORDS
        for k, nom in enumerate((0.9, 0.2, -0.5, -2.0)):
            for pname, enter in PLACES.items():
                reset({"cabbage": 3, "bicycle": 1}, {"cabbage": 1}, {"tofu": 2})
                ps["lots"] = {"items": {"cabbage": [{"n": 3, "nom": nom, "left": nom, "f": 1.0}]},
                              "bag": {"cabbage": [{"n": 1, "nom": 0.9, "left": 0.9, "f": 1.0}]},
                              "bag_bought": {"tofu": [{"n": 2, "nom": 0.9, "left": 0.9, "f": 1.0}]}}
                enter()
                v = I.view()
                o = v["owned"]
                assert o.get("cabbage") == {"home": 3, "bag": 1, "home_word": W[k], "bag_word": ""}, (pname, o.get("cabbage"))
                tofu = {"home": 2, "bag": 0} if pname in HOME else {"home": 0, "bag": 2}     # 外で買った物は家に着くと片付く
                assert o.get("tofu") == dict(tofu, home_word="", bag_word=""), (pname, o.get("tofu"))
                assert o.get("bicycle") == {"home": 1, "bag": 0} and "vehicle" in v["free_kinds"], (pname, o.get("bicycle"))
                assert "eggs" not in o, "持っていないものは載らない (画面で 0)"
                if pname == "家":
                    vi = {x["id"]: x for x in v["items"]}
                    assert vi["cabbage"]["count"] == 4 and vi["tofu"]["count"] == 2, vi
                    assert vi["cabbage"]["word"] == W[k], (vi["cabbage"]["word"], W[k])    # いちばん古いまとまりは家の分
            ps["lots"] = {}
        print("owned: OK")
        print("ALL OK")
    finally:
        app.stop() if hasattr(app, "stop") else None
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
