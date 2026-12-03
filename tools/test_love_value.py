"""恋心を値にする (A84. core/love.py の r / step / target・bonds.keep_daily・「友達に戻ろう / 戻りたい」).

確かめること (値を直接置いて式で確かめる. くじは何百回も回さない. セーブの書き込みは少し):
1. 好感度・信頼が最大でも恋心が低ければ告白したくならない / 恋心だけ高く好感度が低ければ育たない (掛け算)
2. 典型の場面ごとに, 恋心の落ち着く先が式どおりの向き (友達のまま / 恋愛へ / 冷める) を向く (表を出す)
3. 付き合っている相手の冷えた日は値で数える (会わない日数は直接は効かない)
4. 別れのあと, 好感度・信頼が高ければ家に行ける仲のまま, 低ければ値で離れる (決め打ちの連絡先落ちが無い).
   付き合っていない家に行ける仲も, 40 日会わなくても値が保たれていれば残る
5. 「友達に戻ろう」の受ける / 断るが値で分かれる (まだ好き・友達でいる理由が無い・友達向き). 受けても見立てに印が付き,
   恋心が高い相手ほど好感度の下がりが大きい. どれも付き合いは終わる
6. 相手から言い出す言い方が値で分かれる (冷めた / 見立てが低くて身を引く / 別れ話). 働きかけで答える・会えないままならメッセージ
7. 短い間の往復で告白が通りにくくなり信頼が削れる. 友達に戻ったあと恋心が上がれば再び告白したくなる (固定されない). 行き来が 2 回以上
8. ご無沙汰: 依存度で冷め方が違う・付き合っている相手ほど音沙汰のなさを重く受け取る・連絡が続いていれば冷めない
9. 短い不在で恋心が上がり, 長い不在で下がる経路 (値を順に動かして)
10. 遡及が一度だけ・開き直しで二重にならない・恋心はセーブに残る

    python tools/test_love_value.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store, love as L  # noqa: E402

DAY = 86400


def main():
    random.seed(84)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("恋心")
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        now = time.time()
        love, bonds = app.love, app.bonds
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=False)

        def put(**kw):
            r = kw.pop("r", None)
            hm = kw.pop("hm", None)
            reg = kw.pop("reg", None)
            st["params"].update(kw)
            if r is not None:
                love.rec(st)["r"] = float(r)
            if hm is not None:
                love.rec(st)["hm"] = float(hm)
            if reg is not None:
                app.regard.rec(char, st).update(v=float(reg[0]), sure=float(reg[1]))

        def fresh(stage="visit"):
            if bonds.with_rec():
                bonds.end(go_home=False)
            love.clear(cid)
            love.rec(st).clear()
            st.pop("jealous", None)
            st.pop("keep_low", None)
            app.regard.rec(char, st)["day"] = {}             # 見立ての一日の上限を, 確かめごとに使い直す
            bonds.set_stage(cid, stage, now)
            put(affection=70, trust=60, mood=60, stress=20, loneliness=20, heart=0, r=0, hm=0, reg=(55, 0.6))
            st["last_touch"] = now

        # ---- 1. 掛け算: 好感度だけでは告白しない / 好感度が低いと恋心は育たない
        fresh()
        put(affection=100, trust=100, r=10, reg=(80, 0.8))
        assert not love.want(char, st, now)
        put(r=L.WANT_R + 5)
        assert love.want(char, st, now)
        put(affection=25, trust=40, r=0, hm=10)
        for _ in range(24 * 30):
            love.step(char, st, now, 1.0)
        assert love.r(char, st) < 5, love.r(char, st)
        print("掛け算: OK | 好感度 25・ドキドキ多めで 30 日: 恋心 %.1f" % love.r(char, st))

        # ---- 2. 典型の場面: 落ち着く先 (揺らぎなし)
        other = app.new_character("みお") if len(app.chars) < 2 else None
        o = other["id"] if isinstance(other, dict) else [x for x in app.chars if x != cid][0]
        scenes = []

        def scene(label, together=True, jeal=None, **kw):
            fresh()
            put(**kw)
            if together:
                bonds.start(cid, "guest", now)
            if jeal is not None:
                st["jealous"] = {o: now - jeal * DAY}
            tg = love.target(char, st, now, wobble=False)
            scenes.append((label, round(tg, 1)))
            return tg
        tease = scene("からかいの多い友達 (好感度 75・ドキドキ少し)", affection=75, trust=60, hm=0.5, reg=(60, 0.6))
        cared = scene("看病された・世話を焼かれた (見立て高い・ドキドキ多め)", affection=82, trust=72, hm=3.5, reg=(78, 0.75))
        others = scene("あなたがほかの人と会うのが続いた (嫉妬に 2 日前に気づいた)", affection=75, trust=60, hm=0.8, reg=(55, 0.6), jeal=2)
        lonely = scene("長く会えない (寂しさ 75・好感度は保たれている)", together=False, affection=75, trust=60, hm=1.0, loneliness=75,
                       reg=(55, 0.6))
        fights = scene("喧嘩が続く (好感度 32・信頼 25・ストレス 70・機嫌 30)", affection=32, trust=25, stress=70, mood=30, hm=1.0,
                       reg=(30, 0.6))
        used = scene("同居で慣れた (ドキドキがほとんど立たない)", affection=78, trust=75, hm=0.3, reg=(60, 0.7))
        dates = scene("ドキドキの多い付き合い方 (毎日のように)", affection=85, trust=70, hm=4.0, reg=(70, 0.7))
        for lb, v in scenes:
            print("  %-48s → %5.1f" % (lb, v))
        assert tease < L.CRUSH_R and used < L.WANT_R            # 友達のまま・情に
        assert cared >= L.WANT_R and dates >= L.LIVE_R          # 恋愛へ
        assert others > tease + 8 and lonely > tease            # 嫉妬・寂しさで気づく
        assert fights < 3                                        # 冷める (友達としても)
        print("典型の場面: OK")

        # ---- 3. 冷えた日は値で数える
        fresh()
        love.begin(cid, now, "test")
        put(affection=80, trust=70, r=60, reg=(60, 0.6))
        st["last_touch"] = now - 45 * DAY                       # 会っていない日数だけでは冷えた日にならない
        assert not love.cold_day(char, st)
        put(r=L.COLD_R - 1)
        assert love.cold_day(char, st)
        put(r=60, reg=(25, 0.6))
        assert love.cold_day(char, st)
        print("冷えた日: OK")

        # ---- 4. 別れのあと: 値で残る / 離れる. 付き合っていない家に行ける仲も値で
        for aff, trust, want in ((80, 70, "visit"), (35, 25, "contact")):
            fresh()
            love.begin(cid, now, "test")
            love.end(cid, now, "you")
            assert bonds.stage(cid) == "visit"                  # その場では下げない
            put(affection=aff, trust=trust, reg=(50, 0.5))
            for d in range(5):
                bonds.keep_daily(char, st, now + (d + 1) * DAY)
            assert bonds.stage(cid) == want, (aff, trust, bonds.stage(cid))
        fresh()
        put(affection=72, trust=62)
        st["last_touch"] = now - 40 * DAY
        for d in range(5):
            bonds.keep_daily(char, st, now + (d + 1) * DAY)
        assert bonds.stage(cid) == "visit"
        # 同居から別れる: 出ていく予定は家に行ける仲へ
        fresh("live")
        love.begin(cid, now, "test")
        love.end(cid, now, "you", plan=True)
        assert st["home"]["plan"]["to"] == "out" and st["home"]["plan"]["stage"] == "visit", st["home"]["plan"]
        st["home"]["plan"] = None
        print("別れのあとの段階: OK")

        # ---- 5. 「友達に戻ろう」(あなたから)
        def friend_back(**kw):
            fresh()
            bonds.start(cid, "guest", now)
            love.begin(cid, now - 60 * DAY, "test")
            put(**kw)
            st.get("cooldowns", {}).clear() if isinstance(st.get("cooldowns"), dict) else None
            ans = love.friend_ans(char, st, now)
            v0, a0 = app.regard.get(char, st), st["params"]["affection"]
            res = app.act("friend_back", cid)
            assert res and not res.get("error"), res
            assert not love.lover(cid) and bonds.stage(cid) == "visit"
            return ans, app.regard.get(char, st) - v0, a0 - st["params"]["affection"], res["entry"]["text"]
        a_love = friend_back(affection=85, trust=75, r=90, mood=60)
        a_none = friend_back(affection=30, trust=25, r=10, mood=50)
        a_yes = friend_back(affection=75, trust=70, r=15, mood=60)
        assert (a_love[0], a_none[0], a_yes[0]) == ("love", "none", "yes"), (a_love[0], a_none[0], a_yes[0])
        assert a_yes[1] < 0 and a_love[1] < a_yes[1]             # 受けても見立てに印. まだ好きな相手ほど重い
        assert a_love[2] > a_yes[2] + 5, (a_love[2], a_yes[2])    # 恋心が高いほど好感度の下がりが大きい
        assert len(love.rec(st).get("fb") or []) == 1             # 受けた = 友達に戻った (往復を覚える)
        print("友達に戻ろう: OK | まだ好き「%s」/ 理由が無い「%s」/ 受ける「%s」" % (a_love[3], a_none[3], a_yes[3]))

        # ---- 6. 相手から: 言い方が値で分かれる・働きかけで答える・会えないままならメッセージ
        fresh()
        love.begin(cid, now, "test")
        put(affection=75, trust=65, r=15, reg=(55, 0.6))
        k_cool = love.split_kind(char, st)
        put(r=60, reg=(25, 0.6))
        k_shy = love.split_kind(char, st)
        put(affection=35, trust=30, r=15)
        k_split = love.split_kind(char, st)
        assert (k_cool, k_shy, k_split) == ("friend_cool", "friend_shy", "split")
        for kind, ans, stays in (("friend_cool", "accept", "visit"), ("friend_shy", "decline", "visit"), ("friend_cool", "later", None)):
            fresh()
            bonds.start(cid, "guest", now)
            love.begin(cid, now, "test")
            put(affection=75, trust=65, r=15 if kind == "friend_cool" else 60)
            love.rec(st)["fw"] = {"k": kind, "t": now}
            st.pop("approach", None)
            ctx = app.context(char, st, datetime.now())
            assert ctx["friend_want"] == kind
            a0 = st["params"]["affection"]
            e = app.presence.fire(char, st, now, ctx, force="love_" + kind)
            assert e and st["approach"]["id"] == "love_" + kind
            app.presence.answer(char, st, ans, now)
            if stays:
                assert not love.lover(cid) and bonds.stage(cid) == stays
                if ans == "decline":
                    assert st["params"]["affection"] < a0 - 5        # 友達でもいたくない: 相手の値が下がる
                else:
                    assert love.rec(st).get("fb")
            else:
                assert love.lover(cid)                               # 考えさせて: まだ付き合っている
        # 会えないまま 5 日: メッセージで伝えて, 友達に戻る
        bonds.end(go_home=False)
        love.daily(char, st, now + L.FW_WAIT + 60)
        assert not love.lover(cid) and love.rec(st).get("fb")
        assert any("友達に戻" in (m.get("text") or "") for m in app.chat.load(cid)["items"][-3:]), app.chat.load(cid)["items"][-3:]
        print("相手から友達に戻りたい: OK")

        # ---- 7. 往復の記憶・固定されない
        fresh()
        put(affection=80, trust=70, r=L.WANT_R + 3, reg=(60, 0.6))
        assert love.want(char, st, now)
        s0 = love.score(char, st, now, rand=False)
        love.rec(st)["fb"] = [now - DAY]
        assert not love.want(char, st, now)                      # 友達に戻って間もない: 線が上がる
        assert love.score(char, st, now, rand=False) == round(s0 - L.FB_STEP, 1)
        t0 = st["params"]["trust"]
        love.begin(cid, now, "test")
        assert st["params"]["trust"] == t0 - L.FB_TRUST          # すぐまた付き合う: 信頼が削れる
        flips = 0
        fresh()
        t = now
        for _ in range(3):                                       # 友達 → 恋愛 → 友達 を値の結果として繰り返す
            put(r=L.WANT_R + L.FB_STEP * len(love._recent_fb(st, t)) + 2, affection=80, trust=70, reg=(60, 0.6))
            assert love.want(char, st, t)
            love.begin(cid, t, "test")
            t += 40 * DAY
            put(r=10)
            love.end(cid, t, "her", friend=True)
            flips += 1
            t += 40 * DAY
        assert flips >= 2 and bonds.stage(cid) == "visit"
        print("往復: OK | 行き来 %d 回" % flips)

        # ---- 8. ご無沙汰: 依存度・付き合っているか・連絡が続いているか
        def cooled(dep, touch_every=None):
            fresh("contact")
            st.setdefault("attach", {})
            app.attach.rec(char, st)["dependence"] = dep
            put(affection=80, trust=70)
            st["last_touch"] = now
            for hh in range(24 * 20):
                tt = now + hh * 3600
                if touch_every and hh % (24 * touch_every) == 0:
                    bonds.touch(st, tt)
                bonds.cool_down(char, st, tt, 1.0)
            return 80 - st["params"]["affection"]
        hi_dep, lo_dep, msg = cooled(90), cooled(10), cooled(90, touch_every=2)
        assert hi_dep > lo_dep * 2 and msg == 0, (hi_dep, lo_dep, msg)

        def no_contact_drop(lover):
            fresh()
            if lover:
                love.begin(cid, now, "test")
            app.regard.rec(char, st).update(v=60.0, sure=0.6)
            st["last_touch"] = now - 6 * DAY
            st["last_met"] = now - 6 * DAY
            app.regard.rng.seed(1)
            app.regard.daily(char, st, now)
            return 60.0 - app.regard.get(char, st)
        d_lover, d_friend = no_contact_drop(True), no_contact_drop(False)
        assert d_lover > d_friend * 1.5, (d_lover, d_friend)
        print("ご無沙汰: OK | 20 日の好感度の下がり 依存度高 %.1f・低 %.1f・連絡あり %.1f / 音沙汰の見立て 付き合い %.2f・友達 %.2f"
              % (hi_dep, lo_dep, msg, d_lover, d_friend))

        # ---- 9. 短い不在で上がり, 長い不在で下がる (値を順に動かして)
        fresh()
        put(affection=75, trust=65, r=25, hm=1.5, reg=(60, 0.6))
        app.attach.rec(char, st)["dependence"] = 70
        r_start = love.r(char, st)
        track = []
        for d in range(60):
            lone = min(85, 30 + 12 * d)                          # 会えない日が続くと寂しさが溜まる
            aff = 75 if d < 6 else max(30, 75 - 2.0 * (d - 6))   # ご無沙汰で好感度が冷めていく (cool_down の代わりに順に置く)
            put(loneliness=lone, affection=aff, reg=(max(35, 60 - 0.6 * d), 0.6))
            for _ in range(24):
                love.step(char, st, now + d * DAY, 1.0)
            track.append(love.r(char, st))
        peak = max(track[:10])
        assert peak > r_start + 1 and track[-1] < peak - 5, (r_start, peak, track[-1])
        print("不在: OK | 恋心 %.1f → 10 日の山 %.1f → 60 日 %.1f" % (r_start, peak, track[-1]))

        # ---- 10. 遡及が一度だけ・開き直し
        ps = bonds.rec()
        fresh()
        love.begin(cid, now, "test")
        put(affection=80)
        love.rec(st).pop("r", None)
        love.rec(st).pop("hm", None)
        ps["love_v"] = 1
        r1 = love.r(char, st)
        assert ps["love_v"] == L.V and r1 >= L.WANT_R and love.rec(st)["hm"] > 0, (r1, love.rec(st))
        love.rec(st)["r"] = 12.0
        assert love.r(char, st) == 12.0                          # 二度は置かない
        love.clear(cid)
        app.bonds.set_stage(cid, "live", now)
        ps["love_v"] = 1                                         # V1 の遡及 (同居 → 付き合っている) は繰り返さない
        love.ps()
        assert not love.lover(cid)
        app.save_state(cid)
        bonds.save()
        app2 = engine.App()
        st2 = app2.state(cid)
        assert app2.love.r(app2.char(cid), st2) == 12.0
        print("遡及・開き直し: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
