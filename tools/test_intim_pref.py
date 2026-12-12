"""NSFW モード 段 3 (S118 = A90 段 3. core/intimacy.py の tagset / zones / role_fit / req_of / learn_tag / ask_pref・
core/intimscene.py の頼む / 相手の選び方 / 一手 / 「どういうのが好き？」・defaults/intimacy.json の pref / tags と段 3 の行為・
actions の intim_pref).

定義 (タグの言葉は「好き」「きらいじゃない」/「無理」「だめ」で終わる・強引なプレイは遊びの群・好きな人だけの行為・行動とセリフのキー) /
タグのくじ (毎回同じ・どの性格でも好きと NG の両方が出る・NG の数は性格の違いより個人で大きく散る・好きが多い人も NG ばかりの人もいる) /
役は比べるだけ (好みの点ぴったりがいちばん. 強い好みの人ほど極端な行為を喜ぶ, にならない) /
NG は壁と同じ (どの点でも受けない・それでも頼むでも折れない) / 好きな人だけの行為 (好きでなければ受けない) /
強引なプレイ (好みが合わない・点が足りないと受けない・渋々は 0・気分で断っても折れない・断られて頼んでも, 途中の合図のあと頼んでも折れない) /
知っていく (最初は見えない・NG の断りで知る・知るのは本当の値だけ・場面の中のほうが答えやすい・全部知ったら「もう話した」・急に聞くと引かれる) /
ふだんの会話の「どういうのが好き？」(押せる = できる・一日に一度・オフなら出ない・答えの文に {ans} が残らない) /
ボタンの印と知っていることの一行 / 相手の選び方 (NG・あなたからだけ・好きでない「好きな人だけ」の行為を選ばない・強引なプレイは好みが合い乗っているときだけ) /
後ろで中に出しても妊娠の記録に残らない / 動くのは相手の値だけ.
一時データで. 見込み 30 秒.

    python tools/test_intim_pref.py
"""
import os
import random
import shutil
import statistics
import sys
import tempfile
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, keys, store  # noqa: E402


class Mid:
    """ゆらぎ 0 (uniform は真ん中・random は大きく = 「今日はそういう気分じゃない」を引かない)."""
    def uniform(self, a, b):
        return (a + b) / 2.0

    def random(self):
        return 0.999


# 行為の id (〈媒体〉で〈部位〉を〈型〉. S123). 押し倒すは段 2 で体勢へ移るので, 強引なプレイは「手首を押さえる」で確かめる
KISS, CARESS, FINGER_IN, GAZE = "you.mouth.mouth.touch", "you.hand.belly.touch", "you.hand.vagina.insert", "you.eyes.eyes.look"
ANAL_FINGER, ANAL_TOUCH, SLAP, PIN = "you.hand.anus.insert", "you.hand.anus.touch", "you.hand.cheek.hit", "you.hand.hand.hold"
FEET_TOUCH, ANAL_SEX = "you.hand.feet.touch", "you.genital.anus.insert"

def with_mode(app, cid, mode):
    app.bonds.wrec()["with"] = {"cid": cid, "mode": mode, "t": time.time() - 60, "until": time.time() + 3 * 3600} if mode else None
    if mode in ("guest", "home", "visit"):
        app.presence.rec()["mode"] = "here"


def warm(st):
    st["params"].update(affection=95, trust=90, mood=80, energy=90, sleepiness=10, hygiene=90, health=100, stress=20)


def fresh(app, cid, char, st, **intim):
    S = app.intimscene
    if S.rec():
        app.presence.rec().pop("intim", None)
    st["override"] = None
    st["approach"] = None
    st.pop("intim_dress", None)
    with_mode(app, cid, "guest")
    app.tick(cid)
    st["approach"] = None
    warm(st)
    char["intim"] = dict({"casual": 1.0, "open": 9.5, "cap": 6.0}, **intim)
    r = app.intimacy.rec(char, st)
    r.update(want=80, arousal=0, fam=6.0, pushed=[], gave_in=[], asks=[], ref_until=0, unmet=0, you_no=[], seen={})
    r.pop("refused", None)
    r.pop("shut_until", None)
    r.pop("asked", None)
    app.life.player_state()["stamina"] = 100.0


def begin(app, char, st, naked=True):
    app.intimscene.begin(char, st, "eager", "you", time.time())
    st["override"] = {"activity": "intim", "label": "二人で過ごしている", "location": "寝室", "until": time.time() + 3600,
                      "from_action": "intim_invite"}
    c = app.intimscene.rec()
    if naked:
        for p in list(c["her"]):
            c["her"][p] = False
        for p in list(c["you"]):
            c["you"][p] = False
    c["act"], c["posture"], c["act_turns"] = KISS, "back.back", 1
    return c


def main():
    random.seed(118)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    app = None
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False, "nsfw": True})
        cid = app.settings["active_character"]
        char = app.chars[cid]
        char["age"] = 24
        st = app.state(cid)
        I, S = app.intimacy, app.intimscene
        app.bonds.set_stage(cid, "visit")
        app.love.lover = lambda x: True
        cfg = I.cfg()
        acts = S.acts()

        # ---- 1. 定義
        tags = I.tag_defs()                     # 使うタグ (外した跡・おならは retired で定義に残すだけ. 12/13)
        assert len(tags) >= 14 and {"mark", "fart"} <= set(cfg["tags"]) and not {"mark", "fart"} & set(tags)
        assert not {"mark", "fart"} & set(I.tagset(char)) and not any(x["tag"] in ("mark", "fart") for x in I.known_words({"intim": {"seen": {"mark": "like", "fart": "ng"}}}))
        for k, d in tags.items():
            assert 0 < d["ng"] < 1 and 0 <= d["like"] < 1, k
            assert d["say_like"].endswith(("好き", "きらいじゃない")), k
            assert d["say_ng"].endswith(("無理", "だめ")), k          # 「〜らしい」を付けて読める形 (「いやらしい」にならない)
        for a in acts.values():
            if a.get("play"):
                assert a["type"] in ("hit", "hold", "pour"), a["id"]           # 強引なプレイは型で決まる (叩く・押さえる・掛ける)
            if a.get("like_only"):                 # 二人の組では強引なプレイ (軽く頬を叩く など). 自分が自分に (S125) はおしっこ
                assert a.get("tags") and (a.get("play") or (a.get("solo") and "pee" in a["tags"])), a["id"]
            assert all(t in tags for t in a.get("tags") or []), a["id"]
        for p in list(S.body.places().values()) + cfg["body"]["pose_names"]:     # 体勢・場所のタグ (S124)
            assert all(t in tags for t in p.get("tags") or []), p["id"]
        assert sum(1 for a in acts.values() if a.get("play")) >= 20 and any(a.get("anal") and a.get("insert") for a in acts.values())
        ap = next(a for a in app.actions if a["id"] == "intim_pref")
        assert ap["intim"] == "talk" and {r["key"] for r in ap["reactions"]} == {"answer", "all", "dodge", "off"}
        ak = keys.all_keys(app.actions, [], app.approaches)
        for k in ("intim.s.refuse_ng", "intim.s.refuse_play", "intim.s.play_top", "intim.s.play_sub", "intim.s.pref", "intim.s.pref_dodge",
                  "intim.s.pref_all", "intim_pref.answer", "intim_pref.dodge", "intim_pref.off", "intim_pref.all"):
            assert k in ak and keys.is_intim(k), k
        print("定義: OK (タグ %d・強引なプレイ %d・行動とセリフのキー)" % (len(tags), sum(1 for a in acts.values() if a.get("play"))))

        # ---- 2. タグのくじ
        ch0 = {"id": "x1", "persona_id": char.get("persona_id"), "age": 25}
        assert I.tagset(ch0) == I.tagset(dict(ch0)) and I.zones(ch0) == I.zones(dict(ch0))
        per_ng, means = [], []
        likes_many = ngs_many = 0
        for pid in sorted(app.personas):
            cnt = Counter()
            ngs = []
            for i in range(200):
                ts = I.tagset({"id": "p%d" % i, "persona_id": pid, "age": 25})
                cnt.update((k, v) for k, v in ts.items())
                n_ng = sum(1 for v in ts.values() if v == "ng")
                n_like = sum(1 for v in ts.values() if v == "like")
                ngs.append(n_ng)
                likes_many += n_like >= 6
                ngs_many += n_ng >= 12
            for k, d in tags.items():
                if d["like"] >= 0.1:
                    assert cnt[(k, "like")] > 0 and cnt[(k, "ng")] > 0, (pid, k, cnt[(k, "like")], cnt[(k, "ng")])
            per_ng.append(statistics.pstdev(ngs))
            means.append(statistics.mean(ngs))
        within, between = statistics.mean(per_ng), statistics.pstdev(means)
        assert within > between, (within, between)
        assert likes_many > 0 and ngs_many > 0, (likes_many, ngs_many)
        print("タグのくじ: OK (毎回同じ・どの性格でも好きと NG・NG の数の散らばり 個人 %.2f > 性格 %.2f・好きが多い人 %d・NG ばかりの人 %d)"
              % (within, between, likes_many, ngs_many))

        # ---- 3. 役は比べるだけ
        ctx = {"phase": "night", "staying": False}
        fresh(app, cid, char, st, lead=0.4, dom=0.4, width=0.5)
        f_mid, f_far = I.role_fit(char, 0.4, 0.4), I.role_fit(char, 1.0, 1.0)
        assert f_mid == 1.0 and f_far < f_mid
        sc = lambda lead, dom: I.score(char, st, ctx, 0, rng=Mid(), bold=7.0, req={"lead": lead, "dom": dom, "tags": []})["score"]
        mod_best = sc(0.4, 0.4)
        assert mod_best > sc(1.0, 1.0) and mod_best > sc(-0.2, -0.2)
        fresh(app, cid, char, st, lead=1.0, dom=1.0, width=0.5)
        assert abs(sc(1.0, 1.0) - mod_best) < 1e-6, "強い好みの人ほど, ぴったりの行為で大きく喜ぶ"
        print("役: OK (好みの点ぴったりがいちばん・強い好みでも足しは同じ)")

        # ---- 4. NG は壁と同じ / 好きな人だけの行為
        req_anal = I.req_of(acts[ANAL_FINGER], S.pos_of(acts[ANAL_FINGER], "fours.kneel"))
        fresh(app, cid, char, st, tags={"anal": "ng", "pain": "none"})
        bad = sum(1 for _ in range(300) if I.feel(char, st, ctx, 0, record=False, bold=9.3, extra=200, req=req_anal)["feel"] not in ("refuse", "angry"))
        assert bad == 0, bad
        gave = 0
        for _ in range(25):
            fresh(app, cid, char, st, tags={"anal": "ng"})
            c = begin(app, char, st)
            S.move("act", ANAL_FINGER, beat=c["beat"]["id"])
            c = S.rec()
            assert c and c["beat"]["kind"] == "refused"
            out = S.move("answer", "press", beat=c["beat"]["id"])
            gave += "ended" not in out
        assert gave == 0, gave
        req_slap = I.req_of(acts[SLAP], S.pos_of(acts[SLAP], "back.kneel"))
        fresh(app, cid, char, st, tags={"pain": "none"}, lead=-0.5, dom=-0.8, width=0.6)
        assert all(I.feel(char, st, ctx, 0, record=False, bold=9.8, extra=200, req=req_slap)["feel"] in ("refuse", "angry") for _ in range(100))
        fresh(app, cid, char, st, tags={"pain": "like"}, lead=-0.5, dom=-0.8, width=0.6)
        assert any(I.feel(char, st, ctx, 0, record=False, bold=9.8, extra=200, req=req_slap)["feel"] in ("eager", "shy") for _ in range(100))
        print("NG: OK (300 回とも断る・頼んで折れたのは 0/25・頬を叩くは痛みが好きな人だけ)")

        # ---- 5. 強引なプレイ
        req_push = I.req_of(acts[PIN], S.pos_of(acts[PIN], "back.kneel"))
        fresh(app, cid, char, st, lead=0.9, dom=0.9, width=0.3)          # 好みが合わない (自分が主導したい人)
        assert all(I.feel(char, st, ctx, 0, record=False, bold=7.3, extra=300, req=req_push)["feel"] in ("refuse", "angry") for _ in range(200))
        fresh(app, cid, char, st, lead=-0.8, dom=-0.9, width=0.6)        # 好みが合う
        base = I.score(char, st, ctx, 0, rng=Mid(), bold=7.3, req=req_push)
        margin = float(I.P("play_margin", 12))
        gap = base["need"] - base["score"]
        f_low = I.feel(char, st, ctx, 0, record=False, rng=Mid(), bold=7.3, extra=gap + margin / 2, req=req_push)
        f_ok = I.feel(char, st, ctx, 0, record=False, rng=Mid(), bold=7.3, extra=gap + margin + 5, req=req_push)
        assert f_low["feel"] == "refuse" and f_low["hard"] == "play" and f_ok["feel"] in ("eager", "shy"), (f_low["feel"], f_ok["feel"])

        class NotNow(Mid):
            def random(self):
                return 0.0                                     # 「今日はそういう気分じゃない」を引く

        f_nn = I.feel(char, st, ctx, 0, record=False, rng=NotNow(), bold=7.3, extra=gap + margin + 30, req=req_push)
        assert f_nn["not_now"] and f_nn["feel"] == "refuse" and f_nn["hard"] == "play", f_nn     # 気分で断っても, 迫って折れる道は無い
        cnt = Counter(I.feel(char, st, ctx, 0, record=False, bold=7.3, extra=random.uniform(-60, 60), req=req_push)["feel"] for _ in range(600))
        assert cnt["reluctant"] == 0 and cnt["shy"] + cnt["eager"] > 0 and cnt["refuse"] > 0, cnt
        gave = gave_stop = 0
        for i in range(25):
            fresh(app, cid, char, st, lead=0.9, dom=0.9, width=0.3)
            c = begin(app, char, st)
            S.move("act", PIN, beat=c["beat"]["id"])
            c = S.rec()
            out = S.move("answer", "press", beat=c["beat"]["id"])
            gave += "ended" not in out
            fresh(app, cid, char, st, lead=-0.8, dom=-0.9, width=0.6)
            c = begin(app, char, st)
            c["act"], c["posture"] = PIN, "back.kneel"
            S._new_beat(c, "stop", time.time(), text="……")
            out = S.move("answer", "press", beat=c["beat"]["id"])
            gave_stop += "ended" not in out
        assert gave == 0 and gave_stop == 0, (gave, gave_stop)
        print("強引なプレイ: OK (合わない人は 200 回とも断る・点が足りないと断る・渋々 0/600・頼んで折れたのは 断り %d/25・合図 %d/25)" % (gave, gave_stop))

        # ---- 6. 知っていく
        fresh(app, cid, char, st, tags={"anal": "ng", "tease": "like", "feet": "none"})
        assert not I.seen(st) and not S.view() if not S.rec() else True
        learned = 0
        for _ in range(40):
            fresh(app, cid, char, st, tags={"anal": "ng", "tease": "like", "feet": "none"})
            c = begin(app, char, st)
            S.move("act", ANAL_FINGER, beat=c["beat"]["id"])
            sn = I.seen(st)
            assert set(sn) <= {"anal"} and sn.get("anal", "ng") == "ng", sn
            learned += "anal" in sn
            app.presence.rec().pop("intim", None)
        assert 15 <= learned <= 39, learned
        fresh(app, cid, char, st)
        ts = I.tagset(char)
        o_in = I.ask_pref(char, st, 0, scene=True, rng=Mid())
        o_out = I.ask_pref(char, st, 0, scene=False, rng=Mid())
        assert abs((o_in["p"] - o_out["p"]) - float(I.P("ask_scene", 0.3))) < 1e-6, "場面の中のほうが答えやすい"
        r = I.rec(char, st)
        r["seen"] = {}
        answered = 0
        for _ in range(60):
            o = I.ask_pref(char, st, 0, scene=True)
            if o["kind"] == "answer":
                answered += 1
                assert ts[o["tag"]] in ("like", "ng") and I.seen(st)[o["tag"]] == ts[o["tag"]] and o["ans"]
        if any(v in ("like", "ng") for v in ts.values()):
            assert answered > 0
        known = {k: v for k, v in ts.items() if v in ("like", "ng")}
        r["seen"] = dict(known)
        st["params"].update(affection=100, trust=100, mood=100)
        assert all(I.ask_pref(char, st, 0, scene=True)["kind"] in ("all", "dodge") for _ in range(30))
        st["params"].update(affection=0, trust=0, mood=0)
        r["arousal"] = 0
        o = I.ask_pref(char, st, 0, scene=False)
        assert o["kind"] == "off" and r.get("asked") == 0, o
        print("知る: OK (NG の断りで知った %d/40・本当の値だけ・場面の中のほうが答えやすい・全部知ったら もう話した・急に聞くと引かれる)" % learned)

        # ---- 7. ふだんの会話の「どういうのが好き？」
        fresh(app, cid, char, st)
        now = time.time()
        import datetime as _dt
        av = app.available(char, st, _dt.datetime.fromtimestamp(now))
        assert "intim_pref" in av
        res = app.act("intim_pref", cid)
        text = str((res.get("entry") or res).get("text") if isinstance(res, dict) else res)
        assert "{ans}" not in text, text
        av = app.available(char, st, _dt.datetime.fromtimestamp(time.time()))
        assert "intim_pref" not in av, "聞いたあとも出ている"
        try:
            app.act("intim_pref", cid)
            raise AssertionError("一日に二度聞けた")
        except ValueError:
            pass
        I.rec(char, st).pop("asked", None)
        with_mode(app, cid, None)
        assert "intim_pref" not in app.available(char, st, _dt.datetime.fromtimestamp(time.time()))
        with_mode(app, cid, "guest")
        app.save_settings({"nsfw": False})
        assert "intim_pref" not in app.available(char, st, _dt.datetime.fromtimestamp(time.time()))
        app.save_settings({"nsfw": True})
        print("ふだんの会話: OK (二人きりの家で出る・{ans} が残らない・一日に一度・離れている / オフなら出ない)")

        # ---- 8. 印と知っていること
        fresh(app, cid, char, st, tags={"anal": "ng", "feet": "like"})
        I.rec(char, st)["seen"] = {"anal": "ng", "feet": "like"}
        c = begin(app, char, st)
        v = S.view()
        mk = {x["id"]: x.get("mark") for x in v["opts"]["acts"]}
        assert mk.get(ANAL_TOUCH) == "ng" and mk.get(FEET_TOUCH) == "like" and mk.get(GAZE) is None, mk
        assert {x["tag"] for x in v["known"]} == {"anal", "feet"} and v["opts"]["ask"]
        L = v["opts"]["labels"]
        assert all(x["m"] in L["m"] and x["t"] in L["t"] and x["k"] in L["k"] for x in v["opts"]["acts"]), "媒体・部位・型の言葉が無い組"
        S.move("ask", beat=c["beat"]["id"])
        v = S.view()
        assert not v["opts"]["ask"] and v["beat"]["text"] and "{ans}" not in v["beat"]["text"]
        app.presence.rec().pop("intim", None)
        print("印: OK (好き ♡ / NG ✕・知っていることの一行・場面で聞くのは一度)")

        # ---- 9. 相手の選び方
        fresh(app, cid, char, st, tags={"anal": "ng", "pain": "none", "show": "ng"}, lead=0.0, dom=0.0, width=0.4)
        c = begin(app, char, st)
        picks = Counter()
        rr = I.rec(char, st)
        for i in range(600):
            rr["arousal"] = random.uniform(0, 100)
            c["act"] = random.choice([KISS, CARESS, FINGER_IN, None])
            pk = S._her_pick(char, st, c, 15.6)
            if not pk:
                continue
            a = acts[pk["act"]]
            picks[pk["act"]] += 1
            assert not a.get("like_only") and "anal" not in (a.get("tags") or []) and "show" not in (a.get("tags") or []), pk
            pd = S.pos_of(a, pk["posture"], pk.get("at"))
            assert pk["posture"] in a["postures"] and S.body.place_ok(pk.get("at"), pk["posture"]), pk
            assert "show" not in (pd.get("tags") or []), pk
            if a.get("play"):
                assert rr["arousal"] >= 35 and I.role_fit(char, *I.role_of(a, pd)) >= float(I.P("play_match", 0.35)), pk
        app.presence.rec().pop("intim", None)
        print("相手の選び方: OK (%d 種. NG・好きでない「好きな人だけ」は選ばない・強引なプレイは合うときだけ)" % len(picks))

        # ---- 10. 後ろで中に出しても妊娠の記録に残らない
        fresh(app, cid, char, st)
        c = begin(app, char, st)
        c["act"], c["posture"], c["cond"] = ANAL_SEX, "fours.kneel", "none"
        n0 = len(I.rec(char, st).get("log") or [])
        S._fin_in(char, st, c, time.time(), asked=True)
        assert len(I.rec(char, st).get("log") or []) == n0
        print("後ろ: OK (中に出しても記録に残らない)")

        # ---- 11. 動くのは相手の値だけ
        pl0 = sorted(app.life.player_state())
        fresh(app, cid, char, st)
        I.ask_pref(char, st, time.time(), scene=False)
        assert sorted(app.life.player_state()) == pl0
        print("あなたの値: OK (新しい値なし)")
        print("ALL OK")
    finally:
        if app is not None:
            try:
                app.close()
            except Exception:      # noqa: BLE001
                pass
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
