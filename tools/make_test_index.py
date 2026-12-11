"""tools/test_*.py の冒頭の説明 (docstring) から, テストの一覧 docs/TESTS.md を作る.

    python tools/make_test_index.py

- 各テストは import せずに読む (ast). 説明の最初の段落 (空行まで) を 1 行に詰めて載せる.
- 説明の無いテストは「(説明なし)」と出し, 最後に数を表示する. テストを足したら作り直す.
"""
import ast
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "docs", "TESTS.md")
CUT = 160      # 長い段落は切る (続きはファイルの冒頭で)


def summary(path):
    try:
        doc = ast.get_docstring(ast.parse(open(path, encoding="utf-8").read())) or ""
    except SyntaxError:
        return ""
    para = doc.strip().split("\n\n")[0]
    lines = [x.strip() for x in para.splitlines() if x.strip() and not x.strip().startswith("python ")]
    s = re.sub(r"\s+", " ", " ".join(lines))
    if len(s) > CUT:
        s = s[:CUT].rstrip() + "…"
    return s.replace("|", "\\|")


def main():
    names = sorted(f for f in os.listdir(HERE) if f.startswith("test_") and f.endswith(".py"))
    rows, missing = [], []
    for f in names:
        s = summary(os.path.join(HERE, f))
        if not s:
            missing.append(f)
        rows.append("| [%s](../tools/%s) | %s |" % (f[:-3], f, s or "(説明なし)"))
    head = ["# テストの一覧", "",
            "`tools/test_*.py` の %d 本。各ファイルの冒頭の説明の最初の段落を載せている（%d 字を超える所は「…」で切った。詳しくはファイルの冒頭）。" % (len(names), CUT),
            "この表は `python tools/make_test_index.py` で作り直す（手で直さない。テストを足したら作り直してコミットに入れる）。",
            "流し方は [WORKFLOW.md](WORKFLOW.md) 4 章（選んで流す）・9 章（全テスト `python -u tools/run_all.py`）。", "",
            "| テスト | 確かめること |", "|---|---|"]
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(head + rows) + "\n")
    print("%s に %d 本. 説明なし %d 本%s" % (os.path.relpath(OUT, ROOT), len(names), len(missing),
                                         ": " + ", ".join(missing) if missing else ""))


if __name__ == "__main__":
    main()
