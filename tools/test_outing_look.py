"""一緒のお出かけで, 着いたときの記録が画面に出ること (last_auto) と, 「様子を見る」の文がいまの場面に合うこと.
- 移動中は移動の区間 (歩き・電車・車 など) の文, 着いたらそこですること (食べる・お茶・買い物 など) の文.
  以前は出かけている間ずっと「隣を歩きながら」で, 定食屋で食べている間も歩いていた
- 着いたときの反応の記録に last_auto が付く (付いていないと, 画面は出たときの「向かった」のまま, 絵だけが変わっていた)
- 条件 trip / spot が, 出かけていないときは none (一時データ).

    python tools/test_outing_look.py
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
from core import engine, geo as G, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)
G.INSTANT = False


def main():
    random.seed(3)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("様子")
        cid = app.settings["active_character"]
        char = app.chars[cid]
        app.bonds.set_stage(cid, "live")
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=False)
        st = app.state(cid)
        look = app.action("look")
        texts = {r.get("when"): r["text"] for r in look["reactions"]}

        def ctx_now():
            return app.context(char, st, datetime.now())

        def looks(n=40):
            """いまの場面で「様子を見る」に出うる文 (くじを n 回)."""
            c = ctx_now()
            return {app.pick_reaction(look, c)["text"] for _ in range(n)}

        # ---- 出かけていない: trip / spot は none, 出かけている間の文は出ない
        c = ctx_now()
        assert c["trip"] == "none" and c["spot"] == "none", (c["trip"], c["spot"])
        assert not any("歩きながら" in t for t in looks()), looks()

        checked = 0
        for aid, pl, spot, word in (("eat_out", "family", "eat", "料理"), ("cafe", "cafe", "tea", "カップ"),
                                    ("shopping", "mall", "shop", "商品"), ("aquarium", "aquarium", "see", "見入って")):
            st["override"], st["cooldowns"] = None, {}
            app.life.player_state()["money"] = 100000
            app.set_params({"affection": 80, "mood": 75, "energy": 80, "trust": 70, "satiety": 40}, cid)
            app.act(aid, cid, opts={"place": pl})
            ov = st["override"]
            assert ov and ov.get("arrive"), "%s: 一緒に向かう形になっていない" % aid
            trips = [tr for tr in ov.get("trips") or [] if tr["dir"] == "go"]
            assert trips, aid
            # 移動中: 区間の文 (場所の文ではない)
            c = ctx_now()
            assert c["trip"] != "none" and c["spot"] == "none", (aid, c["trip"], c["spot"])
            got = looks()
            assert all(word not in t for t in got), (aid, got)
            assert any(t in texts.values() for t in got), (aid, got)
            # 着いたことに (行きの移動を過去へ) して, tick で着いたときの記録を作る
            for tr in trips:
                d = tr["arr"] - time.time() + 1
                tr["t0"] -= d
                tr["arr"] -= d
                for lg in tr.get("legs") or []:
                    lg["t0"] -= d
                    lg["t1"] -= d
            ov["arr"] = time.time() - 1
            before = (st.get("last_auto") or {}).get("id")
            app.tick(cid)
            assert "arrive" not in st["override"], "%s: 着いた処理が走っていない" % aid
            la = st.get("last_auto") or {}
            assert la.get("id") and la["id"] != before, "%s: 着いた記録に last_auto が付いていない" % aid
            e = next((x for x in app.log(cid) if x["id"] == la["id"]), None)
            assert e and e.get("arrived"), "%s: last_auto が着いた記録を指していない" % aid
            v = app.state_view(cid)
            assert (v.get("auto") or {}).get("id") == la["id"], "%s: 画面に新しい出来事として届かない" % aid
            # 着いた先: そこですることの文
            c = ctx_now()
            assert c["trip"] == "none" and c["spot"] == spot, (aid, c["trip"], c["spot"])
            got = looks()
            assert got and all(word in t for t in got if "歩きながら" not in t) and not any("歩きながら" in t for t in got), (aid, got)
            # 出先の「料理の話をする」は食べる所で, 料理が来てからだけ押せる (押せる = 本当にできる. 着いたときはまだ席を待つ・注文の段:
            # F45. 段ごとは tools/test_dine_talk.py. 家などで一緒に食べる食事は tools/test_meal_talk.py)
            av = app.available(char, st, datetime.now())
            assert not av.get("food_talk", {}).get("ok"), (aid, av.get("food_talk"))
            if spot == "eat":
                app.presence.rec()["dine"] = {"with": cid, "stage": "eat", "next": time.time() + 1800}     # 料理が来て食べている段
                av = app.available(char, st, datetime.now())
                assert av.get("food_talk", {}).get("ok"), (aid, av.get("food_talk"))
                ft = app.action("food_talk")
                fts = {r["text"] for r in ft["reactions"]}
                pf = os.path.join(store.DEFAULTS, "personas", "%s.json" % char.get("persona_id", ""))
                plines = (store.load(pf, {}) or {}).get("lines") or {}      # 性格別のセリフ (誠実・丁寧などは置き換わる)
                fts |= {x for k, v in plines.items() if k.startswith("food_talk.") for x in v}
                seen = set()
                for i in range(30):          # 乗り方は話したいと同じ判定 (弾む / ふつう / 乗らない がばらける)
                    st["cooldowns"], st["hima"] = {}, {}
                    app.set_params({"mood": 30 + (i % 3) * 30}, cid)
                    r = app.act("food_talk", cid)
                    t = r["entry"]["text"].split("\n")[0]
                    assert any(t.startswith(x.split("{")[0][:6]) for x in fts), t
                    seen.add(t)
                    assert (st.get("hima") or {}).get("n") == 1, "話の乗り方を判定していない"
                refuse = set(plines.get("food_talk.mood_lt_35") or [])
                assert any("話す気分じゃ" in t or any(t.startswith(x.split("{")[0][:6]) for x in refuse) for t in seen), seen  # 機嫌が悪いと断る
                assert len(seen) >= 3, seen
                print("料理の話:", " / ".join(sorted(seen))[:300])
                app.presence.rec().pop("dine", None)
            checked += 1
        assert checked == 4
        # 出かけていない (家) で, 一緒に食べてもいなければ押せない
        st["override"] = None
        assert not app.available(char, st, datetime.now()).get("food_talk", {}).get("ok")
        print("OK: 着いた記録が画面に届く・様子を見るの文が移動中 / 着いた先で変わる (4 か所)・料理の話は食べる所でだけ")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
