"""家の中で全身が写る絵の足元 (一時データ, 画像生成なし).
- 靴の指定が無いと Illustrious は靴を履かせがちなので, 家の中で全身 (full body / feet) なら:
  ソックス・タイツの部品 (や服の文の靴下) が無ければ barefoot を足し, 靴は neg に. 服の文に混ざった靴の語は描かない
- スリッパを履いていれば, そのまま (裸足にも, 靴の neg にもしない)
- 外 (お出かけ・本人の予定で出かけている場面・屋外の場面) は今までどおり. 全身でない絵には何も足さない
- 「全身を眺める」を家でしたときの絵に barefoot が入る

    python tools/test_feet.py
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import engine, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def tags(s):
    return [t.strip().lower() for t in (s or "").split(",") if t.strip()]


def main():
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("足元")
        cid = app.settings["active_character"]
        app.bonds.set_stage(cid, "live")
        def fp(sc, pos):
            # 足元は裸足と「靴を描かない」の層に分かれた (A88 段 c)。ここでは合わせた文で見る
            parts = app._feet_parts(sc, pos)
            if not parts:
                return None
            assert all(p.get("key") in ("feet.bare", "feet.no_shoes") or (not p["pos"] and not p["neg"]) for p in parts), parts
            return {"pos": engine.join_tags(p["pos"] for p in parts), "neg": engine.join_tags(p["neg"] for p in parts)}
        home, out = {"outing": False}, {"outing": True}
        # ---- 状態 × 絵の総当たり
        cases = [
            (home, "full body, standing, white blouse, blue skirt", "barefoot", True),
            (home, "full body, standing, white socks", "", True),
            (home, "full body, black pantyhose", "", True),
            (home, "full body, thighhighs", "", True),
            (home, "feet, sitting", "barefoot", True),
            (home, "full body, room slippers", "", False),
            (home, "upper body, smile", None, None),
            (home, "portrait, white socks", None, None),
            (out, "full body, standing", None, None),
            ({"outing": False, "away": True}, "full body, classroom, sitting at desk", None, None),   # 本人の予定で出かけている (大学など)
            (home, "full body, outdoors, street", None, None),
            (home, "full body, barefoot", "", True),
        ]
        for sc, pos, want_pos, want_neg in cases:
            p = fp(sc, pos)
            if want_pos is None:
                assert p is None, (sc, pos, p)
                continue
            assert p and p["pos"] == want_pos and bool(p["neg"]) == want_neg, (sc, pos, p)
        print("総当たり: OK |", len(cases), "通り")

        # ---- 全身を眺める (家): barefoot が入り, 靴は neg
        st = app.state(cid)
        st["cooldowns"] = {}
        app.scheduled_scene = (lambda f: (lambda c, d: dict(f(c, d), away=False, busy=False, asleep=False)))(app.scheduled_scene)
        r = app.act("full_body", cid)
        e = r["entry"]
        assert "barefoot" in tags(e["pos"]) and "shoes" in tags(e["neg"]), (e["pos"], e["neg"])
        assert not any(t in tags(e["pos"]) for t in ("shoes", "sneakers", "loafers", "boots")), e["pos"]
        assert any(p["src"].startswith("足元") for p in e["parts"]), e["parts"]
        print("全身を眺める: OK |", e["pos"][-80:], "| neg:", e["neg"][-60:])

        # ---- 服の文に靴が混ざっていても, 家の中で全身なら描かない
        dt = __import__("datetime").datetime.now()
        orig = app.scene_at
        app.scene_at = lambda c, s, d: dict(orig(c, s, d), outfit="white blouse, blue skirt, brown loafers")
        pos, neg, _ = app.build_prompt(app.char(cid), st, dt, {"name": "全身", "pos": "full body, standing", "neg": ""})
        assert "brown loafers" not in tags(pos) and "barefoot" in tags(pos), pos
        app.scene_at = lambda c, s, d: dict(orig(c, s, d), outfit="white blouse, blue skirt, brown loafers", outing=True)
        pos, neg, _ = app.build_prompt(app.char(cid), st, dt, {"name": "全身", "pos": "full body, standing", "neg": ""})
        assert "brown loafers" in tags(pos) and "barefoot" not in tags(pos), "外では今までどおり: %s" % pos
        app.scene_at = orig
        print("服の文の靴: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
