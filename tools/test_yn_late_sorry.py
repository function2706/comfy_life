"""はい・いいえで答える返し (「肯定する」「否定する」. core/react.py) と, 遅れて来た相手の謝り (許す / まだ許さない. core/quarrel.py).
- 「観た？」「何かあった？ 返事がいつもと違うから……」(文の途中の問いも) には「肯定する」「否定する」が並ぶ (相手の言い分が無くても).
  「何してる？」「どこ？」のような問いや, 問いの無い文面には並ばず, 送ろうとしても断られる
- 相手から来たメッセージ (働きかけ) にも同じく並び, 相手の返しは答えへの返し (chat.react_yes_ans_*) になる. 言い分への肯定とは数え方も別 (続けて肯定した数に入らない)
- 約束に相手が 10 分以上遅れて来ると, 謝ることがある (謝らない人もいる). 謝ったら, 会っている間は「許す / まだ許さない」を選べる.
  10 分未満では謝らない. 別れたあとは出さない
(一時データ. 数秒)

    python tools/test_yn_late_sorry.py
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
from core import engine, quarrel as Q, react as R, store  # noqa: E402
from core import parting as _parting  # noqa: E402
_parting.FIXED = "ok"
from testclock import fix_noon, landed  # noqa: E402

fix_noon(engine)


def main():
    random.seed(11)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("うん")
        cid = app.settings["active_character"]
        app.bonds.set_stage(cid, "contact")
        st, char = app.state(cid), app.char(cid)
        C = app.chat

        # ---- 1. 見分け
        yes = ["📱『何かあった？ 返事がいつもと違うから、ちょっと気になった』", "📱『昨日のドラマ、観た？』", "📱『どうかした？』",
               "📱『いつも忙しいの？』", "📱『今、少し話せる？』", "📱『誰かと一緒？』"]
        no = ["📱『いまなにしてるの？ ちょっとお話ししよ？』", "📱『今どこにいるの？』", "📱『どうだった？』", "📱『今日楽しかった！』",
              "📱『誰と一緒？』", "📱『いつ空いてる？』", "📱『何時に終わるの？』", ""]
        for t in yes:
            assert R.text_yesno(t), t
        for t in no:
            assert not R.text_yesno(t), t
        assert "re_yes" in R.kinds_for("plain", yn=True) and "re_yes" not in R.kinds_for("question")
        assert dict((r[0], r[1]) for r in R.REACTS)["re_yes"] == "肯定する" and R.said("re_no") == "（否定した）"
        print("見分け: OK")

        # ---- 2. トークの「返す」に並ぶ / 並ばないものは送れない
        def reset():
            st.pop("msg_pending", None)
            st["approach"] = None
            st["contacts"], st["reasons"] = [], []
            app.set_params({"mood": 60, "affection": 60, "trust": 50, "loneliness": 40}, cid)

        reset()
        C.add(cid, "her", yes[0], kind="smalltalk", t=time.time())
        ks = C.thread(cid)["groups"][0]["kinds"]
        assert "re_yes" in ks and "re_no" in ks, ks
        C.add(cid, "her", no[0], kind="smalltalk", t=time.time())
        ks = C.thread(cid)["groups"][0]["kinds"]
        assert "re_yes" not in ks and "re_no" not in ks and "re_answer" in ks, ks
        for k in R.YN:
            try:
                C.send(cid, k)
                raise AssertionError("並んでいない返しを送れた")
            except ValueError:
                pass
        C.add(cid, "her", yes[1], kind="smalltalk", t=time.time())
        C.send(cid, "re_no")
        mine = [x for x in C.load(cid)["items"] if x["who"] == "me"][-1]
        assert mine["text"] == R.said("re_no"), mine
        print("トークの返す: OK")

        # ---- 3. 合い方: はい・いいえの問いに肯定・否定は, 「そっか」「了解」よりよく受け取られる
        def rate(kind, n=300):
            got = 0
            for _ in range(n):
                st["params"].update({"mood": 55, "affection": 55, "loneliness": 40})
                got += R.judge(app, char, st, "question", kind)[0] == "good"
            return got / float(n)
        un, uun, sokka = rate("re_yes"), rate("re_no"), rate("re_sokka")
        assert un > sokka + 0.3 and uun > sokka + 0.2, (un, uun, sokka)
        before = dict(st.get("stance") or {})
        for _ in range(5):                                    # 答えとしての肯定は, 続けて肯定した数 (合わせてばかり) に入らない
            key, _, _ = R.land(app, char, st, "re_yes", {"to": {"tone": "question", "t": time.time(), "yn": True}}, time.time(), silent=True)
            assert key.startswith("react_yes_ans_"), key
        assert dict(st.get("stance") or {}) == before, (before, st.get("stance"))
        key, _, _ = R.land(app, char, st, "re_no", {"to": {"tone": "plain", "t": time.time(), "stance": {"sign": 1, "w": 0.5}}}, time.time(), silent=True)
        assert key.startswith("react_no_") and not key.startswith("react_no_ans_"), "言い分への否定は今までの返し"
        print("合い方: OK", round(un, 2), round(uun, 2), round(sokka, 2))

        # ---- 4. 働きかけ (相手から来たメッセージ) への肯定
        seen = 0
        for ap in ("msg_tv", "msg_hot", "msg_cold", "msg_chat", "msg_where"):
            reset()
            try:
                app.force_approach(ap, cid)
            except Exception:
                continue
            if not st.get("approach"):
                continue
            text = [x for x in C.load(cid)["items"] if x["who"] == "her"][-1]["text"]
            ks = C.thread(cid)["groups"][0]["kinds"]
            assert ("re_yes" in ks) == R.text_yesno(text), (ap, text, ks)
            if "re_yes" not in ks:
                try:
                    C.send(cid, "re_yes")
                    raise AssertionError("並んでいない返しを送れた: %s" % text)
                except ValueError:
                    pass
                continue
            r = landed(app, C.send(cid, "re_yes"), cid)
            res = r["entry"]["reply"]["result"]
            key = "chat.react_yes_ans_%s" % res
            assert r["entry"]["text"] == (app.persona_text(char, key) or R.LINES[key]), (ap, r["entry"]["text"])
            seen += 1
        assert seen, "はい・いいえの働きかけが一つも出なかった"
        print("働きかけへの肯定: OK", seen)

        # ---- 5. 遅れて来た相手の謝り
        hits = sum(1 for _ in range(200) if Q.Quarrel.late_sorry(app.quarrel, char, {"params": dict(st["params"])}, 20, time.time()))
        assert 20 < hits < 200, hits                          # 謝る人も, 謝らないこともある
        assert app.quarrel.late_sorry(char, {"params": {}}, 5, time.time()) is None, "10 分未満は謝らない"
        A, P = app.appoint, app.presence
        orig = Q.random.random

        def make(t, plan):
            x = {"id": "x%d" % random.randint(0, 1 << 30), "cid": cid, "t": t, "place": "riverside", "do": "walk", "by": "me",
                 "status": "set", "made": t - 86400, "plan": dict({"noshow": False, "late": 0, "cancel_checked": True}, **plan)}
            A.all().append(x)
            A.save()
            return x

        app.set_params({"affection": 70, "mood": 60, "energy": 80, "sleepiness": 0}, cid)
        for choice, key in (("forgive", "late_forgiven"), ("not_yet", "late_not_forgiven")):
            x = make(time.time() - 60, {"late": 25})
            A.go(x["id"])
            A.live(time.time())
            x["arrived"], x["t"] = time.time() - 30 * 60, time.time() - 30 * 60
            Q.random.random = lambda: 0.0                     # 謝る (会う瞬間だけ)
            try:
                A.live(time.time())
            finally:
                Q.random.random = orig
            assert x["status"] == "met", x["status"]
            text = app.log(cid)[-1]["text"]
            assert "遅れて来た" in text and app.quarrel.line(char, "late_sorry") in text, text
            pv = app.quarrel.pending()
            assert pv and pv["kind"] == "late_sorry" and [c["id"] for c in pv["choices"]] == ["forgive", "not_yet"], pv
            mood = st["params"]["mood"]
            r = app.quarrel.respond(choice)
            assert r["key"] == key and app.quarrel.pending() is None, r
            assert (st["params"]["mood"] >= mood) if choice == "forgive" else (st["params"]["mood"] < mood), (choice, mood, st["params"]["mood"])
            app.act("go_home", cid)
        # 謝ったまま答えずに別れた: もう出さない
        st["late_sorry"] = time.time()
        assert not app.bonds.together(cid) and app.quarrel.pending() is None
        st.pop("late_sorry")
        # 謝らなかった: 選ぶものは出ない
        x = make(time.time() - 60, {"late": 25})
        A.go(x["id"])
        A.live(time.time())
        x["arrived"], x["t"] = time.time() - 30 * 60, time.time() - 30 * 60
        Q.random.random = lambda: 0.999
        try:
            A.live(time.time())
        finally:
            Q.random.random = orig
        assert x["status"] == "met" and app.quarrel.pending() is None
        app.act("go_home", cid)
        print("遅刻の謝り: OK", hits)
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
