"""NSFW モードの確かめ用に, 本体を使い捨ての写しで起動する (nsfw_lab.bat. 画面の 🧪 の欄は core/nsfwlab.py).

    python tools/nsfw_lab.py [--port 8795] [--host 127.0.0.1] [--no-browser]

- 実際の data/ を一時フォルダに写して, そこで本体 (server.py) をそのまま動かす. 画像は大きいので写さない (アイコンと索引だけ写す.
  ほかの絵は実際の data/ から読むだけ). 写しでは NSFW モードをオン, 外向けのアドレス (Tailscale) をオフにする
  (オンのままだと, 実際のアプリの外向けのアドレスがこちらのポートへ向き直ってしまう).
- 実際のセーブには何も書かない. 書くのは, 直したプロンプトを数秒おきに自動で足す data/lab_prompt_edits.json だけ
  (本体は動いたまま取り込んで消す. 止まっていれば次の起動で).
- 終わったら (Ctrl+C) 写しは消す. 窓を ✕ で閉じて残った写しは, 次に起動したときに消す (sweep_old). 本体の「起動し直す」では写しをそのまま使う (環境変数 KURASHI_LAB_TMP).
- 実際のアプリを動かしたままでも起動できる (データもポートも別).
"""
import atexit
import json
import os
import shutil
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8795
SKIP_ROOT = ("server.lock", "server.url", "server.log", "lab_prompt_edits.json", "lab_orig.json")


def _load(p, default=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save(p, obj):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def icons(real):
    """写す画像: キャラクターと街の人のアイコン (無いと, 起動したときに作り直してしまう)."""
    out = set()
    for d in (os.path.join(real, "characters"),):
        for n in os.listdir(d) if os.path.isdir(d) else []:
            if n.endswith(".json"):
                ic = (_load(os.path.join(d, n), {}) or {}).get("icon")
                if ic:
                    out.add(ic)
    wroot = os.path.join(real, "worlds")
    for w in os.listdir(wroot) if os.path.isdir(wroot) else []:
        for p in (_load(os.path.join(wroot, w, "people.json"), {}) or {}).values():
            if isinstance(p, dict) and p.get("icon"):
                out.add(p["icon"])
    return out


def copy_data(real, tmp):
    rimg = os.path.normcase(os.path.abspath(os.path.join(real, "images")))
    rroot = os.path.normcase(os.path.abspath(real))

    def skip(d, names):
        d = os.path.normcase(os.path.abspath(d))
        if d == rimg:
            return list(names)                  # 画像は下で選んで写す
        if d == rroot:
            return [n for n in names if n in SKIP_ROOT or n.endswith(".tmp")]
        return [n for n in names if n.endswith(".tmp")]
    shutil.copytree(real, tmp, ignore=skip, dirs_exist_ok=True)
    for rel in ["index.json"] + sorted(icons(real)):
        src = os.path.join(real, "images", *rel.split("/"))
        if os.path.isfile(src):
            dst = os.path.join(tmp, "images", *rel.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
    sp = os.path.join(tmp, "settings.json")
    s = _load(sp, {}) or {}
    s["nsfw"] = True
    s.setdefault("remote", {})["tailscale"] = False
    _save(sp, s)


def sweep_old(keep=None):
    """前の写しの残り (窓を ✕ で閉じると消す処理が走らない) を消す. 動いているラボの写し (鍵を持っている) は残す."""
    root = tempfile.gettempdir()
    for n in os.listdir(root):
        p = os.path.join(root, n)
        if not n.startswith("kurashi_nsfw_lab_") or not os.path.isdir(p) or (keep and os.path.normcase(p) == os.path.normcase(keep)):
            continue
        lock = os.path.join(p, "server.lock")
        try:
            if os.path.exists(lock):
                os.remove(lock)                 # 動いているラボが鍵をつかんでいれば消せない (Windows): 残す
        except OSError:
            continue
        shutil.rmtree(p, ignore_errors=True)


def main():
    real = os.environ.get("KURASHI_LAB_REAL") or os.environ.get("KURASHI_DATA") or os.path.join(BASE, "data")
    tmp = os.environ.get("KURASHI_LAB_TMP")
    if not tmp or not os.path.isdir(tmp):       # 起動し直したとき (本体の execv) は前の写しのまま
        sweep_old()
        tmp = tempfile.mkdtemp(prefix="kurashi_nsfw_lab_")
        print("NSFW の確かめ用: データを写しています（画像は除く）…")
        copy_data(real, tmp)
    os.environ.update(KURASHI_DATA=tmp, KURASHI_LAB="nsfw", KURASHI_LAB_REAL=os.path.abspath(real), KURASHI_LAB_TMP=tmp)
    os.environ.pop("KURASHI_SUPERVISED", None)

    def clean():
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(tmp.rstrip("/\\") + "_backup", ignore_errors=True)     # 移行の前のバックアップ (store.backup) も写しの隣にできる
    atexit.register(clean)
    args = sys.argv[1:]
    if "--port" not in args:
        args += ["--port", str(PORT)]
    sys.argv = [sys.argv[0]] + args
    sys.path.insert(0, BASE)
    import server                               # KURASHI_DATA を向けてから読み込む (core.store が起動のときに読む)
    print("NSFW の確かめ用（写し: %s）。実際のセーブには書きません。" % tmp)
    server.main()


if __name__ == "__main__":
    main()
