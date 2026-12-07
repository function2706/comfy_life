"""店での飲食 (S75 = A70) の確認 (一時データ, 画像生成なし).
- 一人の外食: 店に入る → (混んでいれば待つ) → 注文 → 出てくるまで → 食べる → 会計. 入った瞬間には食べていない・払っていない
- 途中で出る: 注文前は払わない / 料理を待っている間は払って食べていない / 食べている途中は食べた分だけ (3 割以上)
- 混み具合: 食事どき (昼) は朝より待ちやすく長い. 注文を選ばないままなら, おまかせ
- 一人の外食の途中は, ほかの一人のことを始められない (止める言葉は「店を出る」)
- 一緒の外食: 着いた時点では食べていない・相手のお腹も増えていない・払っていない. 席に着くと相手が自分の注文を言い,
  「同じもの」が選べる. 料理が来た記録. 食べ終えたら, あなたの食事・相手のお腹・費用の分担の割合で実際の値段を払う
- 一緒の外食の途中でお出かけが終わった: 頼んでいれば払い, 食べていない
- 閉じていた間 (お出かけ中に閉じた): 最後の心拍まで進み, 残りはそこで店を出た
- カフェも同じ流れ (あなたも口にする)

    python tools/test_dine.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import dine as dine_mod, engine, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(75)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        B, L, D, P = app.body, app.life, app.dine, app.presence
        b = B.rec()

        def go(place):
            if P.rec().get("mode") != "none":
                P.back()
            P.rec().pop("dine", None)
            app.solo.start("out", place=place)
            assert app.geo.where() == place

        def run_to(stage, t):
            """その段になるまで時刻を進める. 進めた時刻を返す."""
            for _ in range(200):
                d = D.rec()
                if not d or d["stage"] == stage:
                    return t
                t = max(t + 60, (d.get("next") or t) + 1) if d["stage"] != "order" else t + 60
                D.tick(t)
            raise AssertionError("段が進まない: %s" % D.rec())

        # ---- 1. 一人の外食: 入った瞬間には食べていない → 注文 → 出てくる → 食べる → 会計
        L.player_state()["money"] = 50000
        go("ramen")
        b["satiety"] = 20.0
        n0, m0 = len(b["meals"]), L.player_state()["money"]
        r = B.eat("out", "")
        t = time.time()
        assert D.rec() and len(b["meals"]) == n0 and L.player_state()["money"] == m0, "入った瞬間に食べている・払っている"
        assert app.doing_now()["kind"] == "dine" and "店を出る" in app.blocked("solo"), app.blocked("solo")
        try:
            app.solo.start("walk", place="ramen")
            raise AssertionError("外食の途中にほかの一人のことが始まった")
        except ValueError:
            pass
        t = run_to("order", t)
        v = D.view(t)
        assert v["stage"] == "order" and len(v["menu"]) == 3, v
        try:
            D.order("nope", t)
            raise AssertionError("メニューにない品が頼めた")
        except ValueError:
            pass
        D.order("tanmen", t)
        assert D.rec()["stage"] == "food" and len(b["meals"]) == n0, "頼んだだけで食べている"
        t = run_to("eat", t)
        assert len(b["meals"]) == n0 and L.player_state()["money"] == m0
        d = D.rec()
        s_a = b["satiety"]
        B.step(d["t"] + d["eat_min"] * 30, 0.0, "here")
        s_mid = b["satiety"]
        assert s_a < s_mid and len(b["meals"]) == n0, ("食べている間に少しずつお腹に入る", s_a, s_mid)
        D.tick(d["next"] + 1)
        assert not D.rec() and len(b["meals"]) == n0 + 1 and b["meals"][-1]["label"] == "野菜たっぷりタンメン", b["meals"][-1]
        assert b["satiety"] > s_mid and not b.get("fill"), (s_mid, b["satiety"], b.get("fill"))
        assert b["satiety"] > 50 and L.player_state()["money"] < m0, (b["satiety"], L.player_state()["money"])
        assert any(x["c"] == "eatout" for x in app.kakeibo.rec()["raw"])
        assert app.doing_now() is None, "食べ終えたら, ほかのことができる"
        print("一人の外食: OK | %s → 待ち %.0f分 → タンメン → 食べて %d円" % (r["text"], d.get("wait", 0), m0 - L.player_state()["money"]))

        # ---- 2. 途中で出る
        def enter():
            go("family")
            B.eat("out", "")
            return time.time()
        # 注文前: 払わない・食べていない
        t = enter()
        n0, m0 = len(b["meals"]), L.player_state()["money"]
        lv = D.leave(t + 30)
        assert not D.rec() and len(b["meals"]) == n0 and L.player_state()["money"] == m0, lv
        # 料理を待っている間: 払って, 食べていない
        t = run_to("order", enter())
        D.order("hamburg_f", t)
        lv = D.leave(t + 60)
        assert len(b["meals"]) == n0 and L.player_state()["money"] < m0 and "頼んだ分の" in lv["text"], lv
        # 食べている途中 (半分): 食べた分だけ
        m0 = L.player_state()["money"]
        t = run_to("order", enter())
        D.order("hamburg_f", t)
        t = run_to("eat", t)
        d = D.rec()
        b["satiety"] = 10.0
        lv = D.leave(t + d["eat_min"] * 30)
        assert len(b["meals"]) == n0 + 1 and "途中で店を出た" in lv["text"], lv
        assert 10.0 < b["satiety"] < 10.0 + 62 * 0.75, b["satiety"]
        # 移動したら (店にいない), 食べずに出たことになる
        t = run_to("order", enter())
        P.back()
        out = D.tick(t + 60)
        assert not D.rec() and out and out[0].get("ended"), out
        print("途中で出る: OK | 注文前は払わない / 待っている間は払う / 半分で出たら半分 / 移動したら出た")

        # ---- 3. 混み具合: 昼は朝より待ちやすく長い. 選ばないままなら おまかせ
        ph = app.phase_at
        waits = {}
        for pid in ("morning", "noon"):
            app.phase_at = lambda dt, pid=pid: {"id": pid, "label": pid}
            ws = [D.seat_wait("family", time.time()) for _ in range(400)]
            waits[pid] = (sum(1 for w in ws if w > 0) / 400.0, sum(ws) / 400.0)
        app.phase_at = ph
        assert waits["noon"][0] > waits["morning"][0] + 0.3 and waits["noon"][1] > waits["morning"][1] * 2, waits
        assert max(D.seat_wait("family", time.time()) for _ in range(300)) <= dine_mod.SEAT_MAX
        t = run_to("order", enter())
        D.tick(t + dine_mod.ORDER_MAX + 1)
        d = D.rec()
        assert d["stage"] == "food" and d["me"] and d.get("auto"), d
        D.leave(t + dine_mod.ORDER_MAX + 2)
        print("混み具合: OK | 朝 待つ %.0f%%・平均 %.1f分 / 昼 待つ %.0f%%・平均 %.1f分 | 選ばないと おまかせ" % (
            waits["morning"][0] * 100, waits["morning"][1], waits["noon"][0] * 100, waits["noon"][1]))
        P.back()

        # ---- 4. 一緒の外食: 着いた時点では食べていない. 相手の注文・同じもの・料理が来た・食べ終えて会計
        cid = "hina"
        app.bonds.set_stage(cid, "live")
        st = app.state(cid)
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, dd: dict(sched(c, dd), away=False, busy=False, asleep=False)

        def pair(aid="eat_out", place="ramen"):
            for _ in range(30):
                st["override"], st["cooldowns"] = None, {}
                P.rec().pop("dine", None)
                L.player_state()["money"] = 50000
                app.set_params({"affection": 80, "mood": 70, "energy": 80, "trust": 70, "satiety": 30}, cid)
                r = app.act(aid, cid, opts={"place": place} if aid == "eat_out" else {})
                if not r.get("refused") and D.rec():
                    return r
            raise AssertionError("一緒に入れない")

        n0 = len(b["meals"])
        led0 = len(app.kakeibo.rec()["raw"])
        r = pair()
        t = time.time()
        sat_her = st["params"]["satiety"]
        assert len(b["meals"]) == n0 and "を食べた" not in r["entry"]["text"], r["entry"]["text"]
        assert sat_her <= 31, "相手のお腹が着いた時点で増えている (%s)" % sat_her
        assert not any(x["c"] == "eatout" for x in app.kakeibo.rec()["raw"][led0:]), "着いた時点で払っている"
        assert D.rec()["with"] == cid and st["override"]["label"] in (dine_mod.STAGE_LABEL["seat"], dine_mod.STAGE_LABEL["order"])
        assert app.doing_now() is None, "一緒のときは, ほかのコマンドも使える"
        until0 = st["override"]["until"]
        t = run_to("order", t)
        d = D.rec()
        assert d["her"], d
        assert any(dine_mod.LINES["dine.order"].split("{")[0] in e["text"] or d["her"]["name"] in e["text"] for e in app.log(cid)[-3:]), \
            [e["text"] for e in app.log(cid)[-3:]]
        D.order(None, t, how="same")
        assert D.rec()["me"]["id"] == D.rec()["her"]["id"]
        t = run_to("eat", t)
        assert app.log(cid)[-1]["action"] == "_dine_served" and "来た" in app.log(cid)[-1]["text"], app.log(cid)[-1]["text"]
        assert "eating" in st["override"]["pos"], st["override"]["pos"]
        d = D.rec()
        money0, her0 = L.player_state()["money"], L.her_money(st)["a"]
        assert [f["src"] for f in st.get("fill") or []] == ["dine"] and st["fill"][0]["until"] == round(d["next"], 1), st.get("fill")
        D.tick(d["next"] + 1)
        e = app.log(cid)[-1]
        assert not D.rec()
        assert len(b["meals"]) == n0 + 1 and b["meals"][-1]["where"] == "ramen", b["meals"][-1]
        assert st["params"]["satiety"] > sat_her + 20, (sat_her, st["params"]["satiety"])
        paid = (money0 - L.player_state()["money"]) + (her0 - L.her_money(st)["a"])
        total = d["me"]["price"] + d["her"]["price"]
        assert paid == total, (paid, total, e["text"])
        assert e["action"] == "_dine_done" and ("円" in e["text"]), e["text"]
        assert st["override"]["label"] == d["ov0"]["label"] and st["override"]["until"] >= max(d["ov0"]["until"], d["next"] + 600) - 1 and until0 >= d["ov0"]["until"], (st["override"].get("label"), d["ov0"], st["override"]["until"], until0)
        print("一緒の外食: OK |", " / ".join(x["text"].replace("\n", " ") for x in app.log(cid)[-3:]))

        # ---- 5. 一緒の外食の途中でお出かけが終わった: 頼んでいれば払い, 食べていない
        n0 = len(b["meals"])
        pair()
        t = run_to("order", time.time())
        D.order(None, t, how="auto")
        money0, her0 = L.player_state()["money"], L.her_money(st)["a"]
        st["override"] = None
        out = D.tick(t + 120)
        assert not D.rec() and len(b["meals"]) == n0, out
        assert (money0 - L.player_state()["money"]) + (her0 - L.her_money(st)["a"]) > 0, "頼んだ分を払っていない"
        print("途中でお出かけが終わった: OK |", out[0]["text"] if out else "")

        # ---- 6. 閉じていた間: 最後の心拍まで進み, 残りはそこで店を出た
        n0 = len(b["meals"])
        pair()
        d = D.rec()
        beat = time.time()
        P.rec()["beat"] = beat
        res = app.outdoor.check_gap(beat + 6 * 3600)
        assert not D.rec(), "閉じていたのに店に残っている"
        out_ate = [x for x in b["meals"][n0:] if x["how"] == "out"]     # 閉じていた間の別の時刻の食事 (店を出たあと) は数えない
        assert not out_ate, ("食べる前に閉じたのに店で食べている", out_ate, d)
        print("閉じていた間: OK |", (res or {}).get("text", "")[:80].replace("\n", " "))

        # ---- 7. カフェも同じ流れ (あなたも口にする)
        n0 = len(b["meals"])
        pair("cafe")
        assert D.rec()["place"] == "cafe" and len(b["meals"]) == n0
        t = run_to("order", time.time())
        assert any(m["id"] == "coffee" for m in D.view(t)["menu"])
        D.order("coffee", t)
        t = run_to("eat", t)
        D.tick(D.rec()["next"] + 1)
        assert len(b["meals"]) == n0 + 1 and b["meals"][-1]["label"] == "コーヒー", b["meals"][-1]
        print("カフェ: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
