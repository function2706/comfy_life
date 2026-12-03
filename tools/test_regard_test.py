"""あなたの見立て 段 5: 試す・甘えの控え (残件 A15. core/regard.py の near_factor / test_delay / pull_at,
presence の近くの働きかけ, engine.reply_delay, appoint の誘いを引っ込める withdrawn).

確かめること:
- 甘えの控え: 思われていると感じていれば 1 以上, 思われていないと感じると控える (0.5〜), 依存度が高いと寄ってくる. 性格 27 × 総当たり.
- 試す見込み: hold が浅い・気にしない性格・言い争い中・前に試してすぐ は 0. 張り合う性格 > ふつう. 依存度で弱まる (乱数は回さず式で).
- reply_delay: 試したら待ちが延び, 「手にしていてすぐ」にならない. 2 日はくり返さない.
- 誘いを引っ込める: 誘うときに pull_at が付く (hold のときだけ) / その時刻まで・寝ている間は引っ込めない /
  引っ込めると withdrawn・メッセージ 1 通・機嫌が少し下がる・もう答えられない・二度送らない / 閉じている間 (contact_only) も進む.
重さ: App を 1 つ作るだけ. 数秒.

    python tools/test_regard_test.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, regard as RG, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


class Zero(random.Random):
    """必ず当たる乱数 (random() = 0, uniform は真ん中)."""
    def random(self):
        return 0.0

    def uniform(self, a, b):
        return (a + b) / 2.0


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("試す")
        G = app.regard
        cid = app.settings["active_character"]
        app.bonds.set_stage(cid, "contact")
        char, st = app.char(cid), app.state(cid)
        st["override"] = {"activity": "relax", "label": "くつろいでいる", "location": "自宅", "until": time.time() + 9e6}
        now = time.time()

        def dep(v):
            st["attach"] = dict(app.attach.rec(char, st), dependence=float(v))

        def feel(aff, v):
            st["params"]["affection"] = float(aff)
            G.rec(char, st)["v"] = float(v)

        # ---- 1. 甘えの控え: 性格 27 × 見立て 4 × 依存度 3
        rows = 0
        for pid in sorted(app.personas):
            char["persona_id"] = pid
            for dv in (20, 50, 95):
                dep(dv)
                d = app.attach.factor(char, st, "dependence")
                for aff, v in ((80, 85), (60, 55), (80, 50), (85, 20)):
                    feel(aff, v)
                    h, f = G.hold(char, st), G.near_factor(char, st)
                    rows += 1
                    assert 0.5 - 1e-9 <= f <= 1.3, (pid, dv, aff, v, f)
                    if h <= 0:
                        assert f >= 1.0, (pid, aff, v, f)
                    elif d > 0.2:
                        assert f > 1.0, ("依存度が高いと寄ってくる", pid, dv, f)
                    else:
                        assert f < 1.0, ("控える", pid, dv, f)
        feel(85, 20)
        dep(20)
        assert G.near_factor(char, st) == 0.5, G.near_factor(char, st)
        print("甘えの控え %d 通り: 思われていれば 1 以上・控える・依存度が高いと寄る: OK" % rows)

        # 呼び出し側: presence の近くの働きかけの率に掛かっている (式の中に near_factor)
        import inspect
        from core import presence
        assert "near_factor(char, st)" in inspect.getsource(presence.Presence)
        print("presence の近くの働きかけに掛かる: OK")

        # ---- 2. 試す見込み
        feel(85, 20)                     # hold 1
        dep(20)
        st.pop("fight", None)
        G.rec(char, st).pop("test_t", None)
        p = {}
        for pid in ("tsundere", "sadist", "genki", "fushigi", "tenshin", "hikutsu"):
            char["persona_id"] = pid
            p[pid] = G.test_p(char, st, now)
        assert p["tsundere"] > p["genki"] > p["hikutsu"] > 0 and p["sadist"] > p["genki"], p
        assert p["fushigi"] == 0 and p["tenshin"] == 0, p
        assert max(p.values()) <= 0.6
        char["persona_id"] = "tsundere"
        feel(60, 55)                     # hold 0
        assert G.test_p(char, st, now) == 0, "思われていないと感じていなければ試さない"
        feel(85, 20)
        st["fight"] = {"until": now + 3600}
        assert G.test_p(char, st, now) == 0, "言い争い中は試さない"
        st.pop("fight")
        seq = []
        for dv in (20, 50, 70, 95):
            dep(dv)
            seq.append(G.test_p(char, st, now))
        assert all(a >= b for a, b in zip(seq, seq[1:])) and seq[0] > seq[-1], seq
        dep(20)
        tr = app.traits(char)
        tr["regard_test"] = 0.0
        assert G.test_p(char, st, now) == 0, "traits.regard_test があればそちら"
        tr.pop("regard_test")
        print("試す見込み: 張り合う > ふつう > 卑屈 > 気にしない 0・hold が浅い / 言い争い中 0・依存度で弱まる: OK",
              {k: round(v, 2) for k, v in p.items()})

        # ---- 3. reply_delay で待ちが延びる. 2 日はくり返さない
        G.rec(char, st).pop("test_t", None)
        G.rng = random.Random(1)
        scene = app.scene_at(char, st, __import__("datetime").datetime.fromtimestamp(now))
        base = [app.reply_delay(char, st, now, scene, {})[0] for _ in range(1)]
        G.rec(char, st).pop("test_t", None)
        G.rng = Zero()
        d1, quick, hand = app.reply_delay(char, st, now, scene, {})
        assert G.rec(char, st).get("test_t") == now and not hand and not quick
        add = (sum(RG.TEST_ADD) / 2.0) * 60 * 1.5
        assert d1 >= min(engine.replyspeed_mod.MAX_S, add), (d1, add)
        assert G.test_p(char, st, now + 3600) == 0 and G.test_p(char, st, now + RG.TEST_GAP + 1) > 0
        G.rng = random.Random(1)
        print("返事をわざと遅らせる: 待ち %.0f 分 (足す分の目安 %.0f 分)・2 日はくり返さない: OK" % (d1 / 60, add / 60))

        # ---- 4. 誘いを引っ込める
        A = app.appoint
        char["persona_id"] = "hikutsu"
        feel(60, 55)
        G.rng = Zero()
        assert G.pull_at(char, st, now) is None, "hold が浅ければ引っ込めない"
        feel(85, 20)
        assert RG.PULL_AFTER[0] * 3600 <= G.pull_at(char, st, now) - now <= RG.PULL_AFTER[1] * 3600
        char["persona_id"] = "hikutsu"
        assert G.pull_coef(char) > 0.8 and 0.15 < G.pull_coef(dict(char, persona_id="sadist")) < 0.25

        # 誘うときに付く (本物の _maybe_invite を, 必ず誘う率で)
        app.bonds.set_stage(cid, "contact")
        old_rand = random.random
        x = None
        try:
            random.random = lambda: 0.0
            for _ in range(5):
                x = A._maybe_invite(cid, now, 1e6)
                if x:
                    break
        finally:
            random.random = old_rand
        assert x and x["status"] == "offered" and x.get("pull_at"), x
        print("誘うときに引っ込める時刻が付く: OK (%.1f 時間後)" % ((x["pull_at"] - now) / 3600))

        pa = x["pull_at"]

        def msgs():
            return [m for m in app.chat.load(cid)["items"] if m.get("kind") == "appoint_withdraw"]

        mood0 = st["params"]["mood"]
        A.live(pa - 60, contact_only=True)
        assert x["status"] == "offered" and not msgs(), "その時刻までは引っ込めない"
        # 寝ている間は送らない
        st["override"] = {"activity": "sleep", "label": "寝ている", "location": "自宅", "until": time.time() + 9e6, "asleep": True}
        orig = app.scene_at
        app.scene_at = lambda c, s, dt: dict(orig(c, s, dt), asleep=True)
        A.live(pa + 60, contact_only=True)
        assert x["status"] == "offered" and not msgs(), "寝ている間は送らない"
        app.scene_at = orig
        st["override"] = {"activity": "relax", "label": "くつろいでいる", "location": "自宅", "until": time.time() + 9e6}
        A.live(pa + 120, contact_only=True)
        assert x["status"] == "withdrawn" and len(msgs()) == 1, (x["status"], len(msgs()))
        assert st["params"]["mood"] <= mood0, (mood0, st["params"]["mood"])
        assert A.row(x)["status_label"] == "引っ込められた"
        try:
            A.answer(x["id"], True)
            raise AssertionError("引っ込めた誘いに答えられた")
        except ValueError:
            pass
        A.live(pa + 3600)
        A.live(pa + 30 * 3600)
        assert x["status"] == "withdrawn" and len(msgs()) == 1, "二度送らない・流れた扱いにしない"
        print("引っ込める: 時刻まで / 寝ている間は待つ・withdrawn・1 通・答えられない・閉じている間も進む: OK")

        # 再読み込み (開き直し) でも二度送らない
        app2 = engine.App()
        x2 = app2.appoint.get(x["id"])
        assert x2["status"] == "withdrawn"
        app2.appoint.live(pa + 40 * 3600)
        assert len([m for m in app2.chat.load(cid)["items"] if m.get("kind") == "appoint_withdraw"]) == 1
        print("開き直しても二度送らない: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
