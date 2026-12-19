"""話しかけ・連絡・誘いの多さ (traits の approach) を個人の値が主にした (F35 = S120 段 2 の 1 つ目). 一時データ.
- approach = (1 + 0.35 × (性格の値 − 1)) × 個人のくじ (対数正規). 性格は平均を少し寄せるだけで, 同じ性格の中の散らばりが性格のあいだより大きい
- 全体の平均は変わらない (性格の値の平均のまわり) / 同じキャラは毎回同じ / 同じ性格でも正反対の人が出る
- キャラの定義の person.approach があればそちら / テストの時計 (traitvar.ON = False) では性格の値のまま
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
        raw = {p: float((app.personas[p].get("traits") or {}).get("approach", 1)) for p in pids}
        by = {p: [app.traits(dict(base, id="pa_%s_%03d" % (p, i), persona_id=p))["approach"] for i in range(80)] for p in pids}
        allv = [x for v in by.values() for x in v]
        m_raw, m_new = stats.mean(raw.values()), stats.mean(allv)
        assert abs(m_new - m_raw) < 0.05, (m_raw, m_new)
        between = stats.pstdev([stats.mean(v) for v in by.values()])
        within = stats.mean(stats.pstdev(v) for v in by.values())
        assert within > between, (within, between)
        lo_p, hi_p = min(pids, key=lambda p: raw[p]), max(pids, key=lambda p: raw[p])
        hi_mean = stats.mean(by[hi_p])
        share = sum(1 for x in by[lo_p] if x > hi_mean) / len(by[lo_p])
        assert share > 0.03, share
        print("平均: 性格の値 %.3f → 個人の値 %.3f / 散らばり あいだ %.3f < 中 %.3f / いちばん控えめな %s の %.0f%% が いちばん話しかける %s の平均より上"
              % (m_raw, m_new, between, within, lo_p, 100 * share, hi_p))
        # 同じキャラは毎回同じ・定義で直せる
        c = dict(base, id="same_one", persona_id=hi_p)
        a1 = app.traits(c)["approach"]
        app.__dict__.pop("_traits_var", None)
        assert app.traits(c)["approach"] == a1
        c2 = dict(c, person={"approach": 0.42})
        assert app.traits(c2)["approach"] == 0.42
        assert app.traits(dict(c2, person={}))["approach"] == a1
        # テストの時計では性格の値のまま
        traitvar.ON = False
        try:
            assert app.traits(c)["approach"] == raw[hi_p]
        finally:
            traitvar.ON = True
        # street は app.traits を通す
        src = open(os.path.join(ROOT, "core", "street.py"), encoding="utf-8").read()
        assert 'get("traits", {}).get("approach"' not in src and 'get("traits") or {}).get("caution"' not in src
        print("毎回同じ・定義で直せる・テストの時計では性格の値・出先の声かけも個人の値: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
