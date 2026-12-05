"""既定 (defaults/) とデータ (data/) の行き来 (S70 / A65).

- 指紋の記録 (defaults/default_history.json): 種類 → id → 過去の既定の指紋. tools/build_default_history.py が git の履歴から作る.
  性格だけは記録に入れず, その場で git の履歴から取る (persona_history).
  データの項目がこの指紋のどれかと同じなら「過去の既定のまま (古いだけ)」, 違えば「直した」.
- 既定 → データ (追従): 古いだけの項目を最新の既定に置き換える (engine._sync_defaults / store.sync_list_defaults /
  phases・共通プロンプト・性格の読み込み). 直した項目は触らない.
- データ → 既定 (書き戻し): collect() が直した / 足した項目を書き出し (設定 → データ「直した既定を書き出す」),
  開発側で tools/pull_edits.py が選んだものを defaults/ に書く. 手順は docs/WORKFLOW.md の「既定に取り込み」.

対象: ワールドのコマンド・ミニゲーム・出来事・近づき方・パラメータ・時間帯 (world.json の phases),
服・ポーズの一覧, 共通プロンプト (settings.json の prompt), 組み込みの行動のプロンプト (settings.json の act_prompts.
行動の id ごと. 🧩 で直したもの), 性格 (data/personas. キーごと・セリフは場面ごと).
対象外: キャラの定義 (外見など. キャラ固有), 設定のほかの欄 (ComfyUI の場所・LLM の鍵など PC ごとのもの),
world.json のほかの欄 (お金・株の値段など遊んでいる途中の値が混ざる). 消した項目は書き戻さない.
"""
import copy
import glob
import json
import os
import subprocess
from datetime import datetime

from . import store

# ワールドごとの一覧 (data/worlds/<w>/<file>) と, 全体の一覧 (data/<file>)
WORLD_LISTS = {"actions": "actions.json", "minigames": "minigames.json", "events": "events.json",
               "approaches": "approaches.json", "params": "params.json"}
GLOBAL_LISTS = {"outfits": "outfits.json", "poses": "poses.json"}
KINDS = list(WORLD_LISTS) + list(GLOBAL_LISTS) + ["phases", "prompt", "act_prompts", "personas"]
LABEL = {"actions": "コマンド", "minigames": "ミニゲーム", "events": "出来事", "approaches": "近づき方",
         "params": "パラメータ", "outfits": "服", "poses": "ポーズ", "phases": "時間帯", "prompt": "共通プロンプト",
         "act_prompts": "組み込みの行動のプロンプト", "personas": "性格"}
ABOUT = ("kurashi の「直した既定」の書き出し (設定 → データ). 開発側の Claude Code のセッションに添付して取り込む: "
         "手順は docs/WORKFLOW.md の「既定に取り込み」(tools/pull_edits.py). items は既定と違う項目だけ "
         "(過去の既定のまま残っているものは除いてある). base は書き出したときの既定 (無ければ新しく足した項目).")

_hist_cache = {}


def history():
    """指紋の記録 {種類: {キー: [指紋]}} (defaults/default_history.json. ファイルの更新時刻で読み直す). 性格は入っていない (persona_history)."""
    p = os.path.join(store.DEFAULTS, "default_history.json")
    try:
        mt = os.path.getmtime(p)
    except OSError:
        return {}
    if _hist_cache.get("mt") != mt:
        _hist_cache.update(mt=mt, h=store.load(p, {}) or {})
    return _hist_cache["h"]


def git_versions(path):
    """リポジトリのファイル path (kurashi からの相対) の過去の版 (新しい順) と, いまの作業中の版.
    git の読み出しは cat-file --batch 1 本で. git が無ければ作業中の版だけ."""
    kw = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
    try:
        commits = subprocess.check_output(["git", "-C", store.BASE, "log", "--format=%H", "--", path],
                                          stderr=subprocess.DEVNULL, **kw).decode().split()
    except (OSError, subprocess.CalledProcessError):
        commits = []
    if commits:
        pr = subprocess.Popen(["git", "-C", store.BASE, "cat-file", "--batch"], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, **kw)
        out, _ = pr.communicate("".join("%s:%s\n" % (c, path) for c in commits).encode("utf-8"))
        i = 0
        while i < len(out):
            nl = out.index(b"\n", i)
            head = out[i:nl].split()
            i = nl + 1
            if len(head) < 3 or head[1] == b"missing":
                continue
            n = int(head[2])
            body, i = out[i:i + n], i + n + 1
            try:
                yield json.loads(body.decode("utf-8"))
            except ValueError:
                pass
    full = os.path.join(store.BASE, path)
    if os.path.exists(full):
        yield store.load(full)


_persona_cache = {}


def persona_history(pid):
    """性格 1 つの過去の既定の指紋 {キー: set(指紋)}. 性格はセリフの場面ごとで数が多く, 記録のファイルに入れると重い (数 MB) ので,
    データに上書きのある性格だけ, その場で git の履歴から作る (1 つ 1 秒未満. 既定のファイルの更新時刻で作り直す)."""
    path = "defaults/personas/%s.json" % pid
    try:
        mt = os.path.getmtime(os.path.join(store.BASE, path))
    except OSError:
        return {}
    c = _persona_cache.get(pid)
    if not c or c[0] != mt:
        h = {}
        for p in git_versions(path):
            for k, v in persona_entries(p or {}):
                h.setdefault(k, set()).add(store.obj_hash(v))
        c = _persona_cache[pid] = (mt, h)
    return c[1]


def in_history(kind, key, value):
    h = store.obj_hash(value)
    if kind == "personas":
        return h in persona_history(key.split(":", 1)[0]).get(key, ())
    return h in (history().get(kind) or {}).get(key, [])


def is_old_default(kind, key, value, current):
    """value が過去の既定のまま (いまの既定 current とは違う) か."""
    return store.obj_hash(value) != store.obj_hash(current) and in_history(kind, key, value)


# ---- 既定から項目を取り出す (指紋の記録と, 突き合わせで共通に使う) ----

def persona_entries(p):
    """性格 1 つを (キー, 値) に. セリフは場面ごと ("<id>:lines.<場面>"), ほかは欄ごと ("<id>:<欄>")."""
    pid = p.get("id")
    for k, v in p.items():
        if k == "id" or k.startswith("_"):
            continue
        if k == "lines" and isinstance(v, dict):
            for lk, lv in v.items():
                yield "%s:lines.%s" % (pid, lk), lv
        else:
            yield "%s:%s" % (pid, k), v


def default_entries(kind):
    """いまの既定 (defaults/) の {キー: 値}."""
    D = store.DEFAULTS
    if kind in WORLD_LISTS or kind in GLOBAL_LISTS:
        f = WORLD_LISTS.get(kind) or GLOBAL_LISTS[kind]
        return {it["id"]: it for it in store.load(os.path.join(D, f), []) or [] if it.get("id")}
    if kind == "phases":
        return {it["id"]: it for it in (store.load(os.path.join(D, "world.json"), {}) or {}).get("phases") or []}
    if kind == "prompt":
        return {"prompt": (store.load(os.path.join(D, "settings.json"), {}) or {}).get("prompt") or {}}
    if kind == "act_prompts":
        return dict((store.load(os.path.join(D, "settings.json"), {}) or {}).get("act_prompts") or {})
    if kind == "personas":
        out = {}
        for f in sorted(glob.glob(os.path.join(D, "personas", "*.json"))):
            p = store.load(f) or {}
            out.update(persona_entries(p))
        return out
    raise KeyError(kind)


# ---- 既定 → データ (追従) ----

def follow_list(kind, items):
    """一覧の項目のうち, 古いだけのものを最新の既定に置き換える. 置き換えた id の一覧 (items を直接書き換える)."""
    cur = default_entries(kind)
    done = []
    for i, it in enumerate(items):
        d = cur.get(it.get("id"))
        if d is not None and is_old_default(kind, it["id"], it, d):
            items[i] = copy.deepcopy(d)
            done.append(it["id"])
    return done


def follow_prompt(mine):
    """data/settings.json の共通プロンプトが古いだけなら外す (既定が使われる). 外したら True."""
    pr = mine.get("prompt")
    if isinstance(pr, dict) and is_old_default("prompt", "prompt", pr, default_entries("prompt")["prompt"]):
        del mine["prompt"]
        return True
    return False


def follow_persona(p, base):
    """編集した性格 p の欄・セリフのうち, 古いだけのものを既定 base の値に (読むたびに当てる. ファイルは書き換えない)."""
    if not base:
        return p
    pid = p.get("id")
    for k in list(p):
        if k in ("id", "lines") or k.startswith("_") or k not in base:
            continue
        if is_old_default("personas", "%s:%s" % (pid, k), p[k], base[k]):
            p[k] = copy.deepcopy(base[k])
    lines, blines = p.get("lines"), base.get("lines") or {}
    if isinstance(lines, dict):
        for lk in list(lines):
            if lk in blines and is_old_default("personas", "%s:lines.%s" % (pid, lk), lines[lk], blines[lk]):
                lines[lk] = copy.deepcopy(blines[lk])
    return p


# ---- データ → 既定 (書き出し) ----

def _worlds():
    meta = store.load(store.dpath("worlds.json"), {}) or {}
    ids = [w["id"] for w in meta.get("worlds") or [] if w.get("id")]
    return ids or sorted(os.path.basename(p) for p in glob.glob(store.dpath("worlds", "*")) if os.path.isdir(p))


def _changed_fields(value, base):
    if not isinstance(value, dict) or not isinstance(base, dict):
        return []
    return sorted(k for k in set(value) | set(base) if store.obj_hash(value.get(k)) != store.obj_hash(base.get(k)))


def _diff_list(kind, items, world=None):
    """一覧 items (データ) と既定を突き合わせ, 直した / 足した項目."""
    cur = default_entries(kind)
    out = []
    order = [it.get("id") for it in items]
    for i, it in enumerate(items):
        iid = it.get("id")
        if not iid:
            continue
        base = cur.get(iid)
        h = store.obj_hash(it)
        if base is not None and h == store.obj_hash(base):
            continue
        if in_history(kind, iid, it):
            continue                                # 過去の既定のまま (古いだけ)
        e = {"kind": kind, "id": iid, "status": "edited" if base is not None else "added",
             "fields": _changed_fields(it, base), "value": it, "base": base}
        if world:
            e["world"] = world
        if base is None:
            e["after"] = [x for x in reversed(order[:i]) if x][:30]     # 既定のどこに足すか (データでの並び)
        out.append(e)
    return out


def collect():
    """直した / 足した既定の一覧 (書き出す中身). 同じ項目が複数のワールドで同じに直してあれば 1 つにまとめる."""
    items = []
    for w in _worlds():
        for kind, f in WORLD_LISTS.items():
            data = store.load(store.dpath("worlds", w, f))
            if isinstance(data, list):
                items += _diff_list(kind, data, w)
        wj = store.load(store.dpath("worlds", w, "world.json"), {}) or {}
        if isinstance(wj.get("phases"), list):
            items += _diff_list("phases", wj["phases"], w)
    for kind, f in GLOBAL_LISTS.items():
        data = store.load(store.dpath(f))
        if isinstance(data, list):
            items += _diff_list(kind, data)
    mine = store.load(store.dpath("settings.json"), {}) or {}
    if isinstance(mine.get("prompt"), dict):
        base = default_entries("prompt")["prompt"]
        pr = store.deep_merge(base, mine["prompt"])
        h = store.obj_hash(pr)
        if h != store.obj_hash(base) and not in_history("prompt", "prompt", pr):
            items.append({"kind": "prompt", "id": "prompt", "status": "edited", "fields": _changed_fields(pr, base),
                          "value": pr, "base": base})
    if isinstance(mine.get("act_prompts"), dict):         # 行動の id ごと (データの値が既定の値を丸ごと置き換える)
        cur = default_entries("act_prompts")
        for aid, lst in mine["act_prompts"].items():
            base = cur.get(aid)
            if store.obj_hash(lst) == store.obj_hash(base if base is not None else []) or in_history("act_prompts", aid, lst):
                continue                                    # 既定と同じ / 直していない (空) / 過去の既定のまま
            items.append({"kind": "act_prompts", "id": aid, "status": "edited" if base is not None else "added",
                          "fields": [], "value": lst, "base": base})
    items += _diff_personas()
    # 複数のワールドで同じ直し → 1 つに (ワールドの名前を並べる)
    merged, seen = [], {}
    for e in items:
        k = (e["kind"], e["id"], store.obj_hash(e["value"]))
        if k in seen:
            seen[k]["world"] = seen[k].get("world", "") + "," + e.get("world", "")
            continue
        seen[k] = e
        merged.append(e)
    return merged


def _diff_personas():
    out = []
    cur = default_entries("personas")
    bases = {(store.load(f) or {}).get("id"): f for f in glob.glob(os.path.join(store.DEFAULTS, "personas", "*.json"))}
    for f in sorted(glob.glob(store.dpath("personas", "*.json"))):
        p = store.load(f) or {}
        pid = p.get("id")
        if not pid:
            continue
        if pid not in bases:                        # 新しく作った性格 (丸ごと)
            out.append({"kind": "personas", "id": pid, "status": "added", "fields": [],
                        "value": {k: v for k, v in p.items() if not k.startswith("_")}, "base": None})
            continue
        for key, v in persona_entries(p):
            base = cur.get(key)
            h = store.obj_hash(v)
            if base is not None and h == store.obj_hash(base):
                continue
            if in_history("personas", key, v):
                continue
            out.append({"kind": "personas", "id": key, "status": "edited" if base is not None else "added",
                        "fields": _changed_fields(v, base), "value": v, "base": base})
    return out


def export_doc(version=None):
    """書き出すファイルの中身 (dict)."""
    items = collect()
    return {"_about": {"what": ABOUT, "exported": datetime.now().strftime("%Y-%m-%d %H:%M"), "worlds": _worlds(),
                       "app": version or {}, "count": len(items)},
            "items": items}
