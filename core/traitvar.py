"""性格の値の個体差 (A60): 同じ性格でも, キャラごとに少しだけ違う.

揺れはキャラの id と値の名前から決まる (起動し直しても同じ. セーブには持たない).
大きな個性は性格で, 揺れは「同じ性格でも少し違う」程度. 揺れの幅 (片側) は, その値の性格どうしの幅
(全性格の最小〜最大. rate・gain などの中身を持たない性格は既定の 1 / drift は 0 として数える) から決め, 幅の 1/3 未満にする:
- 倍率の値 (1 がふつう. rate・gain・hurt・drift_speed の中身, approach・jealousy・heat など) と 0〜1 の値 (carer・punctual など):
  掛け算. 幅は ±8% と 性格どうしの幅の 1/4 の小さい方 (0〜1 の値は 1 を超えない)
- 符号のある値 (caution・neat・manners・modesty・money・play と drift の中身): 足し算. 幅は性格どうしの幅の 7% (neat なら ±1 ほど)
- chrono は揺らさない (寝起きの人ごとのずれは lifetype が自前で持つ. 二重にしない)
揺れは 0 のまわりに寄る (標準偏差は幅の半分) ので, 隣り合う性格の並びはほとんど入れ替わらない.

ON: テストでは testclock.fix_noon が切る (多くのテストが性格の値ちょうどで確かめるため. 揺れそのものは tools/test_traitvar.py で).
"""
import random

ON = True
MULT = 0.08                 # 倍率の値の揺れ (片側の上限)
MULT_W = 0.25               # 倍率の値の揺れは, 性格どうしの幅のこれ以下
SIGNED_W = 0.07             # 符号のある値の揺れ (性格どうしの幅に対して)
SIGNED = {"caution", "neat", "manners", "modesty", "money", "play"}
UNIT = {"carer", "greed", "punctual", "pride"}      # 0〜1 の値
SKIP = {"chrono"}
LIMIT = {"play": (-1.0, 1.0)}
SUB_DEFAULT = {"drift": 0.0}                         # 中身を持たない性格の値 (ほかの rate・gain・hurt・drift_speed は 1)
# 個人の値が主の振る舞い (F35 段 2): 性格は平均を少し寄せるだけ (1 からの開きを K 倍に縮める), 個人のくじ (対数正規の幅 S) で大きく散らす.
# 同じ性格でも正反対の人が出る. 全体の平均は変えない (くじの平均を 1 にそろえる). キャラの定義の person.<値> があればそちら (engine.traits).
# 倍率の値: (K, S, 下限, 上限). 1 からの開きを K 倍・くじは対数正規 (幅 S).
# 足し算の値 (符号のある値・0〜1 の値): (K, S, 下限, 上限, 中心). 中心からの開きを K 倍・くじは足し算の正規 (標準偏差 S).
PERSONAL = {"approach": (0.35, 0.33, 0.3, 2.4),       # 話しかけ・連絡・誘いの多さ (12/19 S120 段 2 の 1 つ目)
            "caution": (0.35, 4.5, -14.0, 10.0, -2.0),  # 心を開く判定 (+ が大胆. 段階・交換・家に上がる・泊まる・告白・誘いの返事 ほか) (12/19 段 2 の 2 つ目)
            "modesty": (0.35, 4.2, -11.0, 13.0, 1.2),   # 恥じらい: 大胆な服・ポーズ・見せて・写メ・ふれあいの受け (12/19 段 2 の 3 つ目)
            "play": (0.35, 0.52, -1.0, 1.0, 0.0),       # おどけが平気か: 照れくさいポーズ・ふざけ (12/19 段 2 の 3 つ目)
            "neat": (0.35, 4.0, -10.0, 11.0, 0.4),      # きれい好き: 家の散らかりの受け止め・片付け・家事の分担 (12/19 段 2 の 4 つ目)
            "carer": (0.35, 0.19, 0.02, 0.95, 0.35),    # 世話焼き: 料理・看病・手伝い・家事を引き受ける (12/19 段 2 の 4 つ目)
            # 段 2 の残り (12/19 まとめて). 中心は 28 性格の平均, くじの幅は性格どうしの散らばりの 0.85 倍 (全体の散らばりはほぼそのまま)
            "absence": (0.35, 0.22, 0.4, 2.2, 1.06),      # 会えない・返事が来ないことの受け止めの重さ・依存度の初め
            "jealousy": (0.35, 0.24, 0.3, 2.2, 1.0),      # 嫉妬・気づく・問い詰める
            "grudge": (0.35, 0.115, 0.6, 1.5, 0.97),      # 根に持つ・謝罪の許し方・言い争い
            "reply": (0.35, 0.22, 0.35, 2.0, 1.0),        # 返信の速さ
            "reply_spread": (0.35, 0.135, 0.4, 1.6, 0.96),  # 返信の速さのばらつき
            "punctual": (0.35, 0.11, 0.3, 0.99, 0.76),    # 時間を守る・遅れの連絡
            "gift": (0.35, 0.13, 0.4, 1.6, 0.94),         # 贈り物の効き
            "money": (0.35, 5.3, -27.0, 10.0, -7.1),      # お金の贈り物の受け止め
            "greed": (0.35, 0.12, 0.0, 0.85, 0.25),       # 強欲・見返り
            "repay": (0.35, 0.3, 0.2, 2.0, 0.94),         # 律儀さ・返す
            "savings": (0.35, 0.6, 0.3, 4.5, 1.16),       # 貯める・初めの所持金
            "reason": (0.35, 0.115, 0.6, 1.5, 1.02),      # 推理の冴え
            "poker": (0.35, 0.21, 0.4, 1.8, 0.96),        # 顔に出ない
            "heat": (0.35, 0.115, 0.6, 1.6, 1.03),        # 暑がり
            "cold": (0.35, 0.125, 0.6, 1.6, 1.03),        # 寒がり
            "outdoorsy": (0.35, 0.175, 0.4, 1.8, 0.99),   # 外好き
            "manners": (0.35, 4.2, -13.0, 14.0, 1.0),     # 礼儀・行儀
            "pride": (0.35, 0.16, 0.0, 1.0, 0.08)}        # 気位
PERSONAL.update({
    # 入れ子の値 (rate・gain・hurt・drift・drift_speed の中身. 「親.子」で). 4 性格以上に書いてあるものだけ.
    # 1〜3 性格だけの値 (病弱の drift.health −15 など) は, その性格そのものの設定なので小さな揺れのまま
    "drift.mood": (0.35, 1.8, -9.0, 8.0, 0.9),           # 機嫌の落ち着き先
    "drift_speed.mood": (0.35, 0.115, 0.5, 2.0, 1.03),   # 機嫌が落ち着く速さ
    "gain.affection": (0.35, 0.075, 0.5, 1.5, 0.98),     # うれしいことでの好感度の上がり
    "gain.mood": (0.35, 0.07, 0.5, 1.5, 1.0),
    "gain.shyness": (0.35, 0.165, 0.3, 2.0, 1.03),       # 照れやすさ
    "gain.trust": (0.35, 0.105, 0.5, 1.7, 1.05),
    "hurt.mood": (0.35, 0.16, 0.4, 1.8, 0.94),           # つらいことでの機嫌の下がり
    "hurt.stress": (0.35, 0.115, 0.4, 1.7, 0.96),
    "rate.boredom": (0.35, 0.16, 0.4, 2.0, 1.09),        # 退屈しやすさ
    "rate.loneliness": (0.35, 0.14, 0.4, 2.0, 1.01),     # 寂しくなりやすさ
    # 性格 ID の表の値 (traits を通らない. table() で). 表の値 (traits に同じ名前があればそちら) を性格の値として寄せ, 個人のくじを足す
    "regard_bias": (0.35, 0.25, -1.0, 1.0, 0.07),        # 見立ての読み違えの向き (regard.READING)
    "regard_sure": (0.35, 0.135, 0.3, 1.3, 0.98),        # 見立ての確かさの上がりやすさ (regard.READING)
    "reply_match": (0.35, 0.1, 0.0, 1.0, 0.26),          # 返信の速さをあなたに寄せる (regard.MATCH)
    "regard_test": (0.35, 0.2, 0.0, 1.2, 0.35),          # わざと返事を遅らせて試す (regard.TEST)
    "anniv_care": (0.35, 0.19, 0.3, 1.6, 0.93),          # 誕生日・記念日を気にする (anniv.CARE)
    "candor": (0.35, 0.38, -1.0, 1.0, 0.1),              # 正直に言われるのを好む (stance.CANDOR)
    "cheer": (0.35, 0.29, -1.0, 1.0, -0.04),             # 沈んだ話で励まされたい (phonetalk.CHEER)
    "taste.cheerful": (0.35, 3.0, -16.0, 16.0, 1.9),     # 返事の型の好み (msgreply.TASTE)
    "taste.worry": (0.35, 3.0, -16.0, 16.0, 1.3),
    "taste.tease": (0.35, 4.2, -16.0, 16.0, -0.1),
    "taste.curt": (0.35, 5.4, -20.0, 16.0, -1.9),
    "taste.expand": (0.35, 2.3, -10.0, 16.0, 1.7),
})
NESTED = ("rate", "gain", "hurt", "drift", "drift_speed")     # traits の入れ子の親 (この中の「親.子」は vary で)
# 性格に書いていないことのある値の既定 (書いていない性格でも個人の値を出す)
PERSONAL_DEFAULT = {"reply_spread": 0.9, "pride": 0.0}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# ---- 個人の値 (F35. 手本は A90 の intimacy.vals): 振る舞いの出やすさは, キャラ id のくじを主にし, 性格の traits は平均を少し寄せるだけ.
# くじは キャラ id・性格・用途 (salt) の md5 から (起動し直しても同じ. セーブには持たない. 性格を替えれば引き直す).
# キャラの定義で直した値 (char[over] の数値) があればそちらを使う.
def person_rng(char, salt):
    """キャラ char の, 用途 salt の個人のくじ (random.Random)."""
    import hashlib
    return random.Random(int(hashlib.md5(("%s|%s|%s" % (char.get("id") or "", char.get("persona_id") or "", salt))
                                         .encode("utf-8")).hexdigest()[:8], 16))


def person_override(char, v, over):
    """個人の値 v (dict) を, キャラの定義の char[over] の数値で上書きする (v にある名前だけ). v を返す."""
    for k, x in (char.get(over) or {}).items():
        if k in v and _num(x):
            v[k] = float(x)
    return v


def unit(cid, key):
    """キャラ cid の値 key の揺れ (−1〜1. 0 のまわりに寄る). 毎回同じ."""
    return max(-1.0, min(1.0, random.Random("tr:%s:%s" % (cid, key)).gauss(0, 0.5)))


def widths(personas):
    """値ごとの性格どうしの幅 {"approach": 1.3, "rate.boredom": 0.8, ...}."""
    trs = [(p or {}).get("traits") or {} for p in (personas or {}).values()]
    trs = [t for t in trs if t]
    keys = set()
    for t in trs:
        for k, v in t.items():
            if isinstance(v, dict):
                keys.update((k, k2) for k2, v2 in v.items() if _num(v2))
            elif _num(v):
                keys.add((k, None))
    out = {}
    for k, k2 in keys:
        if k2 is None:
            vs = [float(t[k]) for t in trs if _num(t.get(k))]
        else:
            d = SUB_DEFAULT.get(k, 1.0)
            vs = [float(((t.get(k) or {}) if isinstance(t.get(k), dict) else {}).get(k2, d)) for t in trs]
        out[k if k2 is None else k + "." + k2] = max(vs) - min(vs) if vs else 0.0
    return out


def amp(key, v, width):
    """値 key (いまの値 v・性格どうしの幅 width) の片側の揺れの幅."""
    top = key.split(".")[0]
    if top in SKIP:
        return 0.0
    if key in SIGNED or top == "drift":
        return SIGNED_W * width
    a = MULT * abs(float(v))
    return min(a, MULT_W * width) if width > 0 else a


def _one(cid, key, v, width):
    if not _num(v):
        return v
    a = amp(key, v, width)
    if not a:
        return v
    out = float(v) + a * unit(cid, key)
    lo, hi = LIMIT.get(key, (None, None))
    if lo is not None:
        out = max(lo, min(hi, out))
    if key in UNIT:
        out = max(0.0, min(1.0, out))
    return round(out, 3)


def personal(cid, key, v):
    """個人の値が主の振る舞い (PERSONAL) の, キャラ cid の値. 毎回同じ.
    倍率の値: (1 + K × (性格の値 − 1)) × 個人のくじ. 足し算の値 (中心を持つ): 中心 + K × (性格の値 − 中心) + 個人のくじ."""
    import math
    k, s, lo, hi = PERSONAL[key][:4]
    z = random.Random("pv:%s:%s" % (cid, key)).gauss(0, 1)
    if len(PERSONAL[key]) > 4:
        c = PERSONAL[key][4]
        return round(max(lo, min(hi, c + k * (float(v) - c) + s * z)), 3)
    return round(max(lo, min(hi, (1 + k * (float(v) - 1)) * math.exp(s * z - s * s / 2))), 3)


def vary(cid, tr, wd):
    """性格の値 tr に, キャラ cid の揺れを掛けた新しい dict (tr は書き換えない). wd は widths(...) の結果.
    PERSONAL の値は, 小さな揺れでなく個人のくじが主 (personal)."""
    if not ON or not cid or not tr:
        return tr
    out = {}
    for k, v in tr.items():
        if k in PERSONAL and _num(v):
            out[k] = personal(cid, k, v)
            continue
        if isinstance(v, dict):
            out[k] = {k2: (personal(cid, k + "." + k2, v2) if k + "." + k2 in PERSONAL and _num(v2)
                           else _one(cid, k + "." + k2, v2, wd.get(k + "." + k2, 0.0))) for k2, v2 in v.items()}
        else:
            out[k] = _one(cid, k, v, wd.get(k, 0.0))
    for k, d in PERSONAL_DEFAULT.items():
        if k not in out:
            out[k] = personal(cid, k, d)
    for k in PERSONAL:                     # 入れ子の値: 書いていない性格も, 既定 (drift は 0, ほかは 1) から個人の値
        top, _, sub = k.partition(".")
        if sub and top in NESTED and sub not in (out.get(top) or {}):
            out[top] = dict(out.get(top) if isinstance(out.get(top), dict) else {})
            out[top][sub] = personal(cid, k, SUB_DEFAULT.get(top, 1.0))
    return out


def table(char, key, v):
    """性格 ID の表で決めている値 v (表の値. traits に同じ名前があればそちらを渡す) を, キャラの個人の値に (F35).
    キャラの定義の person.<key> があればそちら. テストの時計 (ON = False) では表の値のまま."""
    own = (char.get("person") or {}).get(key)
    if _num(own):
        return float(own)
    cid = char.get("id")
    if not ON or not cid or key not in PERSONAL:
        return v
    return personal(cid, key, v)
