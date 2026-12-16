"""買うものリストの作り直し (S131 = A107) の確認 (一時データ, 画像生成なし)。

- いまの店で買える物 (Items.shop_here): 家・店にいる・店へ移動中・家へ帰る途中・お出かけ・
  支店で置いていない品・いちばん近い店・NSFW オフで ADULT が出ない / オンなら出る。
  絞り込みで出る品 = その店で本当に買える品 (sold_at と突き合わせ)。
- 料理からの逆引き: boot の catalog の recipes (核・主役・脇) から画面と同じ選び方で出した
  ✗ の物 = 献立の画面 (body.dishes) の missing / missing_nice の買う品、全献立で突き合わせ。
  持っている食材で代わりがきく枠は ✗ にならない / 同じ品を2枠で使うと2回分要る。

    python tools/test_shop_here.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import body as body_mod, engine, items, places, store  # noqa: E402
from core.items import CATALOG, KITCHEN  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        I, P = app.items, app.presence
        now = time.time()
        P.rec()["beat"] = P.rec()["input"] = now
        for cid in app.chars:
            app.state(cid)["override"] = {"activity": "relax", "label": "くつろぎ", "location": "部屋", "until": 9e12}

        def reset():
            if app.bonds.with_rec():
                app.bonds.wrec()["with"] = None
            p = P.rec()
            for k in ("travel", "arrived", "left", "solo", "place"):
                p.pop(k, None)
            p["mode"], p["since"] = "none", time.time()
            for cid in app.chars:
                app.state(cid)["override"] = {"activity": "relax", "label": "くつろぎ", "location": "部屋", "until": 9e12}

        def expect(place, moving=False):
            """shop_here の ids が、その店で本当に買える品と一致する (NSFW オフ)。"""
            here = I.shop_here()
            assert here and here["place"] == place and here["moving"] is moving, here
            want = {i for i, c in CATALOG.items() if items.sold_at(c, place) and i not in items.ADULT}
            assert set(here["ids"]) == want, (place, set(here["ids"]) ^ want)
            assert I.view()["shop_here"] == here
            return here

        # ---- 家では無し
        reset()
        assert I.shop_here() is None
        assert I.view()["shop_here"] is None

        # ---- 店にいる (スーパー: お米は買える、参考書は買えない)
        reset(); P.declare("out"); P.rec()["place"] = "supermarket"
        here = expect("supermarket")
        assert "rice" in here["ids"] and "book_work" not in here["ids"]

        # ---- 支店で置いていない品 (駅前のスーパーはお米・牛肉を置いていない)
        reset(); P.declare("out"); P.rec()["place"] = "supermarket:2"
        here = expect("supermarket:2")
        assert here["kind"] == "supermarket" and "rice" not in here["ids"] and "beef" not in here["ids"]
        assert "onion" in here["ids"], "置いている品は出る"

        # ---- 品を売っていない行き先・仕事中は無し
        reset(); P.declare("out"); P.rec()["place"] = "park"
        assert I.shop_here() is None
        reset(); P.declare("work")
        assert I.shop_here() is None

        # ---- 店へ移動中は行き先の店 / 家へ帰る途中は無し
        reset(); P.declare("out")
        P.rec()["travel"] = {"how": "transit", "dir": "go", "to": "drugstore", "t0": now - 60, "arr": now + 600}
        expect("drugstore", moving=True)
        P.rec()["travel"] = {"how": "transit", "dir": "go", "to": "near:cafe", "t0": now - 60, "arr": now + 600}
        here = expect("near:cafe", moving=True)
        assert here["kind"] == "cafe" and "coffee_beans" in here["ids"], here
        P.rec()["travel"] = {"how": "taxi", "dir": "back", "to": places.HOME_ME, "t0": now - 60, "arr": now + 600}
        assert I.shop_here() is None, "家へ帰る途中は絞り込みを出さない"

        # ---- 誰かとのお出かけでも同じ (店にいる・店へ移動中)
        reset()
        live = app.bonds.living() or next(iter(app.chars))
        app.state(live)["override"] = {"activity": "together", "label": "一緒", "location": "スーパー",
                                       "place": "supermarket", "until": now + 3600, "outing": True, "start": now}
        expect("supermarket")
        app.state(live)["override"]["trips"] = [{"dir": "go", "to": "convenience", "how": "transit",
                                                 "legs": [1], "t0": now - 60, "arr": now + 600}]
        expect("convenience", moving=True)
        app.state(live)["override"]["trips"] = [{"dir": "back", "to": places.HOME_ME, "how": "transit",
                                                 "legs": [1], "t0": now - 60, "arr": now + 600}]
        assert I.shop_here() is None, "お出かけから帰る途中も無し"

        # ---- NSFW オフでは ADULT が出ない / オンなら出る (コンビニの避妊具)
        reset(); P.declare("out"); P.rec()["place"] = "convenience"
        assert "condom" not in I.shop_here()["ids"]
        app.save_settings({"nsfw": True})
        try:
            if app.intimacy.on():
                assert "condom" in I.shop_here()["ids"]
        finally:
            app.save_settings({"nsfw": False})
        assert "condom" not in I.shop_here()["ids"]
        print("shop_here: OK")

        # ---- 料理からの逆引き: recipes の形と、✗ = 献立の画面の missing の突き合わせ (全献立)
        reset()
        recipes = app.boot_view()["catalog"]["recipes"]
        assert [r["id"] for r in recipes] == [d[0] for d in body_mod.DISHES]
        for r in recipes:
            assert r["genre_label"] and r["slots"] and isinstance(r["tools"], list), r
            for s in r["slots"]:
                assert s["kind"] in ("core", "main", "side") and s["want"] and s["candidates"], (r["id"], s)
                assert all(c["id"] in CATALOG and c["fit"] > 0 for c in s["candidates"]), (r["id"], s)

        def reverse_missing(recipe, owned):
            """画面 (slRecipeAssign) と同じ全体の割り当てで、✗ の枠の買う品を (必須, あれば良い) に分ける。"""
            have = {i: (o.get("home", 0) + o.get("bag", 0)) for i, o in owned.items()}
            rel = sorted({c["id"] for slot in recipe["slots"] for c in slot["candidates"]
                          if have.get(c["id"], 0) > 0})
            pos = {i: j for j, i in enumerate(rel)}
            fits = [[(pos[c["id"]], c["id"], c["fit"]) for c in slot["candidates"] if c["id"] in pos]
                    for slot in recipe["slots"]]
            for f in fits:
                f.sort(key=lambda x: x[1])
            from functools import lru_cache

            @lru_cache(maxsize=None)
            def best(si, left):
                if si == len(recipe["slots"]):
                    return (0, 0.0, 0, 0.0, 0), ()
                slot = recipe["slots"][si]
                score, rest = best(si + 1, left)
                out = (score, (None,) + rest)
                for j, iid, fit in fits[si]:
                    if not left[j]:
                        continue
                    nl = list(left)
                    nl[j] -= 1
                    score, rest = best(si + 1, tuple(nl))
                    cand = ((score[0] + (slot["kind"] != "side"),
                             score[1] + (fit if slot["kind"] == "main" else 0.0),
                             score[2] + (slot["kind"] == "side"),
                             score[3] + (fit if slot["kind"] != "core" else 0.0),
                             score[4] + min(have.get(iid, 0), 9)), (iid,) + rest)
                    if cand[0] > out[0]:
                        out = cand
                return out

            _score, picks = best(0, tuple(min(have[i], len(recipe["slots"])) for i in rel))
            miss, nice = [], []
            for slot, pick in zip(recipe["slots"], picks):
                if pick:
                    continue
                buy = min(slot["want"], key=lambda i: CATALOG[i]["price"] / float(CATALOG[i].get("servings", 1)))
                (nice if slot["kind"] == "side" else miss).append(buy)
            for tool in recipe["tools"]:
                o = owned.get(tool) or {}
                if (o.get("home", 0) + o.get("bag", 0)) <= 0:
                    miss.append(tool)
            return miss, nice

        def check_all(have, label):
            I.ps()["items"] = dict({k: 1 for k in KITCHEN}, **have)
            I.ps()["bag"] = {}
            I.ps()["bag_bought"] = {}
            owned = I.owned()
            dishes = {d["id"]: d for d in app.body.dishes()}
            for r in recipes:
                miss, nice = reverse_missing(r, owned)
                d = dishes[r["id"]]
                assert miss == [m["buy"] for m in d["missing"]], (label, r["id"], miss, d["missing"])
                assert nice == [m["buy"] for m in d["missing_nice"]], (label, r["id"], nice, d["missing_nice"])
                assert (not miss) == d["ok"], (label, r["id"])

        check_all({}, "なにも無い")
        check_all({"rice": 3, "eggs": 2, "negi": 1, "pork": 2, "onion": 2, "cabbage": 1}, "少しある")
        check_all({i: 3 for i in items.FOODS}, "全部ある")
        # 代わりがきく: 牛肉が無くても豚肉があれば牛丼の主役は ✓ (✗ にならない)
        check_all({"rice": 1, "pork": 1, "onion": 1}, "代わり")
        gyu = next(r for r in recipes if r["id"] == "gyudon")
        I.ps()["items"] = dict({k: 1 for k in KITCHEN}, rice=1, pork=1, onion=1)
        assert reverse_missing(gyu, I.owned()) == ([], [])
        # 同じ品を2枠で使う: 玉ねぎ1回分では、主役（甘い野菜）と脇（彩り野菜）の両方は埋まらない
        check_all({"pasta": 1, "onion": 1}, "重なり")
        # 同点の候補の選び方 (合い具合・残りが同じ) が画面と献立でずれると、✗ の枠が食い違う所
        # (ナポリタン: じゃがいもときのこ。ミートパスタ: トマトときのこ)
        check_all({"pasta": 2, "potato": 1, "mushroom": 1, "pork": 1, "salmon": 1, "eggs": 2}, "同点1")
        check_all({"tomato": 1, "mushroom": 1, "mince": 1, "pork": 1}, "同点2")
        # 家電が無ければ ✗ に入る (献立の画面と同じ)
        I.ps()["items"] = {"rice": 1, "eggs": 1, "negi": 1}
        chahan = next(r for r in recipes if r["id"] == "chahan")
        miss, _nice = reverse_missing(chahan, I.owned())
        assert set(miss) == {"rice_cooker", "stove"}, miss
        print("recipes: OK")
        print("test_shop_here: OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
