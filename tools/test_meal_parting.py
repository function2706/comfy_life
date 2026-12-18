"""料理待ち・食事中の扱い (S100 = F27・F28. core/body.py meal_state / core/parting.py meal_hold・meal_defer).
- あなたが作るのを相手が待っている間は、予定が食事どきでも相手の場面は「料理ができるのを待っている」
  (食べている語なし・busy でない)。店で料理を待っている間も食べている場面にならない
- 食事中・料理待ちの間は、切り上げ・「そろそろ帰る？」を食べ終わるまで延ばす。時間切れも延ばす
- よっぽど帰りたいとき (体調が悪い等) は食事中でも言い出す
- 食べ終われば、延ばした分が言い出せる (見込みは消えない)
- 帰りたがる強さ meal_urgent は値に比例して増え、しきいで段に跳ばない (F41)。ふつうの状態では 0 (必ず延ばす)
- 効いてはいけない所: 食べ終えた食事・ほかの人との店・ほかの人へ作っている料理・終わった「作ってもらう」は食事の途中にしない (F41)
(一時データ)

    python tools/test_meal_parting.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import engine, parting as PT, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)
APPT = {"appointment": "test"}


def main():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("食事中")
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        B = app.bonds
        B.set_stage(cid, "visit")
        app.life.player_state()["money"] = 100000
        PT.CUT_FIXED = 0.0

        def meet(**params):
            st["cooldowns"], st["override"], st["approach"] = {}, None, None
            st.pop("part_hold", None)
            st.pop("part_her", None)
            st.pop("cut", None)
            st.pop("cook_by", None)
            if B.mode(cid):
                B.end(go_home=False)
            app.presence.back(time.time())
            rec = app.presence.rec()
            for k in ("meal", "dine", "solo"):
                rec.pop(k, None)
            app.presence.save()
            app.set_params(dict({"affection": 75, "mood": 75, "energy": 80, "health": 90,
                                 "sleepiness": 10, "stress": 10, "loneliness": 30, "trust": 60}, **params), cid)
            app.act("cafe", cid, opts=APPT)
            assert B.mode(cid) == "meet"
            ov = st["override"]
            ov.pop("arrive", None)
            return ov

        def set_meal(until, **kw):
            rec = app.presence.rec()
            rec["meal"] = dict({"label": "ご飯", "t": time.time(), "until": until, "with": cid}, **kw)
            app.presence.save()

        # ---- F27: 作ってあげている間、相手は食べていない
        ov = meet()
        now = time.time()
        rec = app.presence.rec()
        rec["mode"] = "busy"
        rec["solo"] = {"kind": "cook", "for": cid, "t": now, "need": 20, "label": "ご飯"}
        app.presence.save()
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), label="夕ごはん", activity="dinner",
                                                pos="eating dinner, dining table", away=False, busy=False, asleep=False)
        try:
            sc = app.scene_at(char, st, datetime.fromtimestamp(now + 60))
        finally:
            app.scheduled_scene = sched
        assert sc["label"] == "料理ができるのを待っている" and not sc["busy"] and "eating" not in sc["pos"], sc
        ms = app.body.meal_state(cid, now + 60, st)
        assert ms and ms["kind"] == "wait" and ms["src"] == "solo", ms
        print("料理待ちの場面: OK | %s / %s" % (sc["label"], sc["pos"]))

        # ---- F28: 食事中は切り上げを延ばし、食べ終われば言い出す
        ov = meet()
        now = time.time()
        set_meal(now + 900)
        st["cut"] = {"since": app.parting.since(cid, st), "at": now - 10, "next": now + 1800}
        assert app.parting.cut_live(char, st, now) is None
        assert st["cut"]["at"] >= now + 900, st["cut"]
        assert not st.get("approach")
        rec = app.presence.rec()
        rec.pop("meal", None)
        app.presence.save()
        e = app.parting.cut_live(char, st, st["cut"]["at"] + 1)
        assert e and (st.get("approach") or {}).get("id", "").startswith("leave_"), st.get("approach")
        print("食事中の切り上げ: OK | 延ばして、食べ終われば言い出す")

        # ---- F28: 店で料理を待っている間も「そろそろ帰る？」を言わない
        ov = meet()
        now = time.time()
        rec = app.presence.rec()
        rec["dine"] = {"place": "cafe", "with": cid, "stage": "food", "t": now, "next": now + 600}
        app.presence.save()
        ov["until"] = now + 300
        assert app.parting.end_live(char, st, now) is None and not st.get("approach")
        rec["dine"]["stage"] = "eat"
        rec["dine"]["next"] = now + 900
        app.presence.save()
        assert app.parting.end_live(char, st, now) is None, "食べている間も言い出さない"
        rec.pop("dine", None)
        app.presence.save()
        assert app.parting.end_live(char, st, now), "食べ終われば言い出す"
        print("食事中のそろそろ帰る: OK")

        # ---- F28: 時間切れは食べ終わるまで延ばす
        ov = meet()
        now = time.time()
        set_meal(now + 900)
        ov["until"] = now - 10
        assert app.parting.meal_defer(char, st, ov, "meet", now)
        assert ov["until"] >= now + 900, ov["until"] - now
        print("食事中の時間切れ: OK | %.0f 分延びた" % ((ov["until"] - now) / 60))

        # ---- F28 例外: よっぽど帰りたい (体調が悪い) なら食事中でも言い出す
        ov = meet(health=20)
        now = time.time()
        set_meal(now + 900)
        assert app.parting.meal_hold(char, st, now) is None
        ov["until"] = now + 300
        assert app.parting.end_live(char, st, now) is None, "「そろそろ帰る？」は時間の声かけ: よっぽどでも食べ終わってから"
        st["cut"] = {"since": app.parting.since(cid, st), "at": now - 10, "next": now + 1800, "why": "sick"}
        e = app.parting.cut_live(char, st, now)
        assert e and st["approach"]["id"] == "leave_sick", st.get("approach")
        want = app.persona_text(char, "ap.leave_sick.call_meal") or PT.MEAL_TEXT["sick"]
        assert e["text"] == app.format_text(want, char, app.scene_at(char, st, datetime.fromtimestamp(now)), datetime.fromtimestamp(now)), e["text"]
        print("よっぽど帰りたい例外: OK | %s" % e["text"])

        # ---- 同居相手でも, ほかの人と食べている食事は「一緒の食事中」にしない
        rec = app.presence.rec()
        rec["meal"] = {"label": "ご飯", "t": now, "until": now + 900, "with": "someone_else"}
        app.presence.save()
        living = B.living
        B.living = lambda: cid
        try:
            assert app.body.meal_state(cid, now, st) is None
        finally:
            B.living = living
        print("ほかの人との食事: OK")

        # ---- F41: 帰りたがる強さは値に比例 (段に跳ばない). ふつうの状態では 0
        meet()
        now = time.time()
        assert app.parting.meal_urgent(char, st, now) == 0.0, app.parting.meal_urgent(char, st, now)
        for key, rng in (("health", range(70, 9, -1)), ("sleepiness", range(60, 101)),
                         ("mood", range(50, -1, -1)), ("stress", range(50, 101))):
            prev = None
            for v in rng:
                st["params"][key] = v
                u = app.parting.meal_urgent(char, st, now)
                if prev is not None:
                    assert u >= prev - 1e-9 and u - prev < 0.05, (key, v, prev, u)
                prev = u
            assert prev > 0.3, (key, prev)
            app.set_params({"affection": 75, "mood": 75, "energy": 80, "health": 90,
                            "sleepiness": 10, "stress": 10, "trust": 60}, cid)
        print("帰りたがる強さの連続: OK")

        # ---- F41: 効いてはいけない所
        ov = meet()
        now = time.time()
        set_meal(now - 10)
        assert app.body.meal_state(cid, now, st) is None and app.parting.meal_hold(char, st, now) is None
        ov["until"] = now - 10
        assert not app.parting.meal_defer(char, st, ov, "meet", now), "食べ終えた食事では延ばさない"
        rec = app.presence.rec()
        rec.pop("meal", None)
        rec["dine"] = {"place": "cafe", "with": "someone_else", "stage": "eat", "t": now, "next": now + 900}
        rec["mode"] = "busy"
        rec["solo"] = {"kind": "cook", "for": "someone_else", "t": now, "need": 20, "label": "ご飯"}
        app.presence.save()
        st["cook_by"] = {"t": now - 3600, "until": now - 60}
        assert app.body.meal_state(cid, now, st) is None, app.body.meal_state(cid, now, st)
        st.pop("cook_by", None)
        for k in ("dine", "solo"):
            rec.pop(k, None)
        rec.pop("mode", None)
        app.presence.save()
        print("効いてはいけない所: OK")

        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
