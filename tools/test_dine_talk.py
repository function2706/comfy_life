"""F45: 外食で料理が来る前の「料理の話をする」が, 食べている場面 (meal=out) にならない (一時データ, 画像生成なし).

店にいるあいだの条件の値 meal は, 食事の途中の判定 body.meal_state が「店で食べている」(kind=eat・src=dine) と言うあいだだけ out.
1. 入るまで待つ (seat)・注文 (order)・料理を待つ (food) は none → 「料理の話をする」は押せない
2. 食べている (eat) の段で, 食べ終える時刻の前は out → 押せる. 出る反応は外食の分
3. 食べ終えた (外食の記録が無い) あとも店に残っているあいだは none
4. 別の人との外食の記録があっても, この人は none
5. 店にいなければ (spot が eat でない), 外食の記録があっても out にしない
数秒〜20 秒 (App 1 つ. くじは回さない).

    python tools/test_dine_talk.py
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
    random.seed(45)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        L, D, P = app.life, app.dine, app.presence
        cid = "hina"
        app.bonds.set_stage(cid, "live")
        char, st = app.chars[cid], app.state(cid)
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, dd: dict(sched(c, dd), away=False, busy=False, asleep=False)

        def pair():
            for _ in range(30):
                st["override"], st["cooldowns"] = None, {}
                P.rec().pop("dine", None)
                L.player_state()["money"] = 50000
                app.set_params({"affection": 80, "mood": 70, "energy": 80, "trust": 70, "satiety": 30}, cid)
                r = app.act("eat_out", cid, opts={"place": "ramen"})
                if not r.get("refused") and D.rec():
                    return
            raise AssertionError("一緒に入れない")

        def ctx_at(t):
            return app.context(char, st, datetime.fromtimestamp(t))

        def talk_ok(t):
            st["cooldowns"] = {}
            return bool(app.available(char, st, datetime.fromtimestamp(t)).get("food_talk", {}).get("ok"))

        def run_to(stage, t):
            for _ in range(200):
                d = D.rec()
                if not d or d["stage"] == stage:
                    return t
                t = max(t + 60, (d.get("next") or t) + 1) if d["stage"] != "order" else t + 60
                D.tick(t)
            raise AssertionError("段が進まない: %s" % D.rec())

        pair()
        t = time.time()
        seen = []
        for stage in ("seat", "order", "food"):
            t = run_to(stage, t)
            if not D.rec() or D.rec()["stage"] != stage:
                continue                                  # 空いていれば待たずに入る (seat が無い)
            c = ctx_at(t)
            assert c["spot"] == "eat", (stage, c["spot"])
            assert c["meal"] == "none", (stage, c["meal"])
            assert not talk_ok(t), "料理が来る前に「料理の話」が押せる (%s)" % stage
            if stage == "order":
                D.order(None, t, how="same")
            seen.append(stage)
        assert "food" in seen and "order" in seen, seen
        print("料理が来る前: none (%s)" % " / ".join(seen))

        t = run_to("eat", t)
        d = D.rec()
        assert d["stage"] == "eat" and t < d["next"]
        c = ctx_at(t)
        assert c["meal"] == "out", c["meal"]
        assert talk_ok(t)
        r = app.act("food_talk", cid)
        assert r["entry"]["text"], r
        print("食べている: out → 押せる |", r["entry"]["text"].replace("\n", " ")[:60])

        # 別の人との外食の記録: この人は none
        d = D.rec()
        d["with"] = "someone_else"
        assert ctx_at(t)["meal"] == "none"
        d["with"] = cid

        # 店にいない (spot が eat でない) なら, 外食の記録があっても out にしない
        ov = st["override"]
        st["override"] = None
        assert ctx_at(t)["spot"] != "eat" and ctx_at(t)["meal"] != "out"
        st["override"] = ov
        print("別の人の外食 / 店にいない: none")

        # 食べ終えた: 外食の記録が消え, 店に残っていても none
        D.tick(d["next"] + 1)
        assert not D.rec()
        t2 = d["next"] + 60
        c = ctx_at(t2)
        if c["spot"] == "eat":
            assert c["meal"] == "none", c["meal"]
            assert not talk_ok(t2)
            print("食べ終えて店に残っている: none")
        else:
            assert c["meal"] != "out"
            print("食べ終えた: 店を出ている (spot=%s)" % c["spot"])
        print("OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
