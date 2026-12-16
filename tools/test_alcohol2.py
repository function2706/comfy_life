"""お酒 段2 (S94 = A80 段2. core/alcohol.py・circle・appoint・chat・presence・moneytalk・care・bonds).

晩酌で在庫が減る (同居) / 無ければ自分のお金で買う / 飲まない人は飲まない・同じ日に二重に引かない /
交友の行き先は居酒屋・バーで体質ぶん飲んで帰る (飲まない人は飲みに行かない) /
夜の誘いは在庫か店があるときだけ / 酔ってした約束を忘れて来ない・念押しで思い出す (素面の約束は忘れない) /
直近 7 日量で体調を崩しやすく (最大 ×1.3)・深酒への口出しと言われた反応 (控える / 反発) /
あなたの深酒にも口を出す / 終電後はタクシーか泊まり (終電前・歩いて帰れる距離では起きない).
効くべき所と効いてはいけない所の両側. 一時データで. 見込み 30 秒ほど.

    python tools/test_alcohol2.py
"""
import os
import shutil
import sys
import random as _random
import tempfile
import time
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import alcohol as alc, circle as circle_mod, engine, moneytalk as moneytalk_mod, store  # noqa: E402

DAY = 86400


class StubRandom:
    """くじを固定する (random() は常に v, randint は上限, choice は先頭)."""

    Random = _random.Random

    def __init__(self, v=0.0):
        self.v = v

    def random(self):
        return self.v

    def randint(self, a, b):
        return b

    def choice(self, seq):
        return seq[len(seq) // 2]

    def uniform(self, a, b):
        return (a + b) / 2.0


def main():
    tmp = tempfile.mkdtemp()
    real_alc_random, real_mt_random = alc.random, moneytalk_mod.random
    try:
        store.DATA = tmp
        app = engine.App()
        cid = app.settings["active_character"]
        char, st = app.chars[cid], app.state(cid)
        char["age"] = 28
        st["sake"] = {"tol": "normal", "like": "like", "habit": "same", "fav": "beer", "stop": 90,
                      "stress_drink": False}
        st["params"]["stress"] = 10
        night = datetime(2026, 12, 15, 20, 0).timestamp()

        # ---- 晩酌: 同居なら家の在庫が減る・同じ日に二重に引かない
        app.bonds.set_stage(cid, "live")
        app.presence.rec().update(mode="out", since=night - 3600, beat=night, input=night)
        app.items.home_add("beer", 5)
        alc.random = StubRandom(0.0)
        rec = alc.step(app, char, st, night, {"away": False, "asleep": False, "busy": False})
        assert rec and rec["cups"] == 3, rec
        assert app.items.home_count("beer") == 2, "晩酌で在庫が減る"
        assert alc.her_week(app, char, st, night) == 42.0
        assert alc.step(app, char, st, night + 1800, {}) is None, "同じ日に二重に引かない"
        assert app.items.home_count("beer") == 2
        # 一緒にいる・外出中・昼間は引かない
        st.pop("alc_solo_day", None)
        assert alc.step(app, char, st, night, {"away": True}) is None
        assert alc.step(app, char, st, datetime(2026, 12, 16, 12, 0).timestamp(), {}) is None
        # 飲まない人は晩酌しない
        st["sake"]["like"] = "no"
        assert alc.solo_probability(app, char, st, night) == 0.0
        assert alc.step(app, char, st, datetime(2026, 12, 16, 20, 0).timestamp(), {}) is None
        assert app.items.home_count("beer") == 2
        st["sake"]["like"] = "like"
        # やけ酒: ストレス 60 以上で、やけ酒をする人だけ杯数が増える
        st["params"]["stress"] = 80
        st["sake"]["stress_drink"] = True
        assert alc.solo_cups(app, char, st, night + DAY) == 5
        st["sake"]["stress_drink"] = False
        assert alc.solo_cups(app, char, st, night + DAY) == 3, "やけ酒をしない人はストレスで増えない"
        st["params"]["stress"] = 10
        # 同居でなければ在庫は減らず、自分のお金で買う
        app.bonds.set_stage(cid, "visit")
        st.pop("alc_solo_day", None)
        app.life.her_money(st)["a"] = 10000
        rec = alc.step(app, char, st, datetime(2026, 12, 17, 20, 0).timestamp(), {})
        assert rec and rec["cups"] == 3
        assert app.items.home_count("beer") == 2, "同居でなければ家の在庫は減らない"
        assert app.life.her_money(st)["a"] == 10000 - 3 * alc.DRINKS["beer"][2]
        alc.random = real_alc_random

        # ---- 交友: 行き先は居酒屋・バー、体質ぶん飲んで帰る
        assert circle_mod.PLAN_KINDS["drink"]["places"] == ("izakaya", "bar")
        st["drink"] = {"g": 0, "t": night, "peak": 0, "peak_day": ""}
        st["drink_week"] = {}
        app.life.her_money(st)["a"] = 10000
        cups = alc.circle_drink(app, char, st, "izakaya", night + 2 * 3600, night + 2 * 3600)
        assert cups and 3 <= cups <= 5, cups
        assert alc.her_week(app, char, st, night + 2 * 3600) == cups * 14.0
        assert app.life.her_money(st)["a"] < 10000, "店代は自分のお金から"
        st["sake"]["like"] = "no"
        assert alc.circle_cups(app, char, st, night) == 0, "飲まない人は交友でも飲まない"
        st["sake"]["like"] = "like"
        char["age"] = 17
        assert alc.circle_cups(app, char, st, night) == 0 and not alc.invite_ok(app, char, st, night)
        char["age"] = 28

        # ---- 夜の誘い: 在庫か店があるときだけ・昼間は誘わない
        st["drink"] = {"g": 0, "t": night, "peak": 0, "peak_day": ""}   # 交友で飲んだ分が残ると酔いで誘えなくなる (乱数依存だった)
        assert alc.invite_ok(app, char, st, night), "在庫がある夜は誘える"
        assert not alc.invite_ok(app, char, st, datetime(2026, 12, 15, 12, 0).timestamp())
        st["sake"]["like"] = "no"
        assert not alc.invite_ok(app, char, st, night)
        st["sake"]["like"] = "like"
        assert alc.invite_weight(app, char, st, night) > 0

        # ---- 約束を忘れる: 酔ってした約束は忘れて来ない、念押しで思い出す
        assert alc.forget_p(2, "normal") == 0.25 and alc.forget_p(3, "normal") == 0.6
        assert alc.forget_p(4, "weak") == 1.0 and alc.forget_p(1, "normal") == 0.0
        now = time.time()
        x = {"id": "test-drunk", "cid": cid, "t": now + 20 * 3600, "place": "station", "do": "walk",
             "status": "set", "plan": {"noshow": False}, "drunk": 3, "drunk_t": now - DAY}
        y = {"id": "test-sober", "cid": cid, "t": now + 22 * 3600, "place": "station", "do": "walk",
             "status": "set", "plan": {"noshow": False}}
        app.appoint.all().extend([x, y])
        alc.random = StubRandom(0.0)
        out = alc.process_forgot(app, char, st, now)
        assert "test-drunk" in out and x["forgot"] and x["plan"]["noshow"], "忘れた約束には来ない"
        assert not y.get("forgot") and not y["plan"]["noshow"], "素面の約束は忘れない"
        assert alc.remind_target(app, cid, now)["id"] == "test-drunk"
        assert alc.remind(app, char, st, now) == "alc_forgot_remind"
        assert not x["forgot"] and not x["plan"]["noshow"], "念押しで思い出して来る形に戻る"
        assert alc.remind(app, char, st, now) == "alc_remind_ok"
        alc.random = real_alc_random
        app.appoint.all().remove(x)
        app.appoint.all().remove(y)

        # ---- 深酒: 体調の倍率と口出し
        st["drink_week"] = {}
        assert alc.care_factor(app, char, st, now) == 1.0
        st["drink_week"] = {alc._day(now): alc.HEAVY_WEEK_G}
        assert abs(alc.care_factor(app, char, st, now) - 1.3) < 1e-9, "多い人は崩しやすさ ×1.3"
        assert alc.heavy_over(alc.HEAVY_WEEK_G) == 0.0 and alc.heavy_over(alc.HEAVY_WEEK_G * 2) == 1.0
        # あなたの深酒に口を出す
        app.bonds.start(cid, "guest", now)
        app.presence.rec().update(mode="none", since=now - 60, beat=now, input=now)
        st["params"]["affection"] = 80
        st.pop("money_talk", None)
        st.pop("alc_heavy_day", None)
        app.life.player_state()["drink_week"] = {alc._day(now): alc.HEAVY_WEEK_G * 2}
        moneytalk_mod.random = StubRandom(0.0)
        app.moneytalk.tick(char, st, now)
        moneytalk_mod.random = real_mt_random
        assert (st.get("money_talk") or {}).get("kind") == "alc_player_heavy", st.get("money_talk")
        r = app.moneytalk.respond("sorry", now)
        assert r["key"] == "sorry_ok" and not st.get("money_talk")
        # 相手の深酒へあなたが言う: 控える / 反発する
        app.life.player_state()["drink_week"] = {}
        st["drink_week"] = {alc._day(now): alc.HEAVY_WEEK_G * 2}
        st.pop("alc_heavy_day", None)
        st.pop("money_talk", None)
        app.moneytalk.tick(char, st, now)
        assert (st.get("money_talk") or {}).get("kind") == "alc_her_heavy", st.get("money_talk")
        pv = app.moneytalk.pending()
        assert pv and [c["id"] for c in pv["choices"]] == ["comment", "watch"]
        alc.random = StubRandom(0.0)
        r = app.moneytalk.respond("comment", now)
        alc.random = real_alc_random
        assert r["key"] == "alc_heavy_calm" and st.get("alc_calm_until", 0) > now, r
        p_calm = alc.solo_probability(app, char, st, night)
        st.pop("alc_calm_until", None)
        assert p_calm < alc.solo_probability(app, char, st, night), "控えている間は晩酌が減る"
        # 少なければ口出しは出ない
        st["drink_week"] = {alc._day(now): 28.0}
        st.pop("alc_heavy_day", None)
        st.pop("money_talk", None)
        app.moneytalk.tick(char, st, now)
        assert not st.get("money_talk"), "量が少なければ口を出さない"
        # 口を出すかのくじは 1 日 1 回だけ (tick のたびに引き直さない)
        app.life.player_state()["drink_week"] = {alc._day(now): alc.HEAVY_WEEK_G * 2}
        st.pop("alc_heavy_day", None)
        st.pop("alc_heavy_roll_day", None)
        st.pop("money_talk", None)
        moneytalk_mod.random = StubRandom(0.99)
        app.moneytalk.tick(char, st, now)
        assert not st.get("money_talk")
        moneytalk_mod.random = StubRandom(0.0)
        app.moneytalk.tick(char, st, now)
        moneytalk_mod.random = real_mt_random
        assert not st.get("money_talk"), "同じ日にくじを引き直さない"
        app.life.player_state()["drink_week"] = {}

        # ---- 終電: 過ぎたらタクシーか泊まり、終電前は起きない
        late = datetime(2026, 12, 16, 3, 0).timestamp()
        early = datetime(2026, 12, 15, 20, 0).timestamp()
        real_walk = app.geo.walk_min
        app.geo.walk_min = lambda a, b, t=None, run=False: 60.0
        try:
            assert alc.missed_last_train(app, "izakaya", "home:" + cid, late)
            real_last = app.geo.last_departure
            app.geo.last_departure = lambda a, b, t, known=None: (t, {})   # 終電がまだある時刻 (遅延の状態に依らないよう固定)
            assert not alc.missed_last_train(app, "izakaya", "home:" + cid, early), "終電前は逃していない"
            app.geo.last_departure = real_last
            app.geo.walk_min = lambda a, b, t=None, run=False: 10.0
            assert not alc.missed_last_train(app, "izakaya", "home:" + cid, late), "歩いて帰れる距離では起きない"
            app.geo.walk_min = lambda a, b, t=None, run=False: 60.0
            app.life.her_money(st)["a"] = 10000
            real_options = app.geo.options
            app.geo.options = lambda a, b, t=None, pair=False, known=None: {"modes": {"taxi": {"fare": 1200}}}   # 家の場所で距離が変わるため固定
            alc.random = StubRandom(0.99)
            rec = alc.last_train_return(app, char, st, "izakaya", late, together=False)
            assert rec and rec["how"] == "taxi" and rec["fare"] > 0, rec
            assert app.life.her_money(st)["a"] == 10000 - rec["fare"], "タクシー代は距離ぶん自分のお金から"
            alc.random = StubRandom(0.0)
            rec = alc.last_train_return(app, char, st, "izakaya", late, together=False)
            assert rec and rec["how"] == "stay" and rec["fare"] == 0, rec
            app.geo.last_departure = lambda a, b, t, known=None: (t, {})
            assert alc.last_train_return(app, char, st, "izakaya", early, together=False) is None
            app.geo.last_departure = real_last
            assert alc.last_train_return(app, char, st, "cafe", late, together=False) is None, "飲む店でなければ終電の話にしない"
            # もともと電車・バスの無い区間は、終電を逃したことにならない (昼でも起きない)
            app.geo.last_departure = lambda a, b, t, known=None: None
            assert not alc.missed_last_train(app, "izakaya", "home:" + cid, late), "便の無い区間では終電の話にしない"
            app.geo.last_departure = real_last
            # 一緒で泊まれる仲でなければ、お金が無くても泊まりにはならずタクシーになる
            app.bonds.set_stage(cid, "contact")
            app.life.her_money(st)["a"] = 0
            alc.random = StubRandom(0.0)
            rec = alc.last_train_return(app, char, st, "izakaya", late, together=True)
            assert rec and rec["how"] == "taxi" and rec["fare"] == 1200, rec
            alc.random = real_alc_random
            app.geo.options = real_options
        finally:
            app.geo.walk_min = real_walk
        print("test_alcohol2 ok")
    finally:
        alc.random, moneytalk_mod.random = real_alc_random, real_mt_random
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
