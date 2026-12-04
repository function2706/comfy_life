"""大富豪の進行 (3〜4 人. 残件 A30 / S25). カードは core/cards.py の文字列 (ランク + スート, ジョーカーは "XJ").

席は 0..n-1 (卓の席の並び = 手番の順. core/table.py). 0 があなた. ほかの席は AI (相手キャラ・CPU) が出す.
強さ: 3 < 4 < … < K < A < 2 < ジョーカー. 革命 / 11 バックのあいだは数の強さが逆になる (ジョーカー 1 枚はいつでも一番強い).
出し方: 1 枚・同じ数の 2〜5 枚 (ジョーカーはどの数にもなる)・階段 (同じスートの 3 枚以上の連番. ジョーカーで穴を埋められる).
  場と同じ出し方・同じ枚数で, より強いものだけ出せる. 出せない / 出さないならパス (パスしても次の番には出せる).
  ほかの全員がパスしたら場が流れ, 最後に出した人から (その人が上がっていれば次の人から). 場が空のときはパスできない.
決まり (rules. 始める画面で選ぶ. DEFAULT_RULES):
  ジョーカー (jokers): 0 / 1 / 2 枚. 階段 (kaidan). 革命 (kakumei: 同じ数 4 枚以上で強さが逆に. もう一度で戻る).
  8 切り (yagiri: 8 を含む出し方で場が流れ, 出した人から). 11 バック (jback: J を含む出し方で, 場が流れるまで強さが逆に).
  縛り (shibari: 続けて同じスートの組で出たら, 場が流れるまでそのスートだけ). スペ 3 返し (spe3: ジョーカー 1 枚に ♠3 で勝てて, 場が流れる).
  都落ち (miyako: 前の局の大富豪が 1 番に上がれなかったら, その場で大貧民). 反則上がり (hansoku: ジョーカー・一番強い数 (2. 革命中は 3)・
  8 (8 切りありのとき)・スペ 3 返しで上がると, 最下位).
局と交換: 局数 (rounds) をやる. 2 局目からは, 前の局の大貧民 → 大富豪へ一番強い 2 枚, 大富豪は好きな 2 枚を返す (4 人なら貧民 ↔ 富豪で 1 枚).
  1 局目は ♦3 を持つ人から, 2 局目からは前の大貧民から出す. 局の点は「n − 順位」(4 人: 3・2・1・0). 全部の局の点の合計で順位を決める
  (同点は最後の局の順位で).
状態は game["dfg"] (dict. JSON にそのまま保存できる形).
"""
import itertools
import random

from . import cards as CD

ORDER = "3456789TJQKA2"            # 数の強さの順 (0 = 3 … 12 = 2). ジョーカーは 13
JOKER = CD.JOKER
JV = 13
TITLES = {3: ("大富豪", "平民", "大貧民"), 4: ("大富豪", "富豪", "貧民", "大貧民")}
ROUNDS = {1: "1 局", 3: "3 局", 5: "5 局"}
DEFAULT_RULES = {"jokers": 1, "kaidan": True, "kakumei": True, "yagiri": True, "jback": True, "shibari": True,
                 "spe3": True, "miyako": True, "hansoku": True}
RULE_CHOICES = [
    ("jokers", "ジョーカー", [(0, "なし"), (1, "1 枚"), (2, "2 枚")]),
    ("kaidan", "階段", [(True, "あり"), (False, "なし")]),
    ("kakumei", "革命", [(True, "あり"), (False, "なし")]),
    ("yagiri", "8 切り", [(True, "あり"), (False, "なし")]),
    ("jback", "11 バック", [(True, "あり"), (False, "なし")]),
    ("shibari", "縛り", [(True, "あり"), (False, "なし")]),
    ("spe3", "スペ 3 返し", [(True, "あり"), (False, "なし")]),
    ("miyako", "都落ち", [(True, "あり"), (False, "なし")]),
    ("hansoku", "反則上がり", [(True, "あり"), (False, "なし")]),
]
SUIT_JA = {"S": "♠", "H": "♥", "D": "♦", "C": "♣"}


def norm_rules(r):
    """決まりを確かめて埋める (知らない値は既定)."""
    out = dict(DEFAULT_RULES)
    for key, _label, choices in RULE_CHOICES:
        if isinstance(r, dict) and key in r:
            v = r[key]
            ok = [c for c, _ in choices]
            if key == "jokers":
                try:
                    v = int(v)
                except (TypeError, ValueError):
                    v = None
            else:
                v = v in (True, "true", "1", 1)
            if v in ok:
                out[key] = v
    return out


def rule_label(rules):
    r = norm_rules(rules)
    parts = ["ジョーカー%s" % ("なし" if not r["jokers"] else "%d 枚" % r["jokers"])]
    for key, label, _c in RULE_CHOICES[1:]:
        if not r[key]:
            parts.append(label + "なし")
    return "・".join(parts)


def norm_rounds(x):
    try:
        x = int(x)
    except (TypeError, ValueError):
        return 3
    return x if x in ROUNDS else 3


# ---------------------------------------------------------------------- カード
def val(c):
    return JV if c == JOKER else ORDER.index(c[0])


def sort_key(c):
    return (val(c), "SHDC".index(c[1]) if c != JOKER else 0)


def card_label(c):
    if c == JOKER:
        return "ジョーカー"
    return SUIT_JA[c[1]] + ("10" if c[0] == "T" else c[0])


def cards_label(cs):
    return " ".join(card_label(c) for c in sorted(cs, key=sort_key))


def reversed_now(m):
    """いま数の強さが逆か (革命 と 11 バックの重なり)."""
    return bool(m.get("rev")) != bool(m.get("jback"))


def stronger(a, b, rev):
    return a < b if rev else a > b


# ---------------------------------------------------------------------- 出し方の読み取り
def readings(cards, rules):
    """出す札 → 出し方の読み方の並び (ジョーカーの置き方で複数ありうる). 出し方にならなければ空.
    読み方: {type: single / group / stairs, count, lo, hi (数の強さ. ジョーカーだけなら 13), suits (ジョーカー以外のスート),
             jokers, has8, hasJ}."""
    cards = list(cards)
    k = len(cards)
    if k == 0:
        return []
    nat = [c for c in cards if c != JOKER]
    j = k - len(nat)
    base = {"count": k, "suits": sorted(c[1] for c in nat), "jokers": j,
            "has8": any(c[0] == "8" for c in nat), "hasJ": any(c[0] == "J" for c in nat)}
    if k == 1:
        v = val(cards[0])
        return [dict(base, type="single", lo=v, hi=v)]
    out = []
    vals = {val(c) for c in nat}
    if len(vals) <= 1:
        v = vals.pop() if vals else JV
        out.append(dict(base, type="group", lo=v, hi=v))
    if rules.get("kaidan") and k >= 3 and nat and len({c[1] for c in nat}) == 1:
        vs = sorted(val(c) for c in nat)
        if len(set(vs)) == len(vs):
            gaps = vs[-1] - vs[0] + 1 - len(vs)
            if gaps <= j:
                extra = j - gaps
                for e in range(extra + 1):           # 余ったジョーカーを下に e 枚, 上に残り
                    lo = vs[0] - e
                    hi = lo + k - 1
                    if lo >= 0 and hi <= 12:
                        out.append(dict(base, type="stairs", lo=lo, hi=hi))
    return out


def _suits_fit(rd, lock):
    """縛りのスートに合うか (ジョーカーはどのスートにもなる)."""
    need = list(lock)
    for s in rd["suits"]:
        if s in need:
            need.remove(s)
        else:
            return False
    return True


def beats(m, rd):
    """読み方 rd を, いまの場に出せるか."""
    f = m.get("field")
    if not f:
        return True
    if rd["type"] != f["type"] or rd["count"] != f["count"]:
        return False
    if m.get("lock") and not _suits_fit(rd, m["lock"]):
        return False
    rev = reversed_now(m)
    if rd["type"] == "stairs":
        return rd["lo"] > f["hi"] if not rev else rd["hi"] < f["lo"]
    if f["lo"] == JV:                       # ジョーカー 1 枚 / ジョーカーだけの組: スペ 3 返しだけ
        return bool(m["rules"].get("spe3") and rd["type"] == "single" and f["type"] == "single"
                    and rd["count"] == 1 and rd["suits"] == ["S"] and rd["lo"] == 0 and rd["jokers"] == 0)
    if rd["lo"] == JV:
        return True
    return stronger(rd["lo"], f["lo"], rev)


def legal(m, cards):
    """出せるなら, 出す読み方 (いちばん強い読み方). 出せなければ None."""
    rs = [rd for rd in readings(cards, m["rules"]) if beats(m, rd)]
    if not rs:
        return None
    rev = reversed_now(m)
    return max(rs, key=lambda rd: (-rd["hi"] if rev else rd["lo"]))


def is_spe3(m, rd):
    f = m.get("field")
    return bool(f and f["lo"] == JV and f["type"] == "single" and rd["type"] == "single" and rd["lo"] == 0)


def foul(m, cards, rd):
    """反則上がりになる出し方か (これで手札が無くなるとき)."""
    r = m["rules"]
    if not r.get("hansoku"):
        return False
    if JOKER in cards:
        return True
    top = "3" if m.get("rev") else "2"
    if any(c[0] == top for c in cards if c != JOKER):
        return True
    if r.get("yagiri") and rd["has8"]:
        return True
    return bool(r.get("spe3") and is_spe3(m, rd))


# ---------------------------------------------------------------------- 候補 (AI と画面の「出せる札」)
def candidates(hand, rules):
    """手札から作れる出し方を全部 (重複なし)."""
    hand = list(hand)
    nat = [c for c in hand if c != JOKER]
    j = len(hand) - len(nat)
    out = set()
    for c in hand:
        out.add((c,))
    by = {}
    for c in nat:
        by.setdefault(c[0], []).append(c)
    for r, cs in by.items():
        for size in range(1, len(cs) + 1):
            for comb in itertools.combinations(sorted(cs), size):
                for jj in range(0, j + 1):
                    if size + jj >= 2:
                        out.add(tuple(sorted(comb)) + (JOKER,) * jj)
    if j >= 2:
        out.add((JOKER, JOKER))
    if rules.get("kaidan"):
        for s in "SHDC":
            have = {ORDER.index(c[0]): c for c in nat if c[1] == s}
            for lo in range(13):
                for ln in range(3, 14 - lo):
                    win = range(lo, lo + ln)
                    miss = sum(1 for v in win if v not in have)
                    if miss > j:
                        continue
                    if miss == ln:
                        continue
                    out.add(tuple(have[v] for v in win if v in have) + (JOKER,) * miss)
    return [list(x) for x in out]


def plays(m, seat):
    """席 seat がいま出せる出し方 [(札, 読み方)]."""
    res = []
    for cs in candidates(m["hands"][seat], m["rules"]):
        rd = legal(m, cs)
        if rd:
            res.append((cs, rd))
    return res


# ---------------------------------------------------------------------- 試合・局
def new_match(n, rounds=3, rules=None, seed=None):
    if n not in TITLES:
        raise ValueError("大富豪は 3〜4 人です")
    return {"n": n, "rounds": norm_rounds(rounds), "rules": norm_rules(rules), "deal": 0, "points": [0] * n,
            "history": [], "places": None, "phase": "start", "events": [], "seed": seed if seed is not None else random.randrange(1 << 30)}


def title_of(n, place):
    return TITLES[n][place]


def _active(m):
    return [i for i in range(m["n"]) if i not in m["out"] and i not in m["tail"]]


def _next_active(m, i):
    n = m["n"]
    act = _active(m)
    if not act:
        return None
    for k in range(1, n + 1):
        s = (i + k) % n
        if s in act:
            return s
    return None


def start_deal(m):
    """次の局を配る. 2 局目からは交換 (あなたが渡す側なら phase exchange で待つ)."""
    n = m["n"]
    m["deal"] += 1
    rnd = random.Random(m["seed"] * 31 + m["deal"])
    deck = [r + s for s in "SHDC" for r in CD.RANKS] + [JOKER] * m["rules"]["jokers"]
    rnd.shuffle(deck)
    start = rnd.randrange(n)
    hands = [[] for _ in range(n)]
    for k, c in enumerate(deck):
        hands[(start + k) % n].append(c)
    m.update(hands=[sorted(h, key=sort_key) for h in hands], field=None, last=None, passes=0, lock=None, rev=False, jback=False,
             out=[], tail=[], fouls=[], miyako=None, result=None, log=[], exchange=None, prev=m.get("places"))
    prev = m["prev"]
    if prev:
        m["turn"] = prev.index(n - 1)             # 前の大貧民から
        _exchange_auto(m)
    else:
        m["turn"] = next(i for i in range(n) if "3D" in m["hands"][i])
        m["phase"] = "play"
    m["events"].append({"type": "deal", "deal": m["deal"]})


def _pairs(m):
    """交換の組: [(渡す側 = 上の身分, 受ける側 = 下の身分, 枚数)]."""
    n, prev = m["n"], m["prev"]
    seat = {p: prev.index(p) for p in range(n)}
    out = [(seat[0], seat[n - 1], 2)]
    if n == 4:
        out.append((seat[1], seat[2], 1))
    return out


def strongest(hand, k):
    return sorted(hand, key=sort_key, reverse=True)[:k]


def weakest(hand, k):
    """AI が返す札: 弱い数から. 組になっている数は崩しにくく."""
    cnt = {}
    for c in hand:
        if c != JOKER:
            cnt[c[0]] = cnt.get(c[0], 0) + 1
    order = sorted([c for c in hand if c != JOKER], key=lambda c: (val(c) + (2.5 if cnt[c[0]] >= 2 else 0), sort_key(c)))
    return order[:k]


def _exchange_auto(m):
    """下の身分は一番強い札を自動で渡す. 上の身分の AI は弱い札を返す. あなたが上の身分なら, 返す札を選ぶまで待つ."""
    ex = {"pairs": [], "wait": None}
    for rich, poor, k in _pairs(m):
        up = strongest(m["hands"][poor], k)
        for c in up:
            m["hands"][poor].remove(c)
        m["hands"][rich].extend(up)
        row = {"rich": rich, "poor": poor, "k": k, "up": up, "down": None}
        ex["pairs"].append(row)
    m["exchange"] = ex
    for row in ex["pairs"]:
        if row["rich"] == 0:
            ex["wait"] = row["k"]
            continue
        _give_back(m, row, weakest(m["hands"][row["rich"]], row["k"]))
    for h in m["hands"]:
        h.sort(key=sort_key)
    m["phase"] = "exchange" if ex["wait"] else "play"


def _give_back(m, row, cards):
    for c in cards:
        m["hands"][row["rich"]].remove(c)
    m["hands"][row["poor"]].extend(cards)
    m["hands"][row["poor"]].sort(key=sort_key)
    row["down"] = list(cards)


def player_give(m, cards):
    """あなたが上の身分のとき, 返す札を渡す."""
    if m.get("phase") != "exchange":
        raise ValueError("いまは交換の番ではありません")
    row = next(r for r in m["exchange"]["pairs"] if r["rich"] == 0)
    cards = list(cards or [])
    if len(cards) != row["k"]:
        raise ValueError("渡す札を %d 枚選んでください" % row["k"])
    hand = list(m["hands"][0])
    for c in cards:
        if c not in hand:
            raise ValueError("手札にない札です")
        hand.remove(c)
    _give_back(m, row, cards)
    m["hands"][0].sort(key=sort_key)
    m["exchange"]["wait"] = None
    m["phase"] = "play"


# ---------------------------------------------------------------------- 一手
def _clear(m, leader):
    m["field"] = None
    m["last"] = None
    m["passes"] = 0
    m["lock"] = None
    m["jback"] = False
    if leader is not None and leader not in _active(m):
        leader = _next_active(m, leader)
    m["turn"] = leader


def _log(m, seat, text):
    m["log"] = (m.get("log") or [])[-11:] + [{"seat": seat, "text": text}]


def _finish_deal(m):
    act = _active(m)
    order = m["out"] + act + list(reversed(m["tail"]))
    n = m["n"]
    places = [order.index(i) for i in range(n)]
    for i in range(n):
        m["points"][i] += n - 1 - places[i]
    m["history"].append(places)
    m["places"] = places
    m["result"] = {"order": order, "places": places, "fouls": list(m["fouls"]), "miyako": m["miyako"],
                   "titles": [title_of(n, p) for p in places]}
    m["phase"] = "deal_end"
    m["over"] = m["deal"] >= m["rounds"]
    m["events"].append({"type": "deal_end", "places": places, "fouls": list(m["fouls"]), "miyako": m["miyako"]})


def _went_out(m, seat, gone):
    """seat の手札が無くなった: 反則 (gone) なら下から, そうでなければ上から順位が決まる. 都落ちも."""
    if gone:
        m["tail"].append(seat)
        m["fouls"].append(seat)
        _log(m, seat, "反則上がり")
        m["events"].append({"type": "foul", "seat": seat})
    else:
        m["out"].append(seat)
        if len(m["out"]) == 1 and m["rules"].get("miyako") and m.get("prev"):
            top = m["prev"].index(0)
            if top != seat and top in _active(m):
                m["tail"].append(top)
                m["miyako"] = top
                m["hands"][top] = []
                _log(m, top, "都落ち")
                m["events"].append({"type": "miyako", "seat": top})
    if len(_active(m)) <= 1:
        _finish_deal(m)
        return True
    return False


def play(m, seat, cards):
    """seat が cards を出す. 出せなければ ValueError."""
    if m.get("phase") != "play" or m.get("turn") != seat:
        raise ValueError("いまはあなたの番ではありません" if seat == 0 else "番が違います")
    hand = list(m["hands"][seat])
    for c in cards:
        if c not in hand:
            raise ValueError("手札にない札です")
        hand.remove(c)
    rd = legal(m, cards)
    if not rd:
        raise ValueError("その札は出せません")
    prev = m.get("field")
    spe3 = m["rules"].get("spe3") and is_spe3(m, rd)
    if m["rules"].get("shibari") and prev and not m.get("lock") and rd["jokers"] == 0 and prev.get("jokers") == 0 \
            and rd["suits"] == prev["suits"]:
        m["lock"] = list(rd["suits"])
        m["events"].append({"type": "lock", "seat": seat})
    finished = not hand
    gone = foul(m, cards, rd) if finished else False
    m["hands"][seat] = hand
    m["field"] = dict(rd, cards=sorted(cards, key=sort_key), by=seat)
    m["last"] = seat
    m["passes"] = 0
    notes = []
    if m["rules"].get("kakumei") and rd["type"] == "group" and rd["count"] >= 4:
        m["rev"] = not m.get("rev")
        notes.append("革命返し" if not m["rev"] else "革命")
        m["events"].append({"type": "rev", "seat": seat, "on": m["rev"]})
    if m["rules"].get("jback") and rd["hasJ"] and not m.get("jback"):
        m["jback"] = True
        notes.append("11 バック")
    cut = (m["rules"].get("yagiri") and rd["has8"]) or spe3
    if cut:
        notes.append("8 切り" if rd["has8"] and m["rules"].get("yagiri") else "スペ 3 返し")
    if m.get("lock"):
        notes.append("縛り")
    _log(m, seat, cards_label(cards) + ("（%s）" % "・".join(notes) if notes else ""))
    if finished and _went_out(m, seat, gone):
        return {"cards": cards, "notes": notes, "out": True, "foul": gone}
    if cut:
        _clear(m, seat)
    else:
        m["turn"] = _next_active(m, seat)
    return {"cards": cards, "notes": notes, "out": finished, "foul": gone}


def pass_turn(m, seat):
    if m.get("phase") != "play" or m.get("turn") != seat:
        raise ValueError("いまはあなたの番ではありません" if seat == 0 else "番が違います")
    if not m.get("field"):
        raise ValueError("場が空のときはパスできません（何か出してください）")
    m["passes"] += 1
    _log(m, seat, "パス")
    last = m["last"]
    act = _active(m)
    nxt = _next_active(m, seat)
    if last in act:
        if nxt == last:
            _clear(m, last)
            _log(m, last, "場が流れた")
            return {"cleared": True}
    elif m["passes"] >= len(act):
        _clear(m, _next_active(m, last))
        _log(m, m["turn"], "場が流れた")
        return {"cleared": True}
    m["turn"] = nxt
    return {"cleared": False}


# ---------------------------------------------------------------------- AI
def _strength(m, rd):
    """出し方の強さの位置 0 (弱い) .. 13 (一番強い). いまの強さの向きで."""
    if rd["lo"] == JV:
        return 13
    v = rd["lo"] if rd["type"] != "stairs" else (rd["hi"] if not reversed_now(m) else rd["lo"])
    return (12 - v) if reversed_now(m) else v


def _precious(m, cards):
    top = "3" if m.get("rev") else "2"
    return any(c == JOKER or c[0] == top or (m["rules"].get("yagiri") and c[0] == "8") for c in cards)


def ai_choose(m, seat, prm, rnd=random):
    """AI の一手 → 札 (出す) / None (パス). prm: {err, attack (0〜1: 強い札を早く使う), skill}."""
    hand = m["hands"][seat]
    opts = plays(m, seat)
    lead = not m.get("field")
    if not opts:
        return None
    if rnd.random() < float(prm.get("err", 0.08)):
        if not lead and rnd.random() < 0.4:
            return None
        return list(rnd.choice(opts)[0])
    skill = float(prm.get("skill", 0.6))
    attack = float(prm.get("attack", 0.5))
    cnt = {}
    for c in hand:
        cnt[c[0] if c != JOKER else "X"] = cnt.get(c[0] if c != JOKER else "X", 0) + 1
    finish = [(cs, rd) for cs, rd in opts if len(cs) == len(hand) and not foul(m, cs, rd)]
    if finish:
        return list(finish[0][0])
    if len(hand) > 5:              # 手札が多いうちは, ジョーカーを組や階段の穴埋めに使わない (ジョーカー 1 枚出しは別)
        plain = [(cs, rd) for cs, rd in opts if JOKER not in cs or len(cs) == 1]
        if not plain and not lead and rnd.random() < skill:
            return None
        opts = plain or opts
    # 手が弱いなら革命を狙う (強い札が少ない)
    weak_hand = sum(_strength(m, {"lo": val(c), "hi": val(c), "type": "single"}) for c in hand) / max(1, len(hand)) < 6

    def cost(item):
        cs, rd = item
        s = _strength(m, rd)
        left = list(hand)
        for x in cs:
            left.remove(x)
        broken = 0
        if rd["type"] != "stairs":
            nat = [c for c in cs if c != JOKER]
            if nat:
                broken = cnt.get(nat[0][0], 0) - len(nat)
        prec = _precious(m, cs)
        c = s + 1.6 * broken * skill + (4.0 * prec * (1.0 - attack) if len(hand) > 4 else 0)
        c -= 0.8 * len(cs) * skill if lead else 0                 # 場が空なら, まとめて出して枚数を減らす
        if m["rules"].get("kakumei") and rd["type"] == "group" and rd["count"] >= 4:
            c += -8 if weak_hand else 8
        # 上がれない札 (反則になる札) ばかり残らないように, 終盤は強い札から使う
        rest = len(hand) - len(cs)
        if rest and all(_precious(m, [x]) for x in left) and skill > 0.4:
            c += 6
        if rest and len(hand) <= 3 and prec:
            c -= 5 * skill
        return c
    best = min(opts, key=cost)
    if not lead:
        bc = cost(best)
        hold = (bc >= 10 and len(hand) > 5 and rnd.random() < 0.3 + 0.5 * skill * (1.0 - attack))
        if hold:
            return None
    return list(best[0])


def run(m, ai, on_step=None, rnd=random):
    """あなたの番 (か局の終わり・交換待ち) になるまで AI に出させる. on_step(席, 説明): 一手ごと (画面が一手ずつ見せる)."""
    guard = 0
    while m.get("phase") == "play" and m.get("turn") not in (None, 0):
        guard += 1
        if guard > 2000:
            raise RuntimeError("大富豪の進行が止まりません")
        seat = m["turn"]
        cs = ai_choose(m, seat, ai(seat), rnd)
        if cs is None and not m.get("field"):
            cs = list(plays(m, seat)[0][0])
        if cs is None:
            pass_turn(m, seat)
        else:
            play(m, seat, cs)
        if on_step:
            on_step(seat, (m.get("log") or [{}])[-1].get("text", ""))
    if m.get("phase") == "play" and m.get("turn") is None:
        _finish_deal(m)


def ranks(m):
    """試合の順位 (1 始まり): 点の合計, 同点は最後の局の順位."""
    n = m["n"]
    last = m["history"][-1] if m["history"] else list(range(n))
    order = sorted(range(n), key=lambda i: (-m["points"][i], last[i]))
    return [order.index(i) + 1 for i in range(n)]


def player_can(m):
    """あなたの手札のうち, いま出せる出し方に入る札 (画面で目立たせる)."""
    if m.get("phase") != "play" or m.get("turn") != 0:
        return []
    s = set()
    for cs, _rd in plays(m, 0):
        s.update(cs)
    return sorted(s, key=sort_key)
