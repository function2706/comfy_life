"""麻雀の成績の新しい指標 (core/mjstats.py. フリー卓と相手キャラとの 4 人麻雀で共通).

1. 集計の両側: リーチ和了 / 副露して放銃 (相手はリーチ) / 親のツモかぶり / 流局 (聴牌・ノーテン・流し満貫) /
   途中流局 / ダマの跳満。既存の数 (和了・放銃・リーチ・副露・流局など) の定義が変わらないこと。
2. 整合性: リーチ・副露・親の内訳 (勝ち+放銃+流局+他家の和了) が元の数と合う。放銃は相手リーチ / そうでないの
   合計が放銃数と合う。流局の収支は聴牌料+ノーテン罰符+流し満貫と合う。役の出現は和了ごとに数え、
   ドラ類を除いても和了数以上 (1 回の和了に役が複数付くため)。
3. 過去の記録 (印なし) は新しい指標の分母に入らず、既存のまとめには入る (freetable.stats)。
   オーラスの順位と逆転、順位の推移、持ち点の最大・最小、相手ごとの収支、相手キャラとの関係の数。
見込み: 数秒。

    python tools/run_test.py --limit 60 tools/test_mjstats.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from core import freetable as FT, mj4, mjstats  # noqa: E402


def hand(dealer=0, riichi=(False,) * 4, melds=None, wins=None, moved=None, points=None,
         how=None, tenpai=None, nagashi=None, wind=0, kyoku=0, length="hanchan", n=4):
    wins = wins or []
    return {"n": n, "length": length, "wind": wind, "kyoku": kyoku, "first": 0, "dealer": dealer,
            "points": points or [25000] * 4, "riichi": list(riichi),
            "melds": melds or [[] for _ in range(4)],
            "result": {"wins": wins, "moved": moved or [0] * 4, "how": how or ("ロン" if wins else "流局"),
                       "tenpai": tenpai or [False] * 4, "nagashi": nagashi or []}}


def win(winner, frm, yaku, han, fu=30, limit="", points=8000, yakuman=0):
    return {"winner": winner, "from": frm, "yaku": yaku, "han": han, "fu": fu, "limit": limit,
            "points": points, "yakuman": yakuman}


def main():
    a = mjstats.new_acc()
    # 1. 親でリーチ和了 (相手キャラ=席1からロン・一発・裏2・赤1・満貫)
    mjstats.count_hand(a, hand(dealer=0, riichi=(True, False, False, False),
                               wins=[win(0, 1, [["立直", 1], ["一発", 1], ["裏ドラ", 2], ["赤ドラ", 1], ["門前清自摸和", 0]], 5, limit="満貫")],
                               moved=[8000, -8000, 0, 0], points=[33000, 17000, 25000, 25000]), her=1)
    # 2. 副露して、リーチした相手キャラへ放銃
    mjstats.count_hand(a, hand(dealer=2, riichi=(False, True, False, False),
                               melds=[[{"type": "pon"}], [], [], []],
                               wins=[win(1, 0, [["立直", 1]], 3, points=5200)],
                               moved=[-5200, 5200, 0, 0], points=[27800, 22200, 25000, 25000]), her=1)
    # 3. 子で親 (席1) のツモかぶり
    mjstats.count_hand(a, hand(dealer=1, wins=[win(1, None, [["門前清自摸和", 1]], 2, points=6000)],
                               moved=[-2000, 6000, -2000, -2000], points=[25800, 28200, 23000, 23000]), her=1)
    # 4. 流局で聴牌 (+1500) / 5. 途中流局 / 6. 流局でノーテン (-1500)
    mjstats.count_hand(a, hand(dealer=3, tenpai=[True, False, True, False], moved=[1500, -1500, 1500, -1500],
                               points=[27300, 26700, 24500, 21500]), her=1)
    mjstats.count_hand(a, hand(dealer=3, how="途中流局", tenpai=[False] * 4,
                               points=[27300, 26700, 24500, 21500]), her=1)
    mjstats.count_hand(a, hand(dealer=0, tenpai=[False, True, True, True], moved=[-1500, 500, 500, 500],
                               points=[25800, 27200, 25000, 22000]), her=1)
    # 7. ダマの跳満ツモ (オーラス。入る前の順位は 2 位)
    mjstats.count_hand(a, hand(dealer=1, wind=1, kyoku=3,
                               wins=[win(0, None, [["平和", 1], ["ドラ", 5]], 6, limit="跳満", points=12000)],
                               moved=[12000, -6000, -3000, -3000], points=[37800, 21200, 22000, 19000]), her=1)
    mjstats.finish_acc(a, {"points": [37800, 21200, 22000, 19000]}, 1, opp_net={"三浦さん": -3000, "小野さん": 1000})

    # 既存の数の定義
    assert (a["hands"], a["wins"], a["win_pts"], a["tsumo"], a["dama"], a["deal_in"], a["deal_pts"]) == \
        (7, 2, 20000, 1, 1, 1, 5200), a
    assert (a["riichi"], a["calls"], a["draws"], a["draw_tenpai"], a["yakuman"]) == (1, 1, 3, 1, 0), a
    # 内訳の整合性
    assert a["riichi_wins"] + a["riichi_deal_in"] + a["riichi_draws"] + a["riichi_lost"] == a["riichi"]
    assert a["call_wins"] + a["call_deal_in"] + a["call_draws"] + a["call_lost"] == a["calls"]
    assert a["dealer_wins"] + a["dealer_deal_in"] + a["dealer_draws"] + a["dealer_lost"] == a["dealer_hands"] == 2
    assert a["deal_to_riichi"] + a["deal_to_plain"] == a["deal_in"] == 1
    assert a["draw_tenpai_pts"] + a["draw_noten_pts"] + a["nagashi_pts"] == a["draw_pts"] == 0
    assert a["abortive"] == 1 and a["draws"] == 3
    yaku_n = sum(a["yaku"].values())
    assert yaku_n >= a["wins"] and a["yaku"]["立直"] == 1 and a["yaku"]["平和"] == 1, a["yaku"]
    # 新しい指標
    assert (a["mangan"], a["haneman"], a["best_win"], a["ippatsu"], a["ura"], a["ura_n"], a["aka"], a["aka_n"]) == \
        (2, 1, 12000, 1, 1, 2, 1, 1), a
    assert a["dealer_kaburi"] == 1 and a["dama_pts"] == 12000 and a["riichi_win_pts"] == 8000
    assert (a["vs_deal_in"], a["vs_ron"], a["vs_her_wins"], a["vs_her_tsumo"], a["vs_her_deal_in"]) == (1, 1, 2, 1, 0), a
    assert a["all_last_rank"] == 2 and a["final_rank"] == 1 and a["rank_hist"][-1] == 1 and len(a["rank_hist"]) == 7
    assert a["points_max"] == 37800 and a["points_min"] == 25000

    s = mjstats.summarize([a, {"hands": 10, "wins": 9}])   # 印のない古い試合は分母に入らない
    assert s["games"] == 1 and s["hands"] == 7 and s["riichi_win"] == 100.0 and s["reversal"] == 100.0, s
    assert s["opp"][0]["name"] == "三浦さん" and s["avg_han"] == 5.5 and s["avg_fu"] == 30.0, s

    # フリー卓のまとめ: 既存の指標は古い試合も含み、新しい指標だけ印のある試合が分母
    old = {"kind": "mahjong4", "length": "hanchan", "rate": "none", "rank": 2, "points": 26000, "score": 1.0,
           "money": 0, "chips": 0, "fee": 0, "abandoned": False, "tobi": False, "t": 1, "hands": 10, "wins": 5,
           "win_pts": 30000, "deal_in": 1, "deal_pts": 4000, "riichi": 2, "calls": 3, "draws": 2, "draw_tenpai": 1,
           "tsumo": 2, "dama": 1, "yakuman": 0}
    new = dict(old, rank=1, t=2, **a)
    ft = FT.FreeTable.__new__(FT.FreeTable)
    ft.data = lambda: {"games": [old, new]}
    st = ft.stats()
    assert st["games"] == 2 and st["hands"] == 17 and st["win"] == round(100 * 7 / 17, 1), st
    assert st["v2"]["games"] == 1 and st["v2"]["hands"] == 7 and st["v2"]["riichi_win"] == 100.0, st["v2"]
    # 3 人卓は数えない (親の頻度・順位の幅が違うので 4 人の分母に混ぜない)。印だけあっても分母に入らない
    a3 = mjstats.new_acc()
    mjstats.count_hand(a3, hand(n=3, wins=[win(0, 1, [["立直", 1]], 1)]), her=1)
    assert not a3.get("hands"), a3
    assert mjstats.summarize([dict(a, players=3)])["games"] == 0
    # 途中から数え始めた試合 (印なし) は、局を数えても分母に入らない
    amid = {"stats_v": 0}
    mjstats.count_hand(amid, hand(wins=[win(0, 1, [["立直", 1]], 1)]), her=1)
    assert amid["hands"] == 1 and mjstats.summarize([amid])["games"] == 0, amid
    print("麻雀の新しい指標・整合性・過去記録の分母: OK")


if __name__ == "__main__":
    main()
