"""既存機能の総当たり・境界値 (テストだけ. コードは直さない).

既存テストが画面・対局・実データを通して確かめている所とは別に, 純粋な判定を
入力の全通り / しきいの前後で確かめる:
- ヨット: 出目 6^5 通り × 役 12 通りを独立に書いた数え方と比べる. 上段ボーナス
  62 / 63 の前後, 残す目の全マスク, 役が 1 つだけ空いたシート.
- 花札: 札の構成, 取る判定 (同じ月 0〜3 枚 × 取る相手の指定), 出来役の枚数の
  しきい (光・タネ・タン・カス・赤短/青短・猪鹿蝶・花見/月見), 配り直しの条件.
- 数当て: 秘密 × 言った数 720^2 通り, 答えごとの候補の分割, 有効な数の全通り.
- ローマ字: 表の全かな・全打ち方, 「ん」「っ」の次に来る全かな, 2 かなの全組.
- トランプ/スピード: ポーカーの全手札の役の数 (公表値), ブラックジャックの
  エースの数え方, ババ抜きの組の捨て方, 出せる札の全組, 詰んだときの進み方.
- 家計簿: 丸めの額 × 日数の前後, 書くときの正確/うろ覚えの境 (0・1・2・3・6・7 日,
  やりくり上手かどうか), 小さな出費の境 (-999 / -1000), 記録の上限 (120 日・3000 件),
  家計簿の上限 (400 日), 同じ分を二度書かないこと, 見積もりに入る/入らない分類.

    python tools/test_exhaustive_boundaries.py
"""
import itertools
import os
import random
import sys
from collections import Counter
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import cards as CD, hanafuda as HF, kakeibo as KB, numeron as N, romaji as R, speedcards as SC, yacht as Y  # noqa: E402


# ---------------------------------------------------------------------- ヨット
def yacht_ref(cat, dice):
    """役の点数を, 実装とは別の書き方 (数え上げ) で出す."""
    cnt = Counter(dice)
    total = sum(dice)
    if cat in Y.UPPER:
        face = Y.UPPER.index(cat) + 1
        return face * cnt.get(face, 0)
    if cat == "choice":
        return total
    if cat == "four":
        return total if max(cnt.values()) >= 4 else 0
    if cat == "full":
        return total if sorted(cnt.values()) in ([2, 3], [5]) else 0
    if cat == "sstr":
        return 15 if any(all(f in cnt for f in range(s, s + 4)) for s in (1, 2, 3)) else 0
    if cat == "lstr":
        return 30 if sorted(cnt) in ([1, 2, 3, 4, 5], [2, 3, 4, 5, 6]) else 0
    if cat == "yacht":
        return 50 if len(cnt) == 1 else 0
    raise AssertionError(cat)


def test_yacht():
    n = 0
    for dice in itertools.product(range(1, 7), repeat=5):
        dice = list(dice)
        for cat in Y.CATS:
            assert Y.score(cat, dice) == yacht_ref(cat, dice), (cat, dice)
            n += 1
        # 並び替えても点は同じ (順序に依らない)
        rev = dice[::-1]
        assert all(Y.score(c, rev) == Y.score(c, dice) for c in Y.CATS), dice
    # 知らない役は弾く (黙って 0 にしない)
    for bad in ("", "upper", "yahtzee", None):
        try:
            Y.score(bad, [1, 2, 3, 4, 5])
            raise AssertionError(("知らない役を通した", bad))
        except ValueError:
            pass
    # 上段ボーナスの境: 62 では付かず 63 で付く. 下段は上段に数えない
    for upper in range(0, 106):
        t = Y.totals({"ones": upper, "choice": 7})
        assert t["upper"] == upper and t["bonus"] == (35 if upper >= 63 else 0), upper
        assert t["total"] == upper + 7 + t["bonus"], upper
    assert Y.totals({}) == {"upper": 0, "bonus": 0, "total": 0}
    # 残す目の全マスク: 残した所は変わらず, 振り直した所は 1〜6
    random.seed(7)
    for mask in range(32):
        hold = [bool(mask >> i & 1) for i in range(5)]
        for _ in range(20):
            dice = [1, 2, 3, 4, 5]
            out = Y.roll(dice, hold)
            assert len(out) == 5 and all(1 <= d <= 6 for d in out), (hold, out)
            assert all(out[i] == dice[i] for i in range(5) if hold[i]), (hold, out)
    assert all(1 <= d <= 6 for d in Y.roll(None, [False] * 5))
    # 役が 1 つだけ空いていれば, どの出目でもその役を選ぶ
    for cat in Y.CATS:
        sheet = {c: 0 for c in Y.CATS if c != cat}
        for dice in ([1, 1, 1, 1, 1], [1, 2, 3, 4, 6], [6, 6, 6, 6, 5]):
            assert Y.choose_cat(dice, sheet) == cat, (cat, dice)
    print("ヨット: 出目×役 %d 通り・ボーナスの境・残す目 OK" % n)


# ---------------------------------------------------------------------- 花札
def test_hanafuda():
    # 札の構成: 12 か月 × 4 枚, 種類と印の数
    assert len(HF.CARDS) == 48 and len(HF.MONTHS) == 12
    assert Counter(HF.kind(c) for c in range(48)) == {"hikari": 5, "tane": 9, "tan": 10, "kasu": 24}
    assert Counter(HF.mark(c) for c in range(48) if HF.mark(c)) == {
        "aka": 3, "ao": 3, "tsuru": 1, "maku": 1, "cho": 1, "ino": 1,
        "tsuki": 1, "sake": 1, "shika": 1, "rain": 1, "houou": 1}
    for m in range(12):
        assert [HF.month(c) for c in range(m * 4, m * 4 + 4)] == [m] * 4
        assert HF.card_label(m * 4 + 3).startswith(HF.MONTHS[m])

    # 取る判定: 出す札 48 枚 × 同じ月の場札 0〜3 枚の全部分集合 × ほかの月の札 × 指定
    n = 0
    for card in range(48):
        same = [c for c in range(48) if c != card and HF.month(c) == HF.month(card)]
        other = [c for c in range(48) if HF.month(c) != HF.month(card)]
        for r in range(4):
            for picked in itertools.combinations(same, r):
                for extra in ([], [other[0]], other[:5]):
                    field = list(picked) + list(extra)
                    for target in [None, -1, 999] + list(picked) + list(extra):
                        before = list(field)
                        got, nf = HF.capture(card, field, target)
                        assert field == before, "場を書き換えた"
                        # 札は増えも減りもしない (出した札 + 場 = 取った札 + 新しい場)
                        assert Counter(got + nf) == Counter([card] + before), (card, before, target, got, nf)
                        assert len(set(got)) == len(got) and len(set(nf)) == len(nf)
                        if r == 0:
                            assert got == [] and nf == before + [card], (card, before, got, nf)
                        elif r == 1:
                            assert sorted(got) == sorted([card, picked[0]]), (card, before, got)
                        elif r == 3:
                            assert sorted(got) == sorted([card] + list(picked)), (card, before, got)
                        else:
                            assert len(got) == 2 and got[0] == card and got[1] in picked, (card, before, target, got)
                            if target in picked:
                                assert got[1] == target, (card, before, target, got)
                        n += 1
    # 配る: 48 枚が重ならず, 場に同じ月 4 枚は無い
    random.seed(11)
    for _ in range(2000):
        hands, field, deck = HF.deal()
        assert len(hands["p"]) == len(hands["a"]) == len(field) == 8 and len(deck) == 24
        assert sorted(hands["p"] + hands["a"] + field + deck) == list(range(48))
        assert hands["p"] == sorted(hands["p"]) and hands["a"] == sorted(hands["a"])
        assert max(Counter(HF.month(c) for c in field).values()) < 4

    hikari = [c for c in range(48) if HF.kind(c) == "hikari"]
    rain = [c for c in hikari if HF.mark(c) == "rain"][0]
    # 光: 全部分集合 (雨の有無 × 枚数)
    for r in range(6):
        for caps in itertools.combinations(hikari, r):
            want = []
            if r == 5:
                want = [("五光", 10)]
            elif r == 4:
                want = [("雨四光", 7)] if rain in caps else [("四光", 8)]
            elif r == 3 and rain not in caps:
                want = [("三光", 5)]
            assert HF.yaku(list(caps)) == want, (caps, HF.yaku(list(caps)))
    tane = [c for c in range(48) if HF.kind(c) == "tane" and HF.mark(c) not in ("ino", "shika", "cho", "sake")]
    trio = [c for c in range(48) if HF.mark(c) in ("ino", "shika", "cho")]
    # タネ: 4 枚では付かず 5 枚で付き, 増えるごとに 1 点. 猪鹿蝶は 3 枚で付き伸びる
    for k in range(0, len(tane) + 1):
        caps = tane[:k]
        assert HF.yaku(caps) == ([("タネ", 1 + k - 5)] if k >= 5 else []), (k, HF.yaku(caps))
    for k in range(0, len(tane) + 1):
        caps = trio + tane[:k]
        assert HF.yaku(caps) == [("猪鹿蝶", 5 + k)], (k, HF.yaku(caps))
    for missing in trio:            # 猪鹿蝶のどれか 1 枚欠けたら, ふつうのタネとして数える
        caps = [c for c in trio if c != missing] + tane[:3]
        assert HF.yaku(caps) == [("タネ", 1)], (missing, HF.yaku(caps))
    tan_plain = [c for c in range(48) if HF.kind(c) == "tan" and not HF.mark(c)]
    aka = [c for c in range(48) if HF.mark(c) == "aka"]
    ao = [c for c in range(48) if HF.mark(c) == "ao"]
    for k in range(0, len(tan_plain) + 1):
        caps = tan_plain[:k]
        assert HF.yaku(caps) == ([("タン", 1 + k - 5)] if k >= 5 else []), (k, HF.yaku(caps))
    for a in range(4):
        for b in range(4):
            for k in range(0, len(tan_plain) + 1):
                caps = aka[:a] + ao[:b] + tan_plain[:k]
                tan = a + b + k
                if a == 3 and b == 3:
                    want = [("赤短・青短", 10 + tan - 6)]
                elif a == 3:
                    want = [("赤短", 5 + tan - 3)]
                elif b == 3:
                    want = [("青短", 5 + tan - 3)]
                elif tan >= 5:
                    want = [("タン", 1 + tan - 5)]
                else:
                    want = []
                assert HF.yaku(caps) == want, (a, b, k, HF.yaku(caps))
    kasu = [c for c in range(48) if HF.kind(c) == "kasu"]
    sake = [c for c in range(48) if HF.mark(c) == "sake"][0]
    # カス: 9 枚では付かず 10 枚で付く. 盃はカス 1 枚分にも数える
    for k in range(0, len(kasu) + 1):
        assert HF.yaku(kasu[:k]) == ([("カス", 1 + k - 10)] if k >= 10 else []), k
        caps = kasu[:k] + [sake]
        got = [y for y in HF.yaku(caps) if y[0] == "カス"]
        assert got == ([("カス", 1 + k + 1 - 10)] if k + 1 >= 10 else []), (k, HF.yaku(caps))
    # 花見・月見: 盃と幕 / 月の両方が要る (片方だけでは付かない)
    maku = [c for c in range(48) if HF.mark(c) == "maku"][0]
    tsuki = [c for c in range(48) if HF.mark(c) == "tsuki"][0]
    for caps, want in (([sake], []), ([maku], []), ([tsuki], []),
                       ([sake, maku], [("花見で一杯", 5)]), ([sake, tsuki], [("月見で一杯", 5)]),
                       ([sake, maku, tsuki], [("花見で一杯", 5), ("月見で一杯", 5)])):
        assert HF.yaku(caps) == want, (caps, HF.yaku(caps))
    # 全部取れば点は役の合計と一致する
    assert HF.points(list(range(48))) == sum(p for _, p in HF.yaku(list(range(48))))
    assert HF.points([]) == 0 and HF.yaku([]) == []
    print("花札: 取る判定 %d 通り・出来役の境・配り 2000 回 OK" % n)


# ---------------------------------------------------------------------- 数当て
def test_numeron():
    assert len(N.ALL) == 720 and len(set(N.ALL)) == 720 and all(N.valid(s) for s in N.ALL)
    # 有効な数: 数字だけの文字列を長さ 0〜4 で全通り + 数字でないもの
    for length in range(5):
        for tup in itertools.product("0123456789", repeat=length):
            s = "".join(tup)
            assert N.valid(s) == (length == 3 and len(set(s)) == 3), s
    for bad in (None, 123, 12.3, "12a", " 123", "123 ", "", "112", "000"):
        assert not N.valid(bad), bad
    # ヒット・ブロー: 全通り. 対称で, (2, 1) は起こらず, 合計は 3 以下
    seen = Counter()
    for secret in N.ALL:
        for guess in N.ALL:
            h, b = N.hb(secret, guess)
            assert (h, b) == N.hb(guess, secret), (secret, guess)
            assert 0 <= h <= 3 and 0 <= b <= 3 and h + b <= 3 and (h, b) != (2, 1), (secret, guess, h, b)
            assert (h == 3) == (secret == guess), (secret, guess)
            seen[(h, b)] += 1
    assert sum(seen.values()) == 720 * 720
    # 答えごとの候補: どの数を言っても, 答えの振り分けで候補が漏れなく分かれる
    for guess in N.ALL:
        parts = {}
        for secret in N.ALL:
            parts.setdefault(N.hb(secret, guess), []).append(secret)
        assert sum(len(v) for v in parts.values()) == 720
        for ans, want in parts.items():
            assert N.candidates([(guess, ans[0], ans[1])]) == want, (guess, ans)
        # 起こらない答えでは候補は空
        assert N.candidates([(guess, 2, 1)]) == []
    # 矛盾する手がかり・当たった手がかり
    assert N.candidates([]) == N.ALL
    assert N.candidates([("012", 3, 0)]) == ["012"]
    assert N.candidates([("012", 3, 0), ("345", 3, 0)]) == []
    assert N.candidates([("012", 0, 0), ("012", 1, 0)]) == []
    # 残る候補の見込み: 定義どおり (答えごとの候補数の二乗和 / 候補数)
    for guess in ("012", "345", "987"):
        groups = Counter(N.hb(c, guess) for c in N.ALL)
        assert abs(N.expected_left(guess, N.ALL) - sum(v * v for v in groups.values()) / 720.0) < 1e-9
    assert N.expected_left("012", ["012"]) == 1.0
    # AI の一手: 強さ・読み違えの境でも, 有効な数を言い, 言った数を繰り返さない
    for strength in (0.0, 0.5, 1.0):
        for err in (0.0, 1.0):
            for seed in range(30):
                rng = random.Random(seed)
                secret = rng.choice(N.ALL)
                hist = []
                for _ in range(12):
                    guess, left = N.ai_guess(hist, strength, err, rng)
                    assert N.valid(guess) and guess not in [g for g, _, _ in hist], (strength, err, hist, guess)
                    # left は考えた候補の数 (前の手がかりを忘れたときは直近 2 つ分になる)
                    assert 0 <= left <= 720, (hist, left)
                    h, b = N.hb(secret, guess)
                    hist.append((guess, h, b))
                    if h == 3:
                        break
    print("数当て: 720^2 通り・候補の分割・有効な数の全通り OK")
    # 半角でない数字は, 相手の数 (半角) と決して一致しないので有効にしない
    for bad in ("１２３", "١٢٣", "१२३", "²³⁴"):
        assert not N.valid(bad), bad
    # 受け付ける前に直す: 全角の数字と前後の空白だけ半角に寄せる (ほかの文字の数字は寄せない)
    assert N.normalize("１２３") == "123" and N.valid(N.normalize(" １２３ "))
    for bad in ("١٢٣", "१२३", "²³⁴", None, ""):
        assert not N.valid(N.normalize(bad)), bad


# ---------------------------------------------------------------------- ローマ字
def test_romaji():
    # 表の全かな: どの打ち方でも打ち終えられ, 途中までも受け付ける. 余分な字は付かない
    for kana, ways in R.TABLE.items():
        for way in ways:
            assert R.complete(kana, way), (kana, way)
            assert all(R.accepts(kana, way[:i]) for i in range(len(way) + 1)), (kana, way)
            assert not R.complete(kana, way + "a"), (kana, way)
            assert not R.accepts(kana, way + "a"), (kana, way)
        guide = R.guide(kana)
        assert guide and R.complete(kana, guide), (kana, guide)
        assert R.typeable(kana), kana
    # 2 かなの全組: 見本が必ず打ち終えられる形で出る
    keys = list(R.TABLE) + ["ん"]
    for a in keys:
        for b in keys:
            kana = a + b
            guide = R.guide(kana)
            assert guide and R.complete(kana, guide), (kana, guide)
            assert R.typeable(kana), kana
    # 「ん」の次: 母音・や行・な行・「ん」・末尾では n 一つは不可, それ以外は可
    for nxt in keys:
        kana = "ん" + nxt
        single = R.complete(kana, "n" + R.guide(nxt))
        heads = {r[0] for r, _ in R.options(nxt, 0)}
        assert single == (not heads & set("aiueoyn")), (kana, single, heads)
        assert R.complete(kana, "nn" + R.guide(nxt)) and R.complete(kana, "xn" + R.guide(nxt)), kana
    assert not R.complete("ん", "n") and R.complete("ん", "nn") and R.complete("ん", "xn")
    # 「っ」の次: 次の子音を重ねる打ち方が効くのは, 次が母音・な行でないときだけ
    for nxt in keys:
        if nxt == "っ":
            continue
        kana = "っ" + nxt
        guide = R.guide(nxt)
        # 次の打ち方の頭の子音を重ねられるか (母音・な行の頭は重ねられない)
        ways = [r for r, _ in R.options(nxt, 0)]
        doubled = any(R.complete(kana, r[0] + r) for r in ways if r[0].isalpha())
        heads = {r[0] for r in ways if r[0].isalpha()}
        assert doubled == bool(heads - set("aiueon")), (kana, doubled, heads)
        for way in R.TABLE["っ"]:
            assert R.complete(kana, way + guide), (kana, way)
    # 正規化: カタカナはひらがな, 全角英数は半角小文字, 空白は除く
    assert R.normalize("カタカナ　ＡＢ１") == "かたかなab1"
    assert R.normalize("") == "" and R.normalize(None) == "" and R.normalize(" 　") == ""
    for kana in R.TABLE:
        kata = "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in kana)
        assert R.normalize(kata) == kana, (kana, kata, R.normalize(kata))
    # 打てない読み・空の読み
    for bad in ("", " ", "漢字", "あ漢", "🙂"):
        assert not R.typeable(bad), bad
    # 打ち間違いは数えて入れない. 見本は打った分に続く / 合わなければ None
    assert R.replay("さかな", "sakana") == ("sakana", 0)
    assert R.replay("さかな", "xsakana") == ("sakana", 1)
    assert R.guide("さかな", "sa") == "sakana" and R.guide("さかな", "sx") is None
    assert R.guide("さかな", "sakana") == "sakana" and R.guide("さかな", "sakanax") is None
    print("ローマ字: 表の全かな・2 かなの全組・ん/っ の次 OK")


# ---------------------------------------------------------------------- トランプ / スピード
def test_cards_speed():
    deck = CD.new_deck(shuffle=False)
    assert len(deck) == 52 and len(set(deck)) == 52
    assert CD.new_deck(jokers=1, shuffle=False)[-1] == CD.JOKER
    assert CD.new_deck(jokers=2, shuffle=False).count(CD.JOKER) == 2
    # ポーカー: 全手札 C(52,5) の役の数が公表値と一致する
    freq = Counter()
    for hand in itertools.combinations(deck, 5):
        cat, _key, name = CD.poker_eval(list(hand))
        assert name == CD.POKER_NAMES[cat]
        freq[cat] += 1
    assert freq == {0: 1302540, 1: 1098240, 2: 123552, 3: 54912, 4: 10200,
                    5: 5108, 6: 3744, 7: 624, 8: 36, 9: 4}, freq
    # 役の強弱と同役の比較: 逆向きに比べると符号が反転し, 自分とは引き分け
    hands = [["AS", "KS", "QS", "JS", "TS"], ["5S", "4S", "3S", "2S", "AS"],
             ["9S", "9H", "9D", "9C", "2S"], ["9S", "9H", "9D", "2C", "2S"],
             ["2S", "5S", "7S", "9S", "KS"], ["5S", "4H", "3D", "2C", "AS"],
             ["AS", "AH", "AD", "5C", "2S"], ["AS", "AH", "5D", "5C", "2S"],
             ["AS", "AH", "5D", "4C", "2S"], ["AS", "KH", "5D", "4C", "2S"]]
    cats = [CD.poker_eval(h)[0] for h in hands]
    assert cats == list(range(9, -1, -1)), cats
    for a in hands:
        assert CD.poker_compare(a, a) == 0
        for b in hands:
            assert CD.poker_compare(a, b) == -CD.poker_compare(b, a), (a, b)
            assert (CD.poker_compare(a, b) > 0) == (CD.poker_eval(a)[:2] > CD.poker_eval(b)[:2])
    # ブラックジャック: ランクの多重集合 (0〜8 枚) で, エースを 1/11 の全割当てと比べる
    for size in range(9):
        for ranks in itertools.combinations_with_replacement(CD.RANKS, size):
            hand = [r + "S" for r in ranks]
            totals = []
            for ace_vals in itertools.product((1, 11), repeat=ranks.count("A")):
                total, ai = 0, 0
                for r in ranks:
                    if r == "A":
                        total += ace_vals[ai]
                        ai += 1
                    elif r in "TJQK":
                        total += 10
                    else:
                        total += int(r)
                totals.append(total)
            want = max([t for t in totals if t <= 21], default=min(totals))
            assert CD.bj_value(hand) == want, (hand, CD.bj_value(hand), want)
            assert CD.bj_natural(hand) == (size == 2 and want == 21), hand
    # ババ抜き: ランクごとの枚数 0〜4 の全組で, 組を捨てた残りが合う (ジョーカーは残る)
    random.seed(5)
    for counts in itertools.product(range(5), repeat=4):
        hand = []
        for rank, count in zip("A234", counts):
            hand += [rank + s for s in CD.SUITS[:count]]
        hand.append(CD.JOKER)
        out, removed = CD.remove_pairs(list(hand))
        assert Counter(c[0] for c in out if c != CD.JOKER) == \
            Counter({r: c % 2 for r, c in zip("A234", counts) if c % 2}), (counts, out)
        assert out.count(CD.JOKER) == 1
        assert sorted(removed) == sorted(r for r, c in zip("A234", counts) for _ in range(c // 2)), counts
        assert len(out) + 2 * len(removed) == len(hand)
    # 神経衰弱: 組の数の境 (13 組まで) と, 同じランクかどうか全組
    for pairs in (0, 1, 12, 13, 14, 100):
        random.seed(pairs)
        d = CD.concentration_deck(pairs)
        assert len(d) == 2 * min(pairs, 13), (pairs, len(d))
        assert all(n == 2 for n in Counter(c[0] for c in d).values()), (pairs, d)
    for a in deck:
        for b in deck:
            assert CD.same_pair(a, b) == (a[0] == b[0]), (a, b)

    # スピード: 出せる札は全組で「1 つ違い (A と K もつながる)」だけ
    for c in range(52):
        assert SC.rank(c) == c % 13 + 1 and len(SC.name(c)) == 2
        for top in range(52):
            d = abs(SC.rank(c) - SC.rank(top))
            assert SC.fits(c, top) == (d == 1 or d == 12), (c, top)
    assert len({SC.name(c) for c in range(52)}) == 52
    # 配り: 赤 26 枚と黒 26 枚が重ならず, 場札 4 枚ずつ・台札 2 枚
    for seed in range(200):
        st = SC.new(random.Random(seed))
        mine = st["p"]["field"] + st["p"]["stock"]
        hers = st["a"]["field"] + st["a"]["stock"]
        assert sorted(mine + hers + st["center"]) == list(range(52)), seed
        assert all(c // 13 in SC.RED for c in mine) and all(c // 13 in SC.BLACK for c in hers), seed
        assert len(st["p"]["field"]) == len(st["a"]["field"]) == 4 and len(st["center"]) == 2
        assert SC.left(st, "p") == 25 and SC.left(st, "a") == 25
    # 出す: 出せる札だけ出せて, 山から補う / 山が無ければ場札が空く. 出せない札は状態を変えない
    for stock in ([10], []):
        st = {"p": {"field": [0, None, 25, 38], "stock": list(stock)},
              "a": {"field": [13, 26, 39, 1], "stock": []},
              "center": [12, 24], "log": [], "speeds": 0}   # 台札は K と Q
        assert SC.playable(st, "p") == [(0, 0), (2, 1), (3, 1)], SC.playable(st, "p")
        before = (list(st["center"]), list(st["p"]["field"]), list(st["p"]["stock"]))
        try:
            SC.play(st, "p", 1, 0)
            raise AssertionError("空の場札を出せた")
        except ValueError:
            pass
        try:
            SC.play(st, "p", 0, 1)
            raise AssertionError("1 つ違いでない札を出せた")
        except ValueError:
            pass
        assert (st["center"], st["p"]["field"], st["p"]["stock"]) == before
        SC.play(st, "p", 0, 0)
        assert st["center"][0] == 0 and st["p"]["field"][0] == (10 if stock else None)
        assert SC.left(st, "p") == (3 if stock else 2)
    # 詰んだとき: 山があれば山から, 無ければ場札から, どちらも無ければそのまま
    for p_stock, a_stock in (([3], [16]), ([], []), ([3], []), ([], [16])):
        st = {"p": {"field": [0, None, None, None], "stock": list(p_stock)},
              "a": {"field": [13, None, None, None], "stock": list(a_stock)},
              "center": [6, 19], "log": [], "speeds": 0}
        before = SC.left(st, "p") + SC.left(st, "a")
        SC.speed(st)
        assert st["speeds"] == 1
        # 両側とも 1 枚ずつ台札へ出すので, 手元は 2 枚減る (古い台札は捨てられる)
        assert SC.left(st, "p") + SC.left(st, "a") == before - 2
        assert st["center"][0] == (3 if p_stock else 0)
        assert st["center"][1] == (16 if a_stock else 13)
    # 速さの境: 体力・眠気・機嫌の端でも 0.05〜1 に収まり, 良いほど速い
    for energy in (0, 50, 100):
        for sleepiness in (0, 50, 100):
            for mood in (0, 50, 100):
                q = SC.quickness({"energy": energy, "sleepiness": sleepiness, "mood": mood})
                assert 0.05 <= q <= 1.0, (energy, sleepiness, mood, q)
    assert SC.quickness({"energy": 100, "sleepiness": 0, "mood": 100}) > \
        SC.quickness({"energy": 0, "sleepiness": 100, "mood": 0})
    assert SC.quickness({}) == SC.quickness({"energy": 70, "sleepiness": 0, "mood": 50})
    class _Rng:
        def __init__(self, v):
            self.v = v

        def uniform(self, a, b):
            return a + (b - a) * self.v

        def random(self):
            return self.v

        def choice(self, xs):
            return xs[0]
    for quick in (0.0, 0.5, 1.0):
        lo, hi = SC.delay(quick, _Rng(0.0)), SC.delay(quick, _Rng(1.0))
        assert 0 < lo < hi, (quick, lo, hi)
    assert SC.delay(1.0, _Rng(0.5)) < SC.delay(0.0, _Rng(0.5))
    # 進み方: 予定の時刻前は動かず, 詰んでいれば数えてから「スピード！」, 終わっていれば動かない
    st = {"p": {"field": [0, None, None, None], "stock": []},
          "a": {"field": [13, None, None, None], "stock": []},
          "center": [6, 19], "log": [], "speeds": 0, "ai_next": 100.0}
    assert SC.advance(st, 99.0, 0.5, _Rng(0.5)) == [] and st["speeds"] == 0
    assert SC.advance(st, 100.0, 0.5, _Rng(0.5)) == ["count"], st
    assert st["speed_at"] == 100.0 + SC.SPEED_WAIT
    assert SC.advance(st, 102.0, 0.5, _Rng(0.5)) == []
    assert SC.advance(st, 103.0, 0.5, _Rng(0.5)) == ["speed"], st
    assert st["speeds"] == 1 and st["speed_at"] is None
    st["over"] = "win"
    assert SC.advance(st, 1000.0, 0.5, _Rng(0.5)) == []
    print("トランプ/スピード: ポーカー全手札・ブラックジャック・出せる札の全組 OK")


# ---------------------------------------------------------------------- 家計簿
class _Life:
    def __init__(self, skill=0.0):
        self.ps = {"money": 123456, "debt": 0}
        self.skill = skill
        self.trained = []
        self.saved = 0

    def player_state(self):
        return self.ps

    def skill_soft(self, _name):
        return self.skill

    def train(self, name, amount):
        self.trained.append((name, amount))

    def save_player(self):
        self.saved += 1

    def econ(self):
        return {"home_cost_per_month": 60000, "living_cost_per_day": 3000,
                "debt_interest_per_month": 0.015, "player_daily_income": 1000}


class _App:
    def __init__(self, skill=0.0, quals=0.0):
        self.life = _Life(skill)
        self.chars = {}
        self.bonds = type("B", (), {"living": lambda self: None})()
        self.quals = type("Q", (), {"kakeibo": lambda self: quals})()


def _at(day_offset, now):
    return (now - timedelta(days=day_offset)).timestamp()


def test_kakeibo():
    # 丸め: 額の境 × 日数の境. 符号は変わらず, 0 にはならず, 刻みの倍数になる
    for age in (0, 1, 2, 6, 7, 30):
        for amount in range(-20000, 20001, 37):
            if not amount:
                continue
            r = KB._round(amount, age)
            step = 1000 if age >= 7 or abs(amount) >= 10000 else 500 if abs(amount) >= 1000 else 100
            assert r % step == 0 and r != 0 and (r > 0) == (amount > 0), (age, amount, r)
            if abs(amount) * 2 < step:
                # 刻みの半分より小さい額も 0 にはせず, 符号の向きに 1 刻みにする
                assert r == (step if amount > 0 else -step), (age, amount, r)
            else:
                assert abs(r - amount) <= step // 2, (age, amount, r)
    # 刻みの境そのもの
    assert KB._round(999, 0) == 1000 and KB._round(1000, 0) == 1000
    assert KB._round(9999, 0) == 10000 and KB._round(10000, 0) == 10000
    assert KB._round(499, 7) == 1000 and KB._round(-499, 7) == -1000

    now = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
    now_t = now.timestamp()
    # 記録: 0 円は残らない, 知らない分類は「その他」, 小数は切り捨て
    app = _App()
    k = KB.Kakeibo(app)
    k.add(now_t, 0, "food")
    k.add(now_t, -100.9, "知らない分類", "x")
    k.add(now_t, 200.9, "income")
    raw = k.rec()["raw"]
    assert [(x["a"], x["c"]) for x in raw] == [(-100, "other"), (200, "income")], raw
    # 記録の上限: 120 日より古い分は, 次に足したときに落ちる (add は実時刻で切る)
    import time as _time
    real_now = _time.time()
    app = _App()
    k = KB.Kakeibo(app)
    k.rec()["raw"] = [{"t": real_now - KB.RAW_DAYS * 86400 - 3600, "a": -1, "c": "food", "n": "古い"},
                      {"t": real_now - KB.RAW_DAYS * 86400 + 3600, "a": -2, "c": "food", "n": "境"}]
    k.add(real_now, -5, "food", "新しい")
    assert [x["n"] for x in k.rec()["raw"]] == ["境", "新しい"], k.rec()["raw"]
    # 件数の上限: 3000 件まで (古い方から落ちる)
    k.rec()["raw"] = [{"t": real_now, "a": -1, "c": "food", "n": str(i)} for i in range(3001)]
    k.add(real_now, -5, "food", "新しい")
    assert len(k.rec()["raw"]) == 3000 and k.rec()["raw"][-1]["n"] == "新しい", len(k.rec()["raw"])
    assert k.rec()["raw"][0]["n"] == "2", k.rec()["raw"][0]

    # 書く: 日数の境ごとに正確 / 丸まる / 小さな出費がまとまる / 備考が消える
    # (書き漏らしのくじを避けるため, 7 日以上前は固定費と大きな額で見る)
    for skill, sharp_age in ((0.0, 2), (0.5, 3), (1.0, 3)):
        for age in (0, 1, 2, 3, 6, 7, 14):
            app = _App(skill=skill)
            k = KB.Kakeibo(app)
            k.add(_at(age, now), -1234, "food", "食材")
            k.add(_at(age, now) - 60, -999, "food", "小さな出費")
            k.add(_at(age, now) - 120, -1000, "food", "境の出費")
            k.add(_at(age, now) - 180, 5000, "income", "給料")
            k.add(_at(age, now) - 240, -60000, "fixed", "家賃")
            random.seed(3)
            # 7 日以上前の書き漏らしはくじなので, 残った分だけを確かめる
            r = k.write(now_t)
            book = k.rec()["book"]
            assert len(book) == 1 and r["days"] == [book[0]["day"]], (skill, age, r, book)
            items = book[0]["items"]
            fuzzy = age >= sharp_age
            assert book[0]["fuzzy"] == (age >= 2), (skill, age, book)
            fixed = [x for x in items if x["c"] == "fixed"]
            assert fixed and fixed[0]["a"] == -60000, (skill, age, items)   # 固定費は丸まらない・漏れない
            assert fixed[0]["approx"] == fuzzy, (skill, age, fixed)
            income = [x for x in items if x["c"] == "income"]
            if income:      # 収入は小さな出費としてまとめられない
                assert income[0]["a"] == (KB._round(5000, age) if fuzzy else 5000), (skill, age, income)
            small = [x for x in items if x["n"] == "こまごました出費"]
            if fuzzy and age < 7:
                assert len(small) == 1 and small[0]["a"] == KB._round(-999, age), (skill, age, items)
                assert not any(x["a"] == -999 for x in items), (skill, age, items)
                # -1000 は「小さな出費」の境の外なので, そのまま 1 件で残る
                assert any(x["a"] == -1000 and x["c"] == "food" for x in items), (skill, age, items)
            if not fuzzy:
                assert not small and all(not x["approx"] for x in items), (skill, age, items)
                assert any(x["a"] == -999 for x in items) and any(x["a"] == -1234 for x in items), (skill, age, items)
            # 備考は 7 日以上前で消える (残った分について)
            for x in items:
                if age >= 7 and x["n"] != "こまごました出費":
                    assert x["n"] == "", (skill, age, x)
            # 同じ分を二度書かない. 新しい出入りだけが足される
            n0 = sum(len(b["items"]) for b in k.rec()["book"])
            k.write(now_t)
            assert sum(len(b["items"]) for b in k.rec()["book"]) == n0, (skill, age)
            k.add(now_t, -500, "eatout", "定食")
            k.write(now_t)
            assert sum(len(b["items"]) for b in k.rec()["book"]) == n0 + 1, (skill, age)
    # 未来の出入りは書かない
    app = _App()
    k = KB.Kakeibo(app)
    k.add(now_t + 86400, -500, "food", "未来")
    r = k.write(now_t)
    assert r["days"] == [] and not k.rec()["book"], r
    k.write(now_t + 86400)
    assert len(k.rec()["book"]) == 1
    # 家計簿の上限: 400 日ぶんまで (古い日から落ちる)
    app = _App()
    k = KB.Kakeibo(app)
    base = datetime(2024, 1, 1, 12, 0)
    # add は 120 日より古い記録を落とすので, 長い期間の分は記録に直接置く
    k.rec()["raw"] = [{"t": (base + timedelta(days=i)).timestamp(), "a": -60000, "c": "fixed", "n": "家賃"}
                      for i in range(KB.BOOK_DAYS + 5)]
    k.write((base + timedelta(days=KB.BOOK_DAYS + 4)).timestamp())
    book = k.rec()["book"]
    assert len(book) == KB.BOOK_DAYS, len(book)
    assert book[0]["day"] == (base + timedelta(days=5)).date().isoformat(), book[0]
    # 見積もり: 30 日の境 (29 日前は入る・30 日前は入らない) と, 入らない分類
    for age, counted in ((0, True), (29, True), (30, False), (60, False)):
        app = _App()
        k = KB.Kakeibo(app)
        day = (now - timedelta(days=age)).date().isoformat()
        k.rec()["book"] = [{"day": day, "fuzzy": False, "written": now_t, "items": [
            {"a": -3000, "c": "food", "n": "", "approx": False},
            {"a": -9000, "c": "fixed", "n": "", "approx": False},
            {"a": -9000, "c": "living", "n": "", "approx": False},
            {"a": -9000, "c": "repay", "n": "", "approx": False},
            {"a": -9000, "c": "invest", "n": "", "approx": False},
            {"a": 50000, "c": "income", "n": "", "approx": False},
            {"a": 9000, "c": "borrow", "n": "", "approx": False}]}]
        v = k.view(now_t)
        if counted:
            assert v["estimate"]["variable"] is not None, (age, v["estimate"])
            lo, hi = v["estimate"]["variable"]
            assert lo <= 3000 <= hi, (age, lo, hi)     # 変動費は食費 3000 だけが元
            assert v["estimate"]["need"][0] <= v["estimate"]["need"][1]
        else:
            assert v["estimate"]["variable"] is None and v["estimate"]["need"] is None, (age, v["estimate"])
        assert v["money"] == 123456 and v["days"][0]["in"] == 59000 and v["days"][0]["out"] == -39000, v["days"]
    print("家計簿: 丸め・日数の境・上限・見積もりの分類 OK")


def main():
    # 落ちた節があっても残りの節は流し, 最後にまとめて落とす
    # (コードは直さない決まりなので, 落ちた所はプルリクに書く)
    failed = []
    for fn in (test_yacht, test_hanafuda, test_numeron, test_romaji, test_cards_speed, test_kakeibo):
        try:
            fn()
        except AssertionError as e:
            import traceback
            traceback.print_exc()
            failed.append("%s: %r" % (fn.__name__, e.args[0] if e.args else e))
            print("NG %s: %r" % (fn.__name__, e.args[0] if e.args else e))
    if failed:
        raise AssertionError("落ちた節: " + " / ".join(failed))
    print("ALL OK")


if __name__ == "__main__":
    main()
