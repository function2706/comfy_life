"""相手の家に別の人が来る (A85 / S93. core/visitmark.py の逆向き): 一時データ, 画像生成なし.

確かめること:
1. 家で会う見込み (home_p): 間柄・向き・傾き・好意の表どおり. 仕事帰りは家にしない. 同居中は少なく, 隠したい相手はさらに少なく.
   受け取り (watched / lenient) は隠したい相手にだけ効く. くじ (mark_home) の割合が見込みどおり.
2. 跡 (her_close / her_s): 日がたつほど・家主が几帳面なほど・(同居の家で) あなたが家事をすると薄れる. 来た人が几帳面なら薄い.
   本当に家で会った (hs) ときだけ残る.
3. 見つける (look_her): 来訪ごとに一度だけ. 見つけたら窓 (trace), 見つけなくても受け取りのもと (none) が残る. 相手の家に上がると
   (places.home_glimpse) 文が添えられる.
4. 答えの分かれ (answer): 友達は聞けばほぼ正直 / 元恋人ははぐらかしが多い / 隠している付き合いは嘘もある / 冗談めかすと
   はぐらかしが増え信頼は下がらない / 前もって聞かされていたら「言いましたよね」/ 何も無いのに問い詰めると信頼が下がり縛りの記録に積もる /
   隠している付き合いを問い詰めると打ち明けて発覚しうる. 窓は一度答えたら閉じる.
5. 何もしない: 窓が 3 日で閉じると, 鉢合わせ・濃い跡 → lenient, 薄い → unseen, 聞かされていた来客 → 何も思わない.
6. 鉢合わせ (同居): 始まりにあなたが家にいれば外で会う. 最中に帰れば一度だけ鉢合わせ (帰ってもらう / 連れ出す). どちらでも
   相手が家で来ている人と過ごし続けない (三人の場にならない). 来ていたのが登録キャラなら, その人の値が動き, 写しもそろう.
7. 鉢合わせ (別居): 約束なしに訪ねる (drop_in) と, 帰ってもらって上がれる / 門前払い.
8. コマンド: 窓があるときだけ対面・メッセージで出る. メッセージは読んだときに答えが決まる. 開き直しで窓と跡が残る.
9. 予定を作る (circle._make_day の道) と home が付くことがあり, 前もって言うのは「家で過ごす」, 事後の話は「家で過ごした」で窓が開く.

重さ: App を 2 回作る + 数百回の答えのくじ (セーブの書き込みは少ない). 30 秒ほどの見込み.

    python tools/test_herhome.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store  # noqa: E402
from core import visitmark as vm_mod  # noqa: E402
from testclock import NOON, fix_noon  # noqa: E402

fix_noon(engine)
D = 86400.0


def main():
    random.seed(11)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("相手の家の来客")
        B, V, C = app.bonds, app.visitmark, app.circle
        A = "hina"
        X = app.new_character("みお")["id"]
        ha, sa = app.char(A), app.state(A)
        B.set_stage(A, "visit")
        B.set_stage(X, "visit")
        app.set_params({"affection": 70, "trust": 60, "mood": 60}, A)
        now = time.time()
        r = C.rec(ha, sa, now)
        r["plans"] = []
        fr = {"pid": "p80", "name": "佐藤", "kind": "friend", "tone": "warm", "close": 70.0, "since": now, "haunt": ["cafe"]}
        ex = {"pid": "p81", "name": "森", "kind": "ex", "tone": "plain", "close": 30.0, "since": now, "haunt": ["cafe"],
              "flags": {"interest": 40, "pull": 50}}
        boss = {"pid": "p82", "name": "西", "kind": "boss", "tone": "plain", "close": 50.0, "since": now, "haunt": ["cafe"]}
        r["people"] += [fr, ex, boss]
        tr0 = app.traits
        over = {}
        app.traits = lambda ch: dict(tr0(ch), **over.get(ch.get("id"), {}))

        # ---- 1. 家で会う見込み
        hp = lambda p, k="hang": round(V.home_p(ha, sa, p, k, now), 4)       # noqa: E731
        assert hp(fr) == 0.25 and hp(dict(fr, tone="plain")) == 0.1 and hp(dict(fr, tone="uneasy")) == 0.0
        assert hp(boss) == 0.0 and hp(fr, "work_after") == 0.0
        assert hp(ex) == 0.1, hp(ex)                                         # 傾き 50 で 0.1
        peer = C.person(ha, sa, "c:" + X)
        app.change_affinity(A, X, 70 - app.relation(A, X)["affinity"])
        assert hp(C.person(ha, sa, "c:" + X)) == 0.2
        sa["vm_view"] = {"k": "watched", "t": now}
        assert hp(ex) == 0.04 and hp(fr) == 0.25, "受け取りは隠したい相手にだけ"
        sa.pop("vm_view")
        B.set_stage(A, "live")
        assert hp(fr) == 0.175 and hp(ex) == round(0.035 * V.lean(ha, sa, now), 4), (hp(fr), hp(ex))
        B.set_stage(A, "visit")
        # 偏り: あなたに気持ちがあるときだけ, 隠したい相手を呼ぶ・優先する見込みを lean で絞る. 友達・家族は気持ちに関係しない
        lv0, nd0 = app.love.lover, C._neglect
        for love_on, neg, aff in ((True, 0, 95), (True, 3, 60), (False, 0, 50)):
            app.love.lover = lambda cid, _l=love_on: _l
            C._neglect = lambda ch, st_, n, _n=neg: _n
            app.set_params({"affection": aff}, A)
            ln = V.lean(ha, sa, now)
            if love_on and neg == 0:
                assert ln < 0.03 and hp(ex) <= 0.003 and V.prefer_p(ha, sa, ex, now) <= 0.01, (ln, hp(ex))
            if love_on and neg == 3:
                assert 0.2 < ln < 1 and 0.02 < hp(ex) < 0.1 and V.prefer_p(ha, sa, ex, now) > 0.05, ln
            assert hp(fr) == 0.25 and V.prefer_p(ha, sa, fr, now) >= 0.03, "友達は気持ちで変えない"
        app.love.lover, C._neglect = lv0, nd0
        app.set_params({"affection": 70}, A)
        n = sum(bool(V.mark_home(ha, sa, fr, {"kind": "hang"}, now).get("home")) for _ in range(3000)) / 3000.0
        assert abs(n - 0.25) < 0.035, n
        print("見込み: OK (友達 warm くじ %.3f)" % n)

        # ---- 2. 跡
        def her(p, neat_host, neat_peer=None, h=3, kind="meal", t1=now, hs=True):
            over[A] = {"neat": neat_host}
            if neat_peer is not None:
                over[X] = {"neat": neat_peer}
            sa["vm_her"] = []
            x = {"t0": t1 - h * 3600, "t1": t1, "pid": p["pid"], "kind": kind, "home": True, "hs": hs}
            V.her_close(ha, sa, x, t1)
            return (sa["vm_her"] or [None])[-1]
        assert her(fr, 0, hs=False) is None, "家で会っていなければ跡なし"
        for neat in (6, -6):
            v = her(fr, neat)
            row = [round(V.her_s(v, now + d * D), 3) for d in (0, 1, 3)]
            assert row[0] > row[1] > row[2], row
        tidy, messy = her(fr, 6), her(fr, -6)
        assert V.her_s(tidy, now + 2 * D) < V.her_s(messy, now + 2 * D), "几帳面な家主ほど早く片付く"
        p_neat, p_mess = her(peer, 0, 6), her(peer, 0, -6)
        assert p_neat["s"] < p_mess["s"], "几帳面な人ほど残しにくい"
        B.set_stage(A, "live")
        v = her(fr, 0)
        s0 = V.her_s(v, now)
        V.wipe(100, now)
        assert V.her_s(sa["vm_her"][-1], now) < s0, "同居の家はあなたの家事でも薄れる"
        B.set_stage(A, "visit")
        print("跡: OK")

        # ---- 3. 見つける (一度だけ)
        found = 0
        for i in range(300):
            her(fr, -6, kind="meal")
            sa.pop("vm_q2", None)
            t = V.look_her(ha, sa, now + 600)
            q = sa.get("vm_q2")
            assert q and q["how"] in ("trace", "none")
            assert (t is not None) == (q["how"] == "trace")
            if t:
                found += 1
                assert t.startswith("（") and "来ていたらしい" in t and "{" not in t, t
            assert V.look_her(ha, sa, now + 700) is None, "一度だけ"
        assert 0.2 < found / 300.0 < 0.9, found
        her(fr, -6)
        sa.pop("vm_q2", None)
        g = __import__("core.places", fromlist=["x"]).home_glimpse(app, ha, sa)
        assert g.startswith("（") and sa["vm_her"][-1]["me"], g
        print("見つける: OK (%.2f)" % (found / 300.0))

        # ---- 4. 答えの分かれ
        def ans(p, how, told=False, n=300):
            out = Counter()
            for i in range(n):
                sa["vm_q2"] = {"t": now, "pid": p["pid"], "how": "trace", "s": 0.6, "told": told}
                sa.pop("vm_view", None)
                k, ex_ = V.answer(ha, sa, how, now)
                out[k] += 1
                assert "vm_q2" not in sa, "答えたら閉じる"
                assert ("vm." + k) in vm_mod.LINES
            return out
        a_fr = ans(fr, "ask")
        a_ex = ans(ex, "ask")
        assert a_fr["ans_honest"] / 300.0 > 0.8, a_fr
        assert a_ex["ans_dodge"] > a_fr["ans_dodge"] * 2, (a_ex, a_fr)
        j_fr = ans(fr, "joke")
        assert j_fr["joke_dodge"] > a_fr["ans_dodge"], (j_fr, a_fr)
        assert set(ans(fr, "ask", told=True)) == {"told"}
        r["partner"] = {"pid": ex["pid"], "since": now - 20 * D, "secret": True, "found": None}
        a_pt = ans(ex, "ask")
        assert a_pt["ans_lie"] > 0, a_pt
        r["partner"]["found"] = None
        conf = 0
        for i in range(200):
            r["partner"]["found"] = None
            sa["vm_q2"] = {"t": now, "pid": ex["pid"], "how": "trace", "s": 0.6, "told": False}
            k, _ = V.answer(ha, sa, "press", now)
            assert k in ("press_confess", "press_deny")
            if k == "press_confess":
                conf += 1
                assert C.found(ha, sa), "隠している付き合いを打ち明けたら発覚"
        assert 0.2 < conf / 200.0 < 0.8, conf
        r.pop("partner")
        app.set_params({"trust": 60}, A)
        load0 = app.bind.load(sa, now)
        sa["vm_q2"] = {"t": now, "pid": fr["pid"], "how": "trace", "s": 0.6, "told": False}
        tr = sa["params"]["trust"]
        k, _ = V.answer(ha, sa, "press", now)
        assert k == "press_hurt" and sa["params"]["trust"] < tr and app.bind.load(sa, now) > load0 + 0.9
        assert sa["vm_view"]["k"] == "watched"
        sa["vm_q2"] = {"t": now, "pid": fr["pid"], "how": "trace", "s": 0.6, "told": False}
        tr = sa["params"]["trust"]
        V.answer(ha, sa, "joke", now)
        assert sa["params"]["trust"] >= tr and sa["vm_view"]["k"] == "lenient"
        assert V.answer(ha, sa, "ask", now)[0] == "none", "窓が無ければ none"
        print("答え: OK 友達%s 元恋人%s 冗談%s 浮気%s 打ち明け %.2f" % (dict(a_fr), dict(a_ex), dict(j_fr), dict(a_pt), conf / 200.0))

        # ---- 5. 何もしない
        for how, s, told, want in (("meet", 1.0, False, "lenient"), ("trace", 0.8, False, "lenient"), ("trace", 0.2, False, "unseen"),
                                   ("none", 0.2, False, "unseen"), ("trace", 0.8, True, None)):
            sa.pop("vm_view", None)
            sa["vm_q2"] = {"t": now, "pid": fr["pid"], "how": how, "s": s, "told": told}
            V.step_her(ha, sa, now + 2 * D)
            assert "vm_q2" in sa, "3 日はまだ"
            V.step_her(ha, sa, now + 3 * D + 1)
            assert "vm_q2" not in sa and V.view(sa, now + 3 * D + 2) == want, (how, s, told, sa.get("vm_view"))
        print("何もしない: OK")

        # ---- 6. 鉢合わせ (同居)
        # 場面は日曜の昼 (fix_noon) を土台に, 予定だけはいまの時刻で重ねる (予定の始まり・終わりをいまの時刻で確かめるため)
        own = app.own_scene
        app.scheduled_scene = lambda c, d: C.scene(c, app.state(c["id"]), own(c, NOON), d)
        B.set_stage(A, "live")
        app.presence.touch(now)
        assert V.me_home(now)
        x = {"t0": now - 60, "t1": now + 3 * 3600, "pid": fr["pid"], "place": "cafe", "kind": "hang", "home": True}
        V.start_her(ha, sa, x, now)
        assert x["home"] is False and not x["hs"], "あなたが家にいれば外で会う"
        pref = V.prefer_p
        for force, want in ((0.0, "send"), (1.0, "out")):
            V.prefer_p = lambda c, s, p, t=None, f=force: f
            r["plans"] = []
            x = {"t0": now - 1800, "t1": now + 3 * 3600, "pid": fr["pid"], "place": "cafe", "kind": "hang", "home": True, "hs": True}
            r["plans"].append(x)
            sc = app.scene_at(ha, sa, datetime.fromtimestamp(now))
            assert sc.get("source") == "circle" and not sc["away"] and sc["busy"], sc.get("label")
            V.tick(ha, sa, now)
            assert x.get("met"), "鉢合わせた"
            met = x["met"]
            V.tick(ha, sa, now + 60)
            assert x["met"] == met
            sc = app.scene_at(ha, sa, datetime.fromtimestamp(now + 30))
            if want == "send":
                assert x["t1"] == now and C.plan_at(ha, sa, now + 30) is None
            else:
                assert x["home"] is False and sc["away"], "連れ出して出かけた"
            assert not (sc.get("source") == "circle" and not sc["away"]), "家で来ている人と過ごし続けない"
            assert sa["vm_q2"]["how"] == "meet"
            print("  同居 %s: OK" % want)
        # 登録キャラが来ていた: 写しがそろい, その人の値が動く
        sx = app.state(X)
        rx = C.rec(app.char(X), sx, now)
        for force, want in ((0.0, "send"), (1.0, "out")):
            V.prefer_p = lambda c, s, p, t=None, f=force: f
            key = "pair|%d|%s" % (now, want)
            x = {"t0": now - 1800, "t1": now + 3 * 3600, "pid": "c:" + X, "place": "cafe", "kind": "hang", "home": True, "hs": True,
                 "pair": key}
            y = {"t0": x["t0"], "t1": x["t1"], "pid": "c:" + A, "place": "cafe", "kind": "hang", "at": A, "pair": key}
            r["plans"], rx["plans"] = [x], [y]
            ysc = app.scene_at(app.char(X), sx, datetime.fromtimestamp(now))
            assert ysc["away"] and "の家にいる" in ysc["label"], ysc["label"]
            mood, aff = sx["params"]["mood"], app.relation(X, A)["affinity"]
            V.tick(ha, sa, now)
            if want == "send":
                assert y["t1"] == now and sx["params"]["mood"] < mood and app.relation(X, A)["affinity"] < aff
            else:
                assert "at" not in y and app.relation(X, A)["affinity"] >= aff
        V.prefer_p = pref
        print("鉢合わせ (同居): OK")

        # ---- 7. 鉢合わせ (別居: 約束なしに訪ねる)
        B.set_stage(A, "visit")
        app.moving.knows = lambda cid, st=None: True
        for force, want in ((1.0, "away"), (0.0, "send")):
            V.prefer_p = lambda c, s, p, t=None, f=force: f
            B.end(go_home=False)
            app.presence.declare("none", now)
            app.presence.touch(now)
            x = {"t0": now - 1800, "t1": now + 3 * 3600, "pid": fr["pid"], "place": "cafe", "kind": "hang", "home": True, "hs": True}
            r["plans"] = [x]
            sa.pop("vm_q2", None)
            res = app.drop_in(A, now)
            txt = (res.get("act") or {}).get("entry", {}).get("text", "")
            if want == "away":                  # 門前払い: 玄関先 (外出中) のまま, 上がらない
                assert res.get("started") != "visit" and B.mode(A) is None and "顔を出した" in txt, res
                assert C.plan_at(ha, sa, now + 30) is x, "来ている人は帰らない"
            else:
                assert res.get("started") == "visit" and C.plan_at(ha, sa, now + 30) is None, res
                assert "来ていた" in txt, txt
            assert x.get("met") and sa["vm_q2"]["how"] == "meet"
            print("  別居 %s: %s" % (want, txt.replace("\n", " / ")[:120]))
        B.end(go_home=False)
        V.prefer_p = pref
        print("鉢合わせ (別居): OK")

        # ---- 8. コマンド (対面・メッセージ・開き直し)
        app.presence.touch(now)
        r["plans"] = []
        sa.pop("vm_q2", None)
        ids = lambda: [k for k, v in app.available(ha, sa, datetime.now()).items() if v["ok"]]      # noqa: E731
        B.start(A, "guest", now)
        assert not {"vm_ask", "vm_joke", "vm_press"} & set(ids())
        sa["vm_q2"] = {"t": now, "pid": fr["pid"], "how": "trace", "s": 0.6, "told": False}
        assert {"vm_ask", "vm_joke", "vm_press"} <= set(ids()), ids()
        sa["cooldowns"] = {}
        res = app.act("vm_ask", A)
        assert res["entry"]["text"] and "{vm}" not in res["entry"]["text"] and "vm_q2" not in sa, res["entry"]["text"]
        print("  対面:", res["entry"]["text"])
        assert "vm_ask" not in ids()
        try:
            app.act("vm_press", A)
            raise AssertionError("窓が無いのにできた")
        except ValueError:
            pass
        B.end(go_home=False)
        sa["override"] = {"activity": "relax", "label": "くつろぎ", "location": "部屋", "until": 9e12}
        app.chat.save(A, {"items": [], "seen_t": 0})
        kinds = [k for g in app.chat.thread(A)["groups"] for k in g["kinds"]]
        assert "vm_ask" not in kinds
        sa["vm_q2"] = {"t": now, "pid": fr["pid"], "how": "meet", "s": 1.0, "told": False}
        kinds = [k for g in app.chat.thread(A)["groups"] for k in g["kinds"]]
        assert {"vm_ask", "vm_joke", "vm_press"} <= set(kinds), kinds
        app.chat.send(A, "vm_joke")
        pend = sa["msg_pending"]
        pend["due"], pend["reply"] = time.time() - 1, True
        app.deliver_due()
        last = app.chat.load(A)["items"][-1]
        assert last["who"] == "her" and last["kind"].startswith("vmr_") and last["text"].startswith("📱『") and "{" not in last["text"], last
        print("  📱", last["text"])
        # 開き直し
        sa["vm_q2"] = {"t": now, "pid": fr["pid"], "how": "trace", "s": 0.6, "told": False}
        her(fr, 0)
        app.save_state(A)
        app2 = engine.App()
        st2 = app2.state(A)
        assert app2.visitmark.q_open(app2.char(A), st2, now + 60) and st2.get("vm_her")
        print("コマンド: OK")

        # ---- 9. 予定を作る道・前もって言う・事後の話
        cnt = Counter()
        for i in range(400):
            x = C._add_plan(ha, sa, r, fr, "hang", datetime.fromtimestamp(now + 2 * D).replace(hour=0, minute=0), now)
            if x:
                cnt[bool(x.get("home"))] += 1
                r["plans"].remove(x)
        assert cnt[True] > 0 and cnt[False] > cnt[True], cnt
        x = {"t0": now + 6 * 3600, "t1": now + 8 * 3600, "pid": fr["pid"], "place": "cafe", "kind": "hang", "home": True, "made": now}
        assert app.bind.extra(ha, sa, x, now)["did"] == "家で過ごす"
        sa.pop("vm_q2", None)
        x = {"t0": now - 5 * 3600, "t1": now - 3 * 3600, "pid": fr["pid"], "place": "cafe", "kind": "hang", "home": True}
        r["plans"] = [x]
        got = None
        for i in range(50):
            x.pop("told", None)
            got = C.tell(ha, sa, now, "talk")
            if got:
                break
        assert got and got[1]["did"] == "家で過ごした" and sa["vm_q2"]["how"] == "told", (got, sa.get("vm_q2"))
        print("予定・共有: OK (家 %d / 外 %d)" % (cnt[True], cnt[False]))
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
