"""一緒にお風呂・一緒に寝る (A101): 泊まっている夜 (相手の家・あなたの家) と同居の家で, 誘う / 誘われる.
core/stay.py の together_why・together_done・allows (添い寝), clean.bathed, presence の willing, intimscene.begin の浴室.
一時データ, 画像生成なし. 数十秒.

  1. 画面で押せる (available の ok) = 本当にできる (act が通る) を総当たり:
     泊まっている / いない × 相手の家 / あなたの家 / 同居 × 相手がくつろいでいる / 入浴中 / 寝ている × 夜 / 昼 (お風呂の時刻) × 入った後
  2. 受けた: あなたは入浴中 (solo の bath. 声はかけない = 黙って始めた扱いにしない)・相手は「一緒にお風呂に入っている」・
     泊まっていれば借りた扱い (もう頼めない・相手は一人で入りに行かない). 入ったあと 5 時間は予定の入浴をしない (勧めて入った・汗で入ったも)
  3. 断られた: どちらも入らない. 相手の値だけ動く. 間隔のあいだは誘えない
  4. 受ける見込み (式のくじ. セーブは書かない): 付き合う前はとても低い (0 ではない)・付き合っていても断られる・好感度で上がる
  5. 添い寝: 泊まっていれば線なしで頼める. 受けたらあなたも寝る (泊まっていても・同居でも別れない). 断られたらあなたは起きたまま
  6. 相手から (bath_together_her / sleep_together_her): 相手が受ける気持ちで, いまできるときだけ出る. 応じたら判定なしで一緒に
  7. 開き直し (App を作り直す): 入った時刻・借りた記録が残る (予定の入浴をしない・もう頼めない)
  8. NSFW の場面を, あなたが入浴中に始めると浴室で始まる

    python tools/test_together.py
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
from core import cond, engine, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)
NIGHT = {"id": "night", "label": "夜", "pos": "", "neg": ""}


def main():
    random.seed(11)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("一緒に")
        B, S = app.bonds, app.stay
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        night = time.time()
        app.phase_at = lambda dt: NIGHT
        late = {"on": True}
        S._bath_time = lambda t: late["on"]
        sched = app.scheduled_scene
        her = {"act": "relax"}

        def scene(c, d):
            s = sched(c, d)
            if her["act"] == "bath":
                return dict(s, activity="bath", label="入浴中", location="浴室", busy=True, asleep=False, away=False)
            if her["act"] == "sleep":
                return dict(s, activity="sleep", label="就寝中", busy=True, asleep=True, away=False)
            return dict(s, activity="relax", label="くつろいでいる", busy=False, asleep=False, away=False, outing=False)
        app.scheduled_scene = scene
        feel = {"v": None}
        real_feel = app.touch_feel

        def touch_feel(c, s, a, ctx, now, record=True):
            return feel["v"] or real_feel(c, s, a, ctx, now, record)
        app.touch_feel = touch_feel

        def fresh(mode="visit", stay=True):
            if B.with_rec():
                B.end(go_home=False)
            app.presence.declare("none", night)
            app.presence.beat(night)
            her["act"] = "relax"
            late["on"] = True
            feel["v"] = None
            st["params"].update(affection=88, trust=80, mood=65, hygiene=70, energy=60, sleepiness=60, health=95)
            st["override"] = None
            st["cooldowns"] = {}
            st.pop("bath_t", None)
            st.pop("touch_asks", None)
            st.pop("approach", None)
            app.body.rec()["clean"] = 40.0
            if mode == "home":
                B.set_stage(cid, "live", night - 86400 * 60)
                return None
            B.set_stage(cid, "visit", night - 86400 * 40)
            B.start(cid, mode, night - 3600)
            w = B.with_rec()
            w["until"] = night + 12 * 3600
            if stay:
                w["stay"] = {"t": night - 1800}
            B.save()
            return w

        def listed(aid):
            return app.available(char, st, datetime.now())[aid]["ok"]

        def tried(aid, f="shy"):
            feel["v"] = f
            try:
                return app.act(aid, cid), None
            except ValueError as e:
                return None, str(e)
            finally:
                feel["v"] = None

        # ---- 1. 押せる = できる (総当たり)
        n = 0
        for mode, stay in (("visit", True), ("guest", True), ("visit", False), ("guest", False), ("home", False)):
            for act in ("relax", "bath", "sleep"):
                for is_late in (True, False):
                    for done in (False, True):
                        for aid in ("bath_together", "sleep_together"):
                            w = fresh(mode, stay)
                            her["act"], late["on"] = act, is_late
                            if done and w is not None:
                                w["bathed"] = night
                                B.save()
                            ok = listed(aid)
                            r, why = tried(aid)
                            assert ok == (r is not None), (mode, stay, act, is_late, done, aid, ok, why)
                            want_bath = (stay or mode == "home") and is_late and act == "relax" and not (done and mode == "visit" and stay)
                            if aid == "bath_together":
                                assert ok == want_bath, (mode, stay, act, is_late, done, ok, why)
                            n += 1
        print("押せる = できる: %d 通り OK" % n)

        # ---- 2. 受けた
        for mode in ("visit", "guest", "home"):
            w = fresh(mode)
            r, why = tried("bath_together", "shy")
            assert r and not why, why
            p = app.presence.rec()
            assert p["mode"] == "busy" and p["solo"]["kind"] == "bath", (mode, p)
            assert not p.get("untold"), "一緒に入るので, 黙って始めた扱いにしない"
            sc = app.scene_at(char, st, datetime.fromtimestamp(time.time()))
            assert sc["activity"] == "bath" and "一緒" in sc["label"], sc
            assert st.get("bath_t")
            if mode == "visit":
                assert w.get("bathed") and w.get("her_bath")
                assert S._bath_why(w, time.time()), "借りた扱い"
            if mode != "home":
                assert B.mode(cid) == mode, "別れない"
            print("受けた (%s): %s / %s" % (mode, r["entry"]["text"] if r.get("entry") else r.get("text", ""), sc["label"]))
            # 一緒に入ったあと: 予定の入浴の時間になっても入りに行かない (5 時間)
            app.presence.declare("none", time.time())
            st["override"] = None
            her["act"] = "bath"
            sc = app.scene_at(char, st, datetime.fromtimestamp(time.time()))
            assert sc["activity"] != "bath", ("もう入った", sc)
            if mode != "home":
                assert S.live(cid, time.time()) is None, "一人で入りに行く一言は出さない"
            sc = app.scene_at(char, st, datetime.fromtimestamp(time.time() + 6 * 3600))
            assert sc["activity"] == "bath", "5 時間を過ぎれば, またいつもどおり"
        fresh("home")
        r, _ = tried("bath", "shy")        # 勧めて入った (お風呂を勧める) も
        assert st.get("bath_t"), "勧めて入った時刻"
        fresh("home")
        st["params"]["hygiene"] = 5
        st["clean_bath"] = 0
        her["act"] = "relax"
        assert app.clean.want_bath(char, st, time.time()) and st.get("bath_t"), "汗で入った時刻"
        print("入ったあとの予定の入浴: しない (一緒に・勧めて・汗で) / 5 時間後は戻る: OK")

        # ---- 3. 断られた
        for f in ("refuse", "reluctant", "angry"):
            w = fresh()
            m0 = st["params"]["mood"]
            r, why = tried("bath_together", f)
            assert r and not why
            assert app.presence.rec()["mode"] == "none" and not w.get("bathed") and not st.get("bath_t"), f
            sc = app.scene_at(char, st, datetime.fromtimestamp(time.time()))
            assert sc["activity"] != "bath" or "一緒" not in sc["label"], sc
            assert st["params"]["mood"] <= m0, "相手の値だけ動く"
            assert app.available(char, st, datetime.now())["bath_together"]["cooldown"] > 0, "間隔のあいだは誘えない"
            print("断られた (%s): %s" % (f, r["entry"]["text"]))

        # ---- 4. 受ける見込み (式のくじ. 記録しない)
        ctx = app.context(char, st, datetime.now())

        def rate(aid, aff, trust, mood, lover, k=3000):
            st["params"].update(affection=aff, trust=trust, mood=mood)
            real_lover = app.love.lover
            app.love.lover = lambda c: lover
            try:
                c = app.context(char, st, datetime.now())
                ok = sum(real_feel(char, st, app.action(aid), c, night, record=False) in ("eager", "shy") for _ in range(k))
            finally:
                app.love.lover = real_lover
            return ok / float(k)
        for aid in ("bath_together", "sleep_together"):
            fresh()
            pre, lov, lov_hi = rate(aid, 85, 75, 60, False), rate(aid, 85, 75, 60, True), rate(aid, 98, 95, 70, True)
            fresh("home")                       # 同居していて, いちばん親しく機嫌がいい (付き合う前)
            pre_max = rate(aid, 100, 100, 100, False)
            assert pre < 0.02 and 0 < pre_max < lov_hi, (aid, pre, pre_max, lov_hi)
            assert 0.05 < lov < lov_hi < 1.0, (aid, lov, lov_hi)
            print("受ける見込み (%s. 照れ %s): 付き合う前 %.3f (同居でいちばん親しく機嫌がいい %.2f) / 付き合っている %.2f / とても親しい %.2f"
                  % (aid, app.traits(char).get("modesty"), pre, pre_max, lov, lov_hi))
        assert "touch_asks" not in st, "見込みを測っても, 頼んだ記録は残さない"

        # ---- 5. 添い寝
        for mode in ("visit", "guest", "home"):
            fresh(mode)
            st["params"].update(affection=60, trust=50)
            assert listed("sleep_together"), "線で決め打ちしない"
            r, why = tried("sleep_together", "shy")
            assert r and not why, why
            assert app.presence.rec()["mode"] == "sleep", (mode, app.presence.rec())
            if mode != "home":
                assert B.mode(cid) == mode and S.staying(cid), "泊まっていれば寝ても別れない"
            else:
                assert B.living() == cid
            sc = app.scene_at(char, st, datetime.fromtimestamp(time.time()))
            assert sc["asleep"], sc
            print("添い寝 (%s): %s" % (mode, r["entry"]["text"]))
            fresh(mode)
            r, _ = tried("sleep_together", "refuse")
            assert app.presence.rec()["mode"] == "none", "断られたら, あなたは起きたまま"
        w = fresh("visit", stay=False)
        assert not listed("sleep_together")

        # ---- 6. 相手から
        for apid, aid in (("bath_together_her", "bath_together"), ("sleep_together_her", "sleep_together")):
            ap = app.presence.find(apid)
            for mode, stay, f, want in (("visit", True, "shy", True), ("visit", True, "refuse", False), ("visit", False, "shy", False),
                                        ("home", False, "eager", True), ("guest", True, "reluctant", False)):
                fresh(mode, stay)
                st["params"]["sleepiness"] = 70
                c = app.context(char, st, datetime.now())
                feel["v"] = f
                got = cond.check(ap["when"], c) and app.presence._likes_ok(char, st, ap, c, night)
                feel["v"] = None
                assert got == want, (apid, mode, stay, f, got)
            fresh()
            st["params"]["sleepiness"] = 70
            st["approach"] = {"id": apid, "t": time.time(), "until": time.time() + 900}
            feel["v"] = "refuse"                                    # 応じたら判定しない (誘ったのは相手)
            r = app.answer_approach("accept", cid)
            feel["v"] = None
            mode = app.presence.rec()["mode"]
            assert mode == ("busy" if aid == "bath_together" else "sleep"), (apid, mode)
            print("相手から (%s): %s → %s" % (apid, ap["text"], (r.get("entry") or {}).get("text", "")))

        # ---- 7. 開き直し
        w = fresh()
        tried("bath_together", "shy")
        app.presence.declare("none", time.time())
        st["override"] = None
        app.save_state(cid)
        app2 = engine.App()
        app2.phase_at = lambda dt: NIGHT
        app2.scheduled_scene = scene
        st2 = app2.state(cid)
        her["act"] = "bath"
        assert st2.get("bath_t") and app2.scene_at(app2.char(cid), st2, datetime.now())["activity"] != "bath"
        assert app2.bonds.with_rec().get("bathed")
        print("開き直し: OK")

        # ---- 8. NSFW: あなたが入浴中に始めると浴室で
        app.save_settings({"nsfw": True})
        app.save_character(dict(char, age=24))
        char = app.char(cid)
        fresh()
        tried("bath_together", "shy")
        st = app.state(cid)
        app.intimscene.begin(char, st, "shy", "you", time.time())
        c = app.intimscene.rec()
        assert c and c["at"] == "bathroom", c and c.get("at")
        app.intimscene.interrupt(time.time(), "other")
        app.presence.declare("none", time.time())
        app.intimscene.begin(char, st, "shy", "you", time.time())
        assert app.intimscene.rec()["at"] is None, "ふだんは寝室"
        app.intimscene.interrupt(time.time(), "other")
        print("NSFW の場面: 入浴中なら浴室で / ふだんは寝室: OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL OK")


if __name__ == "__main__":
    main()
