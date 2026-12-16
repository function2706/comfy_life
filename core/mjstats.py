"""麻雀 (4 人) の成績の集計: フリー卓 (core/freetable.py) と相手キャラとの 4 人麻雀 (core/games.py) で共通.

局の終わり (mj4 の m["result"]) ごとに、あなた (席 0) の数を試合の acc に溜める。牌譜 (局ごとの記録) は持たない。
既存の数 (hands・wins・win_pts・tsumo・dama・yakuman・deal_in・deal_pts・riichi・calls・draws・draw_tenpai) は
定義を変えない。新しい数は stats_v = 2 の印のある試合だけに付き、画面の分母はその試合だけにする
(過去の試合には無いので、0 として混ぜると率が薄まって嘘になる。遡及: しない)。
内訳の整合: リーチした局は 勝ち / 放銃 / 流局 / 他家の和了 のどれか 1 つ (riichi_wins + riichi_deal_in +
riichi_draws + riichi_lost = riichi)。副露・親の局も同じ。放銃は相手がリーチ / していない のどちらか。
流局の収支は 聴牌料 / ノーテン罰符 / 流し満貫 の合計。
"""
from . import mj4 as MJ4

HANEMAN = ("跳満", "倍満", "三倍満", "数え役満", "役満", "ダブル役満", "トリプル役満")
KEYS = ("hands", "wins", "win_pts", "tsumo", "dama", "yakuman", "deal_in", "deal_pts", "riichi", "calls",
        "draws", "draw_tenpai",
        "riichi_wins", "riichi_win_pts", "riichi_deal_in", "riichi_draws", "riichi_lost",
        "call_wins", "call_win_pts", "call_deal_in", "call_draws", "call_lost",
        "dealer_hands", "dealer_wins", "dealer_deal_in", "dealer_draws", "dealer_lost", "dealer_kaburi",
        "mangan", "haneman", "best_win", "ippatsu", "ura", "ura_n", "aka", "aka_n", "dama_pts",
        "deal_to_riichi", "deal_to_plain", "draw_pts", "draw_tenpai_pts", "draw_noten_pts", "nagashi_pts",
        "abortive", "win_han", "win_fu", "fu_wins",
        "vs_deal_in", "vs_ron", "vs_her_wins", "vs_her_tsumo", "vs_her_deal_in")


def new_acc():
    """新しい試合の集計 (印つき)."""
    a = {k: 0 for k in KEYS}
    a.update(stats_v=2, yaku={}, rank_hist=[], points_max=MJ4.START_POINTS, points_min=MJ4.START_POINTS)
    return a


def _ensure(a):
    """途中の試合の acc を新しい形にそろえる。すでに局を数えたあと (印なし) なら印は付けない
    (数えていない局がある試合を、新しい指標の分母に入れないため)。"""
    if not a:
        a.update(new_acc())
        return a
    for k in KEYS:
        a.setdefault(k, 0)
    a.setdefault("yaku", {})
    a.setdefault("rank_hist", [])
    a.setdefault("points_max", MJ4.START_POINTS)
    a.setdefault("points_min", MJ4.START_POINTS)
    return a


def count_hand(a, m, her=None):
    """局の終わり 1 回ぶんを数える。her: 相手キャラの席 (フリー卓では None)。
    4 人麻雀だけが対象: 3 人卓は親の頻度・順位の幅が違うので、同じ分母に混ぜない (数えない)。"""
    if m.get("n") != 4:
        return a
    _ensure(a)
    a["players"] = 4
    res = m.get("result") or {}
    wins = res.get("wins") or []
    moved = res.get("moved") or [0] * m["n"]

    def inc(k, v=1):
        a[k] = a.get(k, 0) + v
    inc("hands")
    riichi = bool(m["riichi"][0])
    called = any(md["type"] != "ankan" for md in (m.get("melds") or [[]])[0])
    dealer = m["dealer"] == 0
    if riichi:
        inc("riichi")
    if called:
        inc("calls")
    if dealer:
        inc("dealer_hands")
    my_win = any(w["winner"] == 0 for w in wins)
    my_deal = any(w.get("from") == 0 for w in wins)
    # 内訳 (既存の riichi / calls / dealer_hands と合計が合うように、どれか 1 つだけ数える)
    for prefix, on in (("riichi", riichi), ("call", called), ("dealer", dealer)):
        if not on:
            continue
        if my_win:
            inc(prefix + "_wins")
        elif my_deal:
            inc(prefix + "_deal_in")
        elif not wins:
            inc(prefix + "_draws")
        else:
            inc(prefix + "_lost")
    for w in wins:
        if w["winner"] == 0:
            pts = int(w.get("points") or 0)
            inc("wins")
            inc("win_pts", pts)
            if w.get("from") is None:
                inc("tsumo")
            if not riichi and not called:
                inc("dama")
                inc("dama_pts", pts)
            if riichi:
                inc("riichi_win_pts", pts)
            if called:
                inc("call_win_pts", pts)
            if w.get("yakuman"):
                inc("yakuman")
            if w.get("limit"):
                inc("mangan")
                if w["limit"] in HANEMAN or str(w["limit"]).endswith("倍役満"):
                    inc("haneman")
            a["best_win"] = max(a.get("best_win", 0), pts)
            inc("win_han", int(w.get("han") or 0))
            if not w.get("yakuman"):
                inc("win_fu", int(w.get("fu") or 0))
                inc("fu_wins")
            for name, v in w.get("yaku") or []:
                a["yaku"][name] = a["yaku"].get(name, 0) + 1
                if name == "一発":
                    inc("ippatsu")
                elif name == "裏ドラ":
                    inc("ura")
                    inc("ura_n", int(v))
                elif name == "赤ドラ":
                    inc("aka")
                    inc("aka_n", int(v))
            if her is not None and w.get("from") == her:
                inc("vs_ron")
        elif w.get("from") == 0:
            inc("deal_in")
            inc("deal_pts", -int(moved[0]) if len(wins) == 1 else int(w.get("points") or 0))
            inc("deal_to_riichi" if m["riichi"][w["winner"]] else "deal_to_plain")
            if her is not None and w["winner"] == her:
                inc("vs_deal_in")
        if (not dealer) and w["winner"] == m["dealer"] and w.get("from") is None:
            inc("dealer_kaburi")
        if her is not None and w["winner"] == her:
            inc("vs_her_wins")
            if w.get("from") is None:
                inc("vs_her_tsumo")
        if her is not None and w.get("from") == her and w["winner"] != 0:
            inc("vs_her_deal_in")
    if not wins:
        inc("draws")
        tenpai = bool((res.get("tenpai") or [False])[0])
        if tenpai:
            inc("draw_tenpai")
        if res.get("how") == "途中流局":
            inc("abortive")
        else:
            inc("draw_pts", int(moved[0]))
            if res.get("nagashi"):
                inc("nagashi_pts", int(moved[0]))
            elif tenpai:
                inc("draw_tenpai_pts", int(moved[0]))
            else:
                inc("draw_noten_pts", int(moved[0]))
    # オーラス (最後の場の最後の局) に入る前の順位: 連荘で延びても最初の 1 回だけ
    winds = MJ4.LENGTH[m["length"]][1]
    if (m["wind"] == winds - 1 and m["kyoku"] == m["n"] - 1) and "all_last_rank" not in a:
        a["all_last_rank"] = a["rank_hist"][-1] if a["rank_hist"] else (0 - m.get("first", 0)) % m["n"] + 1
    a["rank_hist"] = (a["rank_hist"] + [MJ4.ranks(m)[0]])[-40:]
    a["points_max"] = max(a["points_max"], m["points"][0])
    a["points_min"] = min(a["points_min"], m["points"][0])
    return a


def finish_acc(a, m, rank, opp_net=None, abandoned=False):
    """試合の終わり: 供託がトップに入ったあとの最終順位・持ち点で、最後の局の記録をそろえる。
    opp_net: 対戦相手ごとの収支 (フリー卓。名前 → その人の精算の円)。"""
    if not a:
        return a
    _ensure(a)
    a["final_rank"] = rank
    if abandoned:
        a["abandoned"] = True
    if a["rank_hist"]:
        a["rank_hist"][-1] = rank
    a["points_max"] = max(a["points_max"], m["points"][0])
    a["points_min"] = min(a["points_min"], m["points"][0])
    if opp_net:
        a["opp_net"] = dict(opp_net)
    return a


def summarize(recs):
    """新しい指標のまとめ。recs: acc の並び (印のない古い試合は分母に入れない)。
    順位が要るもの (オーラスの逆転) は、final_rank のある acc だけ。"""
    v2 = [a for a in recs if a and a.get("stats_v") == 2 and a.get("players", 4) == 4]
    n = len(v2)

    def tot(k, src=None):
        return sum(int(a.get(k) or 0) for a in (v2 if src is None else src))

    def pct(x, y):
        return round(100.0 * x / y, 1) if y else None

    def avg(x, y):
        return int(round(x / float(y))) if y else None

    hands, riichi, calls = tot("hands"), tot("riichi"), tot("calls")
    dealer_hands = tot("dealer_hands")
    child_hands = hands - dealer_hands
    wins, dama = tot("wins"), tot("dama")
    yaku = {}
    for a in v2:
        for name, c in (a.get("yaku") or {}).items():
            yaku[name] = yaku.get(name, 0) + int(c)
    opp = {}
    for a in v2:
        for name, net in (a.get("opp_net") or {}).items():
            o = opp.setdefault(name, {"name": name, "games": 0, "net": 0})
            o["games"] += 1
            o["net"] += int(net)
    finals = [a for a in v2 if a.get("all_last_rank") and a.get("final_rank") and not a.get("abandoned")]
    hist_len = max((len(a.get("rank_hist") or []) for a in v2), default=0)
    avg_hist = []
    for i in range(hist_len):
        rs = [a["rank_hist"][i] for a in v2 if len(a.get("rank_hist") or []) > i]
        avg_hist.append(round(sum(rs) / float(len(rs)), 2) if rs else None)
    return {
        "games": n, "hands": hands,
        "riichi_win": pct(tot("riichi_wins"), riichi), "riichi_deal": pct(tot("riichi_deal_in"), riichi),
        "riichi_avg": avg(tot("riichi_win_pts"), tot("riichi_wins")),
        "call_win": pct(tot("call_wins"), calls), "call_avg": avg(tot("call_win_pts"), tot("call_wins")),
        "dealer_win": pct(tot("dealer_wins"), dealer_hands), "dealer_deal": pct(tot("dealer_deal_in"), dealer_hands),
        "kaburi": pct(tot("dealer_kaburi"), child_hands),
        "mangan": tot("mangan"), "haneman": tot("haneman"),
        "best_win": max((int(a.get("best_win") or 0) for a in v2), default=None) or None,
        "ippatsu": tot("ippatsu"), "ura": tot("ura"), "ura_avg": round(tot("ura_n") / float(tot("ura")), 2) if tot("ura") else None,
        "aka": tot("aka"), "aka_avg": round(tot("aka_n") / float(tot("aka")), 2) if tot("aka") else None,
        "dama_avg": avg(tot("dama_pts"), dama),
        "deal_to_riichi": pct(tot("deal_to_riichi"), tot("deal_in")),
        "draw_pts": tot("draw_pts"), "draw_tenpai_pts": tot("draw_tenpai_pts"),
        "draw_noten_pts": tot("draw_noten_pts"), "nagashi_pts": tot("nagashi_pts"),
        "abortive": tot("abortive"),
        "avg_han": round(tot("win_han") / float(wins), 2) if wins else None,
        "avg_fu": round(tot("win_fu") / float(tot("fu_wins")), 1) if tot("fu_wins") else None,
        "yaku": sorted(({"name": k, "n": c} for k, c in yaku.items()), key=lambda x: (-x["n"], x["name"]))[:12],
        "opp": sorted(opp.values(), key=lambda x: (-x["games"], x["name"]))[:8],
        "points_max": max((a.get("points_max") for a in v2 if a.get("points_max") is not None), default=None),
        "points_min": min((a.get("points_min") for a in v2 if a.get("points_min") is not None), default=None),
        "all_last_games": len(finals),
        "all_last_avg": round(sum(a["all_last_rank"] for a in finals) / float(len(finals)), 2) if finals else None,
        "reversal": pct(sum(1 for a in finals if a["final_rank"] < a["all_last_rank"]), len(finals)),
        "avg_rank_hist": avg_hist,
        "vs_deal_in": tot("vs_deal_in"), "vs_ron": tot("vs_ron"),
        "vs_her_wins": tot("vs_her_wins"), "vs_her_tsumo": tot("vs_her_tsumo"),
        "vs_her_deal_in": tot("vs_her_deal_in"),
    }
