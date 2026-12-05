"""直した既定の書き出しと取り込み・既定への追従 (S70. 一時データ・一時の既定. 1 分ほど).

種類 (コマンド・出来事・服・ポーズ・時間帯・共通プロンプト・組み込みの行動のプロンプト・性格) × 状態 (未編集 / 過去の既定のまま / 直した / 足した / 消した):
1. 書き出し (defaults_sync.collect): 直した・足した項目だけが出る. 過去の既定のまま・未編集・消した項目は出ない. 直した欄が分かる.
2. 起動し直すと, 過去の既定のままの項目は最新の既定になり (追従), 直した項目は変わらない. 何度起動しても同じ.
3. 取り込み (pull_edits.apply): 選んだ項目が既定のファイルに入る. ファイルのほかの所の文字は変わらない. 足した項目は並びの近くに入る.
   取り込んだあと: 書き出しは空になり, 直したワールドは起動し直しても変わらず, 新しいワールドには直した値が最初から入る.
4. 注: 書き出したあとに既定も変わった項目は「既定も変わった」.
5. 性格の過去の既定の指紋を git から取れる (persona_history).
過去の既定は, 一時の既定の指紋の記録に「過去の値」の指紋を足して作る (時間帯・共通プロンプトは実際の履歴が 1 版しかない).

    python tools/test_pull_edits.py
"""
import copy
import io
import json
import os
import shutil
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "tools"))
from core import engine, store  # noqa: E402
from core import defaults_sync as ds  # noqa: E402
import pull_edits  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)

FAILS = []


def check(cond, msg):
    print(("  ok  " if cond else "  NG  ") + msg)
    if not cond:
        FAILS.append(msg)


def load(p):
    return json.load(io.open(p, encoding="utf-8"))


def save(p, o):
    io.open(p, "w", encoding="utf-8", newline="\n").write(json.dumps(o, ensure_ascii=False, indent=1))


def add_hist(kind, key, value):
    p = os.path.join(store.DEFAULTS, "default_history.json")
    h = load(p)
    h.setdefault(kind, {}).setdefault(key, []).append(store.obj_hash(value))
    save(p, h)


def main():
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    defs = os.path.join(tmp, "defaults")
    shutil.copytree(os.path.join(BASE, "defaults"), defs)
    store.DEFAULTS = defs
    store.DATA = os.path.join(tmp, "data")
    try:
        app = engine.App()
        wid = store.WORLD
        W = lambda f: store.dpath("worlds", wid, f)  # noqa: E731
        check(ds.collect() == [], "1. 始めたばかり (既定のまま) は書き出しが空")

        # ---- 状態を作る ----
        acts = load(W("actions.json"))
        a_old, a_edit, a_del = acts[0], acts[1], acts[2]
        old_val = dict(a_old, pos=(a_old.get("pos") or "") + ", OLD")
        add_hist("actions", a_old["id"], old_val)
        cur_a_old = copy.deepcopy(a_old)
        acts[0] = old_val
        acts[1] = dict(a_edit, pos=(a_edit.get("pos") or "") + ", EDITED")
        new_act = dict(copy.deepcopy(a_edit), id="zz_new_act", name="足したコマンド")
        acts.insert(4, new_act)
        del acts[2]
        save(W("actions.json"), acts)

        evs = load(W("events.json"))
        evs[0] = dict(evs[0], label=evs[0]["label"] + "（直した）")
        save(W("events.json"), evs)

        outs = load(store.dpath("outfits.json"))
        o_old, o_edit = outs[0], outs[1]
        o_old_val = dict(o_old, pos=o_old["pos"] + ", OLDO")
        add_hist("outfits", o_old["id"], o_old_val)
        outs[0] = o_old_val
        outs[1] = dict(o_edit, bold=(o_edit.get("bold") or 0) + 1)
        outs.append(dict(copy.deepcopy(o_edit), id="zz_new_outfit", name="足した服"))
        save(store.dpath("outfits.json"), outs)

        poses = load(store.dpath("poses.json"))
        poses[0] = dict(poses[0], bold=(poses[0].get("bold") or 0) + 2)
        save(store.dpath("poses.json"), poses)

        wj = load(W("world.json"))
        ph_cur = copy.deepcopy(wj["phases"])
        ph_old = dict(wj["phases"][0], pos=wj["phases"][0]["pos"] + ", OLDP")
        add_hist("phases", ph_old["id"], ph_old)
        wj["phases"][0] = ph_old
        wj["phases"][1] = dict(wj["phases"][1], pos=wj["phases"][1]["pos"] + ", EDITP")
        save(W("world.json"), wj)

        st = load(store.dpath("settings.json"))
        st["prompt"] = dict(st.get("prompt") or {}, prefix_pos="masterpiece, EDITED PREFIX")
        AP = {"_chat": [{"from": {"pos": "selfie, smile", "neg": ""}, "pos": "selfie, peace sign", "neg": "bad hands"}],
              "_say": [{"from": {"pos": "talking, looking at viewer", "neg": ""}, "pos": "talking, EDITED", "neg": ""}],
              "_face": []}                            # 直して元に戻したもの (空) は書き出さない
        st["act_prompts"] = AP
        save(store.dpath("settings.json"), st)

        per = load(os.path.join(defs, "personas", "amaenbo.json"))
        lk = sorted(per["lines"])[:3]
        cur_lines = {k: copy.deepcopy(per["lines"][k]) for k in lk}
        old_line = ["OLD LINE"]
        pkey = "amaenbo:lines.%s" % lk[0]
        mt = os.path.getmtime(os.path.join(BASE, "defaults", "personas", "amaenbo.json"))
        hist = copy.deepcopy(ds.persona_history("amaenbo"))
        check(bool(hist) and store.obj_hash(per["lines"][lk[1]]) in hist.get("amaenbo:lines.%s" % lk[1], ()),
              "5. 性格の過去の既定の指紋を git から取れる (いまの既定のセリフが入っている)")
        hist.setdefault(pkey, set()).add(store.obj_hash(old_line))
        ds._persona_cache["amaenbo"] = (mt, hist)
        per["lines"][lk[0]] = old_line
        per["lines"][lk[1]] = ["直したセリフ"]
        os.makedirs(store.dpath("personas"), exist_ok=True)
        save(store.dpath("personas", "amaenbo.json"), per)

        # ---- 1. 書き出し ----
        got = {(e["kind"], e["id"]): e for e in ds.collect()}
        want = {("actions", a_edit["id"]), ("actions", "zz_new_act"), ("events", evs[0]["id"]), ("outfits", o_edit["id"]),
                ("outfits", "zz_new_outfit"), ("poses", poses[0]["id"]), ("phases", wj["phases"][1]["id"]),
                ("prompt", "prompt"), ("act_prompts", "_chat"), ("act_prompts", "_say"), ("personas", "amaenbo:lines.%s" % lk[1])}
        check(set(got) == want, "1. 直した・足したものだけが出る (過去の既定のまま・消した・未編集は出ない) %s"
              % sorted(set(got) ^ want))
        check(got.get(("actions", a_edit["id"]), {}).get("fields") == ["pos"], "1. 直した欄が分かる (コマンドの pos)")
        check(got.get(("outfits", o_edit["id"]), {}).get("fields") == ["bold"], "1. 服の大胆さ (bold) を直した")
        check(got.get(("actions", "zz_new_act"), {}).get("status") == "added"
              and got[("actions", "zz_new_act")].get("after", [None])[0] == acts[acts.index(new_act) - 1]["id"], "1. 足した項目と, その前の id")
        check(got.get(("prompt", "prompt"), {}).get("fields") == ["prefix_pos"], "1. 共通プロンプトの直した欄")
        doc = ds.export_doc({"number": "x", "commit": "abc"})
        check(json.loads(json.dumps(doc)) == doc and doc["_about"]["count"] == len(want) and "WORKFLOW" in doc["_about"]["what"],
              "1. 書き出しのファイル (冒頭に案内・版・件数)")
        exp = os.path.join(tmp, "edits.json")
        save(exp, doc)

        # ---- 2. 起動し直す (追従) ----
        for n in (1, 2):
            app = engine.App()
            acts2 = {a["id"]: a for a in load(W("actions.json"))}
            outs2 = {o["id"]: o for o in load(store.dpath("outfits.json"))}
            ph2 = {p["id"]: p for p in load(W("world.json"))["phases"]}
            check(acts2[a_old["id"]] == cur_a_old and outs2[o_old["id"]] == o_old and ph2[ph_old["id"]] == ph_cur[0],
                  "2. 起動 %d 回目: 過去の既定のままの項目 (コマンド・服・時間帯) は最新の既定に" % n)
            check(acts2[a_edit["id"]]["pos"].endswith("EDITED") and outs2[o_edit["id"]]["bold"] == outs[1]["bold"]
                  and ph2[wj["phases"][1]["id"]]["pos"].endswith("EDITP") and "zz_new_act" in acts2 and a_del["id"] not in acts2,
                  "2. 起動 %d 回目: 直した・足した・消したものはそのまま" % n)
            ps = store.load_personas()["amaenbo"]["lines"]
            check(ps[lk[0]] == cur_lines[lk[0]] and ps[lk[1]] == ["直したセリフ"] and ps[lk[2]] == cur_lines[lk[2]],
                  "2. 起動 %d 回目: 性格のセリフ: 過去の既定のまま → 最新, 直したものはそのまま" % n)
            check(app.settings["prompt"]["prefix_pos"] == "masterpiece, EDITED PREFIX", "2. 起動 %d 回目: 直した共通プロンプトはそのまま" % n)
        # 過去の既定のままの共通プロンプトは, 最新の既定が使われる
        st = load(store.dpath("settings.json"))
        dprompt = load(os.path.join(defs, "settings.json"))["prompt"]
        old_prompt = dict(dprompt, prefix_neg="OLD NEG")
        add_hist("prompt", "prompt", old_prompt)
        st["prompt"] = old_prompt
        save(store.dpath("settings.json"), st)
        check(store.load_settings()["prompt"] == dprompt, "2. 過去の既定のままの共通プロンプトは, 最新の既定に")
        check(("prompt", "prompt") not in {(e["kind"], e["id"]) for e in ds.collect()}, "1. 過去の既定のままの共通プロンプトは書き出さない")
        st["prompt"] = dict(dprompt, prefix_pos="masterpiece, EDITED PREFIX")
        save(store.dpath("settings.json"), st)

        # ---- 3. 取り込み ----
        before = {f: io.open(os.path.join(defs, f), encoding="utf-8").read() for f in ("actions.json", "outfits.json", "events.json", "poses.json", "settings.json")}
        items = json.load(io.open(exp, encoding="utf-8"))["items"]
        for e in items:
            pull_edits.apply(e)
        da = load(os.path.join(defs, "actions.json"))
        ids = [a["id"] for a in da]
        check(ids.index("zz_new_act") == ids.index(acts[acts.index(new_act) - 1]["id"]) + 1, "3. 足したコマンドは, データでの前の項目の後ろに入る")
        check(next(a for a in da if a["id"] == a_edit["id"])["pos"].endswith("EDITED"), "3. 直したコマンドが既定に入る")
        do = {o["id"]: o for o in load(os.path.join(defs, "outfits.json"))}
        check(do[o_edit["id"]]["bold"] == outs[1]["bold"] and "zz_new_outfit" in do, "3. 服の大胆さ・足した服が既定に入る")
        check(load(os.path.join(defs, "settings.json"))["prompt"]["prefix_pos"] == "masterpiece, EDITED PREFIX", "3. 共通プロンプトが既定に入る")
        dap = load(os.path.join(defs, "settings.json")).get("act_prompts") or {}
        check(dap.get("_chat") == AP["_chat"] and dap.get("_say") == AP["_say"] and "_face" not in dap,
              "3. 組み込みの行動のプロンプトが既定に入る (無い欄を足す・ある欄に足す. 空のものは入れない)")
        check(load(os.path.join(defs, "personas", "amaenbo.json"))["lines"][lk[1]] == ["直したセリフ"]
              and load(os.path.join(defs, "personas", "amaenbo.json"))["lines"][lk[0]] == cur_lines[lk[0]], "3. 直したセリフだけが既定に入る")
        check(load(os.path.join(defs, "world.json"))["phases"][1]["pos"].endswith("EDITP"), "3. 時間帯が既定に入る")
        # ほかの所の文字は変わらない: 変えた項目の行を除いた行が同じ
        for f, txt in before.items():
            after = io.open(os.path.join(defs, f), encoding="utf-8").read()
            gone = [ln for ln in txt.split("\n") if ln not in after.split("\n")]
            check(len(gone) <= (3 if f == "settings.json" else 2), "3. %s: 書き換わった行は項目の所だけ (%d 行)" % (f, len(gone)))
        check(ds.collect() == [], "3. 取り込んだあと, 書き出しは空 (直したワールドは既定と同じになった)")
        app = engine.App()
        check(next(a for a in app.actions if a["id"] == a_edit["id"])["pos"].endswith("EDITED"), "3. 起動し直しても直した値のまま")
        from core import promptedit
        check(promptedit.builtin_override(app, {"id": "_chat", "pos": "selfie, smile", "neg": ""}) == {"pos": "selfie, peace sign", "neg": "bad hands"},
              "3. 取り込んだ組み込みの行動のプロンプトが, 起動し直しても効く")
        w2 = app.create_world("新しいワールド")
        w2id = w2.get("id") if isinstance(w2, dict) else store.WORLD
        a2 = {a["id"]: a for a in load(store.dpath("worlds", store.WORLD, "actions.json"))}
        check(store.WORLD != wid and a2[a_edit["id"]]["pos"].endswith("EDITED") and "zz_new_act" in a2,
              "3. 新しいワールドには直した値・足した項目が最初から入る (%s)" % w2id)

        # ---- 4. 注 ----
        e = dict(next(x for x in items if x["kind"] == "actions" and x["status"] == "edited"))
        cur = pull_edits.current(e)
        dd = load(os.path.join(defs, "actions.json"))
        for a in dd:
            if a["id"] == e["id"]:
                a["pos"] = a["pos"] + ", DEV CHANGED"
        save(os.path.join(defs, "actions.json"), dd)
        e["base"] = cur and dict(cur, pos="something else")
        check(pull_edits.note(e) == "既定も変わった", "4. 書き出したあと既定も変わった項目には注が付く")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("FAIL %d" % len(FAILS) if FAILS else "ALL OK")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
