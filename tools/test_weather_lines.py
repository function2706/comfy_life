"""天気を口にするセリフと, その時の天気の突き合わせ (一時データ).

- 働きかけ・出来事・コマンドの反応で「天気いい / 晴れ」を言うものは wx=sunny (か晴れだけに絞る条件) が付いていること,
  「雨」を言うものは雨・雪のときだけ出ること (傘の働きかけなど. 「雨上がり」のような言い方は対象外にしない: 見つかったら直す)
- 散歩の誘い (walk_invite) は雨・雪・くもりでは出ず, 晴れなら出る. 映画などの最中 (overriding) にも出ない
- 雨・雪の日に散歩に行くと, 雨の反応になる (夕方でも夕焼けを言わない. 体力が無いときの断りは今までどおり)
- 性格のセリフ (ap.walk_invite.call) も全部「天気いい」系なので, 既定の条件だけで足りることを確かめる

    python tools/test_weather_lines.py
"""
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import cond, engine, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)

SUNNY = re.compile(r"天気(が|も)?、?\s*いい|いい(お)?天気|お天気いい|天候良好|晴れ")
RAINY = re.compile(r"雨|降って")


def wx_set(when):
    """条件式で wx が取りうる値 (条件が無ければ全部)."""
    allv = {"sunny", "cloudy", "rain", "snow"}
    for c in [x.strip() for x in (when or "").split(",")]:
        m = re.match(r"^wx\s*(!=|=)\s*(.+)$", c)
        if m:
            vs = set(m.group(2).split("|"))
            allv = allv & vs if m.group(1) == "=" else allv - vs
    return allv


def main():
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    fails = []
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("天気")
        cid = app.settings["active_character"]
        char, st = app.chars[cid], app.state(cid)

        # 1. 天気を言うものには天気の条件
        def check(where, text, when):
            if not text:
                return
            if SUNNY.search(text) and "晴れてよかった" not in text and wx_set(when) != {"sunny"}:
                fails.append("%s: 晴れを言うのに wx=sunny が無い (%s) 「%s」" % (where, when, text))
            if RAINY.search(text) and not (wx_set(when) <= {"rain", "snow"}):
                fails.append("%s: 雨を言うのに雨・雪に絞っていない (%s) 「%s」" % (where, when, text))

        for a in app.approaches:
            check("働きかけ %s" % a["id"], a.get("text", ""), a.get("when", ""))
        for ev in app.events:
            check("出来事 %s" % ev["id"], ev.get("tell", ""), ev.get("when", ""))
        walk = app.action("walk")
        for r in walk.get("reactions") or []:
            check("散歩の反応", r.get("text", ""), r.get("when", ""))
        for pid, p in app.personas.items():
            for line in (p.get("lines") or {}).get("ap.walk_invite.call") or []:
                if not SUNNY.search(line):
                    fails.append("性格 %s の散歩の誘いが晴れ前提でない: 「%s」 (条件の見直しが要る)" % (pid, line))

        # 2. 散歩の誘いの出る・出ない
        wi = next(a for a in app.approaches if a["id"] == "walk_invite")
        base = app.context(char, st, datetime.now())
        base.update({"mood": 70, "energy": 70, "phase": "noon", "outing": False, "overriding": False})
        for wx, want in (("sunny", True), ("cloudy", False), ("rain", False), ("snow", False)):
            got = cond.check(wi["when"], dict(base, wx=wx))
            if got != want:
                fails.append("散歩の誘い: wx=%s で %s (期待 %s)" % (wx, got, want))
        if cond.check(wi["when"], dict(base, wx="sunny", overriding=True)):
            fails.append("散歩の誘い: 映画などの最中 (overriding) にも出る")

        # 3. 雨・雪の日の散歩の反応
        for wx in ("rain", "snow"):
            for phase in ("noon", "evening"):
                ctx = dict(base, wx=wx, phase=phase)
                for _ in range(20):
                    t = app.pick_reaction(walk, ctx).get("text", "")
                    if "夕焼け" in t or "風が気持ち" in t:
                        fails.append("散歩の反応: wx=%s phase=%s で「%s」" % (wx, phase, t))
                        break
                ctx = dict(ctx, energy=10)
                t = app.pick_reaction(walk, ctx).get("text", "")
                if "のんびり" not in t:
                    fails.append("散歩の反応: 体力が無いときの断りが雨の反応に負けた (%s)「%s」" % (wx, t))
        ctx = dict(base, wx="sunny", phase="evening")
        if not any("夕焼け" in app.pick_reaction(walk, ctx).get("text", "") for _ in range(40)):
            fails.append("散歩の反応: 晴れた夕方に夕焼けの反応が出ない")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for f in fails:
        print("NG", f)
    print("OK" if not fails else "失敗 %d 件" % len(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
