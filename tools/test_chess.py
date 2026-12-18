"""チェスの決まりの芯 (core/chess.py) の確認.

合法手の生成は既知の perft (深さごとの局面数、Chess Programming Wiki の公表値) に
合わせる。ほかにキャスリング・アンパッサン・プロモーションの条件 (効く所と
効いてはいけない所の両側)、チェックメイト・ステイルメイト・駒不足・50 手・
同一局面の繰り返し、FEN の往復と読めない形、得点を見る。画面・AI は無い.

    python tools/test_chess.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import chess  # noqa: E402


def ucis(board):
    return {m.uci() for m in chess.legal_moves(board)}


def play(board, *texts):
    for text in texts:
        board = chess.push_uci(board, text)
    return board


def raises(fn, label):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError(label)


def main():
    # ---- perft: 公表値と一致すること (合法手の総当たり)
    perft_cases = [
        (chess.START_FEN, [20, 400, 8902, 197281]),
        # Kiwipete (キャスリング・アンパッサン・ピンが混ざる)
        ("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
         [48, 2039, 97862]),
        ("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", [14, 191, 2812, 43238]),
        ("r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
         [6, 264, 9467]),
        ("rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
         [44, 1486, 62379]),
        ("r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
         [46, 2079, 89890]),
    ]
    for fen, expected in perft_cases:
        board = chess.from_fen(fen)
        assert board.fen() == fen, (board.fen(), fen)
        for depth, want in enumerate(expected, 1):
            got = chess.perft(board, depth)
            assert got == want, (fen, depth, got, want)
    assert chess.perft(chess.new_board(), 0) == 1

    # ---- 初期局面と基本の手
    b = chess.new_board()
    assert b.fen() == chess.START_FEN and b.turn == "w" and not chess.in_check(b)
    assert "e2e4" in ucis(b) and "e2e5" not in ucis(b) and "e1e2" not in ucis(b)
    b2 = play(b, "e2e4")
    assert b2.fen() == ("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR "
                        "b KQkq e3 0 1"), b2.fen()
    assert b.fen() == chess.START_FEN, "push で元の局面は変わらない"
    b3 = play(b2, "e7e5", "g1f3")
    assert b3.turn == "b" and b3.fullmove == 2 and b3.halfmove == 1, b3.fen()
    raises(lambda: chess.push_uci(b, "e2e5"), "指せない手は ValueError")
    raises(lambda: chess.push_uci(b, "e9e4"), "盤の外のマスは ValueError")
    raises(lambda: chess.push_uci(b, "e2e4q"), "成れない手に成る駒は付けられない")
    raises(lambda: chess.push_uci(b, "e2"), "短い手は ValueError")

    # ---- キャスリング: できる所と、できない所の両側
    b = play(chess.new_board(), "e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5")
    assert "e1g1" in ucis(b) and "e1c1" not in ucis(b)
    b = chess.push_uci(b, "e1g1")
    assert b.piece_at(chess.parse_square("g1")) == "K"
    assert b.piece_at(chess.parse_square("f1")) == "R"
    assert b.castling == "kq", b.castling
    # クイーン側
    b = chess.from_fen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    assert {"e1g1", "e1c1"} <= ucis(b)
    b = chess.push_uci(b, "e1c1")
    assert b.piece_at(chess.parse_square("c1")) == "K"
    assert b.piece_at(chess.parse_square("d1")) == "R"
    # チェック中はできない (ほかの手はできる)
    b = chess.from_fen("4r3/1k6/8/8/8/8/8/R3K2R w KQ - 0 1")
    assert chess.in_check(b) and "e1g1" not in ucis(b) and "e1c1" not in ucis(b)
    assert "e1d1" in ucis(b)
    # 通り道 (f1) が利かれていればキング側だけできない
    b = chess.from_fen("5r2/1k6/8/8/8/8/8/R3K2R w KQ - 0 1")
    assert "e1g1" not in ucis(b) and "e1c1" in ucis(b), ucis(b)
    # 行き先 (g1) が利かれていてもできない。クイーン側は b1 が利かれていてもよい
    b = chess.from_fen("6r1/1k6/8/8/8/8/8/R3K2R w KQ - 0 1")
    assert "e1g1" not in ucis(b) and "e1c1" in ucis(b)
    b = chess.from_fen("1r6/3k4/8/8/8/8/8/R3K2R w KQ - 0 1")
    assert "e1c1" in ucis(b), "b1 が利かれているだけならクイーン側はできる"
    # 間が塞がれていればできない
    b = chess.from_fen("r3k2r/8/8/8/8/8/8/RN2K2R w KQkq - 0 1")
    assert "e1c1" not in ucis(b) and "e1g1" in ucis(b)
    # キング・ルークが動くと権利が消える。ルークを取られても消える
    b = play(chess.from_fen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"), "h1h2")
    assert b.castling == "Qkq", b.castling
    b = play(chess.from_fen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"), "e1e2")
    assert b.castling == "kq", b.castling
    b = play(chess.from_fen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"), "a1a8")
    assert b.castling == "Kk", b.castling   # 自分の Q と、取った側の q が消える
    # 黒のキャスリング
    b = chess.from_fen("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1")
    assert {"e8g8", "e8c8"} <= ucis(b)
    b = chess.push_uci(b, "e8g8")
    assert b.piece_at(chess.parse_square("g8")) == "k"
    assert b.piece_at(chess.parse_square("f8")) == "r"

    # ---- アンパッサン
    b = play(chess.new_board(), "e2e4", "a7a6", "e4e5", "d7d5")
    assert "e5d6" in ucis(b)
    b2 = chess.push_uci(b, "e5d6")
    assert b2.piece_at(chess.parse_square("d6")) == "P"
    assert b2.piece_at(chess.parse_square("d5")) == "", "取られたポーンは d5 から消える"
    assert b2.halfmove == 0
    # 1 手置くと取れない
    b3 = play(b, "g1f3", "a6a5")
    assert "e5d6" not in ucis(b3)
    # 横にピンされているアンパッサン (取ると自玉がルークに利かれる) はできない
    b = chess.from_fen("8/8/8/KPp4r/8/8/8/7k w - c6 0 1")
    assert "b5c6" not in ucis(b), ucis(b)
    assert "b5b6" in ucis(b)
    # 黒のアンパッサン
    b = play(chess.new_board(), "a2a3", "d7d5", "a3a4", "d5d4", "e2e4")
    assert "d4e3" in ucis(b)
    b = chess.push_uci(b, "d4e3")
    assert b.piece_at(chess.parse_square("e3")) == "p"
    assert b.piece_at(chess.parse_square("e4")) == ""

    # ---- プロモーション (クイーン以外も選べる。取って成る手も)
    b = chess.from_fen("8/P7/8/8/8/8/k6K/8 w - - 0 1")
    assert {"a7a8q", "a7a8r", "a7a8b", "a7a8n"} <= ucis(b)
    assert "a7a8" not in ucis(b), "成る駒の指定なしは指せない"
    b2 = chess.push_uci(b, "a7a8n")
    assert b2.piece_at(chess.parse_square("a8")) == "N"
    b = chess.from_fen("1r6/P7/8/8/8/8/k6K/8 w - - 0 1")
    assert "a7b8q" in ucis(b) and "a7a8q" in ucis(b)
    b = chess.from_fen("8/8/8/8/8/8/k6p/4K3 b - - 0 1")
    assert "h2h1q" in ucis(b)
    b = chess.push_uci(b, "h2h1r")
    assert b.piece_at(chess.parse_square("h1")) == "r"

    # ---- ピンとチェックの受け
    # 絶対ピン: ナイトは動けない
    b = chess.from_fen("4r3/8/8/8/8/8/4N3/4K2k w - - 0 1")
    assert not any(m.frm == chess.parse_square("e2") for m in chess.legal_moves(b))
    # ピンされたルークは利きの線の上だけ動ける (取れる)
    b = chess.from_fen("4r3/8/8/8/8/8/4R3/4K2k w - - 0 1")
    rook_moves = {m.uci() for m in chess.legal_moves(b)
                  if m.frm == chess.parse_square("e2")}
    assert rook_moves == {"e2e3", "e2e4", "e2e5", "e2e6", "e2e7", "e2e8"}, rook_moves
    # 両チェックはキングしか動かせない
    b = chess.from_fen("4r3/8/8/1b6/8/8/3P4/4K2k w - - 0 1")
    assert chess.in_check(b)
    assert all(m.frm == chess.parse_square("e1") for m in chess.legal_moves(b))

    # ---- チェックメイト・ステイルメイト
    b = play(chess.new_board(), "f2f3", "e7e5", "g2g4", "d8h4")   # フールズメイト
    o = chess.outcome(b)
    assert o == {"winner": "b", "reason": "checkmate", "claimable": False}, o
    assert chess.is_game_over(b) and chess.result_points(b) == (0.0, 1.0)
    b = chess.from_fen("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")          # ステイルメイト
    o = chess.outcome(b)
    assert o == {"winner": None, "reason": "stalemate", "claimable": False}, o
    assert chess.result_points(b) == (0.5, 0.5)
    assert chess.outcome(chess.new_board()) is None
    assert chess.result_points(chess.new_board()) is None
    # 75 手と重なっても、最後の手がチェックメイトならチェックメイトが勝つ
    b = chess.from_fen("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 150 3")
    o = chess.outcome(b)
    assert o == {"winner": "b", "reason": "checkmate", "claimable": False}, o

    # ---- 駒不足 (引き分け) の境界
    for fen in ("8/8/8/4k3/8/8/8/4K3 w - - 0 1",          # キングのみ
                "8/8/8/4k3/8/8/8/4KB2 w - - 0 1",          # ビショップ 1 つ
                "8/8/8/4k3/8/8/8/4KN2 w - - 0 1",          # ナイト 1 つ
                "4b3/8/8/4k3/8/8/8/4KB2 w - - 0 1"):       # 同色マスのビショップ同士
        o = chess.outcome(chess.from_fen(fen))
        assert o and o["reason"] == "insufficient_material", (fen, o)
    for fen in ("8/8/8/4k3/8/8/4P3/4K3 w - - 0 1",         # ポーンがあれば終わらない
                "8/8/8/4k3/8/8/8/4KR2 w - - 0 1",          # ルーク
                "5b2/8/8/4k3/8/8/8/4KB2 w - - 0 1",        # 逆色マスのビショップ同士
                "8/8/8/4k3/8/8/8/3KBN2 w - - 0 1"):        # ビショップ + ナイト
        assert chess.outcome(chess.from_fen(fen)) is None, fen

    # ---- 50 手ルール (申告) と 75 手 (自動)。境界の前後
    base = "8/8/8/4k3/8/8/8/4K2R w - - %d 60"
    assert chess.outcome(chess.from_fen(base % 99)) is None
    o = chess.outcome(chess.from_fen(base % 100))
    assert o == {"winner": None, "reason": "fifty_moves", "claimable": True}, o
    assert not chess.is_game_over(chess.from_fen(base % 100))
    assert chess.result_points(chess.from_fen(base % 100)) is None
    o = chess.outcome(chess.from_fen(base % 150))
    assert o == {"winner": None, "reason": "seventyfive_moves", "claimable": False}, o
    # ポーンの移動・駒取りで数え直し
    b = play(chess.new_board(), "g1f3", "g8f6")
    assert b.halfmove == 2
    b = chess.push_uci(b, "e2e4")
    assert b.halfmove == 0
    b = play(chess.new_board(), "e2e4", "d7d5", "e4d5")
    assert b.halfmove == 0

    # ---- 同一局面の繰り返し (3 回は申告、5 回は自動)
    b = chess.new_board()
    for _ in range(2):
        b = play(b, "g1f3", "g8f6", "f3g1", "f6g8")
    assert chess.repetition_count(b) == 3
    o = chess.outcome(b)
    assert o == {"winner": None, "reason": "threefold_repetition", "claimable": True}, o
    for _ in range(2):
        b = play(b, "g1f3", "g8f6", "f3g1", "f6g8")
    assert chess.repetition_count(b) == 5
    o = chess.outcome(b)
    assert o == {"winner": None, "reason": "fivefold_repetition", "claimable": False}, o
    assert chess.result_points(b) == (0.5, 0.5)
    # キャスリング権が違う局面は同じ局面に数えない
    b = chess.from_fen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    b = play(b, "e1e2", "e8e7", "e2e1", "e7e8")
    assert chess.repetition_count(b) == 1, "権利を失ったあとの同じ形は別の局面"
    # 取れないアンパッサンの印だけが違う局面は同じ局面に数える
    b = play(chess.new_board(), "e2e4", "e7e5", "g1f3", "g8f6", "f3g1", "f6g8")
    b = play(b, "g1f3", "g8f6", "f3g1", "f6g8")
    assert chess.repetition_count(b) == 3

    # ---- 得点 (駒の損得)
    assert chess.material_score(chess.new_board()) == 0
    b = play(chess.new_board(), "e2e4", "d7d5", "e4d5", "d8d5")
    assert chess.material_score(b) == 0
    b = chess.push_uci(b, "b1c3")
    b = chess.push_uci(b, "d5a2")   # 黒がポーンを取って 1 ポーン得
    assert chess.material_score(b) == -100, chess.material_score(b)
    b = chess.from_fen("8/P7/8/8/8/8/k6K/8 w - - 0 1")
    assert chess.material_score(b) == 100
    assert chess.material_score(chess.push_uci(b, "a7a8q")) == 900

    # ---- FEN の往復と、読めない形
    for fen in (chess.START_FEN,
                "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
                "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 b - - 17 42"):
        assert chess.from_fen(fen).fen() == fen
    for bad in ("", "8/8/8/8/8/8/8/8 w - - 0 1",                 # キングが無い
                "8/8/8/8/8/8/8/K6K w - - 0 1",                   # 白キングが 2 つ
                "P7/8/8/8/8/8/8/K6k w - - 0 1",                  # 8 段目のポーン
                "8/8/8/8/8/8/8/Kk6 w - - 0 1",                   # キングが隣り合う
                "4k3/8/8/8/8/8/4r3/4K3 b - - 0 1",               # 手番でない白がチェック中
                "8/8/8/8/8/8/8/R3K3 w K - 0 1",                  # 黒キングが無い
                "8/8/8/8/8/8/8/4K2R w Q - 0 1",                  # 権利とルークの位置が合わない
                "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e4 0 1",
                "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR x KQkq - 0 1",
                "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - -1 1",
                "rnbqkbnr/pppppppp/9/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"):
        raises(lambda fen=bad: chess.from_fen(fen), "読めない FEN: %r" % bad)

    print("test_chess: ok")


if __name__ == "__main__":
    main()
