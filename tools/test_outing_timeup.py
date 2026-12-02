"""お出かけの時間切れ (core/parting.py end_live / timeup. 11/29 の不具合: 黙って解散して, 町から一人で歩き出していた).
- 時間が来る END_WARN 前に一度だけ, 相手から「そろそろ帰る？」(leave_time). 早すぎる時刻・二度目は出ない
- 「うん、帰ろう」: 解散する (相手から言い出したので引き止めない)
- 「もう少しだけいない？」: いたい見込みがあれば延びる (END_MORE. もう一度言い出せる) / くたくたなら, それでも帰る
- 返事のないまま時間が来た: 別れの一言を残して解散し, 帰りは出かけた先から (町ではなく)
- 泊まる約束・同居は対象外 (別れないので)
- 既存のセーブ (warned の無い一時シーン) にも効く
(一時データ)

    python tools/test_outing_timeup.py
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
from core import engine, geo as G, parting as PT, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)
APPT = {"appointment": "test"}


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("時間切れ")
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        B = app.bonds
        B.set_stage(cid, "visit")
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=False)
        app.life.player_state()["money"] = 100000
        PT.CUT_FIXED = 0.0                     # 相手からの早めの切り上げは起こさない (別の話)
        assert app.presence.find("leave_time"), "既定の働きかけが既存のセーブに足されていない"

        def meet(**params):
            PT.FIXED = None
            st["cooldowns"], st["override"], st["approach"] = {}, None, None
            st.pop("part_hold", None)
            st.pop("part_her", None)
            if B.mode(cid):
                B.end(go_home=False)
            app.presence.back(time.time())
            app.set_params(dict({"affection": 75, "mood": 75, "energy": 80, "loneliness": 30, "trust": 60}, **params), cid)
            app.act("cafe", cid, opts=APPT)
            assert B.mode(cid) == "meet"
            ov = st["override"]
            assert ov and ov.get("outing") and ov.get("place"), ov
            ov.pop("arrive", None)
            return ov

        def last_entry():
            return app.log_entry(st["last_auto"]["id"], cid)[1]

        # ---- 1. 言い出すのは時間が近いときに一度だけ
        ov = meet()
        now = time.time()
        ov["until"] = now + PT.END_WARN + 120
        assert app.parting.end_live(char, st, now) is None, "早すぎる"
        ov["until"] = now + PT.END_WARN - 60
        e = app.parting.end_live(char, st, now)
        assert e and (st.get("approach") or {}).get("id") == "leave_time", st.get("approach")
        ask = e["text"]
        st["approach"] = None
        assert app.parting.end_live(char, st, now + 30) is None, "二度目が出た"
        print("言い出す: OK | 「%s」" % ask)

        # ---- 2. 「うん、帰ろう」: 解散 (引き止めない)
        ov = meet()
        ov["until"] = time.time() + 300
        app.parting.end_live(char, st, time.time())
        r = app.answer_approach("accept", cid)
        assert B.mode(cid) is None, B.mode(cid)
        print("うん、帰ろう: OK | 「%s」" % ((r or {}).get("entry") or {}).get("text", ""))

        # ---- 3. 「もう少しだけいない？」: いたいなら延びる. 延びたあと, また言い出せる
        ov = meet()
        ov["until"] = u0 = time.time() + 300
        app.parting.end_live(char, st, time.time())
        rnd = random.random
        random.random = lambda: 0.0           # 応じる側に倒す (見込みは want しだい)
        try:
            app.answer_approach("later", cid)
        finally:
            random.random = rnd
        ov = st["override"]
        assert B.mode(cid) == "meet" and ov["until"] >= u0 + PT.END_MORE - 1 and ov.get("more") == 1, ov
        stay_text = last_entry()["text"]
        now2 = ov["until"] - PT.END_WARN + 30
        assert app.parting.end_live(char, st, now2), "延びたあとに言い出さない"
        st["approach"] = None
        print("引き止めて延びた: OK | 「%s」" % stay_text)

        # ---- 4. くたくたなら, 引き止めてもそれでも帰る
        ov = meet(energy=15)
        ov["until"] = time.time() + 300
        app.parting.end_live(char, st, time.time())
        app.answer_approach("later", cid)
        assert B.mode(cid) is None, B.mode(cid)
        print("それでも帰る: OK | 「%s」" % last_entry()["text"])

        # ---- 5. 返事がないまま時間が来た: 別れの一言を残して, 出かけた先から帰る
        inst, G.INSTANT = G.INSTANT, False
        try:
            for mood, key in ((80, "leave.timeup"), (40, "leave.timeup_flat")):
                ov = meet(mood=mood)
                app.set_params({"mood": mood}, cid)
                place = ov["place"]
                ov["until"] = time.time() + 300
                app.parting.end_live(char, st, time.time())
                ov["until"] = time.time() - 1
                app.tick(cid, time.time())       # 時間が来た: まず「じゃあ, 帰るね」(A71)
                assert B.mode(cid) == "meet" and (st.get("approach") or {}).get("id") == "leave_door_meet", st.get("approach")
                st["override"]["until"] = time.time() - 1      # 返事がないまま待ちが過ぎた
                app.tick(cid, time.time())
                assert B.mode(cid) is None and not st.get("approach"), (B.mode(cid), st.get("approach"))
                e = last_entry()
                line = app.parting.cut_line(char, key)
                assert e.get("approach") == "leave_time" and ("{" in line or e["text"] == line), (key, e["text"], line)
                p = app.presence.rec()
                assert p.get("mode") == "out" and (p.get("travel") or {}).get("from") == place, (place, p.get("travel"))
                print("時間切れ (%s): OK | 「%s」 %s から家へ" % (key, e["text"], place))
                app.presence.back(time.time())
        finally:
            G.INSTANT = inst

        # ---- 6. 「帰る？」に返事をしないまま自分で解散した: 返事待ちは残らない
        meet()
        st["override"]["until"] = time.time() + 300
        app.parting.end_live(char, st, time.time())
        PT.FIXED = "ok"
        app.act("go_home", cid)
        PT.FIXED = None
        assert B.mode(cid) is None and not st.get("approach"), st.get("approach")
        print("自分で解散: OK (返事待ちは消えた)")

        # ---- 7. 泊まる約束 / 同居は対象外
        ov = meet()
        ov["until"] = time.time() + 300
        sb = B.stay_back
        B.stay_back = lambda c, t: "visit"
        try:
            assert app.parting.end_live(char, st, time.time()) is None
        finally:
            B.stay_back = sb
        print("泊まる約束は対象外: OK")
    finally:
        PT.FIXED = None
        PT.CUT_FIXED = None
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL OK")


if __name__ == "__main__":
    main()
