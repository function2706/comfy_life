"""あなたの家の状態 (data/worlds/<id>/home.json).

- 散らかり・洗い物・洗濯物・ゴミ (それぞれ 0〜100. 0 = 片付いている). 暮らしているうちに少しずつたまる
  (家にいて起きている間がいちばん, 寝ている・出かけている間はほとんど. 同居相手がいれば早い. 料理をすれば洗い物, 来客のあとは散らかる).
- 家事 (一人の時間) と「一緒に掃除」で片付く. 洗剤があるとはかどる. 一人の家事は, 全部か一つを選べる (一つなら早く済む).
  洗濯は雨・雪の日は部屋干しで, 片付く量が減る. ゴミが減るのは, ワールドごとに決まった週 2 日のゴミの日の朝 (5:00〜8:30) だけ
  (ほかの日はまとめておくだけで, 少ししか減らない). 同居相手との分担は core/chores.py.
- 家に招いた相手は, 来たときの家の様子に反応する. 同居相手は, 日々の家の様子に反応する (一日に一度ほど, 気づいたときだけ).
  反応は性格しだい: きれい好き (traits.neat) ほど散らかりを気にし, 片付いていれば好印象を持ちやすい. 世話焼き (traits.carer) ほど,
  散らかっていると片付けを手伝い出す. 気にしない人もいる.
- 現実的であること: 片付いていても必ず好印象になるわけではない (気づかないこともある). 散らかっていても気にしない人もいる.
"""
import random
import time
from datetime import datetime

from . import season as season_mod
from . import store

PARTS = (("mess", "部屋の散らかり", 0.4), ("dishes", "洗い物", 0.2), ("laundry", "洗濯物", 0.2), ("trash", "ゴミ", 0.2))
PART_LABEL = {k: n for k, n, _ in PARTS}
# 家にいて起きている間の, 1 時間あたりのたまり方
RATE = {"mess": 0.45, "dishes": 0.9, "laundry": 0.5, "trash": 0.35}
WORDS = {
    "mess": ["片付いている", "少し物が出ている", "物が出しっぱなし", "足の踏み場が少ない", "足の踏み場もない"],
    "dishes": ["洗い物はない", "少したまっている", "流しにたまっている", "流しにあふれている", "流しが山になっている"],
    "laundry": ["洗濯物はない", "少したまっている", "かごにたまっている", "かごからあふれている", "着る服がなくなりそう"],
    "trash": ["ゴミはない", "少したまっている", "ゴミ箱がいっぱい", "ゴミ袋が並んでいる", "ゴミ袋が山になっている"],
}
LEVELS = ((15, "きれいに片付いている"), (35, "まあまあ片付いている"), (55, "少し散らかっている"), (75, "散らかっている"),
          (101, "かなり散らかっている"))

# 共通のセリフ (性格プリセットに無ければ)
LINES = {
    "home.guest_clean": "きれいにしてるんですね。ちょっと見直しちゃいました。",
    "home.guest_messy_mind": "……ちょっと散らかってますね。人を呼ぶなら、片付けておいてほしかったです。",
    "home.guest_messy_ok": "散らかってても平気ですよ。{call}らしくて、ほっとします。",
    "home.guest_messy_help": "あの……ちょっとだけ、片付けてもいいですか？ 気になっちゃって。",
    "home.live_clean": "最近、お部屋がきれいで気持ちいいですね。",
    "home.live_messy": "{call}、ちょっと散らかってきましたよ？ そろそろ片付けましょう。",
    "home.live_messy_help": "散らかってたので、少し片付けておきました。",
    "home.wait_back": "あ、おかえりなさい。",
    "home.wait_back_long": "……おかえりなさい。けっこう待ちましたよ。",
    "home.wait_gone": "待ってたんですけど、そろそろ帰らないといけないので、先に帰りますね。",
    "home.out_ok": "はい、いってらっしゃい。待ってますね。",
    "home.out_no": "えっ、今からですか？ ……せっかく来たのに。もう少し、ここにいてくれませんか。",
    "home.out_leave": "じゃあ、{fp}もそろそろ帰りますね。",
    "home.busy_ok": "どうぞ、気にしないでください。{fp}はのんびりしてますから。",
    "home.busy_no": "今ですか？ ……せっかく来てるのに。それ、あとにしてもらえませんか。",
    "home.busy_leave": "あ、忙しいなら、{fp}はそろそろ帰りますね。",
    "home.live_out_no": "えー、今から出かけるんですか？ もう少し一緒にいてくださいよ。",
    "home.live_busy_no": "今はやめて、こっちにいてください。……ちょっとだけでいいので。",
    # 相手の家に泊めてもらっていて, あなたが一人で出かける (相手は自分の家で待つ. core/stay.py)
    "home.host_out_ok": "いってらっしゃい。鍵は開けておきますね。",
    "home.host_out_no": "えっ、今から出かけるんですか？ ……せっかく泊まっていくのに。もう少し、ここにいてください。",
    "home.host_out_leave": "……出かけるなら、今日はもう帰ったほうがいいんじゃないですか。",
    "home.host_wait_back": "あ、おかえりなさい。",
    "home.host_wait_back_long": "……おかえりなさい。ずいぶん遅かったですね。",
    "home.host_wait_gone": "結局、戻ってこなかったんですね。……泊まっていくって言ったのに。",
}
SCENE_LABEL = {
    "home.guest_clean": "招いた相手 / 片付いていて好印象", "home.guest_messy_mind": "招いた相手 / 散らかっていて気にする",
    "home.guest_messy_ok": "招いた相手 / 散らかっていても気にしない", "home.guest_messy_help": "招いた相手 / 散らかっていて片付けを手伝い出す",
    "home.live_clean": "同居相手 / 片付いていて気持ちいい", "home.live_messy": "同居相手 / 散らかっていて気にする",
    "home.live_messy_help": "同居相手 / 散らかっていたので片付けてくれた",
    "home.wait_back": "留守番 / 招いた相手を家に残して出かけ、少しで帰った",
    "home.wait_back_long": "留守番 / 招いた相手を家に残して出かけ、長く待たせて帰った",
    "home.wait_gone": "留守番 / 待っていたが、帰ってこないので先に帰った（メッセージ）",
    "home.out_ok": "留守番 / 出かけると告げられて、送り出す",
    "home.out_no": "留守番 / 出かけると告げられて、引き止める（一緒にいたい・待ちたくない）",
    "home.out_leave": "留守番 / 出かけると告げられて、自分も帰ると言う",
    "home.busy_ok": "招いた相手 / 一人ですること（家事・読書など）を告げられて、どうぞと言う",
    "home.busy_no": "招いた相手 / 一人ですることを告げられて、今はしないでと言う",
    "home.busy_leave": "招いた相手 / 一人ですることを告げられて、それなら帰ると言う",
    "home.live_out_no": "同居相手 / 出かけると告げられて、引き止める",
    "home.live_busy_no": "同居相手 / 一人ですること（家事・読書・内職など）を告げられて、今はしないでと言う",
    "home.host_out_ok": "泊めている / 泊まりに来た人が一人で出かけると言い、自分の家で送り出す",
    "home.host_out_no": "泊めている / 泊まりに来た人が一人で出かけると言い、引き止める",
    "home.host_out_leave": "泊めている / 泊まりに来た人が一人で出かけると言い、それなら今日は帰ればと言う",
    "home.host_wait_back": "泊めている / 一人で出かけた人が、少しで自分の家に戻ってきた",
    "home.host_wait_back_long": "泊めている / 一人で出かけた人が、長く待たせて自分の家に戻ってきた",
    "home.host_wait_gone": "泊めている / 一人で出かけた人が、朝まで戻ってこなかった（メッセージ）",
}


def level_of(score):
    for i, (hi, label) in enumerate(LEVELS):
        if score < hi:
            return i, label
    return len(LEVELS) - 1, LEVELS[-1][1]


class Home:
    def __init__(self, app):
        self.app = app
        self._rec = None
        self._wid = None
        self.last_key = None      # いちばん最近の反応の場面 (home.<場面>)

    # ------------------------------------------------------------------ 記録
    def rec(self):
        if self._rec is None or self._wid != store.WORLD:
            r = store.load(store.wpath("home.json"), None) or {}
            for k, _, _ in PARTS:
                r.setdefault(k, 10.0)
            r.setdefault("last_t", time.time())
            r.setdefault("live_seen", {})
            if not r.get("trash_days"):            # ゴミの日 (週 2 日. ワールドごとに決まる. 3 日あける)
                rnd = random.Random("trash:%s" % store.WORLD)
                a = rnd.randint(0, 3)
                r["trash_days"] = [a, a + 3]
            self._rec, self._wid = r, store.WORLD
        return self._rec

    def save(self):
        store.save(store.wpath("home.json"), self.rec())

    # ------------------------------------------------------------------ 冷暖房 (S39. 室温の式は core/season.py)
    def ac_mode(self):
        m = self.rec().get("aircon")
        return m if m in season_mod.AC_MODES else season_mod.AC_DEFAULT

    def set_ac(self, mode):
        """あなたが「家の様子」で変える. 同居相手がそばにいれば気づく (core/aircon.py. S58)."""
        if mode not in season_mod.AC_MODES:
            raise ValueError("冷暖房の使い方が分かりません")
        old = self.ac_mode()
        self.set_mode(mode)
        e = self.app.aircon.changed(old, mode)
        return dict({"ok": True, "aircon": self.ac_view()}, **({"entry": e} if e else {}))

    def set_mode(self, mode):
        self.rec()["aircon"] = mode
        self.save()

    def room_now(self, t=None):
        """あなたの家のいまの (室温, 冷暖房の動き)."""
        dt = datetime.fromtimestamp(t or time.time())
        return season_mod.room(season_mod.temp(dt), self.ac_mode())

    def ac_add(self, t, h):
        """あなたが家にいる t から h 時間ぶんの電気代をためる (月ごと. 払うのは月はじめ: life.tick_world). 動いていれば (室温, 動き) を返す."""
        r = self.rec()
        tc = season_mod.temp(datetime.fromtimestamp(t))
        yen = season_mod.ac_yen(tc, self.ac_mode()) * h
        b = r.get("ac_bill") or {}
        if yen > 0 and t > float(b.get("upto", 0)):            # 数えた時間は二度数えない
            b = r.setdefault("ac_bill", {})
            b["upto"] = t
            mk = datetime.fromtimestamp(t).strftime("%Y-%m")
            if b.get("month") != mk:            # 前の月の分が払われずに残っていたら, ここで足しておく (払うのは次の月はじめ)
                b["carry"] = round(float(b.get("carry", 0)) + float(b.get("yen", 0)), 2)
                b.update(month=mk, yen=0.0, hours=0.0)
            b["yen"] = round(float(b.get("yen", 0)) + yen, 2)
            b["hours"] = round(float(b.get("hours", 0)) + h, 3)
            self._dirty = True
        return season_mod.room(tc, self.ac_mode())

    def ac_take(self, t):
        """月はじめに払う電気代 (前の月まで. 払ったらここから消える). 円."""
        b = self.rec().get("ac_bill") or {}
        mk = datetime.fromtimestamp(t).strftime("%Y-%m")
        yen = float(b.get("carry", 0)) + (float(b.get("yen", 0)) if b.get("month") != mk else 0.0)
        if yen <= 0:
            return 0
        b["carry"] = 0.0
        if b.get("month") != mk:
            b.update(month=mk, yen=0.0, hours=0.0)
        self.save()
        return int(round(yen))

    def flush(self):
        if getattr(self, "_dirty", False):
            self._dirty = False
            self.save()

    def ac_view(self):
        r, run = self.room_now()
        b = self.rec().get("ac_bill") or {}
        mk = datetime.now().strftime("%Y-%m")
        mode = self.ac_mode()
        return {"mode": mode, "modes": [{"id": k, "label": season_mod.AC_LABEL[k], "set": season_mod.AC_MODES[k]} for k in season_mod.AC_MODES],
                "room": int(round(r)), "run": run or "",
                "bill": int(round(float(b.get("yen", 0)) if b.get("month") == mk else 0) + float(b.get("carry", 0))),
                "hours": round(float(b.get("hours", 0)) if b.get("month") == mk else 0, 1)}

    def score(self):
        r = self.rec()
        return round(sum(float(r[k]) * w for k, _, w in PARTS), 1)

    def add(self, **amounts):
        r = self.rec()
        for k, v in amounts.items():
            r[k] = max(0.0, min(100.0, float(r[k]) + float(v)))
        self.save()

    # ------------------------------------------------------------------ 時間とともにたまる
    def tick(self, now=None):
        now = now or time.time()
        r = self.rec()
        t = max(float(r.get("last_t", now)), now - 14 * 86400)
        if now - t < 600:
            return
        live = self.app.bonds.living()
        step = 1800.0
        while t < now:
            seg = min(step, now - t)
            mode = self.app.presence.at(t + seg / 2)
            # 画面を閉じている間 (gone) は, 家にいたり出かけていたり. ならして半分ほど
            f = 0.05 if mode in ("work", "out") else 0.15 if mode == "sleep" else 0.5 if mode == "gone" else 1.0
            if live:
                f += 0.6           # 同居相手も暮らしている
            if self.app.bonds.with_rec() and (self.app.bonds.with_rec() or {}).get("mode") == "guest":
                f += 0.5           # 来客中
            for k, _, _ in PARTS:
                r[k] = min(100.0, float(r[k]) + RATE[k] * f * seg / 3600.0 * random.uniform(0.7, 1.3))
            t += seg
        r["last_t"] = now
        self.save()

    # ------------------------------------------------------------------ ゴミの日・天気
    def trash_days(self):
        return list(self.rec()["trash_days"])

    def trash_ok(self, now=None):
        """いまゴミを出せるか (ゴミの日の朝 5:00〜8:30)."""
        d = datetime.fromtimestamp(now or time.time())
        return d.weekday() in self.trash_days() and 5 * 60 <= d.hour * 60 + d.minute < 8 * 60 + 30

    @staticmethod
    def wet(now=None):
        from .outdoor import weather
        return weather(datetime.fromtimestamp(now or time.time()))["id"] in ("rain", "snow")

    # ------------------------------------------------------------------ 片付ける
    def clean(self, power, parts=None, now=None):
        """片付ける (power = 片付く量の合計). parts: 片付けるもの (無ければ全部). たまっているものほど多く片付く.
        洗濯は雨・雪なら部屋干し (6 割), 最高気温 8℃ 以下の日は乾きにくい (8 割), ゴミはゴミの日の朝でなければまとめるだけ (2 割). (前の目安, 後の目安, 添える注意) を返す."""
        r = self.rec()
        before = self.score()
        keys = [k for k, _, _ in PARTS if not parts or k in parts]
        total = sum(float(r[k]) for k in keys) or 1.0
        notes = []
        for k in keys:
            got = power * float(r[k]) / total
            if k == "laundry" and self.wet(now) and float(r[k]) >= 5:
                got *= 0.6
                notes.append("雨で部屋干し、乾きにくい")
            elif k == "laundry" and float(r[k]) >= 5:
                dm, why = season_mod.dry_mult(datetime.fromtimestamp(now or time.time()))     # 寒い日は乾きにくい (S39)
                if why:
                    got *= dm
                    notes.append(why)
            if k == "trash" and not self.trash_ok(now) and float(r[k]) >= 5:
                got *= 0.2
                notes.append("ゴミの日じゃないので、まとめておいただけ")
            r[k] = max(0.0, float(r[k]) - got)
        if hasattr(self.app, "visitmark"):
            self.app.visitmark.wipe(power, now)        # 片付けると, ほかの人が来た跡も薄れる (A68)
        self.save()
        return before, self.score(), notes

    def chores(self, h, soap, jit, part=None, now=None):
        """一人の時間の家事 (h 時間. part: 一つだけ片付けるなら. soap: 洗剤が足りた割合 0〜1. 途中で切れたら, そのぶんだけ). 片付き具合の説明を返す."""
        before, after, notes = self.clean(100.0 * h * (0.55 + 0.45 * float(soap)) * jit, [part] if part else None, now)
        if part:
            r = self.rec()
            how = "%sは「%s」" % (PART_LABEL[part], WORDS[part][min(4, int(float(r[part]) // 20))])
        else:
            how = "家は「%s」→「%s」" % (level_of(before)[1], level_of(after)[1])
        return how + ("。" + "・".join(notes) if notes else "")

    # ------------------------------------------------------------------ 性格
    def _attitude(self, char):
        """散らかっているのを見たときの受け止め方: mind (気にする) / ok (気にしない) / help (片付けを手伝い出す)."""
        tr = self.app.traits(char)
        neat, carer = float(tr.get("neat", 0)), float(tr.get("carer", 0.2))
        w = {"mind": 1.0 + max(0.0, neat) / 3.0, "ok": 1.0 + max(0.0, -neat) / 3.0, "help": carer * 3.0}
        return random.choices(list(w), list(w.values()))[0]

    def _line(self, char, key):
        self.last_key = key
        return self.app.persona_text(char, key) or LINES[key]

    # ------------------------------------------------------------------ 招いた相手が来たとき
    def on_guest(self, char, st, now):
        """家に招いた相手が, 家の様子に反応する. (セリフ or None, 効果) を返す."""
        app = self.app
        neat = float(app.traits(char).get("neat", 0))
        s = self.score()
        key, eff = None, {}
        if s < 25:
            if random.random() < 0.45 + neat / 40.0:          # 片付いていても, 気づかない・何とも思わないことはある
                key, eff = "home.guest_clean", {"mood": random.uniform(2, 5), "affection": random.uniform(0.5, 2), "trust": random.uniform(0, 1)}
        elif s >= 50 or (s >= 35 and random.random() < 0.4 * max(0.0, min(1.0, (neat - 1) / 5.0))):    # 少しの散らかりは, きれい好きほど目に入る (連続値)
            att = self._attitude(char)
            if att == "mind":
                k = 1 + max(0.0, neat) / 10.0
                key, eff = "home.guest_messy_mind", {"mood": -random.uniform(2, 5) * k, "affection": -random.uniform(0, 1.5) * k}
                app.life.add_reason(st, "player", "bad", "%sの家が散らかっていた" % app.pronouns(char)[2], now, told=True,
                                    delta=eff["mood"], action="_home")
            elif att == "help":
                key, eff = "home.guest_messy_help", {"energy": -5, "trust": random.uniform(0, 1.5)}
                self.clean(random.uniform(15, 30))
            else:
                key, eff = "home.guest_messy_ok", {"stress": -random.uniform(0, 3)}
        if not key:
            return None, {}
        eff, _ = app.bonds.realize(char, st, eff, "_home", now)
        return self._line(char, key), eff

    def guest_left(self):
        self.add(mess=random.uniform(3, 8), dishes=random.uniform(3, 8))      # 来客のあとは少し散らかる

    # ------------------------------------------------------------------ 留守番 (招いた相手を家に残して出かける)
    # 家に招いている相手 (お泊りも) を残して一人で出かけても, 別れたことにはならない. 相手は家で待つ (with.left_t = 出た時刻).
    # 出ている間は離れている (bonds.mode が None). 帰ったら相手が反応する: 少しなら「おかえり」, 待たせるほど機嫌が下がる
    # (性格の absence = 離れていることへの敏感さ). 寝ている間に出て寝ている間に戻ったなら何も言わない (知らない).
    # いられる時間 (with.until. 泊まりなら朝) を過ぎても帰らなければ, 待たずに帰る (メッセージを残す. 機嫌と少しの好感度).
    # 出ている間に別の人と会った (bonds.start) ときも, 待ちきれずに帰る.
    WAIT_FREE_MIN = 30          # これくらいまでは待たせても気にしない
    WAIT_MOOD_PER_10MIN = 1.0   # それを超えた 10 分ごとの機嫌の下がり (性格の absence 倍)
    WAIT_MOOD_MAX = 15

    # 一人ですることを始める前にひと言 (そばにいる同居相手・家に招いている相手に. 入浴中ならドア越し. 寝ていれば言えない).
    # group: out = 出かける (外出・ジョギング) / home = 家でする (家事・研鑽・読書・休む・映画・テレビ・内職).
    # 答えは機嫌・寂しさ・好感度と性格 (absence) しだい: ok = どうぞ / no = 今はしないで (一緒にいたい・待ちたくない. 始めない) /
    # leave = 招いた相手だけ, 自分も帰ると言う (相手は帰り, 一人で始める). 家ですることは出かけるより引き止めが弱い.
    # 引き止められてすぐ (ASK_AGAIN_MIN 以内) にまた言うと, 折れるか (招いた相手なら) 嫌になって帰るほうへ寄る.
    # 声をかけずに始めたら (solo.start の tell=False), その間, 相手の寂しさが少しずつ募る (UNTOLD_LONELY. engine の時間の進み).
    ASK_AGAIN_MIN = 30
    HOME_F = 0.6                # 家ですることの見込みの弱め (引き止め・帰る)
    UNTOLD_LONELY = 1.5         # 声をかけずに一人のことをしている間の, 寂しさの増え (1 時間あたり. 性格 absence × 好感度しだい)

    def out_odds(self, char, st, w, now, group="out", live=False):
        """ひと言に対する答えの見込み {ok, no, leave} (足して 1). w: 招いている相手の with (同居相手なら None)."""
        p = st["params"]
        k = float(self.app.traits(char).get("absence", 1.0))
        no = 0.06 + 0.2 * (k - 1) + max(0.0, float(p.get("loneliness", 0)) - 50) / 120 + max(0.0, float(p.get("affection", 0)) - 75) / 150
        leave = 0.0
        if not live:
            leave = 0.04 + max(0.0, 45 - float(p.get("mood", 50))) / 60
            if not (w or {}).get("stay"):
                leave += 0.1 if now - float((w or {}).get("t", now)) >= 2 * 3600 else 0.0     # もう長くいる: 帰るきっかけに
            else:
                leave *= 0.4                                                                  # 泊まりに来ている: 帰るとは言いにくい
        if group == "home":
            no, leave = no * self.HOME_F, leave * self.HOME_F
        last = st.get("ask_out") or {}
        if not live and float(last.get("t", 0)) < float((w or {}).get("t", 0)):
            last = {}                                                                         # 前に来たときのこと
        if last.get("ans") == "no" and now - float(last.get("t", 0)) < self.ASK_AGAIN_MIN * 60:
            no = no * 0.5                                                                     # 重ねて言われた
            if not live:
                leave += 0.25
        no, leave = min(0.5, max(0.0, no)), min(0.5, max(0.0, leave))
        return {"ok": 1 - no - leave, "no": no, "leave": leave}

    def tell_target(self, cid=None):
        """ひと言をかける相手: そばにいる人のうち, 同居相手 (家で一緒) か家に招いている相手. (cid, live) か (None, False)."""
        app = self.app
        c = app.solo.near(cid)
        if not c:
            return None, False
        m = app.bonds.mode(c)
        if m == "guest" or (m == "visit" and app.stay.host_stay()):     # 招いている相手 / 泊めてもらっている相手
            return c, False
        if m == "home" and app.bonds.living() == c:
            return c, True
        return None, False

    def ask(self, group, cid=None, now=None, say=None):
        """一人のことを始める前のひと言. 声をかけられなければ None (相手がいない・寝ている).
        {ans: ok / no / leave, cid, live, entry, text} を返す. leave なら相手はもう帰っている (別れた).
        同居相手の ok は記録を書かない (呼ぶ側が, いつもの「ちょっと出かけてくる」「作業するね」の反応にする)."""
        app = self.app
        now = now or time.time()
        cid, live = self.tell_target(cid)
        if not cid:
            return None
        char, st = app.chars[cid], app.state(cid)
        scene = app.scene_at(char, st, datetime.fromtimestamp(now))
        if scene["asleep"]:
            return None                                  # 寝ている: 言えない (黙って始める)
        last = st.get("ask_out") or {}
        since = 0.0 if live else float((app.bonds.with_rec() or {}).get("t", 0))      # 招いた相手: 今回来てからのことだけ
        if float(last.get("t", 0)) < since:
            last = {}
        again = last.get("ans") == "ok" and last.get("group") == group and now - float(last.get("t", 0)) < 15 * 60
        if again and live:
            return {"ans": "ok", "cid": cid, "live": live, "entry": None, "text": None, "again": True}     # さっき「どうぞ」と言われた (反応は呼ぶ側の go_busy で)
        if again:
            ans = "ok"                                   # さっき「どうぞ」と言われた: 答えは引き直さないが, 声をかければ返事はする (上がってすぐ入り直す など)
        else:
            odds = self.out_odds(char, st, app.bonds.with_rec() if not live else None, now, group, live)
            ans = random.choices(list(odds), list(odds.values()))[0]
            app.trace.add("guest", "一人のことを告げた", cid, now, group=group, live=live, ans=ans, **{k: round(v, 3) for k, v in odds.items()})
            st["ask_out"] = {"t": now, "ans": ans, "group": group}
        name = char.get("name", "")
        res = {"ans": ans, "cid": cid, "live": live, "entry": None, "again": again,
               "text": {"ok": "（%sに声をかけた）" % name,
                        "no": "（%sに「今はしないで」と言われて、やめておいた）" % name if group == "home"
                        else "（%sに引き止められて、出かけるのをやめた）" % name,
                        "leave": "（泊まらずに、%sの家を出ることになった）" % name if not live and app.stay.host_stay()
                        else "（%sは帰ることになった）" % name}[ans]}
        if live and ans == "ok":
            app.save_state(cid)
            return res
        eff = {}
        if ans == "leave":
            eff = {"mood": -random.uniform(0.5, 2)}
            app.apply_effects(st, eff, now)
        say = say or ("ちょっと出かけてくるね" if group == "out" else "ちょっとやることがあるから、少しいいかな")
        lead = "（浴室のドア越しに「%s」と声をかけた）" % say if scene.get("activity") == "bath" else "（「%s」と声をかけた）" % say
        key = {("out", False): "home.out_", ("home", False): "home.busy_", ("out", True): "home.live_out_", ("home", True): "home.live_busy_"}[(group, live)] + ans
        if not live and app.stay.host_stay():
            key = "home.host_out_" + ans                 # 泊めてもらっている相手の家から出かける (相手は自分の家で待つ)
        res["entry"] = app.note_entry(char, st, now, "_ask_out", "一人のことを告げた", "🚪" if group == "out" else "💬",
                                      "%s「%s」" % (lead, self._line(char, key)), {k: round(v, 1) for k, v in eff.items()})
        if ans == "leave":
            app.bonds.end(go_home=False)
        app.save_state(cid)
        return res

    def ask_out(self, now=None):
        """出かける前のひと言 (招いている相手・同居相手). ask("out")."""
        return self.ask("out", None, now)

    def untold_lonely(self, char, st, t):
        """声をかけずに一人のことを始めた相手の, いま (t) の寂しさの増え (1 時間あたり). 無ければ 0.
        同居相手が家にいる / 招いた相手が家にいる (留守番も) 間だけ. 好感度が低ければほとんど募らない."""
        app = self.app
        p = app.presence.rec()
        if p.get("untold") != char["id"] or app.presence.at(t) not in ("busy", "out"):
            return 0.0
        w = app.bonds.with_rec()
        here = (w and w.get("cid") == char["id"] and (w.get("mode") == "guest" or app.stay.host_stay(w))) or             (app.bonds.living() == char["id"] and not app.scene_flags(char, st, datetime.fromtimestamp(t))["away"])
        if not here:
            return 0.0
        k = float(app.traits(char).get("absence", 1.0))
        close = min(1.4, max(0.3, float(st["params"].get("affection", 50)) / 70.0))
        return self.UNTOLD_LONELY * k * close

    def leave_guest(self, now):
        """招いている相手を家に残して出かけた / 泊めてもらっている家から一人で出かけた (別れない).
        出た時刻を残す (何度出ても, 最初の時刻のまま)."""
        w = self.app.bonds.with_rec()
        if w and (w.get("mode") == "guest" or self.app.stay.host_stay(w)) and not w.get("left_t"):
            w["left_t"] = now
            self.app.bonds.save()

    def _wait_mood(self, char, mins, untold=False):
        """待たせた分の機嫌. 黙って出ていた (untold) なら, 待たせた時間が最初から響く."""
        over = max(0.0, mins - (0 if untold else self.WAIT_FREE_MIN))
        if over <= 0:
            return 0.0
        k = float(self.app.traits(char).get("absence", 1.0))
        return -min(self.WAIT_MOOD_MAX, over / 10.0 * self.WAIT_MOOD_PER_10MIN * k * random.uniform(0.7, 1.2))

    def wait_check(self, cid, st, now, quiet=False):
        """留守番の相手 (bonds.sync・帰ったとき come_back から). 帰ってきた → 反応, いられる時間を過ぎた → 帰る.
        何かあれば, その記録 (書かなかったときは True). 何もなければ False."""
        app = self.app
        w = app.bonds.with_rec()
        if not w or w.get("cid") != cid or not (w.get("mode") == "guest" or app.stay.host_stay(w)) or not w.get("left_t"):
            return False
        until = float(w.get("until", 0))                # 泊まりなら朝まで (stay で延びている)
        if app.presence.at(now) not in ("out", "work"):
            ll = app.presence.rec().get("last_left") or {}
            back = float(ll["back"]) if float(ll.get("back", 0)) >= float(w["left_t"]) else now     # 家に着いた時刻
            if back < until:
                return self.wait_back(cid, st, now, quiet=quiet) or True
            return self.wait_gone(cid, st, until, quiet=quiet) or True
        if now >= until:
            return self.wait_gone(cid, st, until, quiet=quiet) or True
        return False

    def wait_back(self, cid, st, now, quiet=False):
        """留守番していた相手のところへ帰った."""
        app = self.app
        w = app.bonds.with_rec()
        char = app.chars[cid]
        left = float(w.pop("left_t"))
        untold = bool(w.pop("left_untold", None))
        app.bonds.save()
        mins = max(0.0, (now - left) / 60.0)
        dt = datetime.fromtimestamp(now)
        if app.scene_flags(char, st, dt)["asleep"]:
            return None                                 # 寝ている: 出ていたことを知らない
        mood = self._wait_mood(char, mins, untold)
        host = bool(app.stay.host_stay(w))               # 泊めている側 (相手の家に戻った)
        key = ("home.host_" if host else "home.") + ("wait_back_long" if mood <= -3 else "wait_back")
        eff = {"mood": mood} if mood else {}
        if mood:
            app.apply_effects(st, eff, now)
            app.life.add_reason(st, "player", "bad", "%s%d分ほど待たされた%s" % ("泊まりに来たのに出かけて、" if host else "家で", round(mins),
                                                                           "（黙って出かけていた）" if untold else ""), now,
                                told=key == "home.wait_back_long",
                                delta=mood, action="_wait")
        app.save_state(cid)
        if quiet:
            return None
        return app.note_entry(char, st, now, "_wait_back", "おかえり", "🏠", "「%s」" % self._line(char, key),
                              {k: round(v, 1) for k, v in eff.items()})

    def wait_gone(self, cid, st, t, quiet=False):
        """留守番していた相手が, 待たずに帰った (いられる時間を過ぎた / 出先で別の人と会った)."""
        app = self.app
        w = app.bonds.with_rec()
        char = app.chars[cid]
        mins = max(0.0, (t - float(w.get("left_t", t))) / 60.0)
        host = bool(app.stay.host_stay(w))               # 泊めている側: 朝まで戻ってこなかった (泊まりはここで終わる)
        eff = {"mood": self._wait_mood(char, mins, bool(w.get("left_untold"))) - random.uniform(1, 3), "affection": -random.uniform(0.5, 2)}
        app.apply_effects(st, eff, t)
        app.life.add_reason(st, "player", "bad", "泊まっていくと言ったのに、出かけたまま戻ってこなかった" if host
                            else "家で待っていたのに帰ってこなかった", t, told=True, delta=eff["mood"], action="_wait")
        app.bonds.end(go_home=False)
        app.save_state(cid)
        if quiet:
            return None
        return app.note_entry(char, st, t, "_wait_gone", "戻らなかった" if host else "先に帰った", "📱",
                              "📱『%s』" % self._line(char, "home.host_wait_gone" if host else "home.wait_gone"),
                              {k: round(v, 1) for k, v in eff.items()})

    # ------------------------------------------------------------------ 同居相手 (日々の家の様子)
    def live_check(self, char, st, now):
        """同居相手が, 日々の家の様子に反応する (一日に一度ほど, 気づいたときだけ). (セリフ or None, 効果) を返す."""
        app = self.app
        r = self.rec()
        cid = char["id"]
        if now - float(r["live_seen"].get(cid, 0)) < 20 * 3600 or random.random() > 0.35:
            return None, {}
        r["live_seen"][cid] = now
        self.save()
        neat = float(app.traits(char).get("neat", 0))
        s = self.score()
        key, eff = None, {}
        if s < 20 and random.random() < 0.4 + neat / 40.0:
            key, eff = "home.live_clean", {"mood": random.uniform(1, 3), "stress": -random.uniform(1, 3)}
        elif s >= 55:
            att = self._attitude(char)
            if att == "mind":
                k = 1 + max(0.0, neat) / 10.0
                key, eff = "home.live_messy", {"mood": -random.uniform(1, 4) * k, "stress": random.uniform(1, 4) * k}
                app.life.add_reason(st, "player", "bad", "家が散らかっている", now, told=True, delta=eff["mood"], action="_home")
            elif att == "help":
                key, eff = "home.live_messy_help", {"energy": -6}
                app.manners.favor(st, "tidy", now)         # 片付けてくれた (お礼の心当たり)
                self.clean(random.uniform(20, 35))
        if not key:
            return None, {}
        return self._line(char, key), eff

    def notice_chores(self, h, soap, now, jit):
        """一人で家事をした: 同居相手が気づけば機嫌が上がる (気づくかどうかは偶然). 添える説明 or ""."""
        app, L = self.app, self.app.life
        live = app.bonds.living()
        if not live or h < 0.25 or random.random() >= 0.3 + 0.3 * float(soap):
            return ""
        st, char = app.state(live), app.char(live)
        neat = float(app.traits(char).get("neat", 0))
        d = app.apply_effects(st, {"mood": round(min(4.0, 1.5 * h) * jit * (1 + max(0.0, neat) / 20.0), 1), "stress": -round(min(5.0, 2 * h), 1)})
        L.add_reason(st, "player", "good", "%sが家事をしてくれた" % app.pronouns(char)[2], now, told=True,
                     delta=d.get("mood", 0), action="_chores")
        app.save_state(live)
        return "。%sが気づいてくれたようだ" % char.get("name", "")

    # ------------------------------------------------------------------ 表示
    def view(self):
        r = self.rec()
        s = self.score()
        lv, label = level_of(s)
        parts = []
        for k, name, _ in PARTS:
            v = float(r[k])
            parts.append({"id": k, "label": name, "value": round(v, 1), "word": WORDS[k][min(4, int(v // 20))]})
        worst = max(parts, key=lambda p: p["value"])
        return {"score": s, "level": lv, "label": label, "parts": parts,
                "hint": ("%sが気になる" % worst["label"]) if worst["value"] >= 40 else "",
                "at": datetime.now().strftime("%H:%M"),
                "trash_days": ["月火水木金土日"[d] for d in self.trash_days()], "trash_ok": self.trash_ok(), "wet": self.wet(), "aircon": self.ac_view(),
                "ambience": self.app.ambience.view()}
