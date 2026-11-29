import random

ID = "20261129_nue_affection_blur"
DESC = "ぬえの好感度を一度だけ少し揺らす"


def apply(ctx):
    cids = [n[:-5] for n in __import__("os").listdir(ctx.store.dpath("characters")) if n.endswith(".json")
            and (ctx.store.load(ctx.store.dpath("characters", n), None) or {}).get("name") == "ぬえ"]
    found = done = 0
    for w in ctx.worlds():
        for cid in cids:
            path = ctx.store.dpath("worlds", w, "state", cid + ".json")
            st = ctx.store.load(path, None)
            if not st or "affection" not in (st.get("params") or {}):
                continue
            found += 1
            cur = float(st["params"]["affection"])
            lo, hi = max(70.0, cur - 14), min(90.0, cur + 14)
            if lo > hi:
                continue
            st["params"]["affection"] = round(random.uniform(lo, hi), 1)
            ctx.store.save(path, st)
            done += 1
    return "揺らした（%d 件）" % done if found else None
