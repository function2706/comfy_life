ID = "20261213_back_to_door_c036592b9"
DESC = "12/13 18:30 インターホンで自宅扱いになったのを、レミリアの家の前に戻す"
CID = "c036592b9"
SINCE = 1797154199.0174232


def apply(ctx):
    for w in ctx.worlds():
        pp = ctx.store.dpath("worlds", w, "player.json")
        d = ctx.store.load(pp, None)
        p = (d or {}).get("presence") or {}
        if p.get("mode") != "none" or p.get("since") != SINCE or p.get("pos") != "home:" + CID \
                or p.get("travel") or p.get("with") or p.get("solo"):
            continue
        text = "（レミリアの家の前に着いた）"
        p["mode"] = "out"
        p["place"] = p["pos"] = "home:" + CID
        p["solo"] = {"kind": "out", "skill": None, "t": SINCE,
                     "door": {"cid": CID, "name": "レミリア", "kind": "front", "text": text, "t": SINCE, "seen": False}}
        ctx.store.save(pp, d)
        return "レミリアの家の前（外出中）に戻した"
    return None
