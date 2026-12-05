"""清潔さ (S67 = A62. core/clean.py・core/body.py の clean・core/care.py の sick_scene).

相手: 汗をかく場面 (お出かけ × 行き先・暑い外・手伝い) で清潔が早く下がる / 汚れが気になる人ほど早くお風呂に入る (一言は
そばにいるときだけ. 来ているときは「シャワー借りても」. 3 時間に一度) / 気になる人ほど不潔でストレスの向かう先が上がる /
寝込んだ日はお風呂を休み, 軽い不調なら入る / 元気が無い日に気にしない人ほど飛ばす (その日のくじで決まる).
あなた: 起きている間・動くと下がる / お風呂で戻る / 体調 3・体力が低い・家にいないと入れない / 閉じていた間は寝る前に入る /
言葉だけ出る. 気づかれ方: 気にしない人は言わない / 気になる人は言う (一日に一度) / スキンシップで顔をそむける.

    python tools/test_clean.py
"""
import collections
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from core import body as body_mod, clean as clean_mod, engine, season, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)
REAL_TEMP = season.temp


def fixed(t):
    season.temp = lambda dt, wx=None: float(t)
    season.day_range.cache_clear()


def main():
    random.seed(67)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("清潔")
        C, B = app.clean, app.body
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        tr0 = dict(app.traits(char))
        now = time.time()

        def with_neat(neat, approach=None):
            tr = dict(tr0, neat=neat)
            if approach is not None:
                tr["approach"] = approach
            app.traits = lambda c, tr=tr: tr

        # ---- 1. 汗: お出かけ × 行き先の大変さ・暑い外・手伝い
        fixed(20)
        home = {"activity": "relax", "away": False, "outing": False}
        assert C.sweat_rate(char, st, home, now) == 0
        st["override"] = {"place": "park", "until": now + 3600, "outing": True}
        park = C.sweat_rate(char, st, dict(home, outing=True), now)
        st["override"]["place"] = "mountain"
        mountain = C.sweat_rate(char, st, dict(home, outing=True), now)
        assert 0 < park < mountain, (park, mountain)
        fixed(33)
        hot = C.sweat_rate(char, st, dict(home, outing=True), now)
        assert hot > mountain
        st["override"] = None
        assert C.sweat_rate(char, st, dict(home, away=True), now) > 0          # 暑い日の行き帰り
        fixed(20)
        assert C.sweat_rate(char, st, dict(home, away=True), now) == 0
        assert C.sweat_rate(char, st, dict(home, activity="help"), now) == clean_mod.SWEAT_HELP
        # 進め方に入っている: 山のお出かけの 2 時間は, 家の 2 時間より清潔が下がる
        drops = {}
        for pl in (None, "mountain"):
            st["params"]["hygiene"] = 90.0
            st["override"] = {"activity": "outing", "label": "山", "place": pl, "outing": True, "until": now + 7200} if pl else None
            st["last_tick"] = now - 7200
            app.tick(cid, now)
            drops[pl] = 90.0 - st["params"]["hygiene"]
        st["override"] = None
        assert drops["mountain"] > drops[None] + 10, drops
        print("汗: 公園 %.1f / 山 %.1f / 真夏の山 %.1f (1 時間) ・山の 2 時間で −%.0f (家なら −%.0f)" % (park, mountain, hot, drops["mountain"], drops[None]))

        # ---- 2. すぐ流したい: 気になる人ほど高い清潔で入る. 一言はそばにいるときだけ. 3 時間に一度
        app.bonds.set_stage(cid, "live")
        app.presence.declare("none")
        app.presence.rec()["beat"] = app.presence.rec()["input"] = now
        got = {}
        for neat in (-8, 0, 8):
            with_neat(neat)
            for hyg in (70, 50, 35, 20):
                st["params"]["hygiene"] = float(hyg)
                st["override"] = None
                st["clean_bath"] = 0
                st["params"]["energy"] = 60.0
                k = C.want_bath(char, st, now)
                got[(neat, hyg)] = k
                assert (k is not None) == (hyg < 30 + 35 * clean_mod.fussy(app, char)), (neat, hyg, k)
                if k:
                    assert st["override"]["activity"] == "bath" and k == "bath_first"
        assert got[(8, 50)] and not got[(-8, 50)] and got[(-8, 20)]
        assert C.want_bath(char, st, now + 600) is None            # 3 時間に一度
        st["override"] = None
        st["clean_bath"] = 0
        app.presence.declare("out")
        st["params"]["hygiene"] = 10.0
        assert C.want_bath(char, st, time.time()) == "quiet"       # あなたがいない: 黙って入る
        app.presence.declare("none")
        app.presence.rec()["beat"] = app.presence.rec()["input"] = now
        st["override"] = None
        st["clean_bath"] = 0
        m0 = app.bonds.mode
        app.bonds.mode = lambda c, t=None: "guest"
        st["override"] = {"activity": "guest", "until": now + 7200}
        assert C.want_bath(char, st, now) == "borrow" and "借り" in C.line(char, "clean.borrow")
        app.bonds.mode = m0
        st["override"] = None
        print("すぐ流したい: OK", {k: v for k, v in got.items() if v})

        # ---- 3. 不潔のストレス: 気になる人ほど大きい. 清潔 40 以上では無い
        with_neat(8)
        hi = C.stress_add(char, 10)
        with_neat(-8)
        lo = C.stress_add(char, 10)
        assert hi > 10 and lo == 0 and C.stress_add(char, 50) == 0, (hi, lo)

        # ---- 4. お風呂を飛ばす日: 寝込んだ日は休む, 軽い不調なら入る. 元気が無い日は気にしない人ほど飛ばす
        bath = {"activity": "bath", "label": "入浴中", "asleep": False, "away": False}
        st["ill"] = {"level": 1, "t0": now - 3600, "until": now + 86400}
        assert app.care.sick_scene(char, st, dict(bath), now)["activity"] == "bath"
        st["ill"]["level"] = 2
        assert app.care.sick_scene(char, st, dict(bath), now)["activity"] == "sick"
        st.pop("ill")
        st["params"]["energy"] = 60.0
        assert C.skip_bath(char, st, dict(bath), now)["activity"] == "bath"
        st["params"]["energy"] = 8.0
        skips = {}
        for neat in (-8, 8):
            with_neat(neat)
            skips[neat] = sum(C.skip_bath(char, st, dict(bath), now + d * 86400)["activity"] == "bath_skip" for d in range(400))
            assert C.skip_bath(char, st, dict(bath), now) == C.skip_bath(char, st, dict(bath), now + 60)     # 同じ日は同じ
        assert 0.6 * 400 < skips[-8] and 0.12 * 400 < skips[8] < 0.4 * 400, skips
        st["params"]["energy"] = 60.0
        print("飛ばす日 (元気が無い日 400 日): 気にしない %d / 気になる %d" % (skips[-8], skips[8]))

        # ---- 5. あなた: 起きている間・動くと下がる. お風呂で戻る. 入れないとき
        b = B.rec()
        assert b["clean"] == 80.0
        b["clean"] = 80.0
        B.step(now, 10, "here")
        quiet = 80.0 - b["clean"]
        b["clean"] = 80.0
        B.add_exercise(60)
        assert 80.0 - b["clean"] > 5
        assert abs(quiet - 12) < 0.5, quiet
        b["clean"] = 20.0
        assert "汗くさい" in B.view()["health"]["clean"]
        r = app.solo.start("bath")
        assert r["started"] == "bath", r
        app.presence.rec()["since"] -= 20 * 60
        res = app.come_back()["solo"]
        assert B.clean() >= 99 and "お風呂" in res["text"], (B.clean(), res)
        assert B.view()["health"]["clean"] == "さっぱりしている"
        for c, w in ((29, "汗くさい"), (30, "汗ばんで"), (49, "汗ばんで"), (50, "気にならない"), (79, "気にならない"), (80, "さっぱり")):
            assert w in B.clean_word(c), (c, B.clean_word(c))      # どの値でも何か出る (空にしない)
        ps = app.life.player_state()
        ps["stamina"] = 5.0
        assert B.bath_why() and "疲れ" in B.bath_why()
        try:
            app.solo.start("bath")
            raise AssertionError("疲れきっていても入れる")
        except ValueError:
            pass
        ps["stamina"] = 60.0
        b["health"]["level"] = 3
        assert "寝込む" in B.bath_why()
        b["health"]["level"] = 0
        assert B.bath_why(home=False)
        text, ok = B.routine_bath(now, 60.0)
        assert ok and "お風呂" in text
        text, ok = B.routine_bath(now, 3.0)
        assert not ok
        print("あなた: 10 時間で −%.0f・お風呂で 100 / 入れない: 疲れ・寝込む・家の外" % quiet)

        # ---- 6. 気づかれ方: 気にしない人は言わない. 気になる人は言う (一日に一度). はっきり / 言いにくそうに
        app.bonds.set_stage(cid, "live")
        app.presence.declare("none")
        app.presence.rec()["beat"] = app.presence.rec()["input"] = now
        now = time.time()
        app.presence.rec()["beat"] = app.presence.rec()["input"] = now
        b["clean"] = 5.0
        said = collections.Counter()
        for neat, appr in ((-8, 0.5), (8, 0.3)):
            with_neat(neat, appr)
            for d in range(300):
                st.pop("clean_day", None)
                st["params"]["mood"] = 60.0
                k = C.notice(char, st, now)
                said[(neat, k)] += 1
        assert said[(-8, None)] == 300, said
        assert 90 < said[(8, "smell")] < 170, said                        # 同居: はっきり言う
        with_neat(8)
        st.pop("clean_day", None)
        while C.notice(char, st, now) is None:
            st.pop("clean_day", None)
        assert C.notice(char, st, now + 60) is None                 # 一日に一度
        app.bonds.set_stage(cid, "contact")
        m0 = app.bonds.mode
        app.bonds.mode = lambda c, t=None: "guest"
        with_neat(8, 0.2)
        st.pop("clean_day", None)
        mood0 = st["params"]["mood"]
        assert C.say_smell(char, st, now) == "smell_soft" and st["params"]["mood"] < mood0
        app.bonds.mode = m0
        b["clean"] = 60.0
        st.pop("clean_day", None)
        assert C.notice(char, st, now) is None                      # きれいなら何も
        # スキンシップ: 汗くさいと, 気になる人は顔をそむける (気にしない人はそのまま)
        b["clean"] = 10.0
        turned = collections.Counter()
        for neat in (-8, 8):
            with_neat(neat)
            for _ in range(200):
                turned[neat] += C.touch(char, st)[1] is not None
        assert turned[-8] == 0 and 70 < turned[8] < 170, turned
        b["clean"] = 60.0
        assert all(C.touch(char, st)[1] is None for _ in range(50))
        print("気づかれ方: 気にしない 0/300・気になる(同居) はっきり %d/300・スキンシップで顔をそむける %d/200" % (said[(8, "smell")], turned[8]))
        print("ALL OK")
    finally:
        season.temp = REAL_TEMP
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
