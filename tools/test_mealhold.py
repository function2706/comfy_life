"""食事中 (core/body.py の meal_begin): 食べる道はすべて body._eat を通り, そこで場所によらない 1 つの食事中が始まる.
例外は店の外食だけ (待つ・注文・食べる・会計の流れの中に食べる時間がある. core/dine.py. tools/test_dine.py).
以前は家の作り置き・買ってきたものだけが料理の枠を借りて食事中になり, 出先・相手の家では押した瞬間に食べ終わっていた.

確かめること:
1. 家の作り置き: 食事中 (在席は変えない). 食べる分 (EAT_MIN) がたつまで続き, たったら終わる. していることは「食事」・
   やめるは「食事を終える」. 一人ですることは止まり, 話しかけるのは食べながらできる.
2. 食事中にもう一つ食べても延びない.
3. 買ってきたもの: 「食事を終える」で切り上げ, お腹は二度動かない. 食事中でなければ終えられない.
4. 休んでいる途中: 休むを終えてから食事中.  5. 家事の途中: 食事中にせず家事が続く.
6. 閉じて開き直しても食事中は残り, 時刻がたてば終わる.
7. 自炊: 出来上がった時刻で料理の枠が終わり, そこから食事中.  8. 以前の形 (料理の枠の中の食べている段) は一度だけ食事中へ移す.
9. 相手の家: 買ってきたもの・カバンのお弁当が食べられ, 食事中 (そばに相手がいるので二人ぶんの長さ).
10. 出先: カバンのお弁当・買って食べる (コンビニ) も食事中.  11. 外で会っている途中は買ってきたものを食べられない.
12. 画面で押せる = 本当にできる (相手の家 / 外で会っている).

重さ: App を 2 回作るだけ. 15 秒ほどの見込み.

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


def raises(fn, word):
    try:
        fn()
    except ValueError as ex:
        assert word in str(ex), ex
        return
    raise AssertionError("通ってしまった (%s)" % word)


def main():
    random.seed(29)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("食事中")
        B, I, S, P, BD = app.body, app.items, app.solo, app.presence, app.bonds
        cid = app.settings["active_character"]
        b = B.rec()
        lo, hi = body_mod.EAT_MIN[False]

        def reset():
            if BD.with_rec():
                BD.end(go_home=False)
            if P.rec().get("mode") != "none":
                P.back()
            P.rec().pop("meal", None)
            I.ps()["items"] = {k: 1 for k in items_mod.KITCHEN}
            I.ps()["bag_bought"] = {}
            b["stock"] = []
            b["satiety"] = 20.0
            b["health"] = {"level": 0, "since": None}
            b["today"] = {}

        def curry(n=2):
            return B.stock_add("curry", time.time() - 3600, 0.9, False, [["rice", "potato", "carrot", "onion", "pork"]] * n)

        # ---- 1. 作り置き
        reset()
        e = curry(2)
        now = time.time()
        r = B.eat("stock", e["sid"], now)
        m = B.eating(now)
        assert "作り置きのカレー" in r["text"] and b["satiety"] == 20 and e["n"] == 1, ("食べ終えるまでお腹は変わらない", r, b["satiety"])
        assert m and m["t"] == round(now, 1) and lo * 60 - 1 <= m["until"] - now <= hi * 60 + 1, m
        assert P.rec()["mode"] == "none", P.rec()
        d = app.doing_now()
        assert d["kind"] == "meal" and d["label"] == "食事" and d["stop"] == "食事を終える", d
        assert "食事" in (app.blocked("solo") or "") and app.blocked("social") is None, (app.blocked("solo"), app.blocked("social"))
        assert B.meal_view(now)["label"] == m["label"]
        assert not B.meal_tick(m["until"] - 30) and B.eating(m["until"] - 30) and b["satiety"] == 20, "食べ終える前は食事中のまま"
        out = B.meal_tick(m["until"] + 1)
        assert out and out["ended"] and not B.eating() and b["satiety"] > 20, (out, b["satiety"])
        print("作り置き: 食事中 %.1f 分 → 終わる: OK |" % ((m["until"] - now) / 60), r["text"])

        # ---- 2. 食事中にもう一つ: 延びない
        reset()
        e = curry(2)
        now = time.time()
        B.eat("stock", e["sid"], now)
        m = dict(B.eating())
        one = m["gain"]["full"]
        B.eat("stock", e["sid"], now + 120)
        m2 = B.eating()
        assert (m2["t"], m2["until"]) == (m["t"], m["until"]) and not b["stock"] and b["satiety"] == 20, (m2, m)
        assert abs(m2["gain"]["full"] - 2 * one) < 0.05, ("二つ目の分も食べ終えたときに入る", m2)
        print("食事中にもう一つ: 延びない（二つ分を食べ終えたときに）: OK")

        # ---- 3. 買ってきたもの → 食事を終える
        reset()
        I.add("cup_noodle", 1)
        now = time.time()
        r = B.eat("item", "cup_noodle", now)
        m = B.eating()
        assert m["label"] == "カップ麺" and I.count("cup_noodle") == 0 and b["satiety"] == 20, (m, r)
        half = m["t"] + (m["until"] - m["t"]) / 2
        res = B.meal_end(half)
        assert not B.eating() and res["text"] == "食べ終えた", res
        assert abs((b["satiety"] - 20) - m["gain"]["full"] / 2) < 0.1, ("半分で切り上げたら半分", b["satiety"], m["gain"])
        raises(lambda: B.eat("end", ""), "食事中ではありません")
        print("カップ麺: 食事中 → 食事を終える: OK |", r["text"])

        # ---- 4. 休んでいる途中
        reset()
        S.start("rest", tell=False)
        assert (app.doing_now() or {}).get("kind") == "rest", app.doing_now()
        B.eat("stock", curry(1)["sid"])
        assert B.eating() and P.rec()["mode"] == "none", P.rec()
        print("休んでいる途中: 休むを終えて食事中: OK")

        # ---- 5. 家事の途中
        reset()
        S.start("chores", tell=False)
        assert (P.rec().get("solo") or {}).get("kind") == "chores", P.rec()
        I.add("bento", 1)
        B.eat("item", "bento")
        assert (P.rec().get("solo") or {}).get("kind") == "chores" and not B.eating() and I.count("bento") == 0, P.rec()
        print("家事の途中: 食事中にせず家事は続く: OK")

        # ---- 6. 閉じて開き直す
        reset()
        B.eat("stock", curry(1)["sid"])
        m = B.eating()
        app2 = engine.App()
        assert app2.body.eating() == m, app2.body.eating()
        assert app2.body.meal_tick(m["until"] + 1)["ended"] and not app2.body.eating()
        app = app2
        B, I, S, P, BD = app.body, app.items, app.solo, app.presence, app.bonds
        b = B.rec()
        print("閉じて開き直す: 食事中が残り, 時刻で終わる: OK")

        # ---- 6b. 閉じていた間に食べ終えた: 時間の経過のうちにお腹に入り, 二重に入らない
        reset()
        B.eat("stock", curry(1)["sid"])
        m = B.eating()
        B.step(m["until"] - 60, 0.0, "here")
        assert b["satiety"] == 20 and B.eating(), "食べ終える前の経過では入らない"
        B.step(m["until"] + 60, 0.0, "here")
        got = b["satiety"]
        assert got > 20 and "gain" not in P.rec()["meal"], (got, P.rec().get("meal"))
        assert B.meal_tick(m["until"] + 61)["ended"] and b["satiety"] == got, "二重に入らない"
        # 閉じていた間の食事 (終わる時刻も過去): その場で入る
        reset()
        r = B.eat("stock", curry(1)["sid"], time.time() - 3 * 3600)
        assert not B.eating() and b["satiety"] > 20, (r, b["satiety"])
        print("閉じていた間に食べ終えた: 時刻で入る・二重に入らない: OK")

        # ---- 7. 自炊: 出来上がりで料理の枠が終わり, そこから食事中
        reset()
        for i in ("rice", "potato", "carrot", "onion", "pork"):
            I.add(i, 1)
        now = time.time()
        B.eat("cook", "curry", now)
        sl = S.cooking()
        assert sl and not B.eating(), sl
        done = sl["t"] + sl["need"] * 60
        assert not S.cook_tick(done - 5) and S.cooking()
        out = S.cook_tick(done + 1)
        m = B.eating(done + 1)
        assert out and "できた" in out["text"] and not S.cooking() and P.rec()["mode"] == "none", (out, P.rec())
        assert m and m["t"] == round(done, 1), m
        print("自炊: 出来上がり → 食事中: OK |", out["text"])

        # ---- 8. 以前の形 (料理の枠の中の食べている段)
        reset()
        now = time.time()
        P.declare("busy", now - 600)
        P.rec()["solo"] = {"kind": "cook", "skill": None, "t": now - 600, "dish": None, "need": 0.0, "ate": now - 60, "for": None,
                           "used": [], "eat": 15.0, "label": "カレーライス", "meal": True}
        assert S.cook_tick(now) is None and not S.cooking() and P.rec()["mode"] == "none"
        m = B.eating(now)
        assert m and m["label"] == "カレーライス" and abs(m["until"] - (now - 60 + 900)) < 1, m
        print("以前の形: 食事中へ移す: OK")

        # ---- 9. 相手の家
        reset()
        e = curry(1)
        B.stock_bag(e["sid"], put=True)
        I.ps()["bag_bought"] = {"cup_noodle": 1, "bento": 1}
        now = time.time()
        BD.start(cid, "visit", now - 600)
        BD.with_rec()["until"] = now + 3 * 3600
        v = B.view(now)
        assert not v["home"] and v["theirs"] and {x["id"] for x in v["items"]} == {"cup_noodle", "bento"}, v
        r = B.eat("item", "cup_noodle", now)
        m = B.eating(now)
        lo2, hi2 = body_mod.EAT_MIN[True]
        assert m and lo2 * 60 - 1 <= m["until"] - now <= hi2 * 60 + 1 and I.count("cup_noodle") == 0, m
        B.eat("end", "")
        r2 = B.eat("stock", e["sid"], now + 60)
        assert B.eating(now + 60) and not b["stock"], b["stock"]
        print("相手の家: 買ってきたもの・カバンのお弁当 → 食事中: OK |", r["text"], "/", r2["text"])

        # ---- 10. 出先: カバンのお弁当・買って食べる
        reset()
        e = curry(1)
        B.stock_bag(e["sid"], put=True)
        keep = (B.at_home, app.outdoor.current)
        try:
            B.at_home = lambda now=None: False
            app.outdoor.current = lambda now=None: {"place": "park", "moving": False}
            r = B.eat("stock", e["sid"])
            assert B.eating(), "出先のお弁当で食事中にならない"
            B.eat("end", "")
            place = next(p for p in body_mod.BUY_PLACES if B.menu(p))
            mid = B.menu(place)[0]["id"]
            app.life.player_state()["money"] = 10000
            r2 = B.eat_at(mid, place)
            assert B.eating(), "買って食べるで食事中にならない"
        finally:
            B.at_home, app.outdoor.current = keep
        print("出先: お弁当・買って食べる → 食事中: OK |", r["text"], "/", r2["text"])

        # ---- 11. 外で会っている
        reset()
        I.ps()["bag_bought"] = {"bento": 1}
        now = time.time()
        BD.start(cid, "meet", now - 600)
        BD.with_rec()["until"] = now + 3600
        v = B.view(now)
        assert not v["theirs"] and not v["home"], v
        raises(lambda: B.eat("item", "bento", now), "家で食べます")
        print("外で会っている: 買ってきたものは食べない: OK")

        # ---- 12. 画面で押せる = 本当にできる
        for mode in ("visit", "meet"):
            reset()
            I.ps()["bag_bought"] = {"bento": 1}
            now = time.time()
            BD.start(cid, mode, now - 600)
            BD.with_rec()["until"] = now + 3600
            v = B.view(now)
            shown = (v["home"] or v["theirs"]) and bool(v["items"])
            try:
                B.eat_item("bento", now)
                ok = True
            except ValueError:
                ok = False
            assert shown == ok, (mode, shown, ok)
        print("画面で押せる = 本当にできる: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
