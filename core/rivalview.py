"""嫉妬の作り直し 段 2 (A75): 相手の中の「あなたと X の間柄」の見立て・事前のお伺い・伝えてあったか / 嘘の掛け目.

- 見立て (st["rview"][X] = {v, t, src}): A から見た「あなたと X」. v は friend / romance (無ければ unknown).
  src は told (伝え聞いた) / seen (見た・察した). 嫉妬の重さ (bonds.rival_w) は事実ではなくこの見立てで決める.
  unknown のうちは事実寄りの決まったくじ (X が自覚ありなら多くは恋愛と見る).
- 会った中身 (X の st["met_what"][日] = {lv, t}): 一緒にいた時間 (bonds.log_with) から, その日いちばん重かった中身.
  用事 < 食事・お茶 < 遊び < 家 < 泊まり (LEVELS). 嘘を照らすのはこれ (約束の行き先・いた場所・泊まったか).
- お伺い (tell): 「X と〇〇してくるね」(メッセージ・対面). A は中身・見立て・夜遅さ・嫉妬しやすさ (依存度込み)・機嫌で
  気にしない / 軽く / その場で機嫌を損ねる / 黙って気にする に分かれる. 頻繁すぎる・恋愛と見ている X なら, 伺いそのものに腹を立てる.
  伝えたことは st["told_plan"][X] に残る (24 時間のうちに会えば「伝えてあった」).
- 気づいたとき (judge. bonds.notice から): いちばん最近会った日が 伝えてあった ×0.5 / 伝えずに会った ×1.5 / 中身が違う (嘘) ×2.
  伝えずに会った・嘘のときは, 伝えていなかった日々の中身と長さを掛ける (weight. A115): 中身はいちばん重かった段
  (食事・お茶を 1 に, 立ち話 0.32・用事 0.5・遊び 1.6・家 1.9・泊まり 2.2), 長さはその日々に会った分の合計 (bonds.day_mins.
  90 分で 1, 伸びるほど重いが 1.58 に頭打ち). 立ち話 (出先でばったり会って少し話した. core/street.py) は段 TALK として記録に残る.
  見たことから見立てを直す (同居・自覚・伝えていない遊び / 家 / 泊まり → 恋愛). 「友達」と伝えていたのに恋愛と分かれば ×1.3.
- あとから打ち明ける (confess. A116): 「X と〇〇してた」(メッセージ・対面). told_plan に after (会った日) の印つきで残り,
  気づいたときの掛け目は 伝えてあった と 隠していた の間 (打ち明けるのが早ければ ×1.1, 遅いほど ×1.5 に近づく. 中身と長さの掛け目は同じ).
  言った中身より重ければ嘘. 気づかれていなければ打ち明けた時点で知る (notice), もう気づかれていたら重さは動かさず, 機嫌がわずかに戻る.
- 出先で見かける (spotted): ばったり会った登録キャラ A が, あなたと一緒にいる X を見る (core/street.py).
"""
import math
import random
import time
from datetime import datetime

from . import places as places_mod

ERRAND, MEAL, FUN, HOME, STAY = range(5)
LEVELS = [("errand", "用事（買い物・近所・通う・診てもらう）"), ("meal", "食事・お茶"), ("fun", "遊び（遊園地・水族館・海など）"),
          ("home", "家に行く・招く"), ("stay", "泊まり")]
LV = {k: i for i, (k, _) in enumerate(LEVELS)}
LABEL = dict(LEVELS)
SHORT = {"errand": "用事", "meal": "ご飯", "fun": "お出かけ", "home": "家に行く話", "stay": "お泊まり"}
BASE = (0.05, 0.2, 0.5, 0.7, 1.0)        # 中身ごとの受け止めの重さ (恋愛と見ている X に)
TALK = -1                                # 立ち話 (出先でばったり会って少し話しただけ. core/street.py): 用事より下. 記録 (met_what) にだけ出る段
TALK_BASE, TALK_MIN = 0.02, 10.0         # 立ち話の重さ (BASE と同じ物差し) と長さ (分)
CONTENT_EXP = 0.5                        # 伝えずに会った重さの中身の掛け目 = (段の BASE / 食事の BASE) ** これ (A115)
LEN_REF, LEN_TAU = 90.0, 90.0            # 長さの掛け目: 会った分 (分) が LEN_REF で 1, 伸びるほど重いが 1 / (1 - e^-1) = 1.58 に頭打ち
FRIEND_F = 0.45                          # 友達と見ている X なら, この掛け目
DATE_DO = ("date", "picnic", "stargazing")
TOLD_WIN = 24 * 3600                     # 伝えてから, この間に会えば「伝えてあった」
ASK_SPAN = 3 * 86400                     # 伺いの頻度を数える幅
K_TOLD, K_HID, K_LIE, K_SAID = 0.5, 1.5, 2.0, 1.3
DAYS = 14
K_AFTER0, AFTER_TAU = 1.1, 3 * 86400     # あとから打ち明けた: すぐなら ×1.1, 会ってからの間が長いほど K_HID へ (3 日で 6 割寄る)
CONFESS_K = 0.35                         # 打ち明けた時点で知る重さ (軽め): 黙っていれば気づかれないこともある分を, 打ち明けは必ず知られるので
KNEW_BACK = 1.5                          # もう気づかれていたあとに打ち明けた: 機嫌のわずかな戻り (性格の値と揺らぎで散らす)

LINES = {
    "rv.ok": "うん、わかりました。いってらっしゃい。",
    "rv.light": "……{who}と{what}なんですね。わかりました、楽しんできてください。",
    "rv.upset": "……ふうん。{who}と、{what}ですか。……あんまりいい気はしないです。",
    "rv.annoyed": "それ、わざわざ{fp}に言わなくてもいいですよ。……聞いて、どうしたらいいんですか。",
    "rv.saw_romance": "……{who}とは、そういうことなんですね。",
    "rv.lie": "{who}と、本当は何してたんですか。……言ってたことと、違いますよね。",
    "rv.said_friend": "{who}のこと、友達って言ってませんでしたか。",
    "rv.cf_ok": "そうだったんですね。{who}と{what}、楽しかったですか？",
    "rv.cf_unaware": "……{who}と{what}だったんですね。言ってくれたのはいいですけど、ちょっと複雑です。",
    "rv.cf_knew": "……知ってました。でも、自分から言ってくれたのは、少しうれしいです。",
    "rv.cf_lie": "{what}、だけですか？ ……本当は、もっと違いましたよね。",
}
SCENE_LABEL = {
    "ok": "お伺い (X と〇〇してくるね) を聞いて, 気にしない ({who} に X の名前, {what} に中身)",
    "light": "お伺いを聞いて, 少し気にする (軽く)",
    "upset": "お伺いを聞いて, その場で機嫌を損ねる",
    "annoyed": "お伺いそのものに腹を立てる (わざわざ言わなくても・聞いてどうするの)",
    "saw_romance": "あなたと X の様子から, 恋愛の仲だと察した ({who})",
    "lie": "伝えられていた中身と実際が違った (嘘) と分かった ({who})",
    "said_friend": "友達と伝えられていた X と, 恋愛の仲だと分かった ({who})",
    "cf_ok": "あとから「X と〇〇してた」と打ち明けられた: あなたとの関係に自覚がなく, ただの近況として聞く ({who} {what})",
    "cf_unaware": "あとから打ち明けられた: 気づいていなかった (言わないよりはまし, でも複雑. {who} {what})",
    "cf_knew": "あとから打ち明けられた: もう気づいていた (重さは戻らないが, 自分から言ったことは少し和らぐ. {who} {what})",
    "cf_lie": "あとから打ち明けられたが, 言った中身より実際は重かった (嘘. {who} {what} に言った中身)",
}


def of_place(pid, do=None):
    """行き先 (と, することのコマンド) → 中身の段."""
    if places_mod.is_home(pid or ""):
        return HOME
    if do in DATE_DO:
        return FUN
    g = (places_mod.PLACES.get(pid) or {}).get("group")
    if g == "fun":
        return FUN
    if g == "eat" or str(pid or "").startswith("cafe"):
        return MEAL
    return ERRAND


class RivalView:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ 見立て
    def view(self, cid, other):
        """cid から見た あなたと other の間柄 ("friend" / "romance" / None = まだ分からない)."""
        r = (self.app.state(cid).get("rview") or {}).get(other)
        return r.get("v") if isinstance(r, dict) else None

    def romance(self, cid, other):
        """恋愛と見ているか. まだ分からなければ, 事実寄りの決まったくじ (組ごとに同じ答え)."""
        v = self.view(cid, other)
        if v:
            return v == "romance"
        fact = self.app.bonds.romantic(other)
        return random.Random("rv:%s:%s:%d" % (cid, other, fact)).random() < (0.8 if fact else 0.1)

    def _set(self, st, other, v, src, now):
        st.setdefault("rview", {})[other] = {"v": v, "t": now, "src": src}

    # ------------------------------------------------------------------ 会った中身
    def level_now(self, cid, t, asleep=False):
        """いま cid と会っている中身の段 (会っていない・同居の家なら None)."""
        app = self.app
        m = app.bonds.mode(cid, t)
        if m in ("visit", "guest"):
            return STAY if asleep or app.stay.staying(cid) else HOME
        if m == "meet":
            cur = app.activity.outdoor(t) or {}
            _, ov = app.activity.outing(t)
            return of_place(cur.get("place"), (ov or {}).get("from_action"))
        return None

    def log(self, cid, st, t, asleep):
        """一緒にいた時間の記録 (bonds.log_with) から: その日いちばん重かった中身と, 会い始めた時刻."""
        lv = self.level_now(cid, t, asleep)
        if lv is None:
            return
        mw = st.setdefault("met_what", {})
        day = self.app.bonds.with_day(t)
        d = mw.get(day)
        if not d:
            mw[day] = {"lv": lv, "t": t}
            for k in sorted(mw)[:-self.app.bonds.WITH_KEEP]:
                mw.pop(k, None)
        elif lv > d["lv"]:
            d["lv"] = lv

    def brief(self, cid, st, t):
        """出先でばったり会って少し立ち話をした (core/street.py. A115): 会った中身の記録に, 立ち話の段と長さを足す."""
        mw = st.setdefault("met_what", {})
        day = self.app.bonds.with_day(t)
        d = mw.get(day)
        if not d:
            d = mw[day] = {"lv": TALK, "t": t}
            for k in sorted(mw)[:-self.app.bonds.WITH_KEEP]:
                mw.pop(k, None)
        d["talk"] = round(float(d.get("talk", 0)) + TALK_MIN, 1)

    def weight(self, other, days):
        """伝えていなかった日々 [(日, {lv, t, talk})] の重さの掛け目 (A115): 中身 (いちばん重かった段) × 長さ (会った分の合計).
        友達と見ているか (FRIEND_F) は, 食事との比なので消える (友達の軽さは恋敵の重さ rival_w の側で効いている).
        一緒にいた時間の記録が無い日 (記録より古い・記録の前の版) は, 長さを LEN_REF (掛け目 1. いままでと同じ) とみなす."""
        if not days:
            return 1.0
        lv = max(int(d.get("lv", 0)) for _, d in days)
        c = ((TALK_BASE if lv < 0 else BASE[lv]) / BASE[MEAL]) ** CONTENT_EXP
        lg = self.app.bonds.with_log(self.app.state(other))
        m = 0.0
        for day, d in days:
            dm = self.app.bonds.day_mins(lg.get(day)) + float(d.get("talk", 0))
            m += dm if dm > 0 else (TALK_MIN if int(d.get("lv", 0)) < 0 else LEN_REF)
        return c * (1 - math.exp(-m / LEN_TAU)) / (1 - math.exp(-LEN_REF / LEN_TAU))

    def met_days(self, other, now):
        since = self.app.bonds.with_day(now - DAYS * 86400)
        mw = self.app.state(other).get("met_what") or {}
        return [(k, v) for k, v in sorted(mw.items()) if k > since and isinstance(v, dict)]

    def _told(self, st, other, t0):
        """t0 に会い始めた日に, 前もって伝えてあった中身の段 (無ければ None)."""
        best = None
        for x in (st.get("told_plan") or {}).get(other) or []:
            if x.get("after"):                                              # あとから打ち明けた分は _after で照らす (A116)
                continue
            before = x["t"] - 3600 <= t0 <= x["t"] + TOLD_WIN              # 前もって (会う少し前に言ったのも)
            during = x.get("now") and t0 <= x["t"] <= t0 + 18 * 3600        # 会っている最中に正直に答えた
            if before or during:
                best = max(-1 if best is None else best, LV.get(x["what"], 0))
        return best

    def _after(self, st, other, day, t0):
        """day (会った日) のことを, あとから打ち明けてあれば (言った段, 会い始めから打ち明けるまでの秒). 無ければ None (A116)."""
        best = None
        for x in (st.get("told_plan") or {}).get(other) or []:
            if x.get("after") == day:
                lv = LV.get(x["what"], 0)
                if best is None or lv > best[0]:
                    best = (lv, max(0.0, float(x["t"]) - float(t0)))
        return best

    @staticmethod
    def k_after(delay):
        """あとから打ち明けた掛け目: 伝えてあった (0.5) と隠していた (1.5) の間. 打ち明けが遅いほど隠していたに近い (連続)."""
        return K_AFTER0 + (K_HID - K_AFTER0) * (1 - math.exp(-delay / AFTER_TAU))

    def untold_day(self, cid, st, other, now):
        """打ち明けるとしたらどの日のことか: 最近 DAYS 日で, 前もって伝えておらず, まだ打ち明けていない, いちばん最近会った日 (日, 記録)."""
        for day, d in reversed(self.met_days(other, now)):
            if self._told(st, other, d["t"]) is None and self._after(st, other, day, d["t"]) is None:
                return day, d
        return None

    def confess(self, char, st, other, what, now, sent=None):
        """「X と〇〇してた」をあとから打ち明けられた (A116). 反応のキー (cf_ok / cf_unaware / cf_knew / cf_lie) と {who, what}."""
        app = self.app
        cid = char["id"]
        sent = sent or now
        extra = {"who": app.chars[other].get("name", other), "what": SHORT[what]}
        x = self.untold_day(cid, st, other, sent)
        day, d = x if x else (app.bonds.with_day(sent), None)
        told = st.setdefault("told_plan", {}).setdefault(other, [])
        told.append({"t": sent, "what": what, "after": day})
        del told[:-6]
        if not d or not app.bonds.aware(cid):        # 会った記録が無い (その人の知らないところ) / 自覚がない: ただの近況
            app.trace.add("rival", "打ち明けられた: 近況として", cid, now, other=other, what=what)
            return "cf_ok", extra
        lie = d["lv"] > LV[what]
        knew = float((st.get("jealous") or {}).get(other, 0)) >= float(d["t"])
        if knew:                                     # もう気づいていた: 重さは動かさない. 自分から言ったことは少しだけ和らぐ
            if not lie:
                back = KNEW_BACK * random.uniform(0.5, 1.4) * max(0.5, min(1.5, 2.0 - app.bonds.jealousy(char)))
                eff, _ = app.bonds.realize(char, st, {"mood": back}, "_confess", now)
                app.apply_effects(st, app.trait_effects(char, eff), now)
            key = "cf_lie" if lie else "cf_knew"
        else:                                        # 打ち明けで知る: 重さは judge (あとから打ち明けた掛け目. 嘘なら嘘)
            app.bonds.notice(char, st, other, now, k=CONFESS_K)
            key = "cf_lie" if lie else "cf_unaware"
        app.trace.add("rival", "打ち明けられた", cid, now, other=other, what=what, day=day, knew=knew, lie=lie, key=key)
        return key, extra

    # ------------------------------------------------------------------ お伺い
    def options(self, cid, now=None, past=False):
        """お伺いの欄: 誰と (cid 以外の顔ぶれ. 約束があればその中身を既定に) と, 中身.
        past: あとから打ち明ける欄 (A116). 既定は, まだ伝えていない最近会った日の中身."""
        app = self.app
        now = now or time.time()
        ppl = []
        st = app.state(cid) if past else None
        for o in app.chars:
            if o == cid or not app.bonds.stage(o):
                continue
            pre = None
            if past:
                x = self.untold_day(cid, st, o, now)
                ppl.append({"id": o, "name": app.chars[o].get("name", o), "pre": LEVELS[max(0, int(x[1]["lv"]))][0] if x else None})
                continue
            for x in app.appoint.all():
                if x.get("cid") == o and x.get("status") in ("set", "waiting") and now - 3600 <= float(x.get("t", 0)) <= now + TOLD_WIN:
                    pre = LEVELS[of_place(x.get("place"), x.get("do"))][0]
                    break
            ppl.append({"id": o, "name": app.chars[o].get("name", o), "pre": pre})
        return {"people": ppl, "whats": [{"id": k, "label": w} for k, w in LEVELS]}

    def parse(self, cid, pick):
        """対面の選び (「X|中身」) / メッセージの extra を (X, 中身) に. 違えば ValueError."""
        if isinstance(pick, dict):
            other, what = pick.get("who"), pick.get("what")
        else:
            other, _, what = str(pick or "").partition("|")
        if other == cid or other not in self.app.chars or not self.app.bonds.stage(other):
            raise ValueError("誰と会うのかを選んでください")
        if what not in LV:
            raise ValueError("何をしに行くのかを選んでください")
        return other, what

    def tell(self, char, st, other, what, now, sent=None):
        """「X と〇〇してくるね」を受け取った. 反応のキー (ok / light / upset / annoyed) と {who, what} を返す.
        効き目はここで当てる (返事をするかによらず)."""
        app = self.app
        cid = char["id"]
        sent = sent or now
        told = st.setdefault("told_plan", {}).setdefault(other, [])
        told.append({"t": sent, "what": what})
        del told[:-6]
        asks = [x for x in st.get("told_asks") or [] if sent - x < ASK_SPAN] + [sent]
        st["told_asks"] = asks[-10:]
        extra = {"who": app.chars[other].get("name", other), "what": SHORT[what]}
        if not app.bonds.aware(cid):              # あなたとの関係に自覚がなければ, ただの近況
            return "ok", extra
        j = app.bonds.jealousy(char)
        rom = self.romance(cid, other)
        v = self.view(cid, other)
        # 信じるか: 見て恋愛と思っているなら変わらない. 分からなければ信頼しだいで「友達」と受け取る
        if v is None and random.random() < 0.45 + float(st["params"].get("trust", 50)) / 200.0:
            self._set(st, other, "friend", "told", sent)
            rom = False
        elif v == "friend":
            st["rview"][other]["t"] = sent
        # 遊び・家・泊まりは, 友達と聞いていてもデートに見えることがある (嫉妬しやすいほど)
        if not rom and LV[what] >= FUN and random.random() < BASE[LV[what]] * 0.35 * j:
            self._set(st, other, "romance", "seen", sent)
            rom = True
        h = datetime.fromtimestamp(sent).hour
        late = h >= 22 or h < 5
        mood = float(st["params"].get("mood", 50))
        aw = app.bonds.aware_w(cid)
        lover = aw >= 1.0                          # 付き合っていなければ軽く, 責める立場ではないので信頼は下げない (A82. bonds.notice と同じ)
        score = BASE[LV[what]] * (1.0 if rom else FRIEND_F) * (1.3 if late else 1.0) * j \
            * max(0.6, min(1.4, 1 + (50 - mood) / 100.0)) * random.uniform(0.6, 1.4) * (1.0 if lover else max(aw, 0.15) * 2)
        many = len(asks) - 2
        p_annoy = (0.2 * many if many > 0 else 0.0) + (0.12 * (j - 0.8) if rom else 0.0)
        name = app.pronouns(char)[2]
        if random.random() < min(0.6, max(0.0, p_annoy)):
            key, eff = "annoyed", {"mood": -3.0, "stress": 2.0}
        elif score < 0.12:
            key, eff = "ok", {}
        elif score < 0.4:
            key, eff = "light", {"mood": -round(4 * score, 1)}
        elif random.random() < 0.45 + 0.3 * (j - 1.0):
            key, eff = ("upset", {"mood": -round(6 * score, 1), "trust": -round(1.5 * score, 1)}) if lover else \
                ("upset", {"mood": -round(6 * score, 1), "loneliness": round(3 * score, 1)})
        else:                                      # 黙って気にする: 言うことは「いってらっしゃい」
            key, eff = "ok", {"mood": -round(4 * score, 1)}
            app.life.add_reason(st, "player", "bad", "%sが%sと会う（%s）と言っていた" % (name, extra["who"], SHORT[what]),
                                now, told=False, delta=eff["mood"], action="_jealous")
        if eff:
            app.apply_effects(st, app.trait_effects(char, eff), now)
        app.trace.add("rival", "お伺いを受け取った", cid, now, other=other, what=what, rom=rom, score=round(score, 2), key=key)
        return key, extra

    def honest(self, char, st, other, now):
        """「誰かいるの？」に正直に答えた: いま会っている中身を伝えたことになる. 見立ては信頼しだいで「友達」."""
        lv = self.level_now(other, now)
        if lv is not None:
            told = st.setdefault("told_plan", {}).setdefault(other, [])
            told.append({"t": now, "what": LEVELS[lv][0], "now": True})
            del told[:-6]
        if self.view(char["id"], other) is None and random.random() < 0.45 + float(st["params"].get("trust", 50)) / 200.0:
            self._set(st, other, "friend", "told", now)

    # ------------------------------------------------------------------ 気づいたとき
    def judge(self, char, st, other, now, visit=None):
        """bonds.notice から: 重さの掛け目と, 口に出しうること (lie / said_friend / saw_romance / None).
        見立てを, 見たことから直す. visit: (来た時刻, 中身) 来客の跡・鉢合わせ (core/visitmark.py) なら, その来訪だけで照らす."""
        app = self.app
        cid = char["id"]
        days = self.met_days(other, now)
        if visit:
            day = app.bonds.with_day(visit[0])
            lv = max(int((dict(days).get(day) or {}).get("lv", 0)), LV[visit[1]])
            days = [(day, {"t": visit[0], "lv": lv})]
        k, say = 1.0, None
        hidden_romance = False
        last = None
        untold = []                          # 伝えていなかった日々 (隠していた・嘘). 重さに中身と長さを掛ける (A115)
        delay = None
        for day, d in days:
            told = self._told(st, other, d["t"])
            af = self._after(st, other, day, d["t"]) if told is None else None
            if af:                               # あとから打ち明けた (A116): 言ったより重ければ嘘
                st_ = "lie" if d["lv"] > af[0] else "after"
                delay = af[1]
            else:
                st_ = "hidden" if told is None else ("lie" if d["lv"] > told else "told")
            if st_ != "told":
                untold.append((day, d))
                if st_ != "after" and d["lv"] >= FUN:          # 打ち明けた遊び・家・泊まりは, 伝えてあったのと同じく恋愛の決め手にしない
                    hidden_romance = True
            last = st_
        if last == "told":
            k = K_TOLD
        elif last == "hidden":
            k = K_HID * self.weight(other, untold)
        elif last == "after":
            k = self.k_after(delay or 0.0) * self.weight(other, untold)
        elif last == "lie":
            k, say = K_LIE * self.weight(other, untold), "lie"
        old = (st.get("rview") or {}).get(other) or {}
        seen_rom = hidden_romance or app.bonds.stage(other) == "live" or app.bonds.romantic(other)
        if seen_rom:
            if old.get("v") == "friend" and old.get("src") == "told":
                k *= K_SAID
                say = say or "said_friend"
            elif old.get("v") != "romance":
                say = say or "saw_romance"
            self._set(st, other, "romance", "seen", now)
        elif not old:
            self._set(st, other, "friend", "seen", now)
        app.trace.add("rival", "見立て", cid, now, other=other, last=last, k=k, view=self.view(cid, other), say=say)
        return k, say

    def say(self, char, st, other, key, now):
        """察した・嘘が分かった ことを口に出す (そばにいればその場で, 離れていればメッセージ). 黙っていることも."""
        app = self.app
        j = app.bonds.jealousy(char)
        if random.random() >= {"lie": 0.75, "said_friend": 0.6, "saw_romance": 0.35}[key] * max(0.5, min(1.5, j)):
            return None
        text = self.line(char, "rv." + key, {"who": app.chars[other].get("name", other)})
        if app.bonds.together(char["id"]):
            return app.note_entry(char, st, now, "_rival_say", "ひとこと", "💢", text)
        app.chat.add(char["id"], "her", "📱『%s』" % text, kind="rival_say", t=now)
        return True

    def spotted(self, char, st, other, now):
        """出先で, あなたと other が一緒にいるのを char が見かけた (core/street.py). 恋敵なら気づく."""
        app = self.app
        if other not in app.chars or app.bonds.rival_w(char["id"], other, now) <= 0:
            return False
        seen = (st.get("jealous") or {}).get(other)
        if seen is not None and now - seen < float(app.bonds.cfg()["renotice_days"]) * 86400 / 2:
            return False
        app.bonds.notice(char, st, other, now, again=seen is not None, say=True)
        return True

    # ------------------------------------------------------------------ セリフ
    def line(self, char, key, extra=None):
        app = self.app
        t = app.persona_text(char, key) or LINES[key]
        fp, _, call = app.pronouns(char)
        e = {"who": "", "what": ""}
        e.update(extra or {})
        return t.replace("{fp}", fp).replace("{call}", call).replace("{who}", e["who"]).replace("{what}", e["what"])
