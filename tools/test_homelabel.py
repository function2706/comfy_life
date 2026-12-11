"""相手の家にいる場面の場所の呼び名 (F31): 一時データ, 画像生成なし.

確かめること:
1. 相手が自分の家にいる場面 (あなたが来ている host・相手の家に泊まる stay・寝込み sick・頼まれごと favor・「今から家においで」の
   待ち wait_scene) の location が「自宅」ではなく, 地図の相手の家と同じ「〇〇の家」. 同居していれば「あなたの家」.
2. 相手の家で褒めたときの記録 (ログ) の場所も「〇〇の家」.
3. セリフの {location}: ナレーション「（…）」は「〇〇の家」, 相手自身の言葉 (「」・📱『』) では「家」.

重さ: App を 1 回作る. 数秒.

    python tools/test_homelabel.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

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
        A = "hina"
        ch, st = app.char(A), app.state(A)
        name = ch["name"]
        her = "%sの家" % name
        B = app.bonds
        B.set_stage(A, "visit")
        app.set_params({"affection": 70, "trust": 60, "mood": 60, "energy": 80, "health": 90}, A)
        now = time.time()
        dt = datetime.fromtimestamp(now)
        base = {"activity": "work", "label": "仕事中", "location": "会社", "away": True, "outing": True, "asleep": False, "busy": True}

        # ---- 1. 各場面
        B.start(A, "visit", now)
        sc = app.scene_at(ch, st, dt)
        assert sc["location"] == her, ("相手の家に来ている", sc)
        assert app.athome.host_scene(ch, dict(base), now)["location"] == her
        w = B.with_rec()
        w.update(stay=True, until=now + 12 * 3600)
        assert app.stay.scene(ch, dict(base), now)["location"] == her, "相手の家に泊まる"
        assert app.stay.scene(ch, dict(base, asleep=True), now)["location"] == her, "泊まっていて寝ている"

        # ---- 2. 褒めた記録の場所
        w.pop("stay", None)
        r = app.act("praise", A)
        assert r["entry"]["location"] == her, ("記録の場所", r["entry"].get("location"))
        B.end(go_home=False)

        st["ill"] = {"level": 1, "until": now + 86400}
        assert app.care.sick_scene(ch, st, dict(base), now)["location"] == her, "寝込み"
        st.pop("ill")
        x = {"cid": A, "ask_now": True, "status": "set", "made": now - 60, "t": now + 3600}
        all0 = app.appoint.all
        app.appoint.all = lambda: [x]
        app.appoint.grace = lambda y: now + 7200
        assert app.appoint.wait_scene(ch, dict(base), now)["location"] == her, "今から家においで の待ち"
        app.appoint.all = all0
        app.favor_scene({"cid": A, "kind": "clean", "label": "大掃除の手伝い", "h": 2}, "（手伝いに来た）", now, True)
        assert app.state(A)["override"]["location"] == her, "頼まれごと"
        app.state(A)["override"] = None

        # 同居なら, あなたの家
        B.set_stage(A, "live")
        st["ill"] = {"level": 1, "until": now + 86400}
        assert app.care.sick_scene(ch, st, dict(base), now)["location"] == "あなたの家", "同居の寝込み"
        st.pop("ill")
        B.set_stage(A, "visit")

        # ---- 3. セリフの {location}
        sc = dict(base, location=her)
        assert app.format_text("（{name}は今、{location}にいる）", ch, sc, dt) == "（%sは今、%sにいる）" % (name, her)
        assert app.format_text("📱『{fp}はいま{location}です』", ch, sc, dt).endswith("はいま家です』")
        assert app.format_text("「{location}にいるよ」", ch, sc, dt) == "「家にいるよ」"
        assert app.format_text("「{location}にいるよ」", ch, dict(base, location="公園"), dt) == "「公園にいるよ」"
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
