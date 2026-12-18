"""チェスの決まりの芯 (A97 のうち、合法手・終局・得点だけ).

画面・相手の打ち方 (AI)・games.py への組み込み・セリフ・持ち時間はここでは作らない.
あとで組み込む側がそのまま使えるよう、局面は FEN と往復でき、手は UCI 形式
(例 "e2e4"・"e7e8q"・キャスリングは "e1g1") で読み書きできる形にした.

盤の持ち方: squares は長さ 64 のリストで、0 = a1、7 = h1、56 = a8、63 = h8.
駒は 1 文字 (白 "PNBRQK"、黒 "pnbrqk")、空きは "".
局面 (Board) は書き換えず、push が次の局面を返す. 千日手 (同一局面の繰り返し) の
判定のため、局面の履歴 (position_key の並び) を局面自身が持つ.
"""
from collections import namedtuple

WHITE, BLACK = "w", "b"
START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

# 駒の値 (センチポーン). 得点は白から見た駒の損得で、キングは数えない.
VALUES = {"p": 100, "n": 320, "b": 330, "r": 500, "q": 900, "k": 0}

_KNIGHT = ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2))
_KING = tuple((df, dr) for df in (-1, 0, 1) for dr in (-1, 0, 1) if (df or dr))
_ROOK_DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))
_BISHOP_DIRS = ((1, 1), (1, -1), (-1, 1), (-1, -1))
# キャスリング権が消えるマス (キング・ルークの出発マス) と、その権利.
_CASTLE_LOSE = {4: "KQ", 7: "K", 0: "Q", 60: "kq", 63: "k", 56: "q"}


def _file(sq):
    return sq % 8


def _rank(sq):
    return sq // 8


def _sq(f, r):
    return r * 8 + f


def square_name(sq):
    """マスの番号を "e4" の形に."""
    if not 0 <= sq < 64:
        raise ValueError("マスの番号が範囲外です: %r" % (sq,))
    return "abcdefgh"[_file(sq)] + str(_rank(sq) + 1)


def parse_square(name):
    """ "e4" をマスの番号に."""
    if len(name) != 2 or name[0] not in "abcdefgh" or name[1] not in "12345678":
        raise ValueError("マスの名前が読めません: %r" % (name,))
    return _sq(ord(name[0]) - 97, int(name[1]) - 1)


def other(color):
    return BLACK if color == WHITE else WHITE


def _color_of(piece):
    return WHITE if piece.isupper() else BLACK


class Move(namedtuple("Move", "frm to promotion")):
    """1 手. promotion は成る駒 ("q" など小文字) か None. キャスリングはキングの 2 マス移動."""
    __slots__ = ()

    def __new__(cls, frm, to, promotion=None):
        return super().__new__(cls, frm, to, promotion)

    def uci(self):
        return square_name(self.frm) + square_name(self.to) + (self.promotion or "")

    def __repr__(self):
        return "Move(%s)" % self.uci()


class Board:
    """局面. 直接は書き換えず、push で次の局面を作る."""

    __slots__ = ("squares", "turn", "castling", "ep", "halfmove", "fullmove", "history")

    def __init__(self, squares, turn=WHITE, castling="KQkq", ep=None,
                 halfmove=0, fullmove=1, history=None):
        self.squares = list(squares)
        self.turn = turn
        self.castling = castling          # "KQkq" の部分集合 (順序はこの並び)
        self.ep = ep                      # アンパッサンで取れるマス (ポーンの後ろ) か None
        self.halfmove = halfmove          # ポーンの移動・駒取りからの手数 (50 手ルール)
        self.fullmove = fullmove
        self.history = list(history) if history is not None else [self.position_key()]

    def copy(self):
        b = Board.__new__(Board)
        b.squares = list(self.squares)
        b.turn, b.castling, b.ep = self.turn, self.castling, self.ep
        b.halfmove, b.fullmove = self.halfmove, self.fullmove
        b.history = list(self.history)
        return b

    def piece_at(self, sq):
        return self.squares[sq]

    def king_square(self, color):
        return self.squares.index("K" if color == WHITE else "k")

    def position_key(self):
        """同一局面の判定に使う鍵. アンパッサンは、実際に取れる手があるときだけ含める
        (取れないアンパッサンの印だけが違う局面は、同じ局面として数える)."""
        ep = self.ep if (self.ep is not None and _ep_capture_legal(self)) else None
        return (tuple(self.squares), self.turn, self.castling, ep)

    def fen(self):
        rows = []
        for r in range(7, -1, -1):
            row, empty = "", 0
            for f in range(8):
                p = self.squares[_sq(f, r)]
                if not p:
                    empty += 1
                else:
                    if empty:
                        row += str(empty)
                        empty = 0
                    row += p
            if empty:
                row += str(empty)
            rows.append(row)
        return "%s %s %s %s %d %d" % (
            "/".join(rows), self.turn, self.castling or "-",
            square_name(self.ep) if self.ep is not None else "-",
            self.halfmove, self.fullmove)

    def __repr__(self):
        return "Board(%s)" % self.fen()


def new_board():
    return from_fen(START_FEN)


def from_fen(fen):
    """FEN を局面に. 読めない形・あり得ない局面は ValueError."""
    parts = fen.split()
    if len(parts) != 6:
        raise ValueError("FEN は 6 つの部分が必要です: %r" % (fen,))
    rows, turn, castling, ep_s, half_s, full_s = parts
    ranks = rows.split("/")
    if len(ranks) != 8:
        raise ValueError("FEN の盤は 8 段が必要です: %r" % (fen,))
    squares = [""] * 64
    for i, row in enumerate(ranks):
        r = 7 - i
        f = 0
        for ch in row:
            if ch.isdigit():
                if ch == "0":
                    raise ValueError("FEN の空きの数に 0 は使えません: %r" % (fen,))
                f += int(ch)
            elif ch in "PNBRQKpnbrqk":
                if f >= 8:
                    raise ValueError("FEN の段が長すぎます: %r" % (fen,))
                if ch in "Pp" and r in (0, 7):
                    raise ValueError("ポーンは 1 段目・8 段目には置けません: %r" % (fen,))
                squares[_sq(f, r)] = ch
                f += 1
            else:
                raise ValueError("FEN に読めない文字があります: %r" % (ch,))
        if f != 8:
            raise ValueError("FEN の段の長さが 8 ではありません: %r" % (fen,))
    if squares.count("K") != 1 or squares.count("k") != 1:
        raise ValueError("キングは白黒 1 つずつ必要です: %r" % (fen,))
    if turn not in (WHITE, BLACK):
        raise ValueError("FEN の手番が読めません: %r" % (turn,))
    if castling != "-":
        if (any(c not in "KQkq" for c in castling)
                or len(set(castling)) != len(castling)):
            raise ValueError("FEN のキャスリング権が読めません: %r" % (castling,))
        castling = "".join(c for c in "KQkq" if c in castling)
        home = {"K": (4, "K", 7, "R"), "Q": (4, "K", 0, "R"),
                "k": (60, "k", 63, "r"), "q": (60, "k", 56, "r")}
        for c in castling:
            ksq, king, rsq, rook = home[c]
            if squares[ksq] != king or squares[rsq] != rook:
                raise ValueError("キャスリング権と駒の位置が合いません: %r" % (fen,))
    else:
        castling = ""
    ep = None
    if ep_s != "-":
        ep = parse_square(ep_s)
        # 白の手番なら黒が 2 マス進んだ直後 (6 段目)、黒の手番なら 3 段目.
        want_rank = 5 if turn == WHITE else 2
        pawn_sq = _sq(_file(ep), 4 if turn == WHITE else 3)
        from_sq = _sq(_file(ep), 6 if turn == WHITE else 1)
        if (_rank(ep) != want_rank or squares[ep] or squares[from_sq]
                or squares[pawn_sq] != ("p" if turn == WHITE else "P")):
            raise ValueError("FEN のアンパッサンのマスが合いません: %r" % (fen,))
    try:
        halfmove, fullmove = int(half_s), int(full_s)
    except ValueError:
        raise ValueError("FEN の手数が読めません: %r" % (fen,))
    if halfmove < 0 or fullmove < 1:
        raise ValueError("FEN の手数が範囲外です: %r" % (fen,))
    b = Board(squares, turn, castling, ep, halfmove, fullmove, history=[])
    wk, bk = b.king_square(WHITE), b.king_square(BLACK)
    if max(abs(_file(wk) - _file(bk)), abs(_rank(wk) - _rank(bk))) <= 1:
        raise ValueError("キング同士が隣り合う局面はありません: %r" % (fen,))
    if is_attacked(b, b.king_square(other(turn)), turn):
        raise ValueError("手番でない側がチェックされている局面はありません: %r" % (fen,))
    b.history = [b.position_key()]
    return b


def is_attacked(board, sq, by):
    """sq が by 側の駒に利かれているか (ピンされている駒の利きも数える)."""
    squares = board.squares
    f, r = _file(sq), _rank(sq)
    # ポーン: by が白なら、sq の 1 段下の斜めから利く.
    pr = r - 1 if by == WHITE else r + 1
    if 0 <= pr < 8:
        pawn = "P" if by == WHITE else "p"
        for pf in (f - 1, f + 1):
            if 0 <= pf < 8 and squares[_sq(pf, pr)] == pawn:
                return True
    knight = "N" if by == WHITE else "n"
    for df, dr in _KNIGHT:
        nf, nr = f + df, r + dr
        if 0 <= nf < 8 and 0 <= nr < 8 and squares[_sq(nf, nr)] == knight:
            return True
    king = "K" if by == WHITE else "k"
    for df, dr in _KING:
        nf, nr = f + df, r + dr
        if 0 <= nf < 8 and 0 <= nr < 8 and squares[_sq(nf, nr)] == king:
            return True
    for dirs, kinds in ((_ROOK_DIRS, "rq"), (_BISHOP_DIRS, "bq")):
        for df, dr in dirs:
            nf, nr = f + df, r + dr
            while 0 <= nf < 8 and 0 <= nr < 8:
                p = squares[_sq(nf, nr)]
                if p:
                    if _color_of(p) == by and p.lower() in kinds:
                        return True
                    break
                nf += df
                nr += dr
    return False


def in_check(board, color=None):
    color = color or board.turn
    return is_attacked(board, board.king_square(color), other(color))


def _pseudo_moves(board):
    """自玉の安全をまだ見ていない手 (キャスリングの通り道のチェックもまだ)."""
    squares, turn = board.squares, board.turn
    moves = []
    for sq, piece in enumerate(squares):
        if not piece or _color_of(piece) != turn:
            continue
        f, r = _file(sq), _rank(sq)
        kind = piece.lower()
        if kind == "p":
            step = 1 if turn == WHITE else -1
            start_rank = 1 if turn == WHITE else 6
            last_rank = 7 if turn == WHITE else 0
            one = _sq(f, r + step)
            if not squares[one]:
                if r + step == last_rank:
                    moves += [Move(sq, one, promo) for promo in "qrbn"]
                else:
                    moves.append(Move(sq, one))
                    two = _sq(f, r + 2 * step)
                    if r == start_rank and not squares[two]:
                        moves.append(Move(sq, two))
            for df in (-1, 1):
                nf, nr = f + df, r + step
                if not (0 <= nf < 8):
                    continue
                to = _sq(nf, nr)
                target = squares[to]
                if target and _color_of(target) != turn:
                    if nr == last_rank:
                        moves += [Move(sq, to, promo) for promo in "qrbn"]
                    else:
                        moves.append(Move(sq, to))
                elif not target and to == board.ep:
                    moves.append(Move(sq, to))
        elif kind in ("n", "k"):
            for df, dr in (_KNIGHT if kind == "n" else _KING):
                nf, nr = f + df, r + dr
                if 0 <= nf < 8 and 0 <= nr < 8:
                    target = squares[_sq(nf, nr)]
                    if not target or _color_of(target) != turn:
                        moves.append(Move(sq, _sq(nf, nr)))
            if kind == "k":
                moves += _castle_moves(board, sq)
        else:
            dirs = (_ROOK_DIRS if kind == "r"
                    else _BISHOP_DIRS if kind == "b" else _ROOK_DIRS + _BISHOP_DIRS)
            for df, dr in dirs:
                nf, nr = f + df, r + dr
                while 0 <= nf < 8 and 0 <= nr < 8:
                    to = _sq(nf, nr)
                    target = squares[to]
                    if not target:
                        moves.append(Move(sq, to))
                    else:
                        if _color_of(target) != turn:
                            moves.append(Move(sq, to))
                        break
                    nf += df
                    nr += dr
    return moves


def _castle_moves(board, king_sq):
    """キャスリングの候補 (権利・間の空きだけ見る。チェックの条件は legal_moves で)."""
    out = []
    home = 4 if board.turn == WHITE else 60
    if king_sq != home:
        return out
    sides = (("K", 7, (5, 6), 6), ("Q", 0, (3, 2, 1), 2)) if board.turn == WHITE \
        else (("k", 63, (61, 62), 62), ("q", 56, (59, 58, 57), 58))
    rook = "R" if board.turn == WHITE else "r"
    for right, rook_sq, between, to in sides:
        if (right in board.castling and board.squares[rook_sq] == rook
                and all(not board.squares[s] for s in between)):
            out.append(Move(king_sq, to))
    return out


def _apply(board, move):
    """手の合法性を見ずに盤だけ進めた局面 (履歴は足さない)."""
    b = board.copy()
    piece = b.squares[move.frm]
    captured = b.squares[move.to]
    is_ep = (piece.lower() == "p" and move.to == board.ep and not captured
             and _file(move.frm) != _file(move.to))
    if is_ep:
        cap_sq = _sq(_file(move.to), _rank(move.frm))
        captured = b.squares[cap_sq]
        b.squares[cap_sq] = ""
    b.squares[move.frm] = ""
    if move.promotion:
        b.squares[move.to] = move.promotion.upper() if board.turn == WHITE else move.promotion
    else:
        b.squares[move.to] = piece
    if piece.lower() == "k" and abs(_file(move.to) - _file(move.frm)) == 2:
        # キャスリング: ルークも運ぶ.
        rank = _rank(move.frm)
        rook_from, rook_to = ((7, 5) if _file(move.to) == 6 else (0, 3))
        b.squares[_sq(rook_to, rank)] = b.squares[_sq(rook_from, rank)]
        b.squares[_sq(rook_from, rank)] = ""
    castling = b.castling
    for sq in (move.frm, move.to):
        for right in _CASTLE_LOSE.get(sq, ""):
            castling = castling.replace(right, "")
    b.castling = castling
    b.ep = None
    if piece.lower() == "p" and abs(_rank(move.to) - _rank(move.frm)) == 2:
        b.ep = _sq(_file(move.frm), (_rank(move.frm) + _rank(move.to)) // 2)
    b.halfmove = 0 if (piece.lower() == "p" or captured) else board.halfmove + 1
    b.fullmove = board.fullmove + (1 if board.turn == BLACK else 0)
    b.turn = other(board.turn)
    return b


def _ep_capture_legal(board):
    """アンパッサンで実際に取れる合法手があるか (同一局面の鍵用)."""
    if board.ep is None:
        return False
    pawn = "P" if board.turn == WHITE else "p"
    r = 4 if board.turn == WHITE else 3
    for df in (-1, 1):
        f = _file(board.ep) + df
        if 0 <= f < 8 and board.squares[_sq(f, r)] == pawn:
            nxt = _apply(board, Move(_sq(f, r), board.ep))
            if not in_check(nxt, board.turn):
                return True
    return False


def legal_moves(board):
    """手番側の合法手全部. 自玉がチェックに残る手、キャスリングの条件違反は除く."""
    out = []
    for move in _pseudo_moves(board):
        piece = board.squares[move.frm]
        if piece.lower() == "k" and abs(_file(move.to) - _file(move.frm)) == 2:
            # チェック中・通り道・行き先が利かれているキャスリングはできない.
            step = 1 if _file(move.to) > _file(move.frm) else -1
            path = [move.frm, move.frm + step, move.to]
            if any(is_attacked(board, s, other(board.turn)) for s in path):
                continue
        nxt = _apply(board, move)
        if not in_check(nxt, board.turn):
            out.append(move)
    return out


def is_legal(board, move):
    return move in legal_moves(board)


def parse_uci(board, text):
    """UCI 形式の手を、合法手の中から探す. 無ければ ValueError."""
    text = text.strip().lower()
    if len(text) not in (4, 5):
        raise ValueError("手の形が読めません: %r" % (text,))
    frm, to = parse_square(text[:2]), parse_square(text[2:4])
    promotion = text[4] if len(text) == 5 else None
    if promotion is not None and promotion not in "qrbn":
        raise ValueError("成る駒が読めません: %r" % (text,))
    move = Move(frm, to, promotion)
    if move not in legal_moves(board):
        raise ValueError("その手は指せません: %r" % (text,))
    return move


def push(board, move):
    """合法手 move を指した次の局面. 合法でなければ ValueError."""
    if move not in legal_moves(board):
        raise ValueError("その手は指せません: %r" % (move.uci(),))
    nxt = _apply(board, move)
    nxt.history = board.history + [nxt.position_key()]
    return nxt


def push_uci(board, text):
    return push(board, parse_uci(board, text))


def insufficient_material(board):
    """どちらもチェックメイトできない駒だけか (キングのみ / 軽い駒 1 つ / 同色マスのビショップ同士)."""
    rest = [p for p in board.squares if p and p.lower() != "k"]
    if not rest:
        return True
    if len(rest) == 1:
        return rest[0].lower() in "bn"
    if len(rest) == 2 and all(p.lower() == "b" for p in rest) \
            and _color_of(rest[0]) != _color_of(rest[1]):
        colors = [(_file(sq) + _rank(sq)) % 2
                  for sq, p in enumerate(board.squares) if p.lower() == "b"]
        return colors[0] == colors[1]
    return False


def repetition_count(board):
    """いまの局面が履歴に何回出てきたか (いまの分を含む)."""
    return board.history.count(board.position_key())


def outcome(board):
    """終局の判定. 終わっていなければ None.

    返り値: {"winner": "w"/"b"/None, "reason": 理由, "claimable": 申告で引き分けにできるか}
    reason は checkmate / stalemate / insufficient_material /
    fifty_moves / seventyfive_moves / threefold_repetition / fivefold_repetition.
    申告が要るもの (50 手・同一局面 3 回) は claimable=True で、対局はまだ続けられる.
    自動で終わるもの (75 手・同一局面 5 回・ステイルメイト・駒不足) は claimable=False.
    最後の手がチェックメイトなら、75 手・5 回目と重なってもチェックメイトが勝つ.
    """
    moves = legal_moves(board)
    if not moves:
        if in_check(board):
            return {"winner": other(board.turn), "reason": "checkmate", "claimable": False}
        return {"winner": None, "reason": "stalemate", "claimable": False}
    if insufficient_material(board):
        return {"winner": None, "reason": "insufficient_material", "claimable": False}
    if board.halfmove >= 150:
        return {"winner": None, "reason": "seventyfive_moves", "claimable": False}
    count = repetition_count(board)
    if count >= 5:
        return {"winner": None, "reason": "fivefold_repetition", "claimable": False}
    if board.halfmove >= 100:
        return {"winner": None, "reason": "fifty_moves", "claimable": True}
    if count >= 3:
        return {"winner": None, "reason": "threefold_repetition", "claimable": True}
    return None


def is_game_over(board):
    """申告なしで対局が終わっているか (申告で引き分けにできるだけの局面は含めない)."""
    o = outcome(board)
    return bool(o and not o["claimable"])


def material_score(board):
    """駒の損得 (センチポーン、白から見て正が白の得). 形勢の判断は組み込む側の仕事."""
    return sum(VALUES[p.lower()] if p.isupper() else -VALUES[p.lower()]
               for p in board.squares if p)


def result_points(board):
    """終局していれば (白の点, 黒の点). 勝ち 1・引き分け 0.5. 終わっていなければ None.
    申告で引き分けにできるだけの局面は、まだ終わっていない扱い."""
    o = outcome(board)
    if not o or o["claimable"]:
        return None
    if o["winner"] == WHITE:
        return (1.0, 0.0)
    if o["winner"] == BLACK:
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
        nxt.history = board.history   # perft では履歴は要らない (同一局面の判定をしない)
        total += perft(nxt, depth - 1)
    return total
