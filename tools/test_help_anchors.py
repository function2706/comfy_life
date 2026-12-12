"""📖 ヘルプボタンの飛び先 (A86): static/app.js の HELP の表の飛び先が static/manual.html の id に全部あるか.
画面で使う欄 (app.js の helpBtn('…')・index.html の data-help-key) が表にあるか, 表の欄がどこかで使われているか (タブの欄は tab_ + タブ名).
設定の画面の 📖 (sec-…) の飛び先も確かめる. id の付け替えで切れたら落ちる (ファイルを読むだけ. 1 秒未満).

    python tools/test_help_anchors.py
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f:
        return f.read()


def main():
    js, html, man = read("static/app.js"), read("static/index.html"), read("static/manual.html")
    ids = set(re.findall(r'\sid="([^"]+)"', man))
    m = re.search(r"\nconst HELP = \{(.*?)\n\};", js, re.S)
    assert m, "HELP の表が見つからない"
    table = dict(re.findall(r"(\w+): '([^']+)'", m.group(1)))
    assert len(table) >= 20, table
    miss = {k: a for k, a in table.items() if a not in ids}
    assert not miss, "説明書に無い飛び先: %s" % miss

    used = set(re.findall(r"helpBtn\('(\w+)'\)", js)) | set(re.findall(r'data-help-key="(\w+)"', html))
    tabs = set(re.findall(r'data-tab="(\w+)"', html)) | set(re.findall(r'data-sub="(\w+)"', html))
    used |= {"tab_" + t for t in tabs if t != "with"}           # 「誰かと」はサブタブの欄で引く
    assert not (used - set(table)), "表に無い欄: %s" % (used - set(table))
    assert not (set(table) - used), "どこでも使っていない欄: %s" % (set(table) - set(used))

    # 設定の画面: showSection が見出しの横に helpBtn('sec-' + sec). SEC の各画面に説明書の節があるか
    secs = set(re.findall(r"^SEC\.(\w+) = ", js, re.M))
    assert len(secs) >= 15, secs
    nosec = sorted(s for s in secs if "sec-" + s not in ids)
    assert not nosec, "設定の画面で説明書の節が無いもの: %s" % nosec
    print("飛び先 %d / 欄 %d: OK" % (len(set(table.values())), len(table)))
    print("ALL OK")


if __name__ == "__main__":
    main()
