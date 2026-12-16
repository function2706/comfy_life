"""あなたの体: お腹 (満腹度) と栄養 (主食・たんぱく質・野菜). 食べ方は 自炊・外食・買って食べる (と, 買ってきたものを家で).

- お腹 (satiety 0〜100): 起きている間は 1 時間に 9 ほど, 寝ている間は 3 ほど減る (ふつうの 1 食で 5〜7 時間ほどもつ). 1 日 3 食ほど食べないと空腹になる.
  空腹のほど (HUNGER_MULT) で, 体力の戻り・仕事・研鑽の効きが段々落ち, 空腹が続いた日は体調を崩しやすい.
  空腹のあいだは体力が戻りにくい (life.tick_world).
- 栄養 (nutri: staple 主食 / protein たんぱく質 / veg 野菜. 各 0〜100): 数日分の蓄え. 1 日に 36 ほど減り, 食べたものの中身で戻る.
  一つだけ多く食べても, ほかの不足は埋まらない (偏り). 細かい栄養素までは見ない.
- 自炊 (cook): 持ち物の食材 (items の FOODS: 品ごと. 1 個 = 何回分か) を, 献立 (DISHES) の枠ぶん 1 回分ずつ使う.
  枠は核 (代わりがきかない)・主役 (役割で代えがきく)・脇 (省ける) の 3 種 (S114). 核と主役がなければ作れない. 家でだけ. 栄養は使った食材の nut から.
  どの献立も, 食材があれば作れる (作り方はスマホで調べられる. 知らないから作れない, はない). 出来ばえ (栄養とお腹の入り方・
  焦がす・味がいまいち) は, 腕前 (料理スキル) と献立の難しさの差で決まる. 何度か作った献立は作り慣れて (レパートリー),
  失敗しにくく出来も安定する. 初めての献立は調べながらなので, 慣れたものより崩れやすい (レシピ本があると少しまし).
- 外食 (out): 行き先の表の食べに行く店 (定食屋・ラーメン屋・ファストフード・レストラン・ファミレス. 営業時間つき) とカフェ.
  お腹は満たされるが, 栄養と値段は店とメニューしだい.
- 買って食べる (buy): コンビニ・スーパー・駅前で, お弁当・おにぎり・サラダなど. 手軽だが栄養は偏りがち.
- 持ち物の食べもの (item): 買ってきたお弁当・カップ麺などを家で.
あなたにしか見えない体の様子は, 自覚できる言葉でだけ出す (「お腹がすいた」「野菜が足りていない気がする」).

体調 (health.level 0〜3): 0 = ふつう / 1 = 軽い不調 (少しだるい) / 2 = 風邪 (熱っぽい) / 3 = 寝込むほど (病院へ行ったほうが良さそう).
- 崩れやすさ: 日付が変わるたびに, その日の過ごし方から決まる. 栄養の偏り・寝不足・働きすぎ (ここ 3 日の勤務)・空腹の時間・
  体力の消耗・雨や雪の中の外出・冬. 重なるほど崩しやすい (補正はしない. 何もなくても, ごくまれに崩す).
- 治り方: 軽ければ, 休めば (よく寝る・休む) 自然に治る. 薬 (持ち物の風邪薬. ドラッグストア・コンビニ) を飲むと治りやすい
  (寝込むほどだと効きにくい). 寝込むほどなら病院 (行き先. 営業時間・お金がかかる) で診てもらうと, 軽いところまで戻る.
  無理をすれば (働きすぎ・寝不足・偏った食事のまま) こじらせることもある.
- 体調が悪い間: 体力が戻りにくい・仕事の給料が下がる・スキルが伸びにくい. 寝込んでいると仕事に行けない.
  行動パターンの仕事も, 休む・早退することがある.

運動 (exercise 0〜100): 数日分の「体を動かした量」. 1 日に EXERCISE_PER_DAY ずつ減り, 体を動かすと増える
(ぶらぶら歩く外出・ジョギング (一人の行動. 公園・河川敷・街で)・誰かとのお出かけ・家事・店を見て回る. 仕事は少しだけ).
足りない日が続くと (運動不足), 体力の上限が下がり, 体力が戻りにくく, 体調を崩しやすい. 自覚できる言葉でだけ出す (「体がなまっている気がする」).
よく動いた日 (その日に動いた量 today.moved が FIT_MOVE 以上. 蓄えは既定の暮らしでも高止まりするので, 日ごとの量で見る) が続くと (fit_days. A63), 体力の上限が 1 日 1 ずつ上がり (最大 +FIT_CAP),
体調を崩しにくくなる. やめれば 1 日 2 ずつ戻る (続けている間だけの得). 通勤・買い物のふだんの日ではまず届かない.

清潔さ (clean 0〜100. S67 = A62): 起きている間は 1 時間に CLEAN_PER_H, 寝ている間は CLEAN_PER_H_SLEEP 減る. 体を動かした分
(move_rate × CLEAN_MOVE)・暑い外 (1 時間に CLEAN_HOT. 屋内の行き先は 3 割) でも減る. お風呂 (一人の時間の「お風呂に入る」.
閉じていた間は寝る前に) で戻る. 寝込むほど (体調 3)・体力が BATH_STAMINA 未満だと入れない. 自覚できる言葉でだけ出す
(「汗くさい気がする」. いつも出す: 50 以上は「汗は特に気にならない」「さっぱりしている」). そばにいる相手が気づくかは core/clean.py.
"""
import random
import time
from datetime import datetime

from . import season as season_mod

from .places import kind_of as _kind_of, price_rate as _price_rate, with_branches as _with_branches, on_apply as _on_apply

NUTRI = ("staple", "protein", "veg")
NUTRI_LABEL = {"staple": "主食", "protein": "たんぱく質", "veg": "野菜"}
SATIETY_PER_H = 9.0          # 起きている間 (以前は 4: 1 食で一日もってしまい, 食事のうまみが小さかった)
SATIETY_PER_H_SLEEP = 3.0    # 寝ている間
HUNGRY_AT = 20               # これより下が続いた時間を「空腹だった」と数える (体調の判定)
# 空腹のほどによる効きの落ち方: (お腹がこれ未満なら, 倍率) を上から. 体力の戻り / 仕事 / 研鑽
HUNGER_MULT = {"stamina": ((8, 0.4), (20, 0.6), (35, 0.85)), "work": ((10, 0.75), (25, 0.88)), "train": ((10, 0.7), (25, 0.85))}
NUTRI_PER_DAY = 24.0         # 栄養の蓄えの減り (1 日あたり. 4 日ほどで尽きる)
NUTRI_GAIN = 1.3             # 食べたものの栄養 (表の値) の入り方. そろった食事 2〜3 回で, その日の減りを埋められるくらい

# 自炊の献立 (S71): (id, 名前, 要る食材の枠, 難しさ (料理スキルの目安. 足りなくても作れるが, 崩れやすい), 系統,
#   一人ぶんを作るのにかかるふだんの分 (S74. ご飯は炊いてある扱い. 腕前・作り慣れで短く, 二人ぶんは少しのびる: cook_minutes))
# 枠は核・主役・脇 (下の _core / _main / _side). 調味料は家にある扱い.
# 栄養は使った食材の nut から (_nut_of). 系統は好物の系統にも使う (A66).
MEAT = ("pork", "chicken", "beef")
FISH = ("salmon", "saba")
# 枠 (S114 = A102): (種, 本来の食材 (id か候補のタプル), 役割)。核 = 代わりがきかない (無ければ作れない)。
# 主役 = 役割 (items.ROLES) の合い具合で代えがきくが、無しにはできない。脇 = 省ける (省く・代えるほど出来ばえが落ちる)。
# 本来の食材は、名前の書き添え (「牛丼（豚肉で）」) と、足りないときに買うものの目安に使う。
def _core(i):
    return ("core", i, None)


def _main(want, role):
    return ("main", want, role)


def _side(want, role):
    return ("side", want, role)


DISHES = [
    ("rice", "ご飯だけ", (_core("rice"),), 0, "easy", 3),
    ("tkg", "卵かけご飯", (_core("rice"), _main("eggs", "卵")), 0, "easy", 3),
    ("natto_rice", "納豆ご飯", (_core("rice"), _main("natto", "納豆")), 0, "easy", 3),
    ("toast", "トースト", (_core("bread"),), 0, "easy", 5),
    ("toast_egg", "トーストと目玉焼き", (_core("bread"), _main("eggs", "卵")), 3, "easy", 10),
    ("miso", "ご飯と味噌汁", (_core("rice"), _main(("negi", "daikon", "spinach", "mushroom", "onion", "cabbage"), "汁の具")), 5, "wa", 15),
    ("boiled", "ゆで野菜と目玉焼き", (_main("eggs", "卵"), _side(("spinach", "cabbage", "carrot", "moyashi", "potato"), "葉野菜")), 5, "easy", 15),
    ("sandwich", "サンドイッチ", (_core("bread"), _main(("eggs", "tuna_can"), "具"), _side(("tomato", "cabbage"), "生野菜")), 10, "yo", 15),
    ("kake_udon", "かけうどん", (_core("udon"), _side("negi", "香味")), 5, "men", 10),
    ("zaru_soba", "ざるそば", (_core("soba"), _side("negi", "香味")), 5, "men", 10),
    ("niku_udon", "肉うどん", (_core("udon"), _main(("beef", "pork"), "肉"), _side("negi", "香味")), 15, "men", 15),
    ("tuna_pasta", "ツナとトマトのパスタ", (_core("pasta"), _main("tuna_can", "ツナ"), _side("tomato", "トマト")), 10, "men", 20),
    ("yakisoba", "焼きそば", (_core("chukamen"), _main("pork", "肉"), _side(("cabbage", "moyashi"), "炒め野菜")), 15, "men", 15),
    ("napolitan", "ナポリタン", (_core("pasta"), _main("onion", "甘い野菜"), _side(("tomato", "mushroom"), "彩り野菜")), 15, "men", 20),
    ("meat_pasta", "ミートソースのパスタ", (_core("pasta"), _main("mince", "挽肉"), _side("onion", "甘い野菜"), _side("tomato", "トマト")), 25, "men", 35),
    ("stirfry", "野菜炒めとご飯", (_core("rice"), _main(("pork", "chicken", "mince"), "肉"),
     _side(("cabbage", "moyashi"), "炒め野菜"), _side(("carrot", "onion", "mushroom"), "甘い野菜")), 15, "chu", 20),
    ("chahan", "チャーハン", (_core("rice"), _main("eggs", "卵"), _side(("negi", "onion"), "香味")), 15, "chu", 15),
    ("hoikoro", "回鍋肉とご飯", (_core("rice"), _main("pork", "肉"), _side("cabbage", "炒め野菜")), 25, "chu", 20),
    ("mapo", "麻婆豆腐とご飯", (_core("rice"), _main("tofu", "豆腐"), _side("mince", "挽肉"), _side("negi", "香味")), 30, "chu", 25),
    ("gyudon", "牛丼", (_core("rice"), _main("beef", "肉"), _side("onion", "甘い野菜")), 15, "wa", 20),
    ("oyakodon", "親子丼", (_core("rice"), _main("chicken", "肉"), _side("eggs", "卵"), _side(("onion", "negi"), "香味")), 20, "wa", 20),
    ("shogayaki", "豚の生姜焼きとご飯", (_core("rice"), _main("pork", "肉"), _side(("cabbage", "onion"), "炒め野菜")), 20, "wa", 20),
    ("tonjiru", "豚汁とご飯", (_core("rice"), _main("pork", "肉"), _side("daikon", "根菜"), _side("carrot", "根菜"),
     _side(("negi", "potato"), "汁の具")), 25, "wa", 35),
    ("nikujaga", "肉じゃがとご飯", (_core("rice"), _main("potato", "芋"), _side("onion", "甘い野菜"), _side("carrot", "根菜"),
     _side(("pork", "beef"), "肉")), 30, "wa", 45),
    ("karaage", "唐揚げとご飯", (_core("rice"), _main("chicken", "肉"), _side("cabbage", "葉野菜")), 35, "wa", 40),
    ("saba_miso", "さばの味噌煮とご飯", (_core("rice"), _main("saba", "魚"), _side("negi", "香味")), 35, "wa", 30),
    ("teishoku", "焼き魚の定食", (_core("rice"), _main(FISH, "魚"), _side(("daikon", "spinach", "cabbage"), "付け合わせ野菜")), 40, "wa", 25),
    ("nabe", "具だくさんの鍋とご飯", (_core("rice"), _main(("chicken", "pork", "salmon"), "鍋の主材"),
     _side(("cabbage", "daikon"), "汁の具"), _side(("negi", "mushroom"), "汁の具"), _side("tofu", "豆腐")), 55, "wa", 30),
    ("omurice", "オムライス", (_core("rice"), _main("eggs", "卵"), _side("onion", "甘い野菜"), _side(("chicken", "mince"), "肉")), 30, "yo", 30),
    ("curry", "カレーライス", (_core("rice"), _main(MEAT, "肉"), _side("potato", "芋"), _side("carrot", "根菜"),
     _side("onion", "甘い野菜")), 25, "yo", 60),
    ("hamburg", "ハンバーグとご飯", (_core("rice"), _main("mince", "挽肉"), _side("onion", "甘い野菜"), _side("eggs", "卵")), 35, "yo", 45),
    ("potofu", "ポトフとパン", (_core("bread"), _main(("chicken", "pork"), "肉"), _side("potato", "芋"), _side("carrot", "根菜"),
     _side(("cabbage", "onion"), "汁の具")), 30, "yo", 50),
]
SLOT_KIND_LABEL = {"core": "核", "main": "主役", "side": "脇"}
FIT_MIN = 0.4          # 役割の合い具合がこれ未満の食材は、その枠には使わない (代えにならない)
GENRE_LABEL = {"easy": "かんたん", "wa": "和食", "yo": "洋食", "chu": "中華", "men": "麺"}
# 栄養の入り方: 使った食材の栄養ごとの数 → 何回分か (同じ栄養の食材を重ねても頭打ち. 主食 1・たんぱく質 1.5・野菜 2 まで)
NUT_CAP = {"staple": 1.0, "protein": 1.5, "veg": 2.0}


def _nut_of(ids):
    """使った食材 (id の並び) → 栄養ごとの回数 {nut: 回数}."""
    from .items import CATALOG
    n = {}
    for i in ids:
        k = CATALOG.get(i, {}).get("nut")
        if k:
            n[k] = n.get(k, 0) + 1
    return {k: min(NUT_CAP[k], 1.0 if k == "staple" else 0.5 + 0.5 * c) for k, c in n.items()}


# 外食・買って食べる: 行き先 → [(id, 名前, 値段, 栄養, お腹)]
MENUS = {
    "teishoku": [("saba", "さばの塩焼き定食", 900, {"staple": 12, "protein": 12, "veg": 9}, 60),
                 ("shoga", "生姜焼き定食", 950, {"staple": 12, "protein": 13, "veg": 6}, 65),
                 ("yasai", "野菜炒め定食", 850, {"staple": 11, "protein": 7, "veg": 13}, 58)],
    "ramen": [("ramen", "ラーメン", 850, {"staple": 14, "protein": 5, "veg": 2}, 65),
              ("tanmen", "野菜たっぷりタンメン", 950, {"staple": 12, "protein": 5, "veg": 9}, 62),
              ("gyoza", "ラーメンと餃子", 1150, {"staple": 15, "protein": 8, "veg": 3}, 75)],
    "fastfood": [("burger", "ハンバーガーのセット", 700, {"staple": 10, "protein": 7, "veg": 1}, 55),
                 ("salad_set", "サラダのセット", 750, {"staple": 7, "protein": 6, "veg": 7}, 45)],
    "restaurant": [("pasta", "パスタ", 1400, {"staple": 12, "protein": 6, "veg": 5}, 55),
                   ("hamburg", "ハンバーグのランチ", 1600, {"staple": 11, "protein": 12, "veg": 7}, 65),
                   ("course", "コース料理", 4500, {"staple": 10, "protein": 13, "veg": 10}, 70)],
    "family": [("doria", "ドリア", 450, {"staple": 11, "protein": 4, "veg": 2}, 50),
               ("hamburg_f", "ハンバーグのセット", 900, {"staple": 11, "protein": 11, "veg": 5}, 62),
               ("salad_f", "サラダとスープ", 500, {"staple": 2, "protein": 4, "veg": 11}, 25)],
    "soba": [("kake", "かけそば", 400, {"staple": 12, "protein": 2, "veg": 1}, 45),
             ("tenpura", "天ぷらそば", 550, {"staple": 12, "protein": 4, "veg": 3}, 55),
             ("kitsune", "きつねうどん", 450, {"staple": 12, "protein": 4, "veg": 1}, 48)],
    "gyudon": [("gyudon", "牛丼", 480, {"staple": 13, "protein": 9, "veg": 1}, 60),
               ("gyudon_set", "牛丼とサラダ・味噌汁のセット", 650, {"staple": 13, "protein": 10, "veg": 6}, 65),
               ("yakizakana", "焼き魚の朝定食", 520, {"staple": 11, "protein": 10, "veg": 4}, 55)],
    "cafe": [("sandwich", "サンドイッチ", 650, {"staple": 8, "protein": 5, "veg": 4}, 35),
             ("cake_set", "ケーキセット", 900, {"staple": 3, "protein": 1, "veg": 0}, 25),
             ("coffee", "コーヒー", 450, {}, 3)],
}
# 店の献立の系統 (相手が好みで選ぶ. GENRE_LABEL) と, 頼んでから出てくるまでのふだんの分 (S75 = A70. core/dine.py)
MENU_INFO = {"saba": ("wa", 12), "shoga": ("wa", 10), "yasai": ("chu", 9), "ramen": ("men", 7), "tanmen": ("men", 8),
             "gyoza": ("men", 10), "burger": ("easy", 4), "salad_set": ("easy", 4), "pasta": ("yo", 12),
             "hamburg": ("yo", 15), "course": ("yo", 20), "doria": ("yo", 9), "hamburg_f": ("yo", 11), "salad_f": ("easy", 5),
             "sandwich": ("yo", 6), "cake_set": ("yo", 5), "coffee": ("easy", 4),
             "kake": ("men", 2), "tenpura": ("men", 3), "kitsune": ("men", 2), "gyudon": ("wa", 2), "gyudon_set": ("wa", 3),
             "yakizakana": ("wa", 4)}
_BUY = [("bento", "お弁当", 550, {"staple": 11, "protein": 7, "veg": 2}, 52),
        ("onigiri", "おにぎりとパン", 380, {"staple": 13, "protein": 1, "veg": 0}, 38),
        ("salad", "サラダ", 350, {"staple": 0, "protein": 2, "veg": 11}, 10),
        ("sandwich_b", "サンドイッチと野菜ジュース", 480, {"staple": 7, "protein": 4, "veg": 6}, 30)]
for _p in ("convenience", "supermarket", "station"):
    MENUS[_p] = _BUY
MENUS["bakery"] = [("sozai_pan", "惣菜パンを 2 つ", 460, {"staple": 10, "protein": 4, "veg": 1}, 38),
                   ("sand_bk", "サンドイッチ", 420, {"staple": 7, "protein": 4, "veg": 4}, 28),
                   ("sweet_pan", "甘いパン", 220, {"staple": 6, "protein": 1, "veg": 0}, 22)]
EAT_OUT_KINDS = ("teishoku", "ramen", "fastfood", "restaurant", "family", "cafe", "soba", "gyudon")
BUY_KINDS = ("convenience", "supermarket", "station", "bakery")
# 店ごと (A10). いまのワールドの店で作り直す (町のくじの店も. places.apply). 同じ list のまま中身を入れ替える
EAT_OUT_PLACES = []
BUY_PLACES = []


@_on_apply
def _shop_lists():
    EAT_OUT_PLACES[:] = _with_branches(EAT_OUT_KINDS)
    BUY_PLACES[:] = _with_branches(BUY_KINDS)
# 持ち物の食べもの (家で食べる): 品物の id → (栄養, お腹)
ITEM_MEALS = {"bento": ({"staple": 11, "protein": 7, "veg": 2}, 52), "cup_noodle": ({"staple": 9, "protein": 1, "veg": 1}, 38)}
FAMILIAR = 3              # 作り慣れる (レパートリーになる) までに作る回数
FAMILIAR_BONUS = 4.0      # 作った回数 1 回ごとに, 腕前に足す分 (作り慣れるまで)
FIRST_PENALTY = 8.0       # 初めて (調べながら) のとき, 腕前から引く分. レシピ本があれば半分
COOK_FIRST = 0.3          # 初めて (調べながら) 作るときに, かかる時間がのびる割合 (S74)
COOK_SKILLED = 0.25       # 腕前 100 で, かかる時間が縮む割合
COOK_TWO = 1.2            # 二人ぶん作るときに, のびる割合
COOK_LAG = 0.08           # 腕前 0 で, 手間取って見込みがのびる割合 (A73)
COOK_SPREAD = (0.18, 0.05)   # 実際の分の散らばり (標準偏差の割合. 腕前 0 / 100. 初めては +0.05)
EAT_MIN = {False: (10, 20), True: (15, 25)}     # 食べるのにかかる分 (一人 / 二人)
BASIC = 5                 # この難しさまでの献立 (ご飯・卵かけご飯・味噌汁など) は, 誰でもはじめから作り慣れている

# 作り置き (S77 = A72): 自炊でまとめて作り (STOCK_MAX 回分まで), その場で 1 回分を食べ, 残りを家に置く (body の stock).
# 日持ちは使った食材の分類 (items.FOODS) の短いほうで決まり, 煮込みは少し長い. 作ったときに乱数で前後し (見えない),
# 見えるのは言葉だけ (言葉はふだんの日持ちで判じる = 「まだ大丈夫そう」でも傷んでいることがある).
# 傷んだものも食べられるが, 箸が進まない (半分ほど) か, お腹を壊す (食材しだい: 魚・肉・卵は重い).
STOCK_MAX = 6
NO_STOCK = {"tkg", "toast", "toast_egg", "kake_udon", "zaru_soba", "niku_udon"}     # 作り置きに向かない (のびる・その場のもの)
KEEP_CAT = {"fish": 1.5, "meat": 2.5, "egg": 2.0, "veg": 3.0, "staple": 3.0}     # 日持ちの日数 (冷蔵. 食材の分類ごと)
GUT_HOURS = (1.5, 8.0)     # 傷んだものを食べてから, お腹を壊すまで (時間. 食中毒の出方に合わせて数時間後)
HARM_CAT = {"fish": 0.5, "meat": 0.4, "egg": 0.4, "veg": 0.15, "staple": 0.15}   # 傷んだものでお腹を壊しやすさ
STEW = {"curry", "nikujaga", "tonjiru", "potofu", "saba_miso", "nabe", "mapo"}     # 煮込み: 日持ちが半日長い
KEEP_SPREAD = (0.7, 1.3)   # 実際の日持ちの前後 (作ったときに決まる)
STOCK_Q = 0.9              # 温め直すと, 作りたてより少し落ちる
BENTO_SIZE = 3             # お弁当にしてカバンに入れたときの大きさ (items.size の中)
NO_FRIDGE = 0.25           # 冷蔵庫が無いと, 作り置きの日持ちはこれだけ (その日のうちくらい)
COLD_Q = 0.85              # 温め直せない (電子レンジもコンロも無い) と, 冷たいまま食べて少し落ちる
# 台所の家電 (items.KITCHEN): お米を使う献立は炊飯器, トーストはオーブントースター, 火を使う献立はガスコンロが要る
NO_FIRE = {"rice", "tkg", "natto_rice", "toast", "sandwich"}


def kitchen_need(did):
    """その献立に要る家電 (id の並び)."""
    d = next(x for x in DISHES if x[0] == did)
    core = next((slot[1] for slot in d[2] if slot[0] == "core"), None)
    need = []
    if core == "rice":
        need.append("rice_cooker")
    if did in ("toast", "toast_egg"):
        need.append("toaster")
    if did not in NO_FIRE:
        need.append("stove")
    return need


EXERCISE_PER_DAY = 30.0      # 運動の蓄えの減り (1 日あたり. 30 分ほど歩けば, その日の分になる)
# 体を動かす量 (1 時間あたり): 何をしているか (在席・一人の時間の中身・行き先) から
MOVE_PER_H = {"jog": 120.0, "walk": 66.0, "outing": 48.0, "shop": 36.0, "see": 40.0, "chores": 24.0, "work": 2.0, "other": 12.0}
EXERCISE_LOW = 20.0          # これを下回る日が続くと運動不足
EXERCISE_FIT = 75.0          # 「よく体を動かしている」の言葉
FIT_MOVE = 150.0             # その日に動いた量がこれ以上の日が続くと, 体が軽い (A63. 既定の暮らしの平日は 50〜110. 45 分走れば届く)
CLEAN_PER_H, CLEAN_PER_H_SLEEP = 1.2, 0.4     # あなたの清潔さの減り (S67)
CLEAN_MOVE = 0.12            # 体を動かした量 1 につき (ジョギング 1 時間で −14)
CLEAN_HOT = 4.0              # 暑い外 (HOT_OUT 以上) 1 時間あたり
BATH_STAMINA = 8.0           # これより体力が無いと, お風呂に入れない
BATH_FULL_H = 0.3            # この時間 (18 分) 入れば, すっかりきれいになる
FIT_CAP = 10                 # 続けて動いた得: 体力の上限の上がり幅 (運動不足の −25 と対)
HEALTH_WORD = {0: "", 1: "少しだるい", 2: "熱っぽい。風邪をひいたみたいだ", 3: "寝込むほどつらい。病院へ行ったほうが良さそうだ"}
HOT_OUT, COLD_OUT = 31.0, 3.0     # これより暑い / 寒い外にいた時間を数える (S38)
HEALTH_MULT = {"stamina": (1.0, 0.85, 0.65, 0.35), "work": (1.0, 0.92, 0.75, 0.5), "train": (1.0, 0.85, 0.6, 0.3)}
MEDICINE = "cold_medicine"


def quality(eff, diff):
    """作った料理の出来ばえ (q 0.5〜1.2 くらい) と失敗: 腕前 eff と献立の難しさ diff の差で. 届かないほど崩れやすい.
    あなたの自炊 (cook_at) も, 相手が作ってくれるご飯 (core/cookby.py) も, この式."""
    short = max(0.0, diff - eff)
    q = max(0.5, 0.75 + max(0.0, eff) / 200.0 * random.uniform(0.8, 1.2) - short / 200.0)
    fail = random.random() < min(0.5, max(0.0, 0.22 - eff / 180.0) + short / 100.0)
    return q, fail


def fill(prof, fail):
    """献立のお腹の満たし方 (使った食材の栄養の数から. 失敗すると少なめ)."""
    return (30 + 10 * sum(prof.values())) * (0.6 if fail else 1.0)


def slot_want(slot):
    """枠の本来の食材 (id の並び)."""
    return slot[1] if isinstance(slot[1], tuple) else (slot[1],)


def slot_fit(slot, iid):
    """食材 iid がその枠にどれくらい合うか (0〜1). 核は本来の食材だけ、本来の食材は 1.0、
    それ以外は役割の合い具合 (items.ROLES). FIT_MIN 未満は代えにならない (0 として扱う)."""
    if iid in slot_want(slot):
        return 1.0
    if slot[0] == "core":
        return 0.0
    from .items import ROLES
    f = float(ROLES.get(iid, {}).get(slot[2], 0.0))
    return min(f, 0.85) if f >= FIT_MIN else 0.0     # 本来の食材でなければ、役割が合っても少し落ちる


def recipes():
    """買うものリストの「料理から」向けの献立表 (A107): boot の catalog に載せる形。
    枠は核・主役・脇で、本来の食材 (want) と、代えになる候補 (candidates: id と合い具合) を持つ。
    画面は候補と手元の数から assign_slots と同じ選び方で、枠ごとの ✓ / ✗ を出す (目安)。
    要る家電は tools (id の並び)。"""
    from .items import CATALOG, ROLES
    out = []
    for did, name, need, diff, genre, mins in DISHES:
        slots = []
        for slot in need:
            want = list(slot_want(slot))
            cands = [{"id": i, "fit": round(slot_fit(slot, i), 3)} for i in ROLES if slot_fit(slot, i) > 0]
            cands.sort(key=lambda x: (-x["fit"], x["id"]))
            names = [CATALOG[i]["name"] for i in want]
            slots.append({"kind": slot[0], "kind_label": SLOT_KIND_LABEL[slot[0]], "role": slot[2],
                          "label": names[0] if len(names) == 1 else "%sのどれか" % "・".join(names),
                          "want": want, "candidates": cands})
        out.append({"id": did, "name": name, "genre": genre, "genre_label": GENRE_LABEL[genre],
                    "slots": slots, "tools": kitchen_need(did)})
    return out


def dish_of(did):
    return next((x for x in DISHES if x[0] == did), None)


def assign_slots(need, have):
    """枠ごとに使う食材を決める: [(id か None, 合い具合)]。同じ品を二つの枠で使えば 2 回分。
    枠の順に貪欲に取ると、脇の本来の食材を前の脇が代役に取ってしまう (野菜炒めの玉ねぎ等) ので、
    全体の割り当てで比べる: 核・主役がそろうこと、主役の合い具合、脇が埋まること、合い具合の合計、
    同じなら残りの多いもの、それも同じなら id の順、の順に良いものを選ぶ (買うものリストの料理からの画面と同じ選び方)。脇は合うものが無ければ None (省く)。"""
    from .items import ROLES
    rel = sorted(i for i in ROLES if have.get(i, 0) > 0 and any(slot_fit(slot, i) > 0 for slot in need))
    pos = {i: j for j, i in enumerate(rel)}
    fits = [[(pos[i], i, slot_fit(slot, i)) for i in rel if slot_fit(slot, i) > 0] for slot in need]
    from functools import lru_cache

    @lru_cache(maxsize=None)
    def best(si, left):
        """si 以降の枠の (比べる値, 割り当て)。left は rel ごとの残り (枠の数で頭打ち)。"""
        if si == len(need):
            return (0, 0.0, 0, 0.0, 0), ()
        slot = need[si]
        score, rest = best(si + 1, left)          # この枠は空ける
        out = (score, (None,) + rest)
        for j, iid, fit in fits[si]:
            if not left[j]:
                continue
            nl = list(left)
            nl[j] -= 1
            score, rest = best(si + 1, tuple(nl))
            cand = ((score[0] + (slot[0] != "side"),
                     score[1] + (fit if slot[0] == "main" else 0.0),
                     score[2] + (slot[0] == "side"),
                     score[3] + (fit if slot[0] != "core" else 0.0),
                     score[4] + min(have.get(iid, 0), 9)), (iid,) + rest)
            if cand[0] > out[0]:
                out = cand
        return out

    _score, picks = best(0, tuple(min(have[i], len(need)) for i in rel))
    return [(pick, slot_fit(slot, pick) if pick else 0.0) for slot, pick in zip(need, picks)]


def assess(did, used):
    """使った食材 (id の並び) から、その献立の出来の係数を見る (S114)。
    {factor (出来ばえに掛ける), fit (合い具合の平均), skipped (省いた脇の数), main (主役に使った id),
     swapped (主役を本来と代えたか)}。used が空 (相手の家の食材など分からない) なら係数は 1。
    枠への当てはめは assign_slots と同じ全体の割り当てで見る (表示と取り出しで係数がずれないように)。"""
    d = dish_of(did)
    if not d or not used:
        return {"factor": 1.0, "fit": 1.0, "skipped": 0, "main": None, "swapped": False}
    have = {}
    for i in used:
        have[i] = have.get(i, 0) + 1
    fits, skipped, main, swapped = [], 0, None, False
    for slot, (pick, fit) in zip(d[2], assign_slots(d[2], have)):
        if not pick:
            if slot[0] == "side":
                skipped += 1
            continue
        if slot[0] != "core":
            fits.append(fit)
        if slot[0] == "main":
            main, swapped = pick, pick not in slot_want(slot)
    fit = sum(fits) / len(fits) if fits else 1.0
    factor = (0.7 + 0.3 * fit) * (1.0 - 0.06 * skipped)
    return {"factor": round(max(0.5, factor), 3), "fit": round(fit, 3), "skipped": skipped,
            "main": main, "swapped": swapped}


def dish_name(did, used=None):
    """献立の名前。主役を本来の食材と代えたら「牛丼（豚肉で）」と書き添える (12/14 の決め)。"""
    d = dish_of(did)
    if not d:
        return did
    a = assess(did, used or [])
    if a["swapped"] and a["main"]:
        from .items import CATALOG
        return "%s（%sで）" % (d[1], CATALOG[a["main"]]["name"])
    return d[1]


def fit_word(fit):
    return "ぴったり" if fit >= 0.95 else "よく合う" if fit >= 0.8 else "代わりになる" if fit >= 0.6 else "少し無理がある"


def _scale(g, k):
    return {x: _scale(v, k) if isinstance(v, dict) else round(float(v) * k, 3) for x, v in g.items()}


def _sum(a, b):
    return {x: _sum(a.get(x, {}), b[x]) if isinstance(b[x], dict) else round(float(a.get(x, 0)) + float(b[x]), 3) for x in b}


def fill_add(fills, t, until, gain, src="meal"):
    """食べた分を, 食べている間 (t〜until) に少しずつお腹に入る記録に足す (あなたも相手も同じ形. digest で入る).
    同じ食事 (src と終わりが同じ) の途中で足した分は, 残りの時間に割って入る. 記録を足したら True (終わりが過ぎていれば False: その場で入れる)."""
    if until <= t + 1:
        return False
    for f in fills:
        if f.get("src") == src and abs(f["until"] - until) < 1:
            f["gain"] = _sum(f["gain"], gain)
            return True
    fills.append({"t": round(t, 1), "until": round(until, 1), "gain": gain, "done": 0.0, "src": src})
    return True


def digest(fills, t, put, src=None, cut=False):
    """少しずつお腹に入る記録のうち, 時刻 t までに食べた分を put(gain, part) で入れ, 入れた分を記録から引く.
    食べ終えたもの (と cut=True で切り上げたもの. src で絞る) は記録から消える."""
    keep = []
    for f in fills:
        mine = src is None or f.get("src") == src
        if mine:
            span = max(1.0, f["until"] - f["t"])
            p = 1.0 if t >= f["until"] - 1 else max(0.0, min(1.0, (t - f["t"]) / span))      # 時刻の丸めで残らないように
            done = float(f.get("done", 0.0))
            if p > done:
                part = (p - done) / max(1e-6, 1.0 - done)          # 残りのうち, いま入る割合
                put(f["gain"], part)
                f["gain"] = _scale(f["gain"], 1.0 - part)
                f["done"] = round(p, 4)
            if p >= 1.0 or cut:
                continue
        keep.append(f)
    fills[:] = keep


def _meal_label(t):
    h = datetime.fromtimestamp(t).hour
    return "朝ご飯" if 4 <= h < 10 else "昼ご飯" if 10 <= h < 15 else "夕ご飯" if 15 <= h < 22 else "夜食"


class Body:
    def __init__(self, app):
        self.app = app
        self.last_lots = []      # take で取り出した食材のまとまり (S83)

    def rec(self):
        ps = self.app.life.player_state()
        b = ps.setdefault("body", {})
        b.setdefault("satiety", 70.0)
        b.setdefault("nutri", {k: 60.0 for k in NUTRI})
        b.setdefault("meals", [])
        b.setdefault("health", {"level": 0, "since": None})
        b.setdefault("today", {})
        b.setdefault("exercise", 50.0)
        b.setdefault("lazy_days", 0)          # 運動が足りない日が続いた日数
        b.setdefault("fit_days", 0)           # よく動いた日が続いた日数 (A63)
        b.setdefault("clean", 80.0)           # あなたの清潔さ (S67. 以前のセーブもふつうの値から)
        b.setdefault("stock", [])             # 作り置き (S77): [{sid, did, t, q, fail, used, base, keep, harm, n (家), bag (カバン)}]
        if "cooked" not in b:                 # 献立ごとに作った回数 (作り慣れ). 以前のセーブは, 食事の記録から数える
            names = {d[1]: d[0] for d in DISHES}
            b["cooked"] = {}
            for m in b["meals"]:
                did = names.get(m.get("label")) if m.get("how") == "cook" else None
                if did:
                    b["cooked"][did] = b["cooked"].get(did, 0) + 1
        return b

    # ------------------------------------------------------------------ 時間の経過 (life.tick_world の 5 分ごと)
    def step(self, t, h, mode):
        b = self.rec()
        m = self.app.presence.rec().get("meal")
        if m and m.get("gain"):          # 以前の形 (食べ終えたときにまとめて入る) で食事中だったセーブ: 少しずつ入る記録に移す (一度だけ)
            self.step_meal_gain(m)
            self.app.presence.save()
        self.digest(t)                    # 食べている間: 食べた時間の分ずつお腹・栄養に入る (閉じていた間も時刻で)
        sleeping = mode == "sleep" or (mode == "gone" and datetime.fromtimestamp(t).hour < 7)
        b["satiety"] = max(0.0, b["satiety"] - (SATIETY_PER_H_SLEEP if sleeping else SATIETY_PER_H) * h)
        for k in NUTRI:
            b["nutri"][k] = max(0.0, b["nutri"][k] - NUTRI_PER_DAY * h / 24.0)
        td = b["today"]                       # その日の過ごし方 (日付が変わったときの体調の判定に)
        if sleeping:                          # 熱帯夜は寝苦しく, 眠れた時間が短く数えられる (S39)
            ac = "eco" if (self.app.bonds.with_rec() or {}).get("mode") == "visit" else self.app.home.ac_mode()     # 冷房が動いていれば寝苦しくない
            td["slept"] = td.get("slept", 0.0) + h * season_mod.sleep_mult(season_mod.temp(datetime.fromtimestamp(t)), ac)
        if b["satiety"] < HUNGRY_AT:
            td["hungry"] = td.get("hungry", 0.0) + h
        if mode in ("out", "work"):
            td["out"] = td.get("out", 0.0) + h
        if mode in ("out", "here", "idle"):
            self._exposure(t, h, mode)
        sl = self.app.presence.rec().get("solo") or {}
        if mode == "busy" and sl.get("kind") == "rest":
            td["rested"] = td.get("rested", 0.0) + h
        mv = self.move_rate(mode, sl) * h
        td["moved"] = td.get("moved", 0.0) + mv                  # その日に動いた量 (A63)
        b["clean"] = max(0.0, b["clean"] - (CLEAN_PER_H_SLEEP if sleeping else CLEAN_PER_H) * h - CLEAN_MOVE * mv)
        b["exercise"] = max(0.0, min(100.0, b["exercise"] - EXERCISE_PER_DAY * h / 24.0 + mv))

    def move_rate(self, mode, sl=None):
        """いま体を動かしている量 (1 時間あたり). 何をしているかから."""
        from .places import is_home, solo_kind
        app = self.app
        sl = sl or {}
        if mode == "out":
            kind = sl.get("kind")
            if kind == "jog":
                return MOVE_PER_H["jog"]
            place = app.presence.rec().get("place") or "town"
            if is_home(place):
                return MOVE_PER_H["other"]
            k = solo_kind(place)
            from .places import effort
            return effort(place) * (MOVE_PER_H["walk"] if k == "walk" else MOVE_PER_H["see"] if k == "see" else
                                    MOVE_PER_H["shop"] if k == "shopping" else MOVE_PER_H["other"])
        if mode == "work":
            return MOVE_PER_H["work"]
        if mode == "busy" and sl.get("kind") == "chores":
            return MOVE_PER_H["chores"]
        if mode in ("here", "idle"):
            cur = app.outdoor.current()
            if cur and cur["kind"] == "outing":      # 誰かとのお出かけ (散歩・ハイキングなど)
                return MOVE_PER_H["outing"]
        return 0.0

    def _exposure(self, t, h, mode):
        """暑い外 (31℃ 以上)・寒い外 (3℃ 以下) にいた時間を, その日の体調の判定に (wet と同じ持ち方. S38).
        屋内の行き先 (店の中) は, 行き帰りのぶんとして 3 割だけ数える."""
        from .places import is_home
        cur = self.app.outdoor.current(t)
        if not cur or (mode != "out" and cur.get("kind") != "outing") or cur.get("inside") or is_home(cur.get("place") or ""):
            return
        tc = season_mod.temp(datetime.fromtimestamp(t))
        k = "hot" if tc >= HOT_OUT else "cold" if tc <= COLD_OUT else None
        if not k:
            return
        pl = self.app.places.get(cur.get("place")) or {}
        td = self.rec()["today"]
        td[k] = round(td.get(k, 0.0) + h * (1.0 if pl.get("outdoor") else 0.3), 3)
        if k == "hot":                         # 汗をかく (S67)
            b = self.rec()
            b["clean"] = max(0.0, b["clean"] - CLEAN_HOT * h * (1.0 if pl.get("outdoor") else 0.3))

    def add_room(self, r, h, sleeping=False):
        """家にいた時間のうち, 暑すぎる (ROOM_HOT 超) / 寒すぎる (ROOM_COLD 未満) 部屋だった時間 (その日の体調の判定に. S39).
        寝ている間の寒さは布団があるので数えない."""
        k = "room_hot" if r > season_mod.ROOM_HOT else "room_cold" if r < season_mod.ROOM_COLD and not sleeping else None
        if k:
            td = self.rec()["today"]
            td[k] = round(td.get(k, 0.0) + float(h), 3)

    def add_wet(self, h):
        """雨・雪の中を外で過ごした時間 (その日の体調の判定に)."""
        td = self.rec()["today"]
        td["wet"] = round(td.get("wet", 0.0) + float(h), 2)

    def add_exercise(self, points):
        """まとめて体を動かした (行動パターンの外出・家事など)."""
        b = self.rec()
        b["exercise"] = max(0.0, min(100.0, b["exercise"] + float(points)))
        if points > 0:
            b["today"]["moved"] = b["today"].get("moved", 0.0) + float(points)
            b["clean"] = max(0.0, b["clean"] - CLEAN_MOVE * float(points))

    # ------------------------------------------------------------------ 清潔さ (S67)
    def clean(self):
        return float(self.rec()["clean"])

    def bath_why(self, stamina=None, home=True):
        """お風呂に入れない理由 (入れるなら None)."""
        if not home:
            return "お風呂は家で入ります"
        if self.level() >= 3:
            return "寝込むほどつらくて、お風呂に入る元気がない"
        st = self.app.life.stamina() if stamina is None else stamina
        if st < BATH_STAMINA:
            return "疲れきっていて、お風呂に入る元気がない"
        return None

    def bathe(self, h, now=None):
        """お風呂に入った (h 時間). きれいになる分を返す."""
        b = self.rec()
        c0 = b["clean"]
        b["clean"] = min(100.0, c0 + 100.0 * min(1.0, h / BATH_FULL_H))
        self.app.life.tire(2.0)
        return b["clean"] - c0

    def routine_bath(self, t, stamina):
        """閉じていた間: 寝る前にお風呂に入る. (書くこと, 入れたか)."""
        why = self.bath_why(stamina)
        if why:
            return "疲れてお風呂に入らずに寝た" if self.level() < 3 else "体調が悪く、お風呂に入らずに寝た", False
        self.bathe(BATH_FULL_H, t)
        return "お風呂に入ってから寝た", True

    @staticmethod
    def clean_word(c):
        return "汗くさい気がする。お風呂に入りたい" if c < 30 else "少し汗ばんでいる" if c < 50 else \
            "汗は特に気にならない" if c < 80 else "さっぱりしている"

    def stamina_cap(self):
        """体力の上限: 運動不足が続くと下がる (最大 25). よく動く日が続くと上がる (最大 FIT_CAP. A63)."""
        b = self.rec()
        return 100.0 - min(25.0, 3.0 * b.get("lazy_days", 0)) + min(float(FIT_CAP), float(b.get("fit_days", 0)))

    def level(self):
        return int(self.rec()["health"]["level"])

    def stamina_mult(self):
        """お腹がすいている・体調が悪いと, 体力が戻りにくい."""
        b = self.rec()
        s = b["satiety"]
        lazy = 0.9 if b.get("lazy_days", 0) >= 3 else 1.0          # 運動不足が続くと戻りにくい
        heat = 0.9 if (b.get("today") or {}).get("hot", 0) >= 1 else 1.0     # 暑い外に 1 時間以上いた日 (夏バテ. S38)
        return self.hunger_mult("stamina") * HEALTH_MULT["stamina"][self.level()] * lazy * heat

    def hunger_mult(self, kind):
        """お腹がすいているほど, 効きが落ちる (HUNGER_MULT)."""
        s = self.rec()["satiety"]
        return next((m for lim, m in HUNGER_MULT[kind] if s < lim), 1.0)

    def train_mult(self):
        return HEALTH_MULT["train"][self.level()] * self.hunger_mult("train")

    def work_mult(self):
        return HEALTH_MULT["work"][self.level()] * self.hunger_mult("work")

    # ------------------------------------------------------------------ 体調 (日付が変わったとき)
    def risk(self, t):
        """その日の過ごし方から, 体調を崩しやすさ (目安 0〜). 何が効いたかも返す."""
        from .outdoor import weather
        b = self.rec()
        td = b["today"]
        L = self.app.life
        why = {}
        for k in NUTRI:
            v = b["nutri"][k]
            if v < 20:
                why["nutri_" + k] = 0.04
            elif v < 35:
                why["nutri_" + k] = 0.015
        if td.get("hungry", 0) > 2:
            why["hungry"] = min(0.06, 0.01 * td["hungry"])
        slept = td.get("slept")
        if slept is not None and slept < 5:
            why["sleep"] = 0.06
        elif slept is not None and slept < 6.5:
            why["sleep"] = 0.02
        w3 = L.recent_work(3)
        if w3 > 30:
            why["work"] = 0.07
        elif w3 > 26:
            why["work"] = 0.035
        if L.stamina() < 15:
            why["stamina"] = 0.03
        wx = weather(datetime.fromtimestamp(t - 3600))
        if td.get("wet", 0) >= 0.5:           # 雨・雪の中を外で過ごして, 体が冷えた (solo.result)
            why["weather"] = min(0.05, 0.02 + 0.01 * td["wet"])
        elif td.get("out", 0) > 1 and wx["id"] in ("rain", "snow"):
            why["weather"] = 0.01
        lo, hi, _ = season_mod.day_range(datetime.fromtimestamp(t - 3600).date())       # その日の気温 (S38. 以前は冬の月で決め打ち)
        if lo <= COLD_OUT:
            why["winter"] = 0.01
        if td.get("hot", 0) > 0.5:          # 暑い外に長くいた (熱中症・夏バテ)
            why["heat"] = min(0.04, 0.012 * td["hot"])
        if td.get("cold", 0) > 0.5:         # 寒い外に長くいた
            why["cold"] = min(0.04, 0.01 * td["cold"])
        if td.get("room_hot", 0) > 2:       # 冷房なしの暑い部屋で長く過ごした (S39)
            why["room_heat"] = min(0.03, 0.003 * td["room_hot"])
        if td.get("room_cold", 0) > 2:      # 暖房なしの寒い部屋で長く過ごした (S39)
            why["room_cold"] = min(0.03, 0.003 * td["room_cold"])
        if b.get("lazy_days", 0) >= 4:
            why["exercise"] = 0.015 if b["lazy_days"] < 10 else 0.03
        if td.get("spoiled"):               # 傷んだ作り置きでお腹を壊した (S77)
            why["spoiled"] = 0.03
        fit = b.get("fit_days", 0)            # 続けて動いている: 崩しにくい (A63)
        return (0.006 + sum(why.values())) * (0.75 if fit >= 10 else 0.85 if fit >= 5 else 1.0), why

    def daily(self, t):
        """日付が変わったとき: 体調が崩れる・こじれる・治る (その日の過ごし方と, 薬・病院しだい. 補正はしない)."""
        b = self.rec()
        hl = b["health"]
        lv = int(hl["level"])
        r, why = self.risk(t)
        td = b["today"]
        rest = (0.2 if td.get("slept", 0) >= 7 else 0.0) + min(0.2, 0.05 * td.get("rested", 0))
        med = hl.get("med_until", 0) > t
        rest += 0.15 if hl.get("care_until", 0) > t - 86400 else 0.0          # 看病してもらった
        note = None
        if lv == 0:
            if random.random() < min(0.5, r):
                hl.update(level=1, since=t)
                note = "体調を崩しかけている"
        else:
            heal = {1: 0.4, 2: 0.25, 3: 0.06}[lv] + rest + (0.3 if med and lv <= 2 else 0.08 if med else 0.0) - 1.5 * (r - 0.006)
            worse = 0.0 if lv >= 3 else (r - 0.006) * 3.0 + (0.08 if not rest else 0.0)
            x = random.random()
            if x < max(0.03, heal):
                hl["level"] = lv - 1
                note = "体調が少しよくなった" if lv > 1 else "体調が戻った"
                if hl["level"] == 0:
                    hl["since"] = None
            elif x < max(0.03, heal) + min(0.5, worse):
                hl["level"] = lv + 1
                note = "体調が悪くなった"
        hl["why"] = sorted(why, key=why.get, reverse=True)[:3]
        b["lazy_days"] = b.get("lazy_days", 0) + 1 if b["exercise"] < EXERCISE_LOW else max(0, b.get("lazy_days", 0) - 2)
        moved = float(td.get("moved", 0.0))
        b["moved_days"] = (b.get("moved_days") or [])[-6:] + [round(moved, 1)]      # ここ 7 日の動いた量 (調べもの用)
        b["fit_days"] = b.get("fit_days", 0) + 1 if moved >= FIT_MOVE else max(0, b.get("fit_days", 0) - 2)
        ps = self.app.life.player_state()
        ps["stamina"] = min(float(ps.get("stamina", 100)), self.stamina_cap())
        b["today"] = {}
        if note:
            self.app.solo.note("health", "%s（%s）" % (note, HEALTH_WORD[hl["level"]] or "いつもどおり"), t)
        return note

    def medicine(self, now=None):
        """風邪薬を飲む (持ち物). 一日ほど治りやすくなる (寝込むほどだと効きにくい)."""
        app = self.app
        now = now or time.time()
        if app.items.count(MEDICINE) <= 0:
            raise ValueError("風邪薬を持っていません（ドラッグストア・コンビニで買えます）")
        b = self.rec()
        app.items.add(MEDICINE, -1)
        b["health"]["med_until"] = now + 24 * 3600
        app.life.save_player()
        text = "風邪薬を飲んだ" + ("" if self.level() else "（特に悪いところはないけれど）")
        app.solo.note("health", text, now, id="h%d" % int(now * 1000), icon="💊", name="薬")
        return {"text": text}

    def clinic(self, now=None):
        """病院で診てもらう (行き先 clinic から戻ったとき). お金がかかる. 寝込むほどでも軽いところまで戻り, 薬ももらえる."""
        app = self.app
        now = now or time.time()
        lv = self.level()
        ps = app.life.player_state()
        fee = random.choice((1500, 2000, 2500)) + (1000 if lv >= 2 else 0)
        paid = min(fee, max(0, int(ps["money"])))
        ps["money"] -= paid
        app.life.ledger(now, -paid, "medical", "病院")
        hl = self.rec()["health"]
        if lv == 0:
            text = "病院で診てもらったが、特に悪いところはないと言われた"
        else:
            hl["level"] = 1
            hl["med_until"] = now + 48 * 3600
            app.items.add(MEDICINE, 2)               # 2 日分 (風邪薬は 1 日分ずつ数える)
            text = "病院で診てもらい、薬をもらった。少し楽になった気がする"
        app.life.save_player()
        return {"text": "%s（%s円）" % (text, format(paid, ",")), "money": -paid}

    # ------------------------------------------------------------------ 食べる
    def _eat(self, t, how, label, nutri, full, price=0, where="", note="", hold=True, fill=True, share=None):
        """食べた (お腹・栄養・食事の記録). 食べる道はすべてここを通り, ここで食事中が始まる (meal_begin).
        お腹・栄養は, 食べている間 (食事中の終わりまで) に少しずつ入る (fill_add → digest. 相手と同じ形).
        hold=False は, 食べている時間をほかで持っている所だけ (店の外食: 待つ・注文・食べる・会計の流れ. core/dine.py).
        fill=False: お腹・栄養はもう入れてある (外食は食べる段のあいだに入る. dine._served).
        share: 一緒に同じものを食べている相手の id (食事中の記録の with. 食べながら「料理の話をする」に使う)."""
        b = self.rec()
        b["meals"].append({"t": t, "how": how, "label": label, "where": where, "price": price})
        del b["meals"][:-60]
        gain = {"full": round(float(full), 2), "nutri": {k: round(float(nutri.get(k, 0)), 2) for k in NUTRI}}
        if fill:
            m = self.eating() if hold and self.meal_begin(label, t, how, share) else None
            if not (m and self.fill_start(t, m["until"], gain)):      # 食事中にならない (閉じていた間の食事など): その場で食べ終えた
                self._fill(gain)
        self.app.life.save_player()
        text = "%s%sを食べた%s" % (_meal_label(t) + "に" if how != "snack" else "", label,
                                 "（%s円）" % format(price, ",") if price else "") + (note and "。" + note)
        return {"text": text, "satiety": round(b["satiety"]), "how": how}

    def _fill(self, gain, part=1.0):
        """お腹と栄養に入る (食べた分 gain のうち part. 食べている間は digest から少しずつ)."""
        b = self.rec()
        before = b["satiety"]
        f = max(0.3, 1.0 - max(0.0, before - 60) / 60.0)        # お腹いっぱいのときは, あまり入らない
        b["satiety"] = min(100.0, before + gain["full"] * part * f)
        for k in NUTRI:
            b["nutri"][k] = min(100.0, b["nutri"][k] + float(gain["nutri"].get(k, 0)) * part * NUTRI_GAIN * (0.5 + 0.5 * f))

    def fill_start(self, t, until, gain, src="meal"):
        """食べた分を, t〜until の間に少しずつ入るようにする (終わりが過ぎていれば False. 入るのは 5 分ごとの経過 step と食べ終えたとき)."""
        return fill_add(self.rec().setdefault("fill", []), t, until, gain, src)

    def digest(self, t, src=None, cut=False):
        """食べている間: 時刻 t までに食べた分をお腹・栄養に入れる (cut=True: そこで切り上げ, 残りは入らない)."""
        fl = self.rec().get("fill")
        if fl:
            digest(fl, t, self._fill, src, cut)
            self.app.life.save_player()

    # ------------------------------------------------------------------ 食事中 (場所によらない 1 つの記録. presence の meal)
    def meal_begin(self, label, t, how=None, share=None):
        """食べ始めた (t): 食べ終えるまで食事中 (EAT_MIN: 一人 / そばに誰か). 家・相手の家・出先のどこでも同じ. 食事中になったら True.
        閉じていた間の食事は終わる時刻も過去なので, 何も止めない. 休んでいる途中なら, 休むは先に終える.
        how: 食べ方 (cook = あなたが作った / made = 作ってもらった / stock = 作り置き など). share: 一緒に食べている相手の id.
        例外: 食事中にもう一つ食べても延びない (その分は残りの時間に割って入る). 家事・内職など別のことの途中なら食事中にしない (その場で食べ終えた扱い. そちらが続く)."""
        app = self.app
        until = t + random.uniform(*EAT_MIN[bool(app.bonds.company(t))]) * 60
        if self.eating():
            return True
        if until <= time.time():
            return False
        d = app.doing_now()
        if d and d["kind"] == "rest":
            app.come_back(quiet=True)
        elif d and d["kind"] not in ("cook", "call"):      # 料理の出来上がり (料理の枠を終える直前)・ながら電話は食事中に
            return False
        m = {"label": label, "t": round(t, 1), "until": round(until, 1)}
        if how:
            m["how"] = how
        if share:
            m["with"] = share
        app.presence.rec()["meal"] = m
        app.presence.save()
        return True

    def meal_note(self, cid, level):
        """一緒に食べている食事 (with が cid) に, 味の出来 (good / ok / bad. 作った人の腕と相手の口に合ったか) を添える."""
        m = self.eating()
        if m and m.get("with") == cid and level:
            m["lv"] = level
            self.app.presence.save()

    def eating(self, now=None):
        """食事中ならその記録 ({label, t, until}). 食べ終えていれば None."""
        m = self.app.presence.rec().get("meal")
        return m if m and m["until"] > (now or time.time()) else None

    def meal_state(self, cid, now=None, st=None):
        """cid との食事の途中 (S100): 食べている / 料理を待っているなら {kind: eat|wait, until, src}, 無ければ None.
        店 (dine の food / eat)・場所によらない食事中 (meal の with)・あなたが作ってあげている途中 (solo の cook)・
        相手が作っている途中 (cook_by) を 1 つの判定にまとめる. 場面の表示 (F27) と別れの言い出し (F28) で共有する."""
        app = self.app
        now = now or time.time()
        rec = app.presence.rec()
        d = rec.get("dine") or {}
        if d.get("with") == cid and d.get("stage") in ("food", "eat") and float(d.get("next", 0)) > now:
            return {"kind": "wait" if d["stage"] == "food" else "eat", "until": float(d["next"]), "src": "dine"}
        m = self.eating(now)
        w = app.bonds.with_rec() or {}
        if m and (m.get("with") == cid or (not m.get("with") and (w.get("cid") == cid or app.bonds.living() == cid))):
            return {"kind": "eat", "until": float(m["until"]), "src": "meal"}
        sl = rec.get("solo") or {}
        if rec.get("mode") == "busy" and sl.get("kind") == "cook" and sl.get("for") == cid:
            done = float(sl.get("t", 0)) + float(sl.get("need", 0)) * 60
            if now < done:
                return {"kind": "wait", "until": done, "src": "solo"}
        if st is None and cid in getattr(app, "chars", {}):
            st = app.state(cid)
        cb = (st or {}).get("cook_by") or {}
        if cb and float(cb.get("t", 0)) <= now < float(cb.get("until", 0)):
            return {"kind": "wait", "until": float(cb["until"]), "src": "cook_by"}
        return None

    def meal_tick(self, now=None):
        """食べ終える時刻を過ぎた: 食事中を終える (心拍のたび. 閉じていた間も時刻で). 終えたら知らせ, 無ければ None."""
        p = self.app.presence.rec()
        m = p.get("meal")
        if not m or m["until"] > (now or time.time()):
            return None
        p.pop("meal")
        self.step_meal_gain(m)
        self.digest(m["until"], "meal")        # 食べ終えた: 残りがあれば入る (5 分ごとの経過を待たずに)
        self.app.presence.save()
        return {"ended": True, "label": m["label"]}

    def step_meal_gain(self, m):
        """以前の形 (食事中の記録に食べた分) のまま残っていたら, 少しずつ入る記録に移す."""
        if m.get("gain"):
            g = m.pop("gain")
            if not fill_add(self.rec().setdefault("fill", []), m["t"], m["until"], g):
                self._fill(g)

    def meal_end(self, now=None):
        """「食事を終える」: 食べ終える前に切り上げる (食べた時間の分までが入っていて, 残りは入らない)."""
        now = now or time.time()
        m = self.eating(now)
        if not m:
            raise ValueError("いまは食事中ではありません")
        self.app.presence.rec().pop("meal")
        self.step_meal_gain(m)
        self.digest(now, "meal", cut=True)
        self.app.presence.save()
        return {"text": "食べ終えた"}

    def meal_view(self, now=None):
        now = now or time.time()
        m = self.eating(now)
        return {"label": m["label"], "remain": max(1, round((m["until"] - now) / 60))} if m else None

    def _cooked(self, did):
        """作った回数 (作り慣れ). 基本の献立は, はじめから作り慣れている."""
        n = self.rec()["cooked"].get(did, 0)
        return max(n, FAMILIAR) if next(d for d in DISHES if d[0] == did)[3] <= BASIC else n

    def _skill_for(self, did):
        """その献立を作るときの腕前: 料理スキル + 作り慣れ (回数) − 初めて (調べながら. レシピ本があれば半分)."""
        n = self._cooked(did)
        eff = self.app.life.skill("cook") + FAMILIAR_BONUS * min(n, FAMILIAR)
        if not n:
            eff -= FIRST_PENALTY * (0.5 if self.app.items.count("book_cook") > 0 else 1.0)
        return eff

    @staticmethod
    def _opts(slot):
        return slot_want(slot)

    @staticmethod
    def _slot_label(slot):
        from .items import CATALOG
        names = [CATALOG[i]["name"] for i in slot_want(slot)]
        return names[0] if len(names) == 1 else "%sのどれか" % "・".join(names)

    def _assign(self, need, have):
        """献立の枠ごとに使う食材 (assign_slots の id だけ)."""
        return [g for g, _f in assign_slots(need, have)]

    def _missing(self, need, got):
        """足りない枠を (必須, あれば良い) に分ける。必須 = 核・主役、あれば良い = 脇 (S114)。
        買う品は本来の食材のうち 1 回分が安いもの。"""
        from .items import CATALOG
        miss, nice = [], []
        for slot, (g, _f) in zip(need, got):
            if g:
                continue
            buy = min(slot_want(slot), key=lambda i: CATALOG[i]["price"] / float(CATALOG[i].get("servings", 1)))
            (nice if slot[0] == "side" else miss).append(
                {"label": self._slot_label(slot), "buy": buy, "kind": slot[0], "role": slot[2]})
        return miss, nice

    def dishes(self, fresh_only=False):
        """献立の一覧: 作れるか (核と主役があるか)・代えた / 省いた所・何が足りないか (買うものリストに入れる品つき。
        脇の不足は missing_nice = あれば良い)・慣れ・難しさの目安 (数値は出さない).
        slots は核・主役・脇ごとに、本来の食材・使う食材・合い具合の言葉・手元の数・傷み具合の言葉・代役の候補.
        fresh_only: 行動パターン・相手が選ぶとき (傷んでいそうに見える食材は数えない)."""
        from .items import CATALOG, FOOD_WORDS, ROLES
        items = self.app.items
        have = items.fresh_visible() if fresh_only else items.visible()
        words = {i: items.food_word(i) for i in have}
        out = []
        for did, name, need, diff, genre, mins in DISHES:
            got = assign_slots(need, have)
            miss, nice = self._missing(need, got)
            use = [g for g, _f in got if g]
            a = assess(did, use)
            n, gap = self._cooked(did), diff - self._skill_for(did)
            fam = "作り慣れた" if n >= FAMILIAR else "何度か作った" if n else "初めて・調べながら"
            hard = "難しそう" if gap > 25 else "少し難しそう" if gap > 8 else ""
            more = self._servings(did, have) if not miss and did not in NO_STOCK else (1 if not miss else 0)
            tools = self.kitchen_missing(did)
            for x in tools:
                miss.append({"label": CATALOG[x]["name"], "buy": x, "tool": True})
            if tools:
                more = 0
            slots = []
            for slot, (g, f) in zip(need, got):
                alts = sorted(({"id": i, "name": CATALOG[i]["name"], "fit": fit_word(slot_fit(slot, i)),
                                "have": have.get(i, 0), "word": words.get(i, "")}
                               for i in ROLES if have.get(i, 0) > 0 and i != g and slot_fit(slot, i) > 0),
                              key=lambda x: -slot_fit(slot, x["id"]))
                slots.append({"kind": slot[0], "kind_label": SLOT_KIND_LABEL[slot[0]], "role": slot[2],
                              "label": self._slot_label(slot),
                              "want": [CATALOG[i]["name"] for i in slot_want(slot)],
                              "use": CATALOG[g]["name"] if g else None, "use_id": g,
                              "fit": fit_word(f) if g else "", "swapped": bool(g and g not in slot_want(slot)),
                              "have": have.get(g, 0) if g else 0, "word": words.get(g, "") if g else "",
                              "alts": alts[:4]})
            summary = []
            for x in slots:
                if x["swapped"]:
                    summary.append("%sは%sで" % (x["kind_label"], x["use"]))
                elif not x["use"] and x["kind"] == "side":
                    summary.append("%s（%s）は省く" % (x["kind_label"], x["label"]))
            out.append({"id": did, "name": name, "label": dish_name(did, use), "genre": genre,
                        "genre_label": GENRE_LABEL[genre],
                        "tools": [CATALOG[x]["name"] for x in tools],
                        "stock_ok": did not in NO_STOCK, "max_n": more,
                        "mins": [int(round(self.cook_minutes(did, rand=False, n=k))) for k in range(1, STOCK_MAX + 1)]
                        if did not in NO_STOCK else [],
                        "need": [self._slot_label(x) for x in need], "slots": slots,
                        "summary": "・".join(summary), "factor": a["factor"], "skipped": a["skipped"],
                        "nut": _nut_of(use), "diff": diff, "gap": round(gap, 1),
                        "familiar": n >= FAMILIAR, "hint": "・".join(x for x in (fam, hard) if x),
                        "warn": "・".join(CATALOG[g]["name"] for g in dict.fromkeys(use) if words.get(g) in FOOD_WORDS[2:]),
                        "soon": sum(1 for g in use if words.get(g) == FOOD_WORDS[1]),
                        "ok": not miss, "missing": miss, "missing_nice": nice,
                        "min": int(round(self.cook_minutes(did, rand=False))), "base": mins,
                        "why": "%sがない" % "・".join(m["label"] for m in miss) if miss else ""})
        return out

    def _servings(self, did, have):
        """いまの食材で, その献立を何回分まで作れるか (STOCK_MAX まで. 核と主役がそろう回数)."""
        d = dish_of(did)
        left = dict(have)
        n = 0
        while n < STOCK_MAX:
            got = assign_slots(d[2], left)
            if any(g is None and slot[0] != "side" for slot, (g, _f) in zip(d[2], got)):
                break
            for g, _f in got:
                if g:
                    left[g] -= 1
            n += 1
        return n

    def cook_minutes(self, did, two=False, rand=True, n=1):
        """作るのにかかる分 (S74): 献立のふだんの分 (レシピの目安) × (初めて (調べながら) なら +3 割・腕前 0〜100 で最大 −2.5 割)
        × 二人ぶんなら 1.2 (n 回分まとめて作るなら 1 回分ごとに +2 割. S77) × 前後 (A73). 前後は腕前しだい: 腕前が低い・初めて・難しさに届かないほど, 散らばりが大きく,
        手間取ってのびやすい. 腕前が高いほど散らばりは小さい. rand=False は見込み (散らばりの中心)."""
        d = next(x for x in DISHES if x[0] == did)
        eff = self._skill_for(did)
        s = min(1.0, max(0.0, eff / 100.0))
        first = not self._cooked(did)
        k = 1.0 + (COOK_FIRST if first else 0.0) - COOK_SKILLED * s
        gap = max(0.0, d[3] - eff)
        center = 1.0 + COOK_LAG * (1.0 - s) + gap / 250.0
        spread = COOK_SPREAD[0] - (COOK_SPREAD[0] - COOK_SPREAD[1]) * s + (0.05 if first else 0.0)
        f = max(0.7, min(1.8, random.gauss(center, spread))) if rand else center
        servings = max(int(n), 2 if two else 1)
        return max(2.0, d[5] * k * (1.0 + (COOK_TWO - 1.0) * (servings - 1)) * f)

    def kitchen_missing(self, did):
        """その献立に要る家電のうち, 持っていないもの (あなたの家の台所)."""
        return [x for x in kitchen_need(did) if self.app.items.count(x) <= 0]

    def can_make(self, did, have=None, n=1, kitchen=True):
        """その献立を n 人ぶん作れるか: {ok, missing (核・主役の不足. 買う品つき), missing_nice (脇の不足 = あれば良い),
        why, factor (代えた・省いたぶんの出来の係数)}. 同じ品を n 回分使う (二人ぶん = 2 回分ずつ).
        kitchen: あなたの家の台所で (要る家電も確かめる. 相手の家なら False)."""
        from .items import CATALOG
        d = dish_of(did)
        left = dict(self.app.items.visible() if have is None else have)
        miss, nice, used = [], [], []
        for _ in range(n):
            got = assign_slots(d[2], left)
            used += [g for g, _f in got if g]
            m, ni = self._missing(d[2], got)
            for x in m:
                if not any(y["label"] == x["label"] for y in miss):
                    miss.append(x)
            for x in ni:
                if not any(y["label"] == x["label"] for y in nice):
                    nice.append(x)
            for g, _f in got:
                if g:
                    left[g] -= 1
        why = "%sが%s" % ("・".join(m["label"] for m in miss), "足りない" if n > 1 else "ない") if miss else ""
        tools = self.kitchen_missing(did) if kitchen else []
        if tools:
            why = "。".join(x for x in (why, "%sがない" % "・".join(CATALOG[x]["name"] for x in tools)) if x)
            miss += [{"label": CATALOG[x]["name"], "buy": x, "tool": True} for x in tools]
        return {"ok": not miss, "missing": miss, "missing_nice": nice, "why": why,
                "factor": assess(did, used[:len(d[2])])["factor"] if used else 1.0,
                "label": dish_name(did, used)}

    def take(self, did, fresh_only=False):
        """献立の食材を 1 回分ずつ取り出す (料理を始めるとき). 脇は合うものが無ければ省く.
        取り出した品の id の並びを返す. 取り出した食材のまとまり (日持ち. S83) は self.last_lots に.
        fresh_only: 行動パターン・相手が作るとき (傷んでいそうに見える食材は使わない)."""
        d = dish_of(did)
        items = self.app.items
        used = [g for g, _f in assign_slots(d[2], items.fresh_visible() if fresh_only else items.visible()) if g]
        items.taken = []
        for i in used:
            items.add(i, -1, fresh_only=fresh_only)
        self.last_lots = list(items.taken)
        items.taken = []
        return used

    def spoil(self, lots, q, part=1.0):
        """傷んだ食材で作ったものを食べる (S83): 箸が進まない・味が落ちる・お腹を壊す (食材と傷みの深さしだい).
        (q, part, notes, sick) を返す. 傷んでいなければそのまま."""
        from .items import Items
        over, cats = Items.lot_bad(lots or [])
        if not cats:
            return q, part, [], 0
        harm = max(HARM_CAT.get(c, 0.15) for c in cats)
        p_sick = min(0.9, harm * (0.5 + over))
        x = random.random()
        if x < p_sick:
            sick = 2 if harm >= 0.4 and random.random() < min(0.5, 0.15 + 0.2 * over) else 1
            return q, part * 0.6, [], sick
        if x < p_sick + 0.5:
            return q, part * 0.5, ["なんだか味が変で、あまり箸が進まなかった"], 0
        return q * 0.85, part, ["少し味が落ちていた"], 0

    def _sick(self, t, sick, r):
        """傷んだものを食べた (S83): その場では何も起きず, 数時間後にお腹を壊す (gut_tick). 食べ始めた瞬間には壊さない."""
        if not sick:
            return r
        b = self.rec()
        g = b.get("gut")
        at = t + random.uniform(*GUT_HOURS) * 3600
        if not g or int(g["level"]) < sick:
            b["gut"] = {"at": round(min(at, g["at"]) if g else at, 1), "level": sick}
        self.app.life.save_player()
        return r

    def gut_tick(self, now=None):
        """傷んだものを食べてから数時間たった: お腹を壊す (心拍のたび. 閉じていた間も, その時刻で). 壊したら True."""
        now = now or time.time()
        b = self.rec()
        g = b.get("gut")
        if not g or g["at"] > now:
            return False
        b.pop("gut")
        hl = b["health"]
        if int(hl["level"]) < int(g["level"]):
            if not int(hl["level"]):
                hl["since"] = g["at"]
            hl["level"] = int(g["level"])
        b["today"]["spoiled"] = 1
        self.app.life.save_player()
        self.app.solo.note("health", "お腹を壊した（%s）" % HEALTH_WORD[int(hl["level"])], g["at"])
        return True

    def cook(self, did, now=None, n=1, eat=True):
        """自炊を始める (S74: 献立ごとの時間がかかる. 出来上がったら食べる = solo.cook_tick). 持ち物の食材を使う. 家でだけ.
        休んでいる途中なら, 休むは先に終える. n: まとめて作る回数 (S77. 1 回分を食べ, 残りは作り置き).
        eat=False: 作るだけ (A87. 食べずに n 回分すべてを作り置きに. 作り置きに向かない献立はできない)."""
        app = self.app
        now = now or time.time()
        d = next((x for x in DISHES if x[0] == did), None)
        if not d:
            raise ValueError("その献立は作れません")
        if not self.at_home(now):
            raise ValueError("自炊は家でします")
        why = app.blocked("cook")
        if why:
            raise ValueError(why)
        n = int(n or 1)
        if n < 1 or n > STOCK_MAX:
            raise ValueError("まとめて作れるのは%d回分までです" % STOCK_MAX)
        if (n > 1 or not eat) and did in NO_STOCK:
            raise ValueError("%sは作り置きに向きません" % d[1])
        can = self.can_make(did, n=n)
        if not can["ok"]:
            raise ValueError("%sは作れません（%s）" % (d[1], can["why"]))
        return app.solo.cook_start(did, now=now, n=n, eat=bool(eat))

    def at_home(self, now=None):
        app = self.app
        now = now or time.time()
        return app.activity.home_free(now)

    def at_theirs(self, now=None):
        """相手の家にいる (遊びに行っている・泊まっている. 泊まり中に一人で外に出ている間は除く).
        買ってきたもの・カバンのお弁当はここでも食べられる (台所・作り置きは自分の家のものなので使わない)."""
        w = self.app.bonds.with_rec()
        return bool(w and w.get("mode") == "visit" and not self.app.stay.stepped_out(w, now or time.time()))

    def here(self, now=None):
        """いる行き先 (一人の外出・誰かとのお出かけ). 家なら None."""
        cur = self.app.outdoor.current(now)
        return cur["place"] if cur and not cur.get("moving") else None

    def menu(self, place, now=None, any_time=False):
        """いる行き先のメニュー. any_time: 閉まっていても (店に入ったあと, 食べている途中に閉店の時刻を過ぎても出す)."""
        from datetime import datetime as _dt
        from .places import open_state
        kind = _kind_of(place)                 # メニューは種類で, 値段は店ごと (A10)
        if kind not in MENUS:
            return []
        if not any_time and not open_state(place, _dt.fromtimestamp(now or time.time()))["open"]:
            return []
        rate = _price_rate(place)
        return [{"id": m[0], "name": m[1], "price": int(round(m[2] * rate / 10.0)) * 10, "nutri": m[3], "full": m[4]} for m in MENUS[kind]]

    def eat_at(self, mid, place=None, now=None, pay=True, log=True):
        """外食・買って食べる (いる行き先のメニューから). 値段は少し上下する. pay=False なら払いは呼び出し側 (誰かとの外食)."""
        app = self.app
        now = now or time.time()
        place = place or self.here(now)
        m = next((x for x in self.menu(place, now) if x["id"] == mid), None)
        if not m:
            raise ValueError("ここでは食べられません（閉まっているか、メニューにありません）")
        price = int(round(m["price"] * random.uniform(0.95, 1.08) / 10.0)) * 10
        if pay:
            ps = app.life.player_state()
            if ps["money"] < price:
                raise ValueError("お金が足りません（%s円）" % format(price, ","))
            ps["money"] -= price
            app.life.ledger(now, -price, "eatout" if place in EAT_OUT_PLACES else "food", "%s（%s）" % (m["name"], app.places.label(place)))
        how = "out" if place in EAT_OUT_PLACES else "buy"
        r = self._eat(now, how, m["name"], m["nutri"], m["full"], price if pay else 0, place)
        cur = app.presence.rec().get("solo")
        if cur:
            cur["ate"] = True
        if log:
            app.solo.note("meal", r["text"], now, id="e%d" % int(now * 1000), icon="🍽" if how == "out" else "🍙",
                          name="外食" if how == "out" else "買って食べる")
        r["price"] = price
        return r

    def pair_cost(self, place):
        """一緒に外食したときの費用の目安 (二人分. メニューの安いほう二つの平均 x 2)."""
        m = sorted(x[2] * _price_rate(place) for x in MENUS.get(_kind_of(place)) or [])[:2]
        return int(round(sum(m) / float(len(m)) * 2 / 100.0)) * 100 if m else 2000

    def cared(self, char, now=None):
        """そばにいる人が看病してくれた: お粥でお腹が少し満たされ, 半日ほど治りやすい."""
        now = now or time.time()
        b = self.rec()
        b["health"]["care_until"] = now + 12 * 3600
        r = self._eat(now, "cared", "%sの作ったお粥" % char.get("name", ""), {"staple": 6, "protein": 1, "veg": 1}, 25)
        return r

    def eat_item(self, iid, now=None):
        """買ってきたもの (お弁当・カップ麺) を家で食べる. 相手の家でも."""
        app = self.app
        now = now or time.time()
        if iid not in ITEM_MEALS or app.items.count(iid) <= 0:
            raise ValueError("それは持っていません")
        if not self.at_home(now) and not self.at_theirs(now):
            raise ValueError("家で食べます")
        from .items import CATALOG
        app.items.add(iid, -1)
        nutri, full = ITEM_MEALS[iid]
        r = self._eat(now, "item", CATALOG[iid]["name"], nutri, full)
        app.solo.note("meal", r["text"], now, id="e%d" % int(now * 1000), icon="🍱", name="食べる")
        return r

    def eat(self, how, mid, now=None, n=1, eat=True):
        if how == "end":                      # 食事を終える
            return self.meal_end(now)
        if how == "cook":
            return self.cook(mid, now, n=n, eat=eat)
        if how == "item":
            return self.eat_item(mid, now)
        if how == "stock":                    # 作り置き・カバンのお弁当 (S77)
            return self.eat_stock(mid, now)
        if how == "out" and self.here(now) in EAT_OUT_PLACES:     # 店で食べる: 入るまで待つ → 注文 → 出てくる → 食べる (S75. core/dine.py)
            return self.app.dine.enter(pre=mid or None, now=now)
        return self.eat_at(mid, now=now)

    # ------------------------------------------------------------------ 作り置き (S77)
    @staticmethod
    def keep_of(did, used):
        """作り置きのふだんの日持ち (日) と, 傷んだときにお腹を壊しやすさ: 使った食材の分類のうち短い・重いほう."""
        from .items import FOODS
        cats = [FOODS[i][1] for i in used if i in FOODS] or ["staple"]
        base = min(KEEP_CAT.get(c, 3.0) for c in cats) + (0.5 if did in STEW else 0.0)
        return base, max(HARM_CAT.get(c, 0.15) for c in cats)

    def stock_add(self, did, t, q, fail, useds, lots=None):
        """まとめて作った残りを作り置きにする. useds: 残りの回数ぶんの, 取り出した食材の並び.
        lots: 取り出した食材のまとまり (傷んだ食材で作ったなら, 作り置きも初めから傷んでいる. S83)."""
        if not useds:
            return None
        b = self.rec()
        base, harm = self.keep_of(did, useds[0])
        fridge = self.app.items.count("fridge") > 0
        if not fridge:                            # 冷蔵庫が無い / 壊れている: その日のうちくらい (暑い日はもっと短い)
            base = round(base * NO_FRIDGE / self._warm(t), 3)
        keep = round(base * random.uniform(*KEEP_SPREAD), 2)
        if self.app.items.lot_bad(lots or [])[1]:
            keep = 0.0
        e = {"fridge": fridge, "sid": "k%d" % int(t * 1000), "did": did, "t": t, "q": round(float(q), 3), "fail": bool(fail), "used": list(useds[0]),
             "base": base, "keep": keep, "harm": harm, "n": len(useds), "bag": 0}
        while any(x["sid"] == e["sid"] for x in b["stock"]):
            e["sid"] += "x"
        b["stock"].append(e)
        self.app.life.save_player()
        return e

    @staticmethod
    def _age(e, t):
        return (t - float(e["t"])) / 86400.0

    @staticmethod
    def _warm(t):
        """冷蔵庫の外の傷みやすさ (家の中の温度. 20℃ で 1. items.age と同じ式)."""
        from . import season as season_mod
        room = season_mod.indoor(season_mod.temp(datetime.fromtimestamp(t)))
        return max(0.6, min(2.2, 1.0 + (room - 20.0) * 0.07))

    def fridge_lost(self, t):
        """冷蔵庫が壊れた: 家の作り置きは, そこからは冷蔵庫の外の日持ち (残りが NO_FRIDGE / 暑さ ぶんに縮む)."""
        k = NO_FRIDGE / self._warm(t)
        for e in self.rec().get("stock") or []:
            if not e.get("fridge"):
                continue
            age = self._age(e, t)
            e["keep"] = round(age + max(0.0, float(e["keep"]) - age) * k, 3)
            e["base"] = round(age + max(0.0, float(e["base"]) - age) * k, 3)
            e["fridge"] = False
        self.app.life.save_player()

    def stock_word(self, e, t):
        """作り置きの様子の言葉 (ふだんの日持ちで判じる. 実際に傷んでいるかは別)."""
        a = self._age(e, t) / float(e["base"])
        return "" if a < 0.6 else "そろそろ食べたほうがよさそう" if a < 1.0 else "傷んでいるかもしれない" if a < 2.0 else "傷んでいそうだ"

    def stock_find(self, sid):
        e = next((x for x in self.rec()["stock"] if x["sid"] == sid), None)
        if not e:
            raise ValueError("その作り置きはもうありません")
        return e

    def _stock_take(self, e, bag):
        """作り置きを 1 回分取る (bag: カバンのお弁当から)."""
        k = "bag" if bag else "n"
        if int(e.get(k, 0)) <= 0:
            raise ValueError("その作り置きはもうありません")
        e[k] = int(e[k]) - 1
        if int(e.get("n", 0)) <= 0 and int(e.get("bag", 0)) <= 0:
            b = self.rec()
            b["stock"] = [x for x in b["stock"] if x is not e]

    def stock_pick(self, t, bag=False, home=True):
        """行動パターン・相手が食べる作り置き: 傷んでいそうに見えないもののうち, 古いものから. 無ければ None."""
        ok = [e for e in self.rec()["stock"] if ((home and e.get("n", 0) > 0) or (bag and e.get("bag", 0) > 0))
              and 0 <= self._age(e, t) < float(e["base"])]      # 作る前の時刻 (閉じていた間の追いつき) には選ばない
        return min(ok, key=lambda e: e["t"]) if ok else None

    def can_heat(self):
        """家で温め直せるか (電子レンジかガスコンロ)."""
        return self.app.items.count("microwave") > 0 or self.app.items.count("stove") > 0

    def _eat_stock_at(self, e, t, bag=False, cold=False, share=None):
        """作り置き (bag: お弁当) を 1 回分食べる (在席の確かめはしない). 傷んでいれば, 箸が進まないか, お腹を壊す (食材しだい).
        cold: 温め直せず, 冷たいまま (少し落ちる)."""
        d = next(x for x in DISHES if x[0] == e["did"])
        self._stock_take(e, bag)
        prof = _nut_of(e.get("used") or [self._opts(s)[0] for s in d[2]])
        q, fail = float(e["q"]) * STOCK_Q, bool(e.get("fail"))
        part, notes, sick = 1.0, [], 0
        if cold:
            q *= COLD_Q
            notes.append("温められず、冷たいまま食べた")
        age = self._age(e, t)
        if age >= float(e["keep"]):              # 傷んでいた
            over = (age - float(e["keep"])) / max(0.5, float(e["keep"]))
            p_sick = min(0.9, float(e["harm"]) * (0.5 + over))
            x = random.random()
            if x < p_sick:
                sick = 2 if float(e["harm"]) >= 0.4 and random.random() < min(0.5, 0.15 + 0.2 * over) else 1
                part = 0.6
            elif x < p_sick + 0.5:
                part = 0.5
                notes.append("なんだか味が変で、あまり箸が進まなかった")
            else:
                q *= 0.85
                notes.append("少し味が落ちていた")
        nutri = {k: 13.0 * w * q * (0.8 if fail else 1.0) * part for k, w in prof.items()}
        label = ("お弁当（%s）" if bag else "作り置きの%s") % d[1]
        r = self._eat(t, "stock", label, nutri, fill(prof, fail) * part, note="。".join(notes), share=share)
        self._sick(t, sick, r)
        return dict(r, sick=sick)

    def eat_stock(self, sid, now=None):
        """作り置きを食べる (家: 家の分から. 無ければカバンのお弁当 / 外: カバンのお弁当だけ)."""
        app = self.app
        now = now or time.time()
        e = self.stock_find(sid)
        home = self.at_home(now)
        if not home:
            if not e.get("bag"):
                raise ValueError("その作り置きは家にあります")
            cur = app.outdoor.current(now)
            if self.at_theirs(now):             # 相手の家: カバンのお弁当を広げる
                cur = {"place": None}
            if not cur or cur.get("moving"):
                raise ValueError("いまはお弁当を広げられません")
            if cur.get("place") in EAT_OUT_PLACES or app.dine.solo_now():
                raise ValueError("お店の中でお弁当は食べられません")
        bag = not home or not e.get("n")
        r = self._eat_stock_at(e, now, bag=bag, cold=home and not bag and not self.can_heat())
        if home:
            app.home.add(dishes=3)              # 温め直した器の洗い物 (少し)
        app.solo.note("meal", r["text"], now, id="e%d" % int(now * 1000), icon="🍱" if bag else "🍲", name="作り置き")
        return r

    def stock_bag(self, sid, put=True):
        """作り置きをお弁当にしてカバンに入れる (put) / カバンから出して家に戻す. 家にいるときだけ."""
        from .items import BAG_CAP
        e = self.stock_find(sid)
        if not self.app.items.home():
            raise ValueError("カバンの中身を入れ替えられるのは、家にいるときだけです")
        name = next(x[1] for x in DISHES if x[0] == e["did"])
        if put:
            if int(e.get("n", 0)) <= 0:
                raise ValueError("家にその作り置きはありません")
            if self.app.items.bag_load() + BENTO_SIZE > BAG_CAP:
                raise ValueError("カバンに入りません")
            e["n"] -= 1
            e["bag"] = int(e.get("bag", 0)) + 1
            text = "%sをお弁当に詰めて、カバンに入れた" % name
        else:
            if int(e.get("bag", 0)) <= 0:
                raise ValueError("カバンにそのお弁当は入っていません")
            e["bag"] -= 1
            e["n"] = int(e.get("n", 0)) + 1
            text = "%sのお弁当をカバンから出した" % name
        self.app.life.save_player()
        return {"text": text}

    def stock_drop(self, sid, now=None):
        """作り置きを 1 回分捨てる (家の分から. 無ければカバンのお弁当). 家でだけ."""
        now = now or time.time()
        e = self.stock_find(sid)
        if not self.at_home(now):
            raise ValueError("捨てるのは家でします")
        name = next(x[1] for x in DISHES if x[0] == e["did"])
        self._stock_take(e, bag=not e.get("n"))
        self.app.life.save_player()
        text = "作り置きの%sを捨てた" % name
        self.app.solo.note("meal", text, now)
        return {"text": text}

    def stock_serve(self, sid, now=None, share=None):
        """作り置きを相手に出す (S77): 2 回分以上あれば二人で食べ (あなたも 1 回分食べる), 1 回分なら相手のぶんだけ.
        相手の手ごたえに使う食事 (taste.serve の meal) を返す. 傷んでいれば出来ばえが落ち, 失敗の扱い."""
        now = now or time.time()
        e = self.stock_find(sid)
        if int(e.get("n", 0)) <= 0:
            raise ValueError("家にその作り置きはありません")
        bad = self._age(e, now) >= float(e["keep"])
        cold = not self.can_heat()
        meal = {"did": e["did"], "koi": 0, "kara": 0, "cold": cold,
                "q": round(float(e["q"]) * STOCK_Q * (0.6 if bad else 1.0) * (COLD_Q if cold else 1.0), 3),
                "fail": bool(e.get("fail")) or bad, "stock": True, "two": int(e["n"]) >= 2}
        if meal["two"]:
            r = self._eat_stock_at(e, now, cold=cold, share=share)
            meal["you"] = r["text"]
            self.app.solo.note("meal", r["text"], now, id="e%d" % int(now * 1000), icon="🍲", name="作り置き")
        self._stock_take(e, bag=False)
        self.app.home.add(dishes=3 if meal["two"] else 2)
        self.app.life.save_player()
        return meal

    def stock_view(self, now=None):
        now = now or time.time()
        out = []
        for e in sorted(self.rec()["stock"], key=lambda x: x["t"]):
            d = next(x for x in DISHES if x[0] == e["did"])
            out.append({"sid": e["sid"], "name": d[1], "n": int(e.get("n", 0)), "bag": int(e.get("bag", 0)),
                        "word": self.stock_word(e, now), "made": e["t"]})
        return out

    # ------------------------------------------------------------------ 行動パターン (オフライン) の食事
    def routine_meal(self, b, t, out=False):
        """行動パターンの「食事」1 回. 予定どおりにいかないこともある. (書くこと, 食べられたか).
        out: 出先にいるまま (お弁当. S77)."""
        how = b.get("how") or "cook"
        try:
            if how == "bento" and out:                   # 出先でカバンのお弁当 (S77)
                e = self.stock_pick(t, bag=True, home=False)
                if not e:
                    return "お弁当を持っていなかった（食べなかった）", False
                return self._eat_stock_at(e, t, bag=True)["text"], True
            if how in ("cook", "bento"):
                made = self.app.cookby.routine(t)        # 夕飯が同居相手の担当なら, 相手が作ったものを (S72)
                if made:
                    return made, True
                e = self.stock_pick(t, bag=True)         # 作り置きがあれば, 先にそれを (S77. 食材は使わない)
                if e:
                    r = self._eat_stock_at(e, t, bag=not e.get("n"), cold=bool(e.get("n")) and not self.can_heat())
                    self.app.home.add(dishes=3)
                    return r["text"], True
                ok = [d for d in self.dishes(fresh_only=True) if d["ok"]]     # 傷んでいそうな食材は使わない (S83)
                if not ok:
                    meal = next((i for i in ITEM_MEALS if self.app.items.count(i) > 0), None)
                    if meal:                    # 食材がない: 買い置きで済ませる
                        r = self.eat_item_at(meal, t)
                        return "食材がなくて自炊はできず、" + r["text"], True
                    return "食材がなくて、何も作れなかった（食べなかった）", False
                did = self.best_dish(ok)["id"]          # 作る時間ぶん遅れて食べる (S74)
                return self.cook_at(did, t + self.cook_minutes(did) * 60, fresh_only=True)["text"], True
            place = b.get("place") or ("teishoku" if how == "out" else "convenience")
            menu = self.menu(place, t)
            if not menu:
                from .places import open_state
                o = open_state(place, datetime.fromtimestamp(t))
                return "%sは%s（%s）ので、食べなかった" % (self.app.places.label(place), "閉まっていた" if not o["open"] else "やっていなかった",
                                                    o["note"]), False
            ps = self.app.life.player_state()
            afford = [m for m in menu if m["price"] <= ps["money"]]
            if not afford:
                return "お金が足りなくて、%sでは食べられなかった" % self.app.places.label(place), False
            m = random.choice(afford[:2])
            return self.eat_at(m["id"], place, t, log=False)["text"], True
        except ValueError as e:
            return "食べられなかった（%s）" % e, False

    def best_dish(self, ok):
        """作れる献立のうち, いま足りないものを補えるもの (行動パターンの自炊で選ぶ)."""
        n = self.rec()["nutri"]
        easy = [d for d in ok if d["familiar"] or d["gap"] <= 8] or ok       # 普段は, 作り慣れたもの・腕前に合ったものを作る
        if random.random() < 0.4 + 0.5 * self.app.life.skill_soft("budget"):   # 傷みかけの食材を先に使う (やりくりがうまいほど気づく. S83)
            soon = [d for d in easy if d.get("soon")]
            easy = soon or easy
        return max(easy, key=lambda d: (sum((100 - n[k]) * w for k, w in d["nut"].items()) * d.get("factor", 1.0), d["familiar"], -d["gap"]))

    def cook_at(self, did, t, used=None, q_mult=1.0, note="", dirty=True, lots=None, fresh_only=False, eat=True, share=None):
        """自炊して食べる (行動パターンからも. 家にいる扱い. 在席の確かめはしない).
        出来ばえは腕前 (_skill_for: スキル・作り慣れ・初めて) と難しさの差: 届かないほど崩れやすく, 栄養とお腹の入り方が落ちる.
        失敗しても食べられる. 作った回数を数える (作り慣れ).
        used: 料理を始めたときに取り出した食材 (S74. 無ければ, ここで取り出す). q_mult: 早めに切り上げた (出来ばえが少し落ちる).
        dirty: 洗い物を増やす (相手に作ったときは, 「ご飯を作る」の home_dirty で. S55).
        返す値に出来ばえ (q) と失敗 (fail) も入れる (相手の味の手ごたえに使う).
        eat=False: 作るだけ (A87. 作り置きにする). 食べないので, お腹・栄養・食事の記録・傷みで壊すお腹は動かさない."""
        d = next(x for x in DISHES if x[0] == did)
        b = self.rec()
        first = not self._cooked(did)
        eff = self._skill_for(did)
        short = max(0.0, d[3] - eff)                 # 腕前の足りない分
        if used is None:
            used = self.take(did, fresh_only=fresh_only)
            lots = self.last_lots
        prof = _nut_of(used)
        a = assess(did, used)
        q, fail = quality(eff, d[3])
        q *= q_mult * a["factor"]          # 代えた・省いたぶん出来が落ちる (S114)
        bad = bool(self.app.items.lot_bad(lots or [])[1])
        self.app.life.train("cook", 0.6 * (1.3 if first or short > 0 else 1.0))      # 慣れないもの・背伸びしたものほど身につく
        if dirty:
            self.app.home.add(dishes=8)
        b["cooked"][did] = b["cooked"].get(did, 0) + 1
        notes = [note] if note else []
        if first:
            notes.append("作り方を調べながら作った")
        if fail:
            notes.append("うまくいかず、味がいまいちだった" if short > 15 else "少し焦がしてしまった")
        if b["cooked"][did] == FAMILIAR and d[3] > BASIC:
            notes.append("%sは作り慣れてきた" % d[1])
        if a["swapped"]:
            notes.append("主役を代えた")
        if a["skipped"]:
            notes.append("脇を%dつ省いた" % a["skipped"])
        if not eat:
            return {"text": "。".join(["%sを作った" % dish_name(did, used)] + notes), "q": round(q * (0.6 if bad else 1.0), 3), "fail": fail or bad, "bad": bad}
        qe, part, spoil_notes, sick = self.spoil(lots, q)      # 傷んだ食材を使った (S83)
        nutri = {k: 13.0 * w * qe * (0.8 if fail else 1.0) * part for k, w in prof.items()}
        notes += spoil_notes
        r = self._eat(t, "cook", dish_name(did, used), nutri, fill(prof, fail) * min(1.0, q_mult + 0.05) * part, note="。".join(notes), share=share)
        self._sick(t, sick, r)
        return dict(r, q=round(q * (0.6 if bad else 1.0), 3), fail=fail or bad, bad=bad)

    def eat_made(self, t, label, did, q, fail, used=None, note="", lots=None, share=None):
        """誰かが作ってくれた献立を食べる (S72): 出来ばえ q・失敗 fail は作った人の腕前から (quality). used: 使った食材
        (無ければ献立の枠の最初の候補で栄養を見る). 作り慣れ・料理のスキルは動かない (作ったのはあなたではない)."""
        d = next(x for x in DISHES if x[0] == did)
        prof = _nut_of(used or [slot_want(s)[0] for s in d[2]])
        q, part, notes, sick = self.spoil(lots, q)              # 気づかずに傷んだ食材を使っていた (S83)
        nutri = {k: 13.0 * w * q * (0.8 if fail else 1.0) * part for k, w in prof.items()}
        r = self._eat(t, "made", label, nutri, fill(prof, fail) * part, note="。".join(x for x in [note] + notes if x), share=share)
        return self._sick(t, sick, r)

    def eat_item_at(self, iid, t):
        self.app.items.add(iid, -1)
        from .items import CATALOG
        nutri, full = ITEM_MEALS[iid]
        return self._eat(t, "item", CATALOG[iid]["name"], nutri, full)

    # ------------------------------------------------------------------ 画面
    @staticmethod
    def hunger_word(s):
        return "お腹がぺこぺこ" if s < 10 else "お腹がすいた" if s < 30 else "少し小腹がすいた" if s < 50 else \
            "お腹は落ち着いている" if s < 85 else "お腹いっぱい"

    def nutri_words(self):
        """数日分の偏りを, 自覚できる言葉で (はっきりした不足だけ)."""
        n = self.rec()["nutri"]
        out = []
        for k in NUTRI:
            if n[k] < 15:
                out.append("%sがかなり足りていない気がする" % NUTRI_LABEL[k])
            elif n[k] < 35:
                out.append("%sが足りていない気がする" % NUTRI_LABEL[k])
        return out

    def view(self, now=None):
        now = now or time.time()
        b = self.rec()
        place = self.here(now)
        items = [{"id": i, "name": self.app.items.catalog_name(i), "count": self.app.items.count(i)} for i in ITEM_MEALS
                 if self.app.items.count(i) > 0]
        last = b["meals"][-1] if b["meals"] else None
        hl = b["health"]
        health = {"level": int(hl["level"]), "word": HEALTH_WORD[int(hl["level"])], "since": hl.get("since"),
                  "medicine": self.app.items.count(MEDICINE), "med": hl.get("med_until", 0) > now}
        ex = b["exercise"]
        health["exercise"] = "体がなまっている気がする" if b.get("lazy_days", 0) >= 3 else \
            "最近あまり体を動かしていない" if ex < EXERCISE_LOW else "体が軽い。続けて動いているおかげだ" if b.get("fit_days", 0) >= 5 else \
            "よく体を動かしている" if ex > EXERCISE_FIT else ""
        health["cap"] = round(self.stamina_cap())
        health["clean"] = self.clean_word(b["clean"])
        return {"health": health, "hunger": self.hunger_word(b["satiety"]), "satiety_low": b["satiety"] < 30, "nutri": self.nutri_words(),
                "home": self.at_home(now), "theirs": self.at_theirs(now), "dishes": self.dishes(), "items": items, "stock": self.stock_view(now), "stock_max": STOCK_MAX,
                "place": place, "place_label": self.app.places.label(place) if place else "",
                "menu": self.menu(place, now) if place else [],
                "dine_ok": place in EAT_OUT_PLACES, "crowd_word": self.app.dine.wait_word(place, now) if place in EAT_OUT_PLACES else "",
                "last": {"t": last["t"], "label": last["label"]} if last else None}
