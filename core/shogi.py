"""将棋の決まりの芯 (A96 のうち、合法手・終局・得点だけ).

画面・相手の打ち方 (AI)・games.py への組み込み・セリフ・持ち時間・駒落ちは
ここでは作らない. あとで組み込む側がそのまま使えるよう、局面は SFEN と往復でき、
手は USI 形式 (例 "7g7f"・"8h2b+"・打つ手は "P*5e") で読み書きできる形にした.

盤の持ち方: squares は長さ 81 のリストで、0 = 9a (後手側の左上)、8 = 1a、
72 = 9i、80 = 1i. 駒は先手が大文字 ("PLNSGBRK")、後手が小文字、成駒は "+P" の形、
空きは "". 持ち駒 hands は {"b": {"P": 2, ...}, "w": {...}} (種類は大文字で数える).
局面 (Board) は書き換えず、push が次の局面を返す. 千日手の判定のため、局面の履歴
(position_key の並びと、その局面を作った手が王手だったか) を局面自身が持つ.
"""
from collections import namedtuple

SENTE, GOTE = "b", "w"          # SFEN の手番の文字 (先手 = b、後手 = w)
START_SFEN = "lnsgkgsnl/1r5b1/ppppppppp/9/9/9/PPPPPPPPP/1B5R1/LNSGKGSNL b - 1"

# 駒の値 (歩 = 100). 得点は先手から見た駒の損得で、玉は数えない.
# 持ち駒は盤上の同じ駒より少し高く見る (打てる分).
VALUES = {"P": 100, "L": 300, "N": 320, "S": 450, "G": 550, "B": 900, "R": 1000,
          "+P": 550, "+L": 550, "+N": 550, "+S": 550, "+B": 1100, "+R": 1200, "K": 0}
HAND_BONUS = 10

_TYPES = "PLNSGBRK"
_PROMOTABLE = "PLNSBR"
# 1 マスの動き (先手から見た (筋の変化, 段の変化). 段は上 = 後手側が小さい).
# 先手の前は段 -1. 後手は段の符号を反転する.
_STEP = {
    "P": ((0, -1),),
    "N": ((-1, -2), (1, -2)),
    "S": ((0, -1), (-1, -1), (1, -1), (-1, 1), (1, 1)),
    "G": ((0, -1), (-1, -1), (1, -1), (-1, 0), (1, 0), (0, 1)),
    "K": tuple((df, dr) for df in (-1, 0, 1) for dr in (-1, 0, 1) if (df or dr)),
}
_STEP["+P"] = _STEP["+L"] = _STEP["+N"] = _STEP["+S"] = _STEP["G"]
_SLIDE = {
    "L": ((0, -1),),
    "B": ((-1, -1), (1, -1), (-1, 1), (1, 1)),
    "R": ((0, -1), (0, 1), (-1, 0), (1, 0)),
}
_SLIDE["+B"] = _SLIDE["B"]
_SLIDE["+R"] = _SLIDE["R"]
_STEP["+B"] = ((0, -1), (0, 1), (-1, 0), (1, 0))    # 馬は角の動き + 縦横 1 マス
_STEP["+R"] = ((-1, -1), (1, -1), (-1, 1), (1, 1))  # 竜は飛の動き + 斜め 1 マス


def _file(sq):
    """筋の番号 (0 = 9 筋、8 = 1 筋)."""
    return sq % 9


def _rank(sq):
    """段の番号 (0 = a 段 = 後手側、8 = i 段 = 先手側)."""
    return sq // 9


def _sq(f, r):
    return r * 9 + f


def square_name(sq):
    """マスの番号を USI の "7g" の形に."""
    if not 0 <= sq < 81:
        raise ValueError("マスの番号が範囲外です: %r" % (sq,))
    return str(9 - _file(sq)) + "abcdefghi"[_rank(sq)]


def parse_square(name):
    """ "7g" をマスの番号に."""
    if len(name) != 2 or name[0] not in "123456789" or name[1] not in "abcdefghi":
        raise ValueError("マスの名前が読めません: %r" % (name,))
    return _sq(9 - int(name[0]), ord(name[1]) - 97)


def other(color):
    return GOTE if color == SENTE else SENTE


def _color_of(piece):
    return SENTE if piece[-1].isupper() else GOTE


def _kind(piece):
    """駒の種類を先手の表記で ("+P"・"K" など)."""
    return piece.upper()


def _base(kind):
    """成駒を元の種類に ("+P" -> "P")."""
    return kind[-1]


class Move(namedtuple("Move", "frm to promote drop")):
    """1 手. 打つ手は frm が None で drop に種類 ("P" など). promote は成るかどうか."""
    __slots__ = ()

    def __new__(cls, frm, to, promote=False, drop=None):
        return super().__new__(cls, frm, to, promote, drop)

    def usi(self):
        if self.drop:
            return "%s*%s" % (self.drop, square_name(self.to))
        return square_name(self.frm) + square_name(self.to) + ("+" if self.promote else "")

    def __repr__(self):
        return "Move(%s)" % self.usi()


class Board:
    """局面. 直接は書き換えず、push で次の局面を作る."""

    __slots__ = ("squares", "hands", "turn", "move_number", "history")

    def __init__(self, squares, hands, turn, move_number=1, history=None):
        self.squares = squares          # 長さ 81 のリスト
        self.hands = hands              # {"b": {種類: 数}, "w": {種類: 数}}
        self.turn = turn
        self.move_number = move_number
        # [(position_key, その局面を作った手の指し手, 王手だったか), ...]
        # 先頭は最初の局面で、指し手は None.
        self.history = history if history is not None else [(self.position_key(), None, False)]

    def position_key(self):
        """同一局面の判定の鍵 (盤・持ち駒・手番). 手数は含めない."""
        hands = tuple(sorted((c, k, n) for c in (SENTE, GOTE)
                             for k, n in self.hands[c].items() if n))
        return (tuple(self.squares), hands, self.turn)

    def sfen(self):
        rows = []
        for r in range(9):
            row, empty = "", 0
            for f in range(9):
                piece = self.squares[_sq(f, r)]
                if not piece:
                    empty += 1
                    continue
                if empty:
                    row += str(empty)
                    empty = 0
                row += piece
            if empty:
                row += str(empty)
            rows.append(row)
        hand = ""
        for color in (SENTE, GOTE):
            for kind in "RBGSNLP":
                n = self.hands[color].get(kind, 0)
                if n:
                    hand += (str(n) if n > 1 else "") + (kind if color == SENTE else kind.lower())
        return "%s %s %s %d" % ("/".join(rows), self.turn, hand or "-", self.move_number)

    def __repr__(self):
        return "Board(%s)" % self.sfen()


def new_board():
    return from_sfen(START_SFEN)


def from_sfen(sfen):
    """SFEN を読む. 読めない形・あり得ない形は ValueError."""
    parts = sfen.split()
    if len(parts) not in (3, 4):
        raise ValueError("SFEN の形が違います: %r" % (sfen,))
    rows = parts[0].split("/")
    if len(rows) != 9:
        raise ValueError("SFEN の段の数が違います: %r" % (sfen,))
    squares = [""] * 81
    kings = {SENTE: 0, GOTE: 0}
    counts = {}
    for r, row in enumerate(rows):
        f = 0
        i = 0
        while i < len(row):
            ch = row[i]
            if ch.isdigit():
                if ch == "0":
                    raise ValueError("SFEN の空きの数が違います: %r" % (sfen,))
                f += int(ch)
                i += 1
                continue
            promoted = ch == "+"
            if promoted:
                i += 1
                if i >= len(row):
                    raise ValueError("SFEN の成駒が読めません: %r" % (sfen,))
                ch = row[i]
            if ch.upper() not in _TYPES or f >= 9:
                raise ValueError("SFEN の駒が読めません: %r" % (sfen,))
            kind = ("+" if promoted else "") + ch.upper()
            if promoted and ch.upper() not in _PROMOTABLE:
                raise ValueError("成れない駒が成っています: %r" % (sfen,))
            piece = kind if ch.isupper() else kind.lower()
            squares[_sq(f, r)] = piece
            counts[_base(kind)] = counts.get(_base(kind), 0) + 1
            if kind == "K":
                kings[_color_of(piece)] += 1
            f += 1
            i += 1
        if f != 9:
            raise ValueError("SFEN の筋の数が違います: %r" % (sfen,))
    if kings[SENTE] != 1 or kings[GOTE] != 1:
        raise ValueError("玉が 1 つずつではありません: %r" % (sfen,))
    turn = parts[1]
    if turn not in (SENTE, GOTE):
        raise ValueError("SFEN の手番が読めません: %r" % (sfen,))
    hands = {SENTE: {}, GOTE: {}}
    if parts[2] != "-":
        i = 0
        while i < len(parts[2]):
            n = 0
            while i < len(parts[2]) and parts[2][i].isdigit():
                n = n * 10 + int(parts[2][i])
                i += 1
            if i >= len(parts[2]) or parts[2][i].upper() not in "PLNSGBR":
                raise ValueError("SFEN の持ち駒が読めません: %r" % (sfen,))
            ch = parts[2][i]
            i += 1
            color = SENTE if ch.isupper() else GOTE
            kind = ch.upper()
            if kind in hands[color]:
                raise ValueError("SFEN の持ち駒が重なっています: %r" % (sfen,))
            hands[color][kind] = n or 1
            counts[kind] = counts.get(kind, 0) + (n or 1)
    # 駒の総数が本来の数を超える形はあり得ない.
    limits = {"P": 18, "L": 4, "N": 4, "S": 4, "G": 4, "B": 2, "R": 2, "K": 2}
    for kind, limit in limits.items():
        if counts.get(kind, 0) > limit:
            raise ValueError("駒の数が多すぎます (%s): %r" % (kind, sfen))
    move_number = 1
    if len(parts) == 4:
        try:
            move_number = int(parts[3])
        except ValueError:
            raise ValueError("SFEN の手数が読めません: %r" % (sfen,))
        if move_number < 1:
            raise ValueError("SFEN の手数が違います: %r" % (sfen,))
    board = Board(squares, hands, turn, move_number)
    # 行き所の無い駒・二歩・手番でない側の玉への王手は、対局では起こらない形.
    for sq, piece in enumerate(squares):
        if piece and _dead_square(_kind(piece), _color_of(piece), sq):
            raise ValueError("行き所の無い駒があります: %r" % (sfen,))
    for color in (SENTE, GOTE):
        pawn = "P" if color == SENTE else "p"
        for f in range(9):
            if sum(1 for r in range(9) if squares[_sq(f, r)] == pawn) > 1:
                raise ValueError("二歩の形です: %r" % (sfen,))
    if _king_attacked(board, other(turn)):
        raise ValueError("手番でない側の玉に王手がかかっています: %r" % (sfen,))
    return board


def _dead_square(kind, color, sq):
    """その駒がそこでは二度と動けないか (歩・香は最終段、桂は最終 2 段)."""
    r = _rank(sq) if color == SENTE else 8 - _rank(sq)   # 相手側から数えた段
    if kind in ("P", "L"):
        return r == 0
    if kind == "N":
        return r <= 1
    return False


def _in_zone(color, sq):
    """敵陣 (相手側の 3 段) か."""
    return _rank(sq) <= 2 if color == SENTE else _rank(sq) >= 6


def _targets(board, sq):
    """sq の駒が動ける先 (自分の駒のあるマスは除く、玉の安全は見ない)."""
    piece = board.squares[sq]
    color = _color_of(piece)
    kind = _kind(piece)
    sign = 1 if color == SENTE else -1
    f, r = _file(sq), _rank(sq)
    out = []
    for df, dr in _STEP.get(kind, ()):
        nf, nr = f + df, r + dr * sign
        if 0 <= nf < 9 and 0 <= nr < 9:
            target = board.squares[_sq(nf, nr)]
            if not target or _color_of(target) != color:
                out.append(_sq(nf, nr))
    for df, dr in _SLIDE.get(kind, ()):
        nf, nr = f + df, r + dr * sign
        while 0 <= nf < 9 and 0 <= nr < 9:
            target = board.squares[_sq(nf, nr)]
            if target:
                if _color_of(target) != color:
                    out.append(_sq(nf, nr))
                break
            out.append(_sq(nf, nr))
            nf += df
            nr += dr * sign
    return out


def _attacked(board, sq, by):
    """sq に by 側の利きがあるか (周りの駒だけを見る)."""
    f, r = _file(sq), _rank(sq)
    candidates = []
    for df, dr in _STEP["K"]:
        nf, nr = f + df, r + dr
        while 0 <= nf < 9 and 0 <= nr < 9:
            frm = _sq(nf, nr)
            if board.squares[frm]:
                candidates.append(frm)
                break
            nf += df
            nr += dr
    for df, dr in ((-1, -2), (1, -2), (-1, 2), (1, 2)):   # 桂の跳び
        nf, nr = f + df, r + dr
        if 0 <= nf < 9 and 0 <= nr < 9:
            candidates.append(_sq(nf, nr))
    for frm in candidates:
        piece = board.squares[frm]
        if piece and _color_of(piece) == by and sq in _targets(board, frm):
            return True
    return False


def _king_square(board, color):
    king = "K" if color == SENTE else "k"
    return board.squares.index(king)


def _king_attacked(board, color):
    return _attacked(board, _king_square(board, color), other(color))


def in_check(board, color=None):
    """color (既定は手番) の玉に王手がかかっているか."""
    return _king_attacked(board, color or board.turn)


def _apply(board, move):
    """手を指した次の局面 (合法かどうかは見ない). 履歴は引き継がない."""
    squares = list(board.squares)
    hands = {c: dict(board.hands[c]) for c in (SENTE, GOTE)}
    color = board.turn
    if move.drop:
        piece = move.drop if color == SENTE else move.drop.lower()
        squares[move.to] = piece
        hands[color][move.drop] -= 1
        if not hands[color][move.drop]:
            del hands[color][move.drop]
    else:
        piece = squares[move.frm]
        captured = squares[move.to]
        squares[move.frm] = ""
        if captured:
            kind = _base(_kind(captured))
            hands[color][kind] = hands[color].get(kind, 0) + 1
        if move.promote:
            piece = "+" + piece if piece.isupper() else "+" + piece
        squares[move.to] = piece
    return Board(squares, hands, other(color), board.move_number + 1, history=[])


def _pseudo_moves(board):
    """玉の安全と打ち歩詰めを見ない手の全部 (二歩・行き所の無い打ち方は除く)."""
    color = board.turn
    moves = []
    for sq, piece in enumerate(board.squares):
        if not piece or _color_of(piece) != color:
            continue
        kind = _kind(piece)
        for to in _targets(board, sq):
            if board.squares[to] and _kind(board.squares[to]) == "K":
                continue    # 玉は取れない (王手のまま指す手は玉の安全で落ちる)
            if kind in _PROMOTABLE and (_in_zone(color, sq) or _in_zone(color, to)):
                moves.append(Move(sq, to, promote=True))
                if not _dead_square(kind, color, to):
                    moves.append(Move(sq, to, promote=False))
            elif not _dead_square(kind, color, to):
                moves.append(Move(sq, to))
    pawn_files = {_file(sq) for sq, piece in enumerate(board.squares)
                  if piece == ("P" if color == SENTE else "p")}
    for kind, n in sorted(board.hands[color].items()):
        if not n:
            continue
        for to in range(81):
            if board.squares[to] or _dead_square(kind, color, to):
                continue
            if kind == "P" and _file(to) in pawn_files:
                continue    # 二歩
            moves.append(Move(None, to, drop=kind))
    return moves


def legal_moves(board):
    """合法手の全部. 王手放置・二歩・行き所の無い駒・打ち歩詰めは含めない."""
    moves = []
    for move in _pseudo_moves(board):
        nxt = _apply(board, move)
        if _king_attacked(nxt, board.turn):
            continue
        if move.drop == "P" and _king_attacked(nxt, nxt.turn) and not legal_moves(nxt):
            continue    # 打ち歩詰め (歩を打って詰ます手は反則)
        moves.append(move)
    return moves


def push(board, move):
    """合法手を指した次の局面. 合法でなければ ValueError."""
    if move not in legal_moves(board):
        raise ValueError("合法手ではありません: %s" % (move.usi(),))
    nxt = _apply(board, move)
    nxt.history = board.history + [(nxt.position_key(), board.turn,
                                    _king_attacked(nxt, nxt.turn))]
    return nxt


def parse_usi(board, text):
    """USI の手 ("7g7f"・"8h2b+"・"P*5e") を Move に. 合法かどうかは見ない."""
    if len(text) == 4 and text[1] == "*" and text[0] in "PLNSGBR":
        return Move(None, parse_square(text[2:]), drop=text[0])
    if len(text) in (4, 5):
        promote = len(text) == 5 and text[4] == "+"
        if len(text) == 5 and not promote:
            raise ValueError("手が読めません: %r" % (text,))
        return Move(parse_square(text[:2]), parse_square(text[2:4]), promote=promote)
    raise ValueError("手が読めません: %r" % (text,))


def push_usi(board, text):
    return push(board, parse_usi(board, text))


def repetition_count(board):
    """いまの局面が履歴の中で何回目か."""
    key = board.position_key()
    return sum(1 for k, _, _ in board.history if k == key)


def _perpetual_checker(board):
    """千日手の局面で、連続王手をかけていた側 (いなければ None).

    同じ局面の最初の出現からいままでのあいだ、ある側の手が全部王手で、
    もう一方はそうでなければ、その側が連続王手の千日手で負ける.
    両方とも全部王手なら、どちらも負けにはしない (千日手の引き分け).
    """
    key = board.position_key()
    first = next(i for i, (k, _, _) in enumerate(board.history) if k == key)
    segment = board.history[first + 1:]
    checkers = []
    for color in (SENTE, GOTE):
        own = [gave for _, mover, gave in segment if mover == color]
        if own and all(own):
            checkers.append(color)
    return checkers[0] if len(checkers) == 1 else None


def entering_king_points(board, color):
    """入玉の点 (飛・角とその成駒は 5 点、ほかの駒は 1 点、玉は 0 点).

    盤上の自駒は敵陣の中にあるものだけ、持ち駒は全部数える.
    """
    points = 0
    for sq, piece in enumerate(board.squares):
        if piece and _color_of(piece) == color and _in_zone(color, sq):
            points += 5 if _base(_kind(piece)) in ("B", "R") else 1 if _kind(piece) != "K" else 0
    for kind, n in board.hands[color].items():
        points += n * (5 if kind in ("B", "R") else 1)
    return points


def _declare_points(board, rule):
    """入玉宣言の条件を満たしていれば手番の側の点、満たしていなければ None.

    条件: 玉が敵陣にいる・敵陣の自駒が玉を除いて 10 枚以上・王手がかかっていない.
    """
    if rule not in (24, 27):
        raise ValueError("入玉の数え方は 24 か 27 です: %r" % (rule,))
    color = board.turn
    king = _king_square(board, color)
    if not _in_zone(color, king) or in_check(board, color):
        return None
    inside = sum(1 for sq, piece in enumerate(board.squares)
                 if piece and _color_of(piece) == color and _kind(piece) != "K"
                 and _in_zone(color, sq))
    if inside < 10:
        return None
    return entering_king_points(board, color)


def can_declare_win(board, rule=27):
    """手番の側が入玉宣言で勝てるか.

    点は 27 点法では先手 28 点以上・後手 27 点以上、24 点法ではどちらも 31 点以上
    (24 点法の宣言は 31 点以上で勝ち、24〜30 点は引き分け. can_declare_draw).
    """
    points = _declare_points(board, rule)
    if points is None:
        return False
    need = 31 if rule == 24 else 28 if board.turn == SENTE else 27
    return points >= need


def can_declare_draw(board, rule=24):
    """24 点法で、手番の側の入玉宣言が引き分け (持将棋) になるか (24〜30 点).

    27 点法には引き分けの宣言は無い (足りなければ宣言できない) ので、いつも False.
    """
    points = _declare_points(board, rule)
    return rule == 24 and points is not None and 24 <= points <= 30


def impasse(board):
    """両玉が入玉した持将棋の数え方 (24 点法). 入玉していなければ None.

    返り値: {"sente": 点, "gote": 点, "winner": 勝ち/None}
    どちらも 24 点以上なら引き分け (winner は None)、
    24 点に足りない側がいればその側の負け.
    """
    if not (_in_zone(SENTE, _king_square(board, SENTE))
            and _in_zone(GOTE, _king_square(board, GOTE))):
        return None
    sente = entering_king_points(board, SENTE)
    gote = entering_king_points(board, GOTE)
    winner = None
    if sente < 24 <= gote:
        winner = GOTE
    elif gote < 24 <= sente:
        winner = SENTE
    elif sente < 24 and gote < 24:
        winner = SENTE if sente > gote else GOTE if gote > sente else None
    return {"sente": sente, "gote": gote, "winner": winner}


def outcome(board):
    """終局の判定. 終わっていなければ None.

    返り値: {"winner": "b"/"w"/None, "reason": 理由, "claimable": 申告が要るか}
    reason は checkmate / no_moves / repetition / perpetual_check / declaration.
    合法手が無い側は、王手でなくても負け (将棋にステイルメイトの引き分けは無い).
    同じ局面が 4 回出たら千日手で、連続王手をかけていた側がいればその側の負け、
    いなければ引き分け. 入玉宣言は申告が要るので claimable=True で返し、
    対局はまだ続けられる扱いにする (宣言するかどうかは指し手の判断).
    """
    moves = legal_moves(board)
    if not moves:
        reason = "checkmate" if in_check(board) else "no_moves"
        return {"winner": other(board.turn), "reason": reason, "claimable": False}
    if repetition_count(board) >= 4:
        checker = _perpetual_checker(board)
        if checker:
            return {"winner": other(checker), "reason": "perpetual_check",
                    "claimable": False}
        return {"winner": None, "reason": "repetition", "claimable": False}
    if can_declare_win(board):
        return {"winner": board.turn, "reason": "declaration", "claimable": True}
    return None


def is_game_over(board):
    """申告なしで対局が終わっているか (入玉宣言できるだけの局面は含めない)."""
    o = outcome(board)
    return bool(o and not o["claimable"])


def material_score(board):
    """駒の損得 (歩 = 100、先手から見て正が先手の得). 形勢の判断は組み込む側の仕事."""
    score = 0
    for piece in board.squares:
        if piece:
            value = VALUES[_kind(piece)]
            score += value if _color_of(piece) == SENTE else -value
    for color in (SENTE, GOTE):
        for kind, n in board.hands[color].items():
            value = n * (VALUES[kind] + HAND_BONUS)
            score += value if color == SENTE else -value
    return score


def result_points(board):
    """終局していれば (先手の点, 後手の点). 勝ち 1・引き分け 0.5. 終わっていなければ None.

    入玉宣言できるだけの局面は、まだ終わっていない扱い.
    """
    o = outcome(board)
    if not o or o["claimable"]:
        return None
    if o["winner"] == SENTE:
        return (1.0, 0.0)
    if o["winner"] == GOTE:
        return (0.0, 1.0)
    return (0.5, 0.5)


def perft(board, depth):
    """深さ depth 先までの局面の数 (合法手の生成が正しいかを既知の値と比べるため)."""
    if depth == 0:
        return 1
    moves = legal_moves(board)
    if depth == 1:
        return len(moves)
    total = 0
    for move in moves:
        nxt = _apply(board, move)
        nxt.history = board.history   # perft では履歴は要らない (千日手の判定をしない)
        total += perft(nxt, depth - 1)
    return total
