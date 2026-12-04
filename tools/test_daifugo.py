"""大富豪 (S25 / A30. core/daifugo.py・core/games.py の卓).

1. 決まり: 出し方の読み取り (1 枚・組・階段・ジョーカー)・強さ (革命・11 バック・ジョーカー・スペ 3 返し)・縛り・8 切り・
   場が流れる (全員パス / 最後に出した人が上がっている)・反則上がり・都落ち・交換 (下の身分は一番強い札, あなたが上なら選ぶ)・
   最初に出す人 (♦3 / 前の大貧民)・順位 (同点は最後の局)・決まりの切り替え (なしなら起きない).
2. 何試合も回す (3 人 / 4 人・決まりを変えて): 必ず終わる・札の数が合う・局の点の合計が合う・画面の「出せる札」が本当に出せる.
3. 本体で (一時データ): 遊べる所の総当たり (家のゲーム機の有無・相手の家・雀荘 (牌だけ)・カフェ) で, 一覧の ok と start を突き合わせる.
   人数 3 / 4・局数・決まりが次の初期値に残る・おかしな人数 / 局数は断る・人前でできない罰は断る・二重に始めない・
   開き直しで続きから・外に出たら打ち切り・1 試合を最後まで (相手の手が一手ずつ返る・罰の決着は 1 回だけ)・4 人麻雀の欄はそのまま.
見込み: 1 分半ほど (自分同士の試合 300 回が 20 秒ほど・App を 2 回作る・本体で 1 試合 (一覧は 1 回 0.2 秒)).

    python tools/run_test.py --limit 300 tools/test_daifugo.py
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
from core import daifugo as D, engine, forfeit as FF, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)
J = D.JOKER


def mk(hands, rules=None, turn=0, **kw):
    m = D.new_match(len(hands), 1, rules, seed=0)
    m.update(hands=[list(h) for h in hands], field=None, last=None, passes=0, lock=None, rev=False, jback=False, out=[], tail=[],
             fouls=[], miyako=None, result=None, log=[], exchange=None, prev=None, turn=turn, phase="play", deal=1)
    m.update(kw)
    return m


def rules():
    R = D.norm_rules({})
    t = lambda cs: [r["type"] for r in D.readings(cs, R)]
    assert t(["5S"]) == ["single"] and t(["5S", "5H"]) == ["group"] and t(["5S", J]) == ["group"] and t([J, J]) == ["group"]
    assert t(["5S", "6H"]) == [] and t(["5S", "6S"]) == []                  # 違う数の 2 枚・2 枚の階段は無い
    assert t(["5S", "6S", "7S"]) == ["stairs"] and t(["5S", J, "7S"]) == ["stairs"] and t(["5S", "6H", "7S"]) == []
    assert t(["QS", "KS", "AS", "2S"]) == ["stairs"]
    assert len(D.readings(["5S", "6S", J], R)) == 2                        # ジョーカーを下にも上にも置ける
    assert t(["5S", "6S", "7S"]) and not D.readings(["5S", "6S", "7S"], D.norm_rules({"kaidan": False}))
    print("出し方の読み取り: OK")

    m = mk([["4S"], ["5S"], ["6D"]], field=None)
    lg = lambda cs: D.legal(m, cs)
    m["field"] = dict(D.readings(["5H"], R)[0], cards=["5H"], by=1)
    assert lg(["6S"]) and not lg(["5S"]) and not lg(["4S"]) and not lg(["6S", "6H"]) and lg([J]) and lg(["2S"])
    m["rev"] = True
    assert lg(["4S"]) and not lg(["6S"]) and lg([J]), "革命で逆に"
    m["jback"] = True
    assert lg(["6S"]) and not lg(["4S"]), "革命 + 11 バックで戻る"
    m.update(rev=False, jback=False)
    m["field"] = dict(D.readings([J], R)[0], cards=[J], by=1)
    assert lg(["3S"]) and not lg(["3H"]) and not lg(["2S"]), "ジョーカーにはスペ 3 だけ"
    m["rules"] = D.norm_rules({"spe3": False})
    assert not lg(["3S"])
    m["rules"] = R
    m["field"] = dict(D.readings(["5S", "6S", "7S"], R)[0], cards=["5S", "6S", "7S"], by=1)
    assert lg(["8H", "9H", "TH"]) and not lg(["7H", "8H", "9H"]) and not lg(["8H", "9H", "TH", "JH"])
    m["lock"] = ["S", "S", "S"]
    assert not lg(["8H", "9H", "TH"]) and lg(["8S", "9S", "TS"]), "縛り"
    print("強さ・革命・11 バック・ジョーカー・スペ 3・縛り: OK")

    # 8 切り: 出した人から. 11 バック: 場が流れるまで
    m = mk([["8S", "3H", "4H"], ["9S", "9H"], ["KS", "KH"]])
    D.play(m, 0, ["8S"])
    assert m["field"] is None and m["turn"] == 0, "8 切り"
    m = mk([["8S", "3H", "4H"], ["9S", "9H"], ["KS", "KH"]], rules={"yagiri": False})
    D.play(m, 0, ["8S"])
    assert m["field"] and m["turn"] == 1
    m = mk([["JS", "3H", "4H"], ["9S", "QH"], ["KS", "5H"]])
    D.play(m, 0, ["JS"])
    assert m["jback"] and D.legal(m, ["9S"]) and not D.legal(m, ["QH"])
    D.play(m, 1, ["9S"])
    D.pass_turn(m, 2)
    D.pass_turn(m, 0)
    assert m["field"] is None and m["turn"] == 1 and not m["jback"], "全員パスで流れて, 最後に出した人から"
    # 革命 (4 枚) と革命返し
    m = mk([["5S", "5H", "5D", "5C", "3S"], ["6S", "6H", "6D", "6C", "4S"], ["2S", "2H"]])
    D.play(m, 0, ["5S", "5H", "5D", "5C"])
    assert m["rev"] and m["events"][-1]["type"] == "rev"
    m["field"] = None
    m["turn"] = 1
    D.play(m, 1, ["6S", "6H", "6D", "6C"])
    assert not m["rev"]
    m = mk([["5S", "5H", "5D", "5C", "3S"], ["4S"], ["2S"]], rules={"kakumei": False})
    D.play(m, 0, ["5S", "5H", "5D", "5C"])
    assert not m["rev"]
    # 縛り: 続けて同じスート
    m = mk([["5S", "3H"], ["6S", "6H", "7D"], ["9S", "9H", "8C"]], rules={"yagiri": False})
    D.play(m, 0, ["5S"])
    D.play(m, 1, ["6S"])
    assert m["lock"] == ["S"] and D.legal(m, ["9S"]) and not D.legal(m, ["9H"])
    # 上がった人のあと: 全員パスで, 上がった人の次から
    m = mk([["5S"], ["3H", "4H"], ["3D", "4D"], ["3C", "4C"]])
    D.play(m, 0, ["5S"])
    assert m["out"] == [0] and m["turn"] == 1
    for s in (1, 2, 3):
        D.pass_turn(m, s)
    assert m["field"] is None and m["turn"] == 1, (m["turn"], m["log"])
    print("8 切り・11 バック・革命・縛り・場が流れる: OK")

    # 反則上がり
    for last, rl in ((["2S"], {}), ([J], {}), (["8S"], {}), (["3S"], {"rev": True})):
        m = mk([last + [], ["4H", "4D"], ["5H", "5D"]], **rl)
        D.play(m, 0, last)
        assert m["fouls"] == [0] and m["tail"] == [0], last
    m = mk([["2S"], ["4H", "4D"], ["5H", "5D"]], rules={"hansoku": False})
    D.play(m, 0, ["2S"])
    assert m["out"] == [0] and not m["fouls"]
    m = mk([["3S"], ["4H", "4D"], ["5H", "5D"]])
    m["field"] = dict(D.readings([J], m["rules"])[0], cards=[J], by=1)
    m["last"] = 1
    D.play(m, 0, ["3S"])
    assert m["fouls"] == [0], "スペ 3 返しで上がるのも反則"
    print("反則上がり: OK")

    # 交換と都落ち・最初に出す人
    m = D.new_match(4, 3, seed=5)
    D.start_deal(m)
    assert "3D" in m["hands"][m["turn"]] and m["phase"] == "play"
    m["places"] = [3, 1, 0, 2]               # あなたが大貧民・席 2 が大富豪
    hands0 = None
    D.start_deal(m)
    assert m["turn"] == 0 and m["phase"] == "play", "前の大貧民から"
    row = next(r for r in m["exchange"]["pairs"] if r["poor"] == 0)
    assert row["rich"] == 2 and row["k"] == 2 and len(row["down"]) == 2
    deck = D.norm_rules({})["jokers"] + 52
    assert sum(len(h) for h in m["hands"]) == deck
    m["places"] = [0, 3, 1, 2]               # あなたが大富豪: 返す札を選ぶまで待つ
    D.start_deal(m)
    assert m["phase"] == "exchange" and m["exchange"]["wait"] == 2
    try:
        D.player_give(m, m["hands"][0][:1])
        raise AssertionError("1 枚で通った")
    except ValueError:
        pass
    give = m["hands"][0][:2]
    D.player_give(m, give)
    assert m["phase"] == "play" and all(c in m["hands"][1] for c in give) and sum(len(h) for h in m["hands"]) == deck
    # 都落ち: 前の大富豪 (あなた) より先に上がった
    m = mk([["4S", "6S"], ["5S"], ["9H", "9D"], ["KH", "KD"]], prev=[0, 1, 2, 3], turn=1)
    D.play(m, 1, ["5S"])
    assert m["out"] == [1] and m["miyako"] == 0 and m["tail"] == [0] and m["hands"][0] == []
    m = mk([["4S", "6S"], ["5S"], ["9H", "9D"], ["KH", "KD"]], prev=[0, 1, 2, 3], turn=1, rules={"miyako": False})
    D.play(m, 1, ["5S"])
    assert m["miyako"] is None and m["tail"] == []
    # 順位: 同点は最後の局
    m = mk([[], [], []], points=[3, 3, 0], history=[[1, 0, 2]])
    assert D.ranks(m) == [2, 1, 3]
    print("交換・都落ち・最初に出す人・順位: OK")


def sims():
    t0 = time.time()
    ai = lambda s: {"err": 0.05, "skill": 0.7, "attack": 0.5}
    nfoul = nmiya = nrev = 0
    for seed in range(300):
        rr = {"jokers": seed % 3, "kaidan": seed % 2 == 0, "hansoku": seed % 4 != 1, "kakumei": seed % 5 != 2}
        n = 3 if seed % 4 == 0 else 4
        m = D.new_match(n, 5, rr, seed=seed)
        rnd = random.Random(seed)
        deck = 52 + rr["jokers"]
        while True:
            D.start_deal(m)
            assert sum(len(h) for h in m["hands"]) == deck
            if m["phase"] == "exchange":
                D.player_give(m, m["hands"][0][-m["exchange"]["wait"]:])
            steps = 0
            while m["phase"] == "play":
                D.run(m, ai, rnd=rnd)
                if m["phase"] != "play":
                    break
                can = D.player_can(m)
                ps = D.plays(m, 0)
                assert set(can) == {c for cs, _ in ps for c in cs} and all(c in m["hands"][0] for c in can)
                cs = D.ai_choose(m, 0, ai(0), rnd)
                D.pass_turn(m, 0) if cs is None else D.play(m, 0, cs)
                steps += 1
                assert steps < 500
            for e in m["events"]:
                nfoul += e["type"] == "foul"
                nmiya += e["type"] == "miyako"
                nrev += e["type"] == "rev"
            m["events"] = []
            assert m["phase"] == "deal_end" and sorted(m["result"]["places"]) == list(range(n))
            if m["over"]:
                break
        assert sum(m["points"]) == 5 * n * (n - 1) // 2 and len(m["history"]) == 5
        assert sorted(D.ranks(m)) == list(range(1, n + 1))
    print("300 試合: OK | %.1f 秒・反則 %d・都落ち %d・革命 %d" % (time.time() - t0, nfoul, nmiya, nrev))
    assert nfoul and nmiya and nrev


def app_side():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("大富豪")
        cid = app.settings["active_character"]
        char = app.chars[cid]
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=False)
        B = app.bonds
        st = app.state(cid)
        app.set_params({"affection": 90, "trust": 90, "mood": 80, "energy": 80}, cid)
        ps = app.life.player_state()
        ps["money"] = 100000
        app.forfeit.always = True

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

        def row(gid="daifugo"):
            return next(x for x in app.games.view(char, st, app.context(char, st, engine.datetime.now()))["list"] if x["id"] == gid)

        def check(label, want, mode=None):
            g = row()
            assert g["ok"] == want and bool(g["why"]) == (not want), (label, g["ok"], g["why"])
            assert (g["table"] or {}).get("mode") == mode, (label, g["table"])
            try:
                r = app.games.start("daifugo", cid, {"table": {"length": "3", "seats": 4}})
                assert want and st.get("game") and not r.get("refused"), (label, r)
                tb = st["game"]["table"]
                assert tb["mode"] == mode and len(tb["seats"]) == 4 and tb["seats"][2] == {"who": "char", "cid": cid}
            except ValueError as e:
                assert not want and g["why"] in str(e), (label, str(e), g["why"])
            st["game"] = None
            print("%s: OK | %s" % (label, "○ " + mode if want else "× " + g["why"]))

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
        check("雀荘（牌だけ）", False)
        reset()
        outing("cafe")
        check("カフェ", False)

        reset()
        B.set_stage(cid, "live")
        t = row()["table"]
        assert t["seat_choices"] == [3, 4] and t["length_label"] == "局数" and [x["id"] for x in t["lengths"]] == ["1", "3", "5"]
        assert {r["id"] for r in t["rules"]} == set(D.DEFAULT_RULES)
        for bad in ({"table": {"seats": 5}}, {"table": {"seats": 2}}, {"table": {"length": "4"}}, {"pens": ["strip"], "form": "one"},
                    {"pens": [], "form": "first", "n": 3}):
            try:
                app.games.start("daifugo", cid, bad)
                raise AssertionError("通った: %s" % bad)
            except ValueError as e:
                assert not st.get("game"), bad
                print("断る: OK | %s" % e)
        app.games.start("daifugo", cid, {"table": {"length": "1", "seats": 3, "rules": {"jokers": 2, "yagiri": False}}})
        g = st["game"]
        assert len(g["table"]["seats"]) == 3 and g["table"]["seats"][1]["who"] == "char" and g["dfg"]["rounds"] == 1
        assert g["dfg"]["rules"]["jokers"] == 2 and not g["dfg"]["rules"]["yagiri"]
        last = row()["table"]["last"]
        assert last["seats"] == 3 and last["length"] == "1" and last["rules"]["jokers"] == 2, last
        try:
            app.games.start("daifugo", cid, {"table": {"length": "3"}})
            raise AssertionError("二重に始まった")
        except ValueError as e:
            print("二重に始めない: OK | %s" % e)
        mt = row("mahjong4")["table"]
        assert mt["length_label"] == "長さ" and not mt["seat_choices"] and mt["last"]["length"] in ("tonpu", "hanchan")
        print("人数・局数・決まりが次の初期値に・4 人麻雀の欄はそのまま: OK")

        # 開き直しで続きから・外に出たら打ち切り
        hand0 = list(g["dfg"]["hands"][0])
        app.save_state(cid)
        app2 = engine.App()
        st2 = app2.state(cid)
        assert st2.get("game") and st2["game"]["dfg"]["hands"][0] == hand0, "開き直すと卓が消えた"
        why = app2.blocked("side_job")
        assert why and "ミニゲームの途中" in why, why
        print("開き直し: OK | %s" % why)
        game = st["game"]
        reset()
        B.set_stage(cid, "contact")
        outing("park")
        st["game"] = game
        r = app.games.move(cid, {"act": "pass"})
        assert r.get("ended") == "interrupted" and not st.get("game"), r
        print("外に出たら打ち切り: OK")

        # 1 試合を最後まで (3 局・4 人): 相手の手が一手ずつ返る・罰の決着は 1 回だけ
        reset()
        B.set_stage(cid, "live")
        app.games.start("daifugo", cid, {"pens": ["ticket"], "form": "one", "opt": {}, "table": {"length": "3", "seats": 4, "cpu": "weak"}})
        assert st["game"]["table"]["seats"][1]["name"] == "CPU 1"
        tickets0 = dict(app.forfeit.rec(st)["tickets"])
        ends, n, nframes, rnd = [], 0, 0, random.Random(3)
        ai = {"err": 0.0, "skill": 0.7, "attack": 0.5}
        recs = []
        while st.get("game"):
            cur = app.games.view(char, st, app.context(char, st, engine.datetime.now()))["current"]
            v = cur["dfg"]
            nframes += len(cur["frames"])
            assert all(f["v"]["hand"] is not None for f in cur["frames"])
            m = st["game"]["dfg"]
            if v["phase"] == "deal_end":
                assert v["result"] and len(v["result"]["rows"]) == 4
                r = app.games.move(cid, {"act": "next"})
            elif v["phase"] == "exchange":
                assert v["exchange"]["wait"] and v["exchange"]["rich"]
                r = app.games.move(cid, {"act": "give", "cards": v["hand"][:v["exchange"]["k"]]})
            else:
                assert v["turn"] == 0, v
                cs = D.ai_choose(m, 0, ai, rnd)
                r = app.games.move(cid, {"act": "pass"} if cs is None else {"act": "play", "cards": cs})
            if r.get("entry"):
                recs.append(r["entry"].get("text", "")[:30])
            if r.get("ended"):
                ends.append(r["ended"])
            n += 1
            assert n < 600
        assert ends[-1] == "closed" and ends[:-1] in (["win"], ["lose"]), ends
        tk = app.forfeit.rec(st)["tickets"]
        got = (tk["mine"] - tickets0["mine"], tk["hers"] - tickets0["hers"])
        assert got == ((1, 0) if ends[0] == "win" else (0, 1)), (ends, got)
        assert nframes > n, (nframes, n)
        print("1 試合を最後まで: OK | %s・%d 手・券 %s・途中の盤面 %d 枚・記録 %d 件" % (ends[0], n, got, nframes, len(recs)))
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    rules()
    sims()
    app_side()
