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

逆向き (A85 / S93): 相手の家に別の人が来る. どの道でも, あなたの相手は一人か誰もいないか (三人が同じ場にいる形は作らない).
- 予定: circle の予定に home (家主の家で会う. place は外の行き先のまま = 外へ切り替えるときの行き先). 作るときのくじ home_p
  (間柄・向き・傾き・好意. 同居中は少なく, 隠したい相手はさらに少なく. 相手の受け取り vm_view で隠したい相手の見込みが動く).
  登録キャラとの予定 (pairs) は, 家主の写しに home, 来る側の写しに at (家主の id).
- 同居の家: 予定の始まりにあなたが家にいれば外で会うのに切り替える (start_her). 最中にあなたが帰れば鉢合わせ (tick → meet_her).
  別居の家: 約束なしに訪ねた (engine.drop_in) とき最中なら鉢合わせ.
- 鉢合わせ (meet_her. 予定ごとに一度): そっちを優先する見込み prefer_p = 0.08 + 0.55 × その人への向き − 0.45 × あなたへの向き
  (+0.15 隠したい相手). 優先しない → 帰ってもらう (send. 予定はそこで終わる) / 優先する → 別居は門前払い (away) ・同居は連れ出す
  (out. 外で会うのに切り替わる). 来ていたのが登録キャラなら, その人の値も動く.
- 跡: 予定が終わったとき家主の st["vm_her"] に残す (her_close). 半減は家主の几帳面さで, 隠したい相手なら片付けて早い.
  あなたが見つけるのは, 相手の家に上がったとき (places.home_glimpse) と同居の家にいるとき (tick). 来訪ごとに一度だけのくじ.
- 窓 st["vm_q2"] (気づいた trace / 鉢合わせた meet / 聞かされた told / 気づかなかった none): Q_DAYS 日のうちに
  さりげなく聞く (ask)・冗談めかす (joke)・問い詰める (press). 反応しなければ, 閉じるときに相手が受け取る
  (鉢合わせ・濃い跡 → lenient 気づいたのに言ってこない / 薄い → unseen バレていない). 受け取りは vm_view (VIEW_DAYS 日).
遡及: しない (家の予定は版を上げてから作る).
"""
import hashlib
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

# 逆向き: 相手の家に人が来る (A85)
HOME_P = {"friend": {"warm": 0.25, "plain": 0.1}, "classmate": {"warm": 0.25, "plain": 0.1}, "family": 0.3,
          "coworker": 0.04, "boss": 0.0, "suitor": 0.05}
HOME_EX = 0.1                   # 元恋人 × 傾き / 50
HOME_DATE, HOME_DATE_PT = 0.15, 0.35      # 付き合う前のデート (× 傾き / 50) / 付き合っている人
HOME_PEER = ((60, 0.2), (45, 0.08))       # 登録キャラ: 好意 (両向きの平均) がこれ以上
HOME_LIVE, HOME_LIVE_HIDE = 0.7, 0.5      # 同居中 / 同居中の隠したい相手
HOME_MAX = 0.6
VIEW_F = {"lenient": 1.4, "unseen": 1.4, "watched": 0.4}       # 受け取り → 隠したい相手を家に呼ぶ見込み
VIEW_DODGE = {"lenient": -0.1, "unseen": 0.1, "watched": 0.15}  # 受け取り → はぐらかす見込み
VIEW_DAYS = 30
Q_DAYS = 3
FIND_ME = 1.0
QUIET_S = 0.5            # 何もしなかったとき, これ以上の濃さなら「気づいたはず」
HER_KEEP = 8
HOW = ("ask", "joke", "press")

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
    # 逆向き (A85): 相手の家に人が来ていた
    "vm.her_send": "あ、{call}……。いま{who}が来てて。……今日はもう帰ってもらいますね。",
    "vm.her_send_live": "あ、おかえりなさい。……いま{who}が来てて。今日はもう帰ってもらいますね。",
    "vm.her_out": "あ、おかえりなさい。……{who}が来てたんですけど、ちょっと外で話してきますね。",
    "vm.her_away": "あ……{call}。ごめんなさい、いま{who}が来てて。今日はちょっと……また今度でいいですか。",
    "vm.ans_honest": "ああ、{who}が来てたんです。ちょっと家で過ごしてました。",
    "vm.ans_dodge": "え？ ……ちょっと、知り合いが。たいしたことじゃないですよ。",
    "vm.ans_lie": "誰も来てないですよ？ {fp}一人でしたけど。",
    "vm.joke_honest": "ばれました？ {who}が来てたんです。",
    "vm.joke_dodge": "なんですかそれ。……さあ、どうでしょうね。",
    "vm.press_confess": "……ごめんなさい。{who}が来てました。言いにくくて……。",
    "vm.press_deny": "……だから、誰も来てないって言ってるじゃないですか。",
    "vm.press_hurt": "……{who}が来てただけですよ。なんでそんな言い方するんですか。",
    "vm.told": "言いましたよね？ {who}が来るって。",
    "vm.told_press": "……言ったじゃないですか、{who}が来るって。そんなに疑われてるんですか。",
    "vm.none": "え？ なんのことですか？",
}
SCENE_LABEL = {
    "found_jealous": "あなたの家で, ほかの人が来た跡に気づいて口に出す (付き合っていて, 嫉妬. {thing} に見つけた物「洗面所に歯ブラシがもう一本あって」など, {who} に来た人の名前か「誰か」)",
    "found_anxious": "ほかの人が来た跡に気づいて口に出す (付き合っていないが気持ちがある: 焦り)",
    "found_tease": "ほかの人が来た跡に気づいて, からかう (あなたを意識していない. {who} は知っている人の名前)",
    "found_plain": "ほかの人が来た跡に気づいて, 口にするだけ (あなたを意識していない)",
    "meet_live": "同居相手が帰ってきたら, あなたが招いた人がいた (鉢合わせ. あなたを意識している. {who} に来ている人の名前)",
    "meet_live_ok": "同居相手が帰ってきたら, お客さんがいた (気にしない)",
    "her_send": "相手が自分の家に人を呼んでいるところへ, あなたが約束なしに訪ねてきた: その人には帰ってもらって, あなたを上げる ({who} 来ている人の言い方「友達の佐藤さん」「知り合い」など)",
    "her_send_live": "同居の家に人を呼んでいるところへ, あなたが帰ってきた: その人には帰ってもらう ({who} 来ている人の言い方)",
    "her_out": "同居の家に人を呼んでいるところへ, あなたが帰ってきた: その人と外へ出かける (そっちを優先する)",
    "her_away": "自分の家に人を呼んでいるところへ, あなたが約束なしに訪ねてきた: 上げずに帰ってもらう (門前払い)",
    "ans_honest": "あなたに「誰か来てた？」とさりげなく聞かれて, 正直に答える ({who} 来ていた人の言い方)",
    "ans_dodge": "「誰か来てた？」と聞かれて, はぐらかす",
    "ans_lie": "「誰か来てた？」と聞かれて, 誰も来ていないと嘘をつく",
    "joke_honest": "冗談めかして「誰か来てたでしょ」と言われて, 軽く認める",
    "joke_dodge": "冗談めかして言われて, 笑ってはぐらかす",
    "press_confess": "誰が来ていたのかを問い詰められて, 隠していたことを打ち明ける",
    "press_deny": "問い詰められて, 認めずに言い返す (隠している)",
    "press_hurt": "何もやましくないのに問い詰められて, 傷つく",
    "told": "来客のことを聞かれたが, 前もって伝えてあった (言いましたよね)",
    "told_press": "前もって伝えてあったのに問い詰められて, 疑われたことに傷つく",
    "none": "来客のことを聞かれたが, もう話は済んでいる / 思い当たらない",
}
HER_NOTE = {"send": "（{name}の家には、{seen}が来ていた）", "out": "（帰ると、{seen}が来ていた）",
            "away": "（インターホンを鳴らすと、少しして{name}が顔を出した。奥に{seen}がいるようだった）",
            "send_live": "（帰ると、{seen}が来ていた）"}
HER_FOUND = "（{thing}。{who}来ていたらしい）"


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
        live = self.app.bonds.living()          # 同居の家: 同居相手が呼んだ人の跡も薄れる (A85)
        if live:
            st = self.app.state(live)
            for v in st.get("vm_her") or []:
                v["s"] = round(self.her_s(v, now) * f, 4)
                v["st"] = now
            self.app.save_state(live)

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
        if abs(time.time() - t) < 900 and self.me_home(t):     # 逆向き (A85): 同居相手が呼んだ人 (いまの時刻のときだけ)
            x = self.app.circle.plan_at(char, st, t)
            if x and x.get("home") and not x.get("met"):
                kind, text = self.meet_her(char, st, x, t, shared=True)
                self.app.note_entry(char, st, t, "_vm_meet", "来客", "🚪", text)
            else:
                text = self.look_her(char, st, t)
                if text:
                    self.app.note_entry(char, st, t, "_vm_find", "気づいたこと", "👀", text)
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

    # ------------------------------------------------------------------ 逆向き: 相手の家に人が来る (A85)
    def me_home(self, t):
        """あなたが家にいるか (時刻 t). 外で会っている・相手の家にいる間は家にいない."""
        w = self.app.bonds.with_rec() or {}
        if w.get("mode") in ("meet", "visit"):
            return False
        return self.app.presence.at(t) not in ("out", "work")

    def view(self, st, now):
        """相手の受け取り (lenient / unseen / watched. 無ければ None)."""
        v = st.get("vm_view")
        if v and now - float(v.get("t", 0)) < VIEW_DAYS * 86400:
            return v.get("k")
        return None

    def _set_view(self, char, st, k, now):
        st["vm_view"] = {"k": k, "t": now}
        self.app.trace.add("rival", "来客のことの受け取り: %s" % k, char["id"], now)

    def hide(self, char, st, p):
        """隠したい相手: 元恋人・言い寄る人・隠している付き合いの相手."""
        from .circle import HIDE_KINDS
        if not p:
            return False
        return p.get("kind") in HIDE_KINDS or self.app.circle.hide_partner(char, st, p.get("pid")) > 0

    def home_p(self, char, st, p, kind, now=None):
        """その人と kind の予定を, char の家で会う見込み."""
        if not p or kind == "work_after":
            return 0.0
        now = now or time.time()
        k = p.get("kind")
        pull = float((p.get("flags") or {}).get("pull", 0)) / 50.0
        if k == "peer":
            aff = float(p.get("close", 0))
            base = next((v for lo, v in HOME_PEER if aff >= lo), 0.0)
        elif kind == "date":
            pt = self.app.circle.partner(char, st)
            base = HOME_DATE_PT if pt and pt.get("pid") == p.get("pid") else HOME_DATE * pull
        elif k == "ex":
            base = HOME_EX * pull
        else:
            v = HOME_P.get(k, 0.0)
            base = v.get(p.get("tone"), 0.0) if isinstance(v, dict) else v
        hide = self.hide(char, st, p)
        if hide:                            # 隠したい相手は, あなたに気持ちがあるほど呼ばない (ゾッコンならほぼ 0)
            base *= self.lean(char, st, now)
        if self.app.bonds.living() == char["id"]:
            base *= HOME_LIVE * (HOME_LIVE_HIDE if hide else 1.0)
        vw = self.view(st, now)
        if hide and vw:
            base *= VIEW_F[vw]
        return max(0.0, min(HOME_MAX, base))

    def mark_home(self, char, st, p, x, now=None):
        """予定を作るとき (circle): くじで char の家で会うことにする."""
        if random.random() < self.home_p(char, st, p, x.get("kind"), now):
            x["home"] = True
        return x

    def pair_home(self, ca, cb, aff):
        """登録キャラどうしの予定 (pairs): どちらかの家で会うなら, 家主の id (無ければ None)."""
        base = next((v for lo, v in HOME_PEER if aff >= lo), 0.0)
        host = random.choice((ca, cb))
        if self.app.bonds.living() == host["id"]:
            base *= HOME_LIVE
        return host["id"] if random.random() < base else None

    def _go_out(self, char, x, why):
        """家で会う予定を, 外で会うのに切り替える (place はもとの外の行き先)."""
        x["home"] = False
        if x.get("pair") and getattr(self.app, "pairs", None):
            y, b = self.app.pairs.twin(char, x)
            if y is not None:
                y.pop("at", None)
                self.app.save_state(b)
        self.app.trace.add("rival", "家で会う予定を外に: %s" % why, char["id"], time.time(), pid=x.get("pid"))

    def start_her(self, char, st, x, t):
        """家で会う予定の始まり (circle.step): 同居の家にあなたがいれば外で会うのに切り替える (あなたがいるところへは呼ばない).
        本当に家で会ったか (hs: 予定の場面になっている) を決める. 跡はそのときだけ残る."""
        import datetime as _dt
        x["hs"] = False
        if self.app.bonds.living() == char["id"] and self.me_home(x["t0"]):
            self._go_out(char, x, "あなたが家にいた")
            return
        tt = max(x["t0"], min(t, x["t1"] - 60))
        x["hs"] = self.app.scene_at(char, st, _dt.datetime.fromtimestamp(tt)).get("source") == "circle"

    def lean(self, char, st, now=None):
        """隠したい相手に気持ちが向きうる度合い (0〜1). あなたに気持ちがある (付き合っている / 片思い寄り) ときだけ
        circle._lean_out で絞る. 気持ちがないなら誰を家に呼ぶかは本人の自由なので 1 (誘いに応じるかは circle._invite が決める)."""
        c = self.app.circle
        if not (c.aware(char, st) or c.crush(char, st)):
            return 1.0
        return max(0.0, min(1.0, c._lean_out(char, st, now or time.time())))

    def prefer_p(self, char, st, p, now=None):
        """鉢合わせたとき, 来ている人のほうを優先する見込み (あなたを優先する補正はかけない).
        友達・家族は先約として下限 3% を残す. 隠したい相手は下限なしで, lean (あなたに気持ちがあるときだけ絞る) を掛ける."""
        if not p:
            return 0.03
        if p.get("kind") == "peer":
            q = float(p.get("close", 50)) / 100.0 * 0.6
        else:
            fl = p.get("flags") or {}
            q = float(fl["pull"]) / 100.0 if "pull" in fl else float(p.get("close", 30)) / 100.0 * 0.5
        par = st["params"]
        aff = float(par.get("affection", 50))
        love = self.app.love.r(char, st) if getattr(self.app, "love", None) else aff
        s = (aff + float(love)) / 200.0
        if self.hide(char, st, p):
            pr = (0.23 + 0.55 * q - 0.45 * s) * self.lean(char, st, now)
            return max(0.0, min(0.75, pr))
        pr = 0.08 + 0.55 * q - 0.45 * s
        return max(0.03, min(0.75, pr))

    def _seen_label(self, p):
        """あなたから見た, 来ていた人 (登録キャラは名前. ほかは知らない人)."""
        if p.get("kind") == "peer" and p.get("cid") in self.app.chars:
            return self.app.chars[p["cid"]].get("name", p["cid"])
        return "知らない人"

    def meet_her(self, char, st, x, t, shared):
        """相手が家に人を呼んでいる最中に, あなたが来た (別居: 約束なしに訪ねた) / 帰った (同居). 予定ごとに一度.
        (分かれ send / away / out, 本文) を返す. どれも三人が同じ場に残らない."""
        app = self.app
        cid = char["id"]
        p = app.circle.person(char, st, x["pid"]) or {}
        x["met"] = t
        pr = self.prefer_p(char, st, p, t)
        kind = ("out" if shared else "away") if random.random() < pr else "send"
        y, b = app.pairs.twin(char, x) if x.get("pair") and getattr(app, "pairs", None) else (None, None)
        if kind == "send":                  # 帰ってもらう: 予定はそこで終わる
            x["t1"] = t
            if y is not None:
                y["t1"] = t
                app.save_state(b)
        elif kind == "out":                 # 連れ出す: 外で会うのに切り替わり, 相手は出かける
            self._go_out(char, x, "鉢合わせて連れ出した")
        who = app.circle.who_label(char, st, x["pid"])
        note = HER_NOTE["send_live" if shared and kind == "send" else kind]
        text = note.replace("{name}", char.get("name", "")).replace("{seen}", self._seen_label(p)) + "\n" + self.line(char, "vm.her_" + kind + ("_live" if shared and kind == "send" else ""), "", who)
        if b in app.chars:
            self._peer_met(char, b, kind, t)
        self.open_q(char, st, t, x["pid"], "meet", 1.0, told=bool(x.get("sd")))
        app.trace.add("rival", "来客と鉢合わせた (相手の家): %s" % kind, cid, t, pid=x["pid"], shared=shared, pr=round(pr, 3))
        app.save_state(cid)
        return kind, text

    def _peer_met(self, host, b, kind, t):
        """来ていたのが登録キャラ: その人の値も動く (帰らされた / 優先された. あなたを意識していれば, 家主との間柄を目の前で見た)."""
        app = self.app
        cb, sb = app.chars[b], app.state(b)
        if kind == "send":
            app.apply_effects(sb, {"mood": -3, "stress": 2}, t)
            app.change_affinity(b, host["id"], -round(random.uniform(1, 3), 2))
        else:
            app.change_affinity(b, host["id"], round(random.uniform(0, 2), 2))
        if app.bonds.aware(b):
            app.bonds.notice(cb, sb, host["id"], t, again=host["id"] in (sb.get("jealous") or {}), k=0.4)
        app.save_state(b)

    # 跡
    def her_s(self, v, t):
        return float(v.get("s", 0)) * 0.5 ** (max(0.0, t - float(v.get("st", v["t1"]))) / 86400.0 / float(v.get("half", HALF_DAYS)))

    def her_close(self, char, st, x, now):
        """家で会う予定が終わった (circle.step): 家主の家に跡が残る."""
        if not x.get("hs") or not (x.get("home") or x.get("met")):
            return
        app = self.app
        p = app.circle.person(char, st, x["pid"]) or {}
        h = max(0.0, float(x["t1"]) - float(x["t0"])) / 3600.0
        base = 0.25 + 0.35 * min(1.0, h / 4.0) + (0.15 if x.get("kind") in ("meal", "drink") else 0.0)
        if p.get("kind") == "peer" and p.get("cid") in app.chars:
            mess = 1.4 - 0.8 * self._neat01(app.chars[p["cid"]])
        else:                               # 交友の人: 人ごとに決まった散らかしやすさ
            mess = 0.7 + 0.6 * int(hashlib.md5(str(x["pid"]).encode("utf-8")).hexdigest()[:4], 16) / 65535.0
        half = HALF_DAYS * (1.6 - 0.8 * self._neat01(char)) * (0.5 if self.hide(char, st, p) and app.bonds.aware(char["id"]) else 1.0)
        t1 = float(x["t1"])
        v = {"pid": x["pid"], "t0": x["t0"], "t1": t1, "meal": x.get("kind") in ("meal", "drink"), "s": round(base * mess, 3),
             "st": t1, "half": round(half, 3), "me": bool(x.get("met")), "told": bool(x.get("sd"))}
        vs = st.setdefault("vm_her", [])
        vs.append(v)
        keep = [w for w in vs if now - float(w["t1"]) < KEEP_DAYS * 86400 and self.her_s(w, now) >= MIN_S]
        st["vm_her"] = keep[-HER_KEEP:]

    def _her_who(self, char, st, v, s):
        """跡を見て誰か分かるか: 聞かされていた → その言い方. 登録キャラなら濃いほど. ほかは分からない (None)."""
        app = self.app
        p = app.circle.person(char, st, v["pid"]) or {}
        if v.get("told"):
            from .bind import HIDE_WORD
            return HIDE_WORD.get(p.get("kind")) or app.circle.who_label(char, st, v["pid"])
        if p.get("kind") == "peer" and random.random() < ID_BASE + ID_S * min(1.0, s):
            return self._seen_label(p)
        return None

    def look_her(self, char, st, now):
        """あなたが相手の家にいる (上がった / 同居の家にいる): 来ていた人の跡に気づくか. 来訪ごとに一度だけ. 文 (無ければ None)."""
        vs = [v for v in st.get("vm_her") or [] if not v.get("me") and float(v["t1"]) <= now]
        if not vs:
            return None
        out = None
        for v in sorted(vs, key=lambda w: -self.her_s(w, now)):
            v["me"] = True
            s = self.her_s(v, now)
            if out is not None or s < MIN_S:
                continue
            if random.random() < 1 - math.exp(-FIND_ME * s):
                who = self._her_who(char, st, v, s)
                pool = THINGS["cook"] + THINGS["plain"] if v.get("meal") else THINGS["plain"]
                thing = random.choice(pool).replace("{fp}", char.get("name", ""))
                out = HER_FOUND.replace("{thing}", thing).replace("{who}", who + "が" if who else "誰か")
                self.open_q(char, st, now, v["pid"], "trace", s, v.get("told"))
                self.app.trace.add("rival", "相手の家の来客の跡に気づいた", char["id"], now, pid=v["pid"], s=round(s, 3))
            else:                           # 気づかなかった: 相手の受け取り (バレていない / 気づいたはず) のもとだけ残す
                self.open_q(char, st, now, v["pid"], "none", s, v.get("told"))
        return out

    # 窓とあなたの反応
    def open_q(self, char, st, t, pid, how, s, told=False):
        q = st.get("vm_q2")
        if q and not q.get("ans") and t - float(q["t"]) < Q_DAYS * 86400:
            if how == "none" and q.get("how") != "none":
                return                      # 開いている窓を「気づかなかった」で上書きしない
            self._close_q(char, st, t)
        st["vm_q2"] = {"t": t, "pid": pid, "how": how, "s": round(float(s), 3), "told": bool(told)}

    def _close_q(self, char, st, now):
        """窓が閉じる: 反応していなければ, 相手が受け取る (聞かされていた来客は, 隠すことがないので何も思わない)."""
        q = st.pop("vm_q2", None)
        if not q or q.get("ans") or q.get("told"):
            return
        self._set_view(char, st, "lenient" if q.get("how") == "meet" or float(q.get("s", 0)) >= QUIET_S else "unseen", now)

    def step_her(self, char, st, t):
        """circle.step から: 窓が Q_DAYS 日で閉じる."""
        q = st.get("vm_q2")
        if q and t - float(q["t"]) >= Q_DAYS * 86400:
            self._close_q(char, st, t)

    def q_open(self, char, st, now):
        """反応 (聞く・冗談めかす・問い詰める) ができるか."""
        q = st.get("vm_q2")
        return bool(q and q.get("how") != "none" and not q.get("ans") and now - float(q["t"]) < Q_DAYS * 86400)

    def told(self, char, st, x, now):
        """家の予定のことを, 相手があとで話した (circle.tell): 窓を開く."""
        self.open_q(char, st, now, x["pid"], "told", 0.0, told=True)

    def answer(self, char, st, how, now):
        """あなたの反応への答え: (セリフのキー "vm.〜" の後ろ, 置き換え). 効き目は bonds.realize."""
        app = self.app
        if not self.q_open(char, st, now):
            return "none", {"who": ""}
        q = st["vm_q2"]
        q["ans"] = how
        p = app.circle.person(char, st, q["pid"]) or {}
        hide = self.hide(char, st, p)
        from .bind import HIDE_WORD
        who = HIDE_WORD.get(p.get("kind")) or app.circle.who_label(char, st, q["pid"])
        eff, vw = {}, None
        if q.get("told"):
            key = "told_press" if how == "press" else "told"
            if how == "press":
                eff = {"mood": -3, "trust": -2}
                app.bind.note(char, st, 0.5, now, "伝えてあった来客を問い詰めた")
        elif how in ("ask", "joke"):
            dodge = 0.1 + app.circle.hide_shift(char, st, q["pid"]) + VIEW_DODGE.get(self.view(st, now), 0.0) + (0.15 if how == "joke" else 0.0)
            if random.random() < max(0.03, min(0.9, dodge)):
                lie = how == "ask" and app.circle.hide_partner(char, st, q["pid"]) > 0 and random.random() < 0.5
                key = "ans_lie" if lie else how.replace("ask", "ans") + "_dodge"
            else:
                key = how.replace("ask", "ans") + "_honest"
                app.circle.learn(char, st, q["pid"], "talk", now)
            if how == "joke":
                vw = "lenient"
                if not hide:
                    eff = {"mood": 1}
        else:                               # 問い詰める
            vw = "watched"
            if hide:
                pull = float((p.get("flags") or {}).get("pull", 40)) / 100.0
                if random.random() < 0.35 + 0.3 * (1 - pull):
                    key = "press_confess"
                    eff = {"mood": -3, "stress": 3}
                    app.circle.discover(char, st, now, "press")       # 隠している付き合いなら発覚 (問い詰めるコマンドへ)
                else:
                    key = "press_deny"
                    eff = {"mood": -4, "trust": -3}
            else:
                key = "press_hurt"
                eff = {"mood": -5, "trust": -4}
                app.bind.note(char, st, 1.0, now, "来客のことを問い詰めた")
        if eff:
            eff, _ = app.bonds.realize(char, st, eff, "vm_" + how, now)
            app.apply_effects(st, app.trait_effects(char, eff))
        if vw:
            self._set_view(char, st, vw, now)
        st.pop("vm_q2", None)
        app.trace.add("rival", "来客のことに答えた: %s → %s" % (how, key), char["id"], now, pid=q["pid"], hide=hide)
        return key, {"who": who}

    # ------------------------------------------------------------------ セリフ
    def line(self, char, key, thing, who):
        app = self.app
        t = app.persona_text(char, key) or LINES[key]
        fp, _, call = app.pronouns(char)
        return t.replace("{thing}", thing).replace("{who}", who).replace("{fp}", fp).replace("{call}", call)
