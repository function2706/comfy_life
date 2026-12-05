"""卓 (3 人以上のゲームの土台. S22 / A27・A28) と 4 人麻雀 (雀魂の段位戦の決まり. S23・S24 / A29).

1. 点数の表 (符・七対子 25・満貫以上・親 1.5 倍・ツモの払い). 役と符そのものは test_mj_yaku.
2. 4 人麻雀の進行 (core/mj4.py): ダブロン (上家取り)・三家和・見送りのフリテン・リーチの供託 (宣言牌でロンなら払わない)・
   本場・連荘・ノーテン罰符・流し満貫・天和 / 地和の印. 鳴き: チー / ポン / 大明槓 / 暗槓 / 加槓・喰い替え・鳴ける相手・
   最後の牌とリーチ後は鳴けない・赤ドラの選び方・AI のポン・一発が消える・嶺上・槓ドラ (暗槓はすぐ, 明槓は後めくり)・
   リーチ後の暗槓・槍槓・包. 途中流局 (九種九牌・四風連打・四家立直・四開槓). 終わり (延長・サドンデス・和了りやめ・トビの
   切り替え)・順位 (同点は起家に近い方)・ウマオカ・赤ドラの枚数.
   何試合も回して, 点棒と供託の合計がいつも 10 万点・試合が必ず終わる・手の枚数が合う (AI の打牌は軽い版に差し替える).
3. 卓 (core/table.py): 3 人 / 4 人の席の並び・相手の席・常連 (重ならない) / CPU (強さ).
4. 本体で (一時データ): 遊べる所の総当たり (家: ゲーム機の有無 / 相手の家: 好みに games があるか / 雀荘 / カフェ / 公園) で,
   一覧の ok (画面で押せる) と start (本当に始まる) を突き合わせる. 雀荘の場代は始まったときに 1 回だけ (断られたら払わない・
   お金が足りなければ始まらない). 人前でできない罰・一発以外の形は断る. おまかせは人前でできる罰だけ. 二重に始めない.
   開き直し (App を作り直す) で続きから. 雀荘を出たら打ち切り. 1 試合を最後まで打って, 罰の決着が 1 回だけ.
   一人で雀荘に行って卓に着かなければ払わない (フリー卓は test_freetable).
見込み: 6 分ほど (鳴く AI で 10 試合・App を 3 回作る・本体で 1 試合).

    python tools/run_test.py --limit 900 tools/test_table.py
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


def cheap(hand, vis, fold=False, safe=(), err=0, forbid=()):
    """軽い打牌 (シャンテン数だけ見る). 進行の確かめにだけ使う. forbid: 喰い替えで切れない種類."""
    if fold and safe:
        s = [t for t in hand if t in safe and MJ.kind(t) not in forbid]
        if s:
            return s[0]
    c = MJ.to_counts(hand)
    best = None
    for t in sorted(set(hand), key=MJ.sort_key):
        k0 = MJ.kind(t)
        if k0 in forbid:
            continue
        c[k0] -= 1
        k = (MJ.shanten(c), -(k0 >= 27 or k0 % 9 in (0, 8)), random.random())
        c[k0] += 1
        if best is None or k < best[0]:
            best = (k, t)
    return best[1] if best else hand[0]


AI = lambda s: {"err": 0.05, "attack": 0.5, "riichi": 0.7, "call": 0.0}       # noqa: E731   鳴かない (決まりの確かめ)
AI_CALL = lambda s: {"err": 0.05, "attack": 0.5, "riichi": 0.0, "call": 1.0}   # noqa: E731   鳴ける時は鳴く (役の道があれば)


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
    assert mj4.win_points(2, 0, False, False, fu=40) == {"ron": 2600}
    assert mj4.limit_name(5, False) == "満貫" and mj4.limit_name(13, False) == "数え役満" and mj4.limit_name(4, False) == ""
    print("点数の表: OK")


def fixed_hand(m, hands, wall, rinshan=(16, 16, 16, 16)):
    """手牌と山を決めた局を作る (ドラ表示は 9 筒 = 1 筒がドラ. 槓ドラ・裏も同じ. 決まった手には 1 筒を入れない)."""
    mj4.deal(m, 70, random.Random(0))
    m.update({"wall": list(wall), "dora": [17], "ura": [17], "dora_pool": [17] * 5, "ura_pool": [17] * 5,
              "rinshan": list(rinshan), "hands": [sorted(h, key=MJ.sort_key) for h in hands], "turn": m["dealer"]})


def force(seat_tiles):
    """AI の打牌を決める: {席: 切る種類の並び} (手にあれば先頭から). 無ければ軽い打牌."""
    def choose(hand, vis, fold=False, safe=(), err=0, forbid=()):
        for k in seat_tiles:
            for t in hand:
                if MJ.kind(t) == k and k not in forbid:
                    return t
        return cheap(hand, vis, fold, safe, err, forbid)
    return choose


# 一一一 二三四 五六七 東東東 + 九 待ちの単騎 (どこからでも 9m で和了れる. 役は場風 / 自風の東 = 東家なら)
TENPAI_9M = [0, 0, 0, 1, 2, 3, 4, 5, 6, 27, 27, 27, 8]
# 白白白 の刻子 + ... 9m 単騎 (役牌 白)
HAKU_9M = [31, 31, 31, 1, 2, 3, 4, 5, 6, 10, 11, 12, 8]
JUNK = [9, 11, 13, 15, 17, 18, 20, 22, 24, 26, 28, 30, 32]        # バラバラ (聴牌しない)


def rules():
    real_choose = MJ.choose_discard
    try:
        _rules()
        _calls()
        _aborts()
        _ends()
    finally:
        MJ.choose_discard = real_choose


def _rules():
    # ---- ダブロン: 席 0 (あなた) が 9m を切る. 席 1 と 席 3 がどちらも 9m 待ち → 二人とも和了る. 本場と供託は上家取り (席 1)
    m = mj4.new_match(4, "tonpu", random.Random(1))
    m["dealer"] = m["first"] = 0
    m["honba"], m["sticks"] = 1, 1
    m["points"][2] -= 1000
    fixed_hand(m, [JUNK[:12] + [33], HAKU_9M, JUNK, sorted([31, 31, 31, 1, 2, 3, 4, 5, 6, 19, 20, 21, 8])], [8] + [16] * 20)
    mj4.run(m, AI)                              # あなたが 9m を引く
    assert m["phase"] == "p_turn" and m["drawn"][0] == 8, m["phase"]
    mj4.player_discard(m, 8)
    mj4.run(m, AI)
    r = m["result"]
    assert r and [w["winner"] for w in r["wins"]] == [1, 3] and r["how"] == "ロン", r
    p1, p3 = r["wins"][0]["pay"]["ron"], r["wins"][1]["pay"]["ron"]
    assert (p1, p3) == (1300, 1300), (p1, p3)                    # 白のみ 40 符 (門前ロン 10・白の暗刻 8・単騎 2) 1,300
    assert r["moved"][1] == p1 + 300 + 1000 and r["moved"][3] == p3 and r["moved"][0] == -(p1 + 300 + p3), r["moved"]   # 本場・供託は席 1
    assert sum(m["points"]) == 100000 and m["sticks"] == 0, m["points"]
    print("ダブロン (本場・供託は上家取り): OK | %s" % r["moved"])

    # ---- 三家和: 三人が同じ牌で和了れる → 流局 (点は動かない)
    m = mj4.new_match(4, "tonpu", random.Random(1))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [JUNK[:12] + [33], HAKU_9M, HAKU_9M, HAKU_9M], [8] + [16] * 20)
    mj4.run(m, AI)
    mj4.player_discard(m, 8)
    mj4.run(m, AI)
    assert m["result"]["how"] == "途中流局" and m["result"]["reason"] == "三家和" and m["result"]["moved"] == [0] * 4, m["result"]
    assert m["next"]["dealer"] == 0 and m["next"]["honba"] == 1
    print("三家和: OK")

    # ---- 見送り: 席 3 が 9m を切る. あなたと席 1 がロンできる → あなたが見送ると席 1 だけが和了る. あなたはフリテン
    m = mj4.new_match(4, "tonpu", random.Random(2))
    m["dealer"] = m["first"] = 3
    fixed_hand(m, [HAKU_9M, sorted([31, 31, 31, 1, 2, 3, 4, 5, 6, 19, 20, 21, 8]), JUNK, JUNK[:12] + [33]], [8] + [16] * 20)
    MJ.choose_discard = force([8])
    mj4.run(m, AI)                              # 席 3 が引いて 9m を切る
    assert m["phase"] == "p_call" and m["call_opts"]["ron"], m["phase"]
    mj4.player_skip(m)
    assert m["skip"]
    mj4.run(m, AI)
    r = m["result"]
    assert r and [w["winner"] for w in r["wins"]] == [1] and r["from"] == 3, r
    print("見送り → ほかの人だけ和了る: OK")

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

    # ---- リーチ: 宣言牌が通ってから 1,000 点を供託に. 持ち点 1,000 未満・山 4 枚未満・鳴いた手はできない
    m = mj4.new_match(4, "tonpu", random.Random(4))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [TENPAI_9M[:12] + [33], JUNK, JUNK, JUNK], [32] + [16] * 30)
    m["hands"][0] = sorted([0, 0, 0, 1, 2, 3, 4, 5, 6, 27, 27, 27, 33])
    MJ.choose_discard = cheap
    mj4.run(m, AI)
    assert m["riichi_tiles"], m["hands"][0]
    mj4.player_discard(m, m["riichi_tiles"][0], riichi=True)
    assert m["riichi"][0] and m["sticks"] == 0 and m["points"][0] == 25000 and m["ippatsu"][0] and m["double"][0]
    mj4.run(m, AI)
    # リーチ後はツモ切りで山が尽きるまで進む → 流局. 供託 1 本・あなただけ聴牌 (+3,000)
    assert m["result"]["how"] == "流局" and m["sticks"] == 1 and m["points"][0] == 25000 - 1000 + 3000, (m["sticks"], m["points"])
    assert not m["ippatsu"][0]
    m2 = mj4.new_match(4, "tonpu")
    fixed_hand(m2, [TENPAI_9M, JUNK, JUNK, JUNK], [16] * 20)
    m2["points"][0] = 900
    assert not mj4.can_riichi(m2, 0)
    m2["points"][0] = 1000
    m2["wall"] = [16] * 3
    assert not mj4.can_riichi(m2, 0)
    m2["wall"] = [16] * 10
    assert mj4.can_riichi(m2, 0)
    m2["melds"][0] = [{"type": "pon", "tiles": [31, 31, 31], "from": 3, "called": 31}]
    assert not mj4.can_riichi(m2, 0)
    m2["melds"][0] = [{"type": "ankan", "tiles": [31] * 4, "from": None, "called": None}]
    assert mj4.can_riichi(m2, 0)                                 # 暗槓は門前のまま
    # 宣言牌でロンされたら, リーチ棒は出ない
    m = mj4.new_match(4, "tonpu", random.Random(4))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [[0, 0, 0, 1, 2, 3, 4, 5, 6, 27, 27, 27, 33], HAKU_9M[:12] + [33], JUNK, JUNK], [8] + [16] * 30)
    mj4.run(m, AI)
    assert 33 in m["riichi_tiles"]
    mj4.player_discard(m, 33, riichi=True)                       # 中を切ってリーチ → 席 1 は中の単騎で, 役牌 白 で和了る
    mj4.run(m, AI)
    r = m["result"]
    assert r and r["wins"][0]["winner"] == 1, r
    assert m["points"][0] == 25000 - r["wins"][0]["pay"]["ron"] and m["sticks"] == 0, (m["points"], m["sticks"])
    print("リーチと供託 (宣言牌でロンなら払わない・鳴いた手はできない): OK")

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
    # 流し満貫: 捨て牌がすべて幺九牌で, 鳴かれていない → 満貫のツモの払い. ノーテン罰符はなし
    m = mj4.new_match(4, "tonpu", random.Random(6))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [TENPAI_9M, JUNK, JUNK, JUNK], [])
    m["river"] = [[1, 2], [0, 8, 27, 33], [3, 4], [5, 6]]
    mj4.run(m, AI)
    r = m["result"]
    assert r["reason"] == "流し満貫" and r["nagashi"] == [1] and r["moved"] == [-4000, 8000, -2000, -2000], r
    m["river"] = [[1, 2], [0, 8, 27, 33], [3, 4], [5, 6]]
    print("ノーテン罰符・連荘・本場・流し満貫: OK")
    # 和了の形と天和 / 地和 / ダブル立直の印
    m = mj4.new_match(4, "tonpu", random.Random(7))
    fixed_hand(m, [JUNK, JUNK, JUNK, JUNK], [16] * 20)
    assert mj4._ctx(m, m["dealer"], True).get("tenhou") and mj4._ctx(m, (m["dealer"] + 1) % 4, True).get("chiihou")
    mj4._interrupt(m)
    assert not mj4._ctx(m, m["dealer"], True).get("tenhou")
    print("天和・地和の印: OK")


def _calls():
    # ---- ポンとチーの両方ができる: 席 3 (上家) が 3m を切る. あなたは 3m の対子と 45m を持つ
    hand0 = sorted([2, 2, 3, 4, 9, 11, 13, 18, 20, 22, 28, 30, 32])
    m = mj4.new_match(4, "tonpu", random.Random(8))
    m["dealer"] = m["first"] = 3
    fixed_hand(m, [hand0, JUNK, JUNK, JUNK[:12] + [2]], [16] * 30)
    MJ.choose_discard = force([2])
    mj4.run(m, AI)
    o = m["call_opts"]
    assert m["phase"] == "p_call" and o["pon"] == [[2, 2]] and [3, 4] in o["chi"] and not o["ron"], o
    mj4.player_call(m, "chi", o["chi"].index([3, 4]))
    mj4.run(m, AI)
    assert m["phase"] == "p_turn" and m["drawn"][0] is None and m["forbid"] == [2, 5], m["forbid"]              # 喰い替え: 3m と筋の 6m は切れない
    try:
        mj4.player_discard(m, 2)
        raise AssertionError("喰い替えが切れた")
    except ValueError:
        pass
    md = m["melds"][0][0]
    assert md["type"] == "chi" and md["from"] == 3 and md["called"] == 2 and m["taken"][3] == [0], (md, m["taken"])
    assert m["steps"][-1]["call"] == "chi" and m["steps"][-1]["frm"] == 3
    mj4.player_discard(m, 32)
    assert m["phase"] == "claims"
    print("チー・喰い替え・鳴かれた牌の印: OK")

    # ---- 鳴けるのは上家からのチーだけ (対面からはチーできない)・最後の牌は鳴けない
    m = mj4.new_match(4, "tonpu", random.Random(8))
    fixed_hand(m, [hand0, JUNK, JUNK, JUNK], [16] * 30)
    o = mj4.call_options(m, 0, 2, 2)
    assert o["pon"] and not o["chi"], o
    m["wall"] = []
    assert mj4.call_options(m, 0, 2, 3) == {"pon": [], "kan": [], "chi": []}
    m["wall"] = [16]
    m["riichi"][0] = True
    assert mj4.call_options(m, 0, 2, 3) == {"pon": [], "kan": [], "chi": []}      # リーチ後は鳴けない
    # 赤ドラ: 5p と 赤5p を持っていれば, ポンは赤を使う / 使わないの 2 通り
    hand_r = sorted([13, 13, 35, 0, 1, 2, 18, 19, 20, 27, 27, 31, 32], key=MJ.sort_key)
    m["riichi"][0] = False
    m["hands"][0] = hand_r
    o = mj4.call_options(m, 0, 13, 3)
    assert sorted(map(sorted, o["pon"])) == [[13, 13], [13, 35]] and o["kan"] == [[13, 13, 35]], o
    print("鳴ける相手・最後の牌・リーチ後・赤ドラの選び方: OK")

    # ---- AI がポン (役牌): あなたが白を切る → 席 2 が白の対子でポン. 一発が消える. 鳴かれた牌は河から抜ける印
    m = mj4.new_match(4, "tonpu", random.Random(9))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [JUNK[:12] + [31], JUNK, sorted([31, 31, 0, 1, 2, 9, 10, 11, 18, 19, 20, 27, 28]), JUNK], [16] * 30)
    m["ippatsu"][3] = True
    mj4.run(m, AI_CALL)
    mj4.player_discard(m, 31)
    mj4.run(m, AI_CALL)
    md = m["melds"][2]
    assert md and md[0]["type"] == "pon" and md[0]["from"] == 0 and m["taken"][0] == [0], (md, m["taken"])
    assert not m["ippatsu"][3] and m["calls_made"]
    assert len(m["river"][2]) >= 1                                     # 鳴いたあと 1 枚切った
    print("AI のポン (役牌)・一発が消える: OK")

    # ---- 大明槓: 嶺上牌を引き, 槓ドラは次の打牌でめくる. ツモ山の最後が 1 枚減る
    m = mj4.new_match(4, "tonpu", random.Random(10))
    m["dealer"] = m["first"] = 3
    hand0 = sorted([2, 2, 2, 9, 11, 13, 18, 20, 22, 28, 30, 32, 33])
    fixed_hand(m, [hand0, JUNK, JUNK, JUNK[:12] + [2]], [16] * 30, rinshan=[24, 24, 24, 24])
    MJ.choose_discard = force([2])
    mj4.run(m, AI)
    assert m["call_opts"]["kan"] == [[2, 2, 2]]
    wall0 = len(m["wall"])
    mj4.player_call(m, "minkan", 0)
    mj4.run(m, AI)
    assert m["phase"] == "p_turn" and m["drawn"][0] == 24 and len(m["wall"]) == wall0 - 1 and len(m["dora"]) == 1, \
        (m["phase"], m["drawn"], len(m["wall"]), m["dora"])
    assert mj4._ctx(m, 0, True)["rinshan"]
    mj4.player_discard(m, 24)
    assert len(m["dora"]) == 2 and m["kans"] == [0], m["dora"]
    print("大明槓・嶺上・槓ドラ (後めくり): OK")

    # ---- 暗槓: 槓ドラはすぐ. リーチ後は待ちが変わらないときだけ
    m = mj4.new_match(4, "tonpu", random.Random(11))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [sorted([2, 2, 2, 9, 11, 13, 18, 20, 22, 28, 30, 32, 33]), JUNK, JUNK, JUNK], [2] + [16] * 30, rinshan=[24] * 4)
    mj4.run(m, AI)
    assert m["ankan"] == [2], m["ankan"]
    mj4.player_kan(m, "ankan", 2)
    assert len(m["dora"]) == 2 and m["phase"] == "claims"
    mj4.run(m, AI)
    assert m["phase"] == "p_turn" and m["drawn"][0] == 24 and m["melds"][0][0]["type"] == "ankan"
    # リーチ後: 一一一 二三四 ... で 1m を引いても, 待ちが変わるなら槓できない
    m = mj4.new_match(4, "tonpu")
    fixed_hand(m, [JUNK, JUNK, JUNK, JUNK], [16] * 30)
    m["hands"][0] = sorted([0, 0, 0, 1, 9, 10, 11, 18, 19, 20, 27, 27, 27, 0])     # 一一一二萬: 二萬・三萬待ち → 槓すると二萬だけ
    m["drawn"][0] = 0
    m["riichi"][0] = True
    assert mj4.ankan_options(m, 0) == [], mj4.ankan_options(m, 0)       # 1112m の形は 1m を槓すると待ちが変わる
    m["hands"][0] = sorted([0, 0, 0, 9, 10, 11, 18, 19, 20, 27, 27, 33, 33, 0])
    assert mj4.ankan_options(m, 0) == [0]                                 # 刻子のままなら槓できる
    print("暗槓 (槓ドラはすぐ・リーチ後は待ちが変わらないときだけ): OK")

    # ---- 加槓と槍槓: あなたが白のポンに加槓 → 席 1 が白待ちで槍槓
    m = mj4.new_match(4, "tonpu", random.Random(12))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [sorted([9, 11, 13, 18, 20, 22, 28, 30, 32, 0]), sorted([1, 2, 3, 4, 5, 6, 10, 11, 12, 19, 20, 21, 31]), JUNK, JUNK], [31] + [16] * 30)
    m["melds"][0] = [{"type": "pon", "tiles": [31, 31, 31], "from": 2, "called": 31}]
    mj4.run(m, AI)
    assert m["kakan"] == [31], m["kakan"]
    mj4.player_kan(m, "kakan", 31)
    mj4.run(m, AI)
    r = m["result"]
    assert r and r["wins"][0]["winner"] == 1 and "槍槓" in dict(r["wins"][0]["yaku"]), r
    print("加槓・槍槓: OK")

    # ---- 包: 白・發をポンしている人に中をポンさせると, 大三元の払いは鳴かせた人
    m = mj4.new_match(4, "tonpu", random.Random(13))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [JUNK[:12] + [33], sorted([33, 33, 0, 1, 2, 9, 27]), JUNK, JUNK], [16] * 30)   # 1 向聴: 中をポンすると聴牌
    m["melds"][1] = [{"type": "pon", "tiles": [31] * 3, "from": 2, "called": 31}, {"type": "pon", "tiles": [32] * 3, "from": 3, "called": 32}]
    mj4.run(m, AI_CALL)
    mj4.player_discard(m, 33)
    MJ.choose_discard = force([27])
    mj4.run(m, AI_CALL)
    assert m["pao"].get("1") == [0, "大三元"], m["pao"]
    # 席 1 がツモで大三元 → あなたが全部払う
    m["hands"][1] = sorted([0, 1, 2, 9, 9])
    res = {"han": 13, "fu": 30, "yaku": [("大三元", 13)], "yakuman": 1}
    pts0 = list(m["points"])
    mj4._settle(m, [mj4._win_entry(m, 1, None, res, 9)])
    moved = [m["points"][s] - pts0[s] for s in range(4)]
    assert moved[0] == -32000 and moved[1] == 32000 and moved[2] == 0 and moved[3] == 0, moved
    # 四槓子の包: 3 つ槓している人に大明槓させる
    m = mj4.new_match(4, "tonpu", random.Random(13))
    fixed_hand(m, [JUNK, JUNK, JUNK, JUNK], [16] * 30)
    m["melds"][2] = [{"type": t, "tiles": [k] * 4, "from": 1, "called": k} for t, k in (("minkan", 0), ("ankan", 9), ("kakan", 18))]
    m["hands"][2] = [27, 27, 27, 28]
    m["last"] = {"who": 1, "t": 27}
    m["river"][1] = [27]
    mj4._do_call(m, 2, "minkan", [27, 27, 27])
    assert m["pao"].get("2") == [1, "四槓子"], m["pao"]
    print("包 (大三元をツモ → 鳴かせた人が全部・四槓子): OK")


def _aborts():
    # 九種九牌: 第一ツモで幺九牌が 9 種以上
    m = mj4.new_match(4, "tonpu", random.Random(14))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [[0, 8, 9, 17, 18, 26, 27, 28, 29, 1, 2, 3, 4], JUNK, JUNK, JUNK], [30] + [16] * 30)
    mj4.run(m, AI)
    assert m["kyuushu"]
    mj4.player_kyuushu(m)
    assert m["result"]["reason"] == "九種九牌" and m["next"]["dealer"] == 0 and m["next"]["honba"] == 1
    # 四風連打: 最初の 4 枚がすべて東
    m = mj4.new_match(4, "tonpu", random.Random(15))
    m["dealer"] = m["first"] = 1
    fixed_hand(m, [sorted(JUNK[:12] + [27]), sorted(JUNK[:12] + [27]), sorted(JUNK[:12] + [27]), sorted(JUNK[:12] + [27])], [16] * 30)
    MJ.choose_discard = force([27])
    mj4.run(m, AI)
    mj4.player_discard(m, 27)
    mj4.run(m, AI)
    assert m["result"]["reason"] == "四風連打", m["result"]
    # 四家立直: 3 人がリーチしているところで, あなたもリーチ (宣言牌が通る)
    m = mj4.new_match(4, "tonpu", random.Random(16))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [[0, 0, 0, 1, 2, 3, 4, 5, 6, 27, 27, 27, 33], JUNK, JUNK, JUNK], [32] + [16] * 30)
    for s in (1, 2, 3):
        m["riichi"][s] = True
    MJ.choose_discard = cheap
    mj4.run(m, AI)
    mj4.player_discard(m, m["riichi_tiles"][0], riichi=True)
    mj4.run(m, AI)
    assert m["result"]["reason"] == "四家立直" and m["sticks"] == 1, m["result"]
    # 四開槓: 2 人以上で 4 回槓したら, 次の打牌が通ったところで流局
    m = mj4.new_match(4, "tonpu", random.Random(17))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, [sorted([2, 2, 2, 9, 11, 13, 18, 20, 22, 28, 30, 32, 33]), JUNK, JUNK, JUNK], [2] + [16] * 30, rinshan=[24] * 4)
    m["kans"] = [1, 2, 3]
    mj4.run(m, AI)
    mj4.player_kan(m, "ankan", 2)
    mj4.run(m, AI)
    assert mj4.ankan_options(m, 0) == []                               # 5 回目はできない
    mj4.player_discard(m, 24)
    mj4.run(m, AI)
    assert m["result"]["reason"] == "四開槓", m["result"]
    print("途中流局 (九種九牌・四風連打・四家立直・四開槓): OK")


def _ends():
    def ended(points, wind=0, kyoku=3, dealer=3, renchan=False, length="tonpu", **rules):
        m = mj4.new_match(4, length, rules=rules)
        m["points"] = list(points)
        m["dealer"], m["first"], m["kyoku"], m["wind"] = dealer, 0, kyoku, wind
        mj4._next_hand(m, renchan, not renchan)
        return m
    m = ended([26000, 25000, 25000, 24000])
    assert not m["over"] and m["next"]["wind"] == 1                  # 東 4 局で誰も 30,000 点に届かない → 南入
    assert ended([26000, 25000, 25000, 24000], west=False)["over"]   # 延長なし → 終わり
    assert ended([31000, 25000, 25000, 19000])["over"]                # 30,000 点に届いた → 終わり
    m = ended([26000, 25000, 25000, 24000], wind=1, kyoku=0, dealer=0)
    assert not m["over"]                                              # 南入の途中: まだ誰も届かない
    assert ended([30000, 25000, 25000, 20000], wind=1, kyoku=0, dealer=0)["over"]     # 延長は届いたら終わり (サドンデス)
    assert ended([26000, 25000, 25000, 24000], wind=1, kyoku=3, dealer=3)["over"]     # 延長の場の 4 局まで
    m = ended([26000, 25000, 25000, 24000], length="hanchan")
    assert not m["over"] and m["next"]["wind"] == 1                  # 半荘は南場へ
    m = ended([26000, 25000, 25000, 24000], wind=1, length="hanchan")
    assert not m["over"] and m["next"]["wind"] == 2                  # 半荘の南 4 局 → 西入
    # 和了りやめ: オーラスで親がトップ・30,000 点以上で連荘 → 終わり (切り替え)
    assert ended([20000, 25000, 25000, 30000], renchan=True)["over"]
    assert not ended([20000, 25000, 25000, 30000], renchan=True, yame=False)["over"]
    assert not ended([20000, 31000, 25000, 24000], renchan=True)["over"]          # 親がトップでない → 続ける
    # トビ (切り替え)
    m = mj4.new_match(4, "hanchan")
    m["points"] = [-100, 50000, 25100, 25000]
    m["dealer"], m["kyoku"] = 1, 1
    mj4._next_hand(m, True, False)
    assert m["over"]
    m = mj4.new_match(4, "hanchan", rules={"tobi": False})
    m["points"] = [-100, 50000, 25100, 25000]
    m["dealer"], m["kyoku"] = 1, 1
    mj4._next_hand(m, True, False)
    assert not m["over"]
    # 順位 (同点は起家に近い方)・ウマオカ
    m = mj4.new_match(4, "tonpu")
    m["first"] = 2
    m["points"] = [25000, 25000, 30000, 20000]
    assert mj4.ranks(m) == [2, 3, 1, 4], mj4.ranks(m)
    m["points"] = [40000, 30000, 20000, 10000]
    m["first"] = 0
    assert mj4.final_scores(m) == [50.0, 10.0, -20.0, -40.0], mj4.final_scores(m)        # 10-20 + オカ 20
    m["rules"] = mj4.norm_rules({"uma": "none", "oka": False})
    assert mj4.final_scores(m) == [15.0, 5.0, -5.0, -15.0], mj4.final_scores(m)
    assert mj4.norm_rules({"aka": "4", "kuitan": "false", "uma": "x"}) == dict(mj4.DEFAULT_RULES, aka=4, kuitan=False)
    # 赤ドラの枚数
    for aka, want in ((0, []), (3, [34, 35, 36]), (4, [34, 35, 35, 36])):
        w = mj4.make_wall(aka, random.Random(1))
        assert sorted(t for t in w if t >= 34) == want and len(w) == 136, (aka, w)
    print("終わり (延長・サドンデス・和了りやめ・トビ)・順位・ウマオカ・赤ドラの枚数: OK")

    # ---- 何試合も回す: 合計がいつも 10 万点・必ず終わる・手の枚数が合う (鳴く AI と鳴くあなた)
    MJ.choose_discard = cheap
    random.seed(7)
    hands = 0
    kinds = {}
    for k in range(10):
        m = mj4.new_match(4, "hanchan" if k % 2 else "tonpu", rules={"aka": (0, 3, 4)[k % 3], "kuitan": k % 4 != 1})
        n = 0
        while not m["over"]:
            mj4.start_hand(m)
            n += 1
            while True:
                mj4.run(m, lambda s: {"err": 0.05, "attack": 0.5, "riichi": 0.7, "call": 0.7})
                if m["phase"] == "hand_end":
                    break
                if m["phase"] == "p_call":
                    o = m["call_opts"]
                    if o["ron"]:
                        (mj4.player_ron if random.random() < 0.7 else mj4.player_skip)(m)
                    elif o["pon"] and random.random() < 0.4:
                        mj4.player_call(m, "pon", 0)
                    elif o["chi"] and random.random() < 0.2:
                        mj4.player_call(m, "chi", 0)
                    elif o["kan"] and random.random() < 0.3:
                        mj4.player_call(m, "minkan", 0)
                    else:
                        mj4.player_skip(m)
                elif m["can_tsumo"]:
                    mj4.player_tsumo(m)
                elif m["ankan"] and random.random() < 0.5:
                    mj4.player_kan(m, "ankan", m["ankan"][0])
                elif m["kakan"] and random.random() < 0.5:
                    mj4.player_kan(m, "kakan", m["kakan"][0])
                elif m["riichi_tiles"] and random.random() < 0.6:
                    mj4.player_discard(m, m["riichi_tiles"][0], riichi=True)
                else:
                    mj4.player_discard(m, m["drawn"][0] if m["riichi"][0] else cheap(m["hands"][0], None, forbid=m["forbid"]))
                for s in range(4):
                    assert len(m["hands"][s]) + 3 * len(m["melds"][s]) in (13, 14), (s, m["hands"][s], m["melds"][s])
            r = m["result"]
            kinds[r.get("reason") or r["how"]] = kinds.get(r.get("reason") or r["how"], 0) + 1
            if any(m["melds"][s] for s in range(4)):
                kinds["鳴き"] = kinds.get("鳴き", 0) + 1
            assert sum(m["points"]) + 1000 * m["sticks"] == 100000, (m["points"], m["sticks"])
            assert n < 80
        hands += n
    assert kinds.get("鳴き"), kinds
    print("10 試合 %d 局: 合計 10 万点・必ず終わる・手の枚数: OK | %s" % (hands, kinds))


def migrate_old():
    """以前の版 (鳴きなし) で始めた途中の試合: 同じ局を同じ種で配り直す (何度呼んでも同じ)・点はそのまま・続けられる. 局の終わりは結果の形だけ."""
    import copy
    m = mj4.new_match(4, "tonpu", random.Random(20))
    mj4.start_hand(m)
    old = copy.deepcopy(m)
    for k in ("melds", "taken", "rules", "fresh", "kans", "rinshan", "dora_pool", "ura_pool", "dora_pending", "rinshan_draw",
              "riichi_pay", "pao", "calls_made", "ippatsu", "double", "claim", "call_opts", "forbid", "ankan", "kakan", "kyuushu"):
        old.pop(k, None)
    old.update({"hand_no": 3, "points": [30000, 20000, 26000, 24000], "sticks": 0})
    a, b = copy.deepcopy(old), copy.deepcopy(old)
    assert mj4.migrate(a) and mj4.migrate(b) and a["hands"] == b["hands"] and a["hand_no"] == 3
    assert a["points"] == [30000, 20000, 26000, 24000] and a["rules"] == mj4.DEFAULT_RULES
    assert not mj4.migrate(a)                                             # 二度目は何もしない
    mj4.run(a, AI)
    assert a["phase"] in ("p_turn", "p_call", "hand_end"), a["phase"]
    c = copy.deepcopy(old)
    c["phase"] = "hand_end"
    c["result"] = {"winner": 1, "from": 0, "how": "ロン", "yaku": [["役牌 白", 1]], "han": 1, "yakuman": False, "limit": "",
                   "win_tile": 8, "moved": [-1000, 1000, 0, 0], "hand": [1], "label": "東1局"}
    assert mj4.migrate(c) and c["result"]["wins"][0]["winner"] == 1 and c["melds"] == [[], [], [], []]
    print("以前の版の途中の試合: OK")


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
        ends, n, nsteps, nriichi, nwin = [], 0, 0, 0, 0
        pv = None
        while st.get("game"):
            v = app.games.view(char, st, app.context(char, st, engine.datetime.now()))["current"]["mj4"]
            if pv is not None:          # 一人ずつ見せる順 (steps): 前の画面の捨て牌 + steps の順 = いまの捨て牌. 手番の順に並ぶ
                assert v["step_id"] == pv["step_id"] + 1, (pv["step_id"], v["step_id"])
                old = [[] for _ in v["seats"]] if pv["phase"] == "hand_end" else [list(s["river"]) for s in pv["seats"]]
                nxt = None              # 次に切るはずの席 (鳴き・槓のあとは鳴いた人)
                for st_ in v["steps"]:
                    seat = st_["s"]
                    if "t" not in st_:
                        nxt = seat
                        continue
                    old[seat].append(st_["t"])
                    assert nxt is None or seat == nxt, v["steps"]
                    nxt = (seat + 1) % len(v["seats"])
                    _rc = st_.get("r")
                    assert not _rc or v["seats"][seat]["riichi"], v["steps"]
                    if _rc:             # 宣言牌 (画面で横にする) = リーチを宣言した捨て牌
                        assert v["seats"][seat]["riichi_at"] == len(old[seat]) - 1, (seat, v["seats"][seat], v["steps"])
                        nriichi += 1
                for s in v["seats"]:
                    assert (s["riichi_at"] is not None) == bool(s["riichi"]), s
                    assert s["riichi_at"] is None or s["riichi_at"] < len(s["river"]), s
                assert old == [list(s["river"]) for s in v["seats"]], (old, v["steps"])
                nsteps += len(v["steps"])
                # 手ごとの直前の値 (before): 最初の手の前 = 前の画面の点・供託. 和了の手の前 + 精算 = いまの点
                # (画面は見せていない手の前の値を出す. 和了・リーチ棒の精算が先に見えないように. 12/05)
                if v["steps"]:
                    b0 = v["steps"][0]["before"]
                    assert b0["points"] == [s["points"] for s in pv["seats"]] and b0["sticks"] == pv["sticks"], (b0, pv["sticks"])
                for st_ in v["steps"]:
                    assert set(st_["before"]) == {"points", "sticks", "honba", "round", "wall", "dora"}, st_
                ws = [st_ for st_ in v["steps"] if "win" in st_]
                if ws and v["phase"] == "hand_end" and not v.get("over"):
                    mv = v["result"]["moved"]
                    assert [p + d for p, d in zip(ws[0]["before"]["points"], mv)] == [s["points"] for s in v["seats"]], (ws[0], mv)
                    nwin += 1
            pv =dict(v, seats=[dict(s, river=list(s["river"])) for s in v["seats"]])    # 捨て牌は進行の並びそのものなので写す
            if v["phase"] == "hand_end":
                r = app.games.move(cid, {"act": "next"})
            elif v["phase"] == "p_call":
                r = app.games.move(cid, {"act": "ron" if v["call_opts"]["ron"] else "pass"})
            elif v["can_tsumo"]:
                r = app.games.move(cid, {"act": "tsumo"})
            else:
                h = v["hand"] + ([v["drawn"]] if v["drawn"] is not None else [])
                t = v["drawn"] if v["seats"][0]["riichi"] else cheap(h, None, forbid=v["forbid"])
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
        print("手ごとの直前の点・供託 (和了 %d 回で精算と突き合わせ): OK" % nwin)
        recs = engine.store.load(engine.store.wpath("game_stats.json"), [])
        assert recs[-1]["gid"] == "mahjong4" and recs[-1]["result"] == ends[0] and recs[-1]["rank"] in (1, 2, 3, 4), recs[-1]
        assert sum(1 for r in recs if r["result"] in ("win", "lose")) == 1, recs           # 決着は 1 試合 1 回だけ (閉じるで二重にならない)
        sg = next(g for g in app.games.stats() if g["gid"] == "mahjong4")
        assert sg["win"] + sg["lose"] == 1 and sg["avg_rank"] == recs[-1]["rank"] and sg["by"][0]["name"] == char["name"], sg
        iv = app.info_view()
        assert iv["games"] and iv["life"]["days"] >= 1 and iv["life"]["people"] >= 1, iv
        print("1 試合を最後まで: OK | %s・%d 手・券 %s・捨てた順 %d 枚・宣言牌 %d・成績 %s" % (ends[0], n, got, nsteps, nriichi,
                                                                              {k: sg[k] for k in ("n", "win", "lose", "quit")}))

        # ---- 一人で雀荘: 打つのはフリー卓 (tools/test_freetable.py). 卓に着かなければ払わない
        reset()
        money = ps["money"]
        out = app.solo.result("see", 2.5, time.time(), place="jansou")
        assert ps["money"] == money and out["money"] == 0 and "着かなかった" in out["text"], (money, ps["money"], out)
        print("一人で雀荘: OK | %s" % out.get("text"))
        print("ALL OK")
    finally:
        MJ.choose_discard = real_choose
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    points()
    rules()
    migrate_old()
    seats()
    app_side()
