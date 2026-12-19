"""NSFW モード 段 2 (S117 = A90 段 2. core/intimscene.py・defaults/intimacy.json の acts / postures / parts / scene / tease・
defaults/prompts.json の intim.*・actions の intim_tease・approaches の intim_tease_her).

定義 (行為の文法 S123: 成り立つ組 = 媒体の出せる型 ∩ 部位の受けられる型 の総当たりと一覧が一致・男女の体の違い・体液は媒体にしない・名前の付く組・体勢・服・絵の層・タグは定義の一覧のもの・古い行為の層の遡及. 段 4 の道具・場所・コスプレは tools/test_intim_stage4.py) / モードがオフなら何も出ない (ちょっかい・絵のタグ・選ぶ候補) /
画面で押せる = 本当にできる (場面のどの切れ目でも, 出ている候補はどれも ValueError にならず, 出ていない行為・体勢・服は必ず断られる) /
服で出来る行為が決まる (要る部品が外れるまで出ない. 下着は上下に分かれる・順に脱ぐ) / 開放度の壁: 壁の外の行為は何度頼んでも受けない・
それでも頼むでも折れない / 相手の合図のあと黙って続ける道が無い (やめる・頼む・待つ のどれでも) / あなたがやめると, 頼み込まれても断れば必ず止まる /
中に出す: raw の低い人は高まりで受けやすくならない (式で)・聞かずに出すと止められるか重く響く (どちらでも log が残る or 外)・
避妊具の中は判定の外 / 中断: ほかのコマンド・電話・離れる・ほかの人・何も選ばない (閉じた)・モード・年齢・二重に始める /
切れ目の id が違えば押せない (二重に押す) / 終わったあとの服の乱れ (本人が直す・出かける・着せ替えで戻る) / 絵: 行為・体勢・服が
変わったときだけ・生成中は作らない・一人称と体勢と服のタグが入る / 脱衣ゲームと同じ服の外し方 (wardrobe.without) /
日常のちょっかい: 出す条件 (映画の最中でも出る)・選ばないと押せない・邪魔の重さ・断られて頼んで折れても場面に入らない /
相手からのちょっかい: 受けると高まる / 動くのは相手の値と, あなたの体力・清潔だけ / 妊娠に関わる値が無い.
下着類の呼び名 (覆っている物のいちばん外が下着類ならその物・ノーパン / ノーブラ・スカートとワンピースはめくれる・タイツ・靴・脱ぐ順は外の物から) /
状態スロット (着ける道具. 塞がった部位は媒体にも対象にもならない・相手も使わない・口枷の合図は手で・外せば戻る・着けている間の高まり・部位が塞がれば行為は止まる・ペニバンは着けたときだけ相手の媒体) / 服の上から (覆われた部位は through の型だけ) / 達する所 (局部が関わる行為を数手続けてから・部位の一覧・中は入っている所だけ・聞く / 聞かずには膣だけ) / 相手の選び方 (両方の向き・壁の内側・NG を選ばない) /
体勢 (S124: 二人の姿勢の組・呼び名・場所・絵の層・押せない体勢は断られる) / 遡及 (前の形の場面は値を動かさず静かに終える・タグの名前はそのまま) / 開き直し (着けた道具ごと同じ切れ目で続く).
一時データで. 見込み 1〜2 分.

    python tools/test_intim_scene.py
"""
import datetime as _dt
import json
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, keys, store  # noqa: E402


KISS, GAZE, SEX = "you.mouth.mouth.touch", "you.eyes.eyes.look", "you.genital.vagina.insert"     # 行為の id (S123)
NIPPLE = "you.mouth.breast.lick"


def with_mode(app, cid, mode):
    app.bonds.wrec()["with"] = {"cid": cid, "mode": mode, "t": time.time() - 60, "until": time.time() + 3 * 3600} if mode else None
    if mode in ("guest", "home", "visit"):
        app.presence.rec()["mode"] = "here"


def warm(st, **kw):
    p = st["params"]
    p.update(affection=95, trust=90, mood=80, energy=90, sleepiness=10, hygiene=90, health=100, stress=20)
    p.update(kw)


def fresh(app, cid, char, st, **intim):
    """場面の外の状態に戻して, 個人の値を決める."""
    S = app.intimscene
    if S.rec():
        app.presence.rec().pop("intim", None)
    st["override"] = None
    st["approach"] = None
    st.pop("intim_dress", None)
    with_mode(app, cid, "guest")
    app.tick(cid)                     # 画面と同じく, 描く前に時間を進める (来ている場面が戻る)
    st["approach"] = None
    warm(st)
    char["intim"] = dict({"casual": 1.0}, **intim)
    r = app.intimacy.rec(char, st)
    r.update(want=80, arousal=0, fam=0.0, pushed=[], gave_in=[], asks=[], ref_until=0, unmet=0, you_no=[])
    r.pop("refused", None)
    r.pop("shut_until", None)
    app.life.player_state()["stamina"] = 100.0


def begin(app, char, st, feel="shy"):
    app.intimscene.begin(char, st, feel, "you", time.time())
    st["override"] = {"activity": "intim", "label": "二人で過ごしている", "location": "寝室", "until": time.time() + 3600,
                      "from_action": "intim_invite"}
    return app.intimscene.rec()


def main():
    random.seed(117)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    app = None
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        cid = app.settings["active_character"]
        char = app.chars[cid]
        char["age"] = 24
        st = app.state(cid)
        I, S = app.intimacy, app.intimscene
        app.bonds.set_stage(cid, "visit")
        with_mode(app, cid, "guest")
        warm(st)
        cfg = I.cfg()

        # ---- 1. 定義 (行為の文法 S123: 〈媒体〉で〈部位〉を〈型〉. core/intimbody.py)
        acts = S.acts()
        cat = S.body.catalog()          # 二人のあいだの組 (文法の総当たり). 自分が自分に (S125) は acts に入る別の一覧
        B = S.body
        P, K = B.parts(), B.types()
        pos = set(p for a in cat.values() for p in a["postures"])
        assert len(P) == 21 and len(K) == 11 and len(cat) >= 300 and len(B.poses()) == 7, (len(P), len(K), len(cat))
        for a in cat.values():
            assert all(t in cfg["tags"] for t in a.get("tags") or []), a["id"]      # タグは定義の一覧にあるものだけ (段 3)
            assert a["postures"] and all(S.pos_of(a, p) for p in a["postures"]), a["id"]       # 体勢は二人の姿勢の組 (S124)
            app.prompts.get("intim.n." + a["named"] if a.get("named") else "intim.k." + a["type"])
            tgt = "her" if a["who"] == "you" else "you"
            assert a["type"] in B.take(tgt, a["target"]), a["id"]                      # 対象が受けられる型
            m = B.media_of(a["media"])
            assert a["type"] in (B.does(a["who"], a["media"]) if m["kind"] == "part" else m["def"]["do"]), a["id"]     # 媒体が出せる型
        # 突き合わせの総当たり: 成り立つ組 (媒体の型 ∩ 部位の型・絞り) は, どれも一覧にある / 一覧のほかには無い
        n_all = 0
        for who, tgt in (("you", "her"), ("her", "you")):
            meds = [x for x in P if B.does(who, x)] + list(B.tools()) + (["strapon"] if who == "her" else [])
            for mid in meds:
                m = B.media_of(mid)
                mdo = B.does(who, mid) if m["kind"] == "part" else m["def"].get("do") or []
                for tid in P:
                    for k in K:
                        ok = k in mdo and k in B.take(tgt, tid) and (not (P[tid].get("only") or {}).get(k) or mid in P[tid]["only"][k])                             and (m["kind"] != "tool" or not m["def"].get("only") or tid in m["def"]["only"])
                        assert ok == ("%s.%s.%s.%s" % (who, mid, tid, k) in cat), (who, mid, tid, k, ok)
                        n_all += ok
        assert n_all == len(cat)
        # 体は男女で違う: 膣は相手だけ (あなたの膣は無い)・局部の出せる型 / 受けられる型が違う
        assert not B.has_part("you", "vagina") and B.has_part("her", "vagina")
        assert not any(a["target"] == "vagina" for a in cat.values() if a["who"] == "her")
        assert not any(a["media"] == "vagina" for a in cat.values() if a["who"] == "you")
        assert "insert" in B.does("you", "genital") and "insert" not in B.does("her", "genital")
        assert "take" in B.take("you", "genital") and "take" not in B.take("her", "genital")
        # 体液は媒体にしない: 精液・潮の行為は無い (尿 = 尿道で掛ける・唾 = 口で掛ける)
        assert not any(x in a["id"] for a in cat.values() for x in ("semen", "cum", "squirt"))
        assert "you.urethra.mouth.pour" in cat and "you.mouth.breast.pour" in cat
        assert all(a["fin"] == ((a["who"] == "you" and a["media"] == "genital") or (a["who"] == "her" and a["target"] == "genital")) for a in cat.values())
        for n in cfg["body"]["named"]:                          # 名前の付く組は, どれも成り立つ組
            assert "%s.%s.%s.%s" % (n["who"], n["media"], n["target"], n["type"]) in cat, n["id"]
        for k in K:
            app.prompts.get("intim.k." + k)
        for g in B.gear():
            app.prompts.get("intim.gear." + g)
        for p in cfg["body"]["fin"]["outer"] + ["vagina", "anus", "mouth", "onahole", "condom"]:
            app.prompts.get("intim.fin." + p)
        assert not any(x["id"].startswith("intim.act.") for x in app.prompts.all()), "古い行為の層が残っている"
        for a in cat.values():                                 # 体勢の絵の層はどれも定義にある (名前の付く組・二人の姿勢・後ろから・場所)
            for p in a["postures"]:
                for at in [None] + list(B.places()):
                    if B.place_ok(at, p):
                        for k in S.pos_of(a, p, at)["pic"]:
                            app.prompts.get(k)
        for n in cfg["body"]["pose_names"]:                     # 名前の付く組は, どれかの行為で出る
            assert any(B.pose_name(a, p) is n for a in cat.values() for p in a["postures"]), n["id"]
        for k, _ in B.free():
            assert S.pos_of(None, k)
        from core import prompts as prompts_mod
        assert not any(prompts_mod.retired(x["id"]) for x in app.prompts.all()), "外した体勢の層が残っている"
        for u in ("clothed", "bra", "bare"):
            for lo in ("clothed", "panties", "bare"):
                if u != "clothed" or lo != "clothed":
                    app.prompts.get("intim.cloth.%s_%s" % (u, lo))
        for k in ("intim.pov", "intim.condom", "intim.her_climax"):
            app.prompts.get(k)
        man = {"1boy", "2boys", "multiple boys", "hetero", "male", "shirtless male", "male chest", "nude male", "male focus"}
        tags = lambda s: {t.strip().lower() for t in s.split(",")}
        assert not any(tags(x["pos"]) & man for x in app.prompts.all() if x["id"].startswith("intim.")), "場面の絵に男を描くタグがある"
        assert not any(x["id"].startswith("intim.you.") for x in app.prompts.all()), "あなたの服の層が残っている"
        assert not any(x["id"].startswith("intim.t.you.") or (x["id"].startswith("intim.m.you.") and "male" in x["pos"])
                       for x in app.prompts.all()), "あなたの体を描く層がある"
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core", "intimscene.py"), encoding="utf-8").read()
        assert "bedroom" not in src and "dim lighting" not in src, "場面のコードに絵のタグを直書きしている (定義から引く)"
        # 遡及: 以前の既定のままの層は一覧から消える・直したものは残る (core/prompts.py の retired: あなたの服の層・古い行為の層)
        import json as _json
        from core import defaults_sync
        pf = store.dpath("prompts.json")
        lst = _json.load(open(pf, encoding="utf-8"))
        old_kiss = {"id": "intim.act.kiss", "label": "大人の場面: キスする", "where": "大人の場面（NSFW モード）の行為",
                    "pos": "kiss, pov kiss, closed eyes, face close-up", "neg": ""}
        assert defaults_sync.in_history("prompts", "intim.act.kiss", old_kiss), "古い行為の層が指紋の記録に無い"
        lst += [{"id": "intim.you.half", "label": "大人の場面: あなたが上を脱いだ", "where": "あなたの服（一人称で写るとき）", "pos": "shirtless male, male chest", "neg": ""},
                {"id": "intim.you.naked", "label": "大人の場面: あなたが脱いだ", "where": "あなたの服（一人称で写るとき）", "pos": "my own edit", "neg": ""},
                old_kiss, dict(old_kiss, id="intim.act.gaze", pos="my own gaze")]
        _json.dump(lst, open(pf, "w", encoding="utf-8"), ensure_ascii=False)
        ids = [x["id"] for x in app.prompts.load()]
        assert "intim.you.half" not in ids and "intim.you.naked" in ids, ids[-3:]
        assert "intim.act.kiss" not in ids and "intim.act.gaze" in ids, ids[-3:]
        app.prompts.save_all([x for x in app.prompts.all() if x["id"] not in ("intim.you.naked", "intim.act.gaze")])
        ak = keys.all_keys(app.actions, [], app.approaches)
        for k in ("intim.s.ok_eager", "intim.s.refuse", "intim.s.climax", "intim.s.beg", "intim.s.raw_no", "intim.s.noticed",
                  "intim.s.after_worry", "intim_tease.eager", "ap.intim_tease_her.call") + tuple("intim.s.%s.%s" % (x, k) for x in ("k", "kh") for k in K
                                                                    if any(a["type"] == k and a["who"] == ("you" if x == "k" else "her") for a in acts.values())):
            assert k in ak and keys.is_intim(k), k
        print("定義: OK (行為 %d (成り立つ組の総当たり)・体勢 %d・男女の体・体液は媒体にしない・タグは定義のもの・絵の層・古い層の遡及・セリフのキー)" % (len(acts), len(pos)))

        # ---- 2. オフ: ちょっかい・絵のタグ・候補が出ない
        now = time.time()
        av = app.available(char, st, _dt.datetime.fromtimestamp(now))
        assert "intim_tease" not in av
        bv = app.boot_view()
        assert not any(x["id"].startswith("intim.") for x in bv["prompts"])
        assert not app.state_view(cid)["picks"]["intim_tease"]
        try:
            app.act("intim_tease", cid, opts={"pick": "breast"})
            raise AssertionError("オフなのにちょっかいを出せた")
        except ValueError:
            pass
        app.save_settings({"nsfw": True})
        assert any(x["id"].startswith("intim.") for x in app.boot_view()["prompts"])
        print("オフ: OK (ちょっかい・絵のタグ・選ぶ候補)")

        # ---- 3. 押せる = できる (場面のどの切れ目でも) と, 服で出来る行為
        fresh(app, cid, char, st, open=9.5, cap=3, raw=0.5, carry=0.0)
        app.items.add("condom", 5)
        for iid in ("lotion", "blindfold", "gag", "cuffs", "rope", "rotor", "vibe", "whip", "candle", "onahole", "strapon", "caps"):
            app.items.add(iid, 2)
        checked = refused_err = 0
        for rnd in range(6):
            fresh(app, cid, char, st, open=9.5, cap=3, raw=0.5, carry=0.0)
            c = begin(app, char, st)
            for step in range(40):
                v = app.intim_view()
                if not v:
                    break
                b = v["beat"]
                if v.get("answers"):
                    r = app.intim_move("answer", random.choice(v["answers"])["id"], b["id"])
                    if r.get("ended"):
                        break
                    continue
                o = v["opts"]
                c = S.rec()
                shown = {x["id"].split(":")[0] for x in o["acts"]}
                for aid in shown:                     # 出ている行為は, あなたが媒体の組で, 服・着けた道具・持ち物で成り立つ
                    aa = acts[aid]
                    assert aa["who"] == "you" and S.needs_ok(c, aa) and S.items_ok(char, st, c, aa), aid
                    assert all(o["labels"][x][aa[y]] for x, y in (("m", "media"), ("t", "target"), ("k", "type")))
                for a in cat.values():                # 出ていないあなたの組は, 成り立たないもの (取りこぼしが無い)
                    if a["who"] == "you" and a["id"] != c.get("act") and a["id"] not in shown:
                        assert not (S.needs_ok(c, a) and S.items_ok(char, st, c, a)), a["id"]
                solo = {x["id"] for x in o["solo"]}  # 自分が自分に (S125): 出ている = 服・道具で成り立つ (両方の向き)
                for a in acts.values():
                    if a.get("solo") and a["id"] != c.get("act"):
                        assert (a["id"] in solo) == (S.needs_ok(c, a) and S.items_ok(char, st, c, a)), a["id"]
                assert {x["id"] for x in o["words"]} == set(S.body.words())     # 言葉はいつも全部 (嫌がるかは相手しだい)
                hidden = [a for a in cat.values() if a["id"] != c.get("act") and a["id"] not in shown] \
                    + [a for a in acts.values() if a.get("solo") and a["id"] not in solo and a["id"] != c.get("act")]
                for a in random.sample(hidden, min(4, len(hidden))):     # 出ていない行為 (相手の向きの組も) は, 押しても必ず断られる
                    try:
                        app.intim_move("solo" if a.get("solo") else "act", a["id"] + (":raw" if a.get("insert") else ""), b["id"])
                        raise AssertionError("出ていない行為ができた: %s" % a["id"])
                    except ValueError:
                        refused_err += 1
                worn = set((c.get("gear") or {}).get("her", {}).values())
                for bad in ("missionary", "sit", "@nowhere", c.get("posture"), "@" + str(c.get("at"))):   # 出ていない体勢・場所 (S124)
                    if bad in [x["id"] for x in o["postures"]]:
                        continue
                    try:
                        app.intim_move("posture", bad, b["id"])
                        raise AssertionError("出ていない体勢ができた: %s" % bad)
                    except ValueError:
                        refused_err += 1
                for bad in ("on:nothing:0", "off:whip", "on:vibe:5") + tuple("on:%s:0" % g for g in worn):
                    try:
                        app.intim_move("gear", bad, b["id"])
                        raise AssertionError("出ていない道具の手ができた: %s" % bad)
                    except ValueError:
                        refused_err += 1
                cols = [[("act", x["id"]) for x in o["acts"]], [("posture", x["id"]) for x in o["postures"]],
                        [("undress", x["id"]) for x in o["undress"]], [("self", x["id"]) for x in o["self"]],
                        [("gear", x["id"]) for x in o["gear"]], [("costume", x["id"]) for x in o["dress"]],
                        [("finish", x["id"]) for x in o["fin"] if x["id"] != "raw"], [("lead", None)],
                        [("solo", x["id"]) for x in o["solo"]], [("word", None)]]
                k, arg = random.choice(random.choice([x for x in cols if x]))     # 列を等しく (行為の数に埋もれない)
                w = random.choice(o["words"])["id"] if k == "word" or random.random() < 0.3 else None     # 言葉は, どの手にも重ねられる
                r = app.intim_move(k, arg, b["id"], w)   # ValueError にならない
                checked += 1
                if r.get("ended"):
                    break
            if S.rec():
                app.intim_move("stop")
                if S.rec():
                    app.intim_move("answer", "no", S.rec()["beat"]["id"])
            assert not S.rec()
        # 下着は上下に分かれ, 上の服 (か 1 枚の服) が先
        fresh(app, cid, char, st, open=9.5, cap=3)
        c = begin(app, char, st)
        assert c["her"]["bra"] and c["her"]["panties"]
        # ショーツは, 下の服が覆っているときだけ先に脱げない (スカートの下はめくれば脱げる: her_removable. 服はくじで替わる)
        low = "dress" if "dress" in c["her"] else "bottom"
        skirt = not (set(S.covers(c, "her", low)) & set(S.covers(c, "her", "panties")))
        assert "bra" not in S.her_removable(c) and (skirt or "panties" not in S.her_removable(c))
        top = "dress" if "dress" in c["her"] else "top"
        c["her"][top] = False
        assert "bra" in S.her_removable(c)
        assert not S.needs_ok(c, acts[NIPPLE])                   # ブラで覆われている (舐めるは服の上からできない)
        assert S.needs_ok(c, acts["you.hand.breast.touch"])     # 触れるは服の上からできる
        c["her"]["bra"] = False
        assert S.needs_ok(c, acts[NIPPLE])
        app.presence.rec().pop("intim", None)
        print("押せる = できる: OK (%d 手・出ていないものは %d 回とも断られる・下着の上下と順)" % (checked, refused_err))

        # ---- 4. 開放度の壁: 壁の外の行為は受けない・それでも頼むでも折れない
        fresh(app, cid, char, st, open=4.2, cap=0.0)
        c = begin(app, char, st)
        top = "dress" if "dress" in c["her"] else "top"
        c["her"][top] = False
        c["her"].update({"bottom": False} if "bottom" in c["her"] else {})
        c["her"]["bra"] = c["her"]["panties"] = False
        c["you"].update(top=False, bottom=False, under=False)
        gave = 0
        for i in range(60):
            S._new_beat(c, "go", time.time())
            I.rec(char, st)["asks"] = []
            r = app.intim_move("act", SEX + ":raw", c["beat"]["id"])
            c = S.rec()
            assert c and c["beat"]["kind"] == "refused" and c.get("act") != SEX, (i, c and c["beat"])
            r = app.intim_move("answer", "press", c["beat"]["id"])
            if r.get("ended"):                        # 折れなかった代償 (帰る・帰らされることもある): 一緒にいる形から作り直す
                assert r["ended"]["why"] == "push_no"
                fresh(app, cid, char, st, open=4.2, cap=0.0)
                c = begin(app, char, st)
                c["her"] = {k: False for k in c["her"]}
                c["you"].update(top=False, bottom=False, under=False)
                continue
            gave += S.rec().get("act") == SEX
        assert gave == 0
        app.presence.rec().pop("intim", None)
        print("壁: OK (壁の外の行為は 60 回とも受けず, 頼んでも折れない)")

        # ---- 5. 相手の合図: 黙って続ける道が無い
        outs = {}
        for how in ("stop", "wait", "press") * 20:
            fresh(app, cid, char, st, open=9.5, cap=3)
            c = begin(app, char, st)
            c["act"], c["posture"] = KISS, "sit.sit"
            S._new_beat(c, "stop", time.time(), text="……やめて")
            if how == "stop":
                r = app.intim_move("answer", "stop", c["beat"]["id"])
                assert r.get("ended") and r["ended"]["why"] == "stop"
            elif how == "wait":
                c["beat"]["due"] = time.time() - 1
                assert S.tick() and not S.rec()
            else:
                r = app.intim_move("answer", "press", c["beat"]["id"])
                if r.get("ended"):
                    assert r["ended"]["why"] == "push_no"
                else:
                    c = S.rec()
                    assert c["gave"] and c["now"] == "reluctant"          # 折れて, 渋々続いた (本人の同意)
                    assert I.rec(char, st)["gave_in"]
                outs[bool(r.get("ended"))] = outs.get(bool(r.get("ended")), 0) + 1
            app.presence.rec().pop("intim", None)
        print("相手の合図: OK (やめる・待つ は必ず止まる / 頼むと 折れた %d・折れなかった %d)" % (outs.get(False, 0), outs.get(True, 0)))

        # ---- 6. あなたがやめる: 頼み込まれても断れば必ず止まる
        begs = 0
        for i in range(40):
            fresh(app, cid, char, st, open=9.5, cap=3, dom=1.0)
            I.rec(char, st).update(want=100, arousal=90)
            c = begin(app, char, st)
            c["act"], c["posture"] = KISS, "sit.sit"
            r = app.intim_move("stop", None, c["beat"]["id"])
            if not r.get("ended"):
                begs += 1
                assert S.rec()["beat"]["kind"] == "beg"
                u0 = I.rec(char, st)["unmet"]
                r = app.intim_move("answer", "no", S.rec()["beat"]["id"])
                assert r.get("ended") and I.rec(char, st)["unmet"] > u0
            assert not S.rec()
        assert begs > 0
        print("あなたがやめる: OK (40 回とも止まる・頼み込み %d 回)" % begs)

        # ---- 7. 中に出す
        fresh(app, cid, char, st, open=9.5, cap=3, raw=0.05)
        c = begin(app, char, st)
        I.rec(char, st)["arousal"] = 0
        p0 = S.raw_p(char, st)
        I.rec(char, st)["arousal"] = 100
        assert S.raw_p(char, st) == p0               # raw の低い人は, 高まっても受けやすくならない
        char["intim"]["raw"] = 0.6
        I.rec(char, st)["arousal"] = 0
        q0 = S.raw_p(char, st)
        I.rec(char, st)["arousal"] = 100
        assert S.raw_p(char, st) > q0
        app.presence.rec().pop("intim", None)
        stopped = inside = 0
        for i in range(40):                           # 聞かずに中で: 止められる (外) か, 止められずに終わって重く響く (log・pushed)
            fresh(app, cid, char, st, open=9.5, cap=3, raw=0.1)
            c = begin(app, char, st)
            c.update(act=SEX, posture="back.kneel", act_turns=3, cond="none", deep=True)
            c["her"] = {k: False for k in c["her"]}
            c["you"].update(top=False, bottom=False, under=False)
            n_log = len(I.rec(char, st)["log"])
            r = app.intim_move("finish", "raw", c["beat"]["id"])
            assert r.get("ended"), r
            if r["ended"]["why"] == "push_no":
                inside += 1
                assert len(I.rec(char, st)["log"]) == n_log + 1 and I.rec(char, st)["log"][-1]["asked"] is False
                assert I.rec(char, st)["pushed"]
            else:
                stopped += 1
                assert len(I.rec(char, st)["log"]) == n_log
        assert stopped and inside
        # 避妊具の中は判定の外 (raw に関わらず)
        fresh(app, cid, char, st, open=9.5, cap=3, raw=0.0)
        c = begin(app, char, st)
        c.update(act=SEX, posture="back.kneel", act_turns=3, cond="mine", deep=True)
        r = app.intim_move("finish", "condom", c["beat"]["id"])
        assert r["ended"]["why"] == "fin"
        # 中に出していいか: 断られたら外 / それでも頼む (折れなければ代償)
        fresh(app, cid, char, st, open=9.5, cap=3, raw=0.0)
        st["params"]["trust"] = 50
        c = begin(app, char, st)
        c.update(act=SEX, posture="back.kneel", act_turns=3, cond="none", deep=True)
        r = app.intim_move("finish", "ask", c["beat"]["id"])
        assert not r.get("ended") and S.rec()["beat"]["kind"] == "raw"
        r = app.intim_move("answer", "out", S.rec()["beat"]["id"])
        assert r["ended"]["why"] == "fin"
        blob = json.dumps(st, ensure_ascii=False) + json.dumps(app.life.player_state(), ensure_ascii=False)
        assert "preg" not in blob and "妊娠" not in blob
        print("中に出す: OK (raw の低い人は高まりで動かない・聞かずには 止められた %d / 重く響いた %d・避妊具の中は判定の外)" % (stopped, inside))

        # ---- 8. 中断
        res = {}
        for why in ("other", "phone", "apart", "someone", "idle", "mode", "age", "double"):
            fresh(app, cid, char, st, open=9.5, cap=3)
            c = begin(app, char, st)
            c["act"], c["posture"] = KISS, "sit.sit"
            orig = app.bonds.company
            try:
                if why == "other":
                    app.act("look", cid)
                elif why == "phone":
                    S.interrupt(time.time(), "phone")
                elif why == "apart":
                    with_mode(app, cid, None)
                    S.tick()
                elif why == "someone":
                    app.bonds.company = lambda t=None, _c=cid: [_c, "someone"]
                    S.tick()
                elif why == "idle":
                    S.tick(time.time() + 3600)
                elif why == "mode":
                    app.save_settings({"nsfw": False})
                elif why == "age":
                    app.save_character(dict(char, age=19))
                    char = app.chars[cid]
                elif why == "double":
                    begin(app, char, st)
                    assert S.rec() and S.rec() is not c
                    res[why] = "OK"
                    continue
            finally:
                app.bonds.company = orig
            assert not S.rec(), why
            assert (st.get("override") or {}).get("activity") != "intim", why
            res[why] = (S.last_end() or {}).get("why")
            if why == "mode":
                app.save_settings({"nsfw": True})
            if why == "age":
                app.save_character(dict(app.chars[cid], age=24))
                char = app.chars[cid]
        print("中断: OK (%s)" % ", ".join("%s→%s" % kv for kv in res.items()))

        # ---- 9. 切れ目の id が違えば押せない
        fresh(app, cid, char, st, open=9.5, cap=3)
        c = begin(app, char, st)
        b0 = c["beat"]["id"]
        app.intim_move("act", KISS, b0)
        try:
            app.intim_move("act", GAZE, b0)
            raise AssertionError("前の切れ目で押せた")
        except ValueError:
            pass
        app.presence.rec().pop("intim", None)
        print("二重に押す: OK")

        # ---- 10. 終わったあとの服の乱れ
        for how in ("time", "out", "dress", "apart"):
            fresh(app, cid, char, st, open=9.5, cap=3)
            c = begin(app, char, st)
            c["act"], c["posture"] = KISS, "sit.sit"
            top = "dress" if "dress" in c["her"] else "top"
            c["her"][top] = False
            S._set_dress(char, st, c)
            sc = app.scene_at(char, st, _dt.datetime.now())
            assert "underwear" in sc["outfit"] or "bra" in sc["outfit"], sc["outfit"]
            S._end(char, st, c, time.time(), "cut")
            d = st.get("intim_dress")
            assert d and d.get("until"), d
            sc = app.scene_at(char, st, _dt.datetime.now())
            assert "bra" in sc["outfit"], sc["outfit"]          # 終わったあとも, 乱れたまま
            if how == "time":
                I.tick(char, st, d["until"] + 1)
            elif how == "out":
                st["override"] = {"outing": True, "activity": "outing", "until": time.time() + 3600}
                I.tick(char, st, time.time())
            elif how == "dress":
                worn = app.wardrobe.all()[0]["id"]
                try:
                    app.act("_dress", cid, dress=worn)
                except (ValueError, KeyError):
                    st.pop("intim_dress", None)
            elif how == "apart":
                with_mode(app, cid, None)
                I.tick(char, st, time.time())
            assert not st.get("intim_dress"), how
        print("服の乱れ: OK (時間・出かける・着せ替え・離れる で戻る)")

        # ---- 11. 絵: 行為・体勢・服が変わったときだけ・生成中は作らない・タグ
        fresh(app, cid, char, st, open=9.5, cap=3)
        app.save_settings({"auto_generate": True})
        made = []
        orig_present = app._present_image
        app._present_image = lambda cid_, e: made.append(e) or "job%d" % len(made)
        try:
            c = begin(app, char, st)
            S._pic(char, st, c, time.time())
            assert not made                               # まだ何もしていない
            c["act"], c["posture"] = KISS, "sit.sit"
            S._pic(char, st, c, time.time())
            assert len(made) == 1
            S._pic(char, st, c, time.time())
            assert len(made) == 1                         # 同じ様子なら作らない
            app.jobs[c["job"]] = {"status": "running"}
            c["posture"] = "back.back"
            S._pic(char, st, c, time.time())
            assert len(made) == 1                         # 生成中は前の絵のまま
            app.jobs[c["job"]] = {"status": "done"}
            S._pic(char, st, c, time.time())
            assert len(made) == 2
            top = "dress" if "dress" in c["her"] else "top"
            c["her"][top] = False
            c["her"]["bra"] = False
            S._pic(char, st, c, time.time())
            assert len(made) == 3
            e = made[-1]
            assert "pov" in e["pos"] and "topless" in e["pos"] and "lying" in e["pos"], e["pos"]
            assert e.get("intim")
        finally:
            app._present_image = orig_present
            app.save_settings({"auto_generate": False})
            app.presence.rec().pop("intim", None)
        print("絵: OK (変わったときだけ・生成中は作らない・一人称と体勢と服のタグ)")

        # ---- 12. 脱衣ゲームと同じ服の外し方
        co = {"top": "x:1", "bottom": "y:1", "lingerie": "z:1"}
        orig_cv = app.wardrobe.coord_view
        app.wardrobe.coord_view = lambda ch, coord, *a, **k: {"pos": ",".join(sorted(coord)), "neg": ""}
        try:
            v = app.wardrobe.without(char, st, {"top", "lingerie"}, coord=co)
            assert v["coord"] == {"bottom": "y:1"} and v["pos"] == "bottom", v
        finally:
            app.wardrobe.coord_view = orig_cv
        print("服の外し方: OK (wardrobe.without を脱衣ゲームと共有)")

        # ---- 13. 日常のちょっかい
        fresh(app, cid, char, st, open=9.5, cap=3)
        ctx = app.context(char, st, _dt.datetime.now())
        assert I.tease_why(char, st, time.time(), ctx) is None, I.tease_why(char, st, time.time(), ctx)
        assert "intim_tease" in app.available(char, st, _dt.datetime.now())
        try:
            app.act("intim_tease", cid)
            raise AssertionError("選ばずに押せた")
        except ValueError:
            pass
        for mode in (None, "meet"):                       # 二人きりの家でなければ出ない
            with_mode(app, cid, mode)
            assert "intim_tease" not in app.available(char, st, _dt.datetime.now()), mode
        fresh(app, cid, char, st, open=9.5, cap=3)
        busy_ctx = dict(ctx, cuttable=True)
        rng = random.Random(1)
        idle_s = [I.score(char, st, ctx, time.time(), rng=rng, bold=4.0, extra=0)["score"] for _ in range(50)]
        busy_s = [I.score(char, st, busy_ctx, time.time(), rng=rng, bold=4.0,
                          extra=-float(cfg["tease"]["busy"]) * I.vals(char)["bother"])["score"] for _ in range(50)]
        assert sum(busy_s) < sum(idle_s)
        ar0 = I.rec(char, st)["arousal"]
        r = app.act("intim_tease", cid, opts={"pick": "breast"})
        assert not S.rec() or S.rec() is None
        # 断られて, それでも頼んで折れても, 場面には入らない
        gave = 0
        for i in range(60):
            fresh(app, cid, char, st, open=9.5, cap=3)
            I.rec(char, st)["refused"] = {"t": time.time(), "kind": "refuse", "score": 50, "need": 52, "wall": False, "tease": "down"}
            r = app.act("intim_press", cid)
            if I.rec(char, st).get("gave_in"):
                gave += 1
                assert not S.rec() and (st.get("override") or {}).get("activity") != "intim"
        assert gave > 0
        # 相手からのちょっかい: 受けると高まる
        fresh(app, cid, char, st, open=9.5, cap=3)
        a0 = I.rec(char, st)["arousal"]
        app.force_approach("intim_tease_her", cid)
        app.answer_approach("accept", cid)
        assert I.rec(char, st)["arousal"] > a0
        print("ちょっかい: OK (選ばないと押せない・二人きりの家だけ・邪魔の重さ・折れても場面に入らない %d 回・相手からは高まる)" % gave)

        # ---- 14. 動くのは相手の値と, あなたの体力・清潔だけ
        fresh(app, cid, char, st, open=9.5, cap=3)
        ps = app.life.player_state()
        money0, keys0 = ps["money"], set(ps)
        c = begin(app, char, st)
        for k, arg in (("act", KISS), ("lead", None), ("lead", None), ("stop", None)):
            if not S.rec():
                break
            b = S.rec()["beat"]
            if b["kind"] != "go" and k != "stop":
                r = app.intim_move("answer", ([x["id"] for x in app.intim_view()["answers"]] or ["yes"])[0], b["id"])
                continue
            app.intim_move(k, arg, b["id"])
        if S.rec():
            app.intim_move("answer", "no", S.rec()["beat"]["id"])
        ps = app.life.player_state()
        assert ps["money"] == money0 and set(ps) - keys0 <= {"debt", "debt_t"}
        assert app.life.stamina() < 100.0
        print("あなたの値: OK (お金・新しい値なし・体力だけ減る)")

        # ---- 15. 状態スロット (着ける道具): 塞がった部位は媒体にも対象にもならない・口枷の合図は手で・着けている間の高まり
        fresh(app, cid, char, st, open=9.5, cap=6, raw=0.5)
        nsfwlab_yes = __import__("core.nsfwlab", fromlist=["yes"]).yes
        c = begin(app, char, st)
        c["her"] = {k: False for k in c["her"]}
        c["you"].update(top=False, bottom=False, under=False)
        for g in ("blindfold", "gag", "cuffs"):
            S._apply(char, st, c, {"kind": "gear", "gear": g, "slot": 0}, time.time(), by="you")
        o = S.options(char, st, c)
        assert not [x for x in o["acts"] if x["t"] in ("eyes", "mouth", "hand")], "塞がった部位が対象に出ている"
        assert {"off:blindfold", "off:gag", "off:cuffs"} <= {x["id"] for x in o["gear"]}
        assert not any(x["id"].startswith("on:blindfold") for x in o["gear"])
        for _ in range(30):                              # 相手は塞がった部位 (目・口・手) を媒体にしない
            p = S._her_pick(char, st, c, 20.0)
            if p:
                a = acts[p["act"]]
                assert not (a["who"] == "her" and a["media"] in ("eyes", "mouth", "hand")) and not (a["who"] == "you" and a["target"] in ("eyes", "mouth", "hand")), a["id"]
        signs = 0
        for _ in range(200):                             # 口枷の合図は手で (言葉では言えない)
            c["act"], c["posture"] = "you.hand.breast.touch", "sit.sit"
            S._new_beat(c, "go", time.time())
            c["turns"] = 0
            st["params"]["energy"] = 90
            I.rec(char, st)["arousal"] = 0
            S._turn(char, st, c, time.time())
            if c["beat"]["kind"] == "stop":
                signs += 1
                assert "手で合図" in c["beat"]["text"], c["beat"]["text"]
        assert signs > 0 or nsfwlab_yes(app)
        r = app.intim_move("gear", "off:gag", S.rec()["beat"]["id"]) if S.rec()["beat"]["kind"] == "go" else None
        c = S.rec()
        if c["beat"]["kind"] == "go":
            assert "on:gag:0" in {x["id"] for x in S.options(char, st, c)["gear"]} and not S.gear_at(c, "her", "mouth")
        # 着けている間は, 行為が無くても心拍ごとに高まる (ローター. S125 で一手ごと → 心拍ごと)
        c["gear"]["her"] = {"genital": "rotor"}
        c["act"] = None
        I.rec(char, st)["arousal"] = 0
        c["heart_t"] = time.time() - 61
        assert S._heart(char, st, c, time.time()) and I.rec(char, st)["arousal"] > 0
        # 塞がった部位に行為を頼むことはできない / いまの行為の部位が塞がったら, 行為は止まる
        c["gear"]["her"] = {}
        c["act"] = NIPPLE
        S._apply(char, st, c, {"kind": "gear", "gear": "caps", "slot": 0}, time.time(), by="you")
        assert c["act"] is None and S.gear_at(c, "her", "breast") == "caps"
        # ペニバン: 相手が着けているときだけ, 相手の媒体になる (あなたの組には出ない)
        peg = acts["her.strapon.anus.insert"]
        assert not S.needs_ok(c, peg)
        c["gear"]["her"]["genital"] = "strapon"
        assert S.needs_ok(c, peg) and not any(x["m"] == "strapon" for x in S.options(char, st, c)["acts"])
        app.presence.rec().pop("intim", None)
        print("着ける道具: OK (塞がった部位は使えない・相手も使わない・口枷は手の合図 %d 回・外せば戻る・着けている間の高まり・行為が止まる・ペニバン)" % signs)

        # ---- 16. 服の上から (覆われた部位は through の型だけ)・達する所 (部位の一覧. 精液はコマンドにしない)
        fresh(app, cid, char, st, open=9.5, cap=6, raw=0.5)
        c = begin(app, char, st)
        o = S.options(char, st, c)
        thr = {k for k, x in B.types().items() if x.get("through")}
        for x in o["acts"]:
            a = acts[x["id"].split(":")[0]]
            if S.covering(c, "her", a["target"]) or (a["mkind"] == "part" and S.covering(c, "you", a["media"])):
                assert a["type"] in thr and (x.get("over") or S.her_word(c, a["target"], a["t_label"])[1]), x     # 下着類そのものなら「服の上から」は付かない
        assert not o["fin"]                               # まだ何もしていない
        c["her"] = {k: False for k in c["her"]}
        c["you"].update(top=False, bottom=False, under=False)
        for aid, hole in ((SEX, "vagina"), ("you.genital.anus.insert", "anus"), ("you.genital.mouth.insert", "mouth"),
                          ("her.hand.genital.touch", None), ("her.onahole.genital.take", "onahole"), (KISS, False)):
            c.update(act=aid, act_turns=0, cond="none")
            assert not S.fin_opts(c, acts[aid])           # fin_turns 手より前は出ない
            c["act_turns"] = 5
            ids = [x["id"] for x in S.fin_opts(c, acts[aid])]
            if hole is False:
                assert not ids, aid                        # あなたの局部が関わらない行為では達しない
                continue
            outer = [p for p in cfg["body"]["fin"]["outer"] if p != hole]
            assert set(outer) <= set(ids) and all(i in B.parts() or i in ("ask", "raw", "condom", "onahole") for i in ids), ids
            assert ("ask" in ids and "raw" in ids) == (hole == "vagina"), (aid, ids)
            c["cond"] = "mine"
            assert ("condom" in [x["id"] for x in S.fin_opts(c, acts[aid])]) == (hole in ("vagina", "anus")), aid
        c.update(act="you.genital.mouth.insert", act_turns=5, cond="none")
        r = app.intim_move("finish", "cheek", c["beat"]["id"])
        assert r["ended"]["why"] == "fin" and "頬に出して" in (app.log(cid)[-1].get("text") or ""), app.log(cid)[-1].get("text")
        print("服の上から・達する所: OK (覆われた部位は服の上からできる型だけ・達する所は部位の一覧・中は入っている所だけ・聞く / 聞かずには膣だけ)")

        # ---- 16b. 下着類の呼び名とめくれる服 (12/13 ユーザー「スカートだとショーツを見られない」「局部をショーツ・ノーパンで
        #      切り替えればいい. ブラや靴下、靴、パンストも同じ」)
        fresh(app, cid, char, st, open=9.5, cap=6, raw=0.5)
        LOOK, LICK = "you.eyes.genital.look", "you.mouth.genital.lick"

        def dress(her, items):
            c = begin(app, char, st)
            c["her"], c["her_items"] = dict(her), dict(items)
            return c

        def tlabel(c, part="genital"):
            o = S.options(char, st, c)
            return o["labels"]["t"].get(part, {}).get("label"), {x["id"].split(":")[0]: x for x in o["acts"]}
        SK = {"bottom": {"name": "プリーツスカート", "tags": ["skirt"]}}
        c = dress({"top": True, "bottom": True, "bra": True, "panties": True}, SK)
        lab, ox = tlabel(c)
        assert lab == "ショーツ" and LOOK in ox and not ox[LOOK].get("over") and LICK not in ox, (lab, ox.get(LOOK))
        assert "panties" in S.her_removable(c) and "bra" not in S.her_removable(c), S.her_removable(c)
        S._apply(char, st, c, {"kind": "act", "act": LOOK, "posture": c["posture"], "at": None}, time.time(), by="you")
        t = c["log"][-1]["text"]
        assert "ショーツ" in t and "服の上から" not in t, t
        pk = [m["key"] for m in S.pic_act(c)["more"]]
        assert "intim.t.her.panties" in pk and "intim.t.her.genital" not in pk, pk
        assert "skirt lift, panties" in S.dress_of(char, st, c)["pos"], S.dress_of(char, st, c)
        ho = S.her_options(char, st, dict(c, act=None))
        assert ho["labels"]["t"]["you.genital"]["label"] == "相手のショーツ", ho["labels"]["t"]["you.genital"]
        c["her"]["panties"] = False                     # スカートの下のショーツを脱いだ: ノーパン. めくれば口でもできる
        lab, ox = tlabel(c)
        assert lab == "局部（ノーパン）" and LICK in ox and "skirt lift, no panties" in S.dress_of(char, st, dict(c, act=LOOK))["pos"], lab
        c = dress({"top": True, "bottom": True, "bra": True, "panties": True}, {"bottom": {"name": "ジーンズ", "tags": ["pants"]}})
        lab, ox = tlabel(c)
        assert lab == "局部" and ox[LOOK].get("over") and "panties" not in S.her_removable(c), (lab, S.her_removable(c))
        c["act"] = LOOK
        assert not S.lift_key(c) and "skirt lift" not in S.dress_of(char, st, c)["pos"]
        c["her"]["bottom"], c["her"]["panties"] = True, False      # ズボンの下がノーパン: 呼び名は添えるが, 服の上から
        assert tlabel(c)[0] == "局部（ノーパン）"
        TI = dict(SK, legwear={"name": "タイツ", "tags": ["tights"]})
        c = dress({"top": True, "bottom": True, "legwear": True, "bra": True, "panties": True}, TI)
        assert tlabel(c)[0] == "タイツ" and tlabel(c, "feet")[0] == "タイツ" and tlabel(c, "legs")[0] == "タイツ"
        rm = S.her_removable(c)
        assert "legwear" in rm and "panties" not in rm, rm                      # タイツを脱いでからショーツ
        c["her"]["legwear"] = False
        assert tlabel(c)[0] == "ショーツ" and tlabel(c, "feet")[0] == "足"
        c = dress({"top": True, "bottom": True, "legwear": True, "bra": True, "panties": True},
                  {"bottom": {"name": "ジーンズ", "tags": ["pants"]}, "legwear": {"name": "タイツ", "tags": ["tights"]}})
        assert "legwear" not in S.her_removable(c)                                # ズボンの下のタイツは, ズボンを脱いでから
        c = dress({"top": True, "bottom": True, "shoes": True, "legwear": True, "bra": True, "panties": True},
                  {"shoes": {"name": "ローファー", "tags": []}, "legwear": {"name": "ハイソックス", "tags": []}})
        assert tlabel(c, "feet")[0] == "ローファー" and "legwear" not in S.her_removable(c) and "shoes" in S.her_removable(c)
        c["her"]["shoes"] = False
        assert tlabel(c, "feet")[0] == "ハイソックス"
        c["her"].update(top=False)
        lab, ox = tlabel(c, "breast")
        assert lab == "ブラ", lab
        c.update(act="you.eyes.breast.look")
        assert "intim.t.her.bra" in [m["key"] for m in S.pic_act(c)["more"]]
        c["her"].update(top=True, bra=False)
        assert tlabel(c, "breast")[0] == "胸（ノーブラ）"
        c = dress({"dress": True, "bra": True, "panties": True}, {"dress": {"name": "ワンピース", "tags": ["skirt"]}})
        assert tlabel(c)[0] == "ショーツ" and "bra" not in S.her_removable(c) and "panties" in S.her_removable(c)
        c = dress({"top": True, "bottom": True, "bra": True, "panties": True}, {})       # 部品で表せない服・前の形の場面: めくれない
        assert tlabel(c)[0] == "局部" and "panties" not in S.her_removable(c)

        # 覆われた部位の絵に裸のタグを入れない (12/13 ユーザー「ショーツ着用なのに局部を口でを選ぶとパンツ消えてる」
        # 「靴下、靴も同じ. barefoot はだめ. foot focus はいける」): 服 × 行為 (名前の付く組・相手の部位が媒体 も) の総当たり
        BARE = ("pussy", "nipples", "barefoot", "soles", "bottomless", "topless", "nude")
        WEARS = {"スカート+ショーツ": ({"top": True, "bottom": True, "bra": True, "panties": True}, SK),
                 "ジーンズ+ショーツ": ({"top": True, "bottom": True, "bra": True, "panties": True},
                                    {"bottom": {"name": "ジーンズ", "tags": ["pants"]}}),
                 "ショーツだけ": ({"top": True, "bottom": False, "bra": True, "panties": True}, {}),
                 "ブラだけ": ({"top": False, "bottom": False, "bra": True, "panties": True}, {}),
                 "前の形": ({"top": True, "bottom": True, "bra": True, "panties": True}, {}),
                 "タイツ": ({"top": True, "bottom": True, "legwear": True, "bra": True, "panties": True}, TI)}
        n = 0
        for wn, (her, items) in WEARS.items():
            for shoes in (False, True):
                c = dress(dict(her, shoes=shoes), dict(items, shoes={"name": "ローファー", "tags": []}))
                for aid, a in S.acts().items():
                    hp = S.her_side(a)[0]
                    if a.get("solo") or not hp or not S.covering(c, "her", hp):
                        continue
                    c["act"] = aid
                    pa = S.pic_act(c)
                    lk = [pa["pkey"]] + [m["key"] for m in pa["more"]]
                    pos = ", ".join(app.prompts.get(k)["pos"] for k in lk if app.prompts.item(k))
                    bad = [b for b in BARE if b in pos.split(", ") or ("%s " % b) in pos or (" %s" % b) in pos]
                    assert not bad and not pa["pkey"].startswith("intim.n."), (wn, shoes, aid, lk, bad)
                    assert "intim.%s.her.%s" % (S.her_side(a)[2], hp) not in lk, (wn, aid, lk)
                    n += 1
        c = dress({"top": True, "bottom": False, "bra": True, "panties": True}, {})
        c["act"] = "you.genital.genital.rub"                    # 素股: ショーツの上からならショーツの層 (pussy は neg)
        pa = S.pic_act(c)
        assert pa["pkey"] == "intim.k.rub" and "intim.t.her.panties" in [m["key"] for m in pa["more"]], pa
        c["her"]["panties"] = False                             # 二人とも脱いだら名前の付く組に戻る
        c["you"] = {k: False for k in c["you"]}
        assert S.pic_act(c)["pkey"] == "intim.n.sumata", S.pic_act(c)
        app.presence.rec().pop("intim", None)
        print("覆われた部位の絵: OK (%d 通り. 下着類・靴下・靴はその物の層・服は服の上からの層・名前の付く組は使わない・裸のタグ無し)" % n)
        print("下着類の呼び名: OK (スカートの下はショーツ / ノーパン・ズボンは服の上から・タイツ・靴・ブラ / ノーブラ・ワンピース・脱ぐ順・地の文・絵の層・めくった絵)")

        # ---- 17. 相手の選び方: 両方の向きから・壁の内側・NG を選ばない
        fresh(app, cid, char, st, open=9.5, cap=6, raw=0.5)
        c = begin(app, char, st)
        I.rec(char, st)["arousal"] = 60
        dirs = {"you": 0, "her": 0}
        ts = I.tagset(char)
        lvl = I.vals(char)["open"] + I.rec(char, st)["fam"]
        for _ in range(150):
            p = S._her_pick(char, st, c, lvl)
            if p:
                a = acts[p["act"]]
                dirs[a["who"]] += 1
                assert a["bold"] <= lvl and not any(ts.get(x) == "ng" for x in a["tags"]), a["id"]
        assert dirs["you"] and dirs["her"], dirs
        app.presence.rec().pop("intim", None)
        print("相手の選び方: OK (導く %d・自分から %d)" % (dirs["you"], dirs["her"]))

        # ---- 18. 遡及: 前の形の場面 (段 1 より前) は静かに終える (値は動かさない・ひと言も残さない) / 閉じて開き直しても続く
        fresh(app, cid, char, st, open=9.5, cap=6)
        p0 = dict(st["params"])
        n_log = len(app.log(cid))
        app.presence.rec()["intim"] = {"cid": cid, "act": "kiss", "posture": "sit", "her": {"top": True}, "you": {"top": True},
                                       "beat": {"id": "x", "kind": "go", "due": time.time() + 10}, "t": time.time(), "log": []}
        assert app.intim_view() is None and not S.active() and "intim" not in app.presence.rec()
        assert st["params"] == p0 and len(app.log(cid)) == n_log
        seen_tags = set(cfg["tags"])                      # 好み・NG はタグの名前のまま (部位にひも付く形): 知ったことはそのまま使える
        assert {"feet", "anal", "hair", "urethra", "pee", "pain", "restrain", "show", "toy", "bind", "blind", "gag"} <= seen_tags
        used = {t for a in acts.values() for t in a["tags"]} | {t for g in B.gear().values() for t in g.get("tags") or []}
        assert used <= seen_tags
        c = begin(app, char, st)
        S._apply(char, st, c, {"kind": "gear", "gear": "blindfold", "slot": 0}, time.time(), by="you")
        c["act"], c["posture"] = KISS, "sit.sit"
        app.presence.save()
        v1 = app.intim_view()
        app.save_state(cid)
        app = engine.App()                               # 開き直し (サーバーの再起動と同じく, 保存したものから作り直す)
        char, st = app.chars[cid], app.state(cid)
        S, I = app.intimscene, app.intimacy
        v2 = app.intim_view()
        assert v2 and v2["act"] == v1["act"] and v2["her_gear"] == v1["her_gear"] == ["目隠し"], (v1 and v1["her_gear"], v2 and v2["her_gear"])
        assert v2["beat"]["id"] == v1["beat"]["id"]
        app.intim_move("stop")
        if S.rec():
            app.intim_move("answer", "no", S.rec()["beat"]["id"])
        assert not S.rec()
        print("遡及・開き直し: OK (前の形の場面は値を動かさず終える・タグの名前はそのまま・開き直しても着けた道具ごと続く)")
        print("ALL OK")
    finally:
        try:
            app.shutdown()
        except Exception:      # noqa: BLE001
            pass
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
