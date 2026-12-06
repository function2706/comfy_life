"""あなたと各キャラの間柄 (連絡先 → 家に行ける → 同居), 外で会う・遊びに行く, 自撮り, 嫉妬の確認 (一時データ, 画像生成なし).

    python tools/test_bonds.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store  # noqa: E402
from core import parting as _parting  # noqa: E402
_parting.FIXED = "ok"      # 別れぎわは必ず応じる (引き止めは test_parting で)
from testclock import fix_noon, landed  # noqa: E402

fix_noon(engine)
APPT = {"appointment": "test"}      # 約束して会えたことにする (約束の流れは test_appoint.py)     # 時刻を昼に固定 (流す時刻に左右されないように)



def jealousy_matrix(app, hina, mio):
    """S78 の総当たり: A (ひな) の自覚あり / なし × X (みお) が恋愛 / 友達 / 浅い × 会った時間 0 / 少し / 多い × A と同居か
    × A のそばで X にメッセージ. 気づく見込みと重さの向きが合う."""
    B = app.bonds
    A, X = hina["id"], mio["id"]
    sa, sx = app.state(A), app.state(X)
    now = time.time()
    day = B.with_day(now)
    aware0, stage0 = app.circle.aware, B.stage
    sa_keep = {k: sa.get(k) for k in ("jealous", "with_log", "rview")}
    aff_keep = sa["params"].get("affection", 50)
    view = lambda v: sa.update(rview={X: {"v": v, "t": now, "src": "seen"}})      # noqa: E731  A の見立て (A75 で重さは見立てから)
    MET = {"none": {}, "few": {day: {"meet": 60, "awake": 600, "awake_with": 60}},
           "many": {day: {"visit": 900, "awake": 600, "awake_with": 480}}}
    try:
        for a_aw in (True, False):
            for xk in ("romance", "friend", "shallow"):
                for met in ("none", "few", "many"):
                    for live in (True, False):
                        app.circle.aware = (lambda ch, st, a_aw=a_aw, xk=xk: (a_aw if ch["id"] == A else xk == "romance"))
                        B.stage = (lambda cid, live=live, xk=xk: ("live" if live else "visit") if cid == A else
                                   ("visit" if xk != "shallow" else "contact"))
                        app.set_params({"affection": 80 if xk != "shallow" else 30}, X)
                        sx["with_log"] = dict(MET[met])
                        sa["with_log"] = {day: {"meet": 120, "awake": 600, "awake_with": 120}}
                        sa["params"]["affection"] = 50     # 自覚なしの組は「好意あり (好感度 55 以上. A82)」にも入らないように (それまでの流れで揺れる)
                        view("romance" if xk == "romance" else "friend")
                        w = B.rival_w(A, X, now)
                        r = B.seen_rate(A, X, now) if w > 0 else 0.0
                        tag = (a_aw, xk, met, live)
                        if not a_aw or xk == "shallow":
                            assert w == 0, ("自覚の無い人・浅い相手には嫉妬しない", tag, w)
                            continue
                        if xk == "romance":
                            assert w == 1.0, tag
                        else:
                            assert B.FRIEND_W <= w <= B.FRIEND_W_MAX and w < 1.0, (tag, w)
                            assert (w > B.FRIEND_W) == (met == "many"), ("A より多く会っているほど重い", tag, w)
                        if met == "none":
                            assert r < 0.05, ("会っても連絡してもいなければ, ほぼ気づかない", tag, r)
                        else:
                            assert r > 0.05, tag
                        # 時間で気づく: 会っていなければ (一週間たっても) 気づかない. 多ければ気づく
                        app.world.setdefault("bonds", {})["jealousy_per_day"] = 0.6
                        sa["jealous"] = {}
                        hit = 0
                        for i in range(24 * 7):
                            view("romance" if xk == "romance" else "friend")
                            B.step(hina, sa, now + i * 3600, 1.0)
                            if X in sa["jealous"]:
                                hit = 1
                                break
                        if met == "none":
                            assert not hit, ("会っていないのに気づいた", tag)
        # 会った量は単調: 多いほど気づきやすい / 同居だと見込みが高い
        app.circle.aware = lambda ch, st: True
        B.stage = lambda cid: "visit"
        rates = []
        for met in ("none", "few", "many"):
            sx["with_log"] = dict(MET[met])
            rates.append(B.seen_rate(A, X, now))
        assert rates[0] < rates[1] < rates[2], rates
        # 重さ: 恋愛 > 友達 (同じ受け止めで)
        app.set_params({"affection": 80}, X)
        sx["with_log"] = {}
        B.know_k = lambda *a, **k: 1.0
        app.circle.aware = lambda ch, st: ch["id"] == A      # 2 回とも A は付き合っている (受け止めの形をそろえて, 重さだけ比べる. A82)
        app.set_params({"mood": 60, "trust": 60})
        view("romance")
        dr = B.notice(hina, sa, X, now)
        app.circle.aware = lambda ch, st: ch["id"] == A
        app.set_params({"mood": 60, "trust": 60})
        view("friend")
        df = B.notice(hina, sa, X, now)
        assert dr["mood"] < df["mood"] < 0, ("友達は軽い (でも 0 ではない)", dr, df)
        del B.know_k
        # そばでのメッセージ: A と一緒にいる最中に X へ送ると, 見られることがある (自覚がなければ見られても嫉妬しない)
        B.stage = stage0
        for a_aw in (True, False):
            app.circle.aware = (lambda ch, st, a_aw=a_aw: a_aw if ch["id"] == A else True)
            comp = B.company
            B.company = lambda t=None: [A]
            seen = 0
            for i in range(200):
                sa["jealous"] = {}
                seen += bool(B.seen_msg(X, now))
            B.company = comp
            if a_aw:
                assert 10 < seen < 150, seen
            else:
                assert seen == 0, seen
        # 知っている相手: 受け止めの掛け目は平均 1 のまわりで, 知らない相手より散らばりが大きい (好意の高低では決めない)
        rnd = random.Random(3)
        known, unknown = [], []
        for i in range(300):
            o = "x%d" % i
            app.relations.setdefault(A, {})[o] = {"knows": True, "affinity": rnd.uniform(0, 100)}
            sa["params"]["mood"] = rnd.uniform(20, 80)
            known.append(B.know_k(A, o, sa))
            app.relations[A].pop(o)
            unknown.append(B.know_k(A, o, sa))
        mk, mu = sum(known) / len(known), sum(unknown) / len(unknown)
        sd = lambda xs, m: (sum((x - m) ** 2 for x in xs) / len(xs)) ** 0.5
        assert abs(mk - 1) < 0.12 and abs(mu - 1) < 0.05, (mk, mu)
        assert sd(known, mk) > 2 * sd(unknown, mu), (sd(known, mk), sd(unknown, mu))
        print("jealousy matrix (S78): OK")
    finally:
        app.circle.aware = aware0
        B.stage = stage0
        B.__dict__.pop("stage", None)
        for k, v in sa_keep.items():
            sa[k] = v
        sa["params"]["affection"] = aff_keep
        app.world.setdefault("bonds", {})["jealousy_per_day"] = 0.6


def main():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        B = app.bonds
        # ---- 1. 最初のワールド (以前からの続き) は, 選んでいたキャラと暮らしている
        assert B.stage("hina") == "live" and B.mode("hina") == "home", B.rec()
        assert app.person_view()["bond"]["label"] == "家で一緒"

        # ---- 2. 新しいワールドは, 誰とも暮らしていない
        app.create_world("ひとり暮らし")
        B = app.bonds
        B.readiness = lambda *a: 90.0          # 提案の受け方の揺らぎは test_realism で見る. ここでは受けてもらう
        assert B.stage("hina") == "contact" and B.mode("hina") is None
        st = app.state("hina")
        free = lambda: st.update(override={"activity": "relax", "label": "くつろぎ", "location": "ひなの部屋", "until": 9e12})  # noqa: E731
        free()
        app.set_params({"affection": 40, "trust": 40, "mood": 60, "sleepiness": 0, "energy": 80, "health": 90})
        av = app.person_view()["available"]
        assert not av["talk"]["ok"] and not av["hug"]["ok"] and not av["cook"]["ok"], "離れていると話しかけ・ふれあいはできない"
        assert av["message"]["ok"] and av["call"]["ok"] and not av["cafe"]["ok"], "連絡はできる. お出かけは約束してから"
        assert not av["visit_home"]["ok"] and av["ask_visit"]["ok"], "家に行っていいかは, 仲が浅くても聞ける (受けるかは受ける気持ち ready しだい)"
        try:
            app.act("talk")
            raise AssertionError("離れているのに話しかけられた")
        except ValueError as e:
            assert "一緒にいません" in str(e)
        assert app.visit() is None, "離れている相手は「おかえり」しない"

        # メッセージ: 送るだけ. 返信は相手の状況しだいで, しばらくしてから (画像なし. テンションしだいで自撮り)
        def reply(will=True):
            st["msg_pending"]["due"], st["msg_pending"]["reply"] = time.time() - 1, will
            return app.deliver_due()

        e = app.act("message")["entry"]
        assert e["text"].startswith("（📱") and e.get("sent") and not e["deltas"] and st["msg_pending"], e
        st["cooldowns"] = {}
        app.act("message")
        assert st["msg_pending"]["count"] == 2, "返信前に送り重ねても, 返信は 1 回"
        st["msg_pending"]["due"] = time.time() + 3600
        assert app.deliver_due() == [], "まだ返ってこない"
        lo = B.selfie_chance({"mood": 30, "affection": 40, "stress": 70})
        hi = B.selfie_chance({"mood": 95, "affection": 90, "heart": 60})
        assert lo < 0.05 < hi <= 0.35, (lo, hi)
        # 直前に写真を送っていれば, 次の返事には添えにくい (12/06 「毎ターン贈ってくる」): 最後の 1 枚から 6 時間で戻る・2 枚目から半分
        now = time.time()
        d0 = app.chat.load("hina")
        keep = list(d0["items"])
        assert B.selfie_damp("hina", now) == 1.0
        app.chat.add("hina", "her", "📱『どう？』" + chr(10) + "（📷 自撮りが添えられていた）", kind="smalltalk", t=now - 60, selfie=True)
        assert B.selfie_damp("hina", now) < 0.01
        assert abs(B.selfie_damp("hina", now + 3 * 3600 - 60) - 0.5) < 0.01
        assert B.selfie_damp("hina", now + 7 * 3600) == 1.0
        app.chat.add("hina", "her", "📱『見て』" + chr(10) + "（📷 写真が添えられていた）", kind="her_photo", t=now - 10 * 3600)
        assert abs(B.selfie_damp("hina", now + 7 * 3600) - 0.5) < 0.01          # 24 時間のうちに 2 枚
        assert B.selfie_damp("hina", now + 15 * 3600) == 1.0                    # 10 時間前の分が 24 時間を過ぎ, 最後の 1 枚からも 6 時間以上
        d0 = app.chat.load("hina")
        d0["items"] = keep
        app.chat.save("hina", d0)
        B.selfie_chance = lambda ctx: 1.0
        out = reply()
        assert len(out) == 1 and out[0]["name"] == "ひな", out
        e = app.log("hina")[-1]
        assert e.get("reply") and e.get("selfie") and "selfie" in e["pos"] and "自撮り" in e["text"], e
        assert "msg_pending" not in st and st["last_touch"] > time.time() - 60, "返信が来た = 交流した"
        B.selfie_chance = lambda ctx: 0.0
        st["cooldowns"] = {}
        app.act("message")
        assert reply(will=False) == [] and "msg_pending" not in st, "返信が来ないこともある"
        st["cooldowns"] = {}
        app.act("message")
        st["override"] = {"activity": "bath", "label": "入浴中", "location": "浴室", "until": time.time() + 3600, "busy": True}
        assert reply() == [] and st["msg_pending"]["due"] > time.time(), "入浴中は出てから"
        free()
        st["msg_pending"]["due"] = time.time() - 1
        e = app.state_view()["replies"]
        assert e and e[0]["text"].startswith("📱"), e
        st["cooldowns"] = {}
        app.act("message")
        st["msg_pending"]["t"] -= 25 * 3600
        st["msg_pending"]["due"] = time.time() - 1
        assert app.deliver_due() == [] and "msg_pending" not in st, "一日たっても来なければ, もう来ない"
        print("apart / message / selfie: OK")

        # 離れているときのあなたの予定: 見送りはなく, あなたの行動だけ
        e = app.act("go_out")["entry"]
        assert e["text"].startswith("（") and not e["deltas"], e
        app.presence.back()
        print("narration: OK")

        # 離れている相手からの働きかけ: "apart": true のメッセージだけ. 画像なし. 仲が浅く寂しくなければほとんど来ない
        def tries(n):
            ids = []
            for i in range(n):
                free()
                st["approach"], st["ap_quiet_until"], st["ap_last"] = None, 0, {}
                st["ap_check"] = time.time() - 600
                e = app.presence.live(app.char(), st, time.time())
                if e:
                    ids.append(e["approach"])
                    assert e["text"].startswith("📱") and not e.get("job"), e
            return ids
        app.presence.beat()
        app.set_params({"loneliness": 10, "affection": 30, "mood": 40, "boredom": 60})
        few = tries(200)
        app.set_params({"loneliness": 90, "affection": 80, "mood": 70, "boredom": 60})
        many = tries(200)
        assert all(i.startswith("msg_") for i in few + many), few + many
        assert len(few) < len(many) and 5 <= len(many) <= 60, (len(few), len(many))
        free()
        st["approach"], st["ap_last"] = None, {}
        e = app.presence.fire(app.char(), st, time.time(), app.context(app.char(), st, __import__("datetime").datetime.now()))
        assert e["approach"].startswith("msg_")
        r = landed(app, app.answer_approach("accept"))
        assert r["entry"]["text"].startswith("📱") and r["entry"]["deltas"].get("loneliness", 0) < 0 and not r["job"], r
        print("apart approach: %d -> %d / 200, OK" % (len(few), len(many)))

        # ---- 3. お出かけ = 外で会う (同居していない相手とは, 約束してから). 帰れば別れる
        try:
            app.act("cafe")
            raise AssertionError("約束なしに, 離れている相手とお出かけできる")
        except ValueError as e:
            assert "約束" in str(e)
        app.set_params({"affection": 50})
        st["cooldowns"] = {}
        app.act("cafe", opts=APPT)
        assert B.mode("hina") == "meet" and app.person_view()["available"]["talk"]["ok"], "外で会っている間は話せる"
        app.act("go_home")
        assert B.mode("hina") is None, "家に帰ると別れる"
        print("meet: OK")

        # ---- 4. 家に行ってもいい？ → 遊びに行く → 帰る / 時間切れ
        free()
        B.readiness = lambda *a: 10.0          # 受ける気持ちが低い: 聞けるが, 断られる (間柄は変わらない)
        app.set_params({"affection": 30, "trust": 30})
        app.act("ask_visit")
        assert B.stage("hina") == "contact", "受ける気持ちが低いのに家に行ける仲になった"
        B.readiness = lambda *a: 90.0
        st["cooldowns"] = {}
        app.set_params({"affection": 60, "trust": 60})
        app.act("ask_visit")
        assert B.stage("hina") == "visit"
        app.act("visit_home", opts=APPT)
        # 相手の家ではお客 (お風呂など家主のことはしない. 料理は 1.9.0 から台所を借りて作れる)
        assert B.mode("hina") == "visit" and not app.person_view()["available"]["bath"]["ok"], "相手の家ではお客 (お風呂は借りない)"
        app.act("leave_visit")
        assert B.mode("hina") is None
        st["cooldowns"] = {}
        app.act("visit_home", opts=APPT)
        B.wrec()["with"]["until"] = time.time() - 1
        app.tick("hina")                 # 時間が来た: まず玄関で「帰るね」(A71)
        assert B.mode("hina") == "visit" and (st.get("approach") or {}).get("id") == "leave_door_visit", st.get("approach")
        B.wrec()["with"]["until"] = time.time() - 1      # 返事がないまま
        app.tick("hina")
        assert B.mode("hina") is None, "遊びに来ていた時間が過ぎたら帰る"
        print("visit: OK")

        # ---- 5. 一緒に住まない？ (一人だけ)
        st["cooldowns"] = {}
        app.act("visit_home", opts=APPT)
        app.set_params({"affection": 85, "trust": 85, "mood": 70})
        app.love.begin("hina", time.time(), "test")      # 一緒に住まない？ は付き合っている相手にだけ (A82)
        app.act("ask_live")
        pl = app.moving.plan("hina")                  # 受けた日は予定だけ. 当日に越してくる (S47)
        assert B.stage("hina") == "visit" and pl and pl["to"] == "me", pl
        assert not app.person_view()["available"]["ask_live"]["ok"], "予定のあいだは, もう一度は聞けない"
        app.act("leave_visit")
        st["override"] = {"activity": "relax", "label": "くつろぎ", "location": "自宅", "until": 9e12}
        app.moving.daily(app.char("hina"), st, pl["t"] + 60)
        assert B.stage("hina") == "live" and B.mode("hina") == "home" and B.living() == "hina", (B.stage("hina"), B.mode("hina"))
        # デート: 仲が浅くても誘える. 受ける気持ちが低ければ断られ, お出かけにならず, お金も動かない
        st["cooldowns"] = {}
        free()
        B.readiness = lambda *a: 10.0
        app.set_params({"affection": 20, "trust": 20, "energy": 80})
        if app.phase_at(__import__("datetime").datetime.now())["id"] != "midnight":
            assert app.person_view()["available"]["date"]["ok"], "仲が浅いとデートに誘えない (押せないことで好感度が分かってしまう)"
            m0 = app.life.player_state()["money"]
            r = app.act("date")
            assert (st.get("override") or {}).get("activity") != "date" and B.mode("hina") == "home", st.get("override")
            assert app.life.player_state()["money"] == m0 and "heart" not in r["entry"]["deltas"], r["entry"]
            print("date refused: OK")
        B.readiness = lambda *a: 90.0
        app.set_params({"affection": 85, "trust": 85, "mood": 70})
        st["cooldowns"] = {}
        mio = app.new_character("みお")
        app.select_character("hina")
        B.set_stage(mio["id"], "visit")
        sm = app.state(mio["id"])
        sm["override"] = {"activity": "relax", "label": "くつろぎ", "location": "みおの部屋", "until": 9e12}
        app.set_params({"affection": 90, "trust": 90}, mio["id"])
        app.select_character(mio["id"])
        app.act("visit_home", mio["id"], opts=APPT)
        assert B.mode(mio["id"]) == "visit" and B.mode("hina") is None, "みおの家にいる間, ひなとは離れている"
        assert not app.person_view(mio["id"])["available"]["ask_live"]["ok"], "同居は一人だけ"
        try:
            B.set_stage(mio["id"], "live")
            raise AssertionError("二人目と同居できてしまう")
        except ValueError:
            pass
        app.act("leave_visit", mio["id"])
        assert B.mode("hina") == "home", "帰ればひなと一緒"
        print("live: OK")

        # ---- 6. 嫉妬: ひなは, あなたとみおの深い仲に気づく (性格で強さが違う)
        app.select_character("hina")
        hina = app.char("hina")
        before = dict(st["params"])
        d1 = B.notice(hina, st, mio["id"], time.time())
        assert d1.get("mood", 0) < 0 and d1.get("trust", 0) < 0, d1
        assert any("みお" in x["tell"] for x in app.life.reasons(st, time.time())), "機嫌の理由に残る"
        assert app.relation("hina", mio["id"])["knows"], "相手のことを知る"
        assert st["params"]["mood"] < before["mood"]
        hina["persona_id"] = "amaenbo"
        app.set_params({"mood": 60, "trust": 60})
        da = B.notice(hina, st, mio["id"], time.time())
        hina["persona_id"] = "cool"
        app.set_params({"mood": 60, "trust": 60})
        dc = B.notice(hina, st, mio["id"], time.time())
        assert da["mood"] < dc["mood"] < 0, (da, dc)
        hina["persona_id"] = ""
        # 時間経過でも気づく (気づいてから日が浅ければ繰り返さない). 気づくのは行動から: 最近みおと会っている
        st["jealous"] = {}
        sm["with_log"] = {B.with_day(time.time()): {"meet": 300, "awake": 600, "awake_with": 300}}
        app.world.setdefault("bonds", {})["jealousy_per_day"] = 200
        st["last_tick"] = time.time() - 3600
        app.tick("hina")
        assert mio["id"] in st["jealous"], "一緒に暮らしていて, ほかの人と深い仲だと気づく"
        t0 = st["jealous"][mio["id"]]
        st["last_tick"] = time.time() - 3600
        app.tick("hina")
        assert st["jealous"][mio["id"]] == t0, "すぐには繰り返さない"
        app.world["bonds"]["jealousy_per_day"] = 0.6
        print("jealousy: OK")
        jealousy_matrix(app, hina, mio)

        # ---- 7. 同居をやめる / キャラを消す
        app.set_params({"mood": 70, "trust": 70, "affection": 70})
        app.act("move_out")
        pl = app.moving.plan("hina")
        assert B.stage("hina") == "live" and pl and pl["to"] == "out", "当日までは同居のまま (荷物をまとめている. S47)"
        app.moving.daily(hina, st, pl["t"] + 60)
        assert B.stage("hina") == "visit" and B.living() is None and B.mode("hina") is None
        assert not app.moving.knows("hina"), "出ていった先の家は知らない" 
        assert st["params"]["trust"] < 60
        # 同居していない相手: 同居前提のセリフを出さない / 相手の家から出かければ別れる
        from datetime import datetime
        ctx = app.context(hina, st, datetime.now())
        greet, home = app.action("greet"), app.action("go_home")
        for ph, mode in (("noon", "meet"), ("noon", "visit"), ("evening", "meet")):
            ctx.update(phase=ph, stage="visit", with_mode=mode, repeat=0)
            t = app.pick_reaction(greet, ctx).get("text", "")
            assert t and "一緒に住" not in t and "晩ごはん" not in t, (ph, mode, t)
        ctx.update(energy=10, with_mode="meet")
        assert "ただいま" not in app.pick_reaction(home, ctx)["text"]
        free()
        app.set_params({"mood": 70})
        st["cooldowns"] = {}
        app.act("visit_home", opts=APPT)
        assert B.mode("hina") == "visit" and app.visit() is None, "遊びに来ている間は「おかえり」しない"
        e = app.act("go_work")["entry"]
        assert e["text"].startswith("（ひなと別れて") and B.mode("hina") is None, e["text"]
        assert app.come_back()["entry"]["text"].startswith("（"), "離れている相手は出迎えない"
        try:
            app.delete_character(mio["id"])                 # 知り合っている人の定義は消せない
            raise AssertionError("消せてしまう")
        except ValueError:
            pass
        print("move out / delete: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
