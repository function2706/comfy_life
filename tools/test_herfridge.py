"""相手の家の冷蔵庫 (S99 = A89. core/cookby.py の fridge ほか) の確認 (一時データ, 画像生成なし).

確かめること:
1. ふだん (fridge_plan): キャラごとに毎回同じ. 置く品の数・買い出しの間隔はキャラで散らばる (自炊の度合いが高いほど品が多く
   間隔が短い傾向だが, 決め打ちではない).
2. 中身: 初めて使うときに作り, 同じ日のうちは増えない (何度読んでも同じ). セーブして App を作り直しても同じ.
   日が進むと相手が自分で使って減り, 買い出しの日に「いつもの分」まで戻る. 長く空けても (60 日) すぐ終わり, 中身はいつもの品だけ.
3. 相手が作る (cookby.pick "hers" / ask): 冷蔵庫に二人ぶんある献立だけを選び, 作り始めると冷蔵庫が二人ぶん減る.
   あなたの食材は減らない. 冷蔵庫が空なら「材料がない」で断り (減らない), 「何か作ろうか？」の条件 (can_offer) も立たない.
   その日のうちに空にしたら, 同じ日は作れないまま.
4. あなたが作る (taste.menu → act cook): 欄の「作れる」と作り始められるかが一致. カバン (持ち物) を先に使い, 足りない枠だけ
   冷蔵庫から. 冷蔵庫の物を使う献立には印 (fridge). 手をつける前にやめれば, カバンの物はカバンへ・冷蔵庫の物は冷蔵庫へ戻る.
5. 受け止め (fridge_said): 冷蔵庫の物を使ったとき, 気にしない / 少し気にする の両方が, 同じ人でも状態しだいで出る.
   世話焼き・慣れ・好意が高いほど気にしにくい (一方向に固定しない).

重さ: App を 2 回作る + 数百回の判定 (セーブの書き込みは少ない). 20 秒ほどの見込み.

    python tools/test_herfridge.py
"""
import os
import random
import shutil
import statistics
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import body as body_mod, cookby as CB, engine, store  # noqa: E402
from core.items import FOODS, KITCHEN  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)
D = 86400.0


def main():
    random.seed(99)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.items.ps()["items"].update({k: 1 for k in KITCHEN})
        app.save_settings({"auto_generate": False})
        I, K, S, P, T = app.items, app.cookby, app.solo, app.presence, app.taste
        app.life.player_state()["money"] = 100000
        cid = "hina"
        char, st = app.chars[cid], app.state(cid)
        st["override"] = {"activity": "relax", "label": "くつろぎ", "location": "リビング", "until": 9e12}
        app.set_params({"mood": 70, "sleepiness": 0, "energy": 80, "satiety": 30, "affection": 60, "trust": 60})
        now = time.time()

        # ---- 1. ふだん
        tr = app.traits(char)
        assert CB.fridge_plan(char, tr) == CB.fridge_plan(char, tr), "毎回同じ"
        pids = list(app.personas)
        plans = []
        for i in range(200):
            c = {"id": "c%d" % i, "persona_id": pids[i % len(pids)]}
            t2 = app.personas[c["persona_id"]].get("traits", {})
            plans.append((CB.home_level(c, t2), CB.fridge_plan(c, t2)))
        kinds = [len(p["usual"]) for _, p in plans]
        every = [p["every"] for _, p in plans]
        assert min(kinds) <= 4 and max(kinds) >= 11, (min(kinds), max(kinds))
        assert min(every) <= 3 and max(every) >= 7, (min(every), max(every))
        hi = [len(p["usual"]) for h, p in plans if h >= 0.6]
        lo = [len(p["usual"]) for h, p in plans if h <= 0.35]
        assert hi and lo and statistics.mean(hi) > statistics.mean(lo) + 3, (hi, lo)
        assert all(n == FOODS[i][2] for _, p in plans for i, n in p["usual"].items())
        print("ふだん: 品の数 %d〜%d・間隔 %d〜%d 日 (自炊する人 平均 %.1f 品 / しない人 %.1f 品)"
              % (min(kinds), max(kinds), min(every), max(every), statistics.mean(hi), statistics.mean(lo)))

        # ---- 2. 中身: 同じ日は同じ. 作り直しても同じ. 日で減り, 買い出しで戻る. 長く空けても
        plan = CB.fridge_plan(char, tr)
        f1 = dict(K.fridge(char, st, now))
        assert set(f1) <= set(plan["usual"]) and f1, f1
        for _ in range(5):
            assert K.fridge(char, st, now) == f1, "同じ日のうちは変わらない"
        app.save_state(cid)
        app2 = engine.App()
        assert app2.cookby.fridge(app2.chars[cid], app2.state(cid), now) == f1, "作り直しても同じ"
        f = st["fridge"]
        f["items"], f["shop"] = dict(plan["usual"]), int(f["day"])
        tot0 = sum(f["items"].values())
        K.fridge(char, st, now + D)
        assert sum(f["items"].values()) <= tot0, "相手が自分で使って減る (増えない)"
        shop_day = int(f["shop"]) + plan["every"]
        f["items"] = {}
        K.fridge(char, st, now + (plan["every"] + 1) * D)
        assert int(f["shop"]) == shop_day and sum(f["items"].values()) > 0, (f, shop_day)
        assert all(f["items"].get(i, 0) <= n for i, n in plan["usual"].items()) and set(f["items"]) <= set(plan["usual"])
        t0 = time.perf_counter()
        K.fridge(char, st, now + 90 * D)
        assert time.perf_counter() - t0 < 0.5 and set(f["items"]) <= set(plan["usual"]), f
        print("中身: 同じ日は同じ・作り直しても同じ・減って買い出しで戻る・長く空けても OK (いつもの %d 品・%d 日ごと)"
              % (len(plan["usual"]), plan["every"]))

        # ---- 3. 相手が作る
        def full():
            st["fridge"] = {"day": int(f["day"]), "shop": int(f["day"]), "items": {i: FOODS[i][2] * 2 for i in FOODS}}

        def fr_total():
            return sum(st["fridge"]["items"].values())

        keep_mode = app.bonds.mode
        try:
            app.bonds.mode = lambda c, t=None: "visit"
            assert K.place(cid) == "hers"
            I.ps()["items"] = {k: 1 for k in KITCHEN}
            I.ps()["items"]["rice"] = 5
            mine0 = dict(I.ps()["items"])
            st["fridge"]["items"] = {}
            assert K.pick(char, st, "hers") is None and not K.can_offer(char, st, time.time())
            r = K.ask(cid, invited=True)
            assert r.get("refused") and not K.cooking(st), r
            assert "材料" in app.log(cid)[-1]["text"]
            full()
            for _ in range(30):
                did = K.pick(char, st, "hers")
                assert did and app.body.can_make(did, st["fridge"]["items"], 2, kitchen=False)["ok"], did
            assert K.can_offer(char, st, time.time())
            n0 = fr_total()
            r = K.ask(cid, invited=True)
            cb = st["cook_by"]
            need = len(next(d for d in body_mod.DISHES if d[0] == cb["did"])[2])
            assert cb["src"] == "hers" and fr_total() == n0 - 2 * need, (n0, fr_total(), cb)
            assert I.ps()["items"] == mine0, "あなたの食材は減らない"
            st.pop("cook_by", None)
            # 空にしたら, その日は戻らない
            st["fridge"]["items"] = {"eggs": 1}
            assert K.pick(char, st, "hers") is None and K.fridge(char, st) == {"eggs": 1}
            print("相手が作る: 冷蔵庫から二人ぶん減る・あなたの食材は減らない・空なら断る")

            # ---- 4. あなたが作る
            full()
            st["fridge"]["items"] = {"chicken": 4, "onion": 3, "eggs": 5}      # 親子丼の残り (お米は無い)
            I.ps()["items"] = {k: 1 for k in KITCHEN}
            I.ps()["items"]["rice"] = 2
            keep_borrow, keep_said = T.borrow, K.fridge_said
            said = []
            T.borrow = lambda c, now=None: (True, {"action": "_borrow", "text": "「どうぞ」"})
            K.fridge_said = lambda ch, s, t: said.append(t)
            try:
                menu = {d["id"]: d for d in T.menu(cid)["dishes"]}
                oy = menu["oyakodon"]
                assert oy["ok"] and oy["fridge"], oy
                for did, d in menu.items():
                    can = app.body.can_make(did, K.her_have(char, st), 2, kitchen=False)["ok"]
                    assert d["ok"] == can, did
                    if d["ok"] and not d["fridge"]:
                        assert app.body.can_make(did, I.visible(), 2, kitchen=False)["ok"], did
                ng = next(did for did, d in menu.items() if not d["ok"])
                try:
                    app.act("cook", cid, opts={"dish": ng})
                    raise AssertionError("欄で作れないものは作れない")
                except ValueError:
                    pass
                f0 = dict(st["fridge"]["items"])
                app.act("cook", cid, opts={"dish": "oyakodon"})
                sl = S.cooking()
                assert sl and I.count("rice") == 0, "カバンのお米を先に使う"
                assert st["fridge"]["items"].get("chicken", 0) == f0["chicken"] - 2 and st["fridge"]["items"].get("onion", 0) == f0["onion"] - 2
                assert sorted(sl["fridge"]) == ["chicken", "chicken", "eggs", "eggs", "onion", "onion"], sl
                assert said, "冷蔵庫の物を使ったら, 受け止めを見る"
                # 手をつける前にやめる: カバンの物はカバン, 冷蔵庫の物は冷蔵庫へ
                app.come_back()
                assert I.count("rice") == 2 and st["fridge"]["items"] == f0, (I.count("rice"), st["fridge"]["items"], f0)
                # カバンだけで足りるなら冷蔵庫は減らない
                said.clear()
                for slot in next(d for d in body_mod.DISHES if d[0] == "oyakodon")[2]:
                    I.add(slot[0] if isinstance(slot, tuple) else slot, 2)
                m2 = next(d for d in T.menu(cid)["dishes"] if d["id"] == "oyakodon")
                assert m2["ok"] and not m2["fridge"], m2
                app.act("cook", cid, opts={"dish": "oyakodon"})
                assert st["fridge"]["items"] == f0 and not said and not S.cooking().get("fridge")
                app.come_back()
            finally:
                T.borrow, K.fridge_said = keep_borrow, keep_said
            print("あなたが作る: 欄 = 作れる・カバンが先・冷蔵庫の印・やめたら元の所へ")

            # ---- 5. 受け止め
            keep_fam = app.athome.fam
            tr0 = app.traits
            out = {}
            try:
                for name, carer, fam, aff in (("世話焼き・慣れ", 0.9, 1.0, 75), ("そっけない・初めて", 0.0, 0.0, 40)):
                    app.traits = lambda ch, c=carer: dict(tr0(ch), carer=c, pride=0.0)
                    app.athome.fam = lambda c, s=None, n=None, v=fam: (v, 3)
                    got = {"ok": 0, "mind": 0, "quiet": 0}
                    for _ in range(300):
                        st["params"].update(affection=aff, mood=60)
                        n_log = len(app.log(cid))
                        e = K.fridge_said(char, st, time.time())
                        got["quiet" if e is None else "ok" if e["action"] == "_cookby_fridge_ok" else "mind"] += 1
                        assert (e is None) == (len(app.log(cid)) == n_log)
                    out[name] = got
            finally:
                app.athome.fam, app.traits = keep_fam, tr0
            a, b = out["世話焼き・慣れ"], out["そっけない・初めて"]
            assert a["mind"] > 0 and b["ok"] + b["quiet"] > 0, out
            assert a["mind"] < b["mind"] - 60, out
            print("受け止め (300 回): %s" % out)
        finally:
            app.bonds.mode = keep_mode
        print("OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
