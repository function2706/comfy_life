"""スマホで「今からうちに来ない？」(A25 の逆向き. 一時データ, 画像生成なし).
- 聞けるのは家に行ける仲の, 離れている相手だけ (連絡先・同居・そばにいる・返事待ち・近くに約束があると, 理由つきで押せない).
  トークの「今からうちに来ない？」の押せる / 押せないは, 本当に聞ける / 聞けないと同じ
- 返事はいつものメッセージの時間差. 受けるかは, 読んだときの相手の都合・時間帯・機嫌・仲で決まる (必ず通る道はない.
  続けて聞くほど通りにくい). 断る理由は, 出先・手が離せない・もう遅い・体調・読むのが遅れた・(気が乗らない)
- いいと言われたら, 着く見込みは支度 + 移動の分だけ先. 家にいれば, 相手が着いた時刻に来客になる (着く前には会わない)
- 出先から家に戻ると「家に戻った。…ごろ着く見込み」. 相手が着いて待つ時間を過ぎても家にいなければ「行ったのに留守」
  (A25 のすっぽかしより少し重く, 約束のすっぽかしより軽い)
- 相手が遅れて着くときは, 待ってくれる期限も遅れた分だけあと (着く前にすっぽかし扱いにしない)

    python tools/test_come_now.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import engine, store  # noqa: E402
from core.appoint import COME_MISSED, COME_PREP, GRACE, NOW_STALE  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("今からうちに")
        A, B, C = app.appoint, app.bonds, app.chat
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        sched = app.scheduled_scene

        def plan(**kw):
            app.scheduled_scene = lambda c, d: dict(sched(c, d), **dict({"away": False, "busy": False, "asleep": False}, **kw))
            st["override"] = None if kw else {"activity": "relax", "label": "くつろぎ", "location": "部屋", "until": time.time() + 9e6}
        plan()

        def home(yes=True):
            app.presence.rec()["mode"] = "none" if yes else "out"
            app.presence.save()
            assert app.activity.home_free() == yes
        home()

        def can():
            """トークのボタン (押せるか) と, 本当に聞けるか."""
            v = C.thread(cid).get("come_now")
            shown = v is not None
            ok = shown and not v["why"]
            try:
                x = A.come_now(cid)
                real = True
                A.get(x["id"])["status"] = "declined"
                st.pop("msg_pending", None)
            except ValueError:
                real = False
            assert ok == real, (v, real)
            return shown, ok, (v or {}).get("why")

        # ---- 1. 聞ける相手・聞けない相手
        B.set_stage(cid, "contact")
        assert can() == (False, False, None), "家に行ける仲の前は出さない"
        B.set_stage(cid, "live")
        assert can()[:2] == (False, False)
        B.set_stage(cid, "visit")
        assert can() == (True, True, None)
        B.start(cid, "meet")
        assert can()[2] == "いまそばにいます"
        B.end(go_home=False)
        home()
        x0 = A.propose(cid, time.time() + 3600, "riverside", "walk")
        assert can()[2].startswith("近くに約束"), can()
        A.get(x0["id"])["status"] = "declined"
        st.pop("msg_pending", None)
        x0 = A.ask_now(cid)                            # 今から家に行っていい？ の返事待ちとは重ねない
        assert can()[2] == "返事を待っています"
        A.get(x0["id"])["status"] = "declined"
        st.pop("msg_pending", None)
        assert can()[1]
        print("聞ける相手: OK")

        # ---- 2. 聞く → 時間差の返事
        def ask(**params):
            st.pop("msg_pending", None)
            st["contacts"] = []
            app.set_params(dict({"affection": 80, "mood": 70, "trust": 70, "health": 90}, **params), cid)
            x = A.come_now(cid)
            assert x["status"] == "asked" and x["come_now"] and x["place"] == "home:me" and st["msg_pending"]["kind"] == "appoint"
            assert "今から家に来ないか" in C.thread(cid)["items"][-1]["text"]
            try:
                A.come_now(cid)
                raise AssertionError("返事待ちのうちに, もう一度聞ける")
            except ValueError as e:
                assert "返事を待って" in str(e)
            st["msg_pending"]["due"] = time.time() - 1
            out = app.deliver_due()
            return A.get(x["id"]), (out[0]["text"] if out else "")

        def drop(x):
            if x["status"] in ("asked", "set", "waiting"):
                x["status"] = "cancelled"
            st["now_refused"] = []

        yes = {"hi": 0, "lo": 0}
        for _ in range(30):
            x, _ = ask()
            yes["hi"] += x["status"] == "set"
            drop(x)
            x, _ = ask(affection=40, mood=35, trust=40)
            yes["lo"] += x["status"] == "set"
            drop(x)
        assert yes["lo"] < yes["hi"] < 30 and yes["hi"] >= 12, yes
        print("返事: OK", yes)

        # ---- 3. 断る理由は, 読んだときの相手の都合
        def why(**kw):
            x = A.get(A.come_now(cid)["id"])
            st.pop("msg_pending", None)
            k, _, _ = A._come_reply(char, st, x, time.time(), {"place": "", "when": ""})
            drop(x)
            return k
        app.set_params({"affection": 85, "mood": 75, "trust": 70, "health": 90}, cid)
        plan(away=True)
        assert why() == "come_now_out"
        plan(asleep=True)
        assert why() == "come_now_late"
        plan()
        ph = app.phase_at
        app.phase_at = lambda dt: {"id": "midnight", "label": "深夜", "pos": "", "neg": ""}
        assert why() == "come_now_late"
        app.phase_at = ph
        plan(busy=True)
        ks = [why() for _ in range(20)]
        assert ks.count("come_now_busy") >= 8, ks
        plan()
        app.set_params({"health": 30}, cid)
        assert why() == "come_now_unwell"
        app.set_params({"health": 90}, cid)
        x = A.get(A.come_now(cid)["id"])
        x["made"] -= NOW_STALE + 60
        st.pop("msg_pending", None)
        assert A._come_reply(char, st, x, time.time(), {"place": "", "when": ""})[0] == "come_now_stale"
        assert x["status"] == "declined"
        drop(x)
        for k in ("yes", "no", "out", "busy", "late", "unwell", "stale", "missed"):
            assert C.line(char, "come_now_" + k, {"when": "12:30", "place": "家", "min": 40}).startswith("📱『"), k
        print("断る理由: OK")

        # ---- 4. 続けて聞くほど通りにくい
        def rate(prior):
            n = 0
            for _ in range(200):
                x = A.get(A.come_now(cid)["id"])
                st.pop("msg_pending", None)
                st["now_refused"] = [time.time() - 600] * prior
                n += A._come_reply(char, st, x, time.time(), {"place": "", "when": ""})[0] == "come_now_yes"
                x["status"] = "cancelled"
            st["now_refused"] = []
            return n
        app.set_params({"affection": 70, "mood": 60, "trust": 60}, cid)
        r0, r2 = rate(0), rate(2)
        assert r2 < r0 * 0.75, (r0, r2)
        print("続けて聞く: OK", r0, r2)

        # ---- 5. いいよ → 家にいれば, 相手が着いたときに来客 (着く前には会わない)
        def get_yes():
            for _ in range(60):
                x, text = ask()
                if x["status"] == "set":
                    return x, text
                drop(x)
            raise AssertionError("いいと言ってもらえない")
        x, text = get_yes()
        now = time.time()
        assert x["t"] >= now + (COME_PREP[0] + int(x["plan"]["go"])) * 60 - 5, (x["t"] - now, x["plan"])
        assert not x["plan"]["noshow"] and not x["plan"].get("early") and x["plan"]["cancel_checked"]
        th = C.thread(cid)
        assert any(it["who"] == "sys" and "🏠" in it["text"] for it in th["items"][-3:]), th["items"][-3:]
        assert th["come_now"]["why"] == "もう来ることになっています"
        assert th["visit_now"]["why"] == "もう来ることになっています", th["visit_now"]
        out = A.live()
        assert A.get(x["id"])["status"] == "set" and B.mode(cid) is None, (out, B.with_rec())
        x["t"] = time.time() - 1
        x["plan"]["late"] = 0
        A.live()
        assert A.get(x["id"])["status"] == "met" and B.mode(cid) == "guest", (A.get(x["id"]), B.with_rec())
        assert app.log(cid)[-1]["action"] == "invite_home", app.log(cid)[-1]
        print("家で待って会う: OK |", text, "|", app.log(cid)[-1]["text"].split("\n")[0])
        B.end(go_home=False)
        home()

        # ---- 6. 出先から戻ると知らせ. 相手が遅れて着くなら, 待ってくれる期限もあと
        x, _ = get_yes()
        home(False)
        A.live()
        assert "arrived" not in x
        home()
        out = A.live()
        assert any("家に戻った" in s for s in out), out
        x["plan"]["late"] = 50
        x["t"] = time.time() - GRACE - 60           # 見込みからは GRACE を過ぎたが, 相手はまだ着いていない
        home(False)
        A.live()
        assert A.get(x["id"])["status"] == "set", "相手が着く前に, すっぽかし扱いにしない"
        home()
        x["t"] = time.time() - 50 * 60 - 1         # いま着いた
        A.live()
        assert A.get(x["id"])["status"] == "met", A.get(x["id"])
        print("戻る・遅れて着く: OK")
        B.end(go_home=False)
        home()

        # ---- 7. 行ったのに家にいなかった: A25 のすっぽかしより少し重く, 約束のすっぽかしより軽い
        x, _ = get_yes()
        app.set_params({"mood": 60, "trust": 60, "affection": 70}, cid)
        home(False)
        x["plan"]["late"] = 0
        x["t"] = time.time() - GRACE - 1
        p0 = dict(st["params"])
        A.live()
        assert A.get(x["id"])["status"] == "missed"
        dm, dtr = st["params"]["mood"] - p0["mood"], st["params"]["trust"] - p0["trust"]
        assert -10 < dm < 0 and -6 < dtr < 0, (dm, dtr, COME_MISSED)
        assert any(it.get("kind") == "come_now_missed" for it in C.load(cid)["items"])
        assert any("家にいなかった" in (r.get("tell") or "") for r in st.get("reasons") or []), st.get("reasons")
        print("留守だった: OK | 機嫌 %.1f 信頼 %.1f" % (dm, dtr))
        home()

        # ---- 8. 返事待ちが流れた後に返事が届いても, 「今から」ではない. 返事待ちは聞いてからの長さで流れる
        x = A.get(A.come_now(cid)["id"])
        x["status"] = "lapsed"
        assert A.reply(char, st, st["msg_pending"], time.time(), {})[0] == "come_now_stale"
        st.pop("msg_pending", None)
        x = A.get(A.come_now(cid)["id"])
        st.pop("msg_pending", None)
        x["t"] = time.time() - 60                    # 着く見込みは過ぎたが, 聞いてからはまだ短い
        A.live()
        assert x["status"] == "asked"
        x["made"] -= NOW_STALE + 3601
        A.live()
        assert x["status"] == "lapsed"
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
