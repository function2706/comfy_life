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
13. お腹は食べている間に少しずつ入る (食べ始めの瞬間には入らない. 12/07 ユーザー). 相手と一緒に食べた分 (apply_effects の
    お腹) も同じ: その場では入らず, あなたの食事中の終わりに合わせて少しずつ. 一人のときは一人の食べる時間で.
14. 以前の形 (食事中の記録に食べた分) のセーブは, 少しずつ入る記録へ一度だけ移す.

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
        assert not B.meal_tick(m["until"] - 30) and B.eating(m["until"] - 30), "食べ終える前は食事中のまま"
        full = b["fill"][0]["gain"]["full"]
        B.step(m["t"] + (m["until"] - m["t"]) / 2, 0.0, "here")
        assert abs(b["satiety"] - (20 + full / 2)) < 0.5, ("半分食べたところで半分", b["satiety"], full)
        out = B.meal_tick(m["until"] + 1)
        assert abs(b["satiety"] - (20 + full)) < 0.5 and not b["fill"], ("食べ終えたら全部", b["satiety"], b["fill"])
        assert out and out["ended"] and not B.eating() and b["satiety"] > 20, (out, b["satiety"])
        print("作り置き: 食事中 %.1f 分 → 終わる: OK |" % ((m["until"] - now) / 60), r["text"])

        # ---- 2. 食事中にもう一つ: 延びない
        reset()
        e = curry(2)
        now = time.time()
        B.eat("stock", e["sid"], now)
        m = dict(B.eating())
        one = b["fill"][0]["gain"]["full"]
        B.eat("stock", e["sid"], now + 120)
        m2 = B.eating()
        assert (m2["t"], m2["until"]) == (m["t"], m["until"]) and not b["stock"] and b["satiety"] == 20, (m2, m)
        assert len(b["fill"]) == 1 and abs(b["fill"][0]["gain"]["full"] - 2 * one) < 0.05, ("二つ目の分は残りの時間に", b["fill"])
        B.meal_tick(m["until"] + 1)
        assert not b["fill"] and b["satiety"] > 20 + one, b["satiety"]
        print("食事中にもう一つ: 延びない（二つ分が食べ終えるまでに入る）: OK")

        # ---- 3. 買ってきたもの → 食事を終える
        reset()
        I.add("cup_noodle", 1)
        now = time.time()
        r = B.eat("item", "cup_noodle", now)
        m = B.eating()
        assert m["label"] == "カップ麺" and I.count("cup_noodle") == 0 and b["satiety"] == 20, (m, r)
        full = b["fill"][0]["gain"]["full"]
        half = m["t"] + (m["until"] - m["t"]) / 2
        res = B.meal_end(half)
        assert not B.eating() and res["text"] == "食べ終えた" and not b["fill"], (res, b["fill"])
        assert abs((b["satiety"] - 20) - full / 2) < 0.1, ("半分で切り上げたら半分", b["satiety"], full)
        B.step(m["until"] + 60, 0.0, "here")
        assert abs((b["satiety"] - 20) - full / 2) < 0.1, ("切り上げたあとは入らない", b["satiety"])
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
        part = b["satiety"]
        assert 20 < part and B.eating(), "食べている間の経過で少しずつ入る"
        B.step(m["until"] + 60, 0.0, "here")
        got = b["satiety"]
        assert got > part and not b["fill"], (got, b["fill"])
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

        # ---- 13. 相手と一緒に食べる: 相手のお腹も, あなたの食事中に合わせて少しずつ
        from datetime import datetime
        reset()
        b["fill"] = []
        now = time.time()
        BD.start(cid, "visit", now - 600)
        BD.with_rec()["until"] = now + 3 * 3600
        I.ps()["bag_bought"] = {"bento": 1}
        B.eat("item", "bento", now)
        m = B.eating(now)
        char, st = app.char(cid), app.state(cid)
        st["fill"] = []
        st["params"]["satiety"] = s0 = 20.0
        d = app.apply_effects(st, {"satiety": 40, "hydration": 10, "mood": 2}, now)
        f = st["fill"]
        assert st["params"]["satiety"] == s0 and "satiety" not in d and "mood" in d, (st["params"]["satiety"], d)
        assert len(f) == 1 and f[0]["until"] == m["until"] and f[0]["gain"] == {"satiety": 40.0, "hydration": 10.0}, f
        import copy

        def step_gain(at):
            """5 分の経過で, 食べている分として入った量 (場面の効き目・減りの分を, 食べていない写しとの差で除く)."""
            other = copy.deepcopy(st)
            other["fill"] = []
            app._step(char, other, datetime.fromtimestamp(at - 150), 300 / 3600.0)
            v = st["params"]["satiety"]
            app._step(char, st, datetime.fromtimestamp(at - 150), 300 / 3600.0)
            return st["params"]["satiety"] - v - (other["params"]["satiety"] - v)

        mid = m["t"] + (m["until"] - m["t"]) / 2
        g1 = step_gain(mid)
        assert abs(g1 - 20) < 0.5, ("半分の時刻で半分", g1)
        g2 = step_gain(m["until"] + 300)
        assert abs(g2 - 20) < 0.5 and not st["fill"], ("食べ終えて残りの半分", g2, st["fill"])
        # 一人で食べた (あなたは食事中でない): 一人の食べる時間で
        BD.end(go_home=False)
        P.rec().pop("meal", None)
        app.apply_effects(st, {"satiety": 30}, now)
        lo, hi = body_mod.EAT_MIN[False]
        assert lo * 60 - 1 <= st["fill"][0]["until"] - now <= hi * 60 + 1, st["fill"]
        # 食べる時間をほかで持っている所 (fill=False): その場で
        st["fill"] = []
        v0 = st["params"]["satiety"]
        app.apply_effects(st, {"satiety": 10}, now, fill=False)
        assert st["params"]["satiety"] > v0 and not st["fill"]
        print("相手と一緒に食べる: 相手のお腹もあなたの食事中に合わせて少しずつ: OK")

        # ---- 14. 以前の形のセーブ (食事中の記録に食べた分)
        reset()
        b["fill"] = []
        now = time.time()
        P.rec()["meal"] = {"label": "カレーライス", "t": now - 300, "until": now + 300, "gain": {"full": 40.0, "nutri": {}}}
        B.step(now, 0.0, "here")
        assert "gain" not in P.rec()["meal"] and abs(b["satiety"] - 40) < 0.5 and len(b["fill"]) == 1, (b["satiety"], b["fill"])
        B.meal_tick(now + 301)
        assert abs(b["satiety"] - 60) < 0.5 and not b["fill"], b["satiety"]
        print("以前の形のセーブ: 少しずつ入る記録へ移す: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
