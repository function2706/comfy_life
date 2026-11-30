"""頼まれごとの手伝い: 対面の記録・画像と, 早く着いたときの知らせ (一時データ, 画像生成なし).
- 会えて手伝いに取りかかると, 相手の記録に「一緒に取りかかった」場面が残る (離れている扱いでない. 画像を作る対象). 相手は手伝いをして家にいる
- 手伝いから戻ると, 終えた場面も相手の記録に残る
- 約束の場所に早く着くと「時間まで待つ」と知らせる (時刻になれば会える)

    python tools/test_favor_scene.py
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

fix_noon(engine)


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        app.bonds.set_stage(cid, "contact")
        A, E = app.appoint, app.earn
        now = time.time()

        def favor(kind="clean", t=None, label="大掃除の手伝い"):
            f = {"id": "f%d" % random.randint(0, 10 ** 9), "cid": cid, "kind": kind, "label": label, "h": 3.0, "tire": 20,
                 "t": now, "until": now + 3 * 86400}
            E.favors().append(f)
            x = {"id": "a%d" % random.randint(0, 10 ** 9), "cid": cid, "place": "home:" + cid, "do": "_favor", "by": "her",
                 "status": "set", "made": now, "favor": f["id"], "fkind": kind, "label": f["label"], "t": t or now}
            f["appoint"] = x["id"]
            A.all().append(x)
            return f, x

        # ---- 会えて取りかかる: 相手の記録に場面が残る. 戻ると終えた場面も
        f, x = favor()
        n0 = len(app.log(cid))
        A._meet(x, now)
        e = app.athome.start(cid, now)["entry"]
        assert e and e["action"] == "_favor" and not e.get("apart") and "cleaning" in e["pos"], e
        assert st["override"]["activity"] == "favor" and app.presence.rec()["mode"] == "none"
        app.athome.live(cid, now + 3.2 * 3600)
        app.bonds.end(go_home=False)
        ends = [x_ for x_ in app.log(cid)[n0:] if x_["action"] == "_favor"]
        print("手伝いの場面:", [x_["text"] for x_ in ends])
        assert len(ends) == 2 and "終えた" in ends[1]["text"] and (st.get("override") or {}).get("activity") != "favor"

        # ---- 早く着いた: 時間まで待つと知らせる
        f, x = favor(t=now + 3600)
        A.here = lambda place, now_=None: True
        out = []
        A._tick(x, now, out)
        print("早く着いた:", out)
        assert out and "待つ" in out[0] and x["status"] == "set"
        del A.here
        A.all().remove(x)
        E.favors().remove(f)

        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
