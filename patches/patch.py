ID = "20261214_back_to_work"
DESC = "12/14 10:09 仕事中に開いて家に飛ばされたのを職場に戻す・帰りの運賃を返す・閉じる前の洗い物を済ませる"
T1 = 1797210556.345584
CHORE_T = 1797178775.3887258
CLOSE = 1797181085.222


def apply(ctx):
    for w in ctx.worlds():
        pp = ctx.store.dpath("worlds", w, "player.json")
        d = ctx.store.load(pp, None)
        p = (d or {}).get("presence") or {}
        rep = (d or {}).get("offline_report") or {}
        tl = rep.get("timeline") or []
        if abs(float(rep.get("to") or 0) - T1) > 1 or not tl or tl[-1].get("do") != "move" \
                or not tl[-1].get("text", "").startswith("職場から家へ") or p.get("pos") != "home:me" or p.get("travel") or p.get("with"):
            continue
        sl = p.get("solo") or {}
        chore = p.get("mode") == "busy" and sl.get("kind") == "chores" and abs(float(sl.get("t") or 0) - CHORE_T) < 1
        tl.pop()
        tl[-1]["text"] += "・開いたときも仕事中"
        rep["still"] = {"do": "work", "place": "office"}
        rep["pay"] = int(rep.get("pay") or 0) + 380
        raw = d["ledger"]["raw"]
        for i in range(len(raw) - 1, -1, -1):
            if abs(raw[i]["t"] - T1) < 1 and raw[i]["a"] == -380 and raw[i]["c"] == "transport":
                raw.pop(i)
                break
        d["money"] += 380
        for k in ("solo", "place", "job", "task", "travel", "left", "untold", "work_contacts"):
            p.pop(k, None)
        p.update(mode="work", since=T1, pos="office", arrived=T1, input=T1, street_log=[], enc_check=T1)
        p["beat"] = max(float(p.get("beat") or 0), T1)
        msg = "職場（仕事中）に戻し、帰りの運賃 380 円を返した"
        if chore:
            h = (CLOSE - CHORE_T) / 3600.0
            hp = ctx.store.dpath("worlds", w, "home.json")
            hm = ctx.store.load(hp, None)
            sk = d["skills"]
            old = float(sk.get("house", 10.0))
            if hm:
                hm["dishes"] = max(0.0, float(hm["dishes"]) - 100.0 * h * (0.85 + 0.35 * max(0.0, min(1.0, (old - 10.0) / 90.0))))
                ctx.store.save(hp, hm)
            its = d.get("items") or {}
            if isinstance(its.get("detergent"), int):
                its["detergent"] = max(0, its["detergent"] - round(h * 60 / 15))
            sd = d.get("skill_day") or {}
            f = float((sd.get("f") or {}).get("house", 1.0))
            got = float((sd.get("got") or {}).get("house", 0.0))
            g = min(2.0, 0.8 * h) * 0.4 * float(d.get("aptitude", {}).get("house", 1.0)) * f * max(0.0, 1 - old / 100.0) ** 1.5 / (1 + got / 2.0)
            sk["house"] = round(min(100.0, old + g), 2)
            d.setdefault("skill_peak", {})["house"] = round(max(float(d["skill_peak"].get("house", old)), sk["house"]), 2)
            msg += "。閉じる前の洗い物（%d分）を済ませた" % round(h * 60)
        ctx.store.save(pp, d)
        return msg
    return None
