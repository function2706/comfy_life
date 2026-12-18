"""緊急パッチ (core/patches.py) と, 更新 (core/update.py) での扱いの確かめ.

- 当てる: 対象だけ直す・記録する・ファイルを消す. 二度目は何もしない
- 対象が無い (None): 消さず, 記録もせず, 次の起動でまた見る
- 期限を過ぎた: 当てずに記録して消す
- 例外: 消さず, 記録もせず, server.log にエラー
- 当てたことがあるのに戻ってきた (更新の前に戻した): 当てずに消すだけ
- 更新: 当てて消したパッチは「書き換え」とみなさず, 取り込む前に戻す. ほかの書き換えがあれば今までどおり取り込まない
- 同じ名前 (patches/patch.py) で上書きしても, ID ごとに一度だけ当たる

    python tools/test_patches.py
"""
import os
import shutil
import sys
import tempfile
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
TMP = tempfile.mkdtemp(prefix="kurashi_patch_")
os.environ["KURASHI_DATA"] = os.path.join(TMP, "data")
os.makedirs(os.environ["KURASHI_DATA"])

from core import patches, store, update  # noqa: E402

PDIR = os.path.join(TMP, "patches")
os.makedirs(PDIR)
patches.DIR = PDIR


def put(name, body):
    p = os.path.join(PDIR, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(body)
    return p


def state(wid, cid, day):
    p = store.dpath("worlds", wid, "state", cid + ".json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    store.save(p, {"params": {}, "forfeit": {"owed": [], "tickets": {}, "day": day}})
    return p


def main():
    try:
        # ---------------------------------------------------------------- 同じ名前 (patch.py) で上書きしても, ID ごとに一度だけ当たる
        body = 'ID = "%s"\nDESC = "x"\ndef apply(ctx):\n    n = ctx.store.load(ctx.store.dpath("n.json"), 0) or 0\n    ctx.store.save(ctx.store.dpath("n.json"), n + 1)\n    return "当てた"\n'
        f = put("patch.py", body % "p1")
        assert patches.run() == [("p1", "当てた")] and os.path.exists(f) and "p1" in patches.record(), "当てたら記録する (ファイルは消さない)"
        assert patches.run() == [] and store.load(store.dpath("n.json")) == 1, "二度目は当てない"
        put("patch.py", body % "p2")
        assert patches.run() == [("p2", "当てた")] and store.load(store.dpath("n.json")) == 2, "上書きした次のパッチは当たる"
        os.remove(f)
        print("同じ名前で上書き: OK")

        # ---------------------------------------------------------------- 対象が無い・期限・例外
        g = put("a_none.py", 'ID = "a_none"\nDESC = "x"\ndef apply(ctx):\n    return None\n')
        assert patches.run() == [] and os.path.exists(g) and "a_none" not in patches.record(), "対象が無ければ残す"
        os.remove(g)
        g = put("b_old.py", 'ID = "b_old"\nDESC = "x"\nUNTIL = 1\ndef apply(ctx):\n    raise AssertionError("当てない")\n')
        assert patches.run() == [("b_old", "期限を過ぎたので当てなかった")] and os.path.exists(g)
        g = put("c_err.py", 'ID = "c_err"\nDESC = "x"\ndef apply(ctx):\n    raise ValueError("こわれた")\n')
        assert patches.run() == [] and os.path.exists(g) and "c_err" not in patches.record(), "例外なら残す"
        assert "c_err.py を当てられませんでした" in open(store.dpath("server.log"), encoding="utf-8").read()
        os.remove(g)
        put("_skip.py", 'raise SystemExit("読まない")\n')
        g = put("d_ok.py", 'ID = "d_ok"\nDESC = "x"\ndef apply(ctx):\n    ctx.log("w=%s" % ",".join(ctx.worlds()))\n    return "済"\n')
        assert patches.run() == [("d_ok", "済")] and os.path.exists(g)
        assert "w=" in open(store.dpath("server.log"), encoding="utf-8").read()
        print("対象なし・期限・例外: OK")

        # ---------------------------------------------------------------- 11/28 のパッチ (F21: モール前に置かれた自転車を家に戻す)
        real = os.path.join(BASE, "patches", "patch.py")
        if os.path.exists(real) and "20261128_bike_home" in open(real, encoding="utf-8").read():
            for f in os.listdir(PDIR):
                os.remove(os.path.join(PDIR, f))
            shutil.copy(real, os.path.join(PDIR, "patch.py"))
            gp = lambda w: store.dpath("worlds", w, "geo.json")  # noqa: E731
            os.makedirs(os.path.dirname(gp("wb1")), exist_ok=True)
            os.makedirs(os.path.dirname(gp("wb2")), exist_ok=True)
            store.save(gp("wb1"), {"pts": {}, "veh": {"bicycle": "st:mall", "car": "st:mall"}})
            store.save(gp("wb2"), {"pts": {}, "veh": {"bicycle": "station"}})
            assert patches.run() == [("20261128_bike_home", "家に戻した（1 件）")]
            assert store.load(gp("wb1"))["veh"] == {"bicycle": "home:me", "car": "st:mall"}
            assert store.load(gp("wb2"))["veh"] == {"bicycle": "station"}, "ほかの所に置いた自転車は触らない"
            assert patches.run() == [], "二度は当てない"
            print("11/28 のパッチ: OK | モール前の自転車だけ家に戻す・一度だけ")
        if os.path.exists(real) and "20261129_nue_outing_back" in open(real, encoding="utf-8").read():
            # 11/29: 13:21 に黙って解散したぬえとの買い物を, ブティックで一緒にいる形に戻す (歩いて帰る途中 / もう家に着いた)
            for f in os.listdir(PDIR):
                os.remove(os.path.join(PDIR, f))
            shutil.copy(real, os.path.join(PDIR, "patch.py"))
            pp = lambda w: store.dpath("worlds", w, "player.json")  # noqa: E731
            sp = lambda w: store.dpath("worlds", w, "state", "hina.json")  # noqa: E731
            solo = {"kind": "out", "skill": None, "t": 1795926070.8847373, "parted": True}
            cases = {"wo1": ({"mode": "out", "solo": dict(solo), "place": "town", "pos": "town", "with": None,
                              "travel": {"from": "town", "to": "home:me"}, "beat": 1}, 1795925256.716205),
                     "wo2": ({"mode": "none", "last_left": {"solo": dict(solo)}, "with": None, "beat": 1}, 1795925256.716205),
                     "wo3": ({"mode": "out", "solo": dict(solo), "with": None}, 1795926500.0),          # あのあと話した: 触らない
                     "wo4": ({"mode": "none", "last_left": {"solo": dict(solo, t=1795000000.0)}, "with": None}, 1795925256.716205)}
            for w, (pr, li) in cases.items():
                os.makedirs(os.path.dirname(sp(w)), exist_ok=True)
                store.save(pp(w), {"presence": pr})
                store.save(sp(w), {"params": {}, "override": None, "last_interaction": li})
            t0 = time.time()
            assert patches.run() == [("20261129_nue_outing_back", "ブティックで一緒にいる形に戻した（あと 30 分）")]
            p1, s1 = store.load(pp("wo1"))["presence"], store.load(sp("wo1"))
            assert p1["mode"] == "none" and p1["with"]["cid"] == "hina" and p1["with"]["mode"] == "meet" and p1["beat"] >= t0, p1
            assert not any(k in p1 for k in ("travel", "solo", "place", "pos")), p1
            ov = s1["override"]
            assert ov["place"] == "boutique" and ov["outing"] and 1790 < ov["until"] - t0 < 1810, ov
            assert all(store.load(pp(w))["presence"].get("with") is None for w in ("wo2", "wo3", "wo4")), "一つのワールドだけ"
            os.remove(store.dpath("patches.json"))
            for f in os.listdir(PDIR):
                os.remove(os.path.join(PDIR, f))
            shutil.copy(real, os.path.join(PDIR, "patch.py"))
            store.save(pp("wo1"), {"presence": {"mode": "none", "with": None}})
            assert patches.run() and store.load(pp("wo2"))["presence"]["with"]["cid"] == "hina", "家に着いたあとでも戻す"
            assert store.load(pp("wo3"))["presence"].get("with") is None and store.load(pp("wo4"))["presence"].get("with") is None,                 "あとで話した / 別の解散は触らない"
            assert patches.run() == [], "二度は当てない"
            print("11/29 のパッチ: OK | 帰り道でも家でもブティックに戻す（あと 30 分）・あとで話していたら触らない・一度だけ")
        if os.path.exists(real) and "20261129_undo_leave_c036592b9" in open(real, encoding="utf-8").read():
            # 11/29 19:44: 「またね」で解散したレミリアを, あなたの家に遊びに来ている形に戻す (残っていた時間ぶん). 家にいない・誰かといるなら待つ
            for f in os.listdir(PDIR):
                os.remove(os.path.join(PDIR, f))
            if os.path.exists(store.dpath("patches.json")):
                os.remove(store.dpath("patches.json"))
            shutil.copy(real, os.path.join(PDIR, "patch.py"))
            at = patches._load(real).UNTIL - 3600   # 期限 (11/30 03:00) の前として流す (流す日に左右されない)
            c = "c036592b9"
            pp = lambda w: store.dpath("worlds", w, "player.json")  # noqa: E731
            sp = lambda w: store.dpath("worlds", w, "state", c + ".json")  # noqa: E731
            lp = lambda w: store.dpath("worlds", w, "log", c + ".json")  # noqa: E731
            for w in (os.listdir(store.dpath("worlds")) if os.path.isdir(store.dpath("worlds")) else []):
                shutil.rmtree(store.dpath("worlds", w))
            os.makedirs(os.path.dirname(sp("wl")), exist_ok=True)
            os.makedirs(os.path.dirname(lp("wl")), exist_ok=True)
            store.save(pp("wl"), {"presence": {"mode": "out", "with": None}, "bonds": {c: {"stage": "visit"}}})
            store.save(sp("wl"), {"params": {}, "override": None})
            store.save(lp("wl"), [{"id": "x1", "action": "look"}, {"id": "b334456b1dd3", "action": "go_leave"}, {"id": "x2", "action": "_chat"}])
            assert patches.run(now=at) == [], "出かけている: まだ当てない"
            store.save(pp("wl"), {"presence": {"mode": "none", "with": None}, "bonds": {c: {"stage": "visit"}}})
            t0 = time.time()
            r = patches.run(now=at)
            assert r and r[0][0] == "20261129_undo_leave_c036592b9", r
            w1 = store.load(pp("wl"))["presence"]["with"]
            assert w1["cid"] == c and w1["mode"] == "guest" and 7800 < w1["until"] - t0 < 7920, w1
            assert store.load(sp("wl"))["override"]["activity"] == "guest"
            assert [e["id"] for e in store.load(lp("wl"))] == ["x1", "x2"]
            assert patches.run(now=at) == [], "二度は当てない"
            print("11/29 19:44 のパッチ: OK | 遊びに来ている形に戻す（残り 2 時間 11 分）・解散の記録を外す・出かけている間は待つ・一度だけ")
        if os.path.exists(real) and "20261218_bike_back_to_her_home" in open(real, encoding="utf-8").read():
            # 12/18 21:27: 着く前に引き返したコンビニに自転車が残った (移動の記録を捨てていた). 乗って行ったレミリアの家へ戻す.
            # どこにいても (歩いて出かけた・戻った) 戻す. あのあと自転車に乗った・いま乗っているなら触らない
            for f in os.listdir(PDIR):
                os.remove(os.path.join(PDIR, f))
            if os.path.exists(store.dpath("patches.json")):
                os.remove(store.dpath("patches.json"))
            shutil.copy(real, os.path.join(PDIR, "patch.py"))
            for w in (os.listdir(store.dpath("worlds")) if os.path.isdir(store.dpath("worlds")) else []):
                shutil.rmtree(store.dpath("worlds", w))
            at = patches._load(real).UNTIL - 3600
            T0 = patches._load(real).T0
            pp = lambda w: store.dpath("worlds", w, "player.json")  # noqa: E731
            gp = lambda w: store.dpath("worlds", w, "geo.json")  # noqa: E731
            lp = lambda w: store.dpath("worlds", w, "mylog.json")  # noqa: E731
            walk = {"from": "pt:1,1", "to": "home:c036592b9", "how": "walk", "dir": "home"}
            cases = {"wv1": ("convenience:6", walk, [{"t": T0 + 10, "text": "コンビニ（中島駅前店）へ出かけた"}]),
                     "wv5": ("convenience:6", None, [{"t": T0 - 10, "text": "自転車で向かった"}]),
                     "wv2": ("convenience:6", dict(walk, how="bike"), []),
                     "wv3": ("convenience:6", None, [{"t": T0 + 10, "text": "コンビニへ向かった（自転車で3分ほど）"}]),
                     "wv4": ("home:me", None, [])}
            for w, (veh, tr, lg) in cases.items():
                os.makedirs(os.path.dirname(pp(w)), exist_ok=True)
                store.save(pp(w), {"presence": {"mode": "out", "travel": tr} if tr else {"mode": "none"}})
                store.save(gp(w), {"pts": {}, "veh": {"bicycle": veh, "car": "convenience:6"}})
                store.save(lp(w), lg)
            assert patches.run(now=at) == [("20261218_bike_back_to_her_home", "自転車をレミリアの家へ戻した（2 件）")]
            for w in ("wv1", "wv5"):
                assert store.load(gp(w))["veh"] == {"bicycle": "home:c036592b9", "car": "convenience:6"}, w
            for w in ("wv2", "wv3", "wv4"):
                assert store.load(gp(w))["veh"]["bicycle"] == cases[w][0], "ほかの形は触らない: " + w
            assert patches.run(now=at) == [], "二度は当てない"
            print("12/18 21:27 のパッチ: OK | コンビニに残った自転車をレミリアの家へ（歩いて出かけた途中でも）・あのあと自転車に乗っていたら触らない・一度だけ")

        # ---------------------------------------------------------------- 更新での扱い (本物の git で)
        # 以前は git の出力全体を strip していて, status の 1 行目 " D patches/…" の行頭の空白が消え,
        # 当てて消したパッチを「書き換えたファイル: atches/…」として更新を止めていた (下の差し替えたテストでは見えなかった)
        import subprocess
        repo = os.path.join(TMP, "repo")
        os.makedirs(os.path.join(repo, "patches"))
        os.makedirs(os.path.join(repo, "core"))
        for rel in ("patches/20261121_yakyuken_phone_ban.py", "core/engine.py"):
            with open(os.path.join(repo, rel), "w", encoding="utf-8") as f:
                f.write("x = 1\n")
        g = lambda *a: subprocess.run(["git", "-C", repo] + list(a), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True)  # noqa: E731
        g("init", "-q")
        g("add", "-A")
        g("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "init")
        base0 = store.BASE
        store.BASE = repo
        try:
            os.remove(os.path.join(repo, "patches", "20261121_yakyuken_phone_ban.py"))
            assert update._status() == [(" D", "patches/20261121_yakyuken_phone_ban.py")], update._status()
            assert update.dirty() == [], update.dirty()
            with open(os.path.join(repo, "core", "engine.py"), "a", encoding="utf-8") as f:
                f.write("y = 2\n")
            assert update.dirty() == ["core/engine.py"], update.dirty()
        finally:
            store.BASE = base0
        print("更新 (本物の git): OK | 当てて消したパッチは書き換えに入れない・ほかの書き換えは入れる")

        # ---------------------------------------------------------------- 更新での扱い (取り込みの流れ)
        st = [(" D", "patches/20261121_yakyuken_phone_ban.py")]
        calls = []
        update._status = lambda: st
        update._git = lambda *a, **k: (calls.append(a), (True, ""))[1]
        update.version = lambda: {"commit": "x"}
        assert update.dirty() == [], "当てて消したパッチは書き換えに入れない"
        r = update.pull()
        assert r["ok"] and calls[0] == ("checkout", "--", "patches/20261121_yakyuken_phone_ban.py") and calls[1][0] == "pull", calls
        st[:] = [(" D", "patches/x.py"), (" M", "core/engine.py")]
        calls[:] = []
        assert update.dirty() == ["core/engine.py"]
        assert not update.pull()["ok"] and not calls, "ほかの書き換えがあれば取り込まない"
        st[:] = [(" M", "patches/x.py")]
        assert update.dirty() == ["patches/x.py"], "パッチを書き換えたのは書き換え"
        print("更新: OK")
        print("ALL OK")
    finally:
        shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    main()
