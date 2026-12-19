"""会話の中で聞く・お金の貸し借り (S84. A80): 会って話している途中 (core/facetalk.py) と電話 (core/phonetalk.py) で振れる.

- 聞く (ASKS): 暮らし向き・仕事・好きなもの・家族. 分かったことは「知っていること」に残る (仕事は known の kind job,
  st["job_known"], 好きなものは bonds.learn, 家族は circle.learn). 暮らし向きは, 苦しいときに打ち明けるか (purse.surface の 言う / 濁す / 言わない) と揃える.
  相手の懐具合は数字では出さない (公理).
- 聞きすぎ: 12 時間のうちに聞く 4 つを重ねるほど効きが落ち, 3 回目からは嫌がる. 浅い仲 (連絡先の段で好感度 45 未満) で
  お金・家族のことを聞くと, 踏み込みすぎと受け取られることがある.
- 貸し借り: 「困ってるなら貸そうか」(相手が苦しいときだけ受けることがある. お金を受け取れるかは bonds.gift_feel) /
  「少し貸して」(life.lend_chance. 借りたら loans) / 「この前の、返して」(相手の借りがあるときだけ).
  相手の借りは player.json の lent_out {cid: {amount, t0, asks}}. 相手の頼み「お金を貸してほしい」に応じた分もここに付く (engine._act_money).
  相手は日締め (daily) で, 苦しくなくなったら律儀さしだいで自分から返す.
どれも bonds.realize を通す (必ず深まる道にしない). 遡及なし (新しい操作).
"""
import random
import time

from .lifetype import TYPES as LIFE_TYPES

# id: (ボタン, 印, あなたの発言の要約)
KINDS = {
    "ask_money": ("暮らし向きを聞く", "💴", "暮らし向きを聞いた"),
    "ask_work": ("仕事の話を聞く", "💼", "仕事の話を聞いた"),
    "ask_like": ("好きなものを聞く", "🎵", "好きなものを聞いた"),
    "ask_family": ("家族のことを聞く", "👪", "家族のことを聞いた"),
    "lend_offer": ("お金を貸すと申し出る", "🤝", "「困ってるなら貸そうか」と言った"),
    "borrow_ask": ("少し貸してと頼む", "🙏", "「少し貸して」と頼んだ"),
    "ask_repay": ("貸したお金のことを言う", "💸", "貸したお金を返してほしいと言った"),
    "ask_home": ("家の場所を聞く", "🏠", "新しい家の場所を聞いた"),        # 家の場所を知らないときだけ (core/moving.py. S47)
}
ASKS = ("ask_money", "ask_work", "ask_like", "ask_family")
NOSY_SPAN = 12 * 3600
SHALLOW_AFF = 45
BORROW = 5000
LEND_RANGE = (3000, 30000)
REPAY_ASK_SPAN = 3 * 86400
SELF_REPAY_AFTER = 3 * 86400
JOB_WORD = {"office": "会社勤め", "shift": "シフトの仕事", "night": "夜勤の仕事", "student": "学生",
            "freelance": "家でする仕事", "service": "お店の仕事"}
LINES = {
    "ask.money_plain": "……実は、{tell}んです。まあ、なんとかしますけど。",
    "ask.money_vague": "うーん……まあ、いろいろありますけど。大丈夫です。",
    "ask.money_fine": "{fp}ですか？ ふつうですよ。贅沢はできないですけど。",
    "ask.work": "{job}です。……毎日だいたい同じですけど、嫌いではないです。",
    "ask.like": "{fp}、{genre}が好きなんです。話し出すと長くなっちゃいますけど。",
    "ask.like_none": "好きなもの……あらためて聞かれると、すぐ出てこないですね。",
    "ask.family": "{who}ですか？ ……元気にしてますよ。たまに連絡くるくらいです。",
    "ask.family_none": "家族ですか？ ……前に話したくらいで、特に変わりないです。",
    "ask.shallow": "……そういうこと、まだあんまり話したくないです。",
    "ask.much": "……今日、いろいろ聞きますね。なんだか取り調べみたいです。",
    "lend.take": "……ほんとにいいんですか？ 助かります。ちゃんと返しますから。",
    "lend.refuse": "気持ちはうれしいです。でも、お金を借りるのはやめておきます。",
    "lend.fine": "え？ 大丈夫ですよ、困ってないです。……でも、ありがとうございます。",
    "borrow.yes": "……いいですよ。そのかわり、ちゃんと返してくださいね。",
    "borrow.no": "ごめんなさい、お金の貸し借りはちょっと……。",
    "borrow.cant": "ごめんなさい、{fp}もいま余裕がなくて……。",
    "repay.ok": "あっ、そうでした。すみません、いま返しますね。",
    "repay.wait": "……ごめんなさい、もう少しだけ待ってもらえますか。必ず返しますから。",
    "repay.much": "わかってます。……そんなに何度も言わなくても、返しますから。",
    "repay.self": "この前借りたお金、返しますね。ほんとに助かりました。",
}
SCENE_LABEL = {
    "ask.money_plain": "会話 / 暮らし向きを聞かれた: 苦しいことを打ち明ける ({tell} に「今月ちょっとお金がきびしい」の類. 「〜んです」の前)",
    "ask.money_vague": "会話 / 暮らし向きを聞かれた: 苦しいが, 濁す",
    "ask.money_fine": "会話 / 暮らし向きを聞かれた: ふつう (苦しくない, または言わない)",
    "ask.work": "会話 / 仕事の話を聞かれた ({job} に「会社勤め」「学生」「お店の仕事」の類)",
    "ask.like": "会話 / 好きなものを聞かれた: まだ話していない好きなものを答える ({genre} に系統)",
    "ask.like_none": "会話 / 好きなものを聞かれた: すぐ出てこない",
    "ask.family": "会話 / 家族のことを聞かれた: 家族の一人のことを話す ({who} に「母」「兄」の類)",
    "ask.family_none": "会話 / 家族のことを聞かれた: 前に話した以上のことはない",
    "ask.shallow": "会話 / 浅い仲で, お金・家族のことに踏み込まれた (嫌がる)",
    "ask.much": "会話 / 今日は何度も, 根掘り葉掘り聞かれた (嫌がる)",
    "lend.take": "会話 / 苦しいときに「困ってるなら貸そうか」と言われて, 借りる",
    "lend.refuse": "会話 / 「困ってるなら貸そうか」と言われたが, お金を借りるのは断る",
    "lend.fine": "会話 / 「困ってるなら貸そうか」と言われたが, 困っていない",
    "borrow.yes": "会話 / 「少し貸して」と頼まれて, 貸す",
    "borrow.no": "会話 / 「少し貸して」と頼まれて, 断る (貸し借りは嫌)",
    "borrow.cant": "会話 / 「少し貸して」と頼まれたが, 自分も余裕がない",
    "repay.ok": "会話 / 貸していたお金を返してと言われて, 返す",
    "repay.wait": "会話 / 貸していたお金を返してと言われたが, いまは返せない (待ってと謝る)",
    "repay.much": "会話 / 貸していたお金のことを, 何日もしないうちにまた言われた (むっとする)",
    "repay.self": "相手から / 借りていたお金を, 自分から返す (会って・メッセージ)",
}



class AskTalk:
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

    def lent(self, cid):
        """相手があなたに借りているお金 (無ければ 0)."""
        x = (self.app.life.player_state().get("lent_out") or {}).get(cid)
        return int((x or {}).get("amount", 0))

    def lend_amount(self, char, st):
        """「困ってるなら貸そうか」の額: 暮らし 10 日ぶんに届く分を千円単位で (3 千〜3 万)."""
        pu = self.app.purse
        from .purse import TIGHT_DAYS
        need = TIGHT_DAYS * pu.living_per_day(char) - self.app.life.her_money(st)["a"]
        amt = int(-(-max(need, 0) // 1000) * 1000)
        return max(LEND_RANGE[0], min(LEND_RANGE[1], amt))

    def available(self, char, st):
        """いま振れるもの (画面の pitch_more). 貸す・返しては, 押せば本当にできるときだけ."""
        cid = char["id"]
        out = list(ASKS)
        if self.app.life.player_state()["money"] >= LEND_RANGE[0] and not self.lent(cid):
            out.append("lend_offer")
        if self.app.bonds.stage(cid) != "known":
            out.append("borrow_ask")
        if self.lent(cid):
            out.append("ask_repay")
        if self.app.moving.can_ask(cid, st):
            out.append("ask_home")
        return out

    def view(self, char, st):
        return [{"id": k, "label": KINDS[k][0], "icon": KINDS[k][1]} for k in self.available(char, st)]

    def said(self, kind):
        return KINDS[kind][2]

    # ------------------------------------------------------------------ 貸し借りの記録
    def add_lent(self, char, amount, t):
        """相手に貸した (lent_out に積む)."""
        if amount <= 0:
            return
        lo = self.app.life.player_state().setdefault("lent_out", {})
        x = lo.get(char["id"])
        if not x:
            x = lo[char["id"]] = {"amount": 0, "t0": t, "asks": []}
        x["amount"] = int(x["amount"]) + int(amount)

    def _repaid(self, char, st, amount, t, note):
        """相手が返した: 所持金を動かし, 記録を減らす. 返した額を返す."""
        L = self.app.life
        ps = L.player_state()
        lo = ps.get("lent_out") or {}
        x = lo.get(char["id"])
        if not x:
            return 0
        amount = int(min(amount, x["amount"], max(L.her_money(st)["a"], 0)))
        if amount <= 0:
            return 0
        L.her_money(st)["a"] -= amount
        ps["money"] += amount
        L.ledger(t, amount, "income", "%sが%s" % (char.get("name", ""), note))
        x["amount"] -= amount
        if x["amount"] <= 0:
            lo.pop(char["id"], None)
        L.money_note(t, "%sが%s円返してくれた（%s）" % (char.get("name", ""), format(amount, ","),
                                                  "残り %s円" % format(x["amount"], ",") if x["amount"] > 0 else "全部"))
        L.save_player()
        return amount

    def daily(self, char, st, t):
        """日締め: 苦しくなくなった相手は, 律儀さしだいで自分から返す (貸して 3 日あとから. 全部 / 半分)."""
        x = (self.app.life.player_state().get("lent_out") or {}).get(char["id"])
        if not x or t - float(x.get("t0", t)) < SELF_REPAY_AFTER:
            return None
        app = self.app
        pu = app.purse
        from .purse import TIGHT_DAYS
        room = app.life.her_money(st)["a"] - TIGHT_DAYS * pu.living_per_day(char)
        if room < min(x["amount"], 1000):
            return None
        p = st["params"]
        f = 0.25 + (float(app.traits(char).get("repay", 1.0)) - 1.0) * 0.4 + (p.get("trust", 50) - 50) / 200.0     # 律儀さ (caution とは別の軸)
        if random.random() >= max(0.05, min(0.8, f)):
            return None
        amt = x["amount"] if room >= x["amount"] else int(room // 1000 * 1000)
        got = self._repaid(char, st, amt, t, "返してくれた")
        if not got:
            return None
        text = self.line(char, "repay.self")
        d = app.apply_effects(st, app.trait_effects(char, {"mood": 1}))
        if app.bonds.together(char["id"], t):
            app.note_entry(char, st, t, "_repay_her", "借りたお金を返してくれた", "💴", text + "\n（%s円を返してくれた）" % format(got, ","), d)
        else:
            app.chat.add(char["id"], "her", "📱『%s』" % text, kind="repay_self", t=t)
            app.chat.add(char["id"], "sys", "💴 %s円が振り込まれた" % format(got, ","), kind="repay", t=t + 0.001)
            app.picked_up_phone(char, st, t)
        app.trace.add("money", "相手が自分から返した", char["id"], t, amount=got)
        return got

    # ------------------------------------------------------------------ 判定
    def _nosy(self, char, st, kind, now):
        """聞きすぎ・踏み込みすぎ. (鍵, 効き目) か None. 効きの倍率は st["ask_log"] の数から."""
        if kind not in ASKS:
            return None
        log = [x for x in st.get("ask_log") or [] if now - x < NOSY_SPAN]
        st["ask_log"] = (log + [now])[-8:]
        if len(log) >= 2:
            return "ask.much", {"mood": -3, "trust": -1}
        p = st["params"]
        if kind in ("ask_money", "ask_family") and self.app.bonds.stage(char["id"]) in ("known", "contact") \
                and p.get("affection", 0) < SHALLOW_AFF and random.random() < 0.6:
            return "ask.shallow", {"mood": -2, "trust": -1}
        return None

    def judge(self, char, st, kind, now):
        """(セリフの鍵, 効き目, 置き換え). 知っていること・お金の記録はここで動く."""
        app, L = self.app, self.app.life
        cid = char["id"]
        p = st["params"]
        ex = {}
        nz = self._nosy(char, st, kind, now)
        if nz:
            return nz[0], nz[1], ex
        tired = len([x for x in st.get("ask_log") or [] if now - x < NOSY_SPAN]) >= 2     # 2 回目: 効きが半分
        k = 0.5 if tired else 1.0
        if kind == "ask_money":
            tight = app.purse.tight(char, st)
            if tight:
                app.purse.surface(char, st, now)                  # 今日の打ち明け方 (言う / 濁す / 言わない) を決める
                how = (L.her_money(st).get("hint") or {}).get("how", "none")
                r = next((x for x in L.reasons(st, now) if x.get("ev") in ("purse_tight", "money_tight") and not x.get("resolved")), None)
                if how == "plain" and r:
                    if not r["told"]:
                        L.mark_told(r)
                        app.manners.favor(st, "told", now)
                    ex["tell"] = r["tell"].rstrip("。")
                    return "ask.money_plain", {"trust": 1.5 * k, "loneliness": -2 * k}, ex
                if how == "vague":
                    return "ask.money_vague", {}, ex
            return "ask.money_fine", {"trust": 0.5 * k}, ex
        if kind == "ask_work":
            tid = (char.get("life") or {}).get("type")
            job = JOB_WORD.get(tid) or (LIFE_TYPES.get(tid) or {}).get("label") or "いろいろ"
            st["job_known"] = {"text": job, "t": now}           # 知っている仕事 (known の 30 件とは別に. 変われば聞き直せる)
            ex["job"] = job
            return "ask.work", {"trust": 1 * k, "loneliness": -2 * k}, ex
        if kind == "ask_like":
            from .topics import TAGS
            have = {(x.get("kind"), x.get("text")) for x in st.get("known") or []}
            likes = [g for g, v in sorted(app.topics.tastes(char, st).items()) if v >= 0.3 and g in TAGS]
            new = [g for g in likes if ("like", TAGS[g]) not in have]
            if new:
                g = random.choice(new)
                app.bonds.learn(st, "like", TAGS[g], now)
                ex["genre"] = TAGS[g]
                return "ask.like", {"mood": 1 * k, "affection": 0.5 * k}, ex
            if likes:                                             # もう知っている: 意見として (hima の言い方)
                ex["genre"] = TAGS[random.choice(likes)]
                return "hima.opinion_like", {"mood": 0.5 * k}, ex
            return "ask.like_none", {}, ex
        if kind == "ask_family":
            from .circle import HIDE_KINDS
            ci = app.circle
            r = ci.rec(char, st)
            kn = r.get("known") or {}
            fam = [x for x in r.get("people") or [] if x["kind"] == "family" and x["kind"] not in HIDE_KINDS]
            new = [x for x in fam if x["pid"] not in kn]
            if new:
                x = random.choice(new)
                ci.learn(char, st, x["pid"], "asked", now)
                ex["who"] = ci.who_label(char, st, x["pid"])
                return "ask.family", {"trust": 1.5 * k}, ex
            return "ask.family_none", {}, ex
        if kind == "ask_home":
            return self.app.moving.asked(char, st, now)
        if kind == "lend_offer":
            if self.lent(cid):
                raise ValueError("まだ貸したお金が返ってきていません")
            if not app.purse.tight(char, st):
                return "lend.fine", {"mood": 1}, ex
            amt = self.lend_amount(char, st)
            ps = L.player_state()
            if ps["money"] < amt:
                raise ValueError("お金が足りません（手元 %s円）" % format(ps["money"], ","))
            feel = app.bonds.gift_feel(char, st, now, money=True) + 10      # 借りるのは, もらうより受けやすい
            if feel < 45:
                return "lend.refuse", {"trust": 0.5}, ex
            ps["money"] -= amt
            L.her_money(st)["a"] += amt
            L.ledger(now, -amt, "social", "%sに貸した" % char.get("name", ""))
            self.add_lent(char, amt, now)
            L.save_player()
            for r in L.reasons(st, now):
                if r.get("ev") in ("purse_tight", "money_tight"):
                    r["resolved"] = True
            ex["amount"] = format(amt, ",")
            app.trace.add("money", "会話で貸した", cid, now, amount=amt, feel=round(feel, 1))
            return "lend.take", {"mood": 4, "stress": -6, "trust": 1}, ex
        if kind == "borrow_ask":
            if app.bonds.stage(cid) == "known":
                raise ValueError("まだ連絡先も知らない相手です")
            if L.her_money(st)["a"] < BORROW + 3000:
                return "borrow.cant", {}, ex
            ch = L.lend_chance(char, st, BORROW, now)
            app.trace.add("money", "会話で借りようとした", cid, now, chance=round(ch, 2))
            if random.random() >= ch:
                L.add_reason(st, "player", "bad", "%sにお金を貸してと頼まれて、断った" % app.pronouns(char)[2], now, told=True,
                             delta=-1, action="_borrow")
                return "borrow.no", {"mood": -1, "affection": -0.5}, ex
            recent = sum(1 for x in st.get("lent") or [] if now - x["t"] < 30 * 86400)
            L.lend_you(char, st, BORROW, now, "会話で")
            ex["amount"] = format(BORROW, ",")
            return "borrow.yes", {"trust": -(1.5 + 1.5 * recent), "mood": -1 - recent}, ex
        if kind == "ask_repay":
            x = (L.player_state().get("lent_out") or {}).get(cid)
            if not x:
                raise ValueError("貸しているお金はありません")
            asks = [a for a in x.get("asks") or [] if now - a < REPAY_ASK_SPAN]
            x["asks"] = (asks + [now])[-5:]
            L.save_player()
            if asks:
                return "repay.much", {"mood": -3, "affection": -1}, ex
            from .purse import TIGHT_DAYS
            room = L.her_money(st)["a"] - 0.5 * TIGHT_DAYS * app.purse.living_per_day(char)
            if room >= x["amount"]:
                got = self._repaid(char, st, x["amount"], now, "返してくれた")
                ex["amount"] = format(got, ",")
                return "repay.ok", {"mood": -0.5}, ex
            return "repay.wait", {"mood": -1.5, "stress": 2}, ex
        raise ValueError("会話の中では振れません: %s" % kind)

    # ------------------------------------------------------------------ 言う
    def say(self, kind, cid=None, voice=False, now=None):
        """会って言う (voice=False. 記録を作る) / 電話で言う (voice=True. 記録は作らず, 文と効き目だけ).
        どちらも {"entry": {"text", "deltas", ...}} を返す (face_pitch / 電話の pitch_end が読む)."""
        app = self.app
        if kind not in KINDS:
            raise ValueError("会話の中では振れません: %s" % kind)
        char = app.char(cid)
        cid = char["id"]
        st = app.state(cid)
        if not voice and not app.bonds.together(cid):
            raise ValueError("そばにいません")
        now = now or time.time()
        with app.lock:
            if kind not in self.available(char, st) and kind not in ("lend_offer", "ask_repay"):
                raise ValueError("いまは言えません")
            key, eff, extra = self.judge(char, st, kind, now)
            eff, _ = app.bonds.realize(char, st, eff, "_ask_" + kind, now)
            deltas = app.apply_effects(st, app.trait_effects(char, eff))
            text = self.line(char, key, extra) if key in LINES else self.app.moving.line(char, key, extra) if key.startswith("moving.")                 else self._other_line(char, key, extra)
            note = ""
            if key == "lend.take":
                note = "\n（%s円を貸した）" % extra["amount"]
            elif key == "borrow.yes":
                note = "\n（%s円を借りた）" % extra["amount"]
            elif key == "repay.ok":
                note = "\n（%s円を返してもらった）" % extra["amount"]
            if voice:
                e = {"text": text + note, "deltas": deltas, "key": key}
            else:
                e = app.note_entry(char, st, now, "_ask", KINDS[kind][0], KINDS[kind][1], "（%s）\n%s%s" % (KINDS[kind][2], text, note), deltas)
                e["ask"] = key
            app.save_state(cid)
        app.trace.add("talk", "聞く・お金の話: %s" % kind, cid, now, key=key, voice=voice)
        return {"entry": e, "job": None, "llm_error": None, "key": key}

    def _other_line(self, char, key, extra):
        """ほかの所のセリフ (好きなものを, もう知っている: hima の意見)."""
        from .hima import OPINION
        t = self.app.persona_text(char, key) or OPINION["like"]
        return t.replace("{genre}", extra.get("genre", "")).replace("{fp}", self.app.pronouns(char)[0])
