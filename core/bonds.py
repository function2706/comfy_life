"""あなたと各キャラの間柄 (data/worlds/<id>/player.json の bonds / with).

段階 (stage):
- known:   知り合い. 顔は知っているが連絡先は知らない (連絡も誘いもできない. 偶然会えば連絡先を交換する)
- contact: 連絡先を知っている. メッセージ・電話・お出かけに誘える (外で会う)
- visit:   家に遊びに行ける (「今度、家に行ってもいい？」を受けてもらった)
- live:    一緒に暮らしている (一人だけ. 「一緒に住まない？」を受けてもらった)

いまどこで誰といるか (with):
- None:                      自分の家 (同居している相手が家にいればその人と一緒. あなたが外出・仕事中か,
                             相手が自分の予定で出かけているあいだは, 同居していても離れている)
- {"cid", "mode": "meet"}:   外で会っている (お出かけの一時シーンが終われば別れる)
- {"cid", "mode": "visit"}:  相手の家に遊びに来ている (until まで)
- {"cid", "mode": "guest"}:  相手をあなたの家に招いている (until まで. 来たときの家の様子に反応する: core/home.py).
                             同居相手が家にいれば, その人もそばにいる (そばにいるのが二人になる)

いまそばにいる人たち (company): 上の形で一緒にいる人全員. 画面の「誰かと」の相手はこの中から選ぶ.
そばにいる効果 (寂しさが紛れる) がかかるのは, あなたとその人の二人きりのときだけ (engine._step).

一緒にいない相手には, 体に触れる・家の中のことなどはできず, 連絡・誘う・あなたの予定だけ (apart).
本命は各キャラが自分の視点で持つ: あなたと仲が深いキャラは, あなたがほかの人とも深い仲だと知ると嫉妬する.

現実的であること (このアプリの公理): 回数をこなせば仲が深まる, とはしない.
- 好感度・信頼が上がる量は毎回揺らぎ, その日のうちに上がるほど鈍る. 機嫌が悪いと効きにくい
- 同じことを一日に何度も繰り返すと, うんざりされて逆効果になることがある
- しばらく交流がないと, 好感度・信頼は少しずつ冷め, 家に行ける仲も「連絡先」に戻る
- 段階の提案 (家に行っていい？/ 一緒に住む？) は, 数値・最近の交流・性格・その日の気分で決まり, 断られうる
- 贈り物・お金は, 性格と仲の深さ・頻度しだいで, 喜ばれないことも, 重いと思われることもある
- 知り合いと偶然会っても, 連絡先を交換するとは限らない (あなたの話のうまさ・相手の機嫌と好感度・性格しだい)
"""
import datetime as _dt
import math
import random
import time

from . import store
from . import love as love_mod

STAGES = ("known", "contact", "visit", "live")
STAGE_LABEL = {"known": "知り合い", "contact": "連絡先", "visit": "家に行ける仲", "live": "同居"}
# 一緒にいないときでもできるコマンドの分類 (個別には action の "apart": true / false で指定)
APART_CATEGORIES = ("連絡", "会う", "あなたの予定")
# 離れている相手のときの「あなたの予定」などの記録 (相手は見送りも出迎えもしない)
APART_TEXT = {"work": "仕事から帰ってきた。今日の稼ぎは {amount}円", "_back": "戻ってきた", "go_work": "仕事に出かけた",
              "go_out": "ちょっと出かけた", "go_sleep": "寝ることにした", "go_leave": "ひと休みすることにした",
              "go_busy": "作業を始めた", "_return": "家に戻った"}
DEFAULTS = {"gain_cap_affection": 6, "gain_cap_trust": 5, "cool_per_day": 0.5, "cool_floor": 25,
            "visit_hours": 3, "meet_min_affection": 35, "deep_affection": 60, "jealousy_per_day": 0.6,
            "renotice_days": 7, "selfie_rate": 1.0}


def migrate_with(ps):
    """以前の形: 「誰と」(with) が player.json の直下にあった → あなたの Activity (presence) の中へ (A24). 値はそのまま
    (会っている途中・相手の家にいる途中でも続きから). 移したら True. 済んでいれば何もしない."""
    if "with" not in ps:
        return False
    w = ps.pop("with")
    p = ps.setdefault("presence", {})
    if w and not p.get("with"):
        p["with"] = w
    return True


class Bonds:
    def __init__(self, app):
        self.app = app

    def cfg(self):
        c = dict(DEFAULTS)
        c.update(self.app.world.get("bonds") or {})
        return c

    # ------------------------------------------------------------------ 記録
    def rec(self):
        ps = self.app.life.player_state()
        if "bonds" not in ps:
            # 以前からのワールドは, 選んでいたキャラと暮らしている. 新しく作ったワールドは誰とも暮らしていない
            meta = next((w for w in store.load_worlds().get("worlds") or [] if w["id"] == store.WORLD), {})
            cur = self.app.settings.get("active_character")
            if meta.get("alone"):       # 作ったときにくじで決めた間柄 (無ければ, 全員「連絡先」)
                ps["bonds"] = {cid: {"stage": s, "t": time.time()} for cid, s in (meta.get("start_bonds") or {}).items()}
            else:
                ps["bonds"] = {cur: {"stage": "live", "t": time.time()}} if cur else {}
            self.app.life.save_player()
        if migrate_with(ps):
            self.app.life.save_player()
        return ps

    def save(self):
        self.app.life.save_player()

    def stage(self, cid):
        return ((self.rec()["bonds"].get(cid) or {}).get("stage")) or "contact"

    def set_stage(self, cid, stage, now=None):
        ps = self.rec()
        if stage == "live":
            other = self.living()
            if other and other != cid:
                raise ValueError("一緒に暮らせるのは一人だけです（先に今の同居を解消してください）")
        prev = ps["bonds"].get(cid) or {}
        hist = dict(prev.get("hist") or {})          # 段階が変わった日 (記念日. core/anniv.py)
        if stage in ("contact", "visit", "live") and prev.get("stage") != stage:
            hist[stage] = now or time.time()
        ps["bonds"][cid] = {"stage": stage, "t": now or time.time(), "hist": hist}
        if prev.get("lover"):                        # 付き合っている印は段階と別 (core/love.py)
            ps["bonds"][cid]["lover"] = prev["lover"]
        self.save()

    def move_out(self, cid, now, stage="visit"):
        """同居をやめる (あなたから: コマンド move_out / 相手から: 浮気を問い詰められて・冷え切って. core/circle.py 段 4).
        家事の分担・家計・看病などは, 同居相手 (living) で決まっているので, 段階を下げればそのまま外れる.
        家に行ける仲以上でなくなるなら, 家に来ている・相手の家にいる間柄も終える."""
        if stage == "contact" and hasattr(self.app, "love"):      # 連絡先まで下がる = 付き合いも終わる (core/love.py)
            self.app.love.clear(cid, now)
        if self.stage(cid) not in ("live", "visit"):
            return
        w = self.with_rec() or {}
        was_live = self.stage(cid) == "live"
        self.set_stage(cid, stage, now)
        if was_live and hasattr(self.app, "moving") and cid in self.app.chars:
            self.app.moving.left(cid, now)          # 出ていった先は新しい家 (知らない家として始まる. S47)
            self.app.save_state(cid)
        if w.get("cid") == cid:                     # 相手の家にいたなら, そこから家へ (家で一緒だったなら, 相手が出ていく)
            self.end(go_home=w.get("mode") == "visit")

    def living(self):
        for cid, b in self.rec()["bonds"].items():
            if b.get("stage") == "live" and cid in self.app.chars:
                return cid
        return None

    def wrec(self):
        """「誰と」を持つ記録 = あなたの Activity (player.json の presence. core/activity.py)."""
        self.rec()
        return self.app.presence.rec()

    def with_rec(self):
        w = self.wrec().get("with")
        if w and w.get("cid") not in self.app.chars:
            return None
        return w

    def mode(self, cid, t=None):
        """cid と一緒にいる形: home (同居して家にいる) / meet / visit / guest (招いている) / None (離れている).
        同居相手は, あなたも相手も家にいるときだけ home (あなたが外出・仕事中, 相手が自分の予定で出かけている間は離れている).
        t: その時刻での形 (時間経過のまとめ計算用. 間柄と with はいまのまま)."""
        w = self.with_rec()
        if w and w["cid"] == cid:
            if w["mode"] == "guest" and self.app.presence.at(t or time.time()) in ("out", "work"):
                return None                     # 招いた相手を家に残して出かけている (留守番. core/home.py): 離れている
            if w["mode"] == "visit" and hasattr(self.app, "stay") and self.app.stay.stepped_out(w, t):
                return None                     # 泊めてもらっている家から, 一人で出かけている: 離れている
            return w["mode"]
        if w and w["mode"] != "guest":         # 外で会っている・相手の家にいる: 同居相手は家
            return None
        if self.living() == cid and self.home_together(cid, t):
            return "home"
        return None

    def home_together(self, cid, t=None):
        """同居相手とあなたが, どちらも家にいるか (時刻 t)."""
        app = self.app
        current = t is None or abs(t - time.time()) < 5      # now (act / context pass the current time explicitly)
        t = t or time.time()
        if app.presence.at(t) in ("out", "work"):
            return False
        # 家の画面を閉じている間: スマホ用の入り口・閉じている間の進行 (core/remote.py) から見たいまは, 行動パターン・予定の
        # 「いまの枠」が仕事・外出なら, あなたは家にいない (同居相手にスマホからメッセージを送れる. A16).
        # 家の画面から見たとき・時刻を指定した計算 (閉じていた間のまとめ) は, 今までどおり
        if current and (app.from_phone() or app.remote.active) and app.remote.closed(t) and app.offline.away_closed(t):
            return False
        char = app.chars.get(cid)
        if not char:
            return False
        return not app.scene_flags(char, app.state(cid), _dt.datetime.fromtimestamp(t))["away"]

    def together(self, cid, t=None):
        return self.mode(cid, t) is not None

    def company(self, t=None):
        """いまそばにいる人たち (外で会っている人・招いた人・家にいる同居相手). 会っている人, 同居相手の順."""
        w = self.with_rec()
        out = [w["cid"]] if w and self.mode(w["cid"], t) else []
        live = self.living()
        if live and live not in out and self.mode(live, t):
            out.append(live)
        return out

    def alone_with(self, cid, t=None):
        """あなたと cid の二人きりか."""
        return self.company(t) == [cid]

    # ------------------------------------------------------------------ 家から二人で出かけている間の, その家での約束ごと
    # 相手の家・あなたの家から二人で出かけても, その家での約束ごと (泊まる約束・頼まれた手伝い・手伝いに来てもらう約束・看病) は続く.
    # 出かけている間は meet の base に持ち, 同じ家に戻ったら戻す (以前は出かけたところで消えていた: 泊まるのを受けてもらって
    # 一緒に外へ出て戻ると, 泊まる話が無かったことになっていた). 泊まる約束の値は, その夜 (翌朝 STAY_MORNING まで) だけ
    CARRY = ("stay", "stay_asked", "stay_checked", "stay_offer", "favor", "help", "care")
    NIGHT_KEYS = ("stay", "stay_asked", "stay_checked", "stay_offer")

    def base(self, cid=None):
        """二人で家から出かけている間の, 出た家での約束ごと ({mode, t, until, night_end, ...}). なければ None."""
        w = self.with_rec()
        if not w or w.get("mode") != "meet" or not w.get("base") or (cid and w.get("cid") != cid):
            return None
        return w["base"]

    def stay_back(self, cid=None, now=None):
        """泊まる約束をしたまま二人で出かけている: 戻る家の形 (visit = 相手の家 / guest = あなたの家). なければ None."""
        b = self.base(cid)
        if b and b.get("stay") and (now or time.time()) < float(b.get("night_end", 0)):
            return b["mode"]
        return None

    def stay_home(self, cid, now=None):
        """泊まることになっている家 (場所の id). 家にいる間も, そこから二人で出かけている間も. なければ None."""
        from . import places as places_mod
        w = self.with_rec()
        if w and w.get("cid") == cid and w.get("mode") in ("visit", "guest") and w.get("stay"):
            m = w["mode"]
        else:
            m = self.stay_back(cid, now)
        if not m:
            return None
        return "home:" + cid if m == "visit" else places_mod.HOME_ME

    def _drop_base(self, w, now):
        """出かけた先から, 出た家に戻らずに別れた / ほかの家に移った: 約束ごとはそこで終わる.
        頼まれた手伝いを始めていなければ, 手伝わずに帰ったことになる (家にいて帰ったときと同じ. core/visit.py)."""
        b = (w or {}).get("base") if (w or {}).get("mode") == "meet" else None
        if not b or w.get("cid") not in self.app.chars:
            return
        if b.get("favor") and hasattr(self.app, "athome"):
            self.app.athome.favor_abandon(w["cid"], b["favor"], now)

    # ------------------------------------------------------------------ 会う・別れる
    def start(self, cid, mode, now=None):
        now = now or time.time()
        prev = self.wrec().get("with") or {}
        vm = getattr(self.app, "visitmark", None)
        if vm and prev.get("mode") == "guest" and not (prev.get("cid") == cid and mode == "guest"):
            vm.close(prev.get("cid"), now, stay=prev.get("stay"))      # 招いていた人と別れずに, ほかの形になった (来客の跡. A68)
        if prev.get("mode") in ("guest", "visit") and prev.get("left_t") and prev.get("cid") != cid and prev.get("cid") in self.app.chars:
            self.app.home.wait_gone(prev["cid"], self.app.state(prev["cid"]), now)     # 留守番の相手を待たせて, 出先で別の人と会った
            prev = {}
        b = prev.get("base") if prev.get("mode") == "meet" and prev.get("cid") == cid else None
        w = {"cid": cid, "mode": mode, "t": now}
        if mode in ("visit", "guest"):
            if hasattr(self.app, "aim") and cid in self.app.chars:     # 相手の事情で決める (A71. 見せない)
                w["until"], w["aim"] = self.app.aim.decide(self.app.chars[cid], self.app.state(cid), mode,
                                                           float(self.cfg()["visit_hours"]) * 3600, now)
            else:
                w["until"] = now + float(self.cfg()["visit_hours"]) * 3600
        back = bool(b and b.get("mode") == mode)
        if back:                                    # 出た家に二人で戻った: その家での約束ごとを戻す
            for k in self.CARRY:
                if k in b and (k not in self.NIGHT_KEYS or now < float(b.get("night_end", 0))):
                    w[k] = b[k]
            w["t"] = float(b.get("t", now))         # 来た時刻 (別れぎわの「もう？」など) は, 最初に来たときのまま
            w["until"] = max(w["until"], float(b.get("until", 0)))
        elif prev:
            self._drop_base(prev, now)
        self.wrec()["with"] = w
        self.save()
        if mode == "guest" and vm:
            vm.open(cid, now)                       # あなたの家に来た: 来客の記録 (跡. 同居相手がいれば鉢合わせ. A68)
        if mode == "visit" and hasattr(self.app, "athome") and not back:
            self.app.athome.entered(cid, now)       # 家に上げてもらった: 慣れ (core/visit.py. 出かけた先から戻ったのは数えない)
            if hasattr(self.app, "manners") and cid in self.app.chars:
                self.app.manners.favor(self.app.state(cid), "host", now)     # 家に上げてくれた (お礼の心当たり. A119)
                self.app.save_state(cid)
        if mode == "visit" and hasattr(self.app, "moving") and cid in self.app.chars:
            self.app.moving.tell(cid, now, "上がった")      # 一緒に家に来た: 場所が分かる (S47)

    def end(self, go_home=True):
        """別れる. go_home: 外で会っていた / 相手の家にいたなら, そこから家へ移動する (同居を始めたときなどは移動しない)."""
        w = self.wrec().get("with") or {}
        if w.get("mode") == "visit" and hasattr(self.app, "athome"):
            self.app.athome.on_leave()              # 相手の家での手伝い: 最中なら切り上げ, 始めていなければ手伝わずに帰った
        if w.get("mode") == "guest" and hasattr(self.app, "askhelp"):
            self.app.askhelp.on_leave()             # 頼んだ手伝いの最中なら, そこで切り上げ
        if w.get("mode") == "guest":
            self.app.home.guest_left()          # 来客のあとは少し散らかる
            if hasattr(self.app, "visitmark"):
                self.app.visitmark.close(w.get("cid"), time.time(), stay=w.get("stay"))     # 跡が残る (A68)
            if w.get("cid") in self.app.chars:  # 帰った: 「あなたの家に遊びに来ている」を終える
                st = self.app.state(w["cid"])
                ov = st.get("override") or {}
                if ov.get("activity") == "guest" or ov.get("from_action") == "tuck_in":     # 寝かしつけていても, 起きて帰った
                    st["override"] = None
                    self.app.save_state(w["cid"])
        self._drop_base(w, time.time())
        if w.get("cid") in self.app.chars:      # 相手からの「帰る？」に返事をしないまま別れた: 返事待ちは消す (あとで「もう一度こちらを見た」と出ない)
            st = self.app.state(w["cid"])
            ap = st.get("approach") or {}
            if ap and (self.app.presence.find(ap.get("id")) or {}).get("leave"):
                st["approach"] = None
                self.app.save_state(w["cid"])
        if self.wrec().get("with"):
            self.wrec()["with"] = None
            self.save()
        if go_home and w.get("mode") in ("meet", "visit") and w.get("cid") in self.app.chars:
            self._head_home(w)

    def go_out(self, cid, now=None):
        """相手の家に来ている / 招いている相手と, 二人で外へ出かけた: 家を出たので「外で会っている」(meet) にする.
        家を出るときの後始末 (最中の手伝いの切り上げ・来客のあとの散らかり) は別れるときと同じで, 一人で家へは帰らない.
        その家での約束ごと (泊まる約束・まだ始めていない手伝い・看病) は終わらせず, meet の base に持っていく (同じ家に戻れば戻る. start).
        泊まる約束があれば, 出かけた先が終わっても別れずに, 一緒にその家へ戻る (sync).
        こうしておけば, 出た先から「家に寄ってもいい？」/「うちに寄っていく？」で, どちらの家にも一緒に移れる.
        戻り値: 切り替えたか."""
        w = self.with_rec()
        if not w or w.get("cid") != cid or w.get("mode") not in ("visit", "guest"):
            return False
        now = now or time.time()
        st = self.app.state(cid)
        ov = st.get("override")
        base = {"mode": w["mode"], "t": float(w.get("t", now)), "until": float(w.get("until", 0)),
                "night_end": self.app.stay.morning(now) if hasattr(self.app, "stay") else now}
        for k in self.CARRY:
            if k in w and not (k == "favor" and w.get("helping")):
                base[k] = w[k]
        if not w.get("helping"):
            w.pop("favor", None)         # 出かけるだけ: 手伝わずに帰ったことにはしない (戻れば手伝える. 戻らずに別れたら _drop_base)
        self.end(go_home=False)
        if ov and ov.get("outing"):
            st["override"] = ov          # 来客の一時シーンを消す後始末で, 出かけた先の一時シーンまで消さない
        self.start(cid, "meet", now)
        self.with_rec()["base"] = base
        self.save()
        return True

    def _head_home(self, w):
        """外で会っていた / 相手の家にいた: 別れたら, そこから一人で家へ移動する (core/geo.py).
        別れてすぐ仕事・外出などに向かうとき (告げてから) は, そちらで移動する."""
        app = self.app
        if app.presence.rec().get("mode") != "none":
            return
        from . import places as places_mod
        if w["mode"] == "visit":
            loc = "home:" + w["cid"]
        else:
            loc = w.get("place") or (app.state(w["cid"]).get("override") or {}).get("place") or "town"
        from . import geo as geo_mod
        if loc == places_mod.HOME_ME or geo_mod.INSTANT:
            return
        now = time.time()
        app.presence.declare("out", now)
        p = app.presence.rec()
        p["solo"] = {"kind": "out", "skill": None, "t": now, "parted": True}
        p["place"], p["pos"] = loc, loc
        try:
            r = app.geo.head_home(now)
        except ValueError:
            r = None
        if not r:                               # 移動がいらなかった: そのまま家
            app.presence.back(now)
        app.presence.save()

    def sync(self, cid, st, now):
        """外で会っていてお出かけの一時シーンが終わった / 遊びに来ていて時間が過ぎた → 別れる."""
        w = self.with_rec()
        if not w or w["cid"] != cid:
            return False
        ov = st.get("override")
        if w["mode"] == "meet" and not (ov and ov.get("until", 0) > now and ov.get("outing")):
            back = self.stay_back(cid, now)
            if back:                     # 泊まる約束: 出かけた先が終わっても別れず, 一緒にその家へ戻る (帰りの移動は出たときに組んである)
                self.start(cid, back, now)
                return False
            self.end()
            return True
        if w["mode"] in ("visit", "guest") and ov and ov.get("outing") and ov.get("until", 0) > now and not ov.get("home_trip"):
            # 1.7.0 までのセーブ: 家から二人で出かけたのに「相手の家にいる / 招いている」のままだった. 外で会っているに直す
            self.go_out(cid, now)
            return False
        if w["mode"] in ("guest", "visit") and w.get("left_t"):    # 家に残して / 泊めてもらっている家から出かけている (留守番. core/home.py)
            return bool(self.app.home.wait_check(cid, st, now)) and not self.with_rec()
        if w["mode"] in ("visit", "guest") and now >= w.get("until", 0):
            char = self.app.chars[cid]
            if self.app.parting._at_home(char, st, now):
                if self.app.parting.meal_defer(char, st, w, w["mode"], now):
                    return False                # 食事の途中 (S100 F28): 食べ終わるまでいられる時間を延ばす
                if self.app.aim.door(char, st, w, w["mode"], now):
                    return False                # 時間が来た: 玄関で「じゃあ, 帰るね」を出して少し待つ (A71)
                self.app.parting.timeup(char, st, ov or {}, now)     # 別れの一言を残す (以前は黙って消えた. 12/01)
            self.end()
            return True
        return False

    def apply(self, a, cid, now):
        """コマンドの bond 指定を反映 (反応が断り = override のときは呼ばない)."""
        b = a.get("bond")
        if b == "to_visit" and self.stage(cid) == "contact":
            self.set_stage(cid, "visit", now)
        elif b == "to_live":                        # すぐには住まない: 越してくる予定 (当日に live. core/moving.py. S47)
            char, st = self.app.chars[cid], self.app.state(cid)
            text = self.app.moving.move_in(char, st, now)
            self.app.save_state(cid)
            self.app.her_says(cid, "「%s」" % text, "引っ越しの日", "📦", now + 1)
            if hasattr(self.app, "circle"):         # ほかに付き合っている人がいたら, あなたを選んで別れる (core/circle.py 段 4)
                self.app.circle.chose_you(char, st, now)
        elif b == "end_live" and self.stage(cid) == "live":       # その場では消えず, 荷物をまとめて数日のうちに出ていく (S47)
            self.app.moving.move_out(self.app.chars[cid], self.app.state(cid), now, "visit")
            self.app.save_state(cid)
        elif b == "visit_start":
            self.start(cid, "visit", now)
        elif b == "guest_start":
            self.start(cid, "guest", now)
        elif b == "visit_end":
            self.end()
        elif b in ("love_yes", "love_hold", "love_no"):      # 告白の答え (core/love.py)
            self.app.love.confessed(cid, b[5:], now)
            self.app.save_state(cid)
        elif b == "break_up":
            self.app.love.end(cid, now, "you", plan=True)
        elif b in ("friend_yes", "friend_love", "friend_none"):     # 「友達に戻ろう」への答え (core/love.py. A84)
            self.app.love.you_friend(cid, b[7:], now)

    # ------------------------------------------------------------------ 条件・表示
    def deep(self, cid):
        """あなたと深い仲か (家に行ける以上, または好感度が高い)."""
        if self.stage(cid) in ("visit", "live"):
            return True
        st = self.app.state(cid)
        return st["params"].get("affection", 0) >= float(self.cfg()["deep_affection"])

    def rivals(self, cid):
        return [o for o in self.app.chars if o != cid and self.deep(o)]

    def ctx(self, cid, st, t=None):
        m = self.mode(cid, t)
        known = st.get("jealous") or {}
        rv = self.rivals(cid)
        live = self.living()
        now = time.time()
        char = self.app.chars.get(cid) or {"id": cid}
        return {"stage": self.stage(cid), "apart": m is None, "with_mode": m or "none", "company": len(self.company(t)),
                "guest_day": bool(hasattr(self.app, "stay") and self.app.stay.guest_day(cid)),     # 招いていて泊まっていかない
                "staying": bool(hasattr(self.app, "stay") and self.app.stay.staying(cid)),         # 泊まる・泊める (相手の家 / あなたの家)
                "living_other": bool(live and live != cid), "rivals": len(rv),
                "rivals_known": sum(1 for o in rv if o in known),
                # 現実的な深まり方: 最近の交流日数 / ご無沙汰の日数 / 提案を受ける気持ち / 贈り物・お金の受け止め方
                "met_14d": self.freq(st, now), "gap_d": round(self.gap_days(st, now), 2),
                # 連絡の多さ: 24 時間の連絡 (種類ごとの重み. 会話の返事は数えず, 返事がないまま重ねた分は重め) と,
                # 性格 (approach)・間柄・好感度と信頼・相手からの連絡の多さ・機嫌で決まる許容. 判定は相手が読んだときに見る
                # (手が離せない間に溜まった分は, 読んだときにまとめて数える). 少し超えた (contacts_many) なら返事が遅くなるだけ,
                # はっきり多い (too_often: 許容の TOO_OFTEN_RATIO 倍を超えた) と, うんざりして言われる
                "contacts_24h": round(self._contacts(st, now), 1),
                "contacts_many": self._contacts(st, now) > self.tolerance(char, cid, st, now),
                "too_often": self._contacts(st, now) > self.TOO_OFTEN_RATIO * self.tolerance(char, cid, st, now),
                "ready": self.readiness(char, st, now), "gift_feel": self.gift_feel(char, st, now),
                # 家に上がる慣れ (0〜100) と上がった回数 (core/visit.py)
                "home_fam": round(self.app.athome.fam(cid, st, now)[0] * 100, 1) if hasattr(self.app, "athome") else 0,
                "home_visits": self.app.athome.fam(cid, st, now)[1] if hasattr(self.app, "athome") else 0,
                # 泊まる約束をしたまま二人で出かけている: 戻る家 (visit / guest / none). その家に「寄る」話はしない (戻るのは「帰る」で)
                "stay_back": self.stay_back(cid, now) or "none",
                "money_feel": self.gift_feel(char, st, now, money=True),
                "move_plan": bool((st.get("home") or {}).get("plan"))}      # 引っ越しの予定がある (S47)

    def allowed_apart(self, a, cid=None):
        if cid and self.stage(cid) == "known":     # 連絡先を知らない: 連絡も誘いもできない
            if a.get("category") in ("連絡", "会う") or (a.get("override") or {}).get("outing"):
                return False
        if "apart" in a:
            return bool(a["apart"])
        return a.get("category") in APART_CATEGORIES or bool((a.get("override") or {}).get("outing") and a.get("home_only"))

    def view(self, cid):
        m = self.mode(cid)
        w = self.with_rec()
        label = {"home": "家で一緒", "meet": "外で会っている", "visit": "%sの家に来ている" % self.app.chars[cid].get("name", ""),
                 "guest": "あなたの家に来ている", None: "離れている"}[m]
        if m is None and self.living() == cid:
            label = "一緒に暮らしている（いまは離れている）"
        waiting = m is None and bool(w and w.get("cid") == cid and w.get("mode") == "guest")
        if waiting:
            label = "あなたの家で待っている（留守番）"
        lover = bool(getattr(self.app, "love", None) and self.app.love.lover(cid))
        return {"stage": self.stage(cid), "stage_label": STAGE_LABEL[self.stage(cid)] + ("・付き合っている" if lover else ""),
                "lover": lover, "mode": m, "label": label,
                "living": self.living(), "until": (w or {}).get("until") if m in ("visit", "guest") else None, "waiting": waiting}

    def list_view(self):
        return {cid: {"stage": self.stage(cid), "mode": self.mode(cid)} for cid in self.app.chars}

    # ------------------------------------------------------------------ 嫉妬
    def jealousy(self, char):
        """嫉妬の強さ: 性格 × 依存度 (依存しているほど強い)."""
        st = self.app.state(char["id"])
        return float(self.app.traits(char).get("jealousy", 1)) * (1 + 0.5 * self.app.attach.factor(char, st, "dependence"))

    # ------------------------------------------------------------------ 現実的な深まり方
    @staticmethod
    def _day(t):
        return _dt.date.fromtimestamp(t).isoformat()

    def touch(self, st, now):
        """あなたと交流した (会った・話した・連絡した) 日を記録する."""
        st["last_touch"] = now
        days = st.setdefault("touch_days", [])
        d = self._day(now)
        if d not in days:
            fm = getattr(self.app, "familiar", None)
            if fm:
                fm.touched(st, max(days) if days else None, d)     # いつもの会い方を覚える (A118)
            days.append(d)
            del days[:-30]

    def met(self, st, now, contact=False):
        """会った (contact=False) / スマホで連絡した (contact=True) 日時を覚える (関係性の「最後に会った・連絡した」)."""
        st["last_contact" if contact else "last_met"] = now

    # 一緒にいた時間 (F25. 嫉妬の作り直し S78 の「会った時間」もこれを使う): st["with_log"] = {日: {形: 分, "awake": 分, "awake_with": 分}}.
    # 日は朝 5 時で区切る (夜ふかしの外出が日付で割れない). 形は mode() の値 (home / meet / visit / guest). 眠っている間も一緒なら形に数える
    # (泊まり). awake は相手が起きていた分, awake_with はそのうち一緒にいた分. WITH_KEEP 日ぶん残す
    WITH_KEEP = 15
    WITH_SHIFT = 5 * 3600

    @classmethod
    def with_day(cls, t):
        return _dt.date.fromtimestamp(t - cls.WITH_SHIFT).isoformat()

    @staticmethod
    def with_log(st):
        """一緒にいた時間の記録 (日ごとの辞書). 電話の相手の側の気配 (phonetalk.background) が同じ名前でリストを書いていた
        セーブ (S69〜S56 の間) は, そのリストを bg_log に移して空から数え直す (一度だけ. 消えた日の分は戻らない)."""
        lg = st.get("with_log")
        if isinstance(lg, list):
            st["bg_log"] = lg + [x for x in st.get("bg_log") or [] if x not in lg]
            lg = None
        if not isinstance(lg, dict):
            lg = st["with_log"] = {}
        return lg

    def log_with(self, cid, st, t, h, asleep):
        """時間の進み (engine._step) から: 時刻 t に h 時間, cid と一緒にいたかを数える."""
        m = self.mode(cid, t)
        if not m and asleep:
            return
        lg = self.with_log(st)
        day = self.with_day(t)
        d = lg.get(day)
        if d is None:
            d = lg[day] = {}
            for k in sorted(lg)[:-self.WITH_KEEP]:
                lg.pop(k, None)
        mins = h * 60.0
        if not asleep:
            d["awake"] = round(d.get("awake", 0) + mins, 1)
        if m:
            d[m] = round(d.get(m, 0) + mins, 1)
            if not asleep:
                d["awake_with"] = round(d.get("awake_with", 0) + mins, 1)
            st["with_last"] = t
            fm = getattr(self.app, "familiar", None)
            if fm and cid in self.app.chars:     # 付き合いの長さの慣れ (A118): なじみの積み重ねと, デートの中身ごとの飽き
                if not asleep:
                    fm.add(st, t, h)
                if fm.mark(self.app.chars[cid], st, m, t):
                    self.app.familiar_say(cid, st, t)
            rv = getattr(self.app, "rivalview", None)
            if rv:
                rv.log(cid, st, t, asleep)        # 会った中身 (用事 < 食事 < 遊び < 家 < 泊まり. A75)

    SHARED_MIN = 120          # 一日を一緒に過ごした: 起きている間に一緒にいた分がこれ以上で, かつ起きていた時間の半分以上

    def shared_day(self, st, t):
        """今日 (朝 5 時から) は, 起きている時間の大半をあなたと過ごした日か. 「今日どうだった？」と聞く日ではない."""
        d = self.with_log(st).get(self.with_day(t)) or {}
        w = float(d.get("awake_with", 0))
        return w >= self.SHARED_MIN and w >= 0.5 * float(d.get("awake", 0))

    @staticmethod
    def learn(st, kind, text, now):
        """あなたが知ったこと (like = 好きなもの / dislike = 苦手なもの / heard = 聞いた話). 同じことは一つに."""
        if not text:
            return
        known = st.setdefault("known", [])
        for k in known:
            if k["kind"] == kind and k["text"] == text:
                k["t"] = now
                return
        known.append({"kind": kind, "text": text, "t": now})
        del known[:-30]

    def remember(self, char, st, now):
        """本人から聞いた出来事 (機嫌の理由のうち, 話してもらったもの) を「聞いた話」として覚える."""
        call = self.app.pronouns(char)[2]
        for r in st.get("reasons") or []:
            if r.get("kind") == "event" and r.get("told") and r.get("tell") and not r.get("_heard"):
                r["_heard"] = True
                self.learn(st, "heard", r["tell"].replace("{call}", call), r.get("t", now))

    def freq(self, st, now, days=14):
        """最近 days 日のうち, 交流した日数."""
        since = self._day(now - days * 86400)
        return sum(1 for d in st.get("touch_days") or [] if d > since)

    def gap_days(self, st, now):
        return max(0.0, now - st.get("last_touch", st.get("created", now))) / 86400.0

    def trait(self, char, k, default=0.0):
        return float(self.app.traits(char).get(k, default))

    # ---- 同じことの繰り返しの「飽き」(F42): コマンドごとの値 st["tire"][key] = {v, t}. するたびに 1 足し, 時間とともに指数で薄れる.
    # 日の境では消えない (日ごとの回数の区切りを置かない). 半分に薄れるまでの時間は, 退屈しやすさ (rate.boredom) と個人の揺らぎで.
    TIRE_HALF = 90.0         # 半分に薄れるまでの分 (退屈しやすさ 1・揺らぎ 0 の人. 目安 1〜2 時間)
    TIRE_K = 0.12            # 薄れたあとの値 1 あたりの, うんざりの見込み (値 1 までは 0)
    TIRE_MAX = 0.5

    def tire_half(self, char):
        """飽きが半分に薄れるまでの分: 退屈しやすいほど長く残る (0.6〜1.6 倍) × 個人の揺らぎ (0.75〜1.35 倍ほど. 毎回同じ)."""
        from . import traitvar
        rate = max(0.6, min(1.6, float((self.app.traits(char).get("rate") or {}).get("boredom", 1.0))))
        return self.TIRE_HALF * rate * math.exp(0.3 * traitvar.unit(char.get("id", ""), "tire_half"))

    def tire(self, char, st, key, now, add=False):
        """コマンド key の, いまの飽きの値 (薄れたあと. add なら今回のぶん 1 を足す前の値を返し, 記録には足す)."""
        rec = st.setdefault("tire", {})
        x = rec.get(key) or {}
        v = float(x.get("v", 0.0)) * 0.5 ** (max(0.0, now - float(x.get("t", now))) / 60.0 / self.tire_half(char))
        if add:
            rec[key] = {"v": round(v + 1.0, 3), "t": now}
            for k in [k for k, y in rec.items() if k != key and
                      float(y.get("v", 0)) * 0.5 ** (max(0.0, now - float(y.get("t", now))) / 60.0 / self.tire_half(char)) < 0.05]:
                rec.pop(k)                       # 薄れきったものは捨てる
        return v

    @classmethod
    def tire_odds(cls, v):
        """飽きの値 v (今回の前) からの, うんざりの見込み: 値 1 までは 0, そこから連続に上がる (上限 0.5)."""
        return max(0.0, min(cls.TIRE_MAX, cls.TIRE_K * (v - 1.0)))

    def realize(self, char, st, eff, key, now, gift=None):
        """交流で動く好感度・信頼を, 現実的にする. (直した効果, 添えるナレーション or None) を返す.
        key: 繰り返しを数える目印 (コマンド id など. None なら数えない).
        gift: "item" / "money" なら性格の贈り物の感じ方 (gift 倍率) をかける."""
        c = self.cfg()
        gd = st.get("gain_day") or {}
        if gd.get("d") != self._day(now):
            gd = {"d": self._day(now), "affection": 0.0, "trust": 0.0}
        gd.pop("acts", None)                     # 以前の形 (その日の回数. F42) は読み捨てる
        st["gain_day"] = gd
        v = self.tire(char, st, key, now, add=True) if key else 0.0
        eff = dict(eff)
        pos = [k for k in ("affection", "trust") if float(eff.get(k, 0)) > 0]
        note = None
        # 同じことの繰り返し: 続けて何度もすると, うんざりされることがある (時間を空ければ薄れている)
        odds = self.tire_odds(v)
        if pos and odds > 0 and random.random() < odds:      # 見込みが 0 ならくじを引かない
            for k in pos:
                eff[k] = -0.4 * float(eff[k])
            eff["mood"] = float(eff.get("mood", 0)) - 2
            return eff, "（{name}は、同じことの繰り返しに少しうんざりしているようだ）"
        mood_f = 0.5 if st["params"].get("mood", 50) < 35 else 1.0
        gift_f = self.trait(char, "gift", 1.0) if gift else 1.0
        fam_f = self.app.familiar.gain_k(char, st, now) if hasattr(self.app, "familiar") else 1.0    # なじむほど・高いほど伸びにくい (A118)
        for k in pos:
            used = gd.get(k, 0.0)
            v = float(eff[k]) * random.uniform(0.5, 1.25) * mood_f * gift_f * (fam_f if k == "affection" else 1.0)                 / (1 + used / float(c["gain_cap_" + k]))
            gd[k] = used + v
            eff[k] = v
        return eff, note

    # ---- 連絡しすぎ. st["contacts"] は あなたから送った連絡 [{t, w}] (以前の記録は時刻だけ: 1 回と数える)
    CONTACT_W = {"greet_morning": 0.5, "greet_night": 0.5, "stamp": 0.5, "_phone": 1.5}     # 種類ごとの重み (ほかは 1)
    FOLLOWUP_W = 1.5         # 返事がないのに続けて送った (追いメッセージ) ときの倍率
    HER_BONUS_MAX = 4        # 相手からよく来るときに増える, 我慢できる回数の上限
    TOO_OFTEN_RATIO = 1.5    # 許容のこれだけ倍を超えたら「多い」とうんざりする (超えたばかりは返事が遅くなるだけ)

    @staticmethod
    def contact_t(x):
        return x["t"] if isinstance(x, dict) else float(x)

    @staticmethod
    def contact_w(x):
        return float(x.get("w", 1.0)) if isinstance(x, dict) else 1.0

    @classmethod
    def _contacts(cls, st, now):
        """直近 24 時間の連絡の多さ (重みの合計)."""
        return sum(cls.contact_w(x) for x in st.get("contacts") or [] if now - cls.contact_t(x) < 86400)

    def contact_weight(self, char, st, kind, now, phone=False):
        """これから送る連絡の重み: 挨拶・スタンプは軽く, 電話は重め. 相手から返事 (・メッセージ) が来たあとの 1 通は会話なので
        数えない (0). 返事がないのに続けて送る (返事待ちの間・既読のまま 6 時間のうち) と重め (追いメッセージ)."""
        w = self.CONTACT_W["_phone" if phone else kind] if (phone or kind in self.CONTACT_W) else 1.0
        items = [it for it in self.app.chat.load(char["id"])["items"] if it.get("who") in ("me", "her")]
        mine = [self.contact_t(x) for x in st.get("contacts") or []]
        last_me = max(mine) if mine else 0
        last_her = max([it["t"] for it in items if it["who"] == "her"] or [0])
        if not phone and (st.get("approach") or last_her > last_me):
            return 0.0                                   # 相手が話しかけてきた・返事をくれたあとの返事
        if sum(1 for t in mine if t > last_her and now - t < 6 * 3600) >= 2:
            w *= self.FOLLOWUP_W                         # 返事がないのに 2 通目・3 通目と重ねる (返事を待って 1 通送るのはふつう)
        return w

    def history_weights(self, items):
        """トークの記録から, あなたが送った連絡を時刻順に組み直す: [(時刻, 重み, 種類)] (以前の記録の置き換え・判定し直し用).
        あなたの発言 (謝るは除く) と, あなたがかけた電話 (📞). 重みの決まりは contact_weight と同じ (相手の発言のあとの 1 通は会話で 0,
        相手の返事がないまま 6 時間のうちに 2 通重ねたあとは重め)."""
        out, last_me, last_her, run = [], 0.0, 0.0, []
        for it in sorted(items, key=lambda x: x["t"]):
            who, kind = it.get("who"), it.get("kind")
            if who == "her":
                last_her, run = it["t"], []
                continue
            phone = who == "sys" and kind == "call" and str(it.get("text", "")).startswith("📞")
            if not (who == "me" and kind != "apology") and not phone:
                continue
            w = self.CONTACT_W["_phone" if phone else kind] if (phone or kind in self.CONTACT_W) else 1.0
            if not phone and last_her > last_me:
                w = 0.0
            elif sum(1 for t in run if it["t"] - t < 6 * 3600) >= 2:
                w *= self.FOLLOWUP_W
            out.append((it["t"], w, "_phone" if phone else kind))
            last_me = it["t"]
            run.append(it["t"])
        return out

    def tolerance(self, char, cid, st=None, now=None):
        """我慢できる連絡の多さ: 性格 (甘えたがりほど平気)・間柄・好感度と信頼 (好かれていれば多くても平気. 嫌われていると敏感)
        ・相手からの連絡の多さ (上限あり)・機嫌 (いいと少し増え, 悪いと減る)・寂しさ・その日の揺らぎ.
        仕事中・手が離せないかどうかでは変えない (読むのが遅れるだけ. 溜まった分は読んだときに数える)."""
        base = 2 + 2 * float(self.app.traits(char).get("approach", 1)) \
            + {"known": 0, "contact": 0, "visit": 2, "live": 4}.get(self.stage(cid), 0) \
            + (self.app.love.add(cid, love_mod.TOL_BONUS) if getattr(self.app, "love", None) else 0.0)     # 付き合っている (A82)
        if st is None:
            return base
        now = now or time.time()
        her = sum(1 for it in self.app.chat.load(cid)["items"] if it.get("who") == "her" and 0 <= now - it["t"] < 86400)
        base += min(self.HER_BONUS_MAX, her)
        p = st["params"]
        base += max(-2.5, min(6.0, (p.get("affection", 50) - 50) / 8.0 + (p.get("trust", 50) - 50) / 20.0))
        base += (1.0 if p.get("mood", 50) >= 65 else -1.0 if p.get("mood", 50) < 35 else 0.0) \
            + (1.0 if p.get("loneliness", 0) >= 60 else 0.0)
        fd = self.app.attach.factor(char, st, "dependence")      # 依存しているほど, 連絡が多くても平気 (低くても少し減るだけ)
        base = max(1.0, base + (2.5 * fd if fd > 0 else 0.8 * fd))
        day = _dt.datetime.fromtimestamp(now).strftime("%Y%m%d")
        jitter = random.Random("%s:%s" % (cid, day)).uniform(-0.75, 0.75)      # その日の揺らぎ (一日のうちは同じ)
        return base + jitter

    def readiness(self, char, st, now):
        """段階の提案を受ける気持ち (目安 0〜100). 数値だけでなく, 最近の交流・ご無沙汰・性格・その日の気分で揺れる."""
        p = st["params"]
        return round(50 + (p.get("affection", 40) - 60) + 0.8 * (p.get("trust", 40) - 50) + 4 * (self.freq(st, now) - 4)
                     - 5 * max(0.0, self.gap_days(st, now) - 3) + self.trait(char, "caution")
                     + self.app.regard.ready_shift(char, st) + self.app.circle.ready_shift(char, st)
                     + random.uniform(-20, 20), 1)     # 思われていると感じるほど (core/regard.py)

    def exchange_chance(self, char, st):
        """知り合いと偶然会って話したとき, 連絡先を交換する確率 (0.05〜0.85).
        あなたの会話スキル・相手の機嫌と好感度・性格 (慎重さ) しだい. 何度会っても必ず交換する, とはしない."""
        p = st["params"]
        score = 0.6 * (p.get("mood", 50) - 50) + 0.3 * (p.get("affection", 40) - 40) \
            + 0.4 * (self.app.life.skill("talk") - 30) + 1.5 * self.trait(char, "caution")
        return round(max(0.05, min(0.85, 0.4 + score / 100.0)), 3)

    def gift_feel(self, char, st, now, money=False):
        """贈り物・お金を素直に喜べるか (目安 0〜100). 仲の浅さ・最近の贈り物の多さ・機嫌・性格しだい."""
        p = st["params"]
        recent = sum(1 for t in st.get("gifts") or [] if now - t < 7 * 86400)
        f = 50 + 0.8 * (p.get("affection", 40) - 50) + 0.5 * (p.get("trust", 40) - 50) - 15 * recent \
            + 0.3 * (p.get("mood", 50) - 50) + random.uniform(-20, 20)
        if money:
            f += self.trait(char, "money") - (15 if self.stage(char["id"]) in ("known", "contact") else 0)
            if self.app.purse.tight(char, st):
                f += 12                          # 苦しいときは受け取りやすい (誇りの高い性格・浅い仲は, それでも断ることが多い)
        return round(f, 1)

    def cool_down(self, char, st, t, h):
        """しばらく交流がない (会う・話す・メッセージ・電話のどれも. last_touch) と, 好感度・信頼が少しずつ冷める (同居は除く).
        冷める速さは一律にしない (A84): 依存度が高いほど早く堪え, 低い人は一人で平気でなかなか冷めない.
        付き合っている / 片思い寄りの相手が音沙汰のなさを重く受け取るのは, 見立ての「音沙汰がない」の印 (regard.daily) で.
        日数で段階を下げることはしない: 家に行ける仲を保つかは keep_daily が値で読む."""
        cid = char["id"]
        stage = self.stage(cid)
        if stage == "live" or "last_touch" not in st:
            return
        c = self.cfg()
        gap = (t - st["last_touch"]) / 86400.0
        od = self.app.familiar.overdue(st, gap)      # 一律の日数でなく, いつもの会い方より空いたぶん (A118. よく会う仲ほど早く気にする)
        if od <= 0:
            return
        fd = self.app.attach.factor(char, st, "dependence")
        r = float(c["cool_per_day"]) * h / 24.0 * max(0.4, 1 + 0.6 * fd) * min(1.0, od)
        floor = float(c["cool_floor"])
        p = st["params"]
        if p.get("affection", 0) > floor:
            p["affection"] = max(floor, p["affection"] - r)
        if p.get("trust", 0) > floor:
            p["trust"] = max(floor, p["trust"] - r * 0.6)

    KEEP_LINE, KEEP_DAYS = 45.0, 3       # 家に行ける仲を保つ気持ちがこの線を下回る日が続くと, 離れていく

    def keep(self, char, st):
        """家に行ける仲を保つ気持ち (readiness と同じ値の読み方. 揺らぎ・最近の交流の多さは入れない: 日数ではなく値で決めるため)."""
        p = st["params"]
        return round(50 + (p.get("affection", 40) - 60) + 0.8 * (p.get("trust", 40) - 50)
                     + self.app.regard.ready_shift(char, st), 1)

    def keep_daily(self, char, st, t):
        """日締め: 家に行ける仲 (付き合っていない) を保つかを, 下がった値で決める (A84. 決め打ちの「30 日で連絡先へ」の代わり).
        保つ気持ちが線を下回る日が KEEP_DAYS 続くと連絡先に戻る. 会わない日数は, 値を下げることを通してだけ効く."""
        cid = char["id"]
        if self.stage(cid) != "visit" or self.app.love.lover(cid) or cid == (self.with_rec() or {}).get("cid"):
            st.pop("keep_low", None)
            return
        if self.keep(char, st) >= self.KEEP_LINE:
            st.pop("keep_low", None)
            return
        st["keep_low"] = int(st.get("keep_low", 0)) + 1
        if st["keep_low"] >= self.KEEP_DAYS:
            st.pop("keep_low", None)
            self.set_stage(cid, "contact", t)
            self.app.life.add_reason(st, "player", "bad", "%sとのあいだに、少し距離ができた" % self.app.pronouns(char)[2],
                                     t, told=False, action="_drift")
            self.app.trace.add("bonds", "家に行ける仲から離れた (値で)", cid, t, keep=self.keep(char, st))

    # 嫉妬 (S78): 嫉妬するのはあなたとの関係に自覚のある人だけ (circle.aware). 恋敵の重さは, 相手 X も自覚あり (恋愛) なら 1,
    # 深い仲でも自覚なし (友達) なら FRIEND_W, ただし最近 X と会った時間が A より多いほど重く (FRIEND_W_MAX まで).
    # 気づきやすさは時間でなく行動から: 最近 14 日に X と会った時間 (泊まり > 相手の家・招く > 外で会う) と連絡の量.
    FRIEND_W, FRIEND_W_MAX = 0.3, 0.6
    SEEN_DAYS = 14
    SEEN_HALF = 600.0          # 気づきやすさが半分になる, 14 日の「会った・連絡した」の量 (分に換算)
    MIN_W = {"meet": 1.0, "visit": 1.5, "guest": 1.5, "home": 0.5}      # 起きていて一緒にいた 1 分の重み (形ごと)
    NIGHT_MIN, NIGHT_W = 120, 600.0      # 眠っている間も一緒に 120 分以上いた日 = 泊まり. 1 晩をこの分に数える
    MSG_W, CALL_W = 5.0, 20.0            # あなたが送ったメッセージ 1 通・電話 1 本を, この分に数える

    FOND_AFF = 55.0                      # 付き合っていなくても, 好意がこれ以上なら嫉妬しうる (重さ FOND_W)
    FOND_W = (0.15, 0.35)                # 好感度 55 → 80 で

    def aware(self, cid):
        """cid があなたを意識しているか (嫉妬しうるのはこの人だけ). 付き合っている (circle.aware) / 片思い寄り
        (circle.crush) / 付き合っていないが好意がある (好感度 FOND_AFF 以上). 重さは aware_w. A82"""
        return self.aware_w(cid) > 0

    def romantic(self, cid):
        """あなたと cid の仲が恋愛と言えるか (事実. 付き合っている / 片思い寄り). 好意だけ (aware_w < 0.5) は入れない.
        恋敵の見立ての事実寄りのくじ・見かけた仲の判断に使う (嫉妬しうるかの aware とは別).
        NSFW 段 4: 最近体の関係があれば, 割り切った関係でも, ほかの人から見れば恋愛 (circle.intimate の casual_ok)."""
        circle = getattr(self.app, "circle", None)
        if circle and cid in self.app.chars and circle.intimate(self.app.chars[cid], self.app.state(cid), casual_ok=True):
            return True
        return self.aware_w(cid) >= 0.5

    def aware_w(self, cid):
        """嫉妬の重さの元: 付き合っている 1 / 片思い寄り 0.5 / 好意がある 0.15〜0.35 / それ以外 0."""
        circle = getattr(self.app, "circle", None)
        if not circle or cid not in self.app.chars:
            return 0.0
        char, st = self.app.chars[cid], self.app.state(cid)
        if circle.aware(char, st):
            return 1.0
        if circle.crush(char, st):
            return 0.5
        aff = float(st["params"].get("affection", 0))
        if self.stage(cid) in ("contact", "visit") and aff >= self.FOND_AFF:
            lo, hi = self.FOND_W
            return round(lo + (hi - lo) * min(1.0, (aff - self.FOND_AFF) / 25.0), 3)
        return 0.0

    def met_mins(self, cid, now, days=None):
        """最近 days 日にあなたが cid と会った量 (分. 泊まり > 相手の家・招く > 外で会う > 家で同居)."""
        since = self.with_day(now - (days or self.SEEN_DAYS) * 86400)
        return sum(self.day_mins(v) for d, v in self.with_log(self.app.state(cid)).items() if d > since)

    def day_mins(self, v):
        """一緒にいた時間の記録の 1 日分 (with_log の値) を, 会った量 (分) に. met_mins と, 伝えずに会った重さ (rivalview.weight. A115) で共有."""
        if not isinstance(v, dict):
            return 0.0
        forms = {m: float(v.get(m, 0)) for m in self.MIN_W}
        allw = sum(forms.values())
        aw = float(v.get("awake_with", 0))
        tot = 0.0
        if allw > 0:
            tot += sum(self.MIN_W[m] * forms[m] for m in forms) * (aw / allw)      # 起きていた分を形の割合で
        if allw - aw >= self.NIGHT_MIN and (forms["visit"] + forms["guest"]) > 0:
            tot += self.NIGHT_W
        return tot

    def contact_mins(self, cid, now, days=None):
        """最近 days 日にあなたから cid へ送ったメッセージ・かけた電話の量 (分に換算)."""
        since = now - (days or self.SEEN_DAYS) * 86400
        chat = getattr(self.app, "chat", None)
        if not chat:
            return 0.0
        tot = 0.0
        for it in chat.load(cid)["items"]:
            if it.get("t", 0) <= since:
                continue
            if it.get("who") == "me":
                tot += self.MSG_W
            elif it.get("who") == "sys" and it.get("kind") == "call":
                tot += self.CALL_W
        return tot

    def rival_w(self, cid, other, now):
        """cid から見た other の恋敵としての重さ (0 = 嫉妬しない). cid に自覚がなければ 0.
        恋愛か友達かは, 事実ではなく cid の見立て (core/rivalview.py. まだ分からなければ事実寄りのくじ). A75"""
        if other == cid or other not in self.app.chars or not self.deep(other) or not self.aware(cid):
            return 0.0
        rv = getattr(self.app, "rivalview", None)
        if rv.romance(cid, other) if rv else self.romantic(other):
            return 1.0
        mx, ma = self.met_mins(other, now), self.met_mins(cid, now)
        lean = max(0.0, min(1.0, (mx - ma) / max(mx, 1.0))) if mx > ma else 0.0     # こっちより優先されている
        return self.FRIEND_W + (self.FRIEND_W_MAX - self.FRIEND_W) * lean

    def know_k(self, cid, other, st, wide=1.0):
        """受け止めの掛け目 (平均 1). other を知っていれば振れ幅が大きい: 「あの人なら」と軽い / 「よりによって」と重い.
        向きは組ごとの決まった形と, そのときの機嫌で決める (好意の高低では決めない). 好意が高い (近い) ほど振れ幅だけが広い."""
        r = self.app.relation(cid, other)
        if not r["knows"]:
            return 1 + 0.15 * random.uniform(-1, 1)
        spread = (0.3 + 0.5 * max(0.0, min(100.0, r["affinity"])) / 100.0) * wide
        pair = random.Random("rival:%s:%s" % (cid, other)).uniform(-1, 1)
        mood = max(-1.0, min(1.0, (50 - float(st["params"].get("mood", 50))) / 50.0))
        x = max(-1.0, min(1.0, 0.7 * pair + 0.3 * mood))
        return max(0.0, 1 + spread * x)

    def seen_rate(self, cid, other, now):
        """cid が, あなたと other の仲に 1 日に気づく見込みの元 (行動から. 会っても連絡してもいなければほぼ 0)."""
        amt = self.met_mins(other, now) + self.contact_mins(other, now)
        f = amt / (amt + self.SEEN_HALF)
        mo, mc = self.mode(other), self.mode(cid)
        if mo and mc:
            f *= 3            # 三人でいる (目の前)
        elif mo:
            f *= 1.5          # いま other と会っている最中
        return f

    def step(self, char, st, t, h):
        """時間経過: ご無沙汰で冷める. あなたとの関係に自覚のあるキャラが, あなたとほかの人との仲に (あなたの行動から) 気づくかどうか."""
        cid = char["id"]
        self.cool_down(char, st, t, h)
        if hasattr(self.app, "visitmark"):
            self.app.visitmark.tick(char, st, t)       # 同居相手: 来客との鉢合わせ・出ている間の跡 (A68)
        if len(self.app.chars) < 2 or not self.aware(cid):
            return
        c = self.cfg()
        j = self.jealousy(char)
        known = st.setdefault("jealous", {})
        for o in self.rivals(cid):
            if t - known.get(o, -1e18) < float(c["renotice_days"]) * 86400:
                continue
            if self.rival_w(cid, o, t) <= 0:
                continue
            rate = float(c["jealousy_per_day"]) / 24.0 * j * self.seen_rate(cid, o, t) * self.aware_w(cid)     # 片思い寄りは半分・好意だけなら 0.15〜0.35
            rate *= 3 if self.stage(cid) == "live" else 1          # 一緒に暮らしていると気づきやすい
            rate *= 2 if self.stage(o) == "live" else 1
            rate *= 1.5 if self.app.relation(cid, o)["knows"] else 1
            if rate <= 0 or random.random() >= 1 - math.exp(-rate * h):
                continue
            self.notice(char, st, o, t, again=o in known, say=True)

    def seen_msg(self, other, now):
        """あなたが other にメッセージを送った・電話をかけた: そばにいる人 (自覚あり) に見られるくじ. 見られたら気づく."""
        out = []
        comp = [c for c in self.company(now) if c != other]
        for cid in comp:
            ch, st = self.app.chars.get(cid), self.app.state(cid)
            if not ch or self.rival_w(cid, other, now) <= 0:
                continue
            seen = (st.get("jealous") or {}).get(other)
            if seen is not None and now - seen < float(self.cfg()["renotice_days"]) * 86400:
                continue
            nosy = max(0.3, min(1.5, 0.8 + 0.8 * (float(self.app.traits(ch).get("jealousy", 1.0)) - 1.0)))
            p = 0.2 * nosy * (1.5 if len(comp) == 1 else 1.0) * (1.5 if self.stage(cid) == "live" else 1.0)
            if random.random() < min(0.6, p):
                self.notice(ch, st, other, now, again=seen is not None, k=0.6)
                out.append(cid)
        return out

    def notice(self, char, st, other, t, again=False, k=1.0, say=False, visit=None):
        """char が, あなたと other の親しさに気づく. k: 気づき方の重さ (電話越しに知った など, 軽め).
        重さは恋敵の重さ (rival_w) と受け止めの掛け目 (know_k) と, 伝えてあったか・隠していたか・嘘か (rivalview.judge. A75).
        say: 察したこと・嘘が分かったことを口に出しうる (時間で気づいた・出先で見かけた).
        visit: (来た時刻, 中身) 来客の跡・鉢合わせ (core/visitmark.py) から. 伝えてあったかを, その来訪で照らす."""
        cid = char["id"]
        j = self.jealousy(char)
        rv = getattr(self.app, "rivalview", None)
        hk, hsay = rv.judge(char, st, other, t, visit=visit) if rv else (1.0, None)     # 見立てを先に直す (重さは直した見立てで)
        k *= hk
        w = self.rival_w(cid, other, t) or self.FRIEND_W
        kk = self.know_k(cid, other, st)
        k = k * j * w * kk * (1.5 if self.stage(cid) == "live" else 1) * (0.5 if again else 1)
        aw = self.aware_w(cid)
        lover = aw >= 1.0
        if lover:              # 付き合っている: 裏切られた受け止め
            eff = {"mood": -8 * k, "trust": -6 * k, "affection": -3 * k}
        else:                  # 付き合っていない: 責める筋合いはないので信頼は下げず, 機嫌が少し下がり, 寂しさ・焦りが増える (A82)
            k *= max(aw, 0.15) * 2         # 片思い寄り 1 倍・好意 0.3〜0.7 倍
            eff = {"mood": -5 * k, "loneliness": 6 * k}
        deltas = self.app.apply_effects(st, self.app.trait_effects(char, eff))
        st.setdefault("jealous", {})[other] = t
        name = self.app.chars[other].get("name", other)
        self.app.regard.sign(char, st, "rival", t, k=(0.5 if again else 1.0) * w)
        call = self.app.pronouns(char)[2]
        if lover:
            tell = "%sが%sと親しくしている" % (call, name) + ("のが、まだ続いている" if again else "")
        else:
            tell = "%sが%sと親しくしているのが、%s気になる" % (call, name, "まだ" if again else "なんとなく")
        self.app.life.add_reason(st, "player", "bad", tell, t, told=False, delta=deltas.get("mood", 0), action="_jealous")
        # other への好意の下がり方: 知っていれば振れ幅が広いだけ (平均は同じ. 友達だから小さい / 大きい, とはしない)
        drop = 6 * j * w * (self.know_k(cid, other, st, wide=1.25) if self.app.relation(cid, other)["knows"] else 1.0)
        self.app.change_affinity(cid, other, -drop)
        if say and hsay:
            rv.say(char, st, other, hsay, t)
        return deltas

    # ------------------------------------------------------------------ 自撮り
    def selfie_chance(self, ctx):
        """メッセージに自撮りが添えられる確率. 機嫌・好感度・ドキドキが高い (テンションが上がっている) ときほど."""
        f = 0.04 + max(0.0, ctx.get("mood", 50) - 50) / 250.0 + max(0.0, ctx.get("affection", 50) - 40) / 400.0 \
            + max(0.0, ctx.get("heart", 0) - 30) / 500.0 - max(0.0, ctx.get("stress", 0) - 50) / 300.0
        return max(0.0, min(0.35, f * float(self.cfg()["selfie_rate"])))

    SELFIE_REST_H = 6.0                 # 自撮りを送ってから, 次に添えたくなるまでの時間 (この間はだんだん戻る)

    def selfie_damp(self, cid, now):
        """直前に写真を送っていれば, 次の返事には添えにくい (12/06 ユーザー「毎ターン贈ってくる」).
        24 時間のうちに送った写真 (返事に添えた・自分から送った・頼まれて送った. トークの記録から数える) の最後からの時間で
        0 → 1 (SELFIE_REST_H 時間) に戻り, 2 枚目からは 1 枚ごとに半分. 記録から数えるので, いまのセーブにもそのまま効く."""
        ts = [float(it.get("t", 0)) for it in self.app.chat.load(cid)["items"]
              if it.get("who") == "her" and (it.get("selfie") or "（📷" in (it.get("text") or ""))]
        recent = [t for t in ts if 0 <= now - t < 24 * 3600]
        if not recent:
            return 1.0
        return min(1.0, (now - max(recent)) / 3600.0 / self.SELFIE_REST_H) * 0.5 ** (len(recent) - 1)
