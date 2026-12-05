"""🧩 プロンプトの層ごとの編集・試し描き・ギャラリーのまとめて削除 (一時データ. 数秒).

1. 記録の層をいまの定義と突き合わせ, 共通 / キャラクター / 時間帯 / 状態 / 行動 / 反応 は書き戻せる (ref),
   服装・場面は書き戻せない (試しだけ). 定義があとで変わった層は書き戻せない.
2. 書き戻すと定義が変わる (キャラは外見の履歴にも残る). 開いたあとでほかで変わっていた層が 1 つでもあれば, 何も書かない.
3. まとめて削除: ファイル・索引・記録から消え, 記録の表示中の画像は残った画像へ. 消せないパスが混じれば何も消さない.
4. (--comfy-port N のときだけ) 試し描き: 描けて, 画像ファイル・索引・記録は増えない. メモリの画像は取り出せる.

    python tools/test_promptedit.py
    python tools/mock_comfy.py --port 8189 --delay 0.2   (別ターミナル)
    python tools/test_promptedit.py --comfy-port 8189
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, promptedit, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def first_act(app):
    for a in app.actions:
        rs = [r for r in a.get("reactions") or [] if (r.get("pos") or r.get("neg")) and not r.get("override")]
        if a.get("pos") and rs and sum(1 for r in a["reactions"] if r.get("pos") == rs[0].get("pos") and r.get("neg") == rs[0].get("neg")) == 1:
            return a, rs[0]
    raise AssertionError("行動と反応が見つからない")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--comfy-port", type=int)
    port = ap.parse_args().comfy_port
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False, "prompt": {"prefix_pos": "masterpiece, best quality", "prefix_neg": "lowres"}})
        app.create_world("層")
        cid = app.settings["active_character"]
        # 状態タグを 1 つ必ず効かせる
        params = json.loads(json.dumps(app.params))
        params[0].setdefault("tags", []).append({"when": "%s>=-100000" % params[0]["id"], "label": "テストの印", "pos": "test mark", "neg": "bad mark"})
        app.save_params(params)
        char, st = app.chars[cid], app.state(cid)
        a, r = first_act(app)
        dt = datetime.now()
        pos, neg, parts = app.build_prompt(char, st, dt, a, r)
        e = app._new_entry(cid, time.time(), a, "て", {}, app.scene_at(char, st, dt), dt, pos, neg, parts)
        app.save_log(cid)

        # 1. 突き合わせ
        b = app.prompt_blocks(e["id"])
        by = {p["src"].split(":")[0].strip(): p for p in b["parts"]}
        for k, t in (("共通", "prefix"), ("キャラクター", "char"), ("状態", "tag"), ("行動", "act"), ("反応", "react")):
            assert k in by and (by[k]["ref"] or {}).get("t") == t, (k, by.get(k))
        if "時間帯" in by:
            assert (by["時間帯"]["ref"] or {}).get("t") == "phase", by["時間帯"]
        for k in ("服装", "場面"):
            if k in by:
                assert by[k]["ref"] is None and by[k]["note"], by[k]
        assert b["cid"] == cid and b["pos"] == pos
        # 条件の併記
        assert by["状態"]["cond"] == "%s>=-100000" % params[0]["id"], by["状態"]
        assert by["行動"]["cond"] == (a.get("when") or "いつも"), by["行動"]
        assert by["反応"]["cond"] == (r.get("when") or "ほかに当たらないとき"), by["反応"]
        assert by["共通"]["cond"] == "いつも" and by["キャラクター"]["cond"] == "いつも"
        if "時間帯" in by:
            assert "〜" in by["時間帯"]["cond"], by["時間帯"]
        # 服装の内訳 (区分: 名前). 新しい記録は items を持つ. 組み合わせなら部品ごと
        assert "items" in by["服装"] and by["服装"]["cond"], by["服装"]
        own = app.wardrobe.owned(char)
        top = next(o for o in own if o.get("slot") == "top")
        bot = next(o for o in own if o.get("slot") == "bottom")
        got = app._dress_items(char, {"coord": {"top": top["key"], "bottom": bot["key"]}})
        assert got == ["トップス: " + top["name"], "ボトムス: " + bot["name"]], got
        assert promptedit.cond_of(app, {"src": "服装", "items": got}, None) == "／".join(got)
        assert "残っていません" in promptedit.cond_of(app, {"src": "服装: 普段着"}, None)
        print("服装の内訳:", by["服装"]["cond"], "/ 組み合わせ:", "／".join(got))
        print("突き合わせ: 書き戻せる層 %s / 試しだけ %s: OK" % (
            [p["src"] for p in b["parts"] if p["ref"]], [p["src"] for p in b["parts"] if not p["ref"]]))

        # 2. 書き戻し
        item = lambda k, p2, n2=None: {"ref": by[k]["ref"], "was": {"pos": by[k]["pos"], "neg": by[k]["neg"]},  # noqa: E731
                                       "pos": p2, "neg": by[k]["neg"] if n2 is None else n2}
        hist0 = len(store.all_characters()[cid].get("prompt_history") or [])
        # ほかで変わっていた層が混じれば, 何も書かない
        bad = item("行動", "edited action")
        bad["was"] = {"pos": "別の文", "neg": ""}
        try:
            app.save_prompt_blocks(cid, [item("共通", "edited prefix"), bad])
            raise AssertionError("古い層で保存できてしまった")
        except ValueError:
            pass
        assert app.settings["prompt"]["prefix_pos"] == "masterpiece, best quality", "断ったのに一部書かれた"
        app.save_prompt_blocks(cid, [item("共通", "edited prefix"), item("キャラクター", "1girl, edited look"),
                                     item("状態", "edited mark", "edited bad"), item("行動", "edited action"), item("反応", "edited reaction")])
        app2 = engine.App()           # 保存されたか (読み直して)
        assert app2.settings["prompt"]["prefix_pos"] == "edited prefix" and app2.settings["prompt"]["prefix_neg"] == "lowres"
        c2 = store.all_characters()[cid]
        assert c2["pos"] == "1girl, edited look" and len(c2.get("prompt_history") or []) > hist0
        tg = next(t for t in app2.params[0]["tags"] if t.get("label") == "テストの印")
        assert tg["pos"] == "edited mark" and tg["neg"] == "edited bad"
        a2 = next(x for x in app2.actions if x["id"] == a["id"])
        assert a2["pos"] == "edited action"
        assert sum(1 for x in a2["reactions"] if x.get("pos") == "edited reaction") == 1
        # 書き戻したあと, 古い記録の層は「変わっています」で書き戻せない
        b2 = app.prompt_blocks(e["id"])
        assert all(p["ref"] is None for p in b2["parts"] if p["src"].split(":")[0] in ("共通", "キャラクター", "行動", "反応")), b2["parts"]
        # 今の状態から組み立て直せば, また書き戻せる
        p3 = promptedit.blocks(app, app.build_prompt(app.chars[cid], app.state(cid), dt, a2, next(x for x in a2["reactions"] if x.get("pos") == "edited reaction"))[2], cid, a["id"])
        assert all(p["ref"] for p in p3 if p["src"].split(":")[0] in ("共通", "キャラクター", "行動", "反応")), p3
        print("書き戻し (共通・外見と履歴・状態タグ・行動・反応), 古い層では何も書かない: OK")

        # 2b. 組み込みの行動 (コマンドの一覧に無く, コードが文を決める. 例: 返信の自撮り). 直すと, この先の同じ絵に効く
        sel = {"id": "_chat", "name": "返信", "icon": "📱", "pos": "selfie, holding smartphone, looking at viewer, upper body, smile", "neg": ""}
        other = dict(sel, pos="")                 # 同じ id で文の違うもの (自撮りでない返信) は別に扱う

        def entry_of(act):
            ps, ng, pt = app.build_prompt(app.chars[cid], app.state(cid), dt, act)
            ent = app._new_entry(cid, time.time(), act, "て", {}, app.scene_at(app.chars[cid], app.state(cid), dt), dt, ps, ng, pt)
            app.save_log(cid)
            return ent, next(p for p in app.prompt_blocks(ent["id"])["parts"] if p["src"].startswith("行動"))

        e_b, pb = entry_of(sel)
        assert (pb["ref"] or {}).get("t") == "builtin" and pb["ref"]["from"]["pos"] == sel["pos"], pb
        app.save_prompt_blocks(cid, [{"ref": pb["ref"], "was": {"pos": pb["pos"], "neg": pb["neg"]},
                                      "pos": "selfie, holding smartphone, peace sign", "neg": "bad hands"}])
        assert engine.App().settings["act_prompts"]["_chat"][0]["pos"] == "selfie, holding smartphone, peace sign"   # 設定に残る
        e_c, pc = entry_of(sel)
        assert pc["pos"] == "selfie, holding smartphone, peace sign" and pc["neg"] == "bad hands", pc
        assert "peace sign" in e_c["pos"] and "bad hands" in e_c["neg"] and " smile" not in e_c["pos"], e_c["pos"]
        assert (pc["ref"] or {}).get("t") == "builtin", pc           # 直したあとの記録からも, また直せる
        ps_o, ng_o, _ = app.build_prompt(app.chars[cid], app.state(cid), dt, other)
        assert "peace sign" not in ps_o and "bad hands" not in ng_o, ps_o   # 同じ id の別の文には効かない
        # 直す前の記録は「変わっています」. 古い画面 (直す前の文) からの保存は断る
        assert next(p for p in app.prompt_blocks(e_b["id"])["parts"] if p["src"].startswith("行動"))["ref"] is None
        try:
            app.save_prompt_blocks(cid, [{"ref": pb["ref"], "was": {"pos": pb["pos"], "neg": pb["neg"]}, "pos": "x", "neg": ""}])
            raise AssertionError("古い画面から組み込みの行動を上書きできてしまった")
        except ValueError:
            pass
        # base の無い以前の記録: 直した文と一致すれば, その元の文で引ける
        old = dict(pc)
        old.pop("base", None)
        ref, _ = promptedit.resolve(app, old, cid, "_chat")
        assert ref and ref["from"]["pos"] == sel["pos"], ref
        # 元の文に戻すと, 直したものは外れる
        app.save_prompt_blocks(cid, [{"ref": pc["ref"], "was": {"pos": pc["pos"], "neg": pc["neg"]}, "pos": sel["pos"], "neg": ""}])
        assert engine.App().settings["act_prompts"]["_chat"] == []
        _, pd2 = entry_of(sel)
        assert pd2["pos"] == sel["pos"] and (pd2["ref"] or {}).get("t") == "builtin", pd2
        print("組み込みの行動 (返信の自撮り): 書き戻し・読み直して効く・同じ id の別の文は別・古い画面は断る・元に戻すと外れる: OK")

        # 3. まとめて削除
        idir = store.dpath("images", cid)
        os.makedirs(idir, exist_ok=True)
        rels = []
        for i in range(3):
            rel = "%s/t%d.png" % (cid, i)
            open(store.dpath("images", cid, "t%d.png" % i), "wb").write(b"png")
            rels.append(rel)
            app.img_index.setdefault("k", []).append({"path": rel, "seed": i, "t": time.time()})
            e.setdefault("images", []).append({"path": rel, "seed": i, "pos": pos, "neg": neg, "t": time.time()})
        e["image"] = rels[2]
        app.save_log(cid)
        try:
            app.delete_images([rels[0], "a/settings.json"])
            raise AssertionError("消せないパスが通った")
        except ValueError:
            pass
        assert all(os.path.exists(store.dpath("images", *x.split("/"))) for x in rels), "断ったのに消えた"
        r = app.delete_images([rels[1], rels[2], rels[2]])
        assert r["deleted"] == 2
        assert os.path.exists(store.dpath("images", *rels[0].split("/")))
        assert not any(os.path.exists(store.dpath("images", *x.split("/"))) for x in rels[1:])
        assert [im["path"] for im in app.img_index["k"]] == [rels[0]]
        e3 = app.find_entry(cid, e["id"])
        assert [im["path"] for im in e3["images"]] == [rels[0]] and e3["image"] == rels[0], e3
        print("まとめて削除 (ファイル・索引・記録, 表示中の画像は残りへ. 不正なパスで何も消さない): OK")

        # 4. 試し描き
        if port:
            app.save_settings({"comfy": {"port": port, "ckpt": "mock.safetensors"}})
            files0 = sorted(os.listdir(store.dpath("images", cid)))
            idx0 = json.dumps(app.img_index, sort_keys=True)
            log0 = len(app.log(cid))
            jid = app.trial(cid, "1girl, trial", "lowres")["job"]
            for _ in range(200):
                j = app.job_view(jid)
                if j["status"] in ("done", "error"):
                    break
                time.sleep(0.1)
            assert j["status"] == "done" and j["image"] == "trial:" + jid, j
            assert sorted(os.listdir(store.dpath("images", cid))) == files0
            assert json.dumps(app.img_index, sort_keys=True) == idx0 and len(app.log(cid)) == log0
            assert app.trial_image(jid) and app.trial_image(jid)[0]
            try:
                app.trial(cid, "  ", "")
                raise AssertionError("空の Positive で描けてしまった")
            except ValueError:
                pass
            print("試し描き: 描けて, ファイル・索引・記録は増えない: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
