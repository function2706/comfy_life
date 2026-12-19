"""雀荘のフリー卓 (一人で. core/freetable.py) と, 賭け事への口出し (core/moneytalk.py の gamble).

1. 式: 祝儀 (赤・裏・一発・役満・トビ賞. ツモは 3 人から / ロンは振った人から)・精算 (成績 × レート + 祝儀 × 1 枚の額)・
   途中で抜けたらラス扱い・レートと祝儀の選択肢・賭け事を嫌う傾き (traits から. 0〜1・慎重ほど強い・強欲ほど弱い・性格の既定の幅)・
   行き過ぎの線 (嫌う傾きが強いほど低い).
2. 本体で (一時データ): 始められる所の総当たり (家・カフェ・移動中・雀荘・誰かといる) で, 始める画面 (offer) が出る = 本当に始まる.
   持ち合わせが足りない・閉店間際は始まらず, ゲーム代も払わない. 二重に始めない. 打っている間は帰る・移動・一人の行動ができない.
   開き直し (App を作り直す) で続きから. 1 試合を最後まで打ち, お金の動き = ゲーム代 + 勝ち負け + トップ賞 (家計簿とも合う)・
   成績の記録が 1 つ・賭けの記録 (レートありだけ). やめる / 店を離れる (presence.back) はラス扱いで 1 回だけ精算.
   一人の外出の結果の文 (打った回数・打たなかった). 成績の数 (和了率など) が記録と合う. ツモ切りの印 (川の範囲の番号).
3. 口出し: 嫌う傾きの強い相手は, 行き過ぎた賭けに気づくと機嫌が下がり (口に出すことも), 弱い相手は気にしない.
見込み: 1〜2 分 (東風戦を 2 試合・App を 3 回作る).

    python tools/run_test.py --limit 400 tools/test_freetable.py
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
from core import engine, freetable as FT, mahjong as MJ, mj4, store  # noqa: E402
from testclock import fix_noon  # noqa: E402
from test_table import cheap  # noqa: E402

fix_noon(engine)
_os_noon = FT.places_mod.open_state


def _open_now(pid, dt):
    """testclock の営業時間 (10/18 の昼) の閉まる時刻を, いまの時刻からの残りに置き直す (閉店間際の判定がいまの日付で効くように)."""
    o = dict(_os_noon(pid, dt))
    if o.get("until"):
        from testclock import NOON
        o["until"] = o["until"] - NOON.timestamp() + time.time()
    return o


FT.places_mod.open_state = _open_now


def formulas():
    m = {"n": 4, "points": [30000, 25000, 25000, 20000], "over": False, "rules": mj4.norm_rules(None),
         "result": {"wins": [{"winner": 1, "from": None, "yaku": [("立直", 1), ("一発", 1), ("赤ドラ", 2), ("裏ドラ", 1)], "yakuman": 0}]}}
    assert FT.hand_chips(m) == [-4, 12, -4, -4], FT.hand_chips(m)
    m["result"] = {"wins": [{"winner": 0, "from": 3, "yaku": [("赤ドラ", 1)], "yakuman": 0},
                            {"winner": 2, "from": 3, "yaku": [("国士無双", 13)], "yakuman": 1}]}
    assert FT.hand_chips(m) == [1, 0, 10, -11], FT.hand_chips(m)
    m["over"], m["points"] = True, [52000, 25000, 25000, -2000]
    m["result"] = {"wins": [{"winner": 0, "from": 3, "yaku": [("立直", 1)], "yakuman": 0}]}
    assert FT.hand_chips(m) == [1, 0, 0, -1], "トビ賞"
    # 精算: 30,000 返し (オカ 20)・ウマ 10-20. 1 位 (52-30)+20+20 = 62.0
    m2 = {"n": 4, "points": [52000, 26000, 23000, -1000], "first": 0, "rules": mj4.norm_rules(None)}
    money, sc = FT.settle(m2, "ten5", [3, 0, 0, -3])
    assert sc == [62.0, 6.0, -17.0, -51.0] and abs(sum(sc)) < 1e-9, sc
    assert money == [62 * 50 + 300, 300, -850, -51 * 50 - 300], money
    money, _ = FT.settle(m2, "pin", [3, 0, 0, -3], chip_yen=500)
    assert money[0] == 6200 + 1500, money
    money, sc = FT.settle(m2, "ten5", [0, 0, 0, 0], abandoned=True)
    assert sc[0] == 0 - 20 and money[0] == -1000, (sc, money)      # 抜けたらラス: 返し点より上でも素点は 0・ウマ -20
    assert FT.settle(m2, "none", [3, 0, 0, -3])[0] == [0, 0, 0, 0]
    assert all(r in FT.RATES for r in FT.places_mod.TABLES["jansou"]["free"]["rates"]) and len(FT.RATES) >= 8
    assert all(FT.RATES[k][2] in FT.CHIPS for k in FT.RATES)
    print("祝儀・精算: OK")


class _App:
    def __init__(self, traits):
        self._t = traits

    def traits(self, char):
        return self._t


def aversion():
    from core import moneytalk as MT
    import glob
    import json
    av = {}
    for f in glob.glob(os.path.join(os.path.dirname(HERE), "defaults", "personas", "*.json")):
        t = json.load(open(f, encoding="utf-8")).get("traits") or {}
        av[os.path.basename(f)[:-5]] = MT.MoneyTalk(_App(t)).gamble_aversion({})
    lo, hi = min(av.values()), max(av.values())
    assert 0.05 < lo < 0.3 and 0.8 < hi < 0.99, (lo, hi)
    assert av["tenshin"] < av["genki"] + 0.1 < av["seijitsu"] < av["ojousama"] + 0.01, av
    base = {"caution": 0, "savings": 1.0, "manners": 0, "greed": 0.25, "play": 0}
    f = lambda **k: MT.MoneyTalk(_App(dict(base, **k))).gamble_aversion({})       # noqa: E731
    assert f(caution=-10) > f() > f(caution=10)
    assert f(greed=0.6) < f() < f(manners=8)
    assert f(play=1.0) < f() < f(savings=3.0)
    print("嫌う傾き: OK | %s" % ", ".join("%s %.2f" % kv for kv in sorted(av.items(), key=lambda x: x[1])))


def app_side():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    real_choose = MJ.choose_discard
    MJ.choose_discard = cheap
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("フリー")
        cid = app.settings["active_character"]
        char = app.chars[cid]
        ps = app.life.player_state()
        ps["money"] = 200000
        app.life.save_player()

        def go(place, travel=False):
            if app.bonds.with_rec():
                app.bonds.end(go_home=False)
            now = time.time()
            app.presence.declare("out", now)
            p = app.presence.rec()
            p["solo"] = {"kind": "out", "skill": None, "t": now}
            p["place"] = place
            if travel:
                p["travel"] = {"dir": "go", "t0": now, "arr": now + 600, "from": "home", "to": place, "how": "walk"}     # 本物の移動の記録と同じ欄 (geo.midway が読む)
            else:
                p.pop("travel", None)
                p["arrived"] = now - 30
            app.presence.save()

        def home():
            if app.bonds.with_rec():
                app.bonds.end(go_home=False)
            app.presence.declare("none", time.time())
            app.presence.rec().pop("travel", None)
            app.presence.save()

        def can(label, want):
            ov = app.freetable.offer()
            money = app.life.player_state()["money"]
            try:
                app.freetable.start({"length": "tonpu", "rate": "ten5"})
                assert want, label
                assert app.freetable.current() and app.life.player_state()["money"] == money - 400, label
                app.freetable.data()["current"] = None
            except ValueError as e:
                assert not want, (label, str(e))
                assert app.life.player_state()["money"] == money
            assert bool(ov) == want, (label, ov)
            print("%s: OK | %s" % (label, "○" if want else "×"))

        home()
        can("家", False)
        go("cafe")
        can("カフェ", False)
        go("jansou", travel=True)
        can("雀荘へ移動中", False)
        go("jansou")
        can("雀荘", True)
        app.bonds.start(cid, "meet")
        can("雀荘・誰かといる", False)
        go("jansou")

        # ---- 持ち合わせ・閉店間際・選べない値
        ps = app.life.player_state()
        ps["money"] = 3000
        for opts, msg in (({"rate": "dekapin", "length": "hanchan"}, "持ち合わせ"), ({"rate": "zzz"}, "レート"),
                          ({"rate": "ten5", "chip": 7}, "祝儀"), ({"length": "x"}, "東風戦")):
            try:
                app.freetable.start(opts)
                raise AssertionError(opts)
            except ValueError as e:
                assert msg in str(e), (opts, str(e))
            assert ps["money"] == 3000 and not app.freetable.current()
        ps["money"] = 200000
        real_os = FT.places_mod.open_state
        FT.places_mod.open_state = lambda pid, dt: {"open": True, "until": time.time() + 20 * 60, "note": "", "hours": ""}
        try:
            assert app.freetable.offer()["why"]
            try:
                app.freetable.start({"length": "tonpu", "rate": "ten5"})
                raise AssertionError("閉店間際")
            except ValueError as e:
                assert "閉店" in str(e)
        finally:
            FT.places_mod.open_state = real_os
        print("始められない値: OK")

        # ---- 始める・二重に始めない・ほかのことはできない
        money0 = ps["money"]
        app.freetable.start({"length": "tonpu", "rate": "pin", "chip": 500})
        assert ps["money"] == money0 - 400
        try:
            app.freetable.start({"length": "tonpu", "rate": "pin"})
            raise AssertionError("二重")
        except ValueError:
            pass
        assert ps["money"] == money0 - 400
        assert app.blocked("solo") and app.blocked("game") and app.doing_now()["kind"] == "free_table"
        for f in (lambda: app.come_back(), lambda: app.solo.move("park")):
            try:
                f()
                raise AssertionError("帰れた")
            except ValueError as e:
                assert "対局" in str(e)
        assert app.outdoor.closing() is None
        seats = app.freetable.current()["table"]["seats"]
        assert [s["who"] for s in seats] == ["you", "npc", "npc", "npc"] and len({s["name"] for s in seats[1:]}) == 3
        assert len(app.freetable.data()["pool"]["jansou"]) == FT.POOL
        skills = [p["skill"] for p in app.freetable.data()["pool"]["jansou"]]
        assert max(skills) - min(skills) > 0.1, skills
        print("始める: OK | 客 %s" % "・".join(s["name"] for s in seats[1:]))

        # ---- 開き直し
        cur = app.freetable.current()
        hand_no = cur["mj4"]["hand_no"]
        app = engine.App()
        ps = app.life.player_state()
        assert app.freetable.current() and app.freetable.current()["mj4"]["hand_no"] == hand_no
        assert app.freetable.view()["current"]["mj4"]["hand"]
        print("開き直し: OK")

        # ---- 最後まで
        giri_seen = set()

        def play():
            n, ended = 0, []
            while True:
                gv = app.freetable.view()["current"]
                if not gv:
                    return n, ended
                v = gv["mj4"]
                for st_ in v["seats"]:                  # ツモ切りの印は, その人の川の範囲の番号だけ (重ならない)
                    tg = st_.get("tsumogiri") or []
                    assert len(set(tg)) == len(tg) and all(0 <= k < len(st_["river"]) for k in tg), (st_["river"], tg)
                    giri_seen.update(i for i, _ in enumerate(tg))
                if v["phase"] == "hand_end":
                    r = app.freetable.move({"act": "next"})
                elif v["phase"] == "p_call":
                    r = app.freetable.move({"act": "ron" if v["call_opts"]["ron"] else "pass"})
                elif v["can_tsumo"]:
                    r = app.freetable.move({"act": "tsumo"})
                else:
                    h = v["hand"] + ([v["drawn"]] if v["drawn"] is not None else [])
                    t = v["drawn"] if v["seats"][0]["riichi"] else cheap(h, None, forbid=v["forbid"])
                    r = app.freetable.move({"act": "discard", "tile": t})
                if r.get("ended"):
                    ended.append(r["ended"])
                n += 1
                assert n < 3000
        money1 = ps["money"]
        n, ended = play()
        assert ended == ["closed"], ended
        assert giri_seen, "ツモ切りの印が一度も付かない"
        recs = app.freetable.data()["games"]
        assert len(recs) == 1, recs
        rec = recs[0]
        assert rec["rate"] == "pin" and rec["chip_yen"] == 500 and not rec["abandoned"]
        top_fee = 400 if rec["rank"] == 1 else 0
        assert ps["money"] == money1 + rec["money"] - top_fee - rec["short"], (money1, ps["money"], rec)
        assert rec["fee"] == 400 + top_fee
        gl = app.life.player_state()["gamble_log"]
        assert len(gl) == 1 and gl[0]["net"] == rec["money"] - rec["fee"], gl
        assert rec["hands"] >= 4 and rec["wins"] + rec.get("deal_in", 0) <= rec["hands"]
        s = app.freetable.stats()
        assert s["games"] == 1 and s["avg_rank"] == rec["rank"] and s["hands"] == rec["hands"]
        assert s["win"] == round(100.0 * rec.get("wins", 0) / rec["hands"], 1)
        assert s["net"] == rec["money"] - rec["fee"]
        sv = app.freetable.stats_view("hanchan")
        assert sv["stats"]["games"] == 0 and app.freetable.stats_view("tonpu", "bet")["stats"]["games"] == 1
        assert app.freetable.stats(rate="none")["games"] == 0
        assert not app.blocked("solo") and app.freetable.offer()
        print("1 試合を最後まで: OK | %d 手・%d 位・%s 点・収支 %+d 円・祝儀 %+d 枚・%d 局" % (
            n, rec["rank"], rec["points"], rec["money"], rec["chips"], rec["hands"]))

        # ---- やめる (ラス扱い) と, ノーレート
        money2 = ps["money"]
        app.freetable.start({"length": "tonpu", "rate": "none"})
        r = app.freetable.quit()
        assert r["ended"] == "quit" and not app.freetable.current()
        rec = app.freetable.data()["games"][-1]
        assert rec["abandoned"] and rec["rank"] == 4 and rec["money"] == 0 and ps["money"] == money2 - 400
        assert len(app.life.player_state()["gamble_log"]) == 1               # ノーレートは賭けの記録に残さない
        assert app.freetable.quit() == {"entry": None, "job": None}
        print("やめる: OK")

        # ---- 店を離れた (話しかけられて一人の時間が終わった など) → ラス扱いで 1 回だけ
        app.freetable.start({"length": "tonpu", "rate": "ten5"})
        money3 = ps["money"]
        app.presence.back()
        t = app.freetable.check()
        assert t and "途中で抜けた" in t and not app.freetable.current()
        rec = app.freetable.data()["games"][-1]
        assert rec["abandoned"] and ps["money"] == money3 + rec["money"] - rec["short"]
        assert app.freetable.check() is None and len(app.freetable.data()["games"]) == 3
        print("店を離れた: OK | %s" % t)

        # ---- 画面を長く閉じていた (come_back quiet)
        go("jansou")
        app.freetable.start({"length": "tonpu", "rate": "ten5"})
        app.come_back(quiet=True, at=time.time())
        assert not app.freetable.current() and len(app.freetable.data()["games"]) == 4
        print("画面を閉じていた: OK")

        # ---- 一人の外出の結果の文
        out = app.solo.result("see", 3, time.time(), place="jansou")
        assert "フリーで" in out["text"] and out["money"] == 0, out
        out2 = app.solo.result("see", 1, time.time() + 86400, place="jansou")
        assert "卓には着かなかった" in out2["text"] and out2["money"] == 0, out2
        print("外出の結果: OK | %s / %s" % (out["text"], out2["text"]))

        # ---- 口出し: 嫌う傾き
        mt = app.moneytalk
        now = time.time()
        ps["gamble_log"] = [{"t": now - 3600 * k, "net": -6000, "rate": "pin"} for k in range(1, 5)]
        orig = app.traits
        app.traits = lambda c: {"caution": -12, "savings": 3.0, "manners": 9, "greed": 0.05, "play": -1.0}
        over, n_, loss, av = mt.gamble_over(char, now)
        assert av > 0.9 and over > 0, (over, av)
        app.traits = lambda c: {"caution": 8, "savings": 0.5, "manners": -9, "greed": 0.6, "play": 1.0}
        over2, _, _, av2 = mt.gamble_over(char, now)
        assert av2 < 0.1 and over2 < over, (over2, av2)
        st = app.state(cid)
        st["params"]["mood"] = 60
        assert mt._gamble_tick(char, st, now, 0) is False                    # 嫌わない人は気にしない
        app.traits = lambda c: {"caution": -12, "savings": 3.0, "manners": 9, "greed": 0.05, "play": -1.0}
        hits = 0
        for _ in range(30):
            st["params"]["mood"] = 60
            st.pop("money_talk", None)
            if mt._gamble_tick(char, st, now, 0):
                hits += 1
                assert st["params"]["mood"] < 60
                # 理由の文は「あなたが〜」(主語が無いと, 近況・機嫌を聞かれたとき本人の打ち明け話に読めた. 12/06)
                rs = [r for r in st.get("reasons") or [] if r.get("action") == "_gamble"]
                assert rs and rs[-1]["tell"] == "%sが賭け麻雀を続けている" % app.pronouns(char)[2], rs
        assert 10 < hits < 30, hits
        app.traits = orig
        print("口出し: OK | 嫌う %.2f で 30 回中 %d 回気づく・嫌わない %.2f は気にしない" % (av, hits, av2))
        print("ALL OK")
    finally:
        MJ.choose_discard = real_choose
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    formulas()
    aversion()
    app_side()
