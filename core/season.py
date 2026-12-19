"""季節と気温 (S38). 季節の表はここだけに置き, ほかはここを引く.

気温はリアルの日時から決まる (毎回同じ. 保存しない):
  月の平年値 (東京の 1991〜2020 年の平均. 月の中ほどの値を日でつなぐ) + その日の振れ (前後の日をならした波 + 5 日ごとの波)
  + 一日の上下 (5 時ごろが低く 14 時ごろが高い. くもり・雨で幅が小さい) + 天気 (雨・雪の時間帯は少し下がる).
服の防寒は部位ごと (首・上半身・下半身・足元. F37): 服の一覧の warm に書いてあればそれ, 無ければ (自作の服) 区分・季節の札・種類のタグ・
大胆さから読むときに推測する. 要る暖かさも部位ごとに気温から決まり, どれか 1 つの部位でも許す幅を越えたら合わない服.
暑がり / 寒がり / 外好きは性格プリセットの traits (heat / cold / outdoorsy. 1 がふつう) に, キャラごとの小さな揺れを掛ける.
効かせるのは確率と重みだけ (気温で必ず断る・必ず喜ぶ道は作らない).
冷暖房 (S39): 家ごとの使い方で室温が決まる (room). 電気代・体力の戻り・眠り・体調・家にいる相手の機嫌・家に呼ぶ乗り気に.
つながり (S39): 行き先の季節の向き不向き・移動と力仕事の疲れ・雪の遅れ・熱帯夜・冬の日の短さ・贈り物の冷たい / 温かい / 旬・洗濯の乾き・株の売れ行き.
"""
import functools
import hashlib
import math
import random
import re
from datetime import date, datetime

SEASONS = {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
           6: "summer", 7: "summer", 8: "summer", 9: "autumn", 10: "autumn", 11: "autumn"}
# 月の平年値 (℃. 東京 1991〜2020 年の月平均)
NORMAL = (5.4, 6.1, 9.4, 14.3, 18.8, 21.9, 25.7, 26.9, 23.3, 18.0, 12.5, 7.7)
AMP = (5.4, 5.4, 5.2, 5.0, 4.7, 4.1, 4.1, 4.8, 4.5, 4.7, 5.1, 5.4)       # 晴れた日の上下の幅 (平年の最高と最低の差の半分を, くもり・雨で縮む分だけ大きく)
AMP_WX = {"sunny": 1.0, "cloudy": 0.7, "rain": 0.4, "snow": 0.4}
WET_DROP = 1.5            # 雨・雪の時間帯は下がる
SNOW_MAX = 4.0            # これより暖かい時間帯の雪は雨になる (outdoor.weather)
SWING = 8.0               # その日の振れの上限
BIAS = 0.4                # 雨・雪で下がる分と, 上下の形の片寄りの埋め合わせ (月の平均が平年値になるように)


def season(dt):
    return SEASONS[dt.month]


def _g(key):
    """日付などから決まる標準正規の値 (毎回同じ)."""
    return random.Random(int(hashlib.md5(("season:" + key).encode()).hexdigest()[:12], 16)).gauss(0, 1)


def _normal(d):
    """その日の平年値と一日の幅 (月の中ほど = 15 日の値を, 日でなめらかにつなぐ)."""
    mid = date(d.year, d.month, 15)
    if d >= mid:
        nx = date(d.year + (d.month == 12), d.month % 12 + 1, 15)
        a, b, f = d.month - 1, d.month % 12, (d - mid).days / float((nx - mid).days)
    else:
        pv = date(d.year - (d.month == 1), (d.month - 2) % 12 + 1, 15)
        a, b, f = (d.month - 2) % 12, d.month - 1, (d - pv).days / float((mid - pv).days)
    f = (1 - math.cos(math.pi * f)) / 2
    return NORMAL[a] + (NORMAL[b] - NORMAL[a]) * f + BIAS, AMP[a] + (AMP[b] - AMP[a]) * f


def day_offset(d):
    """その日の振れ (数日続く暑い日・寒い日の波). 前後の日をならした波と, 5 日ごとの波."""
    n = d.toordinal()
    short = 0.25 * _g("d%d" % (n - 1)) + 0.5 * _g("d%d" % n) + 0.25 * _g("d%d" % (n + 1))
    k, f = divmod(n, 5)
    f = (1 - math.cos(math.pi * f / 5.0)) / 2
    slow = _g("w%d" % k) * (1 - f) + _g("w%d" % (k + 1)) * f
    return max(-SWING, min(SWING, 3.6 * short + 1.6 * slow))


def base_temp(dt):
    """天気を入れる前の気温."""
    mean, amp = _normal(dt.date())
    h = dt.hour + dt.minute / 60.0
    return mean + day_offset(dt.date()) + amp * _diurnal(h)


def _diurnal(h):
    """一日の上下 (−1〜1). 5 時が最低・14 時が最高 (上りは速く, 下りはゆっくり)."""
    if 5 <= h < 14:
        return -math.cos(math.pi * (h - 5) / 9.0)
    x = (h - 14) % 24
    return math.cos(math.pi * x / 15.0)


def temp(dt, wx=None):
    """その日時の気温 (℃. 小数 1 桁). wx: その時間帯の天気 id (無ければ outdoor.weather で決める)."""
    if wx is None:
        from .outdoor import weather
        wx = weather(dt)["id"]
    mean, amp = _normal(dt.date())
    h = dt.hour + dt.minute / 60.0
    t = mean + day_offset(dt.date()) + amp * AMP_WX.get(wx, 1.0) * _diurnal(h)
    if wx in ("rain", "snow"):
        t -= WET_DROP
    return round(t, 1)


@functools.lru_cache(maxsize=256)
def day_range(d):
    """その日の (最低, 最高, 平均) (5 時・14 時と, その日の平均)."""
    lo = temp(datetime(d.year, d.month, d.day, 5))
    hi = temp(datetime(d.year, d.month, d.day, 14))
    return lo, hi, round(_normal(d)[0] + day_offset(d), 1)


def indoor(t):
    """冷暖房を使っていない家の中の温度 (外の気温をやわらげたもの. 35℃ で 29.8℃・5℃ で 11.8℃. S39 で冷暖房なしの値に)."""
    return 22.0 + 0.6 * (t - 22.0)


# ------------------------------------------------------------------ 冷暖房 (S39)
# 家の使い方 (home.json の aircon): 使わない / 控えめ / しっかり. (暖房の設定, 冷房の設定) ℃. どの家にも付いている
AC_MODES = {"off": None, "eco": (20.0, 27.0), "strong": (22.0, 25.0)}
AC_LABEL = {"off": "使わない", "eco": "控えめ", "strong": "しっかり"}
AC_DEFAULT = "eco"
AC_YEN_BASE = 6.0         # 動いている 1 時間の電気代 (円) = これ + 設定との差 1℃ ごとに AC_YEN_DEG
AC_YEN_DEG = 2.5
ROOM_OK = (18.0, 27.0)    # 過ごしやすい室温. 外れるほど, 家での体力の戻り・家にいる相手の機嫌・呼ばれたときの乗り気に響く
ROOM_HOT, ROOM_COLD = 29.0, 13.0      # これを超える / 下回る室温に長くいると, 体調を崩しやすい


def room(t, mode=AC_DEFAULT):
    """外の気温 t のときの室温と, 冷暖房の動き ("cool" / "heat" / None). 設定の幅の中なら動かない."""
    n = indoor(t)
    sp = AC_MODES.get(mode)
    if not sp:
        return round(n, 1), None
    if n > sp[1]:
        return sp[1], "cool"
    if n < sp[0]:
        return sp[0], "heat"
    return round(n, 1), None


def ac_yen(t, mode):
    """冷暖房が 1 時間動いたときの電気代 (円. 動いていなければ 0). 外との差が大きいほど・しっかりほど高い."""
    r, run = room(t, mode)
    return round(AC_YEN_BASE + AC_YEN_DEG * abs(indoor(t) - r), 2) if run else 0.0


def room_off(r):
    """室温の過ごしにくさ (℃. 過ごしやすい幅からの外れ). (暑い側, 寒い側)."""
    return max(0.0, r - ROOM_OK[1]), max(0.0, ROOM_OK[0] - r)


def room_rec(r):
    """起きて家にいる間の体力の戻りの倍率 (外れ 1℃ ごとに 2.5%. 下限 0.75)."""
    return round(max(0.75, 1.0 - 0.025 * sum(room_off(r))), 3)


def home_ask(app, char, dt, mode):
    """あなたの家に呼ばれたときの乗り気の倍率 (0.6〜1.1). 過ごしにくい室温ほど下がり,
    外が暑い / 寒い日に冷暖房の効いた家なら少し上がる (くじの重みだけ. 必ず来る道は作らない)."""
    t = temp(dt)
    r, run = room(t, mode)
    hot, cold = room_off(r)
    sn = sense(app, char)
    f = 1.0 / (1.0 + 0.08 * (hot * sn["heat"] + cold * sn["cold"]))
    if run:
        ld = load(app, char, dt)
        if max(ld["hot"], ld["cold"]) >= 0.3:
            f *= 1.1
    return round(max(0.6, f), 3)


def room_mood(app, char, r):
    """家の室温で, そこにいる相手の機嫌の落ち着く先が下がる分 (0 以下). 暑がりは暑い側・寒がりは寒い側でこたえる."""
    hot, cold = room_off(r)
    sn = sense(app, char)
    return -round(1.5 * (hot * sn["heat"] + cold * sn["cold"]), 2)


# ------------------------------------------------------------------ 冷暖房の好み (S58. 同居のエアコン争い: core/aircon.py)
AC_ORDER = ("off", "eco", "strong")       # 弱い (安い) 順
PREF_WARM, PREF_COOL = 26.0, 21.0         # ふつうの人の好みの室温 (冷房の季節 / 暖房の季節)
FUSS_OK = 1.0                             # 好みからこれだけは気にしない (℃)


def warm_half(t):
    """冷房の季節の側か (冷暖房なしの家の中が 23℃ 以上)."""
    return indoor(t) >= 23.0


def pref_room(app, char, t):
    """その人の好みの室温. 暑がりは低め・寒がりは高め (冷房の季節 23.5〜28℃・暖房の季節 18〜24℃)."""
    sn = sense(app, char)
    d = 3.0 * (sn["cold"] - sn["heat"])
    return round(min(28.0, max(23.5, PREF_WARM + d)) if warm_half(t) else min(24.0, max(18.0, PREF_COOL + d)), 2)


def ac_fuss(app, char, t, mode):
    """冷暖房の使い方 mode の室温が, その人に合わない度合い (+ 暑い / − 寒い. 0 は気にならない).
    好みから FUSS_OK ℃ を超えた分 × 暑がり / 寒がり."""
    r = room(t, mode)[0]
    p = pref_room(app, char, t)
    sn = sense(app, char)
    x = abs(r - p) - FUSS_OK
    if x <= 0:
        return 0.0
    return round(x * sn["heat"], 2) if r > p else -round(x * sn["cold"], 2)


def ac_best(app, char, t):
    """その人がいちばん過ごしやすい使い方 (同じなら安い方)."""
    return min(AC_ORDER, key=lambda m: (abs(ac_fuss(app, char, t, m)), AC_ORDER.index(m)))


# ------------------------------------------------------------------ 服の防寒 (F37. 部位ごと)
# 部位: 首・上半身・下半身・足元. 服は部位ごとの値 warm {部位: 値} を持ち, 重ね着は部位ごとに足す.
# 要る暖かさも部位ごと (気温から). ずれは許す幅 (寒い側 / 暑い側) で割った値で, どれか 1 つでも ±1 を越えたら合わない
PARTS = ("neck", "upper", "lower", "feet")
PART_LABEL = {"neck": "首", "upper": "上半身", "lower": "下半身", "feet": "足元"}
NEED = {"neck": (14.0, 0.08), "upper": (26.0, 0.115), "lower": (25.0, 0.075), "feet": (24.0, 0.065)}   # (これより寒いと要る ℃, 1℃ ごと)
TOL_COLD = {"neck": 0.8, "upper": 0.7, "lower": 0.6, "feet": 0.5}     # 寒い側に許す幅 (÷ 寒がり)
TOL_HOT = {"neck": 1.0, "upper": 1.0, "lower": 1.1, "feet": 0.8}      # 暑い側に許す幅 (÷ 暑がり)
HOT_SLACK = 0.3           # 寒い日ほど暑い側の幅を広げる (要る暖かさ × これ. 厚着は前を開けられる: 3℃ のニット + ダウンは暑すぎない)
BASE_PARTS = {"upper": 0.9, "lower": 0.9, "feet": 0.5}                # 服装が文から分からないときの見積もり (シャツ・ズボン・靴ほど)
# 文の服装の語 (部品として見つからなかったかけら): 上から順に, 最初に当たったもの (sandals のように 0 でも「分かった」に数える)
WORD_WARM = (
    (r"down jacket|puffer", {"upper": 2.2, "neck": 0.4}),
    (r"fur coat", {"upper": 2.0, "lower": 0.4, "neck": 0.4}),
    (r"\bcoat\b", {"upper": 1.7, "lower": 0.5}),
    (r"jacket|blazer|parka|windbreaker", {"upper": 1.0}),
    (r"cardigan", {"upper": 1.0}),
    (r"sweater|\bknit\b|turtleneck", {"upper": 1.6}),
    (r"hoodie|sweatshirt", {"upper": 1.3}),
    (r"kimono|furisode", {"upper": 1.4, "lower": 1.0}),
    (r"yukata", {"upper": 0.5, "lower": 0.5}),
    (r"swimsuit|bikini|leotard|lingerie", {"upper": 0.1, "lower": 0.05}),
    (r"dress|gown", {"upper": 0.6, "lower": 0.5}),
    (r"t-shirt|tank top|camisole|crop top|tube top", {"upper": 0.5}),
    (r"shirt|blouse|\btop\b", {"upper": 0.7}),
    (r"pantyhose|tights", {"lower": 0.3, "feet": 0.2}),
    (r"socks|kneehighs|thighhighs", {"lower": 0.15, "feet": 0.3}),
    (r"leggings", {"lower": 0.7}),
    (r"shorts", {"lower": 0.2}),
    (r"mini ?skirt", {"lower": 0.2}),
    (r"skirt", {"lower": 0.5}),
    (r"jeans|pants|trousers|slacks", {"lower": 1.0}),
    (r"sandals?|flip-flops|geta|zori", {"feet": 0.0}),
    (r"boots", {"feet": 1.0}),
    (r"heels|pumps|mary janes|flats|stilettos", {"feet": 0.3}),
    (r"sneakers|loafers|slippers|shoes", {"feet": 0.5}),
    (r"scarf|muffler", {"neck": 1.2}),
)
_WORD_RX = [(re.compile(rx, re.I), w) for rx, w in WORD_WARM]


def word_warm(tok):
    """文のかけら 1 つの防寒 ({部位: 値}. 当たらなければ None)."""
    for rx, w in _WORD_RX:
        if rx.search(tok or ""):
            return dict(w)
    return None


def need_parts(t):
    """気温 t で部位ごとに要る暖かさ (11℃ で 上半身 1.7・下半身 1.05・足元 0.85・首 0.24)."""
    return {p: round(max(0.0, s * (c - t)), 3) for p, (c, s) in NEED.items()}


def add(*ws):
    """部位ごとの暖かさを足す."""
    out = {p: 0.0 for p in PARTS}
    for w in ws:
        for p, v in (w or {}).items():
            if p in out:
                out[p] = round(out[p] + float(v), 3)
    return out


def layer(items, feet=True):
    """重ね着の部位ごとの暖かさ (ランジェリーは数えない. feet=False: 靴は数えない = 家の中)."""
    return add(*[warm(o) for o in items if o and o.get("slot") != "lingerie" and (feet or o.get("slot") != "shoes")])


def devs(app, char, w, t, inside=False, known=None):
    """部位ごとのずれ (+ 暑すぎ / − 寒すぎ. 許す幅で割った値: ±1 を越えたら合わない). w: 部位ごとの暖かさ. t: 外の気温.
    inside: 家の中 (True はその家の冷暖房が控えめ. 冷暖房の使い方 AC_MODES の名前も渡せる). known: 判断する部位 (省くと全部).
    寒がりは寒い側の幅が, 暑がりは暑い側の幅が狭い."""
    tt = room(t, inside if isinstance(inside, str) else AC_DEFAULT)[0] if inside else t
    sn = sense(app, char)
    nd = need_parts(tt)
    out = {}
    for p in PARTS:
        if known is not None and p not in known:
            continue
        g = float((w or {}).get(p, 0.0)) - nd[p]
        out[p] = round(g * sn["cold"] / TOL_COLD[p] if g < 0 else g * sn["heat"] / (TOL_HOT[p] + HOT_SLACK * nd[p]), 3)
    return out


def fits(d):
    """どの部位も許す幅の中か."""
    return all(abs(v) <= 1.0 for v in (d or {}).values())


def worst(d):
    """いちばん大きいずれ (符号つき. 無ければ 0)."""
    return max((d or {}).values(), key=abs, default=0.0)


def badness(d):
    """許す幅を越えた分の合計 (合わない服どうしで, ましな方を選ぶ)."""
    return round(sum(max(0.0, abs(v) - 1.0) for v in (d or {}).values()), 3)


_SEASON_SCORE = {"summer": 0.0, "spring": 1.0, "autumn": 1.0, "winter": 2.0}
# 推測の部位の分け方 (区分 → {部位: 推測の値に掛ける数})
# (以前の 1 つの値の尺度を, 既定の服に書いた値の尺度に合わせてある: T シャツ 0.6・ニット 1.6・トレンチ 1.0 ほど)
SPREAD = {"top": {"upper": 0.62}, "onepiece": {"upper": 0.35, "lower": 0.27}, "bottom": {"lower": 1.0},
          "legwear": {"lower": 0.5, "feet": 0.5}, "shoes": {"feet": 2.0}, "hat": {"neck": 0.5}, "acc": {"neck": 2.0},
          "outer": {"upper": 0.55, "lower": 0.15}, "set": {"upper": 0.4, "lower": 0.3}, "lingerie": {}}


def warm(o):
    """服の部位ごとの暖かさ {部位: 値}. 書いてあれば (warm) その値. 無ければ (自作の服) 区分・季節の札・種類・大胆さから推測."""
    w = (o or {}).get("warm")
    if isinstance(w, dict):
        out = {}
        for p, v in w.items():
            try:
                if p in PARTS:
                    out[p] = float(v)
            except (TypeError, ValueError):
                pass
        return out
    slot = (o or {}).get("slot") or ("outer" if (o or {}).get("kind") == "outer" else "set")
    s = _scalar(o or {})
    return {p: round(s * k, 2) for p, k in SPREAD.get(slot, {"upper": 0.5, "lower": 0.5}).items()}


def _scalar(o):
    """推測のもとの 1 つの値 (以前の暖かさ. 書き手が以前の欄 warmth に入れた値もここで部位に分ける)."""
    if o.get("warmth") is not None:
        try:
            return float(o["warmth"])
        except (TypeError, ValueError):
            pass
    slot = o.get("slot") or ("outer" if o.get("kind") == "outer" else "set")
    ss = [s for s in o.get("seasons") or [] if s in _SEASON_SCORE]
    lo_ = min(_SEASON_SCORE[x] for x in ss) if ss else None                 # いちばん薄い季節 (0 夏 〜 2 冬)
    hi_ = max(_SEASON_SCORE[x] for x in ss) if ss else None                 # いちばん厚い季節
    s = (lo_ + hi_) / 2.0 if ss else None
    types = set(o.get("tags") or [])                                         # 種類のタグ (mini / skirt / long …)
    if slot == "set":
        w = 0.0 if o.get("kind") == "swim" else (2.0 if s is None else 0.5 + lo_ + 0.5 * hi_)
    elif slot == "outer":
        w = 1.8 if s is None else 0.8 + 0.7 * lo_ + 0.4 * hi_
    elif slot == "top":
        w = 1.2 if s is None else 0.5 + lo_ + 0.5 * hi_                     # タンク 0.5・T シャツ 1.0・ニット 2.5
    elif slot == "onepiece":
        w = 1.8 if s is None else 1.0 + lo_ + 0.5 * hi_
    elif slot == "bottom":
        w = 0.3 if "mini" in types else (0.9 if "long" in types else 0.7) if "skirt" in types else 1.0
        if s is not None:
            w = min(w, 0.3 + 0.7 * s)
    elif slot in ("hat", "acc"):
        w = 0.6 if (s is not None and s >= 1.5) else 0.0          # ニット帽・耳あて・マフラー・手袋
    elif slot == "shoes":
        w = 0.5 if (s is not None and s >= 1.5) else 0.0 if s == 0 else 0.2
    elif slot == "legwear":
        w = 0.9 if (s is not None and s >= 1.5) else 0.4
    else:
        w = 0.0
    bold = int(o.get("bold") or 0)
    if bold > 0 and slot in ("set", "top", "onepiece"):
        w -= 0.4 * bold                                            # 肌の出る服は薄い (ボトムスは丈で見ている)
    return round(max(0.0, w), 2)


# ------------------------------------------------------------------ 暑がり・寒がり・外好き
def sense(app, char):
    """{heat 暑がり, cold 寒がり, outdoorsy 外好き}. 性格の値 (1 がふつう). キャラごとの揺れは app.traits が掛けたもの
    (A60. ほかの性格の値と同じ揺れ. ここで二重に掛けない)."""
    tr = app.traits(char) if app is not None else {}
    return {k: round(float(tr.get(k, 1.0)), 3) for k in ("heat", "cold", "outdoorsy")}


def season_day(d):
    """季節が変わってから何日目か (3・6・9・12 月の 1 日が 0)."""
    m = d.month - (d.month % 3)
    start = date(d.year - (1 if m == 0 else 0), 12 if m == 0 else m, 1)
    return (d - start).days


# ------------------------------------------------------------------ 外出の気分
def load(app, char, dt, wx=None):
    """外にいる負担 (0 = 気にならない). 暑さ・寒さ・雨・雪."""
    if wx is None:
        from .outdoor import weather
        wx = weather(dt)["id"]
    t = temp(dt, wx)
    sn = sense(app, char)
    hot = max(0.0, t - 30.0) / 5.0 * sn["heat"]
    cold = max(0.0, 5.0 - t) / 6.0 * sn["cold"]
    return {"hot": hot, "cold": cold, "wet": {"rain": 0.5, "snow": 0.6}.get(wx, 0.0), "t": t}


def out_factor(app, char, dt, wx=None):
    """外の行き先への気持ち (0.35〜1.25. ふつうの日は外好きしだいで 0.95〜1.1 ほど. 猛暑日・真冬・雨で下がる)."""
    ld = load(app, char, dt, wx)
    f = (1.0 + 0.2 * (sense(app, char)["outdoorsy"] - 1.0)) / (1.0 + 0.5 * (ld["hot"] + ld["cold"] + ld["wet"]))
    return max(0.35, min(1.25, f))


def out_why(app, char, dt):
    """外へ出たくない理由 (hot / cold / None). 暑さ・寒さの負担が大きい方."""
    ld = load(app, char, dt)
    if max(ld["hot"], ld["cold"]) < 0.3:
        return None
    return "hot" if ld["hot"] >= ld["cold"] else "cold"


# ------------------------------------------------------------------ つながり (S39. 軽いもの)
# 行き先の季節の向き不向き (−1〜+1. 書いていない季節・行き先は 0). 海は夏, 星は冬に澄む, 公園・河川敷は花見と紅葉の頃, 山は紅葉と避暑
PLACE_SEASON = {
    "beach": {"summer": 1.0, "spring": 0.0, "autumn": -0.3, "winter": -0.5},
    "hill": {"winter": 0.8, "autumn": 0.5, "summer": 0.2},
    "park": {"spring": 0.8, "autumn": 0.6, "summer": -0.3, "winter": -0.3},
    "riverside": {"spring": 0.5, "autumn": 0.4, "summer": 0.2, "winter": -0.3},
    "mountain": {"autumn": 0.8, "summer": 0.4, "spring": 0.3, "winter": -0.6},
}
PLACE_ASK = 0.15          # 誘いの乗り気への効き (1 + 0.15 × 向き不向き)
PLACE_FUN = 2.5           # そこで過ごした機嫌への効き (向き不向き × これ × 0.3〜1.2 のくじ)


def place_fit(pid, dt):
    """行き先のいまの季節の向き不向き (−1〜+1)."""
    return float((PLACE_SEASON.get(pid) or {}).get(season(dt), 0.0))


def place_ask(pid, dt):
    """誘いの乗り気・相手が誘う行き先の重みへの倍率 (0.9〜1.15)."""
    return 1.0 + PLACE_ASK * place_fit(pid, dt)


def place_fun(pid, dt, rnd=random):
    """そこで過ごした機嫌の上下 (季節の合う所は少し楽しい. くじなので必ずではない. 0 のこともある)."""
    f = place_fit(pid, dt)
    return round(PLACE_FUN * f * rnd.uniform(0.3, 1.2), 1) if f else 0.0


# 移動と力仕事: 猛暑・極寒は体力の減りが増える (28℃ から 1℃ ごとに 6%, 3℃ から 1℃ ごとに 4%. 上限 1.6 倍)
def tire_mult(t):
    return round(min(1.6, 1.0 + 0.06 * max(0.0, t - 28.0) + 0.04 * max(0.0, 3.0 - t)), 3)


SNOW_SLOW = {"walk": 1.3, "bike": 1.5}       # 雪の日の遅れ (雨は以前のまま 徒歩 1.15・自転車 1.2)
RAIN_SLOW = {"walk": 1.15, "bike": 1.2}


def slow(how, wx):
    return (SNOW_SLOW if wx == "snow" else RAIN_SLOW if wx == "rain" else {}).get(how, 1.0)


# 眠り: 熱帯夜 (夜の気温 25℃ 以上) は寝苦しい. 寝ている間の体力の戻りと, 眠れた時間の数え方に (30℃ で 0.7)
def sleep_mult(t, mode="off"):
    """mode: 寝ている家の冷暖房. 使っていれば, 室温が設定を超えたら冷房が動くので寝苦しくない (S39)."""
    if AC_MODES.get(mode):
        return 1.0
    return round(max(0.7, 1.0 - 0.06 * max(0.0, t - 25.0)), 3)


def hot_night(d):
    """その日の朝 (前の晩) の寝苦しさ: 2 時の気温."""
    return temp(datetime(d.year, d.month, d.day, 2))


def short_days(dt):
    """日の短さ (冬至 12/21 で 1, 春分・秋分より日の長い時期は 0)."""
    x = math.cos(2 * math.pi * (dt.timetuple().tm_yday - 355) / 365.25)
    return max(0.0, x)


WINTER_BLUE = 12.0        # 気分の落ち込みやすさ (traits.hurt.mood) が 1 を超えるぶん × 日の短さ × これ (機嫌の落ち着く先を下げる)


def winter_blue(app, char, dt):
    """冬の日の短さで, 気分の沈みやすい性格の機嫌の落ち着く先が下がる分 (0 以下. 沈みやすくない人は 0)."""
    hm = float(((app.traits(char) if app is not None else {}).get("hurt") or {}).get("mood", 1.0))
    return -round(WINTER_BLUE * max(0.0, hm - 1.0) * short_days(dt), 2)


# ------------------------------------------------------------------ 体感 (S59. 寄り添い・気遣い)
FEEL_OUT = {"cold": (10.0, 6.0, 0.35), "hot": (27.0, 5.0, 0.6)}      # 外: (基準, 幅, 境目). ふつうの人で 8℃ 以下 / 30℃ 以上
FEEL_ROOM = 1.5            # 家の中: 過ごしやすい室温からの外れ × 寒がり / 暑がり がこれ以上 (℃)
DAY_HOT, DAY_COLD = 32.0, 8.0       # その日の最高気温がこれ以上 / 以下なら, 極端な日 (話題・気遣いのメッセージ)


def feel(app, char, dt, inside=None):
    """いまの体感 ("cold" / "hot" / ""). inside: 家の中ならその家の冷暖房の使い方 (AC_MODES の名前), 外なら None / False."""
    sn = sense(app, char)
    t = temp(dt)
    if inside:
        hot, cold = room_off(room(t, inside if isinstance(inside, str) else AC_DEFAULT)[0])
        if cold * sn["cold"] >= FEEL_ROOM:
            return "cold"
        if hot * sn["heat"] >= FEEL_ROOM:
            return "hot"
        return ""
    b, w, lim = FEEL_OUT["cold"]
    if (b - t) / w * sn["cold"] >= lim - 1e-9:
        return "cold"
    b, w, lim = FEEL_OUT["hot"]
    if (t - b) / w * sn["heat"] >= lim - 1e-9:
        return "hot"
    return ""


def day_feel(d):
    """その日の極端さ ("hot" / "cold" / ""). 最高気温で決まる (誰にとっても同じ)."""
    hi = day_range(d)[1]
    return "hot" if hi >= DAY_HOT else "cold" if hi <= DAY_COLD else ""


# 飲み物・食べ物: 暑い日は冷たいもの・寒い日は温かいもの. 旬の果物
ITEM_TEMP = {"pudding": "cold", "ice_cream": "cold", "tea_leaves": "warm", "coffee_beans": "warm", "scarf": "warm"}
FRUIT = {"spring": "いちご", "summer": "すいか", "autumn": "梨", "winter": "みかん"}


def fruit_name(dt):
    return FRUIT[season(dt)]


def gift_season(app, char, iid, dt, rnd=random):
    """贈り物の季節の合い方 (反応の条件 gift_season): cool 暑い日に冷たいもの / warm 寒い日に温かいもの / shun 旬の果物 / "" .
    合っていても, 喜ぶ形で口に出るのはくじ (暑がり・寒がりほど出やすい)."""
    t = temp(dt)
    sn = sense(app, char)
    kind = ITEM_TEMP.get(iid)
    if kind == "cold" and t >= 26 and rnd.random() < min(0.75, 0.35 * sn["heat"] + 0.03 * (t - 26)):
        return "cool"
    if kind == "warm" and t <= 10 and rnd.random() < min(0.75, 0.35 * sn["cold"] + 0.03 * (10 - t)):
        return "warm"
    if iid == "fruit" and rnd.random() < 0.4:
        return "shun"
    return ""


# 洗濯: 寒い日は乾きにくい (雨・雪の部屋干しは home のまま)
def dry_mult(dt):
    hi = day_range(dt.date())[1]
    return (0.8, "寒くて乾きにくい") if hi <= 8 else (1.0, "")


# 店の売れ行き (株): その日の暑さ・寒さ (market.conditions に足す)
def day_conds(d):
    lo, hi, _ = day_range(d)
    return {k: 1 for k, on in (("hot", hi >= 30), ("cold", lo <= 2)) if on}


def label(t):
    """気温の表示 (例 31℃)."""
    return "%d℃" % int(round(t))


def view(dt):
    """画面の天気に足す {temp, lo, hi}."""
    lo, hi, _ = day_range(dt.date())
    return {"temp": int(round(temp(dt))), "lo": int(round(lo)), "hi": int(round(hi))}
