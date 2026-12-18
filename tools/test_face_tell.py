"""スマホで伝えられることを, 会って・会話の中でも (F44. core/facetalk.py の PITCH / engine の tell_free / core/regard.py の parse_free).

- 会って「空いている時間を伝える」: メッセージと同じ記録 (regard の habit.told・枠ごとの覚え) が残る. 選び方が違えば断る (メッセージと同じ確かめ)
- 聞かれていた (「いつ空いてる？」のあと) なら, 反応も効き目もメッセージと同じく「聞かれて答えた」側 (信頼が上がる)
- 会話の中で空いている時間・ほかの人と会うを伝えても, 話は終わらず続き, 同じ記録 (habit.told / told_plan) が残る
- 会話の中で振れるものに, 空いている時間・ほかの人と会う・行かないで / 楽しんで・来客のことが並ぶ (問い詰めるは会話の始まりにならない)
- メッセージの確かめも同じ関数 (msgpick の tell_free が parse_free を通る)
(一時データ, 画像生成なし)

    python tools/test_face_tell.py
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
from core import engine, facetalk as F, hima as H, msgpick, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("会って伝える")
        cid = app.settings["active_character"]
        other = app.new_character("みお")["id"]
        app.bonds.set_stage(cid, "visit")
        app.bonds.set_stage(other, "visit")
        char, st = app.char(cid), app.state(cid)
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=False)
        real_judge = H.judge
        engine.hima_mod.judge = lambda a, c, s, now: (real_judge(a, c, s, now), ("hit", {}))[1]
        FT = app.facetalk

        def fresh():
            app.presence.rec().pop("face", None)
            st["cooldowns"], st["hima"] = {}, {}
            st.pop("nori", None)
            st.pop("told_plan", None)
            st.pop("regard", None)
            if app.bonds.together(cid):
                app.bonds.end(go_home=False)
            app.bonds.start(cid, "guest", time.time())
            app.set_params({"mood": 70, "affection": 75, "trust": 50, "boredom": 50, "loneliness": 50, "sleepiness": 10, "energy": 80}, cid)

        told = {"w4": "ok", "h2": "ok", "w1": "ng"}

        # ---- 1. 会って伝える (会話の外): メッセージと同じ記録
        fresh()
        r = app.act("tell_free", cid, opts={"pick": dict(told)})
        h = app.regard.habit(char, st)
        assert h.get("told", {}).get("what") == told, h.get("told")
        assert app.regard.told_view(char, st)["text"] == app.regard.free_label(told)
        assert "覚えて" in r["entry"]["text"] or r["entry"]["text"], r["entry"]["text"]
        for bad in (None, {}, {"x9": "ok"}, {"w1": "maybe"}, "w1:ok"):
            try:
                app.act("tell_free", cid, opts={"pick": bad})
                raise AssertionError("選び方が違うのに伝えられた: %r" % (bad,))
            except ValueError:
                pass
        print("会って伝える: OK | %s" % r["entry"]["text"])

        # ---- 2. 聞かれていた: 反応も効き目も「聞かれて答えた」側
        fresh()
        app.regard.habit(char, st)["free_asked"] = time.time() - 600
        t0 = st["params"]["trust"]
        r = app.act("tell_free", cid, opts={"pick": dict(told)})
        assert st["params"]["trust"] > t0, (t0, st["params"]["trust"])
        fresh()
        t0 = st["params"]["trust"]
        app.act("tell_free", cid, opts={"pick": dict(told)})
        assert st["params"]["trust"] == t0, "聞かれていなければ信頼は動かない"
        print("聞かれていた: OK | %s" % r["entry"]["text"])

        # ---- 3. 会話の中で伝える: 話は続き, 同じ記録
        fresh()
        r = app.act("talk", cid)
        assert r.get("face") and FT.rec(), r.get("face")
        ids = FT.pitch_ids(char, st, FT.rec())
        for k in ("tell_free", "tell_plan", "bind_stay", "bind_fun", "vm_ask", "vm_joke", "vm_press"):
            assert k in ids and k in F.PITCH_SAID, k
        assert "vm_press" not in F.OPENERS and "tell_free" in F.OPENERS
        r = app.face_pitch("tell_free", lambda: app.act("tell_free", cid, opts={"pick": dict(told), "in_talk": True}))
        assert FT.rec() and not r.get("face_ended"), "話は続く"
        assert app.regard.habit(char, st).get("told", {}).get("what") == told
        assert any("空いている時間を伝えた" in x["text"] for x in FT.rec()["log"] if x["who"] == "me"), FT.rec()["log"][-3:]
        FT.rec()["next"] = time.time()
        r = app.face_pitch("tell_plan", lambda: app.act("tell_plan", cid, opts={"pick": "%s|meal" % other, "in_talk": True}))
        assert FT.rec() and not r.get("face_ended"), "話は続く"
        tp = (st.get("told_plan") or {}).get(other) or []
        assert tp and tp[-1]["what"] == "meal", st.get("told_plan")
        print("会話の中で伝える: OK | 話は続く・記録はメッセージと同じ")

        # ---- 4. メッセージの確かめも同じ関数
        assert msgpick.check_extra(app, "tell_free", {"free": dict(told)}, cid)["free"] == told
        try:
            app.chat.send(cid, "tell_free", {"free": {"w1": "maybe"}})
            raise AssertionError("メッセージで選び方が違うのに送れた")
        except ValueError:
            pass
        print("メッセージの確かめ: OK")

        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
