"""将棋の決まりの芯 (core/shogi.py) の確認.

合法手の生成は初期局面の perft (深さごとの局面数、公表値 30 / 900 / 25470 /
719731) に合わせる。ほかに持ち駒を打つ・二歩・打ち歩詰め・成り (任意と強制)・
行き所の無い駒・王手放置、詰みと合法手なし、千日手と連続王手の千日手、
入玉の点と宣言・持将棋、SFEN / USI の往復と読めない形、得点を見る.
画面・AI は無い.

    python tools/test_shogi.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import shogi  # noqa: E402


def usis(board):
    return {m.usi() for m in shogi.legal_moves(board)}


def play(board, *texts):
    for text in texts:
        board = shogi.push_usi(board, text)
    return board


def raises(fn, label):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError(label)


def lone(piece):
    """5e に先手の駒 1 つだけ (玉は 2a と 9i) の局面."""
    return shogi.from_sfen(
        "7k1/9/9/9/4%s4/9/9/9/K8 b - 1" % piece)


def main():
    # ---- perft: 公表値と一致すること (合法手の総当たり)
    b = shogi.new_board()
    assert b.sfen() == shogi.START_SFEN and b.turn == "b" and not shogi.in_check(b)
    assert [shogi.perft(b, d) for d in range(5)] == [1, 30, 900, 25470, 719731]

    # ---- 駒の動き (5e の駒が動ける先)
    assert usis(lone("P")) >= {"5e5d"}
    assert {u for u in usis(lone("P")) if u.startswith("5e")} == {"5e5d"}
    assert {u for u in usis(lone("L")) if u.startswith("5e")} == {
        "5e5d", "5e5c", "5e5c+", "5e5b", "5e5b+", "5e5a+"}
    assert {u for u in usis(lone("N")) if u.startswith("5e")} == {
        "5e4c", "5e4c+", "5e6c", "5e6c+"}
    assert {u for u in usis(lone("S")) if u.startswith("5e")} == {
        "5e4d", "5e5d", "5e6d", "5e4f", "5e6f"}
    assert {u for u in usis(lone("G")) if u.startswith("5e")} == {
        "5e4d", "5e5d", "5e6d", "5e4e", "5e6e", "5e5f"}
    bishop = {u for u in usis(lone("B")) if u.startswith("5e")}
    assert "5e9a+" in bishop and "5e1a+" in bishop and "5e8h" in bishop
    assert "5e5d" not in bishop and "5e4e" not in bishop
    rook = {u for u in usis(lone("R")) if u.startswith("5e")}
    assert "5e5a+" in rook and "5e9e" in rook and "5e1e" in rook
    assert "5e4d" not in rook
    # 馬・竜は元の動きに 1 マスの動きが足さる
    assert "5e5d" in usis(lone("+B")) and "5e4d" in usis(lone("+B"))
    assert "5e4d" in usis(lone("+R")) and "5e5d" in usis(lone("+R"))
    # 成駒 (と金など) は金の動き
    assert {u for u in usis(lone("+P")) if u.startswith("5e")} == {
        "5e4d", "5e5d", "5e6d", "5e4e", "5e6e", "5e5f"}

    # ---- 成り: 敵陣に入る・出る・中を動くときだけ選べて、行き所が無ければ強制
    b = shogi.from_sfen("7k1/4P4/9/9/9/9/9/9/K8 b - 1")       # 歩 5b
    assert "5b5a+" in usis(b) and "5b5a" not in usis(b)
    b = shogi.from_sfen("7k1/9/4N4/9/9/9/9/9/K8 b - 1")       # 桂 5c
    assert "5c4a+" in usis(b) and "5c4a" not in usis(b)
    b = shogi.from_sfen("7k1/9/9/4N4/9/9/9/9/K8 b - 1")       # 桂 5d -> 4b も行き所が無い
    assert "5d4b+" in usis(b) and "5d4b" not in usis(b)
    b = shogi.from_sfen("7k1/9/4S4/9/9/9/9/9/K8 b - 1")       # 銀 5c から敵陣の外へ
    assert "5c4d" in usis(b) and "5c4d+" in usis(b) and "5c5d" not in usis(b)
    b = shogi.from_sfen("7k1/9/9/4S4/9/9/9/9/K8 b - 1")       # 銀 5d (敵陣の外どうし)
    assert "5d5e+" not in usis(b) and "5d4c+" in usis(b)
    # 金・玉・成駒は成れない
    assert not any(u.endswith("+") for u in usis(lone("G")) if u.startswith("5e"))

    # ---- 持ち駒を打つ: 二歩・行き所の無い所・成歩のある筋はよい
    b = shogi.from_sfen("4k4/9/9/9/9/2P6/9/9/4K4 b P 1")      # 先手の歩 7f
    moves = usis(b)
    assert "P*6e" in moves and not any(u.startswith("P*7") for u in moves)
    b = shogi.from_sfen("4k4/9/9/9/9/2+P6/9/9/4K4 b P 1")     # と金 7f なら二歩でない
    assert "P*7e" in usis(b)
    b = shogi.from_sfen("4k4/9/9/9/9/9/9/9/4K4 b PLN 1")
    moves = usis(b)
    assert "P*5b" in moves and "P*5a" not in moves             # 歩・香は最終段に打てない
    assert "L*5b" in moves and "L*5a" not in moves
    assert "N*5c" in moves and "N*5b" not in moves and "N*5a" not in moves
    # 後手も同じ (向きが逆)
    b = shogi.from_sfen("4k4/9/9/9/9/9/9/9/4K4 w p 1")
    assert "P*5h" in usis(b) and "P*5i" not in usis(b)

    # ---- 打ち歩詰め: 歩を打って詰ます手だけ反則で、金で同じ所はよい
    b = shogi.from_sfen("8k/9/6NS1/9/9/9/9/9/4K4 b PG 1")
    assert "P*1b" not in usis(b) and "G*1b" in usis(b)
    assert "P*1c" in usis(b)                                   # 詰みでない歩打ちはよい
    mated = play(b, "G*1b")
    assert shogi.outcome(mated) == {"winner": "b", "reason": "checkmate",
                                    "claimable": False}
    assert shogi.result_points(mated) == (1.0, 0.0)
    # 逃げ道があれば歩打ちの王手もよい (銀が無い形)
    b = shogi.from_sfen("8k/9/6N2/9/9/9/9/9/4K4 b P 1")
    assert "P*1b" in usis(b)

    # ---- 取った駒は持ち駒になり、成駒は元の種類に戻る
    b = shogi.from_sfen("7k1/9/9/9/4R4/4+p4/9/9/K8 b - 1")    # 飛 5e、と金 5f (後手)
    b = play(b, "5e5f")
    assert b.hands["b"] == {"P": 1}
    assert b.sfen().split()[2] == "P"
    # 打てば持ち駒が減る
    b = play(b, "2a3a", "P*5e")
    assert b.hands["b"] == {} and b.sfen().split()[2] == "-"

    # ---- 王手放置はできない (ピンされた駒は線の上だけ)
    b = shogi.from_sfen("4r3k/9/9/9/9/9/9/4G4/4K4 b - 1")     # 後手飛 5a、金 5h、玉 5i
    moves = usis(b)
    assert "5h5g" in moves and "5h4h" not in moves and "5h6h" not in moves
    # 王手を受けたら、合駒・取る・逃げるのどれかだけ
    b = shogi.from_sfen("4r3k/9/9/9/9/9/9/9/4K4 b G 1")
    assert shogi.in_check(b)
    moves = usis(b)
    assert "G*5h" in moves and "5i4i" in moves and "5i5h" not in moves
    assert "G*4h" not in moves                                 # 王手を防がない合駒はだめ

    # ---- 合法手が無ければ王手でなくても負け
    b = shogi.from_sfen("8k/6G2/7S1/9/9/9/9/9/4K4 w - 1")
    assert not shogi.in_check(b) and not shogi.legal_moves(b)
    assert shogi.outcome(b) == {"winner": "b", "reason": "no_moves", "claimable": False}

    # ---- 千日手: 同じ局面 4 回で引き分け、連続王手ならかけた側の負け
    b = shogi.from_sfen("4k4/9/9/9/3R5/9/9/9/4K4 b - 1")      # 飛 6e
    cycle = ("6e6d", "5a4a", "6d6e", "4a5a")
    for _ in range(2):
        b = play(b, *cycle)
    assert shogi.repetition_count(b) == 3 and shogi.outcome(b) is None
    b = play(b, *cycle)
    assert shogi.repetition_count(b) == 4
    assert shogi.outcome(b) == {"winner": None, "reason": "repetition",
                                "claimable": False}
    assert shogi.result_points(b) == (0.5, 0.5)
    # 持ち駒が違えば同じ局面ではない
    b1 = shogi.from_sfen("4k4/9/9/9/3R5/9/9/9/4K4 b P 1")
    assert b1.position_key() != shogi.from_sfen(
        "4k4/9/9/9/3R5/9/9/9/4K4 b - 1").position_key()
    # 連続王手の千日手
    b = shogi.from_sfen("4k4/9/9/9/4R4/9/9/9/4K4 w - 1")      # 飛 5e、後手玉 5a に王手
    cycle = ("5a4a", "5e4e", "4a5a", "4e5e")
    for _ in range(3):
        b = play(b, *cycle)
    assert shogi.outcome(b) == {"winner": "w", "reason": "perpetual_check",
                                "claimable": False}

    # ---- 入玉: 点の数え方と宣言の境界 (27 点法は先手 28 点・後手 27 点)
    b = shogi.from_sfen("4K4/5G3/PPPPPPPPP/9/9/9/9/9/k8 b RB2G2S2N2L 1")
    assert shogi.entering_king_points(b, "b") == 28
    assert shogi.can_declare_win(b) and not shogi.can_declare_win(b, rule=24)
    assert shogi.can_declare_draw(b) and not shogi.can_declare_draw(b, rule=27)
    assert shogi.outcome(b) == {"winner": "b", "reason": "declaration",
                                "claimable": True}
    assert not shogi.is_game_over(b) and shogi.result_points(b) is None
    b = shogi.from_sfen("4K4/5G3/PPPPPPPPP/9/9/9/9/9/k8 b RB2G2S2N1L 1")
    assert shogi.entering_king_points(b, "b") == 27
    assert not shogi.can_declare_win(b) and not shogi.can_declare_win(b, rule=24)
    assert shogi.can_declare_draw(b)
    # 24 点法: 31 点以上で宣言勝ち、30 点までは引き分け、24 点に足りなければ宣言できない
    b = shogi.from_sfen("4K4/5G3/PPPPPPPPP/9/9/9/9/9/k8 b RB2G2S2N2L3P 1")
    assert shogi.entering_king_points(b, "b") == 31
    assert shogi.can_declare_win(b, rule=24) and not shogi.can_declare_draw(b)
    b = shogi.from_sfen("4K4/5G3/PPPPPPPPP/9/9/9/9/9/k8 b RB2G2S2N2L2P 1")
    assert shogi.entering_king_points(b, "b") == 30
    assert not shogi.can_declare_win(b, rule=24) and shogi.can_declare_draw(b)
    b = shogi.from_sfen("4K4/5G3/PPPPPPPPP/9/9/9/9/9/k8 b 2G2S2N2L 1")
    assert shogi.entering_king_points(b, "b") == 18
    assert not shogi.can_declare_win(b, rule=24) and not shogi.can_declare_draw(b)
    # 敵陣の駒が 9 枚では宣言できない (点が足りていても)
    b = shogi.from_sfen("4K4/9/PPPPPPPPP/9/9/9/9/9/k8 b RB2G2S2N2L2P 1")
    assert not shogi.can_declare_win(b)
    # 玉が敵陣にいなければ宣言できない
    b = shogi.from_sfen("9/5G3/PPPPPPPPP/9/9/9/9/9/k3K4 b RB2G2S2N2L 1")
    assert not shogi.can_declare_win(b)
    raises(lambda: shogi.can_declare_win(b, rule=25), "入玉の数え方の指定")
    # 持将棋 (24 点法): 両玉入玉で、足りない側の負け・両方足りれば引き分け
    b = shogi.from_sfen("4K4/9/PPPPPPPPP/9/9/9/ppppppppp/9/4k4 b RB2G2S2N2Lrb2g2s2n2l 1")
    imp = shogi.impasse(b)
    assert imp["sente"] >= 24 and imp["gote"] >= 24 and imp["winner"] is None
    b = shogi.from_sfen("4K4/9/PPPPPPPPP/9/9/9/ppppppppp/9/4k4 b rb2g2s2n2l 1")
    assert shogi.impasse(b)["winner"] == "w"
    assert shogi.impasse(shogi.new_board()) is None

    # ---- 得点: 初期局面は互角、持ち駒は盤上より少し高い
    assert shogi.material_score(shogi.new_board()) == 0
    b = shogi.from_sfen("4k4/9/9/9/9/9/9/9/4K4 b P 1")
    assert shogi.material_score(b) == 110
    b = shogi.from_sfen("4k4/9/9/9/4P4/9/9/9/4K4 b - 1")
    assert shogi.material_score(b) == 100

    # ---- SFEN / USI の往復と、読めない形
    for sfen in (shogi.START_SFEN,
                 "8k/9/6NS1/9/9/9/9/9/4K4 b G2P 12",
                 "4K4/5G3/PPPPPPPPP/9/9/9/9/9/k8 b RB2G2S2N2L 1"):
        assert shogi.from_sfen(sfen).sfen() == sfen
    b = play(shogi.new_board(), "7g7f", "3c3d", "8h2b+", "3a2b")
    assert b.sfen() == "lnsgkg1nl/1r5s1/pppppp1pp/6p2/9/2P6/PP1PPPPPP/7R1/LNSGKGSNL b Bb 5"
    for bad in ("9/9/9/9/9/9/9/9/9 b - 1",                    # 玉が無い
                "4k4/9/9/9/9/9/9/9/4K3K b - 1",                # 玉が多い
                "4k4/P8/P8/9/9/9/9/9/4K4 b - 1",               # 二歩
                "P3k4/9/9/9/9/9/9/9/4K4 b - 1",                # 行き所の無い歩
                "4k4/9/9/9/4R4/9/9/9/4K4 b - 1",               # 手番でない側への王手
                "4k4/9/9/9/9/9/9/9/4K4 b 19P 1",               # 歩が多すぎる
                "4k4/9/9/9/9/9/9/9/4K4 b +G 1",               # 持ち駒の形
                "4k4/9/9/9/9/9/9/9/4+G3 b - 1",               # 成れない駒
                "lnsgkgsnl/1r5b1/ppppppppp/9/9/9/PPPPPPPPP/1B5R1/LNSGKGSNL x - 1"):
        raises(lambda s=bad: shogi.from_sfen(s), "読めない SFEN: %s" % bad)
    raises(lambda: shogi.push_usi(shogi.new_board(), "7g7e"), "合法でない手")
    raises(lambda: shogi.push_usi(shogi.new_board(), "P*5e"), "持っていない駒")
    raises(lambda: shogi.parse_usi(shogi.new_board(), "7g7"), "読めない手")
    raises(lambda: shogi.parse_square("0a"), "読めないマス")
    assert shogi.square_name(shogi.parse_square("5e")) == "5e"

    print("test_shogi ok")


if __name__ == "__main__":
    main()
