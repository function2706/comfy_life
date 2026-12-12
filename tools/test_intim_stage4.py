"""NSFW モード 段 4 (S119 = A90 段 4): 道具・コスプレ・窓際・ホテル・記念日の夜 (core/intimscene.py・core/intimacy.py・
core/items.py の大人の品・core/places.py の大人の場所・defaults/intimacy.json・actions の intim_hotel / intim_hotel_night).

モードがオフなら大人の品・大人の店・ホテル・ホテルに誘うがどこにも出ない (一人の外出の行き先・相手の予定や誘いの候補 OUT_PLACES にも
入らない) / 段 4 で足したタグはタグごとの乱数で引く (前からのタグの好き / NG が入れ替わらない) /
道具: 持ち物にあるときだけ選べる (押せる = できる)・相手の道具は相手の家で, 相手が出してきてから頼める・ローションは場面で一度だけ減る・
浣腸は使うと減る・ローション無しの後ろは受けにくく合図が出やすい (点の内訳) / 口枷の合図は手で /
コスプレ: 相手の家なら持っている衣装・あなたの家に来ているだけなら出ない・ホテルは貸し出し (代金) / 窓際の場所 (exhibit. 相手が立っているときだけ. S124) /
ホテル: 外で会っているときだけ誘える・受けたら一緒に向かい, 着いたら部屋で誘える・場面が終わってもホテルのまま (別れない)・
休憩は決まった時間・泊まりは翌朝まで・泊まりの夜は寝ても別れない・相手も寝る時間には寝る / 記念日の夜は受けやすい.
一時データで. 見込み 1 分.

    python tools/test_intim_stage4.py
"""
import datetime as _dt
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import engine, geo as geo_mod, items as items_mod, places as places_mod, store  # noqa: E402
from testclock import fix_noon  # noqa: E402


def with_mode(app, cid, mode):
    app.bonds.wrec()["with"] = {"cid": cid, "mode": mode, "t": time.time() - 60, "until": time.time() + 3 * 3600} if mode else None
    if mode in ("guest", "home", "visit"):
        app.presence.rec()["mode"] = "here"


def warm(st):
    st["params"].update(affection=95, trust=90, mood=80, energy=90, sleepiness=10, hygiene=90, health=100, stress=20)


def fresh(app, cid, char, st, mode="guest", **intim):
    S = app.intimscene
    if S.rec():
        app.presence.rec().pop("intim", None)
    st["override"] = None
    st["approach"] = None
    st.pop("intim_dress", None)
    with_mode(app, cid, mode)
    warm(st)
    char["intim"] = dict({"casual": 1.0, "open": 9.5, "cap": 3, "raw": 0.5, "carry": 0.0}, **intim)
    r = app.intimacy.rec(char, st)
    r.update(want=80, arousal=0, fam=3.0, pushed=[], gave_in=[], asks=[], ref_until=0, unmet=0, you_no=[], toys_seen=[])
    r.pop("refused", None)
    app.life.player_state()["stamina"] = 100.0
    app.life.player_state()["money"] = 200000


def begin(app, char, st, feel="eager"):
    return app.intimscene.begin(char, st, feel, "you", time.time())


SEX = "you.genital.vagina.insert"      # 行為の id (〈媒体〉で〈部位〉を〈型〉. S123)
CARESS = "you.hand.belly.touch"
ANAL_TOY, ANAL_FINGER, ENEMA, ROTOR = "you.anal_toy.anus.insert", "you.hand.anus.insert", "you.enema.anus.insert", "you.rotor.genital.touch"


def ask(app, aid, tries=8, kind="act"):
    """あなたの番で aid を頼む (kind: act / gear / costume). くじで断られたら, 頼むのをやめて頼み直す (受けるかの判定そのものは test_intim_scene で)."""
    for _ in range(tries):
        v = app.intim_view()
        if not v:
            return False
        if v["beat"]["kind"] != "go":
            app.intim_move("answer", "drop" if v["beat"]["kind"] == "refused" else v["answers"][0]["id"], v["beat"]["id"])
            continue
        app.intimacy.rec(app.char(v["cid"]), app.state(v["cid"]))["asks"] = []
        app.intim_move(kind, aid, v["beat"]["id"])
        c = app.intimscene.rec()
        if c and kind == "act" and c.get("act") == aid.split(":")[0]:
            return True
        if c and kind == "gear" and aid.split(":")[1] in c["gear"]["her"].values():
            return True
        if c and kind == "costume" and c.get("costume") == aid:
            return True
    return False


def opt_ids(app, col="acts"):
    v = app.intim_view()
    return [x["id"] for x in v["opts"][col]] if v and v.get("opts") else []


def main():
    random.seed(119)
    fix_noon(engine)
    geo_mod.INSTANT = True
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        cid = app.settings["active_character"]
        char = app.chars[cid]
        char["age"] = 24
        st = app.state(cid)
        I, S = app.intimacy, app.intimscene
        app.bonds.set_stage(cid, "visit")
        cfg = I.cfg()

        # ---- 1. オフ: 大人の品・店・ホテルがどこにも出ない
        assert not set(places_mod.ADULT_PLACES) & set(places_mod.OUT_PLACES + places_mod.ROUTINE_OUT + places_mod.INVITE_PLACES)
        assert not set(places_mod.ADULT_PLACES) & set(app.places.out_choices()) and not set(places_mod.ADULT_PLACES) & set(app.places.view()["places"])
        cat = [i["id"] for i in app.items.catalog_view()["items"]] if hasattr(app.items, "catalog_view") else []
        assert not set(items_mod.ADULT) & set(cat), "オフなのに大人の品が一覧にある"
        with_mode(app, cid, "meet")
        av = app.available(char, st, _dt.datetime.now())
        assert "intim_hotel" not in av and "intim_hotel_night" not in av
        try:
            app.act("intim_hotel", cid)
            raise AssertionError("オフなのにホテルに誘えた")
        except ValueError:
            pass
        app.save_settings({"nsfw": True})
        assert "adult_shop" in app.places.out_choices() and "love_hotel" not in app.places.out_choices()     # ホテルは一人では行かない
        assert {"adult_shop", "love_hotel"} <= set(app.places.view()["places"])
        assert not set(places_mod.ADULT_PLACES) & set(places_mod.OUT_PLACES + places_mod.INVITE_PLACES)      # 相手の予定・誘いには入らない
        sold = [i["id"] for i in items_mod.CATALOG.values() if items_mod.sold_at(i, "adult_shop")]
        assert {"rotor", "rope", "lotion", "bougie"} <= set(sold) and all(i in items_mod.ADULT for i in sold)
        print("オフ / オン: OK (品・店・ホテル・誘うコマンド。オンでも一人でホテルへは行けず、相手の予定にも入らない)")

        # ---- 2. 段 4 のタグは, 前からのタグのくじを動かさない
        late = {k for k, d in cfg["tags"].items() if d.get("late")}
        assert late == {"toy", "bind", "blind", "gag", "enema", "urethra", "strap", "cosplay", "exhibit"}, late
        acts = S.acts()
        for a in acts.values():
            assert all(t in cfg["tags"] for t in a.get("tags") or []) and all(i in items_mod.CATALOG for i in a.get("items") or []), a["id"]
            app.prompts.get("intim.n." + a["named"] if a.get("named") else "intim.k." + a["type"])
        for g in S.body.gear():
            assert g in items_mod.CATALOG and all(t in cfg["tags"] for t in S.body.gear()[g].get("tags") or []), g
        app.prompts.get("intim.posture.window")
        tags_now = cfg["tags"]
        for n in range(40):
            ch = dict(char, id="c%d" % n, intim={})
            full = I.tagset(ch)
            cfg["tags"] = {k: d for k, d in tags_now.items() if not d.get("late")}
            old = I.tagset(ch)
            cfg["tags"] = tags_now
            assert all(full[k] == old[k] for k in old), "段 4 のタグを足したら, 前からのタグの好き / NG が変わった"
        print("タグ: OK (段 4 のタグ 9・前からのタグの好き / NG は 40 人とも同じ)")

        # ---- 3. 道具: 持ち物にあるときだけ / ローション / 浣腸 / 相手の道具
        fresh(app, cid, char, st, tags={t: "like" for t in cfg["tags"]})
        begin(app, char, st)
        ids = opt_ids(app)
        assert "on:blindfold:0" not in opt_ids(app, "gear") and ROTOR not in ids, ids
        try:
            app.intim_move("gear", "on:blindfold:0", app.intim_view()["beat"]["id"])
            raise AssertionError("持っていない目隠しが使えた")
        except ValueError:
            pass
        app.items.add("blindfold", 1)
        app.items.add("lotion", items_mod.unit("lotion"))
        assert "on:blindfold:0" in opt_ids(app, "gear")
        assert ask(app, "on:blindfold:0", kind="gear")
        assert app.items.count("blindfold") == 1, "目隠しは減らない"
        app.intim_move("stop", None, None)
        if S.rec():
            v = app.intim_view()
            app.intim_move("answer", "no", v["beat"]["id"])
        # ローション: 後ろの行為で一度だけ減る
        fresh(app, cid, char, st, tags={t: "like" for t in cfg["tags"]})
        c = begin(app, char, st)
        for p in ("bottom", "panties", "dress"):
            c["her"][p] = False
        app.items.add("anal_toy", 1)
        n0 = app.items.count("lotion")
        assert ask(app, ANAL_TOY) and ask(app, ANAL_FINGER) and ask(app, ANAL_TOY)
        assert S.rec().get("lube") == "mine"
        assert app.items.count("lotion") == n0 - 1, (n0, app.items.count("lotion"))
        if S.rec():
            S.interrupt(time.time(), "other")
        # ローション無しの後ろ: 点が下がる (内訳に出る) と, 合図が出やすい
        fresh(app, cid, char, st, tags={t: "like" for t in cfg["tags"]})
        app.items.add("lotion", -app.items.count("lotion"))
        c = begin(app, char, st)
        for p in ("bottom", "panties", "dress"):
            c["her"][p] = False
        ctx = app.context(char, st, _dt.datetime.now())
        a = acts[ANAL_TOY]
        base = I.score(char, st, ctx, time.time(), rng=random.Random(1), bold=a["bold"], extra=0, req=I.req_of(a, None))
        lacking = I.score(char, st, ctx, time.time(), rng=random.Random(1), bold=a["bold"], extra=-float(S.sc("lube_k", 14)), req=I.req_of(a, None))
        assert lacking["score"] < base["score"]
        S.interrupt(time.time(), "other")
        # 浣腸: 使うと減る
        fresh(app, cid, char, st, tags={t: "like" for t in cfg["tags"]})
        app.items.add("enema", items_mod.unit("enema"))
        n0 = app.items.count("enema")
        c = begin(app, char, st)
        for p in ("bottom", "panties", "dress"):
            c["her"][p] = False
        c["act"], c["posture"] = CARESS, "sit.sit"
        assert acts[ENEMA]["at"] == "bathroom" and S.move_to(c, acts[ENEMA])[1] == "bathroom"      # 浣腸は浴室で (S124: 場所)
        S._apply(char, st, c, {"kind": "act", "act": ENEMA, "posture": acts[ENEMA]["postures"][0], "at": "bathroom"}, time.time(), by="you")
        assert c["at"] == "bathroom" and not any(x["id"].startswith("@") for x in S.posture_opts(c, acts[ENEMA]))
        assert app.items.count("enema") == n0 - 1
        S.interrupt(time.time(), "other")
        # 相手の道具: 相手の家で, 相手の番に出してくる → 次からは頼める. あなたの家に来ているだけなら出ない
        fresh(app, cid, char, st, mode="visit", toys=["rotor"], tags={t: "like" for t in cfg["tags"]})
        app.items.add("rotor", -app.items.count("rotor"))
        c = begin(app, char, st)
        assert c["her_toys"] == ["rotor"] and c["closet"]
        assert ROTOR not in opt_ids(app) and "on:rotor:0" not in opt_ids(app, "gear"), "相手が出す前から, 相手の道具を頼めた"
        c["her"]["bottom"] = c["her"]["dress"] = False
        S._apply(char, st, c, {"kind": "act", "act": ROTOR, "posture": acts[ROTOR]["postures"][0]}, time.time(), by="her")
        assert "rotor" in (I.rec(char, st).get("toys_seen") or []) and any("自分のローター" in x["text"] for x in c["log"])
        S._apply(char, st, c, {"kind": "act", "act": CARESS, "posture": "back.back"}, time.time(), by="you")
        assert ROTOR in opt_ids(app) and "on:rotor:0" in opt_ids(app, "gear"), "出してきたあとも頼めない"
        S.interrupt(time.time(), "other")
        fresh(app, cid, char, st, mode="guest", toys=["rotor"])
        c = begin(app, char, st)
        assert c["her_toys"] == [] and ROTOR not in opt_ids(app), "あなたの家に来ているだけなのに相手の道具がある"
        S.interrupt(time.time(), "other")
        # 相手の選び方: 持っていない道具の行為は選ばない
        fresh(app, cid, char, st, mode="guest", tags={t: "like" for t in cfg["tags"]})
        for k in list(items_mod.ADULT):
            app.items.add(k, -app.items.count(k))
        c = begin(app, char, st)
        I.rec(char, st)["arousal"] = 90
        for _ in range(200):
            pk = S._her_pick(char, st, c, 12.0)
            assert not pk or not acts[pk["act"]].get("items"), pk
        S.interrupt(time.time(), "other")
        print("道具: OK (持ち物にあるときだけ・減らない / ローションは一度だけ・浣腸は減る・ローション無しは点が下がる・相手の道具は出してから)")

        # ---- 4. 口枷の合図は手で
        fresh(app, cid, char, st, tags={t: "like" for t in cfg["tags"]})
        app.items.add("gag", 1)
        c = begin(app, char, st)
        c["act"], c["posture"], c["now"] = CARESS, "back.kneel", "eager"
        c["gear"]["her"]["mouth"] = "gag"
        old = S.sc
        S.sc = lambda k, d=0.0: 1.0 if k == "stop_base" else old(k, d)
        try:
            S._turn(char, st, c, time.time())
        finally:
            S.sc = old
        c = S.rec()
        assert c and c["beat"]["kind"] == "stop" and "手で合図" in (c["beat"].get("text") or ""), c and c.get("beat")
        app.intim_move("answer", "stop", c["beat"]["id"])
        print("口枷: OK (合図は手で・やめるで止まる)")

        # ---- 5. コスプレ
        W = app.wardrobe
        cos = next(o for o in W.all() if o.get("group") == "costume")
        char["clothes"] = [x for x in char.get("clothes") or [] if x.get("id") != cos["id"]]
        fresh(app, cid, char, st, mode="visit", tags={t: "like" for t in cfg["tags"]})
        begin(app, char, st)
        assert not opt_ids(app, "dress"), "持っていない衣装が出た"
        S.interrupt(time.time(), "other")
        W.give_to(char, cos["id"], "test")
        fresh(app, cid, char, st, mode="visit", tags={t: "like" for t in cfg["tags"]})
        begin(app, char, st)
        cos_ids = opt_ids(app, "dress")
        assert cos_ids, opt_ids(app, "dress")
        assert ask(app, cos_ids[0], kind="costume")
        c = S.rec()
        assert c and c.get("costume") and c["base"]["pos"] == (W.get(cos["id"]) or {}).get("pos", c["base"]["pos"])
        assert any("に着替えた" in x["text"] for x in c["log"])
        # 脱いでいなくても, 絵の服は衣装 (12/13 の直し: 前は脱いだ所が無いと元の服のまま描いていた)・服の欄は衣装の名前・絵を作り直す
        outfit = app.scene_at(char, st, _dt.datetime.now())["outfit"]
        assert c["base"]["pos"] and c["base"]["pos"] in outfit, (outfit, c["base"]["pos"])
        assert c["costume_name"] in (app.intim_view() or {}).get("her_wear", []), (app.intim_view() or {}).get("her_wear")
        assert "|%s|" % c["costume"] in S._sig(c)
        S.interrupt(time.time(), "other")
        fresh(app, cid, char, st, mode="guest")
        begin(app, char, st)
        assert not opt_ids(app, "dress"), "来ているだけなのに衣装が出た"
        S.interrupt(time.time(), "other")
        print("コスプレ: OK (相手の家で持っている衣装だけ・着替えると絵の服が衣装に・来ているだけなら出ない)")

        # ---- 6. 窓際 (exhibit)
        B = S.body                                             # 窓際は場所 (S124): 相手が立っているときだけ行ける. タグは exhibit
        assert "exhibit" in B.places()["window"]["tags"] and any(B.place_ok("window", p) for p in acts[SEX]["postures"])
        c0 = {"posture": "stand.stand~", "at": None}
        assert "@window" in [x["id"] for x in S.posture_opts(c0, acts[SEX])]
        assert "@window" not in [x["id"] for x in S.posture_opts(dict(c0, posture="back.kneel"), acts[SEX])]
        assert "exhibit" in S._req(acts[SEX], S.pos_of(acts[SEX], "stand.stand~", "window"))["tags"]
        print("窓際: OK")

        # ---- 7. ホテル
        fresh(app, cid, char, st, mode="guest")
        app.act("walk", cid)
        assert app.bonds.mode(cid) == "meet", app.bonds.mode(cid)
        av = app.available(char, st, _dt.datetime.now())
        assert av.get("intim_hotel", {}).get("ok") and av["intim_hotel"].get("move_on"), av.get("intim_hotel")
        assert not av.get("intim_invite", {}).get("ok") if "intim_invite" in av else True, "外でベッドに誘えた"
        money = app.life.player_state()["money"] + app.life.her_money(st)["a"]
        res = app.outing_move(aid="intim_hotel")
        assert not res.get("refused"), res
        ov = st.get("override") or {}
        if ov.get("place") != "love_hotel":           # 断られた (くじ): もう一度だけ, 点を上げて
            I.rec(char, st)["asks"] = []
            res = app.outing_move(aid="intim_hotel")
            ov = st.get("override") or {}
        assert ov.get("place") == "love_hotel", (ov, res.get("entry", {}).get("text"))
        assert abs(ov["until"] - (time.time() + float(cfg["hotel"]["rest_h"]) * 3600)) < 120, "休憩の長さ"
        assert app.life.player_state()["money"] + app.life.her_money(st)["a"] <= money - 5500, "ホテル代を払っていない (払い方はいつもの方針)"
        assert I.at_hotel(cid) and not I.hotel_night(cid)
        av = app.available(char, st, _dt.datetime.now())
        assert av.get("intim_invite", {}).get("ok"), av.get("intim_invite")
        assert "intim_hotel" not in av or not av["intim_hotel"]["ok"], "ホテルにいるのにまた誘えた"
        for _ in range(5):
            I.rec(char, st)["asks"] = []
            app.act("intim_invite", cid)
            if S.rec():
                break
        c = S.rec()
        assert c and c["hotel"] and not c["closet"] and c["her_toys"] == [], c
        assert (st.get("override") or {}).get("place") == "love_hotel", "場面に入ったらホテルの一時シーンが消えた"
        cos_ids = opt_ids(app, "dress")
        assert len(cos_ids) == len([o for o in W.all() if o.get("group") == "costume"]), "ホテルの貸し出しの衣装"
        m0 = app.life.player_state()["money"]
        S._apply(char, st, c, {"kind": "costume", "costume": cos_ids[0]}, time.time(), by="you")
        assert app.life.player_state()["money"] == m0 - int(S.sc("costume_fee", 1000)), "衣装の貸し出し代"
        S.interrupt(time.time(), "other")
        assert (st.get("override") or {}).get("place") == "love_hotel" and app.bonds.mode(cid) == "meet", "場面が終わったら別れた"
        assert I.offer_why(char, st, time.time()) is None
        # 部屋の外 (着く前・出たあと) では誘えない
        ov = st["override"]
        ov["arr"] = time.time() + 600
        assert not I.at_hotel(cid) and I.offer_why(char, st, time.time())
        ov["arr"] = time.time() - 600
        # 泊まり: 夜だけ・翌朝まで・寝ても別れない・相手も寝る
        fresh(app, cid, char, st, mode="guest")
        app.act("walk", cid)
        ph = engine.App.phase_at
        engine.App.phase_at = lambda self, dt: {"id": "night", "label": "夜", "pos": "", "neg": ""}
        try:
            for _ in range(4):
                I.rec(char, st)["asks"] = []
                res = app.outing_move(aid="intim_hotel_night")
                if (st.get("override") or {}).get("place") == "love_hotel":
                    break
        finally:
            engine.App.phase_at = ph
        ov = st["override"]
        assert ov.get("place") == "love_hotel" and ov.get("hotel_night"), ov
        dt = _dt.datetime.fromtimestamp(time.time())
        day = dt.date() if dt.hour < 5 else dt.date() + _dt.timedelta(days=1)
        co = _dt.datetime(day.year, day.month, day.day).timestamp() + float(cfg["hotel"]["checkout_h"]) * 3600
        assert abs(ov["until"] - co) < 120, "泊まりは翌朝のチェックアウトまで"
        assert I.hotel_night(cid)
        sch = engine.App.scheduled_scene
        engine.App.scheduled_scene = lambda self, ch, d: dict(sch(self, ch, d), asleep=True, activity="sleep")
        try:
            sc = app.scene_at(char, st, _dt.datetime.now())
            assert sc["asleep"] and sc["label"] == "ホテルで寝ている", sc["label"]
        finally:
            engine.App.scheduled_scene = sch
        engine.App.phase_at = lambda self, dt: {"id": "night", "label": "夜", "pos": "", "neg": ""}
        try:
            app.act("go_sleep", cid)
        finally:
            engine.App.phase_at = ph
        assert app.bonds.mode(cid) == "meet" and app.presence.rec()["mode"] == "sleep", "泊まりの夜に寝たら別れた"
        app.presence.back(time.time())
        print("ホテル: OK (外で会っているときだけ・休憩は 3 時間・泊まりは翌朝まで・部屋で誘える・終わってもホテルのまま・"
              "貸し出しの衣装・寝ても別れない・相手も寝る)")

        # ---- 8. 記念日の夜
        fresh(app, cid, char, st, mode="guest")
        ctx = dict(app.context(char, st, _dt.datetime.now()), phase="night")
        s0 = I.score(char, st, ctx, time.time(), rng=random.Random(3))["score"]
        st["celeb"] = {"date": _dt.date.today().isoformat(), "E": 1.0, "events": [{"kind": "birthday", "what": "誕生日"}]}
        s1 = I.score(char, st, ctx, time.time(), rng=random.Random(3))["score"]
        assert abs(s1 - s0 - float(cfg["score"]["anniv"])) < 1e-6, (s0, s1)
        w0 = I.ask_w(char, st, ctx, time.time())
        st["celeb"]["E"] = 0.0
        w1 = I.ask_w(char, st, ctx, time.time())
        assert w0 > w1 or w1 == 0
        st.pop("celeb", None)
        print("記念日の夜: OK (受けやすさ +%s × 気にする度合い・誘いやすさ)" % cfg["score"]["anniv"])

        # ---- 9. 翌朝の様子: 夜に過ごして一緒に朝を迎えたときだけ, 一度だけ. 場面の終わり方で様子が違う
        P = app.presence
        mk = {k: app.presence.find("intim_morning_" + k) for k in ("glow", "quiet", "awkward")}
        assert all(mk.values())
        night = _dt.datetime.now().replace(hour=23, minute=0).timestamp()
        morning = night + 8 * 3600
        fresh(app, cid, char, st, mode="guest")
        I._mark_morning(char, st, night, "glow")
        assert not I.rec(char, st).get("morning"), "泊まらない来客の夜に, 翌朝の様子が残った"
        app.bonds.with_rec()["stay"] = {"t": night}
        for kind in ("glow", "quiet", "awkward"):
            I._mark_morning(char, st, night, kind)
            ctx = dict(app.context(char, st, _dt.datetime.fromtimestamp(morning)), apart=False, asleep=False)
            ok = {k: I.ap_ok(char, st, a, ctx, morning) for k, a in mk.items()}
            assert ok == {k: k == kind for k in mk}, (kind, ok)
        st.setdefault("ap_last", {})["intim_morning_awkward"] = morning
        assert not I.ap_ok(char, st, mk["awkward"], ctx, morning + 60), "翌朝の様子が二度出る"
        I._mark_morning(char, st, _dt.datetime.now().replace(hour=15).timestamp(), "glow")
        assert I.rec(char, st)["morning"]["t"] == night, "昼に過ごしたのに翌朝の様子になった"
        app.bonds.with_rec().pop("stay", None)
        print("翌朝の様子: OK (泊まり・同居・ホテルの泊まりの夜だけ・終わり方で 3 通り・一度だけ)")

        # ---- 10. 浮気と嫉妬: 体の関係があれば弱い自覚 (割り切る人は除く)・ほかの人から見れば恋愛・欲求不満は条件の一つ
        C = app.circle
        fresh(app, cid, char, st, mode="guest", casual=0.2)
        r = I.rec(char, st)
        r.update(n=1, last=time.time() - 86400)
        assert not app.love.lover(cid)
        if True:
            assert C.intimate(char, st) and C.crush(char, st), "体の関係があるのに弱い自覚が無い"
            char["intim"]["casual"] = 0.9
            assert not C.intimate(char, st) and C.intimate(char, st, casual_ok=True), "割り切る人"
            assert app.bonds.romantic(cid), "ほかの人から見れば恋愛"
            r["last"] = time.time() - 61 * 86400
            assert not C.intimate(char, st, casual_ok=True), "60 日より前の関係"
        n0 = C._neglect(char, st, time.time())
        r["unmet"] = 80
        assert C._neglect(char, st, time.time()) == n0 + 1
        app.save_settings({"nsfw": False})
        assert C._neglect(char, st, time.time()) == n0 and not C.intimate(char, st, casual_ok=True), "オフでも効いている"
        app.save_settings({"nsfw": True})
        r["unmet"] = 0
        print("浮気と嫉妬: OK (体の関係で弱い自覚・割り切る人は除く・ほかから見れば恋愛・60 日・欲求不満は条件 1 つ・オフなら無し)")

        # ---- 11. 迫った噂: 知っている人に伝わる (20 歳以上だけ)・聞いた人は受けにくく・一度だけ触れる
        b = app.new_character("みお", stage="contact")["id"]
        if True:
            ob, sb = app.chars[b], app.state(b)
            ob["age"] = 25
            app.save_relations(cid, {b: {"knows": True, "kind": "", "affinity": 100}})
            ctx_b = app.context(ob, sb, _dt.datetime.now())
            s_before = I.score(ob, sb, ctx_b, time.time(), rng=random.Random(5))["score"]
            told = []
            for _ in range(30):
                told = I.spread(char, st, 4.0, time.time(), rng=random.Random(_))
                if told:
                    break
            assert told == [b], told
            s_after = I.score(ob, sb, ctx_b, time.time(), rng=random.Random(5))["score"]
            assert s_after < s_before and I.heard(sb, time.time()) == 1
            ah = app.presence.find("intim_heard")
            cb = dict(ctx_b, apart=False, asleep=False)
            assert I.ap_ok(ob, sb, ah, cb, time.time())
            sb.setdefault("ap_last", {})["intim_heard"] = time.time() + 1
            assert not I.ap_ok(ob, sb, ah, cb, time.time() + 2), "噂に二度触れる"
            ob["age"] = 19
            sb["intim"]["heard"] = []
            assert not any(I.spread(char, st, 4.0, time.time(), rng=random.Random(k)) for k in range(30)), "20 歳未満に伝わった"
            print("迫った噂: OK (知っている人に伝わる・聞いた人は受けにくい・一度だけ触れる・20 歳未満には伝わらない)")

        # ---- 12. モードを切ったら, ホテルを出る
        fresh(app, cid, char, st, mode="guest")
        app.act("walk", cid)
        for _ in range(5):
            I.rec(char, st)["asks"] = []
            app.outing_move(aid="intim_hotel")
            if (st.get("override") or {}).get("place") == "love_hotel":
                break
        assert I.at_hotel(cid)
        app.save_settings({"nsfw": False})
        I.sweep(time.time())
        assert (st.get("override") or {}).get("until", 0) <= time.time() and not I.at_hotel(cid)
        app.tick(cid)
        assert not I.at_hotel(cid) and not I.hotel_night(cid)
        assert app.bonds.mode(cid) is None or (st.get("override") or {}).get("door"), "モードを切ったのに別れの流れに入らない"
        app.save_settings({"nsfw": True})
        print("モードを切る: OK (ホテルを出て別れる)")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
