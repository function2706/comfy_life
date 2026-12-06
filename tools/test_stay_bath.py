"""お泊りの夜 (12/06): お風呂を借りる・相手から勧める・相手もいつもの時間にお風呂へ行く・泊まった朝は起こせる・寝床の声かけ.
core/stay.py の「お風呂」「相手のお風呂」の節. 一時データ, 画像生成なし. 数秒.

  1. 泊まっていない・昼は頼めない. 画面の「頼める」(view の bath_can_ask) = 本当に頼める (bath_ask が通る) を状態ごとに突き合わせ
  2. 頼む → 貸してくれたら入浴中 (solo の bath). 戻ると清潔さが上がる. 入ったあとはもう頼めない
  3. 渋られる → 1 時間は頼めない → 過ぎればまた頼める. 相手が入っている間・寝ている間は頼めない
  4. 相手から勧める (一度だけ) → あとにする → あとで頼めば必ず貸してくれる. 勧めに「借りる」でもすぐ入る
  5. 相手のお風呂: 入浴の時間は泊まっていても入りに行く (一言は一度だけ. あなたの家なら「借りている」). あなたが入っている間は待つ
  6. 起こす: 泊まっているときだけ相手の家でもできる. 寝床の声かけ (stay_bed): 泊まっている夜に出て, 応じると寝る
  7. 開き直し (App を作り直す) でも, 入った・勧めた記録は残る (二度勧めない)

    python tools/test_stay_bath.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import cond, engine, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("お泊りの夜")
        B, S = app.bonds, app.stay
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        night = time.time()       # 「夜」はいまの時刻 (在席はいまで見る). 借りられる時刻の判定は別に確かめて, ここでは夜にする
        noon = night + 60
        real_time = S._bath_time
        assert real_time((today + timedelta(hours=21)).timestamp()) and real_time((today + timedelta(hours=1)).timestamp())
        assert not real_time((today + timedelta(hours=13)).timestamp()) and not real_time((today + timedelta(hours=5)).timestamp())
        S._bath_time = lambda t: t != noon
        B.set_stage(cid, "visit", night - 86400 * 40)
        sched = app.scheduled_scene
        her = {"act": "relax"}          # 相手の予定の場面 (入浴・就寝を差し替えて確かめる)

        def scene(c, d):
            s = sched(c, d)
            if her["act"] == "bath":
                return dict(s, activity="bath", label="入浴中", location="浴室", busy=True, asleep=False, away=False)
            if her["act"] == "sleep":
                return dict(s, activity="sleep", label="就寝中", busy=True, asleep=True, away=False)
            return dict(s, activity="relax", label="くつろいでいる", busy=False, asleep=False, away=False)
        app.scheduled_scene = scene

        def fresh(mode="visit", stay=True):
            if B.with_rec():
                B.end(go_home=False)
            app.presence.declare("none", night)
            app.presence.beat(night)
            her["act"] = "relax"
            st["params"].update(affection=85, trust=80, mood=65)
            st["override"] = None
            app.body.rec()["clean"] = 40.0
            B.start(cid, mode, night - 3600)
            w = B.with_rec()
            w["until"] = night + 12 * 3600
            if stay:
                w["stay"] = {"t": night - 1800}
            B.save()
            return w

        def can(t=night):
            app.presence.beat(t)
            v = S.view(cid, t) or {}
            try:
                r = S.bath_ask(cid, t)
                did = True
            except ValueError:
                r, did = None, False
            return bool(v.get("bath_can_ask")), did, r

        # ---- 1. 頼めるとき = 画面に出るとき
        cases = []
        fresh(stay=False)
        cases.append(("泊まっていない", can(), False))
        fresh()
        cases.append(("昼", can(noon), False))
        fresh()
        her["act"] = "bath"
        cases.append(("相手が入浴中", can(), False))
        fresh()
        her["act"] = "sleep"
        cases.append(("相手が寝ている", can(), False))
        fresh("guest")
        cases.append(("あなたの家", can(), False))
        S.bath_chance = lambda c, s, t: 1.0
        fresh()
        cases.append(("泊まっている夜", can(), True))
        for label, (shown, did, _), want in cases:
            assert shown == did == want, (label, shown, did, want)
        print("頼める = 画面に出る: OK (%s)" % " / ".join("%s %s" % (c[0], "○" if c[2] else "×") for c in cases))

        # ---- 2. 貸してくれる → 入浴中 → 戻ると清潔に. もう頼めない. 来た跡
        w = fresh()
        r = S.bath_ask(cid, night)
        assert r["bath"] and r["started"] == "bath", r
        assert app.presence.rec()["mode"] == "busy" and app.presence.rec()["solo"]["kind"] == "bath"
        print("頼む:", r["entry"]["text"])
        p = app.presence.rec()
        p["solo"]["t"] -= 1800
        p["since"] -= 1800
        c0 = app.body.clean()
        app.come_back()
        assert app.presence.rec()["mode"] != "busy" and app.body.clean() > c0, (app.body.clean(), c0)
        assert B.mode(cid) == "visit", "入っても相手の家にいるまま"
        assert w.get("bathed") and not S.view(cid, night)["bath_can_ask"]
        try:
            S.bath_ask(cid, night)
            raise AssertionError("二度借りられた")
        except ValueError:
            pass
        print("戻る: 清潔 %.0f → %.0f" % (c0, app.body.clean()))

        # ---- 3. 渋られる → 1 時間は頼めない
        S.bath_chance = lambda c, s, t: 0.0
        fresh()
        r = S.bath_ask(cid, night)
        assert not r["bath"] and app.presence.rec()["mode"] != "busy"
        print("渋られる:", r["entry"]["text"])
        assert can(night + 600)[:2] == (False, False), "すぐには頼めない"
        S.bath_chance = lambda c, s, t: 1.0
        assert can(night + 3700)[:2] == (True, True), "1 時間たてば頼める"
        del S.bath_chance

        # ---- 4. 相手から勧める (一度だけ) → あとにする → 頼めば必ず貸す
        got = []
        for _ in range(30):
            w = fresh()
            e = S.live(cid, night)
            got.append(bool(w.get("bath_offer")))
            assert S.live(cid, night + 60) is None or not w.get("bath_offer"), "勧めるのは一度だけ"
            if w.get("bath_offer"):
                offered = e
        assert any(got), got
        print("勧める (%d/30): %s" % (sum(got), offered["text"]))
        w = fresh()
        while not w.get("bath_offer"):
            w = fresh()
            S.live(cid, night)
        assert S.view(cid, night)["bath_offered"]
        r = S.bath_answer(cid, False, night)
        assert not w.get("bath_offer") and app.presence.rec()["mode"] != "busy"
        print("あとにする:", r["entry"]["text"])
        S.bath_chance = lambda c, s, t: 0.0               # 勧めたあとなら, 見込みにかかわらず貸す
        assert S.bath_ask(cid, night + 120)["bath"]
        del S.bath_chance
        w = fresh()
        while not w.get("bath_offer"):
            w = fresh()
            S.live(cid, night)
        r = S.bath_answer(cid, True, night)
        assert r["bath"] and app.presence.rec()["solo"]["kind"] == "bath"
        app.presence.declare("none", night)
        assert S.live(cid, night + 600) is None, "入ったあとは勧めない"

        # ---- 5. 相手のお風呂: 泊まっていても入りに行く. 一言は一度. あなたが入っている間は待つ
        for mode, label in (("visit", "入浴中"), ("guest", "お風呂を借りている")):
            w = fresh(mode)
            w["bath_checked"] = True
            her["act"] = "bath"
            sc = app.scene_at(char, st, datetime.fromtimestamp(night))
            assert sc["activity"] == "bath" and sc["label"] == label and sc["busy"], sc
            e = S.live(cid, night)
            assert e and S.live(cid, night + 60) is None, "一言は一度だけ"
            print("相手のお風呂 (%s): %s" % (mode, e["text"]))
            her["act"] = "relax"
            sc = app.scene_at(char, st, datetime.fromtimestamp(night))
            assert sc["activity"] == "stay", sc
        w = fresh()
        S.bath_chance = lambda c, s, t: 1.0
        S.bath_ask(cid, night)
        del S.bath_chance
        her["act"] = "bath"
        sc = app.scene_at(char, st, datetime.now())
        assert sc["activity"] != "bath", ("あなたが入っている間は待つ", sc)
        app.presence.declare("none", night)
        sc = app.scene_at(char, st, datetime.now())
        assert sc["activity"] == "bath", sc
        print("あなたが入っている間は待つ: OK")

        # ---- 6. 起こす・寝床の声かけ
        w = fresh(stay=False)
        a = app.action("wake")
        assert app.guest_ng(a, cid), "泊まっていなければ起こさない"
        fresh()
        assert app.guest_ng(a, cid) is None, "泊まった朝は起こせる"
        fresh()
        app.phase_at = lambda dt: {"id": "night", "label": "夜", "pos": "", "neg": ""}
        st["params"]["sleepiness"] = 75
        ap = app.presence.find("stay_bed")
        ctx = app.context(char, st, datetime.now())
        assert ctx["staying"] and cond.check(ap["when"], ctx), ap["when"]
        fresh(stay=False)
        st["params"]["sleepiness"] = 75
        assert not cond.check(ap["when"], app.context(char, st, datetime.now())), "泊まっていなければ出ない"
        fresh("guest")
        st["params"]["sleepiness"] = 75
        assert not cond.check(ap["when"], app.context(char, st, datetime.now())), "あなたの家では出ない"
        fresh()
        st["params"]["sleepiness"] = 75
        st["approach"] = {"id": "stay_bed", "t": night}
        r = app.answer_approach("accept", cid)
        del app.phase_at
        assert app.presence.rec()["mode"] == "sleep" and B.mode(cid) == "visit", app.presence.rec()
        print("寝床:", ap["text"], "→", (r.get("entry") or {}).get("text", "")[:60])

        # ---- 7. 開き直し
        w = fresh()
        w["bath_checked"] = True
        w["bathed"] = night
        B.save()
        app2 = engine.App()
        w2 = app2.bonds.with_rec()
        assert w2.get("bathed") and w2.get("bath_checked") and app2.stay.live(cid, night) is None
        print("開き直し: OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL OK")


if __name__ == "__main__":
    main()
