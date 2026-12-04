"""4 人麻雀の進行 (鳴きなし. 残件 A29 段 1 / S23). 牌・和了の形・役・シャンテン数・打ち方は core/mahjong.py をそのまま使う.

席は 0..n-1 (卓の席の並び = 手番の順. core/table.py). 0 があなた. ほかの席は AI (相手キャラ・常連・CPU) が打つ.
決まり:
  東風戦 (tonpu: 東場 4 局) / 半荘 (hanchan: 東場・南場). 持ち点 25,000 から. 親が和了るか, 流局で親が聴牌なら連荘.
  本場 (honba): 連荘と流局で 1 本ずつ積み, 子が和了れば 0 に. 和了った人に 1 本 300 点 (ツモは 3 人から 100 点ずつ).
  リーチ: 1,000 点を供託に出す (持ち点 1,000 未満・山が 4 枚未満ではできない). 供託は次に和了った人がもらう (流局なら持ち越し).
  流局: 聴牌の人がノーテンの人から合わせて 3,000 点 (ノーテン罰符). 誰かの持ち点が 0 未満になれば, その場で終わり (トビ).
  ロン: 捨てた人の下家から順に見て, 最初に和了れる人だけ (頭ハネ). あなたが見送ると, その巡目は (リーチ後はずっと) フリテン.
  点数: 符は 30 符で固定 (七対子は 25 符). 満貫 5 翻・跳満 6・倍満 8・三倍満 11・数え役満 13・役満. 親は 1.5 倍.
  最後の局で親が連荘しても, 和了りやめはしない (続ける). 西入はしない.
状態は game["mj4"] (dict. JSON にそのまま保存できる形).
"""
import math
import random

from . import mahjong as MJ

START_POINTS = 25000
RIICHI_COST = 1000
NOTEN_TOTAL = 3000
WIND_JA = "東南西北"
LENGTH = {"tonpu": ("東風戦", 1), "hanchan": ("半荘", 2)}


# ---------------------------------------------------------------------- 点数
def _up100(x):
    return int(math.ceil(x / 100.0) * 100)


def base_points(han, yakuman=False, fu=30):
    if yakuman or han >= 13:
        return 8000
    if han >= 11:
        return 6000
    if han >= 8:
        return 4000
    if han >= 6:
        return 3000
    if han >= 5:
        return 2000
    return min(2000, fu * 2 ** (2 + han))


def win_points(han, yakuman, dealer, tsumo, fu=30):
    """和了の点 (本場・供託を除く). ロン: {"ron": 点}. ツモ: 親から / 子から の払い {"dealer": 点, "child": 点} (親のツモは child だけ)."""
    b = base_points(han, yakuman, fu)
    if not tsumo:
        return {"ron": _up100(b * (6 if dealer else 4))}
    if dealer:
        return {"dealer": 0, "child": _up100(b * 2)}
    return {"dealer": _up100(b * 2), "child": _up100(b)}


def limit_name(han, yakuman):
    if yakuman:
        return "役満"
    return "数え役満" if han >= 13 else "三倍満" if han >= 11 else "倍満" if han >= 8 else "跳満" if han >= 6 else \
        "満貫" if han >= 5 else ""


# ---------------------------------------------------------------------- 試合
def new_match(n=4, length="tonpu", rnd=random):
    if length not in LENGTH:
        raise ValueError("東風戦か半荘を選んでください")
    first = rnd.randrange(n)
    return {"n": n, "length": length, "wind": 0, "kyoku": 0, "first": first, "dealer": first, "honba": 0, "sticks": 0,
            "points": [START_POINTS] * n, "hand_no": 0, "phase": "deal", "result": None, "over": False}


def round_label(m):
    return "%s%d局" % (WIND_JA[m["wind"]], m["kyoku"] + 1) + ("・%d本場" % m["honba"] if m["honba"] else "")


def seat_wind(m, seat):
    """席の風 (東 = 27). 親が東."""
    return 27 + (seat - m["dealer"]) % m["n"]


def deal(m, live_wall=70, rnd=random):
    """配牌. live_wall: 王牌と配牌を除いたツモ山の枚数 (4 人なら 70 が本来)."""
    n = m["n"]
    wall = [t for t in range(34) for _ in range(4)]
    rnd.shuffle(wall)
    dead, live = wall[:14], wall[14:]
    hands = [sorted(live[13 * i:13 * (i + 1)]) for i in range(n)]
    m.update({"hand_no": m["hand_no"] + 1, "wall": live[13 * n:13 * n + live_wall], "dora": [dead[4]], "ura": [dead[5]],
              "hands": hands, "drawn": [None] * n, "river": [[] for _ in range(n)], "riichi": [False] * n, "riichi_at": [None] * n,
              "turn": m["dealer"], "phase": "draw", "last": None, "result": None, "can_tsumo": False, "riichi_tiles": [],
              "skip": False, "skip_perm": False, "ron_res": None, "events": []})


def ranks(m):
    """順位 (1 始まり. 同点は起家に近い方が上)."""
    n = m["n"]
    order = sorted(range(n), key=lambda s: (-m["points"][s], (s - m["first"]) % n))
    out = [0] * n
    for r, s in enumerate(order, 1):
        out[s] = r
    return out


# ---------------------------------------------------------------------- 判定
def visible(m, seat):
    vis = MJ.to_counts(m["hands"][seat])
    for r in m["river"]:
        for t in r:
            vis[t] += 1
    for t in m["dora"]:
        vis[t] += 1
    return vis


def furiten(m, seat):
    if not set(MJ.waits(list(m["hands"][seat]))) & set(m["river"][seat]):
        return seat == 0 and (m.get("skip") or m.get("skip_perm"))
    return True


def evaluate(m, seat, win, tsumo):
    tiles = list(m["hands"][seat]) + ([] if tsumo else [win])
    if not MJ.is_agari(MJ.to_counts(tiles)):
        return None
    return MJ.evaluate(sorted(tiles), win, tsumo, m["riichi"][seat], seat_wind(m, seat), 27 + m["wind"], m["dora"], m["ura"])


def can_riichi(m, seat):
    return not m["riichi"][seat] and m["points"][seat] >= RIICHI_COST and len(m["wall"]) >= 4


# ---------------------------------------------------------------------- 進行
def _ev(m, **e):
    m["events"].append(e)


def _discard(m, seat, t):
    m["hands"][seat].remove(t)
    m["hands"][seat].sort()
    m["drawn"][seat] = None
    m["river"][seat].append(t)
    m["last"] = {"who": seat, "t": t}
    m.setdefault("steps", []).append([seat, t, False])


def begin_steps(m):
    """操作 1 回ぶんの捨て牌の順 (画面が一人ずつ見せる) を始める. step_id は画面が見せ終えたかの目印."""
    m["steps"] = []
    m["step_id"] = m.get("step_id", 0) + 1


def _declare_riichi(m, seat):
    m["riichi"][seat] = True
    m.setdefault("riichi_at", [None] * m["n"])[seat] = len(m["river"][seat]) - 1     # 宣言牌 (捨て牌の何枚目か. 画面で横に)
    m["points"][seat] -= RIICHI_COST
    m["sticks"] += 1
    if m.get("steps") and m["steps"][-1][0] == seat:
        m["steps"][-1][2] = True                  # リーチの宣言牌
    _ev(m, type="riichi", seat=seat)


def _ai_discard(m, seat, ai):
    """AI の打牌 (ツモ後の 14 枚から). リーチ者がいれば, 押しの強さしだいで現物へ降りる."""
    hand = m["hands"][seat]
    if m["riichi"][seat]:
        return m["drawn"][seat]
    others = [s for s in range(m["n"]) if s != seat and m["riichi"][s]]
    fold, safe = False, []
    if others and random.random() > ai["attack"] * 0.7:
        safe_set = None
        for s in others:
            after = set(m["river"][s])
            safe_set = after if safe_set is None else safe_set & after
        safe, fold = sorted(safe_set or []), True
    return MJ.choose_discard(hand, visible(m, seat), fold, safe, ai["err"])


def _settle_win(m, seat, frm, res, win):
    """和了の精算. frm: 放銃した席 (ツモなら None)."""
    n, dealer = m["n"], m["dealer"]
    tsumo = frm is None
    pay = win_points(res["han"], res["yakuman"], seat == dealer, tsumo)
    moved = [0] * n
    if tsumo:
        for s in range(n):
            if s == seat:
                continue
            x = (pay["child"] if seat == dealer or s != dealer else pay["dealer"]) + 100 * m["honba"]
            moved[s] -= x
            moved[seat] += x
    else:
        x = pay["ron"] + 300 * m["honba"]
        moved[frm] -= x
        moved[seat] += x
    moved[seat] += RIICHI_COST * m["sticks"]
    m["sticks"] = 0
    for s in range(n):
        m["points"][s] += moved[s]
    m["phase"] = "hand_end"
    m["result"] = {"winner": seat, "from": frm, "how": "ツモ" if tsumo else "ロン", "yaku": res["yaku"], "han": res["han"],
                   "yakuman": res["yakuman"], "limit": limit_name(res["han"], res["yakuman"]), "win_tile": win,
                   "moved": moved, "hand": sorted(m["hands"][seat] + [win]), "label": round_label(m)}
    renchan = seat == dealer
    _next_hand(m, renchan, reset_honba=not renchan)
    _ev(m, type="win", seat=seat, frm=frm)


def _ryuukyoku(m):
    n = m["n"]
    tenpai = [MJ.shanten(MJ.to_counts(m["hands"][s])) == 0 for s in range(n)]
    k = sum(tenpai)
    moved = [0] * n
    if 0 < k < n:
        for s in range(n):
            moved[s] = NOTEN_TOTAL // k if tenpai[s] else -NOTEN_TOTAL // (n - k)
    for s in range(n):
        m["points"][s] += moved[s]
    m["phase"] = "hand_end"
    m["result"] = {"winner": None, "how": "流局", "yaku": [], "han": 0, "tenpai": tenpai, "moved": moved,
                   "label": round_label(m)}
    _next_hand(m, tenpai[m["dealer"]], reset_honba=False)
    _ev(m, type="ryuukyoku")


def _next_hand(m, renchan, reset_honba):
    """次の局を決める (配るのは次の局へ進めたとき). 終わりなら m["over"]."""
    nxt = {"wind": m["wind"], "kyoku": m["kyoku"], "dealer": m["dealer"], "honba": 0 if reset_honba else m["honba"] + 1}
    if not renchan:
        nxt["dealer"] = (m["dealer"] + 1) % m["n"]
        nxt["kyoku"] += 1
        if nxt["kyoku"] >= m["n"]:
            nxt["kyoku"] = 0
            nxt["wind"] += 1
    m["next"] = nxt
    if min(m["points"]) < 0 or nxt["wind"] >= LENGTH[m["length"]][1]:
        m["over"] = True


def start_hand(m, live_wall=70, rnd=random):
    """次の局を配る (最初の局も)."""
    nx = m.pop("next", None)
    if nx:
        m.update(nx)
    deal(m, live_wall, rnd)


def run(m, ai_of):
    """あなたの番か, あなたがロンを選べるところか, 局の終わりまで進める. ai_of(seat) → {err, attack, riichi}."""
    n = m["n"]
    while m["phase"] not in ("hand_end", "p_turn", "p_ron"):
        if m["phase"] == "draw":
            seat = m["turn"]
            if not m["wall"]:
                _ryuukyoku(m)
                return
            t = m["wall"].pop(0)
            m["hands"][seat].append(t)
            m["drawn"][seat] = t
            res = evaluate(m, seat, t, True) if MJ.is_agari(MJ.to_counts(m["hands"][seat])) else None
            if seat == 0:
                m["can_tsumo"] = bool(res)
                m["riichi_tiles"] = MJ.riichi_discards(m["hands"][0]) if can_riichi(m, 0) else []
                if m["riichi"][0] and not res:        # リーチ後は和了れない牌をツモ切り
                    _discard(m, 0, t)
                    m["phase"] = "claims"
                    continue
                m["phase"] = "p_turn"
                return
            if res:
                m["hands"][seat].remove(t)
                _settle_win(m, seat, None, res, t)
                return
            ai = ai_of(seat)
            d = _ai_discard(m, seat, ai)
            _discard(m, seat, d)
            if can_riichi(m, seat) and MJ.shanten(MJ.to_counts(m["hands"][seat])) == 0 and random.random() < ai["riichi"]:
                _declare_riichi(m, seat)
            m["phase"] = "claims"
        elif m["phase"] == "claims":
            frm, t = m["last"]["who"], m["last"]["t"]
            start = m.pop("claim_from", 1)
            for k in range(start, n):
                s = (frm + k) % n
                res = evaluate(m, s, t, False)
                if not res or furiten(m, s):
                    continue
                if s == 0:
                    m["phase"] = "p_ron"
                    m["ron_res"] = res
                    m["claim_next"] = k + 1           # 見送ったら, その次の席から見る
                    return
                _settle_win(m, s, frm, res, t)
                return
            if not m["wall"]:
                _ryuukyoku(m)
                return
            m["turn"] = (frm + 1) % n
            m["phase"] = "draw"


def player_discard(m, t, riichi=False):
    if m["phase"] != "p_turn":
        raise ValueError("今は打牌できません")
    if t not in m["hands"][0]:
        raise ValueError("その牌は手牌にありません")
    if m["riichi"][0] and t != m["drawn"][0]:
        raise ValueError("リーチ後はツモ切りしかできません")
    if riichi and t not in m["riichi_tiles"]:
        raise ValueError("その牌を切ってもテンパイになりません")
    _discard(m, 0, t)
    if not m["riichi"][0]:
        m["skip"] = False                         # 見送りのフリテンは, 自分が切るまで
    m["can_tsumo"], m["riichi_tiles"] = False, []
    if riichi:
        _declare_riichi(m, 0)
    m["phase"] = "claims"


def player_tsumo(m):
    if m["phase"] != "p_turn" or not m.get("can_tsumo"):
        raise ValueError("ツモ和了できません")
    t = m["drawn"][0]
    res = evaluate(m, 0, t, True)
    m["hands"][0].remove(t)
    _settle_win(m, 0, None, res, t)


def player_ron(m):
    if m["phase"] != "p_ron":
        raise ValueError("ロンできません")
    res = m.pop("ron_res")
    m.pop("claim_next", None)
    _settle_win(m, 0, m["last"]["who"], res, m["last"]["t"])


def player_skip(m):
    if m["phase"] != "p_ron":
        raise ValueError("見送る牌がありません")
    m["ron_res"] = None
    if m["riichi"][0]:
        m["skip_perm"] = True
    else:
        m["skip"] = True
    m["claim_from"] = m.pop("claim_next", m["n"])
    m["phase"] = "claims"


def tenpai_of(m, seat):
    return MJ.shanten(MJ.to_counts(m["hands"][seat])) == 0
