"""あなたとの恋愛 (A82): 付き合っている印・告白 (あなたから / 相手から)・一緒に住もう (相手から)・別れ.

- 付き合っている印: player.json の bonds[cid]["lover"] = 付き合い始めた時刻 (無ければ付き合っていない). 段階 (STAGES) とは別.
  家に行ける仲と付き合うは, どちらが先にもなりうる. 同居 (ask_live) は付き合っていることが条件. 記念日は hist["lover"] (core/anniv.py).
- 相手の側の記録 st["love"] = {no: [あなたの告白を断った時刻], hold: {t, due} (あなたの告白を保留した. 日締めで返事),
  asked: 相手が告白した時刻, you_no: あなたが相手の告白 / 一緒に住もうを断った時刻, held: あなたが相手の告白を保留した時刻,
  cold: 冷えた日の数}. 画面には出さない.
- 受ける気持ち score(): 好感度・信頼・見立て (regard.ready_shift)・ほかに付き合っている人 (circle.ready_shift)・性格の caution
  (traits を通すので A60 の個体差つき)・機嫌・段階・最近断った回数 (断るたびに下がる = 回数で通る道は無い)・言い争い・揺らぎ ±15・NOT_NOW のくじ (今日はすぐ答えられない).
  ACCEPT 以上で受ける, HOLD 以上で保留 (1〜4 日後の日締めで, そのときの値でもう一度決めてメッセージで返事), それ未満で断る.
- 相手から (働きかけ love_confess / love_live): want() / live_want() が真のときだけ候補. 言い出しやすさ ask_w() は
  性格の approach・caution・依存度・見立ての確かさ. 控えめな人はなかなか言わず, 待つ. あなたは受ける / 保留 / 断る.
- 別れ: あなたから (コマンド break_up) / 相手から (日締め daily: 冷えた日が続くと, くじで) / 浮気を問い詰めて「終わりにする」・
  同居で冷え切って出ていく (core/circle.py. bonds.move_out で contact まで下がると印も消える).
- 効き先: circle.aware (自覚) = 付き合っている (か同居). 付き合っていないが気持ちがある = circle.crush (弱い自覚. 嫉妬は半分の重さ・
  浮気でなくほかに気持ちが向くのを半分に). ふれあい: 相手から出やすさ touch_w. 付き合っていると (どれも点・倍率の足しで, 決め打ちにしない):
  大胆な服・ポーズ・見せて・ふれあいを受けやすい (wardrobe.accept に BOLD_BONUS)・お泊りを受けやすい (STAY_BONUS)・
  添い寝の線が下がる (SLEEP_EASE)・連絡が多くても平気 (TOL_BONUS)・自分から見せたくなる (showoff.base × SHOW_K).
- 遡及 (一度だけ. ps["love_v"]): いま同居している相手は付き合っていることにする (同居の日から). 家に行ける仲は付き合っていない所から.
"""
import random
import time

DAY = 86400
V = 1
ACCEPT, HOLD = 62.0, 45.0
NOT_NOW = 0.05
HOLD_ACCEPT = 55.0                  # 保留のあと, 日締めでもう一度決めるときの線 (考えたうえで)
STAGE_SHIFT = {"known": -30.0, "contact": -8.0, "visit": 4.0, "live": 10.0}
NO_SPAN = 30 * DAY                  # 断ったことを覚えている間 (この間に重ねて告白すると, 断るたびに下がる)
NO_STEP = 12.0
HELD_BONUS = 15.0                   # 相手が告白して, あなたが保留している (14 日以内): あなたからの告白は受けやすい
HELD_SPAN = 14 * DAY
YOU_NO_SPAN = 30 * DAY              # あなたに断られたあと, 相手から言い出さない間
LIVE_AFTER = 30 * DAY               # 付き合い始めてから, 相手から「一緒に住もう」と言い出すまで
COLD_DAYS, SPLIT_P = 5, 0.06        # 冷えた日がこれだけ続くと, 1 日あたりこの見込みで相手から別れを言う
TOUCH_W = {"lover": 1.5, "crush": 1.0, "none": 0.7}
BOLD_BONUS = 10.0                   # 大胆な服・ポーズ・見せて・ふれあいの受け入れ (wardrobe.accept) に足す点 (家に行ける仲 8・同居 15 と同じ尺度)
STAY_BONUS = 0.15                   # お泊りを受ける見込みに足す (core/stay.py)
SLEEP_EASE = 10                     # 添い寝の好感度・信頼の線を下げる分
TOL_BONUS = 1.5                     # 連絡の多さの我慢 (bonds.tolerance) に足す
SHOW_K = 1.4                        # 自分から見せたくなる下限 (showoff.base) の倍率

LINES = {
    "love.hold_yes": "この前のこと、ちゃんと考えました。……{fp}でよければ、よろしくお願いします。",
    "love.hold_no": "この前のこと、考えたんですけど……ごめんなさい。いまの関係のままでいたいです。",
    "love.held_out": "この前のこと、返事はもういいです。……困らせてしまって、ごめんなさい。",
    "love.split": "ずっと考えてたんですけど……もう、付き合っていくのは難しいと思います。別れてください。",
}
SCENE_LABEL = {
    "love.hold_yes": "相手から / 告白を保留したあとの返事: 付き合う (メッセージでは 📱 で包む)",
    "love.hold_no": "相手から / 告白を保留したあとの返事: 断る",
    "love.held_out": "相手から / 相手の告白をあなたが保留したまま 2 週間: もういい",
    "love.split": "相手から / 冷えた日が続いて, 別れを切り出す",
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
        """遡及 (一度だけ): 同居している相手は付き合っていることにする (同居の日から)."""
        for cid, b in (ps.get("bonds") or {}).items():
            if b.get("stage") == "live" and not b.get("lover"):
                t = float((b.get("hist") or {}).get("live") or b.get("t") or time.time())
                b["lover"] = t
                b.setdefault("hist", {})["lover"] = t
        ps["love_v"] = V
        self.app.bonds.save()

    def lover(self, cid):
        return bool(((self.ps()["bonds"].get(cid)) or {}).get("lover"))

    def since(self, cid):
        return float(((self.ps()["bonds"].get(cid)) or {}).get("lover") or 0)

    def rec(self, st):
        return st.setdefault("love", {})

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
        for k in ("hold", "held", "cold"):
            r.pop(k, None)
        if hasattr(self.app, "circle"):
            self.app.circle.chose_you(char, st, now)
        self.app.trace.add("love", "付き合い始めた (%s)" % by, cid, now)

    def clear(self, cid, now=None):
        """印だけ消す (bonds.move_out で連絡先まで下がった など). 段階はそのまま."""
        b = self.ps()["bonds"].get(cid) or {}        # 遡及を先に済ませる (あとで遡及が印を付け直さないように)
        if b.pop("lover", None):
            (b.get("hist") or {}).pop("lover", None)
            self.app.bonds.save()
            if cid in self.app.chars:
                self.rec(self.app.state(cid)).pop("cold", None)
                self.app.trace.add("love", "付き合っている印が消えた", cid, now or time.time())

    def end(self, cid, now, by, plan=True):
        """別れる. 同居なら出ていく (plan: 荷物をまとめて数日のうちに / そうでなければその場で). 家に行ける仲は連絡先まで."""
        bonds = self.app.bonds
        self.clear(cid, now)
        stage = bonds.stage(cid)
        char, st = self.app.chars[cid], self.app.state(cid)
        if stage == "live":
            if plan:
                self.app.moving.move_out(char, st, now, "contact")
            else:
                bonds.move_out(cid, now, "contact")
        elif stage == "visit":
            bonds.move_out(cid, now, "contact")
        self.app.trace.add("love", "別れた (%s)" % by, cid, now, stage=stage)
        self.app.save_state(cid)

    # ------------------------------------------------------------------ 受ける気持ち
    def _recent_no(self, st, now):
        return [t for t in self.rec(st).get("no") or [] if now - t < NO_SPAN]

    def score(self, char, st, now, rand=True, rng=random):
        cid = char["id"]
        p = st["params"]
        r = self.rec(st)
        s = 50 + 1.2 * (p.get("affection", 40) - 65) + 0.5 * (p.get("trust", 40) - 50) \
            + self.app.regard.ready_shift(char, st) + self.app.circle.ready_shift(char, st) \
            + float(self.app.traits(char).get("caution", 0)) + STAGE_SHIFT.get(self.app.bonds.stage(cid), 0.0) \
            - NO_STEP * len(self._recent_no(st, now))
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

    def answer_kind(self, char, st, now):
        """あなたの告白への答え: yes / hold / no (反応の条件 love_ans)."""
        if self.lover(char["id"]):
            return "yes"
        # 画面の更新のたびに条件 (ctx) として読まれるので, 共有の乱数は使わない (ほかのくじの並びをずらさない).
        # くじは 1 分ごと・断られた回数ごとに決まる (同じ分のうちに何度読んでも同じ答え)
        rng = random.Random("love:%s:%d:%d" % (char["id"], int(now // 60), len(self.rec(st).get("no") or [])))
        s = self.score(char, st, now, rng=rng)
        return "yes" if s >= ACCEPT else "hold" if s >= HOLD else "no"

    def ctx(self, char, st, now):
        cid = char["id"]
        lv = self.lover(cid)
        return {"lover": lv, "love_ans": "yes" if lv else self.answer_kind(char, st, now),
                "love_want": (not lv) and self.want(char, st, now), "live_want": lv and self.live_want(char, st, now)}

    # ------------------------------------------------------------------ 相手から
    def want(self, char, st, now):
        """相手から告白したい気持ちがあるか (働きかけ love_confess の候補になる)."""
        cid = char["id"]
        p = st["params"]
        r = self.rec(st)
        if self.app.bonds.stage(cid) not in ("contact", "visit") or self.app.circle.partner(char, st):
            return False
        if now - float(r.get("you_no") or 0) < YOU_NO_SPAN or r.get("held") or r.get("hold"):
            return False
        return p.get("affection", 0) >= 70 and p.get("trust", 0) >= 50 and self.app.regard.get(char, st) >= 50

    def live_want(self, char, st, now):
        cid = char["id"]
        p = st["params"]
        if self.app.bonds.stage(cid) != "visit" or now - self.since(cid) < LIVE_AFTER:
            return False
        if now - float(self.rec(st).get("you_no_live") or 0) < YOU_NO_SPAN:
            return False
        return p.get("affection", 0) >= 75 and p.get("trust", 0) >= 60 and self.app.regard.get(char, st) >= 55

    def ask_w(self, char, st):
        """言い出しやすさ (働きかけの重みの倍率. 0.15〜2.5): 性格の approach・caution・依存度・見立ての確かさ."""
        tr = self.app.traits(char)
        sure = float(self.app.regard.rec(char, st).get("sure", 0.5))
        f = float(tr.get("approach", 1.0)) * (1 + 0.5 * self.app.attach.factor(char, st, "dependence")) \
            * (0.6 + 0.8 * sure) * (1 + float(tr.get("caution", 0)) / 40.0)
        return max(0.15, min(2.5, f))

    def answered(self, char, st, kind, ans, now):
        """相手からの告白 (kind=confess) / 一緒に住もう (live) に, あなたが答えた (accept / later / decline / ignore)."""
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
                self._say(char, st, "love.hold_no", t)
        if r.get("held") and t - float(r["held"]) >= HELD_SPAN and not self.lover(cid):
            r.pop("held", None)
            r["you_no"] = t
            self.app.apply_effects(st, self.app.trait_effects(char, {"mood": -3, "affection": -1}))
            self._say(char, st, "love.held_out", t)
        self._cold(char, st, t)

    def _cold(self, char, st, t):
        """付き合っていて冷えた日が続く: くじで相手から別れを言う (依存度が高いほど言いにくい)."""
        cid = char["id"]
        r = self.rec(st)
        if not self.lover(cid):
            r.pop("cold", None)
            return
        p = st["params"]
        gap = self.app.bonds.gap_days(st, t)
        cold = p.get("affection", 50) < 40 or (self.app.regard.get(char, st) < 30 and gap >= 14) or gap >= 30
        if not cold:
            r.pop("cold", None)
            return
        r["cold"] = int(r.get("cold", 0)) + 1
        fd = self.app.attach.factor(char, st, "dependence")
        if r["cold"] >= COLD_DAYS and random.random() < SPLIT_P * max(0.3, 1 - 0.6 * fd):
            self._say(char, st, "love.split", t)
            self.end(cid, t, "her", plan=True)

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
