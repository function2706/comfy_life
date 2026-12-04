"""来客の跡 (A68): あなたの家に別の人が来た跡に, あとから来た人・同居相手が気づく.

記録: home.json の visits = [{cid, t0, t1, stay, cook, bath, s, st, lk, live}] (直近 KEEP 件. KEEP_DAYS 日たつか, 薄れきったら消す).
- あなたの家に招いた (bonds.start の guest. 手伝いに来た・お泊りも) ときに開き, 別れた・二人で出かけた・ほかの人と会った
  ときに閉じる (bonds.end / go_out / start). 二人で出かけて REOPEN_H 時間のうちに同じ人と戻れば, 同じ来訪の続き.
- t1: 帰った時刻 (いる間は None). stay: 泊まった. cook / bath: 料理・お風呂 (act).
- s / st: 閉じたときの濃さと, その時刻. 濃さ = (いた長さ + 泊まり + 料理 + お風呂) × 散らかしやすさ (来た人の neat.
  App.traits に個体の揺れが入っているので, ここでは掛けない). いまの濃さ = s × 0.5^(経過日 / HALF_DAYS).
- あなたの家事 (home.clean) で薄れる: 片付いた量 power に応じて × exp(-power / WIPE). 隠そうとして片付ける, もこれ.
- lk: もう見た人 (一人に一度だけ). live: 鉢合わせた同居相手 (目の前で見たので, 痕跡としては数えない).

見つける (look): あなたの家に別の人が上がったとき (home.on_guest の隣・手伝いに来たとき) と, 同居相手が家にいるとき
(bonds.step から tick). 来訪ごとに一人一度だけくじ: 1 - exp(-FIND × いまの濃さ × 目ざとさ).
目ざとさ = neat・嫉妬の性格 jealousy・あなたへの自覚 (bonds.aware_w) で気にして見る. 自分の跡には反応しない.
見つけた物の文は, 泊まり・お風呂・料理・それ以外から選ぶ (THINGS).
誰のものか: その日に「X を家に招く」と伝えてあった (rivalview のお伺い) なら X と分かる. 伝えていなくても, 知り合いなら
濃いほど分かりやすい (ID_BASE + ID_S × 濃さ). 分からなければ「誰か」.

受け止め (公理: 一律にしない):
- 自覚がある (付き合っている / 片思い寄り / 好意): 誰か分かれば bonds.notice (重さ TRACE_K × 濃さ. 伝えてあった ×0.5 /
  伝えていない ×1.5 / 招くと伝えて泊まらせた (嘘) ×2 は rivalview.judge が, その来訪の日で照らす). 付き合っていれば嫉妬
  (機嫌・信頼・好意), 付き合っていなければ焦り (機嫌が少し・寂しさが増える). 分からなければ anon で同じ効き方を名前なしで
  (その人への好意は動かさない. 見立ても直さない).
  その場で口に出す (SAY_P. 嫉妬しやすい・付き合っているほど) か, 黙って抱える (vm_q に残し, あとで「話そう」の理由 trace:
  「この前、〜……誰か来てたんですか？」. HOLD_DAYS 日のうち. circle.confide から).
- 自覚がない: 何も思わないことが多い. 知っている人の跡ならからかう (TEASE_P), たまに口にするだけ (PLAIN_P). 値は動かさない.

同居 (S73 で ユーザー指定): 同居相手が出ている間に招いた跡は, 相手が家にいる時刻の tick で見つける. 招いている最中に同居相手が
帰ってきた・同居相手が家にいるところへ招いた, は鉢合わせ (meet_live): 目の前なので痕跡のくじは引かず, 自覚があれば
bonds.notice (重さ MEET_K. 伝えてあったかは同じく judge が照らす). 来訪ごとに一度だけ.

遡及: しない (記録は版を上げてから数え始める. それより前の来客は痕跡なし).
"""
import math
import random
import time

KEEP, KEEP_DAYS = 8, 7
HALF_DAYS = 1.5          # 濃さが半分になる日数
WIPE = 120.0             # 家事で片付いた量 power ごとに × exp(-power / WIPE)
MIN_S = 0.04             # これより薄ければ見つからない (消す)
REOPEN_H = 12            # 二人で出かけてこの時間のうちに戻れば, 同じ来訪の続き
FIND = 1.2
TRACE_K = 0.8            # 痕跡で気づいたときの重さ (目の前で見るより軽い)
MEET_K = 1.0             # 鉢合わせ
ID_BASE, ID_S = 0.25, 0.35
SAY_P = 0.45
TEASE_P, PLAIN_P = 0.35, 0.25
HOLD_DAYS = 5
ANON_W = 0.7             # 誰か分からないときの恋敵の重さ (rival_w の代わり)

THINGS = {
    "stay": ("洗面所に歯ブラシがもう一本あって", "知らない人が泊まったみたいな跡があって", "見慣れない部屋着が置いてあって"),
    "bath": ("使ったタオルが二枚あって", "お風呂に知らないシャンプーの匂いが残ってて"),
    "cook": ("洗ってないカップが二つあって", "二人分の食器が流しにあって"),
    "plain": ("{fp}のじゃない髪の毛が落ちてて", "見慣れないヘアピンがあって", "知らない香水の匂いがして", "クッションの位置が変わってて"),
}

LINES = {
    "vm.found_jealous": "……{thing}。{who}が来てたんですか。……{fp}、聞いてないです。",
    "vm.found_anxious": "……{thing}。{who}、来てたんですね。……そうなんだ。",
    "vm.found_tease": "{thing}。{who}、来てたでしょ。ふうん、仲いいんですね。",
    "vm.found_plain": "{thing}。誰か来てたんですか？",
    "vm.meet_live": "……ただいま。あ、{who}、来てたんですね。……こんにちは。",
    "vm.meet_live_ok": "ただいま。あ、お客さん？ {who}、いらっしゃい。",
}
SCENE_LABEL = {
    "found_jealous": "あなたの家で, ほかの人が来た跡に気づいて口に出す (付き合っていて, 嫉妬. {thing} に見つけた物「洗面所に歯ブラシがもう一本あって」など, {who} に来た人の名前か「誰か」)",
    "found_anxious": "ほかの人が来た跡に気づいて口に出す (付き合っていないが気持ちがある: 焦り)",
    "found_tease": "ほかの人が来た跡に気づいて, からかう (あなたを意識していない. {who} は知っている人の名前)",
    "found_plain": "ほかの人が来た跡に気づいて, 口にするだけ (あなたを意識していない)",
    "meet_live": "同居相手が帰ってきたら, あなたが招いた人がいた (鉢合わせ. あなたを意識している. {who} に来ている人の名前)",
    "meet_live_ok": "同居相手が帰ってきたら, お客さんがいた (気にしない)",
}


class VisitMark:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ 記録
    def rec(self):
        r = self.app.home.rec()
        return r.setdefault("visits", [])

    def save(self):
        self.app.home.save()

    def now_s(self, v, t):
        """いまの濃さ (いる間は 0: 本人がいるので跡ではない)."""
        if not v.get("t1"):
            return 0.0
        return float(v.get("s", 0)) * 0.5 ** (max(0.0, t - float(v.get("st", v["t1"]))) / 86400.0 / HALF_DAYS)

    def _prune(self, t):
        vs = self.rec()
        keep = [v for v in vs if not v.get("t1") or (t - float(v["t1"]) < KEEP_DAYS * 86400 and self.now_s(v, t) >= MIN_S)]
        del keep[:-KEEP]
        vs[:] = keep

    def _neat01(self, char):
        return max(0.0, min(1.0, (float(self.app.traits(char).get("neat", 0)) + 8.0) / 16.0))

    def open(self, cid, now):
        """あなたの家に cid が来た (bonds.start の guest)."""
        if cid not in self.app.chars:
            return
        vs = self.rec()
        last = vs[-1] if vs else None
        if last and last["cid"] == cid and (not last.get("t1") or now - float(last["t1"]) < REOPEN_H * 3600):
            last["t1"] = None            # 二人で出かけて戻った: 同じ来訪の続き
            v = last
        else:
            for x in vs:                 # 閉じ忘れ (落ちた・古いセーブ) は, ここで閉じる
                if not x.get("t1"):
                    self._close(x, now)
            v = {"cid": cid, "t0": now, "t1": None, "stay": False, "cook": False, "bath": False, "s": 0.0, "lk": [], "live": None}
            vs.append(v)
        self._prune(now)
        self.save()
        live = self.app.bonds.living()
        if live and live != cid and not v.get("live") and self._at_home(live, now):
            self.meet_live(live, v, now)

    def act(self, cid, kind):
        """招いている間にしたこと (cook / bath): 跡が濃くなる."""
        vs = self.rec()
        if vs and vs[-1]["cid"] == cid and not vs[-1].get("t1") and kind in ("cook", "bath"):
            vs[-1][kind] = True
            self.save()

    def close(self, cid, now, stay=False):
        """帰った・二人で出かけた (bonds.end / go_out / ほかの人と会った)."""
        for v in self.rec():
            if v["cid"] == cid and not v.get("t1"):
                v["stay"] = bool(v.get("stay") or stay)
                self._close(v, now)
                self.save()

    def _close(self, v, now):
        v["t1"] = now
        char = self.app.chars.get(v["cid"])
        h = max(0.0, now - float(v["t0"])) / 3600.0
        base = 0.25 + 0.35 * min(1.0, h / 4.0) + (0.6 if v.get("stay") else 0) + (0.15 if v.get("cook") else 0) + (0.2 if v.get("bath") else 0)
        mess = 1.4 - 0.8 * self._neat01(char) if char else 1.0       # きちんとした人ほど残しにくい (0.6〜1.4)
        v["s"] = round(base * mess, 3)
        v["st"] = now

    def wipe(self, power, now=None):
        """あなたの家事で片付いた (home.clean): 跡が薄れる."""
        now = now or time.time()
        vs = self.app.home.rec().get("visits") or []
        f = math.exp(-max(0.0, float(power)) / WIPE)
        for v in vs:
            if v.get("t1"):
                v["s"] = round(self.now_s(v, now) * f, 4)
                v["st"] = now

    # ------------------------------------------------------------------ 見つける
    def _at_home(self, cid, t):
        import datetime as _dt
        char = self.app.chars.get(cid)
        if not char:
            return False
        sc = self.app.scene_at(char, self.app.state(cid), _dt.datetime.fromtimestamp(t))
        return not sc["away"] and not sc["asleep"]       # 寝ていれば気づかない (起きてから)

    def eye(self, char, cid):
        j = float(self.app.traits(char).get("jealousy", 1.0))
        return max(0.3, min(1.6, 0.5 + 0.6 * self._neat01(char) + 0.3 * (j - 1.0) + 0.4 * self.app.bonds.aware_w(cid)))

    def chance(self, char, v, t):
        return 1 - math.exp(-FIND * self.now_s(v, t) * self.eye(char, char["id"]))

    def look(self, char, st, now):
        """char があなたの家に来た / 同居の家にいる: ほかの人の跡に気づくか. 口に出したセリフ (無ければ None) を返す."""
        cid = char["id"]
        cand = [v for v in self.rec() if v["cid"] != cid and v.get("t1") and cid not in v.get("lk", [])
                and v.get("live") != cid and v["cid"] in self.app.chars]
        if not cand:
            return None
        out = None
        for v in sorted(cand, key=lambda x: -self.now_s(x, now)):
            v.setdefault("lk", []).append(cid)
            if out is None and self.now_s(v, now) >= MIN_S and random.random() < self.chance(char, v, now):
                out = self._found(char, st, v, now) or ""
        self.save()
        return out or None

    def thing(self, char, v):
        k = "stay" if v.get("stay") else "bath" if v.get("bath") else "cook" if v.get("cook") else "plain"
        pool = THINGS[k] + (THINGS["plain"] if k != "stay" else ())
        return random.choice(pool).replace("{fp}", self.app.pronouns(char)[0])

    def _who(self, char, st, v, t):
        """誰の跡か分かるか: 伝えてあった → 分かる. 知り合いなら濃いほど分かる. (他者の id or None)."""
        other = v["cid"]
        rv = getattr(self.app, "rivalview", None)
        if rv and rv._told(st, other, float(v["t0"])) is not None:
            return other
        if self.app.relation(char["id"], other)["knows"] and random.random() < ID_BASE + ID_S * min(1.0, self.now_s(v, t)):
            return other
        return None

    def _found(self, char, st, v, t):
        app = self.app
        cid = char["id"]
        other = self._who(char, st, v, t)
        name = app.chars[other].get("name", other) if other else "誰か"
        thing = self.thing(char, v)
        s = self.now_s(v, t)
        k = TRACE_K * min(1.2, 0.5 + s)
        app.trace.add("rival", "来客の跡に気づいた", cid, t, other=v["cid"], known=bool(other), s=round(s, 3))
        if app.bonds.aware(cid):
            lover = app.bonds.aware_w(cid) >= 1.0
            if other:
                app.bonds.notice(char, st, other, t, again=other in (st.get("jealous") or {}), k=k,
                                 visit=(float(v["t0"]), "stay" if v.get("stay") else "home"))
            else:
                self.anon(char, st, t, k)
            j = app.bonds.jealousy(char)
            p = SAY_P + 0.25 * (j - 1.0) + (0.15 if lover else -0.1)
            if random.random() < max(0.15, min(0.8, p)):
                return self.line(char, "vm.found_jealous" if lover else "vm.found_anxious", thing, name)
            st["vm_q"] = {"t": t, "who": thing}      # 「この前、{who}……誰か来てたんですか？」
            return None
        if other and random.random() < TEASE_P:
            return self.line(char, "vm.found_tease", thing, name)
        if random.random() < PLAIN_P:
            return self.line(char, "vm.found_plain", thing, name)
        return None

    def anon(self, char, st, t, k):
        """誰か分からない跡: bonds.notice と同じ効き方を, 名前なしで (その人への好意・見立ては動かさない)."""
        app = self.app
        b = app.bonds
        j = b.jealousy(char)
        k = k * j * ANON_W * (1 + 0.15 * random.uniform(-1, 1)) * (1.5 if b.stage(char["id"]) == "live" else 1)
        aw = b.aware_w(char["id"])
        if aw >= 1.0:
            eff = {"mood": -8 * k, "trust": -6 * k, "affection": -3 * k}
        else:
            k *= max(aw, 0.15) * 2
            eff = {"mood": -5 * k, "loneliness": 6 * k}
        deltas = app.apply_effects(st, app.trait_effects(char, eff))
        app.regard.sign(char, st, "rival", t, k=ANON_W)
        call = app.pronouns(char)[2]
        app.life.add_reason(st, "player", "bad", "%sの家に、誰かが来ていたらしい" % call, t, told=False,
                            delta=deltas.get("mood", 0), action="_jealous")
        return deltas

    # ------------------------------------------------------------------ 同居
    def tick(self, char, st, t):
        """時間の進み (bonds.step): 同居相手が家にいれば, 招いている人と鉢合わせる / 出ている間の跡に気づく."""
        cid = char["id"]
        if self.app.bonds.living() != cid:
            return
        vs = self.app.home.rec().get("visits") or []
        todo = [v for v in vs if v["cid"] != cid and v.get("live") != cid and cid not in v.get("lk", [])]
        if not todo or not self._at_home(cid, t):
            return
        for v in todo:
            if not v.get("t1"):
                w = self.app.bonds.with_rec() or {}
                if w.get("mode") == "guest" and w.get("cid") == v["cid"]:
                    self.meet_live(cid, v, t)
        if any(v.get("t1") for v in todo):
            text = self.look(char, st, t)
            if text:
                self._say(char, st, t, text)

    def meet_live(self, cid, v, t):
        """同居相手が, あなたが招いた人と鉢合わせた (帰ってきた / 家にいるところへ招いた). 来訪ごとに一度."""
        app = self.app
        v["live"] = cid
        self.save()
        char, st = app.chars[cid], app.state(cid)
        other = v["cid"]
        name = app.chars[other].get("name", other)
        app.trace.add("rival", "来客と鉢合わせた", cid, t, other=other)
        if app.bonds.aware(cid):
            app.bonds.notice(char, st, other, t, again=other in (st.get("jealous") or {}), k=MEET_K,
                             visit=(float(v["t0"]), "home"), say=True)
            text = self.line(char, "vm.meet_live", "", name)
        else:
            text = self.line(char, "vm.meet_live_ok", "", name)
        app.save_state(cid)
        self._say(char, st, t, text)

    def _say(self, char, st, t, text):
        app = self.app
        if app.bonds.together(char["id"], t):
            app.note_entry(char, st, t, "_vm_say", "ひとこと", "👀", text)
        else:
            app.chat.add(char["id"], "her", "📱『%s』" % text, kind="vm_say", t=t)

    # ------------------------------------------------------------------ あとで聞く
    def held(self, char, st, now):
        """黙って抱えていた跡のこと: 「話そう」の理由 trace の言い方 (circle.confide から. 一度だけ)."""
        q = st.pop("vm_q", None)
        if not q or now - float(q.get("t", 0)) > HOLD_DAYS * 86400:
            return None
        return q["who"]

    # ------------------------------------------------------------------ セリフ
    def line(self, char, key, thing, who):
        app = self.app
        t = app.persona_text(char, key) or LINES[key]
        fp, _, call = app.pronouns(char)
        return t.replace("{thing}", thing).replace("{who}", who).replace("{fp}", fp).replace("{call}", call)
