"""既定データの過去バージョンの指紋 (ハッシュ) を defaults/default_history.json に書き出す.

    python tools/build_default_history.py

データ (data/) の項目が「過去の既定のまま (未編集)」かを判定するために使う:
- 起動時の追従: 未編集なら最新の既定に更新する (コマンド・ミニゲーム・出来事・近づき方・パラメータ・時間帯・服・ポーズ・
  共通プロンプト. core/defaults_sync.py)
- 書き戻し (S70): 直した既定の書き出しから, 古いだけの項目を除く
既定 (defaults/ の対象のファイル) を変えたら, コミット前に実行すること (現在の作業中の版も含める).
性格はセリフの場面ごとで数が多く重いので記録に入れない (core/defaults_sync.persona_history がその場で git から取る).
"""
import io
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from core.store import obj_hash  # noqa: E402
from core.defaults_sync import git_versions as versions  # noqa: E402


def _by_id(items):
    return [(it["id"], it) for it in items or [] if isinstance(it, dict) and it.get("id")]


LISTS = {"actions": "actions.json", "minigames": "minigames.json", "events": "events.json",
         "approaches": "approaches.json", "params": "params.json", "outfits": "outfits.json", "poses": "poses.json"}
# 種類 → [(ファイル, 取り出し方)]
SOURCES = {k: [("defaults/" + f, _by_id)] for k, f in LISTS.items()}
SOURCES["phases"] = [("defaults/world.json", lambda w: _by_id((w or {}).get("phases")))]
SOURCES["prompt"] = [("defaults/settings.json", lambda s: [("prompt", (s or {}).get("prompt") or {})])]
SOURCES["act_prompts"] = [("defaults/settings.json", lambda s: list(((s or {}).get("act_prompts") or {}).items()))]   # 組み込みの行動 (行動の id ごと)


def main():
    out = {}
    for kind, srcs in SOURCES.items():
        hashes = {}
        n = 0
        for path, pick in srcs:
            for obj in versions(path):
                n += 1
                for key, val in pick(obj):
                    hs = hashes.setdefault(key, [])
                    h = obj_hash(val)
                    if h not in hs:
                        hs.append(h)
        out[kind] = hashes
        print("%s: %d 版, %d 項目" % (kind, n, len(hashes)))
    dst = os.path.join(BASE, "defaults", "default_history.json")
    io.open(dst, "w", encoding="utf-8", newline="\n").write(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print("->", dst)


if __name__ == "__main__":
    main()
