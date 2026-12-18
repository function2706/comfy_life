"""どの自撮りにも感想を返せる (A113. core/showoff.py の selfie_sent・ignored / core/posing.py の answer・pending_view).

- 自撮りが届く道のどれでも、写メと同じ返事待ち (pose_offer の kind photo. 自撮りは itype selfie) が置かれる:
  メッセージを送るコマンドの返事に添えられた自撮り / メッセージの返事に添えられた自撮り / ねだって送ってもらった自撮り (asked)
- 帯の文は「自撮りを送ってきた（感想は？）」、感想の選び方は写メと同じボタン
- 感想を返すと reacted (見せたい気持ち) が動き、トークに返事が残る。ねだった自撮りは褒めてもらえた / もらえなかったの言い方
- 返さない・待ちが過ぎると ignored。ふつうの自撮りは機嫌が動かず、ねだった自撮りだけ機嫌が下がる
- ねだった自撮りに褒めない感想は、ふつうの自撮りより下がりが大きい (同じ判定の結果で比べる)
- ほかの見せたもの・持ちかけが返事待ちなら上書きしない
(一時データ, 画像生成なし)

    python tools/test_selfie_react.py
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
from core import engine, posing as PO, showoff as SO, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(11)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("自撮り")
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        B = app.bonds
        B.set_stage(cid, "contact")
        B.selfie_chance = lambda ctx: 1.0
        B.selfie_damp = lambda c, n: 1.0
        base = {"affection": 70, "mood": 60, "energy": 80, "health": 90, "stress": 10, "trust": 60, "heart": 30}

        def reset(**p):
            st["pose_offer"], st["approach"], st["cooldowns"] = None, None, {}
            app.set_params(dict(base, **p), cid)

        def reply_as(key):
            app.chat.reply = lambda *a, **k: (key, {}, {})

        def say(kind, now):
            app._chat_reply(char, st, {"kind": kind, "t": now - 30, "kind_t": now - 30, "reply": True}, now)

        # ---- 1. 3 本の道のどれでも返事待ちが置かれる
        reset()
        now = time.time()
        reply_as("smalltalk_hit")
        say("smalltalk", now)
        off = st.get("pose_offer")
        assert off and off["kind"] == "photo" and off["itype"] == "selfie" and not off.get("asked"), off
        e = [x for x in app.log(cid) if x.get("selfie")][-1]
        assert off["entry"] == e["id"], (off, e["id"])
        print("メッセージの返事の自撮り: OK")

        reset()
        reply_as("selfie_yes")
        say("ask_selfie", now + 60)
        off = st.get("pose_offer")
        assert off and off["itype"] == "selfie" and off.get("asked"), off
        print("ねだった自撮り: OK")

        reset()
        assert not B.together(cid)
        app.act("message", cid, opts={"deliver": True})     # 送ったメッセージの返事が届いた (届くときはこの形)
        off = st.get("pose_offer")
        es = [x for x in app.log(cid) if x.get("selfie")]
        assert es and es[-1]["action"] == "message", es[-1:]
        assert off and off["itype"] == "selfie" and off["entry"] == es[-1]["id"] and not off.get("asked"), off
        print("メッセージを送るコマンドの返事の自撮り: OK")

        # ---- 2. 帯の文と選び方は写メと同じ
        v = app.posing.pending_view(char, st)
        assert v["label"] == "自撮りを送ってきた（感想は？）" and v["apart"], v
        assert [c["id"] for c in v["choices"]] == [k for k, _ in PO.REACTIONS], v["choices"]
        st["pose_offer"] = dict(st["pose_offer"], itype="pose")
        assert app.posing.pending_view(char, st)["label"] == "写真を送ってきた（感想は？）"
        print("帯と選び方: OK")

        # ---- 3. ほかの返事待ちを上書きしない
        held = {"kind": "photo", "itype": "outfit", "item": "x", "name": "服", "t": now, "until": now + 999, "entry": "e0"}
        st["pose_offer"] = dict(held)
        reply_as("smalltalk_hit")
        say("smalltalk", now + 120)
        assert st["pose_offer"] == held, st["pose_offer"]
        print("上書きしない: OK")

        # ---- 4. 感想を返す: reacted が動き, トークに返事. ねだった自撮りは専用の言い方
        def answer(asked, choice, res, how="reply"):
            reset()
            st["pose_offer"] = {"kind": "photo", "itype": "selfie", "item": "", "name": "自撮り", "t": now, "until": now + SO.PHOTO_WAIT,
                                "entry": "e1", **({"asked": True} if asked else {})}
            st["showy"] = {"v": 0.5, "t": now, "since": now - 99}
            judge = app.posing.judge
            app.posing.judge = lambda *a, **k: res
            calls = []
            reacted = app.showoff.reacted
            app.showoff.reacted = lambda c, s, h, n: (calls.append(h), reacted(c, s, h, n))
            m0 = st["params"]["mood"]
            try:
                e = app.posing.answer(char, st, choice if how == "reply" else "later", now, random.Random(5))
            finally:
                app.posing.judge = judge
                app.showoff.reacted = reacted
            return e, calls, st["params"]["mood"] - m0

        e, calls, dm = answer(False, "praise", "good")
        assert calls == ["good"] and st["pose_offer"] is None and st["showy"].get("praised") == now, calls
        assert e["reply"] == {"kind": "praise", "result": "good"}
        assert any(x["kind"] == "photo_react" and x["who"] == "her" for x in app.chat.thread(cid)["items"]), "トークに返しが残る"
        e, calls, dm = answer(True, "praise", "good")
        want = app.persona_text(char, "pose.asked.good") or PO.LINES["pose.asked.good"]
        assert want.strip("。")[:6] in e["text"], (want, e["text"])
        e, calls, dm = answer(True, "tease", "bad")
        want = app.persona_text(char, "pose.asked.flat") or PO.LINES["pose.asked.flat"]
        assert want[:6] in e["text"], (want, e["text"])
        print("感想を返す: OK | %s" % e["text"])

        # ---- 5. ねだった自撮りに褒めない感想は, ふつうより下がりが大きい
        _, _, d_plain = answer(False, "tease", "bad")
        _, _, d_asked = answer(True, "tease", "bad")
        assert d_asked < d_plain < 0, (d_plain, d_asked)
        _, _, n_plain = answer(False, "tease", "neutral")
        _, _, n_asked = answer(True, "tease", "neutral")
        assert n_asked < n_plain, (n_plain, n_asked)
        print("ねだった自撮りの重さ: OK | よくない %.1f → %.1f / ふつう %.1f → %.1f" % (d_plain, d_asked, n_plain, n_asked))

        # ---- 6. 返さない: ignored. ねだった自撮りだけ機嫌が下がる
        _, calls, dm = answer(False, None, None, how="later")
        assert calls == ["ignored"] and dm == 0, (calls, dm)
        _, calls, dm = answer(True, None, None, how="later")
        assert calls == ["ignored"] and dm < 0, (calls, dm)
        print("返さない: OK | ねだった自撮り %.1f" % dm)

        # ---- 7. 待ちが過ぎた: ignored (離れているときの見回りで)
        for asked in (False, True):
            reset()
            st["pose_offer"] = {"kind": "photo", "itype": "selfie", "item": "", "name": "自撮り", "t": now, "until": now + 10,
                                "entry": "e2", **({"asked": True} if asked else {})}
            m0 = st["params"]["mood"]
            app.showoff.photo_live(char, st, now + 11)
            assert st["pose_offer"] is None
            assert (st["params"]["mood"] < m0) == asked, (asked, st["params"]["mood"], m0)
        print("待ちが過ぎた: OK")

        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
