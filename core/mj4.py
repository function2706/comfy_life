"""4 人麻雀の進行 (雀魂の段位戦の決まりにそろえる. 残件 A29 / S23・S24). 牌・和了の形・役と符・打ち方は core/mahjong.py.

席は 0..n-1 (卓の席の並び = 手番の順. core/table.py). 0 があなた. ほかの席は AI (相手キャラ・常連・CPU) が打つ.
決まり (rules. 始める画面で選ぶ. DEFAULT_RULES):
  長さ: 東風戦 (東場) / 半荘 (東場・南場). 持ち点 25,000. 親が和了るか, 流局で親が聴牌なら連荘.
  赤ドラ (aka): なし / 3 枚 (各色 1) / 4 枚 (筒子 2). 喰いタン (kuitan). 西入 (west: 最後の局が終わって誰も 30,000 点に
  届かなければ延長 (東風戦は南入・半荘は西入). 延長は誰かが 30,000 点に届いた局で終わり, 延長の場の 4 局まで).
  ウマ (uma)・オカ (oka: 30,000 点返し. トップに 20). 和了りやめ (yame: オーラスで親がトップ・30,000 点以上なら連荘せず終わり).
  トビ (tobi: 誰かの持ち点が 0 未満で終わり).
鳴き: ポン・チー・大明槓・暗槓・加槓. ロンが先, 次にポン / 大明槓 (誰からでも), 最後にチー (上家からだけ).
  喰い替えはできない (鳴いた牌と, チーの筋の反対側). 槓は 4 回まで. 嶺上牌は王牌から引き, ツモ山の最後を 1 枚減らす.
  槓ドラ: 暗槓はすぐ, 大明槓・加槓は次の打牌でめくる. 加槓は槍槓でロンされうる (暗槓は国士無双だけ).
本場 300 点 (ツモは 100 点ずつ). リーチ 1,000 点 (宣言牌でロンされたら払わない). 供託は次に和了った人 (ダブロンは上家取り).
ロン: ダブロンあり. 三人がロンなら三家和で流局. あなたが見送ると, その巡目は (リーチ後はずっと) フリテン.
流局: 荒牌 (ノーテン罰符 3,000 点. 流し満貫があれば, それだけを満貫のツモで払い, 罰符はなし).
  途中流局: 九種九牌・四風連打・四家立直・四開槓・三家和 (連荘・本場 1 本). 四風連打・四家立直は 4 人のときだけ.
2 人麻雀 (games の kind mahjong) もこの進行を n = 2 で使う (チーは相手から. 点・本場・供託は局ごとに戻す).
役満の包: 大三元・大四喜・四槓子を確定させる鳴きをさせた人が払う (ツモは全額, ロンは振った人と半分ずつ).
状態は game["mj4"] (dict. JSON にそのまま保存できる形).
"""
import math
import random

from . import mahjong as MJ

START_POINTS = 25000
RIICHI_COST = 1000
NOTEN_TOTAL = 3000
TARGET = 30000                           # 返し点 (西入・和了りやめ・オカ)
WIND_JA = "東南西北"
LENGTH = {"tonpu": ("東風戦", 1), "hanchan": ("半荘", 2)}
UMA = {"none": (0, 0), "5-10": (5, 10), "10-20": (10, 20), "10-30": (10, 30), "20-30": (20, 30)}
DEFAULT_RULES = {"aka": 3, "kuitan": True, "west": True, "uma": "10-20", "oka": True, "yame": True, "tobi": True}
RULE_CHOICES = [
    ("aka", "赤ドラ", [(0, "なし"), (3, "3 枚"), (4, "4 枚（筒子 2）")]),
    ("kuitan", "喰いタン", [(True, "あり"), (False, "なし")]),
    ("west", "延長（西入・南入）", [(True, "あり"), (False, "なし")]),
    ("uma", "ウマ", [(k, "なし" if k == "none" else k) for k in UMA]),
    ("oka", "オカ（30,000 点返し）", [(True, "あり"), (False, "なし")]),
    ("yame", "和了りやめ", [(True, "あり"), (False, "なし")]),
    ("tobi", "トビ終了", [(True, "あり"), (False, "なし")]),
]


def norm_rules(r):
    """決まりを確かめて埋める (知らない値は既定)."""
    out = dict(DEFAULT_RULES)
    for key, _label, choices in RULE_CHOICES:
        if isinstance(r, dict) and key in r:
            v = r[key]
            ok = [c for c, _ in choices]
            if key == "aka":
                try:
                    v = int(v)
                except (TypeError, ValueError):
                    v = None
            elif isinstance(ok[0], bool):
                v = v in (True, "true", "1", 1)
            if v in ok:
                out[key] = v
    return out


def rule_label(rules):
    r = norm_rules(rules)
    parts = ["赤%s" % ("なし" if not r["aka"] else r["aka"]), "喰いタン" + ("あり" if r["kuitan"] else "なし")]
    if not r["west"]:
        parts.append("延長なし")
    parts.append("ウマ" + ("なし" if r["uma"] == "none" else r["uma"]))
    if not r["oka"]:
        parts.append("オカなし")
    if not r["yame"]:
        parts.append("和了りやめなし")
    if not r["tobi"]:
        parts.append("トビなし")
    return "・".join(parts)


# ---------------------------------------------------------------------- 点数
def _up100(x):
    return int(math.ceil(x / 100.0) * 100)


def base_points(han, yakuman=0, fu=30):
    return MJ.base_points(han, fu, int(yakuman))


def win_points(han, yakuman, dealer, tsumo, fu=30):
    """和了の点 (本場・供託を除く). ロン: {"ron": 点}. ツモ: 親から / 子から の払い {"dealer": 点, "child": 点} (親のツモは child だけ)."""
    b = base_points(han, yakuman, fu)
    if not tsumo:
        return {"ron": _up100(b * (6 if dealer else 4))}
    if dealer:
        return {"dealer": 0, "child": _up100(b * 2)}
    return {"dealer": _up100(b * 2), "child": _up100(b)}


def limit_name(han, yakuman, fu=30):
    return MJ.limit_name(han, int(yakuman), fu)


# ---------------------------------------------------------------------- 試合
def new_match(n=4, length="tonpu", rnd=random, rules=None):
    if length not in LENGTH:
        raise ValueError("東風戦か半荘を選んでください")
    first = rnd.randrange(n)
    return {"n": n, "length": length, "rules": norm_rules(rules), "wind": 0, "kyoku": 0, "first": first, "dealer": first,
            "honba": 0, "sticks": 0, "points": [START_POINTS] * n, "hand_no": 0, "phase": "deal", "result": None, "over": False}


def rules_of(m):
    return m.get("rules") or norm_rules(None)


def round_label(m):
    return "%s%d局" % (WIND_JA[m["wind"] % 4], m["kyoku"] + 1) + ("・%d本場" % m["honba"] if m["honba"] else "")


def seat_wind(m, seat):
    """席の風 (東 = 27). 親が東."""
    return 27 + (seat - m["dealer"]) % m["n"]


def make_wall(aka, rnd=random):
    wall = [t for t in range(34) for _ in range(4)]
    reds = {0: [], 3: [34, 35, 36], 4: [34, 35, 35, 36]}.get(int(aka), [34, 35, 36])
    for r in reds:
        wall[wall.index(MJ.AKA[r])] = r
    rnd.shuffle(wall)
    return wall


def deal(m, live_wall=70, rnd=random):
    """配牌. live_wall: 王牌と配牌を除いたツモ山の枚数 (4 人なら 70 が本来)."""
    n = m["n"]
    wall = make_wall(rules_of(m)["aka"], rnd)
    dead, live = wall[:14], wall[14:]
    hands = [sorted(live[13 * i:13 * (i + 1)], key=MJ.sort_key) for i in range(n)]
    m.update({"hand_no": m["hand_no"] + 1, "wall": live[13 * n:13 * n + live_wall], "rinshan": dead[0:4],
              "dora_pool": [dead[4], dead[6], dead[8], dead[10], dead[12]], "ura_pool": [dead[5], dead[7], dead[9], dead[11], dead[13]],
              "dora": [dead[4]], "ura": [dead[5]], "kans": [], "dora_pending": 0, "rinshan_draw": False,
              "hands": hands, "drawn": [None] * n, "melds": [[] for _ in range(n)], "river": [[] for _ in range(n)], "tsumogiri": [[] for _ in range(n)],
              "taken": [[] for _ in range(n)], "riichi": [False] * n, "riichi_at": [None] * n, "ippatsu": [False] * n,
              "double": [False] * n, "fresh": [True] * n, "calls_made": False, "riichi_pay": None, "pao": {},
              "turn": m["dealer"], "phase": "draw", "last": None, "result": None, "can_tsumo": False, "riichi_tiles": [],
              "ankan": [], "kakan": [], "kyuushu": False, "forbid": [], "call_opts": None, "claim": None,
              "skip": False, "skip_perm": False, "events": []})


def migrate(m, live_wall=70):
    """以前の版 (鳴きなし) で始めた途中の試合を, いまの形にする (一度だけ. 点・本場・供託はそのまま).
    局の途中なら同じ局を配り直す (種は局の状態から決めるので, 保存の前に何度呼ばれても同じ配牌). 局の終わりなら結果の形だけ."""
    if not m or not m.get("hands"):
        return False
    m.setdefault("rules", norm_rules(None))
    if m.get("melds") is not None:
        return False
    if m.get("phase") == "hand_end":
        r = m.get("result") or {}
        if "wins" not in r:
            r["wins"] = [dict(r, fu=30, melds=[], pao=None, pao_yaku="", pay={})] if r.get("winner") is not None else []
        n = m["n"]
        m.update({"melds": [[] for _ in range(n)], "taken": [[] for _ in range(n)], "riichi_at": m.get("riichi_at") or [None] * n})
        return True
    seed = "%s-%s-%s-%s" % (m.get("first"), m.get("hand_no"), m.get("points"), m.get("honba"))
    m["hand_no"] = max(0, m.get("hand_no", 1) - 1)          # 同じ局を配り直す (局の番号は進めない)
    deal(m, live_wall, random.Random(seed))
    return True


def ranks(m):
    """順位 (1 始まり. 同点は起家に近い方が上)."""
    n = m["n"]
    order = sorted(range(n), key=lambda s: (-m["points"][s], (s - m["first"]) % n))
    out = [0] * n
    for r, s in enumerate(order, 1):
        out[s] = r
    return out


def final_scores(m):
    """終わりの素点 + ウマ・オカ (千点単位. 小数 1 桁)."""
    r = rules_of(m)
    rk = ranks(m)
    lo, hi = UMA.get(r["uma"], (0, 0))
    uma = {1: hi, 2: lo, 3: -lo, 4: -hi} if m["n"] == 4 else {1: hi, 2: 0, 3: -hi}
    back = TARGET if r["oka"] else START_POINTS
    oka = (back - START_POINTS) * m["n"] / 1000.0
    out = []
    for s in range(m["n"]):
        v = (m["points"][s] - back) / 1000.0 + uma.get(rk[s], 0) + (oka if rk[s] == 1 else 0)
        out.append(round(v, 1))
    return out


# ---------------------------------------------------------------------- 判定
def kinds(tiles):
    return [MJ.kind(t) for t in tiles]


def visible(m, seat):
    vis = MJ.to_counts(m["hands"][seat])
    for r in m["river"]:
        for t in r:
            vis[MJ.kind(t)] += 1
    for s in range(m["n"]):
        for md in m["melds"][s]:
            for t in md["tiles"]:
                if t != md.get("called"):
                    vis[MJ.kind(t)] += 1
    for t in m["dora"]:
        vis[MJ.kind(t)] += 1
    return [min(4, v) for v in vis]


def menzen(m, seat):
    return all(md["type"] == "ankan" for md in m["melds"][seat])


def furiten(m, seat):
    if set(MJ.waits(list(m["hands"][seat]))) & set(kinds(m["river"][seat])):
        return True
    return seat == 0 and bool(m.get("skip") or m.get("skip_perm"))


def _ctx(m, seat, tsumo, chankan=False):
    r = rules_of(m)
    last = not m["wall"]
    ctx = {"kuitan": r["kuitan"], "double": m["double"][seat], "ippatsu": m["ippatsu"][seat], "chankan": chankan}
    if tsumo:
        ctx["rinshan"] = m["rinshan_draw"]
        ctx["haitei"] = last and not m["rinshan_draw"]
        if m["fresh"][seat] and not m["calls_made"]:
            ctx["tenhou" if seat == m["dealer"] else "chiihou"] = True
    else:
        ctx["houtei"] = last and not chankan
    return ctx


def evaluate(m, seat, win, tsumo, chankan=False):
    tiles = list(m["hands"][seat]) + ([] if tsumo else [win])
    if not MJ.is_agari(MJ.to_counts(tiles)):
        return None
    return MJ.evaluate(sorted(tiles, key=MJ.sort_key), win, tsumo, m["riichi"][seat], seat_wind(m, seat), 27 + m["wind"] % 4,
                       m["dora"], m["ura"], m["melds"][seat], _ctx(m, seat, tsumo, chankan))


def can_riichi(m, seat):
    return menzen(m, seat) and not m["riichi"][seat] and m["points"][seat] >= RIICHI_COST and len(m["wall"]) >= 4


def tenpai_of(m, seat):
    return MJ.shanten(MJ.to_counts(m["hands"][seat])) == 0


def _yaochu_kinds(hand):
    return len({MJ.kind(t) for t in hand if MJ.is_yaochu(MJ.kind(t))})


def _can_kan(m):
    return len(m["kans"]) < 4 and bool(m["wall"])


def ankan_options(m, seat):
    """暗槓できる種類. リーチ後は, ツモった牌で, 待ちが変わらないときだけ."""
    if not _can_kan(m):
        return []
    hand = m["hands"][seat]
    c = MJ.to_counts(hand)
    out = [k for k in range(34) if c[k] == 4]
    if m["riichi"][seat]:
        d = m["drawn"][seat]
        if d is None:
            return []
        before = list(hand)
        before.remove(d)
        w0 = MJ.waits(before)
        out = [k for k in out if k == MJ.kind(d) and MJ.waits([t for t in hand if MJ.kind(t) != k]) == w0 and w0]
    return out


def kakan_options(m, seat):
    if not _can_kan(m) or m["riichi"][seat]:
        return []
    have = set(kinds(m["hands"][seat]))
    return [MJ.kind(md["tiles"][0]) for md in m["melds"][seat] if md["type"] == "pon" and MJ.kind(md["tiles"][0]) in have]


def _forbid(kind_called, used):
    """喰い替えで切れない種類."""
    out = [kind_called]
    if len(used) == 2 and kind_called < 27:
        a, b = sorted(MJ.kind(t) for t in used)
        if b == a + 1:
            if kind_called == a - 1 and b % 9 < 8:
                out.append(b + 1)
            elif kind_called == b + 1 and a % 9 > 0:
                out.append(a - 1)
    return out


def _legal_after(hand, used, forbid):
    rest = list(hand)
    for t in used:
        rest.remove(t)
    return any(MJ.kind(t) not in forbid for t in rest)


def _variants(hand, k, n):
    """手の中の種類 k の牌から n 枚の選び方 (赤ドラの有無で分かれる)."""
    same = [t for t in hand if MJ.kind(t) == k]
    out = []
    for aka in (False, True):
        pick = sorted([t for t in same if t not in MJ.AKA])[:n] if not aka else \
            ([t for t in same if t in MJ.AKA][:1] + sorted([t for t in same if t not in MJ.AKA])[:n - 1])
        if len(pick) == n and (aka is False or any(t in MJ.AKA for t in pick)) and sorted(pick) not in [sorted(x) for x in out]:
            out.append(pick)
    return out


def call_options(m, seat, t, frm):
    """捨て牌 t (frm が切った) に seat が鳴ける形 {"pon": [[a, b]], "kan": [[a, b, c]], "chi": [[a, b]]}."""
    if m["riichi"][seat] or not m["wall"] or seat == frm:
        return {"pon": [], "kan": [], "chi": []}
    hand = m["hands"][seat]
    k = MJ.kind(t)
    c = MJ.to_counts(hand)
    pon = [p for p in _variants(hand, k, 2) if _legal_after(hand, p, _forbid(k, p))] if c[k] >= 2 else []
    kan = [[x for x in hand if MJ.kind(x) == k]] if c[k] >= 3 and len(m["kans"]) < 4 else []
    chi = []
    if seat == (frm + 1) % m["n"] and k < 27:
        for a, b in ((k - 2, k - 1), (k - 1, k + 1), (k + 1, k + 2)):
            if a < 0 or b > 26 or a // 9 != k // 9 or b // 9 != k // 9 or not c[a] or not c[b]:
                continue
            for x in _variants(hand, a, 1):
                for y in _variants(hand, b, 1):
                    used = x + y
                    if _legal_after(hand, used, _forbid(k, used)) and sorted(used) not in [sorted(u) for u in chi]:
                        chi.append(used)
    return {"pon": pon, "kan": kan, "chi": chi}


# ---------------------------------------------------------------------- 進行の部品
def _ev(m, **e):
    m["events"].append(e)


def _step(m, **e):
    # この手の直前の点・供託・本場・局・残り・ドラの数 (画面は, まだ見せていない手の前の値を出す. 和了・リーチ棒の精算が先に見えないように.
    # 12/05 ユーザー「点数も和了が発生するより前に更新されてる」)
    e["before"] = {"points": list(m["points"]), "sticks": m["sticks"], "honba": m["honba"], "round": round_label(m),
                   "wall": len(m["wall"]), "dora": len(m["dora"])}
    m.setdefault("steps", []).append(e)


def begin_steps(m):
    """操作 1 回ぶんの順 (捨て牌・鳴き. 画面が一人ずつ見せる) を始める. step_id は画面が見せ終えたかの目印."""
    m["steps"] = []
    m["step_id"] = m.get("step_id", 0) + 1


def _reveal_dora(m):
    k = len(m["dora"])
    if k < len(m["dora_pool"]):
        m["dora"].append(m["dora_pool"][k])
        m["ura"].append(m["ura_pool"][k])


def _discard(m, seat, t, riichi=False, auto=False):
    if m["riichi"][seat]:
        m["ippatsu"][seat] = False                 # 一発は宣言の次の自分の打牌まで
    giri = m["drawn"][seat] is not None and t == m["drawn"][seat]      # ツモ切り (手出しと見分ける. 画面は暗く出す)
    m["hands"][seat].remove(t)
    m["hands"][seat].sort(key=MJ.sort_key)
    m["drawn"][seat] = None
    m["river"][seat].append(t)
    if giri:
        m.setdefault("tsumogiri", [[] for _ in range(m["n"])])[seat].append(len(m["river"][seat]) - 1)
    m["last"] = {"who": seat, "t": t}
    m["forbid"] = []
    m["rinshan_draw"] = False
    while m["dora_pending"]:
        m["dora_pending"] -= 1
        _reveal_dora(m)
    if riichi:
        m["riichi"][seat] = True
        m["riichi_at"][seat] = len(m["river"][seat]) - 1
        m["ippatsu"][seat] = True
        m["double"][seat] = m["fresh"][seat] and not m["calls_made"]
        m["riichi_pay"] = seat                    # 払うのは, この牌が通ってから
        _ev(m, type="riichi", seat=seat)
    m["fresh"][seat] = False
    if auto:                                      # リーチ後の自動ツモ切り (画面はツモ牌を手に見せてから切る)
        _step(m, s=seat, t=t, r=False, auto=True)
    else:
        _step(m, s=seat, t=t, r=bool(riichi))
    m["phase"] = "claims"
    m["claim"] = {"stage": "ron"}


def _interrupt(m):
    """鳴き・槓: 一発と第一ツモ (天和・地和・ダブル立直・九種九牌) が消える."""
    m["calls_made"] = True
    m["ippatsu"] = [False] * m["n"]
    m["fresh"] = [False] * m["n"]


def _check_pao(m, seat, frm, typ):
    trips = [MJ.kind(md["tiles"][0]) for md in m["melds"][seat] if md["type"] != "chi"]
    if typ == "minkan" and sum(1 for md in m["melds"][seat] if md["type"] in ("minkan", "ankan", "kakan")) == 4:
        m["pao"][str(seat)] = [frm, "四槓子"]
    if len([t for t in trips if t >= 31]) == 3:
        m["pao"][str(seat)] = [frm, "大三元"]
    if len([t for t in trips if 27 <= t <= 30]) == 4:
        m["pao"][str(seat)] = [frm, "大四喜"]


def _do_call(m, seat, typ, used):
    frm, t = m["last"]["who"], m["last"]["t"]
    for x in used:
        m["hands"][seat].remove(x)
    tiles = sorted(list(used) + [t], key=MJ.sort_key)
    m["melds"][seat].append({"type": typ, "tiles": tiles, "from": frm, "called": t})
    m["taken"][frm].append(len(m["river"][frm]) - 1)
    _interrupt(m)
    _step(m, s=seat, call=typ, frm=frm, ti=len(m["river"][frm]) - 1)
    _ev(m, type="call", seat=seat, call=typ)
    if typ != "chi":
        _check_pao(m, seat, frm, typ)
    m["turn"] = seat
    if typ == "minkan":
        m["kans"].append(seat)
        m["wall"].pop()
        m["dora_pending"] += 1
        m["rinshan_draw"] = True
        m["phase"] = "draw"
    else:
        m["forbid"] = _forbid(MJ.kind(t), used)
        m["phase"] = "call_discard"


def _do_kan(m, seat, typ, k):
    """暗槓 / 加槓. 加槓は槍槓の確かめへ (claim の stage chankan)."""
    hand = m["hands"][seat]
    if typ == "ankan":
        tiles = [t for t in hand if MJ.kind(t) == k]
        for t in tiles:
            hand.remove(t)
        m["melds"][seat].append({"type": "ankan", "tiles": sorted(tiles, key=MJ.sort_key), "from": None, "called": None})
        _reveal_dora(m)
    else:
        t = next(x for x in hand if MJ.kind(x) == k)
        hand.remove(t)
        md = next(md for md in m["melds"][seat] if md["type"] == "pon" and MJ.kind(md["tiles"][0]) == k)
        md["type"] = "kakan"
        md["added"] = t
        md["tiles"] = sorted(md["tiles"] + [t], key=MJ.sort_key)
        m["dora_pending"] += 1
    m["drawn"][seat] = None
    m["kans"].append(seat)
    m["wall"].pop()
    _interrupt(m)
    _step(m, s=seat, call=typ, k=k)
    _ev(m, type="call", seat=seat, call=typ)
    m["turn"] = seat
    m["rinshan_draw"] = True
    m["last"] = {"who": seat, "t": t if typ == "kakan" else k, "kan": typ}
    m["phase"] = "claims"
    m["claim"] = {"stage": "chankan", "kan": typ, "k": k}


# ---------------------------------------------------------------------- 精算
def _win_entry(m, seat, frm, res, win):
    pay = win_points(res["han"], res["yakuman"], seat == m["dealer"], frm is None, res["fu"])
    hand = sorted(m["hands"][seat] + [win], key=MJ.sort_key)          # 和了牌は手から抜いてある (ツモ) / まだ入っていない (ロン)
    pao = m["pao"].get(str(seat))
    pao_on = pao if pao and any(n.startswith(pao[1]) for n, _ in res["yaku"]) else None
    return {"winner": seat, "from": frm, "how": "ツモ" if frm is None else "ロン", "yaku": res["yaku"], "han": res["han"],
            "fu": res["fu"], "yakuman": res["yakuman"], "limit": limit_name(res["han"], res["yakuman"], res["fu"]),
            "win_tile": win, "hand": hand, "melds": [dict(md) for md in m["melds"][seat]], "pay": pay,
            "pao": pao_on[0] if pao_on else None, "pao_yaku": pao_on[1] if pao_on else ""}


def _settle(m, wins):
    """和了の精算 (ダブロン・包・本場・供託). wins: [_win_entry]. 上家取り = 並びの最初."""
    n, dealer = m["n"], m["dealer"]
    for w in wins:                                   # 画面がその人の所に「ロン」「ツモ」の吹き出しを出す
        _step(m, s=w["winner"], win="tsumo" if w["from"] is None else "ron")
    moved = [0] * n
    for i, w in enumerate(wins):
        seat, frm, pay = w["winner"], w["from"], w["pay"]
        honba = m["honba"] if i == 0 else 0
        if frm is None:                              # ツモ
            total = 0
            for s in range(n):
                if s == seat:
                    continue
                x = (pay["child"] if seat == dealer or s != dealer else pay["dealer"]) + 100 * honba
                total += x
                if w["pao"] is None:
                    moved[s] -= x
            if w["pao"] is not None:
                moved[w["pao"]] -= total
            moved[seat] += total
        else:
            x = pay["ron"] + 300 * honba
            if w["pao"] is not None and w["pao"] != frm:
                half = _up100(pay["ron"] / 2.0)
                moved[w["pao"]] -= half
                moved[frm] -= x - half
            else:
                moved[frm] -= x
            moved[seat] += x
        w["points"] = 0
    first = wins[0]["winner"]
    moved[first] += RIICHI_COST * m["sticks"]
    m["sticks"] = 0
    for w in wins:
        w["points"] = moved[w["winner"]]
    for s in range(n):
        m["points"][s] += moved[s]
    head = dict(wins[0])
    head.update({"wins": wins, "moved": moved, "label": round_label(m), "how": wins[0]["how"]})
    m["phase"] = "hand_end"
    m["result"] = head
    renchan = any(w["winner"] == dealer for w in wins)
    _next_hand(m, renchan, reset_honba=not renchan)
    _ev(m, type="win", seat=first, frm=wins[0]["from"])


def _abort(m, reason):
    """途中流局: 点は動かない. 連荘・本場 1 本."""
    n = m["n"]
    if m["riichi_pay"] is not None:
        _pay_riichi(m)
    m["phase"] = "hand_end"
    m["result"] = {"winner": None, "how": "途中流局", "reason": reason, "yaku": [], "han": 0, "moved": [0] * n,
                   "tenpai": [tenpai_of(m, s) for s in range(n)], "label": round_label(m), "wins": []}
    _next_hand(m, True, reset_honba=False)
    _ev(m, type="ryuukyoku")


def _pay_riichi(m):
    s = m["riichi_pay"]
    m["riichi_pay"] = None
    if s is not None:
        m["points"][s] -= RIICHI_COST
        m["sticks"] += 1


def _ryuukyoku(m):
    n = m["n"]
    tenpai = [tenpai_of(m, s) for s in range(n)]
    moved = [0] * n
    nagashi = [s for s in range(n) if m["river"][s] and not m["taken"][s]
               and all(MJ.is_yaochu(MJ.kind(t)) for t in m["river"][s])]
    if nagashi:
        for s in nagashi:
            for o in range(n):
                if o == s:
                    continue
                x = 4000 if (s == m["dealer"] or o == m["dealer"]) else 2000
                moved[o] -= x
                moved[s] += x
    else:
        k = sum(tenpai)
        if 0 < k < n:
            for s in range(n):
                moved[s] = NOTEN_TOTAL // k if tenpai[s] else -NOTEN_TOTAL // (n - k)
    for s in range(n):
        m["points"][s] += moved[s]
    m["phase"] = "hand_end"
    m["result"] = {"winner": None, "how": "流局", "yaku": [], "han": 0, "tenpai": tenpai, "moved": moved,
                   "nagashi": nagashi, "reason": "流し満貫" if nagashi else "", "label": round_label(m), "wins": []}
    _next_hand(m, tenpai[m["dealer"]], reset_honba=False)
    _ev(m, type="ryuukyoku")


def _next_hand(m, renchan, reset_honba):
    """次の局を決める (配るのは次の局へ進めたとき). 終わりなら m["over"]."""
    r = rules_of(m)
    n = m["n"]
    winds = LENGTH[m["length"]][1]
    nxt = {"wind": m["wind"], "kyoku": m["kyoku"], "dealer": m["dealer"], "honba": 0 if reset_honba else m["honba"] + 1}
    if not renchan:
        nxt["dealer"] = (m["dealer"] + 1) % n
        nxt["kyoku"] += 1
        if nxt["kyoku"] >= n:
            nxt["kyoku"] = 0
            nxt["wind"] += 1
    m["next"] = nxt
    pts = m["points"]
    top_ok = max(pts) >= TARGET
    dealer_top = ranks(m)[m["dealer"]] == 1 and pts[m["dealer"]] >= TARGET
    extra = m["wind"] >= winds                     # 延長 (西入・南入) の途中
    all_last = m["wind"] == winds - 1 and m["kyoku"] == n - 1
    over = False
    if r["tobi"] and min(pts) < 0:
        over = True
    elif renchan:
        if (all_last or extra) and r["yame"] and dealer_top:
            over = True                            # 和了りやめ (聴牌やめ)
    elif nxt["wind"] >= winds:
        if extra:
            over = top_ok or nxt["wind"] > winds
        else:
            over = top_ok or not r["west"]
    m["over"] = over


def start_hand(m, live_wall=70, rnd=random):
    """次の局を配る (最初の局も)."""
    nx = m.pop("next", None)
    if nx:
        m.update(nx)
    deal(m, live_wall, rnd)


# ---------------------------------------------------------------------- AI
def _yakuhai(m, seat, k):
    return k >= 31 or k == seat_wind(m, seat) or k == 27 + m["wind"] % 4


def _best_after(hand, forbid=()):
    c = MJ.to_counts(hand)
    best = 9
    for k in {MJ.kind(t) for t in hand} - set(forbid):
        c[k] -= 1
        best = min(best, MJ.shanten(c))
        c[k] += 1
    return best


def _ai_call(m, seat, t, opts, ai):
    """AI が鳴くか → ("pon" / "chi" / "minkan", 使う牌) か None. 役の道 (役牌・喰いタン・染め) があり, 手が進むときだけ."""
    if m["riichi"][seat]:
        return None
    hand = m["hands"][seat]
    k = MJ.kind(t)
    sh0 = MJ.shanten(MJ.to_counts(hand))
    r = rules_of(m)
    melds_k = [MJ.kind(x) for md in m["melds"][seat] for x in md["tiles"]]
    has_yh = any(md["type"] != "chi" and _yakuhai(m, seat, MJ.kind(md["tiles"][0])) for md in m["melds"][seat])
    rate = float(ai.get("call", 0.5))

    def path(used, typ):
        rest = list(hand)
        for x in used:
            rest.remove(x)
        if typ != "chi" and _yakuhai(m, seat, k):
            return True
        if has_yh:
            return True
        all_m = melds_k + [k] + [MJ.kind(x) for x in used]
        if r["kuitan"] and not any(MJ.is_yaochu(x) for x in all_m) and sum(1 for x in rest if MJ.is_yaochu(MJ.kind(x))) <= 2:
            return True
        suits = {x // 9 for x in all_m if x < 27}
        if len(suits) == 1:
            s0 = next(iter(suits))
            if sum(1 for x in rest if MJ.kind(x) >= 27 or MJ.kind(x) // 9 == s0) >= len(rest) - 2:
                return True
        return False

    for typ in ("pon", "chi"):
        for used in opts[typ]:
            rest = list(hand)
            for x in used:
                rest.remove(x)
            if _best_after(rest, _forbid(k, used)) < sh0 and path(used, typ) and random.random() < rate:
                return typ, used
    for used in opts["kan"]:
        if _yakuhai(m, seat, k) and random.random() < rate * 0.5:
            return "minkan", used
    return None


def _ai_discard(m, seat, ai):
    """AI の打牌. リーチ者がいれば, 押しの強さしだいで現物へ降りる."""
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
    return MJ.choose_discard(hand, visible(m, seat), fold, safe, ai["err"], forbid=m.get("forbid") or ())


def _ai_turn(m, seat, ai):
    """AI のツモのあと: ツモ和了・九種九牌・槓・打牌 (とリーチ)."""
    t = m["drawn"][seat]
    res = evaluate(m, seat, t, True) if t is not None else None
    if res:
        m["hands"][seat].remove(t)
        _settle(m, [_win_entry(m, seat, None, res, t)])
        return
    if m["fresh"][seat] and not m["calls_made"] and _yaochu_kinds(m["hands"][seat]) >= 9 and \
            _yaochu_kinds(m["hands"][seat]) < 11:
        _abort(m, "九種九牌")
        return
    if t is not None:
        for k in ankan_options(m, seat):
            sh0 = _best_after(m["hands"][seat])
            rest = [x for x in m["hands"][seat] if MJ.kind(x) != k]
            if (m["riichi"][seat] or _best_after(rest) <= sh0) and random.random() < 0.8:
                _do_kan(m, seat, "ankan", k)
                return
        for k in kakan_options(m, seat):
            if k == MJ.kind(t):
                _do_kan(m, seat, "kakan", k)
                return
    d = _ai_discard(m, seat, ai)
    riichi = False
    if can_riichi(m, seat) and m["drawn"][seat] is not None:
        rest = list(m["hands"][seat])
        rest.remove(d)
        riichi = MJ.shanten(MJ.to_counts(rest)) == 0 and random.random() < ai["riichi"]
    _discard(m, seat, d, riichi)


# ---------------------------------------------------------------------- 進行
def _player_turn_opts(m):
    t = m["drawn"][0]
    res = evaluate(m, 0, t, True) if t is not None else None
    m["can_tsumo"] = bool(res)
    m["riichi_tiles"] = MJ.riichi_discards(m["hands"][0]) if (can_riichi(m, 0) and t is not None) else []
    m["ankan"] = ankan_options(m, 0) if t is not None else []
    m["kakan"] = kakan_options(m, 0) if t is not None else []
    m["kyuushu"] = t is not None and m["fresh"][0] and not m["calls_made"] and _yaochu_kinds(m["hands"][0]) >= 9


def _claims(m, ai_of):
    """捨て牌 (加槓・暗槓) への割り込み. あなたが選ぶところなら p_call にして返す."""
    n = m["n"]
    frm, t = m["last"]["who"], m["last"]["t"]
    cl = m["claim"] or {"stage": "ron"}
    order = [(frm + k) % n for k in range(1, n)]
    if cl["stage"] in ("ron", "chankan"):
        chankan = cl["stage"] == "chankan"
        rons = []
        for s in order:
            if s in cl.get("passed", []):
                continue
            if chankan and cl["kan"] == "ankan":
                if not MJ.is_kokushi(MJ.to_counts(m["hands"][s] + [cl["k"]])):
                    continue
            res = evaluate(m, s, t if not chankan or cl["kan"] == "kakan" else cl["k"], False, chankan=chankan)
            if res and not furiten(m, s):
                rons.append((s, res))
        if any(s == 0 for s, _ in rons) and not cl.get("asked"):
            cl["asked"] = True
            m["claim"] = cl
            m["call_opts"] = {"ron": True, "chankan": chankan, "pon": [], "kan": [], "chi": []}
            m["phase"] = "p_call"
            return "ask"
        if cl.get("player_ron") is False:
            rons = [(s, r) for s, r in rons if s != 0]
        if len(rons) >= 3:
            _abort(m, "三家和")
            return "end"
        if rons:
            win = t if not chankan or cl["kan"] == "kakan" else cl["k"]
            _settle(m, [_win_entry(m, s, frm, r, win) for s, r in rons])
            return "end"
        if m["riichi_pay"] is not None:
            _pay_riichi(m)
        if chankan:                                    # 槓が通った: 嶺上牌を引く
            m["phase"] = "draw"
            m["claim"] = None
            return "go"
        # 途中流局 (この打牌が通ったとき)
        if n == 4 and all(len(r) == 1 for r in m["river"]) and not m["calls_made"]:
            ks = {MJ.kind(r[0]) for r in m["river"]}
            if len(ks) == 1 and 27 <= next(iter(ks)) <= 30:
                _abort(m, "四風連打")
                return "end"
        if n == 4 and all(m["riichi"]):
            _abort(m, "四家立直")
            return "end"
        if len(m["kans"]) == 4 and len(set(m["kans"])) > 1:
            _abort(m, "四開槓")
            return "end"
        if not m["wall"]:
            _ryuukyoku(m)
            return "end"
        cl = {"stage": "pon"}
    if cl["stage"] == "pon":
        for s in ([] if cl.get("asked_call") else order):         # あなたに聞いたあとは, AI のくじを引き直さない
            if s == 0:
                continue
            opts = call_options(m, s, t, frm)
            opts["chi"] = []
            got = _ai_call(m, s, t, opts, ai_of(s)) if (opts["pon"] or opts["kan"]) else None
            if got:
                _do_call(m, s, got[0], got[1])
                m["claim"] = None
                return "go"
        mine = call_options(m, 0, t, frm)
        if (mine["pon"] or mine["kan"] or mine["chi"]) and not cl.get("asked_call"):
            m["claim"] = {"stage": "pon", "asked_call": True}
            m["call_opts"] = dict(mine, ron=False, chankan=False)
            m["phase"] = "p_call"
            return "ask"
        cl = {"stage": "chi"}
    if cl["stage"] == "chi":
        s = (frm + 1) % n
        if s != 0:
            opts = call_options(m, s, t, frm)
            opts["pon"], opts["kan"] = [], []
            got = _ai_call(m, s, t, opts, ai_of(s)) if opts["chi"] else None
            if got:
                _do_call(m, s, got[0], got[1])
                m["claim"] = None
                return "go"
    m["claim"] = None
    m["turn"] = (frm + 1) % n
    m["phase"] = "draw"
    return "go"


def run(m, ai_of):
    """あなたの番か, あなたが鳴き・ロンを選べるところか, 局の終わりまで進める. ai_of(seat) → {err, attack, riichi, call}."""
    while m["phase"] not in ("hand_end", "p_turn", "p_call"):
        if m["phase"] == "draw":
            seat = m["turn"]
            if m["rinshan_draw"]:
                t = m["rinshan"].pop(0)
            elif not m["wall"]:
                _ryuukyoku(m)
                return
            else:
                t = m["wall"].pop(0)
            m["hands"][seat].append(t)
            m["drawn"][seat] = t
            if seat == 0:
                _player_turn_opts(m)
                if m["riichi"][0] and not m["can_tsumo"] and not m["ankan"]:     # リーチ後は和了れない牌をツモ切り
                    _discard(m, 0, t, auto=True)
                    continue
                m["phase"] = "p_turn"
                return
            _ai_turn(m, seat, ai_of(seat))
        elif m["phase"] == "call_discard":
            seat = m["turn"]
            if seat == 0:
                m["can_tsumo"], m["riichi_tiles"], m["ankan"], m["kakan"], m["kyuushu"] = False, [], [], [], False
                m["phase"] = "p_turn"
                return
            _discard(m, seat, _ai_discard(m, seat, ai_of(seat)))
        elif m["phase"] == "claims":
            if _claims(m, ai_of) == "ask":
                return


# ---------------------------------------------------------------------- あなたの操作
def player_discard(m, t, riichi=False):
    if m["phase"] != "p_turn":
        raise ValueError("今は打牌できません")
    if t not in m["hands"][0]:
        raise ValueError("その牌は手牌にありません")
    if m["riichi"][0] and t != m["drawn"][0]:
        raise ValueError("リーチ後はツモ切りしかできません")
    if MJ.kind(t) in (m.get("forbid") or []):
        raise ValueError("鳴いた牌と同じ牌（喰い替え）は切れません")
    if riichi and t not in m["riichi_tiles"]:
        raise ValueError("その牌を切ってもテンパイになりません")
    if not m["riichi"][0]:
        m["skip"] = False                         # 見送りのフリテンは, 自分が切るまで
    m["can_tsumo"], m["riichi_tiles"], m["ankan"], m["kakan"], m["kyuushu"] = False, [], [], [], False
    _discard(m, 0, t, riichi)


def player_tsumo(m):
    if m["phase"] != "p_turn" or not m.get("can_tsumo"):
        raise ValueError("ツモ和了できません")
    t = m["drawn"][0]
    res = evaluate(m, 0, t, True)
    m["hands"][0].remove(t)
    _settle(m, [_win_entry(m, 0, None, res, t)])


def player_kan(m, typ, k):
    if m["phase"] != "p_turn":
        raise ValueError("今は槓できません")
    k = int(k)
    if typ == "ankan" and k in (m.get("ankan") or []):
        pass
    elif typ == "kakan" and k in (m.get("kakan") or []):
        pass
    else:
        raise ValueError("その槓はできません")
    m["can_tsumo"], m["riichi_tiles"], m["ankan"], m["kakan"], m["kyuushu"] = False, [], [], [], False
    _do_kan(m, 0, typ, k)


def player_kyuushu(m):
    if m["phase"] != "p_turn" or not m.get("kyuushu"):
        raise ValueError("九種九牌ではありません")
    _abort(m, "九種九牌")


def player_ron(m):
    if m["phase"] != "p_call" or not (m.get("call_opts") or {}).get("ron"):
        raise ValueError("ロンできません")
    m["claim"]["player_ron"] = True
    m["call_opts"] = None
    m["phase"] = "claims"


def player_call(m, typ, idx=0):
    """ポン / チー / 大明槓 (idx: 選び方の番号)."""
    opts = m.get("call_opts") or {}
    key = "kan" if typ == "minkan" else typ
    if m["phase"] != "p_call" or not opts.get(key):
        raise ValueError("鳴けません")
    try:
        used = opts[key][int(idx)]
    except (IndexError, ValueError, TypeError):
        raise ValueError("鳴き方を選んでください")
    m["call_opts"] = None
    _do_call(m, 0, "minkan" if key == "kan" else typ, used)


def player_skip(m):
    """見送り (ロン・鳴きとも). ロンを見送ると, その巡目 (リーチ後はずっと) フリテン."""
    if m["phase"] != "p_call":
        raise ValueError("見送るものがありません")
    opts = m.get("call_opts") or {}
    if opts.get("ron"):
        if m["riichi"][0]:
            m["skip_perm"] = True
        else:
            m["skip"] = True
        m["claim"]["player_ron"] = False
    m["call_opts"] = None
    m["phase"] = "claims"
