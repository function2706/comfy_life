# -*- coding: utf-8 -*-
"""性格別のセリフを足す: 作り置き (S77 = A72. 1 場面 × 27 性格 = 27 行).

    python tools/add_lines_stock.py        (済んでいれば何もしない)

A = あなたの留守に, 家の作り置きを一つ食べたことを, あとで言う ({dish} = 献立)
"""
import io
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = ("cookby.stock_ate",)

LINES = {
    "amaenbo": ("ねえ、作り置きの{dish}、ひとつ食べちゃった。お腹すいてたんだもん。だめだった？",),
    "aneki": ("作ってあった{dish}、もらったわよ。ちゃんとした味だったじゃない",),
    "boyish": ("あ、残ってた{dish}、一個食った。腹へってたからさ。悪い",),
    "byoujaku": ("あのね、作り置きの{dish}、ひとつ食べちゃった……。何か食べないとって思って。ごめんね",),
    "cool": ("{dish}、もらった。言っておくわ",),
    "fushigi": ("作り置きの{dish}、ひとつ食べた。{call}の味がした",),
    "genki": ("残ってた{dish}、食べちゃった！ おいしかったよ。また作ってね",),
    "hikutsu": ("あの……作り置きの{dish}、ひとつ食べてしまいました。勝手にすみません。{call}のだったのに……",),
    "hitonatsukko": ("{dish}、ひとつもらっちゃった。一人で食べるの、ちょっとさみしかったけどね",),
    "itazura": ("{dish}、ひとつ減ってたでしょ。犯人は{fp}。おいしかったよ",),
    "jimuteki": ("作り置きの{dish}を一つ食べたわ。作り置きの数が合わないと困るでしょうから、伝えておく",),
    "kedakai": ("置いてあった{dish}、いただいたわ。家で作ったにしては悪くなかった",),
    "mukuchi": ("……{dish}、ひとつ食べた",),
    "ojousama": ("作り置きの{dish}、いただいてしまったの。お腹がすいてしまって。よかったかしら",),
    "osananajimi": ("{dish}、一個食べといた。昔から、あるものは食べる主義だから",),
    "otokomae": ("置いてあった{dish}、もらった。うまかったぞ",),
    "ottori": ("作り置きの{dish}、ひとついただいちゃったのよぉ。ご飯をどうしようか迷ってたら、目に入って",),
    "rakuten": ("置いてあった{dish}、食べたよー。あると思ったら、つい",),
    "rikejo": ("作り置きの{dish}、一食ぶん食べた。残りの数、把握しておいて",),
    "sadist": ("{dish}、いただいたわよ。置いておくほうが悪いのよ",),
    "seijitsu": ("{call}、作り置きの{dish}を、ひとついただきました。黙っているのもよくないと思って",),
    "shikkari": ("作り置きの{dish}、食べた。勝手に悪かったな。次は{fp}が何か作っておくよ",),
    "teinei": ("作ってあった{dish}、ひとついただきました。お腹がすいてしまって。ごめんなさい",),
    "tenshin": ("{dish}、食べちゃった！ {fp}のぶんかなって思って",),
    "tsundere": ("作り置きの{dish}、ひとつ食べたわよ。お腹がすいてたんだから、仕方ないでしょ",),
    "uchiki": ("あの……作り置きの{dish}を、ひとつ、いただいてしまって……。言わなきゃって、ずっと思ってて……",),
    "yareyare": ("残ってた{dish}、もらいました。作る気力がなかったもので",),
}


def main():
    pdir = os.path.join(BASE, "defaults", "personas")
    files = sorted(f for f in os.listdir(pdir) if f.endswith(".json"))
    assert {f[:-5] for f in files} == set(LINES), set(LINES) ^ {f[:-5] for f in files}
    assert all(len(v) == len(KEYS) for v in LINES.values())
    assert all("{dish}" in v[0] for v in LINES.values()), "献立 {dish} を言う"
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
