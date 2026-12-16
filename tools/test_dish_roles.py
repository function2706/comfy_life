"""献立の核・主役・脇 (S114 = A102) の確認 (一時データ, 画像生成なし).

- 核が無いと作れない / 主役は役割の合う食材で代えられる (名前は「牛丼（豚肉で）」) / 脇は省ける
- 代える・省くほど出来の係数が下がる。栄養とお腹は使った食材から (省けば減る)
- 画面の表示 (dishes) と実際に取り出す食材 (take) が一致する。足りない物は核・主役が missing、脇は missing_nice
- 相手が作るとき (cookby.pick) も同じ判定。代えた献立は腕前・高慢さで選びにくくなる
- 全献立 × 核なし / 主役を代える / 脇を省く の総当たり

    python tools/test_dish_roles.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import body as body_mod, cookby as cookby_mod, engine, store  # noqa: E402
from core.items import FOODS, KITCHEN, ROLES  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(11)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.items.ps()["items"].update({k: 1 for k in KITCHEN})
        app.save_settings({"auto_generate": False})
        B, I = app.body, app.items
        now = time.time()
        app.presence.rec()["beat"] = app.presence.rec()["input"] = now

        def set_items(have):
            I.ps()["items"] = dict({k: 1 for k in KITCHEN}, **have)

        def dish(did):
            return next(d for d in B.dishes() if d["id"] == did)

        # ---- 役割の表: 食材すべてに役割があり、献立の主役・脇の役割は誰かが持つ
        assert set(ROLES) == set(FOODS), set(FOODS) ^ set(ROLES)
        for did, _name, need, _diff, _genre, _mins in body_mod.DISHES:
            for slot in need:
                if slot[0] != "core":
                    assert any(body_mod.slot_fit(slot, i) > 0 for i in FOODS), (did, slot)
                    assert all(body_mod.slot_fit(slot, i) == 1.0 for i in body_mod.slot_want(slot)), (did, slot)

        # ---- 核が無いと作れない。主役・脇があっても駄目
        set_items({"pork": 2, "onion": 2})
        d = dish("gyudon")
        assert not d["ok"] and {m["buy"] for m in d["missing"]} == {"rice"}, d
        assert not B.can_make("gyudon")["ok"]

        # ---- 主役を代える: 牛肉が無くても豚肉で牛丼。名前は書き添え、係数は本来より下
        set_items({"rice": 2, "pork": 2, "onion": 2})
        d = dish("gyudon")
        assert d["ok"] and d["label"] == "牛丼（豚肉で）", d
        assert "主役は豚肉で" in d["summary"], d["summary"]
        full = body_mod.assess("gyudon", ["rice", "beef", "onion"])["factor"]
        swapped = body_mod.assess("gyudon", ["rice", "pork", "onion"])["factor"]
        assert swapped < full == 1.0, (swapped, full)
        # 表示と取り出しが一致する
        shown = [x["use_id"] for x in d["slots"] if x["use_id"]]
        assert B.take("gyudon") == shown == ["rice", "pork", "onion"], shown

        # ---- 脇を省く: 玉ねぎが無くても作れる。missing には入らず missing_nice に入る。係数と栄養が下がる
        set_items({"rice": 2, "beef": 2})
        d = dish("gyudon")
        assert d["ok"] and not d["missing"] and {m["buy"] for m in d["missing_nice"]} == {"onion"}, d
        assert d["skipped"] == 1 and d["factor"] < 1.0, d
        assert body_mod._nut_of(["rice", "beef"]).get("veg", 0) < body_mod._nut_of(["rice", "beef", "onion"])["veg"]
        assert B.take("gyudon") == ["rice", "beef"]

        # ---- 主役が無ければ作れない (脇だけでは駄目)。役割の合わない食材では代えられない
        set_items({"rice": 2, "onion": 2, "cabbage": 2})
        assert not dish("gyudon")["ok"], dish("gyudon")
        set_items({"rice": 2, "tofu": 2})       # 豆腐は卵の代えにならない (合い具合が低い)
        assert not dish("tkg")["ok"], dish("tkg")
        set_items({"rice": 2, "eggs": 2})
        assert dish("tkg")["ok"]

        # ---- 人参が無いだけで全部作れない、が解消している (カレーは脇を省いて作れる)
        set_items({"rice": 2, "pork": 2, "potato": 2, "onion": 2})
        d = dish("curry")
        assert d["ok"] and not d["missing"], d     # 人参の脇はじゃがいもで代わる

        # ---- 二人ぶん: 核と主役は 2 回分要る。脇は 1 回分でも作れる (片方は省く)
        set_items({"rice": 2, "beef": 2, "onion": 1})
        assert B.can_make("gyudon", n=2)["ok"], B.can_make("gyudon", n=2)
        set_items({"rice": 2, "beef": 1, "onion": 2})
        assert not B.can_make("gyudon", n=2)["ok"]

        # ---- 総当たり: 全献立で、本来の食材だけあれば作れて係数 1。核を抜くと作れない。
        #      脇を全部抜いても作れる。主役を抜くと (代役が無ければ) 作れない
        for did, _name, need, _diff, _genre, _mins in body_mod.DISHES:
            want = {}
            for slot in need:
                want[body_mod.slot_want(slot)[0]] = want.get(body_mod.slot_want(slot)[0], 0) + 1
            set_items(want)
            d = dish(did)
            assert d["ok"] and d["factor"] == 1.0 and not d["missing_nice"], (did, d)
            core = next((body_mod.slot_want(s)[0] for s in need if s[0] == "core"), None)
            if core:
                have = dict(want)
                have[core] -= 1
                if not have[core]:
                    del have[core]
                set_items(have)
                assert not dish(did)["ok"], (did, "核なしで作れる")
            have = {k: v for k, v in want.items()
                    if k not in {body_mod.slot_want(s)[0] for s in need if s[0] == "side"}}
            # 脇の本来の食材が核・主役と重なる場合は、その分を戻す
            for slot in need:
                if slot[0] != "side":
                    have[body_mod.slot_want(slot)[0]] = max(have.get(body_mod.slot_want(slot)[0], 0),
                                                            want[body_mod.slot_want(slot)[0]])
            set_items(have)
            assert dish(did)["ok"], (did, "脇を省いて作れない", dish(did))
            main_want = {body_mod.slot_want(s)[0] for s in need if s[0] == "main"}
            have = {k: v for k, v in want.items() if k not in main_want}
            for slot in need:
                if slot[0] == "core":
                    have[body_mod.slot_want(slot)[0]] = want[body_mod.slot_want(slot)[0]]
            set_items(have)
            # 脇の食材が主役の代役になる献立 (肉じゃがの肉など) は作れてよい。作れるなら主役に何か入っていること
            d = dish(did)
            if d["ok"] and main_want:
                assert any(x["kind"] == "main" and x["use_id"] for x in d["slots"]), (did, d)

        # ---- 台所の家電は核から: ご飯が核なら炊飯器。パンが核のポトフは要らない
        assert "rice_cooker" in body_mod.kitchen_need("curry")
        assert "rice_cooker" not in body_mod.kitchen_need("potofu")
        assert "toaster" in body_mod.kitchen_need("toast")

        # ---- 相手が作るときも同じ判定 (cookby.pick: 核と主役があれば候補に入る)
        char = next(iter(app.chars.values()))
        st = app.state(char["id"])
        set_items({"rice": 4, "pork": 4})       # 脇なしでも作れる献立がある
        picks = {app.cookby.pick(char, st, "mine") for _ in range(30)}
        assert picks - {None}, picks
        set_items({})
        assert app.cookby.pick(char, st, "mine") is None

        # ---- 割り当ては全体で見る: 脇の本来の食材を前の脇が代役に取らない (表示の係数と取り出しが一致)
        set_items({"rice": 2, "pork": 2, "onion": 1})
        d = dish("stirfry")       # 玉ねぎは炒め野菜の代役 (0.8) でもあるが、本来は甘い野菜の脇 (1.0)
        assert [x["use_id"] for x in d["slots"]] == ["rice", "pork", None, "onion"], d["slots"]
        assert d["factor"] == body_mod.assess("stirfry", ["rice", "pork", "onion"])["factor"] == 0.94, d
        assert B.take("stirfry") == ["rice", "pork", "onion"]
        # 主役の合い具合は脇を埋めることより先: ナポリタンは玉ねぎを主役にし、キャベツで脇を埋めない
        got = body_mod.assign_slots(body_mod.dish_of("napolitan")[2], {"pasta": 1, "onion": 1, "cabbage": 1})
        assert [g for g, _f in got] == ["pasta", "onion", None], got
        # 代えた献立の重み: 腕前・高慢さが高いほど避ける。本来どおり (係数 1) なら変わらない
        assert cookby_mod.swap_weight(0.9, 100, 0) < cookby_mod.swap_weight(0.9, 0, 0) < 1.0
        assert cookby_mod.swap_weight(0.9, 100, 1) < cookby_mod.swap_weight(0.9, 100, 0)
        assert cookby_mod.swap_weight(1.0, 100, 1) == 1.0

        # ---- 作って食べる: 代えた・省いた分だけ出来が下がる向き (係数を直接見る) と、記録の名前
        set_items({"rice": 2, "pork": 2})
        r = B.cook_at("gyudon", now, used=B.take("gyudon"))
        assert "牛丼（豚肉で）" in r["text"] and "脇を1つ省いた" in r["text"], r["text"]

        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
