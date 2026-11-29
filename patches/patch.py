ID = "20261129_undo_live_c036592b9"
DESC = "11/29 18:52 に試した同居を、心象を下げずに取り消す（家に行ける仲で、あなたの家に遊びに来ている形に戻す）"
UNTIL = 1796050800          # 11/30 18:00. 過ぎたら当てない
CID = "c036592b9"
LIVE_T = 1795945944.953347  # 同居を始めた時刻 (これと合うときだけ戻す)
CAME = 1795944947.3160698   # 家に連れてきた時刻 (bring_home 18:35)


def apply(ctx):
    import time
    now = time.time()
    for w in ctx.worlds():
        pp = ctx.store.dpath("worlds", w, "player.json")
        sp = ctx.store.dpath("worlds", w, "state", CID + ".json")
        ps = ctx.store.load(pp, None)
        st = ctx.store.load(sp, None)
        b = ((ps or {}).get("bonds") or {}).get(CID) or {}
        if not st or b.get("stage") != "live" or abs(float(b.get("t", 0)) - LIVE_T) > 1:
            continue
        hist = dict(b.get("hist") or {})
        hist.pop("live", None)                      # 一緒に住み始めた記念日も残さない
        ps["bonds"][CID] = {"stage": "visit", "t": float(hist.get("visit", now)), "hist": hist}
        p = ps.setdefault("presence", {})
        where = "家に行ける仲に戻した"
        if not p.get("with") and p.get("mode") == "none":     # まだ家で一緒: 遊びに来ている形に戻す (あと 3 時間)
            until = now + 3 * 3600
            p["with"] = {"cid": CID, "mode": "guest", "t": CAME, "until": until}
            st["override"] = {"activity": "guest", "label": "あなたの家に遊びに来ている", "location": "あなたの家",
                              "until": until, "from_action": "bring_home", "pos": "indoors, apartment, living room", "neg": ""}
            ctx.store.save(sp, st)
            where += "・あなたの家に遊びに来ている形（あと 3 時間）"
        ctx.store.save(pp, ps)
        return where + "（心象の変化なし）"
    return None
