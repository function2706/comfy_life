"""見えないはずの値を画面に出さない (相手の様子のタグに「べた惚れ」が出ていた).

ステータスの表示が「正確な数値」以外 (見た目でわかることだけ・隠す) のとき:
- 相手の名前の下のタグは seenTags を通す. 見えない値 (LOOK に無い: 好感度・信頼・ドキドキ) のタグは出さない.
  見える値のタグは, ステータスタブと同じずれ (lookVal) を通した値で, その値の条件を満たすときだけ
- 表情の絵文字はドキドキ (🥰) を使わない
- 会話欄の値の変化・コマンドの説明の条件と効果は出さない

    python tools/test_seen_tags.py
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLAUSE = re.compile(r"^(\w+)\s*(>=|<=|>|<)\s*(-?[\d.]+)$")


def body_of(js, name):
    m = re.search(r"\n(?:async )?function %s\(" % name, js)
    assert m, name
    end = js.find("\n}\n", m.end())
    return js[m.start():end]


def main():
    js = open(os.path.join(ROOT, "static", "app.js"), encoding="utf-8").read()
    look = re.search(r"const LOOK = \{(.*?)\n\};", js, re.S).group(1)
    seen = set(re.findall(r"^\s*(\w+): \[", look, re.M))
    params = json.load(open(os.path.join(ROOT, "defaults", "params.json"), encoding="utf-8"))
    hidden = {p["id"] for p in params} - seen
    assert {"affection", "trust", "heart"} <= hidden, "好感度・信頼・ドキドキは見ただけではわからない (LOOK に入れない)"

    # 見える値のタグの条件は, その値の項が seenTags で読める形 (id op 数) になっている
    for p in params:
        for tg in p.get("tags") or []:
            mine = [c.strip() for c in tg["when"].split(",") if c.strip().startswith(p["id"])]
            assert mine, "%s のタグ %s に自分の値の条件が無い" % (p["id"], tg["label"])
            for c in mine:
                assert CLAUSE.match(c), "%s のタグの条件 %r を seenTags が読めない" % (p["id"], c)

    # あなたが押すコマンドは, 見えない値で押せる・押せないを分けない (押せるようになった瞬間に値が分かる).
    # 仲が浅いときは, 押せたうえで断られる (受ける気持ち ready は好感度・信頼・最近の交流・揺らぎで決まる)
    acts = json.load(open(os.path.join(ROOT, "defaults", "actions.json"), encoding="utf-8"))
    for a in acts:
        bad = [c.strip() for c in a.get("when", "").split(",") if c.strip().split("<")[0].split(">")[0].split("=")[0] in hidden]
        assert not bad, "%s が見えない値で押せる・押せないを分けている: %s" % (a["id"], bad)
    by = {a["id"]: a for a in acts}
    for aid in ("date", "amusement", "ask_visit", "ask_live"):
        assert any(r.get("override") and "ready<" in r.get("when", "") for r in by[aid]["reactions"]), "%s に断る反応が無い" % aid

    st = body_of(js, "seenTags")
    assert "if (seesExact()) return t.tags" in st, "正確な数値の設定ではタグをそのまま"
    assert "!LOOK[p.id]) return false" in st, "見えない値のタグを出してしまう"
    assert "lookVal(p," in st, "見える値のタグが, ステータスタブと同じずれを通っていない"
    assert "...seenTags(t).map(" in js and "...t.tags.map(" not in js, "相手カードのタグが seenTags を通っていない"
    assert "lookVal(p, val)" in body_of(js, "lookWord"), "ステータスタブとタグのずれが別になっている"

    mf = body_of(js, "moodFace")
    assert re.search(r"heart.*seesExact\(\)", mf), "表情の絵文字がドキドキを漏らす"

    cb = body_of(js, "cmdButton")
    assert "a.when && seesExact()" in cb, "コマンドの説明に条件 (affection>=50 など) が出る"
    assert "seesExact() && a.effects" in cb, "コマンドの説明に効果が出る"
    se = body_of(js, "showEntry")
    assert "!seesExact() ? {} : (e.deltas" in se, "会話欄に値の変化が出る"
    assert "statMode() === 'exact'" in js and "S.peek ? 'exact'" in body_of(js, "statMode"), "「数値を見る」の間は正確に"
    print("OK")


if __name__ == "__main__":
    main()
