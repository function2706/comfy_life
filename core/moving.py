"""相手の引っ越し (S47. A51): 自分の都合で越す・同居で越してくる・同居をやめて出ていく.

- 家の場所を知っているか: 相手の状態 st["home"] = {v: 家の版, kv: 知っている版 (None = 知らない), t: 前に越した時刻, plan, asks}.
  知っている = 同居している か kv == v. 段階 (core/bonds.py) とは別. 知らない相手の家は, 行き先の表・約束の場所・
  「今から家に行っていい？」に出ない. 初めて見る相手には一度だけ作る (家に行ける仲・同居・頼まれごとの約束がある → 知っている).
- 引っ越しの予定 plan {t: 当日 0 時, to: new / me / out, why, told, delays}: new = 自分の都合で新しい家へ (相手の日締めで,
  まれに), me = あなたの家へ越してくる (「一緒に住まない？」を受けた), out = 同居をやめて出ていく (「同居をやめる」).
  当日 (日締めで t を過ぎた. 閉じていた間も追いつきで) に家が変わる. 地図の点 home:<cid> は id のまま作り直す.
- 新しい家を知るのは: 相手が教えてくれる (日締めでときどき / 当日に相手の家の約束があれば) / 聞いて教えてもらう
  (メッセージ・会話) / 一緒に家に上がる (bonds.start) / 相手から家に誘われる・頼まれごと (誘いの文に場所が添う) /
  引っ越しの手伝いを受けて当日を迎える. それ以外では分からない.
どれも確率で, 必ず教えてもらえる道は無い (公理). 聞く・教えるの効き目は bonds.realize を通す.
"""
import random
import time
from datetime import datetime, timedelta

DAY = 86400
DAY_P = 1 / 1000.0          # 自分の都合で引っ越す: 1 日あたり (暮らし方・性格の倍率をかける)
GAP = 365 * DAY             # 越してから次に越すまで
LEAD = {"new": (14, 40), "me": (3, 21), "out": (2, 5)}      # 決まってから当日まで (日)
WHY = ("renew", "space", "commute", "rent", "mood")
TELL_SPAN = 7 * DAY
ASK_SPAN = 7 * DAY
LINES = {
    "moving.plan_renew": "{when}に引っ越すことになりました。いまの部屋、更新の時期なので。",
    "moving.plan_space": "{when}に引っ越すんです。いまの部屋、さすがに狭くなってきて。",
    "moving.plan_commute": "{when}に引っ越します。通うのがちょっと大変で、近いところにしたんです。",
    "moving.plan_rent": "{when}に引っ越すことにしました。家賃をもう少し抑えたくて。",
    "moving.plan_mood": "{when}に引っ越すんです。なんとなく、気分を変えたくなって。",
    "moving.tell": "そういえば、新しい家の場所、言ってなかったですよね。{place}です。",
    "moving.tell_day": "今日から新しい家です。場所、送っておきますね。{place}です。",
    "moving.ask_ok": "新しい家ですか？ {place}です。そのうち遊びに来てください。",
    "moving.ask_vague": "うーん……まだ片付いてないので、また今度。",
    "moving.ask_pester": "……この前も聞かれましたよね。そのうち、言いますから。",
    "moving.in_set": "じゃあ、{when}に越してもいいですか？ 荷物、少しずつまとめておきます。",
    "moving.in_delay": "ごめんなさい、引っ越しの日、{when}にずらしてもいいですか？ 部屋の解約が思ったより手間取ってて。",
    "moving.in_cancel": "……一緒に住む話、もう少しだけ考えさせてください。ごめんなさい。",
    "moving.in_day": "今日からよろしくお願いします。……まだ段ボールだらけですけど。",
    "moving.out_day": "荷物、全部運びました。……今まで、ありがとうございました。",
}
SCENE_LABEL = {
    "moving.plan_renew": "相手から / 引っ越すと話す: 部屋の更新 ({when} に当日)",
    "moving.plan_space": "相手から / 引っ越すと話す: 部屋が手狭",
    "moving.plan_commute": "相手から / 引っ越すと話す: 通勤・通学のため",
    "moving.plan_rent": "相手から / 引っ越すと話す: 家賃を抑えたい",
    "moving.plan_mood": "相手から / 引っ越すと話す: 気分を変えたい",
    "moving.tell": "相手から / 引っ越したあと, 新しい家の場所を教えてくれる ({place})",
    "moving.tell_day": "相手から / 引っ越しの日に, 約束があるので新しい家の場所を送ってくる ({place})",
    "moving.ask_ok": "会話・メッセージ / 新しい家の場所を聞かれて, 教える ({place})",
    "moving.ask_vague": "会話・メッセージ / 新しい家の場所を聞かれて, 濁す",
    "moving.ask_pester": "会話・メッセージ / 新しい家の場所を, 何日もしないうちにまた聞かれた (嫌がる)",
    "moving.in_set": "対面 / 一緒に住むと決めて, 越す日を言う ({when})",
    "moving.in_delay": "相手から / 越してくる日を延ばしたいと言う ({when} に)",
    "moving.in_cancel": "相手から / 一緒に住む話を取りやめる",
    "moving.in_day": "越してきた日 (あなたの家で / メッセージ)",
    "moving.out_day": "同居をやめて, 出ていく日 (荷物を運び終えた)",
}


def _midnight(t):
    return datetime.fromtimestamp(t).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


class Moving:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ 道具
    def line(self, char, key, extra=None):
        app = self.app
        t = app.persona_text(char, key) or LINES[key]
        fp, _, call = app.pronouns(char)
        for k, v in dict(extra or {}, fp=fp, call=call, name=char.get("name", "")).items():
            t = t.replace("{%s}" % k, str(v))
        return t

    def rec(self, cid, st=None):
        """家の記録. 無ければ一度だけ作る (遡及: 家に行ける仲・同居・頼まれごとの約束がある相手は, いまの家を知っている)."""
        app = self.app
        st = st if st is not None else app.state(cid)
        h = st.get("home")
        if h is None:
            known = app.bonds.stage(cid) in ("visit", "live") or cid in app.appoint.favor_homes()
            h = st["home"] = {"v": 0, "kv": 0 if known else None, "t": 0}
        return h

    def knows(self, cid, st=None):
        stage = self.app.bonds.stage(cid)
        if stage == "live":
            return True
        if stage == "known":
            return False
        h = self.rec(cid, st)
        return h.get("kv") is not None and h["kv"] == h["v"]

    def plan(self, cid, st=None):
        return (self.rec(cid, st) or {}).get("plan")

    def place_text(self, cid):
        """新しい家の場所の言い方 (いちばん近い駅・停留所から歩いて何分)."""
        app = self.app
        pid = "home:" + cid
        try:
            pt = app.geo.pt(pid)
            net = app.geo.transit.net()["stations"]
            sid, s = min(net.items(), key=lambda kv: (kv[1]["xy"][0] - pt["xy"][0]) ** 2 + (kv[1]["xy"][1] - pt["xy"][1]) ** 2)
            km = ((s["xy"][0] - pt["xy"][0]) ** 2 + (s["xy"][1] - pt["xy"][1]) ** 2) ** 0.5 * 1.3
            return "%sから歩いて%d分くらいのところ" % (s["name"], max(1, int(round(km / 4.5 * 60))))
        except Exception:
            return "前より%s" % ("駅に近いところ" if random.random() < 0.5 else "少し静かなところ")

    def tell(self, cid, now=None, how="", st=None):
        """新しい家の場所を知った. 知ったなら True (もう知っていれば False)."""
        h = self.rec(cid, st)
        if h.get("kv") is not None and h["kv"] == h["v"]:
            return False
        h["kv"] = h["v"]
        self.app.trace.add("moving", "家の場所を知った: %s" % how, cid, now or time.time(), v=h["v"])
        return True

    def _say(self, char, st, key, t, extra=None):
        """相手から言う: そばにいれば対面, 離れていればメッセージ."""
        app = self.app
        text = self.line(char, key, extra)
        cid = char["id"]
        if app.bonds.together(cid, t):
            app.her_says(cid, "「%s」" % text, "引っ越し", "📦", t)
        else:
            app.chat.add(cid, "her", "📱『%s』" % text, kind="moving", t=t)
            app.picked_up_phone(char, st, t)
        return text

    def _repoint(self, cid, make=True):
        """地図の家の点を作り直す (id はそのまま. 古い点は消す)."""
        g = self.app.geo
        g.rec()["pts"].pop("home:" + cid, None)
        if make:
            g.pt("home:" + cid)
        else:
            g.save()

    # ------------------------------------------------------------------ 予定
    def chance(self, char, st):
        """自分の都合で引っ越す, 1 日あたりの見込み."""
        tid = (char.get("life") or {}).get("type")
        k = 1.5 if tid in ("student", "shift", "service") else 1.0
        k *= max(0.6, min(1.5, 1.0 + float(self.app.traits(char).get("caution", 0)) / 25.0))      # 大胆 (caution +) ほど
        return DAY_P * k

    def _why(self, char, st):
        app = self.app
        tid = (char.get("life") or {}).get("type")
        w = {"renew": 1.0, "space": 0.8, "commute": 1.0 if tid in ("office", "shift", "student", "service") else 0.3,
             "rent": 1.6 if app.purse.tight(char, st) else 0.5, "mood": 0.6}
        return random.choices(WHY, [w[k] for k in WHY])[0]

    def start(self, char, st, to, now, why=None):
        """引っ越しの予定を作る. 作った予定を返す."""
        app = self.app
        cid = char["id"]
        h = self.rec(cid, st)
        lo, hi = LEAD[to]
        days = random.randint(lo, hi)
        if to == "me":                                         # 慎重 (caution −) なほど先に
            days = max(lo, min(hi, days - int(float(app.traits(char).get("caution", 0)) / 3)))
        p = {"t": _midnight(now + days * DAY), "to": to, "why": why or (self._why(char, st) if to == "new" else ""),
             "made": now, "told": False, "delays": 0}
        h["plan"] = p
        app.trace.add("moving", "引っ越しの予定: %s" % to, cid, now, days=days, why=p["why"])
        return p

    def when(self, p, now):
        from .appoint import fmt_when
        return fmt_when(p["t"] + 10 * 3600, now).split(" ")[0]

    def _own(self, char, st, t):
        """自分の都合で越すと決めた: 話すか・手伝いを頼むか (仲しだい. 話さない人もいる)."""
        app = self.app
        cid = char["id"]
        p = self.start(char, st, "new", t)
        pr = st["params"]
        stage = app.bonds.stage(cid)
        tell = 0.25 + (pr.get("affection", 50) - 50) / 200.0 + (pr.get("trust", 50) - 50) / 300.0 + (0.25 if stage == "visit" else 0.0)
        if random.random() >= max(0.05, min(0.85, tell)):
            return p
        p["told"] = True
        fv = app.attach.factor(char, st, "devotion")
        hp = 0.15 + 0.25 * max(0.0, -fv) + (0.15 if stage == "visit" else 0.0) + max(0.0, pr.get("affection", 50) - 60) / 200.0
        if random.random() < max(0.1, min(0.55, hp)) and not any(f["cid"] == cid for f in app.earn.favors()):
            from .earn import FAVOR_KIND
            kind, name, hh, tire = FAVOR_KIND["move"]
            f = {"id": "f%d%s" % (int(t * 1000), cid), "cid": cid, "kind": kind, "label": name, "h": hh, "tire": tire, "t": t,
                 "until": p["t"] + DAY, "at": p["t"] + 10 * 3600, "real": True}
            app.earn.favors().append(f)
            x = app.appoint.favor_offer(f, t)
            p["help"] = x["id"] if x else None
            return p
        self._say(char, st, "moving.plan_" + p["why"], t, {"when": self.when(p, t)})
        return p

    # ------------------------------------------------------------------ 日締め
    def daily(self, char, st, t):
        """相手の日締め (life.step): 当日を迎えた予定を進める・準備中の揺らぎ・まれに引っ越しを決める・ときどき教えてくれる."""
        app = self.app
        cid = char["id"]
        stage = app.bonds.stage(cid)
        if stage == "known":
            return
        h = self.rec(cid, st)
        p = h.get("plan")
        if p:
            if t >= p["t"]:
                self._day(char, st, h, p, t)
            elif p["to"] == "me":
                self._wobble(char, st, h, p, t)
            return
        if stage in ("contact", "visit") and t - float(h.get("t") or 0) >= GAP and random.random() < self.chance(char, st):
            self._own(char, st, t)
            return
        if stage == "visit" and not self.knows(cid, st) and t - float(st.get("last_touch") or 0) < TELL_SPAN:
            pr = st["params"]
            pp = 0.04 + (pr.get("trust", 50) - 50) / 600.0 + (pr.get("affection", 50) - 50) / 600.0 \
                + float(app.traits(char).get("caution", 0)) / 300.0
            if random.random() < max(0.0, min(0.2, pp)):
                self.tell(cid, t, "相手から", st)
                self._say(char, st, "moving.tell", t, {"place": self.place_text(cid)})

    def _wobble(self, char, st, h, p, t):
        """同居の準備のあいだ: 好感度が落ちれば取りやめ, ときどき延びる (相手から言ってくる)."""
        if st["params"].get("affection", 50) < 35:
            h.pop("plan", None)
            self._say(char, st, "moving.in_cancel", t)
            self.app.trace.add("moving", "同居の取りやめ", char["id"], t)
            return
        if p.get("delays", 0) < 2 and random.random() < 0.03:
            p["t"] += random.randint(3, 7) * DAY
            p["delays"] = p.get("delays", 0) + 1
            self._say(char, st, "moving.in_delay", t, {"when": self.when(p, t)})

    def _day(self, char, st, h, p, t):
        """当日: 家が変わる."""
        app = self.app
        cid = char["id"]
        stage = app.bonds.stage(cid)
        w = app.bonds.with_rec() or {}
        to = p["to"]
        if to == "new":
            if stage not in ("contact", "visit"):
                h.pop("plan", None)
                return
            if w.get("cid") == cid and w.get("mode") == "visit":       # あなたが相手の家にいる: 翌日に
                p["t"] += DAY
                return
            h.pop("plan", None)
            h["v"] = int(h.get("v", 0)) + 1
            h["t"] = t
            self._repoint(cid)
            fav = app.appoint.find(p.get("help")) if p.get("help") else None
            if fav and fav["status"] in ("set", "waiting"):             # 手伝いを受けている: 場所を聞いて行く
                self.tell(cid, t, "手伝い", st)
            elif any(x["place"] == "home:" + cid and x["status"] in ("set", "waiting", "asked") and x.get("t", 0) >= t - 3600
                     for x in app.appoint.open_with(cid)):              # 相手の家の約束がある: 場所を送ってくる
                self.tell(cid, t, "約束", st)
                self._say(char, st, "moving.tell_day", t, {"place": self.place_text(cid)})
            app.trace.add("moving", "引っ越した", cid, t, v=h["v"], known=self.knows(cid, st))
        elif to == "me":
            if w.get("cid") == cid and w.get("mode") == "visit":       # あなたが相手の家にいる (泊まっている): 翌日に
                p["t"] += DAY
                return
            h.pop("plan", None)
            other = app.bonds.living()
            if stage != "visit" or (other and other != cid):
                app.trace.add("moving", "同居の取りやめ (段階・ほかの同居)", cid, t)
                return
            app.bonds.set_stage(cid, "live", t)
            h["v"] = int(h.get("v", 0)) + 1
            h["t"] = t
            self._repoint(cid, make=False)
            self._say(char, st, "moving.in_day", t)
            app.trace.add("moving", "越してきた", cid, t)
        elif to == "out":
            h.pop("plan", None)
            if stage != "live":
                return
            app.bonds.move_out(cid, t, p.get("stage") or "visit")       # 家は left で新しく (知らない家)
            self._say(char, st, "moving.out_day", t)
            app.trace.add("moving", "出ていった", cid, t)

    def left(self, cid, now, st=None):
        """同居をやめて出ていった (bonds.move_out から): 新しい家 (知らない家として始まる). 出ていく予定は消す."""
        h = self.rec(cid, st)
        h.pop("plan", None)
        h["v"] = int(h.get("v", 0)) + 1
        h["t"] = now
        self._repoint(cid)

    # ------------------------------------------------------------------ 同居
    def move_in(self, char, st, now):
        """「一緒に住まない？」を受けた: 越してくる予定を作って, その場で日を言う."""
        p = self.start(char, st, "me", now)
        p["told"] = True
        return self.line(char, "moving.in_set", {"when": self.when(p, now)})

    def move_out(self, char, st, now, stage="visit"):
        """「同居をやめる」: 出ていく予定 (当日まで同居のまま. 荷物をまとめている)."""
        p = self.start(char, st, "out", now)
        p["told"] = True
        p["stage"] = stage
        return p

    # ------------------------------------------------------------------ 聞く
    def can_ask(self, cid, st=None):
        return self.app.bonds.stage(cid) == "visit" and not self.knows(cid, st)

    def asked(self, char, st, now):
        """新しい家どこ？ (メッセージ・会話). (鍵, 効き目, 置き換え)."""
        app = self.app
        cid = char["id"]
        if not self.can_ask(cid, st):
            raise ValueError("いまは聞けません")
        h = self.rec(cid, st)
        log = [x for x in h.get("asks") or [] if now - x < ASK_SPAN]
        h["asks"] = (log + [now])[-5:]
        if log:
            return "moving.ask_pester", {"mood": -3, "trust": -1, "affection": -1}, {}
        pr = st["params"]
        p = 0.3 + (pr.get("trust", 50) - 50) / 150.0 + (pr.get("affection", 50) - 50) / 200.0 \
            + float(app.traits(char).get("caution", 0)) / 100.0 + 0.2
        app.trace.add("moving", "家の場所を聞いた", cid, now, p=round(p, 2))
        if random.random() < max(0.05, min(0.9, p)):
            self.tell(cid, now, "聞いた", st)
            return "moving.ask_ok", {"trust": 1}, {"place": self.place_text(cid)}
        return "moving.ask_vague", {"mood": -0.5}, {}

    # ------------------------------------------------------------------ 画面
    def view(self, cid, st, now):
        """関係性の人の欄の一文 (知りうることだけ)."""
        app = self.app
        stage = app.bonds.stage(cid)
        if stage == "known":
            return None
        h = self.rec(cid, st)
        p = h.get("plan")
        if p and p["to"] == "me":
            return "一緒に住む予定（%sに越してくる）" % self.when(p, now)
        if p and p["to"] == "out":
            return "出ていく予定（%s）" % self.when(p, now)
        if p and p.get("told"):
            return "引っ越すらしい（%sごろ）" % self.when(p, now)
        if stage == "visit" and not self.knows(cid, st):
            return "引っ越した（新しい家の場所は知らない）" if h.get("v", 0) > 0 else "家の場所は知らない"
        return None
