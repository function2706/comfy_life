"""バックギャモンの決まりの芯 (A38 のうち、合法手・終局・得点だけ).

画面・相手の打ち方 (AI)・games.py への組み込み・セリフ・持ち時間はここでは
作らない. あとで組み込む側がそのまま使えるよう、局面は辞書 (to_dict / from_dict)
と往復でき、手は "13/7"・"bar/22"・"6/off"・ヒットは "13/7*" の形で書ける.

盤の持ち方: points は長さ 24 のタプルで、添字 0 が 1 ポイント、23 が 24 ポイント.
値は白の駒の数 (正) か黒の駒の数 (負). 白は 24 から 1 へ進み、1 の先へ
ベアオフする (自陣は 1〜6). 黒は逆で、1 から 24 へ進み、24 の先へベアオフする
(自陣は 19〜24). bar / off は (白, 黒) の数. 局面 (Board) は書き換えず、
apply_play などが次の局面を返す.

ダブリングキューブとギャモン / バックギャモンの得点は標準の決まりとして入れた.
マッチ全体の決まりのうちクロフォード・ルール (相手があと 1 点になった次の
1 ゲームだけキューブを使えない) も Match に入れた. ジャコビー・ルール
(キューブが動いていないとギャモンが付かない。マネーゲームの任意ルール) と
ビーバー / ラクーン (ダブルを受けてさらに倍にする任意ルール) は入れていない.
"""
from collections import namedtuple

WHITE, BLACK = "w", "b"
PLAYERS = (WHITE, BLACK)
CHECKERS = 15
CUBE_MAX = 64

# 初期配置 (白から見たポイント番号: 駒の数). 黒は鏡像.
_START = {24: 2, 13: 5, 8: 3, 6: 5}


def other(player):
    if player not in PLAYERS:
        raise ValueError("プレイヤーが読めません: %r" % (player,))
    return BLACK if player == WHITE else WHITE


def _sign(player):
    return 1 if player == WHITE else -1


def _direction(player):
    """進む向き. 白はポイント番号が減り、黒は増える."""
    return -1 if player == WHITE else 1


def _bar_point(player):
    """バーの位置をポイント番号の続きとして表す (白 25、黒 0)."""
    return 25 if player == WHITE else 0


def _off_point(player):
    """ベアオフ先をポイント番号の続きとして表す (白 0、黒 25)."""
    return 0 if player == WHITE else 25


class Move(namedtuple("Move", "frm to hit")):
    """駒 1 個の移動. frm / to は 1〜24、バーは 25 (白) / 0 (黒)、
    ベアオフは 0 (白) / 25 (黒). hit は相手のブロットを打ったか."""

    __slots__ = ()

    def __new__(cls, frm, to, hit=False):
        return super().__new__(cls, frm, to, bool(hit))

    def notation(self):
        def name(point):
            if point in (0, 25):
                return None  # バーかオフかは向きで決まるので呼び出し側で付ける
            return str(point)

        frm = name(self.frm) or "bar"
        to = name(self.to) or "off"
        return "%s/%s%s" % (frm, to, "*" if self.hit else "")

    def __repr__(self):
        return "Move(%s)" % self.notation()


class Result(namedtuple("Result", "winner kind points")):
    """1 ゲームの結果. kind は single / gammon / backgammon / resign
    (ダブルを降りたとき). points はキューブの値を掛けた得点."""

    __slots__ = ()


class Board:
    """局面. 直接は書き換えず、apply_play などで次の局面を作る."""

    __slots__ = ("points", "bar", "off", "turn", "cube", "cube_owner", "cube_offer")

    def __init__(self, points, bar=(0, 0), off=(0, 0), turn=WHITE,
                 cube=1, cube_owner=None, cube_offer=None):
        points = tuple(int(n) for n in points)
        if len(points) != 24:
            raise ValueError("ポイントは 24 個のはずです: %d" % len(points))
        bar = tuple(int(n) for n in bar)
        off = tuple(int(n) for n in off)
        if len(bar) != 2 or len(off) != 2 or min(bar + off) < 0:
            raise ValueError("バー / ベアオフの数が読めません: %r %r" % (bar, off))
        for i, player in enumerate(PLAYERS):
            total = (sum(max(0, _sign(player) * n) for n in points)
                     + bar[i] + off[i])
            if total != CHECKERS:
                raise ValueError("%s の駒が %d 個です (15 個のはず)"
                                 % (player, total))
        if turn not in PLAYERS:
            raise ValueError("手番が読めません: %r" % (turn,))
        if cube not in (1, 2, 4, 8, 16, 32, 64):
            raise ValueError("キューブの値が読めません: %r" % (cube,))
        if cube_owner not in (None, WHITE, BLACK):
            raise ValueError("キューブの持ち主が読めません: %r" % (cube_owner,))
        if cube_offer not in (None, WHITE, BLACK):
            raise ValueError("ダブルの申し出が読めません: %r" % (cube_offer,))
        if cube_offer is not None and cube_offer != turn:
            raise ValueError("ダブルを申し出せるのは手番の側だけです")
        self.points = points
        self.bar = bar
        self.off = off
        self.turn = turn
        self.cube = cube
        self.cube_owner = cube_owner
        self.cube_offer = cube_offer

    def _replace(self, **kw):
        state = dict(points=self.points, bar=self.bar, off=self.off,
                     turn=self.turn, cube=self.cube,
                     cube_owner=self.cube_owner, cube_offer=self.cube_offer)
        state.update(kw)
        return Board(**state)

    def count(self, player, point):
        """point (1〜24) にある player の駒の数."""
        return max(0, _sign(player) * self.points[point - 1])

    def bar_count(self, player):
        return self.bar[PLAYERS.index(player)]

    def off_count(self, player):
        return self.off[PLAYERS.index(player)]

    def to_dict(self):
        return {
            "points": list(self.points),
            "bar": list(self.bar),
            "off": list(self.off),
            "turn": self.turn,
            "cube": self.cube,
            "cube_owner": self.cube_owner,
            "cube_offer": self.cube_offer,
        }

    @classmethod
    def from_dict(cls, data):
        try:
            return cls(points=data["points"], bar=data.get("bar", (0, 0)),
                       off=data.get("off", (0, 0)), turn=data.get("turn", WHITE),
                       cube=data.get("cube", 1),
                       cube_owner=data.get("cube_owner"),
                       cube_offer=data.get("cube_offer"))
        except (TypeError, KeyError) as exc:
            raise ValueError("局面が読めません: %r" % (data,)) from exc

    def __eq__(self, other_board):
        return (isinstance(other_board, Board)
                and self.to_dict() == other_board.to_dict())

    def __hash__(self):
        return hash((self.points, self.bar, self.off, self.turn,
                     self.cube, self.cube_owner, self.cube_offer))

    def __repr__(self):
        return "Board(points=%r, bar=%r, off=%r, turn=%r, cube=%r, owner=%r)" % (
            self.points, self.bar, self.off, self.turn, self.cube,
            self.cube_owner)


def initial_board(turn=WHITE):
    points = [0] * 24
    for point, n in _START.items():
        points[point - 1] += n
        points[25 - point - 1] -= n
    return Board(points, turn=turn)


def pip_count(board, player):
    """ベアオフまでに必要な目の合計 (小さいほど進んでいる). バーは 25."""
    total = board.bar_count(player) * 25
    for point in range(1, 25):
        distance = point if player == WHITE else 25 - point
        total += board.count(player, point) * distance
    return total


def _all_home(board, player):
    """ベアオフできるか (バーに無く、全部自陣かベアオフ済み)."""
    if board.bar_count(player):
        return False
    home = range(1, 7) if player == WHITE else range(19, 25)
    return sum(board.count(player, p) for p in home) + board.off_count(player) == CHECKERS


def _single_moves(board, player, die):
    """出目 1 つで動かせる駒の移動を全部 (盤は変えない)."""
    if not 1 <= die <= 6:
        raise ValueError("出目が読めません: %r" % (die,))
    sign = _sign(player)
    step = _direction(player) * die
    moves = []

    def landing(to):
        """to (1〜24) に止まれるか. 止まれるならヒットかどうか."""
        n = board.points[to - 1]
        if sign * n >= 0:
            return False
        if sign * n == -1:
            return True
        return None

    if board.bar_count(player):
        to = _bar_point(player) + step
        hit = landing(to)
        if hit is not None:
            moves.append(Move(_bar_point(player), to, hit))
        return moves

    can_bear_off = _all_home(board, player)
    for point in range(1, 25):
        if not board.count(player, point):
            continue
        to = point + step
        if 1 <= to <= 24:
            hit = landing(to)
            if hit is not None:
                moves.append(Move(point, to, hit))
        elif can_bear_off:
            # ちょうどの目か、目より遠い (自陣の奥の) 駒が無いときの大きい目.
            exact = (to == _off_point(player))
            farther = (range(point + 1, 7) if player == WHITE
                       else range(19, point))
            if exact or not any(board.count(player, p) for p in farther):
                moves.append(Move(point, _off_point(player)))
    return moves


def _apply_move(board, player, move):
    sign = _sign(player)
    points = list(board.points)
    bar = list(board.bar)
    off = list(board.off)
    me = PLAYERS.index(player)
    foe = 1 - me
    if move.frm in (0, 25):
        bar[me] -= 1
    else:
        points[move.frm - 1] -= sign
    if move.to in (0, 25):
        off[me] += 1
    else:
        if move.hit:
            points[move.to - 1] = 0
            bar[foe] += 1
        points[move.to - 1] += sign
    return board._replace(points=tuple(points), bar=tuple(bar), off=tuple(off))


def _check_dice(dice):
    dice = tuple(dice)
    if len(dice) != 2 or any(not isinstance(d, int) or not 1 <= d <= 6
                             for d in dice):
        raise ValueError("サイコロは 1〜6 が 2 つのはずです: %r" % (dice,))
    return dice


def legal_plays(board, dice):
    """出目に対する合法な手 (駒の移動の並び) を全部.

    - ゾロ目は同じ目を 4 回使う.
    - 両方の目を使えるなら両方使わなければならない. 片方しか使えないときは
      大きい目を使わなければならない (大きい目が使えないときだけ小さい目).
      ゾロ目は使えるだけ多く使う.
    - バーに駒があれば、まずバーから入らなければならない.
    - 同じ局面になる手の並びは 1 つにまとめる (表記は決定的に選ぶ).
    - 動かせる駒が無ければ、空の手 (パス) だけを返す.
    """
    dice = _check_dice(dice)
    if result(board) is not None:
        return []
    if board.cube_offer is not None:
        raise ValueError("ダブルの返事が先です")
    player = board.turn
    rolls = [dice[0]] * 4 if dice[0] == dice[1] else list(dice)
    found = []  # (使った目の並び, 移動の並び, 次の局面)

    def walk(state, rest, used, moves):
        moved = False
        for die in sorted(set(rest)):
            for move in _single_moves(state, player, die):
                moved = True
                nxt = list(rest)
                nxt.remove(die)
                walk(_apply_move(state, player, move), nxt,
                     used + (die,), moves + (move,))
        if not moved:
            found.append((used, moves, state))

    walk(board, rolls, (), ())
    longest = max(len(used) for used, _moves, _state in found)
    found = [item for item in found if len(item[0]) == longest]
    if dice[0] != dice[1] and longest == 1:
        bigger = [item for item in found if item[0] == (max(dice),)]
        if bigger:
            found = bigger
    plays = {}
    for _used, moves, state in found:
        key = (state.points, state.bar, state.off)
        notation = " ".join(m.notation() for m in moves)
        if key not in plays or notation < plays[key][0]:
            plays[key] = (notation, moves)
    return [moves for _notation, moves in sorted(plays.values())]


def play_notation(moves):
    return " ".join(m.notation() for m in moves) or "(パス)"


def apply_play(board, dice, moves):
    """合法な手を指して手番を渡す. 合法でなければ ValueError."""
    moves = tuple(moves)
    legal = legal_plays(board, dice)
    # ヒットの印の有無では区別しない (frm / to の並びで照合する).
    wanted = [(m.frm, m.to) for m in moves]
    for play in legal:
        if [(m.frm, m.to) for m in play] == wanted:
            state = board
            for move in play:
                state = _apply_move(state, board.turn, move)
            return state._replace(turn=other(board.turn))
    raise ValueError("その手は指せません: %s (出目 %r)"
                     % (play_notation(moves), dice))


def result(board):
    """終わっていれば Result、まだなら None.

    勝ち方は single (1 倍) / gammon (相手が 1 個もベアオフしていない。2 倍) /
    backgammon (それに加え、相手の駒がバーか勝者の自陣にある。3 倍).
    得点はキューブの値を掛ける.
    """
    for player in PLAYERS:
        if board.off_count(player) != CHECKERS:
            continue
        foe = other(player)
        if board.off_count(foe):
            kind, mult = "single", 1
        else:
            home = range(1, 7) if player == WHITE else range(19, 25)
            in_home = any(board.count(foe, p) for p in home)
            if board.bar_count(foe) or in_home:
                kind, mult = "backgammon", 3
            else:
                kind, mult = "gammon", 2
        return Result(player, kind, board.cube * mult)
    return None


def opening_player(white_die, black_die):
    """最初の 1 投げ: 大きい目を出した側が先手で、両方の目を使う.
    同じ目なら振り直し (None)."""
    _check_dice((white_die, black_die))
    if white_die == black_die:
        return None
    return WHITE if white_die > black_die else BLACK


# ---- ダブリングキューブ

def can_double(board, player):
    """player がいまダブルを申し出せるか (手番・所有・上限・終局)."""
    return (result(board) is None
            and board.cube_offer is None
            and board.turn == player
            and board.cube < CUBE_MAX
            and board.cube_owner in (None, player))


def offer_double(board, player):
    if not can_double(board, player):
        raise ValueError("%s はいまダブルを申し出られません" % player)
    return board._replace(cube_offer=player)


def accept_double(board):
    """ダブルを受ける: キューブは 2 倍になり、受けた側のものになる.
    手番は申し出た側のまま (そのまま振る)."""
    if board.cube_offer is None:
        raise ValueError("ダブルの申し出がありません")
    return board._replace(cube=board.cube * 2,
                          cube_owner=other(board.cube_offer),
                          cube_offer=None)


def decline_double(board):
    """ダブルを降りる: 申し出た側が、倍になる前のキューブの値で勝つ."""
    if board.cube_offer is None:
        raise ValueError("ダブルの申し出がありません")
    return Result(board.cube_offer, "resign", board.cube)


# ---- マッチ (クロフォード・ルール)

class Match(namedtuple("Match", "white black target crawford crawford_done")):
    """マッチの得点. crawford は「次の 1 ゲームがクロフォード・ゲーム
    (キューブを使えない)」、crawford_done はそれを済ませたか."""

    __slots__ = ()

    def __new__(cls, white=0, black=0, target=5,
                crawford=False, crawford_done=False):
        if target < 1 or white < 0 or black < 0:
            raise ValueError("マッチの得点が読めません: %r %r / %r"
                             % (white, black, target))
        return super().__new__(cls, white, black, target,
                               bool(crawford), bool(crawford_done))

    def score(self, player):
        return self.white if player == WHITE else self.black

    def winner(self):
        for player in PLAYERS:
            if self.score(player) >= self.target:
                return player
        return None

    def can_double(self, board, player):
        """クロフォード・ゲームではキューブを使えない."""
        return (not self.crawford and self.winner() is None
                and can_double(board, player))

    def apply_result(self, res):
        """1 ゲームの結果を足して、次のゲームの状態を返す."""
        if self.winner() is not None:
            raise ValueError("マッチはもう終わっています")
        white = self.white + (res.points if res.winner == WHITE else 0)
        black = self.black + (res.points if res.winner == BLACK else 0)
        done = self.crawford_done or self.crawford
        nxt = Match(white, black, self.target, crawford=False,
                    crawford_done=done)
        if nxt.winner() is None and not done:
            # どちらかがあと 1 点になったら、次の 1 ゲームだけキューブなし.
            if white == self.target - 1 or black == self.target - 1:
                nxt = nxt._replace(crawford=True)
        return nxt
