"""相手の食の好み (S55 = A54 段 1 + A66): 好物と苦手・好みの味付け・味の手ごたえ・受け止め.

- 好み (prefs): キャラ id・性格・年齢から毎回同じに決まる (default_fashion と同じ考え方). セーブには持たない.
  系統 (body.GENRE_LABEL) ごとの好き嫌い・好物の献立 2 つ・苦手な献立 (0〜2)・味付けの好み 2 軸 (濃さ・辛さ. -1〜+1).
- 知った分 (st["taste"]): あなたが知っていること. 最初は空. 食べたときの反応・「何が好き？」で少しずつ分かる.
  画面 (作ってあげる献立の欄) には知った分だけを言葉で出す (数値は出さない. 見えないものは見せない).
- 味の手ごたえ (flavor): 好物・苦手・系統 + 味付けの合い方 + 出来ばえ (腕前・失敗) + 飽き (同じ献立が続く) + 揺らぎ.
  → good / ok / bad.
- 受け止め (reception): 手ごたえを好感・機嫌にどう返すかは, 性格・関係・その時の状態・個体差でぶれる (一律にしない. 公理).
  good: 喜ぶ (joy) / 喜ばない (flat: お腹がいっぱい・機嫌が悪い・疲れている)
  ok:   ふつうに食べる (ok) / 作ってくれたことが嬉しい (joy)
  bad:  まずいけど嬉しい (touched) / 気を遣っておいしいと言う (polite: 本音は見立てに) / 正直に言う (honest) / 低く取る (scorn)
  効き目は呼ぶ側 (engine.act) で bonds.realize を通す.
"""
import hashlib
import random
import time

from . import body as body_mod

KOI = (("-1", "薄め"), ("0", "ふつう"), ("1", "濃いめ"))
KARA = (("-1", "辛さ控えめ"), ("0", "ふつう"), ("1", "辛め"))
GENRES = tuple(body_mod.GENRE_LABEL)
SERVED_DAYS = 4            # 飽き: この日数のうちに同じ献立を出した回数を数える
ASK_COOL = 20 * 3600       # 「何が好き？」は一日に一度ほど

# 受け止めごとの効き目 (お腹・水分は別. 好感・信頼の上がり方は realize が揺らす)
EFFECTS = {"joy": {"mood": 8, "affection": 3, "trust": 2},
           "flat": {"mood": 1, "affection": 0.5},
           "ok": {"mood": 4, "affection": 1.5, "trust": 1},
           "touched": {"mood": 3, "affection": 3, "trust": 2},
           "polite": {"mood": 0, "affection": 0.5},
           "honest": {"mood": -1, "trust": 0.5},
           "scorn": {"mood": -3, "affection": -2, "trust": -1}}
POS = {"joy": "eating, happy, smile", "flat": "eating, calm expression", "ok": "eating, relaxed",
       "touched": "eating, awkward smile, gentle eyes", "polite": "eating, forced smile", "honest": "eating, wry smile",
       "scorn": "eating, displeased, frown"}
LINES = {"cook.joy": "おいしい……！ これ、すごく好きな味です。",
         "cook.flat": "おいしいです。……ごめんなさい、いまはあまりたくさん入らなくて。",
         "cook.ok": "ありがとうございます。いただきます。",
         "cook.touched": "正直、ちょっと失敗してますよね。でも、作ってくれたのが嬉しいです。",
         "cook.polite": "おいしいです。ごちそうさまでした。",
         "cook.honest": "正直に言うと、{fix}かもしれません。でも、食べられますよ。",
         "cook.scorn": "……これを出すんですか。もう少しなんとかならなかったんですか。",
         "cook.fav": "あ、これ{fp}の好きなやつです。覚えててくれたんですか？",
         "cook.borrow_ok": "台所ですか？ いいですよ、好きに使ってください。",
         "cook.borrow_no": "台所は、ちょっと……。今日はやめておいてもらえますか。",
         "taste.ask": "{fp}の好きなものですか？ {ans}です。"}
SCENE_LABEL = {"cook.joy": "作ってあげる / 食べて、おいしいと喜ぶ",
               "cook.flat": "作ってあげる / おいしいが、お腹がいっぱい・機嫌が悪くて喜ばない",
               "cook.ok": "作ってあげる / ふつうの味で、ふつうに食べる",
               "cook.touched": "作ってあげる / まずいが、作ってくれたのが嬉しい",
               "cook.polite": "作ってあげる / まずいが、気を遣っておいしいと言う（顔には出さない）",
               "cook.honest": "作ってあげる / まずいと正直に言う（{fix} = 直すところ）",
               "cook.scorn": "作ってあげる / まずくて、こんなものを出すなんてと低く取る",
               "cook.fav": "作ってあげる / 好物だと気づく（受け止めの文のあとに続ける）",
               "cook.borrow_ok": "相手の家で台所を借りる / 貸してくれる",
               "cook.borrow_no": "相手の家で台所を借りる / 断る",
               "taste.ask": "好きな食べ物を聞かれて答える（{ans} = 答えの中身。「親子丼が好き」「辛いのは苦手」のような語尾なしの形）"}
FIX = {"koi+": "もう少し味が濃いほうが好み", "koi-": "ちょっと味が濃いめ", "kara+": "もう少し辛くてもいい",
       "kara-": "辛いのはあまり得意じゃない", "q": "少し火が通りすぎ"}      # 正直に言うときの直すところ (後ろに「です」「かな」を付けて読める形)


def _rng(char, salt):
    return random.Random(int(hashlib.md5(("%s|%s|%s" % (char.get("id", ""), char.get("persona_id") or "", salt))
                                         .encode("utf-8")).hexdigest()[:8], 16))


def _age(char):
    try:
        return int(char.get("age"))
    except (TypeError, ValueError):
        return None


def _clip(x):
    return max(-1.0, min(1.0, x))


def prefs(char):
    """好み (毎回同じ): {genre: {系統: -1〜1}, fav: [献立], ng: [献立], koi: -1〜1, kara: -1〜1}."""
    r = _rng(char, "taste")
    age = _age(char)
    genre = {g: _clip(r.gauss(0.0, 0.45)) for g in GENRES}
    if age is not None and age >= 40:
        genre["wa"] = _clip(genre["wa"] + 0.25)
    dishes = [d for d in body_mod.DISHES if d[3] > 0]          # 「ご飯だけ」などの手のかからないものは好物にしない
    w = [2.0 ** (2 * genre[d[4]]) for d in dishes]
    fav = []
    while len(fav) < 2:
        d = r.choices(dishes, w)[0][0]
        if d not in fav:
            fav.append(d)
    ng = []
    n_ng = r.choices((0, 1, 2), (0.25, 0.5, 0.25))[0]
    rest = [d for d in dishes if d[0] not in fav]
    wn = [2.0 ** (-2 * genre[d[4]]) for d in rest]
    while len(ng) < n_ng:
        d = r.choices(rest, wn)[0][0]
        if d not in ng:
            ng.append(d)
    koi = _clip(r.gauss(0.0, 0.5) - (0.25 if age is not None and age >= 45 else 0.0))
    kara = _clip(r.gauss(0.0, 0.6))
    return {"genre": genre, "fav": fav, "ng": ng, "koi": koi, "kara": kara}


def appetite(char):
    """お腹の減りやすさの個体差 (毎回同じ. 0.75〜1.3 倍). キャラのお腹・水分の減りにかける (engine の値の時間変化)."""
    return max(0.75, min(1.3, _rng(char, "appetite").gauss(1.0, 0.15)))


def _word(x):
    return 1 if x >= 0.35 else -1 if x <= -0.35 else 0


class Taste:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ 知った分
    @staticmethod
    def known(st):
        k = st.setdefault("taste", {})
        for key in ("fav", "ng", "served"):
            k.setdefault(key, [])
        k.setdefault("genre", {})
        return k

    def _learn(self, st, what, val=None):
        """知った分に足す. 足したら True."""
        k = self.known(st)
        if what in ("fav", "ng"):
            if val in k[what]:
                return False
            k[what].append(val)
            return True
        if what == "genre":
            g, v = val
            if k["genre"].get(g) == v:
                return False
            k["genre"][g] = v
            return True
        if k.get(what) == val:
            return False
        k[what] = val
        return True

    def hints(self, char, st):
        """画面に出す, 知った分の言葉 (作ってあげる献立の欄)."""
        k = self.known(st)
        out = []
        likes = [body_mod.GENRE_LABEL[g] for g, v in k["genre"].items() if v > 0]
        dis = [body_mod.GENRE_LABEL[g] for g, v in k["genre"].items() if v < 0]
        if likes:
            out.append("%sが好きらしい" % "・".join(likes))
        if dis:
            out.append("%sはあまり好きではないらしい" % "・".join(dis))
        if k.get("koi") is not None:
            out.append({1: "濃いめの味が好きらしい", -1: "薄味が好きらしい", 0: "味の濃さはふつうがいいらしい"}[k["koi"]])
        if k.get("kara") is not None:
            out.append({1: "辛いのが好きらしい", -1: "辛いのは苦手らしい", 0: "辛さはふつうがいいらしい"}[k["kara"]])
        return out

    def menu(self, cid):
        """作ってあげる献立の欄: 献立ごとに二人ぶん作れるか・目安の分・知っている好物 / 苦手, と知った分の言葉."""
        app = self.app
        char, st = app.chars[cid], app.state(cid)
        k = self.known(st)
        have = app.items.visible()
        mine = app.bonds.mode(cid) != "visit"          # 相手の家なら相手の台所 (あなたの家電は確かめない)
        out = []
        for d in app.body.dishes():
            two = app.body.can_make(d["id"], have, 2, kitchen=mine)
            out.append(dict(d, ok=two["ok"], missing=two["missing"], why=two["why"],
                            min=int(round(app.body.cook_minutes(d["id"], two=True, rand=False))),
                            fav=d["id"] in k["fav"], ng=d["id"] in k["ng"]))
        from . import alcohol as alc_mod
        drinks = []
        for kind in alc_mod.KINDS:                # 添えるお酒 (S95): 在庫のある種類と, 系統ごとの見立ての言葉だけ
            iid = alc_mod.KIND_ITEM[kind]
            n = app.items.count(iid)
            if n > 0 or (not mine and kind != "nonalcohol"):
                drinks.append({"kind": kind, "label": alc_mod.KIND_LABEL[kind], "count": n,
                               "pair": {g: alc_mod.pair_word(app, g, kind) for g in GENRES}})
        return {"dishes": out, "hints": self.hints(char, st), "koi": [list(x) for x in KOI], "kara": [list(x) for x in KARA],
                "drinks": drinks,
                "stock": [dict(x, fav=x["name"] in [d[1] for d in body_mod.DISHES if d[0] in k["fav"]]) for x in app.body.stock_view()
                          if x["n"] > 0] if mine else [],     # 作り置きはあなたの家の冷蔵庫. 相手の家では出せない
                "can_ask": time.time() - float(k.get("asked", 0)) >= ASK_COOL}

    # ------------------------------------------------------------------ 味の手ごたえ
    def flavor(self, char, st, meal, now):
        """味の手ごたえ (-1〜+1 くらい) と, その中身 (正直に言うときに使う一番の難点)."""
        p = prefs(char)
        did = meal["did"]
        genre = next(d[4] for d in body_mod.DISHES if d[0] == did)
        x = 0.55 if did in p["fav"] else -0.7 if did in p["ng"] else 0.3 * p["genre"][genre]
        koi, kara = int(meal.get("koi", 0)), int(meal.get("kara", 0))
        fk = 0.12 - 0.22 * abs(koi - p["koi"])
        if kara > 0:
            fr = 0.25 * p["kara"] if p["kara"] > 0 else 0.5 * p["kara"]
        elif kara < 0:
            fr = -0.12 if p["kara"] > 0.4 else 0.05
        else:
            fr = 0.0
        q = float(meal.get("q", 0.9))
        fq = (q - 0.9) * 0.9 - (0.45 if meal.get("fail") else 0.0)
        k = self.known(st)
        n = sum(1 for s in k["served"] if s.get("did") == did and now - float(s.get("t", 0)) < SERVED_DAYS * 86400)
        bore = -0.15 * min(3, n)
        pair = 0.0
        if meal.get("drink"):                     # ペアリングの項 (S95): 本当の相性 × 出し方. 揺らぎは手ごたえの揺らぎに乗る
            from . import alcohol as alc_mod
            iid = alc_mod.KIND_ITEM.get(meal["drink"])
            # 実際に添えられる場合だけ (在庫が無く相手の家でもなければ、出していないお酒で手ごたえを動かさない)
            if iid and (self.app.items.count(iid) > 0 or self.app.bonds.mode(char["id"]) == "visit"):
                pair = 0.5 * alc_mod.pair_term(self.app, char, st, genre, meal["drink"], now,
                                               her_satiety=float(st["params"].get("satiety", 50)))
        x += fk + fr + fq + bore + pair + random.gauss(0.0, 0.15)
        bad = min((("koi+" if koi < p["koi"] else "koi-", fk), ("kara-" if kara > 0 else "kara+", fr), ("q", fq)),
                  key=lambda t: t[1])
        return x, bad[0] if bad[1] < -0.1 else "q"

    # ------------------------------------------------------------------ 受け止め
    def reception(self, char, st, level, meal, now):
        """手ごたえ (good / ok / bad) の受け止め. 性格・関係・状態・個体差でぶれる."""
        app = self.app
        pm = st["params"]
        tr = app.traits(char)
        carer = float(tr.get("carer", 0.4))
        pride = float(tr.get("pride", 0.0))
        grudge = float(tr.get("grudge", 1.0))
        poker = float(tr.get("poker", 1.0))
        aff = (float(pm.get("affection", 50)) - 50.0) / 50.0
        mood = float(pm.get("mood", 60))
        full = float(pm.get("satiety", 50))
        tired = float(pm.get("energy", 60)) < 25
        stage = app.bonds.stage(char["id"])
        close = {"known": 0.0, "contact": 0.2, "visit": 0.6, "live": 1.0}.get(stage, 0.2)
        first = not meal.get("served_before")
        sick = float(pm.get("health", 90)) < 50
        hungry = full < 30
        if level == "good":
            p_flat = 0.04 + (0.5 if full >= 85 else 0.0) + (0.3 if mood < 35 else 0.0) + (0.15 if tired else 0.0) \
                + max(0.0, -aff) * 0.2 - (0.2 if hungry else 0.0)
            return "flat" if random.random() < max(0.02, min(0.85, p_flat)) else "joy"
        if level == "ok":
            p_joy = 0.12 + (0.25 if first else 0.0) + (0.3 if sick else 0.0) + (0.25 if hungry else 0.0) + 0.15 * max(0.0, aff)
            p_flat = (0.35 if full >= 85 else 0.0) + (0.2 if mood < 35 else 0.0)
            u = random.random()
            return "joy" if u < min(0.6, p_joy) else "flat" if u < min(0.6, p_joy) + p_flat else "ok"
        w = {"touched": 0.15 + 0.35 * first + 0.45 * sick + 0.3 * max(0.0, aff) + 0.25 * carer + 0.15 * hungry,
             "polite": 0.15 + 0.35 * (1.0 - close) + 0.2 * carer + 0.25 * max(0.0, poker - 0.9),
             "honest": 0.1 + 0.35 * close + 0.15 * max(0.0, 1.0 - carer),
             "scorn": 0.03 + 0.5 * pride + 0.3 * (mood < 35) + 0.25 * max(0.0, grudge - 1.0) + 0.2 * max(0.0, -aff)
                      + 0.1 * (1.0 - close) - 0.2 * max(0.0, aff)}
        w = {kk: max(0.02, v) * random.uniform(0.7, 1.3) for kk, v in w.items()}
        return random.choices(list(w), list(w.values()))[0]

    # ------------------------------------------------------------------ 食べてもらう (engine.act から)
    def serve(self, char, st, meal, now):
        """作ってあげたご飯を食べてもらう: 反応 (override + taken の形. 効き目つき) を返す. 知った分・飽き・見立ても動かす."""
        app = self.app
        x, bad = self.flavor(char, st, meal, now)
        level = "good" if x >= 0.3 else "bad" if x <= -0.25 else "ok"
        k = self.known(st)
        meal = dict(meal, served_before=bool(k["served"]) or bool(st.get("cooked_for")))
        take = self.reception(char, st, level, meal, now)
        p = prefs(char)
        did = meal["did"]
        name = next(d[1] for d in body_mod.DISHES if d[0] == did)
        fp, _, call = app.pronouns(char)

        def line(key, **kw):
            t = app.persona_text(char, key) or LINES[key]
            for kk, v in dict(kw, fp=fp, call=call).items():
                t = t.replace("{%s}" % kk, v)
            return t

        if meal.get("stock"):                    # 作り置きを温めて出した (S77)
            text = "（作り置きの%sを温めて%s）「%s」" % (name, "二人で食べた" if meal.get("two") else "出した",
                                                line("cook." + take, fix=FIX[bad]))
        else:
            text = "（%sを二人で食べた）「%s」" % (name, line("cook." + take, fix=FIX[bad]))
        fx = dict(EFFECTS[take])
        hungry = float(st["params"].get("satiety", 50)) < 30
        if hungry and take in ("joy", "ok", "touched"):          # お腹がすいていたときのご飯は, よく効く
            fx["mood"] = fx.get("mood", 0) + 4
            fx["affection"] = fx.get("affection", 0) + 1
        fill = 50 * (0.8 if meal.get("fail") else 1.0)
        fx["satiety"] = fill
        fx["hydration"] = 10
        # 添えたお酒 (S95): 在庫から二人分まで使い, あなたの観測と相手の酔い・教わる場面へつなぐ
        pair_lines = []
        drink_kind = meal.get("drink")
        if drink_kind:
            from . import alcohol as alc_mod
            genre0 = next(d[4] for d in body_mod.DISHES if d[0] == did)
            iid = alc_mod.KIND_ITEM.get(drink_kind)
            grams = alc_mod.DRINKS[iid][1] if iid else 0
            her_got = False
            if iid and app.items.count(iid) > 0:
                app.items.add(iid, -1)
                her_got = True
            elif app.bonds.mode(char["id"]) == "visit" and alc_mod.can_drink(app, char, st):
                her_got = True                    # 相手の家なら相手の在庫から
            if her_got:
                if alc_mod.can_drink(app, char, st) or drink_kind == "nonalcohol":
                    alc_mod.add_her(app, char, st, grams, now)
                    alc_mod.apply_habit(app, char, st, now)
                term = alc_mod.pair_term(app, char, st, genre0, drink_kind, now,
                                         her_satiety=float(st["params"].get("satiety", 50)))
                if term >= 0.25:
                    pair_lines.append(alc_mod.line(app, char, "alc.pair_good"))
                elif term <= -0.25:
                    pair_lines.append(alc_mod.line(app, char, "alc.pair_bad"))
            if iid and app.items.count(iid) > 0:  # あなたも同じものを飲む (観測は飲む前の状態で)
                alc_mod.observe_pair(app, genre0, drink_kind, now)
                app.items.add(iid, -1)
                alc_mod.add_player(app, grams, now)
                alc_mod.note_player_drink(app, drink_kind, now, alone=False)
            taught = alc_mod.teach_pair(app, char, st, genre0, now)
            if taught:
                pair_lines.append(alc_mod.line(app, char, "alc.teach_pair", drink=alc_mod.KIND_LABEL[taught]))
        # 知る: 喜べば好物・好きな系統が, 正直に言えば味付けの好みが分かることがある. 気を遣われたら分からない
        notes = []
        if did in p["fav"] and take in ("joy", "flat", "ok", "touched"):
            if did in k["fav"]:                                   # 好物を覚えていて作った: 好印象の印になりうる (必ずではない)
                if random.random() < 0.6:
                    app.regard.sign(char, st, "cook_fav", now)
            elif random.random() < 0.7:
                self._learn(st, "fav", did)
                text += "「%s」" % line("cook.fav")
                notes.append("%sは%sの好物らしい" % (name, char.get("name", "")))
        if did in p["ng"] and take in ("honest", "scorn") and self._learn(st, "ng", did):
            notes.append("%sは%sの苦手なものらしい" % (name, char.get("name", "")))
        genre = next(d[4] for d in body_mod.DISHES if d[0] == did)
        gw = _word(p["genre"][genre])
        if gw and take in ("joy", "honest", "scorn") and random.random() < 0.35:
            self._learn(st, "genre", (genre, gw))
        if take == "honest" and bad in ("koi+", "koi-"):
            self._learn(st, "koi", _word(p["koi"]))
        if take == "honest" and bad in ("kara+", "kara-"):
            self._learn(st, "kara", _word(p["kara"]))
        if take == "joy" and random.random() < 0.3:              # 喜んだ味付け: いまの加減が好みに近いと分かる
            if abs(int(meal.get("koi", 0)) - p["koi"]) < 0.5:
                self._learn(st, "koi", int(meal.get("koi", 0)))
            if abs(int(meal.get("kara", 0)) - p["kara"]) < 0.5:
                self._learn(st, "kara", int(meal.get("kara", 0)))
        if take in ("polite", "honest", "scorn"):                 # 本音は見立てに残る (気を遣って言わなくても)
            app.regard.sign(char, st, "cook_bad", now)
        elif take == "touched":
            app.regard.sign(char, st, "cook_effort", now)
        k["served"].append({"t": now, "did": did})
        k["served"] = [s for s in k["served"] if now - float(s.get("t", 0)) < 14 * 86400][-20:]
        st["cooked_for"] = int(st.get("cooked_for", 0)) + 1
        app.trace.add("taste", "作ってあげた: %s → %s / %s" % (name, level, take), char["id"], now, x=round(x, 2), bad=bad)
        app.body.meal_note(char["id"], level)                 # 一緒に食べているなら, 食べながらの話に (engine.meal_with)
        for pl in pair_lines:
            text += "「%s」" % pl
        if notes:
            text += "\n（%s）" % "。".join(notes)
        return {"text": text, "override": True, "taken": True, "effects": fx, "pos": POS[take], "key": "_taste_" + take,
                "taste": {"level": level, "take": take, "dish": did}}

    # ------------------------------------------------------------------ 「何が好き？」と聞く
    def ask(self, cid, now=None):
        """好きな食べ物を聞く (作ってあげる献立の欄から. 一日に一度ほど). 仲が浅いと濁すこともある. 記録を返す."""
        app = self.app
        now = now or time.time()
        char, st = app.chars[cid], app.state(cid)
        k = self.known(st)
        if now - float(k.get("asked", 0)) < ASK_COOL:
            raise ValueError("さっき聞いたばかりです")
        if not app.bonds.together(cid):
            raise ValueError("そばにいるときに聞きます")
        k["asked"] = now
        p = prefs(char)
        close = {"known": 0.0, "contact": 0.25, "visit": 0.6, "live": 1.0}.get(app.bonds.stage(cid), 0.25)
        aff = float(st["params"].get("affection", 50))
        opts = []
        for d in p["fav"]:
            if d not in k["fav"]:
                opts.append(("fav", d))
        for g, v in p["genre"].items():
            if _word(v) and k["genre"].get(g) != _word(v):
                opts.append(("genre", (g, _word(v))))
        if k.get("koi") is None:
            opts.append(("koi", _word(p["koi"])))
        if k.get("kara") is None:
            opts.append(("kara", _word(p["kara"])))
        for d in p["ng"]:
            if d not in k["ng"]:
                opts.append(("ng", d))
        vague = not opts or random.random() > min(0.9, 0.35 + 0.4 * close + (aff - 50) / 150.0)
        dn = {d[0]: d[1] for d in body_mod.DISHES}
        if vague:                  # 答えは語尾なしの形 (性格ごとのセリフ taste.ask が「です」「かな」などで結ぶ)
            ans = "これといって好き嫌いはない" if opts else "前に話したので全部"
        else:
            what, val = random.choice(opts)
            self._learn(st, what, val)
            ans = {"fav": lambda v: "%sが好き" % dn[v],
                   "ng": lambda v: "%sはちょっと苦手" % dn[v],
                   "genre": lambda v: "%s%s" % (body_mod.GENRE_LABEL[v[0]], "が好き" if v[1] > 0 else "はあまり得意じゃない"),
                   "koi": lambda v: {1: "濃いめの味が好き", -1: "薄味が好き", 0: "味付けはふつうがいい"}[v],
                   "kara": lambda v: {1: "辛いのが好き", -1: "辛いのは苦手", 0: "辛さはふつうがいい"}[v]}[what](val)
        fp, _, call = app.pronouns(char)
        line = (app.persona_text(char, "taste.ask") or LINES["taste.ask"]).replace("{fp}", fp).replace("{call}", call).replace("{ans}", ans)
        e = app.note_entry(char, st, now, "_taste_ask", "好きな食べ物を聞いた", "🍽", "「%s」" % line)
        app.save_state(cid)
        return {"entry": e, "job": None, "llm_error": None, "menu": self.menu(cid)}

    # ------------------------------------------------------------------ 相手の家で台所を借りる
    def borrow(self, cid, now=None):
        """相手の家で台所を貸してもらえるか (慣れ・好意・機嫌・世話焼きで. 必ずではない). (貸す, ひと言の記録)."""
        app = self.app
        now = now or time.time()
        char, st = app.chars[cid], app.state(cid)
        pm = st["params"]
        fam, _ = app.athome.fam(cid, st, now)
        p = 0.25 + 0.55 * fam + (float(pm.get("affection", 50)) - 50) / 120.0 + (0.1 if float(pm.get("mood", 60)) >= 50 else -0.15) \
            - 0.25 * float(app.traits(char).get("pride", 0.0))
        ok = app.stay.staying(cid) or random.random() < max(0.08, min(0.95, p))
        fp, _, call = app.pronouns(char)
        key = "cook.borrow_ok" if ok else "cook.borrow_no"
        line = (app.persona_text(char, key) or LINES[key]).replace("{fp}", fp).replace("{call}", call)
        e = app.note_entry(char, st, now, "_borrow", "台所を借りる", "🍳", "「%s」" % line)
        app.save_state(cid)
        return ok, e
