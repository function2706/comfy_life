"""NSFW モードの確かめ用 (ラボ). tools/nsfw_lab.py (nsfw_lab.bat) で起動したときだけ動く (環境変数 KURASHI_LAB=nsfw).

- 起動 (tools/nsfw_lab.py): 実際の data/ を一時フォルダに写し (画像はアイコンと索引だけ. ほかの絵は実際の data/ から読むだけ.
  server.py の /images/), KURASHI_DATA をそこに向けて, 別のポートで本体 (server.py) をそのまま動かす. 写しでは NSFW モードをオン,
  外向けのアドレス (Tailscale) をオフにする. 終わったら写しは消す. 実際のセーブには何も書かない (下の「持ち帰り待ち」1 つだけ).
- 画面: 本体の画面に 🧪 の欄 (static/app.js の labDrawer). 相手を選んで場面を始める (ふだんの判定で誘う / 受け方を決めてすぐ /
  相手から / 迫って折れた), 場面の手の欄を「あなた / 相手」で切り替えて相手の手も選ぶ (intimscene.her_move), 値を直す, 待ちを飛ばす, いまの絵のプロンプトを見る・作り直す, 最後の判定の内訳と記録を見る.
  場面そのもの・セリフ・絵・🧩 は本体と同じ道 (core/intimacy.py・core/intimscene.py) を通る. 確かめ用に別の道は作らない.
- 確かめやすく: 「断らない」(既定オン. yes: 判定の断りを受けるに・場面の途中の合図と中に出すのを断るのを出さない) /
  「止める」(_Clock: ゲームの時計を止める). 移動は一瞬 (core/geo.py の INSTANT).
- プロンプトの持ち帰り (自動. 押す操作は無い. 12/12 ユーザー「ボタンは無くてもいい」): ラボで直したプロンプト (🧩・設定のどこで直しても) は,
  最後に送ったときの欄 (lab_orig.json の fields. 最初は起動したとき) との差分で拾い (fields), 数秒おきに実際の data/ の
  lab_prompt_edits.json へ足す (NsfwLab.sync. server.py の lab_sync). 本体は動いたまま同じ間隔でそれを見つけて, 🧩 の保存と同じ道
  (promptedit.save) で取り込む (apply_pending. 起動し直さなくてよい. 止まっていれば次の起動で). 写したあとで実際の側でも同じ欄が
  変わっていたら, 上書きせずに飛ばして記録に残す. 取り込むのは既にある欄の pos / neg だけ (一覧に足した・消した項目は持ち帰らない).
"""
import json
import os
import random
import sys
import time
from datetime import datetime

from . import promptedit, store

LAB = os.environ.get("KURASHI_LAB") == "nsfw"
REAL = os.environ.get("KURASHI_LAB_REAL") or ""        # 実際の data/ (ラボのときだけ)
PENDING = "lab_prompt_edits.json"                       # 実際の data/ に置く持ち帰り待ち
ORIG = "lab_orig.json"                                  # 写しの中: 起動したときのプロンプトの欄
OPTS = "lab_opts.json"                                  # 写しの中: 🧪 の切り替え (断らない・止める)
_REAL_TIME = time.time
_REAL_DT = datetime
REC_KEYS = ("want", "arousal", "fam", "unmet")          # 直せる記録の値 (st["intim"])
PARAM_KEYS = ("affection", "trust", "mood", "energy", "sleepiness", "hygiene", "stress", "health")
STAGES = ("known", "contact", "visit", "live")
SYNC_SEC = 3                                            # ラボ → 本体の持ち帰りを見る間隔 (秒. server.py の lab_sync)
TRIALS = 300                                            # 受け方の見込み: 同じ状態で何度判定してみるか


def on():
    return LAB


def yes(app):
    """🧪「断らない」がオン: 判定の断りを受けるに変え, 場面の途中の合図・中に出すのを断るのも出さない (intimacy.feel・intimscene).
    断られると先の場面を確かめられないため (12/12 ユーザー). 見込み (記録を残さない判定) は本当の値のまま."""
    lab = getattr(app, "lab", None)
    return bool(lab and lab.yes)


def _key(ref):
    return json.dumps(ref, sort_keys=True, ensure_ascii=False)


def fields(app):
    """🧩 で書き戻せる欄 (promptedit.save と同じ ref) の, いまの pos / neg. {key: {ref, label, pos, neg}} (looks は neg なし)."""
    out = {}

    def put(ref, label, d, neg=True):
        d = d or {}
        out[_key(ref)] = {"ref": ref, "label": label, "pos": (d.get("pos") or "").strip() if ref["t"] == "looks" else (d.get("pos") or ""),
                          "neg": (d.get("neg") or "") if neg else None}
    pr = app.settings.get("prompt") or {}
    put({"t": "prefix"}, "共通", {"pos": pr.get("prefix_pos", ""), "neg": pr.get("prefix_neg", "")})
    put({"t": "looks"}, "あなたの見た目", {"pos": app.player_profile().get("looks") or ""}, neg=False)
    for cid, c in store.all_characters().items():
        put({"t": "char", "id": cid}, "キャラクター: %s" % c.get("name", cid), c)
    for i, ph in enumerate(app.world.get("phases") or []):
        put({"t": "phase", "i": i}, "時間帯: %s" % ph.get("label", i), ph)
    for p in app.params:
        for i, tg in enumerate(p.get("tags") or []):
            put({"t": "tag", "p": p.get("id"), "i": i}, "状態タグ: %s %s" % (p.get("label", p.get("id")), tg.get("label") or tg.get("tag") or i), tg)
    for a in app.actions:
        put({"t": "act", "id": a["id"]}, "行動: %s" % a.get("name", a["id"]), a)
        if isinstance(a.get("override"), dict):
            put({"t": "act_ov", "id": a["id"]}, "行動の一時シーン: %s" % a.get("name", a["id"]), a["override"])
        for i, r in enumerate(a.get("reactions") or []):
            put({"t": "react", "id": a["id"], "i": i}, "反応: %s / %s" % (a.get("name", a["id"]), r.get("key") or i), r)
    for x in app.prompts.all():
        put({"t": "prompt", "id": x["id"]}, "組み込み: %s" % (x.get("label") or x["id"]), x)
    for x in app.posing.all():
        put({"t": "pose", "id": x["id"]}, "ポーズ: %s" % (x.get("label") or x.get("name") or x["id"]), x)
    return out


def apply_pending(app):
    """(ふだんの起動で) ラボから持ち帰ったプロンプトを取り込む. 1 件ずつ 🧩 の保存と同じ道で. 取り込んだら置き場のファイルは消す.
    結果 {ok: [ラベル], skipped: [ラベル: 理由]} を返す (無ければ None). 画面は boot で一度だけ知らせる (app.lab_applied)."""
    path = store.dpath(PENDING)
    doc = store.load(path)
    if not doc:
        return None
    try:                                        # 先に取り出す (ラボがこの間に書き足した分は, 次の回に新しいファイルで来る)
        os.replace(path, path + ".take")
    except OSError:
        return None
    path += ".take"
    ok, skipped = [], []
    now = fields(app)
    for wid, items in (doc.get("worlds") or {}).items():
        for it in items or []:
            label = it.get("label") or it.get("ref", {}).get("t", "")
            if it.get("ref", {}).get("t") in ("phase", "tag", "act", "act_ov", "react") and wid != store.WORLD:
                skipped.append("%s（ラボで使っていたワールドと違うため）" % label)
                continue
            cur = now.get(_key(it.get("ref") or {}))
            if cur and cur["pos"].strip() == (it.get("pos") or "").strip() and (cur.get("neg") or "").strip() == (it.get("neg") or "").strip():
                continue                                # もう同じ (同じ分を二度受け取った)
            try:
                promptedit.save(app, None, [{"ref": it["ref"], "was": it["was"], "pos": it["pos"], "neg": it.get("neg") or ""}])
                ok.append(label)
            except (ValueError, KeyError, IndexError, TypeError) as e:
                skipped.append("%s（%s）" % (label, "ラボで写したあとで、こちらでも変わっていたため" if isinstance(e, ValueError) else "見つからないため"))
    try:
        os.remove(path)
    except OSError:
        pass
    if not ok and not skipped:
        return None
    res = {"ok": ok, "skipped": skipped}
    app.trace.add("lab", "ラボで直したプロンプトを取り込んだ", ok=len(ok), skipped=skipped)
    print("ラボで直したプロンプト: %d 件を取り込みました%s" % (len(ok), "（%d 件は飛ばしました）" % len(skipped) if skipped else ""))
    return res


class _Clock:
    """🧪「止める」の時計 (12/12 ユーザー「勝手に動かれても困る」). 世界は現実の時刻で進むので, 時計そのものを止める:
    time.time と, core / server の datetime.now をこれに差し替える (ラボの起動だけ). 止めている間は止めた時刻のまま
    (相手の予定・値・場面の待ち・メッセージが進まない). 再開したら, 止めていた分だけ遅れた時刻から進む (止めていた間は無かったことに).
    off: 止めていた長さの合計 (秒). frozen: 止めた時刻 (ゲームの時刻. 動いていれば None). 写しの中に残す (起動し直しても飛ばない)."""

    def __init__(self, off=0.0, frozen=None):
        self.off, self.frozen = float(off or 0), frozen

    def __call__(self):
        return self.frozen if self.frozen is not None else _REAL_TIME() - self.off

    def pause(self):
        if self.frozen is None:
            self.frozen = self()

    def resume(self):
        if self.frozen is not None:
            self.off = _REAL_TIME() - self.frozen
            self.frozen = None

    def install(self):
        time.time = self

        class _DT(_REAL_DT):
            @classmethod
            def now(cls, tz=None):
                return _REAL_DT.fromtimestamp(time.time(), tz)
        for name, m in list(sys.modules.items()):
            if m is not None and (name.startswith("core.") or name in ("server", "__main__")) and getattr(m, "datetime", None) is _REAL_DT:
                m.datetime = _DT

    @staticmethod
    def uninstall():
        """元の時計に戻す (テスト用)."""
        time.time = _REAL_TIME
        for m in list(sys.modules.values()):
            d = getattr(m, "datetime", None)
            if isinstance(d, type) and d is not _REAL_DT and issubclass(d, _REAL_DT) and d.__name__ == "_DT":
                m.datetime = _REAL_DT


class _Mid:
    """ゆらぎを 0 として点を見る (uniform は真ん中, 「今日はそういう気分じゃない」は引かない)."""
    @staticmethod
    def uniform(a, b):
        return (a + b) / 2.0

    @staticmethod
    def random():
        return 1.0


class NsfwLab:
    def __init__(self, app):
        self.app = app
        self.started = time.time()
        path = store.dpath(ORIG)
        if not store.load(path):            # 起動し直したときは, 最初に写したときのまま
            store.save(path, {"world": store.WORLD, "t": self.started, "fields": fields(app)})
        self.orig = store.load(path)
        self.started = float(self.orig.get("t", self.started))
        self.sent = []                      # この起動で本体へ送った欄のラベル (画面に出す)
        op = store.load(store.dpath(OPTS)) or {}
        self.yes = bool(op.get("yes", True))     # 断らない (既定はオン)
        self.clock = _Clock(op.get("off", 0), op.get("frozen"))
        if LAB:                                 # ラボの起動だけ (テストで nsfwlab.LAB を立てずに作ったときは差し替えない)
            self.clock.install()
        self._tr = (None, [])               # 判断の記録の読み込み (ファイルの大きさが変わったときだけ読み直す)

    def _trace(self, cid):
        app = self.app
        try:
            size = os.path.getsize(app.trace.path())
        except OSError:
            size = 0
        if self._tr[0] != size:
            self._tr = (size, [x for x in app.trace.read(t0=self.started) if x.get("c") == "intim"])
        return [{"t": x["t"], "m": x["m"], "v": x.get("v")} for x in self._tr[1] if x.get("id") == cid][-30:]

    # ------------------------------------------------------------------ 道具
    def _char(self, cid):
        app = self.app
        char = app.chars.get(cid or "")
        if not char:
            raise LookupError("キャラクターが見つかりません")
        if not app.intimacy.eligible(char):
            raise ValueError("20 歳以上の相手だけです")
        return char

    def people(self):
        app = self.app
        return [{"id": c["id"], "name": c.get("name", c["id"])} for c in app.chars.values() if app.intimacy.eligible(c)]

    def edits(self):
        """最後に送ったときから変わった欄 (送る候補)."""
        was, now = self.orig.get("fields") or {}, fields(self.app)
        out = []
        for k, cur in now.items():
            o = was.get(k)
            if o and (o["pos"] != cur["pos"] or (o.get("neg") or "") != (cur.get("neg") or "")):
                out.append({"ref": cur["ref"], "label": cur["label"], "was": {"pos": o["pos"], "neg": o.get("neg") or ""},
                            "pos": cur["pos"], "neg": cur.get("neg") or ""})
        return out

    # ------------------------------------------------------------------ 見る
    def view(self, cid=None, now=None):
        now = now or time.time()
        app = self.app
        with app.lock:
            app.intimscene.tick(now)
            sc = app.intimscene.rec()
            ppl = self.people()
            if not cid:
                cid = (sc or {}).get("cid") or (ppl[0]["id"] if ppl else None)
            out = {"people": ppl, "cid": cid, "sent": self.sent, "yes": self.yes,
                   "paused": self.clock.frozen is not None, "now": now,}
            if not cid or cid not in app.chars or not app.intimacy.eligible(app.chars[cid]):
                return out
            char, st = app.chars[cid], app.state(cid)
            I = app.intimacy
            r = I.rec(char, st)
            v = I.vals(char)
            mine = char.get("intim") or {}
            out["vals"] = [{"k": k, "v": round(x, 3), "set": k in mine} for k, x in v.items()]
            ts, seen, td = I.tagset(char), I.seen(st), I.tag_defs()       # 段 3: 倒錯のタグの好き / NG と, あなたが知った分
            out["tags"] = [{"k": k, "label": (td.get(k) or {}).get("label", k), "v": x, "set": k in (mine.get("tags") or {}),
                            "seen": seen.get(k)} for k, x in sorted(ts.items(), key=lambda kv: list(td).index(kv[0]) if kv[0] in td else 99)]
            out["rec"] = {k: round(float(r.get(k, 0) or 0), 1) for k in REC_KEYS}
            out["rec"].update(ref_left=max(0, int((r.get("ref_until", 0) - now) // 60)), refused=bool(r.get("refused")),
                              asks=len(r.get("asks") or []), pushed=len(r.get("pushed") or []), gave_in=len(r.get("gave_in") or []))
            out["params"] = {k: round(float(st["params"].get(k, 0) or 0), 1) for k in PARAM_KEYS}
            out["stage"] = app.bonds.stage(cid)
            out["lover"] = bool(app.love.lover(cid))
            out["together"] = app.bonds.mode(cid, now)
            out["alone"] = app.bonds.alone_with(cid, now)
            out["why"] = I.offer_why(char, st, now)
            out["guess"] = self._guess(char, st, now)
            j = I.last_judge
            if j and j.get("cid") == cid:
                out["judge"] = {"feel": j["feel"], "score": round(j["score"], 1), "need": round(j["need"], 1), "level": round(j["level"], 2),
                                "wall": j["wall"], "wall_at": j.get("wall_at"), "bold": j.get("bold"), "not_now": j.get("not_now"),
                                "hard": j.get("hard"), "forced": j.get("lab_forced"), "fit": None if j.get("fit") is None else round(j["fit"], 2),
                                "terms": [[k, round(x, 1)] for k, x in j.get("terms") or []], "ago": int(now - j["t"])}
            out["scene"] = self._scene(char, st, sc, now) if sc and sc.get("cid") == cid else None
            out["trace"] = self._trace(cid)
            return out

    def _guess(self, char, st, now):
        """いま誘ったらどう受けるか: ゆらぎ 0 の点と内訳, 同じ状態で何度も判定したときの割合 (記録は残さない)."""
        app, I = self.app, self.app.intimacy
        ctx = app.context(char, st, datetime.fromtimestamp(now))
        mid = I.score(char, st, ctx, now, rng=_Mid())
        n = {}
        rng = random.Random(1)
        for _ in range(TRIALS):
            f = I.feel(char, st, ctx, now, record=False, rng=rng)["feel"]
            n[f] = n.get(f, 0) + 1
        return {"score": round(mid["score"], 1), "need": round(mid["need"], 1), "level": round(mid["level"], 2), "wall": mid["wall"],
                "wall_at": mid["wall_at"], "terms": [[k, round(x, 1)] for k, x in mid["terms"]],
                "odds": {k: round(100.0 * x / TRIALS) for k, x in n.items()}}

    def _scene(self, char, st, c, now):
        app, S = self.app, self.app.intimscene
        b = c.get("beat") or {}
        out = {"beat": b.get("kind"), "left": max(0, int(b.get("due", now) - now)) if b else None, "feel": c.get("now"),
               "act": c.get("act"), "posture": c.get("posture"), "cond": c.get("cond"), "fin": c.get("fin"),
               "her_off": sorted(p for p, on in c["her"].items() if not on), "you_off": sorted(p for p, on in c["you"].items() if not on),
               "gear": sorted("%s=%s" % kv for kv in ((c.get("gear") or {}).get("her") or {}).items()),
               "turns": c.get("turns", 0), "pics": c.get("pics", 0), "entry": c.get("entry"),
               "init": c.get("init"), "interp": c.get("interp"), "edged": c.get("edged", 0), "no_acts": c.get("no_acts") or [],
               "pain": round(float(c.get("pain", 0)), 1), "shame": round(float(c.get("shame", 0)), 1), "anx": round(float(c.get("anx", 0)), 1),
               "lean": {"pain": round(app.intimacy.lean(char, "pain"), 2), "show": round(app.intimacy.lean(char, "show"), 2)}}
        j = app.jobs.get(c.get("job") or "")
        out["job"] = j.get("status") if j else None
        act = S.pic_act(c)
        if act:
            dt = datetime.fromtimestamp(now)
            S._set_dress(char, st, c)
            pos, neg, parts = app.build_prompt(char, st, dt, act)
            out["prompt"] = {"pos": pos, "neg": neg, "parts": [{"src": p.get("src", ""), "pos": p.get("pos", ""), "neg": p.get("neg", "")}
                                                                 for p in parts if p.get("pos") or p.get("neg")]}
        return out

    # ------------------------------------------------------------------ 始める
    def _alone(self, cid, now):
        """二人きりにする: もう二人きりならそのまま. そうでなければ相手の家に上がっている形に (同居相手でも. 確かめ用なので
        相手の予定・あなたの外出に関わらず, 形の上で二人きりにする)."""
        bonds = self.app.bonds
        if bonds.alone_with(cid, now):
            return
        bonds.start(cid, "visit", now)
        if not bonds.alone_with(cid, now):
            raise ValueError("二人きりになれません")

    def start(self, cid, how, now=None):
        """場面を始める. how: invite (ふだんの判定で誘う. 関門・セリフ・反応も本体のまま) / eager・shy・reluctant (その受け方ですぐ) /
        her (相手から誘ってきた) / gave (迫って折れた: 渋々)."""
        now = now or time.time()
        app = self.app
        char = self._char(cid)
        if how == "invite":
            with app.lock:
                st = app.state(cid)
                if app.intimscene.active():
                    app.intimscene.interrupt(now, "other")
                self._alone(cid, now)
                st.get("cooldowns", {}).pop("intim_invite", None)      # 何度でも試せるように (判定に使う記録は残す)
                app.intimacy.rec(char, st).pop("refused", None)
                app.save_state(cid)
            return {"act": app.act("intim_invite", cid)}
        if how not in ("eager", "shy", "reluctant", "her", "gave"):
            raise ValueError("始め方が分かりません")
        with app.lock:
            st = app.state(cid)
            if app.intimscene.active():
                app.intimscene.interrupt(now, "other")
            self._alone(cid, now)
            a = app.action("intim_invite")
            ov = dict(a.get("override") or {})
            ov["until"] = now + float(ov.get("minutes", 60)) * 60
            ov["from_action"] = "intim_invite"
            st["override"] = ov
            if how == "gave":
                rr = app.intimacy.rec(char, st)
                rr["gave_in"] = list(rr.get("gave_in") or []) + [{"t": now}]
            feel = {"her": "eager", "gave": "reluctant"}.get(how, how)
            app.intimscene.begin(char, st, feel, "her" if how == "her" else "you", now, gave=how == "gave")
            app.save_state(cid)
            app.trace.add("intim", "（確かめ用）場面をすぐ始めた: %s" % how, cid, now)
            return {"ok": True}

    # ------------------------------------------------------------------ 直す
    def set_vals(self, cid, vals, now=None):
        """値を直す. vals: {rec: {want …}, params: {affection …}, mine: {libido …: 数 / null で消す}, tags: {feet …: like / ng / none
        (無い鍵はくじ)}, stage, lover, clear, forget (知った好き / NG を消す)}."""
        now = now or time.time()
        app = self.app
        char = self._char(cid)
        with app.lock:
            st = app.state(cid)
            r = app.intimacy.rec(char, st)
            for k, x in (vals.get("rec") or {}).items():
                if k in REC_KEYS and x is not None:
                    r[k] = max(0.0, min(100.0, float(x)))
            for k, x in (vals.get("params") or {}).items():
                if k in PARAM_KEYS and x is not None:
                    st["params"][k] = max(0.0, min(100.0, float(x)))
            if vals.get("clear"):            # 判定に効く記録を消す (さっき断った・迫った・渋々・終えたばかり)
                for k in ("asks", "pushed", "gave_in", "stops", "you_no"):
                    r[k] = []
                r.pop("refused", None)
                r["ref_until"] = 0
            if vals.get("forget"):           # 段 3: あなたが知った好き / NG を消す (聞いた日も)
                r.pop("seen", None)
                r.pop("asked", None)
            mine = vals.get("mine")
            tags = vals.get("tags")
            if mine is not None or tags is not None:
                base = app.intimacy.vals(dict(char, intim={}))
                cur = dict(char.get("intim") or {})
                for k, x in (mine or {}).items():
                    if k not in base:
                        continue
                    if x is None or x == "":
                        cur.pop(k, None)
                    else:
                        cur[k] = float(x)
                if tags is not None:            # 段 3: タグの好き / NG (like / ng / none. 空ならくじ)
                    tc = {k: x for k, x in tags.items() if k in app.intimacy.tag_defs() and x in ("like", "ng", "none")}
                    if tc:
                        cur["tags"] = tc
                    else:
                        cur.pop("tags", None)
                c2 = dict(char, intim=cur)
                if not cur:
                    c2.pop("intim", None)
                app.save_character(c2)
            if vals.get("stage") in STAGES and vals["stage"] != app.bonds.stage(cid):
                app.bonds.set_stage(cid, vals["stage"], now)
            if vals.get("lover") is not None and bool(vals["lover"]) != bool(app.love.lover(cid)):
                if vals["lover"]:
                    app.love.begin(cid, now, "you")
                else:
                    b = app.bonds.rec()["bonds"].get(cid) or {}
                    b.pop("lover", None)
                    app.bonds.save()
            app.save_state(cid)
        return {"ok": True}

    def set_opts(self, yes=None, pause=None):
        """🧪「断らない」・「止める」を切り替える (写しの中に残す. 起動し直しても同じ)."""
        with self.app.lock:
            if yes is not None:
                self.yes = bool(yes)
            if pause is not None:
                if pause:
                    self.clock.pause()
                else:
                    self.clock.resume()
            store.save(store.dpath(OPTS), {"yes": self.yes, "off": self.clock.off, "frozen": self.clock.frozen})
        return {"ok": True, "yes": self.yes, "paused": self.clock.frozen is not None}

    def skip(self, now=None):
        """待ちを飛ばす: いまの切れ目の待つ秒をいまにして進める (相手の番になる)."""
        now = now or time.time()
        app = self.app
        with app.lock:
            c = app.intimscene.rec()
            if not c or not c.get("beat"):
                raise ValueError("いま進めている場面がありません")
            c["beat"]["due"] = now
            app.intimscene.tick(now)
            app.presence.save()
        return {"ok": True}

    def her_move(self, kind, arg=None, beat=None, now=None):
        """相手の手を選ぶ (場面の「あなた / 相手」の切り替えで「相手」. intimscene.her_move: ふだんの相手の番と同じ道で進める)."""
        with self.app.lock:
            return self.app.intimscene.her_move(kind, arg, beat, now)

    def regen(self, now=None):
        """いまの場面の絵を作り直す (変わっていなくても・自動生成がオフでも)."""
        now = now or time.time()
        app = self.app
        with app.lock:
            c = app.intimscene.rec()
            if not c:
                raise ValueError("いま進めている場面がありません")
            char, st = app.chars[c["cid"]], app.state(c["cid"])
            e = app.intimscene._pic(char, st, c, now, force=True)
            if not e:
                raise ValueError("まだ何をするか決まっていないか、絵を作っている途中です")
            app.presence.save()
            app.save_state(c["cid"])
        return {"ok": True, "entry": e["id"]}

    # ------------------------------------------------------------------ 持ち帰る (自動)
    def sync(self):
        """直したプロンプトを実際の data/ の持ち帰り待ちに足す (数秒おき. 本体が動いていればすぐ, 止まっていれば次の起動で取り込む).
        送った欄は基準 (lab_orig.json の fields) を今の値に進める. 本体がまだ取り込んでいない欄をまた直したら, 元の was のまま pos を
        置き換え, 元に戻したら待ちから外す. 送ったものが無ければ 0."""
        if not REAL:
            return 0
        app = self.app
        with app.lock:
            items = self.edits()
            if not items:
                return 0
            path = os.path.join(REAL, PENDING)
            doc = store.load(path) or {}
            wid = self.orig.get("world") or store.WORLD
            have = {_key(x["ref"]): x for x in (doc.get("worlds") or {}).get(wid) or []}
            for it in items:
                k = _key(it["ref"])
                if k in have:
                    it = dict(it, was=have[k]["was"])
                if it["was"]["pos"] == it["pos"] and (it["was"].get("neg") or "") == (it.get("neg") or ""):
                    have.pop(k, None)                       # 本体へ届く前に元へ戻した
                else:
                    have[k] = it
                if it["label"] not in self.sent:
                    self.sent.append(it["label"])
            doc.setdefault("worlds", {})[wid] = list(have.values())
            if not any(doc["worlds"].values()):
                try:
                    os.remove(path)
                except OSError:
                    pass
            else:
                doc["t"] = time.time()
                store.save(path, doc)
            base = self.orig.setdefault("fields", {})
            cur = fields(app)
            for it in items:
                k = _key(it["ref"])
                base[k] = cur[k]
            store.save(store.dpath(ORIG), self.orig)
            return len(items)
