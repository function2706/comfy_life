"""現実的な深まり方の確認: 揺らぎ・鈍り・繰り返しの逆効果, ご無沙汰で冷める, 提案は断られうる, 贈り物は性格と仲しだい,
偶然の出会いに偏りがない (一時データ, 画像生成なし).

    python tools/test_realism.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)     # 時刻を昼に固定 (流す時刻に左右されないように)



def main():
    random.seed(21)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        B, E = app.bonds, app.encounters
        char, st = app.char("hina"), app.state("hina")
        now = time.time()

        def reset_day():
            st.pop("gain_day", None)
            st.pop("tire", None)

        # ---- 1. 揺らぎと鈍り: 同じ +5 でも毎回違い, その日のうちに上がるほど小さくなる
        app.set_params({"mood": 70})
        gains = [B.realize(char, st, {"affection": 5}, None, now)[0]["affection"] for _ in range(12)]
        assert len(set(round(g, 3) for g in gains)) > 6, "毎回同じ量にならない"
        assert sum(gains[:3]) / 3 > sum(gains[-3:]) / 3 * 1.5, gains
        assert sum(gains) < 12 * 5 * 0.6, sum(gains)
        reset_day()
        app.set_params({"mood": 20})
        low = sum(B.realize(char, st, {"affection": 5}, None, now)[0]["affection"] for _ in range(40)) / 40
        reset_day()
        app.set_params({"mood": 70})
        high = sum(B.realize(char, st, {"affection": 5}, None, now)[0]["affection"] for _ in range(40)) / 40
        assert low < high, "機嫌が悪いと効きにくい"
        print("jitter / saturation: OK", [round(g, 2) for g in gains[:5]])

        # ---- 2. 同じことの繰り返しは, うんざりされて逆効果になることがある
        reset_day()
        notes, negs = 0, 0
        for _ in range(12):
            eff, note = B.realize(char, st, {"affection": 4, "trust": 2}, "talk", now)
            notes += bool(note)
            negs += eff["affection"] < 0
        assert notes >= 2 and negs == notes, (notes, negs)
        reset_day()
        first = [B.realize(char, st, {"affection": 4}, "praise", now)[1] for _ in range(2)]
        assert first == [None, None], "1〜2 回目でうんざりはされない"
        # コマンド経由でも記録され, 文章に添えられる
        reset_day()
        st["override"] = {"activity": "relax", "label": "くつろぎ", "location": "リビング", "until": 9e12}
        app.set_params({"mood": 70, "sleepiness": 0, "energy": 80})
        app.life.player_state()["skills"]["talk"] = 60     # 会話が下手で沈黙する反応 (うんざり以前) にならないように
        texts = []
        for _ in range(30):                 # 3 回目から見込み 0.12〜0.5 のくじ. 種しだいで 10 回では当たらないことがある (元のコードでも) ので, 当たるまで
            st["cooldowns"] = {}
            # 「話したい」は弾めば対面の会話に続き, 効き目は話し終えてから (core/facetalk.py) なので, その場で効く「褒める」で見る
            texts.append(app.act("praise")["entry"]["text"])
            if "うんざり" in texts[-1]:
                break
        assert any("うんざり" in t for t in texts), texts
        assert B.freq(st, time.time()) == 1 and st["last_touch"] > now - 60, "交流した日が記録される"
        print("repetition backfire: OK", notes, "/ 12")

        # ---- 2b. 飽きは時間で薄れる (F42): 同じ日に時間を空けて会い直せば, 前に多くしたコマンドでもうんざりの見込みは下がっている.
        # 日の境で急に消えない (同じ式で薄れる). くじは回さず, 値と見込みの式で確かめる
        reset_day()
        t0 = now
        for i in range(4):
            B.realize(char, st, {"affection": 4}, "praise", t0 + i * 60)
        v_now = B.tire(char, st, "praise", t0 + 240)
        assert v_now > 3.5 and B.tire_odds(v_now) > 0.25, v_now                  # 続けて 4 回: 5 回目は見込みが高い
        half = B.tire_half(char)
        assert 30 < half < 200, half
        v_later = B.tire(char, st, "praise", t0 + 240 + 3 * half * 60)        # 半減の 3 倍あと (同じ日の夕方を想定)
        assert abs(v_later - v_now / 8) < 0.01 and B.tire_odds(v_later) == 0, (v_now, v_later)
        assert B.tire_odds(1.0) == 0 and B.tire_odds(2.0) == B.TIRE_K and B.tire_odds(9) == B.TIRE_MAX
        # 日の境: 23:59 と 0:01 で値はほとんど変わらない (日ごとの回数のように 0 に戻らない)
        mid = time.mktime(time.strptime(time.strftime("%Y-%m-%d", time.localtime(t0)), "%Y-%m-%d")) + 86400
        reset_day()
        for i in range(4):
            B.realize(char, st, {"affection": 4}, "praise", mid - 300 + i * 30)
        a, b = B.tire(char, st, "praise", mid - 60), B.tire(char, st, "praise", mid + 60)
        assert b > a * 0.95 and b > 3, (a, b)
        B.realize(char, st, {"affection": 4}, "praise", mid + 60)
        assert st["tire"]["praise"]["v"] > 4, st["tire"]
        # 以前の形 (その日の回数 acts) は読み捨てる
        st["gain_day"]["acts"] = {"praise": 9}
        B.realize(char, st, {"affection": 4}, "greet", mid + 120)
        assert "acts" not in st["gain_day"]
        # 薄れきった記録は捨てる
        B.realize(char, st, {"affection": 4}, "greet", mid + 120 + 30 * 86400)
        assert "praise" not in st["tire"], st["tire"]
        print("tire decays: OK | 半減 %.0f 分, 4 回直後 %.2f → 半減 3 回ぶんあと %.2f" % (half, v_now, v_later))

        # ---- 3. ご無沙汰で冷める (同居は除く). 長く会わないと家に行ける仲も遠のく
        mio = app.new_character("みお")
        app.select_character("hina")
        sm = app.state(mio["id"])
        B.set_stage(mio["id"], "visit")
        app.set_params({"affection": 70, "trust": 70}, mio["id"])
        sm["last_touch"] = time.time() - 10 * 86400
        sm["last_tick"] = time.time() - 5 * 86400
        app.tick(mio["id"])
        assert 25 <= sm["params"]["affection"] < 70 - 1.5 and sm["params"]["trust"] < 70, sm["params"]
        assert B.stage(mio["id"]) == "visit"
        # 日数では決めない (A84): 冷めて値が下がり, 保つ気持ち (keep) が線を下回る日が KEEP_DAYS 続くと連絡先に戻る (日締め keep_daily)
        app.set_params({"affection": 30, "trust": 30}, mio["id"])
        assert B.keep(app.char(mio["id"]), sm) < B.KEEP_LINE
        for d in range(B.KEEP_DAYS):
            assert B.stage(mio["id"]) == "visit", ("線を下回って %d 日目" % d)
            B.keep_daily(app.char(mio["id"]), sm, time.time())
        assert B.stage(mio["id"]) == "contact", "冷めた値が続くと, 家に行ける仲から遠のく"
        assert any("距離" in r["tell"] for r in sm.get("reasons") or [])
        app.set_params({"affection": 40}, mio["id"])      # ほかの人と深い仲でない (嫉妬は別に確かめる. ここでは冷めるかだけ)
        st["last_touch"] = time.time() - 30 * 86400        # 同居相手は冷めない (在席の仕組みで別に扱う)
        a0 = st["params"]["affection"]
        st["last_tick"] = time.time() - 86400
        app.tick("hina")
        assert st["params"]["affection"] >= a0 - 0.01, (a0, st["params"]["affection"])
        print("cooling: OK", round(sm["params"]["affection"], 1))

        # ---- 4. 段階の提案: 数値を満たしても, 最近の交流が少なく久しぶりなら断られる
        app.set_params({"affection": 70, "trust": 70, "mood": 70}, mio["id"])
        sm["override"] = {"activity": "relax", "label": "くつろぎ", "location": "みおの部屋", "until": 9e12}
        sm["touch_days"], sm["last_touch"] = [], time.time() - 20 * 86400
        assert max(B.readiness(app.char(mio["id"]), sm, time.time()) for _ in range(50)) < 50
        app.select_character(mio["id"])
        app.act("ask_visit", mio["id"])
        assert B.stage(mio["id"]) == "contact", "しきい値を超えても, 断られうる"
        days = [B._day(time.time() - i * 86400) for i in range(10)]
        sm["touch_days"], sm["last_touch"] = days, time.time()
        app.set_params({"affection": 85, "trust": 85}, mio["id"])
        assert min(B.readiness(app.char(mio["id"]), sm, time.time()) for _ in range(50)) > 50
        sm["cooldowns"] = {}
        app.act("ask_visit", mio["id"])
        assert B.stage(mio["id"]) == "visit", "よく会っていて気持ちが整っていれば受けてくれる"
        print("readiness: OK")

        # ---- 5. 贈り物・お金: 性格と仲の深さ・頻度しだい
        mc = app.char(mio["id"])
        B.start(mio["id"], "visit")          # みおの家に遊びに来ている
        mc["persona_id"] = "kedakai"
        app.life.player_state()["money"] = 200000
        app.set_params({"affection": 45, "trust": 45, "mood": 60}, mio["id"])
        # 受け止め方には揺らぎがあるので, 平均で「重い」側にあることと, 実際に断られうること (揺らぎで受け取ることもある) を見る
        assert sum(B.gift_feel(mc, sm, time.time(), money=True) for _ in range(200)) / 200 < 45
        for _ in range(10):
            sm["gifts"], sm["cooldowns"] = [], {}
            app.life.player_state()["money"] = 200000
            app.set_params({"affection": 45, "trust": 45, "mood": 60}, mio["id"])
            m0 = app.life.player_state()["money"]
            e = app.act("expensive_gift", mio["id"])["entry"]
            if "受け取れない" in e["text"]:
                break
        assert "受け取れない" in e["text"] and app.life.player_state()["money"] == m0, ("気高い人・浅い仲には重い", e["text"])
        sm["cooldowns"] = {}
        e = app.act("allowance", mio["id"])["entry"]
        assert app.life.player_state()["money"] == m0 and e["deltas"].get("trust", 0) < 0, e
        # 甘えたがりで深い仲なら喜ぶ
        mc["persona_id"] = "amaenbo"
        B.set_stage(mio["id"], "visit")
        app.set_params({"affection": 90, "trust": 90, "mood": 70}, mio["id"])
        sm["gifts"], sm["cooldowns"] = [], {}
        assert min(B.gift_feel(mc, sm, time.time(), money=True) for _ in range(50)) > 45
        app.act("expensive_gift", mio["id"])
        assert app.life.player_state()["money"] < m0
        # 贈り物が続くと, ありがたみが薄れる
        f0 = sum(B.gift_feel(mc, sm, time.time()) for _ in range(50)) / 50
        sm["gifts"] = [time.time() - 3600 * i for i in range(4)]
        f4 = sum(B.gift_feel(mc, sm, time.time()) for _ in range(50)) / 50
        assert f4 < f0 - 40, (f0, f4)
        # 性格の gift 倍率: 気高い人は物では動きにくい
        reset = lambda: (sm.pop("gain_day", None), sm.pop("tire", None))  # noqa: E731
        mc["persona_id"] = "kedakai"
        reset()
        k = sum(B.realize(mc, sm, {"affection": 5}, None, time.time(), gift="item")[0]["affection"] for _ in range(30))
        mc["persona_id"] = "amaenbo"
        reset()
        a = sum(B.realize(mc, sm, {"affection": 5}, None, time.time(), gift="item")[0]["affection"] for _ in range(30))
        assert k < a, (k, a)
        print("gifts: OK")

        # ---- 6. 偶然の出会いに偏りはない: 会う相手がいなければ何も起きない (知らない人に振り替えない)
        app.world["encounters"] = {"stranger_share": 0}
        store.save_cast(["hina"])                    # このワールドにはひなだけ (ほかの人の定義は残る)
        app.chars = {"hina": app.chars["hina"]}
        app.settings["active_character"] = "hina"
        assert all(E.happen("out") is None for _ in range(20)), "知っている人がいなくても, 知らない人に会わせはしない"
        app.world["encounters"] = {"stranger_share": 1}
        E.happen("out")
        assert E.pending()
        mio2 = app.new_character("みお")
        app.select_character("hina")
        assert all(E.happen("out") is None for _ in range(20)), "返事待ちのときに, 代わりに知っている人へ会わせはしない"
        assert mio2["id"] in app.chars
        print("encounter bias: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
