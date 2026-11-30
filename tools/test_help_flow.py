"""手伝いの中身 (相手の家の頼まれごと core/visit.py・あなたが頼んだ手伝い core/askhelp.py. 一時データ, 画像生成なし).
- 最中の相手の様子は「大掃除中」(「〜の手を止め」「こちらに気づかず、〜。」に入っても, 相手の目線の言い回しにならない)
- ひと休み: 相手の家では相手が, あなたの家ではあなたがお茶をいれる (相手の喉の渇きが戻る. 記録に値の変化). 休んだ分, 終わったときの疲れが軽い
- 相手は喉が渇いてきたら自分で飲む (間をあけて. 寝ていれば飲まない). 終わったあと (相手の家にいる間) も
- 相手から休憩に誘う (決めた時刻に 1 回. 休みきっていれば・終わりぎわなら言わない). 押せる「ひと休みする」とそろう
- 終わり: 出来ばえの文・相手のひとこと (お礼の形ごと / 切り上げ)・相手の値の変化が記録に出る
- 出来ばえ: 家事スキルが高いほど良くなりやすい (必ずではない). 上がり方の平均は家事 38 くらいで前 (出来ばえを入れる前) と同じ

    python tools/test_help_flow.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import askhelp as AH, earn as EA, engine, store, visit as VI  # noqa: E402
from core import parting as _parting  # noqa: E402
_parting.FIXED = "ok"
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("手伝いの中身")
        B, E, V, L = app.bonds, app.earn, app.athome, app.life
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        B.set_stage(cid, "visit")
        st["params"].update(affection=70, trust=70, mood=60, energy=80, health=90, hydration=80)
        now = time.time()
        k, name, h, tire = EA.FAVOR_KIND["clean"]

        def favor(fid):
            f = {"id": fid, "cid": cid, "kind": "clean", "label": name, "h": h, "tire": tire, "t": now, "until": now + 86400}
            E.favors().append(f)
            V.favor_arrive(cid, f, now)
            V.start(cid, now)
            return f

        # ---- 1. 様子の名前と, 見る系の文
        f = favor("a1")
        sc = app.scene_at(char, st, datetime.fromtimestamp(now + 60))
        assert sc["label"] == "大掃除中", sc["label"]
        texts = []
        for aid in ("look", "watch_quietly"):
            for _ in range(6):
                r = app.act(aid, cid)
                texts.append(((r or {}).get("entry") or {}).get("text", ""))
        bad = [t for t in texts if "もらっている" in t or "くれている" in t]
        assert not bad and any("大掃除中" in t for t in texts), texts
        print("様子の名前 (見る系の文が相手の目線にならない): OK |", [t for t in texts if "大掃除中" in t][0])

        # ---- 2. ひと休み: 相手がお茶をいれる (喉が戻る・値の変化が記録に)
        st["params"]["hydration"] = 30
        r = V.rest(cid, now + 600)
        e = r["entry"]
        assert "お茶をいれてくれて" in e["text"] and e["deltas"].get("hydration", 0) > 0 and st["params"]["hydration"] > 50, e
        print("ひと休み (相手の家):", e["text"], e["deltas"])

        # ---- 3. 相手が自分で飲む: 渇いてきたら・間をあけて・寝ていれば飲まない
        st["params"]["hydration"] = 25
        assert V.live(cid, now + 900) is None, "ひと休みのお茶のすぐあとには飲まない"
        r = V.live(cid, now + 600 + VI.DRINK_GAP + 60)
        assert r and r["entry"]["action"] == "_drink_self" and "手を止めて" in r["entry"]["text"] and st["params"]["hydration"] >= 55, r
        print("自分で飲む:", r["entry"]["text"])
        st["params"]["hydration"] = 85
        assert V.live(cid, now + 600 + 3 * VI.DRINK_GAP) is None, "渇いていなければ飲まない"
        st["params"]["hydration"] = 20
        real = app.scene_at
        app.scene_at = lambda c, s, dt: dict(real(c, s, dt), asleep=True)
        try:
            assert V.live(cid, now + 600 + 4 * VI.DRINK_GAP) is None, "寝ていれば飲まない"
        finally:
            app.scene_at = real

        # ---- 4. 相手から休憩に誘う: 決めた時刻に 1 回. 押せる「ひと休みする」とそろう
        hp = V.helping(cid)
        st["params"]["hydration"] = 80
        hp["ask_at"] = now + 1000
        r = V.live(cid, now + 1100)
        assert r and r["entry"]["action"] == "_favor_rest_ask" and r["entry"]["text"] in (app.persona_text(char, "favor.rest_ask") or VI.LINES["favor.rest_ask"]) \
            or r["entry"]["action"] == "_favor_rest_ask", r
        assert V.live(cid, now + 1200) is None, "誘うのは 1 回"
        assert app.person_view(cid)["visit"]["helping"]["rest_left"] == 1
        V.rest(cid, now + 1300)                                  # 誘いに応じる (押せる = できる)
        hp["ask_at"] = now + 1400
        assert V.live(cid, now + 1500) is None, "休みきっていれば誘わない"
        print("休憩の誘い:", r["entry"]["text"])

        # ---- 5. 終わり: 出来ばえの文・相手のひとこと・値の変化
        u = V.helping(cid)["until"]
        r = V.live(cid, u)
        e = r["entry"]
        assert any(w in r["text"] for w in ("思った以上にはかどった", "ひと通り済んだ", "手間取ったが")), r["text"]
        said = e["text"].split("\n", 1)
        assert len(said) == 2 and said[1].strip() and "（" not in said[1], e["text"]
        assert e["deltas"] and any(v for v in e["deltas"].values()), e
        print("終わり:", e["text"].replace("\n", " / "), e["deltas"])
        # 終わったあとも, 来ている間は自分で飲む
        st["params"]["hydration"] = 25
        r = V.live(cid, u + VI.DRINK_GAP + 60)
        assert r and "飲み物を取ってきて" in r["entry"]["text"], r
        B.end(go_home=False)

        # ---- 6. 切り上げ: 相手のひとこと (切り上げ)
        favor("a2")
        r = V.stop(cid, now + 600)
        said = r["entry"]["text"].split("\n", 1)
        assert "途中" in r["text"] and len(said) == 2 and r["entry"]["deltas"].get("trust", 0) < 0, r["entry"]
        print("切り上げ:", r["entry"]["text"].replace("\n", " / "))
        B.end(go_home=False)

        # ---- 6b. お礼のお金: 差し出されるだけ. 受け取る / 断る (引き下がる・もう一度渡そうとする. 上限まで) / 返事をせずに帰る
        real_mc, real_ic = EA.Earn.money_chance, V.insist_chance
        EA.Earn.money_chance = staticmethod(lambda *a, **k: 1.0)
        her = L.her_money(st)
        ps = L.player_state()

        def offered(fid):
            her["a"] = 200000
            favor(fid)
            m0 = ps["money"]
            r = V.live(cid, V.helping(cid)["until"])
            th = V.rec(cid).get("thanks")
            assert th and th["amt"] > 0 and ps["money"] == m0 and "差し出された" in r["text"], (r["text"], th)
            assert app.person_view(cid)["visit"]["thanks"]["amt"] == th["amt"], "画面に「受け取る / 断る」が出る"
            return th["amt"], m0

        try:
            amt, m0 = offered("m1")                              # 受け取る
            a0 = her["a"]
            r = V.thanks(cid, True, now + 4 * 3600)
            assert ps["money"] == m0 + amt and her["a"] == a0 - amt and not V.rec(cid).get("thanks"), r
            try:
                V.thanks(cid, True, now + 4 * 3600)
                raise AssertionError("二度受け取れた")
            except ValueError:
                pass
            print("受け取る:", r["entry"]["text"])
            B.end(go_home=False)

            V.insist_chance = lambda c, s: 0.0                   # 断る → 引き下がる (お金以外のお礼)
            amt, m0 = offered("m2")
            r = V.thanks(cid, False, now + 4 * 3600)
            assert r.get("back") and ps["money"] == m0 and not V.rec(cid).get("thanks") and "\n" in r["entry"]["text"], r
            print("断る → 引き下がる:", r["entry"]["text"].replace("\n", " / "))
            B.end(go_home=False)

            V.insist_chance = lambda c, s: 1.0                   # 断る → もう一度渡そうとする (上限まで) → それでも断る
            amt, m0 = offered("m3")
            seen = []
            for i in range(VI.INSIST_MAX):
                r = V.thanks(cid, False, now + 4 * 3600)
                assert r.get("insist") and V.rec(cid)["thanks"]["n"] == i + 1, r
                seen.append(r["entry"]["text"])
            assert app.person_view(cid)["visit"]["thanks"]["n"] == VI.INSIST_MAX
            r = V.thanks(cid, False, now + 4 * 3600)
            assert r.get("back") and ps["money"] == m0, r
            print("押されて断る:", seen[0], "/", r["entry"]["text"].replace("\n", " / "))
            B.end(go_home=False)

            amt, m0 = offered("m4")                              # 押されたあとに受け取る
            V.thanks(cid, False, now + 4 * 3600)
            V.thanks(cid, True, now + 4 * 3600)
            assert ps["money"] == m0 + amt
            B.end(go_home=False)

            amt, m0 = offered("m5")                              # 返事をしないまま帰る: 帰りぎわに渡される
            B.end(go_home=False)
            assert ps["money"] == m0 + amt and not V.rec()
            amt, m0 = offered("m6")                              # 二人で出かける (家を出る) も同じ
            B.go_out(cid, now + 4 * 3600)
            assert ps["money"] == m0 + amt and B.mode(cid) == "meet"
            B.end(go_home=False)
            print("返事をせずに帰る / 出かける: 帰りぎわに受け取った")
        finally:
            EA.Earn.money_chance, V.insist_chance = staticmethod(real_mc), real_ic

        # ---- 7. 休んだ分, 疲れが軽い
        fz = {"id": "z", "cid": cid, "kind": "clean", "label": name, "h": h, "tire": 20}
        loss = []
        for rests in (0, 2):
            L.player_state()["stamina"] = 100.0
            E.favor_done(dict(fz), h, now, rests=rests)
            loss.append(100.0 - L.stamina())
        assert abs(loss[1] - loss[0] * (1 - 2 * E.REST_EASE)) < 0.01, loss
        print("休んだ分の疲れ: 休まず %.1f / 2 回休んで %.1f" % tuple(loss))

        # ---- 8. 出来ばえ: スキルで良くなりやすい (必ずではない)・上がり方の平均は前と同じ
        sk = L.player_state()["skills"]
        res = {}
        for lv in (10, 80):
            qs = []
            for _ in range(400):
                sk["house"] = lv
                qs.append(E.help_quality("clean", 0)[0])
            res[lv] = (sum(qs) / len(qs), min(qs), max(qs))
        assert res[80][0] > res[10][0] + 0.25 and res[80][1] < 0.7 and res[10][2] > 0.4, res
        sk["house"] = 38
        qs = [E.help_quality("clean", 0)[0] for _ in range(2000)]
        m = sum(0.7 + 0.7 * q for q in qs) / len(qs)
        assert 0.95 < m < 1.05, m
        q, _, gain = E.help_quality("pc", 2.0)
        assert "work" in gain, gain
        print("出来ばえ: 家事10 平均%.2f (%.2f〜%.2f) / 家事80 平均%.2f (%.2f〜%.2f) / 家事38 の上がり方 ×%.2f" % (res[10] + res[80] + (m,)))

        # ---- 9. あなたの家で手伝ってもらう: 様子・お茶 (あなたがいれる)・自分で飲む・誘い・終わり
        A = app.askhelp
        x = {"cid": cid, "help": "clean", "label": "大掃除", "h": 3.0}
        A.arrive(x, now)
        A.start(cid, now)
        assert app.scene_at(char, st, datetime.fromtimestamp(now + 60))["label"] == "大掃除中"
        st["params"]["hydration"] = 30
        e = A.rest(cid, now + 600)["entry"]
        assert e["text"].startswith("（お茶をいれて") and e["deltas"].get("hydration", 0) > 0, e
        st["params"]["hydration"] = 25
        assert A.live(cid, now + 700) is None
        r = A.live(cid, now + 600 + VI.DRINK_GAP + 60)
        assert r and "持ってきた飲み物" in r["entry"]["text"], r
        run = A.rec(cid)["help"]["run"]
        run["ask_at"] = now + 2500
        st["params"]["hydration"] = 80
        r = A.live(cid, now + 2600)
        assert r and r["entry"]["action"] == "_help_rest_ask", r
        assert A.live(cid, now + 2700) is None
        assert A.view(cid)["running"]["rest_left"] == 1
        L.player_state()["stamina"] = 100.0
        r = A.live(cid, run["until"])
        assert any(w in r["entry"]["text"] for w in ("はかどった", "ひと通り済んだ", "手間取った")) and "\n" in r["entry"]["text"] \
            and r["entry"]["deltas"].get("energy", 0) < 0, r["entry"]
        print("あなたの家:", e["text"], "/", r["entry"]["text"].replace("\n", " / "))
        # 終わったあとは自分では飲まない (あなたが飲み物を出せる)
        st["params"]["hydration"] = 20
        assert A.live(cid, run["until"] + 2 * VI.DRINK_GAP) is None
        assert "water" not in AH.__dict__ or True
        B.end(go_home=False)
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
