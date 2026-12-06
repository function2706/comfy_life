"""脱衣でない勝負で「脱ぐ」話をしない (12/06).
麻雀・野球拳・ポーカーは, 罰ゲームを「脱ぐ」以外にしても始められる. そのとき始め・勝ち負けのセリフから脱ぐ話の文だけ外す
(games.unstrip). 脱衣の勝負ではそのまま. 確かめること:
  1. 既定・全性格 (と data/personas) のゲームのセリフで, 外したあとに「脱」が残らず, 空にもならない.
     「カードを一枚ずつ」のような脱衣と関係ない文は残る
  2. 本当に始めて, 罰が券の麻雀の始めのセリフに「脱」が出ない / 罰が脱ぐの麻雀では外さない. 一時データ. 数秒.

    python tools/test_nostrip.py
"""
import glob
import json
import os
import random
import re
import shutil
import sys
import tempfile
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from core import engine, store  # noqa: E402
from core.games import Games  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def texts():
    out = []
    for f in glob.glob(os.path.join(ROOT, "defaults", "personas", "*.json")) + glob.glob(os.path.join(ROOT, "data", "personas", "*.json")):
        d = json.load(open(f, encoding="utf-8"))
        for k, v in (d.get("lines") or {}).items():
            if k.startswith("mg.") and ".refuse." not in k:      # 断るセリフは既定の組み合わせ (脱衣) のときだけ
                out += [t for t in (v if isinstance(v, list) else [v]) if isinstance(t, str)]
    for g in json.load(open(os.path.join(ROOT, "defaults", "minigames.json"), encoding="utf-8")):
        for ev, ls in (g.get("lines") or {}).items():
            if ev != "refuse":
                out += [x.get("text", "") for x in ls]
    return out


def main():
    # ---- 1. 外し方
    U = Games.unstrip
    assert U("麻雀？ {fp}、けっこう打てるんだよっ！ ……脱ぐのはそっちかもね？") == "麻雀？ {fp}、けっこう打てるんだよっ！"
    assert U("いぇーい！ 勝ったー！ {call}、1枚だよっ！") == "いぇーい！ 勝ったー！"
    assert U("勝った。{call}、1枚。（指を1本立てて、じっと待っている）") == "勝った。（指を1本立てて、じっと待っている）"
    for keep in ("{her_hand}。{fp}の勝ち。（カードを一枚ずつ、静かに開いた）", "一枚ずつちゃんと覚えなきゃ。……{call}、昔から忘れっぽいよね。",
                 "{call}が大富豪。次局は2枚の交換ね。", "はい、革命。ずっと4枚そろうの待ってたんだ。"):
        assert U(keep) == keep, keep
    n = 0
    for t in texts():
        u = U(t)
        assert "脱" not in u, (t, u)
        if re.search("脱|枚", t):
            n += 1
            assert u.strip(" 　…。"), ("全部外れて空になる", t)
    print("外し方: OK | 脱・枚を含むセリフ %d 本" % n)

    # ---- 2. 本当に始める
    random.seed(3)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        cid = "hina"
        st = app.state(cid)
        st["override"] = {"activity": "relax", "label": "テスト", "location": "リビング", "until": 9e12}
        app.set_params({"affection": 95, "trust": 95, "mood": 80, "energy": 80, "shyness": 0}, cid)
        assert app.bonds.together(cid) and app.games.spot(cid)["private"], "二人きりの家で始める"
        app.forfeit.always = True
        seen = {True: 0, False: 0}
        for i in range(40):
            for strip in (False, True):
                st["game"] = None
                pens = ["strip"] if strip else ["ticket"]
                r = app.games.start("mahjong", cid, {"pens": pens, "form": "first", "n": 2})
                assert st.get("game"), r
                text = r["entry"]["text"]
                if strip:
                    seen[True] += "脱" in text
                else:
                    assert "脱" not in text, text
                    seen[False] += 1
                ctx = app.games._ctx(app.char(cid), st, datetime.now(), st["game"])
                assert ctx["strip"] is strip
        assert seen[True] > 0, "脱衣の勝負では脱ぐ話も出る"
        print("始める: OK | 脱衣の勝負で脱ぐ話 %d/40" % seen[True])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL OK")


if __name__ == "__main__":
    main()
