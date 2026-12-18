"""表情の優先 (F46. 一時データ, 画像生成なし).
- 好感度が高い (べた惚れの状態の層) だけでは笑顔の語が付かない (積み上がった気持ちで, その場の顔ではない)
- 反応 > 行動 > 状態: 上の層に表情の語 (組み込みの絵のプロンプト face.words) があれば, 下の層の表情の語を合成で外す
  (機嫌 80 で反応が pout → smile が入らない / 機嫌が低い層の neg の smile も外す / 反応が sad なら行動の smile も外す)
- 反応・行動に表情が無ければ, 機嫌の smile は残る (断られて描かない行動も「表情なし」)
- 照れの頬の赤さ (blush) は表情ではないので外さない
- 層の文そのものは変えない (🧩 で定義へ書き戻すため). 外した語は「除外」の印に出る
- 語の一覧は定義から引く (face.words を直すと判定も変わる)

    python tools/test_face_priority.py
"""
import datetime
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import engine, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def tags(s):
    return [t.strip().lower() for t in (s or "").split(",") if t.strip()]


def main():
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("表情")
        cid = app.settings["active_character"]
        app.bonds.set_stage(cid, "live")
        st = app.state(cid)
        char = app.char(cid)
        P = st["params"]
        now = datetime.datetime.now()

        def build(params, act=None, reaction=None):
            P.update({"affection": 50, "mood": 50, "health": 100, "heart": 0, "shyness": 0})
            P.update(params)
            return app.build_prompt(char, st, now, act, reaction)

        # 土台 (キャラ・場面・時間帯) に表情の語が無いこと: 以下の判定が状態の層だけを見ていることの前提
        words = set(tags(app.prompts.get("face.words")["pos"]))
        pos0, neg0, _ = build({})
        assert not (set(tags(pos0)) & words), pos0

        # ---- 1. 好感度 90・機嫌ふつう・反応なし: 笑顔の語が付かない
        pos, neg, parts = build({"affection": 90})
        st_parts = [p for p in parts if p["src"].startswith("状態: ")]
        assert any("loving gaze" in tags(p["pos"]) for p in st_parts), st_parts
        assert not (set(tags(pos)) & words), pos
        print("好感度 90: OK | 状態の層 %s / 笑顔の語なし" % [p["pos"] for p in st_parts])

        # ---- 2. 機嫌 80 で反応が pout: smile / happy / cheerful が入らない. 層の文は変えず, 除外に出る
        pos, neg, parts = build({"mood": 80}, reaction={"pos": "pout, looking away"})
        t = tags(pos)
        assert "pout" in t and not ({"smile", "happy", "cheerful"} & set(t)), pos
        good = next(p for p in parts if p["src"].startswith("状態: "))
        assert "smile" in tags(good["pos"]), good              # 層の文はそのまま (🧩)
        ex = [p for p in parts if p["src"] == "除外"]
        assert ex and all(w in ex[-1]["neg"] for w in ("smile", "happy", "cheerful")), ex
        assert "除外" not in neg and "表情" not in neg, neg
        print("機嫌 80 + 反応 pout: OK | %s" % ex[-1]["neg"])

        # ---- 3. 反応・行動に表情が無ければ機嫌の smile は残る
        pos, _, _ = build({"mood": 80}, act={"pos": "sitting, reading book", "name": "本を読む"})
        assert "smile" in tags(pos), pos
        pos, _, _ = build({"mood": 80}, reaction={"pos": "looking at viewer"})
        assert "smile" in tags(pos), pos
        # 断られて描かない行動 (pos が空) は表情なし
        pos, _, _ = build({"mood": 80}, act={"pos": "smile, holding cup", "name": "x"},
                          reaction={"override": True, "pos": "shaking head"})
        assert "smile" in tags(pos) and "holding cup" not in tags(pos), pos
        print("表情の無い反応・行動: OK | 機嫌の smile は残る")

        # ---- 4. 照れの blush は反応の表情があっても残る
        pos, _, _ = build({"mood": 80, "shyness": 65}, reaction={"pos": "pout, blush"})
        assert "blush" in tags(pos) and "smile" not in tags(pos), pos
        print("照れの blush: OK | 残る")

        # ---- 5. 機嫌が低い (neg に smile) で反応が笑顔: 状態の pout / frown と neg の smile を外す
        pos, neg, _ = build({"mood": 25}, reaction={"pos": "smile, happy"})
        assert "smile" in tags(pos) and not ({"pout", "frown", "annoyed"} & set(tags(pos))), pos
        assert "smile" not in tags(neg), neg
        # 反応の neg の smile は残す
        pos, neg, _ = build({"mood": 25}, reaction={"pos": "sad", "neg": "smile"})
        assert "smile" in tags(neg), neg
        print("機嫌 25 + 反応 smile: OK | 状態の pout・neg の smile を外す / 反応の neg は残す")

        # ---- 6. 反応 > 行動: 反応が sad なら行動の smile も外す. 反応に表情が無ければ行動が勝つ
        pos, _, _ = build({"mood": 80}, act={"pos": "smile, holding cup", "name": "x"}, reaction={"pos": "sad"})
        assert "sad" in tags(pos) and "smile" not in tags(pos) and "holding cup" in tags(pos), pos
        pos, _, _ = build({"mood": 20}, act={"pos": "smile, holding cup", "name": "x"})
        assert "smile" in tags(pos) and "pout" not in tags(pos), pos
        # 行動に添える層 (写メのポーズなど) も行動の層
        pos, _, _ = build({"mood": 80}, act={"pos": "selfie", "name": "x", "more": [{"src": "ポーズ", "pos": "pout, peace sign", "neg": ""}]})
        assert "pout" in tags(pos) and "smile" not in tags(pos), pos
        print("反応 > 行動 > 状態: OK")

        # ---- 7. 重み付きの語も同じ語として見る
        assert app._tag_core(" (Smile:1.2) ") == "smile"
        pos, _, _ = build({"mood": 80}, reaction={"pos": "(pout:1.2)"})
        assert "smile" not in tags(pos), pos
        print("重み付き: OK")

        # ---- 8. 語の一覧は定義から引く: face.words から sad を外すと, 反応 sad で機嫌の smile が残る
        it = app.prompts.item("face.words")
        app.prompts.set("face.words", ", ".join(w for w in tags(it["pos"]) if w != "sad"), it["neg"])
        pos, _, _ = build({"mood": 80}, reaction={"pos": "sad"})
        assert "smile" in tags(pos), pos
        print("定義から引く: OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL OK")


if __name__ == "__main__":
    main()
