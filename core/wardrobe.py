"""服の一覧 (全体で 1 つ) と, キャラの持っている服.

- 服の一覧 (data/outfits.json. 既定は defaults/outfits.json): 名前・アイコン・服装のプロンプト・大胆さ (bold: 0 ふつう〜3 かなり大胆)・
  外に着ていけるか・季節・種類・値段と売っている店・着られる条件 (when)・サンプル画像 (sample).
- キャラの定義の clothes: 持っている服 [{id, from (default / player / self), t, pos?, neg?}]. pos / neg はその人用の上書き
  (体型などで見え方を変えたいときだけ). 着せ替えの画面には持っている服だけが並ぶ.
- 服を増やす: 店で服を買ってプレゼントする (持ち物の "outfit:<id>". 受け取るかは大胆さ・仲・好みしだい) / 本人が自分で買う.
- 大胆な服を着てくれるか (accept): 好感度・信頼・間柄・性格の恥じらい (traits.modesty)・その日の機嫌・場所 (家の中か外か,
  ほかに人がいるか)・しつこさの組み合わせ. 仲が深くても断られることはあり, 断られたのに続けて頼むと怒る. 補正なし.
- 本人の服選び (self_pick): 頼まれていないときは, その日の気分・季節・天気・行き先・持っている服の好みで, 普段着や外出の服を
  自分で選ぶことがある (その日・その場面ごとに決まる). あなたが贈った服は, 仲しだいで選ばれやすい.
- アウター (kind = outer): 一式ではなく, 外でいまの服の上に羽織るもの. 着せ替えには並ばない. 出かけるとき, 季節が合えば本人が
  羽織っていくことがある (outer_pick). 一緒の買い物で買ってあげたものは, その場で「いま着てみて」と聞ける (tryon_feel.
  受け取ってくれても, 季節・気分しだいで「帰ってから」になる. 聞けるのは一度だけ)
- 以前の形式 (キャラごとの wardrobe) は起動時に一覧へ移し, 元のキャラの持っている服にする (中身が同じものは 1 つに).
- 部品 (S30): 服は区分 slot (SLOTS) を持つ. set (一式. いまの服とコスプレ・水着など) は着ると outer 以外を覆う. 部品の pos に {color} が
  あれば色違いで売る (COLORS. 品の鍵は "<id>:<色>", 持ち物は "outfit:<鍵>"). 部品の組み合わせ (コーデ) は st.dress = {coord: {区分: 鍵}}
  (アクセサリーは 3 つまで: 鍵 acc・acc2・acc3. S37).
  靴は外にいるときだけ, ランジェリーはトップスもワンピースも無いときだけ描く. 大胆さは描かれる部品のいちばん大胆なもの.
  一式の靴 (S54): 一式は靴の語を pos ではなく shoes に持ち, 部品の靴と同じく外にいるときだけ足す (dressed). shoes の欄の無い一式
  (以前の一覧・古い書き出し) は, 読むときに pos の靴の語を shoes へ移す (_norm. 欄があれば移さない = 二度はしない).
  キャラごとの上書きの pos も, 一式なら同じく靴の語を分ける.
- 文の服装の色を固定する (resolve): いつもの服・予定の服装・一式の pos の中の部品の名前に, その人の色を付けて描く (毎回同じ色).
  いつもの服とお出かけ着の文から見つかった部品は, その色でその人の持っている服になる (seed_usual).
- 服の好み (S36): 服に tags (系統 STYLES・種類 TYPES). キャラの定義の fashion = {styles, colors, bad_colors, types, fuss}
  (default_fashion で性格・年齢・暮らしから毎回同じに決まる初期値). fit で合う度を出し, 本人が選ぶ・買う・贈られたとき・着てみてに
  確率で効かせる (必ず喜ぶ道は作らない). 値は遊ぶ画面に出さない (設定のキャラクターの「服の好み」だけ).
"""
import hashlib
import os
import re
import datetime
import math
import random
import time
import uuid

from . import items as items_mod
from . import outdoor as outdoor_mod
from . import season as season_mod
from . import prefs as prefs_mod
from . import store

KINDS = {"casual": "普段着", "lounge": "部屋着", "formal": "よそ行き", "work": "仕事着", "pajamas": "パジャマ",
         "swim": "水着", "costume": "衣装", "outer": "アウター", "part": "部品"}
# 区分: 描く順. onepiece は top と bottom を兼ねる. set (一式) は outer 以外を覆う
SLOTS = {"hat": "ハット", "top": "トップス", "onepiece": "ワンピース", "bottom": "ボトムス", "legwear": "ソックス・タイツ",
         "shoes": "靴", "acc": "アクセサリー", "lingerie": "ランジェリー", "outer": "アウター", "set": "一式"}
COORD_SLOTS = ("hat", "top", "onepiece", "bottom", "legwear", "shoes", "acc", "lingerie")
# コーデの鍵 (S37): アクセサリーは 3 つまで (acc・acc2・acc3. どれも区分は acc). ほかの鍵は区分と同じ
ACC_KEYS = ("acc", "acc2", "acc3")
# 一式の分け方 (S62): group = dress (ドレス類: 上下一体の服) は, コーデの枠 set に入れてハット・ソックス・靴・アクセサリー・
# ランジェリーを重ねられる (トップス・ボトムス・ワンピースとは並ばない). costume (コスプレ: テーマ・系統・役の名前の服) は
# アクセサリーだけ重ねられる. 空 (一式) は重ねられない (上下の部品で表せる服. 部品に分けるまでの形).
# 名前が服そのものなら部品かドレス類, テーマ・系統・役ならコスプレ.
GROUPS = {"dress": "ドレス類", "costume": "コスプレ"}
COORD_KEYS = ("set", "hat", "top", "onepiece", "bottom", "legwear", "shoes") + ACC_KEYS + ("lingerie",)


def key_slot(k):
    """コーデの鍵 → 区分 (acc2・acc3 は acc)."""
    return "acc" if k in ACC_KEYS else k


def pack_coord(parts):
    """部品の並び → コーデ {鍵: 品の鍵}. アクセサリーは acc・acc2・acc3 に順に詰める (同じ品は 1 つ. 4 つ目からは入れない).
    ドレス類・コスプレ (枠 set) があれば, 並ばない区分を外す (layer_ok)."""
    out, accs = {}, []
    for o in parts:
        if o["slot"] == "acc":
            if o["key"] not in accs and len(accs) < len(ACC_KEYS):
                accs.append(o["key"])
        else:
            out[o["slot"]] = o["key"]
    out.update(zip(ACC_KEYS, accs))
    if "onepiece" in out:
        out.pop("top", None)
        out.pop("bottom", None)
    base = next((o for o in parts if o["slot"] == "set"), None)
    if base:
        out = {k: v for k, v in out.items() if k == "set" or layer_ok(base, key_slot(k))}
    return out


def layer_ok(base, slot):
    """ドレス類・コスプレ base に, 区分 slot の部品を重ねられるか (S62)."""
    g = base.get("group")
    if g == "dress":
        return slot in ("hat", "legwear", "shoes", "acc", "lingerie")
    return g == "costume" and slot == "acc"
# 色 (固定): id: (日本語, 英語のタグ, 無彩色か)
COLORS = {"white": ("白", "white", True), "black": ("黒", "black", True), "grey": ("グレー", "grey", True),
          "navy": ("紺", "navy blue", True), "blue": ("青", "blue", False), "light_blue": ("水色", "light blue", False),
          "red": ("赤", "red", False), "pink": ("ピンク", "pink", False), "yellow": ("黄", "yellow", False),
          "green": ("緑", "green", False), "khaki": ("カーキ", "khaki", True), "beige": ("ベージュ", "beige", True),
          "brown": ("茶", "brown", True), "purple": ("紫", "purple", False)}
# 画面の色の見本 (S35)
HEX = {"white": "#f4f4f2", "black": "#222222", "grey": "#9a9a9a", "navy": "#1f2a52", "blue": "#2f6fd6", "light_blue": "#8fd0f0",
       "red": "#d23a3a", "pink": "#f29bc0", "yellow": "#f2d33c", "green": "#3f9b4f", "khaki": "#a69a6a", "beige": "#e2d3b0",
       "brown": "#7a4f2e", "purple": "#8a55b8"}
# サンプル画像で, 部品 1 つのときに足す無地の既定 (S35. 区分 -> その区分が無いときに足すもの)
SAMPLE_FILL_KEYS = (("top", "outfit.sample_fill_top"), ("bottom", "outfit.sample_fill_bottom"))   # 文は組み込みの絵のプロンプト (A88 段 c)
# 文の中の色の語 (これがあれば色を足さない)
COLOR_WORDS = re.compile(r"\b(white|black|gr[ae]y|navy|blue|red|pink|yellow|green|khaki|beige|brown|purple|ivory|cream|"
                         r"orange|gold|golden|silver|denim|pastel|lavender|burgundy|camel|olive|mint|multicolored|rainbow)\b", re.I)
OUTER = "outer"                       # 上に羽織るもの (コート・ジャケット). 着せ替えの一式ではなく, いまの服の上に重ねる
TRYON_MIN = 60                        # 買ってもらったアウターを「いま着てみて」と頼める時間 (分)
SEASONS = {"spring": "春", "summer": "夏", "autumn": "秋", "winter": "冬"}
BOLD_LABEL = ("ふつう", "少し大胆", "大胆", "かなり大胆")
BOLD_NEED = (None, 12, 32, 52)        # 着てくれるのに要る気持ち (下の score) の目安
SILLY_NEED = 8                        # 照れくさいポーズ 1 段に要る気持ち (おどけへの平気さ play が 0 のとき. +1 なら 0, −1 なら 2 倍)


def bold_need(b):
    """大胆さ (小数でもよい) に要る気持ち. 段のあいだは直線で補い, 3 を超えたら 1 段ごとに +20."""
    if b <= 1:
        return BOLD_NEED[1]
    if b >= 3:
        return BOLD_NEED[3] + 20 * (b - 3)
    i = int(b)
    return BOLD_NEED[i] + (BOLD_NEED[i + 1] - BOLD_NEED[i]) * (b - i)

STAGE_BONUS = {"known": -10, "contact": 0, "visit": 8, "live": 15}
HOME_KINDS = ("casual", "lounge")     # 家で本人が選ぶ服
OUT_KINDS = ("casual", "formal")      # 出かけるときに本人が選ぶ服
# 気温に合う服 (F37. 部位ごと. core/season.py)
BODY_PARTS = ("neck", "upper", "lower")          # 足元のほかの部位 (足元は外で靴が分かるときだけ判断する)
PART_OF = {"top": ("upper",), "onepiece": ("upper", "lower"), "bottom": ("lower",), "shoes": ("feet",), "set": ("upper", "lower"),
           "outer": ("upper",)}                  # 文の中にその区分の部品があれば, その部位は分かった (0 でも)
MAIN_PARTS = {"top": ("upper",), "onepiece": ("upper", "lower"), "bottom": ("lower",), "shoes": ("feet",)}   # コーデを組むとき区分が受け持つ部位
COVER = {"upper": ("top", "onepiece", "set"), "lower": ("bottom", "onepiece", "set"), "feet": ("shoes",)}   # その部位を覆う区分
SPAN_GROUPS = (("top", "onepiece", "set"), ("bottom",), ("legwear",), ("shoes",), ("hat",), ("acc",), ("outer",))   # 一度に 1 つ着る区分のまとまり
USUAL = "usual"                       # self_pick の候補の重みの印: いつもの服の文
USUAL_W = 0.8                         # いつもの服の重み = ほかに合う候補の重みの合計 × これ (どれも合っていれば 4 割強)
WANT_RATE = 0.03                      # 欲しいから買う: 一日あたり (興味 1・お金がふつう・季節の変わり目でない). 一年に 13 着ほど
NEED_SPEND = 0.6                      # 足りないから買う: 所持金のこれまでの服
OUTER_HOT = 1.3                       # 羽織ると暑すぎるアウター: 部位のずれがこれを越える (前を開けられるので ±1 より少し広く)
NEED_SET_KINDS = ("casual", "lounge")         # 足りないから買う一式の種類
BUY_KINDS = ("casual", "formal", "lounge", "pajamas", "work", "outer", "part")    # 本人が自分で買う種類


def _sq(d):
    return sum(v * v for v in (d or {}).values())
# 組み合わせのプリセット (S62 段 2. defaults/coord_presets.json): 上下の部品で表せる服 (以前の一式 14 着) の, 部品の組み合わせのひな形.
# {id, name, icon, kind, seasons, tags, coord: {区分: 部品の id}, outer?}. 服ではない (持つのは部品). 部品を全部持っていれば選べ,
# 選ぶと部品が枠に入る (あとは部品ごとに差し替えられる). 本人が選ぶ服では, 以前の一式と同じく種類 kind で候補になる
PRESETS_FILE = "coord_presets.json"
STARTER = ("casual", "lounge", "pajamas")     # 新しい人が最初から持っている組み合わせ (その部品を持つ)
STARTER_PARTS = ("p_sneakers",)               # ほかに最初から持っている部品 (外の靴. F37: 靴を 1 足も持たず, 外でも文の服装のままだった)
DEFAULT_OUTFIT_KEY = "outfit.default"     # いつもの服が空のときの服装のキー (文は組み込みの絵のプロンプト. A88 段 c)
_PRESETS = []


def presets():
    if not _PRESETS:
        _PRESETS.extend(p for p in store.load(os.path.join(store.DEFAULTS, PRESETS_FILE), []) or [] if p.get("coord"))
    return _PRESETS


def preset(pid):
    return next((p for p in presets() if p["id"] == pid), None)


def fill_starter(char):
    """最初の服 (STARTER の部品) のうち持っていないものだけを足す (F47). 持っている服・記録 (贈った・時刻・色) は動かさない. 足した数を返す.
    服の持ち方の作り直し (migrate) で個別の服を持っていなかった人は clothes = [] になり, 最初の服を持たないまま,
    埋め草の服装 (outfit.default: ニット・ロングスカート) で描かれていた (お願いの一覧に出ない)."""
    have = {x.get("id") for x in char.get("clothes") or []}
    add = [x for x in starter_entries() if x["id"] not in have]
    if add:
        char.setdefault("clothes", []).extend(add)
    return len(add)


def starter_entries():
    """新しい人の持っている服: 最初の組み合わせ (STARTER) の部品 (色は付けない = その人の毎回同じ色)."""
    out, seen = [], set()
    for x in [x for pid in STARTER for x in ((preset(pid) or {}).get("coord") or {}).values()] + list(STARTER_PARTS):
        if x not in seen:
            seen.add(x)
            out.append({"id": x, "from": "default"})
    return out
# サンプル画像のプロンプトのキー. {outfit} がその服の服装のプロンプトに置き換わる
# (文は組み込みの絵のプロンプト outfit.sample. 設定 images.sample_prompt があればそちらが勝つ. A88 段 c)
SAMPLE_PROMPT_KEY = "outfit.sample"
FIELDS = ("id", "name", "icon", "kind", "group", "slot", "bold", "outing_ok", "seasons", "price", "places", "when", "pos", "neg", "colors",
          "match", "tags", "sample", "warm")

# ---- 服の好み (S36)
STYLES = {"casual": "カジュアル", "girly": "ガーリー", "elegant": "きれいめ", "street": "ストリート", "natural": "ナチュラル",
          "mode": "モード", "sporty": "スポーティ", "jirai": "地雷系"}
TYPES = {"skirt": "スカート", "pants": "パンツ", "mini": "ミニ丈", "long": "ロング丈", "boots": "ブーツ", "sneakers": "スニーカー",
         "heels": "ヒール"}
# 服の性質のタグ (好みのくじ・点には使わない. TYPES に足すと好みのくじがずれる): tights = 脚と下半身も覆う靴下 (大人の場面の服の
# 覆う所. defaults/intimacy.json の garments の tag_covers)
TRAITS = {"tights": "タイツ"}
# こだわりの部位 (区分 → 部位. ワンピースはトップスと同じ)
FUSS_PART = {"hat": "hat", "top": "top", "onepiece": "top", "bottom": "bottom", "legwear": "legwear", "shoes": "shoes", "acc": "acc",
             "outer": "outer"}
FUSS_LABEL = {"hat": "ハット", "top": "トップス・ワンピース", "bottom": "ボトムス", "legwear": "ソックス・タイツ", "shoes": "靴",
              "acc": "アクセサリー", "outer": "アウター"}
FUSS_MUL = {0: 0.3, 1: 1.0, 2: 1.6}
# 性格ごとの系統 (1 つ目は必ず, 2 つ目は寄せる)
PERSONA_STYLE = {
    "teinei": ("elegant", "natural"), "amaenbo": ("girly", "jirai"), "aneki": ("elegant", "mode"), "boyish": ("sporty", "street"),
    "cool": ("mode", "elegant"), "genki": ("casual", "sporty"), "jimuteki": ("elegant", "casual"), "kedakai": ("elegant", "mode"),
    "mukuchi": ("natural", "casual"), "ojousama": ("elegant", "girly"), "osananajimi": ("casual", "girly"),
    "otokomae": ("street", "sporty"), "ottori": ("natural", "girly"), "tenshin": ("girly", "casual"), "tsundere": ("girly", "street"),
    "uchiki": ("natural", "girly"), "sadist": ("mode", "jirai"), "itazura": ("street", "casual"), "hikutsu": ("casual", "natural"),
    "byoujaku": ("natural", "elegant"), "hitonatsukko": ("casual", "girly"), "fushigi": ("natural", "jirai"),
    "rikejo": ("casual", "mode"), "shikkari": ("elegant", "casual"), "yareyare": ("casual", "street"),
    "rakuten": ("casual", "sporty"), "seijitsu": ("elegant", "natural"),
    "mujaki": ("casual", "jirai")}
STYLE_COLORS = {"casual": ("white", "navy", "grey", "blue", "beige"), "girly": ("pink", "white", "light_blue", "beige", "red"),
                "elegant": ("white", "beige", "navy", "black", "grey"), "street": ("black", "khaki", "grey", "red", "yellow"),
                "natural": ("beige", "brown", "khaki", "green", "white"), "mode": ("black", "white", "grey", "navy", "purple"),
                "sporty": ("blue", "white", "black", "yellow", "green", "red"), "jirai": ("black", "pink", "white", "purple", "red")}
STYLE_TYPES = {"casual": {"pants": 1, "sneakers": 1}, "girly": {"skirt": 1}, "elegant": {"heels": 1},
               "street": {"pants": 1, "sneakers": 1}, "natural": {"long": 1, "heels": -1}, "mode": {"boots": 1},
               "sporty": {"sneakers": 1, "pants": 1, "heels": -1}, "jirai": {"mini": 1, "skirt": 1, "sneakers": -1}}


def _age(char):
    try:
        return int(char.get("age"))
    except (TypeError, ValueError):
        return None


def default_fashion(char):
    """服の好みの初期値 (キャラ id・性格・年齢・暮らし・好きなものから. 毎回同じ)."""
    pid = char.get("persona_id") or ""
    rng = random.Random(int(hashlib.md5(("%s|%s|fashion" % (char.get("id", ""), pid)).encode("utf-8")).hexdigest()[:8], 16))
    first, second = PERSONA_STYLE.get(pid, ("casual", "natural"))
    styles = [first]
    if rng.random() < 0.6:
        age, life = _age(char), (char.get("life") or {}).get("type")
        w = {k: (8.0 if k == second else 1.0) for k in STYLES if k != first}
        if "elegant" in w and ((age is not None and age >= 30) or life == "office"):
            w["elegant"] *= 2
        if age is not None and age <= 20:
            for k in ("girly", "street"):
                if k in w:
                    w[k] *= 2
        ks = sorted(w)
        styles.append(rng.choices(ks, [w[k] for k in ks])[0])
    pal = []
    for s in styles:
        pal += [c for c in STYLE_COLORS[s] if c not in pal]
    colors = []
    for _ in range(rng.choice((1, 2, 2, 3))):
        colors.append(rng.choice([c for c in pal if c not in colors]))
    out_pal = [c for c in COLORS if c not in pal and not COLORS[c][2]]
    bad = rng.sample(out_pal, min(len(out_pal), rng.choice((0, 1, 1, 2))))
    types = {}
    for s in styles:
        for t, v in STYLE_TYPES[s].items():
            types[t] = types.get(t, 0) + v
    types = {t: (1 if v > 0 else -1) for t, v in types.items() if v}
    if rng.random() < 0.3:                    # ひとつ, 系統と関係ない好き嫌い
        types.setdefault(rng.choice(sorted(TYPES)), rng.choice((1, -1)))
    dl, dd = items_mod.PERSONA_LIKES.get(pid, ([], []))
    likes = char.get("likes") if char.get("likes") is not None else dl
    dislikes = char.get("dislikes") if char.get("dislikes") is not None else dd
    fuss = {}
    for _ in range(2 if "fashion" in (likes or []) else 1):
        fuss[rng.choice([x for x in ("shoes", "top", "bottom", "acc") if x not in fuss])] = 2
    lo = [x for x in ("hat", "legwear", "acc", "outer") if x not in fuss]
    for p in rng.sample(lo, 2 if "fashion" in (dislikes or []) else rng.choice((1, 2))):
        fuss[p] = 0
    return {"styles": styles, "colors": colors, "bad_colors": bad, "types": types, "fuss": fuss}


def _int(v, d=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return d


def norm_fashion(f):
    """服の好みを確かめる (知らない語は捨てる・数の上限・好きな色と苦手な色は重ねない)."""
    f = f if isinstance(f, dict) else {}
    colors = [c for c in f.get("colors") or [] if c in COLORS][:3]
    return {"styles": [s for s in f.get("styles") or [] if s in STYLES][:2], "colors": colors,
            "bad_colors": [c for c in f.get("bad_colors") or [] if c in COLORS and c not in colors][:2],
            "types": {t: (1 if _int(v) > 0 else -1) for t, v in (f.get("types") or {}).items() if t in TYPES and _int(v)},
            "fuss": {p: (2 if _int(v, 1) >= 2 else 0) for p, v in (f.get("fuss") or {}).items() if p in FUSS_LABEL and _int(v, 1) != 1}}


def fashion_of(char):
    """キャラの服の好み (定義に無ければ初期値)."""
    f = char.get("fashion")
    return norm_fashion(f) if isinstance(f, dict) else default_fashion(char)


def fuss_of(char, slot):
    """その区分へのこだわり: 0 どうでもいい / 1 ふつう / 2 こだわる (一式・ランジェリーは 1)."""
    p = FUSS_PART.get(slot)
    return int(fashion_of(char)["fuss"].get(p, 1)) if p else 1


def fit(char, o, color=None):
    """その服がその人の好みに合う度 (-1〜+1 に切ってから, こだわる部位は ×1.6, どうでもいい部位は ×0.3).
    color: 色 (省くと o の色. "" で色を見ない)."""
    f = fashion_of(char)
    tags = o.get("tags") or []
    x = 0.0
    st = [t for t in tags if t in STYLES]
    if st and f["styles"]:
        x += 0.5 if any(t in f["styles"] for t in st) else -0.2
    x += sum(0.4 * f["types"].get(t, 0) for t in tags if t in TYPES)
    color = o.get("color") if color is None else color
    if color and color in f["colors"]:
        x += 0.4
    elif color and color in f["bad_colors"]:
        x -= 0.6
    return max(-1.0, min(1.0, x)) * FUSS_MUL[fuss_of(char, o.get("slot"))]


def migrate_fashion():
    """服の好みの無いキャラの定義に, 初期値を一度だけ書く (S36). 書いた数を返す."""
    n = 0
    for c in store.all_characters().values():
        if "fashion" not in c:
            store.save_character(c)           # save_character が初期値を書く
            n += 1
    return n


_DEF_TAGS = {}


def _default_tags():
    """既定の服の一覧の id → tags (S36 より前の一覧でタグの無い服を補う)."""
    if not _DEF_TAGS:
        for o in store.load(os.path.join(store.DEFAULTS, "outfits.json"), []) or []:
            _DEF_TAGS[o.get("id")] = list(o.get("tags") or [])
    return _DEF_TAGS


_DEF_GROUPS = {}
_DEF_WARM = {}


def _default_warm():
    """既定の服の一覧の id → 部位ごとの防寒 warm (F37 より前に直した服で欄の無いものを補う)."""
    if not _DEF_WARM:
        for o in store.load(os.path.join(store.DEFAULTS, "outfits.json"), []) or []:
            if isinstance(o.get("warm"), dict):
                _DEF_WARM[o.get("id")] = dict(o["warm"])
    return _DEF_WARM


def _default_groups():
    """既定の服の一覧の id → group (S62 より前の一覧で欄の無い服を補う)."""
    if not _DEF_GROUPS:
        for o in store.load(os.path.join(store.DEFAULTS, "outfits.json"), []) or []:
            if o.get("group"):
                _DEF_GROUPS[o.get("id")] = o["group"]
    return _DEF_GROUPS


# S62 で pos を変えた既定の服 (defaults/outfits_prev_pos.json に以前の pos): ドレス類は部品で重ねられる小物 (帽子・髪飾り・タイツ・
# イヤリング・羽織り) を外し, コスプレは本体 (pos) と装飾 (deco: [{pos, name}]. 1 つずつ外せる) に分けた.
# 以前の既定のままの服だけ, いまの既定の pos と deco に書き換える (自分で変えた pos は触らない).
PREV_POS_FILE = "outfits_prev_pos.json"


def resync_dress_pos(items):
    """以前の既定の pos のままの服を, いまの既定の pos・deco にする (何度当てても同じ). 書き換えた数."""
    prev = store.load(os.path.join(store.DEFAULTS, PREV_POS_FILE), {}) or {}
    if not prev:
        return 0
    dmap = {d.get("id"): d for d in store.load(os.path.join(store.DEFAULTS, "outfits.json"), []) or []}
    n = 0
    for o in items:
        old, d = prev.get(o.get("id")), dmap.get(o.get("id"))
        if not old or not d or (o.get("slot") or "set") != "set":
            continue
        keep, sh = split_shoes(o.get("pos") or "")
        if keep != old:
            continue
        if "shoes" not in o:                  # 靴の欄の無い一式 (S54 より前): 靴の語は欄へ
            o["shoes"] = sh
        o["pos"] = d.get("pos", "")
        if d.get("deco"):
            o["deco"] = [dict(x) for x in d["deco"]]
        n += 1
    return n


def norm_deco(v):
    """装飾の欄を [{pos, name}] に (pos の無いもの・重なりは除く)."""
    out, seen = [], set()
    for x in v or []:
        if isinstance(x, str):
            x = {"pos": x}
        pos = str((x or {}).get("pos") or "").strip()
        if pos and "," not in pos and pos not in seen:
            seen.add(pos)
            out.append({"pos": pos, "name": str(x.get("name") or pos).strip()})
    return out


# 靴の語 (S54. 一式の pos からこれを含む項目を shoes へ分ける)
SHOE_RE = re.compile(r"\b(sneakers?|loafers?|sandals?|boots?|geta|zori|heels|slippers|shoes?|mary janes?|pumps|stilettos?|clogs)\b", re.I)


def split_shoes(pos):
    """pos を (靴の語を除いた pos, 靴の語) に分ける (カンマ区切りの項目ごと)."""
    keep, shoes = [], []
    for t in (pos or "").split(","):
        t = t.strip()
        if t:
            (shoes if SHOE_RE.search(t) else keep).append(t)
    return ", ".join(keep), ", ".join(shoes)


def dressed(o, outing, off=()):
    """描く形の 1 着: 一式は装飾 (deco. off で外したものを除く. S62) を足し, 外にいるときだけ靴 (shoes) を足す (部品の靴と同じ決まり. S54)."""
    if not o or o.get("slot") != "set":
        return o
    extra = [x["pos"] for x in o.get("deco") or [] if x["pos"] not in (off or ())]
    if outing and o.get("shoes"):
        extra.append(o["shoes"])
    if not extra:
        return o
    return dict(o, pos=", ".join(x for x in [o.get("pos")] + extra if x))


def _norm(o):
    o = dict(o)
    o["id"] = str(o.get("id") or "o" + uuid.uuid4().hex[:6])
    o.setdefault("name", o["id"])
    o.setdefault("icon", "👕")
    o["kind"] = o.get("kind") if o.get("kind") in KINDS else "casual"
    slot = o.get("slot")
    if slot not in SLOTS:                     # 区分の無い服 (以前の形): アウターは outer, ほかは一式
        slot = "outer" if o["kind"] == OUTER else ("top" if o["kind"] == "part" else "set")
    o["slot"] = slot
    if slot == "outer":
        o["kind"] = OUTER
    elif slot != "set":
        o["kind"] = "part"
    elif o["kind"] == "part":
        o["kind"] = "casual"
    o["colors"] = [c for c in o.get("colors") or [] if c in COLORS]
    o["match"] = [str(m).strip().lower() for m in o.get("match") or [] if str(m).strip()]
    tags = o.get("tags")
    if tags is None:                          # タグの無い服 (S36 より前の一覧): 既定の同じ id のタグで補う (データは書き換えない)
        tags = _default_tags().get(o["id"]) or []
    o["tags"] = [t for t in tags if t in STYLES or t in TYPES or t in TRAITS]
    o["bold"] = max(0, min(3, int(o.get("bold") or 0)))
    o["outing_ok"] = bool(o.get("outing_ok"))
    o["seasons"] = [s for s in o.get("seasons") or [] if s in SEASONS]
    o["price"] = max(0, int(o.get("price") or 0))
    o["places"] = list(o.get("places") or ["mall"])
    for k in ("when", "pos", "neg"):
        o[k] = o.get(k) or ""
    o.pop("warm_est", None)                   # 画面の見積もり (保存しない)
    if isinstance(o.get("warm"), dict):       # 部位ごとの防寒 (F37): 書いてあれば確かめ, 無ければ既定の同じ id の値で補う (データは書き換えない)
        o["warm"] = {p: round(max(0.0, min(5.0, float(v))), 2) for p, v in o["warm"].items()
                     if p in season_mod.PARTS and isinstance(v, (int, float)) and not isinstance(v, bool)}
    elif "warm" not in o and o["id"] in _default_warm():
        o["warm"] = dict(_default_warm()[o["id"]])
    else:
        o.pop("warm", None)
    if slot == "set":                         # 一式の分け方 (S62): 欄の無い服 (以前の一覧) は既定の同じ id で補う (データは書き換えない)
        g = o.get("group") if "group" in o else _default_groups().get(o["id"], "costume" if o["kind"] == "costume" else "")
        o["group"] = g if g in GROUPS else ""
        o["deco"] = norm_deco(o.get("deco"))
    else:
        o.pop("group", None)
        o.pop("deco", None)
    if slot == "set":                         # 一式の靴 (S54): 欄の無い一式は pos の靴の語を移す (欄があれば移さない)
        if "shoes" in o:
            o["shoes"] = str(o.get("shoes") or "").strip()
        else:
            o["pos"], o["shoes"] = split_shoes(o["pos"])
    else:
        o.pop("shoes", None)
    return o


def colored(o):
    """色違いで売る服か ({color} を含む)."""
    return "{color}" in (o.get("pos") or "")


_COLOR_MEMO = {}      # (キャラ id, 部品 id, 売っている色) → 色 (Wardrobe._color. 答えはこの 3 つだけで決まる)


def sell_colors(o):
    return (o.get("colors") or list(COLORS)) if colored(o) else []


def split_key(key):
    """品の鍵 "<id>:<色>" → (id, 色). 色の無い服は (id, None)."""
    key = str(key or "")
    if ":" in key:
        i, c = key.rsplit(":", 1)
        if c in COLORS:
            return i, c
    return key, None


def key_of(oid, color=None):
    return "%s:%s" % (oid, color) if color else oid


def paint(o, color):
    """服の一覧の 1 着に色を付けたもの (鍵・名前・pos)."""
    if not colored(o):
        return dict(o, key=o["id"], color=None)
    color = color if color in sell_colors(o) else sell_colors(o)[0]
    return dict(o, key=key_of(o["id"], color), color=color, base_name=o["name"],
                name="%s（%s）" % (o["name"], COLORS[color][0]), pos=o["pos"].replace("{color}", COLORS[color][1]))


def _base_tags(o):
    """文の中でこの部品とみなす語 (pos から {color} を抜いたもの + 別名)."""
    if o["slot"] in ("set", "outer", "lingerie") or not colored(o):
        return []
    first = o["pos"].split(",")[0].replace("{color}", "").strip().lower()
    return [t for t in [first] + o["match"] if t]


def _same(a, b, prev=None):
    """服の中身が同じか. prev (id → 以前の既定の pos. S62) があれば, b の pos が a の以前の既定の pos でも同じとみなす."""
    k = ("name", "neg", "when", "outing_ok")
    if not all((a.get(x) or "") == (b.get(x) or "") for x in k):
        return False
    old = (prev or {}).get(a.get("id"))
    return (a.get("pos") or "") == (b.get("pos") or "") or bool(old and split_shoes(b.get("pos") or "")[0] == old)


class Wardrobe:
    def __init__(self, app):
        self.app = app
        self.items = None
        self._pidx = None          # _parts_index の作り置き (見る欄, 索引)

    # ------------------------------------------------------------------ 服の一覧
    def path(self):
        return store.dpath("outfits.json")

    def load(self):
        items = store.sync_list_defaults("outfits.json")     # 既定に後から増えた服も足す (消したものは戻さない)
        items = self._resync_shops(items)
        if resync_dress_pos(items):
            store.save(self.path(), items)
        self.items = [_norm(o) for o in items]
        self._register_shop()
        return self.items

    SHOPS_MARK = "outfits.json.shops"

    def _resync_shops(self, items):
        """服屋の多様化 (1.8.0beta) を, いまの服の一覧へ一度だけ当てる: 既定にある服で, 売っている店が以前の既定の形
        (モールと商店街だけ) のままのものを, 新しい既定の店に. 店を自分で変えた服・自作の服は触らない. 当てたら印を残す."""
        mark = store.dpath(self.SHOPS_MARK)
        if os.path.exists(mark):
            return items
        dmap = {d.get("id"): d for d in store.load(os.path.join(store.DEFAULTS, "outfits.json"), []) or []}
        n = 0
        for o in items:
            d, pl = dmap.get(o.get("id")), list(o.get("places") or ["mall"])
            if d and "mall" in pl and set(pl) <= {"mall", "shopping_street"} and pl != d.get("places"):
                o["places"] = list(d.get("places") or ["mall"])
                n += 1
        if n:
            store.save(self.path(), items)
        store.save(mark, {"t": time.time(), "n": n})
        return items

    def all(self):
        return self.items if self.items is not None else self.load()

    def get(self, oid):
        """服の一覧の 1 着 (id で. 色の付いた鍵なら, その色を付けたもの)."""
        i, c = split_key(oid)
        o = next((o for o in self.all() if o["id"] == i), None)
        if o and c:
            return paint(o, c) if colored(o) else None
        return o

    def save_all(self, items):
        """設定から一覧を保存する. id が重なれば断る. 持っている人がいる服を消しても, その人の持ち物からは外れるだけ."""
        out = [_norm(o) for o in items]
        ids = [o["id"] for o in out]
        if len(ids) != len(set(ids)):
            raise ValueError("服の id が重なっています")
        old = {o["id"]: o for o in self.all()}
        for o in out:                          # サンプル画像は画面の古い一覧で消さない
            if "sample" not in o and old.get(o["id"], {}).get("sample"):
                o["sample"] = old[o["id"]]["sample"]
        store.save(self.path(), out)
        self.items = out
        self._register_shop()
        return out

    def set_sample(self, oid, rel):
        items = store.load(self.path(), []) or []
        for o in items:
            if o.get("id") == oid:
                o["sample"] = rel
        store.save(self.path(), items)
        self.items = [_norm(o) for o in items]

    def sample_prompt(self, o):
        """サンプル画像のプロンプト: 共通 + サンプルのキャラ (服装のトークンは black hair の前) + 服装の Negative."""
        s = self.app.settings
        pr = s.get("prompt") or {}
        tmpl = ((s.get("images") or {}).get("sample_prompt") or self.app.prompts.get(SAMPLE_PROMPT_KEY)["pos"])
        pos = dressed(o, True).get("pos", "").replace("{color}", "white")   # 色違いの部品は白で描く. サンプルは外の形 (一式は靴も)
        sl = o.get("slot")
        if sl not in ("set", "outer", "lingerie", "onepiece"):   # 部品 1 つ: ほかは無地の既定で (上か下が無いと裸に描かれる)
            pos = ", ".join([pos] + [self.app.prompts.get(f)["pos"] for k, f in SAMPLE_FILL_KEYS if k != sl])
        body = tmpl.replace("{outfit}", pos) if "{outfit}" in tmpl else "%s, %s" % (pos, tmpl)
        from .engine import join_tags
        return join_tags([pr.get("prefix_pos", ""), body]), join_tags([pr.get("prefix_neg", ""), o.get("neg", "")])

    def _register_shop(self):
        """値段のある服を, 店の品物 (持ち物の "outfit:<id>") として並べる. プレゼントにできる."""
        for k in [k for k in items_mod.CATALOG if k.startswith("outfit:")]:
            del items_mod.CATALOG[k]
        for o in self.items:
            if o["price"] <= 0:
                continue
            for v in [paint(o, c) for c in sell_colors(o)] or [dict(o, key=o["id"], color=None)]:   # 色違いは色ごとに 1 品
                items_mod.CATALOG["outfit:" + v["key"]] = {
                    "id": "outfit:" + v["key"], "name": v["name"], "icon": o["icon"], "kind": "outfit", "price": o["price"],
                    "places": o["places"], "tags": ["fashion"], "giftable": True, "essential": False,
                    "outfit": v["key"], "bold": o["bold"], "slot": o["slot"], "okind": o["kind"], "ogroup": o.get("group", ""), "color": v["color"],
                    "variant_of": "outfit:" + o["id"] if v["color"] else None, "base_name": o["name"],
                    "otags": o["tags"], "seasons": o["seasons"]}      # 服の棚の絞り込み (S37)

    # ------------------------------------------------------------------ 持っている服
    def owned_ids(self, char):
        """持っている服の鍵 (色違いの部品は "<id>:<色>". 色の無い持ち物 (最初の服・移した部品) は, その人の毎回同じ色. S62 段 2)."""
        out = []
        for x in char.get("clothes") or []:
            c = x.get("color")
            if not c:
                o = self.get(x.get("id"))
                c = self._color(char, o) if o else None
            out.append(key_of(x.get("id"), c))
        return out

    def owned(self, char):
        """その人が持っている服 (一覧の中身に, その人用の上書きを重ねたもの. 色違いの部品は色を付けて. key が鍵)."""
        idx = self._index()
        return [self._own(char, x, idx[x.get("id")]) for x in char.get("clothes") or [] if x.get("id") in idx]

    def _index(self):
        """id → 一覧の 1 着 (同じ id は先のもの). 服ごとに一覧を頭から探さない (場面を作るたびに何十回も呼ばれる)."""
        idx = {}
        for o in self.all():
            idx.setdefault(o["id"], o)
        return idx

    def _own(self, char, x, o):
        """持っている 1 着 (char.clothes の x) を, 一覧の o に色とその人用の上書きを重ねて作る (owned の 1 行)."""
        o = paint(o, x.get("color") or self._color(char, o))
        o = dict(o, owned_from=x.get("from", "default"), owned_t=x.get("t") or 0, owned_out=bool(x.get("out")), owned_why=x.get("why") or "")
        for k in ("pos", "neg"):
            if (x.get(k) or "").strip():
                o[k] = x[k]
        if o["slot"] == "set" and (x.get("pos") or "").strip():     # その人用の pos も靴の語は分ける (S54)
            o["pos"], sh = split_shoes(o["pos"])
            o["shoes"] = sh or o.get("shoes", "")
            o["deco"] = []                   # その人用の pos は見た目のすべて (装飾は重ねない. S62)
        return o

    def _own_key(self, char, x, o):
        """owned の 1 着の鍵を, 作らずに出す (paint と同じ色の決め方)."""
        if not colored(o):
            return o["id"]
        cs = sell_colors(o)
        c = x.get("color") or self._color(char, o)
        return key_of(o["id"], c if c in cs else cs[0])

    def item(self, char, key):
        """持っている服 (鍵で. 色違いの部品で色の無い鍵なら, 持っている最初の色). owned から探すのと同じ答えを, 当たった 1 着だけ作って返す."""
        idx = self._index()
        own = [(x, idx[x.get("id")]) for x in char.get("clothes") or [] if x.get("id") in idx]
        hit = next(((x, o) for x, o in own if self._own_key(char, x, o) == key), None) or next(((x, o) for x, o in own if o["id"] == key), None)
        return self._own(char, *hit) if hit else None

    def give_to(self, char, key, src, t=None, why=None):
        """持っている服に足す (定義は全体なので, 全ワールドで持っていることになる). key は鍵 (色違いの部品は "<id>:<色>").
        why: 本人が買った理由 (need 足りない / want 欲しい. F37)."""
        if key in self.owned_ids(char):
            return False
        oid, color = split_key(key)
        c = store.all_characters().get(char["id"]) or char
        x = {"id": oid, "from": src, "t": t or time.time()}
        if color:
            x["color"] = color
        if why:
            x["why"] = why
        c.setdefault("clothes", []).append(x)
        store.save_character(c)
        if char is not c:
            char["clothes"] = c["clothes"]
        return True

    def mark_out(self, char, key):
        """持っている靴を「外で履いた」にする (下ろしたてでなくなる. S68). 書いたら True."""
        oid, color = split_key(key)
        c = store.all_characters().get(char["id"]) or char
        for x in c.get("clothes") or []:
            if x.get("id") == oid and (not x.get("color") or x.get("color") == color) and not x.get("out"):
                x["out"] = True
                store.save_character(c)
                if char is not c:
                    char["clothes"] = c["clothes"]
                return True
        return False

    # ------------------------------------------------------------------ 部品の組み合わせ (コーデ) と色
    @staticmethod
    def _color(char, o, rng=None, near=(), pref=None):
        """その人のその部品の色 (持っていなければ, キャラ id と部品から毎回同じに決まる. 無彩色に寄せる).
        near: 一緒に着る部品の色 (違う有彩色どうしは選ばれにくい). pref: 服の好み (本人が買うときだけ. 好きな色 ×3・苦手 ×0.15.
        描く色の既定は変えない)."""
        cs = sell_colors(o)
        if not cs:
            return None
        memo = rng is None and not near and not pref
        if memo:                                 # キャラ id と部品だけで決まる色は覚えておく (毎回 md5 とくじを引き直さない)
            mk = (char.get("id", ""), o["id"], tuple(cs))
            got = _COLOR_MEMO.get(mk)
            if got is not None:
                return got
        if rng is None:
            h = int(hashlib.md5(("%s|%s" % (char.get("id", ""), o["id"])).encode("utf-8")).hexdigest()[:8], 16)
            rng = random.Random(h)
        w = []
        for c in cs:
            x = 2.0 if COLORS[c][2] else 1.0
            if pref:
                x *= 3.0 if c in pref["colors"] else 0.15 if c in pref["bad_colors"] else 1.0
            for b in near:
                x *= Wardrobe._match(c, b)
            w.append(x)
        got = rng.choices(cs, w)[0]
        if memo:
            if len(_COLOR_MEMO) > 20000:
                _COLOR_MEMO.clear()
            _COLOR_MEMO[mk] = got
        return got

    def own_color(self, char, oid):
        """その人が持っているその部品の色 (最初に手に入れたもの). 持っていなければ None."""
        return next((x.get("color") for x in char.get("clothes") or [] if x.get("id") == oid and x.get("color")), None)

    def _parts_index(self):
        """(語, 正規表現, 部品) を長い語から. 見るのは slot・pos・match だけなので, それと服そのものが同じなら作り直さない."""
        sig = tuple((id(o), o["slot"], o["pos"], tuple(o.get("match") or ())) for o in self.all())
        if self._pidx and self._pidx[0] == sig:
            return self._pidx[1]
        out = []
        for o in self.all():
            for t in _base_tags(o):
                out.append((t, re.compile(r"(?<![\w-])%s(?![\w-])" % re.escape(t), re.I), o))
        out.sort(key=lambda x: -len(x[0]))
        self._pidx = (sig, out)
        return out

    def find_parts(self, text):
        """文を , で区切り, 部品の名前を含むかけらを探す: [(かけら, 部品 or None)]."""
        idx = self._parts_index()
        out = []
        for tok in [t.strip() for t in (text or "").split(",")]:
            if not tok:
                continue
            hit = next((o for _, rx, o in idx if rx.search(tok)), None)
            out.append((tok, hit))
        return out

    def resolve(self, char, text):
        """文の服装の中の部品に, その人の色を付ける (色の語があるかけらはそのまま). 描くたびに色が変わらないように."""
        if not text or not char:
            return text or ""
        out = []
        for tok, o in self.find_parts(text):
            if o and not COLOR_WORDS.search(tok):
                c = self.own_color(char, o["id"]) or self._color(char, o)
                tok = "%s %s" % (COLORS[c][1], tok)
            out.append(tok)
        return ", ".join(out)

    def seed_usual(self, char):
        """いつもの服・お出かけ着の文に出てくる部品を, その色でその人の持っている服にする (文ごとに一度だけ). 足した数を返す."""
        texts = [char.get("outfit_default") or "", char.get("outfit_outing") or ""]
        seen = list(char.get("usual_seen") or [])
        todo = [t for t in texts if t and t not in seen]
        if not todo:
            return 0
        n = 0
        have = {x.get("id") for x in char.get("clothes") or []}
        for t in todo:
            near = []
            for tok, o in self.find_parts(t):
                if not o:
                    continue
                if o["id"] in have:
                    near.append(self.own_color(char, o["id"]))
                    continue
                m = COLOR_WORDS.search(tok)
                c = next((k for k, v in COLORS.items() if m and m.group(1).lower() in (k, v[1].split()[0])), None)
                if c not in sell_colors(o):
                    c = self._color(char, o, near=[x for x in near if x])
                near.append(c)
                # 時刻は付けない (最初から持っている服と同じ. 別の PC で同じ人を読み込んでも同じ定義になるように)
                char.setdefault("clothes", []).append({"id": o["id"], "color": c, "from": "default"})
                have.add(o["id"])
                n += 1
        char["usual_seen"] = (seen + todo)[-6:]
        store.save_character(char)
        return n

    def coord_items(self, char, coord):
        """コーデ {区分: 鍵} を, 持っている服の並び (区分の順) に. 持っていない・区分の合わないものは除く."""
        out = []
        for k in COORD_KEYS:
            key = (coord or {}).get(k)
            o = self.item(char, key) if key else None
            if o and o["slot"] == key_slot(k) and o["key"] not in [x["key"] for x in out] and (k != "set" or o.get("group")):
                out.append(o)
        keep = set(pack_coord(out).values())          # ワンピース・ドレス類と並ばない区分は外す
        return [o for o in out if o["key"] in keep]

    @staticmethod
    def drawn(parts, outing, off=(), shoes_in=False):
        """描く部品: 靴は外にいるときだけ (家の中でも履いてもらう頼み shoes_in があれば家でも. S68),
        ランジェリーはトップスもワンピース (ドレス類・コスプレ) も無いときだけ.
        ドレス類・コスプレは装飾 (off で外したものを除く) を足し, 靴の部品を重ねていなければ自分の靴 (靴を描くときだけ)."""
        feet = outing or bool(shoes_in)
        covered = any(o["slot"] in ("top", "onepiece", "set") for o in parts)
        shoes = any(o["slot"] == "shoes" for o in parts)
        return [dressed(o, feet and not shoes, off) if o["slot"] == "set" else o for o in parts
                if not (o["slot"] == "shoes" and not feet) and not (o["slot"] == "lingerie" and covered)]

    def coord_bold(self, char, coord, outing=False):
        """コーデの大胆さ: 描かれる部品のいちばん大胆なもの."""
        return max([o["bold"] for o in self.drawn(self.coord_items(char, coord), outing)] or [0])

    def norm_off(self, char, key, off):
        """外した装飾 (画面から) を確かめる: その服 key の装飾の pos だけ, 装飾の順に. 無ければ [] (S62)."""
        o = self.item(char, key) if key else None
        want = set(off or []) if isinstance(off, (list, tuple)) else set()
        return [x["pos"] for x in (o or {}).get("deco") or [] if x["pos"] in want]

    def coord_view(self, char, coord, outing=False, off=(), shoes_in=False):
        """コーデを, 一式の服と同じ形の 1 着に (pos・名前・大胆さ・外に着ていけるか). off: 外した装飾 (S62).
        shoes_in: 家の中でも靴を履いている (S68)."""
        parts = self.coord_items(char, coord)
        d = self.drawn(parts, outing, off, shoes_in)
        top = any(o["slot"] in ("top", "onepiece", "set") for o in parts)
        low = any(o["slot"] in ("bottom", "onepiece", "set") for o in parts)
        worn = [o for o in parts if not (o["slot"] == "lingerie" and top)]       # 上に着ていれば下着は外から見えない
        return {"id": "coord", "key": "coord", "slot": "coord", "kind": "coord", "icon": "👚",
                "name": "・".join(o["name"] for o in parts if o["slot"] != "lingerie" or not top) or "（何も着ていない）",
                "pos": ", ".join(o["pos"] for o in d), "neg": ", ".join(o["neg"] for o in d if o.get("neg")),
                "bold": max([o["bold"] for o in d] or [0]), "when": "", "seasons": [],
                "warm": season_mod.layer(d),              # 重ね着の部位ごとの暖かさ (描かれる部品. F37)
                "outing_ok": top and low and all(o["outing_ok"] for o in worn),
                "coord": pack_coord(parts)}

    def norm_coord(self, char, coord):
        """画面から来たコーデを確かめる (持っている・区分が合う). 合わなければ ValueError."""
        if not isinstance(coord, dict):
            raise ValueError("組み合わせの形が違います")
        parts = []
        for k in COORD_KEYS:                     # 鍵の順に見る (アクセサリーは acc → acc2 → acc3)
            key = coord.get(k)
            if not key:
                continue
            o = self.item(char, key)
            if not o or o["slot"] != key_slot(k):
                raise KeyError("服が見つかりません: %s" % key)
            if k == "set" and not o.get("group"):
                raise ValueError("%sはほかの服と組み合わせられません" % o["name"])
            parts.append(o)
        bad = [k for k, v in coord.items() if v and k not in COORD_KEYS]
        if bad:
            raise ValueError("その区分は組み合わせに入れられません: %s" % bad[0])
        out = pack_coord(parts)                   # 同じアクセサリーの重なりを除き, acc から詰める. 並ばない区分は外す
        if not out:
            raise ValueError("服を選んでください")
        return out

    @staticmethod
    def as_coord(o):
        """着る 1 着を, コーデの形に (組み合わせならそのまま, ドレス類・コスプレなら枠 set に). 表せなければ {} (S62)."""
        if not o:
            return {}
        if o.get("coord"):
            return dict(o["coord"])
        return {"set": o["key"]} if o.get("slot") == "set" and o.get("group") else {}

    def current_coord(self, char, st, base=None):
        """いま着ている服を部品の組み合わせで ({} なら部品で表せない: 一式・文の服装). base: 場面 (本人が選んだ服 self_coord)."""
        return self.as_coord(self.worn(char, st)) or (base or {}).get("self_coord") or {}

    def without(self, char, st, off, base=None, coord=None):
        """区分 off を外した服 {pos, neg, coord}. 部品で表せない服なら None (タグだけで描く). coord: 着ている組み合わせ (無ければいまの服).
        脱衣ゲームの脱ぐ段階 (games.stage_outfit) と大人の場面 (core/intimscene.py) が同じこれを使う (片方だけの脱ぎ方を作らない)."""
        coord = coord or self.current_coord(char, st, base)
        if not coord:
            return None
        left = {k: x for k, x in coord.items() if key_slot(k) not in set(off or ())}
        v = self.coord_view(char, left) if left else {"pos": "", "neg": ""}
        return {"pos": self.resolve(char, v["pos"]), "neg": v["neg"], "coord": left}

    def preset_coord(self, char, p):
        """組み合わせのプリセット p を, その人の持っている部品の鍵で (足りない部品があれば None)."""
        out = {}
        for sl, pid in (p.get("coord") or {}).items():
            o = self.item(char, pid)
            if not o or o["slot"] != key_slot(sl):
                return None
            out[sl] = o["key"]
        return out

    def presets_view(self, char):
        """その人が選べる組み合わせのプリセット (部品を全部持っているもの): [{id, name, icon, coord}]."""
        out = []
        for p in presets():
            co = self.preset_coord(char, p)
            if co:
                out.append({"id": p["id"], "name": p["name"], "icon": p.get("icon") or "👚", "coord": co})
        return out

    def _preset_cands(self, char, outing):
        """本人が選ぶ服の候補になる組み合わせのプリセット (以前の一式と同じ形: 種類・季節・系統. 名前はプリセットの名前)."""
        out = []
        for p in presets():
            co = self.preset_coord(char, p)
            if not co:
                continue
            v = self.coord_view(char, co, outing)
            own = [self.item(char, k) for k in co.values()]
            out.append(dict(v, id="preset:" + p["id"], name=p["name"], kind=p.get("kind") or "casual", seasons=p.get("seasons") or [],
                            tags=p.get("tags") or [], when="",
                            owned_from="player" if all(o.get("owned_from") == "player" for o in own) else "default"))
        return out

    @staticmethod
    def as_dress(o, now):
        """本人が選んだ 1 着 (self_pick の結果) を, 着せている服 st.dress の形に. 表せなければ None."""
        if not o:
            return None
        if o.get("coord"):
            return {"coord": dict(o["coord"]), "t": now, "by": "her"}
        return {"id": o["key"], "t": now, "by": "her"} if o.get("key") else None

    def worn(self, char, st, outing=False):
        """いま着せている服 (st.dress. 一式なら持っている 1 着, コーデなら coord_view). 無ければ None."""
        d = st.get("dress") or {}
        inn = bool(d.get("shoes_in"))                # 家の中でも靴を履いてもらっている (S68)
        if d.get("coord"):
            v = self.coord_view(char, d["coord"], outing, d.get("off") or (), inn)
            return v if v["pos"] else None
        return dressed(self.item(char, d.get("id")), outing or inn, d.get("off") or ()) if d.get("id") else None

    # ------------------------------------------------------------------ 移行
    def migrate(self):
        """キャラごとの wardrobe を服の一覧へ移す (中身が同じものは 1 つに). 済んでいれば何もしない."""
        defs = store.all_characters()
        todo = [c for c in defs.values() if "wardrobe" in c]
        if not todo:
            return 0
        store.backup("着せ替えの服をキャラごとから服の一覧へ移す")
        items = self.all()
        prev = store.load(os.path.join(store.DEFAULTS, PREV_POS_FILE), {}) or {}     # S62 で服装を変えた既定の服も同じ服に
        for c in todo:
            mine = []
            for w in c.get("wardrobe") or []:
                hit = next((o for o in items if _same(o, w, prev)), None)
                if not hit:
                    o = dict(w)
                    if self.get(o.get("id")) or not o.get("id"):
                        o["id"] = "o" + uuid.uuid4().hex[:6]
                    o.setdefault("bold", 0)
                    o.setdefault("price", 0)            # 自作の服は店には並べない (設定で値段を付ければ並ぶ)
                    hit = _norm(o)
                    items.append(hit)
                if hit["id"] not in [m["id"] for m in mine]:
                    mine.append({"id": hit["id"], "from": "default", "t": time.time()})
                old = w.get("id")
                if old != hit["id"]:            # 着替えている途中の服の id も付け替える (このワールドの状態だけ)
                    self._rename_dress(c["id"], old, hit["id"])
            c["clothes"] = mine
            c.pop("wardrobe", None)
            store.save_character(c)
        self.save_all(items)
        return len(todo)

    PRESETS_MARK = "outfits.json.presets"

    def migrate_presets(self):
        """上下の部品で表せる一式 (以前の既定の 14 着) を, 組み合わせのプリセットに移す (S62 段 2. 一度だけ. 当てたら印を残す).
        - 服の一覧: 以前の既定の服装のままの 14 着を消す (自分で変えた服は一式のまま残し, 持ち主も移さない)
        - キャラの持っている服: 消した服を, そのプリセットの部品 (持っていないものだけ. 贈った記録・時刻を引き継ぐ) とアウターに
        - 各ワールド: いま着ている服を部品の組み合わせに, 持ち物・買うものリストの品を部品の品 (最初の色) に
        一覧から消すのは一度だけ (印). 持ち主と各ワールドの移しは, 一覧に無いプリセットの id を持つ人がいれば毎回当てる
        (印のあとに古い書き出しを読み込んだときも移る). 移した数 (キャラの数) を返す."""
        mark = store.dpath(self.PRESETS_MARK)
        first = not os.path.exists(mark)
        items = self.all()
        drop = []
        if first:
            prev = store.load(os.path.join(store.DEFAULTS, PREV_POS_FILE), {}) or {}
            drop = [o["id"] for o in items if o["slot"] == "set" and preset(o["id"]) and o["id"] in prev
                    and split_shoes(o.get("pos") or "")[0] == split_shoes(prev[o["id"]])[0]]
        have_ids = {o["id"] for o in items if o["id"] not in drop}
        gone = [p["id"] for p in presets() if p["id"] not in have_ids]       # 一覧に無いプリセットの id (自分で変えて残した服は除く)
        defs = store.all_characters()
        todo = [c for c in defs.values() if any(x.get("id") in gone for x in c.get("clothes") or [])]
        if drop or todo:
            store.backup("一式を組み合わせのプリセットに移す")
        if drop:
            self.save_all([o for o in items if o["id"] not in drop])
        for c in todo:
            cl, have = [], {x.get("id") for x in c.get("clothes") or [] if x.get("id") not in gone}
            for x in c.get("clothes") or []:
                if x.get("id") not in gone:
                    cl.append(x)
                    continue
                p = preset(x["id"])
                for pid in list(p["coord"].values()) + ([p["outer"]] if p.get("outer") else []):
                    if pid in have or not self.get(pid):
                        continue
                    have.add(pid)
                    y = {"id": pid, "from": x.get("from", "default")}
                    if x.get("t"):
                        y["t"] = x["t"]
                    cl.append(y)
            c["clothes"] = cl
            store.save_character(c)
            if self.app is not None and getattr(self.app, "chars", None) and c["id"] in self.app.chars:
                self.app.chars[c["id"]]["clothes"] = cl
        if first or todo:
            self._migrate_worlds(gone, defs)
        if first:
            store.save(mark, {"t": time.time(), "gone": drop, "chars": len(todo)})
        return len(todo)

    def _migrate_worlds(self, gone, defs):
        """各ワールドの, 着ている服・持ち物・買うものリストの消した一式を部品に."""
        for w in (store.load_worlds() or {}).get("worlds") or []:
            for cid, c in defs.items():
                f = store.dpath("worlds", w["id"], "state", cid + ".json")
                st = store.load(f)
                d = (st or {}).get("dress") or {}
                if d.get("id") in gone:
                    co = self.preset_coord(store.all_characters().get(cid) or c, preset(d["id"])) or dict(preset(d["id"])["coord"])
                    st["dress"] = {"coord": co, "t": d.get("t") or time.time()}
                    store.save(f, st)
            f = store.dpath("worlds", w["id"], "player.json")
            ps = store.load(f)
            if not ps:
                continue
            hit = False
            for k in ("items", "shop_list"):
                box = ps.get(k)
                if not isinstance(box, dict):
                    continue
                for oid in gone:
                    n = box.pop("outfit:" + oid, None)
                    if n is None:
                        continue
                    hit = True
                    for pid in preset(oid)["coord"].values():
                        o = self.get(pid)
                        if o:
                            iid = "outfit:" + key_of(pid, (sell_colors(o) or [None])[0])
                            box[iid] = box.get(iid, 0) + n if isinstance(n, int) else n
            if hit:
                store.save(f, ps)

    @staticmethod
    def _rename_dress(cid, old, new):
        for w in (store.load_worlds() or {}).get("worlds") or []:
            f = store.dpath("worlds", w["id"], "state", cid + ".json")
            st = store.load(f)
            if st and (st.get("dress") or {}).get("id") == old:
                st["dress"]["id"] = new
                store.save(f, st)

    # ------------------------------------------------------------------ 大胆な服を着てくれるか
    def modesty(self, char):
        return float(self.app.traits(char).get("modesty", 0))

    def accept(self, char, st, o, now, outside=False, others=0, record=True, asks_key="dress_asks", bonus=0.0):
        """大胆な服 (やポーズ・見せて) を頼まれたときの気持ち: ok (ふつう) / eager (ノリノリ) / shy (照れながら) / reluctant (渋々) /
        refuse (断る) / angry (断ったのにしつこく頼まれて怒る). しつこさは asks_key ごとに覚える.
        大胆さは小数でもよい (ポーズの組み合わせ. 段のあいだは補う). 照れくささ silly (ポーズ. 0〜2) は肌の大胆さとは別に,
        おどけが平気な性格 (traits の play) ほど要る点が小さい. 照れくささには恥じらい (modesty) を数えない.
        bonus: 気持ちへの足し引き (ふれあいの体感: 寒い日は寄りたがる・暑い日は嫌がる. S57)."""
        bold = max(0.0, float(o.get("bold") or 0))
        silly = int(o.get("silly") or 0)
        play = max(-1.0, min(1.0, float(self.app.traits(char).get("play", 0) or 0)))
        s_need = SILLY_NEED * silly * (1 - play) * (1.5 if outside else 1.0)
        if bold <= 0 and s_need <= 0:
            return "ok"
        p = st["params"]
        asks = [a for a in st.get(asks_key) or [] if now - a["t"] < 2 * 3600]
        refused = sum(1 for a in asks if not a["ok"])
        need = (bold_need(bold) + (12 * bold if outside else 0) + (6 * bold if others else 0) if bold > 0 else 0) + s_need
        score = 0.5 * (p.get("affection", 40) - 40) + 0.4 * (p.get("trust", 40) - 40) \
            + STAGE_BONUS.get(self.app.bonds.stage(char["id"]), 0) + 0.3 * (p.get("mood", 50) - 50) \
            - (self.modesty(char) * (1 + 0.3 * bold) if bold > 0 else 0) - 12 * refused + float(bonus) + random.uniform(-15, 15) \
            + (self.app.love.bold_bonus(char) if getattr(self.app, "love", None) else 0.0)     # 付き合っている (A82. 点の足し. 決め打ちにしない)
        if random.random() < 0.04 * bold:          # 仲が深くても, 今日はそういう気分じゃないこともある
            score = min(score, need - 13)
        if score >= need + 25:
            feel = "eager" if random.random() < 0.6 - self.modesty(char) / 25.0 else "shy"
        elif score >= need:
            feel = "shy"
        elif score >= need - 12:
            feel = "reluctant"
        else:
            feel = "angry" if refused >= 2 else "refuse"
        if record:
            st[asks_key] = (asks + [{"t": now, "ok": feel not in ("refuse", "angry"), "bold": bold}])[-10:]
        return feel

    def gift_feel(self, char, st, oid, now, rnd=random):
        """服を贈られたとき: bold_no (大胆すぎて受け取れない. 着るのとは別で, 受け取るほうが少し易しい) /
        plain (どうでもいい部位: 受け取るが喜びは小さい) / love (好みに合って喜ぶ) / meh (好みに合わず微妙) /
        fussy (こだわる部位で好みに合わず, そう言う) / yes. 好みは確率で効くだけ (合っても必ず love ではない)."""
        o = self.get(oid) or {}
        if int(o.get("bold") or 0) > 0:
            f = self.accept(char, st, dict(o, bold=max(1, int(o["bold"]) - 1)), now, record=False)
            if f in ("refuse", "angry"):
                return "bold_no"
        if not o:
            return "yes"
        fs = fuss_of(char, o.get("slot"))
        if fs == 0:
            return "plain"
        x = fit(char, o)
        if x >= 0.35 and rnd.random() < min(0.8, 0.3 + 0.5 * x):
            return "love"
        if x <= -0.35 and rnd.random() < min(0.85, 0.3 - 0.4 * x):
            return "fussy" if fs == 2 else "meh"
        return "yes"

    # ------------------------------------------------------------------ 本人の服選び
    def ac_of(self, char, dt=None):
        """本人がいる家の冷暖房の使い方 (S39): あなたの家にいる・あなたと暮らしているなら, あなたの家の使い方. 本人の家は控えめ."""
        app = self.app
        t = dt.timestamp() if dt else None
        if app.bonds.living() == char.get("id") or app.bonds.mode(char.get("id"), t) in ("home", "guest"):
            return app.home.ac_mode()
        return season_mod.AC_DEFAULT

    def temp_feel(self, char, o, dt):
        """家の中で着替えを頼まれたとき, 寒すぎる服か (cold / ""). 外が 15℃ 未満の時期に, どこかの部位 (首・上半身・下半身) の
        ずれが −0.6 より寒い側で, 寒いほど断りやすい (S38・F37. 着てすぐの家の中なので, 外を選ぶときの線 ±1 より浅く見る.
        暖かい時期の家の中では, 薄着でも寒いとは言わない). 室温はその家の冷暖房しだい (S39)."""
        t = season_mod.temp(dt)
        d = season_mod.devs(self.app, char, season_mod.warm(o or {}), t, inside=self.ac_of(char, dt), known=BODY_PARTS)
        c = min(d.values())
        if t >= 15 or c > -0.6:
            return ""
        return "cold" if random.random() < min(0.85, 0.6 * (-c - 0.4)) else ""

    def comfort(self, char, st):
        """本人が自分から着る服の大胆さの上限 (0〜2. 小数. 恥じらいと機嫌の連続値で. 段で切らない. F35):
        1 + (2 − 恥じらい) / 6 + (機嫌 − 50) / 80. 恥じらい 2 の人はふつうの機嫌で 1, 恥じらいが低いほど・機嫌がいいほど上がる.
        着てよい段 (服の大胆さは整数) の割合は, 機嫌 50〜60 で前の段の切り方とほぼ同じ (段 1 以上 6 割前後・段 2 は 1〜2 割)."""
        m = self.modesty(char)
        c = 1.0 + (2.0 - m) / 6.0 + (st["params"].get("mood", 50) - 50) / 80.0
        return round(max(0.0, min(2.0, c)), 3)

    def show_cap(self, char, st):
        """自分から見せる大胆さの上限 (ポーズ・見せる・写メ): 着る服の上限 + ドキドキの上乗せ (30〜50 で 0〜1. 50 からは前と同じ 1. 連続値)."""
        return round(self.comfort(char, st) + max(0.0, min(1.0, (st["params"].get("heart", 0) - 30) / 20.0)), 3)

    # ------------------------------------------------------------------ 気温に合う服 (F37. 部位ごと)
    def text_warm(self, text):
        """文の服装の部位ごとの暖かさと, 分かった部位: (warm, known). 部品 (find_parts) か語 (season.WORD_WARM) で分かったかけらだけ数える.
        何も分からなければ (None, 空)."""
        ws, known = [], set()
        for tok, o in self.find_parts(text):
            if o:
                if o["slot"] == "lingerie":
                    continue
                w = season_mod.warm(o)
                known |= set(PART_OF.get(o["slot"], ()))
            else:
                w = season_mod.word_warm(tok)
                if w is None:
                    continue
            known |= set(w)
            ws.append(w)
        return (season_mod.add(*ws), known) if ws else (None, set())

    def text_parts(self, text):
        """文の服装の部位ごとの暖かさ (分からない部位は見積もり BASE_PARTS)."""
        w, known = self.text_warm(text)
        guess = {p: v for p, v in season_mod.BASE_PARTS.items() if p not in known}
        return season_mod.add(guess, {p: (w or {}).get(p, 0.0) for p in known})

    def scene_warm(self, s):
        """場面の服 (羽織ったアウターを除く) の部位ごとの暖かさ: 服を決めたときの値 (s["warm"]) か, 文の服装から."""
        return s.get("warm") or self.text_parts(s.get("outfit") or "")

    @staticmethod
    def warm_of(o, outing):
        """候補 1 着の部位ごとの暖かさと, 判断する部位 (足元は外で靴が分かるときだけ. 家の中は靴を脱いでいる)."""
        if o.get("coord") is not None or o.get("slot") == "coord":
            w, shoes = dict(o.get("warm") or {}), bool((o.get("coord") or {}).get("shoes"))
        else:
            w, shoes = season_mod.warm(o), False
            sw = season_mod.word_warm(o.get("shoes") or "") if o.get("slot") == "set" and outing and o.get("shoes") else None
            if sw is not None:
                w, shoes = season_mod.add(w, sw), True
        return w, set(BODY_PARTS) | ({"feet"} if outing and shoes else set())

    def _devs(self, char, w, known, t, inside, outers=()):
        """部位ごとのずれ. 外で寒すぎるときは, 持っているアウターのうちいちばん合うものを羽織ったとして."""
        d = season_mod.devs(self.app, char, w, t, inside, known)
        if not outers or season_mod.fits(d) or min(d.values(), default=0.0) >= -1.0:
            return d
        best = d
        for x in outers:
            d2 = season_mod.devs(self.app, char, season_mod.add(w, season_mod.warm(x)), t, inside, known)
            if (season_mod.badness(d2), _sq(d2)) < (season_mod.badness(best), _sq(best)):
                best = d2
        return best

    def self_pick(self, char, st, dt, outing=False, usual=True, text=None):
        """頼まれていないときに本人が選ぶ服. その日・場面ごとに決まり, 見るたびには変わらない.
        候補: 持っている服・組み合わせのプリセット・持っている部品で組んだコーデと, いつもの服の文 (text. 省くとキャラの文).
        気温は部位ごとに見て (F37), どれか 1 つの部位でも合わない候補は外し, 残りから好みの重みで選ぶ (外の寒さは持っているアウターで
        補える). いつもの服の重みは, ほかに合う候補の重みの合計の USUAL_W 倍. 全部合わなければ, いちばんましなもの.
        いつもの服の文のままなら None (文のまま着る). 靴だけが合わないいつもの服は, 合う靴に差し替えた {usual: True, pos}.
        usual=False: 会う約束のために選ぶ (いつもの服の文は候補にしない. 候補が無ければ None)."""
        rng = random.Random("%s|%s|%s" % (char["id"], dt.date().isoformat(), "out" if outing else "home"))
        season = self.season(dt)
        rain = outdoor_mod.weather(dt)["id"] in ("rain", "snow")
        t = season_mod.temp(dt)
        inside = False if outing else self.ac_of(char, dt)
        outers = self._outers(char, dt) if outing else []
        aff = st["params"].get("affection", 40)
        cap = self.comfort(char, st)
        day0 = dt.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()     # 好みの薄れはその日の 0 時で (見るたびに変えない)
        cands = []                        # [候補, 重み, ずれ]
        for o in self.owned(char) + self._preset_cands(char, outing):     # 持っている服と, 組み合わせのプリセット (S62 段 2)
            if o["kind"] not in (OUT_KINDS if outing else HOME_KINDS) or (outing and not o["outing_ok"]):
                continue
            if o["seasons"] and season not in o["seasons"]:
                continue
            if o["bold"] > cap or o.get("when"):
                continue
            x = fit(char, o)
            w = math.exp(0.8 * x)                         # 本人の好み (S36)
            if o.get("owned_from") == "player" and x >= -0.3:   # 贈ってもらった服: 仲しだいで選びやすい (好みに外れたものは着ない)
                w *= max(0.5, min(2.5, 1 + (aff - 45) / 30.0))
            if outing and rain and o["kind"] == "formal":
                w *= 0.4
            w *= max(0.3, 1.0 + 0.15 * prefs_mod.pref(st, "outfit:" + o["id"], day0))     # あなたの好み (着せた服)
            cands.append([o, w, self._devs(char, *self.warm_of(o, outing), t, inside, outers)])
        cos, seen = [], set()
        for _ in range(4):                # 持っている部品から組んだコーデも候補に (4 通り組む. 組むときも気温に合う部品を選びやすい)
            co = self._pick_coord(char, st, rng, season, outing, cap, aff, day0, t, inside, outers)
            if not co:
                break
            k = tuple(sorted(co["coord"].items()))
            if k not in seen:
                seen.add(k)
                cos.append(co)
        for co in cos:                    # 合わせて一式 1 着と同じ重み
            cands.append([co, 1.0 / len(cos), self._devs(char, *self.warm_of(co, outing), t, inside, outers)])
        if usual:                         # いつもの服の文も候補の 1 つ (以前の「45% はいつもの服」のくじはやめた. F37)
            txt = text if text is not None else ((char.get("outfit_outing") if outing else "") or char.get("outfit_default")
                                                 or self.app.prompts.get(DEFAULT_OUTFIT_KEY)["pos"])
            w, known = self.text_warm(txt)
            if not outing:
                known.discard("feet")
            d = self._devs(char, w or {}, known, t, inside, outers)
            alt = None
            if outing and not season_mod.fits(d) and season_mod.fits({p: v for p, v in d.items() if p != "feet"}):
                alt = self._swap_shoes(char, txt, t, outers, season)       # 靴だけが合わない: 持っている合う靴に替える
            cands.append([{"usual": True, "pos": alt[0]} if alt else None, USUAL, alt[1] if alt else d])
        ok = [c for c in cands if season_mod.fits(c[2])]
        if ok:
            others = sum(c[1] for c in ok if c[1] is not USUAL)
            ws = [(USUAL_W * others if others > 0 else 1.0) if c[1] is USUAL else c[1] * math.exp(-0.3 * _sq(c[2])) for c in ok]
            pick = rng.choices(ok, ws)[0]
        elif cands:
            pick = min(cands, key=lambda c: season_mod.badness(c[2]))      # 全部合わない: いちばんまし (足りない服は step で買う)
        else:
            return None
        return pick[0] if pick[1] is USUAL else dressed(pick[0], outing)

    def _swap_shoes(self, char, txt, t, outers, season):
        """いつもの服の文の靴を, 持っている合う靴に替える: (文, ずれ). 合う靴が無ければ None. 好みに合う靴から."""
        keep = [x.strip() for x in (txt or "").split(",") if x.strip() and not SHOE_RE.search(x)]
        w0, kn = self.text_warm(", ".join(keep))
        best = None
        for o in self.owned(char):
            if o["slot"] != "shoes" or not o["outing_ok"] or o.get("when") or (o["seasons"] and season not in o["seasons"]):
                continue
            d = self._devs(char, season_mod.add(w0, season_mod.warm(o)), kn | {"feet"}, t, False, outers)
            if season_mod.fits(d) and (best is None or fit(char, o) > best[2]):
                best = (", ".join(keep + [o["pos"]]), d, fit(char, o))
        return best[:2] if best else None

    @staticmethod
    def _match(a, b):
        """色の合わせ: 無彩色はどれとも合う・同じ色は合う. 違う有彩色どうしは合いにくい."""
        if not a or not b or a == b or COLORS[a][2] or COLORS[b][2]:
            return 1.0
        return 0.3

    def _pick_coord(self, char, st, rng, season, outing, cap, aff, day0=None, t=None, inside=False, outers=()):
        """持っている部品から本人が組むコーデ (トップス + ボトムス か ワンピース. 外なら靴. ときどきソックス・ハット・アクセサリー).
        t (気温) があれば, 部位に合わない部品は選びにくく, 寒い部位 (下半身・足元・首) は重ねて補いやすい (F37). 組めなければ None."""
        by = {}
        for o in self.owned(char):
            if o["slot"] not in COORD_SLOTS or o["slot"] == "lingerie" or o["bold"] > cap or o.get("when"):
                continue
            if o["seasons"] and season not in o["seasons"]:
                continue
            if outing and not o["outing_ok"]:
                continue
            by.setdefault(o["slot"], []).append(o)

        def pick(slot, base=None, xs=None):
            xs = xs if xs is not None else (by.get(slot) or [])
            if not xs:
                return None
            w = []
            for o in xs:
                fx = fit(char, o)
                x = math.exp(0.8 * fx)
                if o.get("owned_from") == "player" and fx >= -0.3:
                    x *= max(0.5, min(2.5, 1 + (aff - 45) / 30.0))
                x *= max(0.3, 1.0 + 0.15 * prefs_mod.pref(st, "outfit:" + o["key"], day0))
                for b in base or []:
                    x *= self._match(o.get("color"), b.get("color"))
                if t is not None and slot in MAIN_PARTS:      # その区分が受け持つ部位の気温 (上はアウターで補える)
                    d = self._devs(char, season_mod.warm(o), set(MAIN_PARTS[slot]), t, inside,
                                   outers if slot in ("top", "onepiece") else ())
                    x *= 1.0 if season_mod.fits(d) else max(0.02, math.exp(-3.0 * season_mod.badness(d) ** 2))
                w.append(x)
            return rng.choices(xs, w)[0]
        two = bool(by.get("top") and by.get("bottom"))
        if by.get("onepiece") and (not two or rng.random() < 0.35):
            parts = [pick("onepiece")]
        elif two:
            tp = pick("top")
            parts = [tp, pick("bottom", [tp])]
        else:
            return None
        if outing:
            sh = pick("shoes", parts)
            if sh:
                parts.append(sh)
        if t is not None:                 # 寒い部位を, ソックス・タイツ・マフラー・帽子で補う
            kn = set(BODY_PARTS) | ({"feet"} if outing and any(o["slot"] == "shoes" for o in parts) else set())
            d = self._devs(char, season_mod.layer(parts), kn, t, inside, outers)
            for p, slots in (("lower", ("legwear",)), ("feet", ("legwear",)), ("neck", ("acc", "hat"))):
                if d.get(p, 0.0) >= -0.6 or rng.random() >= 0.85:
                    continue
                used = {o["slot"] for o in parts}
                xs = [o for sl in slots if sl == "acc" or sl not in used for o in by.get(sl) or []
                      if season_mod.warm(o).get(p, 0.0) > 0 and o["key"] not in [y["key"] for y in parts]]
                if xs:
                    parts.append(pick(xs[0]["slot"], parts, xs))
                    d = self._devs(char, season_mod.layer(parts), kn, t, inside, outers)
        for slot, p in (("legwear", 0.4), ("hat", 0.25 if outing else 0.0), ("acc", 0.3)):
            if rng.random() < p and (slot == "acc" or slot not in {o["slot"] for o in parts}):
                x = pick(slot, parts)
                if x and x["key"] not in [y["key"] for y in parts]:
                    parts.append(x)
        while parts[-1]["slot"] == "acc" and rng.random() < 0.3:      # アクセサリーは重ねることもある (3 つまで. S37)
            rest = [o for o in by.get("acc") or [] if o["key"] not in [x["key"] for x in parts]]
            if not rest or sum(1 for x in parts if x["slot"] == "acc") >= len(ACC_KEYS):
                break
            by["acc"] = rest
            parts.append(pick("acc", parts))
        return self.coord_view(char, pack_coord(parts), outing)

    # ------------------------------------------------------------------ アウター (上に羽織るもの)
    @staticmethod
    def season(dt):
        return season_mod.season(dt)        # 季節の表は core/season.py に 1 つ (S38)

    def _outers(self, char, dt):
        """その日に羽織れるアウター (持っていて季節が合う. 今日手に入れたものは, 出かけるときにはまだ持っていなかった)."""
        season = self.season(dt)
        day0 = datetime.datetime.combine(dt.date(), datetime.time()).timestamp()
        return [o for o in self.owned(char) if o["kind"] == OUTER and (not o["seasons"] or season in o["seasons"])
                and o["owned_t"] < day0]

    def outer_pick(self, char, st, dt, base=None):
        """出かけるときに本人が羽織っていくアウター (無ければ None). いまの服の部位ごとの暖かさ base (省くと見積もり) の
        上半身のずれ (と寒がり) から羽織るかを決め (ちょうどの日で 3 割強・寒いほどたいてい・暖かいほどまれ), 羽織ったときに
        どの部位も合うものを選びやすい (F37). 羽織ると暑すぎるもの (前を開けても) は着ない.
        その日ごとのくじなので, 見るたびには変わらない (気温が下がれば羽織る)."""
        cands = self._outers(char, dt)
        if not cands:
            return None
        rng = random.Random("%s|%s|outer" % (char["id"], dt.date().isoformat()))
        t = season_mod.temp(dt)
        w0 = base or season_mod.BASE_PARTS
        short = -season_mod.devs(self.app, char, w0, t, False, ("upper",))["upper"]      # 上半身の寒さ (+ 寒い / − 暖かい)
        if rng.random() >= max(0.03, min(0.97, 1.0 / (1.0 + math.exp(-3.0 * (short - 0.2))))):
            return None                   # 今日は羽織らない (寒いほど, たいてい着る)
        aff = st["params"].get("affection", 40)
        ds = [season_mod.devs(self.app, char, season_mod.add(w0, season_mod.warm(o)), t, False, BODY_PARTS) for o in cands]
        cands = [(o, d) for o, d in zip(cands, ds) if max(d.values()) <= OUTER_HOT]   # 羽織ると暑すぎるものは着ない
        if not cands:
            return None
        w = [(max(0.5, min(2.5, 1 + (aff - 45) / 30.0)) if o.get("owned_from") == "player" else 1.0)
             * max(1e-3, math.exp(-0.5 * _sq(d))) for o, d in cands]
        return rng.choices(cands, w)[0][0]

    def tryon_feel(self, char, st, o, dt):
        """買ってもらったアウターを, その場で着てみてと頼まれたとき: glad (喜んで) / yes / later (帰ってから) /
        season (いまの季節には合わない) / mood (そういう気分じゃない). 受け取ったからといって, 必ずその場で着るわけではない."""
        p = st["params"]
        if o.get("seasons") and self.season(dt) not in o["seasons"]:
            return "season"
        d = season_mod.devs(self.app, char, season_mod.add(season_mod.BASE_PARTS, season_mod.warm(o)), season_mod.temp(dt), False, BODY_PARTS)
        if max(d.values()) > 1.5 and random.random() < 0.7:
            return "season"               # 羽織ると暑すぎる日 (S38. 部位ごと F37)
        if p.get("mood", 50) < 25:
            return "mood"
        aff = p.get("affection", 40)
        likes = self.app.items.likes(char)
        chance = 0.6 + (aff - 50) / 120.0 + (0.1 if "fashion" in likes[0] else -0.1 if "fashion" in likes[1] else 0) \
            - self.modesty(char) / 60.0 + 0.15 * fit(char, o)
        if random.random() >= max(0.25, min(0.92, chance)):
            return "later"
        return "glad" if aff >= 60 and p.get("mood", 50) >= 60 and random.random() < 0.5 else "yes"

    # ------------------------------------------------------------------ 本人が服を買う (F37. 足りないから / 欲しいから)
    def interest(self, char):
        """服への興味 (0.1〜4. 1 がふつう): 好きなもの / 苦手なもの (fashion)・部位へのこだわり・キャラごとの揺れ (毎回同じ) の連続値.
        性格の一覧では決めない."""
        likes, dislikes = self.app.items.likes(char)
        x = 2.0 if "fashion" in likes else 0.3 if "fashion" in dislikes else 1.0
        fz = list(fashion_of(char)["fuss"].values())
        x *= (1 + 0.2 * sum(1 for v in fz if v == 2)) * max(0.5, 1 - 0.1 * sum(1 for v in fz if v == 0))
        g = random.Random(int(hashlib.md5(("%s|interest" % char.get("id", "")).encode("utf-8")).hexdigest()[:8], 16)).gauss(0, 1)
        return round(max(0.1, min(4.0, x * math.exp(0.4 * g))), 3)

    @staticmethod
    def _day_temps(dt):
        """その日の朝 (8 時) と昼 (14 時) の気温: 足りない服を見る寒い側と暑い側."""
        d = dt.date()
        return (season_mod.temp(datetime.datetime(d.year, d.month, d.day, 8)),
                season_mod.temp(datetime.datetime(d.year, d.month, d.day, 14)))

    @staticmethod
    def _usable(o, outing, season=None, cap=9):
        """足りない服を見るときに使える 1 着か (外用 / 家用)."""
        if o.get("when") or o["bold"] > cap or o["slot"] == "lingerie" or (season and o["seasons"] and season not in o["seasons"]):
            return False
        if o["slot"] == "set" and o["kind"] not in (OUT_KINDS if outing else HOME_KINDS):
            return False
        if outing:
            return bool(o["outing_ok"] or o["kind"] == OUTER)
        return o["kind"] != OUTER and o["slot"] != "shoes"

    @staticmethod
    def _span(xs):
        """持っている服で作れる, 部位ごとのいちばん暖かい重ね着 (区分のまとまりごとに一番暖かいものの足し算) と,
        いちばん薄い服 (上半身・下半身を覆う服・靴の, いちばん薄いもの): (hi, lo)."""
        ws = [(o["slot"], season_mod.warm(o)) for o in xs]
        hi = season_mod.add(*[{p: max([w.get(p, 0.0) for sl, w in ws if sl in grp] or [0.0]) for p in season_mod.PARTS}
                              for grp in SPAN_GROUPS])
        lo = {"neck": 0.0}
        for p, slots in (("upper", ("top", "onepiece", "set")), ("lower", ("bottom", "onepiece", "set")), ("feet", ("shoes",))):
            lo[p] = min([w.get(p, 0.0) for sl, w in ws if sl in slots] or [0.0])
        return hi, lo

    def lacking(self, char, st, dt):
        """いまの季節に, 気温に合う服が足りない所: [(out 外用 / home 家用, 部位, cold / hot / none)]. 朝 (8 時) の寒さと昼 (14 時) の
        暑さで, 持っている服をいちばん暖かく / 薄く組んでも, その部位が許す幅に入らないもの (家の中は室温. 足元は外だけ).
        none: その部位を覆う服 (上・下・外の靴) が, いまの季節に 1 つも無い (夏に冬服しか無い, など)."""
        season, cap = self.season(dt), self.comfort(char, st)
        own = self.owned(char)
        tc, th = self._day_temps(dt)
        out = []
        for where in ("out", "home"):
            outing = where == "out"
            xs = [o for o in own if self._usable(o, outing, season, cap)]
            hi, lo = self._span(xs)
            inside = False if outing else self.ac_of(char, dt)
            known = set(season_mod.PARTS) if outing else set(BODY_PARTS)
            none = {p for p, slots in COVER.items() if (outing or p != "feet") and not any(o["slot"] in slots for o in xs)}
            out += [(where, p, "none") for p in season_mod.PARTS if p in none]
            out += [(where, p, "cold") for p, v in season_mod.devs(self.app, char, hi, tc, inside, known).items() if v < -1.0 and p not in none]
            out += [(where, p, "hot") for p, v in season_mod.devs(self.app, char, lo, th, inside, known).items() if v > 1.0 and p not in none]
        return out

    def step(self, char, st, t, h):
        """本人が自分で服を買う (F37. 理由は 2 つ).
        足りない (need): 一日に一度 (朝 7 時から), いまの季節に部位が合う服を持っているかを見て, 足りなければ買う (誰でも).
        欲しい (want): 足りていても, 服への興味 × お金の余裕 × 季節の変わり目 (3 週間) で, ときどき新しい服を買う."""
        dt = datetime.datetime.fromtimestamp(t)
        day = dt.date().isoformat()
        if st.get("cloth_day") != day and dt.hour >= 7:
            st["cloth_day"] = day
            lack = self.lacking(char, st, dt)
            if lack:
                got = self._buy(char, st, t, dt, lack)
                if got:
                    return got
        money = self.app.life.her_money(st)["a"]
        rate = WANT_RATE * self.interest(char) * max(0.15, min(1.5, money / 40000.0)) \
            * (2.0 if season_mod.season_day(dt.date()) < 21 else 1.0) * h / 24.0
        if random.random() >= 1 - math.exp(-rate):
            return None
        return self._buy(char, st, t, dt, None)

    def _buy(self, char, st, t, dt, lack):
        """服を 1 着買う. lack (足りない所) があれば, それを埋める服から (所持金の NEED_SPEND まで). 無ければ欲しい服を
        (所持金の 3 割まで. 持っている服と区分・系統がかぶるものは選びにくく, 同じ区分で持っている色は避けやすい). 買えなければ None."""
        money = self.app.life.her_money(st)["a"]
        season, cap = self.season(dt), self.comfort(char, st)
        own = self.owned(char)
        have = {o["key"] for o in own}
        have_ids = {o["id"] for o in own}

        def buyable(o, limit, outing=None):
            if not (0 < o["price"] <= limit) or o["kind"] not in BUY_KINDS or (not colored(o) and o["id"] in have_ids):
                return False
            if outing is None:
                return self._usable(o, True, season, cap) or self._usable(o, False, season, cap)
            return self._usable(o, outing, season, cap)
        cands, weights = [], []
        if lack:
            tc, th = self._day_temps(dt)
            why = "need"
            for where, p, way in lack:
                outing = where == "out"
                xs = [o for o in own if self._usable(o, outing, season, cap)]
                inside = False if outing else self.ac_of(char, dt)
                for o in self.all():
                    if not buyable(o, money * NEED_SPEND, outing) or (o["slot"] == "set" and o["kind"] not in NEED_SET_KINDS):
                        continue              # 足りない分は普段の服で埋める (振袖・よそ行きは買わない)
                    if way == "none":         # 覆う服が無い: その部位を覆い, 朝も昼も気温に合うもの
                        ok = o["slot"] in COVER[p] and all(abs(season_mod.devs(self.app, char, season_mod.warm(o), x, inside, {p})[p]) <= 1.0
                                                           for x in (tc, th))
                    else:
                        hi, lo = self._span(xs + [o])
                        v = season_mod.devs(self.app, char, hi if way == "cold" else lo, tc if way == "cold" else th, inside, {p})[p]
                        ok = (v >= -1.0) if way == "cold" else (v <= 1.0)
                    if ok:
                        cands.append(o)
                        weights.append(math.exp(fit(char, o, color="")))
                if cands:
                    break
        else:
            why = "want"
            for o in self.all():
                if not buyable(o, money * 0.3):
                    continue
                st_o = set(o.get("tags") or []) & set(STYLES)
                n = sum(1 for x in own if x["slot"] == o["slot"] and (x["id"] == o["id"] or st_o & set(x.get("tags") or [])))
                cands.append(o)
                weights.append(math.exp(fit(char, o, color="")) / (1.0 + 0.6 * n))     # 好みの系統・種類に寄せ, かぶるものは避けやすい
        if not cands:
            return None
        o = random.choices(cands, weights)[0]
        if colored(o):                    # 色は無彩色と好きな色に寄せたくじ. 同じ区分で持っている色は 1 回引き直す. 持っている色なら買わない
            used = {x.get("color") for x in own if x["slot"] == o["slot"]}
            c = self._color(char, o, random, pref=fashion_of(char))
            if c in used:
                c = self._color(char, o, random, pref=fashion_of(char))
            o = paint(o, c)
            if o["key"] in have:
                return None
        else:
            o = dict(o, key=o["id"])
        self.app.life.her_money(st)["a"] -= o["price"]
        self.give_to(char, o["key"], "self", t, why)
        return dict(o, why=why)

    # ------------------------------------------------------------------ 画面
    def catalog_view(self):
        items = [o if "warm" in o else dict(o, warm_est=season_mod.warm(o)) for o in self.all()]    # 書いていない服は推測を見せる (F37)
        return {"items": items, "parts": season_mod.PART_LABEL, "kinds": KINDS, "seasons": SEASONS, "bold": BOLD_LABEL,
                "sample_prompt": self.app.prompts.get(SAMPLE_PROMPT_KEY)["pos"], "slots": SLOTS, "groups": GROUPS, "presets": presets(), "styles": STYLES, "types": TYPES, "traits": TRAITS, "fuss": FUSS_LABEL, "colors": {k: {"name": v[0], "tag": v[1], "hex": HEX[k]} for k, v in COLORS.items()}}

