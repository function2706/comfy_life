"""お酒 段1 (S86 = A80 段1. core/alcohol.py・items・places・dine・body・engine・games・intimacy).

居酒屋・バーの開店時刻と min_age で入れない / 頼めない (未成年はソフトドリンク・飲めない人はノンアル) /
レストランは 2 杯まで (3 杯は断られ、居酒屋は 3 杯頼める) / 酒癖の振れ幅が判定に入る (段階 1 では入らない) /
二日酔いのひと言はその日に初めて会ったときに 1 回だけ / 好きな種類のときだけ機嫌が上がる /
慎重さの項は誘い・手伝い・罰ゲームで酔うほど小さくなる (素面では変わらない) /
飲んだ量と段階が合う・時間で抜ける・二重に引かない / 止める線で止まる / 二日酔いが翌朝に出て一度だけ /
体質と好みは一度だけ決まる (遡及) / 判断の低下 (聞き違いの見込み・慎重さ・ゲームの err・nm_strength) /
泥酔では NSFW が出ず、ほろ酔いは雰囲気の足し / あなたが酔ったときの倍率と画面効果の設定.
効くべき所と効いてはいけない所の両側. 一時データで. 見込み 30 秒ほど.

    python tools/test_alcohol.py
"""
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import alcohol as alc, engine, games, items as items_mod, places, store  # noqa: E402

DAY = 86400


def main():
    tmp = tempfile.mkdtemp()
    try:
        store.DATA = tmp
        app = engine.App()
        cid = app.settings["active_character"]
        char, st = app.chars[cid], app.state(cid)
        char["age"] = 28
        now = time.time()

        # 店: 開店時刻と min_age
        assert places.min_age("bar") == 20 and places.min_age("jansou") == 18
        assert not places.age_ok("bar", 19) and places.age_ok("bar", 20)
        assert places.age_ok("izakaya", 19), "居酒屋は未成年でも入れる (飲めないだけ)"
        assert "izakaya" in alc.DRINK_PLACES and "restaurant" in alc.DRINK_PLACES

        # 体質と好みは一度だけ (遡及・二重に決めない)
        p1 = alc.profile(app, char, st)
        assert alc.profile(app, char, st) is p1 or alc.profile(app, char, st) == p1
        assert p1["tol"] in alc.TOL and p1["stop"] in alc.STOP_LINE

        # 飲んだ量と段階・時間で抜ける・二重に引かない
        st["sake"] = {"tol": "normal", "like": "like", "habit": "same", "fav": "beer", "stop": 90}
        st.pop("drink", None)
        alc.add_her(app, char, st, 14, now)                      # ビール1杯
        assert alc.her_stage(app, char, st, now) == 1, alc.her_effective(app, char, st, now)
        alc.add_her(app, char, st, 14, now)
        assert alc.her_stage(app, char, st, now) == 1            # 28g < 30
        alc.add_her(app, char, st, 14, now)
        assert alc.her_stage(app, char, st, now) == 2            # 42g
        later = now + 3 * 3600                                    # 7g/時 × 3時間 = 21g 抜ける
        assert abs(alc._decay(st["drink"], "normal", later) - 21) < 0.01
        assert alc._decay(st["drink"], "normal", later) == alc._decay(st["drink"], "normal", later), "読むだけでは二重に引かない"
        alc.add_her(app, char, st, 14, later)                     # 抜けた分を引いてから足す
        assert abs(alc._decay(st["drink"], "normal", later) - 35) < 0.01

        # 止める線で止まる・飲めない人は飲まない・未成年はソフトドリンク
        st["sake"] = {"tol": "normal", "like": "like", "habit": "same", "fav": "beer", "stop": 30}
        st["drink"] = {"g": 32, "t": now, "peak": 32, "peak_day": __import__("datetime").datetime.fromtimestamp(now).strftime("%Y-%m-%d")}
        assert alc.her_shop_drink(app, char, st, "izakaya", now)[0] == "nonalcohol"
        st["sake"]["like"] = "no"
        assert alc.her_shop_drink(app, char, st, "izakaya", now)[0] == "nonalcohol"
        assert alc.her_cups(app, char, st, now) == 0
        char["age"] = 17
        assert alc.her_shop_drink(app, char, st, "izakaya", now)[0] == "softdrink"
        assert alc.her_cups(app, char, st, now) == 0
        char["age"] = 28

        # 二日酔い: 翌朝に出て一度だけ・軽ければ出ない
        st["sake"] = {"tol": "normal", "like": "like", "habit": "same", "fav": "beer", "stop": 90}
        st["drink"] = {"g": 0, "t": now - DAY, "peak": 70, "peak_day": __import__("datetime").datetime.fromtimestamp(now - DAY).strftime("%Y-%m-%d")}
        health0 = st["params"].get("health", 100)
        alc.daily(app, char, st, now)
        assert st["params"]["health"] < health0
        health1 = st["params"]["health"]
        alc.daily(app, char, st, now)
        assert st["params"]["health"] == health1, "二日酔いは一度だけ"
        assert alc.hangover_amount(20) == 0 and alc.hangover_amount(70) > 0

        # 判断の低下: 段階で比例して効く・素面では効かない
        assert alc.mishear_p(0) == 0 and alc.mishear_p(2) == 0.1 and alc.mishear_p(4) == 0.5
        assert alc.caution_mult(0) == 1.0 and alc.caution_mult(4) < alc.caution_mult(2) < 1.0
        assert alc.length_mult(0) == 1.0 and alc.length_mult(3) > 1.0
        assert alc.prompt_tags(0) == "" and "flushed" in alc.prompt_tags(1) and "unsteady" in alc.prompt_tags(3)

        # ゲーム: err が段階で上がる・nm_strength が下がる (素面では変わらない)
        st["drink"] = {"g": 0, "t": now, "peak": 0, "peak_day": __import__("datetime").datetime.fromtimestamp(now).strftime("%Y-%m-%d")}
        sober_skill = app.games._skill({}, st)[1]
        sober_nm = app.games.nm_strength(char, st)
        st["drink"] = {"g": 70, "t": now, "peak": 70, "peak_day": __import__("datetime").datetime.fromtimestamp(now).strftime("%Y-%m-%d")}
        assert app.games._skill({}, st)[1] > sober_skill
        assert app.games.nm_strength(char, st) < sober_nm

        # NSFW: 泥酔では出ない・ほろ酔いは雰囲気の足し・素面では足さない
        app.save_settings({"nsfw": True})
        st["params"].update(affection=95, trust=90, mood=80, energy=80, sleepiness=10, hygiene=90, health=100, stress=20)
        app.bonds.wrec()["with"] = {"cid": cid, "mode": "guest", "t": now - 60, "until": now + 3 * 3600}
        st["drink"] = {"g": 70, "t": now, "peak": 70, "peak_day": __import__("datetime").datetime.fromtimestamp(now).strftime("%Y-%m-%d")}
        assert app.intimacy.offer_why(char, st, now), "泥酔では出さない"
        st["drink"] = {"g": 14, "t": now, "peak": 14, "peak_day": __import__("datetime").datetime.fromtimestamp(now).strftime("%Y-%m-%d")}
        import datetime as _dt
        ctx = app.context(char, st, _dt.datetime.fromtimestamp(now))
        tipsy = app.intimacy.score(char, st, ctx, now)
        st["drink"] = {"g": 0, "t": now, "peak": 0, "peak_day": __import__("datetime").datetime.fromtimestamp(now).strftime("%Y-%m-%d")}
        sober = app.intimacy.score(char, st, ctx, now)
        assert any(k == "ほろ酔い" for k, _ in tipsy["terms"]) and not any(k == "ほろ酔い" for k, _ in sober["terms"])

        # あなたが酔ったとき: 倍率・画面効果の設定
        assert alc.PLAYER_MULT[0] == 1.0 and alc.PLAYER_MULT[4] == 0.5
        assert alc.IMPULSE_MULT[0] == 1.0 and alc.IMPULSE_MULT[3] == 3.0
        alc.player_rec(app).update(g=42, t=now, peak=42, peak_day="")
        assert alc.player_stage(app, now) == 2
        assert app.body.view(now)["drunk"] == 2
        app.settings["drunk_effect"] = False
        assert app.body.view(now)["drunk_effect"] is False
        app.settings["drunk_effect"] = True
        assert app.body.view(now)["drunk_effect"] is True

        # 品: 値段・回分・売り場・贈り物印
        for iid in ("beer", "chuhai", "highball", "sake_bottle", "wine_bottle", "shochu_bottle", "nonalcohol"):
            assert iid in items_mod.CATALOG, iid
        assert items_mod.SERVINGS["wine_bottle"] == 4 and items_mod.SERVINGS["sake_bottle"] == 6
        assert items_mod.CATALOG["wine_bottle"]["giftable"] and not items_mod.CATALOG["beer"]["giftable"]

        # レストランは 2 杯まで・居酒屋は 3 杯頼める (効くべき所と効いてはいけない所)
        app.life.player_state()["money"] = 50000
        for place, ids, ok in (("restaurant", ["beer", "beer", "beer"], False),
                               ("restaurant", ["beer", "wine_glass"], True),
                               ("izakaya", ["beer", "beer", "beer"], True)):
            menu = app.dine._menu(place, now)
            app.presence.rec()["dine"] = {"place": place, "with": None, "stage": "order", "t": now,
                                          "next": now + 600, "me": None, "her": None}
            try:
                app.dine.order(menu[0]["id"], now, drink=ids)
                assert ok, (place, ids)
                assert len(app.dine.rec()["me_drinks"]) == len(ids)
            except ValueError:
                assert not ok, (place, ids)
            app.presence.rec().pop("dine", None)

        # 酒癖の振れ幅: 段階 2 以上で判定に入り、段階 1・変わらない酒癖では入らない
        assert alc.habit_effects("cheerful", 1) == {} and alc.habit_effects("same", 4) == {}
        assert alc.habit_effects("cheerful", 4)["mood"] > alc.habit_effects("cheerful", 2)["mood"] > 0
        assert alc.habit_effects("tangle", 2)["affection"] < 0, "絡む酒癖で必ず仲が深まる形にしない"
        st["sake"] = {"tol": "normal", "like": "like", "habit": "cry", "fav": "beer", "stop": 90}
        st["params"].update(mood=50, stress=50)
        st["drink"] = {"g": 42, "t": now, "peak": 42, "peak_day": ""}
        alc.apply_habit(app, char, st, now)
        assert st["params"]["mood"] < 50 and st["params"]["stress"] > 50
        st["params"].update(mood=50, stress=50)
        st["drink"] = {"g": 14, "t": now, "peak": 14, "peak_day": ""}
        alc.apply_habit(app, char, st, now)
        assert st["params"]["mood"] == 50 and st["params"]["stress"] == 50, "ほろ酔いでは酒癖は出ない"

        # 二日酔いのひと言: その日に初めて一緒にいるときに 1 回だけ (離れている間は出ない)
        import datetime as _d2
        st["hangover"] = {"day": _d2.datetime.fromtimestamp(now).strftime("%Y-%m-%d"), "shown": False}
        st["hangover"] = {"day": "2000-01-01", "shown": False}
        assert alc.maybe_hangover_line(app, char, st, now) is None, "二日酔いでない日には出ない"
        st["hangover"] = {"day": _d2.datetime.fromtimestamp(now).strftime("%Y-%m-%d"), "shown": False}
        app.bonds.wrec()["with"] = {"cid": cid, "mode": "guest", "t": now - 60, "until": now + 3600}
        e = alc.maybe_hangover_line(app, char, st, now)
        assert e and "二日酔い" in e["action_name"]
        assert alc.maybe_hangover_line(app, char, st, now) is None, "二日酔いのひと言は 1 回だけ"
        assert alc.hangover_today(st, now) and not alc.hangover_today(st, now + DAY)

        # 好きな種類のときだけ機嫌が上がる (drink_together. 在庫の種類で見る)
        app.items.add("wine_bottle", 4)
        st["sake"] = {"tol": "normal", "like": "like", "habit": "same", "fav": "wine", "stop": 90}
        st["drink"] = {"g": 0, "t": now, "peak": 0, "peak_day": ""}
        st["params"].update(mood=50, stress=50)
        alc.player_rec(app).update(g=0, t=now, peak=0, peak_day="")
        app._drink_together(char, st, now, {})
        mood_fav = st["params"]["mood"]
        assert mood_fav > 50, mood_fav
        st["sake"]["fav"] = "sake"
        st["drink"] = {"g": 0, "t": now, "peak": 0, "peak_day": ""}
        st["params"].update(mood=50, stress=50)
        alc.player_rec(app).update(g=0, t=now, peak=0, peak_day="")
        app._drink_together(char, st, now, {})
        assert st["params"]["mood"] <= mood_fav, "好きでない種類でも同じだけ上がっている"

        # 慎重さの項: 素面では元の項、酔うほど小さくなる (誘い・手伝い・罰ゲーム共通の形)
        st["drink"] = {"g": 0, "t": now, "peak": 0, "peak_day": ""}
        assert alc.caution_term(app, char, st, 10, 50.0, now) == 0.2
        st["drink"] = {"g": 70, "t": now, "peak": 70, "peak_day": ""}
        assert 0 < alc.caution_term(app, char, st, 10, 50.0, now) < 0.2
        char["persona_id"] = "genki"      # caution 8 (項が 0 でない性格で見る)
        st["params"].update(affection=60, trust=60, mood=60)   # 見込みが上限に張り付かない所で見る
        sober_help = None
        st["drink"] = {"g": 0, "t": now, "peak": 0, "peak_day": ""}
        sober_help = app.askhelp.accept_chance(char, st)
        sober_ready = app.forfeit.readiness(char, st, now)
        st["drink"] = {"g": 70, "t": now, "peak": 70, "peak_day": ""}
        assert app.askhelp.accept_chance(char, st) != sober_help
        assert app.forfeit.readiness(char, st, now) != sober_ready
        # 精査で直した所: 二日酔いが翌々日も繰り返さない / 体質「飲めない」/ 止める線で無理に飲ませない
        st["sake"] = {"tol": "normal", "like": "like", "habit": "same", "fav": "beer", "stop": 90}
        st["drink"] = {"g": 70, "t": now - DAY, "peak": 70, "peak_day": _d2.datetime.fromtimestamp(now - DAY).strftime("%Y-%m-%d")}
        st["params"].update(health=100, energy=100, mood=50)
        alc.daily(app, char, st, now)
        h_after = st["params"]["health"]
        assert h_after < 100
        alc.daily(app, char, st, now + DAY)
        assert st["params"]["health"] == h_after, "二日酔いが翌々日も繰り返している"
        st["sake"] = {"tol": "none", "like": "like", "habit": "same", "fav": "beer", "stop": 90}
        st["drink"] = {"g": 0, "t": now, "peak": 0, "peak_day": ""}
        assert not alc.can_drink(app, char, st), "体質「飲めない」でも飲める扱いになっている"
        assert alc.her_shop_drink(app, char, st, "izakaya", now)[0] == "nonalcohol"
        assert alc.her_cups(app, char, st, now) == 0
        app.items.add("beer", 2)
        assert app._drink_together(char, st, now, {}) == "refuse_none"
        assert alc.her_effective(app, char, st, now) == 0, "飲めない相手に飲ませている"
        # 止める線: cups=0 のとき相手の分は増えない (あなただけ飲む)
        st["sake"] = {"tol": "normal", "like": "like", "habit": "same", "fav": "beer", "stop": 30}
        st["drink"] = {"g": 32, "t": now, "peak": 32, "peak_day": ""}
        alc.player_rec(app).update(g=0, t=now, peak=0, peak_day="")
        app.items.add("beer", 2)
        app._drink_together(char, st, now, {})
        assert alc.her_effective(app, char, st, now) == 32, "止める線を越えて飲ませている"
        assert alc.player_effective(app, now) > 0
        # 店: 居酒屋でも画面の上限 (4杯) を越えられない・お酒の無い店では頼めない・一人なら酒代も含めて足りるか見る
        for place, ids, money in (("izakaya", ["beer"] * 5, 50000), ("cafe", ["beer"], 50000), ("izakaya", ["beer"], 100)):
            menu = app.dine._menu(place, now)
            app.life.player_state()["money"] = money
            app.presence.rec()["dine"] = {"place": place, "with": None, "stage": "order", "t": now,
                                          "next": now + 600, "me": None, "her": None}
            try:
                app.dine.order(menu[0]["id"], now, drink=ids)
                raise AssertionError((place, ids, money))
            except ValueError:
                pass
            app.presence.rec().pop("dine", None)
        app.life.player_state()["money"] = 50000
        # 未成年に酒は贈れない (ノンアルは贈れる品ではないので、ここでは酒だけ見る)
        char["age"] = 17
        app.items.add("wine_bottle", 4)
        try:
            app.give_item("wine_bottle", cid)
            raise AssertionError("未成年にワインを贈れている")
        except ValueError:
            pass
        char["age"] = 28
        assert places.age_ok("bar", "x"), "年齢が読めないときに落ちる"
        print("ok")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
