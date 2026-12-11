"""tools/test_*.py の冒頭の説明 (docstring) から, テストの一覧 docs/TESTS.md を作る.

    python tools/make_test_index.py                 # 一覧を作り直す
    python tools/make_test_index.py --logs DIR      # 先に run_all.py のログ (DIR/*.log の [done Ns]) から時間を tools/test_times.json へ取り込む

- 各テストは import せずに読む (ast). 説明の最初の段落 (空行まで) を 1 行に詰めて載せる.
- 全テストでの組 (tools/run_all.py の jobs と同じ分け方) と, 重さ (tools/test_times.json の秒数) も載せる.
  test_times.json は run_all.py が終わるたびに書き足す (全テストの並列 3 で測った時間. 単独ならもっと速い).
- 説明の無いテストは「(説明なし)」と出し, 最後に数を表示する. テストを足したら作り直す.
"""
import ast
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "docs", "TESTS.md")
TIMES = os.path.join(HERE, "test_times.json")
CUT = 160      # 長い段落は切る (続きはファイルの冒頭で)
LIGHT, HEAVY = 60, 300     # 秒. 未満は軽・以上は重・あいだは中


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


def load_times():
    try:
        return json.load(open(TIMES, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_times(add):
    """add: {名前 (分けたものは test_state_keep#1): 秒}. 分けたものは本体の名前にも合計を入れる."""
    t = load_times()
    t.update({k: round(v) for k, v in add.items()})
    for base in {k.split("#")[0] for k in t if "#" in k}:
        t[base] = sum(v for k, v in t.items() if k.startswith(base + "#"))
    with open(TIMES, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(dict(sorted(t.items())), fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def from_logs(d):
    add = {}
    for f in os.listdir(d):
        if not f.endswith(".log"):
            continue
        m = re.findall(r"^\[done (\d+)s exit=", open(os.path.join(d, f), encoding="utf-8", errors="replace").read(), re.M)
        if m:
            name = f[:-4]
            name = re.sub(r"_(\d+)$", r"#\1", name) if name.startswith("test_state_") else name
            add[name] = int(m[-1])
    save_times(add)
    return len(add)


def weight(sec):
    if sec is None:
        return "?"
    return "軽" if sec < LIGHT else ("重" if sec >= HEAVY else "中")


def main():
    if "--logs" in sys.argv:
        print("時間を取り込んだ: %d 件" % from_logs(sys.argv[sys.argv.index("--logs") + 1]))
    sys.path.insert(0, HERE)
    import run_all
    group = {}
    for g, t, label, _x, _l in run_all.jobs(0):
        group.setdefault(t, g)
    times = load_times()
    names = sorted(f for f in os.listdir(HERE) if f.startswith("test_") and f.endswith(".py"))
    rows, missing, n_w = [], [], {}
    for f in names:
        t = f[:-3]
        s = summary(os.path.join(HERE, f))
        if not s:
            missing.append(f)
        sec = times.get(t)
        w = weight(sec)
        n_w[w] = n_w.get(w, 0) + 1
        rows.append("| [%s](../tools/%s) | %s | %s | %s | %s |" % (t, f, group.get(t, ""), w, "%d 秒" % sec if sec is not None else "",
                                                               s or "(説明なし)"))
    sp = {k: v for k, v in times.items() if "#" in k}
    head = [
        "# テストの一覧", "",
        "`tools/test_*.py` の %d 本。各ファイルの冒頭の説明の最初の段落を載せている（%d 字を超える所は「…」で切った。詳しくはファイルの冒頭）。" % (len(names), CUT),
        "この表は `python tools/make_test_index.py` で作り直す（手で直さない。テストを足したら作り直してコミットに入れる）。",
        "流し方は [WORKFLOW.md](WORKFLOW.md) 4 章（選んで流す）・9 章（全テスト）。", "",
        "## 全テストの組", "",
        "全テストは `python -u tools/run_all.py --log <一時フォルダ> > <ログ>` で流す。並列 3 で、A → B → C → D の順に流れる。",
        "",
        "| 組 | 中身 |", "|---|---|",
        "| A | ふつうのテストの半分。名前の順に並べ、重いもの（`run_all.py` の `HEAVY`）を先頭に寄せてから 1 本おきに A と B へ振る（重いものが両方に散る） |",
        "| B | ふつうのテストの残りの半分。ブラウザで欄を確かめる `test_focus_keep` はここの先頭 |",
        "| C | `test_state_keep`（状態を重ねても、続いていた状態が消えないか）を 6 状態ずつ `=名前,…` で分けて |",
        "| D | `test_state_matrix`（どの状態でも、画面で押せるもの = 本当にできるもの か）を 6 状態ずつ分けて |",
        "",
        "`test_comfy_output` `test_reuse_dress` `test_swap_after_gen` `test_promptedit` は、`run_all.py` が `tools/mock_comfy.py` を立てて `--comfy-port` を付ける。",
        "1 本ごとの打ち切りは 1500 秒（C・D は 1 件 2400 秒）。出力は 1 本ごと `[ok …]` / `[NG …]`、5 分ごと `~~ 経過`、組の終わり `== 組 A 終わり`。",
        "",
        "## 重さ", "",
        "秒数は全テスト（並列 3）で測った時間（`tools/test_times.json`。`run_all.py` が終わるたびに書き足す）。単独で流すと、たいていこれより速い。",
        "軽 = %d 秒未満・中 = %d〜%d 秒・重 = %d 秒以上・? = まだ測っていない。服選び（`wardrobe`）が重い日は、食事・服のテストが数倍に延びる（WORKFLOW 4 章 2.6）。" % (LIGHT, LIGHT, HEAVY, HEAVY),
        "いまの内訳: " + "・".join("%s %d 本" % (k, n_w[k]) for k in ("軽", "中", "重", "?") if k in n_w) + "。",
    ]
    if sp:
        head += ["", "分けて流すものの内訳: " + "・".join("%s %d 秒" % (k, v) for k, v in sorted(sp.items())) + "。"]
    head += ["", "## 一覧", "", "| テスト | 組 | 重さ | 時間 | 確かめること |", "|---|---|---|---|---|"]
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(head + rows) + "\n")
    print("%s に %d 本. 説明なし %d 本%s" % (os.path.relpath(OUT, ROOT), len(names), len(missing),
                                         ": " + ", ".join(missing) if missing else ""))


if __name__ == "__main__":
    main()
