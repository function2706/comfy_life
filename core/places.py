"""行き先の表 (一人の外出・誰かとのお出かけ・偶然会った相手との合流・訪問・行動パターン・買い物が, すべてここを参照する).

- 公共の行き先 (PLACES): 人の多さ (時間帯ごと)・屋外か・そこで何ができるか (does) と, 何として分類するか (group).
  does: walk (ぶらぶら歩く) / shop (買い物. 品ぞろえは items.CATALOG の places) / tea (お茶) / see (見て回る・遊ぶ) / work (仕事) /
        eat (食べる. メニューは core/body.py の MENUS) / clinic (診てもらう)
- 家 (HOME_ME = あなたの家, "home:<id>" = 知っている相手の家): 表に加わるのは, あなたの家と, 家に行ける仲 (visit) の相手の家.
  家では偶然の出会いは起きない. 外出の行き先として相手の家を選ぶと, 訪ねてみる (在宅か・迎えてくれるかは状況・関係・性格しだい).
- 営業時間 (HOURS): 開く・閉まる時刻と, 定休日・季節. 載っていない行き先 (公園・河川敷・駅前・街・コンビニ・丘・家) は
  いつでも行ける (夜の公園のように人がほとんどいないだけ. 人の多さは crowd のまま). 閉まっている行き先には行けず,
  閉まる時刻になれば出される (open_state).
- 以前の行き先の表し方 (お出かけの一時シーンの日本語の場所・一人の時間の散歩/買い物/カフェ・行動パターンの do) は,
  ここで読み替える (LOCATION_PLACE / LEGACY_DO).
"""
import random

# 時間帯ごとの人の多さの型
_CROWD = {
    "park": {"dawn": 0.3, "morning": 1.0, "noon": 1.2, "evening": 1.0, "night": 0.3, "midnight": 0.05},
    "street": {"dawn": 0.05, "morning": 0.6, "noon": 1.5, "evening": 1.4, "night": 0.4, "midnight": 0.02},
    "river": {"dawn": 0.4, "morning": 0.7, "noon": 0.6, "evening": 0.8, "night": 0.15, "midnight": 0.02},
    "station": {"dawn": 0.2, "morning": 1.3, "noon": 1.0, "evening": 1.5, "night": 0.8, "midnight": 0.1},
    "cafe": {"dawn": 0.0, "morning": 0.8, "noon": 1.2, "evening": 0.9, "night": 0.4, "midnight": 0.0},
    "mall": {"dawn": 0.0, "morning": 0.5, "noon": 1.4, "evening": 1.2, "night": 0.5, "midnight": 0.0},
    "town": {"dawn": 0.1, "morning": 0.8, "noon": 1.1, "evening": 1.1, "night": 0.5, "midnight": 0.05},
    "office": {"dawn": 0.2, "morning": 1.0, "noon": 1.0, "evening": 0.8, "night": 0.4, "midnight": 0.1},
    "shop": {"dawn": 0.05, "morning": 0.7, "noon": 1.0, "evening": 1.2, "night": 0.4, "midnight": 0.0},
    "conveni": {"dawn": 0.3, "morning": 0.9, "noon": 1.0, "evening": 1.0, "night": 0.7, "midnight": 0.3},
    "leisure": {"dawn": 0.0, "morning": 0.8, "noon": 1.4, "evening": 1.0, "night": 0.2, "midnight": 0.0},
    "far": {"dawn": 0.2, "morning": 0.6, "noon": 0.7, "evening": 0.5, "night": 0.2, "midnight": 0.02},
    "hill": {"dawn": 0.1, "morning": 0.3, "noon": 0.3, "evening": 0.4, "night": 0.5, "midnight": 0.1},
    "meal": {"dawn": 0.05, "morning": 0.4, "noon": 1.5, "evening": 1.3, "night": 0.7, "midnight": 0.1},
    "clinic": {"dawn": 0.0, "morning": 1.0, "noon": 0.6, "evening": 0.8, "night": 0.0, "midnight": 0.0},
    "jansou": {"dawn": 0.0, "morning": 0.1, "noon": 0.5, "evening": 1.0, "night": 1.2, "midnight": 0.4},
    "hotel": {"dawn": 0.1, "morning": 0.1, "noon": 0.3, "evening": 0.6, "night": 1.0, "midnight": 0.6},
}


def _p(label, icon, group, outdoor, crowd, does, fee=0):
    return {"label": label, "icon": icon, "group": group, "outdoor": outdoor, "crowd": _CROWD[crowd], "does": does, "fee": fee}


# id: 名前・印・分類・屋外か・人の多さ・できること・入るのにかかるお金 (一人分の目安)
PLACES = {
    "park": _p("公園", "🌳", "near", True, "park", ["walk"]),
    "riverside": _p("河川敷", "🌊", "near", True, "river", ["walk"]),
    "shopping_street": _p("商店街", "🏮", "shop", True, "street", ["shop", "walk"]),
    "station": _p("駅前", "🚉", "near", False, "station", ["walk", "shop"]),
    "town": _p("街", "🏙", "near", True, "town", ["walk"]),
    "cafe": _p("カフェ", "☕", "shop", False, "cafe", ["tea"]),
    "supermarket": _p("スーパー", "🛒", "shop", False, "shop", ["shop"]),
    "convenience": _p("コンビニ", "🏪", "shop", False, "conveni", ["shop"]),
    "drugstore": _p("ドラッグストア", "💊", "shop", False, "shop", ["shop"]),
    "bookstore": _p("本屋", "📚", "shop", False, "shop", ["shop"]),
    "electronics": _p("家電量販店", "🔌", "shop", False, "shop", ["shop"]),
    "mall": _p("ショッピングモール", "🏬", "shop", False, "mall", ["shop", "walk"]),
    "boutique": _p("ブティック", "👠", "shop", False, "shop", ["shop"]),
    "used_clothes": _p("古着屋", "🧥", "shop", False, "shop", ["shop"]),
    "sports_shop": _p("スポーツ用品店", "👟", "shop", False, "shop", ["shop"]),
    "costume_shop": _p("衣装の店", "🎭", "shop", False, "shop", ["shop"]),
    "kimono_shop": _p("呉服屋", "👘", "shop", False, "shop", ["shop"]),
    "greengrocer": _p("八百屋", "🥬", "shop", False, "shop", ["shop"]),
    "butcher": _p("肉屋", "🥩", "shop", False, "shop", ["shop"]),
    "fishmonger": _p("魚屋", "🐟", "shop", False, "shop", ["shop"]),
    "bakery": _p("パン屋", "🥐", "shop", False, "shop", ["shop"]),
    "aquarium": _p("水族館", "🐠", "fun", False, "leisure", ["see"], fee=2500),
    "amusement": _p("遊園地", "🎡", "fun", True, "leisure", ["see"], fee=6000),
    "beach": _p("海", "🏖", "fun", True, "far", ["walk"]),
    "mountain": _p("山", "⛰", "fun", True, "far", ["walk"]),
    "hill": _p("星空の見える丘", "🌌", "fun", True, "hill", ["walk"]),
    "teishoku": _p("定食屋", "🍱", "eat", False, "meal", ["eat"]),
    "ramen": _p("ラーメン屋", "🍜", "eat", False, "meal", ["eat"]),
    "fastfood": _p("ファストフード", "🍔", "eat", False, "meal", ["eat"]),
    "family": _p("ファミレス", "🍽", "eat", False, "meal", ["eat"]),
    "restaurant": _p("レストラン", "🍝", "eat", False, "meal", ["eat"]),
    "soba": _p("立ち食いそば", "🥢", "eat", False, "meal", ["eat"]),
    "gyudon": _p("牛丼屋", "🍚", "eat", False, "meal", ["eat"]),
    "clinic": _p("病院", "🏥", "near", False, "clinic", ["clinic"]),
    "car_dealer": _p("中古車屋", "🚙", "shop", False, "shop", ["shop"]),
    "driving_school": _p("自動車教習所", "🚗", "learn", False, "office", ["learn"]),
    "office": _p("職場", "💼", "work", False, "office", ["work"]),
    "jansou": _p("雀荘", "🀄", "fun", False, "jansou", ["see"]),
    # 大人の場所 (NSFW モードのときだけ. A90 段 4. ADULT_PLACES): 一人の外出・相手の予定・誘い・約束の候補 (OUT_PLACES) には入れない
    "adult_shop": _p("大人の店", "🔞", "shop", False, "shop", ["shop"]),
    "love_hotel": _p("ラブホテル", "🏩", "fun", False, "hotel", ["rest"]),
}
ADULT_PLACES = ("adult_shop", "love_hotel")
SOLO_ADULT = ("adult_shop",)        # 一人で行ける大人の場所 (ホテルは二人で: core/intimacy.py の hotel)
# 卓のある店 (S22 / A28): 店にある道具 (games.NEEDS のキー) と, 空いた席に座る常連の顔ぶれ (games の卓. core/table.py).
# 常連は名前・強さ (0〜1)・打ち方の癖 (attack: 押す / 降りる, riichi: リーチの早さ) だけ. その卓のあいだだけの席で, セーブには残さない.
# fee: 一人あたりの場代 (1 試合ごと. 東風戦 / 半荘). 相手キャラと打つ卓は点数をお金に換えない.
# free: 一人で行ったときのフリー卓 (core/freetable.py): 遊ぶゲーム・選べるレート (freetable.RATES)・トップ賞 (トップはゲーム代をもう 1 回分).
#       ポーカールームを足すときは, ここに {"game": "holdem", ...} を持たせ, freetable.KINDS に進行を足す
TABLES = {
    "jansou": {"needs": ["tiles"], "fee": {"tonpu": 400, "hanchan": 700},
               "free": {"game": "mahjong4", "rates": ["none", "ten1", "ten2", "ten3", "ten4", "ten5", "ten7", "pin", "ryanpin", "uupin", "dekapin"],
                        "top_prize": True},
               "regulars": [{"name": "常連の三浦さん", "skill": 0.8, "attack": 0.7, "riichi": 0.8},
                            {"name": "常連の小野さん", "skill": 0.6, "attack": 0.3, "riichi": 0.5},
                            {"name": "常連の宮下さん", "skill": 0.7, "attack": 0.5, "riichi": 0.9},
                            {"name": "常連の石田さん", "skill": 0.5, "attack": 0.8, "riichi": 0.6},
                            {"name": "店員の吉井さん", "skill": 0.75, "attack": 0.4, "riichi": 0.6}]},
}
# 営業時間: open / close ("HH:MM". close は当日中), closed_days (定休日. 0=月 ... 6=日), months (行ける月. 無ければ通年)
HOURS = {
    "shopping_street": {"open": "10:00", "close": "20:00"},
    "cafe": {"open": "08:00", "close": "21:00", "closed_days": [0]},
    "supermarket": {"open": "09:00", "close": "22:00"},
    "drugstore": {"open": "09:00", "close": "22:00"},
    "bookstore": {"open": "10:00", "close": "21:00"},
    "electronics": {"open": "10:00", "close": "21:00"},
    "mall": {"open": "10:00", "close": "21:00"},
    "boutique": {"open": "11:00", "close": "20:00", "closed_days": [2]},
    "used_clothes": {"open": "12:00", "close": "20:00", "closed_days": [1]},
    "sports_shop": {"open": "10:00", "close": "20:00"},
    "costume_shop": {"open": "12:00", "close": "21:00"},
    "kimono_shop": {"open": "10:00", "close": "18:00", "closed_days": [3]},
    "aquarium": {"open": "09:30", "close": "17:30"},
    "amusement": {"open": "09:00", "close": "21:00"},
    "beach": {"open": "06:00", "close": "19:00", "months": [4, 5, 6, 7, 8, 9, 10]},
    "mountain": {"open": "06:00", "close": "16:00", "months": [3, 4, 5, 6, 7, 8, 9, 10, 11]},
    "office": {"open": "06:00", "close": "23:00"},
    "teishoku": {"open": "11:00", "close": "21:00", "closed_days": [6]},
    "ramen": {"open": "11:00", "close": "23:30"},
    "fastfood": {"open": "07:00", "close": "23:00"},
    "family": {"open": "07:00", "close": "24:00"},
    "restaurant": {"open": "11:00", "close": "22:00", "closed_days": [1]},
    "soba": {"open": "06:30", "close": "21:00"},
    "greengrocer": {"open": "09:30", "close": "19:00", "closed_days": [6]},
    "butcher": {"open": "10:00", "close": "19:00", "closed_days": [2]},
    "fishmonger": {"open": "10:00", "close": "18:30", "closed_days": [2]},
    "bakery": {"open": "07:00", "close": "19:00", "closed_days": [0]},
    "clinic": {"open": "09:00", "close": "18:00", "closed_days": [6]},
    "car_dealer": {"open": "10:00", "close": "19:00", "closed_days": [2]},
    "driving_school": {"open": "09:00", "close": "20:00", "closed_days": [0]},
    "jansou": {"open": "11:00", "close": "24:00"},
    "adult_shop": {"open": "10:00", "close": "24:00"},
}
DAY_JA = "月火水木金土日"

# 同じ種類の店を複数 (残件 A10). 1 店目は種類の id のまま (以前のワールドの行き先・予定・約束・勤め先はそのまま 1 店目),
# 2 店目以降は "<種類>:<番号>". 店ごとに名前・位置の決まり (geo の RULES と同じ形. 基準は station / home / 行き先や駅の id)・
# 営業時間 (無ければ種類と同じ. "24h" なら 24 時間)・値段の倍率 (品と食べるもの)・置いていない品 (lacks)・人の多さの倍率 (crowd) を持つ.
# 店は 2 通り: どの町にもある店 (FIXED_BRANCHES) と, ワールドごとのくじで決まる店 (町の駅ごと・施設のまわり・町はずれ.
# geo.json の shops に一度だけ引いて残す. apply でこの表に差し込む). 1 店目 (種類の id) はどの町にもある.
FIRST_NAME = {"supermarket": "住宅街店", "convenience": "住宅街店", "cafe": "駅前店", "drugstore": "駅前店"}
# くじで 2 店目ができたときだけ, 1 店目に付く名前 (1 店しかない町では「定食屋」のまま)
FIRST_NAME_DYN = {"teishoku": "駅前店", "ramen": "駅前店", "fastfood": "駅前店", "family": "駅前店", "bookstore": "駅前店",
                  "soba": "駅前店", "gyudon": "駅前店", "bakery": "商店街店"}
FIXED_BRANCHES = {
    "supermarket:2": {"name": "駅前店", "rule": ("station", 0.1, 0.5), "hours": {"open": "09:00", "close": "24:00"},
                      "price": 1.10, "lacks": ["rice", "beef"], "crowd": 1.2, "shelf": {"sale": 3, "mark": 21.0, "deep": 0.3}},
    "convenience:2": {"name": "駅前店", "rule": ("station", 0.05, 0.3), "price": 1.0, "crowd": 1.3},
    "convenience:3": {"name": "二丁目店", "rule": ("home", 0.5, 1.1), "hours": {"open": "06:00", "close": "24:00"},
                      "price": 1.0, "lacks": ["cold_medicine", "novel"], "crowd": 0.7},
    "cafe:2": {"name": "住宅街店", "rule": ("home", 0.3, 0.9), "hours": {"open": "10:00", "close": "19:00", "closed_days": [2]},
               "price": 0.95, "lacks": ["cake"], "crowd": 0.6},
    "drugstore:2": {"name": "住宅街店", "rule": ("home", 0.3, 1.0), "hours": {"open": "09:00", "close": "21:00"},
                    "price": 0.95, "lacks": ["book_house", "book_groom", "hairpin"], "crowd": 0.8},
}
BRANCHES = dict(FIXED_BRANCHES)     # いまのワールドの 2 店目以降 (apply で, くじの店を足す)
WORLD_SHOPS = {}                    # いまのワールドのくじの店 (geo.json の shops のまま)

# くじの店の型 (営業時間・値段・置いていない品・人の多さ. 種類と同じなら書かない). label は町はずれの店の名前
VARIANTS = {
    "super_town": {"hours": {"open": "09:30", "close": "21:30"}, "crowd": 0.9},
    "super_discount": {"label": "安売りの店", "hours": {"open": "09:00", "close": "20:00"}, "price": 0.85,
                       "lacks": ["tea_leaves", "coffee_beans", "fruit", "pudding", "cookies"], "crowd": 1.3, "short": 0.05,
                       "shelf": {"sale": 8, "mark": 17.0, "deep": 0.5}},
    "super_24h": {"label": "24時間店", "hours": "24h", "price": 1.03, "crowd": 0.7, "shelf": {"mark": 21.5, "deep": 0.3}},
    "office_meal": {"hours": {"open": "11:00", "close": "20:00", "closed_days": [5, 6]}, "crowd": 1.2},
    "office_cafe": {"hours": {"open": "07:30", "close": "19:00", "closed_days": [5, 6]}, "crowd": 1.1},
    "office_soba": {"hours": {"open": "06:30", "close": "20:00", "closed_days": [6]}},
    "resort": {"price": 1.1},
    "resort_meal": {"hours": {"open": "10:00", "close": "17:00"}, "price": 1.15},
}
# どこに・何が・どれくらいの見込みで出るか: (種類, 見込み, 型). 同じ種類を 2 度書けば, 2 店目の見込み
SPOTS = {
    "station": [("convenience", 0.8, None), ("convenience", 0.15, None), ("supermarket", 0.3, "super_town"), ("drugstore", 0.25, None),
                ("cafe", 0.15, None), ("ramen", 0.2, None), ("teishoku", 0.1, None), ("soba", 0.15, None), ("gyudon", 0.15, None),
                ("fastfood", 0.1, None), ("family", 0.05, None), ("bakery", 0.1, None), ("bookstore", 0.05, None)],
    "office": [("convenience", 0.95, None), ("convenience", 0.4, None), ("teishoku", 0.7, "office_meal"), ("ramen", 0.5, None),
               ("cafe", 0.6, "office_cafe"), ("soba", 0.5, "office_soba"), ("gyudon", 0.5, None), ("fastfood", 0.35, None),
               ("family", 0.2, None), ("bakery", 0.2, None), ("drugstore", 0.3, None)],
    "resort": [("convenience", 0.75, "resort"), ("convenience", 0.2, "resort"), ("fastfood", 0.35, "resort"),
               ("teishoku", 0.35, "resort_meal"), ("cafe", 0.25, "resort")],
    "quiet": [("convenience", 0.45, None), ("teishoku", 0.2, "resort_meal")],
    "road": [("convenience", 0.55, None), ("family", 0.35, None), ("gyudon", 0.3, None), ("ramen", 0.25, None)],
    "clinic": [("drugstore", 0.6, None), ("convenience", 0.5, None)],
    "mall": [("convenience", 0.35, None), ("family", 0.3, None)],
    "town": [("supermarket", 0.65, "super_discount"), ("supermarket", 0.45, "super_24h")],
}
# 施設 → まわりの型・名前・位置の幅 (km)
FACILITY_SPOTS = {"office": ("office", "職場近く", 0.05, 0.4), "beach": ("resort", "海岸通り", 0.1, 0.6),
                  "amusement": ("resort", "遊園地前", 0.05, 0.4), "aquarium": ("resort", "水族館前", 0.05, 0.4),
                  "mountain": ("quiet", "登山口", 0.1, 0.8), "hill": ("quiet", "丘のふもと", 0.2, 0.8),
                  "mall": ("mall", "モール前", 0.1, 0.5), "clinic": ("clinic", "病院前", 0.03, 0.3),
                  "driving_school": ("road", "教習所前", 0.1, 0.8), "car_dealer": ("road", "国道沿い", 0.2, 1.2),
                  "electronics": ("road", "バイパス沿い", 0.2, 1.2), "sports_shop": ("road", "環状道路沿い", 0.2, 1.2)}
STATION_KM = 12.0           # くじを引く駅: 中央駅からこれより近い駅
STATION_SUFFIX = ("駅前店", "北口店", "南口店")
NEAR = "near:"            # 行動パターン・予定の「いちばん近い○○」 ("near:supermarket". 出るときに, その場所から近い開いている店に決める)


def station_scale(km):
    """駅の大きさの目安 (中央駅からの距離): 近い駅ほど店が出やすい."""
    return 1.0 if km < 5.0 else 0.6 if km < 9.0 else 0.35


def draw_shops(rnd, stations, facilities, have=()):
    """町のくじ: 駅ごと・施設のまわり・町はずれに, 店を引く. stations: [(駅の id, 名前, 中央駅からの km)] (中央駅は入れない.
    中央駅のまわりは, どの町にもある店で足りている). facilities: くじを引く施設の id. have: もう使っている店の id (番号を避ける).
    → {店の id: {kind, v (型), at (基準), lo, hi, name}}. 同じ rnd なら同じ結果."""
    out, used, names = {}, set(have) | set(FIXED_BRANCHES), set()

    def add(kind, var, at, lo, hi, name):
        n = 2
        while "%s:%d" % (kind, n) in used:
            n += 1
        bid = "%s:%d" % (kind, n)
        used.add(bid)
        nm, k2 = name, 2
        while (kind, nm) in names:                  # 同じ種類で名前がかぶれば「〇〇2号店」
            nm = "%s%d号店" % (name[:-1] if name.endswith("店") else name, k2)
            k2 += 1
        names.add((kind, nm))
        out[bid] = {"kind": kind, "v": var, "at": at, "lo": lo, "hi": hi, "name": nm}

    for sid, sname, km in stations:
        sc = station_scale(km)
        base = sname[:-1] if sname.endswith("駅") else sname
        cnt = {}
        for kind, p, var in SPOTS["station"]:
            if rnd.random() < p * sc:
                i = cnt.get(kind, 0)
                cnt[kind] = i + 1
                add(kind, var, sid, 0.03, 0.35, base + STATION_SUFFIX[min(i, len(STATION_SUFFIX) - 1)])
    for fid in facilities:
        spot, nm, lo, hi = FACILITY_SPOTS[fid]
        for kind, p, var in SPOTS[spot]:
            if rnd.random() < p:
                add(kind, var, fid, lo, hi, nm + "店")
    for kind, p, var in SPOTS["town"]:                 # 町はずれ (中央駅から少し離れた幹線道路沿い)
        if rnd.random() < p:
            add(kind, var, "station", 1.0, 3.0, VARIANTS[var]["label"])
    return out


_BASE = {}          # 差し込む前の表 (くじの店を入れ替えるときに戻す)
_EXPANDED = []      # 種類をキーにした表 (expand_keys. apply のたびに 2 店目以降のキーを作り直す)
_HOOKS = []         # apply のあとに呼ぶ (店の並びから作った一覧を作り直す. on_apply)


def _shop_def(w):
    """くじの店の記録 → BRANCHES の形."""
    v = VARIANTS.get(w.get("v") or "", {})
    d = {"name": w["name"], "rule": (w["at"], float(w["lo"]), float(w["hi"])), "price": v.get("price", 1.0),
         "crowd": v.get("crowd", 1.0), "world": True}
    if v.get("hours"):
        d["hours"] = v["hours"]
    if v.get("lacks"):
        d["lacks"] = list(v["lacks"])
    if v.get("short"):
        d["short"] = v["short"]
    if v.get("shelf"):
        d["shelf"] = dict(v["shelf"])
    return d


def apply(shops=None):
    """いまのワールドの店を表に差し込む (shops = geo.json の shops. None / 空ならどの町にもある店だけ).
    PLACES・HOURS・BRANCHES・OUT_PLACES・ROUTINE_OUT・NEAR_KINDS と, expand_keys した表・on_apply の一覧を, その場で作り直す."""
    if not _BASE:
        _BASE.update(places={k: dict(v) for k, v in PLACES.items()}, hours=dict(HOURS))
    WORLD_SHOPS.clear()
    WORLD_SHOPS.update({k: v for k, v in (shops or {}).items() if (v or {}).get("kind") in _BASE["places"]})
    BRANCHES.clear()
    BRANCHES.update(FIXED_BRANCHES)
    for bid, w in WORLD_SHOPS.items():
        BRANCHES[bid] = _shop_def(w)
    PLACES.clear()
    PLACES.update({k: dict(v) for k, v in _BASE["places"].items()})
    HOURS.clear()
    HOURS.update(_BASE["hours"])
    _branch_tables()
    OUT_PLACES[:] = [k for k, v in PLACES.items() if v["group"] != "work" and k not in ADULT_PLACES]
    NEAR_KINDS[:] = [k for k in PLACES if k not in BRANCHES and len(branches(k)) > 1]
    ROUTINE_OUT[:] = OUT_PLACES + [NEAR + k for k in NEAR_KINDS]
    for d in _EXPANDED:
        for k in [k for k in d if isinstance(k, str) and ":" in k and k not in BRANCHES]:
            del d[k]
        _expand(d)
    for f in _HOOKS:
        f()


def on_apply(f):
    """店の表が変わったら呼ぶ (店の並びから作った一覧を作り直す). 登録したときにも一度呼ぶ."""
    _HOOKS.append(f)
    f()
    return f


def fixed(pid):
    """どの町にもある行き先か (くじの店でない). 相手から誘う行き先・勤め先 (キャラの定義はワールドをまたぐ) は, これだけを使う."""
    return not (BRANCHES.get(pid) or {}).get("world")


def _branch_tables():
    for k in {bid.split(":")[0] for bid in BRANCHES}:
        PLACES[k]["kind"] = k
        n = FIRST_NAME.get(k) or FIRST_NAME_DYN.get(k)
        if n:
            PLACES[k]["label"] = "%s（%s）" % (PLACES[k]["label"].split("（")[0], n)
    for bid, b in BRANCHES.items():
        kind = bid.split(":")[0]
        base = PLACES[kind]
        PLACES[bid] = dict(base, kind=kind, label="%s（%s）" % (base["label"].split("（")[0], b["name"]),
                           crowd={ph: round(v * b.get("crowd", 1.0), 3) for ph, v in base["crowd"].items()})
        if b.get("hours") == "24h":
            HOURS.pop(bid, None)
        elif b.get("hours") or HOURS.get(kind):
            HOURS[bid] = dict(b.get("hours") or HOURS[kind])
    order = [k for k in PLACES if k not in BRANCHES]      # 表の並び: 2 店目以降は 1 店目のすぐあと (選ぶ画面で種類ごとに並ぶ)
    for bid in sorted(BRANCHES, key=lambda x: (x.split(":")[0], int(x.split(":")[1])), reverse=True):
        order.insert(order.index(bid.split(":")[0]) + 1, bid)
    t = dict(PLACES)
    PLACES.clear()
    for k in order:
        PLACES[k] = t[k]


def kind_of(pid):
    """行き先の種類 ("supermarket:2" → "supermarket", "near:cafe" → "cafe"). 店が 1 つの行き先・家・駅はそのまま."""
    if not isinstance(pid, str):
        return pid
    if pid.startswith(NEAR):
        return pid[len(NEAR):]
    return (PLACES.get(pid) or {}).get("kind", pid)


def kind_label(kind):
    """種類の名前 (「スーパー」). 店ごとの名前の前半."""
    return ((PLACES.get(kind_of(kind)) or {}).get("label") or kind).split("（")[0]


def branches(kind):
    """その種類の店 (1 店目から順に). 店が 1 つなら [kind]."""
    kind = kind_of(kind)
    return [kind] + sorted(b for b in BRANCHES if b.split(":")[0] == kind)


def with_branches(kinds):
    """種類の並び → 店の並び (種類ごとに 1 店目から)."""
    return [p for k in kinds for p in branches(k)]


def _expand(d):
    for bid in BRANCHES:
        k = bid.split(":")[0]
        if k in d and bid not in d:
            d[bid] = d[k]
    return d


def expand_keys(d):
    """種類をキーにした表に, 2 店目以降のキーを足す (値は 1 店目と同じ). 表そのものを返す. ワールドの店が変わると (apply),
    くじの店のキーも作り直す."""
    if not any(x is d for x in _EXPANDED):
        _EXPANDED.append(d)
    return _expand(d)


# 種類ごとの値段の倍率 (古着は 6 割. 八百屋・肉屋・魚屋は安め, パン屋の焼きたては高め)
KIND_PRICE = {"used_clothes": 0.6, "greengrocer": 0.85, "butcher": 0.9, "fishmonger": 0.9, "bakery": 1.15}


def price_rate(pid):
    """その店の値段の倍率 (1 店目と, 店が 1 つの行き先は 1. 古着屋は KIND_PRICE)."""
    b = BRANCHES.get(pid)
    if b and not b.get("world"):
        return float(b.get("price", 1.0))
    return float((b or {}).get("price", 1.0)) * KIND_PRICE.get(kind_of(pid), 1.0)


SHORT_RATE = 0.02     # 品切れのしやすさ (品ごと・その日に一度. 店の仕入れのやり方. 安売りの店のように絞る店は short で高め)


def short_rate(pid):
    """その店で, ある品がその日に品切れになっている見込み (店のやり方. 品の性質では決めない)."""
    return float((BRANCHES.get(pid) or {}).get("short", SHORT_RATE))


# 店の棚 (A112・S136): 特売の品の数 (sale. 日ごと)・見切りの時刻 (mark. 時. 無ければ見切りをしない)・見切りの深さ (deep. いちばん深い値引き).
# 店のやり方で決める (品の性質では決めない). 種類ごとの既定 → 店の上書き (FIXED_BRANCHES / VARIANTS の shelf) → ワールドのくじで少し散らす.
# 安売りの店は特売が多く見切りが早い・駅前の小さなスーパーや 24 時間店は見切りが遅く浅い・コンビニとドラッグストアは見切りをしない
KIND_SHELF = {"supermarket": {"sale": 5, "mark": 19.0, "deep": 0.5}, "shopping_street": {"sale": 3, "mark": 18.0, "deep": 0.4},
              "greengrocer": {"sale": 2, "mark": 17.5, "deep": 0.4}, "butcher": {"sale": 2, "mark": 18.0, "deep": 0.4},
              "fishmonger": {"sale": 2, "mark": 17.5, "deep": 0.5}, "bakery": {"sale": 1, "mark": 18.5, "deep": 0.3},
              "mall": {"sale": 3, "mark": 19.5, "deep": 0.4}, "station": {"sale": 1, "mark": 20.0, "deep": 0.3},
              "drugstore": {"sale": 4}, "convenience": {"sale": 1}}


def shelf_rule(pid, world=""):
    """その店の棚の決まり {sale, mark, deep, seed}. 特売も見切りもしない店は {}. 同じワールド・同じ店なら毎回同じ (くじの種)."""
    d = dict(KIND_SHELF.get(kind_of(pid)) or {})
    d.update((BRANCHES.get(pid) or {}).get("shelf") or {})
    if not d:
        return {}
    rnd = random.Random("shelf|%s|%s" % (world, pid))
    if d.get("sale"):
        d["sale"] = max(1, int(d["sale"]) + rnd.choice((-1, 0, 0, 1)))
    if d.get("mark") is not None:
        d["mark"] = float(d["mark"]) + rnd.choice((-0.5, 0.0, 0.0, 0.5, 1.0))
    d["seed"] = rnd.random()                 # 曜日の癖 (どの曜日に何を安くするか) を決める種
    return d


def lacks(pid):
    """その店に置いていない品 (種類としては売っているもの)."""
    return list((BRANCHES.get(pid) or {}).get("lacks") or [])


def rule_of(pid):
    return (BRANCHES.get(pid) or {}).get("rule")


def is_near(pid):
    return isinstance(pid, str) and pid.startswith(NEAR)


NEAR_KINDS = []          # 「いちばん近い○○」を選べる種類 (いまのワールドで店が複数あるもの. apply で作る)


def near_label(pid):
    return "いちばん近い%s" % kind_label(pid)


def nearest(app, pid, frm, t):
    """「いちばん近い○○」を店に決める: frm からの道のりで近い順に, t に開いている店. どこも閉まっていれば, いちばん近い店
    (行けない理由はその店の営業時間で出る). near でなければそのまま."""
    if not is_near(pid):
        return pid
    from datetime import datetime
    dt = datetime.fromtimestamp(t)
    cands = branches(kind_of(pid))
    try:
        cands.sort(key=lambda p: app.geo.km(frm or HOME_ME, p))
    except Exception:
        pass
    return next((p for p in cands if open_state(p, dt)["open"]), cands[0])


def _hm(s):
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def hours_label(pid):
    h = HOURS.get(pid)
    if not h:
        return "24時間"
    s = "%s〜%s" % (h["open"].lstrip("0") or "0", h["close"].lstrip("0") or "0")
    if h.get("closed_days"):
        s += "・%s曜休み" % "".join(DAY_JA[d] for d in h["closed_days"])
    if h.get("months"):
        s += "・%d〜%d月" % (h["months"][0], h["months"][-1])
    return s


def open_state(pid, dt):
    """その時刻に行き先が開いているか. {open, until (閉まる時刻 or None), note (閉まっていれば「10:00から」など), hours}."""
    h = HOURS.get(pid)
    out = {"open": True, "until": None, "note": "", "hours": hours_label(pid)}
    if not h or is_home(pid):
        return out
    from datetime import timedelta
    if h.get("months") and dt.month not in h["months"]:
        out.update(open=False, note="季節外（%d〜%d月）" % (h["months"][0], h["months"][-1]))
        return out
    if dt.weekday() in (h.get("closed_days") or []):
        out.update(open=False, note="定休日（%s曜）" % DAY_JA[dt.weekday()])
        return out
    mins = dt.hour * 60 + dt.minute
    o, c = _hm(h["open"]), _hm(h["close"])
    if o <= mins < c:
        day0 = dt.replace(hour=0, minute=0, second=0, microsecond=0)
        out["until"] = (day0 + timedelta(minutes=c)).timestamp()
        return out
    if mins < o:
        note = "%sから" % h["open"]
    else:
        nxt = dt + timedelta(days=1)
        ok_next = nxt.weekday() not in (h.get("closed_days") or []) and (not h.get("months") or nxt.month in h["months"])
        note = "閉店（明日%sから）" % h["open"] if ok_next else "閉店"
    out.update(open=False, note=note)
    return out


GROUP_LABEL = {"near": "近所", "shop": "お店", "eat": "食べに", "fun": "遊びに", "learn": "通う", "home": "家", "work": "仕事"}
DO_LABEL = {"walk": "ぶらぶら歩く", "shop": "買い物", "tea": "お茶", "see": "見て回る", "visit": "訪ねる", "work": "仕事",
            "eat": "食べる", "clinic": "診てもらう", "learn": "教習を受ける", "rest": "休む"}
HOME_ME = "home:me"
# 一人の外出で選べる行き先 (職場は「仕事に行く」から). いまのワールドの店 (apply で, 同じ list のまま中身を入れ替える)
OUT_PLACES = []
# 行動パターン・予定の外出で選べる行き先 (公共の行き先 + 「いちばん近い○○」)
ROUTINE_OUT = []
apply()
# 相手から誘う行き先 (どの町にもある行き先だけ. くじの店は数が多く遠い町にもあるので, 誘いの候補に入れると
# 店の多い種類に片寄り, 遠い町の店にも誘ってしまう)
INVITE_PLACES = [k for k in OUT_PLACES if fixed(k)]

# 以前の表し方からの読み替え
# お出かけの一時シーンの場所 (日本語) → 行き先
LOCATION_PLACE = {"公園": "park", "商店街": "shopping_street", "河川敷": "riverside", "駅前": "station", "カフェ": "cafe",
                  "ショッピングモール": "mall", "モール": "mall", "街": "town", "近所": "park", "海辺": "beach", "海": "beach",
                  "遊園地": "amusement", "水族館": "aquarium", "丘の上": "hill", "山道": "mountain", "山": "mountain",
                  "スーパー": "supermarket", "コンビニ": "convenience", "ドラッグストア": "drugstore", "本屋": "bookstore",
                  "家電量販店": "electronics", "星空の見える丘": "hill", "定食屋": "teishoku", "ラーメン屋": "ramen",
                  "ファストフード": "fastfood", "ファミレス": "family", "レストラン": "restaurant", "病院": "clinic",
                  "ブティック": "boutique", "古着屋": "used_clothes", "スポーツ用品店": "sports_shop", "衣装の店": "costume_shop",
                  "呉服屋": "kimono_shop", "立ち食いそば": "soba", "牛丼屋": "gyudon", "八百屋": "greengrocer", "肉屋": "butcher",
                  "魚屋": "fishmonger", "パン屋": "bakery"}
# 一人の時間・行動パターンの「散歩・買い物・カフェ」→ 外出の既定の行き先
LEGACY_DO = {"walk": "park", "shopping": "shopping_street", "cafe": "cafe"}

# 約束なしに相手の家を訪ねたときの, 相手のひとこと (性格プリセットに無ければ). 留守・出てこないときはナレーションだけ
LINES = {
    "drop.yes": "あれ、{call}？ 急にどうしたんですか……まあ、上がってください。",
    "drop.no": "ごめんなさい、急に来られても……今日はちょっと。",
}
SCENE_LABEL = {"drop.yes": "約束なしに家を訪ねた / 迎えてくれた", "drop.no": "約束なしに家を訪ねた / 断られた"}


def is_home(pid):
    return isinstance(pid, str) and pid.startswith("home:")


def home_label(app, char):
    """相手が自分の家にいる場面の場所 (見る側 = あなたから見た呼び名. 地図の相手の家と同じ). 同居していれば, あなたの家.
    (以前は「自宅」と書いていて, あなたの家と読めた. F31)"""
    return "あなたの家" if app.bonds.living() == char.get("id") else "%sの家" % char.get("name", "")


def home_of(pid):
    """家の行き先の持ち主 ("me" か キャラの id). 家でなければ None."""
    return pid.split(":", 1)[1] if is_home(pid) else None


def from_location(loc, default="town"):
    """お出かけの一時シーンの場所 (日本語の自由記述) を行き先に."""
    return LOCATION_PLACE.get(loc or "", default)


# 行き先の体の使い方 (一人の外出の疲れ・運動にかける. 無ければ 1): 山道は坂がきつい, 海は砂浜, 遊園地は歩き回って並ぶ
EFFORT = {"mountain": 2.0, "amusement": 1.5, "beach": 1.3, "hill": 1.2}


def effort(pid):
    return EFFORT.get(pid or "", 1.0)


def main_do(pid):
    """その行き先で, 一人で行ったときにすること (公共の行き先の最初の does. 人の家なら visit)."""
    if is_home(pid):
        return "visit"
    return (PLACES.get(pid) or PLACES.get(kind_of(pid)) or PLACES["town"])["does"][0]


def solo_kind(pid):
    """一人の外出の結果の種類 (solo.result): walk / shopping / cafe / see / visit / eat / clinic."""
    return {"walk": "walk", "shop": "shopping", "tea": "cafe", "see": "see", "visit": "visit", "eat": "eat",
            "clinic": "clinic", "learn": "learn"}.get(main_do(pid), "walk")


# 相手の家を訪ねたときに見える暮らしぶり (好みの印 → 部屋のようす)
GLIMPSE_TAGS = {"books": "本棚に本がぎっしり並んでいる", "cute": "ベッドにぬいぐるみが並んでいる",
                "games": "テレビの前にゲーム機が置いてある", "flowers": "窓辺に花が飾ってある", "tea": "棚にお茶の缶がいくつも並んでいる",
                "fashion": "服がハンガーにたくさん掛かっている", "accessories": "小物入れにアクセサリーが並んでいる",
                "sweets": "テーブルにお菓子の箱が置いてある", "food": "台所に調味料がそろっている",
                "practical": "日用品がきちんと整理されている"}


def home_glimpse(app, char, st):
    """相手の家の暮らしぶり (きれい好きか・好きなもの・懐具合が, 部屋ににじむ). ナレーションを返す. 毎回少し違う."""
    import random
    import time
    neat = float(app.traits(char).get("neat", 0))
    r = random.gauss(neat / 10.0, 0.35)
    tidy = "きれいに片付いていた" if r > 0.35 else "ほどよく生活感があった" if r > -0.35 else "少し散らかっていた"
    likes = [t for t in app.items.likes(char)[0] if t in GLIMPSE_TAGS]
    picked = random.sample(likes, min(len(likes), random.choice((1, 2)))) if likes else []
    seen = [GLIMPSE_TAGS[t] for t in picked]
    from .items import TAG_LABEL
    for t in picked:                    # 部屋を見て分かった好きなもの (関係性)
        app.bonds.learn(st, "like", TAG_LABEL.get(t, t), time.time())
    money = app.life.her_money(st)["a"]
    if money < 5000:
        seen.append("家具は少なく、質素な暮らしぶりだ")
    elif money > 60000 and random.random() < 0.5:
        seen.append("家具は少しいいものをそろえているようだ")
    out = "（%sの部屋は%s。%s）" % (char.get("name", ""), tidy, "。".join(seen)) if seen else "（%sの部屋は%s）" % (char.get("name", ""), tidy)
    vm = getattr(app, "visitmark", None)
    found = vm.look_her(char, st, time.time()) if vm and st.get("vm_her") else None       # ほかの人が来ていた跡 (A85)
    if vm and st.get("vm_her"):
        app.save_state(char["id"])          # 見た印・窓 (呼び元が先に保存していることがある)
    return out + "\n" + found if found else out


class Places:
    """表に家を加えて引く (家に行ける仲の相手が変われば, 表も変わる)."""

    def __init__(self, app):
        self.app = app

    def homes(self):
        """表に加わる家: あなたの家と, 家に行ける仲の相手の家 (同居相手の家はあなたの家)."""
        app = self.app
        out = {HOME_ME: {"label": "あなたの家", "icon": "🏠", "group": "home", "outdoor": False, "crowd": {}, "does": ["home"],
                         "fee": 0}}
        fav = app.appoint.favor_homes() if hasattr(app, "appoint") else set()     # 頼まれごとの約束がある相手の家 (連絡先でも)
        for cid, c in app.chars.items():
            if (app.bonds.stage(cid) == "visit" and app.moving.knows(cid)) or (cid in fav and app.bonds.stage(cid) in ("contact", "visit")):
                out["home:" + cid] = {"label": "%sの家" % c.get("name", cid), "icon": "🚪", "group": "home", "outdoor": False,
                                      "crowd": {}, "does": ["visit"], "fee": 0, "owner": cid}
        return out

    def adult_on(self):
        I = getattr(self.app, "intimacy", None)
        return bool(I and I.on())

    def table(self):
        t = dict(PLACES)
        if not self.adult_on():              # 大人の場所: NSFW モードのときだけ表に出す (A90 段 4)
            for k in ADULT_PLACES:
                t.pop(k, None)
        t.update(self.homes())
        return t

    def get(self, pid):
        return self.table().get(pid)

    def label(self, pid):
        if isinstance(pid, str) and pid.startswith("st:"):             # 駅・停留所 (core/transit.py)
            st = self.app.geo.transit.net()["stations"].get(pid)
            if st:
                return st["name"]
        if isinstance(pid, str) and pid.startswith("pt:"):
            return "途中の駅" if pid.count(",") >= 2 else "移動の途中"
        if is_near(pid):
            return near_label(pid)
        p = self.get(pid) or PLACES.get(pid)          # 表から外した大人の場所 (モードを切った直後など) も名前は出す
        if not p and is_home(pid) and home_of(pid) in self.app.chars:      # 表に無い相手の家 (頼まれごとの約束など)
            return "%sの家" % self.app.chars[home_of(pid)].get("name", "")
        return p["label"] if p else pid

    def with_why(self, pid):
        """相手の家へ一人で行けない理由: その人がいまあなたと一緒にいる (家に来ている・外で会っている). 行けるなら None.
        (以前は行けてしまい, あなたの家に泊まっている相手が, 自分の家であなたを出迎えていた. F18)"""
        owner = home_of(pid) if isinstance(pid, str) else None
        w = self.app.bonds.with_rec() or {}
        if owner and owner != "me" and w.get("cid") == owner and w.get("mode") != "visit":
            return "%sはいまあなたと一緒にいます" % self.app.chars.get(owner, {}).get("name", "")
        return None

    def out_choices(self):
        """一人の外出の行き先 (公共の行き先 + 訪ねられる相手の家)."""
        return OUT_PLACES + (list(SOLO_ADULT) if self.adult_on() else []) + [k for k in self.homes() if k != HOME_ME]

    def view(self, now=None):
        import time
        from datetime import datetime
        dt = datetime.fromtimestamp(now or time.time())
        out = {}
        for k, v in self.table().items():
            o = open_state(k, dt)
            out[k] = {"label": v["label"], "icon": v["icon"], "group": v["group"], "does": v["does"], "outdoor": v["outdoor"],
                      "open": o["open"], "note": o["note"], "hours": o["hours"], "until": o["until"]}
            if not fixed(k):
                out[k]["world"] = True          # 町のくじの店 (画面では, いまいる所から近いものだけ並べる)
        near = {NEAR + k: {"label": near_label(k), "icon": PLACES[k]["icon"], "hours": ""} for k in NEAR_KINDS}
        return {"places": out, "near": near,
                "groups": GROUP_LABEL, "does": DO_LABEL}
