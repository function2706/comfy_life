"""買うものリストの絞り込み (いまいる店・向かっている店で買える物) と「料理から」の逆引き (A107・S131. 一時データ, 画像生成なし. 数秒).
- shop_here: 家では無し / 店にいる (支店 supermarket:2 は置いていない品を除く) / 店へ移動中 / 家へ帰る途中は無し / 誰かとのお出かけ /
  店でない行き先 (公園) は無し / NSFW がオフなら大人の品を出さない
- 「絞り込みで出る品 = その店で本当に買える品」: 全部の品をリストに入れて買い物の判定 (items.shop) と突き合わせる
- 印: 特売は向かっている間も (チラシ). 見切りのシールはその店にいるときだけ
- 献立の表 (body.recipes_catalog) は DISHES と同じ枠・要る家電 (kitchen_need)
- 逆引きの ✓ / ✗ (枠のどれかを家かカバンに持っているか) = 「食べる」の画面 (body.dishes) で足りないと出る枠 (全献立 × いくつもの持ち物で).
  まとめてリストへ入れる品 (1 回分あたりがいちばん安い候補) = 「食べる」の画面の buy

    python tools/test_shop_here.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import items as items_mod, engine, store, places as places_mod, body as body_mod  # noqa: E402
from core.places import HOME_ME  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    real = random.random
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        I, P = app.items, app.presence
        C = items_mod.CATALOG
        ps = app.life.player_state()
        ps["money"] = 10 ** 8

        # ---- 1. 家では出さない
        assert I.view()["shop_here"] is None
        # ---- 2. 店にいる: その店で売っている品だけ. 支店は置いていない品を除く
        P.declare("out")
        for pl in ("supermarket", "supermarket:2", "drugstore", "convenience:3"):
            P.rec()["place"] = pl
            sh = I.view()["shop_here"]
            assert sh and sh["place"] == pl and not sh["moving"], (pl, sh)
            assert set(sh["ids"]) == {i for i, c in C.items() if items_mod.sold_at(c, pl) and i not in items_mod.ADULT}, pl
            assert sh["label"], sh
        P.rec()["place"] = "supermarket:2"
        assert "rice" not in I.view()["shop_here"]["ids"] and "beef" not in I.view()["shop_here"]["ids"], "駅前店はお米・牛肉を置いていない"
        P.rec()["place"] = "park"
        assert I.view()["shop_here"] is None, "店でない行き先"
        print("店にいる: 支店ごとに / 公園では出ない")

        # ---- 3. 絞り込みで出る品 = 本当に買える品 (全部をリストに入れて買い物の判定と突き合わせ)
        for pl in ("supermarket:2", "convenience"):
            P.rec()["place"] = pl
            ids = set(I.view()["shop_here"]["ids"])
            ps["shop_list"] = {i: 1 for i, c in C.items() if c["kind"] not in ("vehicle", "appliance") and i not in items_mod.ADULT}
            ps.pop("shop_when", None)
            ps["sold_out"] = {}
            random.random = lambda: 0.99           # 品切れ・衝動買い・代わりの品を起こさない
            try:
                b, m = I.shop(pl, 0.1, time.time())
            finally:
                random.random = real
            got = {x["id"] for x in b}
            want = {i for i in ids if C[i]["kind"] not in ("vehicle", "appliance")}
            assert got == want, (pl, sorted(got ^ want))
        ps["shop_list"] = {}
        print("絞り込み = 買える品: 駅前のスーパー・コンビニで一致")

        # ---- 4. 移動中: 行き先の店. 家へ帰る途中は無し
        P.rec()["travel"] = {"how": "walk", "dir": "go", "to": "convenience", "t0": time.time() - 60, "arr": time.time() + 600}
        sh = I.view()["shop_here"]
        assert sh and sh["place"] == "convenience" and sh["moving"], sh
        P.rec()["travel"] = {"how": "walk", "dir": "back", "to": HOME_ME, "t0": time.time() - 60, "arr": time.time() + 600}
        assert I.view()["shop_here"] is None, "家へ帰る途中"
        P.rec().pop("travel")
        print("移動中: 行き先の店 / 帰り道は無し")

        # ---- 5. 印: 特売は向かっている間も, 見切りはその店にいるときだけ
        rule = places_mod.shelf_rule("supermarket", store.WORLD)
        late = datetime.fromtimestamp(time.time()).replace(hour=int(rule["mark"]) + 1, minute=30).timestamp()
        P.rec()["place"] = "supermarket"
        at = I.shop_here(late)
        assert any(v[0] == "mark" for v in at["deals"].values()), "店にいれば見切りが見える"
        assert all(i in at["ids"] for i in at["deals"])
        P.rec()["travel"] = {"how": "walk", "dir": "go", "to": "supermarket", "t0": late - 60, "arr": late + 600}
        mv = I.shop_here(late)
        assert mv["moving"] and mv["deals"] and all(v[0] == "sale" for v in mv["deals"].values()), "向かっている間は特売だけ"
        assert set(mv["deals"]) == set(I.sale_ids("supermarket", late))
        P.rec().pop("travel")
        print("印: 店で %d 品 (見切り %d) / 向かう途中は特売 %d 品だけ" % (len(at["deals"]), sum(1 for v in at["deals"].values() if v[0] == "mark"), len(mv["deals"])))

        # ---- 6. 誰かとのお出かけ (activity.outdoor の kind outing) / NSFW のオンオフ
        P.rec()["mode"] = "none"
        P.rec().pop("place", None)
        orig = app.activity.outdoor
        app.activity.outdoor = lambda now=None: {"kind": "outing", "place": "drugstore", "with": "x"}
        try:
            sh = I.view()["shop_here"]
            assert sh and sh["place"] == "drugstore" and not (set(sh["ids"]) & items_mod.ADULT), "NSFW オフ: 大人の品は出さない"
            app.intimacy.on = lambda: True
            sh = I.view()["shop_here"]
            assert set(sh["ids"]) & items_mod.ADULT, "NSFW オン: 出す"
        finally:
            app.activity.outdoor = orig
            del app.intimacy.on
        print("お出かけ: 行き先の店 / NSFW のオンオフ")

        # ---- 7. 献立の表
        R = body_mod.recipes_catalog()
        assert [r["id"] for r in R] == [d[0] for d in body_mod.DISHES]
        for r, d in zip(R, body_mod.DISHES):
            assert r["slots"] == [list(s) if isinstance(s, tuple) else [s] for s in d[2]] and r["tools"] == body_mod.kitchen_need(d[0])
            assert all(i in C for s in r["slots"] for i in s)
        assert app.boot()["catalog"]["recipes"] == R if hasattr(app, "boot") else True

        # ---- 8. 逆引きの ✓ / ✗ = 「食べる」の画面の足りない枠. まとめて入れる品 = 画面の buy (全献立 × 持ち物 12 通り)
        foods = sorted({i for r in R for s in r["slots"] for i in s})
        rnd = random.Random(3)
        n_cmp = 0
        for trial in range(12):
            ps["items"] = {k: v for k, v in ps["items"].items() if C.get(k, {}).get("kind") == "appliance"}
            ps["bag"] = {}
            ps["lots"] = {}
            for i in foods:
                if rnd.random() < 0.45:
                    ps["items"][i] = 3 * C[i].get("servings", 1)        # 3 回分以上 (同じ品を 2 枠で使う重なりで食い違わないように)
            I._lot_sync(ps)
            ow = I.owned(ps)
            have = lambda i: ow.get(i, {}).get("home", 0) + ow.get(i, {}).get("bag", 0)       # noqa: E731
            dl = {d["id"]: d for d in app.body.dishes()}
            for r in R:
                ng = [s for s in r["slots"] if not any(have(i) > 0 for i in s)]
                menu_ng = [m for m in dl[r["id"]]["missing"] if not m.get("tool")]
                assert len(ng) == len(menu_ng), (r["id"], ng, menu_ng)
                cheap = [min(s, key=lambda i: C[i]["price"] / float(C[i].get("servings", 1))) for s in ng]
                assert cheap == [m["buy"] for m in menu_ng], (r["id"], cheap, menu_ng)
                tools_ng = [t for t in r["tools"] if have(t) <= 0]
                assert tools_ng == [m["buy"] for m in dl[r["id"]]["missing"] if m.get("tool")], (r["id"], tools_ng)
                n_cmp += 1
        print("逆引き = 食べる画面: %d 通りで一致" % n_cmp)
    finally:
        random.random = real
        shutil.rmtree(tmp, ignore_errors=True)
    print("ok")


if __name__ == "__main__":
    main()
