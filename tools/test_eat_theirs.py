"""相手の家で, 買ってきたもの・カバンのお弁当を食べる (core/body.py の at_theirs / eat_item / eat_stock): 一時データ, 画像生成なし.

確かめること:
1. 家: 今までどおり食べられる (食べ終えるまで食事中). 画面の theirs は False.
2. 相手の家 (遊びに行っている): 画面の theirs が True で, 買ってきたものが並ぶ. 食べられて数が減る. 食事中の枠は作らない.
   カバンのお弁当も食べられる (以前は「いまはお弁当を広げられません」で断られていた).
3. 外で会っている (相手の家でも自分の家でもない): 買ってきたものは今までどおり「家で食べます」で断る. theirs は False.
4. 「画面で押せる = 本当にできる」: theirs と items があるときだけ食べる口が出る, をサーバーの判定と突き合わせる.

重さ: App を 1 回作るだけ. 10 秒ほどの見込み.

    python tools/test_eat_theirs.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, store  # noqa: E402
from core import body as body_mod  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(3)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("相手の家で食べる")
        B, Y, I = app.bonds, app.body, app.items
        cid = app.settings["active_character"]
        B.set_stage(cid, "visit", time.time() - 86400 * 40)
        app.set_params({"affection": 70, "trust": 60, "mood": 60}, cid)

        # ---- 1. 家
        now = time.time()
        I.add("cup_noodle", 2)
        I.add("bento", 1)
        v = Y.view(now)
        assert v["home"] and not v["theirs"], v
        r = Y.eat("item", "cup_noodle", now)
        assert I.count("cup_noodle") == 1, I.count("cup_noodle")
        print("家:", r["text"])
        app.presence.declare("here", now)
        app.presence.rec().pop("solo", None)
        # カバンのお弁当を 1 つ作っておく (家でしか詰められない)
        did = body_mod.DISHES[0][0]
        e = Y.stock_add(did, now, 0.7, False, [[], []])
        Y.stock_bag(e["sid"], put=True)
        # 家の物 (カップ麺 1・お弁当 1) は家に置いたまま. 相手の家には袋に入れて持っていく形にする
        ps = I.ps()
        for iid in ("cup_noodle", "bento"):
            n = ps["items"].pop(iid, 0)
            ps["bag_bought"][iid] = n
            lots = ps.get("lots") or {}
            if iid in (lots.get("items") or {}):
                lots.setdefault("bag_bought", {})[iid] = lots["items"].pop(iid)

        # ---- 2. 相手の家
        now = time.time()
        B.start(cid, "visit", now - 600)
        B.with_rec()["until"] = now + 3 * 3600
        assert not Y.at_home(now) and Y.at_theirs(now), (Y.at_home(now), Y.at_theirs(now))
        v = Y.view(now)
        names = {x["id"]: x["count"] for x in v["items"]}
        assert v["theirs"] and names.get("cup_noodle") == 1 and names.get("bento") == 1, (v["theirs"], names)
        busy0 = app.presence.rec().get("mode")
        r = Y.eat("item", "cup_noodle", now)
        assert I.count("cup_noodle") == 0, I.count("cup_noodle")
        assert not app.presence.rec().get("solo"), "相手の家で食事中の枠を作った"
        assert app.presence.rec().get("mode") == busy0, (busy0, app.presence.rec().get("mode"))
        print("相手の家 (買ってきたもの):", r["text"])
        r = Y.eat("stock", e["sid"], now + 60)
        assert int(Y.stock_find(e["sid"]).get("bag", 0)) == 0
        print("相手の家 (カバンのお弁当):", r["text"])
        try:
            Y.eat("item", "cup_noodle", now + 120)
            raise AssertionError("持っていない物を食べられた")
        except ValueError as ex:
            assert "持っていません" in str(ex), ex

        # ---- 3. 外で会っている
        B.end(go_home=False)
        now = time.time()
        B.start(cid, "meet", now - 600)
        B.with_rec()["until"] = now + 3600
        assert not Y.at_theirs(now)
        v = Y.view(now)
        assert not v["theirs"] and not v["home"], v
        try:
            Y.eat("item", "bento", now)
            raise AssertionError("外で会っている途中に買ってきたものを食べられた")
        except ValueError as ex:
            assert "家で食べます" in str(ex), ex

        # ---- 4. 画面で押せる = 本当にできる
        for mode in ("visit", "meet"):
            B.end(go_home=False)
            now = time.time()
            B.start(cid, mode, now - 600)
            B.with_rec()["until"] = now + 3600
            v = Y.view(now)
            shown = (v["home"] or v["theirs"]) and bool(v["items"])
            try:
                Y.eat_item("bento", now)
                ok = True
            except ValueError:
                ok = False
            assert shown == ok, (mode, shown, ok)
            if ok:
                I.add("bento", 1)
        print("OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
