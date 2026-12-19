"""お泊り: 相手の家に来ている (visit) / あなたの家に招いている (guest) 夜に, 泊まる・泊める (with.stay).

- 聞く: 夜 (20 時〜翌 3 時) に, 相手の家なら「泊まっていってもいい？」, あなたの家なら「泊まっていく？」.
  受けるかは, 好感度・信頼・機嫌・慎重さ (性格の caution)・照れ (modesty)・家に上がる慣れ (相手の家のとき) と, その日の揺らぎ.
  親しくても断られることはある (必ず泊まれる, にはしない). 断られても少し気まずいだけ (機嫌 −1).
- 相手から言い出す: 来ているあいだ, 夜 22 時を過ぎた最初のときに一度だけ考える (受ける見込みの半分くらい).
  「もう遅いし……泊まっていきますか？」/「今日、泊まっていってもいい？」→ 答えるまで with.stay_offer.
- 泊まる: 一緒にいるのを翌朝 (STAY_MORNING 時. 夜中の 0〜5 時に決めたらその日の朝) まで延ばす.
  あなたが寝ても別れたことにならない. 相手も寝る時間には寝ている (泊まっている家で).
  寝るのは別々. 添い寝 (sleep_together) は泊まっているときに頼める. 受けるかはふれあいと同じ判定 (wardrobe.accept. 大胆さ 3).
  受けてくれたら, あなたも同じ時刻から寝た扱い (go_sleep と同じ在席. 泊まっているので別れない. 同居の家でも同じ). 相手から
  「一緒に寝てもいい？」と聞いてくることもある (働きかけ sleep_together_her. 相手が受ける気持ちのときだけ).
  朝になれば, 相手の家ならあなたが帰る / あなたの家なら相手が帰る (いつもの別れ方).
- 一緒にお風呂 (A101): 泊まっている夜 (相手の家・あなたの家. 18 時〜翌 3 時) と同居の家で, 誘える (行動 bath_together. together_why).
  受けるかはふれあいと同じ判定 (大胆さ 3.5. 付き合う前はとても低い). 受けたら, あなたは入浴中・相手は「一緒にお風呂に入っている」.
  相手から誘うこともある (働きかけ bath_together_her). 入ったあとの予定の入浴はしない (clean.bathed).
- お風呂 (12/06): 相手の家に泊まっている夜 (18 時〜翌 3 時) は, お風呂を借りられる.
  頼む (bath_ask): たいていは貸してくれる (慣れ・信頼で上がり, 照れ屋だと少し下がる. 0.55〜0.97). 渋られたら「あとで」(1 時間たてばまた頼める).
  相手から勧める (live): 泊まると決まって少しして, 起きていて手が空いていれば一度だけ考える (世話焼きほど言い出しやすい) → 答えるまで with.bath_offer.
  一度勧められたら, あとで頼んでも必ず貸してくれる. 相手が入っている間・寝ている間は頼めない.
  入るのは家と同じ「お風呂に入る」(solo の bath. 戻るまで入浴中). 入ったら with.bathed (もう勧めない・頼めない).
- 相手のお風呂 (12/06): 泊まっている間も, 相手はいつもの入浴の時間 (生活の型の bath) にお風呂へ行く (以前は「一緒に過ごしている」に
  置き換わって, 入りに行かなかった). 入りに行くとき一度だけ一言 (相手の家「入ってきますね」/ あなたの家「借りてもいいですか」).
  あなたが入っている最中なら, 上がるまで待つ. 汗をかいて先に入った (clean.want_bath) ときは, その一言で済ませる.
- 一人で外出 (12/06): 相手の家に泊まっている間は, 声をかけてから一人で出かけられる (散歩・買い物・外出・走る. 家ですることは
  相手の家ではしない. 家への行き先も選べない). 泊まりは続き, 戻る先は相手の家 (geo.base). 出ている間は離れている (bonds.mode).
  相手の受け止めは, 招いた相手を残して出かけるとき (留守番. core/home.py) と同じ: 引き止める・「じゃあ帰ったら」・待たせた長さで機嫌.
  朝 (帰る時刻) までに戻らなければ, そこで泊まりは終わる (相手からメッセージ).
- 朝, 相手の家でも起こしてよい (泊まっているときだけ. お客のままなら起こさない). 寝床: 相手の家に泊まっている夜, 相手から
  「布団, 敷いておきました」と声をかけてくることがある (働きかけ stay_bed. 応じたら寝る).
"""
import random
import time
from datetime import datetime, timedelta

from . import love as love_mod
from . import places as places_mod

STAY_MORNING = 9.5
LINES = {
    "stay.yes": "……うん、いいですよ。もう遅いですしね",
    "stay.no": "えっと……今日は、ちょっと。ごめんなさい",
    "stay.guest_yes": "いいんですか？ ……じゃあ、お言葉に甘えて",
    "stay.guest_no": "ううん、今日は帰ります。また今度",
    "stay.offer": "もう遅いですし……泊まっていきますか？",
    "stay.guest_offer": "あの……今日、泊まっていってもいいですか？",
    "stay.offer_yes": "（泊まっていくことにした）",
    "stay.offer_no": "そうですか……じゃあ、気をつけて",
    "stay.bath_yes": "どうぞ。タオル、出しておきますね",
    "stay.bath_no": "あ……いま散らかってて。もう少しあとでもいいですか？",
    "stay.bath_offer": "お風呂、先に入ってください。タオルは出しておきますから",
    "stay.bath_take": "（お風呂を借りることにした）",
    "stay.bath_later": "わかりました。入りたくなったら、いつでも言ってくださいね",
    "stay.her_bath": "{fp}、お風呂入ってきますね。適当にくつろいでてください",
    "stay.guest_bath": "あの……お風呂、借りてもいいですか？",
}
SCENE_LABEL = {
    "stay.yes": "泊まっていいか聞いて, 受けてくれた (相手の家)", "stay.no": "泊まっていいか聞いて, 断られた (相手の家)",
    "stay.guest_yes": "泊まっていくか誘って, 受けてくれた (あなたの家)", "stay.guest_no": "泊まっていくか誘って, 断られた (あなたの家)",
    "stay.offer": "相手から, 泊まっていくか聞いてくる (相手の家)", "stay.guest_offer": "相手から, 泊まっていいか聞いてくる (あなたの家)",
    "stay.offer_no": "相手から泊まっていくか聞かれて, 帰ると答えた",
    "stay.bath_yes": "泊まっていて, お風呂を借りたいと頼み, 貸してくれた (相手の家)",
    "stay.bath_no": "泊まっていて, お風呂を借りたいと頼み, 少しあとにしてと言われた (相手の家)",
    "stay.bath_offer": "泊まっていて, 相手からお風呂を先にどうぞと勧める (相手の家)",
    "stay.bath_later": "お風呂を勧められて, あとにすると答えた",
    "stay.her_bath": "泊まっている夜, 相手が自分の家でお風呂に入りに行く (相手の家)",
    "stay.guest_bath": "あなたの家に泊まりに来ていて, お風呂を借りに行く (あなたの家)",
}
BATH_FROM = 18          # お風呂を借りられる時刻 (〜翌 BATH_TO 時)
BATH_TO = 3
BATH_RETRY = 3600       # 渋られてから, また頼めるまで


def night(dt):
    return dt.hour >= 20 or dt.hour < 3


class Stay:
    def __init__(self, app):
        self.app = app

    def rec(self, cid=None):
        """泊まれる形で一緒にいるときの with (相手の家に来ている / 招いている)."""
        w = self.app.bonds.with_rec()
        if not w or w.get("mode") not in ("visit", "guest") or (cid and w.get("cid") != cid):
            return None
        return w

    def staying(self, cid=None):
        w = self.rec(cid)
        return bool(w and w.get("stay"))

    def host_stay(self, w=None):
        """相手の家に泊まっている with (外に出ている間も). 無ければ None."""
        w = w if w is not None else self.app.bonds.with_rec()
        return w if w and w.get("mode") == "visit" and w.get("stay") else None

    def stepped_out(self, w=None, t=None):
        """相手の家に泊まっていて, いまは一人で外に出ている (戻る先は相手の家. 留守番は core/home.py)."""
        return bool(self.host_stay(w)) and hasattr(self.app, "presence") and self.app.presence.at(t or time.time()) in ("out", "work")

    def can_step_out(self):
        """相手の家に泊まっていて, いまその家にいる (一人で外出できる. 家ですることは, 相手の家ではしない)."""
        return bool(self.host_stay()) and not self.stepped_out()

    def guest_day(self, cid):
        """あなたの家に招いていて, 泊まっていかない (いずれ帰る来客)."""
        w = self.rec(cid)
        return bool(w and w["mode"] == "guest" and not w.get("stay"))

    def chance(self, char, st, w, now):
        """受ける見込み (0〜0.9)."""
        app = self.app
        p = st["params"]
        tr = app.traits(char)
        c = 0.1 + (p.get("affection", 50) - 60) / 40.0 + (p.get("trust", 50) - 55) / 60.0 + (p.get("mood", 50) - 50) / 120.0 \
            + float(tr.get("caution", 0)) / 40.0 - max(0.0, float(tr.get("modesty", 0))) / 60.0      # (caution: + ほど心を開きやすい)
        if w["mode"] == "visit":
            c += 0.25 * app.athome.fam(char["id"], st, now)[0]
            if app.care.ill(st, now) and w.get("care"):
                c += 0.2                                   # 看病に来てくれている
        c += app.love.add(char["id"], love_mod.STAY_BONUS)      # 付き合っている (A82)
        if app.quarrel.active(st, now):
            c -= 0.5
        return max(0.0, min(0.9, c))

    def morning(self, now):
        dt = datetime.fromtimestamp(now)
        day = dt.date() if dt.hour < 5 else dt.date() + timedelta(days=1)
        return (datetime(day.year, day.month, day.day) + timedelta(hours=STAY_MORNING)).timestamp()

    def _begin(self, w, char, now):
        app = self.app
        w["stay"] = {"t": now}
        w.pop("stay_offer", None)
        w["until"] = max(float(w.get("until", 0)), self.app.aim.morning(char, self.app.state(char["id"]), now))     # 起きる時刻と朝の予定から (A71)
        w.pop("door", None)
        w.pop("aim", None)          # 前に答えた帰る時刻は, 泊まると決まる前のもの. 聞き直されたら朝の時刻で答える (12/06 の報告)
        app.bonds.save()
        st = app.state(char["id"])
        if (st.get("override") or {}).get("activity") == "guest":
            st["override"] = None                         # 招いた場面から, 泊まっている場面へ (host_scene)
        if w.get("mode") == "visit":
            app.manners.favor(st, "stay", now)            # 泊めてくれた (お礼の心当たり. A119)
        eff, _ = app.bonds.realize(char, st, {"affection": 1, "mood": 2, "loneliness": -6}, "_stay", now)
        return app.apply_effects(st, app.trait_effects(char, eff))

    def ask(self, cid, now=None):
        """泊まっていい？ / 泊まっていく？"""
        app = self.app
        now = now or time.time()
        with app.lock:
            w = self.rec(cid) or self.rec()
            if not w:
                raise ValueError("いまは泊まる・泊める話はできません（相手の家にいるか、家に招いているときに）")
            cid = w["cid"]
            if w.get("stay"):
                raise ValueError("もう泊まることになっています")
            if not night(datetime.fromtimestamp(now)):
                raise ValueError("泊まる話は、夜になってから")
            if w.get("helping"):
                raise ValueError("手伝いの最中です")
            if w.get("stay_asked"):
                raise ValueError("今日はもう聞きました")
            char, st = app.chars[cid], app.state(cid)
            w["stay_asked"] = True
            guest = w["mode"] == "guest"
            if random.random() < self.chance(char, st, w, now):
                d = self._begin(w, char, now)
                key = "stay.guest_yes" if guest else "stay.yes"
            else:
                app.bonds.save()
                d = app.apply_effects(st, app.trait_effects(char, {"mood": -1}))
                key = "stay.guest_no" if guest else "stay.no"
            e = app.note_entry(char, st, now, "_stay_ask", "泊まっていく？" if guest else "泊まっていい？", "🌙", self.line(char, key), d)
            e["stay_ok"] = bool(w.get("stay"))              # 受けてもらえたか (効き目の向きで見分けずに済むように)
            app.save_log(cid)
            app.save_state(cid)
            return {"entry": e, "stay": bool(w.get("stay"))}

    def live(self, cid, now):
        """来ているあいだ (tick): 夜 22 時を過ぎた最初のときに一度だけ, 相手から言い出すか考える."""
        app = self.app
        w = self.rec(cid)
        if w and w.get("stay"):
            return self._her_bath(w, cid, now) or self._bath_offer(w, cid, now)
        if not w or w.get("stay_checked") or w.get("helping"):
            return None
        dt = datetime.fromtimestamp(now)
        if not (dt.hour >= 22 or dt.hour < 3):
            return None
        w["stay_checked"] = True
        char, st = app.chars[cid], app.state(cid)
        if random.random() >= 0.5 * self.chance(char, st, w, now):
            app.bonds.save()
            return None
        w["stay_offer"] = True
        app.bonds.save()
        key = "stay.guest_offer" if w["mode"] == "guest" else "stay.offer"
        return app.note_entry(char, st, now, "_stay_offer", "泊まっていく？", "🌙", self.line(char, key))

    def answer(self, cid, yes, now=None):
        """相手からの「泊まっていく？」に答える."""
        app = self.app
        now = now or time.time()
        with app.lock:
            w = self.rec(cid) or self.rec()
            if not w or not w.get("stay_offer"):
                raise ValueError("いまは聞かれていません")
            cid = w["cid"]
            char, st = app.chars[cid], app.state(cid)
            if yes:
                d = self._begin(w, char, now)
                e = app.note_entry(char, st, now, "_stay_yes", "泊まる", "🌙", self.line(char, "stay.offer_yes"), d)
            else:
                w.pop("stay_offer", None)
                app.bonds.save()
                d = app.apply_effects(st, app.trait_effects(char, {"mood": -1}))
                e = app.note_entry(char, st, now, "_stay_no", "泊まらない", "🌙", self.line(char, "stay.offer_no"), d)
            app.save_state(cid)
            return {"entry": e}

    # ------------------------------------------------------------------ お風呂 (相手の家に泊まっているとき)
    def _bath_time(self, now):
        h = datetime.fromtimestamp(now).hour
        return h >= BATH_FROM or h < BATH_TO

    def bath_here(self, cid=None):
        """相手の家に泊まっていて, お風呂を借りられる時刻 (頼む・入るの前提)."""
        w = self.rec(cid)
        return bool(w and w["mode"] == "visit" and w.get("stay") and self._bath_time(time.time()))

    def _bath_why(self, w, now):
        """いまお風呂を頼めない理由 (頼めるなら None)."""
        app = self.app
        if not (w and w["mode"] == "visit" and w.get("stay")):
            return "お風呂を借りられるのは、相手の家に泊まっているときです"
        if not self._bath_time(now):
            return "お風呂を借りるのは、夜になってから"
        if w.get("bathed"):
            return "もうお風呂は借りました"
        if app.presence.at(now) not in ("here", "idle"):
            return "いまは頼めません"
        char = app.chars[w["cid"]]
        sc = app.scene_at(char, app.state(w["cid"]), datetime.fromtimestamp(now))
        if sc.get("asleep"):
            return "%sは寝ています" % char.get("name", "")
        if sc.get("activity") == "bath":
            return "いま%sが入っています" % char.get("name", "")
        if not w.get("bath_ok") and now - float(w.get("bath_asked", 0)) < BATH_RETRY:
            return "さっき頼んだばかりです"
        return app.body.bath_why()

    def bath_chance(self, char, st, now):
        """お風呂を貸してくれる見込み (泊めるほどの仲なので, たいていは貸す)."""
        app = self.app
        p = st["params"]
        tr = app.traits(char)
        c = 0.78 + 0.15 * app.athome.fam(char["id"], st, now)[0] + (p.get("trust", 50) - 60) / 400.0 \
            - max(0.0, float(tr.get("modesty", 0))) / 80.0
        return max(0.55, min(0.97, c))

    def bath_ask(self, cid=None, now=None):
        """お風呂を借りたいと頼む. 貸してくれたら, そのまま入る (solo の bath)."""
        app = self.app
        now = now or time.time()
        with app.lock:
            w = self.rec(cid) or self.rec()
            why = self._bath_why(w, now)
            if why:
                raise ValueError(why)
            cid = w["cid"]
            char, st = app.chars[cid], app.state(cid)
            w.pop("bath_offer", None)
            ok = bool(w.get("bath_ok")) or random.random() < self.bath_chance(char, st, now)
            if not ok:
                w["bath_asked"] = now
                app.bonds.save()
                e = app.note_entry(char, st, now, "_stay_bath", "お風呂を借りたい", "🛁", self.line(char, "stay.bath_no"), {})
                app.save_state(cid)
                return {"entry": e, "bath": False}
            e = app.note_entry(char, st, now, "_stay_bath", "お風呂を借りたい", "🛁", self.line(char, "stay.bath_yes"), {})
            app.save_state(cid)
            return dict(self._bathe(w, cid, now), entry=e, bath=True)

    def _bathe(self, w, cid, now):
        app = self.app
        w["bathed"] = now
        w.pop("bath_offer", None)
        app.bonds.save()
        return app.solo.bath_at_host()

    def _bath_offer(self, w, cid, now):
        """泊まると決まって少ししてから, 相手から一度だけ「お風呂, 先にどうぞ」(tick)."""
        app = self.app
        if w["mode"] != "visit" or w.get("bath_checked") or w.get("bathed") or not self._bath_time(now):
            return None
        t0 = float(w["stay"].get("t", 0)) if isinstance(w["stay"], dict) else 0.0    # (以前の形・テストでは True だけ)
        if now - t0 < 600 or app.presence.at(now) not in ("here", "idle"):
            return None                                   # 泊まると決まってすぐには言わない. あなたが手を離せないときも
        char, st = app.chars[cid], app.state(cid)
        sc = app.scene_at(char, st, datetime.fromtimestamp(now))
        if sc.get("asleep") or sc.get("activity") == "bath":
            return None
        w["bath_checked"] = True
        carer = max(0.0, float(app.traits(char).get("carer", 0)))
        if random.random() >= min(0.9, 0.45 + 0.45 * carer):        # 世話焼きほど勧める (carer は 0〜1. 前は /20 で差がほぼ出なかった)
            app.bonds.save()                              # 言い出さなかった (頼めば貸してくれる)
            return None
        w["bath_offer"] = w["bath_ok"] = True
        app.bonds.save()
        return app.note_entry(char, st, now, "_stay_bath_offer", "お風呂どうぞ", "🛁", self.line(char, "stay.bath_offer"))

    def _you_bathing(self, t):
        """あなたが (相手の家・自分の家で) いまお風呂に入っている."""
        p = self.app.presence.rec()
        return abs(t - time.time()) < 5 and p.get("mode") == "busy" and (p.get("solo") or {}).get("kind") == "bath"

    def _her_bath(self, w, cid, now):
        """泊まっている間, 相手がいつもの入浴の時間にお風呂へ行く: 一度だけ一言 (tick)."""
        app = self.app
        if w.get("her_bath"):
            return None
        char, st = app.chars[cid], app.state(cid)
        sc = app.scene_at(char, st, datetime.fromtimestamp(now))
        if sc.get("activity") != "bath":
            return None
        w["her_bath"] = now
        app.bonds.save()
        if (st.get("override") or {}).get("from_action") == "_clean_bath":
            return None                                   # 汗をかいて先に入った: そのときに一言済んでいる (core/clean.py)
        if app.presence.at(now) not in ("here", "idle", "busy"):
            return None
        key = "stay.guest_bath" if w["mode"] == "guest" else "stay.her_bath"
        return app.note_entry(char, st, now, "_stay_her_bath", "お風呂に入る", "🛁", self.line(char, key))

    def bath_answer(self, cid, yes, now=None):
        """相手からの「お風呂, 先にどうぞ」に答える."""
        app = self.app
        now = now or time.time()
        with app.lock:
            w = self.rec(cid) or self.rec()
            if not w or not w.get("bath_offer"):
                raise ValueError("いまは勧められていません")
            cid = w["cid"]
            char, st = app.chars[cid], app.state(cid)
            if yes:
                why = self._bath_why(w, now)
                if why:
                    raise ValueError(why)
                e = app.note_entry(char, st, now, "_stay_bath", "お風呂を借りる", "🛁", self.line(char, "stay.bath_take"), {})
                app.save_state(cid)
                return dict(self._bathe(w, cid, now), entry=e, bath=True)
            w.pop("bath_offer", None)
            app.bonds.save()
            e = app.note_entry(char, st, now, "_stay_bath", "あとにする", "🛁", self.line(char, "stay.bath_later"), {})
            app.save_state(cid)
            return {"entry": e, "bath": False}

    # ------------------------------------------------------------------ 場面・できること
    def scene(self, char, base, t):
        """泊まっている間 / 招いている間の相手の場面. 相手の家のふだんの場面は visit.host_scene."""
        w = self.rec(char.get("id"))
        if not w or not w.get("stay") or not (w.get("t", 0) - 60 <= t < w.get("until", 0)):
            return None
        where = places_mod.home_label(self.app, char) if w["mode"] == "visit" else "あなたの家"
        if base.get("activity") == "bath" and not self._you_bathing(t):      # いつもの入浴の時間: 泊まっていても入りに行く
            return dict(base, label="お風呂を借りている" if w["mode"] == "guest" else base.get("label") or "入浴中", location="浴室")
        if base.get("asleep"):
            return dict(base, label="泊まっていて、寝ている" if w["mode"] == "guest" else base.get("label") or "就寝中", location=where)
        pr = self.app.prompts.get("scene.host")
        return dict(base, activity="stay", label="あなたの家に泊まりに来ている" if w["mode"] == "guest" else "家で一緒に過ごしている",
                    location=where, away=False, busy=False, asleep=False, outing=False, pos=pr["pos"], neg=pr["neg"], pkey="scene.host")

    def together_why(self, cid, now=None):
        """一緒にお風呂に入れない理由 (入れるなら None. A101). 泊まっている夜 (相手の家・あなたの家) か, 同居の家で二人のときだけ.
        受けてくれるかは, ふれあいと同じ wardrobe.accept (行動の touch.bold. 付き合う前はとても低く, 付き合っていても断られる)."""
        app = self.app
        now = now or time.time()
        w = self.rec(cid)
        staying = bool(w and w.get("stay"))
        if not staying and not (app.bonds.living() == cid and app.bonds.mode(cid, now) == "home"):
            return "泊まっている夜か、一緒に暮らす家でだけです" if not w else "泊まっていないので、一緒にお風呂には入りません"
        if not self._bath_time(now):
            return "お風呂は夜になってから"
        if staying and w["mode"] == "visit" and w.get("bathed"):
            return "もうお風呂は借りました"
        char = app.chars[cid]
        sc = app.scene_flags(char, app.state(cid), datetime.fromtimestamp(now))
        if sc.get("activity") == "bath":
            return "いま%sが入っています" % char.get("name", "")
        return app.body.bath_why(home=True)

    def allows(self, a, cid):
        """添い寝は, 泊まっているときだけ (相手の家・招いたとき. 同居はこれまでどおり). 受けてくれるかは, ふれあいと同じ判定 (A101.
        以前は好感度・信頼の線で決め打ちしていた). 一緒にお風呂は together_why.
        寝かしつけは, あなたの家に招いて泊まっているときだけ (泊まらない来客は帰る人. 相手の家ではお客なのでしない: core/visit.py)."""
        if a["id"] == "bath_together":
            return self.together_why(cid) or "ok"
        if a["id"] == "tuck_in":
            return "泊まっていかないので、寝かしつけはしません" if self.guest_day(cid) else None
        if a["id"] == "wake":           # 泊めてもらった朝は, 相手の家でも起こしてよい (お客のままなら起こさない: core/visit.py)
            w = self.rec(cid)
            return "ok" if w and w["mode"] == "visit" and w.get("stay") else None
        if a["id"] != "sleep_together" or not self.rec(cid):
            return None
        if not self.staying(cid):
            return "泊まっていないので、添い寝はしません"
        return "ok"

    def together_done(self, char, st, aid, now):
        """一緒にお風呂に入る / 一緒に寝るを受けてくれた (engine.act の反応のあと. A101): あなたも入る / 寝る.
        お風呂: あなたは入浴中 (solo の bath. 声はかけない: 一緒に入るので), 相手は行動の一時シーン. 泊まっていれば, もう借りない・
        相手はその夜一人では入りに行かない. 寝る: あなたも寝た扱い (go_sleep と同じ在席. 泊まっているので別れない)."""
        app = self.app
        w = self.rec(char["id"])
        if aid == "bath_together":
            st["bath_t"] = now                        # 相手が入った (このあとの予定の入浴はしない: clean.bathed)
            if w and w.get("stay"):
                w["bathed"] = w["her_bath"] = now
                w.pop("bath_offer", None)
                app.bonds.save()
            if app.presence.rec().get("mode") == "none":
                try:
                    app.solo.bath_with(host=bool(w and w["mode"] == "visit"))
                except ValueError:
                    pass                              # 入れなかった (疲れきっている など. 出す条件で見てある): 相手だけ入る
            return
        if aid == "sleep_together" and app.presence.rec().get("mode") in ("none", "busy"):
            app.presence.declare("sleep", now)
            app.solo.note("sleep", "%sと一緒に寝た" % char.get("name", ""), now)

    def view(self, cid, now=None):
        w = self.rec(cid)
        if not w:
            return None
        now = now or time.time()
        return {"mode": w["mode"], "staying": bool(w.get("stay")), "offered": bool(w.get("stay_offer")),
                "can_ask": not w.get("stay") and not w.get("stay_asked") and not w.get("helping") and night(datetime.fromtimestamp(now)),
                "bath_offered": bool(w.get("bath_offer")),
                "bath_can_ask": w["mode"] == "visit" and bool(w.get("stay")) and not w.get("bath_offer") and not self._bath_why(w, now)}

    def line(self, char, key):
        app = self.app
        t = app.persona_text(char, key) or LINES[key]
        fp, _, call = app.pronouns(char)
        return t.replace("{fp}", fp).replace("{call}", call)
