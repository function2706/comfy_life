"""一式の分け方 (S62. core/wardrobe.py): ドレス類 (dress)・コスプレ (costume)・一式 (空) の区別, 以前の一覧の補い,
ドレス類の pos の小物外し・コスプレの本体と装飾 (以前の既定のままの服だけ書き換える. 自分で変えたものは触らない),
組み合わせの枠 set に重ねられる区分 (総当たり), 装飾を外す, 描く服装 (靴・下着), 着せ替え (プリセットだけは一式と同じ・
組み合わせのコスプレでも着られる条件と反応の outfit), 下書きの始まり (base), 店の品の区別, 画面で入れられる = 本当に頼める.
段 2: 上下の部品で表せる一式 14 着を組み合わせのプリセットに (一覧から消す・自分で変えた服は残す・持ち主は部品とアウターへ・
着ている服・持ち物・買うものリスト・一度だけ), 選べるプリセット, 本人が選ぶ服の候補, 新しい人の最初の服, いつもの服が空のとき.

    python tools/test_dress_groups.py
"""
import json
import os
import random
import subprocess
import shutil
import sys
import tempfile
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
sys.path.insert(0, BASE)
sys.path.insert(0, HERE)
from core import engine, items as items_mod, store, wardrobe as W_mod  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)

DRESS = set("onepiece yukata kimono furisode wedding china bodycon cocktail swimsuit swim_skirt bikini frill_bikini rash_guard "
            "negligee babydoll kigurumi bathrobe jinbei".split())
PLAIN = set("casual lounge pajamas offshoulder miniskirt denim cardigan_skirt winter_coat jersey cool_lounge fleece_lounge "
            "athleisure apron lingerie".split())          # 段 2 で組み合わせのプリセットにした一式
PRE_S62_2 = "6f4c96b"                                      # 段 2 より前の既定の服の一覧 (14 着が一式だったとき)


def old_defaults():
    out = subprocess.run(["git", "show", PRE_S62_2 + ":defaults/outfits.json"], cwd=BASE, capture_output=True)
    return json.loads(out.stdout.decode("utf-8"))
LAYER = {"dress": {"hat", "legwear", "shoes", "acc", "lingerie"}, "costume": {"acc"}}
ACC_WORDS = ("sun hat", "kanzashi", "hair ornament", "earrings", "cardigan", "pantyhose")


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        # ---- 1. 以前の一覧 (group の欄が無い・ドレス類の pos が以前のまま) を読み込む
        raw_def = store.load(os.path.join(store.DEFAULTS, "outfits.json"))
        prev = store.load(os.path.join(store.DEFAULTS, W_mod.PREV_POS_FILE))
        olddef = old_defaults()
        oldmap = {o["id"]: o for o in olddef}
        assert PLAIN <= set(oldmap) and not PLAIN & {o["id"] for o in raw_def}, "14 着は既定の一覧から消えた"
        old = []
        for o in olddef:
            o = {k: v for k, v in o.items() if k not in ("group", "deco")}
            if o["id"] in prev:
                o["pos"] = prev[o["id"]]
                if o["id"] == "bodycon":            # S54 より前の形 (靴の語が pos の中・shoes の欄なし)
                    o["pos"] += ", high heels"
                    o.pop("shoes", None)
            if o["id"] == "kimono":
                o["pos"] = "kimono, obi, kanzashi, red"        # 自分で変えた pos は触らない
            if o["id"] == "jersey":
                o["pos"] = "track suit, my own color"          # 自分で変えた一式は消さない (一式のまま)
            old.append(o)
        old.append({"id": "my_cos", "name": "自作の衣装", "kind": "costume", "pos": "x"})
        old.append({"id": "my_set", "name": "自作の服", "kind": "casual", "pos": "y"})
        store.save(store.dpath("outfits.json"), old)
        store.save(store.dpath("outfits.json.seen"), [o["id"] for o in olddef])
        app = engine.App()
        app.save_settings({"auto_generate": False})
        W = app.wardrobe
        allo = {o["id"]: o for o in W.all()}
        sets = [o for o in allo.values() if o["slot"] == "set"]
        g = {o["id"]: o["group"] for o in sets}
        assert {i for i, x in g.items() if x == "dress"} == DRESS, "ドレス類"
        assert {i for i, x in g.items() if x == ""} == {"my_set", "jersey"}, ("一式", {i for i, x in g.items() if x == ""})
        assert all(i in allo for i in ("p_pajama_top", "p_pajama_pants", "p_track_jacket", "p_track_pants", "p_fleece_hoodie", "p_fleece_pants", "p_apron")), "新しい部品"
        assert sum(1 for x in g.values() if x == "costume") == 37 + 1 and g["my_cos"] == "costume" and g["mori"] == "costume"
        assert all("group" not in o for o in allo.values() if o["slot"] != "set"), "部品・アウターには付けない"
        assert all(o.get("group") in ("dress", "costume") for o in raw_def if o["id"] in DRESS or o.get("kind") == "costume"), "既定に書いてある"
        saved = {o["id"]: o for o in store.load(store.dpath("outfits.json"))}
        assert saved["yukata"].get("group", "dress") == "dress", "段 2 の移行で一覧を保存しても分け方はそのまま"
        assert "casual" not in saved and saved["jersey"]["pos"] == "track suit, my own color"
        dmap = {o["id"]: o for o in raw_def}
        assert len(prev) == 41 + 14 and set(prev) - set(dmap) == PLAIN and all(dmap[i].get("group") in ("dress", "costume") for i in set(prev) - PLAIN)
        assert all(prev[i] == oldmap[i]["pos"] for i in PLAIN), "消した一式の以前の pos"
        for oid in set(prev) - PLAIN:
            if oid == "kimono":
                assert saved[oid]["pos"] == "kimono, obi, kanzashi, red", "自分で変えた pos は触らない"
                continue
            b = dmap[oid]["pos"]
            assert saved[oid]["pos"] == b and allo[oid]["pos"] == b, (oid, saved[oid]["pos"])
            assert allo[oid]["deco"] == W_mod.norm_deco(dmap[oid].get("deco")), oid
        # コスプレの本体と装飾: 合わせると以前の pos の語が全部ある (魔女だけテーマの語 witch を本体に足した). 装飾には日本語の名前
        for oid, o in dmap.items():
            if o.get("group") == "costume" and oid in prev:
                now = {t.strip() for t in o["pos"].split(",")} | {x["pos"] for x in o.get("deco") or []}
                assert {t.strip() for t in prev[oid].split(",")} <= now and now - {t.strip() for t in prev[oid].split(",")} <= {"witch"}, oid
                assert o.get("deco") and all(x["name"] and not x["name"].isascii() for x in o["deco"]), oid
        assert sum(1 for o in raw_def if o.get("deco")) == 34
        assert allo["maid"]["deco"][0] == {"pos": "maid headdress", "name": "ヘッドドレス"}
        assert saved["bodycon"]["shoes"] == "high heels" and allo["bodycon"]["shoes"] == "high heels", "靴は欄へ"
        for o in raw_def:
            if o["id"] in DRESS:
                assert not any(w in o["pos"] for w in ACC_WORDS), ("ドレス類に小物が残っている", o["id"], o["pos"])
        assert W_mod.resync_dress_pos(list(saved.values())) == 0, "二度は当たらない"
        print("分け方と以前の一覧: OK", len(DRESS), len(PLAIN), 37)

        # ---- 2. 店の品の区別 (棚のタブ)
        for oid, want in (("yukata", "dress"), ("maid", "costume"), ("mori", "costume"), ("jersey", "")):
            it = items_mod.CATALOG.get("outfit:" + oid)
            assert it and it["ogroup"] == want, (oid, it and it.get("ogroup"))
        assert W.catalog_view()["groups"] == W_mod.GROUPS

        # ---- 3. 組み合わせの枠 set: 区分の総当たり
        cid = "hina"
        char = app.char(cid)
        one = {}                                   # 区分ごとの部品 1 つ
        for o in W.all():
            if o["slot"] not in ("set", "outer") and o["slot"] not in one and not o.get("when"):
                one[o["slot"]] = W_mod.paint(o, None)["key"] if not W_mod.colored(o) else W_mod.key_of(o["id"], W_mod.sell_colors(o)[0])
        for oid in ("yukata", "bodycon", "maid", "jersey", "kimono"):
            W.give_to(char, oid, "default")
        for k in one.values():
            W.give_to(char, k, "default")
        char = app.char(cid)
        for base, grp in (("yukata", "dress"), ("maid", "costume")):
            for sl, key in one.items():
                ck = "acc" if sl == "acc" else sl
                got = W.norm_coord(char, {"set": base, ck: key})
                if sl in LAYER[grp]:
                    assert got == {"set": base, ck: key}, (base, sl, got)
                else:
                    assert got == {"set": base}, ("重ねられない区分は外す", base, sl, got)
                assert W.coord_view(char, got)["coord"] == got
                assert set(W_mod.pack_coord(W.coord_items(char, {"set": base, ck: key})).values()) == set(got.values()), "描く側も同じ"
        for bad in ({"set": "jersey"}, {"set": "jersey", "legwear": one["legwear"]}, {"set": one["top"]}):
            try:
                W.norm_coord(char, bad)
                raise AssertionError("通ってしまった: %s" % bad)
            except (KeyError, ValueError):
                pass
        assert W.coord_items(char, {"set": "jersey", "legwear": one["legwear"]})[0]["slot"] == "legwear", "一式は枠に入らない (描く側)"
        W.give_to(char, "p_glasses", "default")
        W.give_to(char, "p_necklace", "default")
        char = app.char(cid)
        three = W.norm_coord(char, {"set": "maid", "acc": "p_glasses", "acc2": "p_necklace", "top": one["top"]})
        assert three == {"set": "maid", "acc": "p_glasses", "acc2": "p_necklace"}, three
        print("組み合わせの枠: OK", three)

        # ---- 3b. 装飾: 描くときに足す (外したものは除く). 外す装飾はその服の装飾だけ. その人用の pos には重ねない
        maid = W.item(char, "maid")
        assert "maid headdress" in W_mod.dressed(maid, False)["pos"] and "maid headdress" not in maid["pos"]
        assert "maid headdress" not in W_mod.dressed(maid, False, ["maid headdress"])["pos"]
        assert W.norm_off(char, "maid", ["maid headdress", "x", "cape"]) == ["maid headdress"] and W.norm_off(char, "yukata", ["x"]) == []
        assert W.norm_off(char, "maid", "maid headdress") == [] and W.norm_off(char, None, ["maid headdress"]) == []
        v = W.coord_view(char, {"set": "maid", "acc": "p_glasses"}, off=["maid headdress"])
        assert "glasses" in v["pos"] and "maid apron" in v["pos"] and "headdress" not in v["pos"], v["pos"]
        assert "maid headdress" in W.coord_view(char, {"set": "maid", "acc": "p_glasses"})["pos"]
        pos, _ = W.sample_prompt(W.get("maid"))
        assert "maid headdress" in pos, "サンプル画像は装飾まで"
        x = next(x for x in char["clothes"] if x["id"] == "maid")
        x["pos"] = "maid, my own look"
        assert W.item(char, "maid")["deco"] == [] and "headdress" not in W_mod.dressed(W.item(char, "maid"), False)["pos"]
        x.pop("pos")
        print("装飾: OK", v["pos"])

        # ---- 4. 描く服装: ドレス類 + タイツ. 靴は外だけ (部品の靴があればそちら). 下着はドレスの下で見えない
        W.give_to(char, "p_pantyhose:black", "default")
        W.give_to(char, "p_sneakers:white", "default")
        W.give_to(char, "p_lingerie:black", "default")
        char = app.char(cid)
        co = {"set": "bodycon", "legwear": "p_pantyhose:black", "lingerie": "p_lingerie:black"}
        vin = W.coord_view(char, co)
        assert "bodycon dress" in vin["pos"] and "black pantyhose" in vin["pos"] and "heels" not in vin["pos"] and "bra" not in vin["pos"], vin["pos"]
        vout = W.coord_view(char, co, outing=True)
        assert "high heels" in vout["pos"] and vout["outing_ok"] == allo["bodycon"]["outing_ok"], vout
        vsh = W.coord_view(char, dict(co, shoes="p_sneakers:white"), outing=True)
        assert "white sneakers" in vsh["pos"] and "high heels" not in vsh["pos"], vsh["pos"]
        assert "ボディコン" in vin["name"] and "タイツ" in vin["name"] and "ランジェリー" not in vin["name"], vin["name"]
        assert vin["bold"] >= allo["bodycon"]["bold"]

        # ---- 5. 着せ替え (画面の形のまま) と下書きの始まり (base)
        st = app.state(cid)
        app.set_params({"affection": 80, "trust": 80, "mood": 80}, cid)
        st["dress"], st["dress_asks"], st["cooldowns"] = None, [], {}
        app.act("_dress", cid, dress={"coord": {"set": "yukata", "legwear": "p_pantyhose:black"}})
        assert st["dress"]["coord"] == {"set": "yukata", "legwear": "p_pantyhose:black"}, st["dress"]
        sc = app.scene_at(char, st, datetime.now())
        assert "yukata" in sc["outfit"] and "pantyhose" in sc["outfit"], sc["outfit"]
        assert app.state_view(cid)["with"]["dress"]["base"] == st["dress"]["coord"]
        app.act("_dress", cid, dress="yukata")
        assert app.state_view(cid)["with"]["dress"]["base"] == {"set": "yukata"}, "ドレス類を着ていれば, その服から"
        app.act("_dress", cid, dress="jersey")
        assert app.state_view(cid)["with"]["dress"]["base"] == {}, "一式は組み合わせに入らない"
        st["dress"] = None
        for co in ({"top": one["top"], "bottom": one["bottom"]}, {"set": "yukata"}):
            v = W.coord_view(char, co) if "set" not in co else dict(W.item(char, "yukata"))
            assert W.as_coord(v) == co, (co, W.as_coord(v))
        assert W.as_coord(W.item(char, "jersey")) == {} and W.as_coord(None) == {}
        # 本人が選んだ服 (scene の self_coord) から始まる
        hits = 0
        for day in range(1, 29):
            s = app._apply_dress(char, st, dict(app._norm_scene({"outfit": "x"}, char, "override"), plain_outfit=True),
                                 datetime(2026, 5, day, 12))
            if s.get("self_picked"):
                assert s["self_coord"] == W.as_coord(W.self_pick(char, st, datetime(2026, 5, day, 12))), day
                hits += bool(s["self_coord"])
        assert hits, "本人が選んだ組み合わせ・ドレス類がひとつも無い"
        print("着せ替えと下書きの始まり: OK", sc["outfit"][:60], "/ 本人の服から", hits)

        # ---- 5b. コスプレ: プリセットだけ (装飾を外して) は一式と同じ. 重ねた組み合わせでも着られる条件と反応の outfit はその服
        st["dress"], st["dress_asks"], st["cooldowns"] = None, [], {}
        app.act("_dress", cid, dress={"coord": {"set": "maid"}, "off": ["maid headdress", "bogus"]})
        assert st["dress"]["id"] == "maid" and st["dress"]["off"] == ["maid headdress"] and "coord" not in st["dress"], st["dress"]
        sc = app.scene_at(char, st, datetime.now())
        assert "maid apron" in sc["outfit"] and "headdress" not in sc["outfit"], sc["outfit"]
        assert app.context(char, st, datetime.now())["outfit"] == "maid"
        vw = app.state_view(cid)["with"]["dress"]
        assert vw["off"] == ["maid headdress"] and vw["base"] == {"set": "maid"}
        st["cooldowns"] = {}
        app.act("_dress", cid, dress={"coord": {"set": "maid", "acc": "p_glasses"}})
        assert st["dress"]["coord"] == {"set": "maid", "acc": "p_glasses"} and "off" not in st["dress"], st["dress"]
        assert app.context(char, st, datetime.now())["outfit"] == "maid", "重ねてもその服"
        sc = app.scene_at(char, st, datetime.now())
        assert "maid headdress" in sc["outfit"] and "glasses" in sc["outfit"], sc["outfit"]
        app.set_params({"affection": 20}, cid)
        st["dress"], st["cooldowns"] = None, {}
        for dr in ({"coord": {"set": "maid", "acc": "p_glasses"}}, {"coord": {"set": "maid"}}):
            try:
                app.act("_dress", cid, dress=dr)
                raise AssertionError("条件を満たさないのに着られた: %s" % dr)
            except ValueError as e:
                assert "affection" in str(e), e
        assert not st.get("dress")
        app.set_params({"affection": 80}, cid)
        st["cooldowns"] = {}
        print("コスプレの着せ替え: OK", sc["outfit"][:70])

        # ---- 6. 画面で入れられる (部品とドレス類・コスプレ) = 本当に頼める. 一式は入れられない
        own = app.state_view(cid)["with"]["wardrobe"]
        for o in own:
            if o.get("kind") == "outer" or o["slot"] == "outer":
                continue
            k = "set" if o["slot"] == "set" else o["slot"]
            ui_ok = o["slot"] != "set" or o.get("group") in W_mod.GROUPS
            try:
                W.norm_coord(char, {k: o["key"]})
                ok = True
            except (KeyError, ValueError):
                ok = False
            assert ok == ui_ok, (o["key"], ok, ui_ok)
        print("画面で入れられる = 頼める: OK", len(own))

        # ---- 7. 段 2: 持ち主・着ている服・持ち物の移行 (起動のときに一度だけ). 以前の一覧と持ち物を作ってから開き直す
        W.save_all(W.all() + [W_mod._norm(dict(oldmap[i])) for i in ("casual", "lounge", "denim", "winter_coat", "pajamas")])
        char = app.char(cid)
        had = [x["id"] for x in char["clothes"]]
        assert "p_knit" in had and "p_striped" not in had and "p_turtleneck" not in had
        char["clothes"] += [{"id": "casual", "from": "player", "t": 123}, {"id": "denim", "from": "default"},
                            {"id": "winter_coat", "from": "player", "t": 456}, {"id": "pajamas", "from": "default"}]
        store.save_character(char)
        st = app.state(cid)
        st["dress"] = {"id": "denim", "t": 7}
        app.save_state(cid)
        ps = app.life.player_state()
        ps["items"]["outfit:casual"] = 2
        ps["shop_list"]["outfit:lounge"] = 1
        app.life.save_player()
        os.remove(store.dpath(W.PRESETS_MARK))
        app = engine.App()
        W = app.wardrobe
        assert not any(o["id"] in PLAIN - {"jersey"} for o in W.all()), "消した"
        char = app.char(cid)
        cl = {x["id"]: x for x in char["clothes"]}
        assert not set(cl) & (PLAIN - {"jersey"}), cl.keys()
        for want in ("p_striped", "p_jeans", "p_sneakers", "jean_jacket", "p_turtleneck", "p_scarf", "long_coat", "p_long_skirt"):
            assert want in cl, want
        assert [x["id"] for x in char["clothes"]].count("p_knit") == 1 and [x["id"] for x in char["clothes"]].count("p_jeans") == 1, "持っている部品は足さない"
        assert cl["p_turtleneck"]["from"] == "player" and cl["p_turtleneck"]["t"] == 456 and cl["long_coat"]["from"] == "player", "贈った記録を引き継ぐ"
        assert cl["p_striped"]["from"] == "default"
        st = app.state(cid)
        co = st["dress"]["coord"]
        assert set(co) == {"top", "bottom", "shoes"} and W.item(char, co["top"])["id"] == "p_striped" and st["dress"]["t"] == 7, st["dress"]
        assert "striped shirt" in app.scene_at(char, st, datetime.now())["outfit"]
        inv = app.life.player_state()
        k = lambda pid: "outfit:" + W_mod.key_of(pid, W_mod.sell_colors(W.get(pid))[0])
        assert "outfit:casual" not in inv["items"] and inv["items"][k("p_knit")] == 2 and inv["items"][k("p_long_skirt")] == 2, inv["items"]
        assert inv["shop_list"][k("p_hoodie")] == 1 and inv["shop_list"][k("p_shorts")] == 1, inv["shop_list"]
        assert all(i in items_mod.CATALOG for i in list(inv["items"]) + list(inv["shop_list"]) if i.startswith("outfit:")), "持ち物は店の品のまま"
        assert W.migrate_presets() == 0, "二度は当たらない"
        # 印のあとに古い書き出しを読み込んだ (持っている服に消した一式の id がある): 次の移しで部品になる
        c = store.all_characters()[cid]
        c["clothes"].append({"id": "lounge", "from": "player"})
        store.save_character(c)
        assert W.migrate_presets() == 1
        c = store.all_characters()[cid]
        assert "lounge" not in [x["id"] for x in c["clothes"]] and {"p_hoodie", "p_shorts"} <= {x["id"] for x in c["clothes"]}
        assert W.migrate_presets() == 0
        print("段 2 の移行: OK", co)

        # ---- 8. 選べるプリセット・本人が選ぶ服・新しい人の最初の服・いつもの服が空のとき
        pv = {x["id"]: x for x in app.state_view(cid)["with"]["dress"]["presets"]}
        assert {"casual", "denim", "winter_coat", "pajamas", "lounge"} <= set(pv), sorted(pv)
        assert "jersey" not in pv, "部品が足りない (自分で変えたジャージは一式のまま)"
        assert W.norm_coord(char, pv["denim"]["coord"]) == pv["denim"]["coord"], "選んだらそのまま頼める"
        for x in W_mod.presets():
            for sl, pid in x["coord"].items():
                assert (W.get(pid) or {}).get("slot") == W_mod.key_slot(sl), (x["id"], sl, pid)
            assert set(x["coord"]) <= set(W_mod.COORD_KEYS) and x["kind"] in W_mod.KINDS and x["id"] in PLAIN
        assert len(W_mod.presets()) == 14
        picked = set()
        for day in range(1, 60):
            o = W.self_pick(char, st, datetime(2026, 4, 1 + day % 28, 12) if day < 29 else datetime(2026, 10, day - 28, 12))
            if o and str(o.get("id", "")).startswith("preset:"):
                picked.add(o["id"])
                assert o.get("coord") and W.as_coord(o) == o["coord"] and o["name"] in [p["name"] for p in W_mod.presets()]
        assert picked, "本人が組み合わせのプリセットを選ぶことがある"
        # 色の無い持ち物 (最初の服・移した部品) は, その人の毎回同じ色の品として持っている (店に並ばない・同じ色は贈れない)
        knit = W.item(char, "p_knit")
        assert knit["key"] in W.owned_ids(char) and not next(x for x in char["clothes"] if x["id"] == "p_knit").get("color")
        assert not W.give_to(char, knit["key"], "player"), "同じ色はもう持っている"
        other = next(c for c in W_mod.sell_colors(W.get("p_knit")) if c != knit["color"])
        assert W_mod.key_of("p_knit", other) not in W.owned_ids(char)
        st_ids = [x["id"] for x in W_mod.starter_entries()]
        assert st_ids == ["p_knit", "p_long_skirt", "p_hoodie", "p_shorts", "p_pajama_top", "p_pajama_pants", "p_sneakers"], st_ids   # 外の靴 (F37)
        nc = app.encounters._starter_clothes()
        assert [x["id"] for x in nc[:7]] == st_ids and all((W.get(x["id"]) or {}).get("slot") for x in nc)
        c2 = dict(char, outfit_default="", schedule=[{"from": "00:00", "to": "24:00", "activity": "relax", "label": "x"}], default_activity={})
        assert app.scheduled_scene(c2, datetime(2026, 4, 1, 15))["outfit"] == app.prompts.get(W_mod.DEFAULT_OUTFIT_KEY)["pos"], "いつもの服が空のとき"
        hina_def = store.load(os.path.join(store.DEFAULTS, "characters", "hina.json"))
        assert not {x["id"] for x in hina_def["clothes"]} & PLAIN and all(W.get(x["id"]) for x in hina_def["clothes"]), "既定のひな"
        print("プリセット: OK", sorted(picked), len(pv))
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
