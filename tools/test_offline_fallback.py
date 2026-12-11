"""予定を組んでいない日の, 閉じていた間の仕事 (core/offline.py の _plan_blocks / _gap_blocks) と,
日記の組み立て (core/solo.py の day_mine / _template).

- 未指定時コマンドがあっても, 予定を組んでいない日は行動パターンどおり (仕事をして給料が入る). 予定を組んだ日も, 勤めの時間は仕事.
- 日記: 始めたときの一行・同じ一行の重複を出さない, 文の途中で切らない, 閉じていた間のまとめはそれぞれの日に.

    python tools/test_offline_fallback.py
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


def at(d, hm):
    return datetime.strptime("%s %s" % (d.strftime("%Y-%m-%d"), hm), "%Y-%m-%d %H:%M").timestamp()


def main():
    random.seed(3)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        random.seed(5)                   # 体調しだいの早退など, くじで流れが変わらないように
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("取りこぼし")
        P, O, L, S = app.planner, app.offline, app.life, app.solo
        # 体調のくじ (崩す・早退) で仕事の流れが変わらないように, 崩さないことにする (体調は tools/test_health.py で見る).
        # 乱数の種だけでは, 流した日付・時刻で道筋が変わって, まれに早退していた (残件 F5)
        app.body.risk = lambda t: (0.0, {})
        app.body.rec()["health"].update(level=0, since=None)
        ps = L.player_state()
        now = time.time()
        today = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0)
        P.rec()["fallback"] = [{"do": "practice", "skill": "cook"}]
        assert P.active()

        # ---- 1. 予定を組んでいない日: 未指定時コマンドがあっても, 行動パターンの仕事をする (給料が入る)
        wd = next(today + timedelta(days=i) for i in range(1, 8) if (today + timedelta(days=i)).weekday() < 5)
        ps["stamina"] = 100
        m0 = ps["money"]
        rep = O.simulate(at(wd, "07:00"), at(wd, "20:00"))
        works = [x for x in rep["timeline"] if x["do"] == "work"]
        assert works and rep["works"] and sum(w["pay"] for w in rep["works"]) > 0, ([x["label"] for x in rep["timeline"]], rep["works"], works, app.body.rec().get("health"))
        assert any(x["n"] == "給料" for x in app.kakeibo.rec()["raw"]), [(x["n"], x["a"]) for x in app.kakeibo.rec()["raw"]]
        assert not any(x["do"] == "practice" for x in rep["timeline"]), "予定の無い日に未指定時コマンドで埋まった"
        print("予定を組んでいない日: OK |", " / ".join(x["text"][:20] for x in works))

        # ---- 2. 予定を組んだ日: 勤めの時間は仕事. それ以外の空き時間は未指定時コマンド
        wd2 = next(wd + timedelta(days=i) for i in range(1, 8) if (wd + timedelta(days=i)).weekday() < 5)
        P.rec()["items"] = [{"id": "p1", "date": wd2.strftime("%Y-%m-%d"), "at": "21:00", "do": "rest"}]
        ps["stamina"] = 100
        rep = O.simulate(at(wd2, "06:30"), at(wd2, "22:00"))
        dos = [x["do"] for x in rep["timeline"]]
        assert "work" in dos and "practice" in dos, dos
        sick = next((w for w in rep["works"] if w.get("sick")), None)
        if sick:      # 体調のくじで早退した (以前はここで落ちていた: 残件 F5). そのあとは仕事にも研鑽にも行かず, 家で休む
            after = [x["do"] for x in rep["timeline"] if x["t"] >= sick["end"] and datetime.fromtimestamp(x["t"]).hour < 21]
            assert after and set(after) <= {"move", "rest"} and after.count("move") <= 1, dos
        elif any("急な用事" in n for w in rep["works"] for n in w.get("notes") or []):
            # 元気でもまれに (3%) 急な用事で抜ける (core/offline.py _work). その日の残りの勤めはふだんどおり: 抜けたあとも仕事がある
            w0 = next(w for w in rep["works"] if any("急な用事" in n for n in w.get("notes") or []))
            assert any(x["do"] == "work" and x["t"] > w0["end"] for x in rep["timeline"]), dos
        else:
            assert all(x["do"] == "work" for x in rep["timeline"] if 10 <= datetime.fromtimestamp(x["t"]).hour < 12), dos
        P.rec()["items"] = []
        print("予定を組んだ日: OK |", dos)

        # ---- 3. 閉じていた間のまとめ (日記の振り分けに使う)
        past = [today - timedelta(days=i) for i in range(2, 20)]
        w1, w2, w3 = [d for d in past if d.weekday() < 5][:3]
        sat = next(d for d in past if d.weekday() == 5 and d - timedelta(days=1) not in (w1, w2, w3))   # 前の日が上の平日と重ならない土曜 (重なると日記の確かめが実行した日しだいで落ちた)

        def summary(d, parts, t_end):
            txt = "画面を閉じていたあいだ: " + "／".join("%s %s〜%s %s" % (d.strftime("%m/%d"), a, b, x) for a, b, x in parts)
            return S.note("offline", txt, t_end)
        prac = "16時間ほど料理の練習をした。料理が少し伸びた"
        summary(w1, [("07:00", "23:00", prac)], at(w1, "23:30"))
        S.note("practice", prac, at(w1, "23:00"), hours=16.0)                 # その結果の一行 (閉じていた間に残ったもの)
        summary(w2, [("07:00", "23:00", prac)], at(w2, "23:30"))
        L.ledger(at(w2, "18:30"), 7000, "income", "給料")                     # この日は仕事をしていた: 払わない
        summary(w3, [("09:00", "18:00", "仕事（7,000円）")], at(w3, "23:30"))  # 仕事をしていた
        summary(sat, [("07:00", "23:00", prac)], at(sat, "23:30"))           # 休みの日 (行動パターンに仕事が無い)

        # ---- 4. 日記: 閉じていた間のまとめは, それぞれの日に (仕事の日は仕事, 休みの日の練習はその日に)
        d1 = S.write_diary(w3.strftime("%Y-%m-%d"), regen=True)["text"]
        assert "仕事" in d1, d1
        ds = S.write_diary(sat.strftime("%Y-%m-%d"), regen=True)["text"]
        assert "料理の練習" in ds, ds
        # まとめは戻った日の記録だが, 中身は前の日の出来事
        S.note("offline", "画面を閉じていたあいだ: %s 19:00〜20:00 1時間ほど商店街で一人で買い物をした。買うものリストの品は見つからず" %
               w2.strftime("%m/%d"), at(w2, "23:59") + 8 * 3600)
        d2 = S.write_diary(w2.strftime("%Y-%m-%d"), regen=True)["text"]
        assert "商店街" in d2, d2
        d2n = S.write_diary((w2 + timedelta(days=1)).strftime("%Y-%m-%d"), regen=True)["text"]
        assert "商店街" not in d2n, d2n
        print("日記の振り分け: OK |", d1.replace("\n", " ")[:80])

        # ---- 5. 日記: 始めたときの一行・同じ一行の重複を出さない. 文の途中で切らない
        t = time.time() - 3600
        S.note("practice", "料理の練習を始めた", t)
        S.note("practice", "35分ほど料理の練習をした。料理が少し伸びた", t + 2100, hours=0.58)
        S.note("back", "35分ほど料理の練習をした。料理が少し伸びた", t + 2101)
        S.note("kakeibo", "家計簿をつけた（4日分）。日が空いていたので、何日か前の分はうろ覚えで、ところどころ抜けているかもしれない", t + 2400)
        txt = S.write_diary()["text"]
        assert txt.count("35分ほど料理の練習をした") == 1 and "始めた" not in txt, txt
        assert "何日か前の分は／" not in txt and "何日か前の分は\n" not in txt and not txt.rstrip().endswith("何日か前の分は"), txt
        assert "家計簿をつけた（4日分）" in txt, txt
        print("日記の重複・切れ: OK |", txt.replace("\n", " "))

        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
