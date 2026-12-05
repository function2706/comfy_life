"""🧩 プロンプトの層 (ブロック) ごとの編集.

記録に残っている層 (parts: 共通 / キャラクター / 服装 / 場面 / 時間帯 / 状態 / 行動 / 反応 …) を, いまの定義と突き合わせ,
文がそのまま一致する定義があれば「書き戻せる層」(ref 付き) にする. 書き戻すと, その定義 (設定の共通プロンプト・
キャラの外見・時間帯・状態タグ・行動・反応・あなたの見た目) が変わり, この先の絵すべてに効く.
服装・場面・部屋・足元などは複数の定義から組み立てているので書き戻さない (試し描きでだけ変えられる).
記録に ref は持たせない: 開くたびに突き合わせるので, 以前の記録にも効き, 定義があとで変わっていれば書き戻さない.

組み込みの行動 (返信の自撮り・話している・電話のあと・写メ・ゲームの段階など, コマンドの一覧に無くコードが文を決めるもの) は,
設定の act_prompts に「行動の id と元の文 → 直した文」を持ち, 合成のときに置き換える (builtin_override). 元の文ごとに持つので,
同じ id で文が場面ごとに違うもの (話している表情など) も別々に直せ, 元の文がコードやデータの側で変わったら当たらなくなる.
"""
import copy

from . import store

# 書き戻せない層の説明 (画面に出す)
FIXED_NOTE = {
    "服装": "服の一覧・持っている服・着替えから組み立てています（ここでは試しだけ。直すのは 設定 → 服の一覧 / キャラクター）",
    "場面": "予定・一時シーン・行き先から組み立てています（ここでは試しだけ。直すのは 設定 → キャラクターの予定 など）",
    "部屋": "部屋の雰囲気から自動で付きます（試しだけ）",
    "足元": "全身の絵の足元に自動で付きます（試しだけ）",
    "照れ": "照れの値で頬の赤さを決めた印です",
    "除外": "外したもの（ミニゲームの段階など）の印です",
}
CHANGED = "設定が、この記録のときから変わっています（試しだけ）"


def is_builtin(app, act):
    """コマンドの一覧 (行動の設定) に無い行動: 文はコードが決めている."""
    aid = (act or {}).get("id")
    return bool(aid) and not any(x.get("id") == aid for x in app.actions)


def _ovs(app, aid):
    return ((app.settings.get("act_prompts") or {}).get(aid)) or []


def _find_ov(app, aid, base):
    return next((o for o in _ovs(app, aid) if _same(o.get("from") or {}, base)), None)


def builtin_override(app, act):
    """組み込みの行動の, 直した文 {pos, neg}. 直していなければ None."""
    if not is_builtin(app, act):
        return None
    o = _find_ov(app, act["id"], {"pos": act.get("pos", "") or "", "neg": act.get("neg", "") or ""})
    return {"pos": o.get("pos", ""), "neg": o.get("neg", "")} if o else None


def _builtin_ref(app, part, aid, name):
    """組み込みの行動の層の書き戻し先. 記録の base (元の文) を鍵にする. base の無い以前の記録は,
    直した文と一致すればその元の文, しなければ記録の文そのものを元の文とみなす."""
    base = part.get("base")
    if base is None:
        o = next((o for o in _ovs(app, aid) if _same(o, part)), None)
        base = dict(o["from"]) if o else {"pos": part.get("pos") or "", "neg": part.get("neg") or ""}
    o = _find_ov(app, aid, base)
    cur = o if o else base
    if not _same(cur, part):
        return None, CHANGED
    return {"t": "builtin", "id": aid, "from": {"pos": base.get("pos") or "", "neg": base.get("neg") or ""}},         "組み込みの行動「%s」（全ワールド共通。この先の同じ絵すべてに効きます）" % name


def _same(d, p, neg=True):
    return (d.get("pos") or "") == (p.get("pos") or "") and (not neg or (d.get("neg") or "") == (p.get("neg") or ""))


def _one(found):
    return found[0] if len(found) == 1 else None


def resolve(app, part, cid, aid):
    """層 1 つの書き戻し先. (ref, 説明). ref が None なら書き戻せない."""
    src = part.get("src") or ""
    head = src.split(":", 1)[0].strip()
    rest = src.split(":", 1)[1].strip() if ":" in src else ""
    if head == "共通":
        pr = app.settings.get("prompt") or {}
        d = {"pos": pr.get("prefix_pos", ""), "neg": pr.get("prefix_neg", "")}
        return ({"t": "prefix"}, "設定 → 共通プロンプト") if _same(d, part) else (None, CHANGED)
    if head == "キャラクター":
        c = store.all_characters().get(cid) or {}
        return ({"t": "char", "id": cid}, "%sの外見（全ワールド共通・履歴に残ります）" % c.get("name", "")) \
            if c and _same(c, part) else (None, CHANGED)
    if head == "あなた":
        looks = (app.player_profile().get("looks") or "").strip()
        return ({"t": "looks"}, "あなたの見た目（Negative はありません）") if looks == (part.get("pos") or "") else (None, CHANGED)
    if head == "時間帯":
        found = [{"t": "phase", "i": i} for i, p in enumerate(app.world.get("phases") or [])
                 if (p.get("label") or "") == rest and _same(p, part)]
        r = _one(found)
        return (r, "時間帯「%s」（このワールド）" % rest) if r else (None, CHANGED)
    if head == "状態":
        found = [{"t": "tag", "p": p["id"], "i": i} for p in app.params for i, tg in enumerate(p.get("tags") or [])
                 if (tg.get("label") or p.get("name", p["id"])) == rest and _same(tg, part)]
        r = _one(found)
        return (r, "状態タグ「%s」（このワールド）" % rest) if r else (None, CHANGED)
    if head == "行動":
        if "（断られたので描かない）" in rest:
            return None, "断られたので行動の絵を描いていません（試しだけ）"
        a = next((x for x in app.actions if x.get("id") == aid), None)
        if a and a.get("name", "") == rest and _same(a, part):
            return {"t": "act", "id": aid}, "行動「%s」（このワールド）" % rest
        if a:
            return None, CHANGED
        if aid:
            return _builtin_ref(app, part, aid, rest)
        return None, "どの行動の層か分かりません（試しだけ）"
    if head == "反応":
        a = next((x for x in app.actions if x.get("id") == aid), None)
        found = [{"t": "react", "id": aid, "i": i} for i, r in enumerate((a or {}).get("reactions") or []) if _same(r, part)]
        r = _one(found)
        return (r, "行動「%s」の反応 %d（このワールド）" % (a.get("name", ""), r["i"] + 1)) if r else (None, CHANGED)
    for k, note in FIXED_NOTE.items():
        if head.startswith(k):
            return None, note
    return None, "自動で付く層です（試しだけ）"


def cond_of(app, part, aid):
    """その層が付く条件 (画面に併記する). 定義の文が変わっていても, 名前で引ける範囲で出す. 分からなければ空."""
    src = part.get("src") or ""
    head = src.split(":", 1)[0].strip()
    rest = src.split(":", 1)[1].strip() if ":" in src else ""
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


def blocks(app, parts, cid, aid):
    out = []
    for p in parts or []:
        ref, note = resolve(app, p, cid, aid)
        out.append(dict(p, ref=ref, note=note, cond=cond_of(app, p, aid)))
    return out


def save(app, cid, items):
    """書き戻す. items: [{ref, was: {pos, neg}, pos, neg}]. 開いたあとで定義が変わっていたら, 何も書かずに断る."""
    with app.lock:
        acts, params, world = copy.deepcopy(app.actions), copy.deepcopy(app.params), copy.deepcopy(app.world)
        sets, char = {}, None
        touched, builtin = set(), {}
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
            elif t == "builtin":
                aid, base = ref.get("id"), ref.get("from") or {}
                if not aid:
                    raise ValueError("書き戻せない層です")
                ovs = builtin.setdefault(aid, copy.deepcopy(_ovs(app, aid)))
                o = next((o for o in ovs if _same(o.get("from") or {}, base)), None)
                _check(o if o else base, was)
                ovs[:] = [x for x in ovs if x is not o]
                if not _same({"pos": pos, "neg": neg}, base):    # 元の文と同じに戻したら, 直したものを外す
                    ovs.append({"from": {"pos": base.get("pos") or "", "neg": base.get("neg") or ""}, "pos": pos, "neg": neg})
            else:
                raise ValueError("書き戻せない層です")
        # ここまでで全部確かめた. 書くのはここから (途中で断って一部だけ書かれることがないように)
        if builtin:
            sets["act_prompts"] = builtin          # 行動ごとのリストを丸ごと差し替える (deep_merge はリストを置き換える)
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
        return {"ok": True, "saved": len(items)}


def _check(d, was, neg=True):
    if d is None or not _same(d, was, neg):
        raise ValueError("開いたあとで、この層の設定がほかで変わっています。🧩 を開き直してください")
