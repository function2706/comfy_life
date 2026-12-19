"""店の棚: 特売・お勤め品 (見切り)・その日の値段・「安ければ」(A112・S136. 一時データ, 画像生成なし. 数秒).
- 同じ日・同じ店・同じ品は同じ値段 (作り直した App でも. セーブに残さないくじ) / 日が変われば変わる / ワールドが違えば特売も違う
- 特売は店ごとの数だけ, その店で売っている品から. チラシ (flyer) = 特売の品. 特売の品の値段は 2〜3 割引き
- 見切りは日持ちしない品だけ, 店の見切りの時刻を過ぎてから. 遅いほど深く (店のいちばん深い値引きまで), 残りは減る.
  コンビニ・ドラッグストア (見切りをしない店) と, 日持ちする品には付かない
- 「安ければ」(shop_when) の品は, 特売・見切りのときだけ買う (無ければリストに残し, 見送った理由を出す).
  前の形 (数だけのリスト) はそのまま「いつでも」と読める. リストから消すと印も消える
- 買った値段 = 棚の倍率 × 品の値段 (やりくりで少し安く). 買った品に特売・見切りの印が付き, 結果の文にも出る
- 割合はループを回さず, くじの種が決まっているので全品を数えて確かめる

    python tools/test_shelf.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import items as items_mod, engine, store, places as places_mod  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def at(day_t, h, m=0):
    d = datetime.fromtimestamp(day_t)
    return d.replace(hour=int(h), minute=int(m), second=0, microsecond=0).timestamp()


def main():
    random.seed(11)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        I = app.items
        ps = app.life.player_state()
        ps["money"] = 500000
        now = at(time.time(), 12)
        C = items_mod.CATALOG

        # ---- 1. 同じ日・同じ店は同じ値段. 作り直した App でも. 次の日・別の店は別
        p1 = {i: I.shelf("supermarket", i, now)["rate"] for i in C if items_mod.sold_at(C[i], "supermarket")}
        assert p1 and all(I.shelf("supermarket", i, now + 3600)["rate"] == r for i, r in p1.items()
                          if I.shelf("supermarket", i, now + 3600)["state"] != "mark"), "同じ日は同じ"
        app2 = engine.App()
        assert all(app2.items.shelf("supermarket", i, now)["rate"] == r for i, r in p1.items()), "作り直しても同じ (セーブに残さない)"
        nxt = {i: I.shelf("supermarket", i, now + 86400)["rate"] for i in p1}
        assert sum(1 for i in p1 if nxt[i] != p1[i]) > len(p1) // 2, "次の日は変わる"
        base = places_mod.price_rate("supermarket")
        assert all(0.92 * base * 0.69 <= r <= 1.08 * base + 1e-9 for r in p1.values()), "揺れは ±8% と値引きの中"
        print("同じ日は同じ値段 / 次の日は %d/%d 品が変わる" % (sum(1 for i in p1 if nxt[i] != p1[i]), len(p1)))

        # ---- 2. 特売: 店ごとの数, その店で売っている品から. チラシと一致. 2〜3 割引き
        rule = places_mod.shelf_rule("supermarket", store.WORLD)
        sale = I.sale_ids("supermarket", now)
        assert len(sale) == rule["sale"] and len(set(sale)) == len(sale), (sale, rule)
        assert all(items_mod.sold_at(C[i], "supermarket") and C[i]["kind"] in items_mod.SALE_KINDS for i in sale)
        assert [x["id"] for x in I.flyer("supermarket", now)] == sale
        for i in sale:
            sh = I.shelf("supermarket", i, now)
            assert sh["state"] == "sale" and 0.2 <= sh["off"] <= 0.3, sh
        assert I.sale_ids("bookstore", now) == [] and I.flyer("cafe", now) == [], "特売をしない店"
        old = store.WORLD
        store.WORLD = "other_world_x"
        other = I.sale_ids("supermarket", now)
        store.WORLD = old
        assert other != sale, "ワールドが違えば特売も違う"
        disc = I.sale_ids("supermarket", now)
        assert disc == sale, "戻せば同じ"
        print("特売:", "・".join(C[i]["name"] for i in sale))

        # 曜日の癖: 一週間のうち, その曜日の分類が選ばれやすい (確定ではない) … 分類が日ごとに違うこと
        favs = set()
        for d in range(7):
            ids = I.sale_ids("supermarket", now + d * 86400)
            cats = [items_mod.sale_cat(C[i]) for i in ids]
            favs.add(max(set(cats), key=cats.count))
        assert len(favs) >= 2, favs
        print("曜日の癖: 一週間でよく出た分類", sorted(favs))

        # ---- 3. 見切り: 時刻を過ぎてから・遅いほど深く・残りは減る. 日持ちしない品だけ
        mk = float(rule["mark"])
        md = [i for i in items_mod.MARKDOWN if items_mod.sold_at(C[i], "supermarket")]
        assert md
        before = [I.shelf("supermarket", i, at(now, 0) + (mk - 0.5) * 3600) for i in md]
        assert not any(s["state"] == "mark" for s in before), "見切りの時刻の前は付かない"

        def marks(hours_after):
            t = at(now, 0) + (mk + hours_after) * 3600
            return [I.shelf("supermarket", i, t) for i in md]
        early, late = marks(0.1), marks(2.6)
        e_off = [s["off"] for s in early if s["state"] == "mark"]
        l_off = [s["off"] for s in late if s["state"] == "mark"]
        assert e_off and all(abs(o - 0.2) < 1e-9 for o in e_off), e_off
        assert l_off and all(abs(o - rule["deep"]) < 1e-9 for o in l_off), (l_off, rule)
        assert len(l_off) < len(e_off), "遅いほどシールの品は残っていない"
        keep = [i for i in C if i not in items_mod.MARKDOWN and items_mod.sold_at(C[i], "supermarket")]
        assert not any(I.shelf("supermarket", i, at(now, 0) + (mk + 1) * 3600)["state"] == "mark" for i in keep), "日持ちする品には付かない"
        assert not any(I.shelf("convenience", i, at(now, 23, 30))["state"] == "mark" for i in C), "コンビニは見切りをしない"
        assert places_mod.shelf_rule("drugstore").get("mark") is None
        print("見切り: 時刻 %.1f 時。直後 %d 品 (2割引) → 2.6 時間後 %d 品 (%d割引)" % (mk, len(e_off), len(l_off), round(rule["deep"] * 10)))
        # 安売りの店は特売が多く見切りが早い・深い / 駅前の小さなスーパーは遅く浅い (店のやり方)
        disc_rule = places_mod._shop_def({"v": "super_discount", "name": "x", "at": "station", "lo": 0, "hi": 1})["shelf"]
        assert disc_rule["sale"] > places_mod.KIND_SHELF["supermarket"]["sale"] and disc_rule["mark"] < places_mod.KIND_SHELF["supermarket"]["mark"]
        st2 = places_mod.shelf_rule("supermarket:2")
        assert st2["mark"] >= 20.5 and st2["deep"] <= 0.3

        # ---- 4. 買った値段と印. 結果の文
        thrift = app.life.skill_soft("budget")
        it = sale[0]
        I.set_list(it, 1)
        random_real = random.random
        random.random = lambda: 0.99          # 品切れ・衝動買いをしない
        try:
            b, m = I.shop("supermarket", 0.1, now)
        finally:
            random.random = random_real
        got = [x for x in b if x["id"] == it]
        assert got and got[0]["shelf"] == "sale", (b, m)
        want = int(round(C[it]["price"] * I.shelf("supermarket", it, now)["rate"] * (1 - 0.05 * thrift) / 10.0)) * 10
        assert got[0]["price"] == want, (got, want)
        assert "特売" in items_mod.Items.describe(b, m), items_mod.Items.describe(b, m)
        print("買った値段:", got[0]["price"], "円 (特売)")

        # ---- 5. 安ければ: 特売・見切りでなければ買わず, リストに残す
        plain = next(i for i in p1 if i not in sale and i not in items_mod.MARKDOWN and C[i]["kind"] == "food")
        I.set_list(plain, 2)
        I.set_when(plain, "cheap")
        I.set_list(it, 1)
        I.set_when(it, "cheap")
        random.random = lambda: 0.99
        try:
            b, m = I.shop("supermarket", 0.1, now)
        finally:
            random.random = random_real
        assert not any(x["id"] == plain for x in b) and ps["shop_list"].get(plain) == 2, (b, ps["shop_list"])
        assert any("安くなっていなかった" in x and C[plain]["name"] in x for x in m), m
        assert any(x["id"] == it for x in b), "特売の品は買う"
        assert it not in ps.get("shop_when", {}), "買い終えてリストから消えたら印も消える"
        v = I.view()
        row = next(x for x in v["shop_list"] if x["id"] == plain)
        assert row["when"] == "cheap"
        I.set_list(plain, 0)
        assert plain not in ps.get("shop_when", {}), "リストから消すと印も消える"
        print("安ければ:", next(x for x in m if "安くなっていなかった" in x))

        # ---- 6. 前の形のリスト (数だけ) はそのまま「いつでも」
        ps["shop_list"]["eggs"] = 3
        ps.pop("shop_when", None)
        v = I.view()
        assert next(x for x in v["shop_list"] if x["id"] == "eggs")["when"] == "any"
        I.set_when("eggs", "any")
        assert "eggs" not in ps.get("shop_when", {})
        try:
            I.set_when("eggs", "sometimes")
            raise AssertionError("知らない値は断る")
        except ValueError:
            pass
        try:
            I.set_when("pork", "cheap")
            raise AssertionError("リストに無い品には付けない")
        except ValueError:
            pass
        print("前の形のリスト: いつでも")

        # ---- 7. view のチラシ (地図の店に出す): 特売をする店だけ, 品と値引き
        fl = v.get("flyers") or {}
        assert fl.get("supermarket") and [x["id"] for x in fl["supermarket"]] == I.sale_ids("supermarket", time.time())
        assert "bookstore" not in fl
        print("チラシ:", len(fl), "店")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ok")


if __name__ == "__main__":
    main()
