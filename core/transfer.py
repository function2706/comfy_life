"""セーブの書き出し・読み込み (S46 / A50).

ワールド 1 つ分と、丸ごと (全ワールド) の 2 通りを 1 つの zip にする (形式 version 2。
version 1 の zip = 服・ポーズ・設定なしもいままでどおり読める)。

zip の中身:
  comfy_life.json        目印と中身の一覧 (format / version / kind=world|all / 画像を含めたか)
  world/...              ワールド 1 つのとき: そのフォルダそのまま
  worlds/<id>/...        丸ごとのとき: 全ワールド + worlds.json (名前・開いていたもの)
  characters/<id>.json   キャラの定義 (ワールド 1 つなら顔ぶれ、丸ごとなら全部)
  personas/<id>.json     編集・自作した性格プリセット全部 (顔ぶれが使っていなくても)
  lists/outfits.json     服の一覧 (全部。既定から変えていないものも)
  lists/poses.json       ポーズ・見せての一覧 (全部)
  lists/newface.json     ランダムな人のくじ / lists/prompts.json 組み込みの絵のプロンプトの直し
  settings.json          設定 (秘密の値は除く。下の SECRET_KEYS)。ComfyUI の宛先のような PC ごとのものも含める
  workflow.json          自作の ComfyUI ワークフロー (あれば)
  images/...             画像を含めるときだけ (参照されているものと索引。丸ごとなら全部)

含めないもの: 秘密の値 (LLM の API キーなど)・通知の端末と鍵 data/push.json・server.log / server.lock /
server.url・移行前のバックアップ data_backup/・使わなくなった registry/・緊急パッチの記録 patches.json・
🧪 の持ち帰り待ち lab_*.json。

読み込みは、いつも新しいワールドとして足す (いまのワールド・定義・一覧・画像は上書きしない):
  - キャラの定義・服・ポーズ・性格プリセット: 同じ id で同じ中身ならこちらのものを使い、中身が違えば
    新しい id で足して、読み込んだワールドとキャラの定義の中の参照を付け替える。
  - くじ・プロンプトの直し: こちらに無いものは足し、こちらが既定のままなら直しを取り込む（こちらも直してあれば上書きしない）。
  - 設定・workflow: 勝手に当てない。読み込むときに選んだときだけ当て、当てる前のものは
    data_backup/transfer-<日時>/ へ写す。秘密の値は zip に無く、こちらの秘密はそのまま残る。
  - 丸ごとの zip: 空の data へ戻すときだけ丸ごと置き換え (id もそのまま)、そうでなければ
    ワールドごとに今の読み込みと同じく足す。
ワールドの形式の移行は、そのワールドを開いたときにいつもどおり行う。
"""
import base64
import copy
import glob
import io
import json
import os
import re
import shutil
import time
import uuid
import zipfile

from . import store

FORMAT = "comfy-life-world"
VERSION = 2
MANIFEST = "comfy_life.json"
IMG_RE = re.compile(r"^[^:\\]+\.(png|jpe?g|webp)$", re.I)
SKIP_SUFFIX = (".tmp", ".migrated")
MAX_IMPORT = 1024 * 1024 * 1024          # 展開後の合計 (1GB) を超える zip は読まない
# 設定のうち秘密のもの (キー名にこれらを含む項目は、どの深さでも書き出さない・読み込まない)。
# いまの設定で当たるのは llm.api_key だけ。あとから増えても漏れないよう名前で見る。
SECRET_KEYS = ("api_key", "apikey", "token", "password", "secret", "authorization", "private_key", "credential")
LIST_FILES = ("outfits.json", "poses.json", "newface.json", "prompts.json")
# 一覧の「既定に増えた分を足した印」など (丸ごとの置き換えのときだけ一緒に運ぶ)
MARK_FILES = ("outfits.json.seen", "poses.json.seen", "newface.json.seen", "prompts.json.seen",
              "outfits.json.shops", "outfits.json.presets")


def _json_bytes(o):
    return json.dumps(o, ensure_ascii=False, indent=1).encode("utf-8")


def _is_secret_key(k):
    k = str(k).lower()
    return any(s in k for s in SECRET_KEYS)


def strip_secrets(o):
    """秘密の項目を除いた写し (設定の書き出し・読み込みの両方で使う)."""
    if isinstance(o, dict):
        return {k: strip_secrets(v) for k, v in o.items() if not _is_secret_key(k)}
    if isinstance(o, list):
        return [strip_secrets(v) for v in o]
    return o


def _keep_secrets(new, old):
    """当てる設定 (new) に、こちらの秘密の値 (old) を戻す (zip には秘密が入っていないため).
    書き出し側に節ごと無くても (llm が無い等)、こちらの秘密は消さない."""
    if isinstance(old, dict):
        out = dict(new) if isinstance(new, dict) else {}
        for k, v in old.items():
            if _is_secret_key(k):
                out[k] = copy.deepcopy(v)
            elif isinstance(v, dict) and any(_is_secret_key(kk) or isinstance(vv, dict) for kk, vv in v.items()):
                kept = _keep_secrets(out.get(k), v)
                if kept or k in out:
                    out[k] = kept
            elif k in out:
                out[k] = _keep_secrets(out[k], v)
        return out
    return new


def _walk_strings(o, out):
    if isinstance(o, dict):
        for v in o.values():
            _walk_strings(v, out)
    elif isinstance(o, list):
        for v in o:
            _walk_strings(v, out)
    elif isinstance(o, str) and IMG_RE.match(o):
        out.add(o)


def _world_files(wdir):
    """ワールドのフォルダのファイル (移行済みの古いフォルダ・一時ファイルは除く) を, フォルダからの相対パス (/ 区切り) で."""
    out = []
    for root, dirs, files in os.walk(wdir):
        dirs[:] = [d for d in dirs if not d.endswith(SKIP_SUFFIX)]
        for f in files:
            if f.endswith(SKIP_SUFFIX) or f == store.MIGRATED_MARK:
                continue
            full = os.path.join(root, f)
            out.append((os.path.relpath(full, wdir).replace(os.sep, "/"), full))
    return sorted(out)


def _custom_personas():
    """編集・自作した性格プリセット全部 (data/personas/ のファイル)."""
    out = []
    for f in sorted(glob.glob(store.dpath("personas", "*.json"))):
        p = store.load(f)
        if p and p.get("id"):
            out.append(p)
    return out


def _list_data(fname):
    """全体の一覧の中身 (既定と合わせた形. プロンプトも一覧 [{id, pos, neg, …}])."""
    return store.sync_list_defaults(fname)


def _settings_export():
    """書き出す設定: ファイルの中身そのまま (既定と重ねない) から秘密を除いたもの.
    ワールドごとの項目 (active_character・seen_*) は全体の設定ではないので除く."""
    mine = store.load(store.dpath("settings.json"), {}) or {}
    return strip_secrets({k: v for k, v in mine.items() if not store._world_setting_key(k)})


def _referenced_images(world_dirs, defs):
    used = set()
    for wdir in world_dirs:
        for rel, full in _world_files(wdir):
            if rel.endswith(".json"):
                _walk_strings(store.load(full), used)
    for c in defs:
        _walk_strings(c, used)
    for fname in ("outfits.json", "poses.json"):        # 服・ポーズのサンプル画像
        _walk_strings(_list_data(fname), used)
    return {p for p in used if os.path.isfile(store.dpath("images", *p.split("/")))}


def _write_common(z, defs, images, used):
    """キャラ・性格・一覧・設定・workflow・画像 (ワールド 1 つと丸ごとで共通の部分)."""
    for c in defs:
        z.writestr("characters/%s.json" % c["id"], _json_bytes(c))
    personas = _custom_personas()
    for p in personas:
        z.writestr("personas/%s.json" % p["id"], _json_bytes(p))
    lists = {}
    for fname in LIST_FILES:
        data = _list_data(fname)
        if data is not None:
            lists[fname] = len(data) if isinstance(data, (list, dict)) else 0
            z.writestr("lists/" + fname, _json_bytes(data))
    z.writestr("settings.json", _json_bytes(_settings_export()))
    wf = store.load(store.dpath("workflow.json"))
    if wf is not None:
        z.writestr("workflow.json", _json_bytes(strip_secrets(wf)))   # ノードに鍵が書いてあっても運ばない
    if images and used:
        idx = store.load(store.dpath("images", "index.json"), {}) or {}
        sub = {k: [im for im in v if im.get("path") in used] for k, v in idx.items()}
        z.writestr("images_index.json", _json_bytes({k: v for k, v in sub.items() if v}))
        for p in sorted(used):
            # 画像はもう圧縮されているので, 縮めずに入れる (速さのため)
            z.write(store.dpath("images", *p.split("/")), "images/" + p, compress_type=zipfile.ZIP_STORED)
    return {"personas": [p["id"] for p in personas], "lists": lists, "workflow": wf is not None}


def export_world(wid, images=False):
    """ワールド 1 つを zip にする. (ファイル名, zip のバイト列, 中身の要約) を返す."""
    meta = store.load_worlds()
    w = next((x for x in meta.get("worlds") or [] if x["id"] == wid), None)
    if not w:
        raise KeyError("ワールドが見つかりません: %s" % wid)
    wdir = store.dpath("worlds", wid)
    files = _world_files(wdir)
    defs_all = store.all_characters()
    cast = [c for c in store.load_cast(wid) if c in defs_all]
    defs = [defs_all[c] for c in cast]
    used = _referenced_images([wdir], defs) if images else set()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for rel, full in files:
            z.write(full, "world/" + rel)
        common = _write_common(z, defs, images, used)
        info = {"format": FORMAT, "version": VERSION, "kind": "world", "t": time.time(),
                "world": {k: v for k, v in w.items() if k != "id"}, "world_id": wid,
                "characters": cast, "personas": common["personas"], "lists": common["lists"],
                "workflow": common["workflow"], "images": len(used), "with_images": bool(images)}
        z.writestr(MANIFEST, _json_bytes(info))
    name = re.sub(r'[\\/:*?"<>|\s]+', "_", w.get("name") or wid).strip("_") or wid
    fname = "comfy_life_%s_%s%s.zip" % (name, time.strftime("%Y%m%d"), "_images" if images else "")
    return fname, buf.getvalue(), {"characters": len(cast), "images": len(used), "files": len(files)}


def export_all(images=False):
    """全部 (全ワールド・全キャラ・全体の一覧と設定) を 1 つの zip にする. 引っ越し・まるごとの控え用."""
    meta = store.load_worlds()
    worlds = meta.get("worlds") or []
    defs = list(store.all_characters().values())
    if images:
        used = set()
        for root, _dirs, files in os.walk(store.dpath("images")):
            for f in files:
                rel = os.path.relpath(os.path.join(root, f), store.dpath("images")).replace(os.sep, "/")
                if rel != "index.json" and IMG_RE.match(rel):
                    used.add(rel)
    else:
        used = set()
    buf = io.BytesIO()
    nfiles = 0
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for w in worlds:
            for rel, full in _world_files(store.dpath("worlds", w["id"])):
                z.write(full, "worlds/%s/%s" % (w["id"], rel))
                nfiles += 1
        z.writestr("worlds.json", _json_bytes(meta))
        for fname in MARK_FILES:
            if os.path.exists(store.dpath(fname)):
                z.write(store.dpath(fname), "marks/" + fname)
        common = _write_common(z, defs, images, used)
        info = {"format": FORMAT, "version": VERSION, "kind": "all", "t": time.time(),
                "worlds": [{"id": w["id"], "name": w.get("name", "")} for w in worlds],
                "characters": [c["id"] for c in defs], "personas": common["personas"],
                "lists": common["lists"], "workflow": common["workflow"],
                "images": len(used), "with_images": bool(images)}
        z.writestr(MANIFEST, _json_bytes(info))
    fname = "comfy_life_all_%s%s.zip" % (time.strftime("%Y%m%d"), "_images" if images else "")
    return fname, buf.getvalue(), {"worlds": len(worlds), "characters": len(defs),
                                   "images": len(used), "files": nfiles}


def _safe_rel(rel):
    """zip の中のパスを, 外へ出られない相対パスの部品にする (だめなら None)."""
    parts = [p for p in rel.replace("\\", "/").split("/") if p not in ("", ".")]
    if not parts or any(p == ".." or ":" in p for p in parts) or rel.startswith(("/", "\\")):
        return None
    return parts


def _rename_deep(o, ren):
    """記録の中の, キャラ id と完全に一致する文字列・辞書のキーを付け替える."""
    if isinstance(o, dict):
        return {ren.get(k, k): _rename_deep(v, ren) for k, v in o.items()}
    if isinstance(o, list):
        return [_rename_deep(v, ren) for v in o]
    if isinstance(o, str):
        return ren.get(o, o)
    return o


def _outfit_key(s, ren):
    """服の鍵 (id か id:色) の付け替え. 当たらなければそのまま."""
    if not isinstance(s, str) or not ren:
        return s
    if s in ren:
        return ren[s]
    base, sep, color = s.partition(":")
    return ren[base] + sep + color if sep and base in ren else s


def _rename_refs(o, outfit_ren, pose_ren, persona_ren, key=None):
    """服・ポーズ・性格への参照だけを付け替える (ただの文字列は触らない).

    参照の形: キャラの clothes[].id / outfit_default・outfit_outing (id のときだけ) / persona_id、
    状態の dress.id・dress.coord の値、持ち物・好みの鍵 outfit:<鍵> / pose:<id> / show:<id>、
    絵の層の pose。"""
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            nk = k
            for head, ren in (("outfit:", outfit_ren), ("pose:", pose_ren), ("show:", pose_ren)):
                if isinstance(k, str) and k.startswith(head) and ren:
                    rest = k[len(head):]
                    nk = head + (_outfit_key(rest, ren) if head == "outfit:" else ren.get(rest, rest))
            if k == "coord" and isinstance(v, dict):   # 区分 → 服の鍵
                out[nk] = {slot: _outfit_key(val, outfit_ren) for slot, val in v.items()}
            elif k == "id" and isinstance(v, str):
                out[nk] = _rename_id_value(v, outfit_ren, key)
            else:
                out[nk] = _rename_refs(v, outfit_ren, pose_ren, persona_ren, k)
        return out
    if isinstance(o, list):
        return [_rename_refs(v, outfit_ren, pose_ren, persona_ren, key) for v in o]
    if isinstance(o, str):
        if key == "persona_id":
            return persona_ren.get(o, o)
        if key in ("outfit_default", "outfit_outing", "outfit"):
            return _outfit_key(o, outfit_ren)
        if key in ("pose", "show"):
            return pose_ren.get(o, o)
        if o.startswith("outfit:"):        # 持ち物の品の id (outfit:<服の鍵>)
            return "outfit:" + _outfit_key(o[len("outfit:"):], outfit_ren)
        if o.startswith("pose:") or o.startswith("show:"):
            head, rest = o.split(":", 1)
            return head + ":" + pose_ren.get(rest, rest)
    return o


def _rename_id_value(o, outfit_ren, ctx):
    """dict の id の値: 持っている服 (clothes[]) といまの服 (dress) のときだけ服の id として付け替える.
    行動・出来事など、たまたま服と同じ id のものは触らない."""
    if ctx in ("clothes", "dress"):
        return _outfit_key(o, outfit_ren)
    return o


IGNORE_KEYS = ("prompt_history", "met", "icon", "icon_seed", "imported", "origin", "usual_seen", "fashion", "starter_fill")


def _clothes(v):
    """持っている服から, 起動時に持たせた部品 (最初から・時刻なし) を除いたもの: いつもの服の文から (S30. 色つき) と,
    足りない最初の服 (F47. wardrobe.fill_starter. 色なし). どちらも決まった形で足すので, 版の違いで片方にだけあっても別の人にしない."""
    return [x for x in v or [] if not (x.get("from") == "default" and not x.get("t"))]


def same_person(here, c):
    """同じ人の定義か: 両方にある項目がすべて同じ. 片方にしかない項目は, 版の違いで後から補われた既定値のことが多いので見ない."""
    keys = (set(here) & set(c)) - set(IGNORE_KEYS)
    norm = {"clothes": _clothes}
    return all(store.obj_hash(norm.get(k, lambda v: v)(here[k])) == store.obj_hash(norm.get(k, lambda v: v)(c[k])) for k in keys)


def _same_item(here, inc):
    """一覧の 1 項目が同じ中身か (id は除く. 両方にある項目がすべて同じなら同じとみなす)."""
    keys = (set(here) & set(inc)) - {"id"}
    return all(store.obj_hash(here[k]) == store.obj_hash(inc[k]) for k in keys)


def _merge_list(fname, incoming, prefix):
    """服・ポーズの一覧を合わせる. 同じ id で同じ中身ならそのまま、違えば新しい id で足す.
    (付け替え {元の id: 新しい id}, 足した id の一覧) を返す."""
    if not isinstance(incoming, list):
        return {}, []
    items = store.sync_list_defaults(fname)
    by_id = {o.get("id"): o for o in items}
    ren, added = {}, []
    for inc in incoming:
        if not isinstance(inc, dict) or not inc.get("id"):
            continue
        here = by_id.get(inc["id"])
        if here is not None and _same_item(here, inc):
            continue
        twin = next((o for o in items
                     if store.obj_hash({k: v for k, v in o.items() if k != "id"})
                     == store.obj_hash({k: v for k, v in inc.items() if k != "id"})), None)   # 別 id の同じ中身は完全一致だけ (項目の欠けたものが偶然当たらない)
        if twin is not None:            # 前に新しい id で足した同じ中身 (読み込み直しで重ねない)
            if twin["id"] != inc["id"]:
                ren[inc["id"]] = twin["id"]
            continue
        item = dict(inc)
        if here is not None:
            item["id"] = prefix + uuid.uuid4().hex[:8]
            ren[inc["id"]] = item["id"]
        items.append(item)
        by_id[item["id"]] = item
        added.append(item["id"])
    if added:
        store.save(store.dpath(fname), items)
    return ren, added


def _persona_norm(p):
    """性格プリセットの比べる形 (読み込み時の読み替えを当て、印 _custom を除く)."""
    p = copy.deepcopy(p)
    p.pop("_custom", None)
    lines = p.get("lines") or {}
    for old, new in store.LINE_RENAMES.items():
        if old in lines:
            lines.setdefault(new, lines.pop(old))
    store.rewrite_lines(lines)
    return p


def _persona_hash(p):
    q = _persona_norm(p)
    q.pop("id", None)
    return store.obj_hash(q)


def _merge_personas(incoming):
    """性格プリセットを合わせる (キャラの定義と同じ扱い). (付け替え, 足した id) を返す."""
    have = store.load_personas()
    ren, added = {}, []
    for p in incoming:
        if not isinstance(p, dict) or not p.get("id"):
            continue
        here = have.get(p["id"])
        if here is not None and _persona_hash(here) == _persona_hash(p):
            continue
        twin = next((q for q in have.values()
                     if _persona_hash(q) == _persona_hash(p)), None)
        if twin is not None:
            if twin["id"] != p["id"]:
                ren[p["id"]] = twin["id"]
            continue
        item = _persona_norm(p)
        if here is not None:
            item["id"] = "p" + uuid.uuid4().hex[:8]
            ren[p["id"]] = item["id"]
        store.save_persona(item)
        have[item["id"]] = item
        added.append(item["id"])
    return ren, added


def _merge_simple_lists(z, entries):
    """くじ (newface) とプロンプト (prompts): どちらも一覧 [{id, …}]。
    こちらに無いものは足し、こちらが既定のままで書き出し側が直してあればその直しを取り込む。
    こちらも直してあるものは上書きしない (キーで引くものなので別 id にはできない)."""
    added = {}
    for fname, label in (("newface.json", "newface"), ("prompts.json", "prompts")):
        key = "lists/" + fname
        if key not in entries:
            continue
        inc = json.loads(z.read(entries[key]).decode("utf-8-sig"))
        if not isinstance(inc, list):
            continue
        items = store.sync_list_defaults(fname)
        by_id = {o.get("id"): o for o in items if isinstance(o, dict)}
        defaults = {o.get("id"): o for o in store.load(os.path.join(store.DEFAULTS, fname), []) or []
                    if isinstance(o, dict)}
        got = []
        for o in inc:
            if not isinstance(o, dict) or not o.get("id"):
                continue
            here = by_id.get(o["id"])
            if here is None:
                items.append(dict(o))
                by_id[o["id"]] = items[-1]
                got.append(o["id"])
            elif _same_item(here, o):
                continue
            elif o["id"] in defaults and _same_item(here, defaults[o["id"]]) and not _same_item(o, defaults[o["id"]]):
                here.update(copy.deepcopy(o))       # こちらは既定のまま: 書き出し側の直しを取り込む
                got.append(o["id"])
        if got:
            store.save(store.dpath(fname), items)
        added[label] = got
    return added


def _backup_settings():
    """設定・workflow を当てる前に、いまのものを data_backup/transfer-<日時>/ へ写す."""
    root = store.backup_dir()
    name = "transfer-" + time.strftime("%Y%m%d-%H%M%S")
    dst = os.path.join(root, name)
    i = 1
    while os.path.exists(dst):
        i += 1
        dst = os.path.join(root, "%s-%d" % (name, i))
    os.makedirs(dst, exist_ok=True)
    for fname in ("settings.json", "workflow.json"):
        src = store.dpath(fname)
        if os.path.exists(src):
            shutil.copyfile(src, os.path.join(dst, fname))
    with open(os.path.join(dst, store.BACKUP_MARK), "w", encoding="utf-8") as f:
        f.write("セーブの読み込みで設定・workflow を当てる前に写したもの.\n")
    return dst


def _apply_settings(z, entries):
    """zip の設定・workflow を当てる (選んだときだけ). こちらの秘密の値は残す."""
    applied = []
    if "settings.json" not in entries and "workflow.json" not in entries:
        return applied, None
    backup = _backup_settings()
    if "settings.json" in entries:
        inc = strip_secrets(json.loads(z.read(entries["settings.json"]).decode("utf-8-sig")) or {})
        inc = {k: v for k, v in inc.items() if not store._world_setting_key(k)}
        mine = store.load(store.dpath("settings.json"), {}) or {}
        kept = _keep_secrets(inc, mine)
        for k, v in mine.items():       # ワールドごとの項目は全体の設定ではないので、こちらのものを残す
            if store._world_setting_key(k):
                kept[k] = v
        store.save(store.dpath("settings.json"), kept)
        applied.append("settings")
    if "workflow.json" in entries:
        store.save(store.dpath("workflow.json"),
                   strip_secrets(json.loads(z.read(entries["workflow.json"]).decode("utf-8-sig"))))
        applied.append("workflow")
    return applied, backup


def _is_empty_data():
    """空の data か (丸ごとの置き換えをしてよいか). 迷ったら空でない扱い (足す側に倒す)."""
    meta = store.load(store.dpath("worlds.json"))
    if not meta or not meta.get("worlds"):
        return not store.all_characters()
    if len(meta["worlds"]) != 1:
        return False
    defaults = set(store.default_character_ids())
    if set(store.all_characters()) - defaults:
        return False
    if _custom_personas():
        return False
    for fname in LIST_FILES:            # 一覧を直してある data は空ではない (置き換えで消さない)
        mine = store.load(store.dpath(fname))
        if mine is None:
            continue
        default = store.load(os.path.join(store.DEFAULTS, fname))
        if store.obj_hash(mine) != store.obj_hash(default):
            return False
    wid = meta["worlds"][0]["id"]
    if set(store.load_cast(wid)) - defaults:
        return False
    for sub in ("chats", "log"):
        for f in glob.glob(store.dpath("worlds", wid, sub, "*.json")):
            data = store.load(f)
            items = data.get("items") if isinstance(data, dict) else data
            if items:
                return False
    return True


def _read_zip(data):
    if isinstance(data, str):
        data = base64.b64decode(data.split(",", 1)[1] if data.startswith("data:") else data)
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ValueError("Comfy LIFE のセーブ (zip) ではありません")
    try:
        info = json.loads(z.read(MANIFEST).decode("utf-8"))
    except KeyError:
        z.close()
        raise ValueError("Comfy LIFE のセーブ (zip) ではありません（%s がありません）" % MANIFEST)
    if info.get("format") != FORMAT:
        z.close()
        raise ValueError("Comfy LIFE のセーブではありません")
    if int(info.get("version") or 0) > VERSION:
        z.close()
        raise ValueError("新しい版のアプリで書き出したセーブです（このアプリを新しくしてください）")
    if sum(i.file_size for i in z.infolist()) > MAX_IMPORT:
        z.close()
        raise ValueError("大きすぎます")
    entries = {}
    for i in z.infolist():
        if i.is_dir():
            continue
        parts = _safe_rel(i.filename)
        if parts is None:
            z.close()
            raise ValueError("セーブの中に読めないパスがあります: %s" % i.filename)
        entries["/".join(parts)] = i
    return z, info, entries


def _incoming(z, entries, folder):
    out = []
    for key in sorted(entries):
        if key.startswith(folder + "/") and key.endswith(".json") and key.count("/") == 1:
            o = json.loads(z.read(entries[key]).decode("utf-8-sig"))
            if isinstance(o, dict) and o.get("id"):
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", str(o["id"])) or ".." in str(o["id"]):
                    raise ValueError("セーブの中に読めない id があります: %s" % o["id"])
                out.append(o)
    return out


def _import_images(z, entries):
    imgs = 0
    for key, i in entries.items():
        if key.startswith("images/"):
            full = store.dpath("images", *key.split("/")[1:])
            if not os.path.exists(full):
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "wb") as f:
                    f.write(z.read(i))
                imgs += 1
    if "images_index.json" in entries:
        idx = store.load(store.dpath("images", "index.json"), {}) or {}
        for k, v in json.loads(z.read(entries["images_index.json"]).decode("utf-8")).items():
            cur = idx.setdefault(k, [])
            paths = {im.get("path") for im in cur}
            cur.extend(im for im in v if im.get("path") not in paths)
        store.save(store.dpath("images", "index.json"), idx)
    return imgs


def _validate_entries(z, entries, kind):
    """書き込む前に、読む JSON が全部読めることと、丸ごとの置き換えで書く先が決まった所だけであることを確かめる
    (途中で壊れていて、一部だけ足された / 消えた、にならないように)."""
    for key, i in entries.items():
        if key.endswith(".json") or key.endswith(".seen") or key.endswith(".shops") or key.endswith(".presets"):
            try:
                json.loads(z.read(i).decode("utf-8-sig"))
            except (ValueError, UnicodeDecodeError):
                raise ValueError("セーブの中の %s が壊れています" % key)
    if kind == "all":
        meta = json.loads(z.read(entries["worlds.json"]).decode("utf-8-sig")) if "worlds.json" in entries else None
        if not isinstance(meta, dict) or not meta.get("worlds"):
            raise ValueError("丸ごとのセーブに worlds.json がありません")


def import_world(data, name=None, apply_settings=False):
    """zip (バイト列か base64 の文字列) を読み込む. 要約を返す (切り替えはしない).

    ワールド 1 つの zip は新しいワールドとして足す。丸ごとの zip は、空の data なら
    丸ごと置き換え、そうでなければワールドごとに足す。設定・workflow は
    apply_settings のときだけ当てる (既定は当てない)。"""
    z, info, entries = _read_zip(data)
    with z:
        _validate_entries(z, entries, info.get("kind"))
        if info.get("kind") == "all" and _is_empty_data():
            return _replace_all(z, info, entries, apply_settings)

        # 一覧と性格を先に合わせ、参照の付け替えを決める
        outfit_ren, outfits_added = ({}, [])
        pose_ren, poses_added = ({}, [])
        if "lists/outfits.json" in entries:
            outfit_ren, outfits_added = _merge_list(
                "outfits.json", json.loads(z.read(entries["lists/outfits.json"]).decode("utf-8-sig")), "o")
        if "lists/poses.json" in entries:
            pose_ren, poses_added = _merge_list(
                "poses.json", json.loads(z.read(entries["lists/poses.json"]).decode("utf-8-sig")), "q")
        persona_ren, personas_added = _merge_personas(_incoming(z, entries, "personas"))
        simple_added = _merge_simple_lists(z, entries)

        def fix(o):
            return _rename_refs(o, outfit_ren, pose_ren, persona_ren)

        # 定義: 同じ id が無ければそのまま, 同じ中身ならこちらのもの, 違えば別の人として新しい id
        here = store.all_characters()
        ren, added, same = {}, [], []
        incoming = _incoming(z, entries, "characters")
        for c in incoming:
            old = here.get(c["id"])
            if old is not None and same_person(old, fix(c)):
                same.append(c["id"])
                continue
            if old is not None:
                ren[c["id"]] = "c" + uuid.uuid4().hex[:8]
        for c in incoming:
            if c["id"] in same:
                continue
            c = fix(dict(c, id=ren.get(c["id"], c["id"])))
            c["imported"] = {"t": time.time(), "from": (info.get("world") or {}).get("name", "")}
            store.save_character(c)
            added.append(c["id"])

        # ワールド: 新しい id のフォルダへ. JSON はキャラ id と服・ポーズの参照を付け替え, ファイル名 (<id>.json) も
        if info.get("kind") == "all":
            src_worlds = [(w.get("id"), w.get("name", ""), "worlds/%s/" % w.get("id"))
                          for w in info.get("worlds") or []]
        else:
            src_worlds = [(info.get("world_id"), (info.get("world") or {}).get("name", ""), "world/")]
        meta = store.load_worlds()
        results, total_files = [], 0
        for src_id, src_name, prefix in src_worlds:
            wid = "w" + uuid.uuid4().hex[:8]
            wdir = store.dpath("worlds", wid)
            n = 0
            for key, i in entries.items():
                if not key.startswith(prefix):
                    continue
                parts = key[len(prefix):].split("/")
                if not parts or not parts[0]:
                    continue
                stem, ext = os.path.splitext(parts[-1])
                if ext == ".json" and stem in ren:
                    parts[-1] = ren[stem] + ext
                full = os.path.join(wdir, *parts)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                raw = z.read(i)
                if ext == ".json":
                    o = json.loads(raw.decode("utf-8-sig"))
                    o = fix(_rename_deep(o, ren) if ren else o)
                    store.save(full, o)
                else:
                    with open(full, "wb") as f:
                        f.write(raw)
                n += 1
            store.init_world(wid)        # 欠けている定義類は既定で補う
            src = dict(info.get("world") or {}) if info.get("kind") != "all" else {}
            w = {k: v for k, v in src.items() if k in ("alone", "start_bonds", "created")}
            if w.get("start_bonds") and ren:
                w["start_bonds"] = _rename_deep(w["start_bonds"], ren)
            nm = (name or "").strip() if len(src_worlds) == 1 else ""
            nm = nm or src_name or "読み込んだワールド"
            if not (name or "").strip() and nm in [x.get("name") for x in meta["worlds"]]:
                nm += "（読み込み）"
            w.update(id=wid, name=nm,
                     imported={"t": time.time(), "name": src_name,
                               "with_images": bool(info.get("with_images"))})
            w.setdefault("created", time.time())
            meta["worlds"].append(w)
            results.append({"id": wid, "name": nm, "files": n})
            total_files += n
        store.save_worlds(meta)

        imgs = _import_images(z, entries)
        applied, backup = _apply_settings(z, entries) if apply_settings else ([], None)

    first = results[0] if results else {"id": None, "name": "", "files": 0}
    return {"id": first["id"], "name": first["name"], "worlds_added": results, "files": total_files,
            "characters": len(incoming), "added": added, "renamed": ren, "same": same,
            "personas": personas_added, "personas_renamed": persona_ren,
            "outfits_added": outfits_added, "outfits_renamed": outfit_ren,
            "poses_added": poses_added, "poses_renamed": pose_ren,
            "lists_added": simple_added, "images": imgs,
            "settings_applied": applied, "settings_backup": backup,
            "replaced": False, "with_images": bool(info.get("with_images"))}


def _replace_all(z, info, entries, apply_settings):
    """丸ごとの zip を空の data へ戻す (id もそのまま). 通知の鍵・サーバの印は触らない."""
    store.backup("丸ごとのセーブを読み込む前に")
    for name_ in ("worlds", "characters", "personas"):
        shutil.rmtree(store.dpath(name_), ignore_errors=True)
    for fname in LIST_FILES + MARK_FILES + ("worlds.json",):
        p = store.dpath(fname)
        if os.path.exists(p):
            os.remove(p)
    n = 0
    for key, i in entries.items():
        parts = key.split("/")
        if key.startswith("worlds/") and len(parts) >= 3:
            full = store.dpath("worlds", *parts[1:])
        elif (key.startswith("characters/") or key.startswith("personas/")) and len(parts) == 2 \
                and parts[1].endswith(".json"):
            full = store.dpath(*parts)
        elif key.startswith("lists/") and len(parts) == 2 and parts[1] in LIST_FILES:
            full = store.dpath(parts[1])
        elif key.startswith("marks/") and len(parts) == 2 and parts[1] in MARK_FILES:
            full = store.dpath(parts[1])
        elif key == "worlds.json":
            full = store.dpath("worlds.json")
        else:
            continue        # 設定・秘密・知らないファイルは、ここでは書かない
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(z.read(i))
        n += 1
    meta = store.load_worlds()
    for w in meta.get("worlds") or []:
        store.init_world(w["id"])
    if meta.get("current") not in [w["id"] for w in meta.get("worlds") or []]:
        meta["current"] = (meta.get("worlds") or [{}])[0].get("id")
        store.save_worlds(meta)
    imgs = _import_images(z, entries)
    applied, backup = _apply_settings(z, entries) if apply_settings else ([], None)
    first = (meta.get("worlds") or [{}])[0]
    return {"id": meta.get("current"), "name": first.get("name", ""),
            "worlds_added": [{"id": w["id"], "name": w.get("name", "")} for w in meta.get("worlds") or []],
            "files": n, "characters": len(info.get("characters") or []), "added": [], "renamed": {},
            "same": [], "personas": [], "personas_renamed": {}, "outfits_added": [],
            "outfits_renamed": {}, "poses_added": [], "poses_renamed": {}, "lists_added": {},
            "images": imgs, "settings_applied": applied, "settings_backup": backup,
            "replaced": True, "with_images": bool(info.get("with_images"))}
