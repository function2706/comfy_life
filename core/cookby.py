"""ご飯を作ってもらう (S72 = A54 段 2): 相手があなたに作ってくれる. 頼む / 相手から申し出る / 同居の分担 (夕飯).

- 相手の料理の腕 (skill): 初期値はキャラ id・性格 (世話焼き carer・きれい好き neat)・年齢から毎回同じに決まり (セーブに持たない.
  taste.prefs と同じ考え方), 個体差が大きい (料理が苦手な世話焼きもいる). 作った回数 (st["cook_n"]) で少しずつ伸びる (頭打ち).
  以前のセーブ: 回数 0 から (過去に作ったことは無いので数えない).
- 作れる所: 同居して家にいる・あなたの家に来ている (食材はあなたの持ち物から二人ぶん) / 相手の家 (相手持ち. あなたの食材は減らない).
- 頼む (お世話「ご飯を作ってもらう」): 受けるかは献身度・世話焼き・機嫌・体力・好意・間柄・腕前しだい. 断られることもある.
  相手から「何か作ろうか？」(働きかけ offer_cook): あなたがお腹をすかせているとき. 応じれば作る (言い出したのは相手).
- 献立は相手が選ぶ (好み taste.prefs と腕に合うもの. 最近作ったものは避ける). 料理中は相手の場面が「料理中」(busy).
  override は使わない (相手の家・来客の場面を壊さない). あなたは自由に動ける.
- 出来上がり: 出来ばえは自炊と同じ式 (body.quality) を相手の腕で. あなたの食事の記録・お腹・栄養に入る (あなたの好みは作らない:
  プレイヤーの心理の値は作らない). 相手も食べ, 自分の出来ばえに機嫌が少し動く. 献身度の帳簿に「相手が尽くした」,
  お礼の心当たりに「ご飯を作ってくれた」. 途中であなたがいなくなったら, 相手は一人で食べ, 機嫌を少し落とす (食材は戻らない).
- 同居の分担 (core/chores.py の「夕飯」. st["cook_share"] = me / her / either (各自)):
  her: 毎日夕方に相手が作る (やるかは献身度・機嫌・疲れ・さぼり癖. 作らない日はそう言う). 閉じていた間は, 行動パターンの自炊の
  代わりに (routine). me: あなたが作る約束. 夜になっても作ってもらえていなければ気にする (fed_day).
"""
import math
import random
import time
from datetime import datetime

from . import body as body_mod
from . import taste as taste_mod

GROW = 15.0                 # 作った回数で伸びる腕前の上限
GROW_N = 25.0               # 伸び方 (回数. 1 − e^(−n/これ))
NIBBLE = 0.2               # 同居相手が, あなたの留守の食事どきに作り置きを食べる見込み (S77. 遠慮がちなほど下がる)
NIBBLE_TELL = 0.6          # 食べたことを, あとで一緒になったときに言う見込み
NIBBLE_FORGET = 3 * 86400  # これより前のことは, もう言わない
LATE = 3 * 3600             # 分担の夕飯の時刻から, これより遅れて気づいた (閉じていた) ら, その日は何もしない (閉じていた間は routine で)
DINNER = (18.0, 19.5)       # 相手の担当: 夕飯を作り始める時刻 (時)
CHECK = (20.5, 21.5)        # あなたの担当: 夕飯がまだかを気にする時刻 (時)
ROUTINE_H = (17, 21)        # 閉じていた間の行動パターンの食事: この時間なら, 相手の担当の夕飯になる
ASK_AGAIN = 3 * 3600        # 断られたあと, 続けて頼むと受けにくい
SHARE_WHO = {"me": "あなた", "her": "相手", "either": "各自"}

LINES = {
    "cookby.yes": "いいですよ。何にしようかな……少し待っててくださいね。",
    "cookby.no": "ごめんなさい、いまはちょっと作る元気がなくて……。",
    "cookby.nofood": "作ろうと思ったんですけど、材料があまりないみたいです。",
    "cookby.duty": "そろそろご飯にしますね。今日は{dish}にします。",
    "cookby.duty_skip": "ごめんなさい、今日はご飯を作る気力がなくて……。何か買ってきてもらってもいいですか？",
    "cookby.done_good": "できましたよ。{dish}です。今日はうまくできたと思います。",
    "cookby.done_ok": "できました。{dish}です。どうぞ。",
    "cookby.done_bad": "できました……けど、ちょっと失敗しちゃいました。ごめんなさい。",
    "cookby.mine": "{call}、今日の夕飯はまだですか？ {fp}、お腹すいちゃいました。",
    "cookby.stock_ate": "そういえば、作り置きの{dish}、ひとつもらいました。お腹がすいてしまって。",
}
SCENE_LABEL = {"cookby.yes": "ご飯を作ってもらう / 頼まれて引き受ける",
               "cookby.no": "ご飯を作ってもらう / 頼まれて断る",
               "cookby.nofood": "ご飯を作ってもらう / 作ろうとしたが、あなたの家に材料がない",
               "cookby.duty": "ご飯を作ってもらう / 分担の夕飯を作り始める（{dish} = 献立）",
               "cookby.duty_skip": "ご飯を作ってもらう / 分担の夕飯を、今日は作らない",
               "cookby.done_good": "ご飯を作ってもらう / できた。うまくできた（{dish} = 献立）",
               "cookby.done_ok": "ご飯を作ってもらう / できた。ふつう（{dish} = 献立）",
               "cookby.done_bad": "ご飯を作ってもらう / できたが、失敗した（{dish} = 献立）",
               "cookby.mine": "ご飯を作ってもらう / 夕飯はあなたの担当なのに、夜になっても作ってもらえていない",
               "cookby.stock_ate": "作り置き / あなたの留守に、家の作り置きを一つ食べたことを、あとで言う（{dish} = 献立）"}
POS = "cooking, kitchen, apron, stove, frying pan"


def base_skill(char, tr):
    """相手の料理の腕の初期値 (0〜100. 毎回同じ): 世話焼き・きれい好き・年齢 + 大きな個体差."""
    r = taste_mod._rng(char, "cookskill")
    age = taste_mod._age(char) or 22
    x = 18 + 28 * float(tr.get("carer", 0.4)) + 1.2 * float(tr.get("neat", 0)) + max(-4.0, min(18.0, (age - 20) * 0.7)) \
        + r.gauss(0.0, 14.0)
    return max(3.0, min(85.0, x))


def _day(t):
    return datetime.fromtimestamp(t).date().isoformat()


def _dish(did):
    return next(d for d in body_mod.DISHES if d[0] == did)


class CookBy:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ 腕前・場所・状態
    def skill(self, char, st):
        return min(100.0, base_skill(char, self.app.traits(char)) + GROW * (1 - math.exp(-float(st.get("cook_n", 0)) / GROW_N)))

    def place(self, cid, now=None):
        """作れる所: mine (あなたの家. 同居・来ている) / hers (相手の家) / None (外で会っている・離れている)."""
        m = self.app.bonds.mode(cid, now)
        return "mine" if m in ("home", "guest") else "hers" if m == "visit" else None

    @staticmethod
    def cooking(st, now=None):
        cb = st.get("cook_by")
        return cb if cb and float(cb.get("until", 0)) > (now or time.time()) else None

    @staticmethod
    def share(st):
        return st.get("cook_share") or "either"

    def scene(self, st, s, t):
        """料理中なら, 相手の場面を「料理中」に (手が離せない. 場所・服はそのまま)."""
        cb = st.get("cook_by")
        if cb and float(cb["t"]) <= t < float(cb["until"]):
            return dict(s, label="台所で料理中", location="台所", activity="cooking", busy=True, pos=POS)
        return s

    def can_offer(self, char, st, now):
        """相手から「何か作ろうか？」と言える (働きかけの条件 cook_ok): 作れる所にいて, 料理中でなく, あなたの家なら材料がある."""
        src = self.place(char["id"], now)
        if not src or self.cooking(st, now):
            return False
        return src == "hers" or self.pick(char, st, "mine", any_ok=True) is not None

    def offer_weight(self, char, st):
        """申し出の重み: 世話焼き・献身的なほど. 分担で相手が夕飯の担当なら, よく気にかける."""
        fv = self.app.attach.factor(char, st, "devotion")
        return max(0.1, 0.3 + 1.2 * float(self.app.traits(char).get("carer", 0.4)) + 0.6 * max(0.0, fv)
                   + (0.8 if self.share(st) == "her" else 0.0))

    # ------------------------------------------------------------------ 献立
    def pick(self, char, st, src, any_ok=False):
        """相手が作る献立: 好み (系統・好物・苦手) と腕に合うもの. 最近作ったものは避ける. あなたの家なら二人ぶんの材料があるもの.
        相手の家は, 冷蔵庫の中身が日によって違う (献立ごとに作れる見込み). 無ければ None."""
        app = self.app
        p = taste_mod.prefs(char)
        sk = self.skill(char, st)
        have = app.items.fresh_visible() if src == "mine" else None     # 傷んでいそうに見える食材は使わない (S83)
        recent = [x.get("did") for x in (st.get("cook_by_log") or [])[-3:]]
        cands = []
        for did, _, _, diff, genre, _ in body_mod.DISHES:
            if did == "rice" or diff > sk + 12:
                continue
            if src == "mine" and not app.body.can_make(did, have, 2)["ok"]:
                continue
            if any_ok:
                return did
            if src == "hers" and diff > body_mod.BASIC and random.random() > 0.55:
                continue
            w = 2.0 ** (1.5 * p["genre"][genre]) * (2.5 if did in p["fav"] else 0.3 if did in p["ng"] else 1.0) \
                * (0.25 if did in recent else 1.0) * (0.4 if diff <= body_mod.BASIC else 1.0)
            cands.append((did, w))
        if not cands:
            return None
        return random.choices([c[0] for c in cands], [c[1] for c in cands])[0]

    def minutes(self, char, st, did):
        d = _dish(did)
        sk = self.skill(char, st)
        return max(5.0, d[5] * body_mod.COOK_TWO * (1.0 - body_mod.COOK_SKILLED * min(1.0, sk / 100.0))
                   * (1.3 if d[3] > sk else 1.0) * random.uniform(0.9, 1.2))

    # ------------------------------------------------------------------ 頼む / 申し出に応じる
    def p_accept(self, char, st, now):
        app = self.app
        pm = st["params"]
        fv = app.attach.factor(char, st, "devotion")
        carer = float(app.traits(char).get("carer", 0.4))
        close = {"known": 0.0, "contact": 0.1, "visit": 0.3, "live": 0.5}.get(app.bonds.stage(char["id"]), 0.1)
        p = 0.2 + 0.3 * fv + 0.25 * carer + (float(pm.get("mood", 60)) - 50) / 150.0 + (float(pm.get("affection", 50)) - 50) / 150.0 \
            + 0.3 * close + (self.skill(char, st) - 40) / 200.0 - (0.3 if float(pm.get("energy", 60)) < 25 else 0.0) \
            - (0.25 if now - float(st.get("cook_by_no", 0)) < ASK_AGAIN else 0.0)
        return max(0.05, min(0.92, p))

    def ask(self, cid, invited=False, now=None):
        """「ご飯を作ってもらう」(お世話) / 相手からの「何か作ろうか？」に応じた (invited). 記録を返す."""
        app = self.app
        with app.lock:
            char = app.char(cid)
            cid = char["id"]
            app.tick(cid)
            now = now or time.time()
            st = app.state(cid)
            if app.call_now(now):
                raise ValueError(app.call_block(now))
            if not invited:
                av = app.available(char, st, datetime.fromtimestamp(now)).get("ask_cook") or {}
                if not av.get("ok"):
                    raise ValueError(av.get("why") or "今は「ご飯を作ってもらう」できません")
            src = self.place(cid, now)
            if not src:
                raise ValueError("ご飯を作ってもらえるのは、家（あなたの家・%sの家）で一緒にいるときです" % char.get("name", ""))
            if self.cooking(st, now):
                raise ValueError("%sはいま料理中です" % char.get("name", ""))
            pr = app.presence.rec()
            if not app.from_phone():
                pr["beat"] = pr["input"] = now
            st["last_interaction"] = now
            p = 1.0 if invited else self.p_accept(char, st, now)
            if random.random() >= p:
                st["cook_by_no"] = now
                e = self._say(char, st, now, "no", "（ご飯を作ってほしいと頼んだ）\n")
                app.trace.add("cookby", "頼んだ: 断られた", cid, now, p=round(p, 2))
                app.save_state(cid)
                return {"entry": e, "job": None, "llm_error": None, "refused": True}
            did = self.pick(char, st, src)
            if not did:
                e = self._say(char, st, now, "nofood", "" if invited else "（ご飯を作ってほしいと頼んだ）\n")
                app.save_state(cid)
                return {"entry": e, "job": None, "llm_error": None, "refused": True}
            e = self._start(char, st, did, src, now, "yes", "" if invited else "（ご飯を作ってほしいと頼んだ）\n")
            app.trace.add("cookby", "頼んだ: 作ってくれる" if not invited else "申し出に応じた", cid, now, p=round(p, 2), dish=did, src=src)
            return {"entry": e, "job": None, "llm_error": None}

    # ------------------------------------------------------------------ ひと言・始める・出来上がり
    def line(self, char, key, extra=None):
        app = self.app
        t = app.persona_text(char, "cookby." + key) or LINES["cookby." + key]
        fp, _, call = app.pronouns(char)
        for k, v in dict(extra or {}, fp=fp, call=call).items():
            t = t.replace("{%s}" % k, str(v))
        return t

    def _say(self, char, st, now, key, pre="", post="", extra=None, deltas=None):
        e = self.app.note_entry(char, st, now, "_cookby_" + key, "作り置き" if key == "stock_ate" else "ご飯を作ってもらう", "🍳",
                                "%s「%s」%s" % (pre, self.line(char, key, extra), post), deltas)
        return e

    def _start(self, char, st, did, src, now, key, pre="", duty=False):
        """作り始める: あなたの家なら, あなたの食材を二人ぶん使う. 来ている時間・相手の家にいられる時間は, 食べ終えるまでのばす."""
        app = self.app
        used, lots = [], []
        if src == "mine":
            for _ in range(2):
                used += app.body.take(did, fresh_only=True)
                lots += app.body.last_lots
        mins = self.minutes(char, st, did)
        until = now + mins * 60
        st["cook_by"] = {"t": now, "until": until, "did": did, "src": src, "used": used, "duty": duty, "lots": lots}
        w = app.bonds.with_rec()
        if w and w.get("cid") == char["id"] and w.get("until"):
            w["until"] = max(float(w["until"]), until + 40 * 60)
            app.bonds.save()
        name = _dish(did)[1]
        e = self._say(char, st, now, key, pre, "\n（%sが%sを作り始めた。%d分ほど）" % (char.get("name", ""), name, max(1, round(mins))),
                      {"dish": name})
        app.save_state(char["id"])
        return e

    def _cooked(self, char, st, did, t, lots=None):
        """作った: 出来ばえ (相手の腕で) と, 相手が食べたときの値の動き. (q, fail, level, 相手の効き目).
        lots: 使った食材の日持ち (見た目では分からず傷んでいた食材があれば, 味が落ちて失敗の扱い. S83)."""
        app = self.app
        q, fail = body_mod.quality(self.skill(char, st), _dish(did)[3])
        if app.items.lot_bad(lots or [])[1]:
            q, fail = q * 0.6, True
        level = "bad" if fail else "good" if q * random.uniform(0.85, 1.1) >= 0.95 else "ok"     # 上手でも, ふつうの日はある
        st["cook_n"] = int(st.get("cook_n", 0)) + 1
        log = (st.get("cook_by_log") or []) + [{"t": t, "did": did, "level": level}]
        st["cook_by_log"] = log[-8:]
        mood = {"good": 3.0, "ok": 1.0, "bad": -2.0 - 3.0 * float(app.traits(char).get("pride", 0.0))}[level]
        fx = {"satiety": 50 * (0.8 if fail else 1.0), "hydration": 10, "mood": mood}
        return q, fail, level, fx

    def _fed(self, char, st, t, did, src, used, q, fail, home_dirty=True, lots=None):
        """あなたも食べた: 食事の記録・お腹・栄養. 帳簿・お礼の心当たり. 洗い物はあなたの家なら."""
        app = self.app
        r = app.body.eat_made(t, "%sの作った%s" % (char.get("name", ""), _dish(did)[1]), did, q, fail, used=used or None,
                              lots=lots, share=char["id"])
        app.attach.give(char, st, "her", 2, "ご飯を作ってくれた")
        app.manners.favor(st, "cook", t)
        if src == "mine" and home_dirty:
            app.home.add(dishes=8)
        return r

    def nibble(self, char, st, t):
        """同居相手が, あなたの留守の食事どき (家での朝・昼・夕ごはん) に, 家の作り置きを食べることがある (S77).
        食事どきごとに一度だけ見る. 傷んでいそうに見えるものは食べない. 食べたことは, あとで言うことも黙っていることもある."""
        app = self.app
        cid = char["id"]
        if app.bonds.living() != cid or not any(e.get("n", 0) > 0 for e in app.body.rec().get("stock") or []):
            return False
        s = app.scene_at(char, st, datetime.fromtimestamp(t))
        if s.get("away") or s.get("activity") not in ("breakfast", "lunch", "dinner"):
            return False
        key = "%s:%s" % (_day(t), s["activity"])
        if st.get("stock_meal") == key:
            return False
        st["stock_meal"] = key
        if app.bonds.home_together(cid, t):        # 一緒にいるときは黙って食べない
            return False
        e = app.body.stock_pick(t)
        modest = max(0.3, 1.0 - 0.05 * max(0.0, float(app.traits(char).get("modesty", 0))))
        if not e or random.random() >= NIBBLE * modest:
            return False
        app.body._stock_take(e, bag=False)
        app.life.save_player()
        st["stock_ate"] = {"t": t, "did": e["did"]}
        app.trace.add("cookby", "留守に作り置きを食べた: %s" % _dish(e["did"])[1], cid, t)
        return True

    def tick(self, char, st, now):
        """出来上がり (時刻が来たら) と, 同居の分担の夕飯. 何か起きたら True."""
        changed = False
        ate = st.get("stock_ate")
        if ate and (now - float(ate["t"]) > NIBBLE_FORGET or self.app.bonds.together(char["id"], now)):
            st.pop("stock_ate", None)             # 一緒になったら, 言うか黙っているか (S77)
            changed = True
            if now - float(ate["t"]) <= NIBBLE_FORGET and random.random() < NIBBLE_TELL:
                self._say(char, st, now, "stock_ate", extra={"dish": _dish(ate["did"])[1]})
        cb = st.get("cook_by")
        if cb and float(cb["until"]) <= now:
            self._done(char, st, cb, now)
            changed = True
        if self.app.bonds.living() == char["id"] and self._duty(char, st, now):
            changed = True
        return changed

    def _done(self, char, st, cb, now):
        app = self.app
        st.pop("cook_by", None)
        t = float(cb["until"])
        cid = char["id"]
        did = cb["did"]
        q, fail, level, fx = self._cooked(char, st, did, t, cb.get("lots"))
        here = app.bonds.together(cid, t) and app.bonds.together(cid, now)
        if here:
            r = self._fed(char, st, t, did, cb["src"], cb.get("used"), q, fail, lots=cb.get("lots"))
            app.body.meal_note(cid, level)
            app.solo.note("meal", r["text"], t, id="e%d" % int(t * 1000), icon="🍳", name="ご飯")
            # 添えるお酒 (S95): 酒好きなら在庫から合うものを出すことがある. 項は本当の相性 × 出し方
            pair_text = ""
            try:
                from . import alcohol as alc_mod
                if alc_mod.can_drink(app, char, st):
                    genre = _dish(did)[4]
                    cands = [k for k in alc_mod.PAIR_C[genre] if app.items.count(alc_mod.KIND_ITEM[k]) > 0]
                    like = alc_mod.profile(app, char, st).get("like")
                    if cands and random.random() < (0.5 if like == "like" else 0.2):
                        kind = max(cands, key=lambda k: alc_mod.PAIR_C[genre][k])
                        iid = alc_mod.KIND_ITEM[kind]
                        app.items.add(iid, -1)
                        alc_mod.add_her(app, char, st, alc_mod.DRINKS[iid][1], t)
                        fx["mood"] = fx.get("mood", 0) + 4.0 * alc_mod.pair_term(
                            app, char, st, genre, kind, t, her_satiety=float(st["params"].get("satiety", 50)))
                        if app.items.count(iid) > 0:
                            alc_mod.observe_pair(app, genre, kind, t)
                            app.items.add(iid, -1)
                            alc_mod.add_player(app, alc_mod.DRINKS[iid][1], t)
                            alc_mod.note_player_drink(app, kind, t, alone=False)
                        taught = alc_mod.teach_pair(app, char, st, genre, t)
                        if taught:
                            pair_text = "\n「%s」" % alc_mod.line(app, char, "alc.teach_pair",
                                                                 drink=alc_mod.KIND_LABEL[taught])
            except Exception:                                   # noqa: BLE001 お酒が無くてもご飯は出す
                pair_text = ""
            d = app.apply_effects(st, app.trait_effects(char, fx), t)     # お腹は食べ始め (出来上がり) から少しずつ
            self._say(char, st, now, "done_" + level, "", "\n（%s）%s" % (r["text"], pair_text), {"dish": _dish(did)[1]}, d)
        else:                                       # あなたがいなくなっていた: 一人で食べる
            if not cb.get("alone"):
                fx["mood"] = fx.get("mood", 0) - 3
                app.life.add_reason(st, "player", "bad", "ご飯を作っていたのに、%sがいなくなった" % app.pronouns(char)[2], now,
                                    told=False, delta=-3, action="_cookby_left")
            app.apply_effects(st, app.trait_effects(char, fx), t)
        app.trace.add("cookby", "できた: %s → %s" % (_dish(did)[1], level), cid, now, q=round(q, 2), fail=fail, here=here,
                      skill=round(self.skill(char, st), 1))
        app.save_state(cid)

    # ------------------------------------------------------------------ 同居の分担 (夕飯)
    def daily(self, char, st, t):
        """日付が替わったとき (同居相手. chores.daily から): 今日の夕飯の時刻."""
        d0 = datetime.fromtimestamp(t).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        st.pop("cook_plan", None)
        st.pop("cook_check", None)
        w = self.share(st)
        if w == "her":
            st["cook_plan"] = d0 + random.uniform(*DINNER) * 3600
        elif w == "me":
            st["cook_check"] = d0 + random.uniform(*CHECK) * 3600

    def _p_duty(self, char, st):
        app = self.app
        pm = st["params"]
        fv = app.attach.factor(char, st, "devotion")
        return max(0.05, min(0.95, 0.5 + 0.3 * fv + 0.15 * float(app.traits(char).get("carer", 0.4))
                             + (float(pm.get("mood", 60)) - 50) / 150.0 - (0.25 if float(pm.get("energy", 60)) < 25 else 0.0)
                             - 0.6 * float(st.get("slack", 0))))

    def _duty(self, char, st, now):
        app = self.app
        cid = char["id"]
        at = st.get("cook_plan")
        if at and at <= now:
            st.pop("cook_plan", None)
            if st.get("cook_day") == _day(at) or now - at > LATE or self.share(st) != "her":
                return True
            scene = app.scene_at(char, st, datetime.fromtimestamp(now))
            if not app.bonds.together(cid, now) or scene["asleep"] or self.cooking(st, now):
                return True                         # 一緒にいない: 相手は自分のぶんだけ (あなたの食材は使わない)
            st["cook_day"] = _day(at)
            ok = random.random() < self._p_duty(char, st)
            app.trace.add("cookby", "分担の夕飯", cid, now, ok=ok)
            if not ok:
                self._say(char, st, now, "duty_skip")
                return True
            did = self.pick(char, st, "mine")
            if not did:
                self._say(char, st, now, "nofood")
                return True
            self._start(char, st, did, "mine", now, "duty", duty=True)
            app.attach.give(char, st, "her", 1, "家事: 夕飯の支度")
            return True
        ck = st.get("cook_check")
        if ck and ck <= now:
            st.pop("cook_check", None)
            if now - ck > LATE or self.share(st) != "me" or st.get("fed_day") == _day(ck) or not app.bonds.together(cid, now) \
                    or float(st["params"].get("satiety", 50)) >= 70:
                return True
            d = app.chores._apply(char, st, {"mood": -2}, now, "cook_mine")
            app.life.add_reason(st, "player", "bad", "%sが夕飯を作ってくれなかった" % app.pronouns(char)[2], now,
                                told=True, delta=d.get("mood", 0), action="_cookby_mine")
            self._say(char, st, now, "mine", deltas=d)
            return True
        return False

    def routine(self, t):
        """閉じていた間の行動パターンの自炊 (body.routine_meal): 夕飯が相手の担当で, 二人とも家にいれば, 相手が作ったものを食べる.
        作らない日・材料がない日は None (あなたがふつうに作る). 書くことを返す."""
        app = self.app
        cid = app.bonds.living()
        if not cid:
            return None
        char, st = app.char(cid), app.state(cid)
        dt = datetime.fromtimestamp(t)
        if self.share(st) != "her" or not (ROUTINE_H[0] <= dt.hour < ROUTINE_H[1]) or st.get("cook_day") == _day(t) \
                or not app.bonds.home_together(cid, t) or self.cooking(st, t):
            return None
        st["cook_day"] = _day(t)
        if random.random() >= self._p_duty(char, st):
            app.save_state(cid)
            return None
        did = self.pick(char, st, "mine")
        if not did:
            app.save_state(cid)
            return None
        used, lots = [], []
        for _ in range(2):
            used += app.body.take(did, fresh_only=True)
            lots += app.body.last_lots
        te = t + self.minutes(char, st, did) * 60
        q, fail, level, fx = self._cooked(char, st, did, te, lots)
        r = self._fed(char, st, te, did, "mine", used, q, fail, lots=lots)
        app.apply_effects(st, app.trait_effects(char, fx), te)
        app.attach.give(char, st, "her", 1, "家事: 夕飯の支度")
        app.trace.add("cookby", "閉じていた間の分担の夕飯: %s → %s" % (_dish(did)[1], level), cid, t)
        app.save_state(cid)
        return r["text"]

    def fed_her(self, cid, t):
        """あなたが相手に作って, 一緒に食べた (分担があなたの担当なら, その日は気にしない)."""
        self.app.state(cid)["fed_day"] = _day(t)

    # ------------------------------------------------------------------ 頼みごとのお礼の手料理 (core/earn.py)
    def thanks_meal(self, char, st, t):
        """お礼に手料理をふるまってくれた (相手の家): 相手の腕で作ったものを, あなたも食べる. 書くことを返す."""
        did = self.pick(char, st, "hers") or "miso"
        q, fail, level, fx = self._cooked(char, st, did, t)
        r = self.app.body.eat_made(t, "%sの作った%s" % (char.get("name", ""), _dish(did)[1]), did, q, fail, share=char["id"])
        self.app.body.meal_note(char["id"], level)
        self.app.apply_effects(st, self.app.trait_effects(char, fx), t)
        return r["text"]
