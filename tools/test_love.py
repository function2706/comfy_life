"""あなたとの恋愛 (A82. core/love.py).

遡及 (同居 → 付き合っている. 一度だけ) / 印は段階を変えても残る・連絡先まで下がると消える /
コマンドの出る条件 (段階 × 付き合っているか: 好きだと伝える・一緒に住まない？・別れ話) /
あなたの告白の答えが値と性格・個体差で分かれ, 一方向に張り付かない・断られるたびに通りにくい /
告白をして (受ける・保留・断る) → 保留は日締めで返事 / 相手からの告白 (出る条件・性格で言い出しやすさが違う・受ける / 保留 / 断る / 流す) /
相手からの一緒に住もう (日数で区切らず値しだい・受けると越してくる予定) / 別れ話 (同居なら出ていく予定) / 冷えた付き合いは相手から別れる /
自覚 (付き合っている = aware・片思い寄り = crush)・嫉妬の重さ / ふれあいの出やすさ・受けやすさ / 付き合った記念日 / セリフのキー.
一時データで.

    python tools/test_love.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store, keys, love as L  # noqa: E402

DAY = 86400


def main():
    random.seed(82)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("恋愛")
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        now = time.time()
        love = app.love
        ps = app.bonds.rec()

        # ---- 1. 遡及: 同居の相手は付き合っていることにする (同居の日から). 一度だけ
        app.bonds.set_stage(cid, "live", now - 100 * DAY)
        ps.pop("love_v", None)
        ps["bonds"][cid].pop("lover", None)
        assert love.lover(cid) and abs(love.since(cid) - (now - 100 * DAY)) < 2
        assert ps["love_v"] == L.V and ps["bonds"][cid]["hist"]["lover"] == love.since(cid)
        love.clear(cid)
        assert not love.lover(cid)          # 二度は付けない
        print("遡及: OK")

        # ---- 2. 印は段階を変えても残る / 連絡先まで下がると消える
        app.bonds.set_stage(cid, "visit", now)
        love.begin(cid, now, "test")
        app.bonds.set_stage(cid, "live", now)
        assert love.lover(cid)
        app.bonds.set_stage(cid, "visit", now)
        assert love.lover(cid)
        app.bonds.move_out(cid, now, "contact")
        assert not love.lover(cid) and app.bonds.stage(cid) == "contact"
        print("印と段階: OK")

        # ---- 3. コマンドの出る条件 (段階 × 付き合っているか)
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=False)

        def ok_ids():
            return {k for k, v in app.available(char, st, datetime.now()).items() if v["ok"]}
        table = []
        for stage in ("contact", "visit", "live"):
            for lv in (False, True):
                if stage == "live" and not lv:
                    continue
                app.bonds.end(go_home=False) if app.bonds.with_rec() else None
                app.bonds.set_stage(cid, stage, now)
                (love.begin(cid, now, "test") if lv else love.clear(cid))
                if stage != "live":
                    app.bonds.start(cid, "guest", now)
                ids = ok_ids()
                table.append((stage, lv, "confess" in ids, "ask_live" in ids, "break_up" in ids))
        want = {("contact", False): (True, False, False), ("contact", True): (False, False, True),
                ("visit", False): (True, False, False), ("visit", True): (False, True, True), ("live", True): (False, False, True)}
        for stage, lv, c, a, b in table:
            assert want[(stage, lv)] == (c, a, b), (stage, lv, c, a, b)
        print("コマンドの条件: OK | %s" % table)

        # ---- 4. 告白の答え: 値で分かれ, 張り付かない. 性格 (caution) で違う. 断られるたびに下がる
        love.clear(cid)
        app.bonds.set_stage(cid, "visit", now)

        def dist(aff, trust, n=400, pid=None, r=None):
            if pid:
                char["persona_id"] = pid
            st["params"].update(affection=aff, trust=trust, mood=55)
            love.rec(st)["r"] = {45: 10.0, 68: 52.0, 85: 75.0}[aff] if r is None else r     # 恋心が主な項 (A84)
            return Counter({"friend": "no"}.get(k, k) for k in (love.answer_kind(char, st, now + 60 * i) for i in range(n)))
        lo, hi = dist(45, 40), dist(85, 70)
        # 中くらい: 揺らぎを除いた点が, 受ける線と保留の線の真ん中に来る恋心で (恋心以外の項は性格・見立てで動くので, 決め打ちの値では真ん中にならない)
        st["params"].update(affection=68, trust=55, mood=55)
        love.rec(st)["r"] = 52.0
        mid_r = 52.0 + ((L.ACCEPT + L.HOLD) / 2 - love.score(char, st, now, rand=False)) / 1.1
        mid = dist(68, 55, r=mid_r)
        assert lo["no"] > 300 and lo["yes"] == 0, lo
        assert hi["yes"] > 300 and hi["hold"] > 0, hi            # 高くても, 必ずではない
        assert min(mid.values()) > 5 and len(mid) == 3, mid      # 中くらいは 3 つとも起きる
        orig = char.get("persona_id")
        by = {pid: dist(68, 55, pid=pid)["yes"] for pid in ("kedakai", "genki", "uchiki", "hitonatsukko")}
        assert max(by.values()) - min(by.values()) > 40, by       # 性格で違う
        char["persona_id"] = orig
        st["params"].update(affection=70, trust=60)
        base = love.score(char, st, now, rand=False)
        love.rec(st)["no"] = [now - DAY, now - 2 * DAY]
        assert love.score(char, st, now, rand=False) == base - 2 * L.NO_STEP
        love.rec(st)["no"] = [now - 40 * DAY]
        assert love.score(char, st, now, rand=False) == base         # 30 日で抜ける
        love.rec(st).pop("no")
        print("告白の答え: OK | 低 %s 中 %s 高 %s 性格 %s" % (dict(lo), dict(mid), dict(hi), by))

        # ---- 5. 告白する (コマンド): 受ける / 保留 → 日締めで返事 / 断る
        app.bonds.start(cid, "guest", now)
        got = Counter()
        for want_k, aff in (("yes", 95), ("no", 30)):
            for _ in range(3):
                love.clear(cid)
                love.rec(st).clear()
                love.rec(st)["r"] = 90.0 if want_k == "yes" else 0.0
                st.get("cooldowns", {}).clear() if isinstance(st.get("cooldowns"), dict) else None
                st["params"].update(affection=aff, trust=aff)
                k = love.answer_kind(char, st, now)
                love.confessed(cid, k, now)
                got[k] += 1
        assert got["yes"] >= 2 and got["no"] >= 2, got
        love.clear(cid)
        love.rec(st).clear()
        love.confessed(cid, "hold", now)
        h = love.rec(st)["hold"]
        assert now + DAY <= h["due"] <= now + 4 * DAY
        st["params"].update(affection=95, trust=90)
        love.rec(st)["r"] = 90.0
        love.daily(char, st, h["due"] - 60)
        assert not love.lover(cid) and love.rec(st).get("hold")      # まだ
        love.daily(char, st, h["due"] + 60)
        assert love.lover(cid) and not love.rec(st).get("hold")
        love.clear(cid)
        love.confessed(cid, "hold", now)
        st["params"].update(affection=30, trust=30)
        love.rec(st)["r"] = 0.0
        love.daily(char, st, love.rec(st)["hold"]["due"] + 60)
        assert not love.lover(cid) and love.rec(st)["no"]
        # 実際のコマンドで: 反応の印 (love_hold / love_no) が保留・断りの記録になる
        love.rec(st).clear()
        st["params"].update(affection=20, trust=20, mood=60)
        r = app.act("confess", cid)
        assert not love.lover(cid) and (love.rec(st).get("no") or love.rec(st).get("hold")), r["entry"]["text"]
        print("告白する: OK | %s" % dict(got))

        # ---- 6. 相手からの告白: 出る条件・言い出しやすさが性格で違う・答え
        love.rec(st).clear()
        app.bonds.set_stage(cid, "visit", now)
        st["params"].update(affection=80, trust=60, mood=60)
        app.regard.rec(char, st)["v"] = 60
        love.rec(st)["r"] = 65.0
        assert love.want(char, st, now)
        love.rec(st)["you_no"] = now - 5 * DAY
        assert not love.want(char, st, now)
        love.rec(st).clear()
        ws = {}
        for pid in ("kedakai", "genki", "uchiki", "amaenbo", "mukuchi"):
            char["persona_id"] = pid
            ws[pid] = round(love.ask_w(char, st), 2)
        char["persona_id"] = orig
        assert max(ws.values()) / min(ws.values()) > 1.5, ws
        for ans, check in (("accept", lambda: love.lover(cid)), ("later", lambda: love.rec(st).get("held")),
                           ("decline", lambda: love.rec(st).get("you_no"))):
            love.clear(cid)
            love.rec(st).clear()
            love.rec(st)["r"] = 65.0
            st.pop("approach", None)
            e = app.presence.fire(char, st, now, app.context(char, st, datetime.now()), force="love_confess")
            assert e and st["approach"]["id"] == "love_confess"
            app.presence.answer(char, st, ans, now)
            assert check(), ans
        love.clear(cid)
        love.rec(st).clear()
        love.rec(st)["r"] = 65.0
        app.presence.fire(char, st, now, app.context(char, st, datetime.now()), force="love_confess")
        app.presence._expire(char, st, now + 3600)
        assert love.rec(st).get("you_no")
        assert app.presence.find("love_confess")["decline"]["label"]
        # 保留したまま 2 週間: もういい (一度だけ)
        love.rec(st).clear()
        love.rec(st)["held"] = now - 15 * DAY
        love.daily(char, st, now)
        assert love.rec(st).get("you_no") and not love.rec(st).get("held")
        # 保留中にあなたから告白すると受けやすい
        love.rec(st).clear()
        love.rec(st)["r"] = 65.0
        s0 = love.score(char, st, now, rand=False)
        love.rec(st)["held"] = now - DAY
        assert love.score(char, st, now, rand=False) == s0 + L.HELD_BONUS
        print("相手からの告白: OK | 言い出しやすさ %s" % ws)

        # ---- 7. 相手からの一緒に住もう: 一律の日数で区切らず, 付き合いの短さは恋心の線に連続で足す (性格で速さが違う).
        #         非現実に短くも長くもならない: どの性格でも恋心 100 で 3 週間より前は無く, 恋心 70 なら 2 か月〜1 年半の間. 受けると越してくる予定
        love.rec(st).clear()
        love.begin(cid, now - DAY, "test")
        st["params"].update(affection=85, trust=70)
        app.regard.rec(char, st)["v"] = 70
        love.rec(st)["r"] = 100.0
        assert not love.live_want(char, st, now)          # 付き合って 1 日: 恋心がいっぱいでも言わない
        def first_day(r):
            for d in range(0, 2000):
                ps["bonds"][cid]["lover"] = now - d * DAY
                if love.live_line(char, st, now) <= r:
                    return d
        spans = {}
        tr0, fa0 = app.traits, app.attach.factor
        try:
            for cau in (-12, -6, 0, 4, 8):
                for dep in (-0.8, 0.0, 0.8):
                    app.traits = lambda c, _c=cau: dict(tr0(c), caution=_c)
                    app.attach.factor = lambda c, s, k, _d=dep: _d if k == "dependence" else fa0(c, s, k)
                    spans[(cau, dep)] = (first_day(100), first_day(70), first_day(60))
        finally:
            app.traits, app.attach.factor = tr0, fa0
        assert min(s[0] for s in spans.values()) >= 21, spans
        assert all(60 <= s[1] <= 550 for s in spans.values()), spans
        assert max(s[2] for s in spans.values()) <= 1000, spans
        assert spans[(8, 0.8)][1] < spans[(-12, -0.8)][1], spans      # 大胆で依存度の高い人ほど早い
        ps["bonds"][cid]["lover"] = now - 400 * DAY
        love.rec(st)["r"] = 70.0
        assert love.live_want(char, st, now)
        st.pop("approach", None)
        app.presence.fire(char, st, now, app.context(char, st, datetime.now()), force="love_live")
        app.presence.answer(char, st, "accept", now)
        assert (st.get("home") or {}).get("plan", {}).get("to") == "me", st.get("home")
        st["home"]["plan"] = None
        print("一緒に住もう: OK | 言い出せる日 (恋心 100 / 70 / 60) 最も速い %s・最も遅い %s"
              % (spans[(8, 0.8)], spans[(-12, -0.8)]))

        # ---- 8. 別れ話 (同居なら出ていく予定. 段階は家に行ける仲までしか下げない: 離れていくかは値で. A84)
        app.bonds.end(go_home=False) if app.bonds.with_rec() else None
        app.bonds.set_stage(cid, "live", now)
        assert love.lover(cid)
        r = app.act("break_up", cid)
        assert not love.lover(cid) and st["home"]["plan"]["to"] == "out" and st["home"]["plan"]["stage"] == "visit", r
        st["home"]["plan"] = None
        app.bonds.set_stage(cid, "visit", now)
        love.begin(cid, now, "test")
        love.end(cid, now, "you")
        assert not love.lover(cid) and app.bonds.stage(cid) == "visit"
        print("別れ話: OK")

        # ---- 9. 冷えた付き合い: 相手から別れる (くじ. 冷えていなければ起きない)
        app.bonds.set_stage(cid, "visit", now)
        n_split = 0
        for i in range(200):
            love.begin(cid, now, "test")
            app.bonds.set_stage(cid, "visit", now)
            love.rec(st).clear()
            st["params"].update(affection=30)
            for d in range(30):
                love.daily(char, st, now + d * DAY)
                if not love.lover(cid):
                    n_split += 1
                    break
        assert 50 < n_split < 200, n_split
        love.begin(cid, now, "test")
        app.bonds.set_stage(cid, "visit", now)
        st["params"].update(affection=80)
        love.rec(st)["r"] = 70.0
        st["last_touch"] = now
        for d in range(60):
            love.daily(char, st, now + d * 3600)
        assert love.lover(cid)
        print("冷えた付き合い: OK | 30 日で別れた %d/200" % n_split)

        # ---- 10. 自覚・嫉妬の重さ・ふれあい
        assert app.circle.aware(char, st) and app.bonds.aware_w(cid) == 1.0
        assert love.touch_w(char, st) == L.TOUCH_W["lover"] and love.bold_bonus(char) == L.BOLD_BONUS
        # 付き合っていると: 大胆な服・ポーズ・見せて・ふれあいを受けやすい (同じ値で, 受ける割合が上がる. 必ずではない)
        def ok_rate(n=400):
            st["params"].update(affection=70, trust=60, mood=55)
            return sum(app.wardrobe.accept(char, st, {"bold": 2}, now, record=False) not in ("refuse", "angry", "reluctant")
                       for _ in range(n)) / n
        r_lover = ok_rate()
        love.clear(cid)
        r_not = ok_rate()
        love.begin(cid, now, "test")
        assert r_lover > r_not + 0.1 and r_lover < 1.0, (r_lover, r_not)
        tol1 = app.bonds.tolerance(char, cid)
        love.clear(cid)
        assert app.bonds.tolerance(char, cid) == tol1 - L.TOL_BONUS
        b0 = app.showoff.base(char, st)
        love.begin(cid, now, "test")
        assert abs(app.showoff.base(char, st) - b0 * L.SHOW_K) < 1e-9
        print("付き合っている効き目: OK | 大胆さ 2 を受ける %.2f（付き合っていない %.2f）" % (r_lover, r_not))
        love.clear(cid)
        st["params"]["affection"] = 80
        app.regard.rec(char, st)["v"] = 70
        love.rec(st)["r"] = 60.0            # 片思い寄りは恋心で読む (A84)
        assert app.circle.crush(char, st) and app.bonds.aware_w(cid) == 0.5 and love.touch_w(char, st) == 1.0
        st["params"]["affection"] = 40
        love.rec(st)["r"] = 0.0
        assert app.bonds.aware_w(cid) == 0.0 and love.touch_w(char, st) == L.TOUCH_W["none"] and love.bold_bonus(char) == 0
        # 付き合っていなくても, 好意があれば嫉妬しうる (重さが小さく, 受け止めが違う: 信頼は下げず, 寂しさが増える)
        app.bonds.set_stage(cid, "contact", now)
        st["params"]["affection"] = 54
        assert app.bonds.aware_w(cid) == 0.0 and not app.bonds.aware(cid)
        st["params"]["affection"] = 80
        assert app.bonds.aware_w(cid) == app.bonds.FOND_W[1] and app.bonds.aware(cid)
        if len(app.chars) < 2:
            app.new_character("みお")
        others = [o for o in app.chars if o != cid]
        assert others, "ほかのキャラがいない (確かめが空振りする)"
        if others:
            o = others[0]
            st["params"].update(affection=80, trust=60, mood=60, loneliness=20)
            d = app.bonds.notice(char, st, o, now)
            assert d.get("mood", 0) < 0 and "trust" not in d and d.get("loneliness", 0) > 0, d
            assert any("なんとなく気になる" in r["tell"] for r in st["reasons"]), st["reasons"][-3:]
            app.bonds.set_stage(cid, "visit", now)
            love.begin(cid, now, "test")
            st["params"].update(affection=80, trust=60, mood=60)
            d2 = app.bonds.notice(char, st, o, now)
            assert d2.get("trust", 0) < 0 and d2.get("mood", 0) < d.get("mood", 0) * 1.0 + 0.01, (d, d2)
            love.clear(cid)
        print("自覚・ふれあい: OK")

        # ---- 11. 付き合った記念日 (別れていれば出ない)
        app.bonds.set_stage(cid, "visit", now)
        t0 = datetime(2025, 3, 10).timestamp()
        love.begin(cid, t0, "test")
        evs = app.anniv.events_on(char, st, datetime(2026, 3, 10).date())
        assert any(e.get("stage") == "lover" and "付き合って1年" == e["what"] for e in evs), evs
        love.clear(cid)
        assert not any(e.get("stage") == "lover" for e in app.anniv.events_on(char, st, datetime(2026, 3, 10).date()))
        print("記念日: OK")

        # ---- 12. セリフのキー
        ak = keys.all_keys(app.actions, [], app.approaches)
        for k in ("confess.yes", "confess.hold", "confess.no", "break_up.default", "break_up.cling", "break_up.cool",
                  "ap.love_confess.call", "ap.love_confess.decline", "ap.love_live.accept", "ap.love_live.decline"):
            assert k in ak, k
        assert set(L.LINES) == set(L.SCENE_LABEL)
        print("セリフのキー: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
