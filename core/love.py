"""あなたとの恋愛 (A82): 付き合っている印・告白 (あなたから / 相手から)・一緒に住もう (相手から)・別れ. 恋心の値 (A84).

- 付き合っている印: player.json の bonds[cid]["lover"] = 付き合い始めた時刻 (無ければ付き合っていない). 段階 (STAGES) とは別.
  家に行ける仲と付き合うは, どちらが先にもなりうる. 同居 (ask_live) は付き合っていることが条件. 記念日は hist["lover"] (core/anniv.py).
- 相手の側の記録 st["love"] = {r: 恋心, hm: ドキドキのならし, no: [あなたの告白を断った時刻], hold: {t, due} (あなたの告白を保留した.
  日締めで返事), asked: 相手が告白した時刻, you_no: あなたが相手の告白 / 一緒に住もうを断った時刻, held: あなたが相手の告白を保留した時刻,
  cold: 冷えた日の数, fw: {k, t} 友達に戻りたいと思っている (言い出す前), fb: [友達に戻った時刻]}. 画面には出さない.
- 恋心 (A84. 0〜100): あなたを恋愛として見る度合い. 好感度 (人として好き) とは別. 行動・出来事ごとに恋心を動かす規則は作らず,
  step() でほかの値から決まる落ち着く先 target() へゆっくり寄る (育つのは遅く, 冷めるのは速い. 性格の speed と日ごとの揺らぎ).
  上げる側 = ドキドキの積み重ね (hm)・嫉妬に気づいた新しさ × 嫉妬の強さ (付き合っていない相手ほど)・離れているときの寂しさ × 依存度・
  見立て × 確かさ・好感度・信頼. 下げる側 = ストレス・機嫌の低さ. 上げる側には好感度の掛け算 (人として好きでない相手には育たない).
  「恋愛として見ている」「片思い寄り」「友達」は値の読みで, どこにも記録しない. 記録するのは合意の事実 lover だけ. 典型の場面は README「恋心」.
- 受ける気持ち score(): 恋心を主な項に, 好感度 (重み小)・信頼・見立て (regard.ready_shift)・ほかに付き合っている人 (circle.ready_shift)・
  性格の caution (traits を通すので A60 の個体差つき)・機嫌・段階・最近断った回数・友達⇔恋愛の往復の回数・言い争い・揺らぎ ±15・
  NOT_NOW のくじ. ACCEPT 以上で受ける, HOLD 以上で保留 (1〜4 日後の日締めで, そのときの値でもう一度決めてメッセージで返事), それ未満で断る
  (人としての仲が良ければ「友達のままでいたい」の言い方. 反応 love_ans=friend).
- 相手から (働きかけ love_confess / love_live): want() / live_want() が真のときだけ候補 (恋心が線以上. 好感度だけでは言わない).
  言い出しやすさ ask_w() は性格の approach・caution・依存度・見立ての確かさ. あなたは受ける / 保留 / 断る.
- 別れ: あなたから (コマンド break_up / friend_back「友達に戻ろう」) / 相手から (日締め daily: 冷えた日が続くと, くじで. 値しだいで
  「友達に戻りたい」(働きかけ love_friend_cool / love_friend_shy. 会えないままならメッセージ) か別れ話) / 浮気を問い詰めて「終わりにする」・
  同居で冷え切って出ていく (core/circle.py). どれも付き合っている印を外し, 同居なら出ていくだけ. 段階 (家に行ける仲) を決め打ちで
  下げない: 残った好感度・信頼・見立てを bonds.keep_daily が読んで, 下がっていれば離れていく (A84).
- 友達に戻ったあとも状態は固定しない: 恋心は落ち着く先へ寄り続け, また告白に至ることも, 離れていくこともある. 短い間の往復は
  覚えていて (fb. 30 日), 告白が通りにくくなり信頼が削れる.
- 効き先: circle.aware (自覚) = 付き合っている (か同居). 付き合っていないが恋心がある = circle.crush (弱い自覚. 嫉妬は半分の重さ・
  浮気でなくほかに気持ちが向くのを半分に). ふれあい: 相手から出やすさ touch_w. 付き合っていると (どれも点・倍率の足しで, 決め打ちにしない):
  大胆な服・ポーズ・見せて・ふれあいを受けやすい (wardrobe.accept に BOLD_BONUS)・お泊りを受けやすい (STAY_BONUS)・
  添い寝の線が下がる (SLEEP_EASE)・連絡が多くても平気 (TOL_BONUS)・自分から見せたくなる (showoff.base × SHOW_K).
  恋心はそばにいるときのドキドキ・照れの落ち着く先に少し足す (glow. 絵の表情ににじむ).
- 遡及 (一度だけ. ps["love_v"]): V1 いま同居している相手は付き合っていることにする (同居の日から). 家に行ける仲は付き合っていない所から.
  V2 (A84) 恋心の初めの値を今の値から置く (_seed): 付き合っている・同居 → 好感度から (告白を受ける線を下回らない) / A82 の片思い寄りの線
  (家に行ける仲・好感度 65・見立て 55) → 50 / それ以外 → 好感度 − 50 を 0〜30 に. このあと加わったキャラは 0 から (くじは使わない).
"""
import math
import random
import time
from datetime import datetime

DAY = 86400
V = 2
ACCEPT, HOLD = 62.0, 45.0
NOT_NOW = 0.05
HOLD_ACCEPT = 55.0                  # 保留のあと, 日締めでもう一度決めるときの線 (考えたうえで)
STAGE_SHIFT = {"known": -30.0, "contact": -8.0, "visit": 4.0, "live": 10.0}
NO_SPAN = 30 * DAY                  # 断ったことを覚えている間 (この間に重ねて告白すると, 断るたびに下がる)
NO_STEP = 12.0
HELD_BONUS = 15.0                   # 相手が告白して, あなたが保留している (14 日以内): あなたからの告白は受けやすい
HELD_SPAN = 14 * DAY
YOU_NO_SPAN = 30 * DAY              # あなたに断られたあと, 相手から言い出さない間
COLD_DAYS, SPLIT_P = 5, 0.06        # 冷えた日がこれだけ続くと, 1 日あたりこの見込みで相手から切り出す
TOUCH_W = {"lover": 1.5, "crush": 1.0, "none": 0.7}
BOLD_BONUS = 10.0                   # 大胆な服・ポーズ・見せて・ふれあいの受け入れ (wardrobe.accept) に足す点 (家に行ける仲 8・同居 15 と同じ尺度)
STAY_BONUS = 0.15                   # お泊りを受ける見込みに足す (core/stay.py)
SLEEP_EASE = 10                     # 添い寝の好感度・信頼の線を下げる分
TOL_BONUS = 1.5                     # 連絡の多さの我慢 (bonds.tolerance) に足す
SHOW_K = 1.4                        # 自分から見せたくなる下限 (showoff.base) の倍率

# 恋心 (A84). 重みの決め方と典型の場面は README「恋心」・tools/test_love_value.py
R_UP_H = 1.0 / (24 * 21)            # 落ち着く先が上にあるとき, 1 時間に差のこれだけ寄る (目安: 30 上がっても 3 週間ほどかけて寄る)
R_DOWN_H = 1.0 / (24 * 8)           # 下にあるとき (冷めるのは速い)
HM_H = 24 * 7.0                     # ドキドキのならし hm の時定数 (時間): 高い時間が長いほど溜まる
HEART_K, HEART_MAX = 7.0, 35.0      # ならしたドキドキ 1 あたりの点・上限 (ドキドキの多い付き合い方で hm 3〜4)
JEAL_K, JEAL_SPAN = 16.0, 10 * DAY  # 嫉妬に気づいた新しさ (10 日で 1/e) × 嫉妬の強さ × この点 (付き合っている相手には半分)
LONE_K = 0.25                       # 離れているときの寂しさ (30 を超えた分) × (1 + 0.5 依存度) × この点
WOBBLE = 4.0                        # 日ごとの揺らぎ (± この点. キャラと日で決まる. 共有の乱数は使わない)
WANT_R = 50.0                       # 相手から告白したくなる恋心の線
LIVE_R = 55.0                       # 一緒に住みたくなる恋心の線 (付き合いが十分に長いとき)
# 付き合いの短さ (A82 の見直し. 12/07): 線に LIVE_K × e^(−d/τ) を足す. d = 付き合ってからの日数 + 付き合う前に知っていた日数 × LIVE_KNOWN.
# τ (日) は性格から連続値で: 大胆 (caution +) ・依存度が高いほど短い. 一律の日数で区切らない (メタの線にしない).
# 目安 (τ 120 日 = caution 0・依存度ふつう): 恋心 70 → 6 か月, 80 → 4 か月, 60 → 11 か月. 性格の端どうしで, 恋心 70 は 3 か月〜1 年 4 か月,
# 恋心 100 でもいちばん速い人で 3 週間あまり (tools/test_love.py の 7)
LIVE_K, LIVE_TAU, LIVE_KNOWN = 70.0, 120.0, 0.25
COLD_R = 28.0                       # 付き合っていて恋心がこれより低い日は冷えた日
CRUSH_R = 40.0                      # 付き合っていなくて恋心がこれ以上 = 片思い寄り (circle.crush)
GLOW_HEART, GLOW_SHY = 0.10, 0.06   # そばにいるとき, ドキドキ・照れの落ち着く先に 恋心 × これ を足す (表情ににじむ)
FB_SPAN, FB_STEP = 30 * DAY, 10.0   # 友達⇔恋愛の往復を覚えている間・告白が通りにくくなる分 (1 回ごと)
FB_TRUST = 4.0                      # 短い間の往復のたびに削れる信頼
FW_WAIT = 5 * DAY                   # 相手が「友達に戻りたい」を会って言えないまま, これだけたつとメッセージで伝える

LINES = {
    "love.hold_yes": "この前のこと、ちゃんと考えました。……{fp}でよければ、よろしくお願いします。",
    "love.hold_no": "この前のこと、考えたんですけど……ごめんなさい。いまの関係のままでいたいです。",
    "love.hold_friend": "この前のこと、考えました。……ごめんなさい。{call}とは、いい友達でいたいです。",
    "love.held_out": "この前のこと、返事はもういいです。……困らせてしまって、ごめんなさい。",
    "love.split": "ずっと考えてたんですけど……もう、付き合っていくのは難しいと思います。別れてください。",
    "love.friend_msg_cool": "ずっと考えてたんですけど……{call}のことは大事です。でも、付き合うのとは違う気がしてきました。友達に戻れませんか。",
    "love.friend_msg_shy": "ずっと考えてたんですけど……{fp}ばかりが好きでいるみたいで。友達に戻ったほうが、{call}も楽だと思います。",
}
SCENE_LABEL = {
    "love.hold_yes": "相手から / 告白を保留したあとの返事: 付き合う (メッセージでは 📱 で包む)",
    "love.hold_no": "相手から / 告白を保留したあとの返事: 断る",
    "love.hold_friend": "相手から / 告白を保留したあとの返事: 断る (人としての仲は良いので, 友達のままでいたい)",
    "love.held_out": "相手から / 相手の告白をあなたが保留したまま 2 週間: もういい",
    "love.split": "相手から / 冷えた日が続いて, 別れを切り出す",
    "love.friend_msg_cool": "相手から / 恋心が冷めて, 友達に戻りたい (会って言えないまま日がたったのでメッセージで)",
    "love.friend_msg_shy": "相手から / 思われていないと感じて身を引く: 友達に戻りたい (メッセージで)",
}


class Love:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ 印
    def ps(self):
        ps = self.app.bonds.rec()
        if ps.get("love_v", 0) < V:
            self._retro(ps)
        return ps

    def _retro(self, ps):
        """遡及 (一度だけ). V1: 同居している相手は付き合っていることにする (同居の日から). V2: 恋心の初めの値."""
        v0 = int(ps.get("love_v", 0))
        if v0 < 1:
            for cid, b in (ps.get("bonds") or {}).items():
                if b.get("stage") == "live" and not b.get("lover"):
                    t = float((b.get("hist") or {}).get("live") or b.get("t") or time.time())
                    b["lover"] = t
                    b.setdefault("hist", {})["lover"] = t
        ps["love_v"] = V
        self.app.bonds.save()
        if v0 < 2:
            for cid in list(self.app.chars):
                st = self.app.state(cid)
                r = self.rec(st)
                if "r" not in r:
                    r["r"], r["hm"] = self._seed(self.app.chars[cid], st, ps)
                    self.app.save_state(cid)
                    self.app.trace.add("love", "恋心の初めの値を置いた (遡及)", cid, r=r["r"])

    def _seed(self, char, st, ps):
        """V2 の遡及: 恋心とドキドキのならしの初めの値を今の値から置く (くじは使わない). ならしは, 付き合っている相手が
        遡及の直後から「ドキドキが無かった」ことにして冷めていかないように, ふつうの付き合いの目安で置く."""
        cid = char["id"]
        aff = float(st["params"].get("affection", 40))
        b = (ps.get("bonds") or {}).get(cid) or {}
        if b.get("lover") or b.get("stage") == "live":
            return round(max(WANT_R + 5, aff - 15), 1), 3.0
        if b.get("stage") == "visit" and aff >= 65 and self.app.regard.get(char, st) >= 55:     # A82 の片思い寄りの線
            return 50.0, 2.0
        return round(max(0.0, min(30.0, aff - 50)), 1), 0.0

    def lover(self, cid):
        return bool(((self.ps()["bonds"].get(cid)) or {}).get("lover"))

    def since(self, cid):
        return float(((self.ps()["bonds"].get(cid)) or {}).get("lover") or 0)

    def rec(self, st):
        return st.setdefault("love", {})

    # ------------------------------------------------------------------ 恋心 (A84)
    def r(self, char, st):
        self.ps()                                   # 遡及を先に (V2 で初めの値を置く)
        return float(self.rec(st).setdefault("r", 0.0))

    def speed(self, char):
        """恋心の動きやすさ (性格): traits の romance_speed. 無ければ approach (話しかけてくる人ほど) と caution (大胆さ. + ほど速い) から.
        A60 の個体差は traits に入っているので, ここでは足さない."""
        tr = self.app.traits(char)
        if "romance_speed" in tr:
            return max(0.4, min(1.8, float(tr["romance_speed"])))
        return max(0.5, min(1.5, 0.75 + 0.25 * float(tr.get("approach", 1.0)) + float(tr.get("caution", 0)) / 80.0))

    def parts(self, char, st, t):
        """落ち着く先の内訳: (上げる側の項, 好感度の掛け 0〜1, 下げる側)."""
        app = self.app
        cid = char["id"]
        p = st["params"]
        r = self.rec(st)
        aff, trust = float(p.get("affection", 40)), float(p.get("trust", 40))
        reg = app.regard.rec(char, st)
        jl = st.get("jealous") or {}
        fresh = max([math.exp(-max(0.0, t - float(x)) / JEAL_SPAN) for x in jl.values()] or [0.0])
        apart = not app.bonds.together(cid, t)
        out = {
            "好感度": 0.4 * (aff - 40),
            "信頼": 0.15 * (trust - 50),
            "見立て": 0.6 * (float(reg["v"]) - 50) * float(reg["sure"]),
            "ドキドキ": min(HEART_MAX, HEART_K * float(r.get("hm", 0.0))),
            "嫉妬": JEAL_K * app.bonds.jealousy(char) * fresh * (0.5 if self.lover(cid) else 1.0),
            "寂しさ": (LONE_K * max(0.0, float(p.get("loneliness", 20)) - 30)
                     * (1 + 0.5 * app.attach.factor(char, st, "dependence"))) if apart else 0.0,
        }
        like = max(0.0, min(1.0, (aff - 30) / 40.0))          # 人として好きでない相手には, 上げる側が効かない
        down = 0.2 * max(0.0, float(p.get("stress", 20)) - 40) + 0.25 * max(0.0, 45 - float(p.get("mood", 60)))
        return out, like, down

    def target(self, char, st, t, wobble=True):
        out, like, down = self.parts(char, st, t)
        wob = 0.0
        if wobble:
            day = datetime.fromtimestamp(t).strftime("%Y%m%d")
            wob = random.Random("love:%s:%s" % (char["id"], day)).uniform(-WOBBLE, WOBBLE)
        return max(0.0, min(100.0, like * max(0.0, sum(out.values())) - down + wob))

    def step(self, char, st, t, h):
        """時間経過 (engine.tick の 5 分ごと): ドキドキをならし, 恋心を落ち着く先へ寄せる."""
        r = self.rec(st)
        v = self.r(char, st)
        hm = float(r.get("hm", 0.0))
        r["hm"] = round(hm + (float(st["params"].get("heart", 0)) - hm) * min(1.0, h / HM_H), 4)
        tg = self.target(char, st, t)
        k = (R_UP_H if tg > v else R_DOWN_H) * self.speed(char)
        r["r"] = round(v + (tg - v) * min(1.0, k * h), 3)

    def glow(self, st, pid):
        """そばにいるときの, ドキドキ・照れの落ち着く先への足し (恋心が振る舞いににじむ)."""
        k = GLOW_HEART if pid == "heart" else GLOW_SHY if pid == "shyness" else 0.0
        return k * float(self.rec(st).get("r", 0.0)) if k else 0.0

    def view(self, char, st, t):
        """開発用の内部表示."""
        out, like, down = self.parts(char, st, t)
        return {"恋心": round(self.r(char, st), 1), "落ち着く先": round(self.target(char, st, t), 1),
                "内訳": {k: round(v, 1) for k, v in out.items()}, "好感度の掛け": round(like, 2), "下げる側": round(down, 1)}

    def _recent_fb(self, st, now):
        return [x for x in self.rec(st).get("fb") or [] if now - x < FB_SPAN]

    # ------------------------------------------------------------------ 付き合う・別れる
    def begin(self, cid, now, by):
        """付き合い始める. ほかに付き合っている人がいれば, あなたを選んで別れる (core/circle.py)."""
        b = self.ps()["bonds"].setdefault(cid, {"stage": self.app.bonds.stage(cid), "t": now})
        if b.get("lover"):
            return
        b["lover"] = now
        b.setdefault("hist", {})["lover"] = now
        self.app.bonds.save()
        char, st = self.app.chars[cid], self.app.state(cid)
        r = self.rec(st)
        for k in ("hold", "held", "cold", "fw"):
            r.pop(k, None)
        n = len(self._recent_fb(st, now))
        if n:                                       # 友達に戻って間もなく, また付き合う: 往復するたびに信頼が削れる
            self.app.apply_effects(st, {"trust": -FB_TRUST * n})
        if hasattr(self.app, "circle"):
            self.app.circle.chose_you(char, st, now)
        self.app.trace.add("love", "付き合い始めた (%s)" % by, cid, now)

    def clear(self, cid, now=None):
        """印だけ消す. 段階はそのまま."""
        b = self.ps()["bonds"].get(cid) or {}        # 遡及を先に済ませる (あとで遡及が印を付け直さないように)
        if b.pop("lover", None):
            (b.get("hist") or {}).pop("lover", None)
            self.app.bonds.save()
            if cid in self.app.chars:
                for k in ("cold", "fw"):
                    self.rec(self.app.state(cid)).pop(k, None)
                self.app.trace.add("love", "付き合っている印が消えた", cid, now or time.time())

    def end(self, cid, now, by, plan=True, friend=False):
        """別れる. 同居なら出ていく (plan: 荷物をまとめて数日のうちに / そうでなければその場で). 段階は家に行ける仲までしか下げない:
        そこに残るか離れていくかは, 残った値を bonds.keep_daily が読む (A84). friend: 友達に戻る形の別れ (往復を覚える)."""
        bonds = self.app.bonds
        char, st = self.app.chars[cid], self.app.state(cid)
        r = self.rec(st)
        if friend:
            if now - self.since(cid) < FB_SPAN:     # 付き合ってすぐ友達に戻る: 往復のたびに信頼が削れる
                self.app.apply_effects(st, {"trust": -FB_TRUST * (1 + len(self._recent_fb(st, now)))})
            r["fb"] = (self._recent_fb(st, now) + [now])[-5:]
        self.clear(cid, now)
        stage = bonds.stage(cid)
        if stage == "live":
            if plan:
                self.app.moving.move_out(char, st, now, "visit")
            else:
                bonds.move_out(cid, now, "visit")
        self.app.trace.add("love", "%s (%s)" % ("友達に戻った" if friend else "別れた", by), cid, now, stage=stage)
        self.app.save_state(cid)

    # ------------------------------------------------------------------ 受ける気持ち
    def _recent_no(self, st, now):
        return [t for t in self.rec(st).get("no") or [] if now - t < NO_SPAN]

    def score(self, char, st, now, rand=True, rng=random):
        cid = char["id"]
        p = st["params"]
        r = self.rec(st)
        # 恋心が主な項. 好感度 (人として好き) の重みは小さい (A84)
        s = 50 + 1.1 * (self.r(char, st) - 48) + 0.35 * (p.get("affection", 40) - 65) + 0.4 * (p.get("trust", 40) - 50) \
            + self.app.regard.ready_shift(char, st) + self.app.circle.ready_shift(char, st) \
            + float(self.app.traits(char).get("caution", 0)) + STAGE_SHIFT.get(self.app.bonds.stage(cid), 0.0) \
            - NO_STEP * len(self._recent_no(st, now)) - FB_STEP * len(self._recent_fb(st, now))
        if r.get("held") and now - float(r["held"]) < HELD_SPAN:
            s += HELD_BONUS
        if self.app.quarrel.active(st, now):
            s -= 10
        s += 0.3 * (p.get("mood", 50) - 50)
        if rand:
            s += rng.uniform(-15, 15)
            if rng.random() < NOT_NOW:         # 気持ちはあっても, 今日はすぐに答えられない (どんなに仲が深くても)
                s = min(s, ACCEPT - 5)
        return round(s, 1)

    @staticmethod
    def friendly(st):
        """人としての仲は良い (好感度・信頼). 断り方・別れ方の文面が「友達で」に分かれる."""
        p = st["params"]
        return p.get("affection", 0) >= 55 and p.get("trust", 0) >= 45

    def answer_kind(self, char, st, now):
        """あなたの告白への答え: yes / hold / no / friend (断るのは no と同じ. 仲が良いので「友達のままでいたい」の言い方).
        反応の条件 love_ans."""
        if self.lover(char["id"]):
            return "yes"
        # 画面の更新のたびに条件 (ctx) として読まれるので, 共有の乱数は使わない (ほかのくじの並びをずらさない).
        # くじは 1 分ごと・断られた回数ごとに決まる (同じ分のうちに何度読んでも同じ答え)
        rng = random.Random("love:%s:%d:%d" % (char["id"], int(now // 60), len(self.rec(st).get("no") or [])))
        s = self.score(char, st, now, rng=rng)
        if s >= ACCEPT:
            return "yes"
        if s >= HOLD:
            return "hold"
        return "friend" if self.friendly(st) else "no"

    def ctx(self, char, st, now):
        cid = char["id"]
        lv = self.lover(cid)
        fw = (self.rec(st).get("fw") or {}).get("k", "") if lv else ""
        return {"lover": lv, "love_ans": "yes" if lv else self.answer_kind(char, st, now),
                "love_want": (not lv) and self.want(char, st, now), "live_want": lv and self.live_want(char, st, now),
                "friend_want": fw or "none", "friend_ans": self.friend_ans(char, st, now) if lv else "none"}

    # ------------------------------------------------------------------ 相手から
    def want(self, char, st, now):
        """相手から告白したい気持ちがあるか (働きかけ love_confess の候補になる). 恋心が線以上 (好感度だけでは告白しない)."""
        cid = char["id"]
        p = st["params"]
        r = self.rec(st)
        if self.app.bonds.stage(cid) not in ("contact", "visit") or self.app.circle.partner(char, st):
            return False
        if now - float(r.get("you_no") or 0) < YOU_NO_SPAN or r.get("held") or r.get("hold"):
            return False
        if self.r(char, st) < WANT_R + FB_STEP * len(self._recent_fb(st, now)):
            return False
        return p.get("affection", 0) >= 55 and p.get("trust", 0) >= 40 and self.app.regard.get(char, st) >= 45

    def live_want(self, char, st, now):
        cid = char["id"]
        p = st["params"]
        if self.app.bonds.stage(cid) != "visit":
            return False
        if now - float(self.rec(st).get("you_no_live") or 0) < YOU_NO_SPAN:
            return False
        return self.r(char, st) >= self.live_line(char, st, now) and p.get("affection", 0) >= 70 \
            and p.get("trust", 0) >= 60 and self.app.regard.get(char, st) >= 55

    def live_tau(self, char, st):
        """付き合いの短さが薄れていく速さ (日). 大胆な性格 (caution +)・依存度が高いほど短い (おおよそ 50〜330 日)."""
        cau = float(self.app.traits(char).get("caution", 0))
        dep = self.app.attach.factor(char, st, "dependence")
        return LIVE_TAU * math.exp(-cau / 15.0) * (1 - 0.25 * dep)

    def live_line(self, char, st, now):
        """一緒に住みたくなる恋心の線: 付き合いが短いほど高い (始めは 100 を超え, 長くなると LIVE_R へ寄る)."""
        cid = char["id"]
        t0 = self.since(cid) or now
        hist = ((self.ps()["bonds"].get(cid)) or {}).get("hist") or {}
        known = max(0.0, t0 - float(hist.get("contact") or t0))
        d = (max(0.0, now - t0) + LIVE_KNOWN * known) / DAY
        return LIVE_R + LIVE_K * math.exp(-d / self.live_tau(char, st))

    def ask_w(self, char, st):
        """言い出しやすさ (働きかけの重みの倍率. 0.15〜2.5): 性格の approach・caution・依存度・見立ての確かさ."""
        tr = self.app.traits(char)
        sure = float(self.app.regard.rec(char, st).get("sure", 0.5))
        f = float(tr.get("approach", 1.0)) * (1 + 0.5 * self.app.attach.factor(char, st, "dependence")) \
            * (0.6 + 0.8 * sure) * (1 + float(tr.get("caution", 0)) / 40.0)
        return max(0.15, min(2.5, f))

    def friend_ans(self, char, st, now):
        """あなたの「友達に戻ろう」への答え (反応の条件 friend_ans): yes (受ける) / love (まだ好き: 友達としてはそばにいられない) /
        none (好感度・信頼が低い: 友達でいる理由が無い). 1 分ごとに決まるくじ (画面の更新で読まれても同じ答え)."""
        p = st["params"]
        rng = random.Random("friend:%s:%d" % (char["id"], int(now // 60)))
        mood = 0.15 * (float(p.get("mood", 50)) - 50)
        if self.r(char, st) + rng.uniform(-12, 12) - mood >= 62:
            return "love"
        if 0.6 * float(p.get("affection", 40)) + 0.4 * float(p.get("trust", 40)) + rng.uniform(-10, 10) + mood < 48:
            return "none"
        return "yes"

    def you_friend(self, cid, ans, now):
        """あなたが「友達に戻ろう」と言った (コマンド friend_back. bond friend_yes / friend_love / friend_none).
        受けても断っても別れは同じ (抜け道にしない). 受けてもらえても思われていないの印は付き, まだ好きな相手ほど傷つく."""
        char, st = self.app.chars[cid], self.app.state(cid)
        hurt = max(0.0, self.r(char, st) - 30) / 70.0           # 恋心 30 → 0, 100 → 1
        self.app.regard.sign(char, st, "friend_back", now, k=0.6 + 1.4 * hurt)
        self.app.apply_effects(st, self.app.trait_effects(char, {"affection": -round(14 * hurt, 1), "mood": -round(15 * hurt, 1)}))
        self.end(cid, now, "you", plan=True, friend=ans == "yes")

    def answered(self, char, st, kind, ans, now):
        """相手からの告白 (kind=confess) / 一緒に住もう (live) / 友達に戻りたい (friend) に, あなたが答えた (accept / later / decline / ignore)."""
        cid = char["id"]
        r = self.rec(st)
        if kind == "confess":
            r["asked"] = now
            if ans == "accept":
                self.begin(cid, now, "her")
            elif ans == "later":
                r["held"] = now
            else:
                r["you_no"] = now
                r.pop("held", None)
        elif kind == "friend":
            if ans in ("accept", "decline") and self.lover(cid):
                if ans == "decline":                # 友達でもいたくない: 相手の値が下がる (別れであることは同じ)
                    self.app.apply_effects(st, self.app.trait_effects(char, {"affection": -8, "trust": -6, "mood": -6}))
                self.end(cid, now, "her", plan=True, friend=ans == "accept")
            # 考えさせて / 流した: まだ付き合っている. 会って言えないまま FW_WAIT たてば, メッセージで伝えてくる
        elif kind == "live":
            if ans == "accept":
                if self.app.bonds.stage(cid) == "visit" and not self.app.bonds.living():
                    self.app.bonds.apply({"bond": "to_live"}, cid, now)
            elif ans in ("decline", "ignore"):
                r["you_no_live"] = now
            else:
                r["you_no_live"] = now - YOU_NO_SPAN + 7 * DAY     # 考えさせて: 1 週間は言わない
        self.app.trace.add("love", "相手から (%s) に答えた: %s" % (kind, ans), cid, now)

    # ------------------------------------------------------------------ あなたの告白の結果 (コマンドの bond)
    def confessed(self, cid, kind, now):
        """yes は begin. hold は 1〜4 日後に返事. no は覚える."""
        char, st = self.app.chars[cid], self.app.state(cid)
        r = self.rec(st)
        if kind == "yes":
            self.begin(cid, now, "you")
        elif kind == "hold":
            r["hold"] = {"t": now, "due": now + random.uniform(1, 4) * DAY}
        else:
            r["no"] = (self._recent_no(st, now) + [now])[-5:]
        r.pop("held", None)
        self.app.trace.add("love", "あなたが告白した: %s" % kind, cid, now)

    # ------------------------------------------------------------------ 日締め
    def daily(self, char, st, t):
        cid = char["id"]
        r = self.rec(st)
        h = r.get("hold")
        if h and t >= float(h["due"]):
            r.pop("hold", None)
            if self.lover(cid):
                pass
            elif self.score(char, st, t) >= HOLD_ACCEPT:
                self.begin(cid, t, "hold")
                self._say(char, st, "love.hold_yes", t)
            else:
                r["no"] = (self._recent_no(st, t) + [t])[-5:]
                self._say(char, st, "love.hold_friend" if self.friendly(st) else "love.hold_no", t)
        if r.get("held") and t - float(r["held"]) >= HELD_SPAN and not self.lover(cid):
            r.pop("held", None)
            r["you_no"] = t
            self.app.apply_effects(st, self.app.trait_effects(char, {"mood": -3, "affection": -1}))
            self._say(char, st, "love.held_out", t)
        self._cold(char, st, t)

    def cold_day(self, char, st):
        """付き合っていて冷えた日か. 値だけで読む (会わない日数は値を通して効く. A84): 恋心が低い・好感度が低い・思われていないと感じる."""
        p = st["params"]
        return self.r(char, st) < COLD_R or p.get("affection", 50) < 40 or self.app.regard.get(char, st) < 30

    def split_kind(self, char, st):
        """相手から切り出すときの言い方: friend_cool (冷めたが人としては好き) / friend_shy (まだ好きでも, 思われていないと感じて身を引く.
        卑屈・内気は見立てを低く読み違えるので, 両想いでも起きる) / split (別れ話)."""
        if not self.friendly(st):
            return "split"
        if self.r(char, st) < COLD_R:
            return "friend_cool"
        return "friend_shy" if self.app.regard.get(char, st) < 35 else "split"

    def _cold(self, char, st, t):
        """付き合っていて冷えた日が続く: くじで相手から切り出す (依存度が高いほど言いにくい). 友達に戻りたい形なら, 会って言う
        (働きかけ love_friend_cool / love_friend_shy. 会えないまま FW_WAIT たてばメッセージで)."""
        cid = char["id"]
        r = self.rec(st)
        if not self.lover(cid):
            r.pop("cold", None)
            r.pop("fw", None)
            return
        fw = r.get("fw")
        if fw:
            if t - float(fw["t"]) >= FW_WAIT:
                self._say(char, st, "love.friend_msg_" + fw["k"][len("friend_"):], t)
                self.end(cid, t, "her", plan=True, friend=True)
            return
        if not self.cold_day(char, st):
            r.pop("cold", None)
            return
        r["cold"] = int(r.get("cold", 0)) + 1
        fd = self.app.attach.factor(char, st, "dependence")
        if r["cold"] >= COLD_DAYS and random.random() < SPLIT_P * max(0.3, 1 - 0.6 * fd):
            k = self.split_kind(char, st)
            if k == "split":
                self._say(char, st, "love.split", t)
                self.end(cid, t, "her", plan=True)
            else:
                r["fw"] = {"k": k, "t": t}
                self.app.trace.add("love", "友達に戻りたいと思っている (%s)" % k, cid, t)

    # ------------------------------------------------------------------ 自覚とふれあい
    def touch_w(self, char, st):
        if self.lover(char["id"]):
            return TOUCH_W["lover"]
        return TOUCH_W["crush"] if self.app.circle.crush(char, st) else TOUCH_W["none"]

    def bold_bonus(self, char):
        return BOLD_BONUS if self.lover(char["id"]) else 0.0

    def add(self, cid, v, default=0.0):
        """付き合っていれば v, でなければ default (お泊り・添い寝・連絡の我慢 などの足し)."""
        return v if self.lover(cid) else default

    # ------------------------------------------------------------------ セリフ
    def line(self, char, key):
        t = self.app.persona_text(char, key) or LINES[key]
        fp, _, call = self.app.pronouns(char)
        return t.replace("{fp}", fp).replace("{call}", call).replace("{name}", char.get("name", ""))

    def _say(self, char, st, key, t):
        app = self.app
        text = self.line(char, key)
        cid = char["id"]
        if app.bonds.together(cid, t):
            app.her_says(cid, "「%s」" % text, "大事な話", "💌", t)
        else:
            app.chat.add(cid, "her", "📱『%s』" % text, kind="love", t=t)
            app.picked_up_phone(char, st, t)
        return text
