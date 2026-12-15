"""あなたの食事と栄養の確認 (一時データ, 画像生成なし).
- お腹は時間で減る (寝ている間はゆっくり). 栄養 (主食・たんぱく質・野菜) は数日分の蓄えで, 食べたものの中身で戻る
- 自炊: 食材 (1 個 = 何回分か) を使う. 料理スキルで作れる献立が増える. 食材がなければ作れない. 家でだけ
- 外食・買って食べる: いる行き先のメニュー (営業時間つき). 値段と栄養は店しだい. 家計簿の記録にも残る
- 外食の行き先に出かけて食べずに帰ると, 帰る前に何か食べる
- 行動パターンの食事: 自炊 (食材がなければ買い置き, それも無ければ食べない)・外食 (閉まっていれば食べない)・買って食べる
- お腹がすいていると体力が戻りにくい

    python tools/test_food.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store  # noqa: E402
from core.items import KITCHEN  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.items.ps()["items"].update({k: 1 for k in KITCHEN})      # 台所の家電を揃えてから (新しいセーブはガスコンロだけ)
        app.save_settings({"auto_generate": False})
        B, L, I = app.body, app.life, app.items
        now = time.time()
        app.presence.rec()["beat"] = app.presence.rec()["input"] = now

        # ---- 1. お腹と栄養は時間で減る (寝ている間はゆっくり)
        b = B.rec()
        b["satiety"], b["nutri"] = 80.0, {"staple": 60.0, "protein": 60.0, "veg": 60.0}
        B.step(now, 5.0, "here")
        awake = 80.0 - b["satiety"]
        b["satiety"] = 80.0
        B.step(now, 5.0, "sleep")
        asleep = 80.0 - b["satiety"]
        assert awake > 2 * asleep > 0 and b["nutri"]["veg"] < 60, (awake, asleep)
        b["satiety"] = 5.0
        assert B.stamina_mult() < 1.0 and "ぺこぺこ" in B.view()["hunger"]

        # ---- 2. 自炊: 食材がなければ作れない. 買えば回数ぶん. スキルで献立が増える
        assert not any(d["ok"] for d in B.dishes()), "食材なしで作れる"
        try:
            B.cook("rice")
            raise AssertionError("食材なしで作れた")
        except ValueError:
            pass
        from core import body as body_mod, items as items_mod

        def fill(did, n=1):
            """その献立の枠ごとに, 候補の先頭の食材を n 回分足す."""
            for slot in next(d for d in body_mod.DISHES if d[0] == did)[2]:
                I.add(slot[0] if isinstance(slot, tuple) else slot, n)
        for i in items_mod.FOODS:
            I.add(i, 2)
        # 献立は料理スキルで足切りしない (作り方は調べられる). 食材があればどれも作れる. 難しさは目安として出る
        L.player_state()["skills"]["cook"] = 10.0
        ds = {d["id"]: d for d in B.dishes()}
        assert len(ds) >= 30 and all(d["ok"] for d in ds.values()), [d["id"] for d in ds.values() if not d["ok"]]
        assert set(d["genre"] for d in ds.values()) == set(body_mod.GENRE_LABEL), ds
        assert "初めて" in ds["curry"]["hint"] and "難しそう" in ds["nabe"]["hint"] and "難しそう" not in ds["rice"]["hint"], ds
        # どの献立も, 枠ごとの候補の先頭だけで作れる (候補の書き方の確かめ)
        for d in body_mod.DISHES:
            I.ps()["items"] = {k: 1 for k in KITCHEN}
            fill(d[0])
            assert next(x for x in B.dishes() if x["id"] == d[0])["ok"], d[0]
        # 足りない食材: 何が足りないかと, 買うものリストに入れる品 (候補のうち 1 回分が安いもの)
        I.ps()["items"] = {k: 1 for k in KITCHEN}
        fill("curry")
        I.add("onion", -1)
        I.add("pork", -1)
        c = next(x for x in B.dishes() if x["id"] == "curry")
        assert not c["ok"] and "玉ねぎ" in c["why"] and {m["buy"] for m in c["missing"]} == {"onion", "chicken"}, c
        assert any("のどれか" in m["label"] for m in c["missing"]), c
        # 代えのきく枠: 豚肉が無くても牛肉で作れる. 使った食材だけ減る
        I.add("onion", 1)
        I.add("beef", 1)
        assert next(x for x in B.dishes() if x["id"] == "curry")["ok"]
        B.cook_at("curry", time.time())
        B.meal_tick(time.time() + 4 * 3600)
        assert I.count("beef") == 0 and I.count("rice") == 0 and I.count("onion") == 0, I.ps()["items"]
        # 腕前が足りないほど崩れやすい (栄養の入り方が落ちる). 調べながら作ったことが書かれる
        def trial(skill, did, n=60):
            got = []
            for _ in range(n):
                L.player_state()["skills"]["cook"] = skill
                b["cooked"] = {}
                b["fam"] = {}
                b["fam_seen"] = {}
                b["nutri"] = {k: 20.0 for k in b["nutri"]}
                b["satiety"] = 20.0
                fill(did)
                r = B.cook_at(did, time.time())
                B.meal_tick(time.time() + 4 * 3600)          # 食べ終えて, お腹・栄養に入る
                got.append((sum(b["nutri"].values()) - 60.0, r["text"]))
            return got
        low, high = trial(5, "nabe"), trial(70, "nabe")
        avg = lambda xs: sum(x for x, _ in xs) / len(xs)
        assert avg(low) < avg(high) * 0.85, (avg(low), avg(high))
        assert sum("いまいち" in t or "焦がして" in t for _, t in low) > sum("いまいち" in t or "焦がして" in t for _, t in high)
        assert all("調べながら" in t for _, t in low)
        # 栄養の入り方は, 以前 (野菜炒め = 主食・たんぱく質・野菜 1 回分ずつで 13 × 3) から大きく変わらない
        mid = avg(trial(40, "stirfry"))
        assert 30 < mid < 60, mid
        # 作るたびに作り慣れていく (重みがたまる形. S95). 慣れると崩れにくい
        L.player_state()["skills"]["cook"] = 50.0
        b["cooked"] = {}
        b["fam"] = {}
        b["fam_seen"] = {}
        texts = []
        def cooked(did):
            """作り始めて, 時間を進めて出来上がらせる (S74). 出来上がりの文を返す.
            食べたあとは食事中 (core/body.py の meal_begin). お腹・栄養は食べ終えたときに入るので, 食べ終えるまで進める."""
            B.meal_tick(time.time() + 4 * 3600)
            B.cook(did)
            r = app.solo.cook_tick(time.time() + 4 * 3600)
            assert r and r.get("ended") and not app.solo.cooking(), r
            B.meal_tick(time.time() + 4 * 3600)
            return r["text"]
        for _ in range(6):
            fill("curry")
            texts.append(cooked("curry"))
            if next(d for d in B.dishes() if d["id"] == "curry")["familiar"]:
                break
        assert "調べながら" in texts[0] and "調べながら" not in texts[1] and any("作り慣れてきた" in t for t in texts), texts
        assert next(d for d in B.dishes() if d["id"] == "curry")["familiar"]
        assert B._skill_for("curry") > B._skill_for("stirfry"), "作り慣れた献立のほうが腕前が出る"
        # 自動で作るとき (行動パターン) は, 作り慣れたもの・腕前に合ったものを選ぶ
        b["nutri"] = {"staple": 30.0, "protein": 30.0, "veg": 30.0}
        I.ps()["items"] = {k: 1 for k in KITCHEN}
        fill("curry")
        pick = B.best_dish([d for d in B.dishes() if d["ok"]])
        assert pick["id"] == "curry", pick
        # 以前のセーブ: 食事の記録から, 作った回数を数える
        b.pop("cooked")
        b.pop("fam_v", None)
        b.pop("fam", None)
        b.pop("fam_seen", None)
        b["meals"] = [{"t": 1, "how": "cook", "label": "焼き魚の定食"}] * 4 + [{"t": 2, "how": "out", "label": "カレーライス"}]
        assert B.rec()["cooked"] == {"teishoku": 4}, B.rec()["cooked"]
        L.player_state()["skills"]["cook"] = 45.0
        I.ps()["items"] = {k: 1 for k in KITCHEN}
        I.add("rice", 10)
        I.add("saba", 2)
        I.add("spinach", 2)
        n0 = dict(b["nutri"])
        r = cooked("teishoku")
        assert b["satiety"] > 50 and all(b["nutri"][k] > n0[k] for k in n0), (r, b)
        assert I.count("rice") == 9 and I.count("saba") == 1 and I.count("spinach") == 1
        # 遡及 (S71): 以前の食材 (野菜・肉と魚・卵と豆腐) は, 回数を保って品ごとに配り直す. 二度は当たらない
        ps = I.ps()
        ps["items"] = dict({"rice": 40, "veggies": 8, "meat_fish": 6, "eggs_tofu": 32, "detergent": 2}, **{k: 1 for k in KITCHEN})
        ps["bag"] = {"eggs_tofu": 3}
        ps["shop_list"] = {"veggies": 2, "novel": 1}
        ps["stock"] = {"eggs_tofu": 4}
        ps = I.ps()
        old = set(items_mod.OLD_FOODS)
        assert not any(o in pool for pool in (ps["items"], ps["bag"], ps["shop_list"], ps["stock"]) for o in old), ps
        it = ps["items"]
        assert sum(it.get(i, 0) for i in items_mod.OLD_FOODS["veggies"]) == 8 and it["cabbage"] == 2 and it["negi"] == it["potato"] == 1, it
        assert it["pork"] == it["chicken"] == it["salmon"] == 2 and it["eggs"] == it["tofu"] == 16 and it["rice"] == 40, it
        assert ps["bag"] == {"eggs": 2, "tofu": 1} and ps["shop_list"] == {"cabbage": 2, "novel": 1} and ps["stock"] == {"eggs": 4}, ps
        snap = repr(sorted(it.items()))
        assert repr(sorted(I.ps()["items"].items())) == snap
        assert sum(1 for d in B.dishes() if d["ok"]) >= 15 and next(d for d in B.dishes() if d["id"] == "nabe")["ok"], "配り直した食材で, よく作る献立 (鍋など) が作れる"
        print("自炊:", r, "| 腕前が足りない鍋 %.1f / 足りる鍋 %.1f" % (avg(low), avg(high)))

        # ---- 3. 外食: 行き先のメニュー. 払ったお金は家計簿の元の記録にも
        assert not B.eating(), "自炊のあとは食べ終えるまで進めてある (食事中になることは test_cook_time / test_mealhold で確かめる)"
        app.solo.start("out", place="ramen")
        m = B.view()["menu"]
        assert m and m[0]["name"] == "ラーメン", m
        money0 = L.player_state()["money"]
        r = B.eat("out", "tanmen")
        assert L.player_state()["money"] == money0, "店に入った瞬間に払っている"
        t = time.time()                          # 店に入るまで待つ → 注文 (選ばなければ おまかせ) → 出てくる → 食べる (S75)
        while app.dine.rec():
            t = max(t + 60, (app.dine.rec().get("next") or t) + 1)
            app.dine.tick(t)
        assert L.player_state()["money"] < money0 and any(x["c"] == "eatout" for x in app.kakeibo.rec()["raw"])
        print("外食:", r["text"])
        app.presence.rec()["since"] -= 1800
        res = app.come_back()["solo"]
        assert "食事をした" in res["text"], res
        # 食べに行って食べずに帰ると, 帰る前に何か食べる
        b["satiety"] = 10.0
        app.solo.start("out", place="family")
        app.presence.rec()["since"] -= 1800
        res = app.come_back()["solo"]
        assert "ドリア" in res["text"] and b["satiety"] > 30, res
        assert not B.eating(), "店にいた間に食べ終えている: 帰ってから食事中にしない"
        # 閉まっている店では食べられない
        assert B.menu("teishoku", time.mktime((2026, 10, 18, 12, 0, 0, 0, 0, -1))) == [], "日曜は休み"

        # ---- 4. 行動パターンの食事
        from core import offline
        I.ps()["items"] = {k: 1 for k in KITCHEN}
        days = {k: [{"at": "00:00", "do": "rest"}, {"at": "08:00", "do": "meal", "how": "cook"},
                    {"at": "12:00", "do": "meal", "how": "buy", "place": "convenience"}, {"at": "13:00", "do": "rest"}]
                for k in offline.DAY_KEYS}
        app.save_settings({"offline": {"enabled": True, "days": days}})
        t1 = time.time()
        rep = app.offline.simulate(t1 - 30 * 3600, t1)
        meals = [x for x in rep["timeline"] if x["do"] == "meal"]
        assert meals and any("食材がなくて" in x["text"] for x in meals), [x["text"] for x in meals]
        assert any("お弁当" in x["text"] or "おにぎり" in x["text"] or "サラダ" in x["text"] or "サンドイッチ" in x["text"] for x in meals), \
            [x["text"] for x in meals]
        print("行動パターン:", [x["label"] + ": " + x["text"] for x in meals][:3])
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
