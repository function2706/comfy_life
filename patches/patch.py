ID = "20261129_shop_refund"
DESC = "11/29 に店で断られたブーツ 2 足の代金を戻し、品物を消す"
UNTIL = 1796569200
T = (1795920721.8033288, 1795920756.3953307)
IT = {14000: "outfit:p_thigh_boots:black", 12000: "outfit:p_knee_boots:brown"}


def apply(ctx):
    import time
    for w in ctx.worlds():
        path = ctx.store.dpath("worlds", w, "player.json")
        ps = ctx.store.load(path, None)
        raw = ((ps or {}).get("ledger") or {}).get("raw")
        if not raw:
            continue
        hit = [x for x in raw if any(abs(x["t"] - t) < 0.01 for t in T) and -x["a"] in IT]
        if len(hit) != 2:
            continue
        its = ps.setdefault("items", {})
        for x in hit:
            amt = -x["a"]
            ps["money"] = ps.get("money", 0) + amt
            if x.get("w"):
                raw.append({"t": time.time(), "a": amt, "c": x["c"], "n": x["n"] + "（返金）"})
            else:
                raw.remove(x)
            iid = IT[amt]
            if its.get(iid, 0) > 0:
                its[iid] -= 1
                if its[iid] <= 0:
                    its.pop(iid)
        ctx.store.save(path, ps)
        return "26,000 円を戻した"
    return None
