"""キャラどうしが会う・仲が動く (A78 段 1. core/pairs.py) (一時データ, 画像生成なし).

- 互いに知っている組だけが会う (片向き・知らない・好意 30 以下は会わない). 作るのは id の小さいほうだけ
- 予定は二人の両方に写しで入る (pid c:<相手>・同じ pair). 二人とも空いている時間・行き先が開いている時間だけ
- 片方の写しを消すと, もう片方も消える. 始まる時刻にどちらかがふさがっていれば, 二人とも流れる
- 会ったあと, 両向きの好意が揺らぐ (必ず上がらない). 喧嘩は組で一度だけ決まり, 両向きに下がって, 和解まで予定を作らない.
  和解で戻る. 喧嘩の起きやすさは好意の高低で変わらない
- あなたに見える道が裏の予定とずれない: 場面に相手の名前・断る理由に名前・会った話・ばったり (二人の名前)・喧嘩の愚痴
- 閉じる / 開き直す / 追いつき: 同じ日の日締めを二度しても予定が二重にならない. 開き直しても予定と記録が残る
- 長く回しても, 組の好意が 0 や 100 に張り付かない (2 年ぶんを日締めと会ったあとだけで)

    python tools/test_pairs.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store  # noqa: E402
from core import pairs as P  # noqa: E402
from core import circle as CM  # noqa: E402


def main():
    random.seed(5)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        A = "hina"
        X = app.new_character("みお", stage="contact")["id"]
        Y = app.new_character("さき", stage="contact")["id"]
        lo, hi = sorted((A, X))
        clo, chi = app.char(lo), app.char(hi)
        slo, shi = app.state(lo), app.state(hi)
        PR, C = app.pairs, app.circle

        def setrel(a, b, aff, knows=True):
            rels = {k: dict(v) for k, v in (app.relations.get(a) or {}).items()}
            rels[b] = {"knows": knows, "kind": "", "affinity": aff}
            app.save_relations(a, rels)

        def clear():
            for c in (A, X, Y):
                s = app.state(c)
                C.rec(app.char(c), s)["plans"] = []
                s.pop("pair", None)

        now = time.time()
        d0 = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0)
        days = [d0 + timedelta(days=i) for i in range(1, 61)]
        w0 = P.PAIR_WEEK
        P.PAIR_WEEK = 50.0            # くじを当たりやすく (形を確かめる)

        def make(n=60):
            out = []
            for d in days[:n]:
                out += PR.make_day(clo, slo, C.rec(clo, slo), d, now)
            return out

        # ---- 1. 知っている組だけ
        assert PR.known(A) == [], "誰も知らない"
        assert make() == [], "知らない組は会わない"
        setrel(A, X, 70)
        assert PR.known(A) == [] and make() == [], "片向きだけ知っているなら会わない"
        setrel(X, A, 70)
        assert PR.known(A) == [X] and PR.known(X) == [A]
        assert PR.make_day(chi, shi, C.rec(chi, shi), days[0], now) == [], "id の大きいほうは作らない"
        xs = make()
        assert xs, "互いに知っていて好意 70 なら会う"
        print("知っている組だけ・id の小さいほうだけ: %d 件 OK" % len(xs))

        # ---- 2. 写し
        for x in xs:
            assert x["pid"] == "c:" + hi
            y, b = PR.twin(clo, x)
            assert b == hi and y is not None and y["pid"] == "c:" + lo and (y["t0"], y["t1"], y["place"]) == (x["t0"], x["t1"], x["place"])
            for c, s in ((clo, slo), (chi, shi)):
                for t in range(int(x["t0"]) - 1800, int(x["t1"]), 1800):
                    sc = app.own_scene(c, datetime.fromtimestamp(t))
                    assert not (sc["away"] or sc["busy"] or sc["asleep"]), ("空いていない時間に予定", c["id"], datetime.fromtimestamp(t))
            assert datetime.fromtimestamp(x["t0"]).date() == datetime.fromtimestamp(x["t1"] - 1).date()
        ts = sorted(x["t0"] for x in C.rec(clo, slo)["plans"])
        assert len(ts) == len(set(ts)), "同じ時刻に二重"
        print("写し: 二人に同じ予定・二人とも空いている時間 OK")

        # ---- 3. 好意 30 以下・喧嘩中は会わない
        clear()
        setrel(A, X, 25)
        setrel(X, A, 30)
        assert make() == [], "好意 30 以下は会わない"
        setrel(A, X, 70)
        setrel(X, A, 70)
        PR.rec(shi, lo)["q"] = now
        assert make() == [], "喧嘩中は会わない (相手の側の印でも)"
        shi["pair"][lo].pop("q")
        print("好意 30 以下・喧嘩中は会わない OK")

        # ---- 4. 片方を消すと両方消える
        clear()
        xs = make()
        x = xs[0]
        C.drop(chi, shi, PR.twin(clo, x)[0], "テスト")
        assert x not in C.rec(clo, slo)["plans"], "片方の写しを消せば, もう片方も消える"
        print("片方を消すと両方消える OK")

        # ---- 5. 始まる時刻: 二人とも予定の場面なら行く / 片方がふさがっていれば流れる
        clear()
        xs = make()
        x = xs[0]
        sc = app.scene_at(clo, slo, datetime.fromtimestamp(x["t0"] + 60))
        assert sc.get("source") == "circle" and app.chars[hi]["name"] in sc["label"], sc.get("label")
        assert PR.check_start(clo, slo, x, x["t0"] + 60) is False and x.get("go") and PR.twin(clo, x)[0].get("go")
        x2 = xs[1]
        shi["override"] = {"until": x2["t1"] + 3600, "activity": "test", "label": "あなたと一緒", "away": False, "busy": False}
        assert PR.check_start(clo, slo, x2, x2["t0"] + 60) is True
        assert x2 not in C.rec(clo, slo)["plans"] and PR.twin(clo, x2)[0] is None, "片方がふさがれば二人とも流れる"
        shi.pop("override")
        print("始まる時刻: 行く / 片方がふさがれば流れる OK")

        # ---- 6. 会ったあと: 両向きに揺らぐ (喧嘩なし)
        clear()
        q0 = P.QUARREL_P
        P.QUARREL_P = 0.0
        ups = downs = 0
        for i in range(200):
            setrel(A, X, 60)
            setrel(X, A, 60)
            xs = make(1) or make(3) or make(10)
            if not xs:
                continue
            x = xs[0]
            y = PR.twin(clo, x)[0]
            PR.after(clo, slo, x, x["t1"] + 10)
            PR.after(chi, shi, y, y["t1"] + 10)
            for a, b in ((lo, hi), (hi, lo)):
                v = app.relation(a, b)["affinity"]
                ups += v > 60
                downs += v < 60
            clear()
        assert ups > 40 and downs > 40, ("必ず上がる・下がるにしない", ups, downs)
        print("会ったあと: 上がる %d / 下がる %d (両向き) OK" % (ups, downs))

        # ---- 7. 喧嘩: 組で一度だけ・両向きに下がる・和解まで会わない・和解で戻る
        P.QUARREL_P = 1.0
        setrel(A, X, 70)
        setrel(X, A, 70)
        xs = make()
        x = xs[0]
        y = PR.twin(clo, x)[0]
        PR.after(clo, slo, x, x["t1"] + 10)
        assert x["q"] is True and y["q"] is True, "喧嘩は組で一度だけ決めて二人の写しにそろえる"
        P.QUARREL_P = 0.0
        PR.after(chi, shi, y, y["t1"] + 10)                 # 相手の側は, 決まった喧嘩に従う (くじを引き直さない)
        a1, b1 = app.relation(lo, hi)["affinity"], app.relation(hi, lo)["affinity"]
        assert a1 <= 62 and b1 <= 62, ("両向きに下がる", a1, b1)
        assert PR.quarreling(slo, hi) and PR.quarreling(shi, lo)
        clear()
        PR.rec(slo, hi)["q"] = PR.rec(shi, lo)["q"] = now
        assert make() == [], "和解まで会わない"
        m0 = P.MEND_P
        P.MEND_P = 1.0
        PR.daily(clo, slo, now + 86400)
        assert PR.quarreling(slo, hi), "喧嘩から 2 日たつまでは和解しない"
        aa = app.relation(lo, hi)["affinity"]
        PR.daily(clo, slo, now + 3 * 86400)
        assert not PR.quarreling(slo, hi) and not PR.quarreling(shi, lo), "和解で二人とも喧嘩の印が消える"
        assert app.relation(lo, hi)["affinity"] > aa + 2
        P.MEND_P = m0
        assert make(), "和解すれば, また会う"
        print("喧嘩と和解 OK")

        # ---- 8. 喧嘩の起きやすさは好意の高低で変わらない
        for aff in (35, 90):
            setrel(A, X, aff)
            setrel(X, A, aff)
            P.QUARREL_P = q0
            assert abs(PR.quarrel_p(lo, hi, now) - PR.quarrel_p(lo, hi, now)) < 1e-9
        setrel(A, X, 35)
        setrel(X, A, 35)
        p35 = PR.quarrel_p(lo, hi, now)
        setrel(A, X, 90)
        setrel(X, A, 90)
        assert abs(PR.quarrel_p(lo, hi, now) - p35) < 1e-9, "喧嘩の起きやすさは好意で一方向に動かさない"
        print("喧嘩の起きやすさが好意に依らない OK")

        # ---- 9. あなたに見える道
        clear()
        setrel(A, X, 70)
        setrel(X, A, 70)
        xs = make()
        x = next(y for y in xs if not y.get("home") and not y.get("at"))     # 外で会う予定 (家で会う予定は外で見かけない. A85)
        xh = next((y for y in xs if y.get("home") or y.get("at")), None)
        if xh is not None:
            assert C.spot_here(clo, slo, xh["place"], xh["t0"] + 60) is None, "家で会っている二人は外で見かけない"
        nm = app.chars[hi]["name"]
        assert C.who_word(clo, slo, x) == nm, "断る理由に相手の名前"
        assert C.learn(clo, slo, x["pid"], "decline", now) is None, "約束があると聞いただけでは仲は分からない"
        assert C.spot_here(clo, slo, x["place"], x["t0"] + 60) is x
        t_old = dict(CM.TELL_P)
        for k in CM.TELL_P:
            CM.TELL_P[k] = 1.0
        key, ex = C.tell(clo, slo, x["t1"] + 600, "talk")
        assert key in ("circle_told", "circle_told_uneasy") and ex["who"] == nm, (key, ex)
        assert slo["peers"][hi]["feel"] == app.peers.feel(lo, hi), "会った話から二人の仲を知る"
        CM.TELL_P.update(t_old)
        line = app.chat.line(clo, key, ex)
        assert nm in line, line
        C.rec(clo, slo)["talk"] = {"why": "fight", "t": now, "pid": "c:" + hi}
        assert C.confide(clo, slo, now + 60) == ("fight", nm), "喧嘩の愚痴に相手の名前"
        assert slo["peers"][hi]["via"] == "fight"
        res = app.street._spot(lo, x, x["place"], None, x["t0"] + 60)
        assert app.chars[lo]["name"] in res["text"] and nm in res["text"], res["text"]
        print("見える道: 断る理由・会った話・喧嘩の愚痴・ばったり OK")

        # ---- 10. 日締めを二度・開き直し
        clear()
        t = now
        C.rec(clo, slo)["made_to"] = ""
        for i in range(40):                         # 組の予定ができるまで日を進める (日ごとに二度ずつ日締め)
            C.daily(clo, slo, t)
            n1 = len(C.rec(clo, slo)["plans"])
            C.daily(clo, slo, t)
            C.daily(clo, slo, t + 600)
            assert len(C.rec(clo, slo)["plans"]) == n1, "同じ日の日締めを二度しても二重にならない"
            if any(x.get("pair") for x in C.rec(clo, slo)["plans"]):
                break
            t += 86400
        keys = [x["pair"] for x in C.rec(clo, slo)["plans"] if x.get("pair")]
        assert keys and len(keys) == len(set(keys)), keys
        assert sorted(keys) == sorted(x["pair"] for x in C.rec(chi, shi)["plans"] if x.get("pair")), "二人の写しがそろう"
        app.save_state(lo)
        app.save_state(hi)
        pl = [x["pair"] for x in C.rec(clo, slo)["plans"] if x.get("pair")]
        app2 = engine.App()
        s2 = app2.state(lo)
        assert [x["pair"] for x in s2["circle"]["plans"] if x.get("pair")] == pl, "開き直しても予定が残る"
        print("日締めを二度・開き直し OK (組の予定 %d 件)" % len(pl))

        # ---- 11. 長く回す: 好意が張り付かない
        P.PAIR_WEEK = w0
        P.QUARREL_P = q0
        clear()
        for s_ in (slo, shi):                        # 前の段の喧嘩で残った機嫌・ストレスを戻す (ふだんの状態で回す)
            s_["params"].update(mood=60.0, stress=20.0)
        ends = []
        for start in (20, 50, 85):
            for seed in range(3):
                random.seed(seed)
                setrel(A, X, start)
                setrel(X, A, start)
                slo.pop("pair", None)
                shi.pop("pair", None)
                t = now
                for day in range(730):
                    t += 86400
                    for s_ in (slo, shi):                # 日々の暮らしで機嫌・ストレスは戻る (ここでは life.step を回さないので, ふだんの値に戻す)
                        s_["params"].update(mood=60.0, stress=20.0)
                    PR.daily(clo, slo, t)
                    PR.daily(chi, shi, t)
                    if PR.quarreling(slo, hi) or PR.quarreling(shi, lo):
                        continue
                    if random.random() < min(0.6, PR.week(lo, hi) / 7.0):
                        x = {"t0": t, "t1": t + 7200, "pid": "c:" + hi, "pair": "%s|%s|%d" % (lo, hi, t)}
                        PR.after(clo, slo, x, t + 7300)
                        PR.after(chi, shi, dict(x, pid="c:" + lo, q=x["q"]), t + 7300)
                ends.append((start, round(app.relation(lo, hi)["affinity"], 1), round(app.relation(hi, lo)["affinity"], 1)))
        assert all(3 < a < 97 and 3 < b < 97 for _, a, b in ends), ends
        for s0 in (50, 85):
            m = sum(a + b for st0, a, b in ends if st0 == s0) / 6.0
            assert abs(m - s0) < 8, ("平均がほぼ動かない (初めの値の近く)", s0, m, ends)
        print("長く回す (2 年): %s OK" % ends)
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
