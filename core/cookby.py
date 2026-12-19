"""ご飯を作ってもらう (S72 = A54 段 2): 相手があなたに作ってくれる. 頼む / 相手から申し出る / 同居の分担 (夕飯).

- 相手の料理の腕 (skill): 初期値はキャラ id・性格 (世話焼き carer・きれい好き neat)・年齢から毎回同じに決まり (セーブに持たない.
  taste.prefs と同じ考え方), 個体差が大きい (料理が苦手な世話焼きもいる). 作った回数 (st["cook_n"]) で少しずつ伸びる (頭打ち).
  以前のセーブ: 回数 0 から (過去に作ったことは無いので数えない).
- 作れる所: 同居して家にいる・あなたの家に来ている (食材はあなたの持ち物から二人ぶん) / 相手の家 (相手の冷蔵庫から二人ぶん.
  あなたの食材は減らない).
- 相手の家の冷蔵庫 (S99 = A89. st["fridge"] = {"day", "shop", "items": {食材 id: 回分}}): 初めて使うときに作り, 読むたびに
  日を進める. 毎日, 相手が自分の食事に少しずつ使い (自炊の度合いしだい), 買い出しの日 (間隔は自炊の度合いと個体差) に
  「いつも置いている品」を 1 つぶん (FOODS の回分) まで買い足す. 品の顔ぶれ・数・間隔はキャラごとに毎回同じ (セーブに持たない).
  傷みは持たない (相手が管理している). 中身は画面に出さない (作れる献立が増えるだけ). あなたが相手の家で作るときも,
  カバンを先に使い, 足りない分をここから使う (taste.menu・engine._cook_for・solo.cook_start).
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
FRIDGE_DAYS = 30            # 冷蔵庫の日を進めるのは, これより前までさかのぼらない (長く空けても, 買い足しの日が来れば戻る)
SHARE_WHO = {"me": "あなた", "her": "相手", "either": "各自"}

LINES = {
    "cookby.yes": "いいですよ。何にしようかな……少し待っててくださいね。",
    "cookby.no": "ごめんなさい、いまはちょっと作る元気がなくて……。",
    "cookby.nofood": "作ろうと思ったんですけど、材料があまりないみたいです。",
    "cookby.fridge_ok": "冷蔵庫の物、使ってくれていいですよ。余らせちゃうより、そのほうがいいので。",
    "cookby.fridge_mind": "あ、それ……明日使おうと思ってたんですけど。まあ、いいです。",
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
               "cookby.nofood": "ご飯を作ってもらう / 作ろうとしたが、材料がない（あなたの家の食材・相手の家の冷蔵庫）",
               "cookby.fridge_ok": "相手の家の台所で作ってあげる / あなたが相手の冷蔵庫の物も使うのを、気にしない",
               "cookby.fridge_mind": "相手の家の台所で作ってあげる / あなたが相手の冷蔵庫の物も使うのを、少し気にする",
               "cookby.duty": "ご飯を作ってもらう / 分担の夕飯を作り始める（{dish} = 献立）",
               "cookby.duty_skip": "ご飯を作ってもらう / 分担の夕飯を、今日は作らない",
               "cookby.done_good": "ご飯を作ってもらう / できた。うまくできた（{dish} = 献立）",
               "cookby.done_ok": "ご飯を作ってもらう / できた。ふつう（{dish} = 献立）",
               "cookby.done_bad": "ご飯を作ってもらう / できたが、失敗した（{dish} = 献立）",
               "cookby.mine": "ご飯を作ってもらう / 夕飯はあなたの担当なのに、夜になっても作ってもらえていない",
               "cookby.stock_ate": "作り置き / あなたの留守に、家の作り置きを一つ食べたことを、あとで言う（{dish} = 献立）"}
POS_KEY = "scene.kitchen"   # 絵の文は組み込みの絵のプロンプト (A88 段 c)


def base_skill(char, tr):
    """相手の料理の腕の初期値 (0〜100. 毎回同じ): 世話焼き・きれい好き・年齢 + 大きな個体差."""
    r = taste_mod._rng(char, "cookskill")
    age = taste_mod._age(char) or 22
    x = 18 + 28 * float(tr.get("carer", 0.4)) + 1.2 * float(tr.get("neat", 0)) + max(-4.0, min(18.0, (age - 20) * 0.7)) \
        + r.gauss(0.0, 14.0)
    return max(3.0, min(85.0, x))


def home_level(char, tr):
    """自炊の度合い (0.05〜1. 毎回同じ): 料理の腕・世話焼き + 個体差. 冷蔵庫に置く品の数・使う量・買い出しの間隔に."""
    r = taste_mod._rng(char, "fridge_home")
    x = 0.1 + 0.55 * base_skill(char, tr) / 100.0 + 0.25 * float(tr.get("carer", 0.4)) + r.gauss(0.0, 0.2)
    return max(0.05, min(1.0, x))


def fridge_plan(char, tr):
    """冷蔵庫のふだん (毎回同じ): {"usual": {食材 id: 回分}, "every": 買い出しの間隔 (日), "use": 1 日に自分で使う回分}."""
    from .items import FOODS
    h = home_level(char, tr)
    r = taste_mod._rng(char, "fridge")
    w = {i: r.uniform(0.2, 1.0) * (2.5 if i == "rice" else 1.0) for i in FOODS}
    n = max(1, min(len(w), int(round(2 + 12 * h + r.gauss(0.0, 1.5)))))
    kinds = sorted(w, key=lambda i: -w[i])[:n]
    every = max(2, min(9, int(round(7 - 4 * h + r.gauss(0.0, 1.0)))))
    return {"usual": {i: int(FOODS[i][2]) for i in kinds}, "every": every, "use": max(0.3, 3.0 * h * r.uniform(0.7, 1.3))}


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
            return dict(s, label="台所で料理中", location="台所", activity="cooking", busy=True, pos=self.app.prompts.get(POS_KEY)["pos"], neg="", pkey=POS_KEY)
        return s

    def can_offer(self, char, st, now):
        """相手から「何か作ろうか？」と言える (働きかけの条件 cook_ok): 作れる所にいて, 料理中でなく, 材料がある
        (あなたの家ならあなたの食材, 相手の家なら相手の冷蔵庫)."""
        src = self.place(char["id"], now)
        if not src or self.cooking(st, now):
            return False
        return self.pick(char, st, src, any_ok=True, now=now) is not None

    def offer_weight(self, char, st):
        """申し出の重み: 世話焼き・献身的なほど. 分担で相手が夕飯の担当なら, よく気にかける."""
        fv = self.app.attach.factor(char, st, "devotion")
        return max(0.1, 0.3 + 1.2 * float(self.app.traits(char).get("carer", 0.4)) + 0.6 * max(0.0, fv)
                   + (0.8 if self.share(st) == "her" else 0.0))

    # ------------------------------------------------------------------ 相手の家の冷蔵庫 (S99)
    def fridge(self, char, st, now=None):
        """相手の冷蔵庫の中身 {食材 id: 回分}. st["fridge"] を, いまの日まで進めてから返す (中身そのもの. 減らすときもこれを)."""
        now = now or time.time()
        plan = fridge_plan(char, self.app.traits(char))
        today = datetime.fromtimestamp(now).date().toordinal()
        f = st.get("fridge")
        if not isinstance(f, dict) or not isinstance(f.get("items"), dict):
            back = random.randrange(plan["every"])          # 初めて使うとき: 前の買い出しから何日目か
            f = {"day": today - back, "shop": today - back, "items": dict(plan["usual"])}
            st["fridge"] = f
        day = int(f["day"])
        if today - day > FRIDGE_DAYS:                       # 長く空けた: 最後のひと回りだけ進める
            day = today - plan["every"]
            f["shop"] = min(int(f["shop"]), day)
        for d in range(day + 1, today + 1):
            self._fridge_use(f["items"], plan["use"])
            if d - int(f["shop"]) >= plan["every"]:
                for i, n in plan["usual"].items():
                    f["items"][i] = max(int(f["items"].get(i, 0)), n)
                f["shop"] = d
        f["day"] = max(int(f["day"]), today)
        return f["items"]

    @staticmethod
    def _fridge_use(items, use):
        """相手が自分の食事に使う (1 日ぶん. 回分は散らす)."""
        k = int(use) + (1 if random.random() < use - int(use) else 0)
        for _ in range(k):
            ids = [i for i, n in items.items() if n > 0]
            if not ids:
                break
            i = random.choice(ids)
            items[i] -= 1
            if items[i] <= 0:
                items.pop(i)

    def take_hers(self, char, st, did, now=None, bag=True):
        """相手の家で献立を 1 回分作る食材を取り出す: カバン (bag=True のとき) を先に使い, 足りない枠を相手の冷蔵庫から.
        (使った品の並び, そのうち冷蔵庫から使った品の並び) を返す. カバンの食材の日持ちは app.body.last_lots に."""
        app = self.app
        items = self.fridge(char, st, now)
        mine = dict(app.items.visible()) if bag else {}
        got, fr = [], []
        for slot in _dish(did)[2]:
            opts = body_mod.Body._opts(slot)
            for pool, is_fr in ((mine, False), (items, True)):
                ok = [i for i in opts if pool.get(i, 0) > 0]
                if ok:
                    i = max(ok, key=lambda x: (pool[x], -opts.index(x)))
                    pool[i] -= 1
                    if is_fr:
                        if pool[i] <= 0:
                            pool.pop(i)
                        fr.append(i)
                    got.append(i)
                    break
        app.items.taken = []
        rest = list(fr)
        for i in got:
            if i in rest:
                rest.remove(i)
            else:
                app.items.add(i, -1)
        app.body.last_lots = list(app.items.taken)
        app.items.taken = []
        return got, fr

    def fridge_take(self, char, st, did, now=None):
        """相手が自分の冷蔵庫から 1 回分 (相手が作る). 使った品の並びを返す."""
        return self.take_hers(char, st, did, now, bag=False)[0]

    def fridge_put(self, char, st, ids):
        """冷蔵庫へ戻す (あなたが相手の家で, 手をつける前に料理をやめた)."""
        items = self.fridge(char, st)
        for i in ids:
            items[i] = int(items.get(i, 0)) + 1

    def her_have(self, char, st, now=None):
        """相手の家で作るときに使える食材: カバン + 相手の冷蔵庫 (数を足したもの)."""
        out = dict(self.app.items.visible())
        for i, n in self.fridge(char, st, now).items():
            out[i] = out.get(i, 0) + n
        return out

    def uses_fridge(self, did, n=2):
        """その献立を n 人ぶん作ると, 相手の冷蔵庫の物を使うか (カバンだけでは足りない)."""
        return not self.app.body.can_make(did, self.app.items.visible(), n, kitchen=False)["ok"]

    def fridge_said(self, char, st, now):
        """あなたが相手の冷蔵庫の物も使って作り始めた: 相手の受け止め (気にしない / 少し気にする). ひと言の記録か None.
        世話焼き・慣れ・好意・機嫌で寄るが, 個体差とその日で散らす (公理: 必ず喜ぶ / 必ず嫌がる, にしない). 効き目は realize を通す."""
        app = self.app
        pm = st["params"]
        tr = app.traits(char)
        fam, _ = app.athome.fam(char["id"], st, now)
        x = 0.25 * float(tr.get("carer", 0.4)) + 0.2 * fam + (float(pm.get("affection", 50)) - 50) / 150.0 \
            + (float(pm.get("mood", 60)) - 50) / 100.0 - 0.35 * float(tr.get("pride", 0.0)) \
            + taste_mod._rng(char, "fridge_mind").gauss(0.0, 0.3) + random.gauss(0.0, 0.35)
        if x >= 0.2:
            if random.random() >= min(0.8, 0.3 + 0.4 * float(tr.get("carer", 0.4))):
                return None                          # 気にしないので, わざわざ言わない
            key, eff = "fridge_ok", {"affection": 0.5}
        else:
            key, eff = "fridge_mind", {"mood": -2, "affection": -0.3}
        eff, _note = app.bonds.realize(char, st, eff, None, now)
        d = app.apply_effects(st, app.trait_effects(char, eff), now)
        app.trace.add("cookby", "冷蔵庫の物を使った: %s" % key, char["id"], now, x=round(x, 2))
        return self._say(char, st, now, key, deltas=d)

    # ------------------------------------------------------------------ 献立
    def pick(self, char, st, src, any_ok=False, now=None):
        """相手が作る献立: 好み (系統・好物・苦手) と腕に合うもの. 最近作ったものは避ける. 二人ぶんの材料があるもの
        (あなたの家ならあなたの食材, 相手の家なら相手の冷蔵庫. S99). 無ければ None."""
        app = self.app
        p = taste_mod.prefs(char)
        sk = self.skill(char, st)
        have = app.items.fresh_visible() if src == "mine" else self.fridge(char, st, now)    # 傷んでいそうに見える食材は使わない (S83)
        recent = [x.get("did") for x in (st.get("cook_by_log") or [])[-3:]]
        cands = []
        for did, _, _, diff, genre, _ in body_mod.DISHES:
            if did == "rice" or diff > sk + 12:
                continue
            if not app.body.can_make(did, have, 2, kitchen=src == "mine")["ok"]:
                continue
            if any_ok:
                return did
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
        """作り始める: あなたの家なら, あなたの食材を二人ぶん使う. 相手の家なら, 相手の冷蔵庫から二人ぶん (S99).
        来ている時間・相手の家にいられる時間は, 食べ終えるまでのばす."""
        app = self.app
        used, lots = [], []
        for _ in range(2):
            if src == "mine":
                used += app.body.take(did, fresh_only=True)
                lots += app.body.last_lots
            else:
                self.fridge_take(char, st, did, now)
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
            d = app.apply_effects(st, app.trait_effects(char, fx), t)     # お腹は食べ始め (出来上がり) から少しずつ
            self._say(char, st, now, "done_" + level, "", "\n（%s）" % r["text"], {"dish": _dish(did)[1]}, d)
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
        did = self.pick(char, st, "hers", now=t)
        if did:
            for _ in range(2):
                self.fridge_take(char, st, did, t)
        else:
            did = "miso"                            # 冷蔵庫が寂しくても, 乾物と調味料でなんとか (減らす物は無い)
        q, fail, level, fx = self._cooked(char, st, did, t)
        r = self.app.body.eat_made(t, "%sの作った%s" % (char.get("name", ""), _dish(did)[1]), did, q, fail, share=char["id"])
        self.app.body.meal_note(char["id"], level)
        self.app.apply_effects(st, self.app.trait_effects(char, fx), t)
        return r["text"]
