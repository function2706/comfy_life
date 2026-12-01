"""身に着ける品 (マフラー・ヘアピン・ネックレス. items.WEARABLE) を渡すと, その人の持っている服になる.
- 外で渡せば, その場で「着て」と頼める (wear_view の候補に出る・本当に着てくれる)
- 持ち物から渡したとき, 何を渡したかが本文に出る
- 以前に店で買って渡した分 (家計簿の「マフラー（○○に）」) は, 起動時に一度だけ持っている服に足す (一時データ).

    python tools/test_gift_wear.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import engine, items as I, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        P = app.presence
        P.rec()["beat"] = P.rec()["input"] = time.time()
        cid = "hina"
        W = app.wardrobe
        st = app.state(cid)
        app.life.player_state()["money"] = 500000

        def char():
            return app.char(cid)

        # ---- 0. 対応する服の部品がある
        for iid, oid in I.WEARABLE.items():
            o = W.get(oid) if hasattr(W, "get") else next((x for x in W.all() if x["id"] == oid), None)
            assert o and o["name"] == I.CATALOG[iid]["name"] and o.get("slot") == "acc", (iid, oid)
        print("身に着ける品と服の部品: OK |", "・".join(I.CATALOG[i]["name"] for i in I.WEARABLE))

        # ---- 1. 外で渡す → 持っている服 + その外出で手に入れた物 → 「着て」と頼める
        for iid, oid in I.WEARABLE.items():
            got = None
            for _ in range(40):
                app.set_params({"affection": 90, "trust": 85, "mood": 80, "energy": 80}, cid)
                st["cooldowns"], st["gifts"], st["override"] = {}, [], None
                app.act("shopping", cid, opts={"place": "mall"})
                if (st.get("override") or {}).get("place") != "mall":
                    continue
                app.scene_at(char(), st, datetime.now())       # 持ち出しの記録を作る
                I0 = app.items.count(iid)
                app.items.add(iid, 1)
                r = app.give_item(iid, cid)
                if app.items.count(iid) == I0:                 # 受け取ってくれた
                    got = r
                    break
                app.items.add(iid, -1)
            assert got, "%s を受け取ってくれない" % iid
            name = I.CATALOG[iid]["name"]
            assert got["entry"]["text"].startswith("（%sを渡した）" % name) or name in got["entry"]["text"], got["entry"]["text"]
            key = next((k for k in W.owned_ids(char()) if k.split(":", 1)[0] == oid), None)
            assert key, (oid, "持っている服にならない")
            assert key in (st.get("carry") or {}).get("got", []), (key, st.get("carry"))
            wv = app.wear_view(char(), st, app.scene_at(char(), st, datetime.now()))
            hit = next((x for x in (wv or {}).get("on", []) if x.get("key") == key), None)
            assert hit, (oid, wv)
            worn = False
            for _ in range(60):
                st["cooldowns"] = {}
                app.act("_wear", cid, opts={"pick": "on:acc:%s" % key})
                if key in (st.get("carry") or {}).get("on", []):
                    worn = True
                    break
            assert worn, "%s を着てくれない" % key
            n1 = len(char()["clothes"])                    # もう一度渡しても, 服は二重にならない
            app.items.add(iid, 1)
            st["cooldowns"], st["gifts"] = {}, []
            app.give_item(iid, cid)
            assert len(char()["clothes"]) == n1, "二重に入った"
            print("外で渡して着てもらう: OK | %s → %s" % (name, got["entry"]["text"].split("\n")[0]))

        # ---- 2. 遡及: 以前に店で買って渡した分を, 起動時に一度だけ
        name = char()["name"]
        c = store.all_characters()[cid]
        c["clothes"] = [x for x in c.get("clothes") or [] if x["id"] not in I.WEARABLE.values()]
        store.save_character(c)
        w = store.load(store.wpath("world.json"), {}) or {}
        w.pop("retro_wearable_v1", None)
        store.save(store.wpath("world.json"), w)
        ps = app.life.player_state()
        ps.setdefault("ledger", {}).setdefault("raw", [])
        ps["ledger"]["raw"].append({"t": time.time(), "a": -4000, "c": "social", "n": "マフラー（%sに）" % name})
        ps["ledger"].setdefault("book", []).append({"day": "2026-11-21", "items": [{"a": -1500, "c": "social", "n": "ヘアピン（%sに）" % name}]})
        ps["ledger"]["raw"].append({"t": time.time(), "a": -3000, "c": "social", "n": "ぬいぐるみ（%sに）" % name})
        app.life.save_player()
        app2 = engine.App()
        own = {k.split(":", 1)[0] for k in W.owned_ids(app2.char(cid))}
        assert "p_scarf" in own and "p_hairpin" in own and "p_necklace" not in own, own
        assert (store.load(store.wpath("world.json"), {}) or {}).get("retro_wearable_v1")
        n0 = len(app2.char(cid)["clothes"])
        c = store.all_characters()[cid]
        c["clothes"] = [x for x in c["clothes"] if x["id"] != "p_scarf"]     # 一度だけ: 当てたあと手放しても戻さない
        store.save_character(c)
        app3 = engine.App()
        assert "p_scarf" not in {k.split(":", 1)[0] for k in W.owned_ids(app3.char(cid))} and len(app3.char(cid)["clothes"]) == n0 - 1
        print("遡及: OK | 家計簿の記録から一度だけ (マフラー・ヘアピン。ぬいぐるみは服にしない)")

        # ---- 3. お詫び: 外出の直前・途中にもらった身に着ける品を, いまの外出の手持ちに (一度だけ. 外出の前の古い物は入れない)
        W.give_to(app3.char(cid), "p_scarf", "player", time.time() - 600)
        W.give_to(app3.char(cid), "p_necklace", "player", time.time() - 86400 * 5)
        st3 = app3.state(cid)
        st3["carry"] = {"since": time.time() - 300, "off": [], "on": [], "got": []}
        app3.save_state(cid)
        w = store.load(store.wpath("world.json"), {}) or {}
        w.pop("wearable_carry_comp_v1", None)
        store.save(store.wpath("world.json"), w)
        app4 = engine.App()
        got = app4.state(cid)["carry"]["got"]
        ids = [k.split(":", 1)[0] for k in got]
        assert "p_scarf" in ids and "p_necklace" not in ids, got
        app4.state(cid)["carry"]["got"] = []
        app4.save_state(cid)
        assert engine.App().state(cid)["carry"]["got"] == [], "一度だけ"
        print("お詫び (外出の手持ち): OK", got)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL OK")


if __name__ == "__main__":
    main()
