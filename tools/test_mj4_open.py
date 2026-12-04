"""4 人麻雀: 荒牌流局で聴牌した相手の手が開かれる (画面に渡す _mj4_view の result.open).

- 聴牌した相手だけ, 名前・手牌・鳴きが入る. ノーテンの相手とあなたは入らない (あなたの手は元から見えている).
- 鳴いた相手の聴牌も, 鳴きの面子ごと開く.
- 誰も聴牌していなければ空. 途中流局では開かない (open が無い).
- 開き直し (game を JSON で書き戻して読み直す) でも同じものが出る.
見込み: 数秒.

    python tools/run_test.py --limit 60 tools/test_mj4_open.py
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import games, mj4, table as T  # noqa: E402
from test_table import AI, JUNK, TENPAI_9M, fixed_hand  # noqa: E402


def view(m):
    g = games.Games(None)
    tbl = T.new("c1", 4, "free", rnd=random.Random(1))
    game = json.loads(json.dumps({"mj4": m, "table": tbl}))      # 開き直しと同じく, 書き戻したもので見る
    return g._mj4_view(game, {"name": "相手"})


def exhaust(hands, seed=1):
    m = mj4.new_match(4, "tonpu", random.Random(seed))
    m["dealer"] = m["first"] = 0
    fixed_hand(m, hands, [])
    mj4.run(m, AI)
    assert m["result"]["how"] == "流局", m["result"]
    return m


def main():
    # 席 1 だけ聴牌 → 席 1 の手が開く. 席 2・3 (ノーテン) とあなたは入らない
    m = exhaust([JUNK, TENPAI_9M, JUNK, JUNK])
    out = view(m)
    op = out["result"]["open"]
    assert len(op) == 1 and op[0]["name"] == out["seats"][1]["name"], op
    assert sorted(op[0]["hand"]) == sorted(TENPAI_9M) and op[0]["melds"] == [], op
    print("聴牌した相手だけ開く: OK")

    # あなたも聴牌 → あなたは入らない. 席 3 は鳴いて聴牌 → 鳴きごと開く
    m = exhaust([TENPAI_9M, JUNK, JUNK, JUNK])
    m["hands"][3] = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]                # 1-9 萬 + 1 筒 単騎 (の形)
    m["melds"][3] = [{"type": "pon", "tiles": [31, 31, 31], "from": 1, "called": 31}]
    m["result"]["tenpai"] = [True, False, False, True]
    op = view(m)["result"]["open"]
    assert [o["name"] for o in op] == [view(m)["seats"][3]["name"]], op
    assert op[0]["melds"] and op[0]["melds"][0]["tiles"] == [31, 31, 31] and op[0]["melds"][0]["rel"] == 2, op
    print("あなたは入らない・鳴きごと開く: OK")

    # 全員ノーテン → 空
    m = exhaust([JUNK, JUNK, JUNK, JUNK])
    assert view(m)["result"]["open"] == []
    print("誰も聴牌していなければ開かない: OK")

    # 途中流局・和了では open が無い
    m = exhaust([JUNK, TENPAI_9M, JUNK, JUNK])
    m["result"]["how"] = "途中流局"
    assert "open" not in view(m)["result"]
    print("途中流局では開かない: OK")
    print("ALL OK")


if __name__ == "__main__":
    main()
