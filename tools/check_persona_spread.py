"""振る舞いの出やすさを, 性格の違いと個人の違いに分けて数える (F35 = S120 段 1 の道具). 一時データ. セーブを書くループは回さない.

    python tools/check_persona_spread.py [1 性格あたりの人数=30]

28 性格 × 人数ぶんのキャラ (id だけ違う) を作り, 同じ状態 (好感度・信頼・機嫌 60) で振る舞いの見込み・倍率を式から出す.
その場のくじ (random) は真ん中に固定し, 人ごとの違い (traits の個体差 traitvar・個人のくじ) だけを残す.
- 性格のあいだ: 性格ごとの平均の標準偏差
- 同じ性格の中: 性格ごとの標準偏差の平均
- 中 ÷ あいだ: 1 を超えれば「個人の違い > 性格の違い」(F35 の目標の向き). 小さいほど性格で決め打ちに近い
- caution の向き (12/18 に決めた: + が大胆): 大胆な性格 (caution の上位 5) と慎重な性格 (下位 5) の平均. 「大胆 ≥ 慎重」が揃っているか
段 2 で種類ごとに個人のくじへ移したら, その種類の「中 ÷ あいだ」が上がることをここで確かめる.
"""
import os
import random
import shutil
import statistics as stats
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from core import engine, store, traitvar  # noqa: E402


class Mid:
    """その場のくじを真ん中に固定する (人ごとの違いだけを見る)."""
    def __enter__(self):
        self.s = (random.random, random.gauss, random.uniform, random.randint)
        random.random = lambda: 0.5
        random.gauss = lambda mu, sd: mu
        random.uniform = lambda a, b: (a + b) / 2.0
        random.randint = lambda a, b: (a + b) // 2
        return self

    def __exit__(self, *a):
        random.random, random.gauss, random.uniform, random.randint = self.s


def behaviors(app):
    """(名前, 関数 (char, st) → 値, caution で開く向きか)."""
    now = time.time()
    B, L = app.bonds, app.love
    return [
        ("話しかけ・連絡・誘いの多さ approach の値 (段 2 済)", lambda c, s: app.traits(c).get("approach", 1.0), None),
        ("心を開く caution の値 (段 2 済)", lambda c, s: app.traits(c).get("caution", 0.0), True),
        ("恥じらい modesty の値 (段 2 済)", lambda c, s: app.traits(c).get("modesty", 0.0), None),
        ("おどけ play の値 (段 2 済)", lambda c, s: app.traits(c).get("play", 0.0), None),
        ("自分から着る服の上限 wardrobe.comfort", lambda c, s: app.wardrobe.comfort(c, s), None),
        ("大胆な服を頼まれた点 wardrobe.accept (大胆さ 2)", lambda c, s: {"refuse": 0, "angry": 0, "reluctant": 1, "shy": 2, "ok": 3, "eager": 4}[
            app.wardrobe.accept(c, s, {"bold": 2}, time.time(), record=False)], None),
        ("見せての乗り気 posing.eagerness", lambda c, s: app.posing.eagerness(c, s), None),
        ("きれい好き neat の値 (段 2 済)", lambda c, s: app.traits(c).get("neat", 0.0), None),
        ("世話焼き carer の値 (段 2 済)", lambda c, s: app.traits(c).get("carer", 0.3), None),
        ("散らかりを気にする clean.fussy", lambda c, s: __import__("core.clean", fromlist=["fussy"]).fussy(app, c), None),
        ("料理を作ると言い出す cookby.offer_weight", lambda c, s: app.cookby.offer_weight(c, s), None),
        ("料理の腕の初め cookby.base_skill", lambda c, s: __import__("core.cookby", fromlist=["base_skill"]).base_skill(c, app.traits(c)), None),
        ("献身度の初め attach (devotion の carer の分)", lambda c, s: 45 + 30 * (float(app.traits(c).get("carer", 0.3)) - 0.3), None),
        ("連絡の許容 bonds.tolerance (approach)", lambda c, s: B.tolerance(c, c["id"], s, now), None),
        ("誘いを断るとき別の日を返す appoint.counter_chance", lambda c, s: app.appoint.counter_chance(c, s["params"], False), True),
        ("罰の乗り気 forfeit.readiness", lambda c, s: app.forfeit.readiness(c, s, now), True),
        ("恋心の動く速さ love.speed", lambda c, s: L.speed(c), True),
        ("言い出しやすさ love.ask_w", lambda c, s: L.ask_w(c, s), True),
        ("付き合いの短さが薄れる日数 love.live_tau (短いほど大胆)", lambda c, s: -L.live_tau(c, s), True),
        ("段階の提案 bonds.readiness", lambda c, s: B.readiness(c, s, now), True),
        ("連絡先の交換 bonds.exchange_chance", lambda c, s: B.exchange_chance(c, s), True),
        ("引っ越しの見込み moving.chance", lambda c, s: app.moving.chance(c, s), True),
        ("お金を貸す life.lend_chance", lambda c, s: app.life.lend_chance(c, s, 5000, now), None),
        ("賭け事を嫌う moneytalk.gamble_aversion", lambda c, s: app.moneytalk.gamble_aversion(c), None),
        ("急な訪問を気にする drop_mind_odds (A119)", lambda c, s: app.drop_mind_odds(c, s, {"phase": "noon"}, {"busy": False}, now)[0], None),
        ("大人の誘いを自分から intimacy.vals.invite (手本)", lambda c, s: app.intimacy.vals(c)["invite"], None),
        ("大人の誘いへの開き intimacy.vals.open (手本)", lambda c, s: app.intimacy.vals(c)["open"], None),
        ("嫉妬の強さ bonds.jealousy の性格の分 (jealousy)", lambda c, s: app.traits(c).get("jealousy", 1.0), None),
        ("時間を守る punctual", lambda c, s: app.traits(c).get("punctual", 0.75), None),
    ] + [("%s の値 (段 2 済)" % k, (lambda k: lambda c, s: app.traits(c).get(k, traitvar.PERSONAL_DEFAULT.get(k, 0.0)))(k), None)
         for k in traitvar.PERSONAL if k not in ("approach", "caution", "modesty", "play", "neat", "carer")]


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    tmp = tempfile.mkdtemp(prefix="kurashi_check_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("散らばり")
        base = app.char(app.settings["active_character"])
        pids = sorted(app.personas)
        cau = {pid: float((app.personas[pid].get("traits") or {}).get("caution", 0)) for pid in pids}
        bold = sorted(pids, key=lambda p: -cau[p])[:5]
        shy = sorted(pids, key=lambda p: cau[p])[:5]
        print("%d 性格 × %d 人. 大胆 (caution 上位): %s / 慎重 (下位): %s" % (len(pids), n, ",".join(bold), ",".join(shy)))
        print("%-48s %8s %8s %7s %9s %9s %s" % ("振る舞い", "あいだ", "中", "中/間", "大胆の平均", "慎重の平均", "向き"))
        for name, f, opens in behaviors(app):
            means, sds, by = [], [], {}
            for pid in pids:
                xs = []
                for i in range(n):
                    char = dict(base, id="sp_%s_%02d" % (pid, i), persona_id=pid)
                    st = {"params": {"affection": 60.0, "trust": 60.0, "mood": 60.0}, "created": time.time() - 30 * 86400}
                    with Mid():
                        try:
                            xs.append(float(f(char, st)))
                        except Exception as ex:        # 状態が足りない関数は飛ばす (道具なので止めない)
                            xs.append(float("nan"))
                            err = ex
                xs = [x for x in xs if x == x]
                if not xs:
                    continue
                by[pid] = stats.mean(xs)
                means.append(by[pid])
                sds.append(stats.pstdev(xs))
            if not means:
                print("%-48s (出せなかった: %s)" % (name, err))
                continue
            between, within = stats.pstdev(means), stats.mean(sds)
            mb, ms = stats.mean(by[p] for p in bold if p in by), stats.mean(by[p] for p in shy if p in by)
            dirn = "" if opens is None else ("○ 大胆が開く" if mb >= ms else "× 慎重が開く")
            print("%-48s %8.3f %8.3f %7.2f %9.3f %9.3f %s" % (name, between, within, within / between if between else float("inf"), mb, ms, dirn))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
