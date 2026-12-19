"""メッセージの受け止め方 (現実的に, めんどくさく): 謝罪・お礼・あいさつ・スタンプと, 「今いい？」などの短い連絡.

- 謝罪: 許し方に幅がある. すぐ許す (quick) / 半分だけ (half: 理由は消さず弱める) / 「謝るなら態度で」(deeds: 理由は残る.
  連絡しすぎなら, しばらく連絡を控えると消える) / 受け付けない (refuse). 決め手は 性格 (traits.grudge 根に持つ↔さっぱり.
  控えめ)・怒りの大きさ (理由の delta)・同じ失敗の何度目か・謝るまでの間 (日が経つと「今さら？」= late)・その日の機嫌・揺らぎ.
  数時間のうちに続けて謝ると「もういいって」(enough), さらに続くと苛立たれる (irritated). 謝ったばかりなのに同じことをすると強く響く.
  メッセージの謝罪 (chat.apology_*) も, その場で謝る (コマンド apologize. 反応の条件 apology=...) も同じ判定.
- お礼: 最近 (1 日) 相手が何かしてくれた (favors: 会った・お金を貸した・相談にのった・自撮りを送った・おごった・看病した・
  電話に出た・誕生日を教えた・誘いや約束を受けた・祝ってくれた・片付けてくれた) なら効く.
  心当たりがなければ「え、何が？」, 同じことに何度も言うと「何回言うの」で効き目も薄い.
  謝ったあと (1 日のうち) のお礼は, 謝罪の結果しだい: 許してもらえた (quick・受け入れた late) → 心当たり (小さく効く) /
  半分だけ (half) → 効くことも「……まだ許したわけじゃないけど」(thanks_not_yet) のことも / 態度で・受け付けない・また同じこと
  (deeds・refuse・broken) → 「許してないけど」(thanks_unforgiven). 記録は apology_last (この扱いより前の謝罪の記録にも効く).
- あいさつ: 時間外 (昼のおはよう・朝のおやすみ) は戸惑われる / からかわれる. 同じ朝・同じ夜の 2 回目は「さっきも言ったよね」.
  毎朝 (毎晩) 送っていると当たり前になり, 急に途切れると性格によっては気にする (機嫌の理由に残る. settle).
- スタンプ: 相手からのメッセージにスタンプだけで返すと, 性格によっては「スタンプだけ？」. 続けて送ると嫌がられる.
- 今いい？ (may_call) / お疲れさま (otsukare) / 大丈夫？ (you_ok) / 今何してる？ (what_doing) / 返事まだ？ (nudge).
どれも確定的にはしない (効き目は bonds.realize を通る).
"""
import random
from datetime import datetime, timedelta

from . import knowsched as ks
from . import msgpick
from . import regard as regard_mod
from . import season as season_mod

COUNTED_APOLOGY = ("quick", "late", "enough", "irritated")
APOLOGY_SPAN = 4 * 3600          # この間に続けて謝ると「もういいって」
LATE_AFTER = 12 * 3600           # これより前のことを謝ると「今さら？」
FAULT_DAYS = 4                   # 謝る対象として見る, あなたのせいの理由の古さ
REPEAT_DAYS = 14                 # 「同じ失敗の何度目か」に数える古さ
FAVOR_SPAN = 24 * 3600           # お礼が効く「最近」
DEEDS_QUIET = 8 * 3600           # 「態度で」: 連絡しすぎなら, これだけ連絡を控えると消える
SINGLE_SPAN = 14 * 86400         # 「付き合ってる人いるの？」の聞きすぎを数える長さ
GREET_OK = {"greet_morning": lambda h: 4 <= h < 12, "greet_night": lambda h: h >= 18 or h < 4}
GREET_ODD = {"greet_morning": lambda h: 13 <= h < 18 or h >= 21, "greet_night": lambda h: 5 <= h < 17}
STALE_GREET = 2 * 3600           # あいさつを読むのがこれより遅れたら, まだ同じ朝・同じ夜かを見る (greet_stale)
GREET_WORD = {"greet_morning": "おはよう", "greet_night": "おやすみ"}
# 謝罪の結果ごとの効き目 (メッセージ. その場で謝るのは反応の effects)
THANKS_GRACE = FAVOR_SPAN  # 謝罪の返事のあと, 連絡が多いうちに数えないお礼の間 (お礼が効く「最近」と同じ 1 日)
APOLOGY_EFF = {"quick": {"mood": 4, "trust": 1}, "half": {"mood": 1}, "deeds": {}, "refuse": {"mood": -1},
               "enough": {"mood": -2}, "irritated": {"mood": -4, "stress": 3, "affection": -1}, "confused": {"mood": -1},
               "near": {"mood": 1}, "unminded": {"trust": 0.5}, "wrong": {"mood": -3, "trust": -1}}


def period(kind, dt):
    """あいさつの「その朝・その夜」の目印 (夜は日付をまたいでも同じ夜)."""
    d = dt - timedelta(hours=6) if kind == "greet_night" else dt
    return d.strftime("%Y-%m-%d")


class Manners:
    def __init__(self, app):
        self.app = app

    def grudge(self, char):
        """根に持つ (>1) ↔ さっぱり (<1). 控えめに効かせる."""
        return float(self.app.traits(char).get("grudge", 1.0))

    # ------------------------------------------------------------------ 謝罪
    # メッセージへの返事で嫌がったこと → 機嫌の理由 (あなたのせい). 連絡しすぎ・何度も「今何してる？」などは別に残している
    BAD_REPLY_TELL = {"flirt_cold": "%sに軽々しく甘えられた", "tease_hurt": "%sにからかわれて、傷ついた",
                      "late_night": "%sから夜中に連絡が来た", "stamp_spam": "%sにスタンプばかり続けて送られた",
                      "selfie_pester": "%sに何度も自撮りをせがまれた",
                      # 約束を変えられた・取りやめられた (core/appoint.py の change_reply)
                      "appoint_change_sour": "%sに約束を変えられた", "appoint_change_sour_late": "%sに、間際になって約束を変えられた",
                      "appoint_change_sour_again": "%sに、何度も約束を変えられた", "appoint_cancel_sour": "%sに約束を取りやめられた",
                      "appoint_cancel_sour_late": "%sに、間際になって約束を取りやめられた",
                      "appoint_cancel_sour_again": "%sに、また約束を取りやめられた", "appoint_cancel_hurt": "%sに約束を取りやめられた",
                      "appoint_cancel_favor_sour": "当てにしていたのに、%sに頼みごとを取りやめられた",
                      "appoint_where_much": "向かっているのに、%sに何度も「今どこ？」と聞かれた"}

    def _faults(self, st, now):
        return [r for r in st.get("reasons") or [] if r["kind"] == "player" and r["mood"] == "bad"
                and not r.get("resolved") and now - r["t"] <= FAULT_DAYS * 86400]

    def legacy_pick(self, st, pick, now):
        """以前の形 (項目の id の文字列) で選んでいた謝罪 (更新の前に送って, まだ返事が来ていないメッセージ) を, 出来事の形に."""
        if not isinstance(pick, str):
            return pick
        hit = [x for x in self._faults(st, now) if msgpick.reason_item(x) == pick]
        return {"type": "fault", "rt": hit[0]["t"]} if hit else {"type": "shift", "of": "real"}

    def apology(self, char, st, now, face=False, pick=None):
        """謝った. 結果 {out, r, late} を決める (状態はまだ変えない. apply_apology で反映).
        out: quick / half / deeds / refuse / late / enough / irritated / none (謝ることが見当たらない).
        pick: 謝る理由を, 記憶の問いから選んだ出来事 (core/memquiz.py の entry). そのときは選んだものの種類で決まる:
          相手が気にしていること (fault) → これまでどおりの許し方 / それの細部違い (shift of fault) → near (「それじゃなくて」少し効く) /
          その相手に本当にしたが, 気にしていないこと (real) → unminded (「気にしてない」) / 他の人とのこと (other) → wrong
          (「それ、私じゃないよね」. 重く, 嫉妬しやすい性格ほど) / なかったこと (shift) → none (気にしていることがあれば, ずれていて下がる: miss).
          4 時間のうちに外すのが 3 回目なら, 何であれ苛立たれる (irritated)."""
        prev = [t for t in st.get("apologies") or [] if now - t < APOLOGY_SPAN]
        fs = self._faults(st, now)
        if pick is not None and not prev:
            pick = self.legacy_pick(st, pick, now)
            typ = pick.get("type")
            hit = [x for x in fs if typ == "fault" and abs(x["t"] - pick.get("rt", -1)) < 1]
            if not hit:
                tries = [t for t in st.get("apology_tries") or [] if now - t < APOLOGY_SPAN]
                blind = [x for x in fs if msgpick.reason_item(x) is None]        # 以前のセーブの, 印の無い理由 (当てようがない)
                if len(tries) >= 2:
                    out = "irritated"
                elif typ == "other":
                    out = "wrong"
                elif blind and typ != "other":
                    out = "near"
                elif typ == "shift" and pick.get("of") == "fault" or typ == "fault":
                    out = "near"
                elif typ == "real":
                    out = "unminded"
                else:
                    out = "none"
                self.app.trace.add("manners", "謝罪の判定 (理由を選んだ): %s" % out, char.get("id"), now, pick=pick.get("label"),
                                   type=typ, tries=len(tries), faults=[msgpick.reason_item(x) for x in fs])
                if out == "near":
                    nr = [x for x in fs if pick.get("rt") is not None and abs(x["t"] - pick["rt"]) < 1] or blind or fs
                    if nr:
                        return {"out": "near", "r": max(nr, key=lambda x: (abs(x.get("delta", 0)), x["t"])), "picked": True}
                    out = "none"
                return {"out": out, "r": None, "miss": bool(fs), "picked": True}
            fs = hit
        if len(prev) >= 2 or prev or not fs:
            out = "irritated" if len(prev) >= 2 else "enough" if prev else "none"
            self.app.trace.add("manners", "謝罪の判定: %s" % out, char.get("id"), now, prev=len(prev), faults=len(fs))
            return {"out": out, "r": None}
        # いま効いている理由 (半日のうち) を先に謝る. それが無いときだけ, 前のことを謝る (「今さら？」)
        active = [x for x in fs if now - x["t"] <= LATE_AFTER]
        r = max(active or fs, key=lambda x: (abs(x.get("delta", 0)), x["t"]))
        p = st["params"]
        late = not active
        # 同じ失敗の何度目か: 同じ action の理由 (2 週間のうち). action の無い理由 (以前のセーブ・一度きりのこと) は数えない
        nth = sum(1 for x in st.get("reasons") or [] if x["kind"] == "player" and x["mood"] == "bad" and r.get("action")
                  and x.get("action") == r.get("action") and now - x["t"] <= REPEAT_DAYS * 86400) or 1
        L = self.app.life
        s = 0.75 - abs(r.get("delta", 0)) / 25.0 - 0.15 * max(0, nth - 1) + (p.get("mood", 50) - 50) / 120.0 \
            + (p.get("affection", 50) - 50) / 250.0 + (p.get("trust", 50) - 50) / 300.0 - (self.grudge(char) - 1) * 0.8 \
            + (0.08 * L.skill_soft("talk") if face else 0.0) - (0.1 if r.get("half") else 0.0) + random.gauss(0, 0.15)
        out = "late" if late else "quick" if s >= 0.55 else "half" if s >= 0.3 else "deeds" if s >= 0.1 else "refuse"
        self.app.trace.add("manners", "謝罪の判定: %s" % out, char.get("id"), now, s=s, reason=r.get("tell"), delta=r.get("delta"),
                           nth=nth, late=late, face=face, mood=p.get("mood"), affection=p.get("affection"), trust=p.get("trust"),
                           grudge=self.grudge(char))
        return {"out": out, "r": r, "s": s}

    def apply_apology(self, char, st, v, now):
        """謝罪の結果を反映する (理由を消す・弱める・残す. 謝罪の間隔)."""
        L = self.app.life
        r, out = v.get("r"), v["out"]
        st["apologies"] = [t for t in st.get("apologies") or [] if now - t < 86400]
        if v.get("picked") and out in ("near", "unminded", "none", "wrong"):     # 選んで外した (4 時間のうち 3 回目は苛立たれる)
            st["apology_tries"] = [t for t in st.get("apology_tries") or [] if now - t < APOLOGY_SPAN] + [now]
        elif out in ("quick", "late", "half", "deeds", "refuse"):
            st.pop("apology_tries", None)
        if out in COUNTED_APOLOGY:     # 「もういいって」と言えるのは, 許したあと (何のことかわからない・まだ許していないなら数えない)
            st["apologies"].append(now)
        if out in ("quick", "late"):
            L.resolve(st, "bad", now, kind="player")            # 謝って消えるのは あなたのせいの理由だけ
            if r:
                r["resolved"] = True
        elif out == "half" and r:
            r["delta"] = round(r.get("delta", 0) * 0.5, 1)      # 半分だけ: 理由は残るが弱まる
            r["half"] = True
        elif out == "deeds" and r:
            r["deeds"] = now                                    # 態度で: 理由は残る (連絡しすぎなら, 控えれば消える)
        elif out == "near" and r:
            r["delta"] = round(r.get("delta", 0) * 0.75, 1)     # それもだけど……: 本当のことは残るが, 少し和らぐ
            return
        if r:
            st["apology_last"] = {"t": now, "action": r.get("action"), "out": out, "s": round(v.get("s", 0.0), 3)}

    def again(self, st, action, now):
        """謝ったばかり (1 日以内. 受け入れてもらえた) なのに, また同じこと."""
        al = st.get("apology_last") or {}
        return al.get("action") == action and now - al.get("t", 0) < 86400 and al.get("out") in ("quick", "half", "late", "deeds")

    def thanks_grace(self, st, sent):
        """謝罪の返事が来てから 1 日のうちに送った「ありがとう」1 通目: 連絡が多いうちに数えない
        (許してくれたことへのお礼で「謝ったばかりなのに」まで言われないように. 2 通目からは今までどおり)."""
        al = st.get("apology_last") or {}
        return bool(al.get("t")) and 0 <= sent - al["t"] < THANKS_GRACE and not al.get("grace_used")

    # ------------------------------------------------------------------ お礼
    def favor(self, st, what, now):
        """相手が何かしてくれた (お礼の心当たり). 同じことが続けば一つにまとめる (6 時間).
        もうお礼を言ったものにはまとめない (お礼のあとにまたしてくれたのは, 別にお礼を言えること. 12/06 の報告:
        昼の約束にお礼したあと, 夜の約束がまとめられて「それはもう聞いた」と返っていた)."""
        fs = [f for f in st.get("favors") or [] if now - f["t"] < FAVOR_SPAN * 2]
        last = next((f for f in reversed(fs) if f["what"] == what), None)
        if last and not last["thanked"] and now - last["t"] < 6 * 3600:
            last["t"] = now
        else:
            fs.append({"t": now, "what": what, "thanked": 0})
        st["favors"] = fs[-12:]

    def thanks_pick(self, st, now, pick, char=None):
        """お礼の理由を, 記憶の問いから選んだ (core/memquiz.py の entry. 以前の形の文字列も読む):
        してくれたこと (favor) → 最近でまだお礼していなければ効く / もうお礼した・前のこと → thanks_again /
        許してくれた (forgave) → 謝罪の結果しだい / 細部違い・なかったこと (shift) → thanks_what (「何のお礼？」) /
        他の人がしてくれたこと (other) → thanks_wrong (「それ、私じゃないよね」)."""
        self.last_grp = None
        if isinstance(pick, str):
            pick = {"type": "forgave"} if pick == "forgave" else {"type": "favor", "what": pick}
        typ = pick.get("type")
        al = st.get("apology_last") or {}
        if typ == "other":
            return "thanks_wrong", self.wrong_eff(char, {"mood": -2, "trust": -0.5}, 0.5)
        if typ == "forgave":
            if al and 0 <= now - al.get("t", 0) < FAVOR_SPAN and al.get("out"):
                got = self._thanks_forgave(st, al, char)
                if got:
                    return got
                return "thanks_again", {"mood": 0.5}
            return "thanks_what", {}
        what = pick.get("what") if typ == "favor" else None
        fs = [f for f in st.get("favors") or [] if what and f["what"] == what and now - f["t"] < FAVOR_SPAN * 2]
        self.app.trace.add("manners", "お礼の判定 (理由を選んだ)", (char or {}).get("id"), now, pick=pick.get("label") or what,
                           type=typ, favors=[f["what"] for f in st.get("favors") or []])
        if not fs:
            return "thanks_what", {}
        if pick.get("t") is not None:       # 選んだのが いつのことか分かれば, そのことだけ (同じ種類の別の時のことは別のお礼)
            fs = [f for f in fs if abs(f["t"] - pick["t"]) < 1] or fs
        fresh = [f for f in fs if not f["thanked"] and now - f["t"] < FAVOR_SPAN]
        for f in fs:
            f["thanked"] += 1
        if fresh:
            self.last_grp = msgpick.FAVOR_GRP.get(what)
            return "thanks", {"mood": 3, "trust": 1, "affection": 0.5}
        return "thanks_again", {"mood": 0.5}

    last_grp = None     # いま届いたお礼が, 何へのことか (返事を分けるまとまり. A119). thanks / thanks_pick が決める

    def thanks_grp(self):
        """直前のお礼の判定で届いたお礼のまとまり (msgpick.FAVOR_GRP) を受け取って消す. 届かなかった・許してくれたことなら None."""
        g, self.last_grp = self.last_grp, None
        return g

    @staticmethod
    def apology_grp(v):
        """許してもらえた謝罪が, 何へのことか (msgpick.fault_grp のまとまり). 理由が分からなければ None."""
        r = (v or {}).get("r")
        return msgpick.fault_grp(msgpick.reason_item(r)) if r else None

    def wrong_eff(self, char, eff, k=1.0):
        """人違い (他の人とのことを謝った・お礼を言った): 嫉妬しやすい性格ほど重い."""
        eff = dict(eff)
        if char:
            j = self.app.bonds.jealousy(char)
            if j > 1:
                eff["mood"] = round(eff.get("mood", 0) - 3 * (j - 1) * k, 1)
                eff["affection"] = round(eff.get("affection", 0) - (j - 1) * k, 1)
        return eff

    def thanks(self, st, now, char=None):
        """お礼を言った: (場面, 効き目). 謝ったあと (1 日のうち) なら, 謝罪の結果しだい (forgave)."""
        self.last_grp = None
        fs = [f for f in st.get("favors") or [] if now - f["t"] < FAVOR_SPAN]
        al = st.get("apology_last") or {}
        fresh = [f for f in fs if not f["thanked"]]
        # 許してくれたことへのお礼. もう言ったあとで, まだお礼していない心当たりがあれば そちらへのお礼
        if al and 0 <= now - al.get("t", 0) < FAVOR_SPAN and al.get("out") and \
                al["t"] >= max([f["t"] for f in fresh] or [0]) and not (al.get("thanked") and fresh):
            got = self._thanks_forgave(st, al, char)
            if got:
                return got
        self.app.trace.add("manners", "お礼の判定", (char or {}).get("id"), now, favors=[f["what"] for f in fs], fresh=len(fresh),
                           apology_last=al.get("out"))
        if not fs:
            return "thanks_what", {}
        for f in fs:
            f["thanked"] += 1
        if fresh:
            self.last_grp = msgpick.FAVOR_GRP.get(fresh[-1]["what"])     # いちばん新しい心当たりへのお礼として
            return "thanks", {"mood": 3, "trust": 1, "affection": 0.5}
        return "thanks_again", {"mood": 0.5}

    PARAM_LABEL = {"mood": "機嫌", "trust": "信頼", "affection": "好感度"}




    def _thanks_forgave(self, st, al, char):
        """謝ったあとのお礼 (許してくれてありがとう). 謝罪の結果ごと. 扱わない結果 (enough など) なら None."""
        out = al["out"]
        n = int(al.get("thanked", 0))
        al["thanked"] = n + 1
        accepted = out == "quick" or (out == "late" and al.get("s", 0.3) >= 0.3)    # 以前の記録 (s なし) の late は受け入れたもの
        if accepted:
            return ("thanks", {"mood": 1.5, "trust": 0.5}) if not n else ("thanks_again", {"mood": 0.5})
        if out == "half":
            if n:
                return "thanks_again", {}
            g = self.grudge(char) if char else 1.0
            if random.random() < 0.5 - (g - 1) * 1.0:
                return "thanks", {"mood": 1, "trust": 0.5}
            return "thanks_not_yet", {"mood": -1}
        if out in ("deeds", "refuse", "broken"):
            return "thanks_unforgiven", {"mood": -2, "affection": -0.5}
        return None

    def greet_fits(self, char, kind, dt):
        """時計では変な時刻のあいさつでも, 本人の暮らしには合っているか (夜勤・夜型の人): 「おはよう」は起きて 3 時間のうち,
        「おやすみ」はこれから 3 時間のうちに寝るなら, 変ではない. 基本の予定で見る."""
        app = self.app
        if app._base_scene(char, dt).get("asleep"):
            return False
        step = -1 if kind == "greet_morning" else 1
        return any(app._base_scene(char, dt + timedelta(minutes=step * m)).get("asleep") for m in range(15, 181, 15))

    def greet_stale(self, char, kind, meta, sent, now):
        """あいさつを, ずっとあとで読んだ (寝ていた・手が離せなかった・画面を閉じていた): 送られた時のあいさつのままは返さない.
        None: ふつうに返す / "morning": 夜の「おやすみ」を朝に読んだ (「おはよう」で返す) / "skip": 返さない (既読だけ).
        時間外に送ったあいさつ (meta.greet == "odd") は, 戸惑いの返事がそのまま届く."""
        if kind not in GREET_OK or (meta or {}).get("greet") == "odd" or not sent or now - sent < STALE_GREET:
            return None
        dt, ds = datetime.fromtimestamp(now), datetime.fromtimestamp(sent)
        if period(kind, dt) == period(kind, ds) and (GREET_OK[kind](dt.hour) or self.greet_fits(char, kind, dt)):
            return None                     # まだ同じ朝・同じ夜 (夜勤・夜型の人は, 本人の暮らしで見る)
        if kind == "greet_night" and GREET_OK["greet_morning"](dt.hour) and now - sent < 18 * 3600:
            return "morning"
        return "skip"

    # ------------------------------------------------------------------ 送ったとき (時刻・続け方の記録)
    def on_send(self, char, st, kind, now, to=None):
        """送った時点のこと (返信を決めるときに使う). pend["meta"] に入れる."""
        app = self.app
        dt = datetime.fromtimestamp(now)
        meta = {}
        if kind in GREET_OK:
            g = st.setdefault("greets", {})
            key = period(kind, dt)
            if GREET_ODD[kind](dt.hour) and not self.greet_fits(char, kind, dt):
                meta["greet"] = "odd"
            elif g.get(kind) == key:
                meta["greet"] = "again"
            if GREET_OK[kind](dt.hour):
                g[kind] = key
                days = st.setdefault("greet_days", {}).setdefault(kind, [])
                if key not in days:
                    days.append(key)
                    del days[:-14]
        if kind == "stamp":
            # 相手のメッセージへの返事か (以前は, 送ったスタンプをトークに足したあとで最後の発言を見ていたので,
            # 相手から来た働きかけへの返事のときしか「スタンプだけ？」にならなかった. 送る前に見た「何に返したか」で)
            meta["answering"] = bool(st.get("approach")) or bool(to and now - float(to.get("t", 0)) < 6 * 3600)
            if to:
                meta["to_tone"] = to.get("tone")           # 何にスタンプで返したか (大事な話にスタンプだけだと, 軽く流された)
            sts = [t for t in st.get("stamps") or [] if now - t < 3600]
            meta["stamps"] = len(sts)
            st["stamps"] = sts + [now]
        if kind == "what_doing":
            ws = [t for t in st.get("whatdo") or [] if now - t < 12 * 3600]
            meta["asked"] = len(ws)
            st["whatdo"] = ws + [now]
        if kind == "who_with":                  # 誰といたの？ (電話の「誰といるの？」と同じ数え方. core/phonetalk.py)
            meta["asked"] = app.phonetalk.ask_count(st, now)
            meta["sent"] = now
        if kind == "ask_single":                # 付き合ってる人いるの？ (2 週間のうちに何度も聞くと嫌がられる)
            asks = [t for t in st.get("single_ask") or [] if now - t < SINGLE_SPAN]
            meta["asked"] = len(asks)
            st["single_ask"] = asks + [now]
        return meta

    def nudge_urgent(self, char, st, pend, now):
        """催促が多少は許される急ぎの話か (約束の誘いの返事待ち・約束の直前)."""
        if pend and pend.get("kind") in ("appoint", "appoint_change", "appoint_cancel_me", "late"):
            return True
        return any(x["cid"] == char["id"] and x.get("status") in ("set", "waiting") and 0 <= x["t"] - now < 3 * 3600
                   for x in self.app.appoint.all())

    # ------------------------------------------------------------------ 返信
    def reply(self, char, st, kind, now, ctx, meta):
        """chat.reply から: この種類の返信 (場面, 効き目, 置き換え). 扱わない種類なら None."""
        app, L = self.app, self.app.life
        p = st["params"]
        meta = meta or {}
        if kind == "apology":
            v = self.apology(char, st, now, pick=meta.get("reason"))
            self.apply_apology(char, st, v, now)
            if v["out"] in regard_mod.APOLOGY_OUTS:          # 謝ってくれた (相手の見立て. core/regard.py)
                self.app.regard.sign(char, st, "apology", now)
            out = "confused" if v["out"] == "none" else v["out"]
            if out == "late":
                return "apology_late", ({"mood": 1, "trust": 0.5} if v.get("s", 0) >= 0.3 else {"mood": -1}), {}
            eff = dict(APOLOGY_EFF[out])
            if out == "wrong":                           # 他の人とのことを謝った: 「それ、私じゃないよね」
                eff = self.wrong_eff(char, eff)
            if out == "confused" and v.get("miss"):      # 気にしていることは別にある: ずれていて, 少し下がる
                eff = {"mood": -2}
            g = self.apology_grp(v) if out == "quick" else None       # 許した: 何への謝罪かで返事を分ける (A119)
            return ("apology" if out == "quick" else "apology_" + out), eff, ({"grp": g} if g else {})
        if kind == "thanks":
            key, eff = self.thanks_pick(st, now, meta["reason"], char) if meta.get("reason") else self.thanks(st, now, char)
            g = self.thanks_grp()
            return key, eff, ({"grp": g} if g and key == "thanks" else {})
        if kind in GREET_OK:
            g = meta.get("greet")
            if g == "odd":
                return ("greet_odd_morning" if kind == "greet_morning" else "greet_odd_night"), {"boredom": -2}, {}
            if g == "again":
                return "greet_again", {}, {}
            return None
        if kind == "stamp":
            if meta.get("stamps", 0) >= 2:
                return "stamp_spam", {"mood": -3, "boredom": 2}, {}
            sk = meta.get("stamp")
            if sk == "heart":                    # ハート: 近い仲ならうれしい. 浅い仲だと, なれなれしい
                if app.bonds.stage(char["id"]) in ("visit", "live") or p.get("affection", 0) >= 65:
                    return "stamp_heart", {"heart": 2, "affection": 0.5}, {}
                return "stamp_heart_cold", {"shyness": 3, "affection": -1}, {}
            if sk == "sorry" and any(abs(r.get("delta", 0)) >= 6 for r in self._faults(st, now)):
                return "stamp_sorry_bad", {"mood": -2}, {}          # 本当に怒っているときに, スタンプで済ませる
            if sk == "thanks":                   # お礼のスタンプ: 最近してくれたことがあれば, 軽いお礼
                fresh = [f for f in st.get("favors") or [] if now - f["t"] < FAVOR_SPAN and not f["thanked"]]
                if fresh:
                    fresh[-1]["thanked"] += 1
                    return "stamp_thanks", {"mood": 1.5, "trust": 0.5}, {}
            want = float(app.traits(char).get("approach", 1))       # 話したがりほど「スタンプだけ？」と思う
            # 何に返したか: 沈んだ話・寂しい・問いかけ・聞かせてくれた話 にスタンプだけだと, 軽く流されたと受け取りやすい.
            # うれしい話・用件の連絡・あいさつ・切り上げ には, スタンプで十分
            heavy = {"down": 0.35, "lonely": 0.35, "upset": 0.3, "question": 0.3, "where": 0.45, "news": 0.2, "advice": 0.15}
            light = ("happy", "notice", "greet", "close")
            tone = meta.get("to_tone")
            base = 0.2 + 0.3 * (want - 0.5)
            base = base * 0.3 if tone in light else base + heavy[tone] if tone in heavy else base * 0.6
            if meta.get("answering") and random.random() < min(0.85, base):
                return "stamp_only", {"mood": -2, "loneliness": 2}, {}
            return None
        if kind == "may_call":
            busy = ctx.get("busy") or p.get("stress", 0) > 70 or random.random() < 0.15 + max(0.0, 40 - p.get("mood", 50)) / 100.0
            if busy:
                st.pop("call_ok_until", None)
                st["call_later_until"] = now + 30 * 60        # 「あとで」と言ったばかり: すぐかかってきたら, そう言う
                return "may_call_later", {}, {}
            st.pop("call_later_until", None)
            st["call_ok_until"] = now + 30 * 60
            return "may_call_ok", {"mood": 1}, {}
        if kind == "otsukare":
            if self.just_finished(char, st, now):
                return "otsukare", {"mood": 3, "stress": -4, "loneliness": -3, "trust": 1}, {}
            return "otsukare_odd", {}, {}
        if kind == "you_ok":
            # 沈んだ話・寂しい と言われたあとの「大丈夫？」は, 流れとして通じる (気づいてくれた)
            if self.knows_down(st, now) or (meta.get("to") or {}).get("tone") in ("down", "lonely"):
                c = L.skill_soft("care")
                return "you_ok", {"mood": 2 + 4 * c, "trust": 1 + c, "loneliness": -4, "stress": -2 - 3 * c}, {}
            return "you_ok_what", {"mood": -0.5}, {}
        if kind == "take_care":       # 暑さ・寒さを気づかう (S59): 極端な日なら届く. ふつうの日は的外れ. 同じ日の 2 通目は流される
            sent = ctx.get("_sent") or now
            day = datetime.fromtimestamp(sent).strftime("%Y-%m-%d")
            if st.get("take_care_day") == day:
                return "take_care_again", {}, {}
            k = season_mod.day_feel(datetime.fromtimestamp(sent).date())
            if not k:
                return "take_care_odd", {}, {}
            st["take_care_day"] = day
            sn = season_mod.sense(app, char)["cold" if k == "cold" else "heat"]      # 暑がり・寒がりほど, うれしい
            self.app.regard.sign(char, st, "care_msg", now)
            return "take_care", {"mood": 2 * sn, "trust": 0.5, "loneliness": -2}, {}
        if kind == "what_doing":
            if meta.get("asked", 0) >= 2:
                L.add_reason(st, "player", "bad", "%sに何度も「今何してる？」と聞かれた" % app.pronouns(char)[2], now, told=True,
                             delta=-2.0, action="_what_doing")
                app.bind.note_ask(char, st, now)                 # 縛りの記録 (core/bind.py. A77)
                return "what_doing_much", {"mood": -3, "trust": -1, "affection": -1}, {}
            dt = datetime.fromtimestamp(now)
            sc = app.scene_at(char, st, dt)
            e = next((x for x in ks.notable(char) if x.get("label") == sc.get("label")), None)
            if e and random.random() < 0.6:
                app.knowsched.learn(char["id"], e, "message", now)
            return "what_doing", {"loneliness": -3, "boredom": -2}, {"doing": sc.get("label") or "のんびり"}
        if kind == "who_with":
            if meta.get("asked", 0) >= 2:
                L.add_reason(st, "player", "bad", "%sに何度も、誰といたのか聞かれた" % app.pronouns(char)[2], now, told=True,
                             delta=-2.0, action="_what_doing")
                app.bind.note_ask(char, st, now)                 # 縛りの記録 (core/bind.py. A77)
                return "what_doing_much", {"mood": -3, "trust": -1, "affection": -1}, {}
            x = app.phonetalk.with_recent(char, st, meta.get("sent") or now)
            if not x or not x.get("who"):
                return "who_with_none", {}, {}
            mode = app.phonetalk.answer_mode(char, st, x)
            if mode == "honest":
                app.phonetalk.told_who(char, st, x, "message", now)
                return "who_with", {"loneliness": -1}, {"who": app.phonetalk.who_label(x, char, st), "where": x.get("label") or ""}
            return "who_with_vague", {"mood": -0.5}, {}
        if kind == "ask_single":
            return self.ask_single(char, st, now, meta)
        if kind == "nudge":         # 返事を待たせていない (もう返した・何も来ていない) のに催促
            return "nudge_huh", {"mood": -2, "trust": -0.5}, {}
        return None

    def single_odds(self, char, st):
        """「付き合ってる人いるの？」の答え方の割合 (bad 気分を害する, vague はぐらかす. 残りが正直).
        仲 (段階・好感度)・機嫌と, あなたの会話・気配りのスキルで. 回数で必ず答えてくれるようにはしない."""
        app, L = self.app, self.app.life
        p = st["params"]
        stage = app.bonds.stage(char["id"])
        bad = {"contact": 0.3, "visit": 0.12, "live": 0.03}.get(stage, 0.3) \
            - 0.12 * L.skill_soft("talk") - 0.08 * L.skill_soft("care") \
            + (0.15 if p.get("affection", 50) < 35 else 0.0) + (0.1 if p.get("mood", 50) < 35 else 0.0)
        vague = 0.25 + 0.05 * max(0.0, float(app.traits(char).get("modesty", 0)) - 2) \
            - (0.12 if app.phonetalk.close_rel(char, st) else 0.0)
        return max(0.02, min(0.6, bad)), max(0.05, min(0.6, vague))

    def ask_single(self, char, st, now, meta):
        """付き合ってる人いるの？: 正直に (いない) / はぐらかす / 聞き方・仲で気分を害する / 何度も聞かれて嫌がる.
        付き合っている人 (st["circle"]["partner"]. core/circle.py 段 4) がいれば, その答え (circle.single): 正直に言う (yes) /
        隠している付き合いなら「いない」とうそをつく (no) か はぐらかす (vague)."""
        L = self.app.life
        if meta.get("asked", 0) >= 1:
            L.add_reason(st, "player", "bad", "%sに何度も、付き合っている人がいるのか聞かれた" % self.app.pronouns(char)[2], now,
                         told=True, delta=-2.0, action="_what_doing")
            return "ask_single_much", {"mood": -3, "trust": -1}, {}
        bad, vague = self.single_odds(char, st)
        r = random.random()
        has = self.app.circle.single(char, st) if r >= bad else None
        if has == "yes":
            return "ask_single_yes", {}, {}
        if has:
            return "ask_single_" + has, {"shyness": 2} if has == "no" else {"shyness": 1}, {}
        if r < bad:
            L.add_reason(st, "player", "bad", "%sに、付き合っている人がいるのか不躾に聞かれた" % self.app.pronouns(char)[2], now,
                         told=False, delta=-2.0, action="_what_doing")
            return "ask_single_bad", {"mood": -3, "trust": -1}, {}
        if r < bad + vague:
            return "ask_single_vague", {"shyness": 2}, {}
        return "ask_single_no", {"shyness": 2}, {}

    def ask_single_ok(self, cid):
        """「恋人がいるか聞く」を出せるか (F43): あなたと付き合っている相手 (同居・婚約も付き合っている印を持つ. core/love.py) には出さない.
        会って (defaults/actions.json の when の lover=false. 同じ印 love.lover)・会話の中 (会っての可否を見る)・
        スマホ (core/chat.py)・電話 (core/phonetalk.py) は, どれもこれを通す."""
        return not self.app.love.lover(cid)

    def ask_single_face(self, char, st, now):
        """会って「付き合ってる人いるの？」(コマンド ask_single. 反応の条件 single): メッセージと同じ数え方・同じ判定.
        no / vague / bad / much を返す (効き目は反応の側)."""
        meta = self.on_send(char, st, "ask_single", now)
        return self.ask_single(char, st, now, meta)[0][len("ask_single_"):]

    def nudge_effect(self, char, st, pend, now):
        """返事を待っている間に「返事まだ？」と送った: 返信の前に一言 (場面, 効き目)."""
        if pend.get("nudge") == "ok":
            return "nudge_ok", {}
        self.app.life.add_reason(st, "player", "bad", "%sに返事を急かされた" % self.app.pronouns(char)[2], now, told=True,
                                 delta=-2.5, action="_nudge")
        return "nudge_bad", {"mood": -4, "affection": -1, "stress": 2}

    # ------------------------------------------------------------------ 知っていること
    def just_finished(self, char, st, now):
        """あなたが知っている予定 (knowsched) で, 相手の仕事・用事が少し前 (3 時間以内) に終わったか."""
        from .engine import day_match
        dt = datetime.fromtimestamp(now)
        mins = dt.hour * 60 + dt.minute
        known = self.app.knowsched.known_keys(st)
        return any(ks.key_of(e) in known and day_match(e.get("days"), dt) and 0 <= mins - ks._hm(e.get("to")) <= 180
                   for e in ks.notable(char))

    def saw_down(self, st, now):
        """相手の体調が悪い・落ち込んでいるのを, あなたが見聞きした (会った・やりとりした)."""
        p = st["params"]
        if p.get("health", 90) < 50 or p.get("mood", 50) < 35:
            st["seen_down"] = now

    def knows_down(self, st, now):
        p = st["params"]
        L = self.app.life
        told = any(r["kind"] == "event" and r["mood"] == "bad" and r["told"] for r in L.reasons(st, now))
        seen = now - st.get("seen_down", 0) < 36 * 3600 and (p.get("health", 90) < 60 or p.get("mood", 50) < 45)
        return told or seen

    # ------------------------------------------------------------------ ときどき (life.step から)
    def settle(self, char, st, now):
        """「態度で」の理由が, 連絡を控えたことで消える. あいさつの習慣が途切れたのを気にする."""
        app, L = self.app, self.app.life
        for r in self._faults(st, now):
            if r.get("deeds") and r.get("action") == "_too_often" and now - r["deeds"] >= DEEDS_QUIET \
                    and not any(app.bonds.contact_t(x) > r["deeds"] for x in st.get("contacts") or []):
                r["resolved"] = True
        dt = datetime.fromtimestamp(now)
        for kind in GREET_OK:
            if kind == "greet_morning":
                if dt.hour < 12:
                    continue
                key = period(kind, dt)
            else:
                if not 6 <= dt.hour < 18:
                    continue
                key = (dt - timedelta(days=1)).strftime("%Y-%m-%d")
            noted = st.setdefault("greet_miss", {})
            days = (st.get("greet_days") or {}).get(kind) or []
            if noted.get(kind) == key or key in days:
                continue
            noted[kind] = key
            d0 = datetime.strptime(key, "%Y-%m-%d")
            before = {(d0 - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(1, 8)}
            if len(before & set(days)) < 5:
                continue                            # まだ習慣になっていない
            tr = app.traits(char)
            p = st["params"]
            chance = 0.2 + 0.25 * (float(tr.get("approach", 1)) - 1) + 0.3 * (float(tr.get("absence", 1)) - 1) \
                + (p.get("affection", 50) - 50) / 150.0
            if random.random() < max(0.05, min(0.8, chance)):
                L.add_reason(st, "player", "bad", "今日は%sから「%s」がなかった" % (app.pronouns(char)[2], GREET_WORD[kind]), now,
                             told=True, delta=-1.5, action="_greet_miss")
