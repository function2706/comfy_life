"""相手の手を一手ずつ見せる途中の盤面 (core/games.py の FRAME_KINDS・_snap) の整合性.

ミニゲームの単独版 (tools/minigame_lab.py の Lab. 条件・セリフなし) で, 盤・ヨット・花札・トランプの各ゲームを
でたらめな手で最後まで何局か遊び, 操作ごとに確かめる:
- frame_id は操作ごとに前より大きい / 同じ盤面を見直しても (開き直し) 変わらない
- 途中の盤面は今の盤面と同じ形 (画面が同じ描き方で描ける)・JSON にできる・終わりの印 (over) は無い・説明 (cap) がある
- 見えないはずのものを見せない: 相手の手札 (ポーカー・ババ抜き・ダウト)・ディーラーの伏せ札 (めくる前)・神経衰弱の伏せた札
- 神経衰弱: 見える札 = 取った札 + めくっている札 (2 枚まで). あなたが揃えたあとに相手の前の番の札が出ない (12/05 の不具合)
- ババ抜き: 手札 2 つ + 捨て札 = 53 枚・重なりなし. 引いた札 / 相手が引く札は, 途中の盤面のあなたの手札にある
- 花札: 出した札は場にあり手札に無い・取る札は場にある. 札の数 (手札 + 相手 + 場 + 山 + 取り札 [+ 選んでいる札]) = 48
- ヨット: 相手の途中はサイコロ 5 つ・最後の盤面の役 = 入れた役・役を入れる前の盤面にはその役が無い
- 盤: 途中の盤面のマスの数は同じ・石 / コマは増えるだけ (リバーシは返るので数で見ない)
- 相手の手が無い操作 (ヨットで振る・神経衰弱の 1 枚目) の途中の盤面は空
- 相手が先手のとき, 始めた時点で途中の盤面がある
- 以前の版の途中の試合 (_frames・_frid が無い) も見られて続けられる

    python tools/test_frames.py
"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import minigame_lab as M  # noqa: E402

KINDS = ["connect4", "hex", "reversi", "yacht", "koikoi", "poker", "blackjack", "concentration", "oldmaid", "doubt"]
SLOT = {"connect4": "board", "hex": "board", "reversi": "board", "yacht": "yacht"}


def cur_of(lab):
    return lab.view()["games"]["current"]


def slot(kind):
    return SLOT.get(kind, "cards")


def pick_move(kind, cur):
    v = cur[slot(kind)]
    if kind == "connect4":
        cols = [c for c in range(v["w"]) if not v["cells"][(v["h"] - 1) * v["w"] + c]]
        return {"col": random.choice(cols)}
    if kind == "hex":
        return {"cell": random.choice([i for i, x in enumerate(v["cells"]) if not x])}
    if kind == "reversi":
        return {"cell": random.choice(v["legal"])}
    if kind == "yacht":
        if not v["dice"] or (v["rolls_left"] and random.random() < 0.5):
            return {"act": "roll", "hold": [random.random() < 0.4 for _ in range(5)]}
        return {"act": "score", "cat": random.choice(list(v["preview"]))}
    ph = v["phase"]
    if ph == "round_end":
        return {"act": "next"}
    if kind == "koikoi":
        if ph == "p_play":
            return {"act": "play", "card": random.choice(v["hand"])}
        if ph in ("p_choose_hand", "p_choose_draw"):
            return {"act": "target", "target": random.choice(v["targets"])}
        return {"act": random.choice(["koi", "stop"])}
    if kind == "poker":
        if ph == "exchange":
            return {"act": "exchange", "discard": random.sample(range(5), random.randint(0, 3))}
        return {"act": random.choice(["call", "raise"])}
    if kind == "blackjack":
        return {"act": random.choice(["hit", "stand"])}
    if kind == "concentration":
        if ph == "p_miss":
            return {"act": "ok"}
        closed = [i for i, f in enumerate(v["faces"]) if f is None]
        return {"act": "flip", "idx": random.choice(closed)}
    if kind == "oldmaid":
        return {"act": random.choice(["peek", "draw", "draw"]), "idx": random.randrange(v["her_count"])}
    if kind == "doubt":
        if ph == "p_judge":
            return {"act": random.choice(["doubt", "pass"])}
        return {"act": "play", "idx": random.sample(range(len(v["hand"])), min(len(v["hand"]), random.randint(1, 2)))}
    raise AssertionError(kind)


def check_frames(kind, cur, prev, mv, stats):
    fr = cur["frames"]
    final = cur[slot(kind)]
    json.dumps(fr, ensure_ascii=False)
    for f in fr:
        v = f["v"]
        assert isinstance(f["cap"], str) and f["cap"], f
        assert f["w"] > 0, f
        assert v.get("over") is None, (kind, f["cap"])
        miss = set(final) - set(v) - {"her_hand"}        # 相手の手札は勝負で開いたあとだけ (途中の盤面には無い)
        assert not miss, (kind, f["cap"], miss)
        stats["frames"] += 1
        if kind in ("poker", "oldmaid", "doubt"):
            assert not v.get("her_hand"), (kind, f["cap"], "相手の手札が見えている")
        if kind == "blackjack" and v["phase"] == "play":
            assert all(c == "??" for c in v["dealer"][1:]), v["dealer"]
        if kind == "concentration":
            up = v["up"]
            assert len(up) <= 2, up
            shown = {i for i, x in enumerate(v["faces"]) if x}
            assert shown == set(up) | {int(k) for k in v["taken"]}, (f["cap"], shown, up)
        if kind == "koikoi" and v["phase"] == "show":
            assert v["play"] in v["field"] and v["play"] not in v["hand"], f
            assert set(v["hl"]) <= set(v["field"]), f
        if kind == "oldmaid" and v["phase"] == "show":
            card = v.get("new") or v.get("taking")
            assert card in v["hand"], (f["cap"], card, v["hand"])
        if kind == "yacht":
            assert v["turn"] == "her" and len(v["dice"]) == 5 and all(1 <= x <= 6 for x in v["dice"]), v
        if kind in ("connect4", "hex", "reversi"):
            assert len(v["cells"]) == len(final["cells"])
    if kind == "yacht" and fr:
        assert fr[-1]["v"]["pick"] == final["her"]["cat"], (fr[-1]["v"]["pick"], final["her"])
        for f in fr[:-1]:
            assert final["her"]["cat"] not in f["v"]["sheet"]["a"], "役を入れる前の盤面に役がある"
        stats["yacht_turns"] += 1
    if kind in ("connect4", "hex") and fr:
        counts = [sum(1 for x in f["v"]["cells"] if x) for f in fr] + [sum(1 for x in final["cells"] if x)]
        assert counts == sorted(counts), counts
    # 相手の手が無い操作
    if kind == "yacht" and mv.get("act") == "roll":
        assert not fr, fr
    if kind == "concentration" and mv.get("act") == "flip" and prev and not prev["cards"]["up"]:
        assert not fr, [f["cap"] for f in fr]


def check_state(kind, cur, prev):
    v = cur[slot(kind)]
    if kind == "concentration":
        shown = {i for i, x in enumerate(v["faces"]) if x}
        assert shown == set(v["up"]) | {int(k) for k in v["taken"]}, (shown, v["up"])
    if kind == "oldmaid":
        # 手札と捨て札の数 (相手の手札は数だけ)
        pile = [c for x in v["pile"] for c in x["cards"]]
        assert len(pile) == len(set(pile)) and not set(pile) & set(v["hand"]), "捨て札が重なっている"
        assert len(v["hand"]) + v["her_count"] + len(pile) == 53, (len(v["hand"]), v["her_count"], len(pile))
        assert all(len(x["cards"]) == 2 and x["cards"][0][0] == x["cards"][1][0] for x in v["pile"]), v["pile"]
    if kind == "koikoi" and v["phase"] not in ("round_end",):
        caps = len(v["caps"]["p"]) + len(v["caps"]["a"])
        # 山から引いて選んでいる札は, どこにも入っていない (手札から出そうとしている札は手札に入ったまま)
        n = len(v["hand"]) + v["her_count"] + len(v["field"]) + v["deck"] + caps + (1 if v["phase"] == "p_choose_draw" else 0)
        assert n == 48, (n, v["phase"])


def play(lab, kind, stats):
    lab.call("start", {"game": kind})
    cur = cur_of(lab)
    assert cur and cur["kind"] == kind, cur
    check_frames(kind, cur, None, {}, stats)
    last_id = cur["frame_id"]
    prev = None
    for _ in range(3000):
        cur = cur_of(lab)
        if not cur:
            return "closed"
        v = cur[slot(kind)]
        if v.get("over") and (kind in SLOT or v.get("phase") != "round_end"):
            lab.call("quit", {})
            return v["over"]
        mv = pick_move(kind, cur)
        try:
            lab.call("move", mv)
        except ValueError as e:
            raise AssertionError("%s %s: %s" % (kind, mv, e))
        prev = cur
        cur = cur_of(lab)
        if not cur:
            return "closed"
        assert cur["frame_id"] > last_id, (kind, mv, cur["frame_id"], last_id)
        assert cur_of(lab)["frame_id"] == cur["frame_id"], "見直しで印が変わった"
        last_id = cur["frame_id"]
        check_frames(kind, cur, prev, mv, stats)
        check_state(kind, cur, prev)
        stats["moves"] += 1
    raise AssertionError("%s が終わらない" % kind)


def main():
    random.seed(5)
    M.LAB = lab = M.Lab()
    app = lab.app
    stats = {"frames": 0, "moves": 0, "yacht_turns": 0}
    for kind in KINDS:
        res = [play(lab, kind, stats) for _ in range(2)]
        print("%-13s %s" % (kind, res))
    print("操作 %d 回・途中の盤面 %d 枚・ヨットの相手の番 %d 回" % (stats["moves"], stats["frames"], stats["yacht_turns"]))
    assert stats["yacht_turns"] >= 10

    # 相手が先手: 始めた時点で途中の盤面がある
    for kind in ("reversi", "connect4", "hex", "yacht"):
        g = next(x for x in app.minigames if x["id"] == kind)
        old = g.get("first")
        g["first"] = "her"
        try:
            lab.call("start", {"game": kind})
            cur = cur_of(lab)
            assert cur["frames"], (kind, "先手の手が見えない")
            check_frames(kind, cur, None, {}, {"frames": 0, "yacht_turns": 0})
            lab.call("quit", {})
        finally:
            if old is None:
                g.pop("first", None)
            else:
                g["first"] = old
    print("相手が先手: OK")

    # 以前の版の途中の試合 (_frames・_frid が無い)
    for kind in ("concentration", "reversi", "yacht"):
        lab.call("start", {"game": kind})
        st = app.state(lab.cid)
        st["game"].pop("_frames", None)
        st["game"].pop("_frid", None)
        cur = cur_of(lab)
        assert cur["frames"] == [] and cur["frame_id"] == 0, cur["frame_id"]
        lab.call("move", pick_move(kind, cur))
        assert cur_of(lab)["frame_id"] > 0
        lab.call("quit", {})
    print("以前の版の途中の試合: OK")

    # 神経衰弱: あなたが揃えたあと, 相手の前の番の札は見えない (伏せてある)
    lab.call("start", {"game": "concentration"})
    st = app.state(lab.cid)
    d = st["game"]["cd"]
    cards = d["cards"]
    for _ in range(30):                                   # 相手に一度番を回す (はずれをわざと出す)
        closed = [i for i in range(len(cards)) if str(i) not in d["taken"]]
        a = closed[0]
        b = next(i for i in closed[1:] if cards[i][0] != cards[a][0])
        lab.call("move", {"act": "flip", "idx": a})
        lab.call("move", {"act": "flip", "idx": b})
        lab.call("move", {"act": "ok"})
        if d.get("her_steps") and not st["game"].get("over"):
            break
    assert d["her_steps"], "相手の番が回らない"
    closed = [i for i in range(len(cards)) if str(i) not in d["taken"]]
    a = closed[0]
    b = next(i for i in closed[1:] if cards[i][0] == cards[a][0])
    lab.call("move", {"act": "flip", "idx": a})
    assert d["her_steps"] == [], "めくり始めたら相手の前の番は消える"
    lab.call("move", {"act": "flip", "idx": b})
    v = cur_of(lab)["cards"]
    shown = {i for i, x in enumerate(v["faces"]) if x}
    assert shown == {int(k) for k in v["taken"]}, ("揃えたあとに取っていない札が見えている", shown)
    lab.call("quit", {})
    print("神経衰弱 (揃えたあと): OK")
    print("ALL OK")


if __name__ == "__main__":
    main()
