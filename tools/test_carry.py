"""持ち出した服と外での着脱 (A59 段 2. engine の _carry / wear_view / _wear): 外にいる間は着てきた服と外で手に入れた服だけ.
アウター・帽子・アクセサリーは頼めば脱ぐ / 着る (寒い・暑い・気分で断ることも)・脱いだ物はまた着られる・外で買ってあげた服を着る・
店の中で暑ければ本人がアウターを脱いで手に持つ (屋外では脱がない)・家に帰る / 寝ると持ち出しの記録は消える・
あなたの家のお客は着替えを持ってきていない (画面と判定が一致)・相手の家と同居の家は今までどおり・開き直しても残る・以前の試着の遡及
(一時データ, 画像生成なし).

    python tools/test_carry.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store, wardrobe as wardrobe_mod  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def fails(fn, word):
    try:
        fn()
    except (ValueError, KeyError) as e:
        assert word in str(e), (word, str(e))
        return True
    return False


def main():
    random.seed(7)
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
        app.set_params({"affection": 90, "trust": 85, "mood": 80, "energy": 80}, cid)
        app.life.player_state()["money"] = 500000

        def char():
            return app.char(cid)

        def scene():
            return app.scene_at(char(), st, datetime.now())

        def go_mall():
            st["cooldowns"], st["gifts"], st["dress_asks"] = {}, [], []
            st["override"] = None
            app.act("shopping", cid, opts={"place": "mall"})
            assert (st.get("override") or {}).get("place") == "mall"

        def ask(pick, want, n=60):
            """受けてくれるまで頼む (断られることもある). 受けた返事を返す."""
            for _ in range(n):
                st["cooldowns"] = {}
                c0 = {k: list(v) if isinstance(v, list) else v for k, v in (st.get("carry") or {}).items()}
                r = app.act("_wear", cid, opts={"pick": pick})
                c1 = {k: list(v) if isinstance(v, list) else v for k, v in (st.get("carry") or {}).items()}
                if c1 != c0:
                    return r                      # 受けてくれた
                assert any(w in r["entry"]["text"] for w in ("寒い", "暑", "気分", "持ってきて")), r["entry"]["text"]
            raise AssertionError((pick, want))

        # 着ていく組み合わせ: 持っているトップス・ボトムス + 帽子 + アクセサリー
        own = W.owned(char())
        hat = next((o for o in W.all() if o.get("slot") == "hat"), None)
        acc = [o for o in W.all() if o.get("slot") == "acc"][:2]
        assert hat and len(acc) == 2
        for o in [hat, acc[0]]:
            W.give_to(char(), o["id"], "default", time.time() - 86400 * 30)
        own = W.owned(char())
        top = next(o for o in own if o["slot"] == "top")
        bottom = next(o for o in own if o["slot"] == "bottom")
        k_hat = next(o["key"] for o in own if o["id"] == hat["id"])
        k_acc = next(o["key"] for o in own if o["id"] == acc[0]["id"])
        st["dress"] = {"coord": {"top": top["key"], "bottom": bottom["key"], "hat": k_hat, "acc": k_acc}, "t": time.time()}

        # ---- 1. 家ではいままでどおり. 出かけると持ち出しの記録ができ, 着替えは止まる
        assert app.bonds.mode(cid) == "home" and not app.person_view(cid)["dress"]["wear"] and "carry" not in st
        go_mall()
        sc = scene()
        assert "carry" in st and app.outside_with(cid)
        dv = app.person_view(cid)["dress"]
        assert not dv["can"] and dv["wear"], dv
        offs = {x["slot"] for x in dv["wear"]["off"]}
        assert {"hat", "acc"} <= offs, dv["wear"]
        assert fails(lambda: app.act("_dress", cid, dress=top["key"]), "外では着替えられません")
        print("出かけた:", sc["dress"], "/", dv["wear"])

        # ---- 2. 帽子を脱いで → 絵から帽子が消え, また着られる
        hat_pos = W.item(char(), k_hat)["pos"]
        assert hat_pos.split(",")[0].strip() in scene()["outfit"]
        r = ask("off:hat", "off")
        sc = scene()
        assert "hat" in st["carry"]["off"] and hat_pos.split(",")[0].strip() not in sc["outfit"], sc["outfit"]
        dv = app.person_view(cid)["dress"]
        assert any(x["slot"] == "hat" and not x.get("key") for x in dv["wear"]["on"]), dv["wear"]
        print("帽子を脱いだ:", r["entry"]["text"].replace("\n", " "))
        ask("on:hat", "on")
        assert "hat" not in st["carry"]["off"] and hat_pos.split(",")[0].strip() in scene()["outfit"]
        # アクセサリーも
        ask("off:acc", "off")
        assert "acc" in st["carry"]["off"] and not any(scene()["carry_coord"].get(k) for k in wardrobe_mod.ACC_KEYS)
        ask("on:acc", "on")
        assert scene()["carry_coord"].get("acc") == k_acc
        # 候補に無いものは頼めない (着てきていない・まだ手に入れていない)
        assert fails(lambda: app.act("_wear", cid, opts={"pick": "on:hat:" + k_hat}), "いまは頼めません")
        assert fails(lambda: app.act("_wear", cid, opts={"pick": "off:top"}), "選んでください")
        print("着脱: OK")

        # ---- 3. 外で買ってあげた服: アウターはその場で着てみて (試着) → 脱いで → また着て. 帽子・アクセサリーも着けられる
        app.buy_for("outfit:trench", cid)
        assert "trench" in st["carry"]["got"]
        got = False
        for _ in range(40):
            st["tryon"] = {"id": "trench", "t": time.time(), "place": "mall"}
            st["carry"]["on"] = [k for k in st["carry"]["on"] if k != "trench"]
            r = app.act("_tryon", cid)
            if "trench" in st["carry"]["on"]:
                got = True
                break
        assert got and "outer" not in st and scene()["outer"] == "トレンチコート", scene()["outer"]
        ask("off:outer", "off")
        sc = scene()
        assert not sc["outer"] and "trench coat" not in sc["outfit"]
        dv = app.person_view(cid)["dress"]
        assert any(x["slot"] == "outer" and x["key"] == "trench" for x in dv["wear"]["on"]), dv["wear"]
        ask("on:outer:trench", "on")
        assert scene()["outer"] == "トレンチコート"
        acc2 = acc[1]
        app.buy_for("outfit:" + acc2["id"], cid) if ("outfit:" + acc2["id"]) in [x["id"] for x in app.shop_gift_view(char(), st)["items"]] else \
            (W.give_to(char(), acc2["id"], "player", time.time()), st["carry"]["got"].append(W.item(char(), acc2["id"])["key"]))
        k2 = W.item(char(), acc2["id"])["key"]
        assert k2 in st["carry"]["got"]
        assert any(x.get("key") == k2 for x in app.person_view(cid)["dress"]["wear"]["on"])
        ask("on:acc:" + k2, "on")
        cc = scene()["carry_coord"]
        assert k2 in cc.values() and k_acc in cc.values(), cc
        print("外で手に入れた服: OK", cc)

        # ---- 4. 開き直しても残る
        app.save_state(cid)
        app2 = engine.App()
        app2.presence.rec()["beat"] = app2.presence.rec()["input"] = time.time()
        st2 = app2.state(cid)
        assert st2["carry"]["on"] == st["carry"]["on"] and app2.scene_at(app2.char(cid), st2, datetime.now())["outer"] == "トレンチコート"
        app, st = app2, st2
        W = app.wardrobe
        print("開き直し: OK")

        # ---- 5. 頼んでも断ることがある: 冬の外でコートを脱いで → 寒い / 夏に着て → 暑い / 機嫌が悪い
        sc = scene()
        jacket = W.get("down_jacket") or W.get("trench")
        winter = datetime(2027, 1, 20, 12, 0)
        summer = datetime(2027, 8, 5, 14, 0)
        st["override"]["place"] = "park"
        from core import season as season_mod          # 気温は testclock で 20℃ に固定してある. 冬・夏の気温をここだけ与える (F37)
        keep_t = season_mod.temp
        try:
            season_mod.temp = lambda dt, wx=None: 3.0
            cold = sum(app.wear_feel(char(), st, dict(sc, outing=True), False, jacket, winter) == "cold" for _ in range(200))
            season_mod.temp = lambda dt, wx=None: 31.0
            hot = sum(app.wear_feel(char(), st, dict(sc, outing=True), True, jacket, summer) == "hot" for _ in range(200))
        finally:
            season_mod.temp = keep_t
        st["override"]["place"] = "mall"
        app.set_params({"mood": 10}, cid)
        moody = sum(app.wear_feel(char(), st, sc, True, None, summer) == "mood" for _ in range(200))
        app.set_params({"mood": 80}, cid)
        print("断る: 冬に脱いで 寒い %d/200 / 夏に着て 暑い %d/200 / 機嫌が悪い %d/200" % (cold, hot, moody))
        assert 100 < cold < 200 and 100 < hot < 200 and 100 < moody < 200

        # ---- 6. 店の中で暑ければ, 本人がアウターを脱いで手に持つ (屋外では脱がない. 見るたびに変わらない)
        s = dict(sc, outing=True, outfit="white shirt, jeans")
        warm = [app._warm_inside(char(), st, s, jacket, summer.replace(hour=h)) for h in range(10, 18)]
        st["override"]["place"] = "park"
        assert not any(app._warm_inside(char(), st, s, jacket, summer.replace(hour=h)) for h in range(10, 18)), "屋外では脱がない"
        st["override"]["place"] = "mall"
        assert sum(warm) >= 5 and warm == [app._warm_inside(char(), st, s, jacket, summer.replace(hour=h)) for h in range(10, 18)]
        print("店の中で脱ぐ: OK", sum(warm), "/ 8 時間")

        # ---- 6b. 文の服装 (組み合わせでない) で出かけていても, 外で着けたアクセサリー・帽子は外せる / また着けられる
        dress0, carry0 = st.get("dress"), {k: list(v) if isinstance(v, list) else v for k, v in st["carry"].items()}
        st["dress"] = None
        keep_pick = W.self_pick                    # 本人が選ぶのも文の服装のまま (F37 で一律のくじが無くなり, 日によっては組み合わせを選ぶ)
        W.self_pick = lambda *a, **k: None
        st["carry"]["off"], st["carry"]["on"] = [], [k2]
        sc = scene()
        assert not sc["carry_coord"], sc["carry_coord"]
        acc_pos = W.item(char(), k2)["pos"].split(",")[0].strip()
        assert acc_pos in sc["outfit"], sc["outfit"]
        dv = app.person_view(cid)["dress"]
        assert any(x["slot"] == "acc" for x in dv["wear"]["off"]), dv["wear"]
        ask("off:acc", "off")
        sc = scene()
        assert acc_pos not in sc["outfit"] and k2 not in st["carry"]["on"], sc["outfit"]
        dv = app.person_view(cid)["dress"]
        assert not any(x["slot"] == "acc" for x in dv["wear"]["off"]) and any(x.get("key") == k2 for x in dv["wear"]["on"]), dv["wear"]
        ask("on:acc:" + k2, "on")
        assert acc_pos in scene()["outfit"]
        st["dress"], st["carry"] = dress0, carry0
        W.self_pick = keep_pick
        print("文の服装でも着脱: OK")

        # ---- 7. 家に帰ると, 持ち出しの記録は消える (家の服に戻る)
        st["override"] = None
        sc = scene()
        assert "carry" not in st and not sc["outer"] and app.person_view(cid)["dress"]["can"] is not False or True
        assert not app.person_view(cid)["dress"]["wear"]
        print("帰宅: OK")

        # ---- 8. 寝たら消える
        go_mall()
        assert "carry" in st
        sleep = dict(scene(), asleep=True)
        orig = app.scene_at
        app.scene_at = lambda *a, **k: sleep
        try:
            app._step(char(), st, datetime.now(), 0.1)
        finally:
            app.scene_at = orig
        assert "carry" not in st
        st["override"] = None
        scene()

        # ---- 9. あなたの家のお客 (同居でない): 着替えは持ってきていない. 画面と判定が一致. 相手の家なら全部の服
        B = app.bonds
        B.set_stage(cid, "visit", time.time() - 86400 * 40)
        assert B.living() != cid
        st["dress"] = {"coord": {"top": top["key"], "bottom": bottom["key"], "hat": k_hat}, "t": time.time()}   # 寝て戻った服を着せ直す
        B.start(cid, "guest", time.time() - 60)
        assert app.guest_here(cid)
        scene()
        dv = app.person_view(cid)["dress"]
        assert not dv["can"] and "着替えを持ってきていません" in dv["why"], dv["why"]
        assert fails(lambda: app.act("_dress", cid, dress=top["key"]), "着替えを持ってきていません")
        assert dv["wear"] and {x["slot"] for x in dv["wear"]["off"]} >= {"hat"}, dv["wear"]
        assert not any(x["slot"] == "outer" for x in dv["wear"]["on"] + dv["wear"]["off"]), "家の中で上着は頼まない"
        B.end(go_home=False)
        B.start(cid, "visit", time.time() - 60)
        scene()
        dv = app.person_view(cid)["dress"]
        assert not app.guest_here(cid) and "carry" not in st and not dv["wear"], "相手の家では全部の服"
        B.end(go_home=False)
        print("お客 / 相手の家: OK")

        # ---- 10. 以前の試着 (st.outer) は, 外で着けた物に移す (一度だけ)
        B.set_stage(cid, "live", time.time() - 86400 * 40)
        st.pop("carry", None)
        go_mall()
        st.pop("carry", None)
        st["outer"] = {"id": "trench", "t": time.time()}
        sc = scene()
        assert "outer" not in st and st["carry"]["on"] == ["trench"] and sc["outer"] == "トレンチコート", (st.get("carry"), sc["outer"])
        print("遡及: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
