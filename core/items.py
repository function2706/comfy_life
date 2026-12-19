"""品物・持ち物・買うものリスト.

- カタログ (CATALOG): 値段と, どの店 (core/places.py の行き先) で売っているか. 種類 (kind) は家での行動との対応, 好みの印 (tags) はプレゼントの好み
- 持ち物 (player.json の items) と 買うものリスト (shop_list) はワールドごと
- 買い物 (画面を開いての買い物でも, オフラインの流れの買い物でも) では, 買うものリストの品がその店にあれば買う.
  品切れ・値段の上下もあり, お金が足りなければ買えない. リスト以外の衝動買いも少しある
- 家での行動が持ち物を使う: 料理=食材, お茶=お茶っ葉など, おやつ=お菓子 (無ければありあわせで効き目が落ちる),
  家事=洗剤 (あるとはかどる), 研鑽=その分野の本・教材 (あると伸びやすい. 減らない)
- 回分 (SERVINGS・食材の FOODS): 1 つ買うと何回分か. 持ち物の数は回分で数える. 洗剤は家事の時間ぶん減る (1 回分 = 15 分. use_time),
  お茶っ葉・コーヒー豆は 1 杯 1 回分 (二人なら 2), お菓子は 1 回 1 回分, 風邪薬は 1 日分ずつ. 贈るときは 1 つ丸ごと (回分ぶん) 渡す.
  カバンにも 1 つ (回分ぶん) ずつ出し入れし, 大きさは 1 つぶんを回分で割る
- 常備数 (stock): 「卵は 5 回分は置いておく」のように決めておくと, 使って減って下回ったとき, 足りない分が買うものリストに戻る
  (単位は持ち物の数と同じ. 食材は回分). リストから手で消しても, 次に使って減るまでは戻さない
- 借金のあいだは必需品 (ESSENTIAL_KINDS: 食材・日用品) しか買わない (リストにあっても見送る. 衝動買いもしない)
- プレゼントは持ち物から. キャラクターの好き・苦手 (定義の likes / dislikes. 無ければ性格プリセットの既定) と品物の印を照らす
"""
import random
import time
from datetime import datetime

from . import places as places_mod, store

# id: (名前, 印, 種類, 値段, 売っている行き先, 好みの印, プレゼントにできるか)
_C = [
    # 食材 (S71: 品ごとに. 栄養・分類・何回分かは下の FOODS)
    ("rice", "お米", "🍚", "food", 1800, ["supermarket", "shopping_street", "mall"], ["food"], False),
    ("bread", "パン", "🍞", "food", 320, ["convenience", "supermarket", "station", "shopping_street", "bakery"], ["food"], False),
    ("udon", "うどん", "🍜", "food", 180, ["supermarket", "convenience", "shopping_street", "mall"], ["food"], False),
    ("soba", "そば", "🍜", "food", 300, ["supermarket", "shopping_street", "mall"], ["food"], False),
    ("pasta", "パスタ", "🍝", "food", 250, ["supermarket", "shopping_street", "mall"], ["food"], False),
    ("chukamen", "中華麺", "🍜", "food", 200, ["supermarket", "shopping_street", "mall"], ["food"], False),
    ("onion", "玉ねぎ", "🧅", "food", 200, ["supermarket", "shopping_street", "mall", "greengrocer"], ["food"], False),
    ("carrot", "人参", "🥕", "food", 180, ["supermarket", "shopping_street", "mall", "greengrocer"], ["food"], False),
    ("cabbage", "キャベツ", "🥬", "food", 200, ["supermarket", "shopping_street", "mall", "greengrocer"], ["food"], False),
    ("daikon", "大根", "🥬", "food", 180, ["supermarket", "shopping_street", "mall", "greengrocer"], ["food"], False),
    ("potato", "じゃがいも", "🥔", "food", 250, ["supermarket", "shopping_street", "mall", "greengrocer"], ["food"], False),
    ("spinach", "ほうれん草", "🥬", "food", 200, ["supermarket", "shopping_street", "mall", "greengrocer"], ["food"], False),
    ("tomato", "トマト", "🍅", "food", 300, ["supermarket", "shopping_street", "mall", "greengrocer"], ["food"], False),
    ("mushroom", "きのこ", "🍄", "food", 150, ["supermarket", "shopping_street", "mall", "greengrocer"], ["food"], False),
    ("negi", "長ねぎ", "🥬", "food", 150, ["supermarket", "shopping_street", "mall", "greengrocer"], ["food"], False),
    ("moyashi", "もやし", "🌱", "food", 40, ["supermarket", "shopping_street", "convenience", "greengrocer"], ["food"], False),
    ("pork", "豚肉", "🥩", "food", 400, ["supermarket", "shopping_street", "mall", "butcher"], ["food"], False),
    ("chicken", "鶏肉", "🍗", "food", 350, ["supermarket", "shopping_street", "mall", "butcher"], ["food"], False),
    ("beef", "牛肉", "🥩", "food", 700, ["supermarket", "shopping_street", "mall", "butcher"], ["food"], False),
    ("mince", "ひき肉", "🥩", "food", 300, ["supermarket", "shopping_street", "mall", "butcher"], ["food"], False),
    ("salmon", "鮭", "🐟", "food", 350, ["supermarket", "shopping_street", "mall", "fishmonger"], ["food"], False),
    ("saba", "さば", "🐟", "food", 300, ["supermarket", "shopping_street", "mall", "fishmonger"], ["food"], False),
    ("tuna_can", "ツナ缶", "🥫", "food", 150, ["supermarket", "convenience", "shopping_street", "mall"], ["food"], False),
    ("eggs", "卵", "🥚", "food", 250, ["supermarket", "convenience", "shopping_street", "mall"], ["food"], False),
    ("tofu", "豆腐", "⬜", "food", 100, ["supermarket", "convenience", "shopping_street", "mall"], ["food"], False),
    ("natto", "納豆", "🫘", "food", 100, ["supermarket", "convenience", "shopping_street", "mall"], ["food"], False),
    ("bento", "お弁当", "🍱", "meal", 550, ["convenience", "supermarket", "station"], ["food"], False),
    ("cup_noodle", "カップ麺", "🍜", "meal", 220, ["convenience", "supermarket"], ["food"], False),
    ("tea_leaves", "お茶っ葉", "🍵", "tea", 800, ["supermarket", "shopping_street", "mall", "cafe"], ["tea"], True),
    ("coffee_beans", "コーヒー豆", "☕", "tea", 1000, ["cafe", "supermarket", "mall"], ["tea"], True),
    ("cookies", "クッキー", "🍪", "sweets", 400, ["convenience", "supermarket", "shopping_street", "mall", "station", "cafe"], ["sweets"], True),
    ("cake", "ケーキ", "🍰", "sweets", 1200, ["cafe", "station", "shopping_street", "convenience"], ["sweets"], True),
    ("cold_medicine", "風邪薬", "💊", "medicine", 1200, ["drugstore", "convenience"], ["practical"], False),
    ("condom", "避妊具", "📦", "condom", 1200, ["drugstore", "convenience"], ["practical"], False),     # NSFW モードのときだけ (ADULT. A90)
    # 大人の道具 (NSFW モードのときだけ. ADULT. A90 段 4. 場面の行為の items で使う. ローション・浣腸は使うと減る. ほかは減らない)
    ("lotion", "ローション", "🧴", "adult", 1300, ["drugstore", "adult_shop"], [], False),
    ("enema", "浣腸", "💉", "adult", 700, ["drugstore", "adult_shop"], [], False),
    ("blindfold", "目隠し", "🕶", "adult", 1200, ["adult_shop"], [], False),
    ("rotor", "ローター", "🔘", "adult", 2500, ["adult_shop"], [], False),
    ("denma", "電マ", "🎤", "adult", 5500, ["adult_shop"], [], False),
    ("vibe", "バイブ", "🍆", "adult", 4500, ["adult_shop"], [], False),
    ("caps", "吸いつくキャップ", "⭕", "adult", 2200, ["adult_shop"], [], False),
    ("anal_toy", "後ろ用のおもちゃ", "🔩", "adult", 3000, ["adult_shop"], [], False),
    ("onahole", "オナホール", "🥚", "adult", 2000, ["adult_shop"], [], False),
    ("strapon", "ペニバン", "🔗", "adult", 6500, ["adult_shop"], [], False),
    ("rope", "縄", "🪢", "adult", 2500, ["adult_shop"], [], False),
    ("cuffs", "手錠", "⛓", "adult", 2000, ["adult_shop"], [], False),
    ("gag", "口枷", "🔴", "adult", 2800, ["adult_shop"], [], False),
    ("whip", "鞭", "🪶", "adult", 3500, ["adult_shop"], [], False),
    ("candle", "低温ろうそく", "🕯", "adult", 1500, ["adult_shop"], [], False),
    ("nose_hook", "鼻フック", "🪝", "adult", 1500, ["adult_shop"], [], False),
    ("bougie", "尿道ブジー", "🥢", "adult", 4500, ["adult_shop"], [], False),
    ("sports_drink", "スポーツドリンク", "🥤", "meal", 160, ["convenience", "drugstore", "supermarket", "station"], ["food"], False),
    ("jelly_drink", "ゼリー飲料", "🧃", "meal", 200, ["convenience", "drugstore", "supermarket"], ["food"], False),
    ("okayu", "レトルトのおかゆ", "🍚", "meal", 260, ["convenience", "drugstore", "supermarket"], ["food"], False),
    ("pudding", "プリン", "🍮", "sweets", 180, ["convenience", "supermarket", "station"], ["sweets"], True),
    ("ice_cream", "アイス", "🍨", "sweets", 300, ["convenience", "supermarket", "mall", "amusement"], ["sweets"], True),
    ("fruit", "旬の果物", "🍓", "sweets", 1500, ["supermarket", "shopping_street", "mall", "greengrocer"], ["sweets"], True),
    ("incense", "お香", "🪔", "incense", 700, ["drugstore", "mall", "shopping_street"], ["practical"], False),
    ("aroma_oil", "アロマオイル", "💧", "aroma", 1500, ["drugstore", "mall", "shopping_street"], ["practical"], False),
    ("detergent", "洗剤", "🧴", "detergent", 500, ["drugstore", "supermarket", "convenience", "shopping_street", "mall"], ["practical"], False),
    ("book_talk", "話し方の本", "📕", "book_talk", 1500, ["bookstore", "station", "mall"], ["books"], True),
    ("book_touch", "マッサージの本", "📗", "book_touch", 1500, ["bookstore", "mall"], ["books"], True),
    ("book_cook", "レシピ本", "📙", "book_cook", 1600, ["bookstore", "mall", "shopping_street"], ["books"], True),
    ("book_work", "仕事の参考書", "📘", "book_work", 2000, ["bookstore", "station", "mall"], ["books"], True),
    ("book_house", "暮らしの家事の本", "📗", "book_house", 1300, ["bookstore", "mall", "drugstore"], ["books", "practical"], True),
    ("book_care", "人の気持ちの本", "📕", "book_care", 1500, ["bookstore", "station"], ["books"], True),
    ("book_groom", "身だしなみの本", "📙", "book_groom", 1400, ["bookstore", "mall", "drugstore"], ["books", "fashion"], True),
    ("book_budget", "家計の本", "📘", "book_budget", 1500, ["bookstore", "station", "mall"], ["books", "practical"], True),
    ("book_write", "文章の書き方の本", "📒", "book_write", 1400, ["bookstore", "station", "mall"], ["books"], True),
    ("clothes", "自分の服", "👕", "clothes", 4000, ["mall", "shopping_street", "boutique", "used_clothes", "sports_shop"], ["fashion"], False),
    ("novel", "小説", "📖", "goods", 1200, ["bookstore", "station", "mall", "convenience"], ["books"], True),
    ("bicycle", "自転車", "🚲", "vehicle", 25000, ["mall", "electronics"], ["practical"], False),
    # 台所の家電 (献立ごとに要る. core/body.py の kitchen_need. 一台だけ. 買うと家に届く)
    ("stove", "ガスコンロ", "🔥", "appliance", 15000, ["electronics", "mall"], [], False),
    ("rice_cooker", "炊飯器", "🍚", "appliance", 8000, ["electronics", "mall"], [], False),
    ("microwave", "電子レンジ", "♨️", "appliance", 10000, ["electronics", "mall"], [], False),
    ("toaster", "オーブントースター", "🍞", "appliance", 4000, ["electronics", "mall"], [], False),
    ("fridge", "冷蔵庫", "🧊", "appliance", 38000, ["electronics"], [], False),
    ("console", "ゲーム機", "🕹️", "appliance", 30000, ["electronics", "mall"], [], False),   # 家で 3 人以上のゲーム (空いた席は CPU. S22)
    ("car", "中古車", "🚗", "vehicle", 800000, ["car_dealer"], [], False),
    ("flowers", "花束", "💐", "goods", 2500, ["shopping_street", "station"], ["flowers"], True),
    ("plush", "ぬいぐるみ", "🧸", "goods", 3000, ["mall", "amusement"], ["cute"], True),
    ("hairpin", "ヘアピン", "🎀", "goods", 1500, ["mall", "shopping_street", "drugstore"], ["accessories", "cute"], True),
    ("scarf", "マフラー", "🧣", "goods", 4000, ["mall"], ["fashion", "practical"], True),
    ("game", "ゲームソフト", "🎮", "goods", 6000, ["electronics", "mall"], ["games"], True),
    ("necklace", "ネックレス", "💎", "goods", 30000, ["mall"], ["accessories"], True),
]
# 身に着ける品: 渡すと, その人の持っている服 (服の部品) になる (着るかは本人しだい. 外でもらえば, その場で「着て」と頼める)
WEARABLE = {"scarf": "p_scarf", "hairpin": "p_hairpin", "necklace": "p_necklace"}
ESSENTIAL_KINDS = ("food", "meal", "detergent", "medicine")      # 必需品 (借金のあいだも買える)
# 食材の栄養 (自炊で使う. core/body.py)・分類 (画面で畳む・絞る. 品切れの代わり)・1 個で何回分か (買うと回数ぶん持ち物に入る)
FOODS = {
    "rice": ("staple", "staple", 10), "bread": ("staple", "staple", 3), "udon": ("staple", "staple", 3),
    "soba": ("staple", "staple", 3), "pasta": ("staple", "staple", 5), "chukamen": ("staple", "staple", 3),
    "onion": ("veg", "veg", 3), "carrot": ("veg", "veg", 3), "cabbage": ("veg", "veg", 4), "daikon": ("veg", "veg", 4),
    "potato": ("veg", "veg", 4), "spinach": ("veg", "veg", 2), "tomato": ("veg", "veg", 3), "mushroom": ("veg", "veg", 2),
    "negi": ("veg", "veg", 3), "moyashi": ("veg", "veg", 1),
    "pork": ("protein", "meat", 2), "chicken": ("protein", "meat", 2), "beef": ("protein", "meat", 2), "mince": ("protein", "meat", 2),
    "salmon": ("protein", "fish", 2), "saba": ("protein", "fish", 2), "tuna_can": ("protein", "fish", 1),
    "eggs": ("protein", "egg", 5), "tofu": ("protein", "egg", 2), "natto": ("protein", "egg", 3),
}
FCAT_LABEL = {"staple": "主食", "veg": "野菜", "meat": "肉", "fish": "魚", "egg": "卵・豆腐・納豆"}
NUT = {i: (n, s) for i, (n, _c, s) in FOODS.items()}
# 以前の食材 (栄養の 3 つにまとめた品. S71 で品ごとに分けた) → 配り直す先 (回数を順に配る. 先頭が買うものリスト・常備の代わり)
OLD_FOODS = {"veggies": ("cabbage", "onion", "carrot", "negi", "potato"), "meat_fish": ("pork", "chicken", "salmon"),
             "eggs_tofu": ("eggs", "tofu")}
ADULT = {"condom", "lotion", "enema", "blindfold", "rotor", "denma", "vibe", "caps", "anal_toy", "onahole", "strapon", "rope",
         "cuffs", "gag", "whip", "candle", "nose_hook", "bougie"}     # NSFW モード (A90) がオンのときだけ, 一覧・店・買うものリストに出す
USED_UP = {"condom", "lotion", "enema"}               # 大人の品のうち, 使うと減るもの (ほかの道具は何度でも使える)
SERVINGS = {"incense": 10, "aroma_oil": 6, "condom": 12, "lotion": 8, "enema": 2,     # 1 つ買うと何回分か (お香・アロマ. S61. 避妊具は 1 箱 12 回分)
            "detergent": 60, "tea_leaves": 30, "coffee_beans": 20, "cold_medicine": 4, "cookies": 3}   # 12/04: 1 回で丸ごと使っていた品
UNIT_V = 1                                           # 回分にした版 (ps["unit_v"]. 前のセーブの数は「つ」なので回分に読み替える)
UNIT_OLD = ("detergent", "tea_leaves", "coffee_beans", "cold_medicine", "cookies")   # unit_v 1 で回分にした品
CHORE_MIN = 15                                       # 洗剤 1 回分で家事ができる分
FOOD_KINDS = ("food", "meal", "tea", "sweets")             # 家計簿で「食費」にするもの
CATALOG = {i: {"id": i, "name": n, "icon": ic, "kind": k, "price": p, "places": pl, "tags": tg, "giftable": gf,
               "essential": k in ESSENTIAL_KINDS}
           for i, n, ic, k, p, pl, tg, gf in _C}
for _i, (_n, _c, _s) in FOODS.items():
    CATALOG[_i].update(nut=_n, fcat=_c, servings=_s)
for _i, _s in SERVINGS.items():
    CATALOG[_i]["servings"] = _s
TAG_LABEL = {"food": "食べ物", "tea": "お茶", "sweets": "甘いもの", "practical": "実用品", "books": "本", "flowers": "花",
             "cute": "かわいいもの", "accessories": "アクセサリー", "fashion": "服", "games": "ゲーム"}
# 性格プリセットごとの, 好き・苦手の既定 (キャラクターの定義の likes / dislikes で上書きできる)
PERSONA_LIKES = {
    "teinei": (["sweets", "flowers", "books"], []), "amaenbo": (["sweets", "cute"], []), "aneki": (["tea", "practical"], []),
    "boyish": (["games", "food"], ["flowers"]), "cool": (["books", "tea"], ["cute"]), "genki": (["sweets", "games"], ["books"]),
    "jimuteki": (["practical", "books"], ["cute"]), "kedakai": (["flowers", "accessories"], ["games"]),
    "mukuchi": (["books", "cute"], []), "ojousama": (["flowers", "tea", "accessories"], ["games"]),
    "osananajimi": (["games", "sweets"], []), "otokomae": (["practical", "food"], ["cute"]), "ottori": (["tea", "flowers"], []),
    "tenshin": (["cute", "flowers"], []), "tsundere": (["sweets", "cute"], []), "uchiki": (["books", "cute"], []),
    "sadist": (["accessories", "fashion"], ["cute"]), "itazura": (["games", "sweets"], []), "hikutsu": (["books", "tea"], []),
    "byoujaku": (["flowers", "tea", "books"], ["games"]), "hitonatsukko": (["sweets", "cute", "food"], []),
    "fushigi": (["flowers", "cute"], ["practical"]), "rikejo": (["books", "practical", "tea"], ["cute"]),
    "shikkari": (["food", "practical", "sweets"], []), "yareyare": (["sweets", "games", "food"], ["practical"]),
    "rakuten": (["food", "games", "sweets"], []), "seijitsu": (["practical", "tea", "flowers"], []),
    "mujaki": (["sweets", "games", "cute"], []),
}
# 家での行動 → 使う品物の種類. 無いときのひとこと
USES = {"cook": "food", "tea": "tea", "snack": "sweets", "clean": "detergent"}
USE_N = {"tea": 2}                                   # 1 回で使う回分 (お茶は二人ぶん. 一杯ぶんしか無ければ, それだけ)
MISSING = {"cook": "（食材がなくて、ありあわせで簡単なものしか作れなかった）", "tea": "（お茶っ葉を切らしていて、白湯を出した）",
           "snack": "（お菓子がなくて、残っていたものを少しだけ出した）", "clean": "（洗剤が切れていて、思うようにははかどらなかった）"}
PRACTICE_BOOK = {"talk": "book_talk", "touch": "book_touch", "cook": "book_cook", "work": "book_work",
                 "house": "book_house", "care": "book_care", "groom": "book_groom", "budget": "book_budget",
                 "write": "book_write"}


FREE_KINDS = ("vehicle", "clothes", "appliance")      # 場所に縛られない品 (乗り物は置き場所を geo が持つ. 自分の服は家の服. 家電は家に届く)
KITCHEN = ("stove", "rice_cooker", "microwave", "toaster", "fridge")     # 台所の家電 (新しいワールドも, 暮らしの途中から始まるので揃っている)

# 食材の日持ち (S83 = A79): 品ごとの (冷蔵庫の中, 外) の日数. ここに無い食材 (お米・乾麺・缶詰・じゃがいも・玉ねぎ・人参) は傷まない.
# 持ち物の回数とは別に, 買ったまとまり (lot) ごとの残りを持つ: {"n": 回数, "left": 実際の残り, "nom": ふだんの残り, "f": 前後}.
# left / nom は 1 (買ったばかり) から減り, left が 0 を下回ると傷んでいる. 見えるのは nom から判じた言葉だけ (実際とずれる).
PERISH = {"salmon": (2, 0.5), "saba": (2, 0.5), "pork": (3, 0.5), "chicken": (3, 0.5), "beef": (3, 0.5), "mince": (2, 0.5),
          "moyashi": (3, 1), "spinach": (3, 1), "tofu": (4, 1), "eggs": (14, 4), "cabbage": (14, 4), "daikon": (14, 4),
          "bread": (4, 3), "udon": (5, 2), "chukamen": (5, 2), "natto": (7, 2), "tomato": (7, 3), "mushroom": (5, 2), "negi": (7, 3)}
LOT_SPREAD = (0.75, 1.25)        # 実際の日持ちの前後 (買ったときに決まる. 見えない)
FREEZE_DAYS = 20                 # 冷凍した肉・魚の日持ち (冷蔵庫の冷凍室)
FREEZABLE = ("meat", "fish")
POOLS = ("items", "bag", "bag_bought")
FOOD_WORDS = ("", "そろそろ使ったほうがよさそう", "傷んでいるかもしれない", "傷んでいそうだ")

# 家電の故障: 年数が経つほど壊れやすい (毎日のくじ. 決まった日には壊れない). 寿命の目安 (年). ここに足せば, ほかの家電も同じ仕組みで壊れる
APPL_LIFE = {"stove": 10, "rice_cooker": 6, "microwave": 9, "toaster": 7, "fridge": 11}
APPL_START_AGE = (2.0, 12.0)     # 新しいワールド・以前のセーブの家電の年数 (暮らしてきた間に揃えた. 古めに寄せる)
APPL_EARLY = 0.00004             # 買ったばかりでも, まれに壊れる (1 日あたり)
APPL_OMEN = 0.6                  # 壊れる前に兆しが出る割合 (出ないまま突然壊れることもある)
APPL_OMEN_DAYS = (2, 14)
OMEN_WORD = {"fridge": "冷えが悪い気がする", "microwave": "温まりが悪い気がする", "rice_cooker": "炊き上がりがおかしい気がする",
             "toaster": "焼きむらが出る", "stove": "火のつきが悪い"}
LANDLORD = {"stove": (1, 3)}     # 備え付け (大家が直す. お金はかからないが, 直るまで日数がかかる)
BAG_CAP = 10                             # カバンに入る大きさの合計 (数字は画面に出さない)
READING_SIZE = 1                         # 読みかけの本
SIZE_KIND = {"food": 3, "goods": 3, "outfit": 3}       # 種類ごとの大きさ (無ければ 1 = 小)
SIZE_ID = {"rice": 6, "novel": 1, "hairpin": 1, "necklace": 1, "cake": 3, "fruit": 3, "bread": 1, "natto": 1, "tuna_can": 1,
           "mushroom": 1, "pasta": 1, "soba": 1, "moyashi": 1}


def appl_p(iid, years):
    """家電が 1 日のうちに壊れる (兆しが出始める) 見込み: 年数 years で. ワイブル (形 3) + 買ったばかりのまれな故障."""
    life = APPL_LIFE[iid]
    return APPL_EARLY + 3.0 / (life * 365.0) * (max(0.0, years) / life) ** 2


def unit(iid):
    """1 つ (買う・贈る・カバンに出し入れする単位) が持ち物の数でいくつか (回分の品は回分. ほかは 1)."""
    return int(CATALOG.get(iid, {}).get("servings", 1)) if iid in SERVINGS else 1


def size(iid):
    """カバンに入れたときの大きさ (1 = 小: 本・お菓子・薬・飲み物・小物 / 3 = 中: 食材・花束・ぬいぐるみ・服 / 6 = 大: お米).
    回分の品 (SERVINGS) は 1 回分の大きさ (1 つぶんを回分で割る)."""
    if iid in SERVINGS:
        return SIZE_KIND.get(CATALOG[iid]["kind"], 1) / float(SERVINGS[iid])
    if iid in SIZE_ID:
        return SIZE_ID[iid]
    if str(iid).startswith("outfit:"):
        return 3
    return SIZE_KIND.get(CATALOG.get(iid, {}).get("kind"), 1)


_LOC = __import__("threading").local()


class _Located:
    def __init__(self, home):
        self.home = home

    def __enter__(self):
        self.prev = getattr(_LOC, "home", None)
        _LOC.home = self.home
        return self

    def __exit__(self, *a):
        _LOC.home = self.prev
        return False


# 店の棚 (A112・S136): 特売に出る品の種類 (服・本・家電・乗り物は出さない) と, 見切りのシールが付く日持ちしない品 (PERISH とお弁当).
# 品の側の印は「日持ち」だけで, 品切れの起きやすさには使わない (品切れは店のやり方. places.short_rate)
SALE_KINDS = ("food", "meal", "tea", "sweets", "detergent", "medicine", "aroma", "incense")
MARKDOWN = set(PERISH) | {"bento", "okayu"}
SHOP_WHEN = ("any", "cheap")             # 買うものリストの「いつ買う」: いつでも / 安ければ (特売・見切りのときだけ)


def sale_cat(it):
    """曜日の癖で使う分類 (食材は野菜・肉・魚… 、ほかは種類)."""
    return it.get("fcat") or it["kind"]


def off_word(off):
    """値引きの言葉 (半額 / 2割引)."""
    return "半額" if off >= 0.5 - 1e-9 else "%d割引" % round(off * 10)


def sold_at(it, place):
    """その行き先で売っているか: 種類として売っていて (CATALOG の places は種類), その店が置いていないものでない (A10)."""
    return places_mod.kind_of(place) in it["places"] and it["id"] not in places_mod.lacks(place)


class Items:
    def __init__(self, app):
        self.app = app
        self.taken = []          # 取り出した食材のまとまり (body.take が料理ごとに読んで空にする)

    def ps(self):
        ps = self.app.life.player_state()
        ps.setdefault("items", {})
        ps.setdefault("shop_list", {})
        ps.setdefault("stock", {})
        ps.setdefault("bag", {})
        ps.setdefault("bag_bought", {})
        if not ps.get("appl_v"):               # 遡及 (一度だけ): 家電の前のセーブは, 台所の家電が揃っていた扱い (それで料理できていた)
            for i in KITCHEN:
                ps["items"][i] = max(1, int(ps["items"].get(i, 0)))
            ps["appl_v"] = 1
        if int(ps.get("appl_v", 0)) < 2:       # 遡及 (一度だけ): 台所の家電を揃え (ガスコンロだけで始めたワールドにも), 年数を付ける
            now = time.time()
            ap = ps.setdefault("appl", {})
            for i in KITCHEN:
                ps["items"][i] = max(1, int(ps["items"].get(i, 0)))
            for i in ps["items"]:
                if i in APPL_LIFE and i not in ap:
                    ap[i] = {"t": now - random.uniform(*APPL_START_AGE) * 365 * 86400}
            ps["appl_v"] = 2
        if int(ps.get("unit_v", 0)) < UNIT_V:  # 遡及 (一度だけ): 1 回で丸ごと使っていた品は, 持ち物と常備数を「つ」から回分に読み替える
            for pool in (ps["items"], ps["bag"], ps["bag_bought"], ps["stock"]):      # 買うものリストは買う単位 (つ) のまま
                for i in UNIT_OLD:
                    if pool.get(i, 0) > 0:
                        pool[i] = min(99 * SERVINGS[i], int(pool[i]) * SERVINGS[i]) if pool is ps["stock"] else int(pool[i]) * SERVINGS[i]
            ps["unit_v"] = UNIT_V
        if any(o in pool for pool in (ps["items"], ps["bag"], ps["bag_bought"], ps["shop_list"], ps["stock"]) for o in OLD_FOODS):
            self._split_old_foods(ps)
        self._lot_sync(ps)
        if ps["bag_bought"] and self._loc() is None and self.home():
            self._unpack(ps)
        return ps

    # ------------------------------------------------------------------ 食材の日持ち (S83)
    @staticmethod
    def _new_lot(n):
        return {"n": int(n), "left": 1.0, "nom": 1.0, "f": round(random.uniform(*LOT_SPREAD), 3)}

    def _lot_sync(self, ps):
        """回数とまとまりを突き合わせる (足りなければ, いま買った扱いのまとまりを足す = 以前のセーブの遡及・買い物・もらい物.
        多すぎれば, 古く見えるものから減らす). 置き場所の移し替え (カバン・袋) は _lot_move で日持ちごと移す."""
        lots = ps.setdefault("lots", {})
        for pool in POOLS:
            lp = lots.setdefault(pool, {})
            inv = ps[pool]
            for iid in set(lp) | {i for i in inv if i in PERISH}:
                have = int(inv.get(iid, 0) or 0) if iid in PERISH else 0
                ls = [x for x in lp.get(iid) or [] if int(x.get("n", 0)) > 0]
                s = sum(int(x["n"]) for x in ls)
                if have > s:
                    ls.append(self._new_lot(have - s))
                elif have < s:
                    self._lot_pop(ls, s - have)
                if ls:
                    lp[iid] = ls
                else:
                    lp.pop(iid, None)

    @staticmethod
    def _lot_pop(ls, n, fresh_only=False):
        """まとまりから n 回分取る (古く見えるものから. fresh_only: 傷んでいそうに見えるものは避ける). 取った分 [lot の写し] を返す."""
        out = []
        order = sorted(ls, key=lambda x: x["nom"])
        if fresh_only:
            order = [x for x in order if x["nom"] > 0] + [x for x in order if x["nom"] <= 0]
        for x in order:
            if n <= 0:
                break
            k = min(n, int(x["n"]))
            if k <= 0:
                continue
            x["n"] = int(x["n"]) - k
            n -= k
            out.append(dict(x, n=k))
        ls[:] = [x for x in ls if int(x["n"]) > 0]
        return out

    def _lot_move(self, ps, iid, src, dst, n):
        """回数と一緒に, まとまり (日持ち) を移す (家 ⇔ カバン, 袋 → 家)."""
        if iid not in PERISH:
            return
        lots = ps.setdefault("lots", {})
        self._lot_sync(ps)
        got = self._lot_pop(lots.setdefault(src, {}).setdefault(iid, []), n)
        lots.setdefault(dst, {}).setdefault(iid, []).extend(dict(x, z=0) if dst != "items" else x for x in got)

    def fresh_count(self, iid):
        """傷んでいそうに見えない回数 (いま使える置き場所で). 傷まない品は数そのまま."""
        ps = self.ps()
        if iid not in PERISH:
            return self.count(iid)
        n = 0
        for pool in self._pools(iid, ps):
            name = next(k for k in POOLS if ps[k] is pool)
            n += sum(int(x["n"]) for x in ps["lots"].get(name, {}).get(iid, []) if x["nom"] > 0)
        return n

    def fresh_visible(self):
        """行動パターン・相手が料理に使う気になる持ち物 (傷んでいそうな食材は数えない)."""
        out = {}
        for i, n in self.visible().items():
            k = self.fresh_count(i) if i in PERISH else n
            if k > 0:
                out[i] = k
        return out

    def food_word(self, iid, ps=None):
        """その食材の様子の言葉 (いちばん古く見えるまとまりで. 見えるのは言葉だけ). 冷凍してあれば (冷凍)."""
        ps = ps or self.ps()
        ls = [x for pool in self._pools(iid, ps) for k in POOLS if ps[k] is pool
              for x in ps["lots"].get(k, {}).get(iid, [])]
        if not ls:
            return ""
        x = min(ls, key=lambda y: y["nom"])
        w = self.lot_word(x)
        return w or ("冷凍してある" if any(y.get("z") for y in ls) else "")

    def place_word(self, iid, keys, ps=None):
        """置き場 (keys) ごとの食材の様子の言葉 (いちばん古く見えるまとまりで). 居場所によらない (買うものリストで, 外から家の分も見る)."""
        ps = ps or self.ps()
        ls = [x for k in keys for x in ps["lots"].get(k, {}).get(iid, [])]
        if not ls:
            return ""
        return self.lot_word(min(ls, key=lambda y: y["nom"])) or ("冷凍してある" if any(y.get("z") for y in ls) else "")

    def owned(self, ps=None):
        """買うものリスト向けの持ち物の状況 {id: {home, bag, home_word, bag_word}}. 居場所によらず家とカバン (+ 外で買った物) の両方.
        あなたは自分の家の中身を覚えている扱い. 0 のものは載せない (画面で 0 と出す)."""
        ps = ps or self.ps()
        out = {}
        for i in set(ps["items"]) | set(ps["bag"]) | set(ps["bag_bought"]):
            if i not in CATALOG:
                continue
            hn, bn = int(ps["items"].get(i, 0)), int(ps["bag"].get(i, 0)) + int(ps["bag_bought"].get(i, 0))
            if hn <= 0 and bn <= 0:
                continue
            o = {"home": max(0, hn), "bag": max(0, bn)}
            if i in PERISH:
                o["home_word"] = self.place_word(i, ("items",), ps) if hn > 0 else ""
                o["bag_word"] = self.place_word(i, ("bag", "bag_bought"), ps) if bn > 0 else ""
            out[i] = o
        return out

    @staticmethod
    def lot_word(x):
        nom = float(x["nom"])
        return FOOD_WORDS[0 if nom > 0.4 else 1 if nom > 0 else 2 if nom > -1.0 else 3]

    @staticmethod
    def lot_bad(lots):
        """取り出したまとまりのうち, 実際に傷んでいたもの: (いちばんの傷みの深さ 0〜, 食材の分類の並び). 傷んでいなければ (0, [])."""
        bad = [x for x in lots if float(x.get("left", 1)) < 0]
        if not bad:
            return 0.0, []
        return max(-float(x["left"]) for x in bad), [FOODS[x["id"]][1] for x in bad if x.get("id") in FOODS]

    def age(self, t, h, mode):
        """食材の日持ちを h 時間ぶん進める (tick_world の 5 分ごと). 冷蔵庫が動いていれば家の物は冷蔵 (肉・魚は冷凍することも),
        カバン・外で買った物と, 冷蔵庫が無い / 壊れている家の物は外の扱い (暑いほど早い)."""
        ps = self.ps()
        lots = ps.get("lots") or {}
        if not any(lots.get(k) for k in POOLS):
            return
        from . import season as season_mod
        from datetime import datetime
        out = season_mod.temp(datetime.fromtimestamp(t))
        room = season_mod.indoor(out)
        fridge = int(ps["items"].get("fridge", 0)) > 0
        for pool in POOLS:
            temp = out if pool != "items" and mode in ("out", "work") else room
            warm = max(0.6, min(2.2, 1.0 + (temp - 20.0) * 0.07))      # 20℃ で 1. 30℃ で 1.7 倍早い・10℃ で 0.6
            for iid, ls in (lots.get(pool) or {}).items():
                fd, rd = PERISH.get(iid, (0, 0))
                if not fd:
                    continue
                for x in ls:
                    cold = pool == "items" and fridge
                    if cold and x.get("z"):
                        days = FREEZE_DAYS
                    elif cold:
                        days = fd
                    else:
                        days = rd / warm
                        x["z"] = 0                       # 冷蔵庫の外 (壊れた) なら, 凍っていたものも解ける
                    d = h / 24.0 / days
                    x["nom"] = round(float(x["nom"]) - d, 4)
                    x["left"] = round(float(x["left"]) - d / float(x.get("f", 1.0)), 4)
                    if cold and not x.get("z") and not x.get("zc") and FOODS.get(iid, ("", ""))[1] in FREEZABLE and x["nom"] < 0.5:
                        x["zc"] = 1                      # 使い切れなさそう: 冷凍するか (一度だけ). 気づくかは家事・料理の腕しだい
                        if x["left"] > 0 and random.random() < 0.25 + 0.35 * self.app.life.skill_soft("house") \
                                + 0.3 * self.app.life.skill_soft("cook"):
                            x["z"] = 1
                            x["nom"] = x["left"] = 1.0   # 冷凍すれば, そこから冷凍の日持ち

    def discard(self, iid, now=None):
        """いちばん傷んでいそうに見える食材のまとまりを捨てる (家でだけ. 勝手には捨てない)."""
        if iid not in PERISH:
            raise ValueError("それは捨てるものではありません")
        if not self.home():
            raise ValueError("捨てるのは家でします")
        ps = self.ps()
        ls = ps["lots"].get("items", {}).get(iid) or []
        if not ls:
            raise ValueError("家に%sはありません" % CATALOG[iid]["name"])
        x = min(ls, key=lambda y: y["nom"])
        n = int(x["n"])
        ls.remove(x)
        ps["items"][iid] = int(ps["items"].get(iid, 0)) - n
        if ps["items"][iid] <= 0:
            ps["items"].pop(iid)
        self._lot_sync(ps)
        self.restock(iid)
        self.save()
        text = "%sを捨てた（%d回分）" % (CATALOG[iid]["name"], n)
        try:
            self.app.solo.note("meal", text, now or time.time())
        except Exception:  # noqa: BLE001 - 記録は無くても捨てられる
            pass
        return {"text": text, "items": self.view()}

    # ------------------------------------------------------------------ 家電の故障
    def appl_daily(self, t):
        """日付が変わったとき: 家電ごとに, 年数で壊れやすくなるくじ. 兆しが出てから壊れることも, 突然壊れることもある.
        備え付け (ガスコンロ) は大家が直す (数日)."""
        ps = self.ps()
        ap = ps.setdefault("appl", {})
        notes = []
        for iid, life in APPL_LIFE.items():
            a = ap.get(iid)
            if a and a.get("fix_at"):
                if t >= float(a["fix_at"]):            # 大家が直した (新しくなった)
                    ps["items"][iid] = max(1, int(ps["items"].get(iid, 0)))
                    ap[iid] = {"t": t}
                    notes.append("大家さんに%sを直してもらった" % CATALOG[iid]["name"])
                continue
            if int(ps["items"].get(iid, 0)) <= 0:
                ap.pop(iid, None)
                continue
            if not a:                                  # 買った (年数 0 から)
                ap[iid] = a = {"t": t}
            if a.get("fail_at"):
                if t >= float(a["fail_at"]):
                    notes.append(self._break(ps, iid, t))
                continue
            if random.random() < appl_p(iid, (t - float(a["t"])) / (365 * 86400.0)):
                if random.random() < APPL_OMEN:
                    a["omen"], a["fail_at"] = t, t + random.uniform(*APPL_OMEN_DAYS) * 86400
                else:
                    notes.append(self._break(ps, iid, t))
        self.save()
        for n in notes:
            try:
                self.app.solo.note("home", n, t)
            except Exception:  # noqa: BLE001
                pass
        return notes

    def _break(self, ps, iid, t):
        ps["items"].pop(iid, None)
        ap = ps.setdefault("appl", {})
        name = CATALOG[iid]["name"]
        if iid == "fridge":
            self.app.body.fridge_lost(t)               # 作り置きは冷蔵庫の外の日持ちに
        if iid in LANDLORD:
            ap[iid] = {"fix_at": t + random.uniform(*LANDLORD[iid]) * 86400}
            return "%sが壊れた。備え付けなので大家さんに連絡した（直るまで数日かかる）" % name
        ap.pop(iid, None)
        return "%sが壊れてしまった（買い替えないと使えない）" % name

    def appl_word(self, iid):
        a = (self.ps().get("appl") or {}).get(iid) or {}
        if a.get("fix_at"):
            return "大家さんに修理を頼んでいる"
        return OMEN_WORD.get(iid, "調子が悪い") if a.get("omen") else ""

    def _split_old_foods(self, ps):
        """以前の食材 (野菜・肉と魚・卵と豆腐) を, 品ごとの食材に配り直す (S71. 回数はそのまま. 古い id が無くなるので一度だけ).
        持ち物・カバン・外で買った物は回数を順に配り, 買うものリスト・常備は代表の品 (OLD_FOODS の先頭) に置き換える."""
        for old, to in OLD_FOODS.items():
            for pool in (ps["items"], ps["bag"], ps["bag_bought"]):
                n = int(pool.pop(old, 0) or 0)
                for k in range(max(0, n)):
                    iid = to[k % len(to)]
                    pool[iid] = pool.get(iid, 0) + 1
            for pool in (ps["shop_list"], ps["stock"]):
                n = pool.pop(old, None)
                if n:
                    pool[to[0]] = max(pool.get(to[0], 0), int(n))
        self.save()

    def save(self):
        self.app.life.save_player()

    # ------------------------------------------------------------------ 家とカバン (A59 段 1)
    # 家の物 = items (いままでの持ち物そのまま). カバン = bag (家で詰めた物. 外出をまたいで入れっぱなし. 大きさの上限あり).
    # 袋 = bag_bought (外で買った・もらった物. 上限なし. 家にいるときに読んだ時点で家の物へ片付く).
    # 外 (家以外. 相手の家・仕事・移動中も) で使えるのはカバンと袋だけ. 家では全部. 乗り物・自分の服は場所に縛られない.
    def _loc(self):
        return getattr(_LOC, "home", None)

    def located(self, home=True):
        """場所を一時的に決める (閉じていた間の家での行動など. いまの居場所ではなく, その時刻の居場所で数える).
        home="house": 家に置いてある物だけ (あなたの留守に, 同居相手が家の物を使う. カバンはあなたと一緒に外)."""
        return _Located(home)

    def home(self):
        loc = self._loc()
        if loc is not None:
            return loc
        try:
            return self.app.activity.at_home()
        except Exception:  # noqa: BLE001 - 居場所が分からない (起動の途中など) ときは家とみなす (いままでどおり)
            return True

    @staticmethod
    def free(iid):
        return CATALOG.get(iid, {}).get("kind") in FREE_KINDS

    def _unpack(self, ps):
        for i, n in list(ps["bag_bought"].items()):
            if n > 0:
                self._lot_move(ps, i, "bag_bought", "items", n)
                ps["items"][i] = ps["items"].get(i, 0) + n
        ps["bag_bought"] = {}
        self.save()

    def _pools(self, iid=None, ps=None):
        """いま使える置き場所 (減らす順)."""
        ps = ps or self.ps()
        if (iid is not None and self.free(iid)) or self._loc() == "house":
            return [ps["items"]]
        if self.home():
            return [ps["items"], ps["bag_bought"], ps["bag"]]
        return [ps["bag_bought"], ps["bag"]]

    def visible(self):
        """いま使える持ち物 {id: 数} (家なら全部, 外ならカバンと袋. 乗り物・自分の服はどこでも)."""
        ps = self.ps()
        out = {}
        for pool in self._pools(ps=ps):
            for i, n in pool.items():
                if n > 0:
                    out[i] = out.get(i, 0) + n
        for i, n in ps["items"].items():
            if self.free(i) and n > 0 and i not in out:
                out[i] = n
        return out

    def count(self, iid):
        ps = self.ps()
        return int(sum(p.get(iid, 0) for p in self._pools(iid, ps)))

    def total(self, iid):
        """どこにあるかを問わない数 (常備数の見張り)."""
        ps = self.ps()
        return int(ps["items"].get(iid, 0) + ps["bag"].get(iid, 0) + ps["bag_bought"].get(iid, 0))

    def home_count(self, iid):
        return int(self.ps()["items"].get(iid, 0))

    def home_add(self, iid, n=1):
        """家の物を直接増やす・減らす (フリマ: 家から出品し, 戻るのも家)."""
        inv = self.ps()["items"]
        inv[iid] = inv.get(iid, 0) + n
        if inv[iid] <= 0:
            inv.pop(iid)
        if n < 0:
            self.restock(iid)
        self.save()

    def has_kind(self, kind):
        """その種類の品のうち, いま使えるもの (食材は 1 回分の安いものから)."""
        ids = [i for i, n in self.visible().items() if n > 0 and CATALOG.get(i, {}).get("kind") == kind]
        if kind == "food":
            ids.sort(key=lambda i: CATALOG[i]["price"] / float(CATALOG[i].get("servings", 1)))
        return ids[0] if ids else None

    def add(self, iid, n=1, fresh_only=False, lots=None):
        """持ち物を増やす (n > 0. lots: 戻す食材のまとまり = 料理をやめてしまうとき. 無ければ買ったばかり) / 減らす (n < 0.
        食材は古く見えるまとまりから. fresh_only: 傷んでいそうに見えるものは後回し. 取り出したまとまりは self.taken に足す)."""
        ps = self.ps()
        if n >= 0:
            inv = ps["items"] if self.free(iid) or self.home() else ps["bag_bought"]
            inv[iid] = inv.get(iid, 0) + n
            if lots and iid in PERISH:
                name = next(k for k in POOLS if ps[k] is inv)
                ps["lots"].setdefault(name, {}).setdefault(iid, []).extend(
                    {k: v for k, v in x.items() if k != "id"} for x in lots[:n])
        else:
            left = -n
            for pool in self._pools(iid, ps):
                take = min(left, pool.get(iid, 0))
                if take > 0:
                    pool[iid] -= take
                    left -= take
                    if iid in PERISH:
                        name = next(k for k in POOLS if ps[k] is pool)
                        got = self._lot_pop(ps["lots"].setdefault(name, {}).setdefault(iid, []), take, fresh_only)
                        self.taken = (self.taken + [dict(x, id=iid) for x in got])[-40:]
                if pool.get(iid, 1) <= 0:
                    pool.pop(iid, None)
                if left <= 0:
                    break
        if n < 0:
            self.restock(iid)
        self.save()

    # カバンの出し入れ (家にいるときだけ)
    def bag_load(self):
        ps = self.ps()
        r = ps.get("reading")
        from .body import BENTO_SIZE
        bento = sum(int(e.get("bag", 0)) for e in (ps.get("body") or {}).get("stock") or [])     # 作り置きのお弁当 (S77)
        return round(sum(size(i) * n for i, n in ps["bag"].items() if n > 0), 6) + (READING_SIZE if r and r.get("where", "bag") == "bag" else 0) \
            + bento * BENTO_SIZE

    def bag_put(self, iid, n=1):
        """家の物をカバンに入れる (n > 0) / カバンから出す (n < 0)."""
        if iid not in CATALOG or self.free(iid):
            raise ValueError("それはカバンに入れるものではありません")
        if not self.home():
            raise ValueError("カバンの中身を入れ替えられるのは、家にいるときだけです")
        ps = self.ps()
        n = int(n)
        if iid in SERVINGS and n:            # 回分の品: 1 つ (回分ぶん) ずつ. 開けかけで足りなければ有るだけ
            pool = ps["items"] if n > 0 else ps["bag"]
            n = (1 if n > 0 else -1) * min(abs(n) * unit(iid), max(1, int(pool.get(iid, 0))))
        if n > 0:
            if ps["items"].get(iid, 0) < n:
                raise ValueError("家に%sがありません" % CATALOG[iid]["name"])
            if self.bag_load() + size(iid) * n > BAG_CAP + 1e-6:
                raise ValueError("カバンに入りません")
            self._lot_move(ps, iid, "items", "bag", n)
            ps["items"][iid] -= n
            if ps["items"][iid] <= 0:
                ps["items"].pop(iid)
            ps["bag"][iid] = ps["bag"].get(iid, 0) + n
        elif n < 0:
            if ps["bag"].get(iid, 0) < -n:
                raise ValueError("カバンに%sは入っていません" % CATALOG[iid]["name"])
            self._lot_move(ps, iid, "bag", "items", -n)
            ps["bag"][iid] += n
            if ps["bag"][iid] <= 0:
                ps["bag"].pop(iid)
            ps["items"][iid] = ps["items"].get(iid, 0) - n
        self.save()
        return self.view()

    def reading_here(self):
        """読みかけの本が, いまここで読めるか (家か, カバンに入っているとき. 置き場所の無い古い記録はカバン)."""
        r = self.ps().get("reading")
        return bool(r) and (self.home() or r.get("where", "bag") == "bag")

    def reading_put(self, into_bag):
        """読みかけの本をカバンに入れる / 出す (家にいるときだけ)."""
        ps = self.ps()
        r = ps.get("reading")
        if not r:
            raise ValueError("読みかけの本はありません")
        if not self.home():
            raise ValueError("カバンの中身を入れ替えられるのは、家にいるときだけです")
        if into_bag and r.get("where", "bag") != "bag":
            if self.bag_load() + READING_SIZE > BAG_CAP:
                raise ValueError("カバンに入りません")
            r["where"] = "bag"
        elif not into_bag:
            r["where"] = "home"
        self.save()
        return self.view()

    @staticmethod
    def catalog_name(iid):
        return CATALOG.get(iid, {}).get("name", iid)

    def use_kind(self, kind, n=1):
        """その種類の品を n 回分使う (足りなければ有るだけ). 使えたら品物の id, 無ければ None."""
        iid = self.has_kind(kind)
        if iid:
            self.add(iid, -min(int(n), self.count(iid)))
        return iid

    def use_time(self, kind, h):
        """時間で減る品 (洗剤: 1 回分 = CHORE_MIN 分) を h 時間ぶん使う. 足りた割合 0〜1 を返す (無ければ 0, 途中で切れたら半端).
        回分に満たない端数は, その割合のくじで 1 回分にする (平均すれば時間どおり)."""
        iid = self.has_kind(kind)
        if not iid:
            return 0.0
        x = max(0.0, float(h)) * 60.0 / CHORE_MIN
        need = int(x) + (1 if random.random() < x - int(x) else 0)
        if need <= 0:
            return 1.0
        have = self.count(iid)
        took = min(need, have)
        self.add(iid, -took)
        return took / float(need)

    def adult_ng(self, iid):
        """NSFW モード (A90) がオフなら, 避妊具などは買うものリスト・常備に入れられない."""
        if iid in ADULT and not self.app.intimacy.on():
            raise KeyError("品物が見つかりません: %s" % iid)

    def set_list(self, iid, qty):
        if iid not in CATALOG:
            raise KeyError("品物が見つかりません: %s" % iid)
        self.adult_ng(iid)
        sl = self.ps()["shop_list"]
        if int(qty) > 0:
            sl[iid] = min(99, int(qty))
        else:
            sl.pop(iid, None)
            self.ps().get("shop_when", {}).pop(iid, None)
        self.save()
        return self.view()

    def set_when(self, iid, when):
        """買うものリストの品の「いつ買う」(A112): any いつでも / cheap 安ければ (特売・見切りのときだけ買う). リストにある品だけ."""
        if when not in SHOP_WHEN:
            raise ValueError("いつ買うかが分かりません: %s" % when)
        ps = self.ps()
        if iid not in ps["shop_list"]:
            raise ValueError("買うものリストに無い品です")
        w = ps.setdefault("shop_when", {})
        if when == "cheap":
            w[iid] = "cheap"
        else:
            w.pop(iid, None)
        self.save()
        return self.view()

    def set_stock(self, iid, qty):
        """常備数を決める (0 で解除). 決めた時点で足りなければ, 買うものリストに入れる."""
        if iid not in CATALOG:
            raise KeyError("品物が見つかりません: %s" % iid)
        self.adult_ng(iid)
        st = self.ps()["stock"]
        if int(qty) > 0:
            st[iid] = min(99, int(qty))
            self.restock(iid)
        else:
            st.pop(iid, None)
        self.save()
        return self.view()

    def restock(self, iid):
        """常備数を下回っていれば, 足りない分 (買う単位で) を買うものリストに. 入れた数を返す (足りていれば 0)."""
        ps = self.ps()
        want = int(ps["stock"].get(iid, 0))
        lack = want - self.total(iid)
        if lack <= 0:
            return 0
        per = int(CATALOG[iid].get("servings", 1))
        need = -(-lack // per)
        if iid in PERISH and need > 1 and random.random() < 0.8 * self.app.life.skill_soft("budget"):
            need = 1               # 傷む食材: やりくりがうまいほど, 一度に買いすぎない (常備数に届かなくても, 使って減ればまた戻る)
        if ps["shop_list"].get(iid, 0) >= need:
            return 0
        ps["shop_list"][iid] = min(99, need)
        trace = getattr(self.app, "trace", None)
        if trace:
            trace.add("items", "常備数を下回ったので買うものリストへ", item=iid, stock=want, have=self.total(iid), list=need)
        return need

    # ------------------------------------------------------------------ 買い物
    def shop(self, place, hours=1.0, t=None):
        """行き先 place での買い物. 買うものリストの品がここで売っていれば買う (品切れ・値段の上下・お金しだい).
        リスト以外の衝動買いも少し. 買ったもの [{id, name, price}] と, 買えなかった理由 [str] を返す."""
        ps = self.ps()
        bought, missed = [], []
        strict = self.app.life.in_debt()
        thrift = self.app.life.skill_soft("budget")          # やりくりがうまいほど, 少し安く買え, 衝動買いが減る (確定ではない)
        keep, why = self.app.life.reserve(t or time.time())  # 先の支払い (家賃など) の分は残す. 気づくか・どこまで見越すかはやりくりしだい
        held = []
        when = ps.setdefault("shop_when", {})                 # 「安ければ」の品 (A112. 無ければ いつでも)
        order = sorted([kv for kv in ps["shop_list"].items() if kv[0] not in ADULT or self.app.intimacy.on()], key=lambda kv: (not (CATALOG.get(kv[0]) or {}).get("essential"), (CATALOG.get(kv[0]) or {}).get("price", 0)))
        for iid, want in order:
            it = CATALOG.get(iid)
            if not it or not sold_at(it, place):
                continue
            if strict and not it["essential"]:
                missed.append("借金があるので、%sは見送った" % it["name"])
                continue
            if it["kind"] in ("vehicle", "appliance"):     # 乗り物・家電: 一台だけ. 車は免許が要る
                if self.count(iid) > 0:
                    missed.append("%sはもう持っている" % it["name"])
                    ps["shop_list"].pop(iid, None)
                    when.pop(iid, None)
                    continue
                if iid == "car" and not self.app.quals.has("drive"):
                    missed.append("免許がないので、%sは買えなかった" % it["name"])
                    continue
                want = 1
            out_now = self.sold_out(place, iid, t)            # 品切れ: 品ごとに一度だけ (個数ぶんは引かない). その日は覚えておく
            sh = self.shelf(place, iid, t)                    # その日の棚: 店の倍率・その日の揺れ・特売 / 見切りの値引き (A112)
            if when.get(iid) == "cheap" and not out_now and not sh["state"]:
                missed.append("%sは安くなっていなかったので見送った" % it["name"])      # リストには残す (安い日に)
                continue
            for _ in range(int(want)):
                if out_now:
                    alt = self._substitute(it, place, t) if random.random() < 0.15 + 0.45 * thrift and it["kind"] != "appliance" and when.get(iid) != "cheap" else None
                    if alt and ps["money"] >= alt["price"]:          # 品切れ: 代わりの品を選ぶ (同じ使い道のもの)
                        ps["money"] -= alt["price"]
                        self.app.life.ledger(t, -alt["price"], "food" if alt["kind"] in FOOD_KINDS else "shopping", alt["name"])
                        self.add(alt["id"], alt.get("servings", 1))
                        bought.append({"id": alt["id"], "name": alt["name"], "icon": alt["icon"], "price": alt["price"], "instead": it["name"],
                                       "shelf": alt.get("shelf") or "", "off": alt.get("off") or 0})
                        missed.append("%sは品切れだったので、代わりに%sを買った" % (it["name"], alt["name"]))
                    else:
                        missed.append("%sは品切れだった" % it["name"])
                    break
                price = int(round(it["price"] * sh["rate"] * (1.0 - 0.05 * thrift) / 10.0)) * 10      # やりくりがうまいほど少し安く
                if ps["money"] < price:
                    missed.append("%sはお金が足りなくて買えなかった" % it["name"])
                    break
                if keep and not it["essential"] and ps["money"] - price < keep:
                    held.append(it["name"])             # リストには残す (次に余裕があるときに)
                    break
                ps["money"] -= price
                self.app.life.ledger(t, -price, "food" if it["kind"] in FOOD_KINDS else "medical" if it["kind"] == "medicine"
                                     else "transport" if it["kind"] == "vehicle" else "shopping", it["name"])
                self.add(iid, it.get("servings", 1))
                if it["kind"] == "vehicle":       # 買った店に置いてある (乗って帰る)
                    self.app.geo.rec().setdefault("veh", {})[iid] = place
                    self.app.geo.save()
                bought.append({"id": iid, "name": it["name"], "icon": it["icon"], "price": price, "shelf": sh["state"], "off": sh["off"]})
                ps["shop_list"][iid] = ps["shop_list"].get(iid, 0) - 1
                if ps["shop_list"][iid] <= 0 or it["kind"] in ("vehicle", "appliance"):     # 一台だけの品は, 買えばリストから外す
                    ps["shop_list"].pop(iid, None)
                    when.pop(iid, None)
        if held:
            missed.append("%sが近いので、%sは見送った" % (why, "・".join(held)) if why == "家賃" else
                          "この先の生活費を考えて、%sは見送った" % "・".join(held))
        # 衝動買い: 安いものをたまに (長くいるほど)
        cheap = [i for i in CATALOG.values() if sold_at(i, place) and i["price"] <= 1500 and i["id"] not in ADULT]
        if cheap and not strict and random.random() < min(0.35, 0.12 * max(0.5, hours)) * (1.0 - 0.5 * thrift):
            deals = [i for i in cheap if self.shelf(place, i["id"], t)["state"]]
            it = random.choice(deals if deals and random.random() < 0.5 else cheap)        # 特売・見切りの品に目が行きやすい
            sh = self.shelf(place, it["id"], t)
            price = int(round(it["price"] * sh["rate"] / 10.0)) * 10
            if ps["money"] >= price + max(3000, keep):
                ps["money"] -= price
                self.app.life.ledger(t, -price, "food" if it["kind"] in FOOD_KINDS else "medical" if it["kind"] == "medicine" else "shopping", it["name"])
                self.add(it["id"], it.get("servings", 1))
                bought.append({"id": it["id"], "name": it["name"], "icon": it["icon"], "price": price, "impulse": True, "shelf": sh["state"], "off": sh["off"]})
        self.save()
        if bought or missed:
            self.app.life.train("budget", 0.3)                # 買い物をするたびに, 少しずつ
        if any(b["id"] == "clothes" for b in bought):
            self.app.life.train("groom", 0.8)                 # 服を選ぶ
        return bought, missed

    # ------------------------------------------------------------------ 店の棚 (A112・S136)
    # 特売・お勤め品 (見切り)・その日の値段. 「ワールド・店・日・品」で種を決めたくじなので, セーブに残さなくても同じ日・同じ店は
    # 同じ値段・同じ特売になる (チラシで前もって見える特売と, 店で見た棚が食い違わない). 品切れは sold_out (その日の記録) のまま.
    def _day(self, t=None):
        return datetime.fromtimestamp(t or time.time()).strftime("%Y-%m-%d")

    def sale_ids(self, place, t=None):
        """その店のその日の特売の品 (チラシに載る). 店ごとの数 (places.shelf_rule の sale) を, その店で売っている品から選ぶ.
        曜日の癖: 店ごとに曜日ごとの「安くする分類」(野菜・肉・魚・お菓子・日用品 …) があり, その分類の品が選ばれやすい (確定ではない)."""
        day = self._day(t)
        key = (store.WORLD, place, day)
        cache = self.__dict__.setdefault("_sale_cache", {})
        if key in cache:
            return cache[key]
        rule = places_mod.shelf_rule(place, store.WORLD)
        out = []
        if rule.get("sale"):
            cands = [c for c in CATALOG.values() if sold_at(c, place) and c["id"] not in ADULT and c["kind"] in SALE_KINDS]
            cats = sorted({sale_cat(c) for c in cands})
            if cands:
                wd = datetime.strptime(day, "%Y-%m-%d").weekday()
                fav = cats[int(rule["seed"] * 7919 + wd * 3) % len(cats)]          # その曜日に安くする分類 (店ごとに違う)
                rnd = random.Random("sale|%s|%s|%s" % (store.WORLD, place, day))
                pool = [(c["id"], 4.0 if sale_cat(c) == fav else 1.0) for c in cands]
                for _ in range(min(int(rule["sale"]), len(pool))):
                    x = rnd.uniform(0, sum(w for _, w in pool))
                    for j, (iid, w) in enumerate(pool):
                        x -= w
                        if x <= 0:
                            break
                    out.append(pool.pop(j)[0])
        if len(cache) > 400:
            cache.clear()
        cache[key] = out
        return out

    def shelf(self, place, iid, t=None):
        """その店のその品のいまの棚 {state: "" | "sale" (特売) | "mark" (見切りのシール), off: 値引き (0〜0.5), rate: 値段の倍率}.
        rate = 店の倍率 × その日の揺れ (±8%. 一個ごとではなく, その日に一度) × (1 − 値引き).
        見切り: 日持ちしない品 (MARKDOWN) だけ, 店の見切りの時刻を過ぎてから. 遅いほど深く (2 割 → 店のいちばん深い値引き),
        シールの付いた分は売れていくので, 遅いほど残っていない (そのときはふつうの値段の品を買う)."""
        t = t or time.time()
        day = self._day(t)
        rnd = random.Random("shelf|%s|%s|%s|%s" % (store.WORLD, place, day, iid))
        rate = places_mod.price_rate(place) * rnd.uniform(0.92, 1.08)
        left = rnd.random()
        state, off = "", 0.0
        if iid in self.sale_ids(place, t):
            state, off = "sale", rnd.choice((0.2, 0.2, 0.25, 0.3))
        sale_off = off                       # チラシに載っている値引き (見切りのシールが深くても, チラシはこちら)
        rule = places_mod.shelf_rule(place, store.WORLD)
        if rule.get("mark") is not None and iid in MARKDOWN:
            dt = datetime.fromtimestamp(t)
            late = dt.hour + dt.minute / 60.0 - float(rule["mark"])
            if late >= 0 and left > min(0.9, 0.3 + 0.25 * late):            # シールの付いた分が, まだ残っている
                deep = float(rule.get("deep", 0.3))
                o = round((0.2 + (deep - 0.2) * min(1.0, late / 2.5)) * 10) / 10.0
                if o > off:
                    state, off = "mark", o
        return {"state": state, "off": off, "rate": rate * (1.0 - off), "sale_off": sale_off}

    def shop_here(self, t=None):
        """いまいる店・向かっている店で買える物 (A107・S131): {place, label, moving, ids, deals: {id: [state, off]}}. 店でなければ None.
        外出中 (一人・誰かとのお出かけ) はいる店, 移動中はその行き先 (家へ帰る途中は無し). 2 店目 (supermarket:2・くじの店) も支店ごとに.
        印: 特売はチラシで分かるので向かっている間も. 見切りのシールは, その店にいて棚を見ているときだけ (見えないはずのものは見せない)."""
        try:
            od = self.app.activity.outdoor(t)
        except Exception:  # noqa: BLE001 - 起動の途中などで居場所が分からなければ, 絞り込みは出さない
            return None
        if not od:
            return None
        moving = bool(od.get("moving"))
        pl = od.get("dest") if moving else od.get("place")
        if not moving and od.get("kind") == "out":
            pl = self.app.presence.rec().get("place") or pl          # PLACES に無い支店の id もそのまま (activity は町に丸める)
        if not pl or places_mod.is_home(pl):
            return None
        adult = self.app.intimacy.on()
        ids = [i for i, c in CATALOG.items() if sold_at(c, pl) and (i not in ADULT or adult)]
        if not ids:
            return None
        deals = {i: ["sale", self.shelf(pl, i, t)["sale_off"]] for i in self.sale_ids(pl, t) if i in ids}
        if not moving:
            for i in ids:
                sh = self.shelf(pl, i, t)
                if sh["state"] == "mark":
                    deals[i] = ["mark", sh["off"]]
        return {"place": pl, "label": self.app.places.label(pl), "moving": moving, "ids": ids, "deals": deals}

    def flyers(self, t=None):
        """いまのワールドの店ぜんぶの今日のチラシ {店: [品]} (特売をする店だけ)."""
        out = {}
        for pid in list(places_mod.PLACES) + list(places_mod.BRANCHES):
            if places_mod.shelf_rule(pid, store.WORLD).get("sale"):
                f = self.flyer(pid, t)
                if f:
                    out[pid] = f
        return out

    def flyer(self, place, t=None):
        """その店の今日のチラシ (特売の品 [{id, name, icon, off}]). 特売は前もって分かってよい (見切り・品切れは店で見てから)."""
        out = []
        for iid in self.sale_ids(place, t):
            c = CATALOG.get(iid)
            if c and (iid not in ADULT or self.app.intimacy.on()):
                out.append({"id": iid, "name": c["name"], "icon": c["icon"], "off": self.shelf(place, iid, t)["sale_off"]})
        return out

    def sold_out(self, place, iid, t=None):
        """その店でその品が品切れか. 店の欠品しやすさ (places.short_rate. 仕入れの絞り方は店のやり方) で, その日の最初に見たとき一度だけ決め,
        切れていたらその日のうちは覚えておく (買い足し・出直しで棚に戻らない). 日が変われば入荷する."""
        ps = self.ps()
        day = datetime.fromtimestamp(t or time.time()).strftime("%Y-%m-%d")
        so = ps.get("sold_out") or {}
        if so.get("day") != day:
            so = ps["sold_out"] = {"day": day, "out": []}
        key = "%s|%s" % (place, iid)
        if key in so["out"]:
            return True
        if random.random() < places_mod.short_rate(place) * (1.6 if iid in self.sale_ids(place, t) else 1.0):     # 特売の品は売れる
            so["out"].append(key)
            return True
        return False

    def _substitute(self, it, place, t=None):
        """品切れの品の代わり: 同じ種類 (食材なら同じ分類: 野菜なら別の野菜) で, この店に売っている別の品 (その日に切れていないもの).
        やりくりがうまいほど, 特売・見切りの品を先に見やすい (確定ではなく寄せるだけ). 値段はその日の棚のもの."""
        cands = [c for c in CATALOG.values() if c["id"] != it["id"] and sold_at(c, place)
                 and ((it.get("fcat") and c.get("fcat") == it.get("fcat")) or (not it.get("fcat") and c["kind"] == it["kind"] and c["kind"] != "goods"))]
        if cands and random.random() < 0.3 + 0.5 * self.app.life.skill_soft("budget"):
            cands.sort(key=lambda c: not self.shelf(place, c["id"], t)["state"])
        for c in cands:
            if not self.sold_out(place, c["id"], t):
                sh = self.shelf(place, c["id"], t)
                return dict(c, price=int(round(c["price"] * sh["rate"] / 10.0)) * 10, shelf=sh["state"], off=sh["off"])
        return None

    @staticmethod
    def describe(bought, missed):
        parts = []
        if bought:
            parts.append("買ったもの: " + "、".join("%s%s%s（%s円）" % (
                b["name"], "・衝動買い" if b.get("impulse") else "",
                "・特売" if b.get("shelf") == "sale" else "・%sのシール" % off_word(b.get("off") or 0) if b.get("shelf") == "mark" else "",
                format(b["price"], ",")) for b in bought))
        parts += missed
        return "。".join(parts)

    # ------------------------------------------------------------------ 好み
    def likes(self, char):
        """キャラクターの好き・苦手 (定義に無ければ性格プリセットの既定)."""
        dl, dd = PERSONA_LIKES.get(char.get("persona_id") or "", ([], []))
        return (char.get("likes") if char.get("likes") is not None else dl,
                char.get("dislikes") if char.get("dislikes") is not None else dd)

    def feel(self, char, iid):
        lk, dk = self.likes(char)
        tags = CATALOG[iid]["tags"]
        return {"liked": any(t in lk for t in tags), "disliked": any(t in dk for t in tags)}

    def view(self):
        ps = self.ps()
        adult = self.app.intimacy.on()          # NSFW モード (A90) がオフなら, 避妊具などは出さない
        home = self.home()
        vis = self.visible()
        r = ps.get("reading")
        return {"items": [dict(CATALOG[i], count=n, home=int(ps["items"].get(i, 0)), bag=int(ps["bag"].get(i, 0)),
                               bought=int(ps["bag_bought"].get(i, 0)), free=self.free(i),
                               fits=self.bag_load() + size(i) * min(unit(i), int(ps["items"].get(i, 0)) or 1) <= BAG_CAP + 1e-6,
                               word=self.food_word(i, ps) if i in PERISH else self.appl_word(i) if i in APPL_LIFE else "",
                               giftable=CATALOG[i]["giftable"] and n >= unit(i),       # 回分の品は 1 つ丸ごと (開けかけは渡せない)
                               drop=i in PERISH and home and bool(ps["lots"].get("items", {}).get(i)))
                          for i, n in sorted(vis.items()) if i in CATALOG and n > 0 and (i not in ADULT or adult)],
                "at_home": home,
                "bag_load": round(self.bag_load(), 2), "bag_cap": BAG_CAP,     # カバンの埋まり具合 (画面では数字にせず言葉と帯で. S130)
                "away_home": [dict(CATALOG[i], count=n) for i, n in sorted(ps["items"].items())
                              if not home and i in CATALOG and n > 0 and not self.free(i) and (i not in ADULT or adult)],     # 外にいるあいだ, 家に置いてある物
                "reading": {"title": r.get("title"), "where": r.get("where", "bag"),
                            "fits": self.bag_load() + READING_SIZE <= BAG_CAP} if r else None,
                "shop_list": [dict(CATALOG[i], want=n, when=(ps.get("shop_when") or {}).get(i, "any"))
                              for i, n in sorted(ps["shop_list"].items()) if i in CATALOG and (i not in ADULT or adult)],
                "flyers": self.flyers(),          # 今日のチラシ (特売をする店ごと. 地図の店に出す)
                "shop_here": self.shop_here(),    # いる店・向かっている店で買える物 (買うものリストの絞り込み. S131)
                "stock": {i: n for i, n in ps["stock"].items() if i in CATALOG and (i not in ADULT or adult)},
                "owned": self.owned(ps),
                "free_kinds": list(FREE_KINDS),
                "in_debt": self.app.life.in_debt()}

    @staticmethod
    def catalog(adult=False):
        """品の一覧. adult: NSFW モード (A90) がオンのときだけ, 避妊具などを入れる."""
        return {"items": [c for c in CATALOG.values() if adult or c["id"] not in ADULT], "tags": TAG_LABEL, "fcats": FCAT_LABEL}
