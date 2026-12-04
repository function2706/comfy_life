"""キャラどうしが会う・仲が動く (あなたを介さずに. A78 段 1).

キャラどうしの関係 (engine.relation: a から見た b の knows / affinity) を, 本人どうしの付き合いで動かす.
数値は画面に出さない. あなたが知るのは, 裏の予定からだけ出る話・断る理由・ばったり・愚痴 (作り事はしない).

予定: 互いに知っている (knows が両向き) 二人で, circle の予定 (st.circle.plans) と同じ形の予定を, 二人の両方に写しで入れる.
- 写しは {t0, t1, pid: "c:<相手>", place, kind, made, pair: "<a>|<b>|<t0>"}. pid が "c:" で始まるのが, 登録キャラとの予定.
  circle の予定の読み手 (場面 scene・断る理由 appoint_plan・前もって言う bind・ばったり spot_here・話 tell) がそのまま拾う.
- 作るのは, id の小さいほうの日締め (circle.daily の新しい日) だけ (組ごとに一度. 開き直し・追いつきで二重にならない).
  遡及: 過去の予定は作らない (この版で初めての日締めから).
- 起きやすさ: 週に PAIR_WEEK × 好意 (両向きの平均. 30 以下なら会わない) × 二人の性格の approach × 二人の生活の波,
  本人 (作る側) の休みの日に寄せる (circle.rate と同じ割り振り). 知っている相手が多いほど一組あたりは減る (√人数で割る).
  喧嘩してまだ和解していない組は作らない. くじだけで, 確定させない.
- 時刻・行き先: 作る側の circle._slot で探し, 相手も空いていて (circle._free) あなたとの約束・ほかの予定と重ならない (circle._clash)
  ときだけ. 行き先は友達と会うときの候補 (circle._place).
- 流れる: 始まる時刻に, どちらかが予定の場面でない (風邪・あなたと会っている・泊まり など. engine.scene_at の source が circle でない)
  なら, 二人の写しを両方消す. どちらかの写しを消すとき (circle.drop: あなたとの約束に合わせた・行かないでほしい など) も両方消す.

仲の動き (after: 予定が終わって, それぞれの写しで自分から見た向きを動かす. bonds.realize は通さない: あなたとの交流ではない):
- 揺らぎ uniform(-2.0, 2.0) + 組の相性 (決まった形のくじ pair:<a>:<b>. ±TILT) + その時の機嫌・ストレス. 必ず深まらない.
  0 / 100 から EDGE の内では, 端へ向かう動きを (端までの距離 / EDGE) 倍に (張り付かない).
- 喧嘩: 会うたびに QUARREL_P × (1 + ストレス・機嫌の悪さ) × (1 + どちらかが相手を恋敵と見ている bonds.rival_w).
  好意の高低では決めない (仲がいいほど喧嘩しない, としない). 喧嘩は組で一度だけ決めて (最初に処理した側), 二人の写しにそろえる.
  喧嘩したら両向きとも好意が 8〜15 下がり, 和解するまで予定を作らない. 喧嘩した側の機嫌・ストレス (circle.QUARREL_FX) と,
  あなたへの愚痴 (「話そう」の理由 fight. circle.confide) が出ることがある.
- 和解 (daily): 喧嘩から MEND_AFTER 日たつと, 日ごとに MEND_P (MEND_SLOW 日を過ぎると MEND_P_LATE) のくじ. 和解で両向き +5〜12.
  こじれたまま疎遠になることもある (くじが当たらない間).
- 会わない日 (daily): 好意は, 初めて触れたときの値 (anchor. ユーザーが設定した関係の重み) へ日に ANCHOR_K ずつ寄る.
  COOL_DAYS 日会っていなければ, さらに 50 へ COOL_K ずつ寄る. 仲のいい組 (60 以上) は, まれに連絡しあって少し揺れる.

記録: st["pair"][相手] = {a: anchor, last: 最後に会った, q: 喧嘩した時刻 (和解まで), m: 和解した時刻}. 向きごと (自分から見た相手).
バイアスの確かめ: tools/check_circle.py の段 6 (組ごとの好意が張り付かない・平均がほぼ動かない・喧嘩の頻度・あなたの誘いが断られる割合).
"""
import math
import random
from datetime import datetime, timedelta

from .circle import DAY_W, QUARREL_FX, WAVE_MEAN, WAVE_W

PAIR_WEEK = 0.6             # 組で会う多さの基準 (週あたり. 好意 70 で 1 倍)
AFF_LO = 30.0               # 好意 (両向きの平均) がこれ以下の組は会わない
TILT = 0.3                  # 組の相性 (会うたびの好意の動きの傾き. 決まった形のくじ)
EDGE = 15.0                 # 0 / 100 からこの幅の内では, 端へ向かう動きを小さくする
QUARREL_P = 0.02            # 会ったときに喧嘩する (基準)
QUARREL_DROP = (8.0, 15.0)
MEND_AFTER = 2              # 喧嘩から何日たてば和解のくじを引くか
MEND_P, MEND_SLOW, MEND_P_LATE = 0.08, 30, 0.015
MEND_UP = (5.0, 12.0)
ANCHOR_K = 0.005            # 初めの値へ寄る速さ (日あたり)
COOL_DAYS, COOL_K = 30, 0.005
TALK_P = 0.1                # 仲のいい組が会わない日に連絡しあう (日あたり)
FIGHT_TALK_P = 0.5          # 喧嘩のあと, あなたに愚痴を言う (好感度が低ければ 0.3 倍)
KINDS = ("meal", "hang", "hang", "drink")
TRY = 3


def pair_key(a, b):
    return "|".join(sorted((a, b)))


def peer_of(pid):
    """予定の pid が登録キャラ (c:<id>) なら, その id."""
    return pid[2:] if isinstance(pid, str) and pid.startswith("c:") else None


class Pairs:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ 値
    def known(self, cid):
        """cid と互いに知っている, このワールドのキャラ."""
        app = self.app
        return [b for b in app.chars if b != cid and app.relation(cid, b)["knows"] and app.relation(b, cid)["knows"]]

    def rec(self, st, b, now=None):
        """自分から見た b の記録 (初めて触れたときの好意を anchor に)."""
        r = st.setdefault("pair", {})
        k = r.get(b)
        if k is None:
            k = r[b] = {"a": None}
        return k

    def _anchor(self, cid, st, b):
        k = self.rec(st, b)
        if k.get("a") is None:
            k["a"] = round(self.app.relation(cid, b)["affinity"], 1)
        return float(k["a"])

    def mean_aff(self, a, b):
        return (self.app.relation(a, b)["affinity"] + self.app.relation(b, a)["affinity"]) / 2.0

    def tilt(self, a, b):
        return random.Random("pair:%s" % pair_key(a, b)).uniform(-TILT, TILT)

    def quarreling(self, st, b):
        return bool((st.get("pair") or {}).get(b, {}).get("q"))

    def week(self, a, b):
        """組で会う見込み (週あたり. 作る側の割り振りの前)."""
        app = self.app
        m = self.mean_aff(a, b)
        if m <= AFF_LO:
            return 0.0
        f = min(1.6, (m - AFF_LO) / 40.0)
        ca, cb = app.chars[a], app.chars[b]
        ap = math.sqrt(max(0.5, min(1.6, float(app.traits(ca).get("approach", 1)))) *
                       max(0.5, min(1.6, float(app.traits(cb).get("approach", 1)))))
        return PAIR_WEEK * f * ap / math.sqrt(max(1, len(self.known(a))))

    def week_of(self, cid):
        """cid が組で会う見込みの合計 (週あたり. circle.in_share のならしに足す)."""
        if cid not in self.app.chars:
            return 0.0
        return sum(self.week(cid, b) for b in self.known(cid))

    # ------------------------------------------------------------------ 予定を作る
    def make_day(self, char, st, r, day, now):
        """circle.daily の新しい日: id の小さいほうとして, 知っている相手との予定を作る (くじ)."""
        app, circle = self.app, self.app.circle
        a = char["id"]
        if a not in app.chars:
            return []
        out = []
        for b in self.known(a):
            if b < a or self.quarreling(st, b) or self.quarreling(app.state(b), a):
                continue
            w = self.week(a, b)
            if w <= 0:
                continue
            wave = 1.0
            for c in (a, b):
                wave *= math.sqrt(WAVE_W.get(app.waves.period(app.chars[c], app.state(c)), 1.0) / WAVE_MEAN)
            monday = day - timedelta(days=day.weekday())
            tot = sum(DAY_W[circle.day_off(char, monday + timedelta(days=i))] for i in range(7))
            if random.random() >= min(0.6, w * wave * DAY_W[circle.day_off(char, day)] / tot):
                continue
            x = self._add(char, st, r, b, day, now)
            if x:
                out.append(x)
        return out

    def _add(self, char, st, r, b, day, now):
        app, circle = self.app, self.app.circle
        cb, sb = app.chars[b], app.state(b)
        rb = circle.rec(cb, sb, now)
        minor = circle._minor(char) or circle._minor(cb)
        kinds = [k for k in KINDS if not (k == "drink" and minor)]
        for _ in range(TRY):
            kind = random.choice(kinds)
            slot = circle._slot(char, st, day, kind, now)
            if not slot:
                continue
            t0, t1 = slot
            if not circle._free(cb, t0 - 1800, t1) or circle._clash(cb, sb, t0, t1):
                continue
            place = circle._place({}, kind, datetime.fromtimestamp(t0), datetime.fromtimestamp(t1 - 60))
            if not place:
                continue
            key = "%s|%d" % (pair_key(char["id"], b), int(t0))
            base = {"t0": t0, "t1": t1, "place": place, "kind": kind, "made": now, "pair": key}
            xa = dict(base, pid="c:" + b)
            xb = dict(base, pid="c:" + char["id"])
            host = app.visitmark.pair_home(char, cb, self.mean_aff(char["id"], b)) if getattr(app, "visitmark", None) else None
            if host:                        # どちらかの家で会う (A85): 家主の写しに home, 来る側に at
                (xa if host == char["id"] else xb)["home"] = True
                (xb if host == char["id"] else xa)["at"] = host
            r["plans"].append(xa)
            r["plans"].sort(key=lambda y: y["t0"])
            rb["plans"].append(xb)
            rb["plans"].sort(key=lambda y: y["t0"])
            app.save_state(b)
            app.trace.add("pairs", "キャラどうしの予定ができた: %s と%s" % (b, kind), char["id"], now, at=t0, until=t1, place=place)
            return xa
        return None

    # ------------------------------------------------------------------ 写しをそろえる
    def twin(self, char, x):
        """相手側の写し (無ければ None) と相手の id."""
        b = peer_of(x.get("pid"))
        if not b or b not in self.app.chars:
            return None, b
        sb = self.app.state(b)
        for y in (sb.get("circle") or {}).get("plans") or []:
            if y.get("pair") == x.get("pair"):
                return y, b
        return None, b

    def drop_twin(self, char, x, why):
        """片方の写しを消した: 相手の写しも消す."""
        y, b = self.twin(char, x)
        if y is None:
            return
        sb = self.app.state(b)
        sb["circle"]["plans"].remove(y)
        self.app.save_state(b)
        self.app.trace.add("pairs", "相手の予定も流れた", b, datetime.now().timestamp(), at=y["t0"], why=why)

    def check_start(self, char, st, x, now):
        """始まる時刻: 二人とも予定の場面か. どちらかがふさがっていれば, 二人の写しを消す. 消したら True."""
        if x.get("go"):
            return False
        app = self.app
        y, b = self.twin(char, x)
        if y is None or b not in app.chars:
            app.circle.drop(char, st, x, "相手の予定が無い")
            return True
        t = max(x["t0"], min(now, x["t1"] - 60))
        dt = datetime.fromtimestamp(t)
        sa = app.scene_at(char, st, dt)
        sb = app.scene_at(app.chars[b], app.state(b), dt)
        if sa.get("source") != "circle" or sb.get("source") != "circle":
            app.circle.drop(char, st, x, "どちらかの都合で流れた")
            return True
        x["go"] = y["go"] = True
        app.save_state(b)
        return False

    # ------------------------------------------------------------------ 会ったあと
    def after(self, char, st, x, now):
        """予定が終わった (自分の写し): 自分から見た相手への好意が揺らぐ. 喧嘩は組で一度だけ決める."""
        app = self.app
        a = char["id"]
        y, b = self.twin(char, x)
        if not b or b not in app.chars:
            return
        k = self.rec(st, b)
        self._anchor(a, st, b)
        k["last"] = x["t1"]
        fresh = now - x["t1"] < 3600
        if "q" not in x:                         # 先に処理した側が, 組の喧嘩を決める
            q = random.random() < self.quarrel_p(a, b, now)
            x["q"] = q
            if y is not None:
                y["q"] = q
                app.save_state(b)
        if x["q"]:
            self._quarrel(char, st, b, x, now, fresh)
            return
        p = st["params"]
        d = random.uniform(-2.0, 2.0) + self.tilt(a, b) + (p.get("mood", 50) - 50) / 50.0 * 0.6 \
            - max(0.0, p.get("stress", 30) - 60) / 40.0 * 0.8
        aff = app.relation(a, b)["affinity"]
        d *= min(1.0, (100.0 - aff) / EDGE) if d > 0 else min(1.0, aff / EDGE)     # 端に近いほど動きにくい (張り付かない)
        app.change_affinity(a, b, round(d, 2))
        app.trace.add("pairs", "会ったあと, %s への好意が動いた" % b, a, now, d=round(d, 2))

    def quarrel_p(self, a, b, now):
        app = self.app
        f = 1.0
        for c in (a, b):
            p = app.state(c)["params"]
            f += max(0.0, p.get("stress", 30) - 50) / 50.0 * 0.6 + max(0.0, 45 - p.get("mood", 50)) / 45.0 * 0.5
        rv = max(app.bonds.rival_w(a, b, now), app.bonds.rival_w(b, a, now))
        return QUARREL_P * f * (1 + rv)

    def _quarrel(self, char, st, b, x, now, fresh):
        app = self.app
        a = char["id"]
        app.change_affinity(a, b, -round(random.uniform(*QUARREL_DROP), 1))
        self.rec(st, b)["q"] = x["t1"]
        if fresh:
            app.circle._fx(char, st, QUARREL_FX, now, "キャラと喧嘩した: %s" % b)
            aff = st["params"].get("affection", 50)
            if random.random() < FIGHT_TALK_P * (0.3 if aff < 35 else 1.0):
                app.circle.rec(char, st)["talk"] = {"why": "fight", "t": now, "pid": "c:" + b}
        app.trace.add("pairs", "キャラと喧嘩した: %s" % b, a, now)

    # ------------------------------------------------------------------ 日締め
    def daily(self, char, st, t):
        """日締め (circle の段 3 の日締めから. 日に一度): 和解のくじ (id の小さいほう)・初めの値へ寄る・会わない組は 50 へ・連絡しあう."""
        app = self.app
        a = char["id"]
        if a not in app.chars:
            return
        for b in self.known(a):
            k = self.rec(st, b)
            anchor = self._anchor(a, st, b)
            if k.get("q") and b > a:
                self._mend_day(char, st, b, k, t)
            aff = app.relation(a, b)["affinity"]
            d = (anchor - aff) * ANCHOR_K
            last = float(k.get("last") or 0)
            if last and (t - last) / 86400.0 > COOL_DAYS:
                d += (50.0 - aff) * COOL_K
            if not k.get("q") and self.mean_aff(a, b) >= 60 and random.random() < TALK_P:
                d += random.uniform(-0.6, 0.9)
            if abs(d) >= 0.005:
                app.change_affinity(a, b, round(d, 3))

    def _mend_day(self, char, st, b, k, t):
        app = self.app
        days = (t - float(k["q"])) / 86400.0
        if days < MEND_AFTER:
            return
        if random.random() >= (MEND_P if days < MEND_SLOW else MEND_P_LATE):
            return
        a = char["id"]
        sb = app.state(b)
        kb = self.rec(sb, a)
        for c, s, o, kk in ((a, st, b, k), (b, sb, a, kb)):
            app.change_affinity(c, o, round(random.uniform(*MEND_UP), 1))
            kk.pop("q", None)
            kk["m"] = t
        app.save_state(b)
        app.trace.add("pairs", "キャラと和解した: %s" % b, a, t, days=round(days, 1))

    def feel_pair(self, a, b):
        """二人一緒の様子 (どちらかが苦手なら uneasy / どちらも好きなら warm / ほかは plain). peers.together と同じ決め方."""
        from .peers import band
        fa, fb = band(self.app.relation(a, b)["affinity"]), band(self.app.relation(b, a)["affinity"])
        return "uneasy" if "uneasy" in (fa, fb) else "warm" if fa == fb == "warm" else "plain"
