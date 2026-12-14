"""食べながら「料理の話をする」を, 外食だけでなく一緒に食べる食事どれでも (12/14 ユーザー「自分で作った料理, あるいは作ってもらった
料理を二人で食べる際に, 外食のように料理の話できないの変」).

一緒に食べているかは, 場所によらない 1 つの食事中の記録 (core/body.py の meal_begin) に with (相手の id)・how (食べ方)・
lv (味の出来. good / ok / bad) を持たせ, 条件の値 meal (out / mine / hers / stock / none)・meal_lv で引く (engine.meal_with).

確かめること:
1. 家で食べていない / あなた一人で食べている (相手がそばにいても, 買ってきたもの) ときは押せない.
2. あなたが作ってあげた (献立つき): 出来上がりから食事中 (with = 相手・how = cook・lv あり) → meal=mine で押せる.
   出る反応は「あなたが作った」の分か, 食事どれでもの分 (お腹いっぱい・黙々・機嫌が悪い) だけ. 外食の分 (ひと口もらう・
   家でも真似できそう) は出ない. 味が bad のときに「おいしい」と褒める分は出ない.
3. 作ってもらった (相手の料理): meal=hers. 作った側の言い方 (味どうですか) だけ.
4. 作り置きを二人ぶん温めて出した: meal=stock.
5. 食べ終えたら押せない.  6. 閉じて開き直しても食事中の記録 (with) は残り, 押せる.
7. 画面で押せる = 本当にできる (押せないときは act が断る).
8. 外食の反応は, 性格別のセリフのキーが変わっていない (key を明示した).

重さ: App を 2 回作るだけ. 20 秒ほどの見込み.

    python tools/test_meal_talk.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import body as body_mod, engine, keys as keys_mod, store  # noqa: E402
from core.items import KITCHEN  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)

OUT_ONLY = ("ひと口", "真似", "{call}のはどう")


def main():
    random.seed(1214)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.items.ps()["items"].update({k: 1 for k in KITCHEN})
        app.save_settings({"auto_generate": False})
        B, I, S, P, K = app.body, app.items, app.solo, app.presence, app.cookby
        app.life.player_state()["money"] = 100000
        cid = "hina"
        char, st = app.chars[cid], app.state(cid)
        st["override"] = {"activity": "relax", "label": "くつろぎ", "location": "リビング", "until": 9e12}
        app.set_params({"mood": 70, "sleepiness": 0, "energy": 80, "satiety": 30, "affection": 70, "trust": 60})

        ft = app.action("food_talk")
        whens = {r["text"]: r.get("when", "") for r in ft["reactions"]}
        picked = []
        orig = app.pick_reaction

        def spy(act, ctx, invited=False):
            r = orig(act, ctx, invited)
            if act.get("id") == "food_talk":
                picked.append((r.get("when", ""), ctx.get("meal"), ctx.get("meal_lv")))
            return r
        app.pick_reaction = spy

        def fill(did, n=1):
            for slot in next(d for d in body_mod.DISHES if d[0] == did)[2]:
                I.add(slot[0] if isinstance(slot, tuple) else slot, n)

        def can():
            return bool((app.available(char, st, datetime.now()).get("food_talk") or {}).get("ok"))

        def act_ok():
            st["cooldowns"] = {}
            try:
                app.act("food_talk", cid)
                return True
            except ValueError:
                return False

        def end_meal():
            m = B.eating()
            if m:
                B.meal_tick(m["until"] + 1)
            if P.rec().get("mode") != "none":
                P.back()

        def talk(kind, n=40):
            """何度も話して, 出た反応の条件を集める. 押せる = できる も見る."""
            assert can(), ("押せない", kind, B.eating())
            del picked[:]
            for i in range(n):
                st["hima"] = {}
                app.set_params({"mood": 40 + (i % 3) * 25}, cid)
                assert act_ok(), kind
            for w, meal, lv in picked:
                assert meal == kind, (kind, meal)
                assert "meal=out" not in w.replace(" ", ""), ("外食の反応が出た", kind, w)
                if "meal=" in w:
                    assert ("meal=%s" % kind) in w.replace(" ", ""), ("ほかの食事の反応", kind, w)
                if lv == "bad":
                    assert "meal_lv!=bad" not in w.replace(" ", ""), ("まずいのに褒めた", w)
            got = {w for w, _, _ in picked}
            assert any(("meal=%s" % kind) in w.replace(" ", "") for w in got), ("その食事の反応が一度も出ない", kind, got)
            return got

        # ---- 1. 食べていない / 一人で食べている
        assert not can() and not act_ok(), "食べていないのに押せた"
        I.add("bento", 1)
        B.eat_item("bento")
        m = B.eating()
        assert m and not m.get("with") and m.get("how") == "item", m
        assert not can() and not act_ok(), "一人で食べているのに押せた"
        end_meal()
        print("1. 食べていない / 一人で食べている: 押せない")

        # ---- 2. 作ってあげた
        fill("oyakodon", 2)
        app.act("cook", cid, opts={"dish": "oyakodon"})
        sl = S.cooking()
        assert not can(), "作っている途中 (まだ食べていない) に押せた"
        S.cook_tick(sl["t"] + sl["need"] * 60 + 5)
        m = B.eating()
        assert m and m.get("with") == cid and m.get("how") == "cook" and m.get("lv") in ("good", "ok", "bad"), m
        got = talk("mine")
        print("2. 作ってあげた (味 %s): 出た反応 %d 種" % (m["lv"], len(got)))
        # 味がまずかったとき
        m["lv"] = "bad"
        P.save()
        talk("mine")
        m["lv"] = "good"
        P.save()

        # ---- 6. 閉じて開き直しても残る
        app2 = engine.App()
        m2 = app2.body.eating()
        assert m2 and m2.get("with") == cid and m2.get("how") == "cook", m2
        assert (app2.available(app2.chars[cid], app2.state(cid), datetime.now()).get("food_talk") or {}).get("ok"), "開き直すと押せない"
        print("6. 開き直しても食事中の with が残り, 押せる")

        # ---- 5. 食べ終えたら押せない
        end_meal()
        assert not can() and not act_ok(), "食べ終えたのに押せた"
        print("5. 食べ終えたら押せない")

        # ---- 3. 作ってもらった
        for i in ("rice", "eggs", "chicken", "onion", "negi", "pork", "cabbage", "tofu", "mince", "potato", "carrot", "daikon"):
            I.add(i, 6)
        app.attach.rec(char, st)["devotion"] = 100.0
        for _ in range(30):
            st.pop("cook_by", None)
            st.pop("cook_by_no", None)
            st["cooldowns"] = {}
            if not app.act("ask_cook", cid).get("refused"):
                break
        cb = st["cook_by"]
        assert not can(), "作ってもらっている途中に押せた"
        K.tick(char, st, float(cb["until"]) + 1)
        m = B.eating()
        assert m and m.get("with") == cid and m.get("how") == "made" and m.get("lv") in ("good", "ok", "bad"), m
        st["override"] = {"activity": "relax", "label": "くつろぎ", "location": "リビング", "until": 9e12}
        got = talk("hers")
        print("3. 作ってもらった (味 %s): 出た反応 %d 種" % (m["lv"], len(got)))
        end_meal()

        # ---- 4. 作り置きを二人で
        B.stock_add("oyakodon", time.time(), 0.9, False, [[], [], []])
        sid = B.rec()["stock"][-1]["sid"]
        st["cooldowns"] = {}
        app.act("cook", cid, opts={"stock": sid})
        m = B.eating()
        assert m and m.get("with") == cid and m.get("how") == "stock", m
        got = talk("stock")
        print("4. 作り置き (味 %s): 出た反応 %d 種" % (m.get("lv"), len(got)))
        end_meal()

        # ---- 9. あなたの家に招いている (guest. 実機で気づいた場面): 作ってあげて二人で食べると押せる
        app.bonds.end(go_home=False)
        P.rec()["mode"] = "none"
        P.rec()["pos"] = "home:me"
        P.save()
        st["override"], st["cooldowns"] = None, {}
        app.bonds.start(cid, "guest")
        st["override"] = app._guest_override("invite_home", time.time())
        assert app.bonds.mode(cid) == "guest"
        fill("napolitan", 2)
        app.act("cook", cid, opts={"dish": "napolitan"})
        sl = S.cooking()
        S.cook_tick(sl["t"] + sl["need"] * 60 + 5)
        got = talk("mine", n=12)
        print("9. 家に招いて作ってあげた: 押せる (出た反応 %d 種)" % len(got))
        end_meal()

        # ---- 8. 外食の反応のキーは元のまま
        ks = keys_mod.line_keys(ft["reactions"])
        for k in ("hima_ok", "hima_hit", "hima_ne_flat__roll_lt_30", "mood_lt_35"):
            assert k in ks, (k, ks)
        out = [r for r in ft["reactions"] if "meal=out" in r.get("when", "").replace(" ", "")]
        assert len(out) == 3 and all(any(w in r["text"] for w in OUT_ONLY) for r in out), out
        for pid in app.personas:
            lines = (app.personas[pid] or {}).get("lines") or {}
            fk = [k for k in lines if k.startswith("food_talk.")]
            assert all(k.split(".", 1)[1] in ks for k in fk), ("性格のセリフのキーが反応に無い", pid, fk)
        print("8. 外食の反応・性格別のセリフのキーは元のまま")
        print("OK: 料理の話は一緒に食べる食事どれでも (外食 / 作ってあげた / 作ってもらった / 作り置き)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
