"""麻雀・盤面ゲームの確認 (一時データディレクトリで実行, 画像生成なし).

    python tools/test_mahjong_board.py
"""
import os
import random
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import boardgames as BG  # noqa: E402
from core import engine, store  # noqa: E402
from core import mahjong as MJ  # noqa: E402


def T(s):
    """'123m456p789s11z' 形式 → 牌リスト (z: 1-7 = 東南西北白發中)."""
    out, num = [], []
    for ch in s:
        if ch.isdigit():
            num.append(int(ch))
        else:
            base = {"m": 0, "p": 9, "s": 18, "z": 27}[ch]
            out += [base + n - 1 for n in num]
            num = []
    return out


def names(res):
    return [n for n, _ in res["yaku"]] if res else None


def test_yaku():
    # 平和・断幺九 (両面 6-9p 待ちを 9p ではなく 6p で… → 345p678p? ここでは 67p に 8p)
    h = T("234m345p456s55s67p") + [9 + 7]
    r = MJ.evaluate(sorted(h), 9 + 7, False, False, 28, 27, [], [])
    assert "平和" in names(r) and "断幺九" in names(r), names(r)
    # 嵌張は平和にならない
    h = T("234m345p456s55s68p") + [9 + 6]
    assert "平和" not in names(MJ.evaluate(sorted(h), 9 + 6, False, False, 28, 27, [], []))
    # ロンの暗刻は三暗刻に数えない / ツモなら数える
    assert "三暗刻" not in (names(MJ.evaluate(sorted(T("111m222p333s456m99p")), 9 + 1, False, True, 28, 27, [], [])) or [])
    r = MJ.evaluate(sorted(T("111m222p333s99p34m") + [4]), 4, True, False, 28, 27, [], [])
    assert r and "三暗刻" in names(r), names(r)
    r = MJ.evaluate(sorted(T("111m222p333s99p55m") + [4]), 4, True, False, 28, 27, [], [])
    assert r["yakuman"] and names(r) == ["四暗刻"], names(r)
    # 役なしは和了れない / ドラだけでは和了れない
    assert MJ.evaluate(sorted(T("123m456p789s11z789m")), 8, False, False, 28, 27, [0, 1], []) is None
    # 役満
    assert MJ.evaluate(sorted(T("555666777z11p")+T("234m")), 3, False, False, 28, 27, [], [])["yakuman"]
    # ドラ
    r = MJ.evaluate(sorted(T("234m345p456s55s67p") + [16]), 16, True, True, 28, 27, [15], [])   # 7p 表示 → ドラ 8p
    assert ("ドラ", 1) in r["yaku"], r
    print("yaku: OK")


STATS = {"my_melds": 0, "her_melds": 0, "auto": 0, "both_riichi": 0, "p_win": 0, "a_win": 0, "draw": 0, "tenpai_open": 0}


def check_view(app, st):
    """画面に出る形: 相手の手は, 相手が和了ったときと流局で聴牌のときだけ. あなたが和了っても開かない (12/05 ユーザー)."""
    v = app.person_view()["games"]["current"]["mj4"]
    m = st["game"]["mj2"]
    assert v["duo"] and len(v["seats"]) == 2 and [s["pos"] for s in v["seats"]] == ["bottom", "top"], v["seats"]
    assert v["seats"][1]["count"] == len(m["hands"][1])
    r = v.get("result")
    if v["phase"] != "hand_end" or not r:
        assert not r, r
        return v
    wins = r.get("wins") or []
    if wins:
        assert all(w["winner"] == wins[0]["winner"] for w in wins)
        assert not r.get("open"), "和了の局に聴牌の手を開いている"
        if wins[0]["winner"] == 0:
            assert all(w["winner"] == 0 for w in wins), "あなたが和了ったのに相手の手が出ている"
    elif r.get("how") == "流局":
        tp = r.get("tenpai") or [False, False]
        assert [o["seat"] for o in r.get("open") or []] == ([1] if tp[1] else []), (r.get("open"), tp)
        if tp[1]:
            STATS["tenpai_open"] += 1
    return v


def play_mahjong(app, st, policy):
    app.games.start("mahjong")
    for _ in range(4000):
        g = st.get("game")
        if not g:
            return None
        m = g["mj2"]
        v = check_view(app, st)
        for stp in m.get("steps") or []:
            if stp.get("auto"):
                STATS["auto"] += 1
                assert stp["s"] == 0 and m["riichi"][0], stp
        if all(m["riichi"]):
            STATS["both_riichi"] += 1
        if m["phase"] == "hand_end":
            STATS["my_melds"] += len(m["melds"][0])
            STATS["her_melds"] += len(m["melds"][1])
            w = (m["result"].get("wins") or [{}])[0].get("winner")
            STATS["p_win" if w == 0 else "a_win" if w == 1 else "draw"] += 1
            over = g.get("over")
            app.games.move(payload={"act": "next"})
            if over:
                assert st.get("game") is None
                return over
        elif m["phase"] == "p_call":
            o = m["call_opts"]
            if o.get("ron"):
                app.games.move(payload={"act": "ron"})
            elif policy == "call" and (o["pon"] or o["chi"]):
                app.games.move(payload={"act": "pon" if o["pon"] else "chi", "idx": 0})
            else:
                app.games.move(payload={"act": "pass"})
        elif m.get("can_tsumo"):
            app.games.move(payload={"act": "tsumo"})
        elif m["riichi_tiles"] and policy in ("ai", "call"):
            app.games.move(payload={"act": "riichi", "tile": m["riichi_tiles"][0]})
        else:
            hand = m["hands"][0]
            forbid = m.get("forbid") or []
            if policy == "tsumogiri" and m["drawn"][0] is not None:
                t = m["drawn"][0]
            else:
                t = MJ.choose_discard(hand, MJ.to_counts(hand), forbid=forbid)
            app.games.move(payload={"act": "discard", "tile": t})
    raise AssertionError("麻雀が終わらない")


def test_migrate(app, st):
    """以前の版 (鳴きなし. game["mj"]) の途中の局: 同じ局の番号・親で配り直す. 脱いだ段・ライフはそのまま."""
    app.games.start("mahjong")
    g = st["game"]
    g.pop("mj2")
    g["stage"], g["lives"] = 1, 2
    g["mj"] = {"hand_no": 4, "dealer": "p", "phase": "p_turn", "hands": {"p": [0] * 13, "a": [1] * 13}}
    v = app.person_view()["games"]["current"]["mj4"]
    m = g["mj2"]
    assert "mj" not in g and m["hand_no"] == 4 and m["dealer"] == 0 and v["phase"] in ("p_turn", "p_call", "hand_end"), (m["hand_no"], m["dealer"])
    assert g["stage"] == 1 and g["lives"] == 2
    assert len(m["hands"][0]) + len(m["melds"][0]) * 3 >= 13
    app.games.quit()
    # 局の終わりで止まっていた: 結果の画面のまま. 「次の局へ」で次の局
    app.games.start("mahjong")
    g = st["game"]
    g.pop("mj2")
    g["mj"] = {"hand_no": 2, "dealer": "a", "phase": "hand_end", "hands": {"p": [], "a": []}, "result": {"winner": "p"}}
    app.games.move(payload={"act": "next"})
    assert st["game"]["mj2"]["hand_no"] == 3, st["game"]["mj2"]["hand_no"]
    app.games.quit()
    print("migrate: OK")


def play_board(app, st, gid):
    app.games.start(gid)
    for _ in range(200):
        g = st["game"]
        b = g["board"]
        if g.get("over"):
            res = g["over"]
            app.games.quit()
            return res
        if gid == "connect4":
            app.games.move(payload={"col": random.choice(BG.c4_moves(b))})
        elif gid == "hex":
            app.games.move(payload={"cell": random.choice([i for i, v in enumerate(b) if not v])})
        else:
            app.games.move(payload={"cell": random.choice(BG.rv_moves(b, BG.ME))})
    raise AssertionError("盤面ゲームが終わらない")


def main():
    test_yaku()
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    random.seed(7)
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        st = app.state("hina")
        st["override"] = {"activity": "relax", "label": "テスト", "location": "リビング", "until": 9e12}
        app.set_params({"affection": 80, "mood": 70, "sleepiness": 0})
        assert {"mahjong", "connect4", "hex", "reversi"} <= {g["id"] for g in app.minigames}

        results = [play_mahjong(app, st, "ai") for _ in range(3)]
        print("mahjong (AI的に打つ):", results)
        results = [play_mahjong(app, st, "call") for _ in range(3)]
        print("mahjong (鳴く):", results)
        results = [play_mahjong(app, st, "tsumogiri") for _ in range(2)]
        print("mahjong (ツモ切り):", results)
        print("  集計:", STATS)
        assert STATS["my_melds"] > 0, "あなたが鳴けていない"
        assert STATS["her_melds"] > 0, "相手が鳴いていない"
        assert STATS["auto"] > 0, "リーチ後の自動ツモ切りの印が無い"
        assert STATS["p_win"] and STATS["a_win"], STATS
        test_migrate(app, st)
        log = app.log("hina")
        print("  例:", [e["action_name"] + " " + e["text"] for e in log if "局" in e["action_name"]][-3:])
        for gid in ("connect4", "hex", "reversi"):
            res = [play_board(app, st, gid) for _ in range(3)]
            print("%s (ランダム相手):" % gid, res)
            assert res.count("lose") >= 2, "AI がランダム相手に負け越している"
        # コネクトフォー: 空の列に落としたコマは一番下 (行 0) に入る
        app.games.start("connect4")
        g = st["game"]
        app.games.move(payload={"col": 0})
        assert g["board"][0] == BG.ME, "一番下に落ちていない"
        assert g["last"][0] == 0 and len(g["last"]) == 2, g["last"]   # あなた → キャラ の順
        app.games.quit()

        # ヨット: 12 ラウンド最後まで, 役を順に埋める
        from core import yacht as YT
        for _ in range(2):
            app.games.start("yacht")
            for _ in range(40):
                g = st["game"]
                if g.get("over"):
                    break
                y = g["yt"]
                if y["rolls_left"] == 3 or (y["rolls_left"] and random.random() < 0.5):
                    app.games.move(payload={"act": "roll", "hold": [random.random() < 0.5 for _ in range(5)]})
                else:
                    cat = YT.choose_cat(y["dice"], y["sheet"]["p"])
                    r = app.games.move(payload={"act": "score", "cat": cat})
            y = st["game"]["yt"]
            assert len(y["sheet"]["p"]) == 12 and len(y["sheet"]["a"]) == 12, y["sheet"]
            print("yacht:", st["game"]["over"], YT.totals(y["sheet"]["p"])["total"], "対", YT.totals(y["sheet"]["a"])["total"],
                  "|", r["entry"]["text"])
            try:
                app.games.move(payload={"act": "roll"})
                raise AssertionError("終わった対局で振れてしまった")
            except ValueError:
                pass
            app.games.quit()

        v = app.person_view()["games"]
        assert v["current"] is None and len(v["list"]) >= 7
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
