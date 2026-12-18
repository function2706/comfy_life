ID = "20261218_bike_back_to_her_home"
DESC = "12/18 21:27 着く前に引き返したコンビニに残った自転車を、乗って行ったレミリアの家へ戻す"
UNTIL = 1797778800
SHOP = "convenience:6"
HOME = "home:c036592b9"
T0 = 1797596880


def apply(ctx):
    n = 0
    for w in ctx.worlds():
        gp = ctx.store.dpath("worlds", w, "geo.json")
        g = ctx.store.load(gp, None)
        d = ctx.store.load(ctx.store.dpath("worlds", w, "player.json"), None)
        tr = ((d or {}).get("presence") or {}).get("travel") or {}
        log = ctx.store.load(ctx.store.dpath("worlds", w, "mylog.json"), None) or []
        v = (g or {}).get("veh") or {}
        if v.get("bicycle") != SHOP or tr.get("how") == "bike" or any(
                float(e.get("t") or 0) > T0 and "自転車" in str(e.get("text")) for e in log if isinstance(e, dict)):
            continue
        v["bicycle"] = HOME
        ctx.store.save(gp, g)
        n += 1
    return "自転車をレミリアの家へ戻した（%d 件）" % n if n else None
