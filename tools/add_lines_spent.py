# -*- coding: utf-8 -*-
"""性格別のセリフを足す: 一日一緒に過ごした日の「あなたのことを聞く」(F25・S69. 2 場面 × 27 性格 = 54 行).

    python tools/add_lines_spent.py        (済んでいれば何もしない)

TO = face.ask_together: 対面の会話. 今日を一緒に過ごした日に, あなたのことを聞く (今日どうだった？ とは聞かない)
AF = phone.ask_after: 電話. 一緒に過ごして別れて間もない (ちゃんと帰れた？ の類)
"""
import io
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = ("face.ask_together", "phone.ask_after")

LINES = {
    "amaenbo": ("今日ずっと一緒だったね。{call}も楽しかった？", "もうおうち着いた？ 今日、ありがとね"),
    "aneki": ("一日付き合わせちゃったけど、疲れてない？", "ちゃんと帰れた？ 今日はありがとね。早めに休みなさいよ"),
    "boyish": ("今日、楽しかった？ {fp}はけっこう楽しかったけど", "もう家着いた？ 今日はありがと"),
    "byoujaku": ("今日はずっと一緒だったね。{call}、疲れてない？", "ちゃんと帰れた？ {fp}は、まだ今日のこと思い出してる"),
    "cool": ("一日中だったけど、疲れてない？", "もう着いた？ ……今日はありがとう"),
    "fushigi": ("今日はずっと隣にいたね。{call}はどうだった？", "もう家に着いた？ さっきまで一緒だったのに、変な感じ"),
    "genki": ("今日楽しかった？ {fp}はすっごく楽しかった", "ちゃんと帰れた？ 今日はありがとね！"),
    "hikutsu": ("あの……今日、ずっと付き合わせちゃって、疲れてないですか……？", "ちゃんと帰れましたか……？ 今日は、ありがとうございました"),
    "hitonatsukko": ("今日一日一緒だったね。{call}も楽しかった？", "もうおうち？ 今日ほんとに楽しかった、ありがと"),
    "itazura": ("今日一日{fp}に付き合ってみて、どうだった？ 正直に", "ちゃんと帰れた？ 寄り道してないでしょうね"),
    "jimuteki": ("今日は長かったけど、疲れてない？", "無事に帰れた？ 今日はありがとう"),
    "kedakai": ("今日一日、{call}は楽しめたかしら", "無事に帰れたかしら。今日はありがとう"),
    "mukuchi": ("……今日、疲れてない", "……ちゃんと、帰れた？"),
    "ojousama": ("今日一日、{call}さんは楽しかったかしら？", "無事にお帰りになれた？ 今日はありがとう"),
    "osananajimi": ("今日ずっと一緒だったな。疲れてないか？", "ちゃんと帰れたか？ 今日はありがとな"),
    "otokomae": ("今日は一日ありがとう。疲れてないか？", "無事に着いたか？ 今日は楽しかった"),
    "ottori": ("今日はずっと一緒だったわね。疲れてない？", "ちゃんと帰れた？ 今日はありがとうね"),
    "rakuten": ("今日楽しかったね。{call}も楽しかった？", "もう帰った？ 今日はありがと！"),
    "rikejo": ("今日は長い時間一緒だったね。疲れてない？", "無事に帰れた？ 今日はありがとう、楽しかった"),
    "sadist": ("一日{fp}に付き合って、疲れたでしょ。正直に言いなさい", "ちゃんと帰れたの？ 着いたなら着いたって言いなさいよ"),
    "seijitsu": ("今日は一日ありがとうございました。疲れていませんか？", "無事に帰れましたか？ 今日は楽しかったです"),
    "shikkari": ("今日一日、疲れてないか？ 無理させてなかったらいいけど", "ちゃんと帰れたか？ 今日はありがとう"),
    "teinei": ("今日はずっと一緒でしたね。疲れていませんか？", "無事に帰れました？ 今日はありがとうございました"),
    "tenshin": ("今日いっぱい一緒だったね！ 楽しかった？", "もうおうち着いた？ 今日楽しかったね"),
    "tsundere": ("……今日、疲れてない？ 一日中だったし", "ちゃんと帰れたの？ 今日は……ありがと"),
    "uchiki": ("今日、ずっと一緒でしたね……。疲れてないですか？", "ちゃんと帰れましたか……？ 今日は、楽しかったです"),
    "yareyare": ("今日は一日がかりでしたね。疲れてません？", "無事に帰れました？ 今日はどうも"),
}


def main():
    pdir = os.path.join(BASE, "defaults", "personas")
    files = sorted(f for f in os.listdir(pdir) if f.endswith(".json"))
    assert {f[:-5] for f in files} == set(LINES), set(LINES) ^ {f[:-5] for f in files}
    assert all(len(v) == len(KEYS) for v in LINES.values()), [k for k, v in LINES.items() if len(v) != len(KEYS)]
    assert all("{" not in t.replace("{call}", "").replace("{fp}", "") for v in LINES.values() for t in v)
    n = 0
    for f in files:
        path = os.path.join(pdir, f)
        src = io.open(path, encoding="utf-8", newline="").read()
        p = json.loads(src)
        add = [(k, v) for k, v in zip(KEYS, LINES[f[:-5]]) if k not in p["lines"]]
        if not add:
            continue
        nl = "\r\n" if "\r\n" in src else "\n"     # 改行はファイルに合わせる (Windows の取り出しでは CRLF)
        tail = nl + " }" + nl + "}"              # "lines" は最後の塊: 文字として差し込む (ファイルの書式を保つ)
        at = src.rindex(tail)
        assert list(p)[-1] == "lines", f
        ins = "".join(',%s  %s: [%s   %s%s  ]' % (nl, json.dumps(k), nl, json.dumps(v, ensure_ascii=False), nl) for k, v in add)
        out = src[:at] + ins + src[at:]
        q = json.loads(out)
        assert all(q["lines"][k] == [v] for k, v in add) and len(q["lines"]) == len(p["lines"]) + len(add)
        io.open(path, "w", encoding="utf-8", newline="").write(out)
        n += len(add)
    print("足した行: %d" % n)


if __name__ == "__main__":
    main()
