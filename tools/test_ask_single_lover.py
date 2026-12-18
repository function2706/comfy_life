"""F43: あなたと付き合っている相手には「恋人がいるか聞く」(ask_single) を出さない (一時データ).

4 つの入口 (会って = コマンドの可否 / 会話の中 = 会っての可否を見る / スマホ = chat の種類の欄と送信 / 電話 = 振れるもの と振る) を,
付き合う前 → 付き合っている → 別れたあと で突き合わせる. 判定は manners.ask_single_ok 1 つ.
数秒 (くじは回さない).

    python tools/test_ask_single_lover.py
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
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(43)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("恋人がいるか聞く")
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=False)
        app._call_missed = lambda *a, **k: None
        app.make_icon = lambda *a, **k: None
        PT = app.phonetalk
        ps = app.life.player_state()

        def chat_kinds():
            v = app.chat.thread(cid)
            return {k for g in v["groups"] for k in g["kinds"]}

        def apart():
            app.bonds.set_stage(cid, "contact")
            if app.bonds.together(cid):
                app.bonds.end()
            assert not app.bonds.together(cid)

        def face_ok():
            app.bonds.set_stage(cid, "live")
            assert app.bonds.together(cid)
            st["cooldowns"] = {}
            return app.available(char, st, engine.datetime.now()).get("ask_single", {}).get("ok")

        def check(lover):
            want = not lover
            assert app.manners.ask_single_ok(cid) is want
            # 会って (会話の中の「振る」も, この可否で出し分ける: static/app.js の pitchBox)
            assert bool(face_ok()) is want, app.available(char, st, engine.datetime.now()).get("ask_single")
            st["single_ask"], st["cooldowns"] = [], {}
            if want:
                assert app.act("ask_single", cid)["entry"]["text"]
            else:
                try:
                    app.act("ask_single", cid)
                    raise AssertionError("付き合っている相手に会って聞けた")
                except ValueError:
                    pass
            # 電話: 振れるものの一覧
            assert ("ask_single" in PT.pitch_ids(char, st, {})) is want
            # スマホ: 種類の欄と送信
            apart()
            assert ("ask_single" in chat_kinds()) is want, chat_kinds()
            st["single_ask"], st["cooldowns"] = [], {}
            st.pop("msg_pending", None)
            if want:
                app.chat.send(cid, "ask_single")
            else:
                try:
                    app.chat.send(cid, "ask_single")
                    raise AssertionError("付き合っている相手にスマホで聞けた")
                except ValueError:
                    pass
            st.pop("msg_pending", None)
            # 電話で振る (通話を始めて ask_single)
            app.presence.rec().pop("call", None)
            r = app.phone_call(cid, "smalltalk")
            assert r.get("call"), r
            PT.rec().pop("beat", None)
            PT.rec()["next"] = time.time() + 60
            if want:
                out = app.call_pitch("ask_single")
                assert "call" in out or "ended" in out, out
            else:
                try:
                    app.call_pitch("ask_single")
                    raise AssertionError("付き合っている相手に電話で聞けた")
                except ValueError:
                    pass
            app.presence.rec().pop("call", None)

        apart()
        check(lover=False)
        print("付き合う前: 4 つの入口とも出る")
        now = time.time()
        ps["bonds"].setdefault(cid, {})["lover"] = now
        assert app.love.lover(cid)
        check(lover=True)
        print("付き合っている: 4 つの入口とも出ない")
        app.love.end(cid, time.time(), "player", plan=False)
        assert not app.love.lover(cid)
        check(lover=False)
        print("別れたあと: また出る")
        print("OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
