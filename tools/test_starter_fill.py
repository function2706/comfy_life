"""F47: 最初の服 (wardrobe.STARTER の部品) を持っていない人に, 起動時に一度だけ足す (一時データ).

服の持ち方の作り直しで clothes = [] になった人・贈り物だけ・自分で買った服だけの人が, 持ち服に無い埋め草の服装
(outfit.default: ニット・ロングスカート) で描かれ, お願いの一覧に出なかった.
1. 空の並び / 贈り物だけ / 自分で買った服だけ / 最初の服を全部持っている の 4 人で, 足りない部品だけが足され (from: default),
   持っていた服とその記録 (贈った・時刻・色) は残る. 全部持っている人は増えない
2. 開き直しても増えない (印 starter_fill)
3. 足したあとは持ち服 (服の棚・お願いの一覧の元 wardrobe.owned) のトップス・ボトムスにニット・ロングスカートが出る
4. いつもの服 (埋め草の文) の部品は, みな持ち服にある (描いている服が一覧に無いことにならない)
5. 引き継ぎの「同じ人か」の比べ方は, 足した部品と印を見ない
数秒 (App を 3 回作るだけ).

    python tools/test_starter_fill.py
"""
import os
import random
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import engine, store, transfer, wardrobe as W  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(47)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        starter = [x["id"] for x in W.starter_entries()]
        for nm in ("あや", "みお", "りん"):
            app.new_character(nm)
        ids = list(app.chars)[:4]
        assert len(ids) == 4, ids
        gift = {"id": "p_knit", "color": "red", "from": "player", "t": 1700000000.0}
        bought = [{"id": "p_long_skirt", "color": "black", "from": "self", "t": 1700000100.0},
                  {"id": "p_hoodie", "color": "gray", "from": "self", "t": 1700000200.0}]
        setups = {ids[0]: [], ids[1]: [dict(gift)], ids[2]: [dict(x) for x in bought], ids[3]: W.starter_entries()}
        for cid, cl in setups.items():
            c = app.chars[cid]
            c["clothes"] = cl
            c.pop("starter_fill", None)
            c["outfit_default"] = ""
            store.save_character(c)

        app = engine.App()
        for cid, before in setups.items():
            c = app.chars[cid]
            cl = c["clothes"]
            have = [x["id"] for x in cl]
            assert all(s in have for s in starter), (cid, have)
            for x in before:                                   # 持っていた服と記録は残る
                assert x in cl, (cid, x, cl)
            added = [x for x in cl if x not in before]
            assert all(x["from"] == "default" and "t" not in x and "color" not in x for x in added), added
            assert len(have) == len(set(have)) or cid == ids[1], (cid, have)          # 同じ部品を二重に足さない
            assert c.get("starter_fill"), cid
        assert len(app.chars[ids[3]]["clothes"]) == len(starter), "全部持っている人に足した"
        assert [x["id"] for x in app.chars[ids[1]]["clothes"]].count("p_knit") == 1, "贈ったニットに重ねて足した"
        assert [x["id"] for x in app.chars[ids[2]]["clothes"]].count("p_long_skirt") == 1
        n = {cid: len(app.chars[cid]["clothes"]) for cid in ids}
        print("足した: %s" % {cid: n[cid] - len(setups[cid]) for cid in ids})

        app = engine.App()                                      # 開き直しても増えない
        assert {cid: len(app.chars[cid]["clothes"]) for cid in ids} == n
        print("開き直し: 増えない")

        c = app.chars[ids[0]]
        own = app.wardrobe.owned(c)
        tops = {o["id"] for o in own if o["slot"] == "top"}
        bottoms = {o["id"] for o in own if o["slot"] == "bottom"}
        assert "p_knit" in tops and "p_long_skirt" in bottoms, (tops, bottoms)
        filler = app.prompts.get(W.DEFAULT_OUTFIT_KEY)["pos"]
        parts = [o["id"] for _, o in app.wardrobe.find_parts(filler) if o]
        assert parts and all(p in {o["id"] for o in own} for p in parts), (parts, filler)
        print("持ち服に出る: トップス %s / ボトムス %s | 埋め草の部品 %s はみな持ち服" % (sorted(tops), sorted(bottoms), parts))

        a = dict(app.chars[ids[0]], clothes=[], starter_fill=None)
        a.pop("starter_fill")
        b = app.chars[ids[0]]
        assert transfer._clothes(a["clothes"]) == transfer._clothes(b["clothes"])
        assert "starter_fill" in transfer.IGNORE_KEYS
        print("OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
