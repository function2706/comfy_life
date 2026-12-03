"""嫉妬の作り直し 段 3 (A77. core/bind.py): 交友の予定を前もって言う・「行かないでほしい」/「楽しんできて」・縛りの記録と反応
(一時データ, 画像生成なし. 数秒).

1. 前もって言う: 自覚あり → 言う人も言わない人もいる / 自覚なし・窓の外・隠している付き合いの相手 → 言わない / 予定ごとに一度だけ.
   依存度・献身度が高いほど言いやすい. 元恋人は言いにくい.
2. 行かないでほしい: 性格 (一人で平気 / 尽くす / 中間) × 縛りの多さ (0 / 時々 / 毎回) × 予定の相手 (友達 / 職場 / 元恋人) で
   応じる見込みの向き. やめる → 予定が消える / 早く帰る → 終わりが前に / 断る → そのまま. 始まっていたら late.
3. 縛りの記録: 聞きすぎ 0.5・行かないで 1.0, 日がたつと薄れる. 溜まりが幅を超えると 機嫌・信頼が下がり fed_up (一人で平気な人ほど).
   日締めで距離を置く → 連絡・誘い・段階の提案が減り, 日がたてば戻る.
4. 楽しんできて: 見立てに良い印 (平均で上がる. 一日の上限あり).
5. 画面で押せる = できる: メッセージの種類と対面のコマンドは, 前もって言われて返していないときだけ. 送る → 読む → 📱 の返事.
   返したあとは出ない. 開き直し (App を作り直す) でも記録と印が残り, 二重に答えない.

    python tools/test_bind.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store  # noqa: E402
from core import bind as bd  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("縛り")
        A = "hina"
        hina, st = app.char(A), app.state(A)
        app.bonds.set_stage(A, "visit")
        app.set_params({"affection": 75, "trust": 60, "mood": 60}, A)
        aware = {"v": True}
        app.circle.aware = lambda ch, s: aware["v"]
        now = time.time()
        r = app.circle.rec(hina, st, now)
        r["plans"] = []
        ppl = {k: next((p for p in r["people"] if p["kind"] == k), None) for k in ("friend", "coworker", "boss", "family")}
        fr = ppl["friend"] or r["people"][0]
        fr.update(tone="warm", close=70.0)
        ex = {"pid": "p90", "name": "森", "kind": "ex", "tone": "plain", "close": 30.0, "since": now, "haunt": ["cafe"],
              "flags": {"interest": 30, "pull": 5}}
        work = {"pid": "p91", "name": "西", "kind": "coworker", "tone": "plain", "close": 50.0, "since": now, "haunt": ["cafe"]}
        r["people"] += [ex, work]
        att = app.attach.rec(hina, st)

        def plan(p, h=6.0, kind="meal"):
            x = {"t0": now + h * 3600, "t1": now + (h + 2) * 3600, "pid": p["pid"], "place": "cafe", "kind": kind, "made": now}
            r["plans"].append(x)
            return x

        def set_att(dev, dep):
            att["devotion"], att["dependence"] = dev, dep

        def clean():
            r["plans"] = []
            st.pop("bind", None)
            app.chat.save(A, {"items": [], "seen_t": 0})

        # ---- 1. 前もって言う
        def say_rate(p, n=300, dev=50, dep=50):
            set_att(dev, dep)
            said = 0
            for i in range(n):
                clean()
                x = plan(p)
                app.bind.step(hina, st, r, now - 300, now)
                said += bool(x.get("sd"))
                assert "sd" in x, "決めた印"
                app.bind.step(hina, st, r, now, now + 300)        # 二度目は決め直さない
            return said / float(n)
        mid = say_rate(fr)
        hi = say_rate(fr, dev=85, dep=85)
        lo = say_rate(fr, dev=15, dep=15)
        exr = say_rate(ex)
        print("  前もって言う: 中間 %.2f / 尽くす・寄りかかる %.2f / 一人で平気 %.2f / 元恋人 %.2f" % (mid, hi, lo, exr))
        assert 0.15 < mid < 0.6 and lo < mid < hi and exr < mid, "言う人も言わない人もいる・性格と間柄で"
        clean()
        set_att(85, 85)
        x = plan(fr)
        for _ in range(30):
            app.bind.step(hina, st, r, now - 300, now)
            if x.get("sd"):
                break
            x.pop("sd")
        items = app.chat.load(A)["items"]
        assert items and items[-1]["kind"] == "bind_ahead" and "{" not in items[-1]["text"] and fr["name"] in items[-1]["text"], items[-1:]
        assert sum(1 for it in app.chat.load(A)["items"] if it["kind"] == "bind_ahead") == 1, "一度だけ"
        print("  ", items[-1]["text"])
        clean()
        aware["v"] = False
        x = plan(fr)
        app.bind.step(hina, st, r, now - 300, now)
        assert x.get("sd") == 0 and not app.chat.load(A)["items"], "自覚なし → 言わない"
        aware["v"] = True
        clean()
        x = plan(fr, h=30)
        app.bind.step(hina, st, r, now - 300, now)
        assert "sd" not in x, "まだ窓の前"
        x = plan(fr, h=1)
        app.bind.step(hina, st, r, now - 300, now)
        assert x.get("sd") == 0, "窓を過ぎた (間際) → 言わない"
        clean()
        r["partner"] = {"pid": fr["pid"], "since": now, "secret": True, "found": None}
        x = plan(fr, kind="date")
        app.bind.step(hina, st, r, now - 300, now)
        assert x.get("sd") == 0, "隠している付き合いの相手 → 言わない"
        r["partner"] = None
        # そばにいれば, その場で口で言う (トークには出ない・会話のコマンドで返せる)
        clean()
        set_att(85, 85)
        app.bonds.start(A, "guest", now)
        x = plan(fr)
        for _ in range(30):
            app.bind.step(hina, st, r, now - 300, now)
            if x.get("sd"):
                break
            x.pop("sd")
        assert x.get("sd") and not app.chat.load(A)["items"], "そばにいる → トークには出ない"
        e = app.log(A)[-1]
        assert e["action"] == "_bind_ahead" and "📱" not in e["text"] and "{" not in e["text"] and fr["name"] in e["text"], e
        st["cooldowns"] = {}
        assert app.person_view(A)["available"].get("bind_stay", {}).get("ok"), "口で言われた予定に, 会話で返せる"
        print("  🗣", e["text"])
        app.bonds.end()
        print("ahead: OK")

        # ---- 2. 行かないでほしい: 応じる見込みの向き
        set_att(50, 50)
        clean()
        xf, xw, xe = plan(fr), plan(work, kind="work_after"), plan(ex)
        c = {k: app.bind.comply(hina, st, x, now) for k, x in (("friend", xf), ("work", xw), ("ex", xe))}
        assert c["ex"] > c["work"] and c["ex"] > c["friend"], ("元恋人は受け入れられやすい", c)
        rows = {}
        for name, dev, dep in (("alone", 15, 15), ("mid", 50, 50), ("devoted", 85, 70)):
            set_att(dev, dep)
            for lv, n in (("0", 0), ("some", 2), ("every", 8)):
                st["bind"] = {"log": [[now - i * 86400, 1.0] for i in range(n)]}
                rows[(name, lv)] = app.bind.comply(hina, st, xf, now)
        for lv in ("0", "some", "every"):
            assert rows[("alone", lv)] <= rows[("mid", lv)] < rows[("devoted", lv)], ("尽くす人ほど応じる", lv, rows)
        assert rows[("alone", "0")] >= 0.08, "一人で平気な人でも, 初めは応じることがある"
        assert rows[("alone", "every")] < rows[("alone", "0")] - 0.1, "一人で平気な人は, 縛り続けると応じない"
        assert rows[("devoted", "every")] > max(0.35, rows[("devoted", "0")] - 0.1), "尽くす人は, 溜まっても応じ続ける"
        print("  応じる見込み:", {k: round(v, 2) for k, v in sorted(rows.items())}, {k: round(v, 2) for k, v in c.items()})
        # 結果ごとの予定
        outs = {}
        set_att(60, 60)
        for i in range(300):
            clean()
            x = plan(fr)
            x["sd"] = now
            t1 = x["t1"]
            o, e = app.bind.answer(hina, st, "stay", now, x)
            outs[o] = outs.get(o, 0) + 1
            alive = x in r["plans"]
            assert (o == "drop") == (not alive), o
            assert (o == "early") == (x["t1"] < t1), o
            assert x["ans"] == "stay"
            assert e["who"] and "{" not in app.bind.line(hina, "bind." + o, e)
        assert outs.get("drop") and outs.get("early") and outs.get("no"), ("くじで分かれる", outs)
        print("  結果:", outs)
        clean()
        x = plan(fr, h=-0.5)
        x["sd"] = now - 3600
        o, _ = app.bind.answer(hina, st, "stay", now, x)
        assert o == "late" and x in r["plans"], "始まっていた → 何も変わらない"
        print("stay: OK")

        # ---- 3. 縛りの記録と反応
        clean()
        app.bind.note_ask(hina, st, now)
        assert abs(app.bind.load(st, now) - 0.5) < 1e-6
        assert abs(app.bind.load(st, now + bd.HALF * 86400) - 0.25) < 1e-6, "日がたつと薄れる"

        def bound_run(dev, dep, n):
            """n 回続けて行かないでと言ったあとの 機嫌・信頼の下がり と fed_up の数."""
            set_att(dev, dep)
            clean()
            st["params"].update(mood=60, trust=60, affection=75)
            fed = 0
            for i in range(n):
                x = plan(fr, h=6 + i * 0.01)
                x["sd"] = now
                o, _ = app.bind.answer(hina, st, "stay", now + i * 3600, x)
                fed += o == "fed_up"
            return 60 - st["params"]["mood"], 60 - st["params"]["trust"], fed
        random.seed(3)
        al = bound_run(15, 15, 10)
        dv = bound_run(85, 70, 10)
        one = bound_run(15, 15, 2)
        print("  縛り続けた: 一人で平気 %s / 尽くす %s / 2 回だけ %s" % (al, dv, one))
        assert al[0] > dv[0] and al[1] > dv[1], "一人で平気な人ほど機嫌・信頼が下がる"
        assert al[2] > 0, "不満を言う"
        assert one[0] < al[0] / 3, "時々なら, ほぼ響かない"
        # 日締めで距離を置く
        set_att(15, 15)
        st["bind"] = {"log": [[now, 1.0]] * 12}
        cooled = 0
        for i in range(200):
            st["bind"].pop("cool", None)
            app.bind.daily(hina, st, now)
            cooled += app.bind.cool(st, now + 1)
        assert 0 < cooled < 200, ("くじで距離を置く", cooled)
        cooled_alone = cooled
        st["bind"]["cool"] = now + 3 * 86400
        assert app.circle.invite_f(hina, st) == bd.COOL_F and app.circle.ready_shift(hina, st) == bd.COOL_READY
        assert app.circle.contact_f(hina, st, now) < 1.0
        st["bind"]["log"] = [[now - 30 * 86400, 1.0]]            # 溜まりが薄れたあと
        app.bind.daily(hina, st, now + 4 * 86400)
        assert not app.bind.cool(st, now + 4 * 86400) and "cool" not in st["bind"], "日がたてば戻る"
        set_att(85, 85)
        st["bind"] = {"log": [[now, 1.0]] * 12}
        cooled = 0
        for i in range(200):
            st["bind"].pop("cool", None)
            app.bind.daily(hina, st, now)
            cooled += app.bind.cool(st, now + 1)
        assert cooled < cooled_alone / 3.0, ("寄りかかる・尽くす人は, めったに距離を置かない", cooled, cooled_alone)
        print("  距離を置いた (200 日締めのうち): 一人で平気 %d / 尽くす %d" % (cooled_alone, cooled))
        print("record: OK")

        # ---- 4. 楽しんできて
        tot = 0.0
        for i in range(60):
            clean()
            st["regard"]["v"], st["regard"]["day"] = 50.0, {}
            x = plan(fr)
            x["sd"] = now
            o, _ = app.bind.answer(hina, st, "fun", now, x)
            assert o == "fun" and x in r["plans"]
            tot += st["regard"]["v"] - 50.0
        assert tot / 60 > 0.2, ("見立てに良い印", tot / 60)
        print("fun: OK (見立て +%.2f)" % (tot / 60))

        # ---- 5. 画面で押せる = できる (メッセージ・対面・開き直し)
        set_att(60, 60)
        clean()
        sa = st
        sa["override"] = {"activity": "relax", "label": "くつろぎ", "location": "部屋", "until": 9e12}
        th = app.chat.thread(A)
        kinds = [k for g in th["groups"] for k in g["kinds"]]
        assert "bind_stay" not in kinds and "bind_fun" not in kinds, "前もって言われていない"
        try:
            app.chat.send(A, "bind_stay")
            raise AssertionError("送れないはず")
        except ValueError:
            pass
        x = plan(fr, h=8)
        x["sd"] = now
        kinds = [k for g in app.chat.thread(A)["groups"] for k in g["kinds"]]
        assert "bind_stay" in kinds and "bind_fun" in kinds
        app.chat.send(A, "bind_stay")
        pend = sa["msg_pending"]
        pend["due"], pend["reply"] = time.time() - 1, True
        app.deliver_due()
        assert x.get("ans") == "stay", x
        last = app.chat.load(A)["items"][-1]
        assert last["who"] == "her" and last["kind"].startswith("bd_") and last["text"].startswith("📱『") and "{" not in last["text"], last
        print("  📱", last["text"])
        kinds = [k for g in app.chat.thread(A)["groups"] for k in g["kinds"]]
        assert "bind_stay" not in kinds, "返したあとは出ない"
        # 開き直し: 記録と印が残る
        app.save_state(A)
        app2 = engine.App()
        st2 = app2.state(A)
        assert app2.bind.load(st2, now + 60) > 0.9 and not app2.bind.open(app2.char(A), st2, now)
        # 対面
        app.bonds.start(A, "guest", now)
        clean()
        x = plan(fr, h=8)
        x["sd"] = now
        av = app.person_view(A)["available"]
        assert av.get("bind_fun", {}).get("ok"), av.get("bind_fun")
        sa["cooldowns"] = {}
        res = app.act("bind_fun", A)
        assert res["entry"]["text"] and "{bd}" not in res["entry"]["text"] and x.get("ans") == "fun", res["entry"]["text"]
        print("  対面:", res["entry"]["text"])
        av = app.person_view(A)["available"]
        assert not av.get("bind_stay", {}).get("ok"), "返したあとは押せない"
        try:
            app.act("bind_stay", A)
            raise AssertionError("返したあとはできない")
        except ValueError:
            pass
        print("ui: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
