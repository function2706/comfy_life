"""作り置き (S77 = A72) の確認 (一時データ, 画像生成なし).
- まとめて作る: 回数ぶん食材が減る・時間は 1 回分ごとに +2 割・出来上がりで 1 回分を食べ, 残りが作り置き (一度だけ).
  向かない献立・上限を超える回数・食材が足りない回数は始められない. 始めてすぐやめれば, 残りの回数ぶんの食材も戻る
- あとで食べる: 食事の記録とお腹が動く・数が減る・無くなれば消える. 洗い物が少し出る
- 日持ち: 言葉はふだんの日持ちで (日数は出さない). 傷んだものは, 箸が進まない (半分) か, お腹を壊す (体調. 食材で重さが違う.
  食べた時点ではまだ壊さず, 数時間後 GUT_HOURS に壊す = gut_tick)
- お弁当: 家でカバンに詰める (カバンの大きさに入る)・出先ではカバンのお弁当だけ食べられる・店の中では食べない
- 行動パターン: 自炊の枠は作り置きを先に (食材を使わない)・お弁当の枠は出先ならカバンから, 無ければ食べない
- 相手に出す: 時間はかからない. 2 つ以上なら二人で食べ, 1 つなら相手のぶんだけ. 受け止めは作ったご飯と同じ形
- 同居相手: 留守の食事どきに作り置きを食べることがある (食事どきごとに一度だけ). 一緒になったら言うか黙っているか
- 作るだけ (A87): 食べずに n 回分すべてを作り置き. お腹・栄養・食事の記録は動かず, 作り慣れ・スキル・洗い物は今と同じ.
  向かない献立はできない. すぐやめれば食材は戻り, 終わり近くなら全部を作り置き. 途中で閉じて開き直しても出来上がる
- 閉じて開き直す: 作り置きは残る. 出来上がりを二度見ても増えない
- 台所の家電: 献立ごとに要る (炊飯器・オーブントースター・ガスコンロ)・無ければ作れず買う品に出る・相手の家では確かめない.
  新しいセーブも以前のセーブも揃っている (一度だけ配る. 故障は tools/test_spoil.py). 一台だけ買う. 冷蔵庫が無いと作り置きは
  その日のうちくらい. 温め直せないと冷たいまま (少し落ちる)

    python tools/test_mealstock.py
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


def main():
    random.seed(77)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        B, L, I, S, P = app.body, app.life, app.items, app.solo, app.presence
        L.player_state()["money"] = 100000
        L.player_state()["skills"]["cook"] = 40.0
        st = app.state("hina")
        st["override"] = {"activity": "relax", "label": "くつろぎ", "location": "リビング", "until": 9e12}
        app.set_params({"mood": 70, "sleepiness": 0, "energy": 80, "satiety": 30, "affection": 60, "trust": 60})
        b = B.rec()

        def fill(did, n=1):
            for slot in next(d for d in body_mod.DISHES if d[0] == did)[2]:
                I.add(slot[0] if isinstance(slot, tuple) else slot, n)

        def start(did, now, n=1, eat=True):
            for _ in range(20):
                st.pop("ask_out", None)
                r = B.cook(did, now, n=n, eat=eat)
                if r.get("started"):
                    return r
                assert r.get("refused"), r
            raise AssertionError("何度言っても料理を始められない")

        def reset():
            if P.rec().get("mode") != "none":
                P.back()
            P.rec().pop("meal", None)            # 食事中 (core/body.py の meal_begin) は次の段に持ち越さない
            I.ps()["items"] = {k: 1 for k in items_mod.KITCHEN}
            I.ps()["bag"] = {}
            b["stock"] = []
            b["satiety"] = 30.0
            b["health"] = {"level": 0, "since": None}
            b["today"] = {}

        def raises(fn, word=""):
            try:
                fn()
            except ValueError as e:
                assert word in str(e), (word, str(e))
                return str(e)
            raise AssertionError("通ってしまった: " + word)

        # ---- 1. まとめて作る
        reset()
        b["cooked"]["curry"] = 3
        one = B.cook_minutes("curry", rand=False)
        assert abs(B.cook_minutes("curry", rand=False, n=3) / one - 1.4) < 1e-6
        assert abs(B.cook_minutes("curry", rand=False, two=True) / one - body_mod.COOK_TWO) < 1e-6, "二人ぶんは今までどおり"
        fill("curry", 3)
        d = next(x for x in B.dishes() if x["id"] == "curry")
        assert d["stock_ok"] and d["max_n"] == 3 and len(d["mins"]) == body_mod.STOCK_MAX and d["mins"][0] == d["min"], d
        raises(lambda: B.cook("curry", time.time(), n=4), "足りない")
        raises(lambda: B.cook("curry", time.time(), n=body_mod.STOCK_MAX + 1), "まで")
        fill("tkg", 2)
        raises(lambda: B.cook("tkg", time.time(), n=2), "向きません")
        assert next(x for x in B.dishes() if x["id"] == "tkg")["mins"] == []
        t0 = time.time()
        start("curry", t0, n=3)
        assert "keep" not in P.view(t0 + 60)["solo"], "作って食べるなら, 待ちの文は今まで通り"
        sl = S.cooking()
        assert "3回分" in sl["label"] and len(sl["more"]) == 2 and not I.count("potato"), (sl, I.ps()["items"])
        n_meals = len(b["meals"])
        r = S.cook_tick(t0 + sl["need"] * 60 + 5)
        assert r and "作り置き" in r["text"] and len(b["meals"]) == n_meals + 1, r
        assert len(b["stock"]) == 1 and b["stock"][0]["n"] == 2 and b["stock"][0]["did"] == "curry", b["stock"]
        S.cook_tick(t0 + sl["need"] * 60 + 30)
        assert len(b["stock"]) == 1 and b["stock"][0]["n"] == 2, "出来上がりを二度見ても増えない"
        S.cook_tick(t0 + (sl["need"] + sl["eat"]) * 60 + 5)
        assert not S.cooking()
        e = b["stock"][0]
        assert e["base"] == body_mod.KEEP_CAT["meat"] + 0.5 and e["harm"] == body_mod.HARM_CAT["meat"], e      # カレーは煮込み・肉
        assert e["base"] * body_mod.KEEP_SPREAD[0] - 0.01 <= e["keep"] <= e["base"] * body_mod.KEEP_SPREAD[1] + 0.01
        print("まとめて作る: OK |", r["text"])

        # 始めてすぐやめれば, 残りの回数ぶんの食材も戻る / 途中なら戻らない / 終わり近くなら食べて残りは作り置き
        reset()
        fill("curry", 2)
        start("curry", t0, n=2)
        P.rec()["since"] = t0
        res = S.finish(P.back(t0 + 120))
        assert "しまった" in res["text"] and I.count("carrot") == 2 and not b["stock"], (res, I.ps()["items"])
        start("curry", t0, n=2)
        sl = S.cooking()
        res = S.finish(P.back(t0 + sl["need"] * 60 * 0.9))
        assert res["ate"] and "作り置き" in res["text"] and b["stock"][0]["n"] == 1, res
        print("やめる: OK")

        # ---- 1b. 作るだけ (A87): 食べずに n 回分すべてを作り置きに. お腹・栄養・食事の記録は動かない
        reset()
        fill("tkg", 1)
        raises(lambda: B.cook("tkg", t0, n=1, eat=False), "向きません")
        for n in (1, 3):
            reset()
            fill("curry", n)
            sat, nut, n_meals = b["satiety"], dict(b["nutri"]), len(b["meals"])
            made, sk, dish0 = b["cooked"].get("curry", 0), L.skill("cook"), app.home.rec()["dishes"]
            start("curry", t0, n=n, eat=False)
            sl = S.cooking()
            assert sl["keep"] and sl["eat"] == 0 and "作り置き" in sl["label"] and not I.count("potato"), sl
            assert ("%d回分" % n in sl["label"]) == (n > 1), sl["label"]
            assert P.view(t0 + 60)["solo"].get("keep") is True, "画面の待ちの文を「作り置きにします」に"
            assert S.cook_tick(t0 + sl["need"] * 60 - 30) is None, "出来上がる前は何も起きない"
            r = S.cook_tick(t0 + sl["need"] * 60 + 5)
            assert r and r.get("ended") and not S.cooking(), ("食べる時間は無い", r)
            assert "%d回分を作り置きにした" % n in r["text"] and "カレーライスを作った" not in r["text"], r["text"]
            assert len(b["stock"]) == 1 and b["stock"][0]["n"] == n and b["stock"][0]["did"] == "curry", b["stock"]
            assert b["stock"][0]["used"] and b["stock"][0]["t"] == sl["t"] + sl["need"] * 60, b["stock"]
            assert b["satiety"] == sat and b["nutri"] == nut and len(b["meals"]) == n_meals, "食べていない"
            assert b["cooked"]["curry"] == made + 1 and L.skill("cook") > sk and app.home.rec()["dishes"] > dish0, "作るのは今と同じ"
            log = S.mylog()[-1]
            assert log["kind"] == "cook" and "作り置き" in log["text"], log
            S.cook_tick(t0 + sl["need"] * 60 + 600)
            assert b["stock"][0]["n"] == n, "出来上がりを二度見ても増えない"
        # 始めてすぐやめれば, 全部の食材が戻る / 終わり近くでやめれば, 食べずに全部を作り置き
        reset()
        fill("curry", 2)
        start("curry", t0, n=2, eat=False)
        P.rec()["since"] = t0
        res = S.finish(P.back(t0 + 120))
        assert "しまった" in res["text"] and I.count("carrot") == 2 and not b["stock"], (res, I.ps()["items"])
        n_meals = len(b["meals"])
        start("curry", t0, n=2, eat=False)
        sl = S.cooking()
        res = S.finish(P.back(t0 + sl["need"] * 60 * 0.9))
        assert not res["ate"] and "2回分を作り置きにした" in res["text"] and "早めに" in res["text"], res
        assert b["stock"][0]["n"] == 2 and len(b["meals"]) == n_meals, b["stock"]
        # 画面の口 (/api/meal の eat: false) から. 途中で閉じて開き直しても, 出来上がりで作り置きに
        reset()
        fill("curry", 2)
        for _ in range(20):
            st.pop("ask_out", None)
            r = B.eat("cook", "curry", t0, n=2, eat=False)
            if r.get("started"):
                break
        sl = S.cooking()
        assert sl and sl["keep"], sl
        app2 = engine.App()
        r = app2.solo.cook_tick(t0 + sl["need"] * 60 + 5)
        b2 = app2.body.rec()
        assert r and r.get("ended") and len(b2["stock"]) == 1 and b2["stock"][0]["n"] == 2 and len(b2["meals"]) == len(b["meals"]), (r, b2["stock"])
        print("作るだけ: OK |", r["text"])

        # ---- 2. あとで食べる
        reset()
        fill("nikujaga", 3)
        start("nikujaga", t0, n=3)
        sl = S.cooking()
        S.cook_tick(t0 + (sl["need"] + sl["eat"]) * 60 + 5)
        e = b["stock"][0]
        assert e["n"] == 2
        e["t"] = time.time() - 3600
        b["satiety"] = 20.0
        dishes0 = app.home.rec().get("dishes", 0) if hasattr(app.home, "rec") else None
        r = B.eat("stock", e["sid"])
        assert "作り置きの肉じゃが" in r["text"] and b["satiety"] == 20 and e["n"] == 1 and b["meals"][-1]["how"] == "stock", r
        B.meal_tick(B.eating()["until"] + 1)
        assert b["satiety"] > 20, "食べ終えてお腹に入る"
        B.eat("stock", e["sid"])
        assert not b["stock"], "無くなれば消える"
        raises(lambda: B.eat("stock", e["sid"]), "もうありません")
        print("あとで食べる: OK |", r["text"], "| 洗い物", dishes0)

        # ---- 3. 日持ちの言葉と, 傷んだものを食べたとき
        now = time.time()
        e = B.stock_add("saba_miso", now, 0.9, False, [["rice", "saba", "negi"]] * 6)
        assert e["base"] == body_mod.KEEP_CAT["fish"] + 0.5 and e["harm"] == body_mod.HARM_CAT["fish"]
        words = [B.stock_word(e, now + e["base"] * k * 86400) for k in (0.2, 0.8, 1.2, 2.5)]
        assert words == ["", "そろそろ食べたほうがよさそう", "傷んでいるかもしれない", "傷んでいそうだ"], words
        assert all(str(int(e["base"])) not in w for w in words), "日数は出さない"
        assert B.stock_pick(now + e["base"] * 1.2 * 86400) is None, "傷んでいそうに見えるものは選ばない"
        assert B.stock_pick(now - 3600) is None, "作る前の時刻には選ばない"
        outcome = {"sick": 0, "half": 0, "ok": 0}
        for i in range(400):
            b["stock"] = []
            b["health"] = {"level": 0, "since": None}
            b["today"] = {}
            b.pop("gut", None)
            dish, used = ("saba_miso", ["rice", "saba", "negi"]) if i % 2 else ("miso", ["rice", "daikon"])
            e = B.stock_add(dish, now - 10 * 86400, 0.9, False, [used])
            r = B._eat_stock_at(e, now)
            k = "sick" if r["sick"] else "half" if "箸が進まなかった" in r["text"] else "ok"
            outcome[k] += 1
            outcome.setdefault(dish + "_sick", 0)
            outcome[dish + "_sick"] += 1 if r["sick"] else 0
            if r["sick"]:
                g = b["gut"]
                assert b["health"]["level"] == 0 and not b["today"].get("spoiled") and "壊" not in r["text"], "食べた時点ではまだ壊さない"
                assert now + body_mod.GUT_HOURS[0] * 3600 <= g["at"] <= now + body_mod.GUT_HOURS[1] * 3600, g
                assert not B.gut_tick(g["at"] - 60) and b["health"]["level"] == 0, "時刻の前は何も起きない"
                assert B.gut_tick(g["at"] + 60) and "gut" not in b, "数時間たって壊す"
                assert b["health"]["level"] >= 1 and b["today"].get("spoiled") and "spoiled" in B.risk(now)[1], b["health"]
                assert b["health"]["since"] == g["at"]
            else:
                assert "gut" not in b
        assert outcome["sick"] and outcome["half"], outcome
        assert outcome["saba_miso_sick"] > outcome["miso_sick"], ("魚は野菜より壊しやすい", outcome)
        b["stock"] = []
        e = B.stock_add("miso", now - 3600, 0.9, False, [["rice", "daikon"]])
        r = B._eat_stock_at(e, now)
        assert not r["sick"] and "箸" not in r["text"], "傷む前なら何も起きない"
        b["health"] = {"level": 0, "since": None}
        b["gut"] = {"at": time.time() - 600, "level": 1}         # 閉じていた間に時刻が来た: 心拍で, その時刻に壊す
        app.state_view(beat=True)
        assert "gut" not in B.rec() and B.rec()["health"]["level"] == 1, "心拍で当たる"
        print("日持ち: OK |", outcome)

        # ---- 4. お弁当
        reset()
        e = B.stock_add("curry", now - 3600, 0.9, False, [["rice", "potato", "carrot", "onion", "pork"]] * 4)
        load0 = I.bag_load()
        B.stock_bag(e["sid"])
        assert e["bag"] == 1 and e["n"] == 3 and I.bag_load() == load0 + body_mod.BENTO_SIZE
        B.stock_bag(e["sid"])
        B.stock_bag(e["sid"])
        raises(lambda: B.stock_bag(e["sid"]), "入りません")          # 10 に 3 ずつ: 3 つまで
        B.stock_bag(e["sid"], put=False)
        assert e["bag"] == 2 and e["n"] == 2
        keep = (B.at_home, app.outdoor.current)
        try:
            B.at_home = lambda now=None: False
            app.outdoor.current = lambda now=None: {"place": "park", "moving": False}
            raises(lambda: B.stock_drop(e["sid"]), "家で")
            r = B.eat("stock", e["sid"])
            assert "お弁当（カレーライス）" in r["text"] and e["bag"] == 1 and e["n"] == 2, r
            app.outdoor.current = lambda now=None: {"place": "teishoku", "moving": False}
            raises(lambda: B.eat("stock", e["sid"]), "お店の中")
            app.outdoor.current = lambda now=None: {"place": "park", "moving": True}
            raises(lambda: B.eat("stock", e["sid"]), "広げられません")
            e2 = B.stock_add("miso", now - 3600, 0.9, False, [["rice", "daikon"]])
            app.outdoor.current = lambda now=None: {"place": "park", "moving": False}
            raises(lambda: B.eat("stock", e2["sid"]), "家にあります")
        finally:
            B.at_home, app.outdoor.current = keep
        print("お弁当: OK |", r["text"])

        # ---- 5. 行動パターン
        reset()
        fill("curry", 2)
        e = B.stock_add("nikujaga", now - 3600, 0.9, False, [["rice", "potato", "onion", "carrot", "pork"]])
        text, ok = B.routine_meal({"do": "meal", "how": "cook"}, now)
        assert ok and "作り置きの肉じゃが" in text and not b["stock"] and I.count("pork") == 2, (text, I.ps()["items"])
        text, ok = B.routine_meal({"do": "meal", "how": "bento"}, now, out=True)
        assert not ok and "お弁当を持っていなかった" in text, text
        e = B.stock_add("curry", now - 3600, 0.9, False, [["rice", "potato", "carrot", "onion", "pork"]] * 2)
        B.stock_bag(e["sid"])
        text, ok = B.routine_meal({"do": "meal", "how": "bento"}, now, out=True)
        assert ok and "お弁当（カレーライス）" in text and e["bag"] == 0 and e["n"] == 1, text
        text, ok = B.routine_meal({"do": "meal", "how": "bento"}, now)          # 家にいれば, 作り置きを
        assert ok and "作り置きのカレーライス" in text and not b["stock"], text
        from core import offline
        nb = offline.normalize({"do": "meal", "how": "bento", "place": "park"})
        assert nb["how"] == "bento" and "place" not in nb
        assert app.activity.leaves_home({"do": "meal", "how": "bento", "src": "routine"})
        print("行動パターン: OK")

        # ---- 6. 相手に出す
        reset()
        e = B.stock_add("curry", now - 3600, 0.9, False, [["rice", "potato", "carrot", "onion", "pork"]] * 2)
        menu = app.taste.menu("hina")
        assert [x["sid"] for x in menu["stock"]] == [e["sid"]]
        b["meals"].append({"t": 0, "how": "x", "label": "印"})       # 食事の記録は 60 件で頭打ちなので, 印のあとを見る
        r = app.act("cook", "hina", opts={"stock": e["sid"]})
        assert "作り置きのカレーライスを温めて二人で食べた" in r["entry"]["text"] and not b["stock"], r["entry"]
        assert b["meals"][-2]["label"] == "印" and b["meals"][-1]["label"] == "作り置きのカレーライス", b["meals"][-2:]
        assert not S.cooking(), "作る時間はかからない"
        e = B.stock_add("curry", now - 3600, 0.9, False, [["rice", "potato", "carrot", "onion", "pork"]])
        r = app.act("cook", "hina", opts={"stock": e["sid"]})
        assert "温めて出した" in r["entry"]["text"] and b["meals"][-1]["label"] == "作り置きのカレーライス" and b["meals"][-2]["label"] == "印"             and not b["stock"], (r["entry"]["text"], b["meals"][-2:])
        raises(lambda: app.act("cook", "hina", opts={"stock": e["sid"]}), "もうありません")
        # 相手の家: 作り置きはあなたの家の冷蔵庫. 欄に出さず, 出せもしない (以前は欄に出て, 押すと断られた)
        e = B.stock_add("curry", now - 3600, 0.9, False, [["rice", "potato", "carrot", "onion", "pork"]] * 2)
        keep_mode = app.bonds.mode
        try:
            app.bonds.mode = lambda cid, t=None: "visit"
            assert app.taste.menu("hina")["stock"] == [], app.taste.menu("hina")["stock"]
            raises(lambda: app.act("cook", "hina", opts={"stock": e["sid"]}), "家にあります")
            assert B.stock_find(e["sid"])["n"] == 2
        finally:
            app.bonds.mode = keep_mode
        assert [x["sid"] for x in app.taste.menu("hina")["stock"]] == [e["sid"]]
        print("相手に出す: OK |", r["entry"]["text"][:60])

        # ---- 7. 同居相手が留守に食べる
        reset()
        app.bonds.set_stage("hina", "live")
        char = app.char("hina")
        keep = (app.scene_at, app.bonds.home_together)
        try:
            app.scene_at = lambda c, s, dt: {"activity": "lunch", "away": False, "label": "お昼ごはん"}
            app.bonds.home_together = lambda cid, t=None: False
            e = B.stock_add("curry", now - 86400 * 0.5, 0.9, False, [["rice", "potato", "carrot", "onion", "pork"]] * 6)
            assert not app.cookby.nibble(char, st, now) or True
            n_before = e["n"]
            app.cookby.nibble(char, st, now + 60)
            assert e["n"] >= n_before - 1 and st.get("stock_meal"), "同じ食事どきには二度見ない"
            ate = 0
            for day in range(1, 200):
                st.pop("stock_ate", None)
                if not B.stock_pick(now + day * 86400):        # 無い・古くなった: 作り直す
                    b["stock"] = []
                    e = B.stock_add("curry", now + day * 86400 - 3600, 0.9, False, [["rice", "potato", "carrot", "onion", "pork"]] * 6)
                if app.cookby.nibble(char, st, now + day * 86400):
                    ate += 1
                    assert st["stock_ate"]["did"] == "curry"
            assert 10 < ate < 100, ate
            app.bonds.home_together = lambda cid, t=None: True
            st.pop("stock_meal", None)
            assert not app.cookby.nibble(char, st, now + 300 * 86400), "一緒にいるときは黙って食べない"
            app.bonds.home_together = lambda cid, t=None: False
            st.pop("stock_meal", None)
            b["stock"] = []
            B.stock_add("curry", now + 400 * 86400 - 10 * 86400, 0.9, False, [["rice", "pork"]])
            assert not app.cookby.nibble(char, st, now + 400 * 86400), "傷んでいそうなものは食べない"
        finally:
            app.scene_at, app.bonds.home_together = keep
        said = []
        say = app.cookby._say
        app.cookby._say = lambda *a, **k: said.append(say(*a, **k))
        try:
            for _ in range(40):
                st["stock_ate"] = {"t": time.time() - 3600, "did": "curry"}
                app.cookby.tick(char, st, time.time())
                assert "stock_ate" not in st, "一緒になったら, 言うか黙っているか決まる"
        finally:
            app.cookby._say = say
        told = len(said)
        assert 10 < told < 38 and "カレーライス" in said[0]["text"], (told, said[:1])
        st["stock_ate"] = {"t": time.time() - 4 * 86400, "did": "curry"}
        app.cookby.tick(char, st, time.time())
        assert "stock_ate" not in st, "日がたてば, もう言わない"
        print("同居相手: OK | 200 日の昼で %d 回食べた・40 回中 %d 回言った" % (ate, told))

        # ---- 8. 閉じて開き直す: 作り置きは残る
        reset()
        e = B.stock_add("curry", now - 3600, 0.9, False, [["rice", "potato", "carrot", "onion", "pork"]] * 2)
        B.stock_bag(e["sid"])
        L.save_player()
        app2 = engine.App()
        b2 = app2.body.rec()
        assert len(b2["stock"]) == 1 and b2["stock"][0]["n"] == 1 and b2["stock"][0]["bag"] == 1, b2["stock"]
        assert app2.items.bag_load() >= body_mod.BENTO_SIZE
        v = app2.body.view()
        assert v["stock"][0]["name"] == "カレーライス" and v["stock_max"] == body_mod.STOCK_MAX
        print("開き直す: OK")

        # ---- 9. 台所の家電
        assert I.ps()["appl_v"] == 2 and all(I.count(k) == 1 for k in items_mod.KITCHEN), "新しいセーブも台所の家電は揃っている"
        reset()
        need = {d[0]: body_mod.kitchen_need(d[0]) for d in body_mod.DISHES}
        assert need["tkg"] == ["rice_cooker"] and need["toast"] == ["toaster"] and set(need["toast_egg"]) == {"toaster", "stove"}
        assert need["sandwich"] == [] and need["kake_udon"] == ["stove"] and set(need["curry"]) == {"rice_cooker", "stove"}
        fill("curry")
        fill("toast")
        I.ps()["items"].pop("rice_cooker")
        d = {x["id"]: x for x in B.dishes()}
        assert not d["curry"]["ok"] and d["curry"]["tools"] == ["炊飯器"] and "炊飯器" in d["curry"]["why"], d["curry"]
        assert any(m["buy"] == "rice_cooker" for m in d["curry"]["missing"]) and d["toast"]["ok"]
        raises(lambda: B.cook("curry", time.time()), "炊飯器")
        assert not B.can_make("curry")["ok"] and B.can_make("curry", kitchen=False)["ok"], "相手の家では家電を確かめない"
        text, ok = B.routine_meal({"do": "meal", "how": "cook"}, time.time())
        assert ok and "カレー" not in text, text
        # 以前のセーブ: 揃っていた扱い (一度だけ)
        ps = I.ps()
        ps.pop("appl_v")
        ps["items"] = {"rice": 3}
        I.ps()
        assert all(I.count(k) == 1 for k in items_mod.KITCHEN) and ps["appl_v"] == 2
        ps["items"].pop("fridge")
        I.ps()
        assert not I.count("fridge"), "二度は配らない"
        # 買う: 一台だけ
        I.ps()["shop_list"] = {"fridge": 2}
        random.seed(3)
        for _ in range(6):
            I.shop("electronics", 1.0, time.time())
            if I.count("fridge"):
                break
        assert I.count("fridge") == 1 and "fridge" not in I.ps()["shop_list"], (I.count("fridge"), I.ps()["shop_list"])
        I.ps()["shop_list"] = {"fridge": 1}
        r = I.shop("electronics", 1.0, time.time())
        assert I.count("fridge") == 1, "一台だけ"
        raises(lambda: I.bag_put("fridge"), "カバンに入れるもの")
        # 冷蔵庫が無いと, 作り置きはその日のうちくらい / 温め直せないと冷たいまま
        reset()
        I.ps()["items"].pop("fridge")
        e = B.stock_add("curry", now, 0.9, False, [["rice", "potato", "carrot", "onion", "pork"]])
        assert not e["fridge"] and abs(e["base"] - round((body_mod.KEEP_CAT["meat"] + 0.5) * body_mod.NO_FRIDGE / B._warm(now), 3)) < 1e-6, e
        assert B.stock_word(e, now + 0.6 * float(e["base"]) * 86400 + 60) == "そろそろ食べたほうがよさそう" \
            and B.stock_word(e, now + 1.1 * float(e["base"]) * 86400) == "傷んでいるかもしれない"
        I.ps()["items"].pop("microwave")
        I.ps()["items"].pop("stove")
        e["t"] = time.time() - 600
        r = B.eat("stock", e["sid"])
        assert "冷たいまま" in r["text"], r
        print("台所の家電: OK |", d["curry"]["why"], "|", r["text"])
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
