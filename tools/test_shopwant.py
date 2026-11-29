"""一緒にいる店でのやりとり (core/shopwant.py): 「何か欲しい？」と聞く / 相手から買ってくれる / 買う前に断る (一時データ, 画像生成なし).
- 画面で聞ける (shopgift がある) = 本当に聞ける. 店にいなければ聞けない
- 言うのは, その店で売っていて苦手でない品だけ. 何もいらない・機嫌が悪くていまはいい, もある (必ず言うわけではない)
- 同じ店で続けて聞くと「さっきも」(言った品は変わらない). 言った品は買ってあげるの一覧に印 (開き直しても)
- 言った品を買えば断らない (仲が浅くても). 買ったら印は消える. 言っていない品は今までどおり断られうる (買う前に)
- 相手から: 仲・機嫌・懐でくじ. 当たれば少しあとに相手のお金で買ってくれて, あなたの持ち物に入る. 店ごとに一度だけ.
  店を出ていれば渡さない. 仲が浅い・機嫌が悪い・苦しいときは 0

    python tools/test_shopwant.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, items as items_mod, shopwant as sw_mod, store, wardrobe as wardrobe_mod  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)
wardrobe_mod.Wardrobe.season = staticmethod(lambda dt: "autumn")


def fails(fn, word=None):
    try:
        fn()
    except (ValueError, KeyError) as e:
        assert word is None or word in str(e), e
        return True
    return False


def fresh(app, cid):
    st = app.state(cid)
    st["cooldowns"], st["gifts"], st["dress_asks"] = {}, [], []
    for k in ("want", "want_ask", "shop_me"):
        st.pop(k, None)
    return st


def go_mall(app, cid):
    st = fresh(app, cid)
    st["override"] = None
    app.act("shopping", cid, opts={"place": "mall"})
    assert (st.get("override") or {}).get("place") == "mall"
    return st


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
        ps = app.life.player_state()
        ps["money"] = 500000
        app.set_params({"affection": 75, "trust": 75, "mood": 70, "energy": 80}, cid)

        # ---- 1. 店にいなければ聞けない (画面に出ない = 聞けない)
        assert app.person_view(cid)["shopgift"] is None and fails(lambda: app.shopwant.ask(cid), "店にいません")
        st = go_mall(app, cid)
        sg = app.person_view(cid)["shopgift"]
        assert sg and sg["want"] is None
        print("店にいるときだけ: OK")

        # ---- 2. 言う品・言わないこと
        char = app.char(cid)
        keys, named = {}, set()
        for _ in range(150):
            st.pop("want_ask", None)
            r = app.shopwant.ask(cid)
            k = r["entry"]["shop_talk"]
            keys[k] = keys.get(k, 0) + 1
            if r["want"]:
                iid = r["want"]["id"]
                named.add(iid)
                assert iid in [x["id"] for x in app.shop_gift_view(char, st)["items"]], "その店で売っている品だけ"
                assert not app.items.feel(char, iid)["disliked"], "苦手な品は言わない"
                assert st["want"]["id"] == iid and app.person_view(cid)["shopgift"]["want"] == iid
                assert r["want"]["name"] in r["entry"]["text"]
            else:
                assert "want" not in st
        assert keys.get("want_item") and keys.get("want_none"), keys
        print("言う・言わない: OK", keys, "/ 言った品", len(named), "種")
        app.set_params({"mood": 20}, cid)
        st.pop("want_ask", None)
        assert app.shopwant.ask(cid)["entry"]["shop_talk"] == "want_mood"
        app.set_params({"mood": 70}, cid)

        # ---- 3. 続けて聞く: さっきも (言った品は変わらない)
        for _ in range(50):
            st.pop("want_ask", None)
            r = app.shopwant.ask(cid)
            if r["want"]:
                break
        w = r["want"]["id"]
        r2 = app.shopwant.ask(cid)
        assert r2["entry"]["shop_talk"] == "want_again_item" and r2["want"]["id"] == w and st["want"]["id"] == w, r2
        # 開き直しても印は残る
        app.save_state(cid)
        app = engine.App()
        P = app.presence
        P.rec()["beat"] = P.rec()["input"] = time.time()
        st, ps = app.state(cid), app.life.player_state()
        assert app.person_view(cid)["shopgift"]["want"] == w
        print("続けて聞く・開き直し: OK |", r2["entry"]["text"].replace("\n", " "))

        # ---- 4. 言った品は断らない (仲が浅くても, 大胆な服でも). 買えば印は消える
        app.set_params({"affection": 20, "trust": 20, "mood": 50}, cid)
        declined = 0
        for i in range(25):
            for k in ("want", "want_ask"):
                st.pop(k, None)
            st["cooldowns"], st["gifts"] = {}, []
            app.wardrobe.take_back(app.char(cid), "negligee") if hasattr(app.wardrobe, "take_back") else None
            iid = "outfit:negligee" if "negligee" not in app.wardrobe.owned_ids(app.char(cid)) else "plush"
            st["want"] = {"id": iid, "place": "mall", "t": time.time()}
            st["want_ask"] = {"place": "mall", "t": time.time()}
            m0 = ps["money"]
            r = app.buy_for(iid, cid)
            declined += bool(r.get("declined"))
            assert not r.get("declined") and ps["money"] < m0 and "want" not in st, r["entry"]["text"]
        print("言った品は断らない: OK |", r["entry"]["text"].replace("\n", " "))
        # 言っていない品は買う前に断られうる (払わない)
        app.set_params({"affection": 15, "trust": 15, "mood": 40}, cid)
        seen = 0
        for _ in range(40):
            fresh(app, cid)
            m0, n0 = ps["money"], app.items.count("necklace")
            r = app.buy_for("necklace", cid)
            if r.get("declined"):
                seen += 1
                assert ps["money"] == m0 and app.items.count("necklace") == n0
        assert seen, "仲が浅いのに一度も断られない"
        print("言っていない品は断られうる (買う前): OK", seen, "/ 40")

        # ---- 5. 相手から買ってくれる
        app.set_params({"affection": 85, "trust": 80, "mood": 75}, cid)
        st = fresh(app, cid)
        char = app.char(cid)
        app.life.her_money(st)["a"] = 200000
        pr = app.shopwant.chance(char, st, time.time())
        assert 0 < pr <= 0.3, pr
        app.set_params({"mood": 30}, cid)
        assert app.shopwant.chance(char, st, time.time()) == 0, "機嫌が悪ければ買わない"
        app.set_params({"mood": 75}, cid)
        hm = app.life.her_money(st)
        a0 = hm["a"]
        hm["a"] = 0
        assert app.shopwant.chance(char, st, time.time()) == 0, "苦しいときは買わない"
        hm["a"] = max(a0, 200000)
        # くじは店ごとに一度: 同じ店では引き直さない
        app.shopwant.tick(char, st, time.time())
        sm = dict(st["shop_me"])
        assert sm["place"] == "mall"
        assert not app.shopwant.tick(char, st, time.time() + 1) or st["shop_me"]["t"] == sm["t"]
        # 当たり: 期限が来たら買って渡してくれる
        inv0, hm0 = app.items.visible(), hm["a"]      # 外でもらった物は袋に入る (A59)
        st["shop_me"] = {"place": "mall", "t": time.time(), "due": time.time() - 1}
        app.tick(cid)
        e = app.log(cid)[-1]
        assert e.get("shop_talk") in ("give", "give_return"), e
        got = [i for i, n in app.items.visible().items() if n > inv0.get(i, 0)]
        assert len(got) == 1 and hm["a"] == hm0 - next(x["price"] for x in app.shop_gift_view(char, st)["items"] if x["id"] == got[0]), got
        it = items_mod.CATALOG[got[0]]
        assert it["giftable"] and it["kind"] != "outfit" and not set(it["tags"]) & set(sw_mod.NO_FOR_YOU)
        assert any(f["what"] == "present" for f in st.get("favors") or []), "お礼の心当たりになる"
        assert st["shop_me"]["due"] is None
        n = len(app.log(cid))
        app.tick(cid)
        assert len(app.log(cid)) == n, "二度は渡さない"
        print("相手から買ってくれる: OK |", e["text"].replace("\n", " "))
        # 店を出ていたら渡さない
        st["shop_me"] = {"place": "mall", "t": time.time(), "due": time.time() - 1}
        st["override"] = None
        n = len(app.log(cid))
        app.tick(cid)
        assert len(app.log(cid)) == n and st["shop_me"]["due"] is not None, "店にいないのに渡した"
        # 仲が浅いと 0
        app.set_params({"affection": 30}, cid)
        app.bonds.set_stage(cid, "contact", time.time())
        assert app.shopwant.chance(char, st, time.time()) == 0
        print("店を出た・仲が浅い: OK")

        # ---- 6. 性格ごとの確率の目安 (深い仲・機嫌ふつう)
        rows = []
        for pid in sorted(app.personas):
            ch = dict(char, persona_id=pid)
            s2 = {"params": {"affection": 80, "trust": 70, "mood": 60}, "gifts": []}
            app.bonds.set_stage(cid, "live", time.time())
            rows.append("%s %.2f" % (pid, app.shopwant.chance(ch, s2, time.time())))
        print("店ごとに買ってくれる確率 (好感度 80):", ", ".join(rows))
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
