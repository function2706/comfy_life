"""ご飯を作ってあげる (S55 = A54 段 1 + A66) と, レシピの目安の時間 (A73) の確認 (一時データ, 画像生成なし).
- 好み: キャラ id・性格から毎回同じ. キャラごとに違う. 好物 2・苦手 0〜2 (重ならない). 味付けは濃さ・辛さの 2 軸
- 献立の欄: 二人ぶんの食材が無いと作れない. 欄の「作れる」と, 実際に作り始められるかが一致する (画面で押せる = できる)
- 流れ: 献立を選ぶ → 二人ぶん取り出す → 出来上がったら, あなたも食べる (食事の記録・お腹) + 相手の受け止め
  食材は二人ぶんだけ減る (「ご飯を作る」の食材を二重には使わない). 手をつける前にやめれば食材は戻る
- 手ごたえ: 好物・味付けが合うほど上がる. 辛いのが苦手な人に辛めは下がる. 同じ献立が続くと鈍る
- 受け止め: 同じ手ごたえでも性格・関係・状態で分かれる. 「まずい → 嬉しい」「おいしい → 喜ばない」がそれぞれ起きる.
  どの性格も一方向に固定されない (総当たり: 性格 × 段階 × 手ごたえ)
- 知る: 好みは最初は見えない. 食べてもらう・「何が好き？」で分かっていく. 聞くのは一日に一度
- 相手の家: 台所を借りられなければ作れない (食材も減らない). 借りられれば作れる
- 時間 (A73): 献立の欄にレシピの目安 (献立のふだんの分). 実際の分は前後し, 腕前が低いほど散らばりが大きくのびやすい

    python tools/test_taste.py
"""
import os
import random
import shutil
import statistics
import sys
import tempfile
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import body as body_mod, engine, store, taste as taste_mod  # noqa: E402
from core.items import KITCHEN  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(55)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.items.ps()["items"].update({k: 1 for k in KITCHEN})      # 台所の家電を揃えてから (新しいセーブはガスコンロだけ)
        app.save_settings({"auto_generate": False})
        B, L, I, S, P, T = app.body, app.life, app.items, app.solo, app.presence, app.taste
        L.player_state()["money"] = 100000
        st = app.state("hina")
        char = app.chars["hina"]
        st["override"] = {"activity": "relax", "label": "くつろぎ", "location": "リビング", "until": 9e12}
        app.set_params({"mood": 70, "sleepiness": 0, "energy": 80, "satiety": 30, "affection": 60, "trust": 60})
        b = B.rec()

        def fill(did, n=1):
            for slot in next(d for d in body_mod.DISHES if d[0] == did)[2]:
                I.add(slot[0] if isinstance(slot, tuple) else slot, n)

        def reset():
            if P.rec().get("mode") != "none":
                P.back()
            I.ps()["items"] = {k: 1 for k in KITCHEN}
            st["cooldowns"] = {}

        # ---- 1. 好み: 毎回同じ・キャラごとに違う
        p1, p2 = taste_mod.prefs(char), taste_mod.prefs(char)
        assert p1 == p2, "毎回同じに決まる"
        assert len(p1["fav"]) == 2 and len(p1["ng"]) <= 2 and not set(p1["fav"]) & set(p1["ng"]), p1
        pids = list(app.personas)    # 分布を見るので人数を多めに (28 人だと, 種しだいで片側がいないことがあった)
        others = [taste_mod.prefs({"id": "c%d" % i, "persona_id": pids[i % len(pids)]}) for i in range(300)]
        assert len({tuple(o["fav"]) for o in others}) > len(others) // 2, "キャラごとに好物が違う"
        assert any(o["kara"] < -0.5 for o in others) and any(o["kara"] > 0.5 for o in others), "辛いのが苦手な人も好きな人もいる"
        print("好み (ひな): 好物 %s・苦手 %s・濃さ %.2f・辛さ %.2f" % (p1["fav"], p1["ng"], p1["koi"], p1["kara"]))

        # ---- 2. 献立の欄: 二人ぶん要る. 欄の「作れる」= 作り始められる
        reset()
        fill("oyakodon", 1)
        m = next(d for d in T.menu("hina")["dishes"] if d["id"] == "oyakodon")
        assert not m["ok"] and "足りない" in m["why"], m
        try:
            app.act("cook", "hina", opts={"dish": "oyakodon"})
            raise AssertionError("一人ぶんでは作れない")
        except ValueError as e:
            assert "足りない" in str(e), e
        mismatch = 0
        for _ in range(40):
            reset()
            for did in random.sample([d[0] for d in body_mod.DISHES], 3):
                fill(did, random.choice((1, 2)))
            did = random.choice(body_mod.DISHES)[0]
            ok = next(d for d in T.menu("hina")["dishes"] if d["id"] == did)["ok"]
            try:
                app.act("cook", "hina", opts={"dish": did})
                can = True
            except ValueError:
                can = False
            mismatch += ok != can
        assert not mismatch, "欄の「作れる」と実際が食い違う: %d" % mismatch
        print("献立の欄と実際: 40 回とも一致")

        # ---- 3. 流れ: 二人ぶん減る → 出来上がり → あなたも食べる + 受け止め
        reset()
        fill("oyakodon", 3)
        before = dict(I.visible())
        meals0 = len(b["meals"])
        b["satiety"] = 20.0
        sat0 = st["params"]["satiety"]
        r = app.act("cook", "hina", opts={"dish": "oyakodon", "koi": "1", "kara": "-1"})
        sl = S.cooking()
        assert sl and sl["for"] == "hina" and sl["dish"] == "oyakodon" and sl["koi"] == 1 and sl["kara"] == -1, sl
        after = I.visible()
        assert all(before[i] - after.get(i, 0) == 2 for i in ("rice", "chicken", "eggs")), (before, after)
        one, two = B.cook_minutes("oyakodon", rand=False), B.cook_minutes("oyakodon", two=True, rand=False)
        assert two > one * 1.15 and sl["need"] >= two * 0.5, ("二人ぶんは少しのびる (見込み同士で比べる. 実際は散らばり 0.7〜1.8 倍)", one, two, sl["need"])
        r = S.cook_tick(sl["t"] + sl["need"] * 60 + 5)
        e = r["act"]["entry"]
        assert e["action"] == "cook" and "二人で食べた" in e["text"], e
        fl = st.get("fill") or []
        assert len(fl) == 1 and fl[0]["until"] == B.eating()["until"], ("相手のお腹は, あなたの食事中に合わせて少しずつ", fl)
        B.meal_tick(sl["t"] + sl["need"] * 60 + 4 * 3600)      # あなたのお腹は食べている間に入る
        app._step(char, st, datetime.fromtimestamp(sl["t"] + sl["need"] * 60 + 4 * 3600), 300 / 3600.0)      # 相手の分も
        assert not st["fill"] and len(b["meals"]) == meals0 + 1 and b["satiety"] > 20 and st["params"]["satiety"] > sat0, "あなたも相手も食べた"
        assert I.visible() == after, "出来上がりで食材を二重に使わない"
        print("作ってあげた:", e["text"].replace("\n", " "))
        # 手をつける前にやめれば, 二人ぶんの食材が戻る
        reset()
        fill("oyakodon", 2)
        app.act("cook", "hina", opts={"dish": "oyakodon"})
        sl = S.cooking()
        r = app.come_back()
        assert "食材はしまった" in r["solo"]["text"] and I.count("rice") == 2, r

        # ---- 4. 手ごたえ: 好物・味付け・辛さ・飽き
        now = time.time()
        st["taste"] = {}

        def avg(meal, n=300):
            return statistics.mean(T.flavor(char, st, meal, now)[0] for _ in range(n))
        fav, other = p1["fav"][0], next(d[0] for d in body_mod.DISHES if d[0] not in p1["fav"] + p1["ng"] and d[3] > 0)
        koi = taste_mod._word(p1["koi"])
        assert avg({"did": fav, "koi": koi}) > avg({"did": other, "koi": koi}) + 0.2, "好物は手ごたえが上がる"
        assert avg({"did": other, "koi": koi}) > avg({"did": other, "koi": -koi or 1}) - 0.0, "味付けが合うほうが上がる"
        hot = {"id": "x", "persona_id": "teinei"}
        while taste_mod.prefs(hot)["kara"] > -0.5:
            hot["id"] += "x"
        hp = taste_mod.prefs(hot)
        a0 = statistics.mean(T.flavor(hot, st, {"did": other, "kara": 0}, now)[0] for _ in range(300))
        a1 = statistics.mean(T.flavor(hot, st, {"did": other, "kara": 1}, now)[0] for _ in range(300))
        assert a1 < a0 - 0.2, ("辛いのが苦手な人に辛めは下がる", a0, a1, hp["kara"])
        q_hi = avg({"did": other, "koi": koi, "q": 1.15})
        q_lo = avg({"did": other, "koi": koi, "q": 0.6, "fail": True})
        assert q_hi > q_lo + 0.5, "出来ばえで揺れる"
        fresh = avg({"did": other, "koi": koi})
        st["taste"] = {"served": [{"t": now - 3600, "did": other}, {"t": now - 86400, "did": other}]}
        assert avg({"did": other, "koi": koi}) < fresh - 0.2, "同じ献立が続くと鈍る"
        st["taste"] = {}
        print("手ごたえ: 好物 %.2f / ふつう %.2f / 辛めが苦手 %.2f→%.2f / 上手 %.2f・失敗 %.2f" %
              (avg({"did": fav, "koi": koi}), fresh, a0, a1, q_hi, q_lo))

        # ---- 5. 受け止め: 性格 × 段階 × 手ごたえ の総当たり (どれも一方向に固定されない)
        keep_stage = app.bonds.stage
        dist = {}
        try:
            for pid in app.personas:
                c = {"id": "t_" + pid, "persona_id": pid, "name": pid}
                for stage in ("contact", "visit", "live"):
                    app.bonds.stage = lambda cid, s=stage: s
                    for level in ("good", "ok", "bad"):
                        cnt = {}
                        for i in range(120):
                            pm = {"affection": random.uniform(20, 90), "mood": random.uniform(25, 85),
                                  "satiety": random.uniform(10, 95), "energy": random.uniform(15, 90), "health": 90}
                            k = T.reception(c, {"params": pm}, level, {"served_before": i % 3 > 0}, now)
                            cnt[k] = cnt.get(k, 0) + 1
                        dist[(pid, stage, level)] = cnt
        finally:
            app.bonds.stage = keep_stage
        for (pid, stage, level), cnt in dist.items():
            assert max(cnt.values()) < 120, ("一方向に固定されている", pid, stage, level, cnt)
        good_flat = sum(c.get("flat", 0) for (_, _, lv), c in dist.items() if lv == "good")
        bad_touch = sum(c.get("touched", 0) for (_, _, lv), c in dist.items() if lv == "bad")
        bad_scorn = {pid: sum(c.get("scorn", 0) for (p, _, lv), c in dist.items() if p == pid and lv == "bad") for pid in app.personas}
        assert good_flat > 0 and bad_touch > 0, "おいしい → 喜ばない・まずい → 嬉しい がそれぞれ起きる"
        assert bad_scorn["kedakai"] > bad_scorn["teinei"], "高慢な性格ほど低く取りやすい"
        tot = {}
        for (_, _, lv), c in dist.items():
            for k, v in c.items():
                tot.setdefault(lv, {}).setdefault(k, 0)
                tot[lv][k] += v
        out = os.path.join(tmp, "dist.txt")
        with open(out, "w", encoding="utf-8") as f:
            for key, cnt in sorted(dist.items()):
                f.write("%s %s %s %s\n" % (key + (cnt,)))
        print("受け止めの分布 (全性格・全段階):", {lv: dict(sorted(c.items())) for lv, c in tot.items()})
        print("まずいときに低く取る (120×3 回中): 気高き令嬢 %d・はにかみ屋 %d" % (bad_scorn["kedakai"], bad_scorn["teinei"]))

        # ---- 6. 知る: 最初は空. 食べてもらう・聞くで分かる. 聞くのは一日に一度
        st["taste"] = {}
        assert T.hints(char, st) == [] and not any(d["fav"] or d["ng"] for d in T.menu("hina")["dishes"]), "最初は見えない"
        learned = 0
        for _ in range(8):
            st["taste"]["asked"] = 0
            T.ask("hina")
            k = T.known(st)
            learned = len(k["fav"]) + len(k["ng"]) + len(k["genre"]) + (k.get("koi") is not None) + (k.get("kara") is not None)
        assert learned >= 2, ("聞けば分かっていく", T.known(st))
        try:
            T.ask("hina")
            raise AssertionError("続けては聞けない")
        except ValueError:
            pass
        k = T.known(st)
        assert set(k["fav"]) <= set(p1["fav"]) and set(k["ng"]) <= set(p1["ng"]), "分かるのは本当の好み"
        print("聞いて分かったこと:", T.hints(char, st), "好物", k["fav"])
        # 食べてもらって好物だと分かる (喜んだとき)
        st["taste"] = {}
        found = 0
        for _ in range(30):
            st["taste"] = {}
            st["params"]["satiety"] = 30.0
            r = T.serve(char, st, {"did": fav, "koi": koi, "kara": taste_mod._word(p1["kara"]), "q": 1.1}, time.time())
            found += fav in T.known(st)["fav"]
        assert found >= 8, found
        print("好物を食べて好物だと分かった: %d / 30" % found)

        # ---- 7. 相手の家: 台所を借りられなければ作れない
        reset()
        fill("oyakodon", 2)
        keep_mode, keep_borrow = app.bonds.mode, T.borrow
        try:
            app.bonds.mode = lambda cid, t=None: "visit"
            T.borrow = lambda cid, now=None: (False, {"action": "_borrow", "text": "「台所は、ちょっと……」"})
            r = app.act("cook", "hina", opts={"dish": "oyakodon"})
            assert r.get("refused") and not S.cooking() and I.count("rice") == 2, r
            T.borrow = lambda cid, now=None: (True, {"action": "_borrow", "text": "「どうぞ」"})
            try:
                app.act("cook", "hina")
                raise AssertionError("相手の家では献立を選んで作る")
            except ValueError:
                pass
            app.act("cook", "hina", opts={"dish": "oyakodon"})
            assert S.cooking() and I.count("rice") == 0
        finally:
            app.bonds.mode, T.borrow = keep_mode, keep_borrow
        reset()
        # 貸してくれるかは慣れしだい (必ずではない)
        keep_fam = app.athome.fam
        rates = {}
        try:
            for fam in (0.0, 1.0):
                app.athome.fam = lambda cid, st=None, now=None, f=fam: (f, 3)
                rates[fam] = sum(T.borrow("hina")[0] for _ in range(200))
        finally:
            app.athome.fam = keep_fam
        assert rates[1.0] > rates[0.0] + 30 and rates[1.0] < 200, rates
        print("台所を貸してくれた (200 回中): 慣れなし %d・慣れている %d" % (rates[0.0], rates[1.0]))

        # ---- 8. 時間 (A73): 目安はレシピの値. 腕前が低いほど散らばりが大きくのびやすい
        d = next(x for x in B.dishes() if x["id"] == "curry")
        assert d["base"] == next(x for x in body_mod.DISHES if x[0] == "curry")[5]
        b["cooked"]["curry"] = 5
        spread = {}
        for sk in (5.0, 95.0):
            L.player_state()["skills"]["cook"] = sk
            exp = B.cook_minutes("curry", rand=False)
            xs = [B.cook_minutes("curry") / exp for _ in range(600)]
            spread[sk] = (statistics.pstdev(xs), statistics.mean([B.cook_minutes("curry") for _ in range(300)]))
        assert spread[5.0][0] > spread[95.0][0] * 1.8, spread
        assert spread[5.0][1] > spread[95.0][1], spread
        print("実際の分 (カレー・目安 %d分): 腕前 5 平均 %.0f分 (ぶれ %.2f)・腕前 95 平均 %.0f分 (ぶれ %.2f)" %
              (d["base"], spread[5.0][1], spread[5.0][0], spread[95.0][1], spread[95.0][0]))
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
