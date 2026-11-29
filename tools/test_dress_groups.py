"""一式の分け方 (S62. core/wardrobe.py): ドレス類 (dress)・コスプレ (costume)・一式 (空) の区別, 以前の一覧の補い,
ドレス類の pos の小物外し・コスプレの本体と装飾 (以前の既定のままの服だけ書き換える. 自分で変えたものは触らない),
組み合わせの枠 set に重ねられる区分 (総当たり), 装飾を外す, 描く服装 (靴・下着), 着せ替え (プリセットだけは一式と同じ・
組み合わせのコスプレでも着られる条件と反応の outfit), 下書きの始まり (base), 店の品の区別, 画面で入れられる = 本当に頼める.

    python tools/test_dress_groups.py
"""
import os
import random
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
            "athleisure apron lingerie".split())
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
        old = []
        for o in raw_def:
            o = {k: v for k, v in o.items() if k not in ("group", "deco")}
            if o["id"] in prev:
                o["pos"] = prev[o["id"]]
                if o["id"] == "bodycon":            # S54 より前の形 (靴の語が pos の中・shoes の欄なし)
                    o["pos"] += ", high heels"
                    o.pop("shoes", None)
            if o["id"] == "kimono":
                o["pos"] = "kimono, obi, kanzashi, red"        # 自分で変えた pos は触らない
            old.append(o)
        old.append({"id": "my_cos", "name": "自作の衣装", "kind": "costume", "pos": "x"})
        old.append({"id": "my_set", "name": "自作の服", "kind": "casual", "pos": "y"})
        store.save(store.dpath("outfits.json"), old)
        store.save(store.dpath("outfits.json.seen"), [o["id"] for o in raw_def])
        app = engine.App()
        app.save_settings({"auto_generate": False})
        W = app.wardrobe
        allo = {o["id"]: o for o in W.all()}
        sets = [o for o in allo.values() if o["slot"] == "set"]
        g = {o["id"]: o["group"] for o in sets}
        assert {i for i, x in g.items() if x == "dress"} == DRESS, "ドレス類"
        assert {i for i, x in g.items() if x == ""} == PLAIN | {"my_set"}, "一式"
        assert sum(1 for x in g.values() if x == "costume") == 37 + 1 and g["my_cos"] == "costume" and g["mori"] == "costume"
        assert all("group" not in o for o in allo.values() if o["slot"] != "set"), "部品・アウターには付けない"
        assert all(o.get("group") in ("dress", "costume") for o in raw_def if o["id"] in DRESS or o.get("kind") == "costume"), "既定に書いてある"
        saved = {o["id"]: o for o in store.load(store.dpath("outfits.json"))}
        assert "group" not in saved["casual"], "group の補いはデータを書き換えない"
        dmap = {o["id"]: o for o in raw_def}
        assert len(prev) == 41 and all(dmap[i].get("group") in ("dress", "costume") for i in prev)
        for oid in prev:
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
        for oid, want in (("yukata", "dress"), ("maid", "costume"), ("mori", "costume"), ("casual", "")):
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
        for oid in ("yukata", "bodycon", "maid", "casual", "kimono"):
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
        for bad in ({"set": "casual"}, {"set": "casual", "legwear": one["legwear"]}, {"set": one["top"]}):
            try:
                W.norm_coord(char, bad)
                raise AssertionError("通ってしまった: %s" % bad)
            except (KeyError, ValueError):
                pass
        assert W.coord_items(char, {"set": "casual", "legwear": one["legwear"]})[0]["slot"] == "legwear", "一式は枠に入らない (描く側)"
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
        app.act("_dress", cid, dress="casual")
        assert app.state_view(cid)["with"]["dress"]["base"] == {}, "一式は組み合わせに入らない"
        st["dress"] = None
        for co in ({"top": one["top"], "bottom": one["bottom"]}, {"set": "yukata"}):
            v = W.coord_view(char, co) if "set" not in co else dict(W.item(char, "yukata"))
            assert W.as_coord(v) == co, (co, W.as_coord(v))
        assert W.as_coord(W.item(char, "casual")) == {} and W.as_coord(None) == {}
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
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
