"""個人の値が主の振る舞い (traitvar.PERSONAL. F35 = S120 段 2) を, 値ごとに確かめる. 一時データ.
- approach (話しかけ・連絡・誘いの多さ. 段 2 の 1 つ目) = (1 + 0.35 × (性格の値 − 1)) × 個人のくじ (対数正規)
- caution (心を開く判定. + が大胆. 段 2 の 2 つ目) = −2 + 0.35 × (性格の値 + 2) + 個人のくじ (正規)
- modesty (恥じらい)・play (おどけ) (大胆な服・ふれあい. 段 2 の 3 つ目) も同じ足し算の形. 自分から着る服の上限 (wardrobe.comfort) は段で切らない
- neat (きれい好き)・carer (世話焼き. 0〜1 の値も中心を持つ足し算の形) (家事・世話焼き. 段 2 の 4 つ目)
- 残りの値 (absence・jealousy・grudge・reply・reply_spread・punctual・gift・money・greed・repay・savings・reason・poker・heat・cold・
  outdoorsy・manners・pride) も同じ足し算の形 (中心は 28 性格の平均). 性格に書いていないことのある値 (reply_spread・pride) も個人の値が出る
- 性格は平均を少し寄せるだけで, 同じ性格の中の散らばりが性格のあいだより大きい / 性格の並びの向きは平均では保つ
- 全体の平均は変わらない (性格の値の平均のまわり) / 同じキャラは毎回同じ / 同じ性格でも正反対の人が出る
- キャラの定義の person.<値> があればそちら / テストの時計 (traitvar.ON = False) では性格の値のまま
- 出先で声をかけてくる (street) もプリセットを直接読まず, 個人の値を通す
くじは式から (セーブを書かない).

    python tools/test_person_approach.py
"""
import os
import shutil
import statistics as stats
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from core import engine, store, traitvar  # noqa: E402


def main():
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("個人の値")
        base = app.char(app.settings["active_character"])
        pids = sorted(app.personas)
        for key in [k for k in traitvar.PERSONAL if "." not in k and (k in traitvar.PERSONAL_DEFAULT or any(
                k in (p.get("traits") or {}) for p in app.personas.values()))]:          # traits の 1 つの値 (入れ子・表の値は下で)
            dflt = traitvar.PERSONAL_DEFAULT.get(key, 0.0)
            raw = {p: float((app.personas[p].get("traits") or {}).get(key, dflt)) for p in pids}
            tol = 0.3 * stats.pstdev(raw.values()) + 0.01
            fix = round(sum(traitvar.PERSONAL[key][2:4]) / 2.0 + 0.123, 3)
            by = {p: [app.traits(dict(base, id="pa_%s_%03d" % (p, i), persona_id=p))[key] for i in range(150)] for p in pids}
            allv = [x for v in by.values() for x in v]
            m_raw, m_new = stats.mean(raw.values()), stats.mean(allv)
            assert abs(m_new - m_raw) < tol, (key, m_raw, m_new)
            between = stats.pstdev([stats.mean(v) for v in by.values()])
            within = stats.mean(stats.pstdev(v) for v in by.values())
            assert within > 1.5 * between, (key, within, between)
            lo_p, hi_p = min(pids, key=lambda p: raw[p]), max(pids, key=lambda p: raw[p])
            hi2 = sorted(pids, key=lambda p: raw[p])[-2]           # 飛び抜けた 1 性格 (savings の ojousama 4.0) に引っ張られないよう 2 番目と比べる
            hi_mean = stats.mean(by[hi2])
            assert hi_mean > stats.mean(by[lo_p]), (key, "性格の並びの向きは平均では保つ")
            share = sum(1 for x in by[lo_p] if x > hi_mean) / len(by[lo_p])
            assert share > 0.02, (key, share)
            lo, hi = traitvar.PERSONAL[key][2:4]
            assert all(lo <= x <= hi for x in allv), key
            print("%s 平均: 性格の値 %.3f → 個人の値 %.3f / 散らばり あいだ %.3f < 中 %.3f / いちばん低い %s の %.0f%% が 2 番目に高い %s の平均より上"
                  % (key, m_raw, m_new, between, within, lo_p, 100 * share, hi2))
            # 同じキャラは毎回同じ・定義で直せる
            c = dict(base, id="same_one", persona_id=hi_p)
            a1 = app.traits(c)[key]
            app.__dict__.pop("_traits_var", None)
            assert app.traits(c)[key] == a1
            c2 = dict(c, person={key: fix})
            assert app.traits(c2)[key] == fix
            assert app.traits(dict(c2, person={}))[key] == a1
            # テストの時計では性格の値のまま (書いていない値は書いていないまま)
            traitvar.ON = False
            try:
                assert app.traits(c).get(key, dflt) == raw[hi_p]
            finally:
                traitvar.ON = True
        # 自分から着る服の上限は連続値 (恥じらいが低いほど・機嫌がいいほど上がる. 段で切らない)
        W = app.wardrobe
        cs = []
        for m in (-6.0, -2.0, 0.0, 2.0, 3.0, 6.0):
            cc = dict(base, id="cm", person={"modesty": m})
            cs.append(W.comfort(cc, {"params": {"mood": 55}}))
        assert cs == sorted(cs, reverse=True) and len(set(cs)) == len(cs), cs
        assert W.comfort(cc, {"params": {"mood": 80}}) > W.comfort(cc, {"params": {"mood": 40}})
        assert W.show_cap(cc, {"params": {"mood": 55, "heart": 60}}) == W.comfort(cc, {"params": {"mood": 55}}) + 1
        assert W.show_cap(cc, {"params": {"mood": 55, "heart": 40}}) == round(W.comfort(cc, {"params": {"mood": 55}}) + 0.5, 3)
        print("自分から着る服の上限:", cs)
        # 入れ子の値 (rate.loneliness など) と, 性格 ID の表の値 (見立て・記念日・率直さ・励まし・返事の型の好み): 同じく個人の値が主
        from core import anniv, msgreply, stance

        def spread(name, f):
            by = {p: [f(dict(base, id="pn_%s_%03d" % (p, i), persona_id=p)) for i in range(120)] for p in pids}
            between = stats.pstdev([stats.mean(v) for v in by.values()])
            within = stats.mean(stats.pstdev(v) for v in by.values())
            assert within > 1.5 * between, (name, within, between)
            return within / between if between else float("inf")
        nested = [k for k in traitvar.PERSONAL if k.split(".")[0] in traitvar.NESTED]
        assert len(nested) == 10
        got = {k: spread(k, lambda c, k=k: app.traits(c)[k.split(".")[0]][k.split(".")[1]]) for k in nested}
        cc = dict(base, id="pn_x", persona_id=pids[0], person={"rate.loneliness": 1.77})
        assert app.traits(cc)["rate"]["loneliness"] == 1.77
        tabs = {"regard_bias": lambda c: app.regard.reading(c)[0], "regard_sure": lambda c: app.regard.reading(c)[1],
                "anniv_care": anniv.Anniv.care_k, "candor": lambda c: stance.candor(app, c),
                "cheer": app.phonetalk.cheer_pref, "taste.curt": lambda c: msgreply.taste_of(c)["curt"],
                "taste.tease": lambda c: msgreply.taste_of(c)["tease"]}
        got.update({k: spread(k, f) for k, f in tabs.items()})
        assert stance.candor(app, dict(cc, person={"candor": -0.9})) == -0.9
        traitvar.ON = False
        try:
            assert msgreply.taste_of(dict(base, persona_id="itazura"))["tease"] == 10 and anniv.Anniv.care_k(dict(base, persona_id="cool")) == 0.5
        finally:
            traitvar.ON = True
        print("入れ子・表の値 (中 ÷ あいだ):", ", ".join("%s %.1f" % (k, v) for k, v in got.items()))
        # street は app.traits を通す
        src = open(os.path.join(ROOT, "core", "street.py"), encoding="utf-8").read()
        assert 'get("traits", {}).get("approach"' not in src and 'get("traits") or {}).get("caution"' not in src
        print("毎回同じ・定義で直せる・テストの時計では性格の値・出先の声かけも個人の値: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
