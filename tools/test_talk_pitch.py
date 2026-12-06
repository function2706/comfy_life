"""会話モードの S56 (A55 + A56): 答えるまでの間・相手の様子・自動の返し (生返事)・沈んだ話への励ます / 共感する・
会話の中で振る (外の「話しかける」と同じ判定で, 話は続く)・話がかぶったとき・相手から話しかけてきて会話になる (一時データ).

    python tools/test_talk_pitch.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import engine, facetalk as F, phonetalk as P, hima as H, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(11)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("会話で振る")
        cid = app.settings["active_character"]
        app.bonds.set_stage(cid, "visit")
        char, st = app.char(cid), app.state(cid)
        sched = app.scheduled_scene
        app.scheduled_scene = lambda c, d: dict(sched(c, d), away=False, busy=False, asleep=False)
        FT = app.facetalk
        real_judge = H.judge
        HJ = {"res": "hit"}
        engine.hima_mod.judge = lambda a, c, s, now: (real_judge(a, c, s, now), (HJ["res"], {}))[1]
        app.make_icon = lambda *a, **k: None
        skills = app.life.player_state()["skills"]

        def fresh(**p):
            app.presence.rec().pop("face", None)
            app.presence.rec().pop("call", None)
            st["cooldowns"], st["hima"] = {}, {}
            st.pop("nori", None)
            st["reasons"] = []
            st.pop("approach", None)
            st["ap_quiet_until"] = 0
            if app.bonds.together(cid):
                app.bonds.end(go_home=False)
            app.bonds.start(cid, "guest", time.time())
            vals = {"mood": 70, "affection": 75, "trust": 60, "boredom": 50, "loneliness": 50, "sleepiness": 10, "energy": 80}
            vals.update(p)
            app.set_params(vals, cid)
            skills["talk"] = 50.0

        def away():
            app.presence.rec()["input"] = time.time() - 3600       # 席を外している (自動の返しにしない)

        def talk():
            app.act("talk", cid)
            assert FT.rec(), "会話が始まらない"
            return FT.rec()

        # ---- 1. 答えるまでの間: 返したあと, 相手の反応は考える間のあとに出る (それまでは「考えている」)
        fresh()
        c = talk()
        away()
        now = time.time()
        n0 = len(c["log"])
        FT.reply("aizuchi", now)
        c = FT.rec()
        th = c["think"]["until"]
        assert th - now >= 0.8, c["think"]
        v = FT.view(now + 0.1)
        assert v["thinking"] and all(x["t"] <= now + 0.11 for x in v["log"]), v
        assert v["air"], v
        v2 = FT.view(th + 0.1)
        assert not v2["thinking"], v2
        assert len(v2["log"]) >= n0 + 1
        assert c["next"] >= th, (c["next"], th)
        print("考える間: %.1f 秒 / 様子「%s」→「%s」" % (th - now, v["air"], v2["air"]))
        # 中身・性格で間が変わる (からかう は速く, 問い詰める は遅い. 平均で)
        tk = [FT.think_secs(char, st, "tease", now) for _ in range(200)]
        tc = [FT.think_secs(char, st, "confront", now) for _ in range(200)]
        assert sum(tk) / 200 < sum(tc) / 200, (sum(tk) / 200, sum(tc) / 200)
        tp = [app.phonetalk.think_secs(char, st, "praise", now) for _ in range(200)]
        tf = [FT.think_secs(char, st, "praise", now) for _ in range(200)]
        assert sum(tp) / 200 < sum(tf) / 200                   # 電話のほうが少し早い
        print("間の平均: からかう %.1f / 問い詰める %.1f 秒・電話 %.1f < 対面 %.1f" % (sum(tk) / 200, sum(tc) / 200, sum(tp) / 200, sum(tf) / 200))

        # ---- 2. 様子と覚えていられる行数: 会話スキルで細かさ・行数が変わる. 数字は出さない
        fresh()
        c = talk()
        skills["talk"] = 5.0
        v_lo = FT.view(time.time())
        skills["talk"] = 95.0
        v_hi = FT.view(time.time())
        assert v_lo["keep"] < v_hi["keep"] and v_lo["keep"] >= 2 and v_hi["keep"] <= 8, (v_lo["keep"], v_hi["keep"])
        assert v_lo["air"] in (P.AIR["rough_wait"], P.AIR["rough_gap"]), v_lo["air"]
        assert v_hi["air"] not in (P.AIR["rough_wait"], P.AIR["rough_gap"]), v_hi["air"]
        for v in (v_lo, v_hi):
            assert not any(ch.isdigit() for ch in v["air"]), v["air"]
        print("様子: スキル低「%s」(%d 行) / 高「%s」(%d 行)" % (v_lo["air"], v_lo["keep"], v_hi["air"], v_hi["keep"]))

        # ---- 3. 自動の返し (生返事): 画面の前にいれば, 締め切りで黙らずに返す. 席を外していれば「聞いてる？」
        fresh()
        c = talk()
        app.presence.rec()["input"] = time.time() + 600        # 画面の前にいる (締め切りの時刻にも, 操作が新しい)
        b = c["beat"]
        FT.tick(b["due"] + 0.5)
        c = FT.rec()
        assert c and (not c.get("beat") or c["beat"]["id"] != b["id"]), c.get("beat")
        assert any("生返事" in x["text"] for x in c["log"] if x["who"] == "me"), c["log"][-3:]
        fresh()
        c = talk()
        away()
        b = c["beat"]
        FT.tick(b["due"] + 0.5)
        assert FT.rec()["beat"].get("stage") == 1, FT.rec()["beat"]
        # 会話スキルが高いほど, 切れ目に合う返しを選ぶ
        bt = {"kind": "ask", "id": "x"}
        cc = {"beat": bt, "cid": cid}
        hits = {}
        for sk in (5.0, 95.0):
            skills["talk"] = sk
            hits[sk] = sum(FT.auto_kind(char, st, cc, bt) == "mine" for _ in range(400))
        assert hits[95.0] > hits[5.0] + 80, hits
        print("自動の返し: 生返事で続く / 席を外せば「聞いてる？」・合う返しを選ぶ回数 スキル低 %d / 高 %d (400 回)" % (hits[5.0], hits[95.0]))

        # ---- 4. 励ます・共感する: 沈んだ話の切れ目にだけ並ぶ. 性格で合う / 外すが分かれる. 必ずは効かない
        fresh()
        c = talk()
        away()
        ids = [r["id"] for r in FT.view(time.time())["returns"]]
        assert "cheer" not in ids and "empathy" not in ids, ids
        c["beat"]["low"] = {"src": "event", "w": 1.0}
        ids = [r["id"] for r in FT.view(time.time())["returns"]]
        assert ids[:2] == ["cheer", "empathy"], ids
        labels = [r["label"] for r in FT.view(time.time())["returns"]]
        assert "質問する" in labels and "話題を変える" in labels and "共感する" in labels, labels
        c["beat"]["low"] = None
        c["beat"]["stance"] = {"what": "x"}
        labels = [r["label"] for r in FT.view(time.time())["returns"]]
        assert labels[:2] == ["肯定する", "否定する"], labels
        res = {}
        for pid in ("genki", "hikutsu"):
            char["persona_id"] = pid
            for kind in ("cheer", "empathy"):
                n = {"good": 0, "neutral": 0, "bad": 0}
                for _ in range(400):
                    cc = {"beat": {"kind": "topic", "low": {"src": "event", "w": 1.0}}}
                    n[FT.judge(char, st, cc, kind, time.time())[0]] += 1
                res[(pid, kind)] = n
        assert res[("genki", "cheer")]["good"] > res[("hikutsu", "cheer")]["good"] + 40, res
        assert res[("hikutsu", "empathy")]["good"] > res[("hikutsu", "cheer")]["good"] + 40, res
        for n in res.values():
            assert n["good"] < 400, res                          # 必ずは効かない
        print("励ます / 共感する (good / 400): 元気 %d / %d・卑屈 %d / %d" % (
            res[("genki", "cheer")]["good"], res[("genki", "empathy")]["good"],
            res[("hikutsu", "cheer")]["good"], res[("hikutsu", "empathy")]["good"]))
        # 響けば, 沈んでいた理由が軽くなる (一度だけ)
        char["persona_id"] = "genki"
        fresh(mood=50)
        c = talk()
        away()
        r0 = app.life.add_reason(st, "event", "bad", "失敗した", time.time() - 60, told=True, delta=-6.0, ev="x")
        c["beat"]["low"] = {"src": "event", "w": 1.0, "rt": r0["t"]}
        orig = FT.judge
        FT.judge = lambda *a, **k: ("good", 20.0)
        FT.reply("cheer", time.time())
        FT.judge = orig
        assert r0["delta"] > -6.0, r0
        print("響いた: 理由の重さ -6.0 → %.1f" % r0["delta"])

        # ---- 5. 会話の中で振る: 外のコマンドと同じ判定を通し, 話は続く. 押せる = 本当に振れる
        for aid in ("greet", "praise", "tease", "ask_mood", "comfort", "ask_single"):
            fresh()
            c = talk()
            away()
            pitch = FT.view(time.time())["pitch"]
            assert aid in pitch, (aid, pitch)
            r = app.face_pitch(aid, lambda: app.act(aid, cid))
            c = FT.rec()
            assert c, (aid, "話が終わった")
            assert r.get("face") and r.get("think"), (aid, r.keys())
            assert any(x["who"] == "me" and F.PITCH_SAID[aid] in x["text"] for x in c["log"]), (aid, c["log"][-3:])
            assert c["pitched"][-1] == aid
        fresh()
        c = talk()
        away()
        r = app.face_pitch("ask_bday", lambda: app.anniv.say("ask_bday", cid))
        assert FT.rec() and r.get("face"), r.keys()
        print("振る: 挨拶・褒める・からかう・何かあった？・悩みを聞く・付き合ってる人・誕生日 → 話は続く")
        # 挨拶は話しはじめだけ. 寝ている間は振れない
        for _ in range(3):
            FT.rec()["turns"] = 3
        assert "greet" not in FT.view(time.time())["pitch"]
        try:
            app.face_pitch("greet", lambda: app.act("greet", cid))
            raise AssertionError("挨拶が話の途中で振れた")
        except ValueError:
            pass
        # 続けて同じものを振ると, ノリの上がりが落ちる (流れの値)
        fresh()
        c = talk()
        away()
        flows = []
        orig_trace = app.trace.add

        def trace(cat, msg, *a, **k):
            if msg == "会話の中で振った":
                flows.append(k.get("flow"))
            return orig_trace(cat, msg, *a, **k)
        app.trace.add = trace
        for i in range(3):
            c = FT.rec()
            if not c:
                break
            c.pop("beat", None)
            c["next"] = time.time() + 600
            c["log"] = [x for x in c["log"] if x["t"] <= time.time()]
            app.face_pitch("praise", lambda: app.act("praise", cid))
        app.trace.add = orig_trace
        assert len(flows) >= 2 and flows[1] < flows[0], flows
        print("同じものを続けて: 流れ", flows)
        # 外 (会話していない) なら, 言ったことが最初のひとことになり, 相手が乗れば (話したいと同じ判定) 会話になる.
        # 乗らなければ一言で終わる (言ったことは届く). 問い詰めるは重い話なので, 一言のやりとりのまま
        for res, want in (("hit", True), ("ok", True), ("flat", False)):
            fresh()
            HJ["res"] = res
            n0 = len(app.log(cid))
            r = app.face_pitch("praise", lambda: app.act("praise", cid), cid=cid)
            assert r.get("entry") and len(app.log(cid)) > n0, r.keys()
            assert bool(FT.rec()) == want and bool(r.get("face")) == want, (res, r.keys())
            if want:
                c = FT.rec()
                assert c["by"] == "me" and c.get("beat") and c["beat"]["text"] == F.FaceTalk.said_from(r["entry"]), c.get("beat")
        HJ["res"] = "hit"
        for aid, fn in (("thank", None), ("ask_bday", lambda: app.anniv.say("ask_bday", cid))):
            fresh()
            if aid == "thank":
                app.manners.favor(st, "met", time.time())
                from core import memquiz
                q = memquiz.ask(app, cid, "thanks", time.time())
                pick = (q or {}).get("choices", [{}])[0].get("id") if q else None
                assert pick, q
                fn = lambda: app.act("thank", cid, opts={"pick": pick})       # noqa: E731
            r = app.face_pitch(aid, fn, cid=cid)
            assert FT.rec() and r.get("face"), (aid, r.keys())
        assert "confront" in F.PITCH and "confront" not in F.OPENERS
        print("会話の外で話しかける: 弾む・ふつう → 会話になる / 乗らない → 一言で終わる")
        # 一言で済むこと (褒める・お礼など) への返事に返さなくても響かない (12/06): 待つ (席にいる / 外している)・そろそろ・
        # ほかのことを始める → 一言のやりとりで静かに終わる (機嫌・好感度・理由・記録が動かない). 返せば会話が続く
        HJ["res"] = "hit"
        seen1 = []
        for how in ("wait_here", "wait_away", "bye", "end", "other", "phone", "reply"):
            fresh()
            app.face_pitch("praise", lambda: app.act("praise", cid), cid=cid)
            c = FT.rec()
            assert c and c["beat"].get("opener"), (how, c and c.get("beat"))
            p0 = dict(st["params"])
            n0, r0 = len(app.log(cid)), len(st.get("reasons") or [])
            now = time.time()
            if how == "wait_away":
                away()
            else:
                app.presence.rec()["input"] = now                   # 画面の前にいる (今までは生返事になった)
            if how.startswith("wait"):
                end = FT.tick(c["beat"]["due"] + 30)
            elif how == "bye":
                end = FT.reply("bye", now)["ended"]
            elif how == "end":
                end = FT.end(now)
            elif how in ("other", "phone"):
                end = FT.interrupt(now, how)
            else:
                FT.reply("aizuchi", now)
                assert FT.rec() and not (FT.rec().get("beat") or {}).get("opener"), "返したら会話は続く"
                seen1.append(how)
                continue
            assert end and end["why"] == "oneshot" and end.get("quiet") and not FT.rec(), (how, end)
            for k in ("mood", "affection", "trust"):
                assert abs(st["params"][k] - p0[k]) < 0.01, (how, k, p0[k], st["params"][k])
            assert len(st.get("reasons") or []) == r0 and len(app.log(cid)) == n0, (how, st.get("reasons"))
            seen1.append(how)
        # 「話したい」で始めた会話は今までどおり (返さなければ生返事・上の空)
        fresh()
        c = talk()
        assert not c["beat"].get("opener")
        print("一言のやりとりのあと返さない: 響かずに終わる", seen1)

        # ---- 6. 話がかぶったとき: 返さずに振る (skip)・相手が話し出す直前 (kaburi)・相手の答えにかぶせた (over)
        seen = {}
        for col in ("skip", "kaburi", "over", "free"):
            fresh()
            c = talk()
            away()
            now = time.time()
            if col != "skip":
                c.pop("beat", None)
                c["next"] = now + (2 if col == "kaburi" else 120)
            if col == "over":
                FT._log(c, "her", "言いかけ", now + 3)
            pre = FT.pitch_begin("praise", now)
            assert pre["col"] == col, (col, pre)
            seen[col] = pre["col"]
            app.face_pitch("praise", lambda: app.act("praise", cid))
            c = FT.rec()
            if c and col == "over":
                assert not any(x["text"] == "言いかけ" for x in c["log"]), c["log"][-3:]
                assert any(x["text"] == P.NARRATION["cutoff"] for x in c["log"])
            if c and col == "kaburi":
                assert any(x["who"] == "her" and x["text"] in [FT.line(char, "face.kaburi_" + k) for k in ("yield", "drop", "both")] for x in c["log"]), c["log"][-4:]
        print("かぶり方:", sorted(seen))

        # ---- 7. 相手から話しかけてきて, 応じたら会話になる (話そう / 聞いてほしい = 沈んだ話)
        fresh()
        app.force_approach("chat", cid)
        r = app.answer_approach("reply", cid, choice="re_more")
        if (r.get("entry") or {}).get("reply", {}).get("result") != "bad":
            assert FT.rec() and FT.rec().get("by") == "her", r.keys()
            print("相手から話そう → 会話になった")
        fresh(mood=30)
        app.life.add_reason(st, "event", "bad", "電車が止まって遅刻した", time.time() - 60, told=False, delta=-6.0, ev="x")
        app.force_approach("vent", cid)
        r = app.answer_approach("accept", cid)
        c = FT.rec()
        assert c and (c.get("beat") or {}).get("low"), (r.keys(), c and c.get("beat"))
        assert "cheer" in [x["id"] for x in FT.view(time.time())["returns"]]
        print("聞いてほしいことがある → 会話になり, 励ます・共感するが並ぶ")
        # 話が弾んだ相手ほど, 話しかけてきやすい (上限あり)
        st["talk_good"] = []
        w0 = F.FaceTalk.start_weight(st, time.time())
        st["talk_good"] = [time.time() - i for i in range(10)]
        w1 = F.FaceTalk.start_weight(st, time.time())
        assert w0 == 1.0 and 1.0 < w1 <= 1.6, (w0, w1)
        # 映画の最中も, 話しかけてくる (手が空いている扱い)
        fresh()
        app.act("movie", cid)
        from datetime import datetime
        d = datetime.fromtimestamp(time.time())
        ctx = app.context(char, st, d, app.scene_at(char, st, d))
        assert ctx["free"], "映画の最中に話しかけられない"
        print("映画の最中も話しかけてくる・話が弾むと出やすい (x%.2f)" % w1)

        # ---- 8. 電話の相手の側の気配が with_log にリストで書いていたセーブ: bg_log に移り, 一緒にいた時間は数え直す (落ちない)
        bg = {"t0": time.time() - 100, "t1": time.time(), "who": "friend", "cid": None, "label": "", "loc": "", "hush": None}
        st["with_log"], st["bg_log"] = [bg], []
        assert app.bonds.shared_day(st, time.time()) is False
        assert isinstance(st["with_log"], dict) and st["bg_log"] == [bg], (st["with_log"], st["bg_log"])
        app.bonds.log_with(cid, st, time.time(), 0.5, False)
        assert sum(sum(v.values()) for v in st["with_log"].values()) > 0
        st["with_log"] = [bg]
        assert app.phonetalk.with_recent(char, st, time.time()) is not None and isinstance(st["with_log"], dict)
        print("with_log の取り違え: bg_log へ移して数え直す OK")

        # ---- 9. 返事を待つ猶予: 返し方を読む分を足す. 言葉を探し始めたら一度だけ延びる (様子「こちらの言葉を待っている」)
        fresh()
        c = talk()
        away()
        b = c["beat"]
        n_ret = len(FT.returns_for(c, b))
        assert b["due"] - b["t"] >= P.WAIT_MIN + P.READ_RETURN * n_ret - 0.01, (b["due"] - b["t"], n_ret)
        skills["talk"] = 60.0
        now = b["t"] + 1
        d0 = b["due"]
        v = FT.think_more(6, now)
        b = FT.rec()["beat"]
        assert b["held"] and b["due"] >= now + 3 + 0.8 * 6 - 0.01 and b["due"] >= d0, (b["due"] - now)
        assert v["air"] == P.AIR["wait_word"], v["air"]
        d1 = b["due"]
        FT.think_more(30, now + 2)
        assert FT.rec()["beat"]["due"] == d1, "二度延びた"
        away()                                  # 選び始めたのは画面の前 (生返事になる). ここでは席を外した形で, 延ばした締め切りを見る
        FT.tick(d1 + 0.5)
        assert FT.rec()["beat"].get("stage") == 1, "延ばした分を過ぎても聞いてる？にならない"
        fresh()
        c = talk()
        c.pop("beat", None)
        c["next"] = time.time() + 120
        assert FT.think_more(5, time.time())["talking"], "返事待ちでないのに"
        assert "beat" not in FT.rec()
        # ---- 10. 途中になった話: 話題を変えると残る → 相手が「さっきの話の続き」に戻る (何の話か当てる). 話を戻す (言いかけたことも)
        def topic_beat(c, text, now):
            c["beat"] = {"id": "tb%d" % random.randint(0, 99999), "kind": "topic", "key": "phone.topic_news", "text": text, "t": now,
                         "due": now + 20, "stage": 0, "mine": True}
            c["topics_said"] = (c.get("topics_said") or []) + [text]
        old_p = P.RECALL_P
        outs = {}
        for want in ("ok", "miss", "forgot", "auto"):
            fresh()
            c = talk()
            away()
            now = time.time()
            topic_beat(c, "今日、電車が止まって遅刻しそうになったんです。", now)
            c["topics_said"].append("駅前に新しいパン屋ができたんです。")
            FT.reply("change", now)
            c = FT.rec()
            assert [u["text"] for u in c["unfinished"]] == ["今日、電車が止まって遅刻しそうになったんです。"], c.get("unfinished")
            c["turns"] += P.RECALL_AFTER
            P.RECALL_P = 1.0
            if want == "auto":
                app.presence.rec()["input"] = time.time() + 600
                skills["talk"] = 100.0
            FT.tick(c["next"] + 0.1)
            P.RECALL_P = old_p
            c = FT.rec()
            b = c["beat"]
            assert b["kind"] == "recall", b
            ids = [r[0] for r in FT.returns_for(c, b)]
            opts = c["recall_opts"]
            assert "forgot" in ids and sum(x["ok"] for x in opts) == 1 and len(opts) >= 2, opts
            assert not any("ok" in r for r in FT.view(time.time())["returns"]), "正解が画面に出ている"
            if want == "auto":
                FT.tick(b["due"] + 0.5)
                c = FT.rec()
                outs[want] = [x["text"] for x in c["log"] if x["who"] == "me"][-1]
                assert "生返事" in outs[want], outs
                continue
            pick = next(x["id"] for x in opts if x["ok"]) if want == "ok" else \
                next(x["id"] for x in opts if not x["ok"]) if want == "miss" else "forgot"
            m0 = st["params"]["mood"]
            FT.reply(pick, b["t"] + 1)
            c = FT.rec()
            her = [x["text"] for x in c["log"] if x["who"] == "her"][-1]
            key = {"ok": "phone.recall_ok", "miss": "phone.recall_miss", "forgot": "phone.recall_forgot"}[want]
            assert her == FT.line(char, key), (want, her)
            assert not c.get("unfinished"), c.get("unfinished")
            outs[want] = "%s (機嫌 %+.1f)" % (her, st["params"]["mood"] - m0)
        print("さっきの話:", outs)
        # 話を戻す: 言いかけたこと (かぶって引っ込めた) / 途中の話. 違う話を出すと外れる
        fresh()
        c = talk()
        away()
        c.pop("beat", None)
        c["dropped"] = {"turn": 1}
        topic_beat(c, "このあいだ観た映画の話なんですけど。", time.time())
        FT.reply("mine", time.time())
        v = FT.view(time.time())
        labels = [x["label"] for x in v["back"]]
        assert "さっき言いかけてたこと" in labels and any("映画" in x for x in labels), labels
        ok_id = next(x["id"] for x in FT.rec()["back_opts"] if x.get("dropped"))
        r = app.face_back(ok_id)
        c = FT.rec()
        assert c.get("force_topic") and not c.get("dropped") and r.get("face"), c.keys()
        FT.tick(c["next"] + 0.1)
        assert FT.rec()["beat"]["kind"] == "topic", FT.rec()["beat"]
        bad = [x for x in FT.rec()["back_opts"] if not x["ok"]]
        if bad:
            m0 = st["params"]["mood"]
            app.face_back(bad[0]["id"])
            assert [x["text"] for x in FT.rec()["log"] if x["who"] == "her"][-1] == FT.line(char, "face.back_miss")
        print("話を戻す: 言いかけたこと → その話になる / 違う話 → 外れ")

        print("猶予: 返し方 %d 個ぶん +%.1f 秒・言葉を探すと一度だけ +%.1f 秒" % (n_ret, P.READ_RETURN * n_ret, d1 - now))
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
