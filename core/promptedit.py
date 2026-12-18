"""🧩 プロンプトの層 (ブロック) ごとの編集.

記録に残っている層 (parts: 共通 / キャラクター / 服装 / 場面 / 時間帯 / 状態 / 行動 / ポーズ / 反応 …) を, いまの定義と突き合わせ,
書き戻し先 (ref) を付ける. 書き戻すと, その定義 (設定の共通プロンプト・キャラの外見・時間帯・状態タグ・行動・反応・
あなたの見た目・組み込みの絵のプロンプト・ポーズの一覧) が変わり, この先の絵すべてに効く.
定義の場所がキー (層の key / pose・行動の id・時間帯や状態タグの名前) で分かる層は, 記録のあとで定義を直していても
いまの定義の文を出す (cur. 記録の文は rec) ので, 開き直しても直した文が見え, 続けて直せる.
反応は文の一致でしか引けないので, 文が変わっていれば書き戻さない.
服装など複数の定義から組み立てている層は書き戻さない (試し描きでだけ変えられる). 場面・部屋・足元・反応でも,
定義 1 つから来る層は key を持ち, その定義に書き戻せる (A88 段 b・c). キーの無い以前の記録の層は試しだけ. 場面で
キーが無く, 文がキャラの予定の行と同じなら, その行 (同じ文の行すべて) に書き戻す (sched. 12/19). ただし場面が
行動の一時シーンの定義のまま (層に ov: 行動の id) なら, その定義 (actions の override) に書き戻す (act_ov. いま続いている一時シーンにも).
記録に ref は持たせない: 開くたびに突き合わせる.

組み込みの行動 (返信の自撮り・写メ・話している表情 …) の文は組み込みの絵のプロンプト (core/prompts.py) にあり, 層は key を持つ.
"""
import copy
import os

from . import store

# 書き戻せない層の説明 (画面に出す)
FIXED_NOTE = {
    "服装": "服の一覧・持っている服・着替えから組み立てています（ここでは試しだけ。直すのは 設定 → 服の一覧 / キャラクター）",
    "場面": "予定・一時シーン・行き先から組み立てています（ここでは試しだけ。直すのは 設定 → キャラクターの予定 など）",
    "部屋": "部屋の雰囲気から自動で付きます（以前の記録では試しだけ）",
    "足元": "全身の絵の足元に自動で付きます（以前の記録では試しだけ）",
    "照れ": "照れの値で頬の赤さを決めた印です",
    "除外": "外したもの（ミニゲームの段階・反応や行動の表情を優先して外した状態の表情など）の印です",
    "ポーズ（以前": "以前の記録で、どのポーズか分かりません（試しだけ。直すのは 設定 → ポーズ・見せて）",
}
CHANGED = "設定が、この記録のときから変わっています（試しだけ）"
NEWER = "（この記録のあとで直してあります。いまの文を出しています）"

# 以前 (組み込みの絵のプロンプトより前) の記録の, 組み込みの行動の層 → キーの候補
LEGACY = {"_chat": ["chat_selfie"], "_say": ["say"], "_call_near": ["call_near"], "_encounter": ["encounter"],
          "_anniv": ["anniv"], "_favor": ["favor_done"], "_dress_self": ["dress_self"], "_photo": ["photo"],
          "_face": ["face.talk", "face.happy", "face.sulk", "face.quiet", "face.puzzled", "face.sleepy", "face.asleep"]}
_DEF = {}


def _default_prompt(key):
    if not _DEF:
        _DEF.update({o.get("id"): o for o in store.load(os.path.join(store.DEFAULTS, "prompts.json"), []) or []})
    return _DEF.get(key)


def _pn(d):
    return {"pos": (d or {}).get("pos") or "", "neg": (d or {}).get("neg") or ""}


def _same(d, p, neg=True):
    return (d.get("pos") or "") == (p.get("pos") or "") and (not neg or (d.get("neg") or "") == (p.get("neg") or ""))


def _one(found):
    return found[0] if len(found) == 1 else None


def _sched_rows(c, p):
    """キャラの予定の行 (と既定の場面) のうち, 文 (pos, neg) が p と同じで定義のキーを持たないもの."""
    rows = list((c or {}).get("schedule") or []) + ([c["default_activity"]] if isinstance((c or {}).get("default_activity"), dict) else [])
    return [r for r in rows if isinstance(r, dict) and not r.get("pkey") and (r.get("pos") or "").strip() and _same(r, p)]


def _prompt_ref(app, key):
    it = app.prompts.item(key)
    if not it:
        return None, "組み込みの絵のプロンプト「%s」が見つかりません（試しだけ）" % key, None
    return {"t": "prompt", "id": key}, "組み込みの絵「%s」（全ワールド共通。設定 → 組み込みの絵のプロンプト でも直せます）" % it["label"], _pn(it)


def _legacy_key(app, part, aid):
    """以前の記録の組み込みの行動の層: 文 (直す前の元の文 base も) が, いまの定義か既定の文と同じキー."""
    texts = [_pn(part)] + ([_pn(part["base"])] if part.get("base") else [])
    for k in LEGACY.get(aid) or []:
        cands = [_pn(app.prompts.item(k)), _pn(_default_prompt(k))]
        if any(_same(c, t) for c in cands for t in texts):
            return k
    return None


def resolve(app, part, cid, aid):
    """層 1 つの書き戻し先. (ref, 説明, いまの定義の文 {pos, neg} か None). ref が None なら書き戻せない."""
    src = part.get("src") or ""
    head = src.split(":", 1)[0].strip()
    rest = src.split(":", 1)[1].strip() if ":" in src else ""
    if part.get("key"):
        return _prompt_ref(app, part["key"])
    if part.get("ov"):                        # 行動の一時シーン (ベッドに誘う など) の場面の層
        a = next((x for x in app.actions if x.get("id") == part["ov"]), None)
        if not a or not isinstance(a.get("override"), dict):
            return None, CHANGED, None
        return {"t": "act_ov", "id": a["id"]}, "行動「%s」の一時シーンの場面（このワールド）" % a.get("name", ""), _pn(a["override"])
    if part.get("pose"):
        o = app.posing.get(part["pose"])
        if not o:
            return None, "ポーズの一覧から消えています（試しだけ）", None
        return {"t": "pose", "id": o["id"]}, "ポーズ「%s」（全員共通。設定 → ポーズ・見せて でも直せます）" % o["name"], _pn(o)
    if head == "共通":
        pr = app.settings.get("prompt") or {}
        return {"t": "prefix"}, "設定 → 共通プロンプト", {"pos": pr.get("prefix_pos", ""), "neg": pr.get("prefix_neg", "")}
    if head == "キャラクター":
        c = store.all_characters().get(cid) or {}
        if not c:
            return None, CHANGED, None
        return {"t": "char", "id": cid}, "%sの外見（全ワールド共通・履歴に残ります）" % c.get("name", ""), _pn(c)
    if head == "場面":                        # キャラ固有に手で書いた予定の行 (定義のキーが無い): その行へ書き戻す
        c = store.all_characters().get(cid) or {}
        rows = _sched_rows(c, part)
        if rows:
            return ({"t": "sched", "id": cid}, "%sの予定「%s」の場面（全ワールド共通・同じ文の行 %d 個）"
                    % (c.get("name", ""), rest, len(rows)), _pn(rows[0]))
    if head == "あなた":
        looks = (app.player_profile().get("looks") or "").strip()
        return {"t": "looks"}, "あなたの見た目（Negative はありません）", {"pos": looks, "neg": part.get("neg") or ""}
    if head == "時間帯":
        found = [(i, p) for i, p in enumerate(app.world.get("phases") or []) if (p.get("label") or "") == rest]
        r = _one(found)
        return ({"t": "phase", "i": r[0]}, "時間帯「%s」（このワールド）" % rest, _pn(r[1])) if r else (None, CHANGED, None)
    if head == "状態":
        found = [(p["id"], i, tg) for p in app.params for i, tg in enumerate(p.get("tags") or [])
                 if (tg.get("label") or p.get("name", p["id"])) == rest]
        same = [x for x in found if _same(x[2], part)]
        r = _one(same) or _one(found)
        return ({"t": "tag", "p": r[0], "i": r[1]}, "状態タグ「%s」（このワールド）" % rest, _pn(r[2])) if r else (None, CHANGED, None)
    if head == "行動":
        if "（断られたので描かない）" in rest:
            return None, "断られたので行動の絵を描いていません（試しだけ）", None
        a = next((x for x in app.actions if x.get("id") == aid), None)
        if a:
            return {"t": "act", "id": aid}, "行動「%s」（このワールド）" % a.get("name", ""), _pn(a)
        k = _legacy_key(app, part, aid) if aid else None
        if k:
            return _prompt_ref(app, k)
        if aid in LEGACY:
            return None, "以前の記録で、層が分かれていません（試しだけ。直すのは 設定 → 組み込みの絵のプロンプト）", None
        return None, "どの行動の層か分かりません（試しだけ）", None
    if head == "反応":
        a = next((x for x in app.actions if x.get("id") == aid), None)
        found = [{"t": "react", "id": aid, "i": i} for i, r in enumerate((a or {}).get("reactions") or []) if _same(r, part)]
        r = _one(found)
        return (r, "行動「%s」の反応 %d（このワールド）" % (a.get("name", ""), r["i"] + 1), None) if r else (None, CHANGED, None)
    for k, note in FIXED_NOTE.items():
        if head.startswith(k):
            return None, note, None
    return None, "自動で付く層です（試しだけ）", None


def cond_of(app, part, aid):
    """その層が付く条件 (画面に併記する). 定義の文が変わっていても, 名前で引ける範囲で出す. 分からなければ空."""
    src = part.get("src") or ""
    head = src.split(":", 1)[0].strip()
    rest = src.split(":", 1)[1].strip() if ":" in src else ""
    if part.get("key"):
        return (app.prompts.item(part["key"]) or {}).get("where") or ""
    if part.get("pose"):
        return "このポーズのとき"
    if part.get("ov"):
        return "行動のあと、一時シーンのあいだ"
    if head in ("共通", "キャラクター"):
        return "いつも"
    if head == "あなた":
        return "あなたも写る行動のとき"
    if head == "時間帯":
        ph = next((x for x in app.world.get("phases") or [] if (x.get("label") or "") == rest), None)
        return "%s〜%s" % (ph.get("from", "00:00"), ph.get("to", "24:00")) if ph else ""
    if head == "状態":
        found = [tg for x in app.params for tg in x.get("tags") or [] if (tg.get("label") or x.get("name", x["id"])) == rest]
        same = [tg for tg in found if _same(tg, part)] or found
        return " / ".join(dict.fromkeys(tg.get("when") or "いつも" for tg in same))
    act = next((x for x in app.actions if x.get("id") == aid), None)
    if head == "行動" and act:
        return act.get("when") or "いつも"
    if head == "反応" and act:
        rs = [r for r in act.get("reactions") or [] if _same(r, part)]
        return " / ".join(dict.fromkeys(r.get("when") or "ほかに当たらないとき" for r in rs))
    if head == "場面":
        return "予定・一時シーンで、いまの時間に当たるもの"
    if head == "服装":
        if part.get("items"):
            return "／".join(part["items"])
        return "予定・場面で文で決まった服装" if "items" in part else "いま着ている服（内訳はこの記録には残っていません）"
    if head == "部屋":
        return "あなたの家で、音楽・香り・テレビがあるとき"
    if head.startswith("足元"):
        return "家の中で全身が写るとき"
    return ""


def _split_legacy_photo(app, p, aid):
    """以前の写メの記録 (写メの文とポーズの文が 1 つの行動の層だった) を, 写メの層 + ポーズなし / ポーズの層に分ける.
    分けられなければそのまま (試しだけ)."""
    if aid != "_photo" or p.get("key") or not (p.get("src") or "").startswith("行動"):
        return [p]
    tags = _tags((p.get("base") or p).get("pos"))
    low = [t.lower() for t in tags]
    for head in (_pn(app.prompts.item("photo")), _pn(_default_prompt("photo"))):
        ht = [t.lower() for t in _tags(head["pos"])]
        if not ht or low[:len(ht)] != ht:
            continue
        first = {"src": p["src"], "key": "photo", "pos": ", ".join(tags[:len(ht)]), "neg": ""}
        rest = tags[len(ht):]
        rl = [t.lower() for t in rest]
        for full in (_pn(app.prompts.item("photo_full")), _pn(_default_prompt("photo_full"))):
            if rl == [t.lower() for t in _tags(full["pos"])]:
                return [first, {"src": "写メ: ポーズなし", "key": "photo_full", "pos": ", ".join(rest), "neg": ""}]
        pose = next((o for o in app.posing.all() if [t.lower() for t in _tags(o.get("pos"))] == rl), None)
        if pose:
            return [first, {"src": "ポーズ: " + pose["name"], "pose": pose["id"], "pos": ", ".join(rest), "neg": (p.get("base") or p).get("neg") or ""}]
        return [first, {"src": "ポーズ（以前の記録）", "pos": ", ".join(rest), "neg": (p.get("base") or p).get("neg") or ""}]
    return [p]


STALE_FEET = "この記録のときは出かけている場面なので、足元は付けません（以前の記録で付いていたものを外しています）"


def _away_at(app, cid, t):
    """記録の時刻に, 本人の予定で出かけていたか (以前の記録の「足元（家の中）」が誤って付いていたかを見る)."""
    c = app.chars.get(cid) if cid else None
    if not c or not t:
        return False
    from datetime import datetime
    sc = app.scheduled_scene(c, datetime.fromtimestamp(float(t)))
    return bool(sc.get("away") or sc.get("outing"))


def blocks(app, parts, cid, aid, t=None):
    """記録の層に, 書き戻し先・説明・条件を付ける. 定義の文が記録と違えば, いまの文を出し記録の文を rec に.
    t (記録の時刻): 出かけていた場面の記録に付いている「足元（家の中）」は, 外した形で出す (以前の判定の誤り. 12/07)."""
    out = []
    away = None
    for p in [x for q in parts or [] for x in _split_legacy_photo(app, q, aid)]:
        if (p.get("src") or "").startswith("足元") and (p.get("pos") or p.get("neg")):
            away = _away_at(app, cid, t) if away is None else away
            if away:
                out.append(dict(p, pos="", neg="", rec=_pn(p), ref=None, note=STALE_FEET, cond=""))
                continue
        ref, note, cur = resolve(app, p, cid, aid)
        d = dict(p, ref=ref, note=note, cond=cond_of(app, p, aid))
        d.pop("base", None)
        if ref and cur is not None and not _same(cur, p):
            d.update(pos=cur["pos"], neg=cur["neg"], rec=_pn(p), note=note + NEWER)
        out.append(d)
    return out


def save(app, cid, items):
    """書き戻す. items: [{ref, was: {pos, neg}, pos, neg}]. 開いたあとで定義が変わっていたら, 何も書かずに断る."""
    with app.lock:
        acts, params, world = copy.deepcopy(app.actions), copy.deepcopy(app.params), copy.deepcopy(app.world)
        prompts, poses = [dict(x) for x in app.prompts.all()], [dict(x) for x in app.posing.all()]
        sets, char = {}, None
        touched, live = set(), []
        for it in items:
            ref, was = it.get("ref") or {}, it.get("was") or {}
            pos, neg = (it.get("pos") or "").strip(), (it.get("neg") or "").strip()
            t = ref.get("t")
            if t == "prefix":
                pr = app.settings.get("prompt") or {}
                d = {"pos": pr.get("prefix_pos", ""), "neg": pr.get("prefix_neg", "")}
                _check(d, was)
                sets.setdefault("prompt", {}).update(prefix_pos=pos, prefix_neg=neg)
            elif t == "looks":
                _check({"pos": (app.player_profile().get("looks") or "").strip()}, was, neg=False)
                sets.setdefault("player", {})["looks"] = pos
            elif t == "char":
                char = char or copy.deepcopy(store.all_characters().get(ref.get("id")))
                if not char:
                    raise KeyError("キャラクターが見つかりません")
                _check(char, was)
                char["pos"], char["neg"] = pos, neg
            elif t == "sched":                   # キャラの予定の行 (同じ文の行すべて)
                char = char or copy.deepcopy(store.all_characters().get(ref.get("id")))
                rows = _sched_rows(char, was) if char else []
                _check(rows[0] if rows else None, was)
                for r in rows:
                    r["pos"], r["neg"] = pos, neg
            elif t == "phase":
                ph = (world.get("phases") or [])
                d = ph[ref["i"]] if ref.get("i") is not None and ref["i"] < len(ph) else None
                _check(d, was)
                d["pos"], d["neg"] = pos, neg
                touched.add("world")
            elif t == "tag":
                p = next((x for x in params if x.get("id") == ref.get("p")), None)
                tags = (p or {}).get("tags") or []
                d = tags[ref["i"]] if ref.get("i") is not None and ref["i"] < len(tags) else None
                _check(d, was)
                d["pos"], d["neg"] = pos, neg
                touched.add("params")
            elif t in ("act", "react"):
                a = next((x for x in acts if x.get("id") == ref.get("id")), None)
                if t == "act":
                    d = a
                else:
                    rs = (a or {}).get("reactions") or []
                    d = rs[ref["i"]] if ref.get("i") is not None and ref["i"] < len(rs) else None
                _check(d, was)
                d["pos"], d["neg"] = pos, neg
                touched.add("actions")
            elif t == "act_ov":                  # 行動の一時シーンの場面
                a = next((x for x in acts if x.get("id") == ref.get("id")), None)
                d = (a or {}).get("override")
                _check(d, was)
                d["pos"], d["neg"] = pos, neg
                touched.add("actions")
                live.append((ref.get("id"), was, pos, neg))
            elif t in ("prompt", "pose"):
                lst = prompts if t == "prompt" else poses
                d = next((x for x in lst if x.get("id") == ref.get("id")), None)
                _check(d, was)
                d["pos"], d["neg"] = pos, neg
                touched.add(t)
            else:
                raise ValueError("書き戻せない層です")
        # ここまでで全部確かめた. 書くのはここから (途中で断って一部だけ書かれることがないように)
        if sets:
            app.save_settings(sets)
        if char:
            app.save_character(char)
        if "world" in touched:
            app.save_world(world)
        if "params" in touched:
            app.save_params(params)
        if "actions" in touched:
            app.save_actions(acts)
        for aid, was, pos, neg in live:      # いま続いているその一時シーンにも (直す前の文のままのものだけ)
            for ocid in list(app.chars):
                ov = app.state(ocid).get("override") or {}
                if ov.get("from_action") == aid and _same(ov, was):
                    ov["pos"], ov["neg"] = pos, neg
                    app.save_state(ocid)
        if "prompt" in touched:
            app.prompts.save_all(prompts)
        if "pose" in touched:
            app.posing.save_all(poses)
        return {"ok": True, "saved": len(items)}


def _tags(s):
    return [t.strip() for t in (s or "").split(",") if t.strip()]


def migrate_act_prompts(app):
    """以前の上書きの表 (settings.json の act_prompts: 行動の id → [{from: 元の文, pos, neg}]) を,
    組み込みの絵のプロンプト・ポーズの一覧へ一度だけ移して消す (表が無くなるので二度は当たらない).
    元の文から外したタグ・足したタグを, その文を作っていたキー (写メなら写メとポーズなし) に当てる."""
    mine = store.load(store.dpath("settings.json"), {}) or {}
    ovs = mine.get("act_prompts")
    if not isinstance(ovs, dict):
        return 0
    prompts, poses = [dict(x) for x in app.prompts.all()], [dict(x) for x in app.posing.all()]
    keys = dict(LEGACY, _photo=["photo", "photo_full"])
    n, posed = 0, False
    for aid, lst in ovs.items():
        for o in lst or []:
            fr = _pn(o.get("from"))
            if aid == "_pose_self":           # ポーズそのものの文だった
                p = next((x for x in poses if _same(x, fr)), None)
                if p:
                    p["pos"], p["neg"] = o.get("pos") or "", o.get("neg") or ""
                    n, posed = n + 1, True
                continue
            cands = [x for x in prompts if x["id"] in (keys.get(aid) or []) and x.get("pos")
                     and set(map(str.lower, _tags(x["pos"]))) <= set(map(str.lower, _tags(fr["pos"])))]
            if not cands:
                continue
            for k in ("pos", "neg"):
                old, to = _tags(fr[k]), _tags(o.get(k))
                gone = {t.lower() for t in old} - {t.lower() for t in to}
                add = [t for t in to if t.lower() not in {x.lower() for x in old}]
                for i, x in enumerate(cands):
                    tags = [t for t in _tags(x[k]) if t.lower() not in gone] + (add if i == 0 else [])
                    x[k] = ", ".join(dict.fromkeys(tags))
            n += 1
    if n:
        app.prompts.save_all(prompts)
    if posed:
        app.posing.save_all(poses)
    del mine["act_prompts"]
    store.save(store.dpath("settings.json"), mine)
    app.settings.pop("act_prompts", None)
    return n


def _check(d, was, neg=True):
    if d is None or not _same(d, was, neg):
        raise ValueError("開いたあとで、この層の設定がほかで変わっています。🧩 を開き直してください")
