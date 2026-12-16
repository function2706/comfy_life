"""お酒 (S86 = A80 段 1・S94 = 段 2・S95 = 段 3): 品の純アルコール・体質と好み・酔いの値・二日酔い・判断の低下・
自分で飲む (晩酌・交友・誘い)・約束を忘れる・深酒と口出し・終電・話題・ペアリング (相性表と見立て).

- 持つのは体内の量 (純アルコール g) だけ. キャラは st["drink"] = {g, t, peak, peak_day},
  あなたは player.json の drink (同じ形. 体質は「ふつう」固定で、心理の値は作らない).
- 段階は保存せず、その都度計算する: 実効 e = g ÷ 耐性. 数値は画面に出さない (言葉だけ).
- 体質と好み st["sake"] = {tol, like, habit, fav} は、初めて使うときに一度だけ決める (遡及).
  キャラ id のくじが主で、性格は平均を少し寄せるだけ (性格で決め打ちしない).
- 酔えば仲が深まる道は作らない. 効き目は値への一時的な掛け算と、場面の反応だけ.
"""
import hashlib
import random
import time
from datetime import datetime

# 品 id → (種類, 1 杯の純アルコール g, 店での 1 杯の値段)
DRINKS = {
    "beer": ("beer", 14, 550), "chuhai": ("chuhai", 14, 480), "highball": ("highball", 12, 520),
    "sake_bottle": ("sake", 22, 700), "wine_bottle": ("wine", 12, 800), "shochu_bottle": ("shochu", 14, 550),
    "nonalcohol": ("nonalcohol", 0, 380),
}
KINDS = ("beer", "chuhai", "highball", "sake", "wine", "shochu", "nonalcohol")
KIND_LABEL = {"beer": "ビール", "chuhai": "チューハイ", "highball": "ハイボール", "sake": "日本酒",
              "wine": "ワイン", "shochu": "焼酎", "nonalcohol": "ノンアルコール"}
# 店で頼める 1 杯 (id, 名前, 値段, 純アルコール g, 種類). 居酒屋・バーは全部、レストランは 1〜2 杯まで
SHOP_DRINKS = [("beer", "生ビール", 550, 14, "beer"), ("chuhai", "チューハイ", 480, 14, "chuhai"),
               ("highball", "ハイボール", 520, 12, "highball"), ("sake_cup", "日本酒", 700, 22, "sake"),
               ("wine_glass", "ワイン", 800, 12, "wine"), ("shochu_glass", "焼酎", 550, 14, "shochu"),
               ("nonalcohol", "ノンアルコール", 380, 0, "nonalcohol"),
               ("softdrink", "ソフトドリンク", 350, 0, "nonalcohol")]
DRINK_PLACES = ("izakaya", "bar", "restaurant")     # お酒を頼める店
RESTAURANT_MAX = 2                                  # レストランで頼める杯数の上限 (一人あたり)

TOL = ("strong", "normal", "weak", "none")          # 体質: 強い / ふつう / 弱い / 飲めない
DECAY = {"strong": 9.0, "normal": 7.0, "weak": 5.0, "none": 4.0}        # 抜ける速さ (g/時)
RESIST = {"strong": 1.4, "normal": 1.0, "weak": 0.6, "none": 0.3}       # 耐性 (実効 e = g ÷ これ)
STAGE_WORD = ("", "ほろ酔い", "酔っている", "泥酔", "つぶれている")
STAGE_EDGE = (10.0, 30.0, 60.0, 90.0)               # 実効 e の境目
HABITS = ("same", "cheerful", "clingy", "cry", "tangle", "sleep")      # 酒癖
STOP_LINE = (30.0, 60.0, 90.0)                     # 自分で止める線 (実効 e. 真面目 / ふつう / 止めない)
# あなたが酔ったときの倍率 (段階 0〜4): 料理・仕事・研鑽の出来 / 衝動買いの率
PLAYER_MULT = (1.0, 0.95, 0.85, 0.7, 0.5)
IMPULSE_MULT = (1.0, 1.3, 2.0, 3.0, 3.0)
# 段 2: 深酒の線 (直近 7 日の純アルコール g. ビール 20 杯ぶんほどで「多い人」)
HEAVY_WEEK_G = 280.0
FORGET_P = {2: 0.25, 3: 0.6, 4: 0.9}               # 酔ってした約束を起きたときに忘れる見込み (体質「弱い」は ×1.2)
KIND_ITEM = {"beer": "beer", "chuhai": "chuhai", "highball": "highball", "sake": "sake_bottle",
             "wine": "wine_bottle", "shochu": "shochu_bottle", "nonalcohol": "nonalcohol"}

LINES = {
    "alc.toast": "乾杯。……ふふ、いい夜ですね。",
    "alc.tipsy": "なんだか、ふわふわしてきました……。",
    "alc.drunk_same": "……あれ、ちょっと回ってきたかも。",
    "alc.drunk_cheerful": "あはは、楽しくなってきちゃった！",
    "alc.drunk_clingy": "ねえ、もっと近くにいて……？",
    "alc.drunk_cry": "……なんでか、涙が出てきちゃう……。",
    "alc.drunk_tangle": "ねえ、聞いてる？ ちゃんと聞いてよ。",
    "alc.drunk_sleep": "……眠い……ちょっとだけ、目を閉じてもいい……？",
    "alc.refuse_none": "ごめんなさい、{fp}はお酒が飲めないんです。ノンアルで付き合いますね。",
    "alc.refuse_minor": "まだ飲めないんです。……ソフトドリンクで乾杯しましょう。",
    "alc.hangover": "頭が痛い……昨日のお酒、残ってます……。",
    "alc.care_her": "大丈夫ですか……？ お水、持ってきますね。",
    "alc.care_me": "……ありがとう。少し横にならせて……。",
    "alc.mishear": "え？ ……ああ、聞き間違えました。ごめんなさい。",
    "alc.empty_reply": "うんうん……（上の空で頷いている）",
    "alc.player_drunk": "大丈夫ですか？ 顔、真っ赤ですよ。",
    "alc.solo": "……ふふ、昨日の夜、ちょっと一人で飲んじゃいました。",
    "alc.forgot": "ごめんなさい……酔って決めた約束、すっかり忘れてました……。",
    "alc.forgot_remind": "え？ ……あ、そうだった。ごめんなさい、思い出しました。",
    "alc.remind_ok": "うん、覚えてますよ。楽しみにしてます。",
    "alc.heavy_comment": "ねえ、最近お酒の量、多くないですか？ 体が心配です。",
    "alc.heavy_calm": "……うん、言われてみれば。少し控えますね。",
    "alc.heavy_pushback": "……そんなに飲んでませんよ。ほっといてください。",
    "alc.last_train": "あ……終電、行っちゃいましたね。どうしましょう……。",
    "alc.topic_like": "お酒の話？ いいですね、もっと聞かせてください。",
    "alc.topic_social": "へえ、そうなんですね。……付き合い程度ですけど、話は聞きますよ。",
    "alc.topic_no": "……お酒の話ですか。あんまり、興味はないです。",
    "alc.topic_minor": "……お酒の話は、まだよく分からないです。",
    "alc.pair_good": "あ、これ合いますね。選んでくれてありがとう。",
    "alc.pair_bad": "……うーん、この組み合わせは、ちょっと合わないかも。",
    "alc.recommend_yes": "じゃあ、それにしてみます。合うといいな。",
    "alc.recommend_no": "……今日はいいです。別のものにします。",
    "alc.teach_pair": "これには{drink}が合うんですよ。今度、試してみてください。",
}
SCENE_LABEL = {
    "alc.toast": "お酒で乾杯する",
    "alc.tipsy": "ほろ酔いになってきた",
    "alc.drunk_same": "酔ってきた（酒癖: 変わらない）",
    "alc.drunk_cheerful": "酔ってきた（酒癖: 陽気になる）",
    "alc.drunk_clingy": "酔ってきた（酒癖: 甘える）",
    "alc.drunk_cry": "酔ってきた（酒癖: 泣く）",
    "alc.drunk_tangle": "酔ってきた（酒癖: 絡む）",
    "alc.drunk_sleep": "酔ってきた（酒癖: 寝る）",
    "alc.refuse_none": "飲めない・飲まないので、お酒を断る",
    "alc.refuse_minor": "20歳未満なので、お酒を断る",
    "alc.hangover": "二日酔いでつらそう",
    "alc.care_her": "酔ったあなたを介抱する",
    "alc.care_me": "酔って介抱される",
    "alc.mishear": "酔って聞き違える・空返事をする",
    "alc.empty_reply": "酔って空返事をする",
    "alc.player_drunk": "酔ったあなたへの反応",
    "alc.solo": "一人で晩酌したあと、会ったとき・連絡で様子が伝わる",
    "alc.forgot": "酔ってした約束を忘れていて、来なかったあとで謝る",
    "alc.forgot_remind": "忘れていた約束を、念押しされて思い出す",
    "alc.remind_ok": "約束を念押しされて、覚えていると返す",
    "alc.heavy_comment": "あなたの深酒に気づいて口を出す",
    "alc.heavy_calm": "深酒を言われて、控えると受け入れる",
    "alc.heavy_pushback": "深酒を言われて、反発する",
    "alc.last_train": "店で飲んでいて終電を逃した",
    "alc.topic_like": "お酒の話題に乗る（好き）",
    "alc.topic_social": "お酒の話題への反応（付き合い程度）",
    "alc.topic_no": "お酒の話題への反応（飲まない）",
    "alc.topic_minor": "お酒の話題への反応（20歳未満）",
    "alc.pair_good": "合うお酒を添えられて喜ぶ",
    "alc.pair_bad": "合わないお酒を添えられて、いまいちと言う",
    "alc.recommend_yes": "外食で勧められたお酒を受ける",
    "alc.recommend_no": "外食で勧められたお酒を断る",
    "alc.teach_pair": "合うお酒を教えてくれる（{drink} は種類の名前）",
}


def _rng(cid, salt):
    h = hashlib.md5(("%s:%s" % (cid, salt)).encode()).hexdigest()
    return random.Random(int(h[:12], 16))


def _pick(rng, weights):
    """weights: [(値, 重み)] から 1 つ. 重みが全部 0 以下なら先頭."""
    tot = sum(max(0.0, w) for _v, w in weights)
    if tot <= 0:
        return weights[0][0]
    x = rng.random() * tot
    for v, w in weights:
        x -= max(0.0, w)
        if x <= 0:
            return v
    return weights[-1][0]


def profile(app, char, st):
    """体質と好み (st["sake"]). 無ければ一度だけ決めて保存する (遡及. 二重に決めない)."""
    s = st.get("sake")
    if isinstance(s, dict) and s.get("tol") in TOL:
        if "stress_drink" not in s:      # 段 2 で足した値: やけ酒をする人か (個体のくじ主・性格は平均を寄せるだけ)
            tr0 = app.traits(char) or {}
            p0 = 0.30 + 0.02 * float(tr0.get("play", 0) or 0) - 0.015 * float(tr0.get("manners", 0) or 0)
            s["stress_drink"] = _rng(char.get("id", ""), "sake2").random() < max(0.05, min(0.7, p0))
        return s
    tr = app.traits(char) or {}
    # 性格は平均を少し寄せるだけ: manners (真面目さ)・approach (人付き合い)・modesty などが傾き
    manners = float(tr.get("manners", 0) or 0)
    approach = float(tr.get("approach", 1) or 1)
    rng = _rng(char.get("id", ""), "sake")
    tol = _pick(rng, [("strong", 0.22), ("normal", 0.45), ("weak", 0.23), ("none", 0.10)])
    like_w = [("like", 0.38 + 0.08 * (approach - 1)), ("social", 0.42), ("no", 0.20 + 0.02 * manners)]
    like = "no" if tol == "none" and rng.random() < 0.7 else _pick(rng, like_w)
    habit = _pick(rng, [("same", 0.30), ("cheerful", 0.22), ("clingy", 0.16),
                        ("cry", 0.10), ("tangle", 0.10), ("sleep", 0.12)])
    fav = _pick(rng, [(k, 1.0) for k in KINDS if k != "nonalcohol"])
    # 自分で止める線: 真面目な人ほど低く、個体差で散らす
    stop = STOP_LINE[0] if (manners >= 4 and rng.random() < 0.7) else \
        STOP_LINE[2] if (manners <= -3 and rng.random() < 0.5) else STOP_LINE[1]
    p_sd = 0.30 + 0.02 * float(tr.get("play", 0) or 0) - 0.015 * manners
    stress_drink = _rng(char.get("id", ""), "sake2").random() < max(0.05, min(0.7, p_sd))
    s = {"tol": tol, "like": like, "habit": habit, "fav": fav, "stop": stop, "stress_drink": stress_drink}
    st["sake"] = s
    return s


def minor(char):
    """20 歳未満か (circle._minor と同じ判定)."""
    try:
        return int(char.get("age") or 99) < 20
    except (TypeError, ValueError):
        return False


def can_drink(app, char, st):
    """お酒 (アルコール) を飲めるか. 20 歳未満・飲まない人は飲めない."""
    if minor(char):
        return False
    s = profile(app, char, st)
    return s.get("like") != "no" and s.get("tol") != "none"


def _decay(rec, tol, now):
    """時刻 now までの抜けを引いた量 g (記録は書き換えない)."""
    if not isinstance(rec, dict):
        return 0.0
    g = float(rec.get("g", 0) or 0)
    t = float(rec.get("t", now) or now)
    if now > t:
        g -= DECAY.get(tol, 7.0) * (now - t) / 3600.0
    return max(0.0, g)


def effective(rec, tol, now=None):
    """実効 e (g ÷ 耐性). 段階の判定はこれで."""
    now = now or time.time()
    return _decay(rec, tol, now) / RESIST.get(tol, 1.0)


def stage_of(e):
    s = 0
    for edge in STAGE_EDGE:
        if e >= edge:
            s += 1
    return s


def her_stage(app, char, st, now=None):
    now = now or time.time()
    return stage_of(effective(st.get("drink"), profile(app, char, st)["tol"], now))


def her_effective(app, char, st, now=None):
    now = now or time.time()
    return effective(st.get("drink"), profile(app, char, st)["tol"], now)


def player_rec(app):
    ps = app.life.player_state()
    d = ps.setdefault("drink", {"g": 0.0, "t": 0.0, "peak": 0.0, "peak_day": ""})
    return d


def player_stage(app, now=None):
    now = now or time.time()
    return stage_of(effective(player_rec(app), "normal", now))


def player_effective(app, now=None):
    now = now or time.time()
    return effective(player_rec(app), "normal", now)


def _add(rec, tol, grams, now):
    """量を足す (抜けた分を先に引いてから. 二重に引かないよう t を進める)."""
    g = _decay(rec, tol, now) + max(0.0, float(grams))
    day = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
    peak = float(rec.get("peak", 0) or 0) if rec.get("peak_day") == day else 0.0
    rec.update(g=round(g, 2), t=now, peak=round(max(peak, g), 2), peak_day=day)
    return rec


def add_her(app, char, st, grams, now=None):
    now = now or time.time()
    rec = st.setdefault("drink", {"g": 0.0, "t": now, "peak": 0.0, "peak_day": ""})
    out = _add(rec, profile(app, char, st)["tol"], grams, now)
    record_week(st.setdefault("drink_week", {}), grams, now)     # 深酒の判定用 (段 2)
    return out


def add_player(app, grams, now=None):
    now = now or time.time()
    out = _add(player_rec(app), "normal", grams, now)
    record_week(app.life.player_state().setdefault("drink_week", {}), grams, now)
    return out


def hangover_e(rec, tol, now):
    """起きたとき: 前の夜の peak の実効 e (二日酔いの判定用). peak が今日の分なら 0."""
    if not isinstance(rec, dict):
        return 0.0
    day = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
    if rec.get("peak_day") in ("", day):
        return 0.0
    return float(rec.get("peak", 0) or 0) / RESIST.get(tol, 1.0)


def hangover_amount(e):
    """二日酔いの重さ (health / energy から引く量). e < 30 なら 0."""
    if e < 30:
        return 0.0
    return min(20.0, (e - 25.0) / 2.0)


def mishear_p(stage):
    """噛み合わなさの見込み (段階 2 で 0.1、3 で 0.3、4 で 0.5)."""
    return {0: 0.0, 1: 0.0, 2: 0.1, 3: 0.3, 4: 0.5}.get(int(stage), 0.0)


def caution_mult(stage):
    """誘い・お願いを受ける慎重さの倍率 (1 − 0.15 × 段階)."""
    return max(0.2, 1.0 - 0.15 * int(stage))


def caution_term(app, char, st, caution, denom, now=None):
    """受ける見込みの中の慎重さの項 (caution ÷ denom) に、酔いの倍率を掛けたもの (S86).
    素面では元の項そのまま. 誘い・今から・手伝い・家を訪ねる・罰ゲームの乗り気で共通に使う."""
    return float(caution or 0) / float(denom) * caution_mult(her_stage(app, char, st, now))


# 酒癖の振れ幅 (段階 2 以上で、段階に比例して効く. 段階 1 はほろ酔いの共通の効き目だけ)
HABIT_EFFECTS = {
    "same": {},
    "cheerful": {"mood": 2.0, "stress": -2.0},
    "clingy": {"loneliness": -3.0, "affection": 0.5},
    "cry": {"mood": -2.0, "stress": 2.0},
    "tangle": {"mood": -1.5, "stress": 2.0, "affection": -0.5},
    "sleep": {"energy": -3.0, "sleepiness": 4.0},
}


def habit_effects(habit, stage):
    """酒癖の向きの効き目. 段階 2 未満は無し、段階に比例する (段の足し算にしない)."""
    if int(stage) < 2:
        return {}
    k = float(stage) / 2.0
    return {pid: dv * k for pid, dv in HABIT_EFFECTS.get(habit, {}).items()}


def apply_habit(app, char, st, now=None):
    """酒癖の振れ幅を値に入れる. 好感度・信頼は bonds.realize を通す
    (酔えば必ず仲が深まる道は作らない. 繰り返し・その日の上限も realize のとおり)."""
    now = now or time.time()
    eff = habit_effects(profile(app, char, st).get("habit", "same"), her_stage(app, char, st, now))
    if not eff:
        return {}
    eff, _note = app.bonds.realize(char, st, eff, "_alc_habit", now)
    return app.apply_effects(st, eff, now)


def length_mult(stage):
    """いられる時間の長さの倍率 (1 + 0.15 × 段階)."""
    return 1.0 + 0.15 * int(stage)


def time_shift_min(stage, rng=random):
    """時刻を聞かれたときの答えのずれ (分. ±(段階 × 20))."""
    span = int(stage) * 20
    return rng.randint(-span, span) if span else 0


def prompt_tags(stage):
    """画像プロンプトに足す語 (段階 1 以上は頬の赤み、3 以上はふらつき)."""
    if stage >= 3:
        return "flushed cheeks, drunk, unsteady"
    if stage >= 1:
        return "flushed cheeks, tipsy"
    return ""


def line(app, char, key, **kw):
    t = app.persona_text(char, key) or LINES[key]
    try:
        fp, _sp, call = app.pronouns(char)
    except Exception:                                   # noqa: BLE001
        fp, call = "私", ""
    for k, v in dict(kw, fp=fp, call=call, name=char.get("name", "")).items():
        t = t.replace("{%s}" % k, str(v))
    return t


def drunk_line_key(app, char, st, now=None):
    """いまの段階・酒癖に合うセリフのキー (しらふなら None)."""
    stage = her_stage(app, char, st, now)
    if stage <= 0:
        return None
    if stage == 1:
        return "alc.tipsy"
    return "alc.drunk_" + profile(app, char, st).get("habit", "same")


def her_cups(app, char, st, now=None, pace=1.0):
    """一緒に飲むとき、相手が飲む杯数 (like・体質・気分・止める線で決まる. あなたのペースに合わせる人もいる).
    pace: あなたの杯数. 飲めない・飲まない・20 歳未満は 0 (ノンアルで付き合う)."""
    if not can_drink(app, char, st):
        return 0
    s = profile(app, char, st)
    now = now or time.time()
    e = her_effective(app, char, st, now)
    if e >= float(s.get("stop", 60)):
        return 0
    base = {"like": 2.2, "social": 1.2}.get(s.get("like"), 0.0)
    mood = float(st["params"].get("mood", 50))
    base *= 0.7 + 0.6 * mood / 100.0
    if _rng(char.get("id", ""), "pace").random() < 0.35:      # あなたのペースに合わせる人
        base = 0.5 * base + 0.5 * float(pace)
    cups = int(round(base * random.uniform(0.6, 1.4)))
    # 止める線を越えない杯数まで (1 杯 14g 目安)
    room = (float(s.get("stop", 60)) - e) * RESIST[s["tol"]] / 14.0
    return max(0, min(cups, int(room) if room >= 1 else (1 if room > 0.3 else 0)))


def shop_drink(did):
    return next((d for d in SHOP_DRINKS if d[0] == did), None)


def her_shop_drink(app, char, st, place, now=None):
    """店で相手が頼む 1 杯 (飲めない・飲まない・20 歳未満はノンアル / ソフトドリンク. 止める線なら水代わりのソフト)."""
    now = now or time.time()
    if minor(char):
        return shop_drink("softdrink")
    s = profile(app, char, st)
    if s.get("like") == "no" or s.get("tol") == "none" or her_effective(app, char, st, now) >= float(s.get("stop", 60)):
        return shop_drink("nonalcohol")
    fav = s.get("fav")
    cands = [d for d in SHOP_DRINKS if d[4] != "nonalcohol"]
    weights = [(d, 3.0 if d[4] == fav else 1.0) for d in cands]
    return _pick(random, weights)


def daily(app, char, st, t):
    """日付が変わったとき: 前の夜の peak で二日酔い (health / energy / mood). 一度だけ (peak_day を進める).
    酔ってした約束を忘れる判定 (段 2) もここ (起きたときの近似)."""
    process_forgot(app, char, st, t)
    rec = st.get("drink")
    if not isinstance(rec, dict):
        return 0.0
    tol = profile(app, char, st)["tol"]
    e = hangover_e(rec, tol, t)
    amt = hangover_amount(e)
    if amt > 0:
        app.apply_effects(st, {"health": -amt, "energy": -amt, "mood": -3}, t)
        rec["peak_day"] = datetime.fromtimestamp(t).strftime("%Y-%m-%d")
        rec["peak"] = 0.0   # 昨夜の peak を残すと、翌日も同じ peak で二日酔いが繰り返す
        # 二日酔いのひと言は、その日に初めて会ったときに言う (日付が変わった瞬間は寝ていることが多い)
        st["hangover"] = {"day": rec["peak_day"], "shown": False}
    return amt


def hangover_today(st, now=None):
    now = now or time.time()
    h = st.get("hangover") or {}
    return h.get("day") == datetime.fromtimestamp(now).strftime("%Y-%m-%d")


def maybe_hangover_line(app, char, st, now=None):
    """二日酔いの日に初めて一緒にいるとき、二日酔いのひと言を 1 回だけ出す. 出したらその記録を返す."""
    now = now or time.time()
    h = st.get("hangover") or {}
    if not hangover_today(st, now) or h.get("shown"):
        return None
    if not app.bonds.together(char["id"], now):
        return None
    h["shown"] = True
    st["hangover"] = h
    return app.note_entry(char, st, now, "_alc_hangover", "二日酔い", "🍺",
                          "「%s」" % line(app, char, "alc.hangover"))


# ================================================================ 段 2 (S94)
# キャラが自分で飲む (晩酌・交友・誘い)・約束を忘れる・深酒と口出し・終電・話題・ペアリング (相性表と見立て).
# 依存・離脱・断酒は作らない (設計どおり. 「飲んだ量の習慣」まで).

def _day(t):
    return datetime.fromtimestamp(t).strftime("%Y-%m-%d")


def record_week(week, grams, now):
    """直近 7 日の飲んだ量 {日付: g} に足す. 古い日は落とす (14 日ぶんだけ残す)."""
    if not isinstance(week, dict) or float(grams or 0) <= 0:
        return week
    week[_day(now)] = round(float(week.get(_day(now), 0) or 0) + float(grams), 1)
    keep = {_day(now - i * 86400) for i in range(14)}
    for k in list(week):
        if k not in keep:
            week.pop(k, None)
    return week


def week_total(week, now=None, days=7):
    """直近 days 日 (今日を含む) の純アルコール g."""
    now = now or time.time()
    if not isinstance(week, dict):
        return 0.0
    return round(sum(float(week.get(_day(now - i * 86400), 0) or 0) for i in range(days)), 1)


def heavy_over(total):
    """深酒の度合い: 直近 7 日量が線 (HEAVY_WEEK_G) をどれだけ越えているか (割合. 越えていなければ負)."""
    return float(total or 0) / HEAVY_WEEK_G - 1.0


def her_week(app, char, st, now=None):
    return week_total(st.get("drink_week"), now)


def player_week(app, now=None):
    return week_total(app.life.player_state().get("drink_week"), now)


def care_factor(app, char, st, now=None):
    """深酒で体調を崩しやすくなる倍率 (care.rate に掛ける). 量に比例して 1.0 → 1.3 (線の半分から効き始め、線で 1.3)."""
    total = her_week(app, char, st, now)
    return 1.0 + 0.3 * min(1.0, max(0.0, (total - HEAVY_WEEK_G / 2.0) / (HEAVY_WEEK_G / 2.0)))


def _her_pay(app, st, amount):
    """相手のお金から払う (足りる分だけ). 払った額を返す."""
    hm = app.life.her_money(st)
    paid = max(0, min(int(amount), int(hm.get("a", 0))))
    hm["a"] = int(hm.get("a", 0)) - paid
    return paid


def solo_probability(app, char, st, now=None):
    """晩酌をする見込み (その日の夜に 1 回だけ引く). like「好き」は週 4 日・「付き合い程度」は週 1 日ほど.
    個体差で散らし、ストレスが高い夜はやけ酒をする人だけ上がる. 言われて控えている間は下がる."""
    now = now or time.time()
    if not can_drink(app, char, st):
        return 0.0
    s = profile(app, char, st)
    base = {"like": 4.0 / 7.0, "social": 1.0 / 7.0}.get(s.get("like"), 0.0)
    if base <= 0:
        return 0.0
    base *= 0.6 + 0.8 * _rng(char.get("id", ""), "solo").random()      # 個体差 (同じ性格でも幅がある)
    stress = float(st["params"].get("stress", 0) or 0)
    if s.get("stress_drink") and stress >= 60:
        base += 0.25 * min(1.0, (stress - 60.0) / 40.0)                # やけ酒: ストレスに比例して増える
    if float(st.get("alc_calm_until", 0) or 0) > now:                  # 深酒を言われて控えている
        base *= 0.4
    return max(0.0, min(0.95, base))


def solo_cups(app, char, st, now=None):
    """晩酌の杯数 (1〜3 杯. ストレス 60 以上でやけ酒をする人は +2 杯. 止める線は越えない)."""
    now = now or time.time()
    s = profile(app, char, st)
    cups = random.randint(1, 3) if s.get("like") == "like" else random.randint(1, 2)
    stress = float(st["params"].get("stress", 0) or 0)
    if s.get("stress_drink") and stress >= 60:
        cups += 2
    if float(st.get("alc_calm_until", 0) or 0) > now:
        cups = max(1, cups - 1)
    e = her_effective(app, char, st, now)
    room = (float(s.get("stop", 60)) - e) * RESIST[s["tol"]] / 14.0
    return max(0, min(cups, int(room) if room >= 1 else 0))


def stock_cups(app):
    """あなたの家にあるお酒の杯数 (ノンアルは除く)."""
    return sum(app.items.home_count(iid) for iid in DRINKS if iid != "nonalcohol")


def _take_stock(app, fav_kind, cups):
    """家の在庫から cups 杯ぶん取る (好きな種類から). (取れた杯数, 純アルコール g) を返す."""
    order = [KIND_ITEM.get(fav_kind)] + [iid for iid in
             ("beer", "chuhai", "highball", "shochu_bottle", "wine_bottle", "sake_bottle")]
    got, grams = 0, 0.0
    for iid in dict.fromkeys(x for x in order if x and x != "nonalcohol"):
        while got < cups and app.items.home_count(iid) > 0:
            app.items.home_add(iid, -1)
            got += 1
            grams += DRINKS[iid][1]
    return got, grams


# ---------------------------------------------------------------- ペアリング (S95)
# 料理の系統 (body.GENRE_LABEL) × お酒の種類 (ノンアル除く) の本当の相性 c (-1〜+1). あなたには見えない.
PAIR_C = {
    "easy": {"beer": 0.3, "chuhai": 0.4, "highball": 0.3, "sake": -0.2, "wine": -0.1, "shochu": 0.1},
    "wa":   {"beer": 0.2, "chuhai": 0.0, "highball": -0.1, "sake": 0.8, "wine": -0.3, "shochu": 0.5},
    "yo":   {"beer": 0.2, "chuhai": -0.2, "highball": 0.1, "sake": -0.4, "wine": 0.8, "shochu": -0.3},
    "chu":  {"beer": 0.7, "chuhai": 0.5, "highball": 0.6, "sake": -0.2, "wine": -0.4, "shochu": 0.3},
    "men":  {"beer": 0.4, "chuhai": 0.2, "highball": 0.2, "sake": 0.1, "wine": -0.2, "shochu": 0.0},
}
PAIR_FULL_W = 20.0          # 出し方の「満ち」: 確かさ w がこれで満ちる (設計に値が無いのでここで決める)
PAIR_WORD_W = 4.0           # 確かさがこれ未満の間は「よく分からない」


def pair_c(genre, kind, char=None, st=None, app=None):
    """本当の相性 c. 相手の好きな種類なら上乗せする (もてなしの効き目だけに使う. 見立てには入れない)."""
    c = (PAIR_C.get(genre) or {}).get(kind)
    if c is None:
        return None
    if app is not None and char is not None and st is not None:
        if profile(app, char, st).get("fav") == kind:
            c += 0.3
    return max(-1.0, min(1.0, c))


def pair_rec(app):
    """あなたの見立て player.json の pairing = {"系統|種類": {m, w}}. 遡及はしない (空から)."""
    return app.life.player_state().setdefault("pairing", {})


def pair_sigma(app, now=None):
    """観測のばらつき σ. 泥酔以上は None (数えない). 状態は body.state_factor と共通."""
    now = now or time.time()
    stf = app.body.state_factor(now)
    if stf["pair_mult"] is None:
        return None
    skill = app.life.skill("cook")
    return 0.5 * (1.3 - 0.8 * skill / 100.0) * stf["pair_mult"]


def observe_pair(app, genre, kind, now=None, sigma=None, bias=None, center=None):
    """ご飯とお酒を同じ食事で取ったときの観測を 1 つ見立てに入れる.
    観測 = c + 偏り + 揺らぎ (揺らぎは σ の正規分布). 重み 1/σ² で平均する.
    center を渡すと教わる観測 (相手の舌) として、その値を中心にする. 泥酔では数えない."""
    now = now or time.time()
    if genre not in PAIR_C or kind not in PAIR_C[genre]:
        return None
    if sigma is None:
        sigma = pair_sigma(app, now)
        if sigma is None:
            return None
        bias = app.body.state_factor(now)["pair_bias"] if bias is None else bias
    else:
        bias = 0.0 if bias is None else bias
    c = PAIR_C[genre][kind] if center is None else center
    obs = c + bias + random.gauss(0.0, sigma)
    w = 1.0 / (sigma * sigma)
    rec = pair_rec(app)
    key = genre + "|" + kind
    cur = rec.get(key) or {"m": 0.0, "w": 0.0}
    tot = float(cur.get("w", 0) or 0) + w
    cur = {"m": round((float(cur.get("m", 0) or 0) * float(cur.get("w", 0) or 0) + obs * w) / tot, 4),
           "w": round(tot, 4)}
    rec[key] = cur
    return cur


def pair_word(app, genre, kind):
    """画面の言葉: 見立て (m/w) からだけ出す. 本当の c は出さない. 相性の無い種類 (ノンアル等) は空."""
    if kind not in (PAIR_C.get(genre) or {}):
        return ""
    cur = pair_rec(app).get(genre + "|" + kind) or {}
    if float(cur.get("w", 0) or 0) < PAIR_WORD_W:
        return "よく分からない"
    m = float(cur.get("m", 0) or 0)
    return "合う気がする" if m >= 0.25 else "いまいちな気がする" if m <= -0.25 else "悪くない"


def observe_pair_meal(app, genre, kind, meal_t, now=None):
    """同じ食事で同じ種類を何杯飲んでも、観測は 1 食事 1 種類 1 つまで (外食と同じ扱い. S95 精査).
    meal_t が無ければふつうに観測する."""
    if meal_t:
        seen = app.life.player_state().setdefault("pair_meal_seen", [])
        key = [round(float(meal_t), 1), kind]
        if key in seen:
            return None
        seen.append(key)
        del seen[:-20]
    return observe_pair(app, genre, kind, now)


def pair_words(app, genre):
    return {kind: pair_word(app, genre, kind) for kind in PAIR_C.get(genre, {})}


def pair_serve_factor(app, genre, kind):
    """出し方 = 0.4 + 0.3×min(1, w/満ち) + 0.3×料理スキル/100."""
    w = float((pair_rec(app).get(genre + "|" + kind) or {}).get("w", 0) or 0)
    return 0.4 + 0.3 * min(1.0, w / PAIR_FULL_W) + 0.3 * app.life.skill("cook") / 100.0


def pair_term(app, char, st, genre, kind, now=None, her_satiety=None):
    """もてなしの手ごたえへのペアリングの項. 効くのは本当の c × 出し方 (見立てではない).
    飲まない・20歳未満に添えると下げる. 相手が満腹か酔っている以上なら半分、泥酔なら 0."""
    now = now or time.time()
    if kind == "nonalcohol":
        return 0.0
    if minor(char) or profile(app, char, st).get("like") == "no":
        return -0.35
    c = pair_c(genre, kind, char, st, app)
    if c is None:
        return 0.0
    term = c * pair_serve_factor(app, genre, kind)
    stage = her_stage(app, char, st, now)
    if stage >= 3:
        return 0.0
    if (stage >= 2) or (her_satiety is not None and her_satiety > 85):
        term *= 0.5
    return term


def teach_pair(app, char, st, genre, now=None):
    """酒好きの相手が合うお酒を教えてくれることがある. 相手の舌での観測 1 つとして見立てに入る
    (σ は好き度で決まり、好きな人ほど小さい. 相手も間違える). 教えた種類を返す. 無ければ None."""
    now = now or time.time()
    if not can_drink(app, char, st) or genre not in PAIR_C:
        return None
    if her_stage(app, char, st, now) >= 3:
        return None                     # 泥酔の教えは当てにならないので、観測には入れない
    s = profile(app, char, st)
    if s.get("like") not in ("like", "social"):
        return None
    p = 0.35 if s.get("like") == "like" else 0.12
    if random.random() >= p:
        return None
    # 相手は自分の舌 (c + 自分の揺らぎ) で一番合うと思う種類を言う. 好きな種類は少し寄る
    best = max(PAIR_C[genre], key=lambda k: PAIR_C[genre][k] + (0.2 if s.get("fav") == k else 0.0)
               + random.gauss(0.0, 0.35))
    sigma = 0.35 if s.get("like") == "like" else 0.6
    observe_pair(app, genre, best, now, sigma=sigma)
    return best


def note_player_drink(app, kind, now=None, alone=False):
    """あなたが飲んだ記録と話題 (S95): 初めての種類・一人で晩酌したことが話題のたくわえに入る."""
    now = now or time.time()
    if kind not in KINDS or kind == "nonalcohol":
        return None
    ps = app.life.player_state()
    seen = ps.setdefault("drink_kinds", [])
    first = kind not in seen
    if first:
        seen.append(kind)
    try:
        if first:
            app.topics.add("alcohol", "初めて%sを飲んだ話" % KIND_LABEL[kind], ["alcohol"], now)
        elif alone:
            app.topics.add("alcohol", "一人で晩酌した話", ["alcohol"], now)
    except Exception:                                   # noqa: BLE001 話題のたくわえが無くても飲むこと自体は止めない
        pass
    return first


def step(app, char, st, t, ctx=None):
    """5 分ごと (life.step): 在宅の夜 19〜23 時に晩酌するか、その日に 1 回だけ引く.
    一緒にいる・外出中・就寝中・手が離せないときは引かない (その夜の分は流れる).
    同居ならあなたの家の在庫から飲んで減らし、無ければ自分のお金で買ってくる.
    あなたに見えるのは、会ったときの様子 (maybe_solo_line) と連絡の文面 (solo_tell) だけ."""
    dt = datetime.fromtimestamp(t)
    if not (19 <= dt.hour < 23):
        return None
    day = _day(t)
    if st.get("alc_solo_day") == day:
        return None
    ctx = ctx or {}
    if ctx.get("away") or ctx.get("asleep") or ctx.get("busy"):
        return None
    if app.bonds.together(char["id"], t):
        return None
    if not can_drink(app, char, st):
        st["alc_solo_day"] = day
        return None
    st["alc_solo_day"] = day
    if random.random() >= solo_probability(app, char, st, t):
        return None
    cups = solo_cups(app, char, st, t)
    if cups <= 0:
        return None
    s = profile(app, char, st)
    fav_item = KIND_ITEM.get(s.get("fav"), "beer")
    grams_per = DRINKS[fav_item][1]
    price = DRINKS[fav_item][2]
    got, grams = (0, 0.0)
    if app.bonds.living() == char["id"]:                               # 同居: 家の在庫から
        got, grams = _take_stock(app, s.get("fav"), cups)
    bought = cups - got
    if bought > 0:                                                     # 足りない分は自分のお金で買ってくる
        afford = int(app.life.her_money(st).get("a", 0)) // max(1, price)
        bought = min(bought, afford)
        _her_pay(app, st, bought * price)
        grams += bought * grams_per
    cups = got + bought
    if cups <= 0:
        return None
    add_her(app, char, st, grams, t)
    apply_habit(app, char, st, t)
    if s.get("fav"):
        app.apply_effects(st, {"mood": 1, "stress": -2}, t)
    st["alc_solo"] = {"day": day, "t": t, "cups": cups, "kind": s.get("fav"), "shown": False}
    trace = getattr(app, "trace", None)
    if trace:
        trace.add("alcohol", "晩酌: %d 杯 (在庫 %d・買った %d)" % (cups, got, bought), char.get("id"), t,
                  cups=cups, grams=round(grams, 1))
    return st["alc_solo"]


def maybe_solo_line(app, char, st, now=None):
    """晩酌の翌日までに初めて会ったとき、様子が伝わるひと言を 1 回だけ出す."""
    now = now or time.time()
    rec = st.get("alc_solo") or {}
    if not rec or rec.get("shown") or now - float(rec.get("t", 0)) > 36 * 3600:
        return None
    if not app.bonds.together(char["id"], now):
        return None
    rec["shown"] = True
    st["alc_solo"] = rec
    return app.note_entry(char, st, now, "_alc_solo", "晩酌", "🍺",
                          "「%s」" % line(app, char, "alc.solo"))


def solo_tell(app, char, st, now=None):
    """離れている相手からの連絡に添える晩酌の話 (1 回だけ). 無ければ None."""
    now = now or time.time()
    rec = st.get("alc_solo") or {}
    if not rec or rec.get("shown") or now - float(rec.get("t", 0)) > 36 * 3600:
        return None
    rec["shown"] = True
    st["alc_solo"] = rec
    return line(app, char, "alc.solo")


def circle_cups(app, char, st, now=None):
    """交友で飲みに行ったときの杯数 (体質ぶん 3〜5 杯. 飲まない・20 歳未満は 0. 止める線は越えない)."""
    now = now or time.time()
    if not can_drink(app, char, st):
        return 0
    s = profile(app, char, st)
    base = {"strong": 5, "normal": 4, "weak": 3, "none": 0}.get(s["tol"], 4)
    cups = max(1, base + random.choice((-1, 0, 0, 1)))
    e = her_effective(app, char, st, now)
    room = (float(s.get("stop", 60)) - e) * RESIST[s["tol"]] / 14.0
    return max(0, min(cups, int(room) if room >= 1 else 0))


def circle_drink(app, char, st, place, t1, now=None):
    """交友の「飲みに行った」が終わったとき: 体質ぶん飲んでいて、店代は自分のお金から.
    帰りが終電を過ぎていれば終電の扱い (タクシーか泊まり) もここで."""
    now = now or time.time()
    cups = circle_cups(app, char, st, t1)
    if cups <= 0:
        return None
    s = profile(app, char, st)
    grams = cups * DRINKS[KIND_ITEM.get(s.get("fav"), "beer")][1]
    add_her(app, char, st, grams, t1)
    _her_pay(app, st, cups * DRINKS[KIND_ITEM.get(s.get("fav"), "beer")][2])
    apply_habit(app, char, st, t1)
    trace = getattr(app, "trace", None)
    if trace:
        trace.add("alcohol", "交友で飲んだ: %d 杯" % cups, char.get("id"), now, at=t1, place=place, cups=cups)
    last_train_return(app, char, st, place, t1, together=False)
    return cups


def invite_ok(app, char, st, now=None):
    """夜に「飲まない？」と誘ってくるか (在庫か、開いている店があるときだけ).
    飲まない・20 歳未満・すでに酔っているときは誘わない."""
    now = now or time.time()
    dt = datetime.fromtimestamp(now)
    if not (17 <= dt.hour < 24):
        return False
    if not can_drink(app, char, st):
        return False
    if her_stage(app, char, st, now) >= 3:
        return False
    if stock_cups(app) > 0:
        return True
    from . import places as places_mod
    return any(places_mod.open_state(p, dt)["open"] for p in ("izakaya", "bar"))


def invite_weight(app, char, st, now=None):
    """誘いの出やすさの倍率 (好きな人ほど誘う. ストレスが高い夜はやけ酒をする人だけ上がる)."""
    s = profile(app, char, st)
    w = {"like": 1.6, "social": 0.7}.get(s.get("like"), 0.0)
    stress = float(st["params"].get("stress", 0) or 0)
    if s.get("stress_drink") and stress >= 60:
        w *= 1.0 + min(1.0, (stress - 60.0) / 40.0)
    return w


# ---------------------------------------------------------------- 約束を忘れる
def forget_p(stage, tol):
    """酔ってした約束を、起きたときに忘れる見込み (段階 2 で 0.25・3 で 0.6・4 で 0.9. 体質「弱い」は ×1.2)."""
    p = FORGET_P.get(int(stage), 0.0)
    if tol == "weak":
        p *= 1.2
    return min(1.0, p)


def stamp_drunk(app, char, st, x, now=None):
    """約束・お願いの返事が決まったとき、酔っていれば drunk 印を付ける (段階 2 以上)."""
    now = now or time.time()
    stage = her_stage(app, char, st, now)
    if stage >= 2 and not x.get("drunk"):
        x["drunk"] = stage
        x["drunk_t"] = now
    return x


def process_forgot(app, char, st, now=None):
    """日付が変わったとき (起きたときの近似): 酔ってした約束を忘れるか引く. 忘れた約束には来ない.
    「会おう」という話 (date_promise) も同じ形で忘れることがある."""
    now = now or time.time()
    today = _day(now)
    tol = profile(app, char, st)["tol"]
    out = []
    if st.get("date_promise_drunk") and _day(float(st.get("date_promise_t", now))) < today:
        stage = int(st.pop("date_promise_drunk"))
        st.pop("date_promise_t", None)
        if random.random() < forget_p(stage, tol):
            st["date_promise"] = 0
            out.append("date_promise")
    for x in app.appoint.open_with(char["id"]):
        if not x.get("drunk") or x.get("forgot_checked"):
            continue
        if _day(float(x.get("drunk_t", now))) >= today:
            continue                                    # まだ起きていない (同じ日のうちは忘れない)
        if x.get("status") not in ("set", "offered"):
            continue
        x["forgot_checked"] = True
        if random.random() < forget_p(x["drunk"], tol):
            x["forgot"] = True
            plan = x.setdefault("plan", {})
            if "noshow_orig" not in plan:
                plan["noshow_orig"] = bool(plan.get("noshow"))
            plan["noshow"] = True                       # 忘れた約束には来ない
            out.append(x.get("id"))
            trace = getattr(app, "trace", None)
            if trace:
                trace.add("alcohol", "酔ってした約束を忘れた", char.get("id"), now, id=x.get("id"), drunk=x["drunk"])
    if out:
        app.appoint.save()
    return out


def remind_target(app, cid, now=None):
    """念押しできる約束 (前日〜当日. 36 時間以内の決まった約束). 無ければ None."""
    now = now or time.time()
    cands = [x for x in app.appoint.open_with(cid)
             if x.get("status") == "set" and now - 3600 <= float(x.get("t", 0)) <= now + 36 * 3600]
    return min(cands, key=lambda x: x["t"]) if cands else None


def remind(app, char, st, now=None):
    """前日に念を押す: 忘れていたら思い出す (来る形に戻る). 返信の場面キーを返す."""
    now = now or time.time()
    x = remind_target(app, char["id"], now)
    if not x:
        return None
    if x.get("forgot"):
        x["forgot"] = False
        x["forgot_checked"] = True
        plan = x.setdefault("plan", {})
        plan["noshow"] = bool(plan.pop("noshow_orig", False))
        app.appoint.save()
        return "alc_forgot_remind"
    return "alc_remind_ok"


# ---------------------------------------------------------------- 深酒への口出し
def heavy_comment_p(app, char, st, over, now=None):
    """あなたの深酒に気づいて口を出す見込み (管理傾向と、越え具合に比例する)."""
    if over <= 0:
        return 0.0
    manage = app.moneytalk.manage(char, st) if hasattr(app, "moneytalk") else 0.4
    return min(0.9, (0.25 + 0.65 * manage) * min(1.5, 0.5 + over))


def heavy_reaction(app, char, st, now=None):
    """深酒を言われたときの反応: 控える (calm) か反発する (pushback) か. 性格は平均を寄せるだけ."""
    tr = app.traits(char) or {}
    manners = float(tr.get("manners", 0) or 0)
    approach = float(tr.get("approach", 1) or 1)
    aff = float(st["params"].get("affection", 50) or 50)
    stress = float(st["params"].get("stress", 0) or 0)
    p = 0.45 + 0.03 * manners + 0.08 * (approach - 1.0) + (aff - 50.0) / 250.0 - max(0.0, stress - 60.0) / 200.0
    return "calm" if random.random() < max(0.05, min(0.95, p)) else "pushback"


# ---------------------------------------------------------------- 終電
def missed_last_train(app, place, home, t):
    """店で飲んでいて、帰りが終電・終バスを過ぎたか. 歩いて帰れる距離なら過ぎたことにならない."""
    if not place or not home or place == home:
        return False
    try:
        if app.geo.walk_min(place, home, t) <= 30:
            return False
        if app.geo.last_departure(place, home, t) is not None:
            return False
        # もともと電車・バスの無い区間は「終電を逃した」ではない (昼でもタクシー/泊まりになる. S94 精査).
        # その運行日の昼に便がある区間だけ、終電を過ぎた扱いにする
        from . import transit as transit_mod
        day = transit_mod.service_day(t)
        noon = datetime(day.year, day.month, day.day, 12).timestamp()
        return app.geo.last_departure(place, home, noon) is not None
    except Exception:                                   # noqa: BLE001 場所が解決できないときは終電の話にしない
        return False


def taxi_fare(app, place, home, t):
    try:
        modes = app.geo.options(place, home, t)["modes"]
        return int((modes.get("taxi") or {}).get("fare", 0))
    except Exception:                                   # noqa: BLE001
        return 0


def last_train_return(app, char, st, place, t, together=False):
    """終電を逃したときの帰り方: タクシー (距離ぶんのお金) か泊まり (stay).
    一緒に飲んでいて仲が近ければ、あなたの家に泊まる話になることがある (stay_offer).
    離れて飲んでいたときは、タクシーか、友だちの家に泊まる (お金はかからない).
    酔って時間の判断がずれていると逃しやすいのは、いられる時間の長さ (length_mult) の側で効いている."""
    from . import places as places_mod
    if place not in DRINK_PLACES:
        return None
    home = "home:" + char["id"]
    if app.bonds.living() == char["id"]:
        home = places_mod.HOME_ME
    if not missed_last_train(app, place, home, t):
        return None
    stage = app.bonds.stage(char["id"])
    aff = float(st["params"].get("affection", 50) or 50)
    fare = taxi_fare(app, place, home, t)
    can_taxi = int(app.life.her_money(st).get("a", 0)) >= fare and fare > 0
    stay_p = 0.0
    if together and stage in ("visit", "live"):
        stay_p = 0.25 + 0.5 * max(0.0, (aff - 50.0) / 50.0) + 0.1 * her_stage(app, char, st, t)
    elif not together:
        stay_p = 0.35
    # 一緒で泊まれる仲でなければ泊まりにはできない (お金が無くてもタクシーで帰る. 足りない分は払える分だけ)
    stay_ok = (not together) or (stage in ("visit", "live"))
    how = "stay" if (stay_ok and (random.random() < min(0.9, stay_p) or not can_taxi)) else "taxi"
    if how == "taxi":
        _her_pay(app, st, fare)
    rec = {"t": t, "place": place, "how": how, "fare": fare if how == "taxi" else 0, "shown": False}
    st["alc_last_train"] = rec
    trace = getattr(app, "trace", None)
    if trace:
        trace.add("alcohol", "終電を逃した: %s" % ("泊まり" if how == "stay" else "タクシー %d円" % fare),
                  char.get("id"), t, place=place, how=how, fare=rec["fare"])
    if together:
        app.note_entry(char, st, t, "_alc_last_train", "終電", "🚕",
                       "「%s」" % line(app, char, "alc.last_train"))
        rec["shown"] = True
        if how == "stay" and stage in ("visit", "live") and app.bonds.living() != char["id"]:
            app.bonds.start(char["id"], "guest", t)     # あなたの家に泊まる話へ (stay の答える形)
            w = app.bonds.with_rec()
            if w:
                w["stay_offer"] = True
                app.bonds.save()
    return rec


def maybe_last_train_line(app, char, st, now=None):
    """離れて終電を逃した話を、次に会ったときに 1 回だけ出す."""
    now = now or time.time()
    rec = st.get("alc_last_train") or {}
    if not rec or rec.get("shown") or now - float(rec.get("t", 0)) > 48 * 3600:
        return None
    if not app.bonds.together(char["id"], now):
        return None
    rec["shown"] = True
    st["alc_last_train"] = rec
    return app.note_entry(char, st, now, "_alc_last_train", "終電", "🚕",
                          "「%s」" % line(app, char, "alc.last_train"))
