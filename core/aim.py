"""いられる時間のつもり (A71・S76. 12/02).

以前は, あなたの家に来た / 相手の家に行った ときのいられる時間が一律 3 時間 (設定 visit_hours) で, 画面の「あと〇分」に
そのまま出ていた. お出かけ先の時間 (カフェ 90 分など) も行き先の minutes の決め打ち, お泊りの朝も 9 時半の決め打ちだった.
いまは相手の事情から「何時ごろ帰るつもりか」を決め, 画面には出さない (聞けば答える・15 分前に言ってくれる).

- 置き場所: つもりの時刻は, 今までの期限の値をそのまま使う (家 = with.until / お出かけ = 一時シーンの until /
  お泊り = with.until の朝). 同じ記録に aim = {hard, told, next} と, 引き止めた回数 more (parting.cut_hold と同じ数).
- 決め方 (decide): もとの長さ × (0.75 + 0.6 × いたい見込み parting.want) × 疲れ × 乱数 0.85〜1.2.
  上限 hard = 予定を 15 分刻みで 12 時間先まで見て, 新しく出かける / 手が離せない予定が始まる・寝る時刻 − 帰り支度. 下限 30 分.
- お泊りの朝 (morning): 相手が起きる時刻から 1〜2.5 時間. 出かける予定の 30 分前・13 時まで.
- 揺れ (drift): 会っている間 30 分ごと. 楽しければ少し延び, 疲れ・眠い・機嫌が悪ければ早まる. 答えたあとに 30 分以上ずれたら,
  punctual の見込みで言い直す (aim.later / aim.earlier).
- 聞く (ask): 時刻で言う / ぼかす / 決めてない (punctual しだい).
- もう少しいて (more): いたい見込み × 0.5^回数 と, 次の予定の動かしにくさ (hard) しだい. 何度も頼むと重く受け取る人もいる.
- 玄関 (door): 時間が来たら, すぐ別れず「じゃあ, 帰るね」(leave_door_*) を出して 5 分待つ. 返事がなければ帰る.
泊まり (朝の時刻は決めるだけ. 揺らさない)・留守番・手伝い・同居は, 聞く・引き止める・玄関の対象外.
- 場面で言い方が変わる (12/05): あなたの家に来ている (guest) は相手が帰る側, 相手の家 (visit. 泊まりの朝も) はあなたが帰る側で,
  相手は迎える側の言い方で答える (aim.host.* / more.host.*), 外で会っている (meet) は一緒にいられる時間. ボタンの名前も場面ごと (LABEL).
"""
import random
import time
from datetime import datetime, timedelta

from . import alcohol as alc_mod

STEP = 15 * 60
LOOK = 12 * 3600
MIN_LEN = 30 * 60
PREP = {"guest": 30 * 60, "meet": 30 * 60, "visit": 15 * 60}   # 帰り支度 (次の予定の前に, ここを出る)
DRIFT_EVERY = 30 * 60
ASK_AGAIN = 20 * 60
STILL = 90 * 60          # まだこれだけあれば「まだ帰らないよ」
DOOR_WAIT = 6 * 60       # 玄関で言ってから, 返事を待つ長さ (働きかけの待ちは 5 分)
DOOR_AP = {"guest": "leave_door_guest", "visit": "leave_door_visit", "meet": "leave_door_meet"}
DOOR_ACTION = {"guest": "see_off", "visit": "leave_visit", "meet": "go_home"}
FIXED_STYLE = None       # テスト用: 答え方を決める (exact / vague / none)
LINES = {
    "aim.exact": "{t}ごろには帰ろうかなと思ってます。",
    "aim.vague": "{t}くらいかな。はっきりは決めてないです。",
    "aim.none": "うーん、特に決めてないです。",
    "aim.again": "さっき言った通りですよ。{t}ごろかな。",
    "aim.later": "あ、やっぱり{t}ごろまでいられそうです。",
    "aim.earlier": "ごめんなさい、やっぱり{t}ごろには帰らないと。",
    "more.still": "まだ帰りませんよ。大丈夫です。",
    "more.yes": "……じゃあ、もう少しだけ。",
    "more.no": "ごめんなさい、今日はそろそろ。",
    "more.cant": "このあと予定があって……ごめんなさい。",
    "more.heavy": "……そんなに何度も言われると、ちょっと困ります。",
    # 相手の家 (帰るのはあなた): 迎える側の言い方
    "aim.host.exact": "{t}ごろまでなら大丈夫ですよ。",
    "aim.host.vague": "{t}くらいまでなら。はっきりは決めてないです。",
    "aim.host.none": "特に決めてないです。ゆっくりしていってください。",
    "aim.host.again": "さっき言った通り、{t}ごろまでなら大丈夫ですよ。",
    "aim.host.later": "{t}ごろまでいてもらっても大丈夫になりました。",
    "aim.host.earlier": "ごめんなさい、{t}ごろまでにしてもらえますか。",
    "more.host.still": "まだ大丈夫ですよ。ゆっくりしていってください。",
    "more.host.yes": "いいですよ。もう少しいてください。",
    "more.host.no": "ごめんなさい、今日はそろそろ……。",
}
# ボタン (と記録) の名前: (聞く, 引き止める). guest = あなたの家に来ている / host = 相手の家 / meet = 外で会っている
LABEL = {"guest": ("いつまでいられるか聞く", "引き止める"), "host": ("いつまでいていいか聞く", "もう少しいたいと頼む"),
         "meet": ("いつまで一緒にいられるか聞く", "もう少し一緒にいたいと頼む")}
HOST_KEYS = ("aim.exact", "aim.vague", "aim.none", "aim.again", "aim.later", "aim.earlier", "more.still", "more.yes", "more.no")
SCENE = {
    "aim.exact": "「何時までいられる？」と聞かれて, 時刻ではっきり答える ({t} に時刻. 例: 5時半)",
    "aim.vague": "「何時までいられる？」と聞かれて, ぼかして答える ({t} にだいたいの時間帯. 例: 夕方)",
    "aim.none": "「何時までいられる？」と聞かれて, 決めていないと答える",
    "aim.again": "「何時までいられる？」を, 少し前にも聞かれた ({t} に前に答えた時刻か時間帯)",
    "aim.later": "前に答えた帰る時刻より, 遅くまでいられそうになって言い直す ({t} に時刻)",
    "aim.earlier": "前に答えた帰る時刻より, 早く帰ることになって言い直す ({t} に時刻)",
    "more.still": "「もう少しいて」と言われたが, まだ帰るつもりはない",
    "more.yes": "「もう少しいて」と言われて, 応じる",
    "more.no": "「もう少しいて」と言われて, 断る (気持ち・疲れ)",
    "more.cant": "「もう少しいて」と言われて, 次の予定があって断る",
    "more.heavy": "「もう少しいて」を何度も言われて, 重く感じている",
    "aim.host.exact": "相手の家で「いつまでいていい？」と聞かれて, 時刻ではっきり答える ({t} に時刻)",
    "aim.host.vague": "相手の家で「いつまでいていい？」と聞かれて, ぼかして答える ({t} にだいたいの時間帯)",
    "aim.host.none": "相手の家で「いつまでいていい？」と聞かれて, 決めていない (ゆっくりしていって)",
    "aim.host.again": "相手の家で「いつまでいていい？」を, 少し前にも聞かれた ({t})",
    "aim.host.later": "相手の家で, 前に答えた時刻より遅くまでいてもらえることになって言い直す ({t})",
    "aim.host.earlier": "相手の家で, 前に答えた時刻より早く帰ってもらうことになって言い直す ({t})",
    "more.host.still": "相手の家で「もう少しいたい」と言われたが, まだ時間はある",
    "more.host.yes": "相手の家で「もう少しいたい」と言われて, 応じる",
    "more.host.no": "相手の家で「もう少しいたい」と言われて, 断る",
}
VAGUE = ((5, "朝のうち"), (10, "お昼前"), (12, "お昼すぎ"), (15, "夕方"), (18, "夜"), (21, "夜遅く"), (24, "夜中"))


def clock(t):
    """話し言葉の時刻 (5時半・11時15分. 午後は 12 を引く)."""
    d = datetime.fromtimestamp(t)
    h = d.hour % 12 or 12
    m = d.minute
    return "%d時" % h + ("" if m == 0 else "半" if m == 30 else "%d分" % m)


def day_word(t, now):
    """答える時刻が, 明け方 5 時を区切りにして翌日なら「明日の」(泊まりの朝の時刻を, 今夜の時刻に読ませない)."""
    def day(x):
        return (datetime.fromtimestamp(x) - timedelta(hours=5)).date()
    return "明日の" if day(t) > day(now) else ""


def vague(t):
    h = datetime.fromtimestamp(t).hour
    h = h + 24 if h < 5 else h
    out = VAGUE[0][1]
    for start, word in VAGUE:
        if h >= start:
            out = word
    return "夜中" if h >= 24 else out


def round_to(t, step):
    return round(t / step) * step


class Aim:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ いまの記録
    def rec(self, cid, now=None):
        """(記録, 形). 形: guest / visit / meet / stay. つもりで動いていなければ (None, None)."""
        app = self.app
        now = now or time.time()
        if cid not in app.chars:
            return None, None
        char, st = app.chars[cid], app.state(cid)
        w = app.bonds.with_rec() or {}
        if w.get("cid") == cid and w.get("mode") in ("visit", "guest") and w.get("stay"):
            return w, "stay"
        h = app.parting._at_home(char, st, now)
        if h:
            return h, h["mode"]
        ov = app.parting._meeting_out(char, st, now)
        if ov:
            return ov, "meet"
        return None, None

    def host(self, r, kind):
        """相手の家にいる (帰るのはあなた): 泊まりなら, 泊まっている所で."""
        return kind == "visit" or (kind == "stay" and r.get("mode") == "visit")

    def side(self, r, kind):
        return "host" if self.host(r, kind) else "meet" if kind == "meet" else "guest"

    def key(self, r, kind, key):
        """場面のセリフの鍵: 相手の家では迎える側の言い方."""
        return key.replace(".", ".host.", 1) if self.host(r, kind) and key in HOST_KEYS else key

    def set_until(self, cid, r, kind, t):
        app = self.app
        r["until"] = t
        if kind in ("guest", "visit", "stay"):
            st = app.state(cid)
            if (st.get("override") or {}).get("activity") == "guest":
                st["override"]["until"] = t
            elif kind == "guest" and not st.get("override"):
                st["override"] = app._guest_override("invite_home", time.time())     # 期限で消えた来ている場面を戻す (玄関で待つ間も)
            app.bonds.save()
        app.save_state(cid)

    # ------------------------------------------------------------------ 決める
    def hard(self, char, kind, now):
        """外せない次の予定の始まり − 帰り支度. 寝る時刻・新しく出かける / 手が離せない予定が始まる所. 無ければ 12 時間先."""
        app = self.app
        prev = app.scheduled_scene(char, datetime.fromtimestamp(now))
        free = not (prev.get("away") or prev.get("busy") or prev.get("asleep"))
        t = now + STEP
        end = now + LOOK
        while t < end:
            s = app.scheduled_scene(char, datetime.fromtimestamp(t))
            busy = s.get("away") or s.get("busy")
            if s.get("asleep") or (busy and free):
                break
            free = not busy
            t += STEP
        return max(now + MIN_LEN, t - PREP.get(kind, 30 * 60))

    def decide(self, char, st, kind, base, now):
        """来た / 出かけたときの「何時ごろ帰るつもりか」. (つもりの時刻, aim の記録)."""
        app = self.app
        p = st["params"]
        want = app.parting.want(char, st, "see_off", now)
        f = (0.75 + 0.6 * want) * random.uniform(0.85, 1.2)
        if p.get("energy", 60) < 35:
            f *= 0.75
        if p.get("sleepiness", 0) >= 70:
            f *= 0.7
        f *= alc_mod.length_mult(alc_mod.her_stage(app, char, st, now))   # 酔うと長居しがち (S86)
        hard = self.hard(char, kind, now)
        until = min(hard, now + max(MIN_LEN, float(base) * f))
        app.trace.add("aim", "いられる時間のつもり", char["id"], now, kind=kind, base=int(base // 60),
                      mins=int((until - now) // 60), hard=hard, want=round(want, 2))
        return until, {"hard": hard, "next": now + DRIFT_EVERY}

    def morning(self, char, st, now):
        """泊まった翌朝, 帰る / 帰すつもりの時刻: 起きてから 1〜2.5 時間. 出かける予定の 30 分前・13 時まで."""
        app = self.app
        dt = datetime.fromtimestamp(now)
        day = dt.date() if dt.hour < 5 else dt.date() + timedelta(days=1)
        t = datetime(day.year, day.month, day.day, 4).timestamp()
        noon = datetime(day.year, day.month, day.day, 13).timestamp()
        wake = None
        while t < noon:
            if not app.scheduled_scene(char, datetime.fromtimestamp(t)).get("asleep"):
                wake = t
                break
            t += STEP
        wake = wake or datetime(day.year, day.month, day.day, 7, 30).timestamp()
        want = app.parting.want(char, st, "see_off", now)
        until = wake + 3600 * (1.0 + 1.5 * min(1.0, want / 0.9) * random.uniform(0.7, 1.1))
        t = wake
        while t < min(until + 30 * 60, noon):      # 帰り支度の 30 分ぶん先まで見る
            s = app.scheduled_scene(char, datetime.fromtimestamp(t))
            if s.get("away") or s.get("busy"):
                until = t - 30 * 60
                break
            t += STEP
        return max(wake + 30 * 60, min(until, noon))

    # ------------------------------------------------------------------ 揺れ
    def drift(self, char, st, now):
        """会っている間 (tick): 30 分ごとに, 楽しければ少し延び, 疲れ・眠い・機嫌が悪ければ早まる. 言い直したら記録を返す."""
        app = self.app
        cid = char["id"]
        r, kind = self.rec(cid, now)
        if not r or kind == "stay" or r.get("door") or float(r.get("warned", 0)) == float(r.get("until", 0)):
            return None
        a = r.setdefault("aim", {})
        if "hard" not in a:
            a["hard"] = self.hard(char, kind, now)          # 版を上げる前から来ている相手: 上限はここで求める (期限は決め直さない)
        if now < float(a.get("next", 0)):
            return None
        a["next"] = now + DRIFT_EVERY
        p = st["params"]
        until = float(r["until"])
        d = 0.0
        if p.get("energy", 60) < 35 or p.get("sleepiness", 0) >= 70:
            d = -random.uniform(10, 30) * 60
        elif p.get("mood", 50) < 40:
            d = -random.uniform(10, 20) * 60
        elif p.get("mood", 50) >= 65 and p.get("energy", 60) >= 50 and random.random() < 0.5:
            d = random.uniform(5, 20) * 60
        new = max(min(until + d, float(a["hard"])), min(until, now + 20 * 60))
        e = None
        if abs(new - until) >= 60:
            self.set_until(cid, r, kind, new)
            app.trace.add("aim", "つもりが揺れた", cid, now, kind=kind, mins=int((new - until) // 60))
            told = a.get("told")
            if told and abs(new - float(told)) >= 30 * 60 and random.random() < float(app.traits(char).get("punctual", 0.75)):
                key = self.key(r, kind, "aim.later" if new > float(told) else "aim.earlier")
                a["told"] = new
                e = app.note_entry(char, st, now, "_aim_change", "帰る時刻", "🕰", self.line(char, key, clock(round_to(new, 900))))
        if kind in ("guest", "visit"):
            app.bonds.save()
        app.save_state(cid)
        return e

    # ------------------------------------------------------------------ 聞く・引き止める
    def _target(self, cid, now):
        app = self.app
        r, kind = self.rec(cid, now)
        if not r:
            w = app.bonds.with_rec() or {}
            if w.get("cid") in app.chars:
                r, kind = self.rec(w["cid"], now)
                cid = w["cid"]
        if not r:
            raise ValueError("いまは、一緒にいる相手がいません（来ている・相手の家にいる・お出かけの間に）")
        return cid, r, kind

    def ask(self, cid, now=None):
        """「何時までいられる？」: 時刻で言う / ぼかす / 決めてない (性格の punctual しだい)."""
        app = self.app
        now = now or time.time()
        with app.lock:
            cid, r, kind = self._target(cid, now)
            char, st = app.chars[cid], app.state(cid)
            a = r.setdefault("aim", {})
            until = float(r["until"])
            pun = float(app.traits(char).get("punctual", 0.75))
            # 「さっき言った通り」は, 答えた時刻がいまも同じときだけ (泊まると決まった・延びた・揺れたあとに, 前の時刻を返さない.
            # 12/06 の報告. 以前の版で残った記録にも, この比べ方でそのまま効く)
            if now - float(a.get("asked_t", 0)) < ASK_AGAIN and a.get("said") and abs(float(a.get("told") or 0) - until) < 60:
                key, t = "aim.again", a["said"]
            else:
                style = FIXED_STYLE
                if not style:
                    x = random.random()
                    style = "exact" if x < pun - 0.2 else "none" if x > 1 - (0.1 + (1 - pun) * 0.3) else "vague"
                if style == "exact":
                    # 酔っていると、答える時刻がずれる (S86. ±段階×20分)
                    shift = alc_mod.time_shift_min(alc_mod.her_stage(app, char, st, now)) * 60
                    t = day_word(until + shift, now) + clock(round_to(until + shift, 900 if pun >= 0.85 else 1800))
                    a["told"] = until
                elif style == "vague":
                    t = day_word(until, now) + vague(until)
                    a["told"] = until
                else:
                    t = ""
                    a.pop("told", None)
                key = "aim." + style
                a["said"] = t or None
            a["asked_t"] = now
            if kind in ("guest", "visit", "stay"):
                app.bonds.save()
            st["last_interaction"] = now
            app.presence.touch(now)
            key = self.key(r, kind, key)
            e = app.note_entry(char, st, now, "_aim_ask", LABEL[self.side(r, kind)][0], "🕰", self.line(char, key, t))
            app.trace.add("aim", "何時までいられる？", cid, now, kind=kind, key=key, until=until)
            app.save_state(cid)
            return {"entry": e}

    def more(self, cid, now=None):
        """「もう少しいて」: まだ帰らない / 応じる / 断る / 予定がある / 何度も頼まれて重い."""
        app = self.app
        now = now or time.time()
        with app.lock:
            cid, r, kind = self._target(cid, now)
            if kind == "stay":
                raise ValueError("泊まっていくことになっています")
            char, st = app.chars[cid], app.state(cid)
            a = r.setdefault("aim", {})
            if "hard" not in a:
                a["hard"] = self.hard(char, kind, now)
            until, hard = float(r["until"]), float(a["hard"])
            n = int(r.get("more", 0))
            deltas = {}
            if until - now >= STILL:
                key = "more.still"
            elif hard - max(until, now) < 15 * 60:
                key = "more.cant"
            else:
                pr = app.parting.want(char, st, DOOR_ACTION[kind], now) * 0.5 ** n
                if random.random() < pr:
                    key = "more.yes"
                    self.set_until(cid, r, kind, min(hard, max(until, now) + random.uniform(30, 60) * 60))
                    r.pop("door", None)
                else:
                    key = "more.no"
                r["more"] = n + 1
                dep = app.attach.factor(char, st, "dependence")
                if n >= 1 and random.random() < 0.15 * n * max(0.2, 1.2 - dep):
                    key = "more.heavy" if key == "more.no" else key
                    deltas = app.apply_effects(st, app.trait_effects(char, {"mood": -2, "affection": -1}))
            if kind in ("guest", "visit"):
                app.bonds.save()
            st["last_interaction"] = now
            app.presence.touch(now)
            key = self.key(r, kind, key)
            e = app.note_entry(char, st, now, "_aim_more", LABEL[self.side(r, kind)][1], "🫶", self.line(char, key), deltas)
            app.trace.add("aim", "もう少しいて", cid, now, kind=kind, key=key, n=n, until=r.get("until"))
            app.save_state(cid)
            return {"entry": e, "key": key}

    def cap(self, char, r, kind, t, now):
        """延ばすときの上限 (次の予定). 上限を求めていなければ, ここで."""
        a = r.setdefault("aim", {})
        if "hard" not in a:
            a["hard"] = self.hard(char, kind, now)
        return min(t, float(a["hard"]))

    # ------------------------------------------------------------------ 玄関
    def door(self, char, st, r, kind, now):
        """時間が来た: 「じゃあ, 帰るね」を出して少し待つ (期限を DOOR_WAIT 延ばす). 出したら True.
        もう言った / 出せない (ゲーム中など) なら False (今までどおり, その場で別れる)."""
        app = self.app
        if r.get("door") or kind not in DOOR_AP:
            return False
        if st.get("game") or app.phonetalk.rec():
            return False
        if (st.get("approach") or {}).get("id"):
            st["approach"] = None                 # 「そろそろ帰る」に返事がないまま時間が来た
        d = datetime.fromtimestamp(now)
        e = app.presence.fire(char, st, now, app.context(char, st, d, app.scene_at(char, st, d)), force=DOOR_AP[kind])
        if not e:
            return False
        r["door"] = now
        st["part_her"] = now
        self.set_until(char["id"], r, kind, now + DOOR_WAIT)
        app.trace.add("aim", "玄関で「帰るね」", char["id"], now, kind=kind)
        return True

    # ------------------------------------------------------------------ 画面・セリフ
    def view(self, cid, now=None):
        now = now or time.time()
        r, kind = self.rec(cid, now)
        if not r:
            return None
        lab = LABEL[self.side(r, kind)]
        return {"kind": kind, "can_more": kind != "stay" and not r.get("door"), "ask_label": lab[0], "more_label": lab[1]}

    def line(self, char, key, t=""):
        app = self.app
        s = app.persona_text(char, key) or LINES[key]
        fp, _, call = app.pronouns(char)
        return s.replace("{fp}", fp).replace("{call}", call).replace("{t}", t)
