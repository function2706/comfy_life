"""嫉妬の作り直し 段 2 (A75. core/rivalview.py): 間柄の見立て・事前のお伺い (中身で吟味)・伝えてあった / 隠していた / 嘘 の掛け目
(一時データ, 画像生成なし).
- 📱 で伝えるのは, 画面と同じサーバーの /api/chat/send を通す (以前は誰と・何をしにを落として「誰と会うのかを選んでください」で必ず断られていた)

    python tools/test_rivalview.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402
from core import engine, store  # noqa: E402
from core import rivalview as rv_mod  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(11)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        server.APP = app
        app.save_settings({"auto_generate": False})
        app.create_world("見立て")
        B, R = app.bonds, app.rivalview
        A = "hina"
        X = app.new_character("みお")["id"]
        hina, sa, sx = app.char(A), app.state(A), app.state(X)
        B.set_stage(A, "visit")
        B.set_stage(X, "visit")
        app.set_params({"affection": 80, "trust": 60, "mood": 60}, A)
        app.set_params({"affection": 80, "trust": 60}, X)
        aware0 = app.circle.aware
        x_aware = {"v": False}
        app.circle.aware = lambda ch, st: True if ch["id"] == A else x_aware["v"]
        now = time.time()

        # ---- 1. お伺いの受け止め: 中身 5 種 × 嫉妬しやすさ × 見立て (友達 / 恋愛). 用事 ≦ 食事 ≦ 遊び ≦ 家 ≦ 泊まり
        jl0 = B.jealousy
        p0 = dict(sa["params"])

        def avg_drop(what, j, view, n=400):
            B.jealousy = lambda ch: j
            tot, keys = 0.0, {}
            rr = random.Random(hash((what, j, view)) & 0xffff)
            for i in range(n):
                random.seed(rr.random())
                sa["params"].update(p0)
                sa["rview"] = {X: {"v": view, "t": now, "src": "seen"}}
                sa["told_asks"] = []
                k, _ = R.tell(hina, sa, X, what, now + i)
                keys[k] = keys.get(k, 0) + 1
                tot += p0["mood"] - sa["params"]["mood"]
            return tot / n, keys

        table = {}
        for j in (0.6, 1.6):
            for view in ("friend", "romance"):
                row = [avg_drop(w, j, view) for w, _ in rv_mod.LEVELS]
                table[(j, view)] = row
                ds = [round(d, 2) for d, _ in row]
                assert all(ds[i] <= ds[i + 1] + 0.15 for i in range(4)), ("中身の順に重い", j, view, ds)
                assert ds[0] < 0.6, ("用事はほぼ気にしない", j, view, ds)
                print("  j=%.1f %-7s %s" % (j, view, ds))
        for i in range(5):
            assert table[(0.6, "friend")][i][0] <= table[(1.6, "friend")][i][0] + 0.1, "嫉妬しやすいほど重い"
            assert table[(1.6, "friend")][i][0] <= table[(1.6, "romance")][i][0] + 0.1, "恋愛と見ている相手ほど重い"
        ks = table[(1.6, "romance")][4][1]
        assert ks.get("upset", 0) and ks.get("ok", 0), ("同じ中身でも分かれる (その場で / 黙って / 気にしない)", ks)
        B.jealousy = jl0
        sa["params"].update(p0)
        # 自覚も好意も無ければ, ただの近況 (付き合っていなくても好感度 55 以上なら軽く気にする: A82. tools/test_love.py)
        app.circle.aware = lambda ch, st: False
        sa["params"]["affection"] = 50
        sa["told_asks"] = []
        for i in range(50):
            k, ex = R.tell(hina, sa, X, "stay", now)
            assert k == "ok", k
        assert sa["params"]["mood"] == p0["mood"], "自覚がなければ効き目なし"
        sa["params"]["affection"] = p0["affection"]
        app.circle.aware = lambda ch, st: True if ch["id"] == A else x_aware["v"]
        # 頻繁すぎる伺いには腹を立てる
        sa["rview"] = {X: {"v": "friend", "t": now, "src": "told"}}
        ann = 0
        for i in range(200):
            sa["told_asks"] = [now - 3600 * h for h in (1, 2, 3, 4, 5)]
            ann += R.tell(hina, sa, X, "errand", now)[0] == "annoyed"
            sa["params"].update(p0)
        sa["told_asks"] = []
        few = sum(R.tell(hina, sa, X, "errand", now + i * ASK)[0] == "annoyed" for i, ASK in enumerate([4 * 86400] * 200))
        assert ann > 40 and few < ann / 3, (ann, few)
        print("tell matrix: OK")

        # ---- 2. 会った中身の記録と, 気づいたときの掛け目: 伝えてあった < 伝えていない < 中身が違う (嘘)
        sa["params"].update(p0)
        day = B.with_day(now)

        def setup(told_what, met_lv, view=("friend", "told")):
            sa["told_plan"] = {X: [{"t": now - 7200, "what": told_what}]} if told_what else {}
            sx["met_what"] = {day: {"lv": met_lv, "t": now - 3600}}
            sa["rview"] = {X: {"v": view[0], "t": now, "src": view[1]}} if view else {}
        setup("meal", rv_mod.MEAL)
        k_told, say = R.judge(hina, sa, X, now)
        assert k_told == rv_mod.K_TOLD and say is None and R.view(A, X) == "friend", (k_told, say)
        setup(None, rv_mod.MEAL)
        k_hid, _ = R.judge(hina, sa, X, now)
        setup("errand", rv_mod.FUN)
        k_lie, say = R.judge(hina, sa, X, now)
        assert k_told < k_hid < k_lie and say == "lie", (k_told, k_hid, k_lie, say)
        assert R.view(A, X) == "romance", "嘘で遊びに行っていた → 恋愛寄りに"
        # 見たことと食い違う伝え方は信じない: 「友達」と聞いていても, 黙って泊まっていたら恋愛
        setup(None, rv_mod.STAY)
        k, say = R.judge(hina, sa, X, now)
        want = rv_mod.K_HID * R.weight(X, [(day, sx["met_what"][day])]) * rv_mod.K_SAID      # 隠していた重さには中身と長さ (A115)
        assert R.view(A, X) == "romance" and say == "said_friend" and abs(k - want) < 1e-9, (k, want, say)
        # 伝えていた泊まりなら, 見立ては動かない (友達と聞いて, そのとおりだった)
        setup("stay", rv_mod.STAY)
        k, say = R.judge(hina, sa, X, now)
        assert R.view(A, X) == "friend" and k == rv_mod.K_TOLD and say is None, (k, say)
        # 友達から恋愛に育つ: X の自覚が立ち上がっても見立ては古いまま → 次に気づいたときに直り,「友達って言ってたのに」
        setup("meal", rv_mod.MEAL)
        x_aware["v"] = True
        assert R.view(A, X) == "friend" and B.rival_w(A, X, now) < 1.0, "気づくまでは古い見立て"
        k, say = R.judge(hina, sa, X, now)
        assert say == "said_friend" and k == rv_mod.K_TOLD * rv_mod.K_SAID and R.view(A, X) == "romance", (k, say)
        assert B.rival_w(A, X, now) == 1.0
        x_aware["v"] = False
        # 見立てが無ければ事実寄りのくじ (組ごとに決まる)
        sa["rview"] = {}
        assert R.romance(A, X) == R.romance(A, X)
        hits = sum(random.Random("rv:%s:%s:1" % (A, "c%d" % i)).random() < 0.8 for i in range(200))
        assert 130 < hits < 190, hits
        # 重さに効く: 同じ受け止めで, 伝えてあった ×0.5 < 伝えていない ×1.5 < 嘘 ×2 (bonds.notice の機嫌の下がり)
        kk0 = B.know_k
        B.know_k = lambda *a, **k: 1.0
        drops = []
        for told_what, lv in (("meal", rv_mod.MEAL), (None, rv_mod.MEAL), ("errand", rv_mod.MEAL)):
            setup(told_what, lv)
            sa["params"].update(p0)
            d = B.notice(hina, sa, X, now)
            drops.append(-d["mood"])
        B.know_k = kk0
        assert drops[0] < drops[1] < drops[2], drops
        print("judge: told %.1f / hidden %.1f / lie %.1f  OK" % tuple(drops))

        # ---- 3. 記録: 一緒にいた時間から中身が残る (外 → 家 → 泊まり と重いほうに上がる)
        sx.pop("met_what", None)
        mode0 = B.mode
        B.mode = lambda cid, t=None: "meet" if cid == X else None
        out0 = app.activity.outdoor
        app.activity.outdoor = lambda now=None: {"kind": "outing", "place": "cafe", "with": X}
        B.log_with(X, sx, now, 0.5, False)
        assert sx["met_what"][day]["lv"] == rv_mod.MEAL, sx["met_what"]
        app.activity.outdoor = lambda now=None: {"kind": "outing", "place": "aquarium", "with": X}
        B.log_with(X, sx, now + 1800, 0.5, False)
        B.mode = lambda cid, t=None: "visit" if cid == X else None
        B.log_with(X, sx, now + 3600, 0.5, True)
        assert sx["met_what"][day]["lv"] == rv_mod.STAY and sx["met_what"][day]["t"] == now, sx["met_what"]
        app.activity.outdoor = out0
        B.mode = mode0
        print("met_what: OK")

        # ---- 4. 正直に答えた = 伝えた (いま会っている中身で)
        sa["told_plan"], sa["rview"] = {}, {}
        B.mode = lambda cid, t=None: "visit" if cid == X else None
        R.honest(hina, sa, X, now)
        B.mode = mode0
        assert sa["told_plan"][X][0]["what"] == "home", sa["told_plan"]
        sx["met_what"] = {day: {"lv": rv_mod.HOME, "t": now - 3600}}
        assert R.judge(hina, sa, X, now + 60)[0] == rv_mod.K_TOLD, "会っている最中に正直に答えた = 伝えてあった"
        print("honest: OK")

        # ---- 5. 欄: 約束がある相手は, その中身が既定に
        o = R.options(A, now)
        assert [p["id"] for p in o["people"]] == [X] and o["people"][0]["pre"] is None and len(o["whats"]) == 5, o
        app.appoint.all().append({"id": "t1", "cid": X, "t": now + 5 * 3600, "place": "amusement", "do": "date", "status": "set"})
        assert R.options(A, now)["people"][0]["pre"] == "fun"
        app.appoint.all()[-1].update(place="home:me", do="invite_home")
        assert R.options(A, now)["people"][0]["pre"] == "home"
        app.appoint.all().pop()
        for bad in ({"who": A, "what": "meal"}, {"who": X, "what": "x"}, {"who": "nobody", "what": "meal"}):
            try:
                R.parse(A, bad)
                raise AssertionError(bad)
            except ValueError:
                pass
        print("options: OK")

        # ---- 6. メッセージで伝える: 読んだときに受け止め, 返事は 📱 で
        sa["told_plan"], sa["rview"], sa["told_asks"] = {}, {}, []
        sa["params"].update(p0)
        sa["override"] = {"activity": "relax", "label": "くつろぎ", "location": "部屋", "until": 9e12}
        B.set_stage(A, "contact")
        B.set_stage(A, "visit")
        res, code = server.call_api("POST", "/api/chat/send", {}, {"id": A, "kind": "tell_plan", "who": X, "what": "fun"})
        assert code == 200, res
        pend = sa["msg_pending"]
        assert pend["meta"]["who"] == X and pend["meta"]["what"] == "fun", pend
        pend["due"], pend["reply"] = time.time() - 1, True
        app.deliver_due()
        assert sa["told_plan"][X][-1]["what"] == "fun", sa.get("told_plan")
        last = app.chat.load(A)["items"][-1]
        assert last["who"] == "her" and last["text"].startswith("📱『") and "{" not in last["text"], last
        try:
            app.chat.send(A, "tell_plan", {"who": A, "what": "fun"})
            raise AssertionError("本人と会うとは伝えられない")
        except ValueError:
            pass
        print("message: OK", last["text"])

        # ---- 7. 対面で伝える
        app.circle.aware = lambda ch, st: True if ch["id"] == A else x_aware["v"]
        B.start(A, "guest", now)
        sa["cooldowns"] = {}
        r = app.act("tell_plan", A, opts={"pick": "%s|stay" % X})
        assert r["entry"]["text"] and "{rv}" not in r["entry"]["text"], r["entry"]["text"]
        assert sa["told_plan"][X][-1]["what"] == "stay"
        print("face: OK", r["entry"]["text"])

        # ---- 8. 出先で見かける: 恋敵なら気づく (気づいたばかりなら重ねない)
        sa["jealous"] = {}
        sx["met_what"] = {day: {"lv": rv_mod.FUN, "t": now - 600}}
        sa["told_plan"] = {}
        assert R.spotted(hina, sa, X, now) and X in sa["jealous"]
        assert not R.spotted(hina, sa, X, now + 60), "気づいたばかり"
        print("spotted: OK")
        app.circle.aware = aware0
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
