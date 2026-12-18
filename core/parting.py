"""別れぎわ (解散して家に帰る・相手の家から帰る・送っていく): 相手が応じるか.

以前は押せば必ず別れていて, 「もう帰るんですか？」と言わせても何も変わらなかった. 現実的に:
- もっと一緒にいたいか (want): 機嫌・好感度・寂しさ・依存度・会ってからの長さ (来たばかりなら「もう？」)・疲れ・時間帯
- いたくても, それを口に出すか (voice): 自分から来る度合い (approach)・遠慮 (modesty)・仲・依存度.
  献身的なほど, あなたに合わせて飲み込む (言い出したのはあなたなので, 断りにくい)
  - 口に出せば引き止める: その場は別れない (反応 part=hold. コマンドは効かない)
  - 飲み込めば応じる: 名残惜しそう (part=reluctant. 機嫌が少し下がる)
- 引き止められたあと, 30 分のうちにもう一度言えば, それでも帰る (part=insist. 寂しがる)
- いたいと思っていなければ, ふつうに応じる (part=ok)
反応の条件 part (ok / reluctant / hold / insist). 画面のボタンは, 引き止められている間は確かめてから (available の confirm).

相手からの切り上げ (A41・S34): 会っている間に, 相手から早めに帰ると言い出す (疲れ・眠い・体調・明日が早い・急な連絡・気分).
- 会って CUT_FIRST (45 分) から CUT_EVERY (30 分) ごとに, その時の相手の状態で考え直す (cut_chance. ふつう 1 割未満. 疲れ・眠気・
  体調・機嫌・ストレス・明日が早いで上がり, 仲がいいほど・最近切り上げたばかりほど下がる). 1 回の見込みは, 状態が変わらなければ
  会って 45〜150 分のうち (CUT_ROLLS 回) で合わせて cut_chance になるように割る (11/29 まで: 会ったときに一度だけ決めていて,
  あとで疲れても・眠くなっても考え直さなかった). 当たれば, その 30 分のうちに言い出す. 言い出すのは会っている間に一度.
  理由は言い出すときの相手の状態から (cut_why). 眠い (sleepy) は眠気 70 以上 (起きているときの体力より先に来る).
- 働きかけ leave_<理由> (defaults/approaches.json. 決めた時刻にだけ出る forced) で言う: 「うん, 帰ろう」= 別れる (解散 / 送っていく /
  あなたが帰る), 「もう少しだけいない？」= 引き止める (cut_hold: 理由の重さと仲で, 応じる / それでも帰る).
- あなたが「ひと休みする」を選んだ直後 (1 時間) は言い出さない (少しあとに延ばす). 返事がなければ, 一度だけ言い直す.
- 相手から言い出したあとの別れは, 引き止められない (decide が ok).

お出かけの時間切れ (11/29): 外で会っていて, 出かけた先の時間 (一時シーンの until) が近づいたら, 相手から「そろそろ帰る？」と言う
(leave_time. end_live. 終わる END_WARN 前に一度). 「もう少しだけいない？」で引き止めれば, 相手のいまの気持ち (いたい見込み) しだいで
END_MORE 延びる (延ばすたびに応じにくくなる) か, それでも帰る. 返事がないまま時間が来たら, 別れの一言を残して解散する (timeup).
以前は何も言わずに一時シーンが消え, そのまま一人で家へ歩き出していた.
食事の途中 (S100 F28): 食事中・料理を待っている間 (body.meal_state) は, 切り上げ・「そろそろ帰る？」を
食べ終わるまで延ばし, 時間切れもいられる時間をその分延ばす. よっぽど帰りたいとき (切り上げの見込みが
大きい・体調が悪い・ひどく眠い・言い争いの最中) は食事中でも言い出す.
家での時間切れ (12/01): あなたの家に来ている (guest)・相手の家にいる (visit) ときも, いられる時間 (with.until) の END_WARN 前に
leave_time_guest / leave_time_visit で一度言い, 時間が来たら別れの一言 (leave.timeup_guest / leave.timeup_visit. 機嫌がふつう以下は _flat)
を残して別れる. 以前は何も言わずに相手が消えていた (コマンドを押した瞬間に別れていた). 泊まり・留守番・手伝いの間は対象外 (別の作り).
"""
import random
import time
from datetime import datetime, timedelta

PART_ACTIONS = ("go_home", "leave_visit", "see_off")
FIXED = None          # テスト用: 決めた part にする (別れが主題でないテストは "ok" にして, 必ず応じる)
HOLD_SEC = 1800
CONFIRM = {"go_home": "%sはもう少し一緒にいたそうでした。それでも解散して帰りますか？",
           "leave_visit": "%sはもう少しいてほしそうでした。それでも帰りますか？",
           "see_off": "%sはもう少しいたそうでした。それでも送っていきますか？"}
CUT_FIXED = None      # テスト用: 切り上げの起きやすさを決めた値に
CUT_SPAN = 30 * 86400
CUT_LEAVE = {"guest": "see_off", "visit": "leave_visit"}        # 相手から帰ると言われて「うん」: 会っている形ごとの別れ (外なら go_home)
CUT_STAY = {"call": 0.1, "sick": 0.15, "early": 0.4, "tired": 0.4, "sleepy": 0.4, "mood": 0.3}
CUT_FIRST = 45 * 60   # 会ってから, 切り上げを考え始めるまで
CUT_EVERY = 30 * 60   # 考え直す間
CUT_ROLLS = 4         # 会って 45〜150 分に考える回数 (1 回の見込みを割る数)
SLEEPY = 70           # 眠い (切り上げの理由になる眠気)     # 引き止めに応じる見込みのもと (理由の重さ)
END_WARN = 15 * 60    # お出かけの時間が来る, この長さ前に「そろそろ帰る？」
END_MORE = 45 * 60    # 引き止めて応じたら, この長さ延びる
LINES = {
    "leave.stay": "……じゃあ、もう少しだけ。",
    "leave.go": "ごめんなさい、やっぱり今日は帰ります。また今度、ゆっくり。",
    "leave.timeup": "今日は楽しかったです。じゃあ、また。",
    "leave.timeup_flat": "じゃあ、今日はこのへんで。",
    "leave.go_visit": "ごめんなさい、やっぱり今日はこのへんで。また来てくださいね。",
    "leave.timeup_guest": "今日はありがとうございました。そろそろ帰りますね。",
    "leave.timeup_guest_flat": "じゃあ、そろそろ帰ります。",
    "leave.timeup_visit": "今日は来てくれてありがとうございました。気をつけて帰ってくださいね。",
    "leave.timeup_visit_flat": "じゃあ、今日はこのへんで。気をつけて。",
}
SCENE = {"leave.stay": "相手から早めに帰ると言い出して, 引き止められて, 応じた",
         "leave.go": "相手から早めに帰ると言い出して, 引き止められたが, それでも帰る",
         "leave.timeup": "お出かけの時間が来て, 解散する (機嫌がいい)",
         "leave.timeup_flat": "お出かけの時間が来て, 解散する (機嫌はふつう以下)",
         "leave.go_visit": "相手の家にあなたが来ていて, 相手から切り上げを言い出し, 引き止められたが, それでも今日はここまでにする",
         "leave.timeup_guest": "あなたの家に遊びに来ていて, いられる時間が来たので帰る (機嫌がいい)",
         "leave.timeup_guest_flat": "あなたの家に遊びに来ていて, いられる時間が来たので帰る (機嫌はふつう以下)",
         "leave.timeup_visit": "相手の家にあなたが来ていて, 時間が来たのであなたを帰す (機嫌がいい)",
         "leave.timeup_visit_flat": "相手の家にあなたが来ていて, 時間が来たのであなたを帰す (機嫌はふつう以下)"}
# 食事の途中でも切り上げる (よっぽど帰りたい. S100 F28): 途中であることを踏まえた言い方 (性格の ap.leave_<理由>.call_meal)
MEAL_TEXT = {"sick": "食べてる途中にごめんなさい。ちょっと具合が悪くて……今日は先に帰らせてください。",
             "sleepy": "せっかく食べてるのにごめんなさい、眠くて限界で……今日はこのへんで帰ってもいいですか。",
             "tired": "途中でごめんなさい。ちょっと疲れちゃって……今日はこのへんで帰ってもいいですか。",
             "mood": "……ごめんなさい、食べてる途中だけど、今日はもう帰ります。",
             "call": "食べてる途中にごめんなさい、いま連絡が来て。急いで帰らないといけなくなりました。",
             "early": "途中でごめんなさい。明日の朝が早いので、今日はこのへんで帰りますね。"}
TIME_AP = {"meet": "leave_time", "guest": "leave_time_guest", "visit": "leave_time_visit"}
DOOR_AP = {"meet": "leave_door_meet", "guest": "leave_door_guest", "visit": "leave_door_visit"}     # 時間が来て「じゃあ, 帰るね」(A71. core/aim.py)


class Parting:
    def __init__(self, app):
        self.app = app

    def pending(self, char, st, aid, now):
        """引き止められていて, まだその返事をしていない (同じ会っている間の, 30 分のうち)."""
        h = st.get("part_hold") or {}
        return h.get("aid") == aid and now - float(h.get("t", 0)) < HOLD_SEC and h.get("since") == self.since(char["id"], st)

    def confirm(self, char, st, aid, now):
        return CONFIRM[aid] % char.get("name", "相手") if self.pending(char, st, aid, now) else None

    def since(self, cid, st):
        """会った (相手の家に来た・招いた・一緒に出かけた) 時刻. わからなければ None."""
        w = self.app.bonds.with_rec() or {}
        if w.get("cid") == cid and w.get("mode") in ("meet", "visit", "guest"):
            return w.get("t")
        return (st.get("override") or {}).get("start")

    def elapsed(self, cid, st, now):
        """会ってからの長さ (秒). わからなければ None."""
        s = self.since(cid, st)
        return now - float(s) if s else None

    def want(self, char, st, aid, now):
        """もっと一緒にいたい見込み (0〜1)."""
        app = self.app
        cid = char["id"]
        p = st["params"]
        if p.get("energy", 60) < 20 or p.get("mood", 50) < 30:
            return 0.0                     # くたくた / 機嫌が悪い: 早く帰りたい
        w = 0.2 + (p.get("mood", 50) - 50) / 120.0 + (p.get("affection", 50) - 50) / 150.0 \
            + p.get("loneliness", 0) / 250.0 + 0.2 * app.attach.factor(char, st, "dependence")
        el = self.elapsed(cid, st, now)
        if el is not None:
            w += 0.25 if el < 40 * 60 else 0.1 if el < 90 * 60 else -0.15 if el > 4 * 3600 else 0.0
        if p.get("energy", 60) < 35:
            w -= 0.3
        h = datetime.fromtimestamp(now).hour
        stage = app.bonds.stage(cid)
        if (h >= 22 or h < 5) and stage != "live":
            w -= 0.15
        if aid == "go_home" and stage == "live":
            w -= 0.2                       # 同居: 帰っても一緒 (その場所に, もう少しいたいかだけ)
        return max(0.0, min(0.9, w))

    def voice(self, char, st):
        """いたくても口に出す見込み (0〜1). 献身的なほど飲み込む."""
        app = self.app
        cid = char["id"]
        tr = app.traits(char)
        close = {"live": 0.2, "visit": 0.1}.get(app.bonds.stage(cid), 0.0)
        v = 0.35 + 0.3 * (float(tr.get("approach", 1.0)) - 1.0) - 0.02 * float(tr.get("modesty", 0)) + close \
            + 0.15 * app.attach.factor(char, st, "dependence") - 0.2 * app.attach.factor(char, st, "devotion") \
            + (st["params"].get("affection", 50) - 60) / 200.0
        return max(0.05, min(0.9, v))

    def decide(self, char, st, aid, now):
        """反応の条件 part を決める (ok / reluctant / hold / insist)."""
        if FIXED:
            return FIXED
        if now - float(st.get("part_her", 0)) < 3600:
            return "ok"                  # 相手から帰ると言い出した (切り上げ): 引き止めない
        if aid == "go_home" and self.app.bonds.stay_back(char["id"], now):
            return "ok"                  # 泊まる約束: 「帰る」は二人でその家へ戻るだけで, 別れではない
        if self.pending(char, st, aid, now):
            part, w, v = "insist", None, None
        else:
            w = self.want(char, st, aid, now)
            v = self.voice(char, st)
            part = "ok" if random.random() >= w else "hold" if random.random() < v else "reluctant"
        self.app.trace.add("parting", "別れぎわ: %s" % part, char["id"], now, aid=aid,
                           want=None if w is None else round(w, 2), voice=None if v is None else round(v, 2))
        return part

    def settle(self, char, st, aid, part, now):
        """反応を出したあと: 引き止めなら覚えておき, 別れたら忘れる."""
        if part == "hold":
            st["part_hold"] = {"aid": aid, "t": now, "since": self.since(char["id"], st)}
        else:
            st.pop("part_hold", None)

    # ------------------------------------------------------------------ 相手からの切り上げ (A41・S34)
    def cut_recent(self, st, now):
        return len([t for t in st.get("cuts") or [] if 0 <= now - t < CUT_SPAN])

    def early_tomorrow(self, char, now):
        """明日の朝が早い (7 時半に, もう出かけている・手が離せない予定)."""
        d = (datetime.fromtimestamp(now) + timedelta(days=1)).replace(hour=7, minute=30, second=0, microsecond=0)
        sc = self.app.scheduled_scene(char, d)
        return bool(sc.get("away") or sc.get("busy"))

    def cut_chance(self, char, st, now):
        """この会っている間に, 相手から切り上げる見込み (ふつう 1 割未満)."""
        if CUT_FIXED is not None:
            return CUT_FIXED
        p = st["params"]
        c = 0.03 + (0.08 if p.get("energy", 60) < 35 or p.get("sleepiness", 0) >= SLEEPY else 0.0) + (0.1 if p.get("health", 90) < 50 else 0.0) \
            + (0.05 if p.get("mood", 50) < 40 else 0.0) + (0.03 if p.get("stress", 0) > 65 else 0.0)
        if datetime.fromtimestamp(now).hour >= 17 and self.early_tomorrow(char, now):
            c += 0.03
        c *= max(0.4, min(1.0, 1.25 - p.get("affection", 50) / 100.0)) * 0.5 ** self.cut_recent(st, now)
        return c

    def cut_why(self, char, st, now):
        """言い出すときの理由 (その時の相手の状態から): tired / sleepy / sick / early / mood / call."""
        p = st["params"]
        w = {"call": 1.0}
        if p.get("energy", 60) < 40:
            w["tired"] = 3.0
        if p.get("sleepiness", 0) >= SLEEPY:
            w["sleepy"] = 3.0
        if p.get("health", 90) < 50:
            w["sick"] = 3.0
        if p.get("mood", 50) < 40 or p.get("stress", 0) > 65:
            w["mood"] = 2.0
        if datetime.fromtimestamp(now).hour >= 17 and self.early_tomorrow(char, now):
            w["early"] = 2.0
        return random.choices(list(w), list(w.values()))[0]

    def meal_urgent(self, char, st, now):
        """食事の途中でも帰りたがる強さ (0〜1, S100 F28): 切り上げの見込みと, 体調・眠気・機嫌・言い争いから連続値で.
        どれも値に比例して増える (しきいで段に跳ばない. F41). 体調 20 以下はそれだけで 1 (食べている場合ではない)."""
        p = st["params"]
        u = max(0.0, self.cut_chance(char, st, now) - 0.08) * 3.0
        u += max(0.0, (55 - p.get("health", 90)) / 35.0)                 # 55 から下がるほど. 35 で 0.57・20 で 1
        u += max(0.0, (p.get("sleepiness", 0) - 75) / 25.0) * 0.6        # 75 から. 90 で 0.36・100 で 0.6
        u += max(max(0.0, (30 - p.get("mood", 50)) / 30.0),               # 機嫌 30 から下がるほど / ストレス 70 から上がるほど
                 max(0.0, (p.get("stress", 0) - 70) / 30.0)) * 0.6
        if st.get("fight") or st.get("chores_fight"):                      # 言い争いの最中 (状態なので段のまま)
            u += 0.5
        return min(1.0, u)

    def meal_hold(self, char, st, now):
        """食事の途中なので別れを言い出さず延ばすなら, その食事の記録. よっぽど帰りたいときは None (言い出す).
        言い出す見込みは強さ u そのまま (u = 1 で必ず). くじの目は食事ごとに一つに決まっていて (何度も呼ばれて,
        いつか当たる形にしない), 食事の途中で u が上がってその目を越えれば言い出す."""
        ms = self.app.body.meal_state(char["id"], now, st)
        if not ms:
            return None
        u = self.meal_urgent(char, st, now)
        if u > 0 and random.Random("%s:%s:%s" % (char["id"], ms["src"], round(ms["until"]))).random() < u:
            return None
        return ms

    def meal_defer(self, char, st, r, kind, now):
        """時間切れが食事中に来た: 食べ終わるまでいられる時間を延ばしたら True (S100 F28)."""
        ms = self.meal_hold(char, st, now)
        if not ms:
            return False
        until = self.app.aim.cap(char, r, kind, ms["until"] + 120, now)
        if until <= now:
            return False
        r["until"] = until
        r.pop("warned", None)
        if kind in ("guest", "visit"):
            self.app.bonds.save()
            if (st.get("override") or {}).get("activity") == "guest":
                st["override"]["until"] = until
        self.app.trace.add("parting", "食事の途中なので時間を延ばした", char["id"], now, until=until, kind=kind)
        return True

    def cut_live(self, char, st, now):
        """会っている間 (state_view のたび): 会って 45 分から 30 分ごとに, その時の状態で切り上げるかを考え, 当たれば
        その 30 分のうちに言い出す. 言い出したら記録を返す."""
        app = self.app
        cid = char["id"]
        if app.bonds.mode(cid) not in ("meet", "visit", "guest") or app.bonds.stage(cid) == "live" or app.stay.staying(cid) \
                or app.intimacy.hotel_night(cid):        # ホテルに泊まっている夜 (NSFW 段 4) も, 泊まりと同じく切り上げない
            return None
        since = self.since(cid, st)
        if not since:
            return None
        c = st.get("cut") or {}
        if c.get("since") != since:
            c = {"since": since, "next": float(since) + CUT_FIRST}
            st["cut"] = c
            app.save_state(cid)
        if not c.get("at") and not c.get("why"):
            if "next" not in c:
                c["next"] = now                   # 11/29 までの形 (会ったときに一度だけ決めて「言い出さない」): 今から考え直す
            if now < c["next"]:
                return None
            pr = self.cut_chance(char, st, now)
            one = 1.0 - (1.0 - min(1.0, pr)) ** (1.0 / CUT_ROLLS)
            if random.random() < one:
                c["at"] = now + random.uniform(0, CUT_EVERY)
            c["next"] = now + CUT_EVERY
            app.trace.add("parting", "切り上げの見込み", cid, now, chance=round(pr, 3), once=round(one, 3), at=c.get("at"))
            app.save_state(cid)
            return None
        if not c.get("at") or now < c["at"] or st.get("approach") or st.get("game") or app.phonetalk.rec():
            return None
        ms = self.meal_hold(char, st, now)
        if ms:                                   # 食事の真っ最中 (S100 F28): 食べ終わるまで延ばす (見込みは消さない)
            c["at"] = ms["until"] + 60
            app.trace.add("parting", "食事の途中なので切り上げを延ばした", cid, now, at=c["at"])
            app.save_state(cid)
            return None
        rests = (st.get("override") or {}).get("rests") or []
        if any(0 <= now - float(r) < 3600 for r in rests):
            c["at"] = now + 30 * 60               # ひと休みした直後: 少しあとに延ばす
            app.save_state(cid)
            return None
        why = c.get("why") or self.cut_why(char, st, now)
        d = datetime.fromtimestamp(now)
        meal = {"ev": "call_meal", "ev_text": MEAL_TEXT[why]} if why in MEAL_TEXT and app.body.meal_state(cid, now, st) else {}
        e = app.presence.fire(char, st, now, app.context(char, st, d, app.scene_at(char, st, d)), force="leave_" + why, **meal)
        c.update(why=why, n=int(c.get("n", 0)) + 1)
        c.pop("at")
        st["part_her"] = now
        if c["n"] == 1:
            st["cuts"] = [t for t in st.get("cuts") or [] if 0 <= now - t < CUT_SPAN] + [now]
            app.appoint.her_note(st, now)
        app.trace.add("parting", "相手から切り上げを言い出した: %s" % why, cid, now, n=c["n"])
        app.save_state(cid)
        return e

    def cut_ignored(self, st, now):
        """言い出したのに返事がなかった: 10 分ほどして, 一度だけ言い直す."""
        c = st.get("cut") or {}
        if c.get("why") and int(c.get("n", 0)) < 2:
            c["at"] = now + 10 * 60

    def cut_line(self, char, key):
        app = self.app
        t = app.persona_text(char, key) or LINES[key]
        return t

    def cut_hold(self, char, st, a, now, use_action):
        """切り上げを引き止めた: 理由の重さ・仲・寄りかかりで, 応じる (もう少しいる) / それでも帰る. (記録, 代わりにするコマンド)."""
        app = self.app
        cid = char["id"]
        p = st["params"]
        ov = st.get("override") or {}
        hw = self._at_home(char, st, now)
        if a["id"] in TIME_AP.values() or a["id"] in DOOR_AP.values():     # お出かけ / 家にいられる時間: いまの気持ち (いたい見込み) しだい. 延ばすたびに応じにくい
            why = "time"
            r = hw or ov
            pr = self.want(char, st, self.cut_action(cid), now) * 0.5 ** int(r.get("more", 0))
            kind = r.get("mode") or "meet"
            if app.aim.cap(char, r, kind, now + 3600, now) - now < 15 * 60:
                pr = None                       # 次の予定がある (A71): 延ばせない
        else:
            why = (st.get("cut") or {}).get("why") or a["id"].replace("leave_", "")
            pr = CUT_STAY.get(why, 0.3) + (p.get("affection", 50) - 50) / 150.0 + 0.15 * app.attach.factor(char, st, "dependence")
        stay = pr is not None and random.random() < max(0.03, min(0.8, pr))
        st["approach"] = None
        app.presence.touch(now)
        st["last_interaction"] = now
        st["ap_quiet_until"] = now + 30 * 60
        app.trace.add("parting", "切り上げを引き止めた: %s" % ("応じた" if stay else "それでも帰る"), cid, now, why=why, chance=None if pr is None else round(pr, 2))
        if stay:
            st.pop("part_her", None)
            if why == "time" and hw:
                hw["until"] = app.aim.cap(char, hw, hw["mode"], max(float(hw.get("until", now)), now) + END_MORE, now)
                hw["more"] = int(hw.get("more", 0)) + 1
                hw.pop("door", None)
                app.bonds.save()
                if (st.get("override") or {}).get("activity") == "guest":
                    st["override"]["until"] = hw["until"]
            elif why == "time" and ov.get("outing"):
                ov["until"] = app.aim.cap(char, ov, "meet", max(float(ov.get("until", now)), now) + END_MORE, now)
                ov["more"] = int(ov.get("more", 0)) + 1
                ov.pop("door", None)
            deltas = app.apply_effects(st, app.trait_effects(char, {"mood": -1, "stress": 2} if why in ("tired", "sleepy", "sick", "mood") else {"mood": -1}))
            e = app.presence._entry(char, st, now, a, "stay", self.cut_line(char, "leave.stay"), deltas, None, gen=False)
            app.save_state(cid)
            return e, None
        go = "leave.go_visit" if app.bonds.mode(cid) == "visit" else "leave.go"      # 相手の家: 相手は帰らない (あなたを帰す)
        e = app.presence._entry(char, st, now, a, "go", self.cut_line(char, go), {}, None, gen=False)
        app.save_state(cid)
        return e, ((a.get("accept") or {}).get("action") if use_action else None)

    def cut_action(self, cid):
        """相手から帰ると言われて別れるときのコマンド (会っている形しだい)."""
        return CUT_LEAVE.get(self.app.bonds.mode(cid), "go_home")

    # ------------------------------------------------------------------ お出かけの時間切れ (11/29)
    def _meeting_out(self, char, st, now):
        """外で会っていて, 出かけた先の時間が決まっている (泊まる約束・同居なら別れないので対象外). 一時シーンを返す."""
        app = self.app
        cid = char["id"]
        ov = st.get("override") or {}
        w = app.bonds.with_rec() or {}
        if not ov.get("outing") or not ov.get("until") or w.get("cid") != cid or w.get("mode") != "meet":
            return None
        if app.bonds.stage(cid) == "live" or app.bonds.stay_back(cid, now):
            return None
        return ov

    def _at_home(self, char, st, now):
        """あなたの家に来ている / 相手の家にいる (いられる時間が決まっている). with の記録を返す.
        泊まり・留守番・手伝い・同居は対象外."""
        w = self.app.bonds.with_rec() or {}
        if w.get("cid") != char["id"] or w.get("mode") not in ("guest", "visit") or not w.get("until"):
            return None
        if w.get("stay") or w.get("left_t") or w.get("help") or self.app.bonds.stage(char["id"]) == "live":
            return None
        return w

    def end_live(self, char, st, now):
        """お出かけ / 家にいられる時間が近い: 相手から一度だけ「そろそろ帰る？」. 言い出したら記録を返す."""
        app = self.app
        ov = self._meeting_out(char, st, now) or self._at_home(char, st, now)
        if not ov or ov.get("arrive") or ov.get("door"):     # 玄関で「帰るね」を言ったあと (A71) は言い直さない
            return None
        left = float(ov["until"]) - now
        if left <= 0 or left > END_WARN or float(ov.get("warned", 0)) == float(ov["until"]):
            return None
        if st.get("approach") or st.get("game") or app.phonetalk.rec():
            return None
        if app.body.meal_state(char["id"], now, st):     # 食事の途中 (S100 F28): 「そろそろ帰る？」は時間の声かけなので,
            return None                                   # よっぽどのときも食べ終わってから (帰りたいときは切り上げ cut_live が言う)
        d = datetime.fromtimestamp(now)
        e = app.presence.fire(char, st, now, app.context(char, st, d, app.scene_at(char, st, d)),
                              force=TIME_AP.get(ov.get("mode"), "leave_time"))
        ov["warned"] = float(ov["until"])
        if ov.get("mode"):
            app.bonds.save()
        if e:
            st["part_her"] = now
        app.trace.add("parting", "お出かけの時間が近い: そろそろ帰る？", char["id"], now, until=ov["until"], more=ov.get("more", 0))
        app.save_state(char["id"])
        return e

    def timeup(self, char, st, ov, now):
        """お出かけの時間が来た: 別れの一言を残す (このあと bonds.sync で解散して, 出かけた先から家へ). 記録を返す."""
        app = self.app
        if (st.get("approach") or {}).get("id") in list(TIME_AP.values()) + list(DOOR_AP.values()):
            st["approach"] = None               # 「そろそろ帰る？」/ 玄関の「帰るね」に返事がないまま時間が来た
        w = app.bonds.with_rec()
        mode = (w or {}).get("mode") if (w or {}).get("cid") == char["id"] else None
        if mode in ("guest", "visit"):          # 家にいられる時間が来た (12/01)
            key = "leave.timeup_%s" % mode + ("" if st["params"].get("mood", 50) >= 55 else "_flat")
            a = app.presence.find(TIME_AP[mode]) or {"id": TIME_AP[mode], "label": "帰る時間", "icon": "🕰"}
            app.trace.add("parting", "家にいられる時間が来て別れる", char["id"], now, mode=mode, key=key)
            return app.presence._entry(char, st, now, a, "timeup", self.cut_line(char, key), {}, None, gen=False)
        if w and ov.get("place") and not w.get("place"):
            w["place"] = ov["place"]            # 帰りは出かけた先から (以前は一時シーンを先に消して, 町から帰っていた)
            app.bonds.save()
        key = "leave.timeup" if st["params"].get("mood", 50) >= 55 else "leave.timeup_flat"
        a = app.presence.find("leave_time") or {"id": "leave_time", "label": "お出かけの終わり", "icon": "🏠"}
        app.trace.add("parting", "お出かけの時間が来て解散", char["id"], now, place=ov.get("place"), key=key)
        return app.presence._entry(char, st, now, a, "timeup", self.cut_line(char, key), {}, None, gen=False)
