ID = "20261129_undo_live_effects_c036592b9"
DESC = "11/29 18:52 の「一緒に住まない？」で動いた値と記録も戻す（親密・好感度・機嫌の上がり分・待ち時間・慣れ・記録の 1 件）"
UNTIL = 1796050800          # 11/30 18:00. 過ぎたら当てない
CID = "c036592b9"
LIVE_T = 1795945944.953347  # 申し出の時刻
LOG_ID = "22839a992e49"     # その記録
DELTAS = {"heart": 8.2, "affection": 1.2, "mood": 2.2}     # 記録に残った実際の上がり分


def apply(ctx):
    for w in ctx.worlds():
        pp = ctx.store.dpath("worlds", w, "player.json")
        sp = ctx.store.dpath("worlds", w, "state", CID + ".json")
        lp = ctx.store.dpath("worlds", w, "log", CID + ".json")
        ps = ctx.store.load(pp, None)
        st = ctx.store.load(sp, None)
        b = ((ps or {}).get("bonds") or {}).get(CID) or {}
        cd = ((st or {}).get("cooldowns") or {}).get("ask_live") or []
        if not st or b.get("stage") != "visit" or not any(abs(float(x) - LIVE_T) < 1 for x in cd):
            continue
        p = st["params"]
        for k, d in DELTAS.items():
            p[k] = max(0.0, min(100.0, float(p.get(k, 0)) - d))
        st["cooldowns"].pop("ask_live", None)
        hb = (st.get("habit") or {}).get("heart")
        if hb:
            st["habit"]["heart"] = [x for x in hb if abs(float(x) - LIVE_T) > 1]
        ctx.store.save(sp, st)
        log = ctx.store.load(lp, None)
        n = 0
        if isinstance(log, list):
            keep = [e for e in log if not (isinstance(e, dict) and e.get("id") == LOG_ID)]
            n = len(log) - len(keep)
            if n:
                ctx.store.save(lp, keep)
        return "親密 −8.2・好感度 −1.2・機嫌 −2.2 を戻し、待ち時間と慣れを消し、記録を %d 件外した" % n
    return None
