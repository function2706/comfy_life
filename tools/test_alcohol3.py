"""お酒 段3 (S95 = A80 段3. core/alcohol.py・topics・taste・cookby・dine・body).

話題 (お酒タグ・乗り方は好き度・20歳未満は気まずい) / ペアリング (見立てが観測で c に寄る・σ は状態で変わる・
泥酔では数えない・空腹の偏り・画面の言葉は見立てから・効き目は c で・飲まない相手と20歳未満で下がる・
相手の満腹と酔いで弱まる・教わる・外食で勧める・閉じて開き直しても観測が二重に入らない) /
作り慣れ (状態で w が変わる・泥酔では身につかない・遡及は一度だけで言葉が変わらない・F=0/1 で以前と同じ値).
効くべき所と効いてはいけない所の両側. 一時データで. 見込み 30 秒ほど.

    python tools/test_alcohol3.py
"""
import math
import os
import random as _random
import shutil
import sys
import tempfile
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import alcohol as alc, engine, store  # noqa: E402


def main():
    tmp = tempfile.mkdtemp()
    try:
        store.DATA = tmp
        app = engine.App()
        cid = app.settings["active_character"]
        char, st = app.chars[cid], app.state(cid)
        char["age"] = 28
        st["sake"] = {"tol": "normal", "like": "like", "habit": "same", "fav": "sake", "stop": 90,
                      "stress_drink": False}
        now = datetime(2026, 12, 15, 20, 0).timestamp()
        ps = app.life.player_state()
        ps["skills"] = dict(ps.get("skills") or {}, cook=50)
        body = app.body
        b = body.rec()
        b["satiety"] = 50

        # ---- ペアリング: 見立ては空から・観測で c に寄る
        assert alc.pair_rec(app) == {}, "見立ての遡及はしない (空から)"
        assert alc.pair_word(app, "wa", "sake") == "よく分からない"
        assert alc.pair_word(app, "wa", "nonalcohol") == "", "相性の無い種類に言葉は出さない"
        _random.seed(7)
        alc.random.seed(7)
        for _ in range(60):
            alc.observe_pair(app, "wa", "sake", now)
        rec = alc.pair_rec(app)["wa|sake"]
        assert abs(rec["m"] - alc.PAIR_C["wa"]["sake"]) < 0.15, rec
        assert alc.pair_word(app, "wa", "sake") == "合う気がする"
        # 画面の言葉は見立てから (c からではない): 見立てを逆に置けば言葉も逆になる
        alc.pair_rec(app)["yo|wine"] = {"m": -0.6, "w": 10.0}
        assert alc.PAIR_C["yo"]["wine"] > 0 and alc.pair_word(app, "yo", "wine") == "いまいちな気がする"
        alc.pair_rec(app)["yo|wine"] = {"m": 0.0, "w": 10.0}
        assert alc.pair_word(app, "yo", "wine") == "悪くない"

        # ---- σ: スキルと状態で変わる・泥酔では数えない・空腹の偏り・満腹で鈍る
        ps["drink"] = {"g": 0.0, "t": now, "peak": 0.0, "peak_day": ""}
        b["satiety"] = 50
        s0 = alc.pair_sigma(app, now)
        assert abs(s0 - 0.5 * (1.3 - 0.8 * 0.5)) < 1e-9, s0
        ps["skills"]["cook"] = 100
        assert alc.pair_sigma(app, now) < s0, "スキルが高いほど σ は小さい"
        ps["skills"]["cook"] = 0
        assert alc.pair_sigma(app, now) > s0, "スキルが低いほど σ は大きい"
        ps["skills"]["cook"] = 50
        alc.add_player(app, 14, now)                       # ほろ酔い (段階1)
        assert alc.player_stage(app, now) == 1
        assert abs(alc.pair_sigma(app, now) - s0 * 1.2) < 1e-9
        alc.add_player(app, 30, now)                       # 酔っている (段階2)
        assert alc.player_stage(app, now) == 2
        assert abs(alc.pair_sigma(app, now) - s0 * 2.0) < 1e-9
        alc.add_player(app, 60, now)                       # 泥酔以上
        assert alc.player_stage(app, now) >= 3
        assert alc.pair_sigma(app, now) is None
        before = dict(alc.pair_rec(app).get("chu|beer") or {})
        assert alc.observe_pair(app, "chu", "beer", now) is None, "泥酔では数えない"
        assert (alc.pair_rec(app).get("chu|beer") or {}) == before
        ps["drink"] = {"g": 0.0, "t": now, "peak": 0.0, "peak_day": ""}
        b["satiety"] = 10                                  # 空腹: 偏り +0.2
        assert body.state_factor(now)["pair_bias"] == 0.2
        alc.random.seed(3)
        ms = []
        for _ in range(80):
            alc.pair_rec(app).pop("men|beer", None)
            ms.append(alc.observe_pair(app, "men", "beer", now)["m"])
        assert sum(ms) / len(ms) > alc.PAIR_C["men"]["beer"] + 0.08, "空腹だと観測が上に偏る"
        b["satiety"] = 90                                  # 満腹: σ ×1.3
        assert abs(alc.pair_sigma(app, now) - s0 * 1.3) < 1e-9
        assert body.state_factor(now)["pair_bias"] == 0.0
        b["satiety"] = 50

        # ---- 効き目: 本当の c × 出し方 (見立てではない)・飲まない/20歳未満で下がる・満腹と酔いで弱まる
        alc.pair_rec(app)["wa|sake"] = {"m": -0.9, "w": 0.0}   # 見立ては外れていても
        st["drink"] = {"g": 0.0, "t": now, "peak": 0.0, "peak_day": ""}
        st["params"]["satiety"] = 50
        term = alc.pair_term(app, char, st, "wa", "sake", now, her_satiety=50)
        assert term > 0.3, ("効き目は c で決まる", term)
        assert alc.pair_term(app, char, st, "yo", "sake", now, her_satiety=50) < 0, "合わない組み合わせは下がる"
        assert alc.pair_term(app, char, st, "wa", "nonalcohol", now) == 0.0, "ノンアルは項なし"
        full = alc.pair_term(app, char, st, "wa", "sake", now, her_satiety=90)
        assert abs(full - term * 0.5) < 1e-9, "相手が満腹なら半分"
        alc.add_her(app, char, st, 45, now)                # 酔っている (段階2)
        assert alc.her_stage(app, char, st, now) == 2
        assert abs(alc.pair_term(app, char, st, "wa", "sake", now, her_satiety=50) - term * 0.5) < 1e-9
        alc.add_her(app, char, st, 60, now)                # 泥酔
        assert alc.her_stage(app, char, st, now) >= 3
        assert alc.pair_term(app, char, st, "wa", "sake", now, her_satiety=50) == 0.0, "泥酔なら 0"
        st["drink"] = {"g": 0.0, "t": now, "peak": 0.0, "peak_day": ""}
        st["sake"]["like"] = "no"
        assert alc.pair_term(app, char, st, "wa", "sake", now) < 0, "飲まない相手に添えると下がる"
        st["sake"]["like"] = "like"
        char["age"] = 19
        assert alc.pair_term(app, char, st, "wa", "sake", now) < 0, "20歳未満に添えると下がる"
        char["age"] = 28
        # 出し方: 確かさとスキルで上がる
        alc.pair_rec(app)["wa|sake"] = {"m": 0.8, "w": 20.0}
        assert alc.pair_serve_factor(app, "wa", "sake") > 0.4 + 0.3 * 0.5

        # ---- 教わる: 好きな人ほど σ が小さい・飲まない人は教えない
        alc.random.seed(11)
        taught = [alc.teach_pair(app, char, st, "wa", now) for _ in range(40)]
        assert any(taught), "酒好きは教えることがある"
        st["sake"]["like"] = "no"
        assert alc.teach_pair(app, char, st, "wa", now) is None
        st["sake"]["like"] = "like"
        char["age"] = 19
        assert alc.teach_pair(app, char, st, "wa", now) is None, "20歳未満は教えない"
        char["age"] = 28
        st["drink"] = {"g": 120.0, "t": now, "peak": 0.0, "peak_day": ""}
        assert alc.teach_pair(app, char, st, "wa", now) is None, "泥酔では教えない"
        st["drink"] = {"g": 0.0, "t": now, "peak": 0.0, "peak_day": ""}

        # ---- 話題: 初めての種類・一人で晩酌・乗り方は好き度
        ps.pop("drink_kinds", None)
        alc.note_player_drink(app, "wine", now, alone=False)
        texts = [x["text"] for x in app.topics.all(now)]
        assert any("初めてワインを飲んだ話" == t for t in texts), texts
        alc.note_player_drink(app, "wine", now + 60, alone=True)
        texts = [x["text"] for x in app.topics.all(now + 60)]
        assert any(t == "一人で晩酌した話" for t in texts), texts
        x = next(x for x in app.topics.all(now) if "alcohol" in x["tags"])
        for like, lo, hi in (("like", 0.5, 0.9), ("social", -0.1, 0.1), ("no", -0.9, -0.5)):
            st["sake"]["like"] = like
            scores = [app.topics.judge(char, st, dict(x, told={}), now)[1]["taste"] for _ in range(3)]
            assert all(lo <= s <= hi for s in scores), (like, scores)
        st["sake"]["like"] = "like"
        char["age"] = 19
        assert app.topics.judge(char, st, dict(x, told={}), now)[1]["taste"] == -0.5, "20歳未満は気まずい"
        assert app.topics.alcohol_line(char, st, x)
        char["age"] = 28
        assert app.topics.alcohol_line(char, st, x)

        # ---- 手ごたえのペア項: 実際に添えられないときは効かない
        import core.taste as taste_mod
        calls = []
        real_pair_term = alc.pair_term
        alc.pair_term = lambda *a, **k: calls.append(1) or 0.5
        try:
            while app.items.count("sake_bottle") > 0:
                app.items.add("sake_bottle", -1)
            app.taste.flavor(char, st, {"did": "teishoku", "drink": "sake"}, now)
            assert not calls, "在庫が無ければペア項は効かない"
            app.items.home_add("sake_bottle", 1)
            app.taste.flavor(char, st, {"did": "teishoku", "drink": "sake"}, now)
            assert calls, "在庫があればペア項が効く"
        finally:
            alc.pair_term = real_pair_term

        # ---- 一人の食事とお酒: 観測が 1 回だけ入る (閉じて開き直しても二重に入らない)
        alc.pair_rec(app).pop("wa|beer", None)
        b["meals"] = [{"t": now, "how": "cook", "label": "ご飯と味噌汁", "where": "", "price": 0}]
        app.items.home_add("beer", 3)
        ps["drink"] = {"g": 0.0, "t": now, "peak": 0.0, "peak_day": ""}
        body.drink_item("beer", now)
        w1 = alc.pair_rec(app)["wa|beer"]["w"]
        assert w1 > 0
        body.drink_item("beer", now + 60)
        assert alc.pair_rec(app)["wa|beer"]["w"] == w1, "同じ食事で何杯飲んでも観測は 1 つ"
        app.life.save_player()
        app2 = engine.App()                                # 開き直す
        assert alc.pair_rec(app2)["wa|beer"]["w"] == w1, "開き直しても観測は増えない"

        # ---- 外食で勧める: 受ける/断る・二度は勧められない
        app.presence.rec()["dine"] = {"place": "izakaya", "with": cid, "stage": "order", "t0": now, "t": now,
                                      "next": now + 600, "wait": 0, "me": None,
                                      "her": {"id": "yakitori", "name": "焼き鳥の盛り合わせ", "price": 900,
                                              "nutri": {}, "full": 35, "genre": "wa", "serve": 10},
                                      "plan": None, "her_eff": {}, "aname": "", "ledger": "eatout"}
        d = app.dine.rec()
        assert d["stage"] == "order" and d.get("her"), d
        st["sake"]["like"] = "no"
        r = app.dine.recommend("beer", now)
        assert r["ok"] is False, "飲まない人は受けない"
        try:
            app.dine.recommend("sake", now)
            raise AssertionError("二度は勧められない")
        except ValueError:
            pass
        st["sake"]["like"] = "like"
        # ノンアルの勧めは飲まない人でも受けられる
        d["rec_done"] = False
        st["sake"]["like"] = "no"
        r = app.dine.recommend("nonalcohol", now)
        assert r["ok"] is True, "ノンアルなら受けられる"
        st["sake"]["like"] = "like"

        # ---- 作り慣れ: 遡及は一度だけ・言葉が変わらない
        b2 = body.rec()
        b2.pop("fam_v", None)
        b2["cooked"] = {"curry": 3, "oyakodon": 1}
        b2.pop("fam", None)
        b2.pop("fam_seen", None)
        body.rec()
        assert b2["fam"]["curry"] == 2.25 and b2["fam"]["oyakodon"] == 0.75
        assert body.fam_F("curry") >= 0.75 and body.fam_word("curry") == "作り慣れた"
        assert 0 < body.fam_F("oyakodon") < 0.75 and body.fam_word("oyakodon") == "何度か作った"
        fam_before = dict(b2["fam"])
        body.rec()
        body.rec()
        assert b2["fam"] == fam_before, "遡及は一度だけ (二重に移さない)"
        # F=0 / F=1 で以前と同じ値
        b2["fam"] = {}
        b2["fam_seen"] = dict(b2["cooked"])
        ps["drink"] = {"g": 0.0, "t": now, "peak": 0.0, "peak_day": ""}
        ps["skills"]["cook"] = 50
        assert abs(body._skill_for("curry") - (50 - 8)) < 1e-9, body._skill_for("curry")
        b2["fam"] = {"curry": 100.0}
        assert abs(body._skill_for("curry") - (50 + 12)) < 1e-6
        assert body.fam_word("rice") == "作り慣れた" and body.fam_F("rice") == 1.0, "基本の献立は初めから F=1"
        # 時間ののび: F=0 で +3割ぶん、F=1 でなし (見込みの比)
        b2["fam"] = {}
        t_first = body.cook_minutes("curry", rand=False)
        b2["fam"] = {"curry": 100.0}
        t_fam = body.cook_minutes("curry", rand=False)
        assert t_first > t_fam
        # 状態で w が変わる・泥酔では身につかない
        import core.body as body_mod
        real_uniform = body_mod.random.uniform
        body_mod.random.uniform = lambda a, b_: 1.0
        try:
            for grams, want in ((0, 0.75), (14, 0.6), (45, 0.3)):
                b2["fam"] = {}
                b2["cooked"] = {}
                b2["fam_seen"] = {}
                b2["satiety"] = 50
                b2["health"]["level"] = 0
                ps["stamina"] = 100
                ps["drink"] = {"g": float(grams), "t": now, "peak": 0.0, "peak_day": ""}
                app.items.home_add("rice", 5)
                app.items.home_add("potato", 5)
                app.items.home_add("carrot", 5)
                app.items.home_add("onion", 5)
                app.items.home_add("mince", 5)
                body.cook_at("curry", now, eat=False)
                got = b2["fam"].get("curry", 0)
                assert abs(got - want) < 0.01, (grams, got, want)
            b2["fam"] = {}
            b2["cooked"] = {}
            b2["fam_seen"] = {}
            ps["drink"] = {"g": 120.0, "t": now, "peak": 0.0, "peak_day": ""}
            assert alc.player_stage(app, now) >= 3
            body.cook_at("curry", now, eat=False)
            assert not b2["fam"].get("curry"), "泥酔では身につかない"
            assert b2["cooked"]["curry"] == 1, "回数の記録は残る"
        finally:
            body_mod.random.uniform = real_uniform
        print("ok")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
