# -*- coding: utf-8 -*-
"""性格別のセリフを足す: お出かけの時間切れ (core/parting.py end_live / timeup. 3 場面 × 27 性格 = 81 行).

    python tools/add_lines_timeup.py        (済んでいれば何もしない)

C = 終わる少し前に「そろそろ帰る？」と聞く / T = 返事のないまま時間が来て別れる (機嫌がいい) / F = 同 (機嫌はふつう以下)
"""
import io
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = ("ap.leave_time.call", "leave.timeup", "leave.timeup_flat")

LINES = {
    "amaenbo": ("もうこんな時間……。そろそろ帰らなきゃだよね？", "今日はありがと。……また誘ってくれる？", "じゃあ……またね"),
    "aneki": ("そろそろいい時間ね。今日はこのへんで帰りましょうか", "今日は付き合ってくれてありがと。気をつけて帰りなさいよ", "じゃあ、今日はここまでね。またね"),
    "boyish": ("そろそろいい時間だし、帰ろっか？", "今日楽しかった。じゃ、またね", "じゃ、またね"),
    "byoujaku": ("そろそろ帰ろうか。今日はたくさん歩いたし", "今日はありがとう。すごく楽しかった。またね", "じゃあ、帰るね。またね"),
    "cool": ("いい時間ね。そろそろ帰る？", "今日は悪くなかった。じゃあ", "じゃあ、ここで"),
    "fushigi": ("空の色が変わってきた。そろそろ帰る時間かな", "今日のこと、覚えておくね。またね", "じゃあ、今日はここまで"),
    "genki": ("あ、もうこんな時間！ そろそろ帰ろっか", "今日めっちゃ楽しかった！ また行こうね", "じゃあ、またね"),
    "hikutsu": ("あの……そろそろ時間なので、帰りませんか", "今日は付き合ってくれて、ありがとうございました", "じゃあ……今日はこのへんで"),
    "hitonatsukko": ("もうこんな時間かあ。そろそろ帰る？", "今日はあっという間だった！ またすぐ会おうね", "じゃあ、帰ろっか。またね"),
    "itazura": ("そろそろ時間だね。名残惜しいけど、帰ろっか", "今日はいっぱい笑ったなあ。またね", "じゃ、今日はこのへんで"),
    "jimuteki": ("予定の時間よ。そろそろ帰りましょう", "今日はありがとう。いい時間だった。それじゃ", "じゃあ、今日はここまでね"),
    "kedakai": ("そろそろいい時間ね。今日はこのあたりで帰りましょうか", "今日は楽しかったわ。また誘ってちょうだい", "では、今日はここで失礼するわ"),
    "mukuchi": ("……そろそろ、帰る？", "……今日、よかった。またね", "……じゃあ、ここで"),
    "ojousama": ("あら、もうこんな時間。そろそろ帰りましょうか", "今日は素敵な一日だったわ。またご一緒してね", "では、今日はこれで"),
    "osananajimi": ("そろそろいい時間だな。帰る？", "今日はいい息抜きになったよ。またな", "じゃ、今日はこのへんで"),
    "otokomae": ("いい時間だ。そろそろ引き上げようか", "今日はいい一日だった。またな", "じゃあ、今日はここまでだ"),
    "ottori": ("あら、もうこんな時間。そろそろ帰りましょうか", "今日はのんびりできてよかったわ。またお出かけしましょうね", "じゃあ、今日はこのへんでね"),
    "rakuten": ("お、もうこんな時間か。そろそろ帰ろっか", "今日楽しかったね！ また行こ", "じゃ、また今度！"),
    "rikejo": ("予定の時間だ。そろそろ帰ろうか", "今日は充実してた。また行こう", "じゃあ、今日はここまで"),
    "sadist": ("そろそろ時間よ。帰りましょうか", "今日は退屈しなかったわ。また付き合いなさいね", "じゃあ、今日はここまでね"),
    "seijitsu": ("そろそろいい時間ですね。今日はこのへんで帰りましょうか", "今日は楽しかったです。ありがとうございました", "じゃあ、今日はこれで失礼します"),
    "shikkari": ("そろそろいい時間だ。帰ろうか", "今日は来てよかった。また行こう", "じゃあ、今日はここまでだな"),
    "teinei": ("そろそろいい時間ですね。今日はこのへんで帰りましょうか？", "今日は楽しかったです。また誘ってくださいね", "じゃあ、今日はこのへんで"),
    "tenshin": ("あ、もうこんな時間だ。そろそろ帰る？", "今日楽しかったー！ また遊ぼうね", "じゃあ、帰るね。またね"),
    "tsundere": ("そろそろ時間でしょ。帰るわよ", "……今日は、まあ楽しかったわ。またね", "じゃあ、今日はここまでね"),
    "uchiki": ("あの、そろそろ時間なので……帰りましょうか", "今日は、楽しかったです……。また、お願いします", "じゃあ……今日はこのへんで"),
    "yareyare": ("そろそろいい時間ですね。帰りますか", "今日はいい気分転換になりました。また行きましょう", "じゃ、今日はこのへんで"),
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
