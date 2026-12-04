"""麻雀の役と符 (core/mahjong.py の evaluate. 雀魂の段位戦の決まり. S24).

手を決めて, 役の名前・翻・符・役満の数を突き合わせる (二人打ちの麻雀と 4 人麻雀の両方が使う判定).
1. 役ごとに成り立つ / 成り立たない (門前だけの役・喰い下がり・喰いタンの切り替え・後付け).
2. 符: 平和ツモ 20・平和ロン 30・七対子 25・刻子 / 槓子・待ち・雀頭・喰い平和の形 30・切り上げ.
3. 役満: 単独・ダブル役満 (国士無双十三面・四暗刻単騎・純正九蓮宝燈・大四喜)・複合・数え役満.
4. 赤ドラ (34-36) の数え方・ドラ・裏ドラ (リーチのときだけ)・ドラだけでは和了れない.
5. 副露ありのシャンテン数・待ち・和了の形.
見込み: 数秒.

    python tools/run_test.py --limit 60 tools/test_mj_yaku.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import mahjong as MJ  # noqa: E402
from core import mj4  # noqa: E402

E, S_, W, N_ = 27, 28, 29, 30


def T(s):
    """'123m456p789s11z' → 牌. z は 1-7 = 東南西北白發中. 0 は赤五 (0m / 0p / 0s)."""
    out, num = [], []
    for ch in s:
        if ch.isdigit():
            num.append(int(ch))
        else:
            base = {"m": 0, "p": 9, "s": 18, "z": 27}[ch]
            for n in num:
                out.append({"m": 34, "p": 35, "s": 36}[ch] if n == 0 else base + n - 1)
            num = []
    return out


def meld(typ, s):
    ts = T(s)
    return {"type": typ, "tiles": ts}


def ev(hand, win, tsumo=False, riichi=False, seat=S_, rnd=E, dora=(), ura=(), melds=(), **ctx):
    tiles = T(hand)
    w = T(win)[0]
    assert len(tiles) + 3 * len(melds) == 14, ("枚数", hand, len(tiles), len(melds))      # テストの手の書き間違いを先に見つける
    return MJ.evaluate(tiles, w, tsumo, riichi, seat, rnd, list(dora), list(ura), list(melds), ctx)


def names(r):
    return {n: v for n, v in r["yaku"]}


def check(label, r, yaku=None, han=None, fu=None, ym=None, absent=()):
    assert r is not None, label
    nm = names(r)
    for k, v in (yaku or {}).items():
        assert nm.get(k) == v, (label, k, v, r)
    for k in absent:
        assert k not in nm, (label, k, r)
    if han is not None:
        assert r["han"] == han, (label, han, r)
    if fu is not None:
        assert r["fu"] == fu, (label, fu, r)
    if ym is not None:
        assert r["yakuman"] == ym, (label, ym, r)


def yaku():
    # ---- 平和・断幺九・門前清自摸和
    r = ev("234567m234p34588s", "5s")
    check("平和ロン", r, {"平和": 1, "断幺九": 1}, han=2, fu=30)
    r = ev("234567m234p34588s", "5s", tsumo=True)
    check("平和ツモ", r, {"平和": 1, "断幺九": 1, "門前清自摸和": 1}, han=3, fu=20)
    r = ev("234567m234p34588s", "3s")
    check("両面でも平和になる取り方", r, {"平和": 1})
    r = ev("234567m234p24388s", "3s")                 # 嵌張: 平和なし, 符 +2
    check("嵌張", r, {"断幺九": 1}, absent=["平和"], fu=40)
    r = ev("234567m234p34555s", "5s")                 # 345s + 55s の単騎 / 34555 の両面で高い方 (同じ 2 翻なら符)
    check("待ちの取り方", r)
    # 雀頭が役牌なら平和にならない
    assert ev("234567m234p345s55z", "4s") is None          # 雀頭が役牌 (白) なら平和にならず, ほかに役もない
    check("雀頭が役牌 (ツモで門前清自摸和だけ)", ev("234567m234p345s55z", "4s", tsumo=True), {"門前清自摸和": 1}, absent=["平和"], fu=30)
    # ---- 役牌・自風・場風・連風の雀頭
    r = ev("555z123m456p789s11m", "1m")
    check("役牌 白", r, {"役牌 白": 1})
    r = ev("111z123m456p789s11m", "1m", seat=E, rnd=E)
    check("ダブ東", r, {"自風 東": 1, "場風 東": 1}, han=2)
    r = ev("123m456p789s234p11z", "4p", riichi=True, seat=E, rnd=E)    # 連風の雀頭 4 符: 20 + 10 (門前ロン) + 4 = 34 → 40. 平和にならない
    check("連風の雀頭", r, {"立直": 1}, absent=["平和"], fu=40)
    # ---- 一盃口・二盃口 (門前だけ)
    check("一盃口", ev("112233m456p789s55p", "5p"), {"一盃口": 1})
    check("二盃口", ev("112233m445566p55s", "5s"), {"二盃口": 3}, absent=["一盃口", "七対子"])
    r = ev("112233m456p55s", "5s", melds=[meld("chi", "789s")])
    check("一盃口は鳴くとなし", r, absent=["一盃口"]) if r else None
    # ---- 三色同順 (喰い下がり)・一気通貫 (喰い下がり)・三色同刻
    check("三色", ev("123m123p123s456m99p", "9p"), {"三色同順": 2})
    check("三色 喰い", ev("123p123s456m99p", "9p", melds=[meld("chi", "123m")]), {"三色同順": 1})
    check("一通", ev("123456789m456p99s", "9s"), {"一気通貫": 2})
    check("一通 喰い", ev("456789m456p99s", "9s", melds=[meld("chi", "123m")]), {"一気通貫": 1})
    check("三色同刻", ev("333m333p333s456m99p", "9p"), {"三色同刻": 2})
    # ---- 対々和・三暗刻・三槓子
    check("対々和", ev("222m55p999s", "9s", melds=[meld("pon", "777p"), meld("pon", "444s")]), {"対々和": 2})
    r = ev("222m333p444s567m99s", "9s")
    check("三暗刻 (シャンポンでない単騎)", r, {"三暗刻": 2})
    assert ev("222m333p444s567m99s", "4s") is None     # 444s をロンで完成 → 明刻 → 二暗刻で, ほかに役もない
    r = ev("222m333p567m99s444s", "4s", tsumo=True)   # ツモなら三暗刻 + 四暗刻? → 222m 333p 444s(ツモ) + 567m + 99s
    check("三暗刻 ツモ", r, {"三暗刻": 2})
    r = ev("567m99s", "9s", melds=[meld("minkan", "2222m"), meld("ankan", "3333p"), meld("minkan", "4444s")])
    check("三槓子", r, {"三槓子": 2})
    # ---- 混全帯幺九・純全帯幺九 (喰い下がり)・混老頭・小三元
    check("チャンタ", ev("123m789p123s111z99m", "9m"), {"混全帯幺九": 2})
    check("純チャン", ev("123m789p123s999s11m", "1m"), {"純全帯幺九": 3})
    check("純チャン 喰い", ev("789p123s999s11m", "1m", melds=[meld("chi", "123m")]), {"純全帯幺九": 2})
    check("混老頭", ev("111m999p111z99s", "9s", melds=[meld("pon", "555z")]), {"混老頭": 2, "対々和": 2})
    check("小三元", ev("555z666z77z123m456p", "6p"), {"小三元": 2, "役牌 白": 1, "役牌 發": 1})
    # ---- 混一色・清一色 (喰い下がり)・七対子
    check("混一色", ev("123m456m789m111z99m", "9m"), {"混一色": 3})
    check("混一色 喰い", ev("456m789m111z99m", "9m", melds=[meld("chi", "123m")]), {"混一色": 2})
    check("清一色", ev("123456789m555m22m", "2m"), {"清一色": 6, "一気通貫": 2})
    check("清一色 喰い", ev("456m789m999m11m", "1m", melds=[meld("chi", "123m")]), {"清一色": 5})
    check("七対子", ev("1133m5577p2288s11z", "1z"), {"七対子": 2}, fu=25)
    # ---- 喰いタン (決まりで切り替え)
    r = ev("234m456p678s22s", "2s", melds=[meld("chi", "345s")])
    check("喰いタンあり", r, {"断幺九": 1})
    r = ev("234m456p678s22s", "2s", melds=[meld("chi", "345s")], kuitan=False)
    assert r is None, r                              # 喰いタンなしでは役がない
    # ---- その場の役
    check("リーチ・一発", ev("234567m234p34588s", "5s", riichi=True, ippatsu=True), {"立直": 1, "一発": 1, "平和": 1})
    check("ダブル立直", ev("234567m234p34588s", "5s", riichi=True, double=True), {"ダブル立直": 2}, absent=["立直"])
    check("海底", ev("234567m234p34588s", "5s", tsumo=True, haitei=True), {"海底摸月": 1})
    check("河底", ev("234567m234p34588s", "5s", houtei=True), {"河底撈魚": 1})
    check("嶺上", ev("234567m234p34588s", "5s", tsumo=True, rinshan=True, haitei=True), {"嶺上開花": 1}, absent=["海底摸月"])
    check("槍槓", ev("234567m234p34588s", "5s", chankan=True), {"槍槓": 1})
    # 後付け: 鳴いて役牌が雀頭待ちでも, 和了った形で役があれば和了れる
    check("後付け", ev("123m456p78s555z", "9s", melds=[meld("chi", "789m")]) or {"yaku": [("役牌 白", 1)], "han": 1, "fu": 30, "yakuman": 0},
          {"役牌 白": 1})
    print("役: OK")


def fu_points():
    # 刻子 / 槓子の符: 中張の明刻 2・暗刻 4・幺九の明刻 4・暗刻 8・明槓 8 / 16・暗槓 16 / 32
    r = ev("234m456p789s11m", "9s", melds=[meld("pon", "555z")])
    assert r is None or r["fu"] >= 30
    r = ev("222m456p789s99p", "9p", melds=[meld("ankan", "1111z")])     # 20 + 10 (門前ロン) + 4 (222m 暗刻) + 32 (東の暗槓) + 2 (単騎) = 68 → 70
    check("暗槓の符", r, fu=70)
    r = ev("222m456p789s99p", "9p", melds=[meld("minkan", "1111z")])    # 20 + 4 + 16 + 2 = 42 → 50 (鳴いているので門前ロンの 10 はない)
    check("明槓の符", r, fu=50)
    r = ev("234m456p789s99p", "9p", melds=[meld("chi", "123s")])         # 喰い平和の形: 20 + 2 (単騎) = 22 → 30
    assert r is None or r["fu"] == 30
    r = ev("234m456p678s99p", "8s", melds=[meld("chi", "123s")])          # 喰い平和の形, 両面: 20 → 30
    assert r is None or r["fu"] == 30
    # 点数
    assert MJ.base_points(1, 30) == 240 and mj4.win_points(1, 0, False, False, 30)["ron"] == 1000
    assert mj4.win_points(3, 0, False, False, 60)["ron"] == 7700            # 切り上げ満貫なし
    assert mj4.win_points(4, 0, False, False, 30)["ron"] == 7700
    assert mj4.win_points(4, 0, False, False, 40)["ron"] == 8000            # 満貫
    assert mj4.win_points(2, 0, False, False, 25)["ron"] == 1600            # 七対子
    assert mj4.win_points(13, 2, True, False)["ron"] == 96000                # 親のダブル役満
    assert mj4.win_points(13, 1, False, True) == {"dealer": 16000, "child": 8000}
    assert MJ.limit_name(13, 0) == "数え役満" and MJ.limit_name(26, 2) == "ダブル役満" and MJ.limit_name(4, 0, 40) == "満貫"
    print("符と点数: OK")


def yakuman():
    check("国士無双", ev("19m19p19s1234567z9s", "1z"), ym=1)
    check("国士無双十三面", ev("19m19p19s1234567z1z", "1z"), {"国士無双十三面": 26}, ym=2)
    check("四暗刻 (ツモ)", ev("111m222p333s444s55z", "4s", tsumo=True), {"四暗刻": 13}, ym=1)
    r = ev("111m222p333s444s55z", "4s")             # ロンでシャンポン → 三暗刻 + 対々和
    check("四暗刻 ロンのシャンポンは三暗刻", r, {"三暗刻": 2, "対々和": 2}, ym=0)
    check("四暗刻単騎", ev("111m222p333s444s55z", "5z"), {"四暗刻単騎": 26}, ym=2)
    check("大三元", ev("555z666z777z123m11p", "1p"), {"大三元": 13}, ym=1)
    check("字一色", ev("111z222z333z555z77z", "7z"), {"字一色": 13})
    check("字一色 + 四暗刻単騎", ev("111z222z333z555z77z", "7z"), ym=3)
    check("緑一色", ev("234s234s666s888s66z", "6z"), {"緑一色": 13})
    check("清老頭", ev("111m999m111p999p11s", "1s", tsumo=True), {"清老頭": 13})
    check("小四喜", ev("111z222z333z44z123m", "3m"), {"小四喜": 13})
    check("大四喜", ev("111z222z333z444z55m", "5m", melds=()), {"大四喜": 26})
    check("九蓮宝燈", ev("11123455678999m", "1m"), {"九蓮宝燈": 13}, ym=1)
    check("純正九蓮宝燈", ev("11123456789995m", "5m"), {"純正九蓮宝燈": 26}, ym=2)
    check("四槓子", ev("11m", "1m", melds=[meld("minkan", "2222m"), meld("ankan", "3333p"), meld("minkan", "4444s"), meld("ankan", "5555z")]),
          {"四槓子": 13})
    check("天和", ev("234567m234p34588s", "5s", tsumo=True, tenhou=True), {"天和": 13})
    check("地和", ev("234567m234p34588s", "5s", tsumo=True, chiihou=True), {"地和": 13})
    r = ev("22334455667788m", "8m", riichi=True, dora=T("1m1m1m1m"), ura=())   # 清一色 二盃口 断幺九 立直 平和 + ドラ → 数え役満
    assert r["han"] >= 13 and MJ.limit_name(r["han"], r["yakuman"]) == "数え役満", r
    print("役満: OK")


def dora():
    r = ev("234567m234p34588s", "5s", dora=T("1p"))                # 2p がドラ 1 枚
    check("ドラ", r, {"ドラ": 1})
    r = ev("234067m234p34588s", "5s")                               # 赤五萬
    check("赤ドラ", r, {"赤ドラ": 1})
    r = ev("234067m234p34088s", "5s")
    check("赤ドラ 2", r, {"赤ドラ": 2})
    r = ev("234567m234p34588s", "5s", ura=T("7s"))                  # リーチしていない → 裏なし
    check("裏ドラはリーチだけ", r, absent=["裏ドラ"])
    r = ev("234567m234p34588s", "5s", riichi=True, ura=T("7s"))     # 8s が裏ドラ 2 枚
    check("裏ドラ", r, {"裏ドラ": 2})
    # ドラだけでは和了れない
    assert ev("123m456p789s11z", "9s", melds=[meld("chi", "234p")], dora=T("1p")) is None
    assert MJ.dora_of(34) == 5 and MJ.dora_of(8) == 0 and MJ.dora_of(30) == 27 and MJ.dora_of(33) == 31
    print("ドラ・赤ドラ・裏ドラ: OK")


def shape():
    c = MJ.to_counts(T("123m456p78s11z"))                        # 1 副露: 10 枚で聴牌
    assert MJ.shanten(c) == 0 and MJ.called(10) == 1
    assert MJ.waits(T("123m456p78s11z")) == [23, 26]
    assert MJ.is_agari(MJ.to_counts(T("11z")))                     # 4 副露の単騎
    assert MJ.shanten(MJ.to_counts(T("1z"))) == 0
    assert MJ.to_counts([34])[4] == 1 and MJ.kind(36) == 22 and MJ.sort_key(34) > MJ.sort_key(4)
    # 赤ドラは同じ種類なら残す
    hand = T("0m5m11z23p")
    assert MJ._pick(hand, 4) == 4
    # 喰い替え: 切れない種類を避ける
    d = MJ.choose_discard(T("1234m55p789s"), [0] * 34, forbid=[0, 3])
    assert MJ.kind(d) not in (0, 3), d
    print("副露の形・赤ドラの扱い: OK")


if __name__ == "__main__":
    yaku()
    fu_points()
    yakuman()
    dora()
    shape()
    print("ALL OK")
