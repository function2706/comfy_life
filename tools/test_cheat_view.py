"""詳しい状態 (チート, engine.cheat_view) の確認 (一時データ, 画像生成なし).
- 離れていても見える. 判定に使う値 (値と向かう先・会ってもらえるか・連絡の重みと線・電話に出る見込み・愛着・性格) がそろっている
(以前は tools/test_settle.py の終わりにあった. 連絡しすぎの精算をなくしたので分けた)

    python tools/test_cheat_view.py
"""
import os
import random
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(3)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("詳しい状態")
        cid = app.settings["active_character"]
        st = app.state(cid)
        app.bonds.set_stage(cid, "contact")
        st["params"].update(affection=20, trust=50, mood=60)
        v = app.cheat_view(cid)
        assert any(x["id"] == "affection" and x["v"] == 20 for x in v["params"])
        assert any(x["id"] == "mood" and x["target"] is not None for x in v["params"]), "機嫌の向かう先"
        assert "誘いは断られる" in v["bond"]["会ってもらえるか"], v["bond"]
        assert {"24時間の連絡（重み）", "「多い」と言われる線", "電話に出る見込み"} <= set(v["contact"]), v["contact"]
        assert v["attach"] and "traits" in v
        print("詳しい状態:", v["bond"]["会ってもらえるか"], v["contact"])
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
