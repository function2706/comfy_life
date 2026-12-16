"""お金のこと: あなたのお金の使い方への口出し (相手の管理傾向しだい) と, どっちが出すか (性格しだいで, 喧嘩にならずに冷めることも).

- 使い方: 宝くじ・株を買った・5,000 円以上の買い物 (家計簿の裏の記録 life.ledger から拾う). 同居相手か, 家に行ける仲で
  好感度 50 以上の相手が, そばにいるときに気づくと, 管理傾向 (性格 MANAGE + 依存度) と額・続け方しだいで口を出す (一日に一度まで).
  説明する (会話スキルで納得 / 微妙) / 謝る / 言い返す (言い争いに. core/quarrel.py) / 聞き流す (言わないまま少し冷める).
- どっちが出すか: 一緒に払う行動のたびに, 誰が払ったかを覚える (pay_hist). 性格の好み PAY_PREF:
  treat = おごられたい (割り勘・自分が払うと, ときどき言わないまま少し冷める. たまに口に出す) /
  split = 割り勘がいい (いつもあなたが払うと, 気が引ける) / それ以外は気にしない. 必ずではない (公理).
- 賭け事 (12/05. 雀荘のフリー卓のレートあり. core/freetable.py が player.json の gamble_log に残す): 賭け事を嫌う傾き
  (gamble_aversion. 0〜1) を性格の傾向 traits (慎重さ caution・貯める savings・きちんとさ manners・強欲 greed・遊び好き play) から
  計算する (性格の一覧では決めない. キャラごとの揺れ traitvar も効く). 嫌う傾きが強いほど, 許せる回数・負けが少なく (行き過ぎの線が低く),
  気づいたときに機嫌が下がり, 口に出す (gamble). 傾きが弱い人は, 大きく負けたときだけ ふだんの使い方の口出し (spend_log の「賭け麻雀」).
変わるのは相手の値だけ (あなたの値は無い). 遡及なし (これから使ったお金・払った分から).
"""
import math
import random
import time
from datetime import datetime

MANAGE = {"jimuteki": 0.9, "aneki": 0.8, "rikejo": 0.7, "kedakai": 0.6, "sadist": 0.6, "tsundere": 0.6, "osananajimi": 0.6,
          "teinei": 0.5, "otokomae": 0.5, "cool": 0.4, "hikutsu": 0.4, "uchiki": 0.4, "byoujaku": 0.4, "amaenbo": 0.4,
          "ojousama": 0.3, "mukuchi": 0.3, "ottori": 0.3, "genki": 0.3, "boyish": 0.3, "hitonatsukko": 0.3, "itazura": 0.3,
          "tenshin": 0.1, "fushigi": 0.1, "shikkari": 0.7, "yareyare": 0.2, "rakuten": 0.1, "seijitsu": 0.8, "mujaki": 0.2}
PAY_PREF = {"ojousama": "treat", "amaenbo": "treat", "sadist": "treat", "kedakai": "treat", "tenshin": "treat",
            "jimuteki": "split", "rikejo": "split", "cool": "split", "boyish": "split", "osananajimi": "split", "aneki": "split",
            "shikkari": "split", "seijitsu": "split"}
BIG = 5000
CHOICES = {"explain": "わけを説明する", "sorry": "謝る", "push": "言い返す", "ignore": "聞き流す"}
LINES = {
    "money.complain": "……また{what}ですか？ そういうの、ちょっと心配なんですけど",
    "money.gamble": "……また賭けて麻雀してきたんですか。{fp}、そういうのはあまり好きじゃないです",
    "money.explain_ok": "……そういうことなら、まあ。でも、ほどほどにしてくださいね",
    "money.explain_meh": "……ふうん。言いたいことはわかりますけど",
    "money.sorry_ok": "わかってくれたなら、いいです。気をつけてくださいね",
    "money.fight": "心配して言ってるのに、そんな言い方ないじゃないですか",
    "money.ignore": "……聞いてます？ ……もういいです",
    "money.remark_treat": "……たまには、{call}がごちそうしてくれてもいいんですよ？",
    "money.remark_owe": "いつも出してもらってばかりで、なんだか悪いです。次は{fp}に出させてください",
    "money.tight_split": "……あの、今月ちょっときびしくて。今日は割り勘でもいいですか？",
    "money.tight_no": "ごめんなさい、今月はきびしくて……{fp}が出すのは、ちょっと無理です",
}
SCENE_LABEL = {"complain": "あなたのお金の使い方に口を出す ({what} に 宝くじ・株・高い買い物・賭け麻雀)",
               "gamble": "あなたが賭け麻雀を続けている・負けが込んでいるのに気づき, 嫌だと言う (賭け事を嫌う傾きが強い相手)",
               "explain_ok": "使い方のわけを聞いて, 納得する", "explain_meh": "使い方のわけを聞いたが, 微妙",
               "sorry_ok": "使い方を謝られて, 受け入れる", "fight": "使い方のことで言い返されて, 言い争いに",
               "ignore": "使い方の話を聞き流されて, 冷める",
               "remark_treat": "割り勘・自分持ちが続いて, たまにはおごってほしいと漏らす (おごられたい性格)",
               "remark_owe": "いつもあなたが払うので, 気が引ける (割り勘がいい性格)",
               "tight_split": "所持金が苦しく, おごる取り決めなのに割り勘を申し出る",
               "tight_no": "所持金が苦しく, あなたも払えないので, 自分が出すのを断る"}


class MoneyTalk:
    def __init__(self, app):
        self.app = app

    def line(self, char, key, extra=None):
        app = self.app
        t = app.persona_text(char, "money." + key) or LINES["money." + key]
        fp, _, call = app.pronouns(char)
        for k, v in dict(extra or {}, fp=fp, call=call, name=char.get("name", "")).items():
            t = t.replace("{%s}" % k, str(v))
        return t

    def _entry(self, char, st, t, key, text, deltas):
        app = self.app
        dt = datetime.fromtimestamp(t)
        scene = app.scene_at(char, st, dt)
        act = {"id": "_money_talk", "name": "お金のこと", "icon": "💴", "pkey": "money_talk"}
        pos, neg, parts = app.build_prompt(char, st, dt, act)
        e = app._new_entry(char["id"], t, act, text, deltas, scene, dt, pos, neg, parts)
        e["money_talk"] = key
        app.save_log(char["id"])
        return e

    def manage(self, char, st):
        """管理傾向 (0〜1): 性格 + 依存度 (相手を自分のものと思うほど口を出す)."""
        m = MANAGE.get(char.get("persona_id") or "", 0.4) + 0.2 * self.app.attach.factor(char, st, "dependence")
        return max(0.0, min(1.0, m))

    # ------------------------------------------------------------------ 使い方
    def spent(self, t, amount, cat, note):
        """家計簿の裏の記録から: 宝くじ・株を買った・高い買い物を覚える."""
        if amount >= 0:
            return
        if "の勝ち負け（" in note and cat == "fun" and -amount < BIG:
            return                                  # 賭けの小さな負けは, ふだんの口出しには数えない (嫌う人は gamble で別に気づく)
        what = "賭け麻雀" if "の勝ち負け（" in note and cat == "fun" else "宝くじ" if note.startswith("宝くじ") else "株" if cat == "invest" else \
            "高い買い物（%s）" % note if cat == "shopping" and -amount >= BIG else None
        if not what:
            return
        ps = self.app.life.player_state()
        log = [x for x in ps.get("spend_log") or [] if t - x["t"] < 14 * 86400]
        log.append({"t": t, "what": what, "amount": int(-amount)})
        ps["spend_log"] = log[-40:]

    def gamble_aversion(self, char):
        """賭け事を嫌う傾き (0〜1): 慎重 (caution が負)・貯める (savings)・きちんと (manners) ほど強く, 強欲 (greed)・遊び好き (play) ほど弱い."""
        t = self.app.traits(char)
        z = -float(t.get("caution", 0)) / 10.0 + (float(t.get("savings", 1.0)) - 1.0) * 0.4 + float(t.get("manners", 0)) / 12.0             - (float(t.get("greed", 0.25)) - 0.25) * 3.0 - float(t.get("play", 0)) * 0.4
        return 1.0 / (1.0 + math.exp(-z))         # 性格の既定で おおよそ 0.1 (天真) 〜 0.95 (お嬢様)

    def gamble_over(self, char, now):
        """賭け事が, この相手にとって行き過ぎか → (行き過ぎの度合い 0〜, 直近 7 日の回数, 負け). 許せる回数・負けは嫌う傾きしだい."""
        av = self.gamble_aversion(char)
        gl = [x for x in self.app.life.player_state().get("gamble_log") or [] if now - x["t"] < 7 * 86400]
        n, loss = len(gl), -sum(min(0, int(x["net"])) for x in gl)
        ok_n = 1 + (1.0 - av) * 8                    # 嫌う傾き 1 → 週 1 回でも, 0 → 週 9 回まで気にしない
        ok_loss = 2000 + (1.0 - av) ** 2 * 40000
        return max(n / ok_n, loss / ok_loss) - 1.0, n, loss, av

    def _gamble_tick(self, char, st, now, seen):
        """嫌う傾きのある相手が, 行き過ぎた賭け事に気づく: 機嫌が下がり (言わないままのことも), 口に出すことも."""
        app = self.app
        if not [x for x in app.life.player_state().get("gamble_log") or [] if x["t"] > seen and now - x["t"] < 3 * 86400]:
            return False
        over, n, loss, av = self.gamble_over(char, now)
        if over <= 0 or av < 0.2:
            return False
        p = min(0.9, av * (0.35 + 0.25 * min(2.0, over)))
        app.trace.add("money_talk", "賭け事に気づいた", char["id"], now, av=round(av, 2), n=n, loss=loss, over=round(over, 2), p=round(p, 2))
        if random.random() >= p:
            return False
        d = app.apply_effects(st, app.trait_effects(char, {"mood": -(1 + 4 * av * min(1.5, over))}))
        app.life.add_reason(st, "player", "bad", "%sが賭け麻雀を続けている" % app.pronouns(char)[2], now, told=False, delta=d.get("affection", 0), action="_gamble")
        if random.random() < 0.3 + 0.5 * av:
            st["money_talk"] = {"what": "賭け麻雀", "amount": loss, "t": now}
            self._entry(char, st, now, "gamble", self.line(char, "gamble"), d)
        return True

    def tick(self, char, st, now):
        """そばにいる (同居相手か, 家に行ける仲で好感度 50 以上の) 相手が, あなたの使い方に気づいて口を出すか (一日に一度)."""
        app = self.app
        cid = char["id"]
        stage = app.bonds.stage(cid)
        if st.get("money_talk") or not app.bonds.together(cid, now):
            return
        if not (stage == "live" or (stage == "visit" and st["params"].get("affection", 50) >= 50)):
            return
        day = datetime.fromtimestamp(now).date().isoformat()
        if self._heavy_tick(char, st, now, day):       # 深酒への口出し (S94. お金の口出しと同じ形)
            return
        if st.get("money_day") == day:
            return
        seen = float(st.get("money_seen", 0))
        if self._gamble_tick(char, st, now, seen):
            st["money_day"] = day
            st["money_seen"] = now
            return
        new = [x for x in app.life.player_state().get("spend_log") or [] if x["t"] > seen and now - x["t"] < 3 * 86400]
        if not new:
            return
        st["money_day"] = day
        st["money_seen"] = now
        total = sum(x["amount"] for x in new)
        money = max(0, int(app.life.player_state().get("money", 0)))
        M = self.manage(char, st)
        p = M * (0.25 + min(1.0, total / float(max(10000, money + total)))) * (1.3 if len(new) >= 2 else 1.0)
        app.trace.add("money_talk", "使い方に気づいた", cid, now, M=round(M, 2), total=total, n=len(new), p=round(p, 2))
        if random.random() >= min(0.85, p):
            return
        big = max(new, key=lambda x: x["amount"])
        st["money_talk"] = {"what": big["what"], "amount": big["amount"], "t": now}
        self._entry(char, st, now, "complain", self.line(char, "complain", {"what": big["what"].split("（")[0]}), {})

    def _heavy_tick(self, char, st, now, day):
        """深酒に気づいて口を出すか (週に一度まで). あなたの深酒は相手が言い、相手の深酒はあなたが言える形で出す."""
        from . import alcohol as alc_mod
        if st.get("alc_heavy_day") and (now - float(st["alc_heavy_day"])) < 7 * 86400:
            return False
        over_me = alc_mod.heavy_over(alc_mod.player_week(self.app, now))
        over_her = alc_mod.heavy_over(alc_mod.her_week(self.app, char, st, now))
        # 口を出すかのくじは 1 日 1 回だけ (tick のたびに引き直すと、見込みがほぼ確実になる. S94 精査)
        roll_today = st.get("alc_heavy_roll_day") != day
        if over_me > 0 and roll_today:
            st["alc_heavy_roll_day"] = day
        if over_me > 0 and roll_today and random.random() < alc_mod.heavy_comment_p(self.app, char, st, over_me, now):
            st["alc_heavy_day"] = now
            st["money_talk"] = {"what": "お酒の量", "amount": 0, "t": now, "kind": "alc_player_heavy"}
            self.app.trace.add("alcohol", "あなたの深酒に気づいた", char["id"], now, over=round(over_me, 2))
            self._entry(char, st, now, "alc_heavy", alc_mod.line(self.app, char, "alc.heavy_comment"), {})
            return True
        if over_her > 0:
            st["alc_heavy_day"] = now
            st["money_talk"] = {"what": "お酒の量", "amount": 0, "t": now, "kind": "alc_her_heavy"}
            self.app.trace.add("alcohol", "相手の深酒が気になっている", char["id"], now, over=round(over_her, 2))
            return True
        return False

    def pending(self):
        app = self.app
        for cid, char in app.chars.items():
            mt = app.state(cid).get("money_talk")
            if mt and app.bonds.together(cid):
                if mt.get("kind") == "alc_her_heavy":   # 相手の深酒: あなたが言うか、見守るか (S94)
                    return {"cid": cid, "name": char.get("name", ""),
                            "text": "（%sのお酒の量が、最近多い気がする）" % char.get("name", ""),
                            "choices": [{"id": "comment", "label": "心配して言う"}, {"id": "watch", "label": "見守る"}]}
                return {"cid": cid, "name": char.get("name", ""),
                        "text": "（%sが、%sのことを気にしている）" % (char.get("name", ""), mt["what"]),
                        "choices": [{"id": k, "label": v} for k, v in CHOICES.items()]}
        return None

    def _heavy_respond(self, char, st, mt, choice, now):
        """深酒の話への出方 (S94). 相手の深酒を言えば、控えるか反発するかは性格しだい.
        あなたの深酒は、お金の口出しと同じ選択肢で受ける."""
        from . import alcohol as alc_mod
        app = self.app
        if mt.get("kind") == "alc_her_heavy":
            if choice == "watch":
                app.save_state(char["id"])
                return {"entry": None, "key": "alc_heavy_watch"}
            if alc_mod.heavy_reaction(app, char, st, now) == "calm":
                st["alc_calm_until"] = now + 7 * 86400       # しばらく控える (晩酌の見込みと杯数が下がる)
                key, eff = "alc_heavy_calm", {"mood": -1, "trust": 1}
            else:
                key, eff = "alc_heavy_pushback", {"mood": -4, "stress": 3}
            if any(v > 0 for v in eff.values()):
                eff, _ = app.bonds.realize(char, st, eff, "_alc_heavy", now)
            d = app.apply_effects(st, app.trait_effects(char, eff))
            e = self._entry(char, st, now, key, "（お酒の量を心配して言った）\n" + alc_mod.line(app, char, "alc." + key[4:]), d)
            app.trace.add("alcohol", "深酒を言われた反応", char["id"], now, key=key)
            app.save_state(char["id"])
            return {"entry": e, "key": key}
        # あなたの深酒
        if choice == "explain":
            ok = random.random() < 0.3 + 0.5 * app.life.skill_soft("talk")
            key, eff = ("explain_ok", {}) if ok else ("explain_meh", {"mood": -1})
        elif choice == "sorry":
            key, eff = "sorry_ok", {"mood": 1}
            ps = app.life.player_state()
            ps["alc_calm_until"] = now + 7 * 86400           # 控えると言った印 (あなたの体の値は別に効く)
        elif choice == "push":
            key, eff = "fight", {"mood": -4}
            app.quarrel.start(char, st, now, "お酒", her_fault=False)
        else:
            key, eff = "ignore", {"mood": -2, "affection": -1, "trust": -1}
        if any(v > 0 for v in eff.values()):
            eff, _ = app.bonds.realize(char, st, eff, "_alc_heavy_" + choice, now)
        d = app.apply_effects(st, app.trait_effects(char, eff))
        said = {"explain": "（お酒の量のわけを説明した）", "sorry": "（お酒の量のことを謝った）",
                "push": "（お酒の量のことで言い返した）", "ignore": "（お酒の量の話を聞き流した）"}.get(choice, "")
        e = self._entry(char, st, now, key, said + "\n" + self.line(char, key), d)
        app.trace.add("alcohol", "あなたの深酒の話への出方", char["id"], now, choice=choice, key=key)
        app.save_state(char["id"])
        return {"entry": e, "key": key}

    def respond(self, choice, now=None):
        app = self.app
        now = now or time.time()
        pv = self.pending()
        if not pv or (choice not in CHOICES and choice not in ("comment", "watch")):
            raise ValueError("いまは何もありません")
        char = app.char(pv["cid"])
        st = app.state(char["id"])
        mt = st.pop("money_talk")
        if mt.get("kind") in ("alc_her_heavy", "alc_player_heavy"):
            return self._heavy_respond(char, st, mt, choice, now)
        if choice == "explain":
            ok = random.random() < 0.3 + 0.5 * app.life.skill_soft("talk")
            key, eff = ("explain_ok", {}) if ok else ("explain_meh", {"mood": -1})
        elif choice == "sorry":
            key, eff = "sorry_ok", {"mood": 1}
        elif choice == "push":
            key, eff = "fight", {"mood": -4}
            app.quarrel.start(char, st, now, "お金", her_fault=False)
        else:
            key, eff = "ignore", {"mood": -2, "affection": -1, "trust": -1}
        if any(v > 0 for v in eff.values()):
            eff, _ = app.bonds.realize(char, st, eff, "_money_" + choice, now)
        d = app.apply_effects(st, app.trait_effects(char, eff))
        said = {"explain": "（%sのわけを説明した）", "sorry": "（%sのことを謝った）", "push": "（%sのことで言い返した）",
                "ignore": "（%sの話を聞き流した）"}[choice] % mt["what"].split("（")[0]
        e = self._entry(char, st, now, key, said + "\n" + self.line(char, key), d)
        app.trace.add("money_talk", "使い方の話への出方", char["id"], now, choice=choice, key=key)
        app.save_state(char["id"])
        return {"entry": e, "key": key}

    # ------------------------------------------------------------------ どっちが出すか
    def after_pay(self, char, st, payer, now):
        """一緒に払ったあと: 誰が払ったかを覚え, 性格の好みとずれていれば, ときどき (言わないまま) 少し冷める / 漏らす."""
        app = self.app
        hist = (st.get("pay_hist") or []) + [payer]
        st["pay_hist"] = hist[-6:]
        pref = PAY_PREF.get(char.get("persona_id") or "")
        key, eff, tell = None, {}, None
        call = app.pronouns(char)[2]
        if pref == "treat" and payer in ("split", "her"):
            fv = app.attach.factor(char, st, "devotion")
            if random.random() < max(0.05, 0.25 - 0.15 * fv):
                eff = {"affection": -random.uniform(0.5, 1.5)}
                tell = "%sがおごってくれない" % call
                if random.random() < 0.3:
                    key = "remark_treat"
        elif pref == "split" and len(hist) >= 4 and all(x == "me" for x in hist[-4:]) and random.random() < 0.25:
            eff, key = {"mood": -1}, "remark_owe"
        if not eff:
            return None
        d = app.apply_effects(st, app.trait_effects(char, eff))
        if tell:
            app.life.add_reason(st, "player", "bad", tell, now, told=False, delta=d.get("affection", 0), action="_pay")
        app.trace.add("money_talk", "払い方のずれ", char["id"], now, pref=pref, payer=payer, hist=st["pay_hist"], key=key)
        if key:
            return self._entry(char, st, now + 0.001, key, self.line(char, key), d)
        return None
