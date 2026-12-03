"""キャラどうしの仲を知る手立て (A76. core/peers.py) (一時データ, 画像生成なし).

- 好意の帯 (60 以上 好き / 40 以上 ふつう / それ未満 苦手) ごとに, 話す・答える向きが合う. 知らない相手のことは話さない
- 話すのは 1 日に一度まで. 嫉妬して気づいた直後は, その人の話が出やすい
- 聞く (「〇〇のこと、どう思う？」): 知らなければ知らない. ぼかしやすさは性格 (poker)・信頼・恋敵と見ているかで分かれ, ぼかした答えからは何も知らない
- 三人でいるとき: 二人のやりとりの様子が記録に出る (日に一度. 二人とも互いを知っているときだけ. 両方の欄に)
- 関係性タブ: 言葉だけ (数値を出さない). 古いものは「前は」. 開き直しても残る
- 会話・メッセージ・電話の切れ目から実際に出る (くじを 1 にして通す)

    python tools/test_peers.py
"""
import os
import random
import re
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store  # noqa: E402
from core import peers as peers_mod  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)     # 日曜の昼 (ひなは家で過ごしている)


def main():
    random.seed(3)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        B, PE = app.bonds, app.peers
        A = "hina"
        X = app.new_character("みお", stage="contact")["id"]
        Y = app.new_character("さき", stage="contact")["id"]
        hina, sa = app.char(A), app.state(A)
        xname = app.chars[X]["name"]
        now = time.time()

        def setrel(a, b, aff, knows=True):
            rels = {k: dict(v) for k, v in (app.relations.get(a) or {}).items()}
            rels[b] = {"knows": knows, "kind": "", "affinity": aff}
            app.save_relations(a, rels)

        # ---- 1. 帯
        assert [peers_mod.band(v) for v in (0, 39.9, 40, 59.9, 60, 100)] == ["uneasy", "uneasy", "plain", "plain", "warm", "warm"]
        assert PE.feel(A, X) is None, "知らなければ帯は無い"

        # ---- 2. 話す: 知らない相手のことは話さない / 帯のとおり / 1 日に一度
        p0 = dict(peers_mod.TELL_P)
        for k in peers_mod.TELL_P:
            peers_mod.TELL_P[k] = 1.0
        for i in range(30):
            sa.pop("peers_told", None)
            assert PE.tell(hina, sa, now, "talk") is None, "誰も知らなければ話さない"
        for aff, f in ((80, "warm"), (50, "plain"), (20, "uneasy")):
            setrel(A, X, aff)
            sa.pop("peers_told", None)
            txt, key = PE.tell(hina, sa, now, "talk")
            assert key == "peer.talk_" + f and xname in txt, (aff, key, txt)
            assert sa["peers"][X]["feel"] == f and sa["peers"][X]["via"] == "talk"
            assert PE.tell(hina, sa, now + 60, "talk") is None, "同じ日に二度は話さない"
        assert PE.tell(hina, sa, now + 86400, "message") is not None, "次の日はまた話す"
        for k, v in p0.items():
            peers_mod.TELL_P[k] = v
        print("話す: 帯ごとのキー・知らなければ話さない・日に一度 OK")

        # ---- 3. 嫉妬して気づいた直後は出やすい・その人が選ばれやすい
        setrel(A, Y, 70)

        def rate(jealous, n=3000):
            hit, xs = 0, 0
            for i in range(n):
                sa.pop("peers_told", None)
                sa["jealous"] = {X: now - 3600} if jealous else {}
                r = PE.tell(hina, sa, now, "talk")
                if r:
                    hit += 1
                    xs += xname in r[0]
            return hit / n, xs / max(1, hit)
        r0, x0 = rate(False)
        r1, x1 = rate(True)
        assert r1 > r0 * 2, ("嫉妬の直後は出やすい", r0, r1)
        assert x1 > x0 + 0.2, ("嫉妬した相手の話になりやすい", x0, x1)
        sa["jealous"] = {}
        print("嫉妬の直後: 話す率 %.3f → %.3f / みおの話の割合 %.2f → %.2f" % (r0, r1, x0, x1))

        # ---- 4. 聞く: 知らない / 正直な答えは帯のとおり / ぼかしは性格・信頼・恋敵で分かれる
        sa.pop("peers", None)
        setrel(A, X, 50, knows=False)
        t = PE.ask(hina, sa, X, now)
        assert xname in t and "{" not in t, t
        assert X not in (sa.get("peers") or {}), "知らない人のことは何も知ったことにならない"
        try:
            PE.ask(hina, sa, A, now)
            raise AssertionError("自分のことは聞けない")
        except ValueError:
            pass
        sa["params"]["trust"] = 60
        for aff, f in ((85, "warm"), (50, "plain"), (10, "uneasy")):
            setrel(A, X, aff)
            seen = set()
            for i in range(200):
                sa.pop("peers", None)
                PE.ask(hina, sa, X, now)
                k = (sa.get("peers") or {}).get(X)
                seen.add(k["feel"] if k else "dodge")
            assert seen <= {f, "dodge"} and f in seen, ("正直な答えは帯のとおり", aff, seen)

        def dodge_rate(persona, trust=60, rival=False, n=1500):
            hina["persona_id"] = persona
            sa["params"]["trust"] = trust
            rw0 = B.rival_w
            if rival:
                B.rival_w = lambda c, o, t: 1.0
            d = 0
            for i in range(n):
                sa.pop("peers", None)
                PE.ask(hina, sa, X, now)
                d += X not in (sa.get("peers") or {})
            B.rival_w = rw0
            return d / n
        p_cool, p_uchi = dodge_rate("cool"), dodge_rate("uchiki")
        assert p_cool > p_uchi + 0.15, ("顔に出さない性格ほどぼかす", p_cool, p_uchi)
        p_low = dodge_rate("uchiki", trust=20)
        assert p_low > p_uchi + 0.15, ("信頼が低いとぼかす", p_uchi, p_low)
        p_riv = dodge_rate("uchiki", rival=True)
        assert p_riv > p_uchi + 0.15, ("恋敵と見ている相手のことはぼかす", p_uchi, p_riv)
        hina["persona_id"] = "teinei"
        sa["params"]["trust"] = 60
        print("ぼかす率: クール %.2f / 人見知り %.2f / 信頼低い %.2f / 恋敵 %.2f" % (p_cool, p_uchi, p_low, p_riv))

        # ---- 5. 画面: 候補・コマンド (押せる = 本当にできる)・関係性タブは言葉だけ
        B.set_stage(X, "contact")
        opts = PE.options(A)
        ids = [o["id"] for o in opts]
        assert A not in ids and X in ids and Y in ids, ids
        v = app.state_view()
        assert [o["id"] for o in v["picks"]["peer"]] == ids, "画面の候補と同じ"
        acts = {a["id"]: a for a in v.get("actions") or []}
        if acts:
            assert "ask_peer" in acts, "そばにいる相手に「どう思う？」が出る"
        setrel(A, X, 85)
        sa.pop("peers", None)
        got = None
        for i in range(30):
            st0 = app.state(A)
            st0.setdefault("cooldowns", {}).pop("ask_peer", None)
            r = app.act("ask_peer", A, opts={"pick": X})
            assert xname in r["entry"]["text"], r["entry"]["text"]
            got = (app.state(A).get("peers") or {}).get(X)
            if got:
                break
        assert got and got["via"] == "ask" and got["feel"] == "warm", got
        try:
            app.act("ask_peer", A, opts={"pick": "nobody"})
            raise AssertionError("選んでいなければ断る")
        except ValueError:
            pass
        pv = {p["id"]: p for p in app.people_view()}
        row = pv[A]["peers"]
        assert row and row[0]["id"] == X and row[0]["text"] == peers_mod.FEEL_WORD["warm"], row
        for it in row:
            assert "affinity" not in it and not re.search(r"\d", it["text"]), ("数値を出さない", it)
        app.state(A)["peers"][X]["t"] = now - 40 * 86400
        row = {p["id"]: p for p in app.people_view()}[A]["peers"]
        assert row[0]["old"] and row[0]["text"] == peers_mod.FEEL_OLD["warm"], row
        print("聞く (コマンド) → 関係性タブ:", row[0]["name"], row[0]["text"], row[0]["via"])

        # ---- 6. 三人でいるとき: 二人が互いを知っていれば, 日に一度, 様子が出る (両方の欄に)
        B.set_stage(X, "visit")
        setrel(A, X, 85)
        setrel(X, A, 30, knows=False)
        B.start(X, "guest")
        assert B.company() == [X, A], B.company()
        assert PE.together(A, now) is None, "片方が知らなければ出ない"
        setrel(X, A, 30)
        sx = app.state(X)
        sa.pop("peers_seen", None)
        sx.pop("peers_seen", None)
        r = app.act("look", A)
        note = peers_mod.NOTE["uneasy"].format(a=app.chars[A]["name"], b=xname)
        assert note in r["entry"]["text"], ("どちらかが苦手ならぎこちない", r["entry"]["text"])
        assert app.state(A)["peers"][X]["via"] == "seen" and app.state(X)["peers"][A]["feel"] == "uneasy"
        r = app.act("look", A)
        assert note not in r["entry"]["text"], "同じ日に二度は出ない"
        B.end()
        assert PE.together(A, now) is None, "二人きりでは出ない"
        print("三人でいるとき:", note)

        # ---- 7. 開き直し: 知ったことは残る
        app2 = engine.App()
        row = {p["id"]: p for p in app2.people_view()}[A]["peers"]
        assert row and row[0]["id"] == X, row
        row = {p["id"]: p for p in app2.people_view()}[X]["peers"]
        assert row and row[0]["id"] == A and row[0]["via"] == peers_mod.VIA_WORD["seen"], row
        print("開き直しても残る OK")

        # ---- 8. 切れ目から実際に出る: メッセージの働きかけ・電話の話題 (くじを 1 にして)
        for k in peers_mod.TELL_P:
            peers_mod.TELL_P[k] = 1.0
        app = app2
        hina, sa = app.char(A), app.state(A)
        setrel(A, Y, 70, knows=False)          # 話の相手をみおだけに
        sa.pop("peers_told", None)
        c = {"deep": 0}
        app.circle.confide = lambda ch, st, t: None
        sa["reasons"] = []
        kind, key, text = app.phonetalk._topic(hina, sa, c, now)
        assert key.startswith("peer.talk_") and xname in text, (key, text)
        sa.pop("peers_told", None)
        kind, key, text = app.facetalk._topic(hina, sa, c, now)
        assert key.startswith("peer.talk_") and sa["peers"][X]["via"] == "talk", (key, sa["peers"][X])
        # 離れていて届くメッセージ (「話そう」) に添えて
        aps = app.approaches
        app.approaches = [dict(a, when="") for a in aps if a["id"] == "msg_chat"]       # いつ流しても出せるように
        app.waves.tell_key = lambda ch, st: None
        app.circle.tell = lambda ch, st, t, via: None
        ok = False
        for _ in range(30):
            sa["approach"], sa["ap_last"], sa["ap_ignored_until"] = None, {}, 0
            sa.pop("peers_told", None)
            ctx = dict(app.context(hina, sa, __import__("datetime").datetime.now()), apart=True)
            e = app.presence.fire(hina, sa, time.time(), ctx, phone=False)
            if e and (sa.get("approach") or {}).get("why") not in (None,) + tuple(__import__("core.msgreply", fromlist=["x"]).CONFIDE):
                last = [it for it in app.chat.load(A)["items"] if it.get("who") == "her"][-1]
                assert xname in last["text"] and sa["peers"][X]["via"] == "message", last["text"]
                ok = True
                break
        assert ok, "メッセージに添えて話す"
        app.approaches = aps
        for k, v in p0.items():
            peers_mod.TELL_P[k] = v
        print("電話・対面の会話の話題・メッセージから出る OK")
        print("OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
