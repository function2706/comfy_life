"""ランダムな人のくじ (core/encounters.py の pools. defaults/newface.json. 設定 → ランダムな人のくじ) の確かめ (一時データ. 数秒).

1. 初めての起動で data/newface.json が既定から作られ, 起動データ (boot_view の newface) に出る. id は POOL_IDS と同じ.
2. 既定のタグ: そのほかの特徴は mole under eye (beauty mark は使わない).
3. 新しく作る人 (generate) の外見・服・名前は, どれもくじの元の中から選ばれる (コードに直書きの一覧が残っていない).
4. 画面の保存 (/api/newface) で直すと, 次に作る人に効く. 起動し直しても残る.
   空にした欄は何も付けない. 名前を空にしたときだけ既定の名前から選ぶ. id が空・重なりは断る.
5. 直した欄は「直した既定の書き出し」(defaults_sync.collect) に出る. 直していなければ出ない.

    python tools/test_newface_pool.py
"""
import json
import os
import random
import shutil
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "tools"))
from core import engine, store  # noqa: E402
from core import defaults_sync as ds  # noqa: E402
from core import encounters as E  # noqa: E402
import server  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)
FAILS = []


def check(cond, msg):
    print(("  ok  " if cond else "  NG  ") + msg)
    if not cond:
        FAILS.append(msg)


def tokens(pool):
    return {t.strip() for x in pool for t in x.split(",") if t.strip()}


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        defs = json.load(open(os.path.join(store.DEFAULTS, "newface.json"), encoding="utf-8"))
        print("1. 既定から作る")
        boot = app.boot_view().get("newface") or []        # くじの元は初めて使うとき (起動データ・作る人) に作る
        check(os.path.exists(store.dpath("newface.json")), "data/newface.json ができる")
        check(store.load(store.dpath("newface.json")) == defs, "中身は既定のまま")
        check([o["id"] for o in boot] == list(E.POOL_IDS), "起動データに全部の欄 %s" % [o["id"] for o in boot])
        check(not any(hasattr(E, n) for n in ("NAMES", "HAIR_COLOR", "HAIR_STYLE", "EYES", "EXTRA", "OUTFIT", "OUTING")),
              "コードに直書きの一覧が残っていない")

        print("2. 既定のタグ")
        ex = app.encounters.pool("extra")
        check("mole under eye" in ex and "beauty mark" not in json.dumps(defs), "mole under eye を使い, beauty mark は無い")

        print("3. 作る人はくじの元から")
        P = {k: app.encounters.pool(k) for k in E.POOL_IDS}
        look_ok = tokens(P["hair_color"] + P["hair_style"] + P["eyes"] + P["extra"]) | {"1girl", "solo"}
        bad = []
        for _ in range(200):
            c = app.encounters.generate()
            ts = {t.strip() for t in c["pos"].split(",")}
            if not ts <= look_ok or c["outfit_default"] not in P["outfit"] or c["outfit_outing"] not in P["outing"] \
                    or c["name"] not in P["names"]:
                bad.append((c["name"], c["pos"], c["outfit_default"], c["outfit_outing"]))
        check(not bad, "200 人とも外見・服・名前がくじの元の中 %s" % bad[:2])

        print("4. 画面で直す")
        server.APP = app
        items = json.loads(json.dumps(boot))
        for o in items:
            if o["id"] == "hair_color":
                o["items"] = ["green hair", " aqua hair "]
            elif o["id"] == "extra":
                o["items"] = [""]
            elif o["id"] == "outfit":
                o["items"] = ["school uniform"]
            elif o["id"] == "names":
                o["items"] = []
        r, code = server.call_api("POST", "/api/newface", {}, {"items": items})
        check(code == 200 and [o["id"] for o in r["newface"]] == list(E.POOL_IDS), "保存できる (%s)" % code)
        app2 = engine.App()           # 起動し直す
        hc = app2.encounters.pool("hair_color")
        check(hc == ["green hair", "aqua hair"], "起動し直しても残る (前後の空白は落とす) %s" % hc)
        names = set(next(o for o in defs if o["id"] == "names")["items"])
        seen = set()
        for _ in range(60):
            c = app2.encounters.generate()
            ts = [t.strip() for t in c["pos"].split(",")]
            seen.add(ts[2])
            if ts[2] not in ("green hair", "aqua hair") or set(ts) & tokens(P["extra"]) or c["outfit_default"] != "school uniform" \
                    or c["name"] not in names:
                bad.append(c["pos"])
        check(not bad and seen == {"green hair", "aqua hair"}, "直した髪の色・特徴なし・服・既定の名前 %s" % bad[:2])
        dup = json.loads(json.dumps(items)) + [dict(items[0])]
        r, code = server.call_api("POST", "/api/newface", {}, {"items": dup})
        check(code != 200, "id の重なりは断る (%s)" % code)
        r, code = server.call_api("POST", "/api/newface", {}, {"items": [dict(items[0], id="")]})
        check(code != 200, "id が空は断る (%s)" % code)
        check(app2.encounters.pool("hair_color") == ["green hair", "aqua hair"], "断ったときは変わらない")

        print("5. 直した既定の書き出し")
        got = sorted(e["id"] for e in ds.collect() if e["kind"] == "newface")
        check(got == ["extra", "hair_color", "names", "outfit"], "直した 4 つだけ出る %s" % got)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("NG %d" % len(FAILS) if FAILS else "ALL OK")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
