"""caution の向きをそろえた (F35 = S120. 12/18 ユーザー「+ が大胆に揃えて、お金まわりは別の軸で」). 一時データ.
- caution は「心の開きやすさ・大胆さ」で + が大胆: 誘いを断るとき別の日を返す (appoint.counter_chance)・誘いへの返事 (appoint.reply)・
  罰の乗り気 (forfeit.readiness)・写メ (showoff.photo_live)・麻雀 AI の攻めと鳴き (games)・引っ越しのしやすさ (moving.chance)と
  先延ばし (moving.start)・恋心の動く速さ (love.speed) は, caution が大きいほど開く / 早い
- お金まわりは caution から外した: 貸す (life.lend_chance) は欲深さ greed, 返済の遅れを不信に取る (life.money_concern)・
  自分から返す (asktalk.daily) は律儀さ repay
性格の値を差し替えて (traits), その場のくじは真ん中に固定して比べる. 性格ごとの分布は tools/check_persona_spread.py.

    python tools/test_caution_dir.py
"""
import os
import random
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from core import engine, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("向き")
        cid = app.settings["active_character"]
        char = app.char(cid)
        st = app.state(cid)
        st["params"].update(affection=60, trust=60, mood=60)
        base = dict(app.traits(char))
        tr0 = app.traits
        now = time.time()

        def with_tr(**kw):
            app.traits = lambda c, _t=dict(base, **kw): _t

        def val(f, **kw):
            with_tr(**kw)
            s = (random.random, random.gauss, random.uniform, random.randint)
            random.random, random.gauss = (lambda: 0.5), (lambda m, sd: m)
            random.uniform, random.randint = (lambda a, b: (a + b) / 2.0), (lambda a, b: (a + b) // 2)
            try:
                return f()
            finally:
                random.random, random.gauss, random.uniform, random.randint = s
                app.traits = tr0

        rows = [
            ("別の日を返す", lambda: app.appoint.counter_chance(char, st["params"], False)),
            ("罰の乗り気", lambda: app.forfeit.readiness(char, st, now)),
            ("恋心の動く速さ", lambda: app.love.speed(char)),
            ("引っ越しの見込み", lambda: app.moving.chance(char, st)),
        ]
        for name, f in rows:
            bold, shy = val(f, caution=8.0), val(f, caution=-12.0)
            assert bold > shy, (name, bold, shy)
            print("%s: 大胆 %.3f > 慎重 %.3f" % (name, bold, shy))
        # 引っ越しの先延ばし: 慎重なほど先 (日数が長い)
        lead = []
        for c in (8.0, -12.0):
            with_tr(caution=c)
            ri = random.randint
            random.randint = lambda a, b: (a + b) // 2
            try:
                p = app.moving.start(char, dict(st, moving={}), "me", now)
            finally:
                random.randint = ri
                app.traits = tr0
            lead.append(p["t"])
        assert lead[0] < lead[1], lead
        print("引っ越しの先延ばし: 大胆のほうが早い")
        # お金まわり: caution では動かず, 別の軸で動く
        st["params"].update(affection=70, trust=70)
        app.life.her_money(st)["a"] = 500000
        f = lambda: app.life.lend_chance(char, st, 5000, now)      # noqa: E731
        assert val(f, caution=8.0) == val(f, caution=-12.0), "お金を貸すのは caution で動かない"
        assert val(f, greed=0.05) > val(f, greed=0.6), "欲深いほど貸さない"
        print("お金を貸す: caution で動かない / 欲深さ %.3f (0.05) > %.3f (0.6)" % (val(f, greed=0.05), val(f, greed=0.6)))
        # 式の向き (くじの奥にある所は式で見る)
        src = {p: open(os.path.join(ROOT, "core", p), encoding="utf-8").read() for p in ("appoint.py", "showoff.py", "games.py", "life.py", "asktalk.py")}
        assert re.search(r'\+ float\(app\.traits\(char\)\.get\("caution", 0\)\) / 50\.0 \+ \(0\.1 if app\.bonds\.stage', src["appoint.py"]), "誘いへの返事"
        assert "1 + caution / 15.0" in src["showoff.py"], "写メ"
        assert src["games.py"].count("0.5 + caution / 20.0") == 3 and src["games.py"].count("0.55 + caution / 25.0") == 2, "麻雀 AI"
        assert "caution" not in re.sub(r'""".*?"""', "", src["life.py"], flags=re.S).split("def lend_chance")[1].split("def borrow")[0], "貸す"
        assert 'get("repay", 1.0)) - 1.0) * 0.5' in src["life.py"] and 'get("repay", 1.0)) - 1.0) * 0.4' in src["asktalk.py"], "律儀さ"
        print("式の向き: OK (誘いへの返事・写メ・麻雀 AI・お金まわり)")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
