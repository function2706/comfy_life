# -*- coding: utf-8 -*-
"""性格別のセリフを足す: 雨・雪の日に散歩に誘われたときの返事 (walk.wx_rain_or_snow. 1 場面 × 27 性格 = 27 行).
行くことは行く (断るのは体力が無いときの反応のまま). 傘をさして, 近くを少しだけ.

    python tools/add_lines_walk_rain.py        (済んでいれば何もしない)
"""
import io
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = ("walk.wx_rain_or_snow",)

LINES = {
    "amaenbo": ("外、降ってるよ？ ……じゃあ、一本の傘で行こ。そしたらくっついてられるし",),
    "aneki": ("降ってるけど行くの？ しょうがないわね、傘と、足元すべるから気をつけて",),
    "boyish": ("え、この天気で？ まあいっか、傘さしてその辺ぐるっと回ろ",),
    "byoujaku": ("降ってるね……。近くを少しだけなら、大丈夫だと思う。冷えたら言うね",),
    "cool": ("降ってるけど。……まあいい。近くだけね",),
    "fushigi": ("降ってる日の道って、いつもと匂いがちがうよね。傘、持っていこう",),
    "genki": ("よーし、傘持って行こ！ 水たまり、よけながら歩こうね",),
    "hikutsu": ("降ってますけど……{call}が行くなら、行きます。傘、持ちますね",),
    "hitonatsukko": ("じゃあ傘ひとつで、くっついて歩こ。濡れないようにね",),
    "itazura": ("この空の下を散歩？ 物好きだね～。いいよ、傘さして行こ",),
    "jimuteki": ("降っているわね。近所を一回りくらいにしておきましょう。傘を出すわ",),
    "kedakai": ("この空模様で？ ……近くだけよ。傘は{call}が持って",),
    "mukuchi": ("……降ってる。（傘を二本出して、一本をこちらに差し出した）",),
    "ojousama": ("降っているのに？ ……いいわ、傘をさして少しだけね",),
    "osananajimi": ("この天気で？ ま、いっか。傘さして近所ぶらっとしよ",),
    "otokomae": ("足元が悪いな。近くを少し歩くくらいにしよう。傘は持った",),
    "ottori": ("あらぁ、降ってるわねぇ。傘をさして、ゆっくり近くを歩きましょう",),
    "rakuten": ("足元悪いけど、たまにはいいんじゃない？ 傘さして行こ",),
    "rikejo": ("降ってるね。濡れると体が冷えるから、近くを短めにしよう",),
    "sadist": ("降っているのに連れ出すのね。いいわ、傘は{call}が持ちなさい",),
    "seijitsu": ("傘をさして、少し歩くくらいにしましょうか。足元、気をつけてくださいね",),
    "shikkari": ("降ってるぞ。近くを少しだけな。傘、忘れるなよ",),
    "teinei": ("降ってますけど……傘をさして、近くを少しだけなら行きたいです",),
    "tenshin": ("傘に当たる音、聞きながら歩こう！ 長靴も出しちゃお",),
    "tsundere": ("降ってるのに？ ……ちょっとだけなら付き合ってあげる",),
    "uchiki": ("あ、降ってますね……。傘、さして……近くだけ、なら……",),
    "yareyare": ("この天気で散歩ですか。……近くだけですよ。傘、持ってきます",),
}


def main():
    pdir = os.path.join(BASE, "defaults", "personas")
    files = sorted(f for f in os.listdir(pdir) if f.endswith(".json"))
    assert {f[:-5] for f in files} == set(LINES), set(LINES) ^ {f[:-5] for f in files}
    assert all(len(v) == len(KEYS) for v in LINES.values())
    n = 0
    for f in files:
        path = os.path.join(pdir, f)
        src = io.open(path, encoding="utf-8", newline="").read()
        p = json.loads(src)
        add = [(k, v) for k, v in zip(KEYS, LINES[f[:-5]]) if k not in p["lines"]]
        if not add:
            continue
        tail = "\n }\n}"                      # "lines" は最後の塊: 文字として差し込む (ファイルの書式を保つ)
        at = src.rindex(tail)
        assert list(p)[-1] == "lines", f
        ins = "".join(',\n  %s: [\n   %s\n  ]' % (json.dumps(k), json.dumps(v, ensure_ascii=False)) for k, v in add)
        out = src[:at] + ins + src[at:]
        q = json.loads(out)
        assert all(q["lines"][k] == [v] for k, v in add) and len(q["lines"]) == len(p["lines"]) + len(add)
        io.open(path, "w", encoding="utf-8", newline="").write(out)
        n += len(add)
    print("足した行: %d" % n)


if __name__ == "__main__":
    main()
