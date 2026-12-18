"""家にいられる時間の切れ目 (12/01 の不具合: あなたの家に来ていた相手が, 映画が終わると自分の家の「夕飯の支度」の場面になり,
いられる時間が来るとコマンドを押した瞬間に黙って消えた).
- 来ている間の過ごし方 (映画など) が終わったら「あなたの家に遊びに来ている」に戻る (相手の生活の型の場面にならない)
- いられる時間の END_WARN 前に一度だけ「そろそろ帰る」(あなたの家: leave_time_guest / 相手の家: leave_time_visit)
- 「もう少しだけ」: いたいなら延びる / くたくたなら, それでも帰る
- 返事のないまま時間が来た: 別れの一言を残して別れる (機嫌で _flat)
- 泊まり・留守番は対象外
(一時データ)

    python tools/test_home_timeup.py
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
from core import engine, parting as PT, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("家の時間切れ")
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        B = app.bonds
        B.set_stage(cid, "visit")
        PT.CUT_FIXED = 0.0
        for aid in ("leave_time_guest", "leave_time_visit"):
            assert app.presence.find(aid), aid

        def come(mode, **params):
            PT.FIXED = None
            st["cooldowns"], st["override"], st["approach"] = {}, None, None
            for k in ("part_hold", "part_her"):
                st.pop(k, None)
            if B.mode(cid):
                B.end(go_home=False)
            app.presence.back(time.time())
            app.set_params(dict({"affection": 75, "mood": 75, "energy": 80, "loneliness": 30, "trust": 60}, **params), cid)
            now = time.time()
            B.start(cid, mode, now)
            if mode == "guest":
                st["override"] = app._guest_override("invite_home", now)
            assert B.mode(cid) == mode, B.mode(cid)
            return B.with_rec()

        def last_entry():
            return app.log_entry(st["last_auto"]["id"], cid)[1]

        # ---- 1. 映画が終わったら, 来ている場面に戻る
        w = come("guest")
        now = time.time()
        app.act("movie", cid)
        ov = st.get("override") or {}
        assert ov.get("activity") == "movie", ov
        ov["until"] = now - 1
        app.tick(cid, now)
        ov = st.get("override") or {}
        sc = app.scene_at(char, st, __import__("datetime").datetime.fromtimestamp(time.time()))
        assert ov.get("activity") == "guest" and sc["label"] == "あなたの家に遊びに来ている" and sc["location"] == "あなたの家", (ov, sc["label"])
        assert ov["until"] == w["until"], (ov["until"], w["until"])
        print("映画のあと来ている場面に戻る: OK |", sc["label"])

        for mode, ap, part in (("guest", "leave_time_guest", "see_off"), ("visit", "leave_time_visit", "leave_visit")):
            # ---- 2. 言い出すのは時間が近いときに一度だけ
            w = come(mode)
            now = time.time()
            w["until"] = now + PT.END_WARN + 120
            assert app.parting.end_live(char, st, now) is None, "早すぎる"
            w["until"] = now + PT.END_WARN - 60
            e = app.parting.end_live(char, st, now)
            assert e and (st.get("approach") or {}).get("id") == ap, st.get("approach")
            ask = e["text"]
            st["approach"] = None
            assert app.parting.end_live(char, st, now + 30) is None, "二度目が出た"
            print("%s 言い出す: OK | 「%s」" % (mode, ask))

            # ---- 3. 応じる: 別れる (あなたの家なら送る / 相手の家ならあなたが帰る)
            w = come(mode)
            w["until"] = time.time() + 300
            app.parting.end_live(char, st, time.time())
            assert app.parting.cut_action(cid) == part
            PT.FIXED = "ok"
            app.answer_approach("accept", cid)
            PT.FIXED = None
            assert B.mode(cid) is None, B.mode(cid)
            print("%s 応じて別れる: OK" % mode)
            app.presence.back(time.time())

            # ---- 4. 引き止め: いたいなら延びる
            w = come(mode)
            w["until"] = u0 = time.time() + 300
            app.parting.end_live(char, st, time.time())
            rnd = random.random
            random.random = lambda: 0.0
            try:
                app.answer_approach("later", cid)
            finally:
                random.random = rnd
            w = B.with_rec()
            assert B.mode(cid) == mode and w["until"] >= u0 + PT.END_MORE - 1 and w.get("more") == 1, w
            if mode == "guest":
                assert st["override"]["until"] == w["until"], "来ている場面の時間が延びていない"
            assert app.parting.end_live(char, st, w["until"] - PT.END_WARN + 30), "延びたあとに言い出さない"
            st["approach"] = None
            print("%s 引き止めて延びた: OK | 「%s」" % (mode, last_entry()["text"]))

            # ---- 5. くたくた: それでも帰る
            w = come(mode, energy=15)
            w["until"] = time.time() + 300
            app.parting.end_live(char, st, time.time())
            assert app.parting.want(char, st, app.parting.cut_action(cid), time.time()) == 0.0
            rnd = random.random                 # いたい見込みは 0. 応じる見込みの下限 3% を乱数で引かない (0.5 に固定)
            random.random = lambda: 0.5
            try:
                app.answer_approach("later", cid)
            finally:
                random.random = rnd
            assert B.mode(cid) is None, B.mode(cid)
            print("%s それでも帰る: OK | 「%s」" % (mode, last_entry()["text"]))
            app.presence.back(time.time())

            # ---- 6. 返事のないまま時間が来た: 一言を残して別れる
            for mood, key in ((80, "leave.timeup_" + mode), (40, "leave.timeup_%s_flat" % mode)):
                w = come(mode, mood=mood)
                w["until"] = time.time() + 300
                app.parting.end_live(char, st, time.time())
                w["until"] = time.time() - 1
                if mode == "guest":
                    st["override"]["until"] = w["until"]
                app.tick(cid, time.time())       # 時間が来た: まず玄関で「帰るね」(A71)
                door = "leave_door_" + mode
                assert B.mode(cid) == mode and (st.get("approach") or {}).get("id") == door, (B.mode(cid), st.get("approach"))
                w["until"] = time.time() - 1     # 返事がないまま待ちが過ぎた
                if mode == "guest":
                    st["override"]["until"] = w["until"]
                app.tick(cid, time.time())
                assert B.mode(cid) is None and not st.get("approach"), (B.mode(cid), st.get("approach"))
                e = last_entry()
                line = app.parting.cut_line(char, key)
                assert e.get("approach") == ap and ("{" in line or e["text"] == line), (key, e["text"], line)
                print("%s 時間切れ (%s): OK | 「%s」" % (mode, key, e["text"]))
                app.presence.back(time.time())

        # ---- 7. 泊まりは対象外
        w = come("guest")
        w["stay"] = True
        w["until"] = time.time() + 300
        assert app.parting.end_live(char, st, time.time()) is None
        print("泊まりは対象外: OK")
    finally:
        PT.FIXED = None
        PT.CUT_FIXED = None
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL OK")


if __name__ == "__main__":
    main()
