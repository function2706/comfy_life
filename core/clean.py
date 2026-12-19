"""清潔さ (S67 = A62): 相手の汗と不潔耐性・お風呂を飛ばす日, あなたの清潔さに相手が気づく.

- 不潔耐性 fussy (0〜1): 性格の neat から ((neat + 8) / 16. 個体の揺れは App.traits に入っている). 1 に近いほど汚れが気になる.
- 相手の汗 (sweat_rate): 清潔 (hygiene) の 1 時間あたりの追加の減り. 誰かとのお出かけ (行き先の effort: 山・遊園地・海は多め)・
  暑い外 (26℃ 以上. 屋内の行き先・行き帰りは 3〜5 割)・手伝い (相手の家の手伝い・引っ越し). engine のパラメータの進め方で足す.
- すぐ流したい (want_bath. 毎時): 起きていて手が空いていて家 (自分の家・同居・あなたの家に来ている) にいる相手の清潔が
  30 + 35 × 耐性 未満なら, 40 分のお風呂. あなたがそばにいれば一言 (来ているときは「シャワー借りてもいい？」). 3 時間に一度まで.
- 不潔のストレス (stress_add): 清潔 40 未満のとき, ストレスの向かう先に (40 − 清潔) × 0.4 × 耐性.
- もう入った (bathed. A101): 一緒にお風呂・勧めて入った・汗で先に入った (st["bath_t"]) から BATHED_GAP のうちは,
  生活の型の入浴の場面をふだんの過ごし方 (default_activity) に置き換える (二度入りに行かない).
- お風呂を飛ばす (skip_bath): 生活の型の入浴の場面で, 元気 (energy) 15 未満なら, その日のくじで 0.25 + 0.5 × (1 − 耐性).
  寝込むほどの風邪の日は care.sick_scene が休ませる (軽い不調ならお風呂には入る).
- あなたの清潔さ (body.clean) に気づく (notice. 毎時): そばにいて起きている相手が, 清潔 35 未満のあなたに気づくと嫌がる.
  耐性の低い人は気にしない (言わない). 一日に一度まで. スキンシップでは 45 未満で顔をそむけることがある (touch).
"""
import random
from datetime import datetime

from . import places as places_mod
from . import season as season_mod

SWEAT_OUTING = 6.0          # 誰かとのお出かけ (行き先の effort を掛ける)
SWEAT_HELP = 6.0            # 手伝い (相手の家の手伝い・引っ越し)
WARM_FROM = 24.0            # これを超えた気温 1℃ ごとに SWEAT_HEAT (26℃ から数える)
WARM_AT = 26.0
SWEAT_HEAT = 0.8
BATH_MIN = 40               # すぐ流したいときのお風呂 (分)
BATH_GAP = 3 * 3600
BATHED_GAP = 5 * 3600       # 入ってからこのうちは, 予定の入浴をしない
STRESS_FROM = 40.0          # 清潔がこれより下で, 気になる人のストレスがたまる
SKIP_ENERGY = 15.0          # 元気がこれより下だと, お風呂を飛ばすことがある
YOU_NOTICE = 35.0           # あなたの清潔がこれより下だと, 気づかれる
YOU_TOUCH = 45.0            # スキンシップでは, これより下で気づかれる

LINES = {
    "clean.bath_first": "……汗かいちゃったので、先にお風呂入ってきますね",
    "clean.borrow": "あの……汗かいちゃって。シャワー、借りてもいいですか？",
    "clean.smell": "……ちょっと汗くさいですよ。先にお風呂入ってきたらどうですか",
    "clean.smell_soft": "あの……言いにくいんですけど、お風呂、まだですよね……？",
}
SCENE_LABEL = {"bath_first": "汗をかいたので, 先にお風呂に入ると言う (自分の家・同居)",
               "borrow": "あなたの家に来ていて, 汗をかいたのでシャワーを借りたいと言う",
               "smell": "あなたが汗くさいのを, はっきり言う", "smell_soft": "あなたが汗くさいのを, 言いにくそうに言う"}
TOUCH_NOTE = "（{name}は少し顔をそむけた）"


def fussy(app, char):
    """不潔耐性の裏返し (0〜1. 高いほど汚れが気になる)."""
    return max(0.0, min(1.0, (float(app.traits(char).get("neat", 0)) + 8.0) / 16.0))


class Clean:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ 相手の汗
    def sweat_rate(self, char, st, scene, t):
        """清潔の 1 時間あたりの追加の減り (0 以上)."""
        app = self.app
        r = 0.0
        tc = season_mod.temp(datetime.fromtimestamp(t))
        heat = max(0.0, tc - WARM_FROM) * SWEAT_HEAT if tc >= WARM_AT else 0.0
        ov = st.get("override") or {}
        if scene.get("outing"):
            pl = ov.get("place") or ""
            r += SWEAT_OUTING * places_mod.effort(pl)
            if heat:
                info = app.places.get(pl) or {}
                r += heat * (1.0 if info.get("outdoor") else 0.3)
        elif scene.get("away") and heat:
            r += heat * 0.5                    # 行き帰り・外での用事
        w = app.bonds.with_rec() or {}
        if (w.get("help") and w.get("cid") == char["id"]) or ov.get("help") or scene.get("activity") in ("moving", "help"):
            r += SWEAT_HELP
        return r

    def stress_add(self, char, hyg):
        if hyg >= STRESS_FROM:
            return 0.0
        return (STRESS_FROM - hyg) * 0.4 * fussy(self.app, char)

    # ------------------------------------------------------------------ もう入った・お風呂を飛ばす
    def bathed(self, char, st, base, t):
        if base.get("activity") != "bath" or not 0 <= t - float(st.get("bath_t", 0) or 0) < BATHED_GAP:
            return base
        return self.app.default_scene(char)

    def skip_bath(self, char, st, base, t):
        if base.get("activity") != "bath":
            return base
        if float((st.get("params") or {}).get("energy", 50)) >= SKIP_ENERGY:
            return base
        d = datetime.fromtimestamp(t).date().isoformat()
        rng = random.Random("bath:%s:%s" % (char["id"], d))
        if rng.random() >= 0.25 + 0.5 * (1.0 - fussy(self.app, char)):
            return base
        pr = self.app.prompts.get("scene.bath_skip")
        return dict(base, activity="bath_skip", label="疲れてお風呂は明日にした", location="自室", busy=False,
                    pos=pr["pos"], neg=pr["neg"], pkey="scene.bath_skip", effects={})

    # ------------------------------------------------------------------ 毎時
    def _near(self, cid, now):
        """相手とあなたが同じ家にいて (同居して家で一緒 / 来ている / 相手の家にいる), あなたがその場にいる."""
        app = self.app
        m = app.bonds.mode(cid, now)
        if m == "home" and app.bonds.living() != cid:
            return False
        if m not in ("home", "guest", "visit"):
            return False
        return app.presence.at(now) in ("here", "idle", "busy")

    def tick(self, char, st, now):
        if now - float(st.get("clean_chk", 0)) < 3600:
            return False
        st["clean_chk"] = now
        return bool(self.want_bath(char, st, now) or self.notice(char, st, now))

    def want_bath(self, char, st, now):
        app = self.app
        cid = char["id"]
        hyg = float((st.get("params") or {}).get("hygiene", 80))
        if hyg >= 30 + 35 * fussy(app, char) or now - float(st.get("clean_bath", 0)) < BATH_GAP:
            return None
        ov = st.get("override")
        guest = app.bonds.mode(cid, now) == "guest"
        if ov and ov.get("until", 0) > now and not (guest and ov.get("activity") == "guest"):
            return None
        sc = app.scene_at(char, st, datetime.fromtimestamp(now))
        # 外で会っている・お出かけは上書きで除いてある. 予定の外出 (away) は家にいない
        if sc.get("asleep") or sc.get("busy") or (sc.get("away") and not guest) or sc.get("activity") in ("sick", "bath", "bath_skip"):
            return None
        st["clean_bath"] = st["bath_t"] = now
        # 上がったら, 来ている間の場面は engine.tick が作り直す (来客の上書きが無くなったとき)
        st["override"] = {"activity": "bath", "label": "シャワーを借りている" if guest else "入浴中", "location": "浴室",
                          "busy": True, "until": now + BATH_MIN * 60, "outfit": "", "pos": "", "neg": "", "pkey": "scene.bath",
                          "effects": {"hygiene": 150, "stress": -10}, "from_action": "_clean_bath"}
        key = "quiet"
        if self._near(cid, now):
            key = "borrow" if guest else "bath_first"
            self._entry(char, st, now, key, self.line(char, "clean." + key), {})
        app.save_state(cid)
        return key

    def notice(self, char, st, now):
        """そばにいる相手が, あなたの汗くささに気づく (一日に一度まで)."""
        app = self.app
        cid = char["id"]
        clean = app.body.clean()
        if clean >= YOU_NOTICE or not self._near(cid, now):
            return None
        f = fussy(app, char)
        if f < 0.25:
            return None
        day = datetime.fromtimestamp(now).date().isoformat()
        if st.get("clean_day") == day:
            return None
        sc = app.scene_at(char, st, datetime.fromtimestamp(now))
        if sc.get("asleep") or sc.get("activity") == "bath":
            return None
        if random.random() >= 0.5 * f * (YOU_NOTICE - clean) / YOU_NOTICE:
            return None
        st["clean_day"] = day
        return self.say_smell(char, st, now)

    def say_smell(self, char, st, now):
        app = self.app
        cid = char["id"]
        close = app.bonds.living() == cid or app.bonds.stage(cid) in ("live", "visit")
        blunt = close or random.random() < max(0.0, min(1.0, (float(app.traits(char).get("approach", 0.5)) - 0.35) / 0.35))   # 話しかけてくる人ほど率直 (連続値)
        key = "smell" if blunt else "smell_soft"
        eff = app.apply_effects(st, app.trait_effects(char, {"mood": -2, "affection": -0.5}))
        self._entry(char, st, now, key, self.line(char, "clean." + key), eff)
        app.save_state(cid)
        return key

    def touch(self, char, st):
        """スキンシップの効き: (倍率, ナレーション or None). あなたが汗くさいと, 気になる人は顔をそむける."""
        clean = self.app.body.clean()
        if clean >= YOU_TOUCH:
            return 1.0, None
        if random.random() >= 0.6 * fussy(self.app, char):
            return 1.0, None
        return 0.6, TOUCH_NOTE

    # ------------------------------------------------------------------ セリフ
    def line(self, char, key):
        app = self.app
        t = app.persona_text(char, key) or LINES[key]
        fp, _, call = app.pronouns(char)
        for k, v in {"fp": fp, "call": call, "name": char.get("name", "")}.items():
            t = t.replace("{%s}" % k, str(v))
        return t

    def _entry(self, char, st, t, key, text, deltas):
        app = self.app
        dt = datetime.fromtimestamp(t)
        scene = app.scene_at(char, st, dt)
        act = {"id": "_clean", "name": "清潔", "icon": "🛁", "pkey": "clean"}
        pos, neg, parts = app.build_prompt(char, st, dt, act)
        e = app._new_entry(char["id"], t, act, text, deltas, scene, dt, pos, neg, parts)
        e["clean"] = "clean." + key
        app.save_log(char["id"])
        return e
