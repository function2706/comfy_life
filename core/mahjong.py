"""麻雀の牌・シャンテン数・和了の形・役と符・打ち方 (二人打ちの簡易麻雀と 4 人麻雀 core/mj4.py の両方が使う).

牌は 0..33 の整数: 0-8 萬子, 9-17 筒子, 18-26 索子, 27-30 東南西北, 31-33 白發中.
赤ドラは 34 (赤五萬)・35 (赤五筒)・36 (赤五索). 数えるときは kind() で 4 / 13 / 22 に戻す (to_counts も).
副露 (鳴いた面子) は {"type": chi / pon / minkan / ankan / kakan, "tiles": [...]} で, 手の中の牌とは別に持つ.
シャンテン数・和了の形は, 手の中の枚数から副露の数を決める (13 - 3k 枚 / 14 - 3k 枚).
役と符は雀魂 (段位戦) の決まりにそろえる: 喰いタン・後付けあり, 喰い下がり, 符計算 (切り上げ満貫なし),
数え役満, ダブル役満 (国士無双十三面・四暗刻単騎・純正九蓮宝燈・大四喜).
"""
import random
from functools import lru_cache

HONOR = "東南西北白發中"
SUIT = "mps"


AKA = {34: 4, 35: 13, 36: 22}          # 赤ドラ → 牌の種類
AKA_OF = {4: 34, 13: 35, 22: 36}


def kind(t):
    """牌の種類 (赤ドラは普通の 5 に)."""
    return AKA.get(t, t)


def is_aka(t):
    return t in AKA


def sort_key(t):
    """並べる順 (赤ドラは同じ 5 の後ろ)."""
    return kind(t) + (0.5 if t in AKA else 0)


def label(t):
    t = kind(t)
    return HONOR[t - 27] if t >= 27 else "%d%s" % (t % 9 + 1, SUIT[t // 9])


def is_yaochu(t):
    return t >= 27 or t % 9 in (0, 8)


def dora_of(ind):
    """ドラ表示牌 → ドラ."""
    ind = kind(ind)
    if ind < 27:
        return ind // 9 * 9 + (ind % 9 + 1) % 9
    if ind < 31:
        return 27 + (ind - 27 + 1) % 4
    return 31 + (ind - 31 + 1) % 3


def to_counts(tiles):
    c = [0] * 34
    for t in tiles:
        c[AKA.get(t, t)] += 1
    return c


def called(n):
    """手の中の枚数 n から, 副露の数."""
    base = n if n % 3 == 1 else n - 1
    return max(0, (13 - base) // 3)


# ---------------------------------------------------------------------- shanten
def shanten(c):
    """シャンテン数 (13 枚で 0 = 聴牌, 14 枚で -1 = 和了). 副露があれば手の中の枚数が減る (その分の面子は済み)."""
    return _shanten(tuple(c))


@lru_cache(maxsize=200000)
def _shanten(c):
    k = called(sum(c))
    if k:
        return _regular(list(c), k)
    return min(_regular(list(c), 0), _chiitoi(c), _kokushi(c))


def _chiitoi(c):
    pairs = sum(1 for x in c if x >= 2)
    kinds = sum(1 for x in c if x >= 1)
    return 6 - pairs + max(0, 7 - kinds)


_YAOCHU = [i for i in range(34) if is_yaochu(i)]


def _kokushi(c):
    kinds = sum(1 for i in _YAOCHU if c[i])
    pair = any(c[i] >= 2 for i in _YAOCHU)
    return 13 - kinds - (1 if pair else 0)


def _regular(c, k=0):
    best = [8 - 2 * k]

    def dfs(i, m, t, p):
        while i < 34 and c[i] == 0:
            i += 1
        m2 = m + k
        cur = 8 - 2 * m2 - min(t, max(0, 4 - m2)) - p
        if i == 34:
            if cur < best[0]:
                best[0] = cur
            return
        rest = sum(c[i:])
        # 楽観的な見積もり (残り 3 枚で面子 1 つ) でも更新できないなら打ち切り
        if cur - (2 * rest) // 3 - (0 if p else 1) >= best[0]:
            return
        if c[i] >= 3:
            c[i] -= 3
            dfs(i, m + 1, t, p)
            c[i] += 3
        if i < 27 and i % 9 <= 6 and c[i + 1] and c[i + 2]:
            c[i] -= 1; c[i + 1] -= 1; c[i + 2] -= 1
            dfs(i, m + 1, t, p)
            c[i] += 1; c[i + 1] += 1; c[i + 2] += 1
        if c[i] >= 2:
            c[i] -= 2
            if not p:
                dfs(i, m, t, 1)
            dfs(i, m, t + 1, p)
            c[i] += 2
        if i < 27 and i % 9 <= 7 and c[i + 1]:
            c[i] -= 1; c[i + 1] -= 1
            dfs(i, m, t + 1, p)
            c[i] += 1; c[i + 1] += 1
        if i < 27 and i % 9 <= 6 and c[i + 2]:
            c[i] -= 1; c[i + 2] -= 1
            dfs(i, m, t + 1, p)
            c[i] += 1; c[i + 2] += 1
        c[i] -= 1
        dfs(i, m, t, p)
        c[i] += 1

    dfs(0, 0, 0, 0)
    return best[0]


# ---------------------------------------------------------------------- agari
def _melds(c, i):
    while i < 34 and c[i] == 0:
        i += 1
    if i == 34:
        return [[]]
    res = []
    if c[i] >= 3:
        c[i] -= 3
        res += [[("k", i)] + m for m in _melds(c, i)]
        c[i] += 3
    if i < 27 and i % 9 <= 6 and c[i + 1] and c[i + 2]:
        c[i] -= 1; c[i + 1] -= 1; c[i + 2] -= 1
        res += [[("s", i)] + m for m in _melds(c, i)]
        c[i] += 1; c[i + 1] += 1; c[i + 2] += 1
    return res


def decompositions(c):
    out = []
    for p in range(34):
        if c[p] >= 2:
            c2 = list(c)
            c2[p] -= 2
            out += [(p, ms) for ms in _melds(c2, 0)]
    return out


def is_chiitoi(c):
    return sum(c) == 14 and sum(1 for x in c if x == 2) == 7


def is_kokushi(c):
    return sum(c) == 14 and all(c[i] for i in _YAOCHU) and sum(c[i] for i in _YAOCHU) == 14


def is_agari(c):
    n = sum(c)
    if n % 3 != 2:
        return False
    return bool(decompositions(c)) or (n == 14 and (is_chiitoi(c) or is_kokushi(c)))


def waits(tiles13):
    c = to_counts(tiles13)
    out = []
    for t in range(34):
        if c[t] >= 4:
            continue
        c[t] += 1
        if is_agari(c):
            out.append(t)
        c[t] -= 1
    return out


# ---------------------------------------------------------------------- yaku
GREEN = {19, 20, 21, 23, 25, 32}         # 緑一色の牌 (2・3・4・6・8 索と發)
YAKUMAN = 13


def _meld_info(melds):
    """副露 → [(面子の形 s/k, 先頭の牌, 鳴いたか, 槓か)]."""
    out = []
    for md in melds:
        ks = sorted(kind(t) for t in md["tiles"])
        if md["type"] == "chi":
            out.append(("s", ks[0], True, False))
        elif md["type"] == "pon":
            out.append(("k", ks[0], True, False))
        else:
            out.append(("k", ks[0], md["type"] != "ankan", True))
    return out


def base_points(han, fu, yakuman=0):
    """基本点 (子のロンはこの 4 倍, 親は 6 倍). yakuman: 役満の数 (ダブル役満は 2)."""
    if yakuman:
        return 8000 * yakuman
    if han >= 13:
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


def limit_name(han, yakuman=0, fu=30):
    if yakuman:
        return {1: "役満", 2: "ダブル役満", 3: "トリプル役満"}.get(yakuman, "%d倍役満" % yakuman)
    if han >= 13:
        return "数え役満"
    if han >= 11:
        return "三倍満"
    if han >= 8:
        return "倍満"
    if han >= 6:
        return "跳満"
    if han >= 5 or fu * 2 ** (2 + han) >= 2000:
        return "満貫"
    return ""


def _round10(x):
    return (x + 9) // 10 * 10


def evaluate(tiles, win, tsumo, riichi, seat, rnd, dora_inds, ura_inds, melds=(), ctx=None):
    """和了の評価 {"han", "fu", "yaku": [(名前, 翻)], "yakuman": 役満の数} (いちばん高い取り方). 役なしなら None.

    tiles: 手の中の牌 (和了牌を含む). win: 和了牌. seat / rnd: 自風・場風の牌 (27..30).
    melds: 副露. ctx: その場の役 {double (ダブル立直), ippatsu, haitei, houtei, rinshan, chankan, tenhou, chiihou}.
    """
    ctx = ctx or {}
    win = kind(win)
    c = to_counts(tiles)
    if not is_agari(c):
        return None
    fixed = _meld_info(melds)
    menzen = not any(f[2] for f in fixed)
    meld_tiles = [t for md in melds for t in md["tiles"]]
    all_tiles = list(tiles) + meld_tiles
    allk = [kind(t) for t in all_tiles]
    allc = to_counts(allk)
    honors = any(t >= 27 for t in allk)
    suits = {t // 9 for t in allk if t < 27}
    tanyao = not any(is_yaochu(t) for t in allk)
    all_yaochu = all(is_yaochu(t) for t in allk)
    all_honor = all(t >= 27 for t in allk)
    n_kan = sum(1 for f in fixed if f[3])
    flush = []
    if len(suits) == 1:
        flush = [("混一色", 3 if menzen else 2)] if honors else [("清一色", 6 if menzen else 5)]

    situ = []
    if riichi:
        situ.append(("ダブル立直", 2) if ctx.get("double") else ("立直", 1))
        if ctx.get("ippatsu"):
            situ.append(("一発", 1))
    if tsumo and menzen:
        situ.append(("門前清自摸和", 1))
    if ctx.get("rinshan"):
        situ.append(("嶺上開花", 1))
    elif ctx.get("haitei"):
        situ.append(("海底摸月", 1))
    if ctx.get("houtei"):
        situ.append(("河底撈魚", 1))
    if ctx.get("chankan"):
        situ.append(("槍槓", 1))
    situ_ym = [("天和", YAKUMAN)] if ctx.get("tenhou") else [("地和", YAKUMAN)] if ctx.get("chiihou") else []
    if all_honor:
        situ_ym.append(("字一色", YAKUMAN))
    if all(t in GREEN for t in allk):
        situ_ym.append(("緑一色", YAKUMAN))
    if all_yaochu and not honors:
        situ_ym.append(("清老頭", YAKUMAN))
    if n_kan == 4:
        situ_ym.append(("四槓子", YAKUMAN))

    dora = sum(allc[dora_of(i)] for i in dora_inds)
    aka = sum(1 for t in all_tiles if t in AKA)
    ura = sum(allc[dora_of(i)] for i in ura_inds) if riichi else 0
    cands = []

    def finish(yaku, fu):
        if not yaku:
            return
        ym = [y for y in yaku if y[1] >= YAKUMAN]
        if ym:
            yaku = ym
            mult = sum(h // YAKUMAN for _, h in ym)
            cands.append({"han": YAKUMAN * mult, "fu": fu, "yaku": yaku, "yakuman": mult})
            return
        extra = [x for x in (("ドラ", dora), ("赤ドラ", aka), ("裏ドラ", ura)) if x[1]]
        yaku = yaku + extra
        han = sum(h for _, h in yaku)
        cands.append({"han": han, "fu": fu, "yaku": yaku, "yakuman": 0})

    # 国士無双 (十三面待ちはダブル役満)
    if not melds and is_kokushi(c):
        finish(situ_ym + [("国士無双十三面", 2 * YAKUMAN) if c[win] == 2 else ("国士無双", YAKUMAN)], 30)
    # 七対子 (25 符)
    if not melds and is_chiitoi(c):
        y = situ + [("七対子", 2)] + flush
        if tanyao:
            y.append(("断幺九", 1))
        if all_yaochu:
            y.append(("混老頭", 2))
        finish(situ_ym + y, 25)
    # 九蓮宝燈 (門前・字牌なし・1 色. 和了牌を除いて 1112345678999 なら純正 = ダブル役満)
    chuuren = None
    if not melds and len(suits) == 1 and not honors:
        s0 = next(iter(suits)) * 9
        cc = c[s0:s0 + 9]
        need = [3, 1, 1, 1, 1, 1, 1, 1, 3]
        if all(cc[i] >= need[i] for i in range(9)):
            before = list(cc)
            before[win - s0] -= 1
            chuuren = ("純正九蓮宝燈", 2 * YAKUMAN) if before == need else ("九蓮宝燈", YAKUMAN)

    yakuhai_tiles = lambda t: (t >= 31) + (t == seat) + (t == rnd)
    for pair, cmelds in decompositions(c):
        places = [("pair", None)] if pair == win else []
        for j, (k, t) in enumerate(cmelds):
            if (k == "k" and t == win) or (k == "s" and t <= win <= t + 2):
                places.append((k, j))
        for kind_, j in places:
            # 面子: (形, 先頭, 鳴いた / ロンで出来た刻子, 槓)
            ms = []
            for jj, (k, t) in enumerate(cmelds):
                ms.append((k, t, k == "k" and jj == j and kind_ == "k" and not tsumo, False))
            ms += fixed
            seqs = [t for k, t, _o, _q in ms if k == "s"]
            trips = [t for k, t, _o, _q in ms if k == "k"]
            closed_trips = [t for k, t, o, _q in ms if k == "k" and not o]
            wait = "tanki" if kind_ == "pair" else "shanpon"
            if kind_ == "s":
                t = cmelds[j][1]
                if win == t + 1:
                    wait = "kanchan"
                elif (win == t and t % 9 == 6) or (win == t + 2 and t % 9 == 0):
                    wait = "penchan"
                else:
                    wait = "ryanmen"
            y = list(situ)
            ym = list(situ_ym)
            if tanyao and (menzen or ctx.get("kuitan", True)):
                y.append(("断幺九", 1))
            pinfu = menzen and len(seqs) == 4 and wait == "ryanmen" and not yakuhai_tiles(pair)
            if pinfu:
                y.append(("平和", 1))
            for t in trips:
                if t >= 31:
                    y.append(("役牌 " + HONOR[t - 27], 1))
                if t == seat:
                    y.append(("自風 " + HONOR[t - 27], 1))
                if t == rnd:
                    y.append(("場風 " + HONOR[t - 27], 1))
            if menzen:
                dup = sorted(seqs.count(x) for x in set(seqs))
                pairs_of_seqs = sum(n // 2 for n in (seqs.count(x) for x in set(seqs)))
                if pairs_of_seqs >= 2:
                    y.append(("二盃口", 3))
                elif pairs_of_seqs == 1:
                    y.append(("一盃口", 1))
            for s0 in (0, 9, 18):
                if s0 in seqs and s0 + 3 in seqs and s0 + 6 in seqs:
                    y.append(("一気通貫", 2 if menzen else 1))
            for n in range(7):
                if n in seqs and n + 9 in seqs and n + 18 in seqs:
                    y.append(("三色同順", 2 if menzen else 1))
                    break
            for n in range(9):
                if n in trips and n + 9 in trips and n + 18 in trips:
                    y.append(("三色同刻", 2))
            if len(trips) == 4:
                y.append(("対々和", 2))
            if len(closed_trips) == 4:
                ym.append(("四暗刻単騎", 2 * YAKUMAN) if wait == "tanki" else ("四暗刻", YAKUMAN))
            elif len(closed_trips) == 3:
                y.append(("三暗刻", 2))
            if n_kan == 3:
                y.append(("三槓子", 2))
            dragons = [t for t in trips if t >= 31]
            if len(dragons) == 3:
                ym.append(("大三元", YAKUMAN))
            elif len(dragons) == 2 and pair >= 31:
                y.append(("小三元", 2))
            winds = [t for t in trips if 27 <= t <= 30]
            if len(winds) == 4:
                ym.append(("大四喜", 2 * YAKUMAN))
            elif len(winds) == 3 and 27 <= pair <= 30:
                ym.append(("小四喜", YAKUMAN))
            if chuuren:
                ym.append(chuuren)
            if seqs and is_yaochu(pair) and all(is_yaochu(t) if k == "k" else t % 9 in (0, 6) for k, t, _o, _q in ms):
                y.append(("混全帯幺九", 2 if menzen else 1) if honors else ("純全帯幺九", 3 if menzen else 2))
            if not seqs and all_yaochu and honors and not all_honor:
                y.append(("混老頭", 2))
            y += flush
            # 符
            if pinfu and tsumo:
                fu = 20
            elif pinfu:
                fu = 30
            else:
                fu = 20 + (10 if menzen and not tsumo else 0) + (2 if tsumo else 0)
                for k, t, o, q in ms:
                    if k != "k":
                        continue
                    f = 2 * (2 if is_yaochu(t) else 1) * (1 if o else 2) * (4 if q else 1)
                    fu += f
                fu += 2 * yakuhai_tiles(pair)
                if wait in ("kanchan", "penchan", "tanki"):
                    fu += 2
                if not menzen and fu == 20:
                    fu = 30                    # 喰い平和の形
                fu = _round10(fu)
            finish(ym + y if ym else y, fu)
    if not cands:
        return None
    return max(cands, key=lambda r: (base_points(r["han"], r["fu"], r["yakuman"]), r["han"], r["fu"]))


def stage_steps(result, steps):
    """翻数 → 脱衣の段階数. steps = [[最低翻, 段階数], ...] (翻の昇順)."""
    n = 1
    for lo, k in steps:
        if result["han"] >= lo:
            n = k
    return n


# ---------------------------------------------------------------------- AI
def _pick(hand, k):
    """手の中の種類 k の牌 (赤ドラでない方を先に切る)."""
    same = [t for t in hand if kind(t) == k]
    plain = [t for t in same if t not in AKA]
    return plain[0] if plain else same[0]


def choose_discard(hand14, visible, opp_riichi=False, opp_river=(), err=0.0, forbid=()):
    """捨て牌を選ぶ. シャンテン数 → 受け入れ枚数 → 孤立した字牌/端牌 の順で評価.
    相手リーチ中で遠いときは現物を優先. err の確率で甘い手を選ぶ. forbid: 切れない種類 (喰い替え).
    返すのは手の中の牌 (同じ種類なら赤ドラでない方)."""
    c = to_counts(hand14)
    kinds = sorted({kind(t) for t in hand14} - set(forbid)) or sorted({kind(t) for t in hand14})
    scored = []
    for t in kinds:
        c[t] -= 1
        scored.append({"t": t, "sh": shanten(c), "uk": 0})
        c[t] += 1
    mn = min(s["sh"] for s in scored)
    for s in scored:
        if s["sh"] > mn + (1 if err else 0):
            continue
        c[s["t"]] -= 1
        uk = 0
        for x in range(34):
            left = 4 - visible[x] - c[x]
            if left <= 0:
                continue
            c[x] += 1
            if shanten(c) < s["sh"]:
                uk += left
            c[x] -= 1
        c[s["t"]] += 1
        s["uk"] = uk

    def key(s):
        isolated = 1 if (c[s["t"]] == 1 and (s["t"] >= 27 or s["t"] % 9 in (0, 8))) else 0
        return (-s["sh"], s["uk"], isolated, random.random())

    if opp_riichi and mn >= 1:
        river = {kind(t) for t in opp_river}
        safe = [s for s in scored if s["t"] in river]
        if safe:
            return _pick(hand14, max(safe, key=key)["t"])
    if err and random.random() < err:
        pool = [s for s in scored if s["sh"] <= mn + 1]
        return _pick(hand14, random.choice(pool)["t"])
    return _pick(hand14, max([s for s in scored if s["sh"] == mn], key=key)["t"])


def riichi_discards(hand14):
    """リーチ宣言できる捨て牌 (捨てると聴牌になる牌. 赤ドラも別に並べる)."""
    c = to_counts(hand14)
    out = []
    for t in sorted(set(hand14), key=sort_key):
        c[kind(t)] -= 1
        if shanten(c) == 0:
            out.append(t)
        c[kind(t)] += 1
    return out
