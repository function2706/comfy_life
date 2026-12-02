"""ストレスを個性に合わせて効く (A61): たまる元 (時期)・ストレス耐性 (性格 × いまの状態)・外出が逆にストレスになる人 (外好き × 人の多さ × 長さ).
1 週間の推移そのものは tools/check_stress.py で数える.

    python tools/test_stress.py
"""
import copy
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from core import engine, places, season, store, traitvar  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)          # 昼 (家にいる. 外の仕事ではない) に固定. 揺れは下で入れて確かめる


def main():
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        mk = lambda pid, cid=None: {"id": cid or "t_" + pid, "persona_id": pid, "name": "x"}      # noqa: E731
        st0 = app.state("hina")
        calm = {"energy": 70, "sleepiness": 10, "health": 80}

        # ---- 1. ストレス耐性: 性格 (hurt × rate) が支配的. 疲れ・寝不足・体調が悪いと耐性が下がる
        stc = {"params": dict(calm)}
        k = {p: app.stress_k(mk(p), stc) for p in ("hikutsu", "uchiki", "seijitsu", "jimuteki", "ottori")}
        assert k["hikutsu"] > k["uchiki"] > k["seijitsu"] == 1.0 > k["jimuteki"] > k["ottori"], k
        tired = {"params": {"energy": 20, "sleepiness": 80, "health": 30}}
        assert app.stress_k(mk("seijitsu"), tired) > 1.4 and app.stress_k(mk("ottori"), tired) > k["ottori"]
        print("耐性: OK", {p: v for p, v in k.items()}, "疲れ・寝不足・不調", app.stress_k(mk("seijitsu"), tired))

        # ---- 2. たまる元: 忙しい時期は向かう先が上がり, 耐性の低い人ほど速くたまる. ふつうの時期は低いまま
        def run(pid, period, hours=48):
            st = app.state("hina")
            app.char("hina")["persona_id"] = pid
            st["params"].update(calm, stress=20.0)
            st.pop("override", None)
            st["waves"] = {"p": period, "from": 0, "until": 9e12, "told": True, "fresh": 60.0, "since": 0}
            t = time.time()
            st["last_tick"] = t
            for _ in range(hours):
                t += 3600
                st["params"].update(calm)      # 疲れ・眠気の分は止めて, 時期と性格の差だけを見る
                app.tick("hina", t)
            return st["params"]["stress"]
        n, b, d = run("seijitsu", "normal"), run("seijitsu", "busy"), run("seijitsu", "down")
        bh, bo = run("hikutsu", "busy", 12), run("ottori", "busy", 12)
        assert n < 25 and b > d + 8 and d > n + 8, (n, b, d)
        assert bh > bo + 3, (bh, bo)
        print("時期: OK 2 日で ふつう %.0f / 落ち込み %.0f / 忙しい %.0f. 忙しい半日 卑屈 %.0f > おっとり %.0f" % (n, d, b, bh, bo))
        # 抜けるのも耐性しだい: 高いところから, ふつうの時期に戻る速さ
        def down(pid):
            st = app.state("hina")
            app.char("hina")["persona_id"] = pid
            st["params"].update(calm, stress=70.0)
            st["waves"] = {"p": "normal", "from": 0, "until": 9e12, "told": True, "fresh": 60.0, "since": 0}
            st["last_tick"] = time.time()
            app.tick("hina", st["last_tick"] + 6 * 3600)
            return st["params"]["stress"]
        assert down("ottori") < down("seijitsu") < down("hikutsu"), "耐性の高い人ほど早く抜ける"
        app.char("hina")["persona_id"] = "seijitsu"

        # ---- 3. 外出: 外好きの低い人は人の多い所・長い外出で逆にたまる. 高い人は少しよく効く. 人の少ない所の散歩は誰でも下がる
        def fx(pid, place, base, minutes):
            return app.out_stress(mk(pid), {"stress": base} if base else {}, place, minutes, 1.9e9).get("stress", 0)
        o = {p: season.sense(app, mk(p))["outdoorsy"] for p in ("byoujaku", "seijitsu", "genki")}
        assert o["byoujaku"] < o["seijitsu"] == 1.0 < o["genki"], o
        crowded = max(places.PLACES, key=lambda p: places.PLACES[p]["crowd"].get("noon", 0))
        quiet = "hill"
        assert places.PLACES[crowded]["crowd"]["noon"] > 1.0 >= places.PLACES[quiet]["crowd"]["noon"]
        assert fx("byoujaku", crowded, 0, 240) > fx("byoujaku", crowded, 0, 60) > 0, "人混み・長いほどたまる"
        assert fx("seijitsu", crowded, 0, 240) == fx("genki", crowded, 0, 240) == 0, "外好きがふつう以上ならたまらない"
        assert fx("byoujaku", crowded, -15, 240) > 0 > fx("genki", crowded, -15, 240), "水族館の効き目でも, 外好きでない人は逆に"
        w = {p: fx(p, "park", -20, 40) for p in o}
        assert w["genki"] < w["seijitsu"] == -20 < w["byoujaku"] < 0, w
        assert fx("byoujaku", quiet, -15, 60) < 0, "人の少ない所なら, 外好きでなくても少しは下がる"
        assert app.out_stress(mk("byoujaku"), {"stress": -10}, None, 60, 1.9e9) == {"stress": -10}, "行き先が無ければそのまま"
        print("外出: OK 散歩 %s / 混んだ所 (%s) 4 時間 病弱 %+.1f" % ({p: round(v, 1) for p, v in w.items()}, crowded,
                                                                  fx("byoujaku", crowded, 0, 240)))

        # ---- 4. 行動の経路: お出かけには行き先と長さで掛かる. 家でのくつろぎ (お茶) には掛からない
        called = []
        real = app.out_stress
        app.out_stress = lambda char, eff, place, minutes, t: called.append((place, minutes)) or real(char, eff, place, minutes, t)
        for aid in ("tea", "aquarium"):
            st = app.state("hina")
            st["params"].update(mood=60, affection=70, trust=70, energy=80, sleepiness=0)
            st["override"] = {"activity": "relax", "label": "くつろぎ", "location": "リビング", "until": 9e12}
            st["cooldowns"] = {}
            app.act(aid, "hina")
        app.out_stress = real
        assert called == [("aquarium", 150)], called

        # ---- 5. 個体の揺れ: 同じ性格でも少し違う (性格の差より小さい)
        traitvar.ON = True
        app.__dict__.pop("_traits_var", None)
        ks = [app.stress_k(mk("uchiki", "u%d" % i), stc) for i in range(12)]
        os_ = [season.sense(app, mk("uchiki", "u%d" % i))["outdoorsy"] for i in range(12)]
        spread = max(ks) - min(ks)
        assert 0 < spread < k["uchiki"] - k["ottori"], (ks, k)
        assert 0 < max(os_) - min(os_) < o["genki"] - o["byoujaku"], os_
        traitvar.ON = False
        print("個体の揺れ: OK 内気の耐性 %.2f〜%.2f / 外好き %.2f〜%.2f" % (min(ks), max(ks), min(os_), max(os_)))

        # ---- 6. 遡及: 前の既定のままのストレスの定義は, 起動で新しい既定に追従する
        old = copy.deepcopy(next(p for p in store.load(os.path.join(store.DEFAULTS, "params.json"), []) if p["id"] == "stress"))
        old["drift"]["rate"] = 0.05
        old["drift"]["mods"] = [m for m in old["drift"]["mods"] if not m["when"].startswith("wave=")]
        items = [old]
        app._sync_defaults("params", items, "params.json")
        new = items[0]
        assert new["drift"]["rate"] == 0.1 and any(m["when"] == "wave=busy" for m in new["drift"]["mods"]), new["drift"]
        print("遡及: OK 前の既定のストレスは新しい既定へ")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
