ID = "20261205_undo_call_silent_hina"
DESC = "12/05 23:01 外出中に返し方が隠れて黙って切れたぬえとの電話の、機嫌・好感度・見立ての下がりを戻す"
CID = "hina"
CHAT_T = 1796479292.5596292


def apply(ctx):
    for w in ctx.worlds():
        cp = ctx.store.dpath("worlds", w, "chats", CID + ".json")
        sp = ctx.store.dpath("worlds", w, "state", CID + ".json")
        d = ctx.store.load(cp, None)
        st = ctx.store.load(sp, None)
        if not d or not st or not any(it.get("t") == CHAT_T and "返事をしなくなり" in (it.get("text") or "") for it in d.get("items") or []):
            continue
        p = st["params"]
        p["mood"] = min(100.0, p.get("mood", 50) + 2.3)
        p["affection"] = min(100.0, p.get("affection", 0) + 0.11)
        r = st.get("regard") or {}
        if "v" in r:
            r["v"] = round(min(100.0, r["v"] + 0.29), 2)
            r["sure"] = round(min(1.0, r.get("sure", 0.5) + 0.017), 3)
            day = r.get("day") or {}
            if day.get("d") == "20261205":
                day["-"] = round(max(0.0, day.get("-", 0) - 0.29), 2)
        ctx.store.save(sp, st)
        return "機嫌 +2.3・好感度 +0.11・見立て +0.29 を戻した"
    return None
