"""直した既定の書き出し (アプリの 設定 → データ「直した既定を書き出す」) を, 開発側で defaults/ に取り込む (S70).

    python tools/pull_edits.py <書き出しの JSON>                 一覧 (番号・種類・id・直した欄・注)
    python tools/pull_edits.py <書き出しの JSON> --show 3        1 件の中身 (欄ごとに: 書き出したときの既定 / いまの既定 / 直した値)
    python tools/pull_edits.py <書き出しの JSON> --apply 1,3,5   選んだものを defaults/ に書く (all で全部). 書いたあと指紋の記録を作り直す

注 (一覧):
- 「既定も変わった」: 書き出したとき (実機) の既定と, いまの既定が違う. 実機で直したあと, 開発側でも同じ項目を直している.
  そのまま書くと開発側の直しが消えるので, --show で見比べてから決める.
- 書き出したときの版 (_about.app.commit) より後に defaults/ を変えたコミットがあれば, その数を出す.
書き方: 項目の部分の文字だけを差し替える (ファイルのほかの所の書き方は変えない). 性格・world.json は丸ごと書き直す (字下げ 1 の書き方で元と同じになる).
手順は docs/WORKFLOW.md の「既定に取り込み」.
"""
import argparse
import io
import json
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from core import store  # noqa: E402
from core import defaults_sync as ds  # noqa: E402

LIST_FILES = dict(ds.WORLD_LISTS, **ds.GLOBAL_LISTS)


def _h(v):
    return store.obj_hash(v)


def current(e):
    """いまの既定 (無ければ None)."""
    return ds.default_entries(e["kind"]).get(e["id"])


def note(e):
    cur = current(e)
    if e.get("base") is None:
        return "既定にも同じ id が足されている" if cur is not None else ""
    if cur is None:
        return "既定から消えている（書くと戻る）"
    if _h(cur) != _h(e["base"]):
        return "既定も変わった" if _h(cur) != _h(e["value"]) else "既定がもう同じ（書かなくてよい）"
    return ""


def label(e):
    return "%s %s" % (ds.LABEL.get(e["kind"], e["kind"]), e["id"])


# ---- JSON の文字の中で, 配列の要素・オブジェクトの値の位置を探す ----

_dec = json.JSONDecoder()


def _skip(t, i):
    while i < len(t) and t[i] in " \t\r\n,":
        i += 1
    return i


def array_elems(t, i0):
    """t[i0] == '[' の配列の要素 [(始め, 終わり, 値)]."""
    out, i = [], _skip(t, i0 + 1)
    while t[i] != "]":
        v, e = _dec.raw_decode(t, i)
        out.append((i, e, v))
        i = _skip(t, e)
    return out


def object_members(t, i0):
    """t[i0] == '{' のオブジェクトの {キー: (値の始め, 終わり, 値)}."""
    out, i = {}, _skip(t, i0 + 1)
    while t[i] != "}":
        k, e = _dec.raw_decode(t, i)
        i = _skip(t, e)
        assert t[i] == ":"
        i = _skip(t, i + 1)
        v, e = _dec.raw_decode(t, i)
        out[k] = (i, e, v)
        i = _skip(t, e)
    return out


def _indent(t, i):
    ls = t.rfind("\n", 0, i) + 1
    n = 0
    while t[ls + n] == " ":
        n += 1
    return n


def fmt(v, like, t, at):
    """値 v を, 置き換える元の文字 like と同じ書き方 (1 行 / 字下げ) で."""
    if "\n" not in like:
        return json.dumps(v, ensure_ascii=False)
    pad = " " * _indent(t, at)
    lines = json.dumps(v, ensure_ascii=False, indent=1).split("\n")
    return lines[0] + "".join("\n" + pad + ln for ln in lines[1:])


def put_in_array(t, i0, item, after):
    """配列 (t[i0] == '[') の同じ id の要素を item に. 無ければ after の id の後ろ (無ければ最後) に足す."""
    els = array_elems(t, i0)
    for s, e, v in els:
        if isinstance(v, dict) and v.get("id") == item["id"]:
            return t[:s] + fmt(item, t[s:e], t, s) + t[e:]
    if not els:
        raise ValueError("空の配列には足せません")
    pos = None
    for aid in after or []:
        pos = next((x for x in els if isinstance(x[2], dict) and x[2].get("id") == aid), None)
        if pos:
            break
    s, e, _ = pos or els[-1]
    return t[:e] + ",\n" + " " * _indent(t, s) + fmt(item, t[s:e], t, s) + t[e:]


def _read(p):
    return io.open(p, encoding="utf-8").read()


def _write(p, t):
    json.loads(t)                                      # 壊れた JSON は書かない
    io.open(p, "w", encoding="utf-8", newline="\n").write(t)


def apply(e):
    kind, val = e["kind"], e["value"]
    if kind in LIST_FILES:
        p = os.path.join(store.DEFAULTS, LIST_FILES[kind])
        t = _read(p)
        _write(p, put_in_array(t, t.index("["), val, e.get("after")))
    elif kind == "phases":
        p = os.path.join(store.DEFAULTS, "world.json")
        t = _read(p)
        s, _, _ = object_members(t, t.index("{"))["phases"]
        _write(p, put_in_array(t, s, val, e.get("after")))
    elif kind == "prompt":
        p = os.path.join(store.DEFAULTS, "settings.json")
        t = _read(p)
        s, en, _ = object_members(t, t.index("{"))["prompt"]
        _write(p, t[:s] + fmt(val, t[s:en], t, s) + t[en:])
    elif kind == "act_prompts":                         # settings.json の act_prompts の, その行動だけ
        p = os.path.join(store.DEFAULTS, "settings.json")
        t = _read(p)
        top = object_members(t, t.index("{"))
        if "act_prompts" in top:
            s, en, obj = top["act_prompts"]
            mem = object_members(t, s) if obj else {}
            if e["id"] in mem:
                s2, en2, _ = mem[e["id"]]
                _write(p, t[:s2] + fmt(val, t[s2:en2], t, s2) + t[en2:])
            elif mem:
                _, en2, _ = max(mem.values(), key=lambda x: x[1])
                pad = " " * _indent(t, max(mem.values(), key=lambda x: x[1])[0])
                _write(p, t[:en2] + ",\n" + pad + json.dumps(e["id"]) + ": " + fmt(val, "\n", t, en2) + t[en2:])
            else:
                _write(p, t[:s] + fmt({e["id"]: val}, "\n", t, s) + t[en:])
        else:                                           # まだ無い: 最後の欄の後ろに足す
            _, en, _ = max(top.values(), key=lambda x: x[1])
            ks = max(top.values(), key=lambda x: x[1])[0]
            pad = " " * _indent(t, ks)
            _write(p, t[:en] + ",\n" + pad + '"act_prompts": ' + fmt({e["id"]: val}, "\n", t, ks) + t[en:])
    elif kind == "personas":
        if ":" not in e["id"]:                          # 新しく作った性格 (丸ごと)
            p = os.path.join(store.DEFAULTS, "personas", e["id"] + ".json")
            if os.path.exists(p):
                raise ValueError("既定に同じ id の性格があります: %s" % e["id"])
            _write(p, json.dumps(val, ensure_ascii=False, indent=1) + "\n")
            return
        pid, key = e["id"].split(":", 1)
        p = os.path.join(store.DEFAULTS, "personas", pid + ".json")
        per = json.loads(_read(p))
        if key.startswith("lines."):
            per.setdefault("lines", {})[key[len("lines."):]] = val
        else:
            per[key] = val
        _write(p, json.dumps(per, ensure_ascii=False, indent=1) + "\n")
    else:
        raise ValueError("知らない種類: %s" % kind)


def commits_since(commit):
    if not commit:
        return None
    try:
        out = subprocess.check_output(["git", "-C", BASE, "log", "--oneline", "%s..HEAD" % commit, "--", "defaults/"],
                                      stderr=subprocess.DEVNULL).decode("utf-8", "replace")
    except subprocess.CalledProcessError:
        return None
    return len(out.splitlines())


def _short(v, n=70):
    s = json.dumps(v, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + "…"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--show", type=int)
    ap.add_argument("--apply")
    a = ap.parse_args(argv)
    doc = json.loads(_read(a.file))
    items = doc.get("items") or []
    about = doc.get("_about") or {}
    if a.show:
        e = items[a.show - 1]
        cur = current(e)
        print("[%d] %s (%s)%s" % (a.show, label(e), e["status"], (" ワールド " + e["world"]) if e.get("world") else ""))
        if isinstance(e["value"], dict):
            for k in sorted(set(e["fields"]) | set(_changed(cur, e.get("base")))):
                print(" %s\n   書き出したときの既定: %s\n   いまの既定　　　　　: %s\n   直した値　　　　　　: %s" % (
                    k, _short((e.get("base") or {}).get(k), 300), _short((cur or {}).get(k), 300), _short(e["value"].get(k), 300)))
        else:
            print(" 書き出したときの既定: %s\n いまの既定: %s\n 直した値: %s" % (
                _short(e.get("base"), 600), _short(cur, 600), _short(e["value"], 600)))
        return 0
    if a.apply:
        pick = range(1, len(items) + 1) if a.apply == "all" else [int(x) for x in a.apply.split(",") if x.strip()]
        for n in pick:
            apply(items[n - 1])
            print("書いた: [%d] %s" % (n, label(items[n - 1])))
        subprocess.check_call([sys.executable, os.path.join(BASE, "tools", "build_default_history.py")])
        print("git diff defaults/ で確かめてから、コミットする")
        return 0
    app = about.get("app") or {}
    print("書き出し: %s / 版 %s (%s) / ワールド %s / %d 件" % (about.get("exported"), app.get("number"), app.get("commit"),
                                                         ",".join(about.get("worlds") or []), len(items)))
    n = commits_since(app.get("commit"))
    if n:
        print("※ 書き出したときの版より後に defaults/ を変えたコミットが %d 件あります（「既定も変わった」に注意）" % n)
    elif n is None:
        print("※ 書き出したときの版のコミットがここにありません（git pull していないか、別の枝）")
    for i, e in enumerate(items, 1):
        print("[%d] %s %s%s%s%s" % (i, label(e), "直した" if e["status"] == "edited" else "足した",
                                   (" 欄: " + ",".join(e["fields"])) if e["fields"] else "",
                                   (" ワールド " + e["world"]) if e.get("world") else "",
                                   ("  ★" + note(e)) if note(e) else ""))
    return 0


def _changed(a, b):
    if not isinstance(a, dict) or not isinstance(b, dict):
        return []
    return [k for k in set(a) | set(b) if _h(a.get(k)) != _h(b.get(k))]


if __name__ == "__main__":
    sys.exit(main())
