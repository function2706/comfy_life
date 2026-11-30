"""内職の印 (一時データ, 画像生成なし).
- 画面の側の印 (ピクロスの×・？・旗・数独のメモ) は, やりかけと一緒に残り, 再起動・読み込み直しのあとも戻る

    python tools/test_task_marks.py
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
        ps = app.life.player_state()

        # ---- 印が残る
        tk = app.task_start("picross", "mid")
        assert tk["marks"] is None
        app.task_marks(tk["token"], {"xs": ["0,1", "2,3"], "qs": ["4,4"], "flags": [], "memo": {}, "junk": 1})
        app2 = engine.App()
        r = app2.task_resume()
        print("読み込み直したあとの印:", r["marks"])
        assert r["marks"] == {"xs": ["0,1", "2,3"], "qs": ["4,4"], "flags": [], "memo": {}}

        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
