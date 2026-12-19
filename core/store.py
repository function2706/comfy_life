"""ファイル入出力とデータディレクトリの初期化.

data/ の構成:
- 全体共通: settings.json (ComfyUI・LLM・表示) / personas/ / workflow.json / images/ (画像と索引) / worlds.json
            characters/ (キャラクターの定義. どのワールドで編集しても全ワールドに反映)
- ワールドごと (data/worlds/<id>/): cast.json (このワールドに現れている定義の id) / state/ log/ (各キャラの個体)
            player.json relations.json local.json people.json と定義類
"""
import copy
import glob
import hashlib
import json
import os
import shutil
import threading
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULTS = os.path.join(BASE, "defaults")
_DEF_ROOT = os.path.abspath(DEFAULTS) + os.sep
DATA = os.environ.get("KURASHI_DATA") or os.path.join(BASE, "data")
WORLD = None          # いま開いているワールドの id
DEF_FILES = ("params.json", "actions.json", "world.json", "minigames.json", "events.json", "approaches.json")
# ワールドごとに持つもの (data 直下にあった旧形式からの移行対象)
WORLD_ITEMS = ("state", "log", "player.json", "relations.json") + DEF_FILES
# settings のうちワールドごとに持つ項目 (local.json へ)
WORLD_SETTING_KEYS = ("active_character",)


def dpath(*p):
    return os.path.join(DATA, *p)


def wpath(*p):
    """いま開いているワールドのデータ."""
    return os.path.join(DATA, "worlds", WORLD, *p)


def _world_setting_key(k):
    return k in WORLD_SETTING_KEYS or k.startswith("seen_")


_DEF_TEXT = {}          # 既定 (defaults/) の中身の文字列: パス -> ((更新時刻, 大きさ), 文字列)


def _defaults_text(p):
    """既定のファイルは, 更新時刻と大きさが同じなら前に読んだ文字列を使う (開くのが 1 回 2ms ほどと重く,
    App を作るたびに 50 ほど開いていた). 読み解きは毎回するので, 返すものは呼ぶたびに別のオブジェクト."""
    try:
        ap = os.path.abspath(p)
        if not ap.startswith(_DEF_ROOT):
            return None
        stt = os.stat(ap)
    except OSError:
        return None
    key = (stt.st_mtime_ns, stt.st_size)
    hit = _DEF_TEXT.get(ap)
    if hit and hit[0] == key:
        return hit[1]
    with open(ap, encoding="utf-8-sig") as f:
        text = f.read()
    _DEF_TEXT[ap] = (key, text)
    return text


def load(p, default=None):
    # 同期ソフト (BOX など) やウイルス対策ソフトが書いた直後のファイルを一瞬つかんでいると開けないので, save と同じく待ってやり直す
    for i in range(10):
        try:
            text = _defaults_text(p)
            if text is not None:
                return json.loads(text)
            with open(p, encoding="utf-8-sig") as f:   # メモ帳で保存した BOM 付きも読めるように
                return json.load(f)
        except FileNotFoundError:
            return default
        except PermissionError:
            if i == 9 or os.path.isdir(p):
                raise
            time.sleep(0.05 * (i + 1))


def save(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = "%s.%d.%d.tmp" % (p, os.getpid(), threading.get_ident())     # 同時に保存しても一時ファイルがぶつからないように
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    # Windows ではウイルス対策ソフトなどが直前のファイルを一瞬つかんでいて置き換えに失敗することがある
    for i in range(10):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            if i == 9:
                raise
            time.sleep(0.05 * (i + 1))


def obj_hash(o):
    """設定項目の指紋 (キー順に依存しない)."""
    return hashlib.md5(json.dumps(o, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def deep_merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


BACKUP_KEEP = 5                 # 移行前のバックアップを残す世代数
BACKUP_MARK = "_backup.txt"
_backed_up = set()             # この起動でもうバックアップした data/ (一回の起動で一度だけ)


def backup_dir():
    """移行前のバックアップの置き場所 (data/ の隣の data_backup/)."""
    return DATA.rstrip("/\\") + "_backup"


def backup(reason):
    """形式が変わる移行の前に, data/ を data_backup/<日時>/ へ丸ごと写す. 画像フォルダは大きいので除き, 画像の索引だけ含める.
    古いバックアップは BACKUP_KEEP 世代だけ残す. 一回の起動で一度だけ. 写せなくても起動は止めない. 写した先を返す."""
    if DATA in _backed_up or not os.path.isdir(DATA):
        return None
    _backed_up.add(DATA)
    root = backup_dir()
    name = time.strftime("%Y%m%d-%H%M%S")
    dst = os.path.join(root, name)
    i = 1
    while os.path.exists(dst):
        i += 1
        dst = os.path.join(root, "%s-%d" % (name, i))
    img = os.path.normcase(os.path.abspath(dpath("images")))

    def skip(d, names):
        if os.path.normcase(os.path.abspath(d)) == img:
            return [n for n in names if n != "index.json"]
        # server.lock は動いているサーバが鍵をかけたまま持っている (Windows では読めず, 写しが丸ごと失敗扱いになる)
        return [n for n in names if n.endswith(".tmp") or (d == DATA and n in ("server.log", "server.lock", "server.url"))]
    try:
        shutil.copytree(DATA, dst, ignore=skip)
        with open(os.path.join(dst, BACKUP_MARK), "w", encoding="utf-8") as f:
            f.write("%s\n%s のデータを, 移行の前に写したもの. 戻すときは data/ をこの中身で置き換える.\n" % (reason, name))
    except OSError as e:
        print("[WARN] 移行前のバックアップに失敗しました: %s" % e)
        return None
    olds = sorted(d for d in os.listdir(root) if os.path.isfile(os.path.join(root, d, BACKUP_MARK)))
    for d in olds[:-BACKUP_KEEP]:
        shutil.rmtree(os.path.join(root, d), ignore_errors=True)
    return dst


def pending_migrations(meta):
    """起動時に data/ の形式を変える移行のうち, まだ済んでいないもの (理由の文字列のリスト)."""
    out = []
    if not meta or not meta.get("worlds"):
        if any(os.path.exists(dpath(n)) for n in WORLD_ITEMS + ("characters", "settings.json")):
            out.append("data 直下の旧形式を最初のワールドへ移す")
    for w in (meta or {}).get("worlds") or []:
        if not _done(dpath("worlds", w["id"], "characters")):
            out.append("ワールド %s のキャラを全体の定義へ移す" % w["id"])
    if not _done(dpath("registry", "characters")):
        out.append("registry/characters を全体の定義へ移す")
    if _legacy_routine(load(dpath("settings.json"), {}) or {}):
        out.append("行動パターンの散歩・買い物・カフェを「外出 + 行き先」に読み替える")
    if any(c and "life" not in c for c in (load(f) for f in glob.glob(dpath("characters", "*.json")))):
        out.append("キャラクターに生活の型を割り当てて、予定を作り直す")
    if any("with" in (load(dpath("worlds", w["id"], "player.json")) or {}) for w in (meta or {}).get("worlds") or []):
        out.append("「誰と」(with) をあなたの Activity (presence) の中へ移す")
    return out


def migrate_with_all(meta):
    """各ワールドの player.json の直下の with を presence の中へ (A24. 済んでいれば何もしない)."""
    from .bonds import migrate_with
    for w in (meta or {}).get("worlds") or []:
        p = dpath("worlds", w["id"], "player.json")
        ps = load(p)
        if ps and migrate_with(ps):
            save(p, ps)


def _legacy_routine(s):
    from .places import LEGACY_DO
    days = ((s.get("offline") or {}).get("days")) or {}
    return any(b.get("do") in LEGACY_DO for d in days.values() for b in d or [])


def migrate_routine():
    """設定の行動パターン (settings.offline.days) の 散歩・買い物・カフェ を 外出 + 行き先 に書き換える (済んでいれば何もしない)."""
    s = load(dpath("settings.json"), {}) or {}
    if not _legacy_routine(s):
        return False
    from .offline import normalize
    days = s["offline"]["days"]
    for d in list(days):
        days[d] = [normalize(b) for b in days[d] or []]
    save(dpath("settings.json"), s)
    return True


def bootstrap():
    """data/ を用意する. 旧形式 (data 直下にキャラ・状態・ログ) なら最初のワールドへ移す (その前にバックアップ)."""
    global WORLD
    meta = load(dpath("worlds.json"))
    todo = pending_migrations(meta)
    if todo:
        backup(" / ".join(todo))
    os.makedirs(dpath("images"), exist_ok=True)
    if not meta or not meta.get("worlds"):
        wid = "w1"
        wdir = dpath("worlds", wid)
        os.makedirs(wdir, exist_ok=True)
        for name in WORLD_ITEMS:
            if os.path.exists(dpath(name)) and not os.path.exists(os.path.join(wdir, name)):
                shutil.move(dpath(name), os.path.join(wdir, name))
        s = load(dpath("settings.json"))
        if s:
            local = {k: s.pop(k) for k in list(s) if _world_setting_key(k)}
            if local:
                save(os.path.join(wdir, "local.json"), local)
                save(dpath("settings.json"), s)
        # 旧形式の data/characters はそのまま全体の定義になり, 最初のワールドにはその全員が現れる
        ids = [os.path.splitext(os.path.basename(f))[0] for f in sorted(glob.glob(dpath("characters", "*.json")))]
        if ids:
            save(os.path.join(wdir, "cast.json"), ids)
        meta = {"current": wid, "worlds": [{"id": wid, "name": "最初のワールド", "created": time.time()}]}
        save(dpath("worlds.json"), meta)
    migrate_characters(meta)
    migrate_routine()
    migrate_with_all(meta)
    from . import lifetype
    lifetype.migrate_defs()          # 生活の型 (life の無い定義だけ. 済んでいれば何もしない)
    from . import wardrobe
    wardrobe.migrate_fashion()       # 服の好み (fashion の無い定義だけ. 生活の型のあと: 初期値が暮らしを見る)
    if meta.get("current") not in [w["id"] for w in meta["worlds"]]:
        meta["current"] = meta["worlds"][0]["id"]
        save(dpath("worlds.json"), meta)
    WORLD = meta["current"]
    init_world(WORLD)


def init_world(wid, copy_from=None, cast=None):
    """ワールドのフォルダを用意する. 定義類は copy_from のワールド (無ければ defaults/) から複製.
    顔ぶれ (cast.json) は cast を渡せばそれ, copy_from ならその顔ぶれ, どちらも無ければ既定のキャラ."""
    wdir = dpath("worlds", wid)
    src = dpath("worlds", copy_from) if copy_from else DEFAULTS
    for d in ("state", "log"):
        os.makedirs(os.path.join(wdir, d), exist_ok=True)
    for name in DEF_FILES:
        if not os.path.exists(os.path.join(wdir, name)):
            f = os.path.join(src, name)
            shutil.copyfile(f if os.path.exists(f) else os.path.join(DEFAULTS, name), os.path.join(wdir, name))
    if copy_from and not os.path.exists(os.path.join(wdir, "local.json")):
        loc = {k: v for k, v in (load(os.path.join(src, "local.json"), {}) or {}).items() if k.startswith("seen_")}
        save(os.path.join(wdir, "local.json"), loc)
    if cast is not None:
        save(os.path.join(wdir, "cast.json"), list(cast))
    elif not os.path.exists(os.path.join(wdir, "cast.json")):
        if copy_from:
            save(os.path.join(wdir, "cast.json"), load(os.path.join(src, "cast.json"), []) or [])
        else:
            save(os.path.join(wdir, "cast.json"), ensure_default_characters())


def default_character_ids():
    return [os.path.splitext(os.path.basename(f))[0] for f in sorted(glob.glob(os.path.join(DEFAULTS, "characters", "*.json")))]


def ensure_default_characters():
    """既定のキャラの定義を全体の定義に入れる (まだ無ければ). その id のリストを返す."""
    ids = []
    for f in sorted(glob.glob(os.path.join(DEFAULTS, "characters", "*.json"))):
        c = load(f)
        if c and c.get("id"):
            if not os.path.exists(dpath("characters", c["id"] + ".json")):
                save(dpath("characters", c["id"] + ".json"), c)
            ids.append(c["id"])
    return ids


def _same_def(a, b):
    strip = lambda c: {k: v for k, v in c.items() if k not in ("prompt_history", "met", "icon", "icon_seed", "imported")}  # noqa: E731
    return obj_hash(strip(a)) == obj_hash(strip(b))


MIGRATED_MARK = "_migrated.txt"


def _retire(d):
    """移行が済んだ古いフォルダを .migrated に改名して残す. Windows でフォルダが使用中 (エクスプローラーで開いている,
    ウイルス対策・同期ソフトが掴んでいる など) で改名できなければ, 中に「移行済み」の印を置いてそのまま残す."""
    for i in range(5):
        try:
            os.replace(d, d + ".migrated")
            return
        except OSError:
            time.sleep(0.3)
    try:
        with open(os.path.join(d, MIGRATED_MARK), "w", encoding="utf-8") as f:
            f.write("このフォルダは移行済みです (使われません). 削除してかまいません.")
    except OSError:
        pass


def _done(d):
    return not os.path.isdir(d) or os.path.exists(os.path.join(d, MIGRATED_MARK))


def migrate_characters(meta):
    """以前の形式 (ワールドごとに characters/ を持つ, 登録だけの registry/characters/) を, 全体の定義 + 顔ぶれへ移す.
    同じ id で中身が違うものは, 別のキャラとして新しい id を振り, そのワールドの記録の参照も付け替える."""
    import uuid
    for w in meta.get("worlds") or []:
        wdir = dpath("worlds", w["id"])
        cdir = os.path.join(wdir, "characters")
        if _done(cdir):
            continue
        cast = load(os.path.join(wdir, "cast.json"), []) or []
        rename = {}
        for f in sorted(glob.glob(os.path.join(cdir, "*.json"))):
            c = load(f)
            if not c or not c.get("id"):
                continue
            cid = c["id"]
            g = load(dpath("characters", cid + ".json"))
            if g is not None and not _same_def(g, c):
                # 前回の移行が途中で止まっていた場合に二重に作らないよう, 同じ中身の定義が既にあればそれを使う
                same = next((x for x in (load(f2) for f2 in glob.glob(dpath("characters", "*.json")))
                             if x and x.get("id") != cid and _same_def(x, dict(c, id=x.get("id")))), None)
                new = same["id"] if same else "c" + uuid.uuid4().hex[:8]
                rename[cid] = new
                c["id"] = cid = new
            if g is None or cid != (g or {}).get("id"):
                save(dpath("characters", cid + ".json"), c)
            if cid not in cast:
                cast.append(cid)
        save(os.path.join(wdir, "cast.json"), cast)
        if rename:
            _rename_refs(w["id"], rename, meta)
        _retire(cdir)                               # 念のため残す (使わない)
    rdir = dpath("registry", "characters")
    if not _done(rdir):
        for f in sorted(glob.glob(os.path.join(rdir, "*.json"))):
            c = load(f)
            if not c or not c.get("id"):
                continue
            g = load(dpath("characters", c["id"] + ".json"))
            if g is not None and not _same_def(g, c):
                c["id"] = "c" + uuid.uuid4().hex[:8]
            if g is None or not _same_def(g, c):
                save(dpath("characters", c["id"] + ".json"), c)
        _retire(rdir)
    save(dpath("worlds.json"), meta)


def _rename_refs(wid, ren, meta):
    """そのワールドの記録の中のキャラ id を付け替える (状態・ログ・関係・間柄・選択中・出会い)."""
    wdir = dpath("worlds", wid)
    for sub in ("state", "log"):
        for old, new in ren.items():
            p = os.path.join(wdir, sub, old + ".json")
            if os.path.exists(p):
                os.replace(p, os.path.join(wdir, sub, new + ".json"))
    r = lambda x: ren.get(x, x)  # noqa: E731
    rel = load(os.path.join(wdir, "relations.json"))
    if rel:
        save(os.path.join(wdir, "relations.json"), {r(a): {r(b): v for b, v in m.items()} for a, m in rel.items()})
    loc = load(os.path.join(wdir, "local.json"))
    if loc and loc.get("active_character") in ren:
        loc["active_character"] = ren[loc["active_character"]]
        save(os.path.join(wdir, "local.json"), loc)
    ps = load(os.path.join(wdir, "player.json"))
    if ps:
        ps["bonds"] = {r(k): v for k, v in (ps.get("bonds") or {}).items()}
        pw = (ps.get("presence") or {}).get("with")
        if isinstance(pw, dict) and pw.get("cid") in ren:
            pw["cid"] = ren[pw["cid"]]
        for k in ("with", "encounter"):
            if isinstance(ps.get(k), dict) and ps[k].get("cid") in ren:
                ps[k]["cid"] = ren[ps[k]["cid"]]
            if isinstance(ps.get(k), dict) and ps[k].get("with") in ren:
                ps[k]["with"] = ren[ps[k]["with"]]
        save(os.path.join(wdir, "player.json"), ps)
    ppl = load(os.path.join(wdir, "people.json"))
    if ppl:
        for pr in ppl.values():
            if pr.get("cid") in ren:
                pr["cid"] = ren[pr["cid"]]
        save(os.path.join(wdir, "people.json"), ppl)
    for w in meta.get("worlds") or []:
        if w["id"] == wid and w.get("start_bonds"):
            w["start_bonds"] = {r(k): v for k, v in w["start_bonds"].items()}


def sync_list_defaults(fname):
    """全体の一覧 (服・ポーズなど. data/<fname>) に, 既定 (defaults/<fname>) に後から増えた項目を一度だけ足す.
    消したものは戻さない (足したことのある id を data/<fname>.seen に覚える). 一覧 (無ければ既定) を返す."""
    items = load(dpath(fname))
    defaults = load(os.path.join(DEFAULTS, fname), []) or []
    seen_f = dpath(fname + ".seen")
    if items is None:
        items = [dict(d) for d in defaults]
        save(dpath(fname), items)
        save(seen_f, [d.get("id") for d in defaults])
        return items
    seen = load(seen_f)
    have = {o.get("id") for o in items}
    if seen is None:
        seen = list(have)
    from . import defaults_sync
    followed = defaults_sync.follow_list(fname[:-5], items)      # 過去の既定のままの項目は最新の既定に (直したものは触らない. S70)
    new = [dict(d) for d in defaults if d.get("id") not in have and d.get("id") not in seen]
    if new or followed:
        items = items + new
        save(dpath(fname), items)
    all_ids = sorted(set(seen) | {d.get("id") for d in defaults})
    if all_ids != sorted(seen):
        save(seen_f, all_ids)
    return items


def load_worlds():
    return load(dpath("worlds.json"), {"current": WORLD, "worlds": []})


def save_worlds(meta):
    save(dpath("worlds.json"), meta)


OLD_LLM_SYSTEM = ("あなたは「{name}」というキャラクターです。{player}と一緒に暮らしています。{name}は{player}を「{call}」と呼びます。\n"
                  "性格・口調: {persona}\n出力は{name}のセリフだけ。1〜3文の自然な日本語で、地の文・カッコ書きの説明・話者名は書かない。")


def load_settings():
    mine = load(dpath("settings.json"), {}) or {}
    from . import defaults_sync
    defaults_sync.follow_prompt(mine)          # 共通プロンプトが過去の既定のままなら, 最新の既定を使う (S70. 次に保存したとき書き換わる)
    s = deep_merge(load(os.path.join(DEFAULTS, "settings.json"), {}), mine)
    # あなたの名前は player.name だけ. 以前の player_name は, player.name が無ければそこへ移す (次に保存したとき消える)
    old = s.pop("player_name", None)
    if old and not (mine.get("player") or {}).get("name"):
        s.setdefault("player", {})["name"] = old
    # LLM のプロンプトが以前の既定 (「{player}と一緒に暮らしています」の決め打ち) のままなら, 今の既定に (間柄は毎回足している)
    llm = s.get("llm") or {}
    if llm.get("system") == OLD_LLM_SYSTEM:
        llm["system"] = (load(os.path.join(DEFAULTS, "settings.json"), {}).get("llm") or {}).get("system", "")
    for k in list(s):
        if _world_setting_key(k):
            del s[k]
    s.update(load(wpath("local.json"), {}) or {})
    return s


def save_settings(s):
    """全体共通の設定は data/settings.json, ワールドごとの項目は local.json へ分けて保存."""
    save(dpath("settings.json"), {k: v for k, v in s.items() if not _world_setting_key(k)})
    save(wpath("local.json"), {k: v for k, v in s.items() if _world_setting_key(k)})


def all_characters():
    """全体の定義 (どのワールドに現れているかを問わない)."""
    out = {}
    for f in sorted(glob.glob(dpath("characters", "*.json"))):
        c = load(f)
        if c and c.get("id"):
            out[c["id"]] = c
    return out


def load_cast(wid=None):
    return list(load(dpath("worlds", wid or WORLD, "cast.json"), []) or [])


def save_cast(ids, wid=None):
    save(dpath("worlds", wid or WORLD, "cast.json"), list(dict.fromkeys(ids)))


def worlds_with(cid):
    """その定義が現れているワールドの id."""
    return [w["id"] for w in load_worlds().get("worlds") or [] if cid in load_cast(w["id"])]


def load_characters():
    """いまのワールドに現れているキャラ (全体の定義のうち, 顔ぶれにあるもの)."""
    chars = {}
    for cid in load_cast():
        c = load(dpath("characters", cid + ".json"))
        if c and c.get("id"):
            chars[c["id"]] = c
    return chars


# 条件が変わって, セリフのキーが変わったもの (旧 → 新). 編集分に旧いキーしかなければ, 新しいキーとして読む
LINE_RENAMES = {"side_job.task_ok_ge_45__free_true": "side_job.fast", "side_job.task_ng_ge_8__free_true": "side_job.sloppy",
                "sleep_together.affection_lt_50__asleep_false": "sleep_together.refuse"}      # A101: 添い寝の断りは, 好感度の線からふれあいの判定へ

# 既定のセリフを書き直したもの (キー → {以前の既定の文: 新しい文}). 編集分に以前の既定の文がそのまま残っていれば, 新しい文として読む
# (編集した性格は丸ごと data/personas に写るので, 既定を直しても届かない. 自分で書いた文は触らない. 読むたびに当てる = ファイルは書き換えない)
# 2026-11-29: 散歩の誘いで「天気いいし」とわざわざ天気を理由にしていたのが不自然 (雨でも言っていた)
LINE_REWRITES = {"ap.walk_invite.call": {
    "お天気いいし、ちょっとお散歩行かない？ 手、つないで。": "ねぇ、ちょっとお散歩行かない？ 手、つないで。",
    "天気いいし、ちょっと散歩でも行かない？ たまには体動かしなさい。": "ちょっと散歩でも行かない？ たまには体動かしなさい。",
    "天気いいし、ちょっと散歩行かない？ なんなら走ってもいいよ！": "ちょっと散歩行かない？ なんなら走ってもいいよ！",
    "天気いいし、ちょっと散歩でも行かない？ 今日は体が軽いの。": "ちょっと散歩でも行かない？ 今日は体が軽いの。",
    "天気、いい。……散歩、行かない？": "……散歩、行かない？",
    "天気いいね。……ちょっと散歩でも行かない？ 外の空気が、こっちを手招きしてる。": "ちょっと散歩でも行かない？ 外の空気が、こっちを手招きしてる。",
    "お天気いいし、ちょっとお散歩行かない？": "ちょっとお散歩行かない？ 体、動かしたい気分！",
    "天気、いいですし……ちょっと散歩でも、行きませんか……？ {fp}とでよければ": "あの……ちょっと散歩でも、行きませんか……？ {fp}とでよければ",
    "天気いいしさ、ちょっと散歩行かない？（袖をくいくい引いてくる）": "ねぇ、ちょっと散歩行かない？（袖をくいくい引いてくる）",
    "天気いいし、ちょっと散歩でも行かない？": "ちょっと散歩でも行かない？",
    "ねぇ、天気いいよ～。散歩行こ？ ずっと家にいるとカビ生えちゃうよ？": "ねぇ、散歩行こ？ ずっと家にいるとカビ生えちゃうよ？",
    "天候良好。……少し散歩に行かない？": "少し散歩に行かない？ ずっと座っていたし。",
    "いい天気ね。少し散歩に付き合いなさい。": "少し散歩に付き合いなさい。",
    "天気、いい。……散歩、行く？（窓の外を指さした）": "……散歩、行く？（上着を手に取って、こっちを見た）",
    "いいお天気だし、少しお散歩に行かない？": "少しお散歩に行かない？ 外の空気が吸いたいの。",
    "天気いいしさ、ちょっと散歩でも行かない？": "ちょっと散歩でも行かない？ 昔みたいに、そのへんぶらっと。",
    "天気もいいし、少し散歩にでも行かないか？": "少し散歩にでも行かないか？ 体がなまってきた。",
    "お天気いいわねぇ。ちょっとお散歩でも行かない？": "ちょっとお散歩でも行かない？ のんびり歩きたい気分なの。",
    "天気いいし、ちょっと散歩でも行かない？ 日光浴はセロトニンにいいんだよ。": "ちょっと散歩でも行かない？ 歩くと頭の巡りがよくなるんだよ。",
    "天気がいいわ。散歩に行くわよ。{call}もついてきなさい。": "散歩に行くわよ。{call}もついてきなさい。",
    "天気いいですし、ちょっと散歩でも行きません？ 座りっぱなしは体に悪いですよ。": "ちょっと散歩でも行きません？ 座りっぱなしは体に悪いですよ。",
    "天気いいし、ちょっと散歩でも行かないか？": "ちょっと散歩でも行かないか？ 気分転換に。",
    "いいお天気ですね。ちょっとお散歩、行きませんか？": "あの、ちょっとお散歩、行きませんか？",
    "ねぇ、天気いいよ！ ちょっとお散歩行かない？": "ちょっとお散歩行かない？ 外、なにかありそうな気がする！",
    "天気いいし……ちょっと散歩、付き合いなさいよ。": "……ちょっと散歩、付き合いなさいよ。",
    "て、天気、いいですし……ちょっとお散歩、行きませんか……？": "あ、あの……ちょっとお散歩、行きませんか……？",
    "天気いいですし、ちょっと散歩でも行きません？ ……{fp}から言うの、珍しいですよ。": "ちょっと散歩でも行きません？ ……{fp}から言うの、珍しいですよ。",
}}


def rewrite_lines(lines):
    """以前の既定の文のまま残っているセリフを, 書き直した文に読み替える (LINE_REWRITES). 何度当てても同じ."""
    for key, table in LINE_REWRITES.items():
        v = lines.get(key)
        if isinstance(v, list):
            lines[key] = [table.get(x, x) for x in v]
        elif isinstance(v, str):
            lines[key] = table.get(v, v)
    return lines


def load_personas():
    """性格プリセット. defaults/personas の上に data/personas (ユーザー編集分) を重ねる."""
    out = {}
    for d in (os.path.join(DEFAULTS, "personas"), dpath("personas")):
        for f in sorted(glob.glob(os.path.join(d, "*.json"))):
            p = load(f)
            if p and p.get("id"):
                lines = p.get("lines") or {}
                for old, new in LINE_RENAMES.items():
                    if old in lines:
                        lines.setdefault(new, lines.pop(old))
                rewrite_lines(lines)
                p["_custom"] = d != os.path.join(DEFAULTS, "personas")
                if p["_custom"] and p["id"] in out:
                    # 欄・セリフのうち過去の既定のまま残っているものは, 最新の既定に (S70. 自分で書いたものは触らない)
                    from . import defaults_sync
                    defaults_sync.follow_persona(p, out[p["id"]])
                if p["_custom"] and p["id"] in out:
                    # 傾向は編集前の既定を引き継ぐ. 編集したあとに既定へ足された傾向 (暑がり・寒がり … S38) も既定から補う
                    p["traits"] = dict(out[p["id"]].get("traits") or {}, **(p.get("traits") or {}))
                if p["_custom"] and p["id"] in out:
                    # 編集したあとに既定へ足されたセリフの場面は, 既定から補う (無いと共通のセリフになってしまう)
                    p["lines"] = dict(out[p["id"]].get("lines") or {}, **lines)
                out[p["id"]] = p
    return out


def save_persona(p):
    p = {k: v for k, v in p.items() if not k.startswith("_")}
    save(dpath("personas", p["id"] + ".json"), p)


def save_character(c):
    """定義を保存する (全ワールドに反映). 服の好みが無ければ初期値を書く (S36)."""
    from .wardrobe import default_fashion, norm_fashion
    c["fashion"] = norm_fashion(c["fashion"]) if isinstance(c.get("fashion"), dict) else default_fashion(c)
    save(dpath("characters", c["id"] + ".json"), c)


def delete_character(cid):
    """定義を消す. どこかのワールドに現れているなら消さない (呼ぶ側で確かめる)."""
    p = dpath("characters", cid + ".json")
    if os.path.exists(p):
        os.remove(p)
