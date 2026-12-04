"""卓 (3 人以上のゲームの土台. S22 / A27・A28) と 4 人麻雀 (鳴きなし. S23 / A29 段 1).

1. 点数の表 (符 30 固定・七対子 25・満貫以上・親 1.5 倍・ツモの払い).
2. 4 人麻雀の進行 (core/mj4.py): 頭ハネ・見送りのフリテン・リーチの供託・本場・連荘・ノーテン罰符・トビ・順位 (同点は起家に近い方).
   何試合も回して, 点棒と供託の合計がいつも 10 万点・試合が必ず終わる (AI の打牌は軽い版に差し替える. 打ち方そのものは test_mahjong 系で).
3. 卓 (core/table.py): 3 人 / 4 人の席の並び・相手の席・常連 (重ならない) / CPU (強さ).
4. 本体で (一時データ): 遊べる所の総当たり (家: ゲーム機の有無 / 相手の家: 好みに games があるか / 雀荘 / カフェ / 公園) で,
   一覧の ok (画面で押せる) と start (本当に始まる) を突き合わせる. 雀荘の場代は始まったときに 1 回だけ (断られたら払わない・
   お金が足りなければ始まらない). 人前でできない罰・一発以外の形は断る. おまかせは人前でできる罰だけ. 二重に始めない.
   開き直し (App を作り直す) で続きから. 雀荘を出たら打ち切り. 1 試合を最後まで打って, 罰の決着が 1 回だけ.
   一人で雀荘に行ったときの場代.
見込み: 1 分ほど (App を 3 回作る・試合を数回).

    python tools/run_test.py --limit 300 tools/test_table.py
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
from core import engine, forfeit as FF, mahjong as MJ, mj4, store, table as T  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def cheap(hand, vis, fold, safe, err):
    """軽い打牌 (シャンテン数だけ見る). 進行の確かめにだけ使う."""
    if fold and safe:
        s = [t for t in hand if t in safe]
        if s:
            return s[0]
    c = MJ.to_counts(hand)
    best = None
    for t in sorted(set(hand)):
        c[t] -= 1
        k = (MJ.shanten(c), -(t >= 27 or t % 9 in (0, 8)), random.random())
        c[t] += 1
        if best is None or k < best[0]:
            best = (k, t)
    return best[1]


AI = lambda s: {"err": 0.05, "attack": 0.5, "riichi": 0.7}       # noqa: E731


def points():
    assert mj4.win_points(1, False, False, False) == {"ron": 1000}
    assert mj4.win_points(1, False, True, False) == {"ron": 1500}
    assert mj4.win_points(3, False, False, False) == {"ron": 3900}
    assert mj4.win_points(3, False, True, False) == {"ron": 5800}
    assert mj4.win_points(4, False, False, False) == {"ron": 7700}
    assert mj4.win_points(5, False, False, False) == {"ron": 8000}
    assert mj4.win_points(5, False, True, False) == {"ron": 12000}
    assert mj4.win_points(6, False, False, False) == {"ron": 12000}
    assert mj4.win_points(8, False, False, False) == {"ron": 16000}
    assert mj4.win_points(11, False, False, False) == {"ron": 24000}
    assert mj4.win_points(13, False, False, False) == {"ron": 32000}
    assert mj4.win_points(1, True, True, False) == {"ron": 48000}
    assert mj4.win_points(1, False, False, True) == {"dealer": 500, "child": 300}
    assert mj4.win_points(1, False, True, True) == {"dealer": 0, "child": 500}
    assert mj4.win_points(5, False, False, True) == {"dealer": 4000, "child": 2000}
    assert mj4.win_points(2, False, False, False, fu=25) == {"ron": 1600}           # 七対子
    assert mj4.limit_name(5, False) == "満貫" and mj4.limit_name(13, False) == "数え役満" and mj4.limit_name(4, False) == ""
    print("点数の表: OK")


def fixed_hand(m, hands, wall):
    """手牌と山を決めた局を作る (王牌のドラは 0 番 = 一萬の表示 → 二萬がドラ)."""
    m.update({"hand_no": 1, "wall": list(wall), "dora": [33], "ura": [33], "hands": [sorted(h) for h in hands],
              "drawn": [None] * 4, "river": [[] for _ in range(4)], "riichi": [False] * 4, "turn": m["dealer"],
              "phase": "draw", "last": None, "result": None, "can_tsumo": False, "riichi_tiles": [], "skip": False,
              "skip_perm": False, "ron_res": None, "events": []})


# 一一一 二三四 五六七 東東東 + 九 待ちの単騎 (どこからでも 9m で和了れる. 役は場風 / 自風の東 = 東家なら)
TENPAI_9M = [0, 0, 0, 1, 2, 3, 4, 5, 6, 27, 27, 27, 8]
# 白白白 の刻子 + ... 9m 単騎 (役牌 白)
HAKU_9M = [31, 31, 31, 1, 2, 3, 4, 5, 6, 10, 11, 12, 8]
JUNK = [9, 11, 13, 15, 17, 18, 20, 22, 24, 26, 28, 30, 32]        # バラバラ (聴牌しない)


def rules():
    # ---- 頭ハネ: 席 0 (あなた) が 9m を切る. 席 1 と 席 3 がどちらも 9m 待ち → 下家の 1 が和了る
    m = mj4.new_match(4, "tonpu", random.Random(1))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [JUNK[:12] + [8], HAKU_9M, JUNK, HAKU_9M[:12] + [8]], [8] + [16] * 20)
    m["hands"][3] = sorted([31, 31, 31, 1, 2, 3, 4, 5, 6, 19, 20, 21, 8])
    m["hands"][0] = sorted(JUNK[:12] + [33])
    mj4.run(m, AI)                              # あなたが 9m を引く
    assert m["phase"] == "p_turn" and m["drawn"][0] == 8, m["phase"]
    mj4.player_discard(m, 8)
    mj4.run(m, AI)
    r = m["result"]
    assert r and r["winner"] == 1 and r["from"] == 0 and r["how"] == "ロン", r
    assert m["points"][1] - 25000 == r["moved"][1] > 0 and sum(m["points"]) == 100000, m["points"]
    print("頭ハネ (下家が先): OK | %s %s" % (r["yaku"], r["moved"]))

    # ---- 見送り: 席 3 が 9m を切る. あなた (席 0 = 下家) が先にロンできる → 見送ると席 1 が和了る. あなたはフリテン
    m = mj4.new_match(4, "tonpu", random.Random(2))
    m["dealer"] = m["first"] = 3
    fixed_hand(m, [HAKU_9M, HAKU_9M[:12] + [8], JUNK, JUNK[:12] + [33]], [8] + [16] * 20)
    m["hands"][1] = sorted([31, 31, 31, 1, 2, 3, 4, 5, 6, 19, 20, 21, 8])
    m["hands"][0] = sorted(HAKU_9M)
    real_choose = MJ.choose_discard
    MJ.choose_discard = lambda h, v, f, s, e: 8 if 8 in h else h[0]
    try:
        mj4.run(m, AI)                          # 席 3 が引いて 9m を切る
    finally:
        MJ.choose_discard = real_choose
    assert m["phase"] == "p_ron", m["phase"]
    mj4.player_skip(m)
    assert m["skip"]
    mj4.run(m, AI)
    r = m["result"]
    assert r and r["winner"] == 1 and r["from"] == 3, r
    print("見送り → 次の席が和了る: OK")

    # ---- 見送りのフリテンは自分が切るまで
    m = mj4.new_match(4, "tonpu", random.Random(3))
    fixed_hand(m, [HAKU_9M, JUNK, JUNK, JUNK], [16] * 20)
    m["skip"] = True
    m["last"] = {"who": 3, "t": 8}
    assert mj4.furiten(m, 0)
    m["phase"] = "p_turn"
    m["hands"][0].append(16)
    m["drawn"][0] = 16
    mj4.player_discard(m, 16)
    assert not m["skip"] and not mj4.furiten(m, 0)
    m["river"][0].append(8)                                     # 自分の河に当たり牌 = フリテン
    assert mj4.furiten(m, 0)
    print("フリテン: OK")

    # ---- リーチ: 1,000 点を供託に. 持ち点 1,000 未満・山 4 枚未満はできない. 供託は次に和了った人へ
    m = mj4.new_match(4, "tonpu", random.Random(4))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [TENPAI_9M[:12] + [33], JUNK, JUNK, JUNK], [32] + [16] * 30)
    m["hands"][0] = sorted([0, 0, 0, 1, 2, 3, 4, 5, 6, 27, 27, 27, 33])
    mj4.run(m, AI)
    assert m["riichi_tiles"], m["hands"][0]                      # 北を切れば 9m 待ち… ではなく ドラ表示 = 中 (33) ... 何かで聴牌
    mj4.player_discard(m, m["riichi_tiles"][0], riichi=True)
    assert m["riichi"][0] and m["sticks"] == 1 and m["points"][0] == 24000
    m2 = mj4.new_match(4, "tonpu")
    m2["points"][0] = 900
    fixed_hand(m2, [TENPAI_9M, JUNK, JUNK, JUNK], [16] * 20)
    assert not mj4.can_riichi(m2, 0)
    m2["points"][0] = 1000
    m2["wall"] = [16] * 3
    assert not mj4.can_riichi(m2, 0)
    print("リーチと供託: OK")

    # ---- ノーテン罰符・連荘・本場
    m = mj4.new_match(4, "tonpu", random.Random(5))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [TENPAI_9M, JUNK, JUNK, JUNK], [])
    mj4.run(m, AI)
    r = m["result"]
    assert r["how"] == "流局" and r["moved"] == [3000, -1000, -1000, -1000], r
    assert m["next"]["dealer"] == 0 and m["next"]["honba"] == 1, m["next"]          # 親が聴牌 → 連荘
    mj4.start_hand(m)
    assert m["honba"] == 1 and mj4.round_label(m) == "東1局・1本場"
    m = mj4.new_match(4, "tonpu", random.Random(6))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [JUNK, TENPAI_9M, TENPAI_9M, JUNK], [])
    mj4.run(m, AI)
    assert m["result"]["moved"] == [-1500, 1500, 1500, -1500], m["result"]
    assert m["next"]["dealer"] == 1 and m["next"]["honba"] == 1 and m["next"]["kyoku"] == 1
    print("ノーテン罰符・連荘・本場: OK")

    # ---- トビ・終わり・順位
    m = mj4.new_match(4, "tonpu")
    m["points"] = [26000, 25000, 25000, 24000]
    m["dealer"], m["first"], m["kyoku"] = 3, 0, 3
    mj4._next_hand(m, False, True)
    assert m["over"]                                         # 東 4 局で親が流れた → 東風戦は終わり
    m = mj4.new_match(4, "hanchan")
    m["dealer"], m["first"], m["kyoku"] = 3, 0, 3
    mj4._next_hand(m, False, True)
    assert not m["over"] and m["next"]["wind"] == 1            # 半荘は南場へ
    m["points"] = [-100, 50000, 25100, 25000]
    mj4._next_hand(m, True, False)
    assert m["over"]                                         # トビ
    m = mj4.new_match(4, "tonpu")
    m["first"] = 2
    m["points"] = [25000, 25000, 30000, 20000]
    assert mj4.ranks(m) == [3, 4, 1, 2] or mj4.ranks(m) == [2, 3, 1, 4], mj4.ranks(m)
    assert mj4.ranks(m)[0] < mj4.ranks(m)[1] and mj4.ranks(m)[3] == 4   # 同点は起家 (2) に近い順: 席 0 (2 つ目) が 席 1 (3 つ目) より上
    print("終わり・トビ・順位: OK")

    # ---- 何試合も回す: 合計がいつも 10 万点・必ず終わる
    real_choose = MJ.choose_discard
    MJ.choose_discard = cheap
    try:
        random.seed(7)
        hands = 0
        for k in range(12):
            m = mj4.new_match(4, "hanchan" if k % 2 else "tonpu")
            n = 0
            while not m["over"]:
                mj4.start_hand(m)
                n += 1
                while True:
                    mj4.run(m, AI)
                    if m["phase"] == "hand_end":
                        break
                    if m["phase"] == "p_ron":
                        (mj4.player_ron if random.random() < 0.7 else mj4.player_skip)(m)
                    elif m["can_tsumo"]:
                        mj4.player_tsumo(m)
                    elif m["riichi_tiles"] and random.random() < 0.6:
                        mj4.player_discard(m, m["riichi_tiles"][0], riichi=True)
                    else:
                        mj4.player_discard(m, m["drawn"][0] if m["riichi"][0] else cheap(m["hands"][0], None, False, [], 0))
                assert sum(m["points"]) + 1000 * m["sticks"] == 100000, (m["points"], m["sticks"])
                assert n < 60
            hands += n
    finally:
        MJ.choose_discard = real_choose
    print("12 試合 %d 局: 合計 10 万点・必ず終わる: OK" % hands)


def seats():
    t = T.new("c1", 4, "real", "jansou", rnd=random.Random(1))
    assert [s["who"] for s in t["seats"]] == ["you", "npc", "char", "npc"]
    names = [s["name"] for s in t["seats"] if s["who"] == "npc"]
    assert len(set(names)) == 2 and all(n in [r["name"] for r in T.places_mod.TABLES["jansou"]["regulars"]] for n in names)
    assert [v["pos"] for v in T.view(t, "ひな")] == ["bottom", "right", "top", "left"]
    assert T.seat_of(t, "char") == 2 and T.name_of(t, 2, "ひな") == "ひな"
    t3 = T.new("c1", 3, "video", cpu="strong")
    assert [s["who"] for s in t3["seats"]] == ["you", "char", "npc"] and t3["seats"][2]["cpu"]
    assert t3["seats"][2]["skill"] == T.CPU["strong"]["skill"] and [v["pos"] for v in T.view(t3, "x")] == ["bottom", "right", "left"]
    for bad in ((2, "video", None), (4, "real", "cafe"), (4, "video", None, "ultra")):
        try:
            T.new("c1", *bad)
            raise AssertionError("通った: %s" % (bad,))
        except ValueError:
            pass
    print("卓の席: OK")


def app_side():
    random.seed(11)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    real_choose = MJ.choose_discard
    MJ.choose_discard = cheap
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("卓")
        cid = app.settings["active_character"]
        char = app.chars[cid]
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=False)
        B = app.bonds
        st = app.state(cid)
        app.set_params({"affection": 90, "trust": 90, "mood": 80, "energy": 80}, cid)
        ps = app.life.player_state()
        ps["money"] = 100000
        app.forfeit.always = True        # 罰の組み合わせを受けるかは, 断られる所だけ本物で

        def reset():
            st["game"] = None
            st["override"] = None
            if B.with_rec():
                B.end(go_home=False)
            app.presence.declare("none", time.time())
            app.presence.rec()["pos"] = "home:me"
            app.presence.rec().pop("travel", None)

        def outing(place):
            B.start(cid, "meet")
            now = time.time()
            st["override"] = {"outing": True, "place": place, "location": place, "until": now + 3600, "arr": now - 60,
                              "leave": now + 3000, "from_action": place}

        def row():
            return next(x for x in app.games.view(char, st, app.context(char, st, engine.datetime.now()))["list"] if x["id"] == "mahjong4")

        def check(label, want, mode=None):
            g = row()
            assert g["ok"] == want and bool(g["why"]) == (not want), (label, g["ok"], g["why"])
            assert (g["table"] or {}).get("mode") == mode, (label, g["table"])
            money = ps["money"]
            try:
                r = app.games.start("mahjong4", cid, {"table": {"length": "tonpu"}})
                assert want and st.get("game") and not r.get("refused"), (label, r)
                tb = st["game"]["table"]
                assert tb["mode"] == mode and len(tb["seats"]) == 4 and tb["seats"][2] == {"who": "char", "cid": cid}
                fee = 400 if mode == "real" else 0
                assert ps["money"] == money - fee, (label, money, ps["money"])
            except ValueError as e:
                assert not want and g["why"] in str(e), (label, str(e), g["why"])
                assert ps["money"] == money
            st["game"] = None
            print("%s: OK | %s" % (label, "○ " + mode if want else "× " + g["why"]))

        # ---- 遊べる所
        B.set_stage(cid, "live")
        reset()
        check("家・ゲーム機なし", False)
        ps["items"]["console"] = 1
        check("家・ゲーム機あり", True, "video")
        B.set_stage(cid, "visit")
        reset()
        B.start(cid, "visit")
        char["likes"] = ["books"]
        check("相手の家・ゲームが好きでない", False)
        char["likes"] = ["games"]
        check("相手の家・ゲームが好き", True, "video")
        reset()
        B.set_stage(cid, "contact")
        outing("jansou")
        check("雀荘", True, "real")
        reset()
        outing("cafe")
        check("カフェ", False)
        reset()
        outing("park")
        check("公園", False)

        # ---- 罰と形の決まり・二重に始めない・場代は 1 回だけ
        reset()
        outing("jansou")
        for bad in ({"pens": ["strip"], "form": "one"}, {"pens": ["skinship"], "form": "one"}, {"pens": [], "form": "first", "n": 3},
                    {"pens": ["money"], "form": "n", "n": 3}):
            try:
                app.games.start("mahjong4", cid, bad)
                raise AssertionError("通った: %s" % bad)
            except ValueError as e:
                assert not st.get("game"), bad
                print("断る: OK | %s" % e)
        money = ps["money"]
        app.games.start("mahjong4", cid, {"pens": ["chores"], "form": "one", "opt": {}, "table": {"length": "hanchan"}})
        assert st.get("game") and ps["money"] == money - 700, (money, ps["money"])
        try:
            app.games.start("mahjong4", cid, {"table": {"length": "tonpu"}})
            raise AssertionError("二重に始まった")
        except ValueError as e:
            assert ps["money"] == money - 700, "二重に場代"
            print("二重に始めない: OK | %s" % e)
        st["game"] = None
        for _ in range(8):           # おまかせ: 人前でできる罰だけ
            st["game"] = None
            app.games.start("mahjong4", cid, {"omakase": True, "form": "one", "table": {}})
            b = (st.get("game") or {}).get("bout") or {}
            assert all(FF.PEN[p]["privacy"] == "public" for p in b.get("pens", [])), b
        st["game"] = None
        ps["money"] = 300
        try:
            app.games.start("mahjong4", cid, {"table": {"length": "tonpu"}})
            raise AssertionError("お金が足りないのに始まった")
        except ValueError as e:
            assert ps["money"] == 300 and not st.get("game")
            print("場代が足りない: OK | %s" % e)
        ps["money"] = 100000
        app.forfeit.always = False
        app.set_params({"affection": 5, "trust": 5, "mood": 10}, cid)
        money = ps["money"]
        refused = 0
        for _ in range(6):
            st["game"] = None
            r = app.games.start("mahjong4", cid, {"pens": ["money", "ticket", "date"], "form": "one", "opt": {"money": 10000}})
            if r.get("refused"):
                refused += 1
                assert not st.get("game")
        assert ps["money"] == money - 400 * (6 - refused), (money, ps["money"], refused)
        print("断られたら場代は払わない: OK (6 回のうち %d 回断られた)" % refused)
        app.set_params({"affection": 90, "trust": 90, "mood": 80}, cid)
        app.forfeit.always = True

        # ---- 開き直し (App を作り直す) で続きから・雀荘を出たら打ち切り
        reset()
        B.set_stage(cid, "live")                 # 家のゲーム機で始めて, 開き直す
        app.games.start("mahjong4", cid, {"table": {"length": "tonpu"}})
        m0 = st["game"]["mj4"]
        hand0 = list(m0["hands"][0])
        app.save_state(cid)
        app2 = engine.App()
        st2 = app2.state(cid)
        assert st2.get("game") and st2["game"]["mj4"]["hands"][0] == hand0, "開き直すと卓が消えた"
        why = app2.blocked("side_job")
        assert why and "ミニゲームの途中" in why, ("卓の途中なのに内職ができる", why)
        print("開き直し: OK | %s" % why)
        game = st.get("game")
        reset()
        B.set_stage(cid, "contact")
        outing("park")
        st["game"] = game
        r = app.games.move(cid, {"act": "discard", "tile": game["mj4"]["hands"][0][0]})
        assert r.get("ended") == "interrupted" and not st.get("game"), r
        print("雀荘を出たら打ち切り: OK")

        # ---- 家のゲーム機で 1 試合を最後まで: 罰の決着は 1 回だけ
        reset()
        B.set_stage(cid, "live")
        app.games.start("mahjong4", cid, {"pens": ["ticket"], "form": "one", "opt": {}, "table": {"length": "tonpu", "cpu": "weak"}})
        assert st["game"]["table"]["seats"][1]["name"] == "CPU 1"
        tickets0 = dict(app.forfeit.rec(st)["tickets"])
        ends, n, nsteps, nriichi = [], 0, 0, 0
        pv = None
        while st.get("game"):
            v = app.games.view(char, st, app.context(char, st, engine.datetime.now()))["current"]["mj4"]
            if pv is not None:          # 一人ずつ見せる順 (steps): 前の画面の捨て牌 + steps の順 = いまの捨て牌. 手番の順に並ぶ
                assert v["step_id"] == pv["step_id"] + 1, (pv["step_id"], v["step_id"])
                old = [[] for _ in v["seats"]] if pv["phase"] == "hand_end" else [list(s["river"]) for s in pv["seats"]]
                for k, (seat, t, _rc) in enumerate(v["steps"]):
                    old[seat].append(t)
                    if k:
                        assert seat == (v["steps"][k - 1][0] + 1) % len(v["seats"]), v["steps"]
                    assert not _rc or v["seats"][seat]["riichi"], v["steps"]
                    if _rc:             # 宣言牌 (画面で横にする) = リーチを宣言した捨て牌
                        assert v["seats"][seat]["riichi_at"] == len(old[seat]) - 1, (seat, v["seats"][seat], v["steps"])
                        nriichi += 1
                for s in v["seats"]:
                    assert (s["riichi_at"] is not None) == bool(s["riichi"]), s
                    assert s["riichi_at"] is None or s["riichi_at"] < len(s["river"]), s
                assert old == [list(s["river"]) for s in v["seats"]], (old, v["steps"])
                nsteps += len(v["steps"])
            pv = dict(v, seats=[dict(s, river=list(s["river"])) for s in v["seats"]])    # 捨て牌は進行の並びそのものなので写す
            if v["phase"] == "hand_end":
                r = app.games.move(cid, {"act": "next"})
            elif v["phase"] == "p_ron":
                r = app.games.move(cid, {"act": "ron"})
            elif v["can_tsumo"]:
                r = app.games.move(cid, {"act": "tsumo"})
            else:
                h = v["hand"] + ([v["drawn"]] if v["drawn"] is not None else [])
                t = v["drawn"] if v["seats"][0]["riichi"] else cheap(h, None, False, [], 0)
                r = app.games.move(cid, {"act": "discard", "tile": t})
            if r.get("ended"):
                ends.append(r["ended"])
            n += 1
            assert n < 2000
        assert ends[-1] == "closed" and ends[:-1] in (["win"], ["lose"]), ends
        tk = app.forfeit.rec(st)["tickets"]
        got = (tk["mine"] - tickets0["mine"], tk["hers"] - tickets0["hers"])
        assert got == ((1, 0) if ends[0] == "win" else (0, 1)), (ends, got)
        assert nsteps > n, (nsteps, n)
        print("1 試合を最後まで: OK | %s・%d 手・券 %s・捨てた順 %d 枚・宣言牌 %d" % (ends[0], n, got, nsteps, nriichi))

        # ---- 一人で雀荘: 半荘の回数ぶんの場代
        reset()
        money = ps["money"]
        out = app.solo.result("see", 2.5, time.time(), place="jansou")
        assert ps["money"] == money - 1400 and out["money"] == -1400, (money, ps["money"], out)
        print("一人で雀荘: OK | %s" % out.get("text"))
        print("ALL OK")
    finally:
        MJ.choose_discard = real_choose
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    points()
    rules()
    seats()
    app_side()
