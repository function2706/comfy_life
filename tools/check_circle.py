"""相手の交友関係 (core/circle.py) が, 現実のラインに収まっているかを数える (A34).

段 1 (人と予定):
- 予定の多さ: 相手ごとに 1 年ぶん日締めを進め, 週あたりの予定の数 (平日 / 週末)・会う人の向き・予定の種類.
  目安: 週 0.5〜2 件ほど (社交的な性格・人付き合いの時期で多く). 苦手な人と会うのは 1 割ほどまで (ほぼ仕事の付き合い).
- 機嫌の偏り: 同じ相手を, 予定あり / なし (場面を重ねない) で 4 週ずつ進め, 機嫌・ストレス・寂しさの時間平均の差.
  目安: 機嫌の差は ±2 以内 (苦手な人がいても, 全体を大きく下げない).
段 3 (負の出来事と人の移り): 同じ 1 年で, 人の入れ替わり (加わる / 抜ける)・人数の幅・喧嘩 / 和解・言い寄る人のいる日の割合と
  連絡の数・元恋人からの連絡の数. 目安: 入れ替わりは年に数人〜十人ほど (人数は 3〜9 人に収まる). 喧嘩は年に 0〜2 回ほど.
  言い寄る人がいる日は 3 割以下・連絡は週 1〜2 回まで. 元恋人からの連絡は年に数回まで.
  機嫌の偏りは, 予定に加えて段 3 の出来事も「無い場合」(Circle.events_on = False) と比べる.
段 4 (恋愛): 同じ組み合わせを 1 年ずつ, あなたとの間柄の場面ごとに進めて, 誰かと付き合い始めた割合を数える.
  目安 (REMAINING の A34): 連絡先止まりで好かれていない → 2〜3 割ほど / 好かれている → その半分以下 /
  自覚ありで ふつうに接している → 1% 以下 (浮気) / 自覚ありで ご無沙汰・見立てが低い・機嫌が悪いがそろう → 数 % まで.
段 5 (縛り. core/bind.py. A77): 自覚ありの相手を, 前もって言われた予定に 縛らない / たまに (4 回に 1 回) / 毎回「行かないでほしい」
  の 3 つの遊び方 (聞きすぎも 0 / 日に 0.075 / 0.3 回) で進め, 機嫌・信頼の時間平均と, 予定をやめた・距離を置いた回数を比べる. 目安: たまに − 縛らない は機嫌 ±1.5 以内
  (バイアスをかけすぎない), 毎回 は機嫌か信頼がそれより下がる (一人で平気な性格ほど. 不満を言ったときだけ見る.
  機嫌の下げは一時的で平均に残りにくいので, 残るのは信頼と距離. 寄りかかる性格は幅を超えず, 何も起きないことがある).

段 6 (キャラどうしが会う. core/pairs.py. A78): 4 人を互いに知っている形 (好意 40 / 60 / 80 の組) にして 1 年進め,
  組の予定の数 (1 人あたり週)・喧嘩と和解・1 年後の好意・あなたの誘いの時間 (毎日 19〜21 時) がふさがっている日の割合を,
  キャラどうしの予定あり / なしで比べる. 目安: 組の予定は 1 人あたり週 0.1〜1 件・好意は 5〜95 に収まる・
  ふさがる日の割合の増え方は 5 ポイント以内 (あなたの約束に割り込みすぎない).

    python tools/check_circle.py
    python tools/check_circle.py --only6       # 段 6 だけ
    python tools/check_circle.py --days 364 --weeks 4 --seed 3 --runs 5
    python tools/check_circle.py --only5 --who cool   # 段 5 だけ (1 性格で 30 分ほど. 性格ごとに並べて流す)
"""
import argparse
import os
import random
import shutil
import statistics
import sys
import tempfile
from collections import Counter
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store, circle as C, lifetype  # noqa: E402

T0 = datetime(2026, 1, 5, 0, 0)             # 月曜
PERSONAS = ("amaenbo", "cool", "genki", "mukuchi", "hitonatsukko", "uchiki")
LIVES = ("office", "student", "shift", "service", "freelance", "night")


def variants(app, base):
    """性格 × 生活の型 (予定を作り直した) の組み合わせ. (名前, char, st)."""
    import copy
    for i, (pid, life) in enumerate([(p, l) for p in PERSONAS for l in LIVES]):
        c = copy.deepcopy(base)
        c["id"] = "v%d" % i
        c["persona_id"] = pid
        lifetype.assign(c, app.traits(c), seed="check%d" % i, type_id=life)
        app.chars[c["id"]] = c
        yield "%s/%s" % (pid, life), c, app.state(c["id"])


COUNT = Counter()


def _counting():
    """段 3 の出来事を数える (Circle のメソッドを包む)."""
    def wrap(name, key):
        real = getattr(C.Circle, name)

        def f(self, *a, **k):
            COUNT[key(a, k) if callable(key) else key] += 1
            return real(self, *a, **k)
        setattr(C.Circle, name, f)
    wrap("_join", "join")
    wrap("_leave", lambda a, k: "leave:" + a[5])
    wrap("_mend", "mend")
    wrap("_event", lambda a, k: "event:" + a[3]["kind"])
    real_after = C.Circle._after

    def after(self, char, st, r, x, now):
        p = self.person(char, st, x["pid"]) or {}
        q = (p.get("flags") or {}).get("quarrel")
        real_after(self, char, st, r, x, now)
        if (p.get("flags") or {}).get("quarrel") != q:
            COUNT["quarrel"] += 1
    C.Circle._after = after


def plans_year(app, char, st, days, stat=None):
    st.pop("circle", None)
    t0 = T0.timestamp()
    app.circle.rec(char, st, t0 - 86400)
    seen, out = set(), []
    alive, suitor_days = [], 0
    for d in range(days):
        t = t0 + d * 86400 + 60
        app.circle.daily(char, st, t)
        app.circle.step(char, st, t, t + 86400 - 120)          # その日の予定のあと・出来事 (日ごと. 効き目は数えない)
        r = st["circle"]
        alive.append(len(app.circle.alive(r)))
        suitor_days += any(p["kind"] == "suitor" for p in app.circle.alive(r))
        for p in r["plans"]:
            k = (p["t0"], p["pid"])
            if k not in seen:
                seen.add(k)
                out.append(p)
    if stat is not None:
        stat.update(alive_min=min(alive), alive_max=max(alive), suitor=suitor_days / float(days))
    return out


def bad_n(st, ps, app, char):
    return sum(1 for p in ps if (app.circle.person(char, st, p["pid"]) or {}).get("tone") in ("uneasy", "strained")) / 52.0


def mood_run(app, char, st, weeks, with_plans, seed):
    """weeks 週ぶん, 本人の 5 分刻み (_step) と日締めを進めて, 機嫌・ストレス・寂しさの平均."""
    random.seed(seed)
    st.pop("circle", None)
    st.pop("waves", None)
    st["params"].update(mood=60, stress=20, loneliness=30, boredom=35, affection=50, energy=80, satiety=70, hydration=70)
    real, real_fill = C.Circle.scene, C.Circle.fill_f
    if not with_plans:
        C.Circle.scene = lambda self, char, st, base, dt: base
        C.Circle.events_on = False
        C.Circle.fill_f = lambda self, char, st, t, pid: 1.0            # 予定が無ければ, ならしも無い
    t = T0.timestamp()
    acc = {"mood": [], "stress": [], "loneliness": []}
    try:
        for i in range(weeks * 7 * 288):
            t1 = t + 300
            if datetime.fromtimestamp(t).date() != datetime.fromtimestamp(t1).date():
                app.waves.daily(char, st, t1)
                app.circle.daily(char, st, t1)
            app._step(char, st, datetime.fromtimestamp(t + 150), 300 / 3600.0)
            app.circle.step(char, st, t, t1)                  # 予定のあとの仲の動き・言い寄る人 / 元恋人からの連絡 (段 3)
            if i % 12 == 0:
                for k in acc:
                    acc[k].append(st["params"].get(k, 0))
            t = t1
    finally:
        C.Circle.scene = real
        C.Circle.fill_f = real_fill
        C.Circle.events_on = True
    return {k: statistics.mean(v) for k, v in acc.items()}


SCENES = (("連絡先・好かれていない", False, 0, 30, (0.15, 0.35)),
          ("連絡先・好かれている", False, 0, 75, None),
          ("自覚あり・ふつう", True, 0, 75, (0.0, 0.01)),
          ("自覚あり・ご無沙汰がそろう", True, 3, 45, (0.0, 0.06)))


BIND_POL = (("縛らない", 0.0), ("たまに", 0.25), ("毎回", 1.0))
BIND_WHO = ("amaenbo", "genki", "cool")          # 寄りかかる / 中間 / 一人で平気 (性格の初めの献身度・依存度で)


def bind_run(app, char, st, weeks, q, seed):
    """段 5: 前もって言われた予定に, 割合 q で「行かないでほしい」と返しながら進める. 機嫌・信頼の平均と数."""
    random.seed(seed)
    pol = random.Random(seed * 31 + 1)
    for k in ("circle", "waves", "bind", "attach", "regard", "fight"):
        st.pop(k, None)
    st["params"].update(mood=60, stress=20, loneliness=30, boredom=35, affection=75, trust=60, energy=80, satiety=70, hydration=70)
    t = T0.timestamp()
    acc = {"mood": [], "trust": []}
    n = Counter()
    try:
        for i in range(weeks * 7 * 288):
            t1 = t + 300
            if datetime.fromtimestamp(t).date() != datetime.fromtimestamp(t1).date():
                app.waves.daily(char, st, t1)
                if pol.random() < q * 0.3:                  # 聞きすぎの「今何してる？ / 誰といたの？」も (縛る遊び方ほど)
                    app.bind.note_ask(char, st, t1)
                    n["ask"] += 1
                app.circle.daily(char, st, t1)
                n["cool"] += app.bind.cool(st, t1 + 1) and st["bind"].get("cool_n") != st["bind"]["cool"]
                if app.bind.cool(st, t1 + 1):
                    st["bind"]["cool_n"] = st["bind"]["cool"]
            app._step(char, st, datetime.fromtimestamp(t + 150), 300 / 3600.0)
            app.circle.step(char, st, t, t1)
            x = app.bind.open(char, st, t1)
            if x and "pol" not in x:
                x["pol"] = 1
                n["told"] += 1
                if pol.random() < q:
                    o, _ = app.bind.answer(char, st, "stay", t1, x)
                    n["stay"] += 1
                    n[o] += 1
            if i % 12 == 0:
                for k in acc:
                    acc[k].append(st["params"].get(k, 0))
            t = t1
    finally:
        pass
    return {k: statistics.mean(v) for k, v in acc.items()}, n


def binding(app, vs, a):
    """段 5: 遊び方 (縛らない / たまに / 毎回) で, 機嫌の時間平均の差を数える."""
    print("== 段 5 縛り (%d 週 × %d 回の平均. 自覚あり・家に行ける仲. 差は 縛らない との差)" % (a.weeks * 2, a.runs))
    real_aware = C.Circle.aware
    C.Circle.aware = lambda self, char, st: True
    ok = True
    try:
        for who in (a.who.split(",") if a.who else BIND_WHO):
            name, char, st = next(v for v in vs if v[0].startswith(who + "/office"))
            app.bonds.set_stage(char["id"], "visit")
            res = {}
            for pn, q in BIND_POL:
                rs = [bind_run(app, char, st, a.weeks * 2, q, a.seed + i) for i in range(a.runs)]
                m = {k: statistics.mean(x[0][k] for x in rs) for k in rs[0][0]}
                c = Counter()
                for _, cn in rs:
                    c.update(cn)
                res[pn] = (m, c)
            base = res["縛らない"][0]
            att = app.attach.view(char, st)
            print("%-16s (献身 %.0f・依存 %.0f)" % (name, att["devotion"], att["dependence"]))
            for pn, _ in BIND_POL:
                m, c = res[pn]
                print("   %-6s 機嫌 %5.1f (%+.2f) / 信頼 %5.1f (%+.2f) / 言われた %d・行かないで %d → やめた %d・早く帰る %d・断る %d・不満 %d / 聞きすぎ %d / 距離を置いた %d" % (
                    pn, m["mood"], m["mood"] - base["mood"], m["trust"], m["trust"] - base["trust"], c["told"], c["stay"],
                    c["drop"], c["early"], c["no"], c["fed_up"], c["ask"], c["cool"]))
            some = res["たまに"][0]["mood"] - base["mood"]
            every = res["毎回"][0]["mood"] - base["mood"]
            if abs(some) > 1.5:
                print("!! たまに縛るだけで, 機嫌の時間平均が ±1.5 を超えて動く")
                ok = False
            # 不満のたびの機嫌の下げは一時的で, 何週間もの平均には残りにくい. 残るのは信頼 (と距離). どちらかで下がればよい.
            # 寄りかかる性格 (我慢の幅が広い) は, 縛り続けても平気なことがある (幅を超えなければ何も起きない)
            t_some = res["たまに"][0]["trust"] - base["trust"]
            t_every = res["毎回"][0]["trust"] - base["trust"]
            if res["毎回"][1]["fed_up"] and every > some + 0.3 and t_every > t_some - 0.3:
                print("!! 縛り続けて不満を言うのに, 機嫌も信頼も, たまにより下がらない")
                ok = False
    finally:
        C.Circle.aware = real_aware
    return ok


def romance(app, vs, a):
    """段 4: 場面ごとに, 1 年で付き合い始めた割合 (自覚ありなら浮気)."""
    print("== 段 4 恋愛 (%d 日 × %d 回. 場面ごとに 1 年で付き合い始めた割合)" % (a.days, a.years))
    real_aware, real_neg = C.Circle.aware, C.Circle._neglect
    ok, res = True, {}
    try:
        for name, aware, neg, aff, rng in SCENES:
            C.Circle.aware = lambda self, char, st, _v=aware: _v
            C.Circle._neglect = lambda self, char, st, now, _v=neg: _v
            n = hit = 0
            for i in range(a.years):
                for vname, char, st in vs:
                    st["params"]["affection"] = aff
                    st["params"]["mood"] = 40 if neg >= 3 else 60
                    st.pop("circle", None)
                    t0 = T0.timestamp()
                    app.circle.rec(char, st, t0 - 86400)
                    got = False
                    for d in range(a.days):
                        t = t0 + d * 86400 + 60
                        app.circle.daily(char, st, t)
                        app.circle.step(char, st, t, t + 86400 - 120)
                        st["params"]["affection"] = aff
                        got = got or bool(st["circle"].get("partner"))
                    n += 1
                    hit += got
            frac = hit / float(n)
            res[name] = frac
            print("%-24s %5.1f%% (%d/%d)" % (name, frac * 100, hit, n))
            if rng and not (rng[0] <= frac <= rng[1]):
                print("!! 目安 %.0f〜%.0f%% から外れている" % (rng[0] * 100, rng[1] * 100))
                ok = False
        if res["連絡先・好かれている"] > res["連絡先・好かれていない"] * 0.5 + 0.02:
            print("!! 好かれているのに, ほかの人と付き合い始めやすい (半分以下が目安)")
            ok = False
    finally:
        C.Circle.aware, C.Circle._neglect = real_aware, real_neg
    return ok


def pairs_year(app, vs, a):
    """段 6: キャラどうしの予定あり / なしで 1 年. 組の予定の数・喧嘩・好意・あなたの誘いの時間がふさがる割合."""
    from core import pairs as PM
    pick = [vs[i] for i in (0, 9, 19, 29)]
    ids = [c["id"] for _, c, _ in pick]
    affs = (40, 60, 80, 60, 80, 40)
    real = app.pairs
    cnt = Counter()
    rq, rm = PM.Pairs._quarrel, PM.Pairs._mend_day

    def q(self, *x, **k):
        cnt["quarrel"] += 1
        return rq(self, *x, **k)

    def m(self, char, st, b, kk, t):
        had = kk.get("q")
        rm(self, char, st, b, kk, t)
        cnt["mend"] += bool(had and not kk.get("q"))
    PM.Pairs._quarrel, PM.Pairs._mend_day = q, m
    res = {}
    print("== 段 6 キャラどうしが会う (%d 日. 4 人, 組の好意 %s)" % (a.days, "/".join(map(str, affs))))
    for on in (False, True):
        random.seed(a.seed)
        cnt.clear()
        app.pairs = real if on else None
        k = 0
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                for x, y in ((ids[i], ids[j]), (ids[j], ids[i])):
                    rels = {kk: dict(v) for kk, v in (app.relations.get(x) or {}).items()}
                    rels[y] = {"knows": True, "kind": "", "affinity": affs[k]}
                    app.save_relations(x, rels)
                k += 1
        t0 = T0.timestamp()
        for _, c, st in pick:
            st.pop("circle", None)
            st.pop("pair", None)
            app.circle.rec(c, st, t0 - 86400)
        busy, seen = 0, set()
        for d in range(a.days):
            t = t0 + d * 86400 + 60
            for _, c, st in pick:
                app.circle.daily(c, st, t)
                app.circle.step(c, st, t, t + 86400 - 120)
                ev = t - 60 + 19 * 3600
                busy += bool(app.circle.plan_over(c, st, ev, ev + 2 * 3600))
                for x in st["circle"]["plans"]:
                    if x.get("pair"):
                        seen.add(x["pair"])
        wk = a.days / 7.0
        fa = [round(app.relation(x, y)["affinity"], 1) for x in ids for y in ids if x != y]
        res[on] = busy / float(a.days * len(pick))
        if on:
            print("組の予定 %d 件 (1 人あたり週 %.2f)・喧嘩 %d・和解 %d・1 年後の好意 %s" % (
                len(seen), 2 * len(seen) / (wk * len(pick)), cnt["quarrel"], cnt["mend"], sorted(fa)))
    app.pairs = real
    PM.Pairs._quarrel, PM.Pairs._mend_day = rq, rm
    per = 2 * len(seen) / (a.days / 7.0 * len(pick))
    d = res[True] - res[False]
    print("あなたの誘いの時間 (19〜21 時) がふさがる日: なし %.1f%% → あり %.1f%% (差 %+.1f ポイント)" % (100 * res[False], 100 * res[True], 100 * d))
    ok = 0.1 <= per <= 1.0 and all(5 < v < 95 for v in fa) and d <= 0.05
    if not ok:
        print("!! 段 6 が目安を外れた (組の予定 週 0.1〜1 件 / 好意 5〜95 / ふさがる日の増え 5 ポイント以内)")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=364)
    ap.add_argument("--weeks", type=int, default=4)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--runs", type=int, default=5)          # 機嫌の偏りを平均する回数
    ap.add_argument("--years", type=int, default=3)         # 段 4 の場面ごとに, 組み合わせを何年ぶん回すか
    ap.add_argument("--only4", action="store_true")         # 段 4 だけ数える
    ap.add_argument("--only5", action="store_true")         # 段 5 (縛り) だけ数える
    ap.add_argument("--only6", action="store_true")         # 段 6 (キャラどうしが会う) だけ数える
    ap.add_argument("--who", default="")                    # 段 5 の性格 (カンマで. 並べて流すとき)
    a = ap.parse_args()
    random.seed(a.seed)
    tmp = tempfile.mkdtemp(prefix="kurashi_check_")
    store.DATA = tmp
    ok = True
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("交友関係の確かめ")
        print("== 予定の多さ (%d 日)" % a.days)
        rates, tones_all, by_rate = [], Counter(), []
        base = next(iter(app.chars.values()))
        vs = list(variants(app, base))
        if a.only6:
            ok = pairs_year(app, vs, a)
            print("OK" if ok else "NG")
            return 0 if ok else 1
        if a.only4 or a.only5:
            ok = romance(app, vs, a) if a.only4 else binding(app, vs, a)
            print("OK" if ok else "NG")
            return 0 if ok else 1
        _counting()
        stage3 = []
        for name, char, st in vs:
            COUNT.clear()
            stat = {}
            ps = plans_year(app, char, st, a.days, stat)
            stage3.append((name, dict(COUNT), stat))
            wk = a.days / 7.0
            we = sum(1 for p in ps if datetime.fromtimestamp(p["t0"]).weekday() >= 5)
            tones = Counter((app.circle.person(char, st, p["pid"]) or {}).get("tone") for p in ps)
            tones_all.update(tones)
            kinds = Counter(p["kind"] for p in ps)
            r = len(ps) / wk
            rates.append(r)
            by_rate.append((r + bad_n(st, ps, app, char) * 0.5, name, char, st))
            print("%-22s 週 %.2f 件 (週末 %.2f) / 人 %d / 向き %s / 種類 %s" % (
                name, r, we / wk, len(st["circle"]["people"]),
                dict(tones), dict(kinds)))
        bad = sum(tones_all[k] for k in ("uneasy", "strained")) / float(max(1, sum(tones_all.values())))
        print("全体: 週 %.2f 件 (%.2f〜%.2f) / 苦手な人と会う割合 %.1f%%" % (statistics.mean(rates), min(rates), max(rates), bad * 100))
        if not (0.4 <= statistics.mean(rates) <= 2.0 and max(rates) <= 3.0):
            print("!! 予定の多さが目安 (週 0.5〜2 件ほど) から外れている")
            ok = False
        if bad > 0.15:
            print("!! 苦手な人と会う割合が多い")
            ok = False

        print("== 段 3 の出来事 (%d 日)" % a.days)
        yr = a.days / 365.0
        tot = Counter()
        for name, cnt, stat in stage3:
            tot.update(cnt)
            print("%-22s 人 %d〜%d / 加わる %d・抜ける %d / 喧嘩 %d・和解 %d / 言い寄る人のいる日 %.0f%%・連絡 %d / 元恋人の連絡 %d" % (
                name, stat["alive_min"], stat["alive_max"], cnt.get("join", 0),
                sum(v for k, v in cnt.items() if k.startswith("leave:")), cnt.get("quarrel", 0), cnt.get("mend", 0),
                stat["suitor"] * 100, cnt.get("event:pester", 0), cnt.get("event:ex", 0)))
        n = float(len(stage3)) * yr
        sui = statistics.mean(s["suitor"] for _, _, s in stage3)
        print("全体 (1 人・1 年あたり): 加わる %.1f・抜ける %.1f / 喧嘩 %.2f・和解 %.2f / 言い寄る人のいる日 %.0f%%・連絡 %.1f / 元恋人の連絡 %.1f" % (
            tot["join"] / n, sum(v for k, v in tot.items() if k.startswith("leave:")) / n, tot["quarrel"] / n, tot["mend"] / n,
            sui * 100, tot["event:pester"] / n, tot["event:ex"] / n))
        if min(s["alive_min"] for _, _, s in stage3) < 2 or max(s["alive_max"] for _, _, s in stage3) > C.PEOPLE_MAX:
            print("!! 人数が 2〜%d 人から外れている" % C.PEOPLE_MAX)
            ok = False
        if tot["quarrel"] / n > 2.0 or sui > 0.3 or tot["event:ex"] / n > 6:
            print("!! 段 3 の出来事が多い (喧嘩 年 2 回 / 言い寄る人のいる日 3 割 / 元恋人の連絡 年 6 回 まで)")
            ok = False

        if a.years:                                     # --years 0 で段 4 の数えを飛ばす (機嫌の偏りだけ見たいとき)
            ok &= romance(app, vs, a)
        ok &= binding(app, vs, a)

        print("== 機嫌の偏り (%d 週 × %d 回の平均. 予定・段 3 の出来事あり − なし. 予定の多い人・苦手な人とよく会う人・言い寄る人 / 元恋人のいる人)"
              % (a.weeks, a.runs))
        diffs = []
        picks = sorted(by_rate, key=lambda x: -x[0])[:4]                          # 予定の多い人・苦手な人とよく会う人
        for kind in ("suitor", "ex"):                                              # 言い寄る人・元恋人がいる人 (段 3)
            more = [x for x in by_rate if x not in picks and any(p["kind"] == kind for p in app.circle._extra_people(x[2], [], 0))]
            if more:
                picks.append(more[0])
        for _, name, char, st in picks:
            # 4 週・週 1 件ほどでは予定の数のくじで差がぶれる (同じ相手で 3 件 / 8 件) ので, seed を変えて平均する
            ws = [mood_run(app, char, st, a.weeks, True, a.seed + i) for i in range(a.runs)]
            ns = [mood_run(app, char, st, a.weeks, False, a.seed + i) for i in range(a.runs)]
            w = {k: statistics.mean(x[k] for x in ws) for k in ws[0]}
            n = {k: statistics.mean(x[k] for x in ns) for k in ns[0]}
            d = {k: w[k] - n[k] for k in w}
            diffs.append(d["mood"])
            print("%-22s 機嫌 %+.2f / ストレス %+.2f / 寂しさ %+.2f (なし: 機嫌 %.1f)" % (
                name, d["mood"], d["stress"], d["loneliness"], n["mood"]))
        if max(abs(x) for x in diffs) > 2.0:
            print("!! 機嫌の時間平均の差が ±2 を超えている")
            ok = False
        print("OK" if ok else "NG")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
