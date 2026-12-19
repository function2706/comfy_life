"""服装を季節・気温に合わせ, 服を買い揃える (F37・S137. core/season.py の部位ごとの防寒と core/wardrobe.py).

1. 部位ごとの判断: コート + サンダルは 11℃ で足元が外れる・コート + ブーツは通る・マフラーの有無で首だけ変わる・
   寒がり / 寒さに強い人で線がずれる (性格ごとに式で: 11℃ のサンダルはどの性格でも外れる)
2. 既定の全部の服に部位ごとの値が書いてある・直した服 (欄の無い以前の一覧) は既定の値で補う・書いていない自作の服は推測・画面に推測を出す
3. 本人の服選び (self_pick): 11℃ の外出でサンダル・半袖短パンが出ない (いつもの服の文がそうでも)・真夏にコート / ニットが出ない・
   いつもの服は合っていれば候補の 1 つ (一律のくじは無い)・靴だけ合わないいつもの服は靴を替える・同じ日は同じ・全部合わなければましなもの
4. 場面 (engine): 仕事の場面 (予定の服装がお出かけ着の文のまま) も本人が選ぶ・靴を替えた文が場面に出る・場面の服の部位ごとの暖かさ
   (羽織る前) が残り, 羽織る / 脱ぐ / 店の中で脱ぐの判断に使われる
5. 足りない服 (lacking): 夏服しか無い人は冬に・冬服しか無い / 厚手しか無い人は夏に足りない部位が出る. 買い揃えていく (足りないから: 誰でも, 自分のお金で).
   足りたら「足りない」は出ない. 理由 why が服の記録と画面に残る
6. 欲しいから買う: 興味は連続値 (好き > ふつう > 苦手, 個体差がいつも同じ)・頻度は式どおり (ループで回さず)・足りていても買う・
   かぶる服は選びにくい
7. 最初の靴: 新しい人も, 以前からの人も (一度だけ. 開き直しても増えない)

    python tools/test_dress_temp.py
"""
import collections
import math
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from core import engine, season, store, wardrobe as W_mod  # noqa: E402

REAL_TEMP = season.temp


def fixed(t):
    season.temp = lambda dt, wx=None: float(t)
    season.day_range.cache_clear()


def real():
    season.temp = REAL_TEMP
    season.day_range.cache_clear()


def _want_weights(W, char, st, dt):
    """欲しいから買うときの候補と重み (wardrobe._buy の lack 無しと同じ形: 好み ÷ (1 + 0.6 × かぶる数))."""
    own = W.owned(char)
    season_now, cap = W.season(dt), W.comfort(char, st)
    out = []
    for o in W.all():
        if not (0 < o["price"]) or o["kind"] not in W_mod.BUY_KINDS or o["slot"] == "lingerie":
            continue
        if not (W._usable(o, True, season_now, cap) or W._usable(o, False, season_now, cap)):
            continue
        st_o = set(o.get("tags") or []) & set(W_mod.STYLES)
        n = sum(1 for x in own if x["slot"] == o["slot"] and (x["id"] == o["id"] or st_o & set(x.get("tags") or [])))
        out.append((o, math.exp(W_mod.fit(char, o, color="")) / (1.0 + 0.6 * n)))
    return out


def main():
    random.seed(137)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        W = app.wardrobe
        mk = lambda pid, cid, **kw: dict({"id": cid, "persona_id": pid, "name": "x"}, **kw)      # noqa: E731
        g = lambda oid: season.warm(W.get(oid))      # noqa: E731

        # ---- 1. 部位ごとの判断
        normal = mk("seijitsu", "t_normal")
        coat, sandals, boots, scarf = g("long_coat"), g("p_sandals"), g("p_ankle_boots"), g("p_scarf")
        body = season.add(g("p_shirt"), g("p_jeans"))
        known = set(season.PARTS)
        d1 = season.devs(app, normal, season.add(body, coat, sandals), 11, known=known)
        d2 = season.devs(app, normal, season.add(body, coat, boots), 11, known=known)
        assert not season.fits(d1) and d1["feet"] < -1 and abs(d1["upper"]) <= 1, ("コート + サンダルは足元で外れる", d1)
        assert season.fits(d2), ("コート + ブーツは通る", d2)
        d3 = season.devs(app, normal, season.add(body, coat, boots, scarf), 1, known=known)
        d4 = season.devs(app, normal, season.add(body, coat, boots), 1, known=known)
        assert d3["neck"] > d4["neck"] and all(d3[p] == d4[p] for p in ("upper", "lower", "feet")), ("マフラーは首だけ", d3, d4)
        assert d4["neck"] < -1 <= d3["neck"], ("1℃ はマフラーが無いと首が寒い", d3, d4)
        weak, strong = mk("byoujaku", "t_weak"), mk("otokomae", "t_strong")
        tee = season.add(g("p_tshirt"), g("p_jeans"), g("p_sneakers"))
        tw, tsr = season.devs(app, weak, tee, 17, known=known), season.devs(app, strong, tee, 17, known=known)
        assert tw["upper"] < tsr["upper"] < 0, ("寒がりほど寒い側に", tw, tsr)
        # 11℃ のサンダル: 足元のずれ = 要る暖かさ × 寒がり / 幅. 外れない寒がりの値は 0.5 / 0.845 = 0.59 未満. どの性格もそれより上
        lim = season.TOL_COLD["feet"] / season.need_parts(11)["feet"]
        assert all(season.sense(app, mk(p, "s_" + p))["cold"] > lim for p in app.personas), lim
        assert all(not season.fits(season.devs(app, mk(p, "s_" + p), season.add(body, coat, sandals), 11, known=known)) for p in app.personas)
        # 暑さ: 真夏の厚手は暑すぎ. 寒い日はニット + ダウンを暑すぎにしない (前を開けられる)
        assert season.devs(app, normal, g("p_knit"), 31, known={"upper"})["upper"] > 1
        assert season.fits(season.devs(app, normal, season.add(g("p_knit"), g("down_jacket")), 3, known={"upper"}))
        print("部位ごとの判断: OK 11℃ コート + サンダル", d1, "/ 線", round(lim, 2))

        # ---- 2. 値の持ち方
        raw = store.load(os.path.join(store.DEFAULTS, "outfits.json"))
        assert raw and all(isinstance(o.get("warm"), dict) for o in raw), "既定の全部の服に部位ごとの値"
        assert all(set(o["warm"]) <= set(season.PARTS) for o in raw)
        items = store.load(store.dpath("outfits.json"))
        for o in items:
            if o["id"] == "p_knee_boots":
                o.pop("warm", None)                      # F37 より前に直した服 (欄が無い)
                o["places"] = ["mall"]
            if o["id"] == "p_sandals":
                o["warm"] = {"feet": 0.4}                # 直した値
        items.append({"id": "my_coat", "name": "自作のコート", "slot": "outer", "kind": "outer", "seasons": ["winter"], "pos": "red coat"})
        store.save(store.dpath("outfits.json"), items)
        W.load()
        assert W.get("p_knee_boots")["warm"] == raw[[o["id"] for o in raw].index("p_knee_boots")]["warm"], "欄の無い服は既定の値で補う"
        assert W.get("p_sandals")["warm"] == {"feet": 0.4}, "直した値は上書きしない"
        assert "warm" not in W.get("my_coat") and season.warm(W.get("my_coat"))["upper"] > 1, "自作の服は推測"
        cv = {o["id"]: o for o in W.catalog_view()["items"]}
        assert "warm_est" in cv["my_coat"] and "warm_est" not in cv["p_knit"] and W.catalog_view()["parts"] == season.PART_LABEL
        assert not any("warm_est" in o for o in store.load(store.dpath("outfits.json"))), "推測は保存しない"
        W.save_all([dict(o) for o in W.catalog_view()["items"]])
        assert not any("warm_est" in o for o in store.load(store.dpath("outfits.json"))), "画面から保存しても推測は書かない"
        assert "warm" not in W.get("my_coat")
        items = store.load(store.dpath("outfits.json"))
        for o in items:
            if o["id"] == "p_sandals":
                o["warm"] = {}                           # 直した値を戻す (このあとの節は既定の値で)
        store.save(store.dpath("outfits.json"), items)
        W.load()
        print("値の持ち方: OK")

        # ---- 3. 本人の服選び
        st = {"params": {"affection": 50, "mood": 50}}
        clothes = [{"id": x, "t": 0} for x in ("p_tshirt", "p_knit", "p_hoodie", "p_jeans", "p_denim_shorts", "p_long_skirt",
                                                 "p_sandals", "p_sneakers", "p_ankle_boots", "trench", "long_coat", "p_scarf", "p_pantyhose")]
        ch = mk("seijitsu", "t_pick", outfit_default="t-shirt, denim shorts", outfit_outing="dress, cardigan, sandals", clothes=clothes)

        def picks(c, tc, month, outing=True, n=120, **kw):
            fixed(tc)
            out = []
            for i in range(n):
                d = datetime(2026 + i // 28, month, 1, 13) + timedelta(days=i % 28)
                out.append((d, W.self_pick(c, st, d, outing=outing, **kw)))
            real()
            return out

        def text_of(c, o, outing=True):
            if o is None:
                return c["outfit_outing"] if outing else c["outfit_default"]
            return o["pos"]
        p11 = picks(ch, 11, 11)
        bad = [text_of(ch, o) for _, o in p11 if "sandals" in text_of(ch, o) or ("shorts" in text_of(ch, o) and "pantyhose" not in text_of(ch, o))]
        assert not bad, ("11℃ でサンダル・素足の短パン", bad[:3])
        swapped = [o for _, o in p11 if o and o.get("usual")]
        assert swapped and all("sandals" not in o["pos"] and "dress" in o["pos"] for o in swapped), "靴だけ替えたいつもの服"
        p31 = picks(ch, 31, 7)
        assert not any(o is not None and not o.get("usual") and any(w in o["pos"] for w in ("knit", "coat", "boots", "scarf"))
                       for _, o in p31), "真夏に厚手"
        assert not any(o is None for _, o in p31), "カーディガンを重ねたいつもの服は, 真夏の外では暑すぎて外れる"
        p31h = picks(ch, 31, 7, outing=False)
        assert any(o is None for _, o in p31h) and any(o is not None for _, o in p31h), "合っていれば, いつもの服も候補の 1 つ"
        share = sum(1 for _, o in p31h if o is None) / float(len(p31h))
        assert 0.2 < share < 0.7, ("いつもの服の割合 (重みの合計の 0.8 倍: 4 割強)", share)
        d, o = p11[5]
        fixed(11)
        assert W.self_pick(ch, st, d, outing=True) == o, "同じ日・同じ場面なら同じ"
        real()
        bare = mk("seijitsu", "t_bare", outfit_default="t-shirt, denim shorts", outfit_outing="t-shirt, denim shorts, sandals",
                  clothes=[{"id": "p_knit", "t": 0}, {"id": "p_pleated", "t": 0}, {"id": "p_flats", "t": 0}])
        fixed(2)
        o = W.self_pick(bare, st, datetime(2026, 1, 5, 13), outing=True, usual=False)
        assert o and "pleated" in o["pos"] and not season.fits(W._devs(bare, *W.warm_of(o, True), 2, False)), "全部合わなくても, ましなものを選ぶ"
        real()
        home20 = picks(ch, 3, 1, outing=False)
        assert any("shorts" in text_of(ch, o, False) for _, o in home20), "暖房の効いた家 (室温 20℃) なら部屋着の短パンもある"
        W.ac_of, keep_ac = (lambda c, dt=None: "off"), W.ac_of
        try:
            home11 = picks(ch, 3, 1, outing=False)
        finally:
            W.ac_of = keep_ac
        assert not any("shorts" in text_of(ch, o, False) for _, o in home11), "暖房を使わない冬の家 (室温 11℃) で短パンは選ばない"
        print("本人の服選び: OK 11℃ 靴を替えた", len(swapped), "/ 31℃ の家でいつもの服 %.2f" % share)

        # ---- 4. 場面 (engine)
        cid = sorted(app.chars)[0]
        char = app.char(cid)
        char.update(outfit_outing="dress, cardigan, sandals", outfit_default="t-shirt, denim shorts",
                    clothes=[dict(x) for x in clothes])
        store.save_character(char)
        sst = app.state(cid)
        sst["dress"] = None
        work = {"activity": "work", "label": "仕事中", "location": "職場", "outfit": char["outfit_outing"], "away": True}
        fixed(11)
        dt = datetime(2026, 11, 10, 10)
        s = app._apply_dress(char, sst, dict(app._norm_scene(work, char, "schedule"),
                                            plain_outfit=True, plain_out=True), dt)
        assert "sandals" not in s["outfit"], ("仕事の場面も気温で選ぶ", s["outfit"])
        own = app.own_scene(dict(char, schedule=[dict(work, **{"from": "00:00", "to": "24:00"})]), dt)
        assert own["plain_out"] and own["plain_outfit"], "予定の服装がお出かけ着の文のままなら本人が選ぶ"
        assert isinstance(s.get("warm"), dict) and set(s["warm"]) == set(season.PARTS), s.get("warm")
        assert W.scene_warm(s) == s["warm"]
        sc = {"outfit": "grey long coat, open coat, knit sweater, jeans"}
        assert W.scene_warm(sc)["upper"] > 2, "文から (アウターを含む文でも数える)"
        real()
        # 羽織る / 脱ぐ: 寒い日に何も羽織っていない場面で「脱いで」は無いが, 着る判断はずれから
        fixed(2)
        thin = {"outing": True, "warm": season.add(g("p_tshirt"), g("p_jeans"), g("p_sneakers")), "outfit": "t-shirt, jeans, sneakers"}
        hot_on = sum(app.wear_feel(char, sst, thin, True, W.get("long_coat"), dt) == "hot" for _ in range(100))
        cold_off = sum(app.wear_feel(char, sst, thin, False, W.get("long_coat"), dt) == "cold" for _ in range(100))
        assert hot_on == 0 and cold_off > 50, (hot_on, cold_off)
        fixed(30)
        thick = {"outing": True, "warm": season.add(g("p_knit"), g("p_jeans")), "outfit": "knit sweater, jeans"}
        assert sum(app.wear_feel(char, sst, thick, True, W.get("long_coat"), dt) == "hot" for _ in range(100)) > 50
        real()
        print("場面: OK", s["outfit"][:50])

        # ---- 5. 足りない服と, 足りないから買う
        poor = mk("seijitsu", "t_poor", clothes=[{"id": x, "t": 0} for x in ("p_tshirt", "p_denim_shorts", "p_sandals")])
        app.chars[poor["id"]] = poor
        store.save_character(poor)
        pst = {"params": {"affection": 50, "mood": 50}, "money": {"a": 100000}}
        jan = datetime(2026, 1, 12, 9)
        lack = W.lacking(poor, pst, jan)
        assert {("out", p) for p in ("upper", "lower", "feet")} <= {(w, p) for w, p, way in lack if way in ("cold", "none")}, lack
        bought = []
        for i in range(12):
            t = (jan + timedelta(days=i)).timestamp()
            r = W.step(poor, pst, t, 0.5)
            if r:
                bought.append(r)
        assert sum(1 for r in bought if r["why"] == "need") >= 3, [(r["id"], r["why"]) for r in bought]
        left = W.lacking(poor, pst, jan + timedelta(days=12))
        assert not [x for x in left if x[0] == "out" and x[2] in ("cold", "none")], (left, [(r["name"], r["why"]) for r in bought])
        assert pst["money"]["a"] < 100000, "自分のお金で"
        saved = store.all_characters()[poor["id"]]["clothes"]
        assert any(x.get("why") == "need" and x.get("from") == "self" for x in saved), "理由が服の記録に残る"
        assert any(o.get("owned_why") == "need" for o in W.owned(poor)), "画面に渡る"
        # 一日に一度だけ見る (同じ日に何度呼んでも, 足りないからは 1 着まで)
        p2 = mk("seijitsu", "t_poor2", clothes=[{"id": "p_tshirt", "t": 0}])
        app.chars[p2["id"]] = p2
        store.save_character(p2)
        st2 = {"params": {"affection": 50, "mood": 50}, "money": {"a": 100000}}
        random.seed(1)
        n = sum(1 for k in range(20) if (W.step(p2, st2, (jan + timedelta(minutes=k)).timestamp(), 0.0) or {}).get("why") == "need")
        assert n == 1, n
        # 夏: 冬服しか無い人は暑い側が足りない
        wint = mk("seijitsu", "t_wint", clothes=[{"id": x, "t": 0} for x in ("p_turtleneck", "p_fleece_pants", "p_knee_boots")])
        aug = datetime(2026, 8, 5, 9)
        lk = W.lacking(wint, pst, aug)
        assert {("out", "upper", "none"), ("out", "lower", "none"), ("out", "feet", "none"), ("home", "upper", "none")} <= set(lk), lk
        wst = {"params": {"affection": 50, "mood": 50}, "money": {"a": 100000}}
        got = W._buy(wint, wst, aug.timestamp(), aug, lk)
        assert got and got["slot"] in ("top", "onepiece", "set") and season.warm(got).get("upper", 0) < 1.2, got
        # 夏に厚手のトップスしか無い人は, 暑い側が足りない
        thick = mk("seijitsu", "t_thick", clothes=[{"id": x, "t": 0} for x in ("p_hoodie", "p_jeans", "p_sneakers")])
        assert ("out", "upper", "hot") in W.lacking(thick, pst, aug), W.lacking(thick, pst, aug)
        # お金が無ければ買えない (足りなくても)
        broke = {"params": {"affection": 50, "mood": 50}, "money": {"a": 500}, "cloth_day": ""}
        p3 = mk("seijitsu", "t_broke", clothes=[{"id": "p_tshirt", "t": 0}])
        assert W._buy(p3, broke, jan.timestamp(), jan, W.lacking(p3, broke, jan)) is None
        print("足りない服: OK 買ったもの", [(r["name"], r["why"]) for r in bought][:6])

        # ---- 6. 欲しいから買う
        fan = mk("seijitsu", "t_fan", likes=["fashion"])
        mid = mk("seijitsu", "t_mid", likes=[], dislikes=[])
        nofan = mk("seijitsu", "t_nofan", likes=[], dislikes=["fashion"])
        i_f, i_m, i_n = W.interest(fan), W.interest(mid), W.interest(nofan)
        assert W.interest(fan) == i_f, "いつも同じ"
        many = [W.interest(mk("seijitsu", "i%d" % k, likes=[], dislikes=[])) for k in range(200)]
        assert max(many) / min(many) > 2.0, "同じ性格・同じ好みでも個体差で散る"
        mean = lambda xs: sum(xs) / len(xs)      # noqa: E731
        fans = [W.interest(mk("seijitsu", "f%d" % k, likes=["fashion"])) for k in range(200)]
        nofans = [W.interest(mk("seijitsu", "n%d" % k, likes=[], dislikes=["fashion"])) for k in range(200)]
        assert mean(fans) > 1.6 * mean(many) > 2.5 * mean(nofans), (mean(fans), mean(many), mean(nofans))
        # 一年に買う数の見込み (式. ループで回さない): 興味 × お金 (上限 1.5) × 変わり目 (季節ごとに 3 週間は 2 倍)
        year = lambda i, money: W_mod.WANT_RATE * i * max(0.15, min(1.5, money / 40000.0)) * (365 + 4 * 21)      # noqa: E731
        assert 25 < year(mean(fans), 60000) < 60 and 8 < year(mean(many), 60000) < 25 and year(mean(nofans), 60000) < 7,             (year(mean(fans), 60000), year(mean(many), 60000), year(mean(nofans), 60000))
        assert year(1.0, 3000) < 0.2 * year(1.0, 60000), "お金が無いと買わない"
        # 足りていても買う: くじを必ず当たりにして (step の random を差し替え) 1 回
        rich = mk("seijitsu", "t_rich", likes=["fashion"], clothes=[dict(x) for x in clothes])
        app.chars[rich["id"]] = rich
        store.save_character(rich)
        rst = {"params": {"affection": 50, "mood": 50}, "money": {"a": 200000}}
        may = datetime(2026, 5, 20, 12)
        assert not W.lacking(rich, rst, may), W.lacking(rich, rst, may)
        rst["cloth_day"] = may.date().isoformat()
        W_mod.random.random, keep_r = (lambda: 0.0), W_mod.random.random
        try:
            r = W.step(rich, rst, may.timestamp(), 1.0)
        finally:
            W_mod.random.random = keep_r
        assert r and r["why"] == "want", r
        assert any(x.get("why") == "want" for x in store.all_characters()[rich["id"]]["clothes"])
        # かぶる服は選びにくい: 持っている服と同じ区分・系統の服の重みが下がる (服を持っていないときと, 区分ごとの重みの割合を比べる)
        def share(c):
            ws = collections.Counter()
            for o, w in _want_weights(W, c, rst, may):
                ws[o["slot"]] += w
            return {k: v / sum(ws.values()) for k, v in ws.items()}
        full, empty = share(rich), share(dict(rich, clothes=[]))
        assert full["top"] < 0.75 * empty["top"] and full["hat"] > empty["hat"], (full, empty)
        print("欲しいから買う: OK 興味 好き %.2f / ふつう %.2f / 苦手 %.2f, 一年に %.0f / %.0f / %.0f 着ほど"
              % (mean(fans), mean(many), mean(nofans), year(mean(fans), 60000), year(mean(many), 60000), year(mean(nofans), 60000)))

        # ---- 7. 最初の靴: 新しい人も, 以前からの人も (一度だけ)
        assert "p_sneakers" in [x["id"] for x in W_mod.starter_entries()]
        assert "p_sneakers" in [x["id"] for x in app.encounters._starter_clothes()]
        old = store.all_characters()[cid]
        old["clothes"] = [x for x in old["clothes"] if x["id"] != "p_sneakers"] + [{"id": "p_jeans", "from": "player", "t": 1}]
        old["starter_fill"] = 1                         # F37 より前に最初の服を補った人
        store.save_character(old)
        app2 = engine.App()
        cl = store.all_characters()[cid]["clothes"]
        assert sum(1 for x in cl if x["id"] == "p_sneakers") == 1 and store.all_characters()[cid]["starter_fill"] == 2, cl
        assert any(x["id"] == "p_jeans" and x.get("from") == "player" for x in cl), "持っている服・記録は動かさない"
        c2 = store.all_characters()[cid]
        c2["clothes"] = [x for x in c2["clothes"] if x["id"] != "p_sneakers"]
        store.save_character(c2)
        engine.App()
        assert not any(x["id"] == "p_sneakers" for x in store.all_characters()[cid]["clothes"]), "二度は足さない (手放した靴は戻さない)"
        del app2
        print("最初の靴: OK")
    finally:
        real()
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL OK")


if __name__ == "__main__":
    main()
