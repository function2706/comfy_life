"""店での買い物の確認 (一時データ, 画像生成なし).
- 店に出かけて, 品を選び終える時間がたつと, その場で買い物が済む (知らせ). 済んだあともその場にいてよい. 帰ったときに買い直さない
- 済む前に店を出れば「まだ買い物の途中だった」(何も買わない)
- 出かけている先から, ほかの店へ (いまの外出の結果を出して, そのまま向かう)
- 行動パターンの買い物は, 今どおりその場で買う

    python tools/test_shop.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import items as items_mod, engine, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(3)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        S, I, P = app.solo, app.items, app.presence

        def held():                          # 置き場所 (家・カバン・外で買った物) を問わない数 (A59)
            return {i: I.total(i) for i in items_mod.CATALOG if I.total(i)}
        P.rec()["beat"] = P.rec()["input"] = time.time()
        app.life.player_state()["money"] = 50000

        # ---- 1. 店で品を選び終えると, その場で買い物が済む
        I.set_list("detergent", 1)
        I.set_list("cabbage", 1)
        S.start("out", place="supermarket")
        sl = P.rec()["solo"]
        assert 3 < sl.get("shop_need", 0) < 25 and S.shop_tick() is None and "shop_wait" in P.view(time.time())
        sl["t"] -= sl["shop_need"] * 60 + 1
        res = S.shop_tick()
        assert res and res["label"].startswith("スーパー（") and res["total"] == sum(b["price"] for b in res["bought"]), res
        assert P.view(time.time())["shop"]["text"] == res["text"] and S.shop_tick() is None, "一度だけ"
        n = held()
        S.shop_ack()
        assert P.view(time.time())["shop"]["seen"]
        r = app.come_back()["solo"]
        assert held() == n and "買い物をした" in r["text"], (r, n, held())
        print("済んだ:", res["text"], "/ 合計", res["total"])

        # ---- 2. 済む前に店を出る
        I.set_list("detergent", 1)
        S.start("out", place="drugstore")
        n = held()
        r = app.come_back()["solo"]
        assert r.get("shop_pending") and "途中" in r["text"] and held() == n, r
        print("途中:", r["text"])

        # ---- 3. ほかの店へ
        S.start("out", place="convenience")
        P.rec()["solo"]["t"] -= 3600
        S.shop_tick()
        r = S.move("bookstore")
        assert r["solo"] and "買い物をした" in r["solo"]["text"] and P.rec()["place"] == "bookstore" and P.rec()["mode"] == "out"
        app.come_back()

        # ---- 3b. 買うものがなかったときも知らせる (リストが空 / この店には売っていない)
        I.ps()["shop_list"] = {}
        S.start("out", place="supermarket")
        P.rec()["solo"]["t"] -= 3600
        res = S.shop_tick()
        assert res["nothing"] == "買うものリストは空だった" and "買うものはなかった" in res["text"], res
        app.come_back()
        I.set_list("game", 1)                       # ゲームソフトはスーパーには売っていない
        S.start("out", place="supermarket")
        P.rec()["solo"]["t"] -= 3600
        res = S.shop_tick()
        assert res["nothing"] and "売っていなかった" in res["nothing"] and "ゲームソフト" in res["nothing"], res
        app.come_back()
        I.ps()["shop_list"] = {}
        print("買うものなし:", res["text"])

        # ---- 3c. 買い足す: 済んだあと, この店で売っている品をリストに足すと, 同じ店で選び直せる
        def at_shop_done(place="supermarket"):
            S.start("out", place=place)
            P.rec()["solo"]["t"] -= 3600
            return S.shop_tick()

        I.set_list("detergent", 1)
        res = at_shop_done()
        assert res["bought"] or "品切れ" in res["text"], res
        I.ps()["shop_list"].pop("detergent", None)  # 品切れ (くじ) ならリストに残る. 残っていない形で確かめる
        v = P.view(time.time())["shop"]
        assert "addable" not in v and S.shop_more_why(), "この店の品がリストに無ければ買い足せない"
        I.set_list("game", 1)                       # スーパーに売っていない品だけ: 買い足せない
        assert "addable" not in P.view(time.time())["shop"] and S.shop_more_why()
        I.set_list("cabbage", 2)
        S.shop_ack()                                # 知らせを閉じたあとでも買い足せる
        v = P.view(time.time())["shop"]
        assert v.get("addable") == 1 and v["seen"] and S.shop_more_why() is None, v
        r = S.shop_more()
        sl = P.rec()["solo"]
        assert r["ok"] and "shop_done" not in sl and sl["shop_prev"] is not None and 0 < sl["shop_need"] < 10, sl
        assert "shop" not in P.view(time.time()) and "shop_wait" in P.view(time.time()), "買い足し中は選んでいる表示"
        try:
            S.shop_more()
            raise AssertionError("二度押しで二重に買い足した")
        except ValueError:
            pass
        assert S.shop_tick() is None, "選び終えるまでは済まない"
        n_veg = I.count("cabbage")
        sl["shop_from"] -= sl["shop_need"] * 60 + 1
        res2 = S.shop_tick()
        assert res2["again"] and not res2["seen"] and res2["round_text"] and ("そのあと買い足した" in res2["text"] or not res["bought"]), res2
        got = [b for b in res2["round"] if b["id"] == "cabbage"]
        assert got or "品切れ" in res2["round_text"], res2
        assert res2["total"] == sum(b["price"] for b in res2["bought"]) and res2["bought"][:len(res["bought"])] == res["bought"]
        assert (I.count("cabbage") > n_veg) == bool(got)
        assert S.shop_tick() is None, "一度だけ"
        n = held()
        r = app.come_back()["solo"]
        assert held() == n and r["money"] == -res2["total"] and res2["round_text"] in r["text"], r
        print("買い足し:", r["text"])

        # 買い足しの途中で帰る: 前の買い物だけ (何も足さない)
        I.ps()["shop_list"] = {}
        res = at_shop_done()
        I.set_list("cabbage", 1)
        S.shop_more()
        n = held()
        r = app.come_back()["solo"]
        assert held() == n and "買い足しは途中でやめた" in r["text"] and r["money"] == -res["total"], r
        assert I.ps()["shop_list"].get("cabbage") == 1, "リストに残る"
        print("買い足し途中:", r["text"])

        # 買い足しの途中で閉じた (心拍が途絶えた): 選び終える時間がたっていれば, 閉じたときに済んでいる
        I.ps()["shop_list"] = {}
        res = at_shop_done()
        I.set_list("cabbage", 1)
        S.shop_more()
        sl = P.rec()["solo"]
        sl["shop_from"] -= sl["shop_need"] * 60 + 120
        P.rec()["beat"] = time.time() - 60
        n_veg = I.count("cabbage")
        app.outdoor.check_gap(time.time() + 7200)
        assert P.rec()["mode"] == "none" and (I.count("cabbage") > n_veg or I.ps()["shop_list"].get("cabbage")), P.rec()
        P.rec()["beat"] = P.rec()["input"] = time.time()
        if (app.doing_now() or {}).get("kind") == "meal":     # 開いた時刻 (いま + 2 時間) が閉じていた間の食事の途中だった: 終えてから
            app.body.meal_end()

        # 家・ほかの外出 (店でない) では買い足せない
        assert S.shop_more_why()
        S.start("out", place="park")
        assert S.shop_more_why() and "shop" not in P.view(time.time())
        app.come_back()
        I.ps()["shop_list"] = {}

        # ---- 4. 行動パターン (その場で買う)
        I.set_list("detergent", 1)
        n = I.count("detergent")
        out = S.result("out", 1.0, time.time(), place="supermarket")
        assert I.count("detergent") > n or "品切れ" in out["text"], out
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
