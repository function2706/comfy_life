"""バックギャモンの決まりの芯 (core/backgammon.py) の確認.

初期局面で出目ごとに動かせる手の数、ヒット・バーからの再入・ベアオフ
(ちょうどの目と大きい目)・ゾロ目・両方の目を使う決まりと大きい目を使う
決まり (効く所と効いてはいけない所の両側)、ギャモン / バックギャモン、
ダブリングキューブの所有と上限、クロフォード・ルール、辞書の往復と
読めない形、ランダムな対局での駒の数の不変を見る。画面・AI は無い。

    python tools/test_backgammon.py
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import backgammon as bg  # noqa: E402


def make(white=None, black=None, bar=(0, 0), turn="w", cube=1,
         cube_owner=None):
    """white / black は {ポイント: 数}。残りの駒はベアオフ済みにする."""
    points = [0] * 24
    off = []
    for i, spec in enumerate((white or {}, black or {})):
        sign = 1 if i == 0 else -1
        for point, n in spec.items():
            points[point - 1] += sign * n
        off.append(15 - sum(spec.values()) - bar[i])
    return bg.Board(points, bar=bar, off=tuple(off), turn=turn,
                    cube=cube, cube_owner=cube_owner)


def notations(board, dice):
    return {bg.play_notation(p) for p in bg.legal_plays(board, dice)}


def raises(fn, label):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError(label)


def main():
    # ---- 初期配置とピップカウント
    start = bg.initial_board()
    assert start.count("w", 24) == 2 and start.count("w", 13) == 5
    assert start.count("w", 8) == 3 and start.count("w", 6) == 5
    assert start.count("b", 1) == 2 and start.count("b", 12) == 5
    assert start.count("b", 17) == 3 and start.count("b", 19) == 5
    assert bg.pip_count(start, "w") == 167
    assert bg.pip_count(start, "b") == 167

    # ---- 出目ごとに動かせる手の数 (初期局面、同じ局面になる並びは 1 つ)
    counts = {(a, b): len(bg.legal_plays(start, (a, b)))
              for a in range(1, 7) for b in range(1, 7)}
    assert counts == {
        (1, 1): 42, (1, 2): 15, (1, 3): 16, (1, 4): 14, (1, 5): 8, (1, 6): 10,
        (2, 1): 15, (2, 2): 75, (2, 3): 17, (2, 4): 18, (2, 5): 8, (2, 6): 14,
        (3, 1): 16, (3, 2): 17, (3, 3): 73, (3, 4): 17, (3, 5): 9, (3, 6): 14,
        (4, 1): 14, (4, 2): 18, (4, 3): 17, (4, 4): 52, (4, 5): 9, (4, 6): 14,
        (5, 1): 8, (5, 2): 8, (5, 3): 9, (5, 4): 9, (5, 5): 4, (5, 6): 7,
        (6, 1): 10, (6, 2): 14, (6, 3): 14, (6, 4): 14, (6, 5): 7, (6, 6): 11,
    }, counts
    # 順序を入れ替えても同じ手の集合になる
    for a in range(1, 7):
        for b in range(1, 7):
            assert notations(start, (a, b)) == notations(start, (b, a))
    # ゾロ目は 4 回、そうでなければ 2 回使う (初期局面では全部使える)
    for dice, length in (((3, 1), 2), ((6, 6), 4), ((5, 5), 4)):
        assert all(len(p) == length for p in bg.legal_plays(start, dice))
    # よく知られた初手が入っている
    assert "8/5 6/5" in notations(start, (3, 1)) or \
        "13/10 10/9" in notations(start, (3, 1))
    assert "24/18 13/12" in notations(start, (6, 1)) or \
        "13/7 8/7" in notations(start, (6, 1))

    # ---- ヒットと、2 個以上あるポイントには止まれないこと
    board = make(white={13: 1}, black={7: 1, 10: 2})
    plays = notations(board, (6, 3))
    assert "13/7* 7/4" in plays, plays
    assert not any("13/10" in p for p in plays), plays  # 10 は黒 2 個で塞がれている
    after = bg.apply_play(board, (6, 3),
                          [m for m in bg.legal_plays(board, (6, 3))
                           if bg.play_notation(m) == "13/7* 7/4"][0])
    assert after.bar_count("b") == 1 and after.count("w", 4) == 1
    assert after.turn == "b"
    # 自分の駒が何個あっても重ねられる (13/10 10/4 と同じ局面になる)
    board = make(white={13: 1, 7: 5}, black={12: 1})
    assert any(bg.apply_play(board, (6, 3), p).count("w", 4) == 1
               for p in bg.legal_plays(board, (6, 3)))

    # ---- バー: まず入らなければならない。入る先が全部塞がれていればパス
    board = make(white={13: 5}, black={22: 1}, bar=(1, 0))
    plays = notations(board, (3, 1))
    assert plays and all(p.startswith("bar/") for p in plays), plays
    assert any(p.startswith("bar/22*") for p in plays), plays  # 入ってヒット
    board = make(white={13: 1}, black={19: 2, 20: 2, 21: 2, 22: 2, 23: 2, 24: 2},
                 bar=(1, 0))
    assert bg.legal_plays(board, (6, 6)) == [()]
    passed = bg.apply_play(board, (6, 6), ())
    assert passed.turn == "b" and passed.bar_count("w") == 1
    # 黒のバーは 1〜6 に入る
    board = make(white={3: 1}, black={13: 5}, bar=(0, 1), turn="b")
    plays = notations(board, (3, 1))
    assert plays and all(p.startswith("bar/") for p in plays), plays
    assert any(p.startswith("bar/3*") for p in plays), plays

    # ---- ベアオフ: 全部自陣に入ってから。ちょうどの目と大きい目
    board = make(white={6: 1, 3: 1}, black={12: 1})
    assert "3/off 6/off" in notations(board, (6, 3))
    # 大きい目: 奥 (6) に駒がある間は 3 を 6 の目で上げられない
    plays = notations(board, (6, 6))
    assert plays == {"6/off 3/off"}, plays
    board = make(white={3: 1, 1: 1}, black={12: 1})
    # 5 の目では奥の 3 だけ上げられる (1 は 3 がある間は大きい目で上げられない)
    plays = notations(board, (5, 2))
    assert "3/off 1/off" in plays, plays  # 5 で 3、2 で 1 (大きい目)
    assert not any(p.startswith("1/off") for p in plays), plays
    # 自陣の外に駒がある間はベアオフできない
    board = make(white={12: 1, 1: 1}, black={6: 2})
    assert not any("/off" in p for p in notations(board, (6, 1)))
    # バーに駒がある間もできない (まず入る)
    board = make(white={1: 1}, black={24: 2}, bar=(1, 0))
    assert bg.legal_plays(board, (1, 1)) == [()]
    # 黒のベアオフは 24 の先
    board = make(white={12: 1}, black={19: 1, 22: 1}, turn="b")
    assert "19/off 22/off" in notations(board, (6, 3))

    # ---- 両方の目を使う決まりと、大きい目を使う決まり
    # 白 10 の 1 個だけ、黒が 4 を塞いでいる。出目 4,2 はどちらか片方しか
    # 使えない (10/6 のあと 6/4 が塞がれ、10/8 のあと 8/4 が塞がれている)
    # ので、大きい目 4 を使わなければならない。
    board = make(white={10: 1}, black={4: 2})
    assert notations(board, (4, 2)) == {"10/6"}
    assert notations(board, (2, 4)) == {"10/6"}
    # 大きい目が使えないときだけ小さい目でよい
    board = make(white={10: 1}, black={6: 2, 4: 2})
    assert notations(board, (4, 2)) == {"10/8"}
    # 両方使える手があるなら、片方だけの手は合法でない
    board = make(white={10: 1, 12: 1}, black={4: 2})
    plays = bg.legal_plays(board, (4, 2))
    assert plays and all(len(p) == 2 for p in plays), plays
    # ゾロ目は使えるだけ多く使う (3 回しか使えない局面)
    board = make(white={10: 1}, black={2: 2})
    assert notations(board, (2, 2)) == {"10/8 8/6 6/4"}

    # ---- 終局と得点: single / gammon / backgammon、キューブの倍率
    board = make(white={}, black={10: 5})  # 白は全部上げ、黒も上げている
    assert bg.result(board) == bg.Result("w", "single", 1)
    board = make(white={}, black={10: 15})  # 黒は 1 個も上げていない
    assert bg.result(board) == bg.Result("w", "gammon", 2)
    board = make(white={}, black={3: 15})  # 黒が白の自陣にいる
    assert bg.result(board) == bg.Result("w", "backgammon", 3)
    board = make(white={}, black={10: 14}, bar=(0, 1))  # 黒がバーにいる
    assert bg.result(board) == bg.Result("w", "backgammon", 3)
    board = make(white={20: 15}, black={}, cube=4)  # 黒のバックギャモン ×4
    assert bg.result(board) == bg.Result("b", "backgammon", 12)
    assert bg.result(start) is None
    assert bg.legal_plays(make(white={}, black={10: 5}), (3, 1)) == []

    # ---- 最初の 1 投げ
    assert bg.opening_player(6, 1) == "w"
    assert bg.opening_player(1, 6) == "b"
    assert bg.opening_player(4, 4) is None

    # ---- ダブリングキューブ: 所有・受ける / 降りる・上限 64
    board = bg.initial_board()
    assert bg.can_double(board, "w") and not bg.can_double(board, "b")
    offered = bg.offer_double(board, "w")
    assert offered.cube_offer == "w"
    raises(lambda: bg.legal_plays(offered, (3, 1)), "返事の前に振れない")
    accepted = bg.accept_double(offered)
    assert accepted.cube == 2 and accepted.cube_owner == "b"
    assert accepted.turn == "w"  # 申し出た側がそのまま振る
    assert not bg.can_double(accepted, "w")  # キューブは相手のもの
    declined = bg.decline_double(offered)
    assert declined == bg.Result("w", "resign", 1)  # 倍になる前の値
    # 受けた側の手番になれば、その側だけが次のダブルを申し出せる
    moved = bg.apply_play(accepted, (3, 1), bg.legal_plays(accepted, (3, 1))[0])
    assert bg.can_double(moved, "b") and not bg.can_double(moved, "w")
    offered2 = bg.offer_double(moved, "b")
    assert bg.decline_double(offered2).points == 2
    accepted2 = bg.accept_double(offered2)
    assert accepted2.cube == 4 and accepted2.cube_owner == "w"
    # 上限: 64 では申し出られない。32 からは 64 まで
    board = make(white={13: 5}, black={12: 5}, cube=64, cube_owner="w")
    assert not bg.can_double(board, "w")
    board = make(white={13: 5}, black={12: 5}, cube=32, cube_owner="w")
    assert bg.accept_double(bg.offer_double(board, "w")).cube == 64
    # 終わった局面では申し出られない
    board = make(white={}, black={10: 5})
    assert not bg.can_double(board, "w")

    # ---- クロフォード・ルール
    match = bg.Match(target=5)
    match = match.apply_result(bg.Result("w", "gammon", 2))
    assert (match.white, match.black, match.crawford) == (2, 0, False)
    match = match.apply_result(bg.Result("w", "gammon", 2))
    assert (match.white, match.crawford) == (4, True)  # あと 1 点
    board = bg.initial_board()
    assert not match.can_double(board, "w")  # クロフォードでは使えない
    match = match.apply_result(bg.Result("b", "single", 1))
    assert (match.black, match.crawford, match.crawford_done) == (1, False, True)
    assert match.can_double(board, "w")  # 次からは使える
    # クロフォードは一度だけ (相手があと 1 点になっても再びは無い)
    match = match.apply_result(bg.Result("b", "backgammon", 3))
    assert match.black == 4 and not match.crawford
    match = match.apply_result(bg.Result("b", "single", 1))
    assert match.winner() == "b"
    raises(lambda: match.apply_result(bg.Result("w", "single", 1)),
           "終わったマッチに足せない")
    # あと 1 点を飛び越えて勝ったらクロフォードは来ない
    match = bg.Match(white=3, black=0, target=5)
    match = match.apply_result(bg.Result("w", "gammon", 2))
    assert match.winner() == "w" and not match.crawford

    # ---- 辞書の往復と読めない形
    board = bg.offer_double(bg.initial_board(), "w")
    assert bg.Board.from_dict(board.to_dict()) == board
    raises(lambda: bg.Board([0] * 23), "ポイントが足りない")
    raises(lambda: make(white={13: 16}, black={}), "駒が多すぎる")
    raises(lambda: bg.Board.from_dict({"points": [0] * 24}), "駒が無い")
    raises(lambda: bg.legal_plays(start, (0, 7)), "出目が範囲外")
    raises(lambda: bg.legal_plays(start, (3,)), "サイコロが 1 つ")
    raises(lambda: bg.apply_play(start, (3, 1),
                                 (bg.Move(24, 18), bg.Move(13, 12))),
           "出目と合わない手")
    # ヒットの印が無くても frm / to が合えば指せる
    board = make(white={13: 1}, black={7: 1})
    after = bg.apply_play(board, (6, 3), (bg.Move(13, 7), bg.Move(7, 4)))
    assert after.bar_count("b") == 1

    # ---- ランダムな対局: 駒の数が常に 15 個ずつで、やがて終わる
    for seed in range(8):
        rng = random.Random(seed)
        board = bg.initial_board()
        for _turn in range(10000):
            if bg.result(board) is not None:
                break
            dice = (rng.randint(1, 6), rng.randint(1, 6))
            plays = bg.legal_plays(board, dice)
            board = bg.apply_play(board, dice, rng.choice(plays))
            for player in bg.PLAYERS:
                total = (sum(board.count(player, p) for p in range(1, 25))
                         + board.bar_count(player) + board.off_count(player))
                assert total == 15, (seed, player, board)
        assert bg.result(board) is not None, seed

    print("test_backgammon ok")


if __name__ == "__main__":
    main()
