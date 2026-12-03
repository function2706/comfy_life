"""食材の日持ち (S83 = A79) と家電の故障 の確認 (一時データ, 画像生成なし. 1 分かからない).
- 家電: 新しいワールドも台所の家電が揃っていて, 年数 (2〜12 年) が付く. ガスコンロだけで始めた以前のセーブにも一度だけ配る.
  古いほど壊れやすい (くじ). 兆しの言葉 → 壊れる / 突然壊れる. 壊れたら持っていない扱い (買い替える). ガスコンロは大家が数日で直す.
  冷蔵庫が壊れると, 家の作り置きの日持ちが縮み, 食材は冷蔵庫の外の日持ちに
- 食材: 回数とまとまり (lots) が食い違わない (足す・使う・カバンの出し入れ・外で買った物の片付け・捨てる・開き直す).
  冷蔵庫の有無・カバン (外) で日持ちが変わる. 古く見えるものから使う. 見えるのは言葉だけ. 傷んだ食材で作ると料理に引き継ぐ
  (その場で食べる・作り置き). 行動パターンは傷んでいそうな食材を使わない. 料理をやめてしまった食材は新しくならない.
  肉・魚は使い切れなさそうなら冷凍することがある (腕しだい)

    python tools/test_spoil.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import body as body_mod  # noqa: E402
from core import engine, store  # noqa: E402
from core import items as items_mod  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)
DAY = 86400


def raises(f, word):
    try:
        f()
    except ValueError as e:
        assert word in str(e), e
        return
    raise AssertionError("例外が出なかった: " + word)


def main():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("日持ち")
        I, B = app.items, app.body
        ps = I.ps()
        now = time.time()

        def consistent():
            p = I.ps()
            for pool in items_mod.POOLS:
                for iid in items_mod.PERISH:
                    n = int(p[pool].get(iid, 0) or 0)
                    s = sum(int(x["n"]) for x in p["lots"].get(pool, {}).get(iid, []))
                    assert n == s, (pool, iid, n, s)

        # ---- 1. 新しいワールド: 台所の家電が揃っていて, 年数が付く
        assert ps["appl_v"] == 2 and all(I.count(k) == 1 for k in items_mod.KITCHEN), ps["items"]
        ages = [(now - ps["appl"][k]["t"]) / 365 / DAY for k in items_mod.KITCHEN]
        assert all(1.99 <= a <= 12.01 for a in ages), ages
        # ガスコンロだけで始めた以前のセーブ: 一度だけ配る
        ps["appl_v"] = 1
        ps["items"] = {"stove": 1}
        ps.pop("appl")
        I.ps()
        assert all(I.count(k) == 1 for k in items_mod.KITCHEN) and ps["appl_v"] == 2 and set(ps["appl"]) == set(items_mod.KITCHEN)
        ps["items"].pop("toaster")
        I.ps()
        assert not I.count("toaster"), "二度は配らない"
        ps["items"]["toaster"] = 1
        print("家電が揃って年数つき・遡及は一度だけ: OK", [round(a, 1) for a in ages])

        # ---- 2. 壊れやすさ: 古いほど. 1 年のうちに壊れ始める割合を, 1 日あたりの見込みから計算で (くじは回さない)
        def in_year(iid, y0):
            keep = 1.0
            for d in range(365):
                keep *= 1.0 - items_mod.appl_p(iid, y0 + d / 365.0)
            return 1.0 - keep
        rows = {k: (in_year(k, 0), in_year(k, 5), in_year(k, 10)) for k in items_mod.APPL_LIFE}
        for k, (a, b, c) in rows.items():
            assert a < 0.03 and a < b < c, (k, rows[k])
        assert rows["toaster"][2] > 0.4 and rows["fridge"][1] < 0.15, rows
        print("古いほど壊れやすい: OK (1 年で 新品 / 5 年 / 10 年)", {k: tuple(round(x, 2) for x in v) for k, v in rows.items()})
        # くじそのもの: 見込みを 1 にすれば壊れ始める (兆し or 突然)
        orig = items_mod.appl_p
        items_mod.appl_p = lambda iid, y: 1.0 if iid == "toaster" else 0.0
        try:
            I.appl_daily(now)
        finally:
            items_mod.appl_p = orig
        a = ps["appl"].get("toaster") or {}
        assert (not I.count("toaster")) or a.get("fail_at"), a
        ps["items"]["toaster"] = 1
        ps["appl"]["toaster"] = {"t": now}

        # ---- 3. 兆し → 壊れる (言葉が出る). 壊れたら持っていない扱い・買えば年数 0 から
        ps["appl"]["microwave"] = {"t": now - 5 * 365 * DAY, "omen": now, "fail_at": now + 3 * DAY}
        assert I.appl_word("microwave") == items_mod.OMEN_WORD["microwave"]
        assert any(x["id"] == "microwave" and x["word"] for x in I.view()["items"])
        I.appl_daily(now + DAY)
        assert I.count("microwave") == 1
        I.appl_daily(now + 4 * DAY)
        assert not I.count("microwave") and "microwave" not in ps["appl"]
        assert any(m["buy"] == "microwave" for m in B.can_make("miso")["missing"]) is False      # 味噌汁は電子レンジが要らない
        I.add("microwave", 1)
        I.appl_daily(now + 5 * DAY)
        assert I.count("microwave") == 1 and abs(ps["appl"]["microwave"]["t"] - (now + 5 * DAY)) < 1
        print("兆し → 壊れる → 買い替え: OK")

        # ---- 4. ガスコンロは備え付け: 大家が数日で直す (お金はかからない)
        money = ps["money"]
        ps["appl"]["stove"] = {"t": now - 9 * 365 * DAY, "omen": now, "fail_at": now}
        I.appl_daily(now + DAY)
        assert not I.count("stove") and ps["appl"]["stove"].get("fix_at"), ps["appl"]["stove"]
        assert not B.can_make("kake_udon")["ok"]
        I.appl_daily(now + 5 * DAY)
        assert I.count("stove") == 1 and ps["money"] == money and not ps["appl"]["stove"].get("fix_at")
        print("ガスコンロは大家が直す: OK")

        # ---- 5. 食材: 回数とまとまり. 冷蔵庫の中と外
        for pool in items_mod.POOLS:
            for k in [k for k in ps[pool] if k not in items_mod.APPL_LIFE]:
                ps[pool].pop(k)
        ps["lots"] = {}
        assert I.count("fridge") == 1
        I.add("salmon", 2)
        I.add("eggs", 5)
        consistent()
        assert I.food_word("salmon") == ""
        I.age(now, 24, "home")                               # 冷蔵庫で 1 日: 鮭 (2 日) は半分
        lot = ps["lots"]["items"]["salmon"][0]
        assert abs(lot["nom"] - 0.5) < 1e-3, lot
        ps["items"].pop("fridge")
        I.age(now, 12, "home")                               # 冷蔵庫の外で半日 (ふだん半日 = まるまる 1)
        assert lot["nom"] < -0.4, lot
        assert I.food_word("salmon") in items_mod.FOOD_WORDS[2:], I.food_word("salmon")
        ps["items"]["fridge"] = 1
        print("冷蔵庫の中と外で日持ちが変わる・言葉: OK", I.food_word("salmon"), "/", I.food_word("eggs"))

        # ---- 6. カバン: 日持ちごと移る・外は冷蔵庫の外. 外で買った物は, 家に帰ると日持ちごと片付く
        I.add("tofu", 2)
        I.ps()
        old = ps["lots"]["items"]["tofu"][0]
        old["nom"] = old["left"] = 0.3
        I.bag_put("tofu", 1)
        consistent()
        assert ps["lots"]["bag"]["tofu"][0]["nom"] == 0.3
        I.age(now, 6, "out")                                 # 外で 6 時間 (豆腐は外で 1 日)
        assert abs(ps["lots"]["bag"]["tofu"][0]["nom"] - 0.05) < 1e-3, ps["lots"]["bag"]["tofu"]
        I.bag_put("tofu", -1)
        consistent()
        with I.located(False):
            I.add("pork", 2)                                 # 出先で買った (袋)
            I.ps()
            assert ps["bag_bought"]["pork"] == 2 and ps["lots"]["bag_bought"]["pork"][0]["n"] == 2
            ps["lots"]["bag_bought"]["pork"][0]["nom"] = 0.7
        I._unpack(ps)
        consistent()
        assert any(x["nom"] == 0.7 for x in ps["lots"]["items"]["pork"])
        print("カバン・外で買った物: OK")

        # ---- 7. 古く見えるものから使う. 傷んだ食材で作ると料理に引き継ぐ
        for pool in items_mod.POOLS:
            ps[pool] = {k: v for k, v in ps[pool].items() if k not in items_mod.PERISH}
        ps["lots"] = {}
        I.add("eggs", 1)
        I.add("rice", 3)
        consistent()
        I.add("eggs", 1)                                     # 2 つ目のまとまり (新しい)
        I.ps()
        bad = ps["lots"]["items"]["eggs"][0]
        bad["nom"], bad["left"] = -0.5, -0.8
        consistent()
        used = B.take("tkg")
        assert "eggs" in used and B.last_lots and B.last_lots[0]["left"] == -0.8, B.last_lots
        random.seed(1)
        r = B.cook_at("tkg", now, used=used, lots=B.last_lots)
        assert r["bad"] and r["fail"], r
        # 行動パターン: 傷んでいそうな食材は使わない
        I.add("eggs", 1)
        I.ps()
        ps["lots"]["items"]["eggs"][0].update(nom=-0.5, left=-0.8)
        I.add("eggs", 1)
        I.ps()
        ps["lots"]["items"]["eggs"] = [ps["lots"]["items"]["eggs"][0]]
        ps["items"]["eggs"] = 1
        consistent()
        assert not next(d for d in B.dishes(fresh_only=True) if d["id"] == "tkg")["ok"]
        d = next(d for d in B.dishes() if d["id"] == "tkg")
        assert d["ok"] and "卵" in d["warn"], d
        print("古いものから・傷んだ食材は料理に引き継ぐ・行動パターンは避ける: OK |", r["text"])
        # 相手が作るご飯: 見た目では分からず傷んでいた食材なら, 出来ばえが落ちて失敗の扱い
        cid = next(iter(app.chars))
        char, st = app.chars[cid], app.state(cid)
        hidden = [{"id": "pork", "n": 1, "left": -0.3, "nom": 0.2, "f": 1.0}]
        random.seed(5)
        qa, fa, _, _ = app.cookby._cooked(char, st, "shogayaki", now)
        random.seed(5)
        qb, fb, lb, _ = app.cookby._cooked(char, st, "shogayaki", now, hidden)
        assert fb and lb == "bad" and qb < qa * 0.7, (qa, fa, qb, fb, lb)     # 作るたびに腕が少し伸びるので, ちょうど 6 割ではない
        print("相手が気づかず傷んだ食材を使う: OK", round(qa, 2), "→", round(qb, 2))

        # ---- 8. 作り置き: 傷んだ食材で作れば初めから傷んでいる. 冷蔵庫が壊れたら日持ちが縮む
        e = B.stock_add("curry", now, 0.9, False, [["rice", "potato", "carrot", "onion", "pork"]],
                        lots=[{"id": "pork", "n": 1, "left": -0.2, "nom": 0.1, "f": 1.0}])
        assert e["keep"] == 0.0
        e2 = B.stock_add("curry", now, 0.9, False, [["rice", "potato", "carrot", "onion", "pork"]])
        keep0 = e2["keep"]
        ps["appl"]["fridge"] = {"t": now - 11 * 365 * DAY, "omen": now, "fail_at": now}
        I.appl_daily(now + 0.5 * DAY)
        assert not I.count("fridge") and not e2["fridge"] and e2["keep"] < keep0, (keep0, e2)
        I.add("fridge", 1)
        print("作り置きの傷み・冷蔵庫の故障: OK", round(keep0, 2), "→", e2["keep"])

        # ---- 9. 料理をやめたら食材は戻るが, 新しくはならない
        ps["lots"] = {}
        for pool in items_mod.POOLS:
            ps[pool] = {k: v for k, v in ps[pool].items() if k not in items_mod.PERISH}
        ps["items"].update(rice=3, eggs=1)
        I.ps()
        ps["lots"]["items"]["eggs"][0].update(nom=0.2, left=0.1)
        sl = {"used": B.take("tkg")}
        sl["lots"] = B.last_lots
        from core.solo import _lot_of
        for i in sl["used"]:
            I.add(i, 1, lots=_lot_of(sl, i))
        consistent()
        assert ps["lots"]["items"]["eggs"][0]["nom"] == 0.2, ps["lots"]["items"]["eggs"]
        # 本物の流れ: まとめて作り始めて (2 回分), すぐやめる → 2 回分とも日持ちごと戻る
        ps["items"].update(rice=4, eggs=2)
        I.ps()
        ps["lots"]["items"]["eggs"] = [{"n": 2, "nom": 0.15, "left": 0.1, "f": 1.0}]
        t0 = time.time()
        app.solo.cook_start("tkg", now=t0, n=2)
        sl = app.presence.rec()["solo"]
        assert [x["id"] for x in sl["lots"]] == ["eggs"] and [x["id"] for x in sl["more_lots"]] == ["eggs"], sl
        assert not ps["items"].get("eggs")
        app.solo.cook_stop(sl, t0 + 30)
        consistent()
        assert ps["items"]["eggs"] == 2 and all(x["nom"] == 0.15 for x in ps["lots"]["items"]["eggs"]), ps["lots"]["items"]["eggs"]
        print("やめた食材は日持ちごと戻る（取り出しと戻しの関数・本物の自炊の流れ）: OK")

        # ---- 10. 捨てる (いちばん古く見えるまとまり. 家でだけ)
        I.add("eggs", 5)
        I.ps()
        before = ps["items"]["eggs"]
        oldest = min(ps["lots"]["items"]["eggs"], key=lambda y: y["nom"])
        r = I.discard("eggs")
        assert ps["items"]["eggs"] == before - oldest["n"] and "%d回分" % oldest["n"] in r["text"], (ps["items"], r["text"])
        consistent()
        with I.located(False):
            raises(lambda: I.discard("eggs"), "家で")
        raises(lambda: I.discard("rice"), "捨てるもの")
        print("捨てる: OK")

        # ---- 11. 冷凍: 肉・魚は使い切れなさそうなら (腕しだい. 一度だけ)
        frozen = 0
        for k in range(200):
            ps["lots"].setdefault("items", {})["chicken"] = [{"n": 2, "left": 0.6, "nom": 0.49, "f": 1.0}]
            ps["items"]["chicken"] = 2
            I.age(now, 2, "home")
            frozen += bool(ps["lots"]["items"]["chicken"][0].get("z"))
        assert 20 < frozen < 120, frozen
        x = {"n": 2, "left": 1.0, "nom": 1.0, "f": 1.0, "z": 1, "zc": 1}
        ps["lots"]["items"]["chicken"] = [x]
        I.age(now, 24 * 10, "home")
        assert x["nom"] > 0.4 and I.food_word("chicken") == "冷凍してある", (x, I.food_word("chicken"))
        print("冷凍: OK %d/200" % frozen)

        # ---- 12. 閉じて開き直す: まとまりは残り, 回数と食い違わない
        app.life.save_player()
        app2 = engine.App()
        p2 = app2.items.ps()
        assert p2["lots"]["items"]["chicken"][0]["z"] == 1 and p2["appl_v"] == 2
        for pool in items_mod.POOLS:
            for iid in items_mod.PERISH:
                assert int(p2[pool].get(iid, 0) or 0) == sum(int(x["n"]) for x in p2["lots"].get(pool, {}).get(iid, []))
        print("開き直す: OK")

        # ---- 13. 世界の時計で進む (tick_world が日持ちと故障を回す)
        p2["last_tick"] = time.time() - 6 * 3600              # 6 時間ぶん (5 分ごとに 72 回)
        p2["items"]["moyashi"] = 1
        app2.items.ps()
        app2.life.tick_world()
        assert p2["lots"]["items"]["moyashi"][0]["nom"] < 0.95, p2["lots"]["items"]["moyashi"]
        print("tick_world で進む: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
