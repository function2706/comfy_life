"""嫉妬の作り直し 段 3 (A77): 相手の交友へのあなたの縛り. 記録は st["bind"] (画面には出さない).

- 前もって言う (step. circle.step から 5 分ごと): あなたとの関係に自覚がある相手 (circle.aware) は, 交友関係の人との予定を,
  始まる SAY_WIN (20〜1.5 時間前) のうちにメッセージ (そばにいれば口で) 前もって言うことがある. 予定ごとに一度だけくじ (x["sd"]):
  SAY_P + 依存度・献身度 (attach.factor) + 人付き合い (approach). 元恋人 ×0.6・言い寄る人 ×0.4 (言いにくい. 言い方は「前に付き合ってた人」
  「誘ってくる人」). 隠している付き合いの相手とのデートは言わない. 言わない人もいる (言わない = 隠している, にはしない: 何も起きない).
  寝ているあいだは決めずに待つ (窓が過ぎたら言わない). そばにいれば, その場で口で言う (記録にひとこと. 返しは会話のコマンドで).
- 返し (answer): 前もって言われて, まだ始まっていない予定 (open) に「行かないでほしい」(stay) /「楽しんできて」(fun).
  メッセージは読んだとき (engine._deliver_due), 対面はその場で決まる. 予定ごとに一度だけ (x["ans"]).
  stay: くじで drop (やめる. circle.drop) / early (行くが早く帰る: 終わりを前に) / no (断る). 応じる見込みは comply().
    もう始まっていた・なくなっていた (読むのが遅れた) なら late (何も変わらない. 縛りの記録には入る).
  fun: 見立てに良い印 (regard の send_off. 印の揺らぎと一日の上限が掛かる: 必ず深まる道にしない).
- 縛りの記録 (log): stay を受け取った (1.0)・聞きすぎの「今何してる？ / 誰といたの？ / 誰といるの？」(0.5. manners・phonetalk から note).
  日がたつと薄れる (HALF 日で半分). load = Σ w × 0.5^(経過日 / HALF).
- 我慢の幅 tol = TOL + 依存度・献身度 (一人で平気な人ほど狭い). over = load - tol.
- 縛り続けた反応 (一律にしない. どれもくじ):
  stay を受けたとき over > 0 なら, 応じても断っても機嫌・信頼が下がり (尽くす人ほど軽い), 見立てに悪い印 (bind). 断るときのセリフは fed_up.
  やめた (drop) ときは, 友達と会えなかったストレス (load が溜まるほど重い. 予定で紛れていた寂しさ・退屈は予定が消えたぶん紛れない)・
  尽くした帳簿 (attach.give). 日締め (daily) で over ≥ 1 なら, 依存度が低いほど・献身度が低いほど, くじで距離を置く (cool:
  COOL_DAYS. 自分からの連絡・あなたを誘う多さ ×COOL_F, 段階の提案 COOL_READY) か言い争い (quarrel.start).
  元恋人・言い寄る人との予定を「行かないで」と言うのは, ほかより受け入れられやすい (理由が分かる: KIND_K).
- 遡及: しない (縛りの記録は版を上げてから. いまの聞きすぎの理由 (_what_doing) はそのまま).
- バイアスの確かめ: tools/check_circle.py の段 5 (縛らない / たまに / 毎回 で機嫌の時間平均).
"""
import random
import time
from datetime import datetime

from .circle import DID

SAY_WIN = (1.5 * 3600, 20 * 3600)       # 予定の始まりの何時間前から何時間前までに言うか
SAY_P = 0.35
SAY_KIND = {"ex": 0.6, "suitor": 0.4}
HIDE_WORD = {"ex": "前に付き合ってた人", "suitor": "誘ってくる人"}
DID_AHEAD = {"meal": "ご飯に行く", "hang": "出かける", "drink": "飲みに行く", "work_after": "仕事のあとご飯に行く", "date": "会う"}
HALF = 14.0                             # 縛りの記録が半分になる日数
KEEP = 60                               # 記録を残す日数
W_STAY, W_ASK = 1.0, 0.5
TOL = 2.0                               # 我慢の幅のもと (+ 依存度 ×2, 献身度 ×1.5. 1.5〜6. 週 1 回ずつ縛り続けると, 中間の性格でわずかに超える)
DROP_SHARE = 0.6                        # 応じたうち, やめる割合 (残りは 早く帰る)
KIND_K = {"ex": 0.3, "suitor": 0.3, "family": -0.1}       # 予定の相手の間柄で, 応じる見込みに足す分
WORK_K = -0.15                          # 職場の付き合い (仕事帰り・上司)
COOL_DAYS = (3, 7)
COOL_F = 0.6
COOL_READY = -10.0
COOL_P = 0.15                           # 日締めで距離を置く / 言い争いになる見込み (× over × 一人で平気さ)
LINES = {
    "bind.ahead": "{when}、{who}と{did}予定です。……一応、言っておきますね。",
    "bind.drop": "……わかりました。{who}には、今回は断っておきます。",
    "bind.early": "……じゃあ、今回は早めに帰ってきます。それでいいですか？",
    "bind.no": "ごめんなさい、もう約束しちゃったので。行ってきますね。",
    "bind.fed_up": "……また、ですか。{fp}にだって、{fp}の付き合いがあるんですよ。",
    "bind.late": "あ……ごめんなさい、もう来ちゃってます。",
    "bind.fun": "ありがとうございます。じゃあ、楽しんできますね。",
}
SCENE_LABEL = {
    "ahead": "交友関係の人と会う予定を, 前もって言う ({when} 明日 / 今日 / 今夜, {who} 友達の佐藤さん など, {did} ご飯に行く など. 文頭の 📱 と『』は外して書く)",
    "drop": "「行かないでほしい」と言われて, その予定をやめる ({who})",
    "early": "「行かないでほしい」と言われて, 行くが早く帰ると言う",
    "no": "「行かないでほしい」と言われて, 断る (行く)",
    "fed_up": "「行かないでほしい」と言われて, 断る. 縛られ続けて不満 (何度も言われている)",
    "late": "「行かないでほしい」を読んだときには, もう出かけていた",
    "fun": "前もって言った予定に「楽しんできて」と送り出された",
}
OUTS = ("drop", "early", "no", "fed_up", "late", "fun")


def _when(t0, now):
    a, b = datetime.fromtimestamp(t0), datetime.fromtimestamp(now)
    if a.date() == b.date():
        return "今夜" if a.hour >= 17 else "今日"
    return "明日" if (a.date() - b.date()).days == 1 else "%d日" % a.day


class Bind:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ 記録
    def rec(self, st):
        r = st.get("bind")
        if not isinstance(r, dict):
            r = st["bind"] = {"log": []}
        r.setdefault("log", [])
        return r

    def note(self, char, st, w, now, why):
        """縛りの記録に足す (stay = 1.0 / 聞きすぎ = 0.5)."""
        r = self.rec(st)
        r["log"] = [x for x in r["log"] if now - x[0] < KEEP * 86400] + [[now, w]]
        self.app.trace.add("bind", "縛りの記録: %s" % why, char["id"], now, w=w, load=round(self.load(st, now), 2))

    def note_ask(self, char, st, now):
        """聞きすぎの「今何してる？ / 誰といたの？ / 誰といるの？」(manners・phonetalk から)."""
        self.note(char, st, W_ASK, now, "聞きすぎ")

    def load(self, st, now):
        return sum(w * 0.5 ** (max(0.0, now - t) / 86400.0 / HALF) for t, w in (st.get("bind") or {}).get("log") or [])

    def tol(self, char, st):
        a = self.app.attach
        return max(1.5, min(6.0, TOL + 2.0 * a.factor(char, st, "dependence") + 1.5 * a.factor(char, st, "devotion")))

    def over(self, char, st, now):
        return self.load(st, now) - self.tol(char, st)

    # ------------------------------------------------------------------ 前もって言う
    def step(self, char, st, r, t0, t1):
        """circle.step から: 言うかどうかを決める時が来た予定に, 一度だけくじ."""
        cands = [x for x in r["plans"] if "sd" not in x and x["t0"] - SAY_WIN[1] <= t1]
        if not cands:
            return
        app = self.app
        cid = char["id"]
        for x in cands:
            if x["t0"] - SAY_WIN[0] < t1:           # 窓が過ぎた (閉じていた・寝ていた・そばにいた)
                x["sd"] = 0
                continue
            if app.circle.aware(char, st) is False:
                x["sd"] = 0
                continue
            near = abs(time.time() - t1) < 900 and app.bonds.together(cid)     # そばにいる: その場で口で言う
            if app.own_scene(char, datetime.fromtimestamp(t1)).get("asleep"):
                continue
            p = app.circle.person(char, st, x["pid"])
            x["sd"] = 0
            if not p or p.get("gone"):
                continue
            pt = app.circle.partner(char, st)
            if pt and pt.get("secret") and pt["pid"] == x["pid"]:
                continue                            # 隠している付き合いの相手とは, 言わない
            a = app.attach
            pr = (SAY_P + 0.2 * a.factor(char, st, "dependence") + 0.12 * a.factor(char, st, "devotion")
                  + 0.1 * (float(app.traits(char).get("approach", 1)) - 1)) * SAY_KIND.get(p["kind"], 1.0)
            if random.random() >= max(0.03, min(0.8, pr)):
                continue
            x["sd"] = t1
            ex = self.extra(char, st, x, t1)
            text = self.line(char, "bind.ahead", ex)
            if near:
                app.note_entry(char, st, t1, "_bind_ahead", "ひとこと", "🗣", text)
            else:
                app.chat.add(cid, "her", "📱『%s』" % text, kind="bind_ahead", t=t1)
            app.trace.add("bind", "予定を前もって言った: %s" % p["name"], cid, t1, at=x["t0"], kind=x["kind"], pr=round(pr, 2),
                          face=near)

    def extra(self, char, st, x, now):
        p = self.app.circle.person(char, st, x["pid"]) or {}
        who = HIDE_WORD.get(p.get("kind")) or self.app.circle.who_label(char, st, x["pid"])
        did = "家で過ごす" if x.get("home") else DID_AHEAD.get(x["kind"], DID.get(x["kind"], "会う"))     # 家に呼ぶ (A85)
        return {"who": who, "did": did, "when": _when(x["t0"], now)}

    def open(self, char, st, now):
        """前もって言われて, まだ返していない・始まっていない予定 (最後の 1 つ). 無ければ None."""
        for x in reversed((st.get("circle") or {}).get("plans") or []):
            if x.get("sd") and "ans" not in x and x["t0"] > now:
                return x
        return None

    def open_any(self, char, st, now):
        """返しを送れるか (メッセージは送った時点で. 読むまでに始まっていたら late)."""
        return bool(self.open(char, st, now))

    # ------------------------------------------------------------------ 返し
    def comply(self, char, st, x, now):
        """「行かないでほしい」に応じる見込み (0.02〜0.9)."""
        app = self.app
        a = app.attach
        p = app.circle.person(char, st, x["pid"]) or {}
        dev, dep = a.factor(char, st, "devotion"), a.factor(char, st, "dependence")
        aff = float(st["params"].get("affection", 50))
        c = 0.35 + 0.2 * dev + 0.12 * dep + 0.01 * float(app.traits(char).get("caution", 0)) + 0.004 * (aff - 50)
        close = float(p.get("close", 50)) / 100.0
        c -= {"warm": 0.15 * close, "plain": 0.07 * close}.get(p.get("tone"), -0.15)
        c += KIND_K.get(p.get("kind"), 0.0)
        if x["kind"] == "work_after" or p.get("kind") == "boss":
            c += WORK_K
        over = self.over(char, st, now)
        if over > 0:
            c -= min(0.3, 0.08 * over) * (1 - max(0.0, dev))      # 尽くす人は, 溜まっても応じ続ける
        return max(0.02, min(0.9, c))

    def answer(self, char, st, how, now, x=None):
        """返しを受け取った. 結果 (OUTS) と置き換え {who, ...} を返す. 効き目はここで当てる."""
        app = self.app
        cid = char["id"]
        x = x or self.open(char, st, now)
        if x is None or "ans" in x:                     # 読むまでに対面で返していた・もう出かけた: 決め直さない
            y = x or self._last_said(st)
            ex = self.extra(char, st, y, now) if y else {"who": "", "did": "", "when": ""}
            if how == "stay":
                self.note(char, st, W_STAY, now, "行かないでほしい (遅れて)")
            return ("fun" if how == "fun" else "late"), ex
        x["ans"] = how
        ex = self.extra(char, st, x, now)
        if how == "fun":
            app.regard.sign(char, st, "send_off", now)
            app.trace.add("bind", "楽しんできてと送り出された", cid, now)
            return "fun", ex
        over = self.over(char, st, now)                 # 今回の分を足す前の溜まり
        self.note(char, st, W_STAY, now, "行かないでほしい")
        live = x is not None and x in ((st.get("circle") or {}).get("plans") or []) and x["t0"] > now
        if not live:
            return "late", ex
        c = self.comply(char, st, x, now)
        dev = app.attach.factor(char, st, "devotion")
        q = random.random()
        out = "drop" if q < c * DROP_SHARE else "early" if q < c else "no"
        if out == "drop":
            app.circle.drop(char, st, x, "行かないでほしいと言われた")
            ld = self.load(st, now) / self.tol(char, st)
            app.apply_effects(st, app.trait_effects(char, {"stress": round(2 + 2 * min(2.0, ld), 1)}), now)
            app.attach.give(char, st, "her", 1.5, "行かないでと言われて, 予定をやめた", now)
        elif out == "early":
            x["t1"] = max(x["t0"] + 3600, x["t0"] + (x["t1"] - x["t0"]) * random.uniform(0.4, 0.65))
            app.attach.give(char, st, "her", 0.5, "行かないでと言われて, 早めに帰る", now)
        if over > 0:
            k = 1 - 0.6 * max(0.0, dev)
            eff, _ = app.bonds.realize(char, st, {"mood": -(1.5 + 1.5 * min(3.0, over)) * k, "trust": -0.5 * min(3.0, over) * k}, "bind_stay", now)
            app.apply_effects(st, app.trait_effects(char, eff), now)
            app.regard.sign(char, st, "bind", now, k=min(2.0, 0.5 + over))
            app.life.add_reason(st, "player", "bad", "%sに、また行かないでと言われた" % app.pronouns(char)[2], now, told=out == "no",
                                delta=-round(1.5 * k, 1), action="_bind")
            if out == "no":
                out = "fed_up"
        app.trace.add("bind", "行かないでほしいと言われた → %s" % out, cid, now, comply=round(c, 2), over=round(over, 2), at=x["t0"])
        return out, ex

    def _last_said(self, st):
        for x in reversed((st.get("circle") or {}).get("plans") or []):
            if x.get("sd"):
                return x
        return None

    # ------------------------------------------------------------------ 縛り続けた反応
    def daily(self, char, st, t):
        """日締め: 溜まりが我慢の幅を大きく超えていれば, くじで距離を置く / 言い争い."""
        r = st.get("bind")
        if not r or not r.get("log"):
            return
        if r.get("cool", 0) and r["cool"] <= t:
            r.pop("cool", None)
        over = self.over(char, st, t)
        if over < 1 or r.get("cool"):
            return
        a = self.app.attach
        alone = 1 - max(0.0, a.factor(char, st, "dependence"))      # 一人で平気なほど
        dev = max(0.0, a.factor(char, st, "devotion"))
        if random.random() >= COOL_P * min(3.0, over) * alone * (1 - 0.7 * dev):
            return
        if random.random() < 0.5 and not self.app.quarrel.active(st, t):
            self.app.quarrel.start(char, st, t, "行動を縛られる", False)
        r["cool"] = t + random.uniform(*COOL_DAYS) * 86400
        self.app.trace.add("bind", "縛られ続けて, 距離を置く", char["id"], t, until=r["cool"], over=round(over, 2))

    def cool(self, st, now=None):
        c = (st.get("bind") or {}).get("cool", 0)
        return bool(c) and c > (now or time.time())

    def cool_f(self, st, now=None):
        """自分からの連絡・あなたを誘う多さへの倍率 (circle.contact_f / invite_f)."""
        return COOL_F if self.cool(st, now) else 1.0

    def cool_ready(self, st, now=None):
        """段階の提案を受ける気持ちに足す分 (circle.ready_shift)."""
        return COOL_READY if self.cool(st, now) else 0.0

    # ------------------------------------------------------------------ セリフ
    def line(self, char, key, extra=None):
        app = self.app
        t = app.persona_text(char, key) or LINES[key]
        fp, _, call = app.pronouns(char)
        e = {"who": "", "did": "", "when": ""}
        e.update(extra or {})
        for k, v in dict(e, fp=fp, call=call, name=char.get("name", "")).items():
            t = t.replace("{%s}" % k, str(v))
        return t

    def debug(self, char, st, now):
        r = st.get("bind") or {}
        x = self.open(char, st, now)
        return {"縛りの溜まり": round(self.load(st, now), 2), "我慢の幅": round(self.tol(char, st), 2),
                "距離を置いている": self.cool(st, now), "前もって言われた予定": bool(x), "記録の数": len(r.get("log") or [])}
