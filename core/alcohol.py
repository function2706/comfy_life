"""お酒 (S86 = A80 段 1): 品の純アルコール・体質と好み・酔いの値・二日酔い・判断の低下.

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
    s = {"tol": tol, "like": like, "habit": habit, "fav": fav, "stop": stop}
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
    return _add(rec, profile(app, char, st)["tol"], grams, now)


def add_player(app, grams, now=None):
    now = now or time.time()
    return _add(player_rec(app), "normal", grams, now)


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


def line(app, char, key):
    return app.persona_text(char, key) or LINES[key]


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
    """日付が変わったとき: 前の夜の peak で二日酔い (health / energy / mood). 一度だけ (peak_day を進める)."""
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
