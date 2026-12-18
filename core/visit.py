"""相手の家にいるとき (bonds の with.mode == "visit"): お客の立場でできることと, 頼まれごとの手伝い.

- できること: 同居しているときのコマンドから, お客の立場でできるものだけ (GUEST_NG を外す).
  「ご飯を作る」は, 台所を借りられたら持ってきた食材で作れる (S55. 貸すかは taste.borrow).
  台所・お風呂を使う・起こす・寝かしつけるなど家主のすることはしない. 看病は相手が具合の悪いときだけ (コマンドの条件のまま).
  一緒に寝る (添い寝) は泊まっているときだけ (お泊り: 未).
- 頼まれごとの約束で着いた: 相手の家に来ている状態になる (すぐには始めない). 「🤝 ○○を始める」で取りかかる.
- 手伝っている最中 (with.helping): あなたは相手の家にいるまま (仕事扱いにしない). 相手の様子は「○○中」.
  コマンドは手を動かしながらできること (HELPING_OK) だけ. 「ひと休みする」(相手がお茶をいれる. 手伝いの終わりが少し延び, あなたの疲れは少し軽い) と「切り上げる」.
  相手は喉が渇いてきたら自分で飲む (来ている間ずっと). 1.5 時間以上なら, 相手から休憩に誘うこともある (世話焼きほど. 1 回まで).
  決めた時間が過ぎれば終わる (出来ばえとお礼は earn.favor_done. 終わりに相手のひとこと). 終わっても相手の家にいて, 「そろそろ帰るね」で帰る.
- 画面を閉じていた間に終わりの時刻が過ぎた: ひと通り済ませたことにする (終わりの時刻で).
- 慣れ (状態の home_fam = {v: 0〜1, t, n: 上がった回数}): 家に上げてもらうたびに少しずつ増え (増えるほど増えにくい, 揺らぎあり),
  間が空くと薄れる (FAM_HALF_DAYS で半分). 約束なしに訪ねて断られると減る (夜は余計に).
  慣れているほど, 約束なしに訪ねても迎えてもらいやすい. 一度も上がったことがなければ, かなり迎えてもらいにくい.
  慣れていても, 機嫌や忙しさで断られることは残る (必ず上がれる, にはしない). 条件キー home_fam (0〜100)・home_visits.
  以前のセーブ: 家に行ける仲・同居なら, 一度上がったことにして少しの慣れから (遡及して減らさない).
"""
import random
import re
import time

from . import places as places_mod

FAM_HALF_DAYS = 30.0
FAM_GAIN = 0.22           # 上がった 1 回の増え方 (残りに対して)
FAM_REFUSED = 0.12        # 約束なしに訪ねて断られた
FAM_REFUSED_NIGHT = 0.08  # それが夜 (余計に)
FAM_SINCE = time.mktime((2026, 11, 2, 15, 0, 0, 0, 0, -1))      # 慣れを入れた時刻 (これより前に家に行ける仲なら, 以前のセーブ)

GUEST_NG = {"tea", "snack", "water", "bath", "tuck_in", "wake", "clean", "sleep_together"}
HELPING_OK = {"talk", "talk_topic", "praise", "look", "peek_face", "watch_quietly", "full_body"}
REST_MIN = 15             # ひと休み 1 回で延びる分
REST_MAX = 2              # 1 回の手伝いで, ひと休みできる回数
STAY_AFTER_H = 1.0        # 手伝いが終わってから, 相手の家にいられる時間
TEA = 35                  # ひと休みのお茶・自分で飲んだときの, 喉の渇きの戻り
DRINK_BELOW = 30          # 相手は喉が渇いてきたら (これ未満), 自分で飲む (渇いた顔のまま手伝い続けない)
DRINK_GAP = 1800          # 自分で飲むのは, この間をあけて
ASK_P = (0.3, 0.5)        # 相手から「少し休まない？」と言う見込み (基本 + 世話焼き carer ×). 1.5 時間以上の手伝いで, 1 回まで
LINES = {
    "favor.thanks_money": "助かりました。これ、少しですけど受け取ってください",
    "favor.thanks_meal": "本当に助かりました。お礼に、ご飯ごちそうさせてください",
    "favor.thanks_sweets": "助かりました。よかったら、これ持って帰ってください",
    "favor.thanks_words": "ありがとうございます。一人だったら、とても終わらなかったです",
    "favor.thanks_later": "ありがとうございました。このお返しは、今度ちゃんとしますね",
    "favor.thanks_together": "ありがとうございます。今度、一緒にどこか行きましょうね",
    "favor.cut_short": "あ、もう大丈夫です。残りは{fp}がやっておきますから",
    "favor.rest_ask": "ちょっと休みませんか？ お茶いれますね",
    "favor.money_insist": "そんなこと言わずに、受け取ってください。手伝ってもらったんですから",
    "favor.money_back": "そうですか……。じゃあ、別の形でお礼させてくださいね",
}
SCENE_LABEL = {
    "favor.thanks_money": "手伝ってもらい終えて, お礼にお金を渡す", "favor.thanks_meal": "手伝ってもらい終えて, お礼にご飯 (ごちそう・手料理)",
    "favor.thanks_sweets": "手伝ってもらい終えて, お礼にお菓子を持たせる", "favor.thanks_words": "手伝ってもらい終えて, 言葉でお礼",
    "favor.thanks_later": "手伝ってもらい終えて, 今度お返しすると言う", "favor.thanks_together": "手伝ってもらい終えて, 今度一緒に出かけようと言う",
    "favor.cut_short": "あなたが手伝いを途中で切り上げた", "favor.rest_ask": "手伝ってもらっている途中, 休憩に誘う (お茶をいれる)",
    "favor.money_insist": "お礼のお金を断られて, もう一度渡そうとする", "favor.money_back": "お礼のお金を断られて, 引き下がる (お金以外のお礼に)",
}
INSIST_MAX = 2            # お礼のお金を断られて, もう一度渡そうとする回数の上限


class Visit:
    def __init__(self, app):
        self.app = app

    def rec(self, cid=None):
        """相手の家に来ているときの with (cid を渡せば, その人の家のときだけ)."""
        w = self.app.bonds.with_rec()
        if not w or w.get("mode") != "visit" or (cid and w.get("cid") != cid):
            return None
        return w

    def helping(self, cid=None):
        w = self.rec(cid)
        return (w or {}).get("helping")

    def host_scene(self, char, base, t):
        """来ている間の相手の場面: ほかに過ごし方 (一緒にゲームなど) が無ければ, 家で一緒に過ごしている
        (予定では出かける時刻でも, あなたが来ているあいだは家にいる)."""
        w = self.rec(char.get("id"))
        if not w or not (w.get("t", 0) - 60 <= t < w.get("until", 0)):       # (時刻を日時にすると丸まるので, 少し余裕)
            return base
        pr = self.app.prompts.get("scene.host")
        return dict(base, activity="host", label="家で一緒に過ごしている", location=places_mod.home_label(self.app, char), away=False, busy=False, asleep=False,
                    outing=False, pos=pr["pos"], neg=pr["neg"], pkey="scene.host")

    # ------------------------------------------------------------------ 慣れ
    def _fam_rec(self, cid, st, now):
        r = st.get("home_fam")
        if r is None:           # 以前のセーブ (慣れを入れる前から家に行ける仲・同居): 一度上がったことにして少しの慣れから
            b = self.app.bonds.rec()["bonds"].get(cid) or {}
            seen = b.get("stage") == "live" or (b.get("stage") == "visit" and (b.get("hist") or {}).get("visit", 0) < FAM_SINCE)
            r = st["home_fam"] = {"v": 0.2 if seen else 0.0, "t": now, "n": 1 if seen else 0}
        return r

    def fam(self, cid, st=None, now=None):
        """家に上がる慣れ (0〜1, 間が空くと薄れる) と, 上がった回数."""
        now = now or time.time()
        st = st or self.app.state(cid)
        r = self._fam_rec(cid, st, now)
        v = float(r["v"]) * 0.5 ** (max(0.0, now - r["t"]) / 86400.0 / FAM_HALF_DAYS)
        return v, int(r.get("n", 0))

    def fam_add(self, cid, d, now=None, entered=False, st=None):
        now = now or time.time()
        st = st or self.app.state(cid)
        v, n = self.fam(cid, st, now)
        st["home_fam"] = {"v": round(max(0.0, min(1.0, v + d)), 4), "t": now, "n": n + (1 if entered else 0)}

    def entered(self, cid, now=None):
        """家に上げてもらった (bonds.start の visit)."""
        st = self.app.state(cid)
        v, _ = self.fam(cid, st, now)
        self.fam_add(cid, FAM_GAIN * (1 - v) * random.uniform(0.6, 1.3), now, entered=True, st=st)
        self.app.save_state(cid)

    def refused(self, cid, night, now=None):
        """約束なしに訪ねて断られた."""
        self.fam_add(cid, -(FAM_REFUSED + (FAM_REFUSED_NIGHT if night else 0)), now)

    def drop_bonus(self, cid, st, now):
        """約束なしに訪ねたとき, 迎えてもらえるかへの上乗せ (慣れ +. 一度も上がったことがなければ −)."""
        v, n = self.fam(cid, st, now)
        return 0.35 * v - (0.25 if n == 0 else 0.0)

    # ------------------------------------------------------------------ できること
    def allows(self, a, cid):
        """相手の家にいるとき, そのコマンドができるか (理由の文 / None = できる)."""
        w = self.rec(cid)
        if not w:
            return None
        if a.get("category") in ("system", "あなたの予定", "連絡", "お金"):
            return None
        if w.get("helping"):
            if a["id"] not in HELPING_OK:
                return "手伝いの最中です（話しかけるくらいなら、手を動かしながらできます）"
            return None
        if a["id"] in GUEST_NG:
            return "%sの家では、お客なのでしません" % self.app.chars[cid].get("name", "")
        return None

    def extend(self, w, until):
        w["until"] = max(float(w.get("until", 0)), until)
        self.app.bonds.save()

    # ------------------------------------------------------------------ 頼まれごと
    def favor_arrive(self, cid, f, now):
        """頼まれごとの約束で相手の家に着いた: 相手の家に来ている状態にする (手伝いは「始める」で)."""
        app = self.app
        app.bonds.start(cid, "visit", now)
        w = app.bonds.with_rec()
        w["favor"] = f["id"]
        x = app.appoint.find(f.get("appoint")) if f.get("appoint") else None
        if x:
            x["athome"] = True          # 相手の家で手伝う形 (以前の「仕事中」の不具合のお詫びの対象ではない)
            app.appoint.save()
        self.extend(w, now + (float(f.get("h", 1)) + STAY_AFTER_H + 0.5) * 3600)
        app.presence.touch(now)
        app.solo.note("visit", "%sの家に%sの手伝いに来た" % (app.chars[cid].get("name", ""), f["label"]), now)

    def favor_pending(self, cid):
        """来ている家で頼まれていて, まだ始めていない手伝い."""
        w = self.rec(cid)
        if not w or w.get("helping") or not w.get("favor"):
            return None
        return self.app.earn.favor(w["favor"])

    def start(self, cid, now=None):
        """「○○を始める」: 手伝いに取りかかる."""
        app = self.app
        now = now or time.time()
        cid = cid or (self.rec() or {}).get("cid")
        with app.lock:
            f = self.favor_pending(cid)
            if not f:
                raise ValueError("いまは手伝うことがありません")
            if app.body.level() >= 3:
                raise ValueError("寝込むほどつらくて、手伝えそうにない")
            w = self.rec(cid)
            h = float(f.get("h", 1))
            char = app.chars[cid]
            w["helping"] = {"fid": f["id"], "t0": now, "until": now + h * 3600, "rest": 0}
            if h >= 1.5 and random.random() < ASK_P[0] + ASK_P[1] * float(app.traits(char).get("carer", 0.3)):
                w["helping"]["ask_at"] = now + random.uniform(50, 100) * 60       # 相手から休憩に誘う時刻
            self.extend(w, now + (h + STAY_AFTER_H) * 3600)
            e = app.favor_scene(f, "（%sと一緒に%sに取りかかった。%g時間ほどかかりそうだ）" % (char.get("name", ""), f["label"], h),
                                now, start=True)
            return {"entry": e, "job": (e or {}).get("job")}

    def rest(self, cid, now=None):
        """ひと休み: 手伝いの終わりが少し延びる (働いた時間には入れない)."""
        app = self.app
        now = now or time.time()
        cid = cid or (self.rec() or {}).get("cid")
        with app.lock:
            hp = self.helping(cid)
            if not hp:
                raise ValueError("いまは手伝っていません")
            if hp["rest"] >= REST_MAX:
                raise ValueError("さっき休んだばかりです（あとひと息）")
            hp["rest"] += 1
            hp["until"] += REST_MIN * 60
            hp["t0"] += REST_MIN * 60
            hp.pop("ask_at", None)
            w = self.rec(cid)
            w["drink_t"] = now
            self.extend(w, hp["until"] + STAY_AFTER_H * 3600)
            st = app.state(cid)
            ov = st.get("override") or {}
            if ov.get("activity") == "favor":
                ov["until"] = hp["until"]
            d = app.apply_effects(st, {"hydration": TEA})      # 相手の家なので, 相手がお茶をいれてくれる (あなたは終わったときの疲れが少し軽くなる)
            char = app.chars[cid]
            e = app.note_entry(char, st, now, "_favor_rest", "ひと休み", "☕",
                               "（%sがお茶をいれてくれて、%d分ほどひと休みした）" % (char.get("name", ""), REST_MIN), d)
            app.save_state(cid)
            return {"entry": e}

    def stop(self, cid, now=None):
        """切り上げる: そこまでの分で終える (決めた時間の 6 割に届かなければ「途中で帰った」扱い. 家にはまだいる)."""
        app = self.app
        now = now or time.time()
        cid = cid or (self.rec() or {}).get("cid")
        with app.lock:
            if not self.helping(cid):
                raise ValueError("いまは手伝っていません")
            return self._finish(cid, now)

    def _finish(self, cid, t):
        """手伝いを終える (t: 終えた時刻). お礼は earn.favor_done. 相手の家にはまだいる."""
        app = self.app
        w = self.rec(cid)
        hp = w.pop("helping")
        w.pop("favor", None)
        f = app.earn.favor(hp["fid"])
        app.bonds.save()
        if not f:
            return {"entry": None}
        h = max(0.0, (t - hp["t0"]) / 3600.0)
        out = {}
        pay, text = app.earn.favor_done(f, h, t, stay=True, rests=hp.get("rest", 0), out=out, ask=True)
        if out.get("offer"):                             # お金は差し出されただけ: 受け取るかはあなたが選ぶ (thanks)
            w["thanks"] = {"amt": out["offer"], "n": 0, "t": t}
            app.bonds.save()
        if f in app.earn.favors():                       # 途中で切り上げた分も, 頼まれごとの一覧からは外す (続きは頼まれ直したら)
            app.earn.favors().remove(f)
        if not pay and "切り上げ" in text:
            app.chat.add(cid, "sys", "（%s）" % text, kind="favor", t=t)
        app.life.save_player()
        key = "favor.cut_short" if out.get("form") == "short" else "favor.thanks_%s" % out.get("form")
        said = self.line(app.chars[cid], key) if key in LINES else ""
        e = app.favor_scene(f, "（%s）" % text + ("\n" + said if said else ""), t, start=False, deltas=out.get("d"))
        self.extend(w, t + STAY_AFTER_H * 3600)
        return {"entry": e, "job": (e or {}).get("job"), "text": text, "pay": pay}

    def on_leave(self, now=None):
        """相手の家から帰る (bonds.end の前): 手伝いの最中ならそこで切り上げ, 始めていなければ手伝わずに帰ったことにする."""
        app = self.app
        now = now or time.time()
        w = self.rec()
        if not w:
            return None
        if w.get("thanks"):                              # 返事をしないまま家を出る: 帰りぎわに押しつけられて受け取った
            th = w.pop("thanks")
            char, st = app.chars[w["cid"]], app.state(w["cid"])
            got = app.earn.take_thanks(w["cid"], th["amt"], now)
            app.life.save_player()
            app.note_entry(char, st, now, "_favor_money", "お礼", "💴", "（帰りぎわに、お礼の%s円を渡された）" % format(got, ","))
            app.save_state(w["cid"])
        hp = w.get("helping")
        if hp:
            return self._finish(w["cid"], min(now, hp["until"]))
        f = self.favor_pending(w["cid"])
        w.pop("favor", None)
        return self.favor_abandon(w["cid"], f["id"], now) if f else None

    def favor_abandon(self, cid, fid, now):
        """頼まれた手伝いを始めないまま帰った (家から / 一緒に出かけた先から, その家に戻らずに. bonds._drop_base)."""
        app = self.app
        f = app.earn.favor(fid)
        if not f:
            return None
        app.earn.favor_done(f, 0.0, now)                 # 6 割に届かない: 信頼・機嫌 −1
        if f in app.earn.favors():
            app.earn.favors().remove(f)
        app.life.save_player()
        text = "%sの%sを手伝わずに帰ってきてしまった" % (app.chars[cid].get("name", ""), re.sub("の手伝い$", "", f["label"]))
        app.chat.add(cid, "sys", "（%s）" % text, kind="favor", t=now)
        return {"text": text}

    def insist_chance(self, char, st):
        """お礼のお金を断られて, もう一度渡そうとする見込み (1 回目): 律儀な人・仲が浅いほど, 尽くしたい人も.
        近しい仲ほど, 断られたら引き下がって別の形 (ごちそう・言葉) で返す."""
        app = self.app
        repay = float(app.traits(char).get("repay", 1.0))
        close = app.earn.closeness(char["id"], st)
        dv = app.attach.factor(char, st, "devotion")
        return max(0.05, min(0.8, 0.2 + 0.3 * repay - 0.3 * close + 0.15 * max(0.0, dv)))

    def thanks(self, cid, yes, now=None):
        """差し出されたお礼のお金を受け取る / 断る. 断ると, 引き下がる (お金以外のお礼に) か,
        もう一度渡そうとする (INSIST_MAX 回まで. 2 回目は見込み半分). 押されても, 受け取るか断るかはまた選べる."""
        app = self.app
        now = now or time.time()
        cid = cid or (self.rec() or {}).get("cid")
        with app.lock:
            w = self.rec(cid)
            th = (w or {}).get("thanks")
            if not th:
                raise ValueError("いまはお礼を差し出されていません")
            char, st = app.chars[cid], app.state(cid)
            if yes:
                w.pop("thanks")
                got = app.earn.take_thanks(cid, th["amt"], now)
                app.life.save_player()
                app.bonds.save()
                e = app.note_entry(char, st, now, "_favor_money", "お礼", "💴", "（お礼の%s円を受け取った）" % format(got, ","))
                app.save_state(cid)
                return {"entry": e, "taken": got}
            if th["n"] < INSIST_MAX and random.random() < self.insist_chance(char, st) * 0.5 ** th["n"]:
                th["n"] += 1
                app.bonds.save()
                e = app.note_entry(char, st, now, "_favor_money", "お礼", "💴", self.line(char, "favor.money_insist"))
                app.save_state(cid)
                return {"entry": e, "insist": True}
            w.pop("thanks")
            dv, dep = app.attach.factor(char, st, "devotion"), app.attach.factor(char, st, "dependence")
            kind, how = app.earn.thanks_form(dv, dep)
            if kind == "together":
                st["date_promise"] = max(float(st.get("date_promise", 0)), now + 7 * 86400)
            app.bonds.save()
            e = app.note_entry(char, st, now, "_favor_money", "お礼", "💴",
                               "%s\n（%s）" % (self.line(char, "favor.money_back"), how.replace("お礼に、", "代わりに、")))
            app.save_state(cid)
            return {"entry": e, "back": kind}

    def busy_ids(self):
        """相手の家で待っている / 手伝っている頼まれごとの id."""
        w = self.rec() or {}
        return {w.get("favor"), (w.get("helping") or {}).get("fid")} - {None}

    def live(self, cid, now):
        """時間が来た手伝いを終える (tick のたび. 画面を閉じていた間に過ぎていれば, 終わりの時刻で).
        最中なら, 相手から休憩に誘う時刻. 来ている間ずっと, 相手は喉が渇いてきたら自分で飲む."""
        w = self.rec(cid)
        if not w:
            return None
        hp = w.get("helping")
        if hp and now >= hp["until"]:
            return self._finish(cid, hp["until"])
        if hp and hp.get("ask_at") and now >= hp["ask_at"]:
            hp.pop("ask_at")
            self.app.bonds.save()
            if hp["rest"] < REST_MAX and now < hp["until"] - 20 * 60:
                char, st = self.app.chars[cid], self.app.state(cid)
                return {"entry": self.app.note_entry(char, st, now, "_favor_rest_ask", "休憩に誘われた", "☕", self.line(char, "favor.rest_ask"))}
        return self.drink(cid, w, now, "（%sが手を止めて、お茶をひと口飲んだ）" if hp else "（%sが飲み物を取ってきて、ひと口飲んだ）")

    def drink(self, cid, w, now, text):
        """相手が自分で飲む (喉が渇いてきたら. 寝ているとき・間をあけずには飲まない). 相手の家に来ている間と, あなたの家で手伝ってもらっている間."""
        app = self.app
        char, st = app.chars[cid], app.state(cid)
        if float(st["params"].get("hydration", 100)) >= DRINK_BELOW or now - float(w.get("drink_t", 0)) < DRINK_GAP:
            return None
        from datetime import datetime
        if app.scene_flags(char, st, datetime.fromtimestamp(now)).get("asleep"):
            return None
        w["drink_t"] = now
        app.bonds.save()
        d = app.apply_effects(st, {"hydration": TEA})
        return {"entry": app.note_entry(char, st, now, "_drink_self", "飲み物", "🥤", text % char.get("name", ""), d)}

    def line(self, char, key, extra=None):
        app = self.app
        t = app.persona_text(char, key) or LINES[key]
        fp, _, call = app.pronouns(char)
        for k, v in dict(extra or {}, fp=fp, call=call).items():
            t = t.replace("{%s}" % k, str(v))
        return t

    # ------------------------------------------------------------------ 画面
    def view(self, cid, now=None):
        w = self.rec(cid)
        if not w:
            return None
        now = now or time.time()
        out = {"name": self.app.chars[cid].get("name", "")}
        f = self.favor_pending(cid)
        if f:
            out["favor"] = {"label": f["label"], "h": f.get("h", 1)}
        care = self.app.care.view(cid, now)
        if care is not None:
            out["care"] = care
        if w.get("thanks"):
            out["thanks"] = {"amt": w["thanks"]["amt"], "n": w["thanks"]["n"]}
        hp = w.get("helping")
        if hp:
            f = self.app.earn.favor(hp["fid"]) or {}
            out["helping"] = {"label": f.get("label", "手伝い"), "until": hp["until"], "remain": max(0, int(hp["until"] - now)),
                              "rest_left": REST_MAX - hp["rest"]}
        return out
