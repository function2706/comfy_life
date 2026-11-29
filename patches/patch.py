ID = "20261129_undo_leave_c036592b9"
DESC = "11/29 19:44 の「またね」で解散したレミリアを、あなたの家に遊びに来ている形に戻す（残っていた時間ぶん）"
UNTIL = 1796061600          # 11/30 03:00. 過ぎたら当てない
CID = "c036592b9"
CAME = 1795944947.3160698   # 家に連れてきた時刻 (bring_home 18:35)
LEAVE_T = 1795949041.4252794
LOG_ID = "b334456b1dd3"     # 「またね」の記録
REST = 1795956943 - LEAVE_T  # 解散したときに残っていた時間


def apply(ctx):
    import time
    now = time.time()
    for w in ctx.worlds():
        pp = ctx.store.dpath("worlds", w, "player.json")
        sp = ctx.store.dpath("worlds", w, "state", CID + ".json")
        lp = ctx.store.dpath("worlds", w, "log", CID + ".json")
        ps = ctx.store.load(pp, None)
        st = ctx.store.load(sp, None)
        log = ctx.store.load(lp, None)
        if not ps or not st or not isinstance(log, list) or not any(isinstance(e, dict) and e.get("id") == LOG_ID for e in log):
            continue
        p = ps.setdefault("presence", {})
        if p.get("with") or p.get("mode") != "none" or ((ps.get("bonds") or {}).get(CID) or {}).get("stage") != "visit":
            return None                 # 家にいない・誰かといる: 次の起動でまた見る
        until = now + REST
        p["with"] = {"cid": CID, "mode": "guest", "t": CAME, "until": until}
        st["override"] = {"activity": "guest", "label": "あなたの家に遊びに来ている", "location": "あなたの家",
                          "until": until, "from_action": "bring_home", "pos": "indoors, apartment, living room", "neg": ""}
        ctx.store.save(sp, st)
        ctx.store.save(pp, ps)
        ctx.store.save(lp, [e for e in log if not (isinstance(e, dict) and e.get("id") == LOG_ID)])
        return "あなたの家に遊びに来ている形に戻した（あと %d 分）・解散の記録を外した" % round(REST / 60)
    return None
