ID = "20261129_nue_outing_back"
DESC = "11/29 13:21 に黙って解散したぬえとの買い物を、ブティックで一緒にいる形に戻す"
UNTIL = 1795964400
CID = "hina"
PT = 1795926070.8847373
LI = 1795925256.716205
START = 1795919745.6784449


def apply(ctx):
    import time
    now = time.time()
    for w in ctx.worlds():
        sp = ctx.store.dpath("worlds", w, "state", CID + ".json")
        pp = ctx.store.dpath("worlds", w, "player.json")
        st = ctx.store.load(sp, None)
        ps = ctx.store.load(pp, None)
        if not st or not ps or st.get("override") or abs(float(st.get("last_interaction", 0)) - LI) > 0.01:
            continue
        p = ps.get("presence") or {}
        if p.get("with"):
            continue
        walking = p.get("mode") == "out" and (p.get("solo") or {}).get("parted") and abs(float(p["solo"].get("t", 0)) - PT) < 1
        home = p.get("mode") == "none" and ((p.get("last_left") or {}).get("solo") or {}).get("parted") \
            and abs(float(p["last_left"]["solo"].get("t", 0)) - PT) < 1
        if not (walking or home):
            continue
        for k in ("travel", "solo", "arrived", "left", "place", "pos", "job", "task", "since"):
            p.pop(k, None)
        p["mode"] = "none"
        p["input"] = p["beat"] = now
        p["with"] = {"cid": CID, "mode": "meet", "t": START}
        st["override"] = {"activity": "shopping", "label": "買い物中", "location": "ブティック", "place": "boutique", "minutes": 90,
                          "outfit": "@outing", "pos": "shopping district, storefront, outdoors", "neg": "", "effects": {"energy": -6},
                          "outing": True, "until": now + 1800, "from_action": "shopping", "start": START}
        st["approach"] = None
        ctx.store.save(pp, ps)
        ctx.store.save(sp, st)
        return "ブティックで一緒にいる形に戻した（あと 30 分）"
    return None
