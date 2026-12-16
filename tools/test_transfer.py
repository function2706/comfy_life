"""セーブの書き出し・読み込み (core/transfer.py) の確認 (一時データ, 画像生成なし).

- ワールド 1 つ / 丸ごと、服・ポーズ・性格が同じ id で中身が違うとき新しい id で足して参照が付け替わる
- 同じ中身なら重ならない、秘密の値が zip に入らない、設定はチェックを入れたときだけ当たる
- version 1 の zip も読める、丸ごとは空の data だけ置き換え・そうでなければ足す、既存データを壊さない

    python tools/test_transfer.py
"""
import base64
import io
import json
import os
import shutil
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store, transfer  # noqa: E402


def png(path):
    full = store.dpath("images", *path.split("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as f:
        f.write(b"\x89PNG fake " + path.encode())


def fresh(tmp):
    """別の PC のつもりで, まっさらな data を開く."""
    store.DATA, store.WORLD = tmp, None
    app = engine.App()
    app.save_settings({"auto_generate": False})
    return app


def main():
    a_dir, b_dir = tempfile.mkdtemp(prefix="kurashi_test_"), tempfile.mkdtemp(prefix="kurashi_test_")
    c_dir, d_dir = tempfile.mkdtemp(prefix="kurashi_test_"), tempfile.mkdtemp(prefix="kurashi_test_")
    e_dir = tempfile.mkdtemp(prefix="kurashi_test_")
    try:
        # ---- 書き出す側: 記録・お金・新しい人 (自作の性格プリセット)・画像
        app = fresh(a_dir)
        w1 = store.WORLD
        app.life.player_state()["money"] = 77777
        app.life.save_player()
        p = dict(app.personas[next(iter(app.personas))], id="my_persona", name="自作の性格")
        store.save_persona(p)
        unused = dict(p, id="unused_persona", name="使っていない性格")
        store.save_persona(unused)
        outfits = store.sync_list_defaults("outfits.json")
        outfits.append({"id": "my_outfit", "name": "自作の服", "icon": "👚", "kind": "formal", "bold": 1,
                        "outing_ok": True, "seasons": [], "price": 1000, "places": ["mall"], "when": "",
                        "pos": "my outfit pos", "neg": "", "tags": []})
        store.save(store.dpath("outfits.json"), outfits)
        poses = store.sync_list_defaults("poses.json")
        poses.append({"id": "my_pose", "type": "pose", "name": "自作のポーズ", "icon": "✌", "bold": 0,
                      "outside_ok": True, "pos": "my pose pos", "neg": ""})
        store.save(store.dpath("poses.json"), poses)
        store.save(store.dpath("settings.json"),
                   {"llm": {"api_key": "SECRET-KEY-123", "model": "m1"}, "comfy": {"host": "192.168.0.9"},
                    "auto_generate": False})
        store.save(store.dpath("workflow.json"), {"nodes": [{"id": 1}]})
        prompts_a = store.sync_list_defaults("prompts.json")
        for o in prompts_a:
            if o["id"] == "photo":
                o["pos"] = "edited selfie tag"
        store.save(store.dpath("prompts.json"), prompts_a)
        newface_a = store.sync_list_defaults("newface.json")
        newface_a[0]["items"] = ["てすと名"]
        store.save(store.dpath("newface.json"), newface_a)
        store.save(store.dpath("push.json"), {"priv": "PUSH-SECRET"})
        app.reload()
        mio = app.new_character("みお", stage="contact", pos="1girl, solo, short hair", persona_id="my_persona")
        app.chat.send(mio["id"], "thanks")
        png("hina/a.png")
        png("%s/icon.png" % mio["id"])
        log = app.log("hina")
        log.append({"id": "e_img", "t": 1, "text": "画像つき", "image": "hina/a.png",
                    "images": [{"path": "hina/a.png", "pos": "p", "neg": "n", "t": 1}]})
        app.save_log("hina")
        c = store.all_characters()[mio["id"]]
        c["icon"] = "%s/icon.png" % mio["id"]
        c["clothes"] = list(c.get("clothes") or []) + [{"id": "my_outfit", "from": "player"}]
        store.save_character(c)
        st_path = store.dpath("worlds", w1, "state", mio["id"] + ".json")
        st = store.load(st_path, {}) or {}
        st["prefs"] = {"outfit:my_outfit": 3, "pose:my_pose": 2, "show:my_pose": 1}
        st["dress"] = {"id": "my_outfit", "t": 1}
        store.save(st_path, st)
        app.img_index.setdefault("k1", []).append({"path": "hina/a.png", "seed": 1, "t": 1})
        store.save(store.dpath("images", "index.json"), app.img_index)

        fname, data = app.export_world(w1, images=False)
        assert fname.endswith(".zip") and "images" not in fname, fname
        z = zipfile.ZipFile(io.BytesIO(data))
        names = z.namelist()
        info = json.loads(z.read(transfer.MANIFEST))
        assert info["format"] == transfer.FORMAT and set(info["characters"]) == {"hina", mio["id"]}, info
        assert "world/player.json" in names and "world/chats/%s.json" % mio["id"] in names, names
        assert "characters/hina.json" in names and "personas/my_persona.json" in names, names
        assert "personas/unused_persona.json" in names, "使っていない性格も全部"
        assert {"lists/outfits.json", "lists/poses.json", "settings.json", "workflow.json"} <= set(names), names
        assert info["version"] == 2 and info["kind"] == "world", info
        raw = b"".join(z.read(n) for n in names)
        assert b"SECRET-KEY-123" not in raw and b"PUSH-SECRET" not in raw, "秘密は zip に入れない"
        assert json.loads(z.read("settings.json"))["comfy"]["host"] == "192.168.0.9", "PC ごとのものも書き出す"
        assert not any(n.startswith("images/") for n in names), "画像を含めないとき"
        fname_i, data_i = app.export_world(w1, images=True)
        zi = zipfile.ZipFile(io.BytesIO(data_i))
        assert {"images/hina/a.png", "images/%s/icon.png" % mio["id"], "images_index.json"} <= set(zi.namelist()), zi.namelist()
        assert len(data_i) > len(data)
        print("書き出し: 画像なし %d バイト / あり %d バイト" % (len(data), len(data_i)))

        # ---- 別の PC で読み込む: 新しいワールドとして足す (切り替えない)
        app2 = fresh(b_dir)
        cur = store.WORLD
        # こちらにも同じ id の服・ポーズ・性格があるが中身が違う / 設定は自分のもの
        outfits_b = store.sync_list_defaults("outfits.json")
        outfits_b.append({"id": "my_outfit", "name": "こちらの服", "pos": "here outfit", "bold": 0})
        store.save(store.dpath("outfits.json"), outfits_b)
        poses_b = store.sync_list_defaults("poses.json")
        poses_b.append({"id": "my_pose", "type": "pose", "name": "こちらのポーズ", "pos": "here pose"})
        store.save(store.dpath("poses.json"), poses_b)
        store.save_persona(dict(p, name="こちらの性格"))
        store.save(store.dpath("settings.json"),
                   {"llm": {"api_key": "HERE-KEY", "model": "here"}, "comfy": {"host": "127.0.0.1"}})
        prompts_b = store.sync_list_defaults("prompts.json")
        for o in prompts_b:
            if o["id"] == "chat_selfie":
                o["pos"] = "here selfie tag"
        store.save(store.dpath("prompts.json"), prompts_b)
        r = app2.import_world(base64.b64encode(data_i).decode())
        prompts_b = {o["id"]: o for o in store.load(store.dpath("prompts.json"))}
        assert prompts_b["photo"]["pos"] == "edited selfie tag", "こちらが既定のままならプロンプトの直しを取り込む"
        assert prompts_b["chat_selfie"]["pos"] == "here selfie tag", "こちらも直してあるものは上書きしない"
        assert store.load(store.dpath("newface.json"))[0]["items"] == ["てすと名"], "くじの直しも取り込む"
        assert store.WORLD == cur, "読み込んでも切り替えない"
        assert r["id"] != cur and r["id"] in [w["id"] for w in r["worlds"]["worlds"]], r
        assert r["added"] == [mio["id"]] and r["same"] == ["hina"] and not r["renamed"], r
        assert r["images"] == 2 and "unused_persona" in r["personas"], r
        # 同じ id で中身の違う服・ポーズ・性格は新しい id で足し、こちらのものは変えない
        new_outfit, new_pose = r["outfits_renamed"]["my_outfit"], r["poses_renamed"]["my_pose"]
        new_persona = r["personas_renamed"]["my_persona"]
        assert store.load(store.dpath("outfits.json"))[-2]["name"] == "こちらの服"
        assert any(o["id"] == new_outfit and o["name"] == "自作の服"
                   for o in store.load(store.dpath("outfits.json")))
        assert any(o["id"] == new_pose and o["name"] == "自作のポーズ"
                   for o in store.load(store.dpath("poses.json")))
        assert store.load_personas()["my_persona"]["name"] == "こちらの性格"
        assert store.load_personas()[new_persona]["name"] == "自作の性格"
        # 参照が付け替わる: キャラの持っている服・性格、状態の好み・いまの服
        mio_b = store.all_characters()[mio["id"]]
        assert mio_b["persona_id"] == new_persona, mio_b["persona_id"]
        assert new_outfit in [x["id"] for x in mio_b["clothes"]]
        st_b = store.load(store.dpath("worlds", r["id"], "state", mio["id"] + ".json"))
        assert st_b["prefs"] == {"outfit:" + new_outfit: 3, "pose:" + new_pose: 2, "show:" + new_pose: 1}, st_b["prefs"]
        assert st_b["dress"]["id"] == new_outfit
        # 設定はチェック無しでは当たらない (PC ごとの宛先も、こちらの秘密もそのまま)
        assert not r["settings_applied"]
        s_b = store.load(store.dpath("settings.json"))
        assert s_b["comfy"]["host"] == "127.0.0.1" and s_b["llm"]["api_key"] == "HERE-KEY", s_b
        assert os.path.exists(store.dpath("images", "hina", "a.png"))
        assert any(im["path"] == "hina/a.png" for v in app2.img_index.values() for im in v), "索引にも足す"
        app2.switch_world(r["id"])
        assert app2.life.player_state()["money"] == 77777, "お金が引き継がれる"
        assert any(e.get("id") == "e_img" for e in app2.log("hina"))
        assert app2.chat.load(mio["id"])["items"], "トークも"
        assert app2.chat.face(mio["id"]) == "%s/icon.png" % mio["id"], "顔のアイコンも"
        assert app2.chars[mio["id"]]["persona_id"] == new_persona and new_persona in app2.personas
        app2.state_view()
        print("別の PC で読み込み: OK", r["name"])

        # ---- 画像なしの読み込み: 画像は足さない
        r0 = app2.import_world(data, name="画像なし")
        assert r0["images"] == 0 and not r0["with_images"] and r0["name"] == "画像なし"
        assert not r0["outfits_added"] and not r0["poses_added"], "同じ中身は重ねない"
        assert r0["outfits_renamed"] == {"my_outfit": new_outfit}, r0["outfits_renamed"]
        # 設定はチェックを入れたときだけ当たる。こちらの秘密は残り、当てる前は控えが残る
        r_set = app2.import_world(data, name="設定あり", apply_settings=True)
        assert r_set["settings_applied"] == ["settings", "workflow"], r_set
        s_b = store.load(store.dpath("settings.json"))
        assert s_b["comfy"]["host"] == "192.168.0.9" and s_b["llm"]["model"] == "m1", s_b
        assert s_b["llm"]["api_key"] == "HERE-KEY", "こちらの秘密は残る"
        assert store.load(store.dpath("workflow.json")) == {"nodes": [{"id": 1}]}
        bak = store.load(os.path.join(r_set["settings_backup"], "settings.json"))
        assert bak["comfy"]["host"] == "127.0.0.1", "当てる前の設定の控え"
        print("服・ポーズ・性格の付け替えと設定の当て方: OK")

        # ---- 同じ PC で, 定義を編集してから読み込む: 中身の違う定義は別の人 (こちらの定義は変えない)
        store.DATA, store.WORLD = a_dir, None
        app = engine.App()
        h = store.all_characters()["hina"]
        h["name"] = "ひな (編集)"
        store.save_character(h)
        r2 = app.import_world(data)
        new = r2["renamed"].get("hina")
        assert new and new != "hina" and r2["same"] == [mio["id"]], r2
        assert store.all_characters()["hina"]["name"] == "ひな (編集)", "こちらの定義はそのまま"
        assert store.all_characters()[new]["name"] == "ひな", "読み込んだほうは元の定義で別の人"
        wd = store.dpath("worlds", r2["id"])
        assert os.path.exists(os.path.join(wd, "log", new + ".json")) and not os.path.exists(os.path.join(wd, "log", "hina.json"))
        assert new in store.load_cast(r2["id"]) and "hina" not in store.load_cast(r2["id"])
        pj = store.load(os.path.join(wd, "player.json"))
        assert new in (pj.get("bonds") or {}) and "hina" not in (pj.get("bonds") or {}), pj.get("bonds")
        assert any(im.get("path") == "hina/a.png" for e in store.load(os.path.join(wd, "log", new + ".json")) for im in e.get("images") or []), "画像のパスは変えない"
        app.switch_world(r2["id"])
        assert app.chars[new]["name"] == "ひな" and app.life.player_state()["money"] == 77777
        app.state_view()
        print("中身の違う定義は別の人:", new)

        # ---- version 1 の zip (服・ポーズ・設定なし) も読める
        store.DATA, store.WORLD = b_dir, None
        app2 = engine.App()
        v1 = _zip({transfer.MANIFEST: json.dumps(
            {"format": transfer.FORMAT, "version": 1, "world": {"name": "旧セーブ"}, "characters": ["hina"]}),
            "world/cast.json": json.dumps(["hina"]),
            "world/player.json": json.dumps({"money": 123}),
            "characters/hina.json": json.dumps(store.all_characters()["hina"])})
        r_v1 = app2.import_world(v1)
        assert r_v1["name"] == "旧セーブ" and not r_v1["settings_applied"], r_v1
        assert store.load(store.dpath("worlds", r_v1["id"], "player.json"))["money"] == 123
        print("version 1 の zip: OK")

        # ---- 丸ごと書き出し: 空の data へは置き換え、そうでなければワールドごとに足す
        store.DATA, store.WORLD = a_dir, None
        app = engine.App()
        fname_all, data_all = app.export_world(images=True, all_worlds=True)
        za = zipfile.ZipFile(io.BytesIO(data_all))
        info_all = json.loads(za.read(transfer.MANIFEST))
        assert info_all["kind"] == "all" and len(info_all["worlds"]) >= 2, info_all
        assert "worlds.json" in za.namelist() and b"SECRET-KEY-123" not in b"".join(
            za.read(n) for n in za.namelist() if n.endswith(".json")), "丸ごとでも秘密は入れない"
        # 空の data へ: アプリを開いた直後 (一覧などが既定で作られただけ) でも丸ごと戻る
        app3 = fresh(c_dir)
        assert transfer._is_empty_data(), "開いただけの data は空として扱う"
        r_all = app3.import_world(data_all)
        assert r_all["replaced"], r_all
        app3 = fresh(c_dir)
        assert {w["id"] for w in store.load_worlds()["worlds"]} == {w["id"] for w in info_all["worlds"]}
        assert mio["id"] in store.all_characters()
        assert any(o["id"] == "my_outfit" for o in store.load(store.dpath("outfits.json")))
        assert not os.path.exists(store.dpath("push.json")), "通知の鍵は運ばない"
        print("丸ごと (空へ置き換え): OK")
        # 空でない data へ: 置き換えずにワールドごとに足す (いまのワールドは消えない)
        app4 = fresh(d_dir)
        cur_d = store.WORLD
        keep = app4.new_character("のこる人", stage="contact", pos="1girl, solo")
        app4.chat.send(keep["id"], "thanks")
        r_add = app4.import_world(data_all)
        assert not r_add["replaced"] and len(r_add["worlds_added"]) == len(info_all["worlds"]), r_add
        ids_d = [w["id"] for w in store.load_worlds()["worlds"]]
        assert cur_d in ids_d and len(ids_d) == 1 + len(info_all["worlds"]), ids_d
        assert keep["id"] in store.all_characters(), "いまのキャラは消えない"
        print("丸ごと (空でなければ足す): OK")

        # ---- 細部: 秘密の節が無くても残る / 服と同じ id の行動は付け替えない / 項目の欠けた服は別物
        assert transfer._keep_secrets({"comfy": {}}, {"llm": {"api_key": "K"}})["llm"]["api_key"] == "K"
        fixed = transfer._rename_refs({"actions": [{"id": "my_outfit"}], "clothes": [{"id": "my_outfit"}],
                                       "dress": {"id": "my_outfit"}, "bag": {"outfit:my_outfit": 1}},
                                      {"my_outfit": "o_new"}, {}, {})
        assert fixed["actions"][0]["id"] == "my_outfit" and fixed["clothes"][0]["id"] == "o_new", fixed
        assert fixed["dress"]["id"] == "o_new" and fixed["bag"] == {"outfit:o_new": 1}, fixed
        # 壊れたワールドの JSON: 一覧も含め、何も足さない
        store.DATA, store.WORLD = b_dir, None
        app2 = engine.App()
        broken = _zip({transfer.MANIFEST: json.dumps({"format": transfer.FORMAT, "version": 2, "kind": "world",
                                                       "world": {"name": "壊れた"}, "characters": []}),
                       "lists/outfits.json": json.dumps([{"id": "broken_outfit", "name": "入らない服"}]),
                       "world/player.json": "{broken"})
        try:
            app2.import_world(broken)
            raise AssertionError("壊れた zip が読めてしまった")
        except ValueError as e:
            assert "壊れています" in str(e), e
        assert not any(o["id"] == "broken_outfit" for o in store.load(store.dpath("outfits.json"))), "一部だけ足さない"
        # 丸ごとの置き換えでも、知らない場所 (lists/settings.json) へは書かない
        app5 = fresh(e_dir)
        evil_all = _zip({transfer.MANIFEST: json.dumps({"format": transfer.FORMAT, "version": 2, "kind": "all",
                                                         "worlds": [{"id": "w1", "name": "x"}], "characters": []}),
                         "worlds.json": json.dumps({"current": "w1", "worlds": [{"id": "w1", "name": "x"}]}),
                         "worlds/w1/cast.json": "[]", "lists/settings.json": json.dumps({"evil": True}),
                         "marks/push.json": json.dumps({"evil": True})})
        r_evil = app5.import_world(evil_all)
        assert r_evil["replaced"] and not store.load(store.dpath("settings.json"), {}).get("evil"), r_evil
        assert not os.path.exists(store.dpath("push.json")), "通知の鍵の場所へ書かない"
        print("細部 (秘密・付け替えの範囲・壊れた zip・置き換えの書き先): OK")

        # ---- 壊れたもの・よそのもの・外へ出るパス
        for bad, msg in ((b"not a zip", "zip"), (_zip({"x.json": "{}"}), "comfy_life.json"),
                         (_zip({transfer.MANIFEST: json.dumps({"format": "other"})}), "セーブではありません"),
                         (_zip({transfer.MANIFEST: json.dumps({"format": transfer.FORMAT, "version": 99})}), "新しい版"),
                         (_zip({transfer.MANIFEST: json.dumps({"format": transfer.FORMAT, "version": 1}),
                                "world/../../evil.json": "{}"}), "パス")):
            try:
                app.import_world(bad)
                raise AssertionError("読めてしまった: %s" % msg)
            except ValueError as e:
                assert msg in str(e), (msg, e)
        assert not os.path.exists(os.path.join(a_dir, "evil.json"))
        print("ALL OK")
    finally:
        for d in (a_dir, b_dir, c_dir, d_dir, e_dir):
            shutil.rmtree(d, ignore_errors=True)
            shutil.rmtree(d + "_backup", ignore_errors=True)


def _zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)
    return buf.getvalue()


if __name__ == "__main__":
    main()
