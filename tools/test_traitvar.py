"""性格の値の個体差 (A60. core/traitvar.py・engine.App.traits).

全性格 × 全キャラ × 全値で揺れが決まった幅に収まる・起動し直しても同じ・片側の幅が性格どうしの幅の 1/3 未満・
隣り合う性格の並びがほぼ保たれる・プリセットは書き換えない・性格が替われば作り直す・季節の暑がり寒がりも同じ揺れ・
切れば性格の値ちょうど.

    python tools/test_traitvar.py
"""
import collections
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from core import engine, season, store, traitvar as TV  # noqa: E402

CIDS = ["c%03d" % i for i in range(60)]
# 個人の値で, 書いていない性格にも足されるもの (書いていない 1 つの値・入れ子の値. F35)
ADDED = set(TV.PERSONAL_DEFAULT) | {k for k in TV.PERSONAL if k.split(".")[0] in TV.NESTED}


def flat(tr):
    out = {}
    for k, v in tr.items():
        if isinstance(v, dict):
            out.update({k + "." + k2: v2 for k2, v2 in v.items()})
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            out[k] = v
    return out


def main():
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        personas = {pid: p for pid, p in app.personas.items() if (p.get("traits") or {})}
        assert len(personas) >= 27
        base = {pid: flat(p["traits"]) for pid, p in personas.items()}
        snap = {pid: repr(p["traits"]) for pid, p in personas.items()}
        wd = TV.widths(app.personas)
        amp = lambda k, v: TV.amp(k, v, wd.get(k, 0.0))      # noqa: E731

        # ---- 1. 幅に収まる・同じ性格でも違う・起動し直しても同じ
        got = {}
        for pid in personas:
            for cid in CIDS:
                v = flat(app.traits({"id": cid, "persona_id": pid}))
                assert set(v) == set(base[pid]) | ADDED, (pid, cid)     # 書いていない個人の値も足す (F35)
                for k, x in v.items():
                    if k in TV.PERSONAL:          # 個人の値が主 (F35. 小さな揺れではない): tools/test_person_approach.py
                        continue
                    b = base[pid][k]
                    assert abs(x - b) <= amp(k, b) + 1e-6, (pid, cid, k, b, x)
                    if k.split(".")[0] in TV.UNIT:
                        assert 0 <= x <= 1, (k, x)
                got[pid, cid] = v
        same = [k for pid in personas for k in base[pid] if amp(k, base[pid][k]) > 0 and k not in TV.PERSONAL
                and len({got[pid, c][k] for c in CIDS}) == 1]
        assert not same, "揺れない値: %s" % same[:5]
        assert app.traits({"id": "c001", "persona_id": "genki"})["chrono"] == personas["genki"]["traits"]["chrono"], "chrono は lifetype が持つ"
        assert all(snap[pid] == repr(p["traits"]) for pid, p in personas.items()), "プリセットは書き換えない"
        app2 = engine.App()
        assert all(flat(app2.traits({"id": c, "persona_id": pid})) == got[pid, c] for pid in personas for c in CIDS[:10]), "起動し直しても同じ"
        print("幅と再現: OK (%d 性格 × %d 人)" % (len(personas), len(CIDS)))

        # ---- 2. 性格が支配的: 片側の揺れは性格どうしの幅の 1/3 未満. 隣り合う性格の並びはほぼ保たれる
        vals = collections.defaultdict(dict)          # 中身を持たない性格は既定 (1 / drift は 0) として並べる
        for k in wd:
            for pid, b in base.items():
                if k in b or "." in k:
                    vals[k][pid] = b.get(k, TV.SUB_DEFAULT.get(k.split(".")[0], 1.0))
        flips, pairs, worst = 0, 0, {}
        for k, by in vals.items():
            lv = sorted(set(by.values()))
            if len(lv) < 2 or k in TV.PERSONAL:       # 個人の値が主の値は, 性格の並びを保たない (それが狙い)
                continue
            width = lv[-1] - lv[0]
            assert abs(width - wd[k]) < 1e-9, (k, width, wd[k])
            a = max(amp(k, v) for v in lv)
            assert a < width / 3, (k, a, width)
            for lo, hi in zip(lv, lv[1:]):
                plo = [p for p, v in by.items() if v == lo]
                phi = [p for p, v in by.items() if v == hi]
                n = f = 0
                if k.split(".")[0] in TV.SKIP:
                    continue
                for c in CIDS:
                    for p1 in plo:
                        for p2 in phi:
                            n += 1
                            c2 = CIDS[(CIDS.index(c) + 7) % len(CIDS)]
                            f += got[p1, c].get(k, lo) > got[p2, c2].get(k, hi)
                flips, pairs = flips + f, pairs + n
                worst[k, lo, hi] = (f / n, (hi - lo) / max(amp(k, lo), amp(k, hi)))
        rate = flips / pairs
        # 差が揺れの幅より小さい隣どうし (0.05 刻みなど. もともとほぼ同じ性格) は入れ替わってよい. 差が幅以上なら, まず入れ替わらない
        near = max(f for f, r in worst.values() if r < 1)
        mid = max(f for f, r in worst.values() if 1 <= r < 1.5)
        far = max(f for f, r in worst.values() if r >= 1.5)
        assert rate < 0.05 and mid < 0.1 and far < 0.03, (rate, mid, far)
        print("性格が支配的: OK (隣り合う性格の入れ替わり 全体 %.1f%%. 差が揺れの幅未満 最大 %.0f%% / 幅の 1〜1.5 倍 %.0f%% / 1.5 倍以上 %.0f%%)"
              % (100 * rate, 100 * near, 100 * mid, 100 * far))

        # ---- 3. 覚えておく・性格が替われば作り直す・季節の暑がり寒がりも同じ揺れ
        cid = app.settings["active_character"]
        char = app.chars[cid]
        t1 = app.traits(char)
        assert app.traits(char) is t1, "覚えておく"
        other = next(pid for pid in personas if pid != char.get("persona_id"))
        old = char["persona_id"]
        char["persona_id"] = other
        t2 = app.traits(char)
        assert set(flat(t2)) == set(base[other]) | ADDED and t2 is not t1, "性格が替われば作り直す"
        char["persona_id"] = old
        ot = app.personas[old]["traits"]          # 小さな揺れの値で (多くは個人の値が主. 1〜3 性格だけの入れ子の値 rate.sleepiness は揺れのまま)
        app.personas[old] = dict(app.personas[old], traits=dict(ot, rate=dict(ot.get("rate") or {}, sleepiness=1.5)))
        assert abs(app.traits(char)["rate"]["sleepiness"] - 1.5) <= 1.5 * TV.MULT + 1e-6 and app.traits(char) is not t1, "プリセットが替われば作り直す"
        sn = season.sense(app, char)
        tr = app.traits(char)
        assert all(sn[k] == round(float(tr.get(k, 1.0)), 3) for k in sn), "季節の揺れは二重にしない"
        a, b = ({"id": c, "persona_id": "genki"} for c in ("x1", "x2"))
        assert season.sense(app, a) != season.sense(app, b)

        # ---- 4. 切れば性格の値ちょうど
        TV.ON = False
        try:
            assert app.traits({"id": "c001", "persona_id": "genki"}) is personas["genki"]["traits"]
        finally:
            TV.ON = True
        print("覚えておく・作り直す・季節・切る: OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL OK")


if __name__ == "__main__":
    main()
