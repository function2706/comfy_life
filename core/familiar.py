"""付き合いが長くなると慣れる (A118. 核心はデートのマンネリ防止).

新しく持つ値は 3 つだけで, あとは今の値への掛け目:
- なじみ (st["nazumi"] = {h, t}): 一緒に起きて過ごした時間の積み重ね (時間). ゆっくり増え, ほとんど戻らない (半分に薄れるまで NAZUMI_HALF_D 日).
  nazumi() = 1 − exp(−h / NAZUMI_H) の 0〜1. 新鮮さ (core/waves.py の fresh. 日〜週) とは別の長さ.
- デートの中身ごとの飽き (st["dtire"][key] = {v, t}): 一緒に過ごす所 (外の行き先 place:<id> / 相手の家 home:her / あなたの家 home:me)
  ごとに, その日初めてそこで過ごすと 1 足す. 日〜週で薄れる (半分に DATE_HALF_D 日 × 退屈しやすさ × 個人の揺らぎ).
  その日の前の値 (prev) を st["date_now"] に置き, そのデートの照れ・ドキドキ・機嫌の上がりに date_k を掛ける.
  好きな行き先 (appoint.remember の place_fun) は飽きにくく, 誕生日・記念日は掛けない. 飽きが溜まると「たまには違う所に」と言うことがある.
- いつもの会い方 (st["meet_gap"]): 交流した日の間隔 (日) の指数平均. 会わないと冷める・音沙汰がないの始まりは, これより空いたぶん (overdue).

効き目 (どれも 0 にはしない・必ずそうなる道は作らない):
- 照れ・ドキドキの上がり (engine.apply_effects): blush_k = 1 − (1 − 底) × なじみ × (1 − 新鮮さの戻り). 底は照れやすさ (gain.shyness) と個人のくじ.
  × date_k (デート中).
- 機嫌の上がり (デート中): × date_k.
- 好感度の上がり (bonds.realize): gain_k = 1 − 0.5 × なじみ × 高さ ((好感度 − 40) / 60). 下がりは鈍くしない.
- 好感度の下がり (engine.apply_effects): drop_k. 一回の大きさは高いほど少し抑え (70 を超えると最大 3 割), 根に持ちやすさ・機嫌・
  思われている度・最近の流れ・くじで散らす (下がらないこともある). 積み重なれば下がる.
- 見立ての印 (regard.sign): 悪い印はなじみで重く (× 1 + 0.4 × なじみ), 良い印は小さく (× 1 − 0.3 × なじみ). 小さなことが響く.
"""
import math
import random
from datetime import date, datetime

from . import traitvar

NAZUMI_H = 120.0           # なじみ 0.63 になる, 一緒に起きて過ごした時間 (時間. 3 時間のデートで 40 回ほど)
NAZUMI_HALF_D = 240.0      # 積み重ねが半分に薄れる日数 (ほとんど戻らない)
DATE_HALF_D = 10.0         # 中身ごとの飽きが半分に薄れる日数 (退屈しやすさ 1・揺らぎ 0 の人)
DATE_K = 0.35              # 飽き 1 あたりの鈍り (date_k = 1 / (1 + DATE_K × 飽き))
WANT_NEW_K = 0.12          # 「たまには違う所に」と言う見込み: 飽き 1.5 を超えた 1 あたり (上限 0.4)
GAP_K = 0.25               # いつもの会い方の覚え方 (指数平均の重み)
GAP_INIT = 3.0             # 覚える前のいつもの間隔 (日. 以前の一律の cool_after_days と同じ)
BLUSH_FLOOR = 0.4          # 照れ・ドキドキの底 (照れやすさ 1・揺らぎ 0 の人)

# セリフ (性格プリセットに同じキーがあればそちら)
LINES = {"fam.want_new": "最近、同じ所ばかりですね。……たまには、違う所にも行ってみたいです。"}
SCENE_LABEL = {"fam.want_new": "同じ所でのデートが続いて, たまには違う所に行きたいと言う"}


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


class Familiar:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ なじみ
    def nazumi(self, st, now):
        r = st.get("nazumi") or {}
        h = float(r.get("h", 0.0)) * 0.5 ** (max(0.0, now - float(r.get("t", now))) / 86400.0 / NAZUMI_HALF_D)
        return 1.0 - math.exp(-h / NAZUMI_H)

    def add(self, st, t, h):
        """一緒に起きて過ごした h 時間 (bonds.log_with から)."""
        r = st.get("nazumi") or {}
        old = float(r.get("h", 0.0)) * 0.5 ** (max(0.0, t - float(r.get("t", t))) / 86400.0 / NAZUMI_HALF_D)
        st["nazumi"] = {"h": round(old + h, 3), "t": t}

    # ------------------------------------------------------------------ デートの中身ごとの飽き
    def date_key(self, cid, mode, now):
        """いま一緒に過ごしている所 (中身). 同居の家で一緒にいるのはデートではない (None)."""
        if mode == "visit":
            return "home:her"
        if mode == "guest":
            return "home:me"
        if mode != "meet":
            return None
        app = self.app
        oc, ov = app.outing_now(now)
        pl = app.activity.outing_place(ov) if oc == cid and ov else None
        if not pl:
            try:
                pl = app.geo.where(now)
            except Exception:
                pl = None
        return "place:%s" % (pl or "out")

    def half(self, char):
        rate = _clamp(float((self.app.traits(char).get("rate") or {}).get("boredom", 1.0)), 0.6, 1.6)
        return DATE_HALF_D * rate * math.exp(0.3 * traitvar.unit(char.get("id", ""), "date_half"))

    def tire_v(self, char, st, key, now):
        x = (st.get("dtire") or {}).get(key) or {}
        return float(x.get("v", 0.0)) * 0.5 ** (max(0.0, now - float(x.get("t", now))) / 86400.0 / self.half(char))

    def mark(self, char, st, mode, now):
        """一緒に過ごしている (log_with から): その日初めての所なら, 飽きを 1 足し, その前の値をそのデートの値にする.
        飽きが溜まっていれば「たまには違う所に」と言うことがある (言ったら True)."""
        key = self.date_key(char["id"], mode, now)
        return self.mark_key(char, st, key, now) if key else False

    def mark_key(self, char, st, key, now):
        """中身 key で一緒に過ごしている (その日初めてなら数える). 言い出したら True."""
        day = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
        dn = st.get("date_now") or {}
        if dn.get("day") == day and dn.get("key") == key:
            return False
        prev = self.tire_v(char, st, key, now)
        rec = st.setdefault("dtire", {})
        rec[key] = {"v": round(prev + 1.0, 3), "t": now}
        for k in [k for k in rec if k != key and self.tire_v(char, st, k, now) < 0.05]:
            rec.pop(k)                           # 薄れきったものは捨てる
        st["date_now"] = {"day": day, "key": key, "prev": round(prev, 3)}
        trace = getattr(self.app, "trace", None)
        if trace:
            trace.add("familiar", "デートの中身の飽き", char["id"], now, key=key, prev=round(prev, 2), like=round(self.like(st, key), 2))
        return self._want_new(char, st, key, prev, now)

    def like(self, st, key):
        """好きな行き先 (一緒に行って楽しかった所. appoint.remember の place_fun) ほど飽きにくい: 0〜1."""
        if not key.startswith("place:"):
            return 0.0
        return _clamp(float((st.get("place_fun") or {}).get(key[6:], 0.0)) / 10.0, 0.0, 1.0)

    def special(self, char, st, now):
        try:
            return bool(self.app.anniv.events_on(char, st, datetime.fromtimestamp(now).date()))
        except Exception:
            return False

    def date_k(self, char, st, now):
        """いまのデートの反応の掛け目 (0.4〜1). デート中でなければ 1."""
        dn = st.get("date_now") or {}
        if dn.get("day") != datetime.fromtimestamp(now).strftime("%Y-%m-%d"):
            return 1.0
        if self.date_key(char["id"], self.app.bonds.mode(char["id"], now), now) != dn.get("key"):
            return 1.0
        if self.special(char, st, now):
            return 1.0
        return self.k_of(st, dn)

    def k_of(self, st, dn):
        """その日のデートの値 (date_now) からの掛け目: 好きな所ほど飽きにくい."""
        v = float(dn.get("prev", 0.0)) * (1 - 0.5 * self.like(st, dn["key"]))
        return round(max(0.4, 1.0 / (1.0 + DATE_K * v)), 3)

    def _want_new(self, char, st, key, prev, now):
        v = prev * (1 - 0.5 * self.like(st, key))
        rate = _clamp(float((self.app.traits(char).get("rate") or {}).get("boredom", 1.0)), 0.6, 1.6)
        odds = _clamp(WANT_NEW_K * (v - 1.5) * rate * (1 + 0.3 * traitvar.unit(char["id"], "want_new")), 0.0, 0.4)
        if odds <= 0 or random.random() >= odds:
            return False
        st["want_new"] = {"t": now, "key": key}
        return True

    # ------------------------------------------------------------------ 照れ・ドキドキ・好感度
    def blush_k(self, char, st, now):
        """照れ・ドキドキの上がりの掛け目 (底〜1): なじむほど底へ. 新鮮さが高い (久しぶり・初めて・段階が変わった) と戻る."""
        nz = self.nazumi(st, now)
        g = float((self.app.traits(char).get("gain") or {}).get("shyness", 1.0))
        floor = _clamp(BLUSH_FLOOR * g + 0.12 * traitvar.unit(char["id"], "blush_floor"), 0.15, 0.85)
        try:
            back = _clamp((self.app.waves.fresh(char, st) - 50.0) / 40.0, 0.0, 1.0)
        except Exception:
            back = 0.0
        return round(1.0 - (1.0 - floor) * nz * (1.0 - back), 3)

    def gain_k(self, char, st, now):
        """好感度の上がりの掛け目 (0.5〜1): なじむほど・好感度が高いほど鈍る (デートを重ねても伸びない)."""
        hi = _clamp((st["params"].get("affection", 50) - 40.0) / 60.0, 0.0, 1.0)
        return round(1.0 - 0.5 * self.nazumi(st, now) * hi, 3)

    def drop_k(self, char, st, now):
        """好感度の下がり一回ぶんの掛け目. 高いほど一回の大きさを少し抑え, 人・機嫌・思われている度・最近の流れで散らす.
        下がらないこともある (0). 鈍らせるのではない: 平均は 1 前後."""
        app = self.app
        p = st["params"]
        hi = 1.0 - 0.3 * _clamp((p.get("affection", 50) - 70.0) / 30.0, 0.0, 1.0)
        g = float(app.manners.grudge(char)) if hasattr(app, "manners") else 1.0
        try:
            rg = (app.regard.get(char, st) - 50.0) / 50.0           # 思われていると感じていれば流しやすい
        except Exception:
            rg = 0.0
        flow = self._flow(st, now)
        k = (1 + 1.2 * (g - 1)) * (1 + (50 - p.get("mood", 50)) / 150.0) * (1 - 0.25 * rg) * (1 - 0.2 * flow)
        k *= math.exp(random.gauss(0, 0.35))
        if k < 0.35:                             # 気にも留めない
            return 0.0
        return round(hi * k, 3)

    @staticmethod
    def _flow(st, now):
        """最近 (2 日) のやりとりの流れ: 良い理由が多ければ +, 悪い理由が多ければ − (−1〜1)."""
        good = bad = 0.0
        for r in st.get("reasons") or []:
            if now - r.get("t", 0) > 2 * 86400 or r.get("kind") != "player":
                continue
            if r.get("mood") == "good":
                good += 1
            elif r.get("mood") == "bad":
                bad += 1
        return _clamp((good - bad) / 4.0, -1.0, 1.0)

    def sign_k(self, st, d0, now):
        """見立ての印の掛け目: 当たり前に期待することを外す (悪い印) は重く, してもらう (良い印) は小さく."""
        nz = self.nazumi(st, now)
        return 1 + 0.4 * nz if d0 < 0 else 1 - 0.3 * nz

    # ------------------------------------------------------------------ いつもの会い方
    def touched(self, st, prev_day, day):
        """交流した日が増えた (bonds.touch): 前に交流した日からの間隔で, いつもの会い方を覚える (少しずつ)."""
        if not prev_day:
            return
        try:
            g = (date.fromisoformat(day) - date.fromisoformat(prev_day)).days
        except ValueError:
            return
        if g <= 0:
            return
        old = float(st.get("meet_gap", GAP_INIT))
        st["meet_gap"] = round(old + GAP_K * (min(g, 60) - old), 3)

    def usual(self, st):
        return max(1.0, float(st.get("meet_gap", GAP_INIT)))

    def overdue(self, st, gap):
        """いつもの会い方より空いた度合い (0〜2): よく会う仲ほど, 少し空いただけで気にする."""
        u = self.usual(st)
        return _clamp((gap - u) / u, 0.0, 2.0)

    # ------------------------------------------------------------------ 遡及
    def retro(self, char, st, now):
        """一度だけ (A118 より前のセーブ): なじみを, 一緒にいた記録 (15 日ぶん)・知り合ってからの日数・家に上がった回数から見積もる.
        いつもの会い方は, 交流した日 (30 日ぶん) の間隔から. 長く付き合っている人が, いきなり初対面の照れ方にならないように."""
        if st.get("familiar_v1"):
            return
        st["familiar_v1"] = 1
        lg = st.get("with_log") if isinstance(st.get("with_log"), dict) else {}
        h15 = sum(float((d or {}).get("awake_with", 0)) for d in lg.values()) / 60.0
        known = max(1.0, (now - float(st.get("created", now))) / 86400.0)
        h = h15 * _clamp(known / 15.0, 1.0, 12.0) * 0.6 + 2.0 * int((st.get("home_fam") or {}).get("n", 0))
        if h > 0 and "nazumi" not in st:
            st["nazumi"] = {"h": round(h, 2), "t": now}
        days = sorted(st.get("touch_days") or [])
        gaps = []
        for a, b in zip(days, days[1:]):
            try:
                gaps.append((date.fromisoformat(b) - date.fromisoformat(a)).days)
            except ValueError:
                pass
        if gaps and "meet_gap" not in st:
            st["meet_gap"] = round(sum(gaps) / len(gaps), 3)
