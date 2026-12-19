"""家の中で靴を履いてもらう (S68 = A64. core/shoesin.py).

- 性格 × 場所 (相手の家 own / 同居の家 ours) の総当たり: 向きは性格しだい (相手の家でも平気な人がいる・同居の家でノリノリの人がいる・
  きれい好きでマナーにうるさい人は相手の家でまず断る)
- 靴の種類: ルームシューズ・下ろしたては応じやすい
- しつこさ: 断られて 2 時間に 2 回で怒る / 嫌がる人には頼んだ回数が響く (平気な人には響かない)
- 頼みの流れ: 「家でも靴」を付けたときだけ印が付き, 家の中の全身の絵に靴が出る (barefoot・靴の neg なし).
  付けない・断られた・靴が無いときは今までどおり脱いでいる. 一式の自分の靴も
- 脱ぐきっかけ: 寝る・外に出る・お風呂・あなたがいない・着替えで印が消える. 履いている間, 同居の家は散らかる / 相手の家では嫌がる人の機嫌が下がる
- 下ろしたて: 外で履くと下ろしたてでなくなる (一度だけ書く). NEW_FROM より前に手に入れた靴は履いたとみなす

    python tools/test_shoesin.py
"""
import collections
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import engine, shoesin, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def tags(s):
    return [t.strip().lower() for t in (s or "").split(",") if t.strip()]


def main():
    random.seed(68)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("靴")
        cid = app.settings["active_character"]
        app.bonds.set_stage(cid, "live")
        char, st = app.char(cid), app.state(cid)
        now = time.time()
        real_mode, real_traits = app.bonds.mode, app.traits

        def at(m):
            app.bonds.mode = lambda c, t=None, m=m: m

        def dist(where, o=None, n=300, p=(70, 70, 60)):
            at("visit" if where == "own" else "home")
            st["params"].update(affection=p[0], trust=p[1], mood=p[2])
            st["shoe_asks"] = []
            return collections.Counter(shoesin.feel(app, char, st, o, now, record=False)[0] for _ in range(n))

        # ---- 1. 性格 × 場所: 向きは決め打ちしない
        rows = {}
        for pid, pr in sorted(app.personas.items()):
            if "manners" not in (pr.get("traits") or {}):
                continue
            tr = pr["traits"]
            app.traits = lambda c, tr=tr: tr
            rows[pid] = {w: dist(w) for w in ("own", "ours")}
            assert shoesin.place(app, cid) == "ours"
        assert len(rows) == len(app.personas), (len(rows), len(app.personas))      # 全性格に manners がある (性格が増えても)
        app.traits = real_traits
        ok = lambda c: (c["eager"] + c["ok"]) / sum(c.values())
        no = lambda c: (c["refuse"] + c["angry"]) / sum(c.values())
        own_fine = [p for p, r in rows.items() if ok(r["own"]) >= 0.6]
        own_no = [p for p, r in rows.items() if no(r["own"]) >= 0.5]
        ours_eager = [p for p, r in rows.items() if r["ours"]["eager"] / 300 >= 0.3]
        assert len(own_fine) >= 5, ("相手の家でも平気な人がいる", own_fine)
        assert len(own_no) >= 2, ("相手の家でまず断る人がいる", own_no)
        assert len(ours_eager) >= 3, ("同居の家でノリノリの人がいる", ours_eager)
        assert "kedakai" in own_no and "tenshin" in own_fine and "tenshin" in ours_eager, (own_no, own_fine, ours_eager)
        # 自分の床より同居の家のほうが, きれい好きの嫌がりは弱い
        assert no(rows["kedakai"]["ours"]) < no(rows["kedakai"]["own"])
        # 仲が浅いと応じにくい
        app.traits = lambda c, tr=app.personas["osananajimi"]["traits"]: tr
        assert ok(dist("own", p=(30, 30, 50))) < ok(dist("own", p=(80, 80, 60)))
        print("性格 × 場所: OK | 相手の家で平気 %d 人 / 断る %d 人 / 同居の家でノリノリ %d 人"
              % (len(own_fine), len(own_no), len(ours_eager)))
        for p in ("kedakai", "teinei", "osananajimi", "genki", "tenshin"):
            print("   %-12s own %s | ours %s" % (p, dict(rows[p]["own"]), dict(rows[p]["ours"])))

        # ---- 2. 靴の種類
        app.traits = lambda c, tr=app.personas["teinei"]["traits"]: tr
        worn = {"id": "p_loafers", "owned_from": "player", "owned_t": now}
        worn_old = {"id": "p_loafers", "owned_from": "player", "owned_t": shoesin.NEW_FROM - 10}
        out = dict(worn, owned_out=True)
        room = {"id": "p_room_shoes", "owned_from": "default", "owned_t": 0}
        assert shoesin.is_new(worn) and not shoesin.is_new(worn_old) and not shoesin.is_new(out)
        assert not shoesin.is_new({"id": "x", "owned_from": "default", "owned_t": now})
        b = {k: ok(dist("own", o)) for k, o in (("out", out), ("new", worn), ("room", room))}
        assert b["out"] < b["new"] < b["room"], b
        cos = {"id": "c", "slot": "set", "group": "costume", "shoes": "boots", "owned_t": 0}
        assert shoesin.kind_bonus(cos, own_set=True) > shoesin.kind_bonus(cos, own_set=False) == 0
        print("靴の種類: OK |", {k: round(v, 2) for k, v in b.items()})

        # ---- 3. しつこさ
        at("visit")
        st["params"].update(affection=40, trust=40, mood=50)
        app.traits = lambda c, tr=app.personas["kedakai"]["traits"]: tr
        st["shoe_asks"] = [{"t": now - 600, "ok": False}, {"t": now - 300, "ok": False}]
        fs = collections.Counter(shoesin.feel(app, char, dict(st, shoe_asks=list(st["shoe_asks"])), None, now)[0] for _ in range(50))
        assert fs["angry"] >= 45, fs
        app.traits = lambda c, tr=app.personas["tenshin"]["traits"]: tr
        many = [{"t": now - 86400 * i, "ok": True} for i in range(1, 6)]
        st["params"].update(affection=70, trust=70, mood=60)
        random.seed(1)
        a0 = collections.Counter(shoesin.feel(app, char, dict(st, shoe_asks=[]), None, now, record=False)[0] for _ in range(300))
        random.seed(1)
        a1 = collections.Counter(shoesin.feel(app, char, dict(st, shoe_asks=list(many)), None, now, record=False)[0] for _ in range(300))
        assert a0 == a1, ("平気な人には回数が響かない", a0, a1)
        app.traits = lambda c, tr=app.personas["teinei"]["traits"]: tr
        random.seed(1)
        b0 = ok(collections.Counter(shoesin.feel(app, char, dict(st, shoe_asks=[]), None, now, record=False)[0] for _ in range(300)))
        random.seed(1)
        b1 = ok(collections.Counter(shoesin.feel(app, char, dict(st, shoe_asks=list(many)), None, now, record=False)[0] for _ in range(300)))
        assert b1 < b0, ("嫌がる人には響く", b0, b1)
        print("しつこさ: OK | 怒る %d/50, 嫌がる人の応じる率 %.2f → %.2f" % (fs["angry"], b0, b1))
        app.traits = real_traits

        # ---- 4. 頼みの流れと絵 (同居の家)
        at("home")
        app.scheduled_scene = (lambda f: (lambda c, d: dict(f(c, d), away=False, busy=False, asleep=False, outing=False)))(app.scheduled_scene)
        app.wardrobe.give_to(char, "p_loafers", "player", now)
        own = app.wardrobe.owned(char)
        top = next(o["key"] for o in own if o["slot"] == "top" and not o["bold"])
        bot = next(o["key"] for o in own if o["slot"] == "bottom" and not o["bold"])
        shoe = next(o["key"] for o in own if o["id"] == "p_loafers")
        coord = {"top": top, "bottom": bot, "shoes": shoe}
        real_feel = shoesin.feel
        dt = datetime.now()

        def ask(feel, shoes_in=True, c=coord):
            shoesin.feel = lambda *a, **k: (feel, "ours")
            st.update(cooldowns={}, dress=None)
            st["params"].update(mood=60, affection=70, trust=70)
            try:
                r = app.act("_dress", cid, dress={"coord": c, "shoes_in": shoes_in})
            finally:
                shoesin.feel = real_feel
            return r

        def body():
            pos, neg, _ = app.build_prompt(app.char(cid), st, dt, {"name": "全身", "pos": "full body, standing", "neg": ""})
            return tags(pos), tags(neg)

        for feel, shoes_in, want in (("ok", True, True), ("eager", True, True), ("reluctant", True, True),
                                     ("refuse", True, False), ("ok", False, False)):
            r = ask(feel, shoes_in)
            got = bool((st.get("dress") or {}).get("shoes_in"))
            assert st.get("dress") and got == want, (feel, shoes_in, st.get("dress"))
            pos, neg = body()
            assert ("loafers" in " ".join(pos)) == want and ("barefoot" in pos) == (not want), (feel, shoes_in, pos)
            assert ("shoes" in neg) == (not want), (feel, neg)
            if shoes_in:
                key = "shoes_%s_ours" % feel
                lines = (app.personas.get(char.get("persona_id") or "") or {}).get("lines") or {}
                cand = [x["text"] for x in app.action("_dress")["reactions"] if x.get("key") == key]
                pl = lines.get("_dress." + key) or []
                cand += pl if isinstance(pl, list) else [pl]
                assert any(c and c.split("{")[0] in r["entry"]["text"] for c in cand), (key, r["entry"]["text"])
            v = app._dress_view(char, st, app.scene_at(char, st, dt), app.context(char, st, dt, app.scene_at(char, st, dt)))
            assert bool(v["shoes_in"]) == want
        r = ask("angry")
        assert not st.get("dress"), ("怒ったら着替えもしない", st.get("dress"))
        # 靴の無い組み合わせに印を付けても, 頼みにならない
        ask("ok", True, {"top": top, "bottom": bot})
        assert st.get("dress") and not st["dress"].get("shoes_in")
        # 一式の自分の靴
        sid = next(o["id"] for o in app.wardrobe.all() if o.get("slot") == "set" and o.get("shoes") and o.get("group") and not o.get("bold")
                   and not o.get("when"))
        app.wardrobe.give_to(char, sid, "player", now)
        own = app.wardrobe.owned(char)
        cset = next((o for o in own if o["id"] == sid), None)
        if cset:
            assert shoesin.target(app.wardrobe, char, {"set": cset["key"]}, cset["key"])[0] == "set"
            ask("ok", True, {"set": cset["key"]})
            assert st["dress"].get("id") == cset["key"] and st["dress"].get("shoes_in") == "set", st["dress"]
            pos, _ = body()
            assert any(t in " ".join(pos) for t in tags(cset["shoes"])), (cset["shoes"], pos)
        print("頼みの流れと絵: OK |", "一式の靴も" if cset else "（一式の靴を持っていない）")

        # 本物の feel で通しても落ちない (性格の値で)
        for _ in range(10):
            st.update(cooldowns={}, dress=None)
            app.act("_dress", cid, dress={"coord": coord, "shoes_in": True})
            assert (st.get("dress") is None) or ("shoes_in" in st["dress"]) == (app.state(cid)["shoe_asks"][-1]["ok"])

        # ---- 5. 脱ぐきっかけ・履いている間
        base = {"asleep": False, "outing": False, "away": False, "activity": "relax"}
        for k, v in (("asleep", True), ("outing", True), ("away", True), ("activity", "bath")):
            ask("ok")
            shoesin.step(app, char, st, now, 0.25, dict(base, **{k: v}))
            assert not st["dress"].get("shoes_in"), k
        ask("ok")
        at(None)
        shoesin.step(app, char, st, now, 0.25, base)
        assert not st["dress"].get("shoes_in"), "あなたがいない"
        at("home")
        ask("ok")
        ask("ok", False)
        assert not st["dress"].get("shoes_in"), "着替え"
        ask("ok")
        m0 = app.home.rec()["mess"]
        shoesin.step(app, char, st, now, 2.0, base)
        assert app.home.rec()["mess"] > m0 and st["dress"].get("shoes_in")
        at("visit")
        app.traits = lambda c, tr=app.personas["kedakai"]["traits"]: tr
        md = st["params"]["mood"] = 60.0
        shoesin.step(app, char, st, now, 2.0, base)
        assert st["params"]["mood"] < md
        app.traits = lambda c, tr=app.personas["tenshin"]["traits"]: tr
        st["params"]["mood"] = 60.0
        shoesin.step(app, char, st, now, 2.0, base)
        assert st["params"]["mood"] == 60.0, "平気な人は機嫌を損ねない"
        app.traits = real_traits
        # 進め方に入っている: 寝たら消える
        at("home")
        ask("ok")
        st["last_tick"] = now - 1800
        app.scheduled_scene = (lambda f: (lambda c, d: dict(f(c, d), asleep=True)))(app.scheduled_scene)
        app.tick(cid, now)
        assert not (st.get("dress") or {}).get("shoes_in")
        print("脱ぐきっかけ: OK")

        # ---- 6. 下ろしたて
        assert not shoesin.is_new(app.wardrobe.item(char, shoe)), "5. の外出で履いた"
        app.wardrobe.give_to(char, "p_flats", "self", now)
        shoe = next(o["key"] for o in app.wardrobe.owned(char) if o["id"] == "p_flats")
        st["dress"] = {"coord": dict(coord, shoes=shoe), "t": now}
        o = app.wardrobe.item(char, shoe)
        assert shoesin.is_new(o)
        shoesin.step(app, char, st, now, 0.25, dict(base, outing=True))
        assert not shoesin.is_new(app.wardrobe.item(char, shoe))
        assert not app.wardrobe.mark_out(char, shoe), "二度は書かない"
        assert any(x.get("out") for x in store.all_characters()[cid]["clothes"] if x["id"] == "p_flats")
        print("下ろしたて: OK")
        app.bonds.mode = real_mode
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
