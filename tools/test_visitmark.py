"""来客の跡 (A68. core/visitmark.py): あなたの家に別の人が来た跡に, あとから来た人・同居相手が気づく (一時データ, 画像生成なし).

確かめること:
1. 見つける見込み: 前の来客から 0 / 1 / 3 / 7 日 × 来た人の几帳面さ 高 / 低 × 掃除した / しない で, 日・几帳面さ・掃除で下がる.
   泊まり・お風呂・料理で濃くなる. 見る人の目ざとさ (neat・嫉妬・自覚) で上がる.
2. 記録: bonds.start(guest) で開き, end で閉じる (泊まったか). 二人で出かけて戻れば同じ来訪の続き. 開き直し (App の作り直し) で残る.
3. 自分の跡には反応しない. 一人一度だけ (二度目のくじは引かない).
4. 受け止めの分かれ: 付き合っている → 信頼が下がる (嫉妬) / 片思い寄り → 寂しさが増え信頼は動かない (焦り) / 自覚なし → 値は動かない.
   誰か分からなければ名前なし (その人への好意は動かない).
5. 伝えてあった (お伺い) ×0.5 / 伝えていない ×1.5 / 「招く」と伝えて泊まらせた ×2 を, その来訪の日で照らす.
6. 黙って抱えた跡は, あとで「話そう」の理由 trace になる (一度だけ).
7. 同居: 同居相手が家にいるところへ招く・招いている最中に帰ってくる → 鉢合わせ (一度だけ). 出ている間の跡は, 家にいる時刻に気づく.
   寝ている同居相手は鉢合わせない.

重さ: App を 2 回作る + セーブの書き込み数十回. 数十秒.

    python tools/test_visitmark.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store  # noqa: E402
from core import visitmark as vm_mod  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)
D = 86400.0


def main():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("来客の跡")
        B, V = app.bonds, app.visitmark
        A = "hina"
        X = app.new_character("みお")["id"]
        Y = app.new_character("さき")["id"]
        ha, sa = app.char(A), app.state(A)
        for c in (A, X, Y):
            B.set_stage(c, "visit")
        app.set_params({"affection": 80, "trust": 60, "mood": 60, "loneliness": 20}, A)
        now = time.time()

        # 性格の値は差し替えて確かめる (neat・jealousy)
        tr0 = app.traits
        over = {}
        app.traits = lambda ch: dict(tr0(ch), **over.get(ch.get("id"), {}))

        # ---- 1. 見込み: 日・几帳面さ・掃除で下がる / 泊まり・お風呂・料理で濃い
        def visit(cid, neat, h=3, stay=False, cook=False, bath=False, t1=now):
            over[cid] = {"neat": neat}
            v = {"cid": cid, "t0": t1 - h * 3600, "t1": None, "stay": stay, "cook": cook, "bath": bath, "s": 0.0, "lk": [], "live": None}
            V._close(v, t1)
            return v

        rows = {}
        for neat in (6, -6):
            for cleaned in (False, True):
                v = visit(X, neat)
                if cleaned:
                    v["s"] *= __import__("math").exp(-100 / vm_mod.WIPE)
                rows[(neat, cleaned)] = [round(V.chance(ha, v, now + d * D), 3) for d in (0, 1, 3, 7)]
                r = rows[(neat, cleaned)]
                assert all(r[i] > r[i + 1] for i in range(3)), ("日がたつほど下がる", neat, cleaned, r)
                print("  neat=%+d 掃除%s %s" % (neat, "した" if cleaned else "なし", r))
        for cleaned in (False, True):
            for i in range(4):
                assert rows[(6, cleaned)][i] < rows[(-6, cleaned)][i], "きちんとした人ほど残しにくい"
        for neat in (6, -6):
            for i in range(4):
                assert rows[(neat, True)][i] < rows[(neat, False)][i], "掃除すると薄れる"
        assert rows[(-6, False)][3] < 0.1, ("7 日たてば, ほぼ見つからない", rows[(-6, False)])
        plain, stay = visit(X, 0), visit(X, 0, stay=True, bath=True, cook=True)
        assert V.chance(ha, stay, now) > V.chance(ha, plain, now) + 0.2, "泊まり・お風呂・料理で濃い"
        over[A] = {"neat": 6, "jealousy": 1.6}
        sharp = V.chance(ha, plain, now)
        over[A] = {"neat": -6, "jealousy": 0.6}
        dull = V.chance(ha, plain, now)
        assert sharp > dull, ("目ざとい人ほど見つける", sharp, dull)
        over.pop(A)
        print("  見る人: 目ざとい %.2f / 気にしない %.2f" % (sharp, dull))

        # ---- 2. 記録: start / end / 出かけて戻る / 開き直し
        over[X] = {"neat": -6}
        t = now
        B.start(X, "guest", t)
        vs = V.rec()
        assert len(vs) == 1 and vs[0]["cid"] == X and vs[0]["t1"] is None, vs
        B.with_rec()["stay"] = True
        B.go_out(X, t + 3600)                       # 二人で外へ: いったん閉じる
        assert vs[0]["t1"] and vs[0]["stay"], vs
        B.start(X, "guest", t + 2 * 3600)          # 戻った: 同じ来訪の続き
        assert len(V.rec()) == 1 and V.rec()[0]["t1"] is None, V.rec()
        B.end(go_home=False)
        v = V.rec()[0]
        assert v["t1"] and v["stay"] and v["s"] > 1.0, v
        app2 = engine.App()                          # 開き直し: 記録が残る
        assert (app2.home.rec().get("visits") or [{}])[0].get("cid") == X, "開き直しても残る"

        # ---- 3. 自分の跡には反応しない / 一人一度だけ
        sx = app.state(X)
        assert V.look(app.char(X), sx, t + 3 * 3600) is None and X not in V.rec()[0]["lk"], "自分の跡には反応しない"
        app.circle.aware = lambda ch, st: ch["id"] == A
        vm_mod.FIND, find0 = 50.0, vm_mod.FIND
        V.look(ha, sa, t + 4 * 3600)
        assert A in V.rec()[0]["lk"], "見た人を覚える"
        p1 = dict(sa["params"])
        assert V.look(ha, sa, t + 5 * 3600) is None and sa["params"] == p1, "二度目のくじは引かない"

        # ---- 4. 受け止めの分かれ
        def fresh(cid=X, stay=False):
            app.home.rec()["visits"] = []
            v = visit(cid, -6, stay=stay, t1=t)
            app.home.rec()["visits"].append(v)
            sa["params"].update({"mood": 60, "trust": 60, "affection": 80, "loneliness": 20})
            sa["jealous"], sa["rview"] = {}, {}
            sa.pop("vm_q", None)
            return v

        app.relations.setdefault(A, {})[X] = {"knows": True, "kind": "友達", "affinity": 50}
        lover_aw, crush_aw = (lambda c: 1.0 if c == A else 0.0), (lambda c: 0.5 if c == A else 0.0)
        aw0 = B.aware_w
        res = {}
        for name, aw in (("lover", lover_aw), ("crush", crush_aw), ("none", lambda c: 0.0)):
            B.aware_w = aw
            app.circle.aware = (lambda ch, st: ch["id"] == A) if name == "lover" else (lambda ch, st: False)
            dt_, dl = 0.0, 0.0
            for i in range(30):
                fresh()
                vm_mod.ID_BASE = 1.0                # 誰か分かる
                V.look(ha, sa, t + 3600 + i)
                dt_ += sa["params"]["trust"] - 60
                dl += sa["params"]["loneliness"] - 20
            res[name] = (round(dt_ / 30, 2), round(dl / 30, 2))
        print("  受け止め (信頼, 寂しさ): %s" % res)
        assert res["lover"][0] < -1, ("付き合っていれば信頼が下がる", res)
        assert res["crush"][0] == 0 and res["crush"][1] > 0.5, ("片思い寄りは焦り (寂しさ)", res)
        assert res["none"] == (0.0, 0.0), ("自覚が無ければ値は動かない", res)
        # 誰か分からない: その人への好意は動かない
        B.aware_w = lover_aw
        app.circle.aware = lambda ch, st: ch["id"] == A
        app.relations[A][X] = {"knows": False, "kind": "", "affinity": 50}
        vm_mod.ID_BASE = 0.25
        fresh()
        V.look(ha, sa, t + 3600)
        assert app.relation(A, X)["affinity"] == 50 and sa["params"]["trust"] < 60, "名前なしで効く"
        assert X not in sa["jealous"], "誰か分からなければ, その人のことにはしない"

        # ---- 5. 伝えてあった / 伝えていない / 嘘 を, その来訪で照らす
        app.relations[A][X] = {"knows": True, "kind": "友達", "affinity": 50}
        got = []
        j0 = app.rivalview.judge

        def spy(*a, **k):
            r = j0(*a, **k)
            got.append(r[0])
            return r
        app.rivalview.judge = spy
        vm_mod.ID_BASE = 1.0
        from core import rivalview as rv_c          # 隠していた・嘘の重さには中身を掛ける (A115. この来訪の一緒にいた記録は無いので長さは 1)
        cf = lambda lv: (rv_c.BASE[lv] / rv_c.BASE[rv_c.MEAL]) ** rv_c.CONTENT_EXP
        for told, stay, want in ((None, False, rv_c.K_HID * cf(rv_c.HOME)), ("home", False, 0.5), ("home", True, rv_c.K_LIE * cf(rv_c.STAY))):
            fresh(stay=stay)
            sa["told_plan"] = {X: [{"t": t - 4 * 3600, "what": told}]} if told else {}
            got.clear()
            V.look(ha, sa, t + 3600)
            assert got and abs(got[0] - want) < 1e-6, ("伝えてあったかの掛け目", told, stay, got, want)
        app.rivalview.judge = j0
        sa["told_plan"] = {}

        # ---- 6. 黙って抱えた跡は, あとで聞く (一度だけ)
        say0, find0 = vm_mod.SAY_P, vm_mod.FIND
        vm_mod.SAY_P = -5
        vm_mod.FIND = 50.0          # 見つけるのは確実に (ここで確かめるのは黙って抱えるほう. 見つける見込みは 1. で)
        for i in range(30):         # 口に出す見込みには下限 0.15 がある (SAY_P を下げても 0 にならない): 抱えるまで引き直す
            fresh()
            if V.look(ha, sa, t + 3600) is None:
                break
        assert sa.get("vm_q"), "黙って抱える"
        vm_mod.FIND = find0
        cf = app.circle.confide(ha, sa, t + 2 * 3600)
        assert cf and cf[0] == "trace" and cf[1], cf
        assert app.circle.confide(ha, sa, t + 3 * 3600) is None, "一度だけ"
        fresh()
        V.look(ha, sa, t)
        assert app.circle.confide(ha, sa, t + 6 * D) is None, "日がたてば聞かない"
        vm_mod.SAY_P = 5
        fresh()
        assert V.look(ha, sa, t + 3600), "口に出す"
        vm_mod.SAY_P = say0

        # ---- 7. 同居: 鉢合わせ / 出ている間の跡 / 寝ていれば鉢合わせない
        app.home.rec()["visits"] = []
        B.set_stage(A, "live")
        assert V._at_home(A, t) in (True, False)      # 本物の判定が動く (下では差し替える)
        at = {"v": True}
        V._at_home = lambda cid, tt: at["v"]
        sa["jealous"] = {}
        B.start(Y, "guest", t + 10 * 3600)          # 同居相手が家にいるところへ招いた
        assert V.rec()[-1]["live"] == A and Y in sa["jealous"], "家にいれば鉢合わせ"
        n = len(sa["jealous"])
        V.tick(ha, sa, t + 10.5 * 3600)
        assert V.rec()[-1]["live"] == A and len(V.rec()) == 1, "鉢合わせは一度だけ"
        B.end(go_home=False)
        at["v"] = False                              # 出ている (or 寝ている) 間に招いた
        B.start(X, "guest", t + 20 * 3600)
        assert V.rec()[-1]["live"] is None, "いなければ鉢合わせない"
        at["v"] = True
        V.tick(ha, sa, t + 20.5 * 3600)              # 招いている最中に帰ってきた
        assert V.rec()[-1]["live"] == A, "帰ってきたら鉢合わせ"
        B.end(go_home=False)
        at["v"] = False
        B.start(X, "guest", t + 40 * 3600)
        B.end(go_home=False)
        last = V.rec()[-1]
        assert last["live"] is None and A not in last["lk"]
        at["v"] = True
        V.tick(ha, sa, t + 42 * 3600)                 # 帰ってきた: 出ている間の跡のくじ
        assert A in V.rec()[-1]["lk"], "家にいる時刻に跡のくじを引く"
        vm_mod.FIND = find0
        B.aware_w = aw0
        print("OK test_visitmark")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
