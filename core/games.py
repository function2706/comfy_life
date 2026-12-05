"""ミニゲーム.

kind ごとの遊び方:
  yakyuken   野球拳 (脱衣)          acchimuite  あっち向いてホイ
  mahjong    二人打ち簡易麻雀 (脱衣)  connect4 / hex / reversi  盤面の二人対戦

ゲームの状態はキャラの state["game"] に持つ. 要所ごとにログ記録 (セリフ・効果・画像) を作る.
セリフ・効果・プロンプト・段階は data/minigames.json で編集できる.
"""
import json
import math
import random
import time
from datetime import datetime

from . import boardgames as BG
from . import cond
from .keys import line_keys
from . import cards as CD
from . import daifugo as DF
from . import forfeit as FF
from . import hanafuda as HF
from . import mahjong as MJ
from . import mj4 as MJ4
from . import numeron as NM
from . import prefs as prefs_mod
from . import speedcards as SC
from . import store as store_mod
from . import table as table_mod
from . import yacht as YT
from .places import PLACES

BEATS = {"rock": "scissors", "scissors": "paper", "paper": "rock"}
HANDS = ("rock", "scissors", "paper")
DIRS = ("up", "down", "left", "right")
CARD_KINDS = ("koikoi", "poker", "blackjack", "concentration", "oldmaid", "doubt")
ROUND_KINDS = ("koikoi", "poker", "blackjack")   # 何局かやって決着する (脱衣 or 勝ち数/合計点)
TABLE_KINDS = ("mahjong4", "daifugo")      # 3 人以上の卓のゲーム (S22 / S23 / S25. 席は core/table.py)
KINDS = ("yakyuken", "acchimuite", "mahjong", "connect4", "hex", "reversi", "yacht", "numeron", "speed") + CARD_KINDS + TABLE_KINDS
STRIP_KINDS = ("yakyuken", "mahjong")   # stages が必須のもの
BOARD_KINDS = ("connect4", "hex", "reversi")
UNIT_ROUND_KINDS = ("yakyuken", "mahjong") + ROUND_KINDS     # 1 局 = 1 勝負 (ほかは 1 ゲーム = 1 勝負. core/forfeit.py)
# 相手の手を一手ずつ見せるゲーム: 操作 1 回の間の途中の盤面を game["_frames"] にためて返し, 画面が間隔をあけて順に見せる
# (_snap. 以前は結果の盤面だけを返していたので, 相手の番が一瞬で終わって何が起きたか分からなかった. 12/05 ユーザー)
FRAME_KINDS = ("connect4", "hex", "reversi", "yacht", "daifugo") + CARD_KINDS

# できる場所 (A12 の 1 行目). ゲーム名ではなく, 要る道具 (needs) と罰の重さ (privacy) と, いる場所の属性の組み合わせで決める.
# needs: 要る道具 (none = 道具なし). 道具は家 (あなたの家・相手の家) にしか無い (持ち歩かない) ので, 道具の要るゲームは家だけ.
# privacy: public (人前で可) / private (二人きりの室内のみ. 脱衣). 定義に needs / privacy を書けば, それが優先する
# 卓のゲーム (TABLE_KINDS) は別の決まり: 卓のある店 (places.TABLES) なら店の道具で, 家ならゲーム機 (console) で遊ぶ (table_where)
NEEDS = {"tiles": "麻雀牌", "board": "盤とコマ", "dice": "サイコロ", "hanafuda": "花札", "cards": "トランプ", "console": "ゲーム機"}
KIND_NEEDS = {"mahjong": "tiles", "mahjong4": "tiles", "connect4": "board", "hex": "board", "reversi": "board", "yacht": "dice",
              "koikoi": "hanafuda", "poker": "cards", "blackjack": "cards", "concentration": "cards", "oldmaid": "cards",
              "doubt": "cards", "speed": "cards", "daifugo": "cards"}     # 野球拳・あっち向いてホイ・数当て (口とスマホのメモで足りる) は道具なし
PRIVACY = ("public", "private")
SPOT_LABEL = {"home": "あなたの家", "her_home": "相手の家", "shop": "お店", "outdoor": "外", "moving": "移動中"}


def needs_of(g):
    n = g.get("needs")
    return n if n in NEEDS or n == "none" else KIND_NEEDS.get(g.get("kind"), "none")


def privacy_of(g, pens=None):
    """人前でできるか. pens (選んだ罰ゲーム) を渡せば, その組み合わせで (罰のどれかが private なら private. core/forfeit.py).
    渡さなければ定義の既定の組み合わせ (脱衣ゲームは private)."""
    p = g.get("privacy")
    if p in PRIVACY:
        return p
    if pens is None:
        return "private" if Games._is_strip(g) else "public"
    return FF.privacy_of(pens)


def judge(me, her):
    """1 = あなたの勝ち, -1 = 相手の勝ち, 0 = あいこ."""
    if me == her:
        return 0
    return 1 if BEATS[me] == her else -1



def mj4_player_act(m, payload, live_wall=70):
    """4 人麻雀のあなたの操作 (次の局へ・ツモ・ロン・見送り・鳴き・槓・九種九牌・打牌) を進める. 卓は相手キャラの卓とフリー卓 (core/freetable.py) で共通."""
    act = payload.get("act")
    if act == "next":
        if m["phase"] != "hand_end":
            raise ValueError("まだ局の途中です")
        MJ4.start_hand(m, live_wall)
    elif act == "tsumo":
        MJ4.player_tsumo(m)
    elif act == "ron":
        MJ4.player_ron(m)
    elif act in ("skip", "pass"):
        MJ4.player_skip(m)
    elif act in ("pon", "chi", "minkan"):
        MJ4.player_call(m, act, payload.get("idx", 0))
    elif act in ("ankan", "kakan"):
        try:
            MJ4.player_kan(m, act, int(payload.get("kind")))
        except (TypeError, ValueError) as e:
            raise ValueError(str(e) if isinstance(e, ValueError) and str(e) else "槓する牌を選んでください")
    elif act == "kyuushu":
        MJ4.player_kyuushu(m)
    elif act in ("discard", "riichi"):
        try:
            t = int(payload.get("tile"))
        except (TypeError, ValueError):
            raise ValueError("切る牌を選んでください")
        MJ4.player_discard(m, t, riichi=(act == "riichi"))
    else:
        raise ValueError("不明な操作です: %s" % act)


class Games:
    def __init__(self, app):
        self.app = app

    # ================================================================== 共通
    def get(self, gid):
        for g in self.app.minigames:
            if g.get("id") == gid:
                return g
        raise KeyError("ミニゲームが見つかりません: %s" % gid)

    def _hand_name(self, g, h):
        return (g.get("hands") or {}).get(h, {}).get("name", h)

    def _dir_name(self, g, d):
        return (g.get("dirs") or {}).get(d, {}).get("name", d)

    def _ctx(self, char, st, dt, game, **extra):
        ctx = self.app.context(char, st, dt)
        ctx.update({"game": game["id"], "game_stage": game.get("stage", 0), "game_round": game.get("round", 0),
                    "lives": game.get("lives", 0), "my_point": game.get("me", 0), "her_point": game.get("her", 0)})
        ctx.update(extra)
        return ctx

    def _lines_def(self, g, event):
        """event のセリフを持つ定義. 無ければ lines_from の定義 (4 人麻雀のリーチ・流局・やめるは麻雀のセリフを使う)."""
        if (g.get("lines") or {}).get(event) or not g.get("lines_from"):
            return g
        try:
            return self.get(g["lines_from"])
        except KeyError:
            return g

    def _line(self, g, event, ctx):
        g = self._lines_def(g, event)
        lines = (g.get("lines") or {}).get(event) or []
        if not lines:
            return {"text": ""}
        r = self.app.pick_reaction({"reactions": lines}, ctx)
        if r not in lines:
            return r
        r = dict(r)
        r["_pkey"] = "mg.%s.%s.%s" % (g["id"], event, line_keys(lines)[lines.index(r)])   # 性格プリセットの差し替え用
        return r

    def _text(self, char, line):
        return self.app.persona_text(char, line.get("_pkey")) or line.get("text", "")

    def _fmt(self, text, char, scene, dt, extra):
        text = self.app.format_text(text, char, scene, dt)
        for k, v in extra.items():
            text = text.replace("{%s}" % k, str(v))
        return text

    def _skill(self, g, st):
        """AI の強さと凡ミス率. 眠いと甘くなり, 不機嫌でも集中を欠く."""
        p = st["params"]
        skill = float(g.get("skill", 0.7))
        err = float(g.get("err", 0.05)) + max(0.0, p.get("sleepiness", 0) - 50) / 250.0
        if p.get("mood", 50) < 30:
            err += 0.1
        return skill, min(err, 0.8)

    def _record(self, cid, char, st, g, line, extra, act_pos, effects_key, label, image=True):
        """要所のログ記録を作り, 効果を適用し, 画像を出す."""
        now = time.time()
        dt = datetime.fromtimestamp(now)
        eff = ((g.get("effects") or {}).get(effects_key) or {}) if effects_key else {}
        if eff:     # 遊んでも, 確実に仲が深まるわけではない
            eff, _ = self.app.bonds.realize(char, st, eff, None, now)     # 1 回のゲームで何度も来るので, 繰り返しは数えない
            self.app.bonds.touch(st, now)
        deltas = self.app.apply_effects(st, eff) if eff else {}
        scene = self.app.scene_at(char, st, dt)
        text = self._fmt(self._text(char, line), char, scene, dt, extra)
        pseudo = {"id": "_game_" + g["id"], "name": "%s%s" % (g.get("name", ""), label),
                  "icon": g.get("icon", "🎲"), "pos": ", ".join(x for x in (g.get("pos", ""), act_pos) if x),
                  "neg": g.get("neg", "")}
        pos, neg, parts = self.app.build_prompt(char, st, dt, pseudo, line)
        st["last_interaction"] = now
        entry = self.app._new_entry(cid, now, pseudo, text, deltas, scene, dt, pos, neg, parts)
        job = None
        if image and self.app.settings.get("auto_generate"):
            job = self.app._present_image(cid, entry)
        return entry, job

    def _say(self, char, st, g, event, game, **extra):
        """記録を残さない一言 (吹き出し用)."""
        lines = (self._lines_def(g, event).get("lines") or {}).get(event)
        if not lines:
            return None
        dt = datetime.now()
        line = self._line(g, event, self._ctx(char, st, dt, game, **extra))
        return self._fmt(self._text(char, line), char, self.app.scene_at(char, st, dt), dt,
                         {k: v for k, v in extra.items() if isinstance(v, (str, int, float))}) or None

    # ---- 成績 (情報タブ. 12/05): 決着・途中でやめた・中断を 1 試合 1 回だけ data/worlds/<id>/game_stats.json に
    STATS_KEEP = 3000

    def _stat(self, cid, char, g, game, result):
        """result: win / lose / draw / quit (やめた) / interrupted (中断). 卓のゲームは順位も."""
        if not game or game.get("_stat"):
            return
        game["_stat"] = True
        rec = {"t": time.time(), "gid": g.get("id"), "kind": g.get("kind"), "name": g.get("name", ""), "cid": cid, "result": result}
        m = game.get("mj4") or game.get("dfg")
        if m and m.get("final") and game.get("table"):
            rk = m["final"]["ranks"]
            her = table_mod.seat_of(game["table"], "char")
            rec.update(rank=rk[0], her_rank=rk[her] if her is not None else None, seats=len(rk))
        p = store_mod.wpath("game_stats.json")
        lst = store_mod.load(p, []) or []
        lst.append(rec)
        store_mod.save(p, lst[-self.STATS_KEEP:])

    def stats(self):
        """ミニゲームの成績: ゲームごと (と相手ごと) の回数・勝ち・負け・引き分け・やめた・勝率・卓のゲームの平均順位."""
        lst = store_mod.load(store_mod.wpath("game_stats.json"), []) or []
        out = {}

        def add(d, r):
            d["n"] += 1
            d[r["result"] if r["result"] in ("win", "lose", "draw") else "quit"] += 1
            if r.get("rank"):
                d["ranks"].append(r["rank"])
            d["last"] = max(d["last"], r["t"])
        for r in lst:
            g = out.setdefault(r["gid"], {"gid": r["gid"], "name": r.get("name", ""), "kind": r.get("kind"), "n": 0, "win": 0, "lose": 0,
                                          "draw": 0, "quit": 0, "ranks": [], "last": 0, "by": {}})
            add(g, r)
            ch = self.app.chars.get(r.get("cid")) or {}
            b = g["by"].setdefault(r.get("cid") or "", {"cid": r.get("cid"), "name": ch.get("name") or "（いまはいない人）", "n": 0, "win": 0,
                                                         "lose": 0, "draw": 0, "quit": 0, "ranks": [], "last": 0})
            add(b, r)

        def fin(d):
            done = d["win"] + d["lose"] + d["draw"]
            d["rate"] = round(100.0 * d["win"] / done, 1) if done else None
            d["avg_rank"] = round(sum(d["ranks"]) / float(len(d["ranks"])), 2) if d["ranks"] else None
            d.pop("ranks")
            return d
        games = []
        for g in out.values():
            g["by"] = sorted((fin(b) for b in g["by"].values()), key=lambda x: -x["n"])
            games.append(fin(g))
        return sorted(games, key=lambda x: (-x["n"], -x["last"]))

    def _save(self, cid):
        self.app.save_state(cid)
        self.app.save_log(cid)

    # ---------------------------------------------------------- 脱ぐ段階 (罰ゲーム「脱ぐ」. S29 / A36)
    # 段階はゲームを始めるときに決め, game["stages"] に写す (進行中に既定を変えても変わらない).
    # 始める画面の初期値 = 設定の既定 settings["strip_stages"] (全ゲーム共通 1 つ). 無ければそのゲームの定義の stages,
    # それも無ければ野球拳の定義の stages (= 以前の見え方のまま). 以前の版で始めた途中のゲーム (game に stages が無い) は定義のまま.
    # 段階の形: {label, mode (add / replace), pos, neg, remove, off}. off は外す服の区分 (wardrobe.SLOTS のキー):
    # 部品の組み合わせを着ていれば, その区分の部品を外した服で描く (一式・文の服装には効かず, タグだけ).
    # 脱ぐ枚数は二人とも 段階の数 - 1 (最初の段階はいまの服. 相手は脱ぎきって降参, あなたはライフ).
    STAGE_MAX = 10

    def stage_slots(self):
        from .wardrobe import SLOTS, OUTER
        return {k: v for k, v in SLOTS.items() if k != OUTER}

    def norm_stages(self, stages):
        """画面から来た段階の並びを確かめる (2〜10 段)."""
        if not isinstance(stages, list):
            raise ValueError("段階の形が違います")
        if not 2 <= len(stages) <= self.STAGE_MAX:
            raise ValueError("段階は 2〜%d 個にしてください（最初はいまの服）" % self.STAGE_MAX)
        slots = self.stage_slots()
        out = []
        for i, s in enumerate(stages):
            if not isinstance(s, dict):
                raise ValueError("段階の形が違います")
            t = {"label": (str(s.get("label") or "").strip()[:20]) or ("いつもの服" if i == 0 else "段階 %d" % i),
                 "mode": "replace" if s.get("mode") == "replace" else "add"}
            for k in ("pos", "neg", "remove"):
                t[k] = str(s.get(k) or "").strip()[:300]
            off = [x for x in slots if x in (s.get("off") or [])]
            if off:
                t["off"] = off
            out.append(t)
        return out

    def stages0(self, g):
        """始める画面の段階の初期値 (設定の既定 → 定義)."""
        return self.app.settings.get("strip_stages") or self._stages(g)

    def save_default_stages(self, stages):
        """設定の既定を保存する. None (空) なら消して, ゲームの定義に戻す."""
        with self.app.lock:
            v = self.norm_stages(stages) if stages else None
            self.app.settings["strip_stages"] = v
            store_mod.save_settings(self.app.settings)
            return v

    def game_stages(self, g, game):
        """いまのゲームの段階 (始めたときに写したもの. 以前の版の途中のゲームは定義)."""
        return (game or {}).get("stages") or self._stages(g)

    def stage_outfit(self, g, char, st, stage, giveup=False, stages=None):
        """段階に応じた服装 (段階 1..n を順に適用)."""
        app = self.app
        base = app.scene_at(char, dict(st, game=None), datetime.now())   # 着せ替え込みの今の服
        pos, neg, remove = base["outfit"], base["outfit_neg"], []
        stages = stages or self._stages(g) or [{}]
        steps = list(stages[1:stage + 1])
        off = {x for s in steps for x in s.get("off") or []}
        if off:      # 外す区分: 部品の組み合わせを着ていれば, その部品を外した服から
            ward = app.wardrobe
            coord = ward.as_coord(ward.worn(char, st)) or base.get("self_coord") or {}
            if coord:
                from .wardrobe import key_slot
                v = ward.coord_view(char, {k: x for k, x in coord.items() if key_slot(k) not in off})
                pos, neg = ward.resolve(char, v["pos"]), v["neg"]
        gu = g.get("giveup") if g.get("stages") else self._default_def().get("giveup")
        if giveup and gu:
            steps.append(gu)
        label = stages[0].get("label", "")
        for s in steps:
            if s.get("mode") == "replace":
                pos, neg = s.get("pos", ""), s.get("neg", "")
            else:
                pos = ", ".join(x for x in (pos, s.get("pos", "")) if x)
                neg = ", ".join(x for x in (neg, s.get("neg", "")) if x)
            remove += [t.strip() for t in (s.get("remove") or "").split(",") if t.strip()]
            label = s.get("label", "")
        return {"pos": pos, "neg": neg, "remove": remove, "label": label}

    @staticmethod
    def _is_strip(g):
        """定義が脱衣ゲーム (既定の組み合わせが脱衣)."""
        return g.get("kind") in STRIP_KINDS or bool(g.get("stages"))

    def strips(self, g, game):
        """いまの勝負が脱衣つきか (選んだ罰ゲームしだい)."""
        return self.app.forfeit.strips(g, game)

    def _default_def(self):
        """脱衣の段階を持たないゲームに脱衣を選んだとき, 段階を借りる定義 (野球拳)."""
        return next((x for x in self.app.minigames if x.get("kind") == "yakyuken" and x.get("stages")), {})

    def default_stages(self):
        return self._default_def().get("stages") or [{"label": "いつもの服"}, {"label": "上着を脱いだ"}, {"label": "下着姿"}]

    def _stages(self, g):
        return g.get("stages") or self.default_stages()

    def _strip(self, g, char, st, game, steps):
        """キャラが steps 段階脱ぐ. 脱ぎきったら降参して True."""
        stages = self.game_stages(g, game)
        n = len(stages)
        if game["stage"] + steps >= n:
            game["stage"] = n - 1
            game["outfit"] = self.stage_outfit(g, char, st, game["stage"], giveup=True, stages=stages)
            return True
        game["stage"] += steps
        game["outfit"] = self.stage_outfit(g, char, st, game["stage"], stages=stages)
        return False

    # ================================================================== できる場所
    def spot(self, cid, now=None):
        """cid と一緒にいる場所の属性. そばにいなければ None.
        spot: home (あなたの家. 同居・来てもらっている・泊まり) / her_home (相手の家. 泊まりも) / shop (人目のある店) /
              outdoor (屋外) / moving (一緒に移動中). tools: 道具がある (家だけ). private: 二人きりの室内."""
        app = self.app
        now = now or time.time()
        if not app.bonds.together(cid, now):
            return None
        if app.outside_with(cid, now):
            st = app.state(cid)
            if app.presence.rec().get("travel") or app.outing_trip(st, now) or app.outing_moving(st, now):
                sp = "moving"
            else:
                pl = app.geo.where(now)
                info = PLACES.get(pl)
                sp = "outdoor" if (info is None or info["outdoor"]) else "shop"
            return {"spot": sp, "indoor": sp == "shop", "tools": False, "private": False}
        sp = "her_home" if app.bonds.mode(cid, now) == "visit" else "home"
        return {"spot": sp, "indoor": True, "tools": True, "private": app.bonds.alone_with(cid, now)}

    def place_why(self, g, cid, now=None, char=None, pens=None, sp=False):
        """いる場所で g を遊べない理由. 遊べるなら None (そばにいないときも None: それは別に断る).
        pens: 選んだ罰ゲーム (人前でできない罰があれば, 二人きりの家だけ). 無ければ定義の既定の組み合わせ."""
        if sp is False:                 # sp: 求め済みの居場所 (一覧で 1 回だけ求める. spot は 1 回 0.05 秒ほどかかる)
            sp = self.spot(cid, now)
        if sp is None:
            return None
        if g.get("kind") in TABLE_KINDS:
            return self.table_where(g, cid, now, sp)[2]
        need = needs_of(g)
        if need != "none" and not sp["tools"]:
            return "%sが無いので、ここでは遊べません（家で遊べます）" % NEEDS[need]
        if privacy_of(g, pens) == "private" and not (sp["indoor"] and sp["private"] and sp["tools"]):
            if sp["spot"] in ("home", "her_home"):
                return "ほかの人がいるので遊べません（二人きりのときだけ）"
            return "人目があるので、ここでは遊べません（二人きりの家で）"
        return None

    # ================================================================== API
    def view(self, char, st, ctx):
        games = []
        near = self.app.bonds.together(char["id"])      # そばにいない相手とは遊べない
        now = time.time()
        here = self.spot(char["id"], now) if near else None     # 居場所は一覧で 1 回だけ求める
        for g in self.app.minigames:
            if g.get("hidden"):          # 一覧に出さない (ダウトは既定で. 定義の "hidden" を消すと戻る)
                continue
            desc = (g.get("desc") or "").replace("{name}", char.get("name", "")).replace(
                "{target}", str(g.get("target", 3)))
            why = self.place_why(g, char["id"], now, sp=here) if near else None
            games.append({"id": g["id"], "name": g.get("name", g["id"]), "icon": g.get("icon", "🎲"), "desc": desc,
                          "kind": g.get("kind"), "ok": near and not why and cond.check(g.get("require", ""), ctx),
                          "require": g.get("require", ""), "why": why or "", "needs": needs_of(g),
                          "privacy": privacy_of(g), "preset": FF.Forfeit.preset(g),
                          "base_ok": bool(near and cond.check(g.get("require", ""), ctx)),
                          "pub_why": (self.place_why(g, char["id"], now, pens=[], sp=here) or "") if near else "",
                          "stages0": self.stages0(g), "table": self._table_opts(g, char["id"], now, sp=here) if near else None})
        cur = st.get("game")
        out = None
        ff = self.app.forfeit
        opts = ff.options(char, st, char["id"])
        sp = here
        opts["private_ok"] = bool(sp and sp["indoor"] and sp["private"] and sp["tools"])
        opts["stage_slots"] = self.stage_slots()
        opts["stages_default"] = bool(self.app.settings.get("strip_stages"))
        fv = ff.view(char, st, now)
        if cur:
            try:
                g = self.get(cur["id"])
            except KeyError:
                st["game"] = None
                return {"list": games, "current": None, "options": opts, "forfeit": fv}
            kind = g.get("kind")
            out = {"id": cur["id"], "name": g.get("name"), "kind": kind, "round": cur.get("round", 0),
                   "phase": cur.get("phase", "rps")}
            if kind in ("yakyuken", "acchimuite"):
                out["hands"] = {h: {"name": self._hand_name(g, h), "icon": (g.get("hands") or {}).get(h, {}).get("icon", "")}
                                for h in HANDS}
                out["dirs"] = {d: {"name": self._dir_name(g, d), "icon": (g.get("dirs") or {}).get(d, {}).get("icon", "")}
                               for d in DIRS}
            out["bout"] = ff.bout_view(g, cur)
            if self.strips(g, cur):
                out.update(strip=True, stage=cur.get("stage", 0), stages=len(self.game_stages(g, cur)),
                           stage_label=(cur.get("outfit") or {}).get("label", ""),
                           lives=cur.get("lives", 0), lives_max=int(cur.get("lives_max") or g.get("lives", 3)))
            if kind == "acchimuite" or (kind in ROUND_KINDS and not self.strips(g, cur)):
                out.update(me=cur.get("me", 0), her=cur.get("her", 0), target=int(g.get("target", 3)),
                           rounds=int(g.get("rounds", 0)), match=g.get("match", "wins"))
            if kind in CARD_KINDS:
                out["cards"] = self._cards_view(g, cur)
            if kind == "mahjong":
                out["mj"] = self._mj_view(cur)
            if kind in BOARD_KINDS:
                out["board"] = self._board_view(g, cur)
            if kind == "yacht":
                out["yacht"] = self._yacht_view(cur)
            if kind == "numeron":
                out["nm"] = self._nm_view(cur)
            if kind == "speed":
                out["speed"] = self._speed_view(cur)
            if kind == "mahjong4":
                out["mj4"] = self._mj4_view(cur, char)
            if kind == "daifugo":
                out["dfg"] = self._dfg_view(cur)
            if kind in FRAME_KINDS:
                out["frames"] = cur.get("_frames") or []
                out["frame_id"] = cur.get("_frid", 0)
        return {"list": games, "current": out, "options": opts, "forfeit": fv}

    def can_play(self, char, gid, ctx, now=None):
        """いまここで, そのゲームを遊べるか (相手から誘うときの候補. 一覧に出ない・場所が合わない・条件が合わないなら遊べない)."""
        try:
            g = self.get(gid)
        except KeyError:
            return False
        return not g.get("hidden") and not self.place_why(g, char["id"], now or time.time()) and cond.check(g.get("require", ""), ctx)

    def start(self, gid, cid=None, bout=None, learn=True):
        """gid のゲームを始める. bout: 罰ゲームと勝負の形 {pens, form, n, opt} (core/forfeit.py). 無ければ定義の既定.
        {omakase: true, form, n} なら罰は相手が決める (forfeit.pick).
        learn: あなたが選んで始めた = あなたの好み (A44 段 1). 相手からの「もう一回やらない？」に応じたときは覚えない."""
        app = self.app
        with app.lock:
            char = app.char(cid)
            cid = char["id"]
            app.tick(cid)
            st = app.state(cid)
            g = self.get(gid)
            kind = g.get("kind")
            why = app.blocked("game")
            if why and not st.get("game"):
                raise ValueError(why)
            if not app.bonds.together(cid):
                raise ValueError("%sはそばにいません（会っているときに遊べます）" % char.get("name", ""))
            dt = datetime.now()
            bout = dict(bout) if bout else None
            want = bout.pop("stages", None) if bout else None        # 脱ぐ段階 (始める画面で決めた並び)
            keep = bool(bout.pop("save_stages", False)) if bout else False
            topt = bout.pop("table", None) if bout else None      # 卓のゲーム: 東風戦 / 半荘・CPU の強さ
            if kind in TABLE_KINDS and st.get("game") and not st["game"].get("over"):
                raise ValueError("ゲームの途中です（先に終えてから）")
            if bout is not None and not bout:
                bout = None
            stages = self.norm_stages(want) if want else None
            b = app.forfeit.normalize(g, char, bout)
            pw = self.place_why(g, cid, dt.timestamp(), pens=b["pens"])
            if pw:
                raise ValueError("「%s」は%s" % (g.get("name"), pw))
            tw = self._table_check(g, cid, b, topt, dt.timestamp()) if kind in TABLE_KINDS else None
            ctx = app.context(char, st, dt)
            if not cond.check(g.get("require", ""), ctx):
                raise ValueError("今は「%s」で遊べません（%s）" % (g.get("name"), g.get("require")))
            preset = b == app.forfeit.preset(g)
            game = {"id": gid, "round": 0, "phase": "rps", "started": time.time(), "stage": 0,
                    "lives": int(g.get("lives", 3)), "lives_max": int(g.get("lives", 3)), "me": 0, "her": 0, "bout": b}
            tx = {}
            if tw:
                game["table"] = table_mod.new(cid, tw["seats"], tw["mode"], tw["place"], tw["cpu"])
                game["table"]["length"] = tw["length"]
                game["table"]["rules"] = tw["rules"]
                game["table"]["cname"] = char.get("name", "")
                self.app.settings[self._table_key(g)] = {"length": tw["length"], "rules": tw["rules"], "seats": tw["seats"]}      # 次の初期値
                store_mod.save_settings(self.app.settings)
                tx = self._table_extra(game, char)
            gctx = self._ctx(char, st, dt, game, **tx)
            # 定義の when (脱衣ゲームの好感度など) は, 既定の組み合わせで始めるときだけ. 選んだ組み合わせは forfeit.judge が決める
            if not cond.check(g.get("when", "") if preset else "", ctx):
                line = self._line(g, "refuse", gctx) if (g.get("lines") or {}).get("refuse") else \
                    {"text": "今はちょっと……", "pos": ""}
                entry, job = self._record(cid, char, st, g, line, {}, "", None, "")
                self._save(cid)
                return {"entry": entry, "job": job, "refused": True}
            if b.get("omakase"):    # 罰は相手が決める: 自分で選ぶので断らない (乗り気でなければ罰なし)
                sp = self.spot(cid, dt.timestamp()) or {}
                ok, say = True, app.forfeit.pick(char, st, g, b, bool(sp.get("indoor") and sp.get("private") and sp.get("tools")) and kind not in TABLE_KINDS,
                                                 dt.timestamp())
            else:
                ok, say = app.forfeit.judge(char, st, b, preset, dt.timestamp())
            if not ok:              # 罰の組み合わせが重すぎる: 断られる
                entry = app.note_entry(char, st, dt.timestamp(), "_forfeit", "罰ゲームつきの勝負", "🙅", say)
                self._save(cid)
                return {"entry": entry, "job": None, "refused": True}
            if "strip" in b["pens"]:
                stages = stages or self.stages0(g)
                if keep and want:
                    self.save_default_stages(stages)       # 「次からの既定にする」
                game["stages"] = json.loads(json.dumps(stages))
                game["lives"] = game["lives_max"] = len(stages) - 1     # あなたが脱ぐ枚数も相手とそろえる
                game["outfit"] = self.stage_outfit(g, char, st, 0, stages=stages)
            st["game"] = game
            if tw and tw["fee"]:            # 卓のある店の場代 (あなたの分. 相手は自分の分を払う)
                L = app.life
                ps = L.player_state()
                ps["money"] -= tw["fee"]
                L.ledger(dt.timestamp(), -tw["fee"], "fun", "%sの場代（%s）" % (app.places.label(tw["place"]), tw["length_label"]))
                L.save_player()
            if learn:
                prefs_mod.learn(st, "game:" + gid, 1.0)
            line = self._line(g, "start", gctx)
            if say and not preset:
                line = dict(line, text=say + "\n" + self._text(char, line), _pkey=None)
            entry, job = self._record(cid, char, st, g, line, {k: v for k, v in tx.items() if isinstance(v, str)}, "", "start", "")
            hint = self._init_kind(cid, char, st, g, game)
            self._save(cid)
            return {"entry": entry, "job": job, "hint": hint}

    def _init_kind(self, cid, char, st, g, game):
        """ゲームの中身を始める (1 勝負ごとに作り直すゲームは, 次の勝負でもここから)."""
        kind = g.get("kind")
        self._frames_begin(game)
        if kind in ("yakyuken", "acchimuite"):
            self._decide_next(g, game)
        hint = None
        if kind == "mahjong":
            game["phase"] = "mj"
            hint = self._mj_new_hand(cid, char, st, g, game, first=True)
        elif kind in BOARD_KINDS:
            hint = self._board_start(char, st, g, game)
        elif kind == "yacht":
            hint = self._yacht_start(char, st, g, game)
        elif kind == "numeron":
            game["phase"] = "numeron"
            game["nm"] = {"phase": "secret", "p": [], "a": [], "mine": None, "hers": None}
        elif kind == "speed":
            game["phase"] = "speed"
            game["sp"] = SC.new()
            game["sp"]["start_at"] = time.time() + float(g.get("countdown", 2.0))        # 「せーの」で同時に始める
            game["sp"]["ai_next"] = game["sp"]["start_at"] + SC.delay(SC.quickness(st["params"]))
        elif kind in CARD_KINDS:
            hint = self._cards_start(cid, char, st, g, game)
        elif kind == "daifugo":
            game["phase"] = "dfg"
            hint = self._dfg_start(cid, char, st, g, game)
        elif kind in TABLE_KINDS:
            game["phase"] = "mj4"
            hint = self._mj4_start(cid, char, st, g, game)
        else:
            hint = self._hint_text(char, st, g, game)
        return hint

    def move(self, cid=None, payload=None):
        payload = payload or {}
        app = self.app
        with app.lock:
            char = app.char(cid)
            cid = char["id"]
            app.tick(cid)
            st = app.state(cid)
            game = st.get("game")
            if not game:
                raise ValueError("ゲーム中ではありません")
            g = self.get(game["id"])
            kind = g.get("kind")
            dt = datetime.now()
            over = game.get("over")
            if not over and (not cond.check(g.get("require", ""), app.context(char, st, dt))
                             or self.place_why(g, cid, dt.timestamp())):     # 途中でほかの人が来た・外に出た
                line = self._line(g, "interrupted", self._ctx(char, st, dt, game))
                self._stat(cid, char, g, game, "interrupted")
                st["game"] = None
                entry, job = self._record(cid, char, st, g, line, {}, "", "quit", "")
                self._save(cid)
                return {"entry": entry, "job": job, "ended": "interrupted"}
            if payload.get("act") == "next_unit" or (game.get("between") and payload.get("act") == "next"):
                if not game.get("between"):
                    raise ValueError("まだ勝負の途中です")
                return self._next_unit(cid, char, st, g, game)
            if game.get("between"):
                raise ValueError("この勝負は終わっています（「次の勝負へ」で続けます）")
            if kind in FRAME_KINDS:
                self._frames_begin(game)
            if kind == "yakyuken":
                r = self._move_yakyuken(cid, char, st, g, game, payload.get("hand"))
                if st.get("game"):
                    r["hint"] = self._hint_text(char, st, g, st["game"])
            elif kind == "acchimuite":
                r = self._move_acchimuite(cid, char, st, g, game, payload.get("hand"), payload.get("dir"))
                if st.get("game"):
                    r["hint"] = self._hint_text(char, st, g, st["game"])
            elif kind == "mahjong":
                r = self._move_mahjong(cid, char, st, g, game, payload)
            elif kind in BOARD_KINDS:
                r = self._move_board(cid, char, st, g, game, payload)
            elif kind == "yacht":
                r = self._move_yacht(cid, char, st, g, game, payload)
            elif kind == "numeron":
                r = self._move_numeron(cid, char, st, g, game, payload)
            elif kind == "speed":
                r = self._move_speed(cid, char, st, g, game, payload)
                if r.pop("_quiet", False):        # 様子の問い合わせで何も起きていない: 書き込まない
                    return r
            elif kind in CARD_KINDS:
                r = self._move_cards(cid, char, st, g, game, payload)
            elif kind == "daifugo":
                r = self._move_dfg(cid, char, st, g, game, payload)
            elif kind in TABLE_KINDS:
                r = self._move_mj4(cid, char, st, g, game, payload)
            else:
                raise ValueError("未対応のゲームです: %s" % kind)
            if kind not in UNIT_ROUND_KINDS + TABLE_KINDS and r.get("ended") in ("win", "lose", "draw"):
                self._game_unit(cid, char, st, g, game, r)
            if r.get("ended") in ("win", "lose", "draw"):
                self._stat(cid, char, g, game, r["ended"])
            self._save(cid)
            return r

    # ---- 途中の盤面 (相手の手を一手ずつ見せる. FRAME_KINDS)
    @staticmethod
    def _frames_begin(game):
        game["_frames"] = []
        # 画面が「新しい並び」と分かる印 (開き直しても同じ並びは同じ印. 同じミリ秒の 2 回目の操作でも前より大きく)
        game["_frid"] = max(int(time.time() * 1000), int(game.get("_frid") or 0) + 1)

    def _kind_view(self, g, game):
        kind = g.get("kind")
        if kind in CARD_KINDS:
            return self._cards_view(g, game)
        if kind in BOARD_KINDS:
            return self._board_view(g, game)
        if kind == "daifugo":
            return self._dfg_view(game)
        return self._yacht_view(game)

    def _snap(self, g, game, cap, w=1.0, **over):
        """いまの盤面を途中の 1 枚として残す. cap: 画面に出す説明, w: 見せる長さ (間隔の何倍), over: 見せ方だけ変える欄."""
        fr = game.get("_frames")
        if fr is None or g.get("kind") not in FRAME_KINDS:
            return
        v = json.loads(json.dumps(self._kind_view(g, game)))
        v.update(json.loads(json.dumps(over)))
        v["over"] = None
        fr.append({"v": v, "cap": cap, "w": w})

    def _game_unit(self, cid, char, st, g, game, r):
        """1 ゲームで勝ち負けの決まるゲーム: 1 ゲーム = 1 勝負. 試合が続くなら, 決着の盤面を見せたまま「次の勝負へ」を待つ."""
        res = r["ended"]
        ended = self.app.forfeit.unit(cid, char, st, g, game, {"win": "p", "lose": "a"}.get(res), 1, whole=True)
        if ended:
            r["ended"] = ended
            if st.get("game") is game:
                game["over"] = ended
            return
        b = game["bout"]
        st["game"] = game
        if g.get("kind") == "acchimuite":           # 決着の盤面が無い: そのまま次の勝負
            self._acchi_reset(g, game)
            r["hint"] = self._hint_text(char, st, g, game)
        else:
            game["between"] = True
        r["ended"] = None
        r["unit"] = {"result": res, "me": b["me"], "her": b["her"], "units": b["units"]}
        r["phase"] = game.get("phase")

    def _acchi_reset(self, g, game):
        game.update(me=0, her=0, phase="rps", over=None)
        game.pop("her_dir", None)
        self._decide_next(g, game)

    def _next_unit(self, cid, char, st, g, game):
        """次の勝負を始める (盤面・カードを配り直す)."""
        for k in ("over", "between", "board", "line", "last", "yt", "nm", "sp", "cd", "moves", "_entry", "_job"):
            game.pop(k, None)
        game.update(round=0, phase="rps", me=0, her=0)
        hint = self._init_kind(cid, char, st, g, game)
        self._save(cid)
        return {"entry": game.pop("_entry", None), "job": game.pop("_job", None), "hint": hint, "ended": None}

    def quit(self, cid=None):
        app = self.app
        with app.lock:
            char = app.char(cid)
            cid = char["id"]
            st = app.state(cid)
            game = st.get("game")
            if not game:
                return {"entry": None, "job": None}
            st["game"] = None
            if game.get("over") and not game.get("between"):          # 決着後の「終わる」は記録を残さない (試合の途中でやめるのは残す)
                self._save(cid)
                return {"entry": None, "job": None, "ended": "closed"}
            g = self.get(game["id"])
            self._stat(cid, char, g, game, "quit")
            line = self._line(g, "quit", self._ctx(char, st, datetime.now(), game))
            entry, job = self._record(cid, char, st, g, line, {}, "", "quit", "")
            self._save(cid)
            return {"entry": entry, "job": job, "ended": "quit"}

    # ================================================================== じゃんけん系
    def _decide_next(self, g, game):
        """相手の次の手を先に決め, ときどき予告 (本当とは限らない) を用意する."""
        w = {h: 1.0 for h in HANDS}
        if game.get("last_her"):
            w[game["last_her"]] = 0.7          # 同じ手は続けにくい (人間っぽさ)
        nxt = random.choices(HANDS, [w[h] for h in HANDS])[0]
        game["next"] = nxt
        game["hint"] = None
        if random.random() < float(g.get("hint_rate", 0.3)):
            honest = random.random() < float(g.get("hint_honesty", 0.6))
            game["hint"] = nxt if honest else random.choice([h for h in HANDS if h != nxt])

    def _hint_text(self, char, st, g, game):
        if not game.get("hint"):
            return None
        return self._say(char, st, g, "hint", game, hint_hand=self._hand_name(g, game["hint"]))

    def _move_yakyuken(self, cid, char, st, g, game, hand):
        if hand not in HANDS:
            raise ValueError("グー・チョキ・パーから選んでください")
        her = game["next"]
        game["round"] += 1
        game["last_her"] = her
        res = judge(hand, her)
        act_pos = (g.get("hands") or {}).get(her, {}).get("pos", "")
        extra = {"her_hand": self._hand_name(g, her), "my_hand": self._hand_name(g, hand)}
        ended = self.app.forfeit.unit(cid, char, st, g, game, {1: "p", -1: "a"}.get(res), 1)
        if ended in ("win", "lose"):
            event = eff = ended
            act_pos = "" if ended == "win" else act_pos
        elif ended == "draw":
            event = eff = "draw"
        else:
            event = eff = {0: "draw", 1: "round_win", -1: "round_lose"}[res]
        extra["stage"] = (game.get("outfit") or {}).get("label", "")
        line = self._line(g, event, self._ctx(char, st, datetime.now(), game))
        entry, job = self._record(cid, char, st, g, line, extra, act_pos, eff, "（%d回戦）" % game["round"])
        entry["game"] = {"me": hand, "her": her, "result": res}
        if ended:
            st["game"] = None
        else:
            self._decide_next(g, game)
        return {"entry": entry, "job": job, "ended": ended, "result": res, "her": her}

    def _move_acchimuite(self, cid, char, st, g, game, hand, direction):
        dirs = g.get("dirs") or {}
        target = int(g.get("target", 3))
        ended, res, her, eff = None, None, None, None
        if game.get("phase", "rps") == "rps":
            if hand not in HANDS:
                raise ValueError("グー・チョキ・パーから選んでください")
            her = game["next"]
            game["last_her"] = her
            res = judge(hand, her)
            extra = {"her_hand": self._hand_name(g, her), "my_hand": self._hand_name(g, hand)}
            act_pos = (g.get("hands") or {}).get(her, {}).get("pos", "")
            if res == 0:
                event = "draw"
                self._decide_next(g, game)
            elif res > 0:
                event, game["phase"] = "rps_me", "me_point"
            else:
                event, game["phase"] = "rps_her", "her_point"
                game["her_dir"] = random.choice(DIRS)
        else:
            if direction not in DIRS:
                raise ValueError("上下左右から選んでください")
            game["round"] += 1
            extra = {"dir": self._dir_name(g, direction)}
            if game["phase"] == "me_point":
                look = random.choice(DIRS)
                hit = look == direction
                act_pos = "%s, %s" % (dirs.get(look, {}).get("look", ""), "surprised" if hit else "smile")
                event, eff = ("point_me", "point_me") if hit else ("dodge_me", None)
                if hit:
                    game["me"] += 1
            else:
                pd = game.pop("her_dir", random.choice(DIRS))
                hit = pd == direction
                act_pos = dirs.get(pd, {}).get("point", "")
                extra["her_dir"] = self._dir_name(g, pd)
                event, eff = ("point_her", "point_her") if hit else ("dodge_her", None)
                if hit:
                    game["her"] += 1
            game["phase"] = "rps"
            if game["me"] >= target:
                event = eff = ended = "win"
            elif game["her"] >= target:
                event = eff = ended = "lose"
            else:
                self._decide_next(g, game)
        line = self._line(g, event, self._ctx(char, st, datetime.now(), game))
        label = "（%d-%d）" % (game.get("me", 0), game.get("her", 0))
        entry, job = self._record(cid, char, st, g, line, extra, act_pos, eff, label)
        entry["game"] = {"me": hand, "her": her, "result": res, "dir": direction}
        if ended:
            st["game"] = None
        return {"entry": entry, "job": job, "ended": ended, "result": res, "her": her,
                "phase": (st.get("game") or {}).get("phase")}

    # ================================================================== 麻雀
    # 状態 game["mj"]: wall / dora / ura / hands{p,a} / drawn{p,a} / river{p,a} / riichi{p,a}
    #                  dealer / hand_no / phase (p_turn | p_ron | hand_end) / last / result
    def _mj_view(self, game):
        m = game.get("mj") or {}
        hand = list(m.get("hands", {}).get("p", []))
        drawn = m.get("drawn", {}).get("p")
        if drawn is not None and drawn in hand:
            hand.remove(drawn)
        hand.sort()
        res = m.get("result")
        out = {"phase": m.get("phase"), "hand": hand, "drawn": drawn, "hand_no": m.get("hand_no", 1),
               "dealer": m.get("dealer"), "dora": m.get("dora", []), "wall": len(m.get("wall", [])),
               "river": m.get("river", {}), "riichi": m.get("riichi", {}), "riichi_at": m.get("riichi_at") or {},
               "her_count": len(m.get("hands", {}).get("a", [])), "last": m.get("last"),
               "can_tsumo": bool(m.get("can_tsumo")), "riichi_tiles": m.get("riichi_tiles", []),
               "can_ron": m.get("phase") == "p_ron", "result": res, "over": game.get("over")}
        if res:
            out["her_hand"] = sorted(m.get("hands", {}).get("a", []))
        return out

    def _mj_visible(self, m, who):
        vis = MJ.to_counts(m["hands"][who])
        for t in m["river"]["p"] + m["river"]["a"] + m["dora"]:
            vis[t] += 1
        return vis

    def _mj_furiten(self, m, who):
        hand13 = list(m["hands"][who])
        return bool(set(MJ.waits(hand13)) & set(m["river"][who]))

    def _mj_eval(self, m, who, win, tsumo):
        seat = 27 if m["dealer"] == who else 28   # 親 = 東, 子 = 南
        tiles = list(m["hands"][who]) + ([] if tsumo else [win])
        if not MJ.is_agari(MJ.to_counts(tiles)):
            return None
        return MJ.evaluate(sorted(tiles), win, tsumo, m["riichi"][who], seat, 27, m["dora"], m["ura"])

    def _mj_new_hand(self, cid, char, st, g, game, first=False):
        m = game.get("mj") or {"hand_no": 0, "dealer": "a"}
        wall = [t for t in range(34) for _ in range(4)]
        random.shuffle(wall)
        dead, live = wall[:14], wall[14:]
        live = live[:26 + int(g.get("live_wall", 70))]
        m.update({"hand_no": m.get("hand_no", 0) + 1, "dealer": "p" if m.get("dealer") == "a" else "a",
                  "wall": live[26:], "dora": [dead[4]], "ura": [dead[5]],
                  "hands": {"p": sorted(live[:13]), "a": sorted(live[13:26])},
                  "drawn": {"p": None, "a": None}, "river": {"p": [], "a": []},
                  "riichi": {"p": False, "a": False}, "riichi_at": {}, "phase": "p_turn", "last": None, "result": None,
                  "can_tsumo": False, "riichi_tiles": []})
        game["mj"] = m
        if m["dealer"] == "a":
            return self._mj_draw_and_ai(cid, char, st, g, game)
        return self._mj_player_draw(cid, char, st, g, game)

    def _mj_ryuukyoku(self, cid, char, st, g, game):
        m = game["mj"]
        m["phase"] = "hand_end"
        m["result"] = {"winner": None, "how": "流局", "yaku": [], "han": 0}
        line = self._line(g, "ryuukyoku", self._ctx(char, st, datetime.now(), game))
        entry, job = self._record(cid, char, st, g, line, {}, "", "ryuukyoku", "（第%d局 流局）" % m["hand_no"])
        game["_entry"], game["_job"] = entry, job
        return None

    def _mj_end(self, cid, char, st, g, game, who, how, res, win):
        m = game["mj"]
        m["phase"] = "hand_end"
        steps = MJ.stage_steps(res, g.get("han_steps") or [[1, 1], [5, 2], [8, 3]])
        yaku_text = "・".join("%s" % n for n, _ in res["yaku"])
        m["result"] = {"winner": who, "how": how, "yaku": res["yaku"], "han": res["han"],
                       "yakuman": res["yakuman"], "win_tile": win, "steps": steps}
        extra = {"yaku": yaku_text, "han": "役満" if res["yakuman"] else "%d翻" % res["han"],
                 "stage": ""}
        ended = self.app.forfeit.unit(cid, char, st, g, game, who, 99 if res["yakuman"] else steps)
        event = eff = ended if ended in ("win", "lose") else ("hand_win" if who == "p" else "hand_lose")
        extra["stage"] = (game.get("outfit") or {}).get("label", "")
        if ended:
            game["over"] = ended
        ctx = self._ctx(char, st, datetime.now(), game, han=res["han"], yakuman=res["yakuman"],
                        tsumo=(how == "ツモ"))
        line = self._line(g, event, ctx)
        label = "（第%d局 %sの%s）" % (m["hand_no"], "あなた" if who == "p" else char.get("name", ""), how)
        entry, job = self._record(cid, char, st, g, line, extra, "", eff, label)
        game["_entry"], game["_job"] = entry, job
        return None

    def _mj_player_draw(self, cid, char, st, g, game):
        m = game["mj"]
        if not m["wall"]:
            return self._mj_ryuukyoku(cid, char, st, g, game)
        t = m["wall"].pop(0)
        m["hands"]["p"].append(t)
        m["drawn"]["p"] = t
        res = self._mj_eval(m, "p", t, True) if MJ.is_agari(MJ.to_counts(m["hands"]["p"])) else None
        m["can_tsumo"] = bool(res)
        m["riichi_tiles"] = [] if m["riichi"]["p"] else MJ.riichi_discards(m["hands"]["p"])
        m["phase"] = "p_turn"
        if m["riichi"]["p"] and not res:     # リーチ後は和了れない牌を自動でツモ切り
            return self._mj_player_discard(cid, char, st, g, game, t, auto=True)
        return None

    def _mj_player_discard(self, cid, char, st, g, game, t, riichi=False, auto=False):
        m = game["mj"]
        if t not in m["hands"]["p"]:
            raise ValueError("その牌は手牌にありません")
        if m["riichi"]["p"] and t != m["drawn"]["p"]:
            raise ValueError("リーチ後はツモ切りしかできません")
        hint = None
        if riichi:
            if t not in m["riichi_tiles"]:
                raise ValueError("その牌を切ってもテンパイになりません")
            m["riichi"]["p"] = True
            m.setdefault("riichi_at", {})["p"] = len(m["river"]["p"])     # 宣言牌 (このあと捨て牌に足す. 画面で横に)
            line = self._line(g, "my_riichi", self._ctx(char, st, datetime.now(), game))
            entry, job = self._record(cid, char, st, g, line, {}, "", "my_riichi", "（リーチ）")
            game["_entry"], game["_job"] = entry, job
        m["hands"]["p"].remove(t)
        m["hands"]["p"].sort()
        m["drawn"]["p"] = None
        m["river"]["p"].append(t)
        m["last"] = {"who": "p", "t": t}
        m["can_tsumo"], m["riichi_tiles"] = False, []
        # キャラのロン
        res = self._mj_eval(m, "a", t, False)
        if res and not self._mj_furiten(m, "a"):
            m["hands"]["a"].append(t)
            return self._mj_end(cid, char, st, g, game, "a", "ロン", res, t)
        return self._mj_draw_and_ai(cid, char, st, g, game) or hint

    def _mj_draw_and_ai(self, cid, char, st, g, game):
        m = game["mj"]
        if not m["wall"]:
            return self._mj_ryuukyoku(cid, char, st, g, game)
        t = m["wall"].pop(0)
        m["hands"]["a"].append(t)
        m["drawn"]["a"] = t
        res = self._mj_eval(m, "a", t, True) if MJ.is_agari(MJ.to_counts(m["hands"]["a"])) else None
        if res:
            return self._mj_end(cid, char, st, g, game, "a", "ツモ", res, t)
        skill, err = self._skill(g, st)
        if m["riichi"]["a"]:
            d = t
        else:
            d = MJ.choose_discard(m["hands"]["a"], self._mj_visible(m, "a"), m["riichi"]["p"],
                                  m["river"]["p"], err)
        hint = None
        m["hands"]["a"].remove(d)
        if not m["riichi"]["a"]:
            tenpai = MJ.shanten(MJ.to_counts(m["hands"]["a"])) == 0
            if tenpai and random.random() < float(g.get("riichi_rate", 0.75)) + (0.15 if st["params"].get("mood", 50) >= 70 else 0):
                m["riichi"]["a"] = True
                m.setdefault("riichi_at", {})["a"] = len(m["river"]["a"])
                line = self._line(g, "her_riichi", self._ctx(char, st, datetime.now(), game))
                entry, job = self._record(cid, char, st, g, line, {}, "", "her_riichi", "（リーチ）")
                game["_entry"], game["_job"] = entry, job
            elif random.random() < float(g.get("hint_rate", 0.15)):
                honest = random.random() < float(g.get("hint_honesty", 0.6))
                hint = self._say(char, st, g, "hint", game, tenpai=(tenpai if honest else not tenpai))
        m["hands"]["a"].sort()
        m["drawn"]["a"] = None
        m["river"]["a"].append(d)
        m["last"] = {"who": "a", "t": d}
        # あなたのロン判定
        res = self._mj_eval(m, "p", d, False)
        if res and not self._mj_furiten(m, "p"):
            m["phase"] = "p_ron"
            m["ron_res"] = res
            return hint
        return self._mj_player_draw(cid, char, st, g, game) or hint

    def _move_mahjong(self, cid, char, st, g, game, payload):
        m = game["mj"]
        act = payload.get("act")
        game.pop("_entry", None)
        game.pop("_job", None)
        hint = None
        if act == "next":
            if m["phase"] != "hand_end":
                raise ValueError("まだ局の途中です")
            if game.get("over"):
                st["game"] = None
                return {"entry": None, "job": None, "ended": "closed"}
            hint = self._mj_new_hand(cid, char, st, g, game)
        elif act == "tsumo":
            if m["phase"] != "p_turn" or not m.get("can_tsumo"):
                raise ValueError("ツモ和了できません")
            t = m["drawn"]["p"]
            self._mj_end(cid, char, st, g, game, "p", "ツモ", self._mj_eval(m, "p", t, True), t)
        elif act == "ron":
            if m["phase"] != "p_ron":
                raise ValueError("ロンできません")
            t = m["last"]["t"]
            res = m.pop("ron_res")
            m["hands"]["p"].append(t)
            self._mj_end(cid, char, st, g, game, "p", "ロン", res, t)
        elif act == "skip":
            if m["phase"] != "p_ron":
                raise ValueError("見送る牌がありません")
            m.pop("ron_res", None)
            hint = self._mj_player_draw(cid, char, st, g, game)
        elif act in ("discard", "riichi"):
            if m["phase"] != "p_turn":
                raise ValueError("今は打牌できません")
            t = int(payload.get("tile"))
            hint = self._mj_player_discard(cid, char, st, g, game, t, riichi=(act == "riichi"))
        else:
            raise ValueError("不明な操作です: %s" % act)
        ended = game.get("over") if (st.get("game") is game and m.get("phase") == "hand_end") else None
        return {"entry": game.pop("_entry", None), "job": game.pop("_job", None), "hint": hint,
                "ended": ended}

    # ================================================================== 卓のゲーム (3 人以上. S22 / S23)
    # 卓 (席の並び・空いた席の埋め方) は core/table.py, 4 人麻雀の進行は core/mj4.py.
    # 遊べる所: 卓のある店 (places.TABLES. 実物で, 空いた席は常連) と家 (ゲーム機で, 空いた席は CPU. あなたの家はゲーム機を持っていれば,
    # 相手の家は相手の好みに games があれば). 罰は人前でできるもの (public) だけ, 勝負の形は一発 (1 試合) だけ:
    # 試合が終わったら, あなたと相手のどちらが上の順位かで forfeit.unit を 1 回呼ぶ (罰はあなたと相手のあいだだけ. 常連・CPU は払わない).
    def table_where(self, g, cid, now=None, sp=None):
        """卓のゲームを, いまの場所でどう遊ぶか → (mode, place, 遊べない理由). そばにいなければ (None, None, None)."""
        now = now or time.time()
        sp = sp or self.spot(cid, now)
        if sp is None:
            return None, None, None
        if sp["spot"] == "home":
            if self.app.items.home_count("console") > 0:
                return "video", None, None
            return None, None, "ゲーム機が無いので遊べません（家電量販店・モールで買えます。空いた席は CPU）"
        if sp["spot"] == "her_home":
            char = self.app.char(cid)
            if "games" in (self.app.items.likes(char)[0] or []):
                return "video", None, None
            return None, None, "%sの家にはゲーム機が無いので遊べません" % char.get("name", "")
        if sp["spot"] == "shop":
            pl = self.app.geo.where(now)
            t = table_mod.place_table(pl)
            if t and needs_of(g) in t["needs"]:
                return "real", pl, None
        if needs_of(g) == "tiles":
            return None, None, "卓が無いので、ここでは遊べません（雀荘か、ゲーム機のある家で）"
        return None, None, "ここでは遊べません（ゲーム機のある家で。空いた席は CPU）"

    @staticmethod
    def _table_key(g):
        """前回始めたときの卓の欄を覚える settings のキー (種類ごと)."""
        return "mj4_table" if g.get("kind") == "mahjong4" else "%s_table" % g.get("kind")

    @staticmethod
    def _table_spec(g):
        """種類ごとの卓の欄: 長さの見出しと選べる値・決まり・席の数."""
        if g.get("kind") == "daifugo":
            return {"length_label": "局数", "lengths": [(str(k), v) for k, v in DF.ROUNDS.items()],
                    "length0": str(DF.norm_rounds(g.get("rounds", 3))), "rule_choices": DF.RULE_CHOICES, "norm": DF.norm_rules,
                    "seats": [3, 4], "seats0": 4 if int(g.get("seats") or 4) == 4 else 3}
        return {"length_label": "長さ", "lengths": [(k, v[0]) for k, v in MJ4.LENGTH.items()], "length0": g.get("length", "tonpu"),
                "rule_choices": MJ4.RULE_CHOICES, "norm": MJ4.norm_rules, "seats": [4], "seats0": 4}

    def _table_opts(self, g, cid, now, sp=None):
        """始める画面の卓の欄 (卓のゲームだけ): 遊び方・長さ (東風戦 / 半荘・局数)・人数・CPU の強さ・決まり・場代."""
        if g.get("kind") not in TABLE_KINDS:
            return None
        mode, pl, why = self.table_where(g, cid, now, sp)
        t = table_mod.place_table(pl) if mode == "real" else None
        sp = self._table_spec(g)
        return {"seats": sp["seats0"], "seat_choices": sp["seats"] if len(sp["seats"]) > 1 else [], "mode": mode,
                "mode_label": table_mod.MODE_LABEL.get(mode, ""),
                "place": self.app.places.label(pl) if pl else "", "fee": (t or {}).get("fee") or {},
                "length_label": sp["length_label"], "lengths": [{"id": k, "label": v} for k, v in sp["lengths"]],
                "cpu": [{"id": k, "label": v["label"]} for k, v in table_mod.CPU.items()] if mode == "video" else [],
                "rules": [{"id": k, "label": lb, "choices": [{"id": v, "label": vl} for v, vl in ch]} for k, lb, ch in sp["rule_choices"]],
                "last": self._table_last(g)}

    def _table_last(self, g):
        """始める画面の初期値: 前回始めたときの長さ・決まり・人数 (settings の種類ごとのキー)."""
        sp = self._table_spec(g)
        last = self.app.settings.get(self._table_key(g)) or {}
        ids = [k for k, _ in sp["lengths"]]
        length = str(last.get("length")) if str(last.get("length")) in ids else sp["length0"]
        seats = last.get("seats") if last.get("seats") in sp["seats"] else sp["seats0"]
        return {"length": length, "rules": sp["norm"](last.get("rules")), "seats": seats}

    def _mj4_last(self):
        """4 人麻雀の始める画面の初期値 (前回の長さと決まり)."""
        return self._table_last({"kind": "mahjong4"})

    def _table_check(self, g, cid, b, topt, now):
        """始める前の確かめ: 罰 (人前でできるものだけ)・勝負の形 (一発だけ)・長さ・人数・CPU の強さ・場代."""
        sp = self._table_spec(g)
        labels = dict(sp["lengths"])
        if any(FF.PEN[p]["privacy"] != "public" for p in b["pens"]):
            raise ValueError("「%s」は人前で遊ぶので、人前でできない罰（🔒）は選べません" % g.get("name"))
        if b["form"] != "one":
            raise ValueError("「%s」は 1 試合（%s）で決まる一発勝負だけです" % (g.get("name"), "・".join(labels.values())))
        topt = topt or {}
        length = str(topt.get("length") or sp["length0"])
        if length not in labels:
            raise ValueError("%sを選んでください（%s）" % (sp["length_label"], "・".join(labels.values())))
        try:
            seats = int(topt.get("seats") or sp["seats0"])
        except (TypeError, ValueError):
            seats = 0
        if seats not in sp["seats"]:
            raise ValueError("人数は %s 人です" % "・".join(str(x) for x in sp["seats"]))
        cpu = topt.get("cpu") or "normal"
        if cpu not in table_mod.CPU:
            raise ValueError("CPU の強さが違います")
        mode, pl, why = self.table_where(g, cid, now)
        if why or not mode:
            raise ValueError("「%s」は%s" % (g.get("name"), why or "ここでは遊べません"))
        fee = int(((table_mod.place_table(pl) or {}).get("fee") or {}).get(length, 0)) if mode == "real" else 0
        if fee and self.app.life.player_state()["money"] < fee:
            raise ValueError("場代（%s円）が足りません" % format(fee, ","))
        return {"mode": mode, "place": pl, "length": length, "length_label": labels[length], "seats": seats, "cpu": cpu, "fee": fee,
                "rules": sp["norm"](topt.get("rules"))}

    def _table_extra(self, game, char):
        """セリフの差し込み: {npcs} 空いた席の人 (「常連の三浦さんと常連の小野さん」/「CPU」). 条件 cpu (ゲーム機で遊ぶ)."""
        tbl = game["table"]
        names = [s["name"] for s in tbl["seats"] if s["who"] == "npc"]
        video = tbl["mode"] == "video"
        return {"npcs": "CPU" if video else "と".join(names), "cpu": video}

    def _mj4_ai(self, g, char, st, game):
        tbl = game["table"]

        def ai(seat):
            s = tbl["seats"][seat]
            if s["who"] == "char":          # 相手キャラ: 強さ・誤りは 2 人のときと同じ. 慎重な性格ほど降りる
                _skill, err = self._skill(g, st)
                caution = float(self.app.traits(char).get("caution", 0))
                rr = float(g.get("riichi_rate", 0.75)) + (0.15 if st["params"].get("mood", 50) >= 70 else 0)
                return {"err": err, "attack": min(1.0, max(0.0, 0.5 - caution / 20.0)), "riichi": min(0.95, rr),
                        "call": min(0.9, max(0.2, 0.55 - caution / 25.0))}
            return {"err": float(s.get("err", 0.08)), "attack": float(s.get("attack", 0.5)), "riichi": float(s.get("riichi", 0.7)),
                    "call": float(s.get("call", 0.5))}
        return ai

    def _mj4_start(self, cid, char, st, g, game):
        tbl = game["table"]
        m = MJ4.new_match(len(tbl["seats"]), tbl.get("length", "tonpu"), rules=tbl.get("rules"))
        MJ4.start_hand(m, int(g.get("live_wall", 70)))
        game["mj4"] = m
        MJ4.begin_steps(m)
        self._mj4_run(cid, char, st, g, game)
        return None

    def _mj4_run(self, cid, char, st, g, game):
        MJ4.run(game["mj4"], self._mj4_ai(g, char, st, game))
        self._mj4_events(cid, char, st, g, game)

    def _mj4_event_of(self, res, me, her):
        """和了の場面 (セリフ・効き目のキー). 誰が和了り, 誰が振り込んだか."""
        w, f = res["winner"], res["from"]
        if w == me:
            return "me_ron_her" if f == her else "me_win"
        if w == her:
            return "her_ron_me" if f == me else "her_win"
        return "npc_ron_her" if f == her else "npc_ron_me" if f == me else "npc_win"

    def _mj4_events(self, cid, char, st, g, game):
        """進行で起きたこと (リーチ・和了・流局) を記録にする. 試合が終われば決着も."""
        m, tbl = game["mj4"], game["table"]
        evs, m["events"] = m.get("events") or [], []
        me, her = 0, table_mod.seat_of(tbl, "char")
        name = char.get("name", "")
        tx = self._table_extra(game, char)
        for e in evs:
            dt = datetime.now()
            if e["type"] == "riichi" and e["seat"] in (me, her):
                ev = "her_riichi" if e["seat"] == her else "my_riichi"
                line = self._line(g, ev, self._ctx(char, st, dt, game, **tx))
                game["_entry"], game["_job"] = self._record(cid, char, st, g, line, {}, "", ev, "（リーチ）")
            elif e["type"] == "ryuukyoku":
                line = self._line(g, "ryuukyoku", self._ctx(char, st, dt, game, **tx))
                game["_entry"], game["_job"] = self._record(cid, char, st, g, line, {}, "", "ryuukyoku",
                                                            "（%s %s）" % (m["result"]["label"], m["result"].get("reason") or "流局"))
            elif e["type"] == "win":
                wins = m["result"].get("wins") or [m["result"]]
                res = next((w for w in wins if w["winner"] in (me, her) or w.get("from") in (me, her)), wins[0])
                res = dict(res, moved=m["result"]["moved"], label=m["result"]["label"])
                ev = self._mj4_event_of(res, me, her)
                npc = res["winner"] if tbl["seats"][res["winner"]]["who"] == "npc" else \
                    res["from"] if res["from"] is not None and tbl["seats"][res["from"]]["who"] == "npc" else None
                extra = {"yaku": "・".join(n for n, _ in res["yaku"]),
                         "han": res["limit"] or "%d翻" % res["han"], "pts": format(res["moved"][res["winner"]], ","),
                         "npc": table_mod.name_of(tbl, npc, name) if npc is not None else ""}
                ctx = self._ctx(char, st, dt, game, han=res["han"], yakuman=res["yakuman"], tsumo=res["from"] is None,
                                **dict(tx, npc=extra["npc"]))
                line = self._line(g, ev, ctx)
                label = "（%s %sの%s）" % (res["label"], table_mod.name_of(tbl, res["winner"], name), res["how"])
                game["_entry"], game["_job"] = self._record(cid, char, st, g, line, extra, "", ev, label)
        if m["phase"] == "hand_end" and m.get("over") and not game.get("over"):
            self._mj4_finish(cid, char, st, g, game)

    def _mj4_finish(self, cid, char, st, g, game):
        """試合の終わり: 残った供託はトップに. あなたと相手のどちらが上の順位かで勝負の決着 (罰はここで)."""
        m, tbl = game["mj4"], game["table"]
        rk = MJ4.ranks(m)
        top = rk.index(1)
        m["points"][top] += MJ4.RIICHI_COST * m["sticks"]
        m["sticks"] = 0
        me, her = 0, table_mod.seat_of(tbl, "char")
        name = char.get("name", "")
        m["final"] = {"ranks": rk, "points": list(m["points"]), "scores": MJ4.final_scores(m)}
        winner = "p" if rk[me] < rk[her] else "a"
        ended = self.app.forfeit.unit(cid, char, st, g, game, winner, 1, whole=True) or ("win" if winner == "p" else "lose")
        game["over"] = ended
        ev = "end_win" if ended == "win" else "end_lose"
        tx = self._table_extra(game, char)
        extra = {"my_rank": rk[me], "her_rank": rk[her], "top": table_mod.name_of(tbl, top, name),
                 "my_points": format(m["points"][me], ","), "her_points": format(m["points"][her], ",")}
        ctx = self._ctx(char, st, datetime.now(), game, my_rank=rk[me], her_rank=rk[her], **tx)
        line = self._line(g, ev, ctx)
        game["_entry"], game["_job"] = self._record(cid, char, st, g, line, extra, "", ev,
                                                    "（%s 終わり・あなた %d 位・%s %d 位）" % (MJ4.LENGTH[m["length"]][0], rk[me], name, rk[her]))

    def _move_mj4(self, cid, char, st, g, game, payload):
        m = game["mj4"]
        MJ4.migrate(m, int(g.get("live_wall", 70)))            # 以前の版で始めた途中の試合
        act = payload.get("act")
        game.pop("_entry", None)
        game.pop("_job", None)
        MJ4.begin_steps(m)
        if act == "next" and m["phase"] == "hand_end" and game.get("over"):
            st["game"] = None
            return {"entry": None, "job": None, "ended": "closed"}
        mj4_player_act(m, payload, int(g.get("live_wall", 70)))
        self._mj4_run(cid, char, st, g, game)
        ended = game.get("over") if (st.get("game") is game and m["phase"] == "hand_end" and m.get("over")) else None
        return {"entry": game.pop("_entry", None), "job": game.pop("_job", None), "hint": None, "ended": ended}

    def _mj4_view(self, game, char):
        m, tbl = game.get("mj4") or {}, game.get("table") or {}
        if not m.get("hands"):
            return None
        MJ4.migrate(m)                                       # 以前の版で始めた途中の試合 (同じ種で配り直すので, 何度見ても同じ)
        n = m["n"]
        hand = list(m["hands"][0])
        drawn = m["drawn"][0]
        if drawn is not None and drawn in hand:
            hand.remove(drawn)
        hand.sort(key=MJ.sort_key)
        seats = table_mod.view(tbl, char.get("name", ""))

        def melds_of(i):
            out = []
            for md in (m.get("melds") or [[]] * n)[i]:
                rel = (md["from"] - i) % n if md.get("from") is not None else 0      # 1 下家・2 対面・3 上家 (鳴いた牌を横に置く所)
                out.append({"type": md["type"], "tiles": md["tiles"], "called": md.get("called"), "added": md.get("added"), "rel": rel})
            return out
        for i, s in enumerate(seats):
            s.update(points=m["points"][i], wind=MJ4.WIND_JA[(i - m["dealer"]) % n], dealer=i == m["dealer"],
                     riichi=m["riichi"][i], river=m["river"][i], count=len(m["hands"][i]),
                     riichi_at=(m.get("riichi_at") or [None] * n)[i], melds=melds_of(i), taken=(m.get("taken") or [[]] * n)[i],
                     tsumogiri=(m.get("tsumogiri") or [[]] * n)[i])
        res = m.get("result")
        opts = m.get("call_opts") if m["phase"] == "p_call" else None
        out = {"phase": m["phase"], "hand": hand, "drawn": drawn, "round": MJ4.round_label(m),
               "length": MJ4.LENGTH[m["length"]][0], "rules": MJ4.rule_label(m.get("rules")), "honba": m["honba"],
               "sticks": m["sticks"], "dora": m["dora"],
               "wall": len(m["wall"]), "seats": seats, "last": m.get("last"), "can_tsumo": bool(m.get("can_tsumo")),
               "riichi_tiles": m.get("riichi_tiles") or [], "call_opts": opts, "ankan": m.get("ankan") or [],
               "kakan": m.get("kakan") or [], "kyuushu": bool(m.get("kyuushu")), "forbid": m.get("forbid") or [],
               "over": game.get("over"), "mode": tbl.get("mode"), "furiten": bool(m.get("skip") or m.get("skip_perm")),
               "steps": m.get("steps") or [], "step_id": m.get("step_id", 0)}
        if res:
            r = dict(res)
            wins = []
            for w in r.get("wins") or []:
                w = dict(w)
                w["winner_name"] = seats[w["winner"]]["name"]
                w["from_name"] = seats[w["from"]]["name"] if w.get("from") is not None else ""
                w["pao_name"] = seats[w["pao"]]["name"] if w.get("pao") is not None else ""
                w["melds"] = [{"type": md["type"], "tiles": md["tiles"], "called": md.get("called"), "added": md.get("added"),
                               "rel": (md["from"] - w["winner"]) % n if md.get("from") is not None else 0} for md in w.get("melds") or []]
                wins.append(w)
            r["wins"] = wins
            if r.get("how") == "流局":                     # 荒牌流局: 聴牌した相手は手を開く (ノーテンは伏せたまま)
                tp = r.get("tenpai") or [False] * n
                r["open"] = [{"seat": i, "name": seats[i]["name"], "hand": sorted(m["hands"][i], key=MJ.sort_key), "melds": melds_of(i)}
                             for i in range(1, n) if tp[i]]
            if r.get("winner") is not None:
                r["winner_name"] = seats[r["winner"]]["name"]
                r["from_name"] = seats[r["from"]]["name"] if r.get("from") is not None else ""
            out["result"] = r
        if m.get("final"):
            out["final"] = m["final"]
        return out

    # ================================================================== 大富豪 (3〜4 人の卓. S25. 進行は core/daifugo.py)
    # 卓・罰・決着は 4 人麻雀と同じ: 試合 (何局か) が終わったら, あなたと相手のどちらが上の順位かで forfeit.unit を 1 回.
    # 相手の手は一手ずつ見せる (FRAME_KINDS. _snap). 記録に残すのは革命・局の終わり (相手 / あなたの身分)・試合の終わりだけ.
    def _dfg_ai(self, g, char, st, game):
        tbl = game["table"]

        def ai(seat):
            s = tbl["seats"][seat]
            if s["who"] == "char":          # 相手キャラ: 強さ・誤りは 2 人のときと同じ. 慎重な性格ほど強い札を取っておく
                skill, err = self._skill(g, st)
                caution = float(self.app.traits(char).get("caution", 0))
                return {"skill": skill, "err": err, "attack": min(1.0, max(0.0, 0.5 - caution / 20.0))}
            return {"skill": float(s.get("skill", 0.6)), "err": float(s.get("err", 0.08)), "attack": float(s.get("attack", 0.5))}
        return ai

    def _dfg_name(self, game, i):
        tbl = game["table"]
        return table_mod.name_of(tbl, i, tbl.get("cname", ""))

    def _dfg_start(self, cid, char, st, g, game):
        tbl = game["table"]
        m = DF.new_match(len(tbl["seats"]), tbl.get("length", 3), rules=tbl.get("rules"))
        game["dfg"] = m
        DF.start_deal(m)
        self._dfg_run(cid, char, st, g, game)
        return None

    def _dfg_run(self, cid, char, st, g, game):
        m = game["dfg"]
        DF.run(m, self._dfg_ai(g, char, st, game),
               on_step=lambda seat, text: self._snap(g, game, "%s：%s" % (self._dfg_name(game, seat), text)))
        self._dfg_events(cid, char, st, g, game)

    def _dfg_events(self, cid, char, st, g, game):
        """進行で起きたこと (革命・局の終わり) を記録にする. 試合が終われば決着も."""
        m, tbl = game["dfg"], game["table"]
        evs, m["events"] = m.get("events") or [], []
        me, her = 0, table_mod.seat_of(tbl, "char")
        tx = self._table_extra(game, char)
        for e in evs:
            dt = datetime.now()
            if e["type"] == "rev" and e["seat"] in (me, her):
                ev = "her_rev" if e["seat"] == her else "my_rev"
                line = self._line(g, ev, self._ctx(char, st, dt, game, **tx))
                game["_entry"], game["_job"] = self._record(cid, char, st, g, line, {}, "", ev,
                                                            "（%s）" % ("革命" if e["on"] else "革命返し"))
            elif e["type"] == "deal_end":
                pl, n = e["places"], m["n"]
                ev = "her_foul" if her in e["fouls"] else "her_miyako" if e.get("miyako") == her else \
                    "her_top" if pl[her] == 0 else "me_top" if pl[me] == 0 else \
                    "her_last" if pl[her] == n - 1 else "me_last" if pl[me] == n - 1 else None
                if not ev:
                    continue
                extra = {"title": DF.title_of(n, pl[her]), "my_title": DF.title_of(n, pl[me]),
                         "top": self._dfg_name(game, pl.index(0))}
                ctx = self._ctx(char, st, dt, game, deal=m["deal"], **dict(tx, **extra))
                line = self._line(g, ev, ctx)
                game["_entry"], game["_job"] = self._record(cid, char, st, g, line, extra, "", ev,
                                                            "（第%d局 あなた %s・%s %s）" % (m["deal"], extra["my_title"],
                                                                                         char.get("name", ""), extra["title"]))
        if m["phase"] == "deal_end" and m.get("over") and not game.get("over"):
            self._dfg_finish(cid, char, st, g, game)

    def _dfg_finish(self, cid, char, st, g, game):
        """試合の終わり: 点の合計の順位で, あなたと相手のどちらが上か (罰はここで)."""
        m, tbl = game["dfg"], game["table"]
        rk = DF.ranks(m)
        me, her = 0, table_mod.seat_of(tbl, "char")
        name = char.get("name", "")
        m["final"] = {"ranks": rk, "points": list(m["points"])}
        winner = "p" if rk[me] < rk[her] else "a"
        ended = self.app.forfeit.unit(cid, char, st, g, game, winner, 1, whole=True) or ("win" if winner == "p" else "lose")
        game["over"] = ended
        ev = "end_win" if ended == "win" else "end_lose"
        tx = self._table_extra(game, char)
        extra = {"my_rank": rk[me], "her_rank": rk[her], "top": self._dfg_name(game, rk.index(1))}
        ctx = self._ctx(char, st, datetime.now(), game, my_rank=rk[me], her_rank=rk[her], **tx)
        line = self._line(g, ev, ctx)
        game["_entry"], game["_job"] = self._record(cid, char, st, g, line, extra, "", ev,
                                                    "（%s 終わり・あなた %d 位・%s %d 位）" % (DF.ROUNDS[m["rounds"]], rk[me], name, rk[her]))

    def _move_dfg(self, cid, char, st, g, game, payload):
        m = game["dfg"]
        act = payload.get("act")
        game.pop("_entry", None)
        game.pop("_job", None)
        if act == "next":
            if m["phase"] != "deal_end":
                raise ValueError("まだ局の途中です")
            if game.get("over"):
                st["game"] = None
                return {"entry": None, "job": None, "ended": "closed"}
            DF.start_deal(m)
        elif act == "give":
            DF.player_give(m, payload.get("cards") or [])
            self._snap(g, game, "あなた：%s を渡した" % DF.cards_label(payload.get("cards") or []), w=0.6)
        elif act == "play":
            cs = payload.get("cards") or []
            if not isinstance(cs, list) or not cs:
                raise ValueError("出す札を選んでください")
            DF.play(m, 0, [str(c) for c in cs])
            self._snap(g, game, "あなた：%s" % (m.get("log") or [{}])[-1].get("text", ""))
        elif act == "pass":
            DF.pass_turn(m, 0)
            self._snap(g, game, "あなた：パス", w=0.6)
        else:
            raise ValueError("不明な操作です: %s" % act)
        self._dfg_run(cid, char, st, g, game)
        ended = game.get("over") if (st.get("game") is game and m["phase"] == "deal_end" and m.get("over")) else None
        return {"entry": game.pop("_entry", None), "job": game.pop("_job", None), "hint": None, "ended": ended}

    def _dfg_view(self, game):
        m, tbl = game.get("dfg") or {}, game.get("table") or {}
        if not m.get("hands"):
            return None
        n = m["n"]
        seats = table_mod.view(tbl, tbl.get("cname", ""))
        prev = m.get("prev")
        for i, s in enumerate(seats):
            place = m["out"].index(i) if i in m["out"] else (n - 1 - m["tail"].index(i)) if i in m["tail"] else None
            s.update(count=len(m["hands"][i]), points=m["points"][i], turn=m.get("turn") == i and m["phase"] == "play",
                     title=DF.title_of(n, prev[i]) if prev else "", place=place, foul=i in (m.get("fouls") or []),
                     miyako=m.get("miyako") == i)
        f = m.get("field")
        ex = m.get("exchange")
        exv = None
        if ex:
            row = next((r for r in ex["pairs"] if 0 in (r["rich"], r["poor"])), None)
            if row:
                mine = row["rich"] == 0
                exv = {"rich": mine, "k": row["k"], "other": seats[row["poor"] if mine else row["rich"]]["name"],
                       "got": row["up"] if mine else (row["down"] or []), "gave": (row["down"] or []) if mine else row["up"],
                       "wait": bool(ex.get("wait")) and mine}
        out = {"phase": m["phase"], "deal": m["deal"], "rounds": m["rounds"], "rules": DF.rule_label(m["rules"]),
               "hand": list(m["hands"][0]), "seats": seats, "turn": m.get("turn"),
               "field": {"cards": f["cards"], "by": seats[f["by"]]["name"], "type": f["type"]} if f else None,
               "rev": bool(m.get("rev")), "jback": bool(m.get("jback")), "lock": [DF.SUIT_JA[x] for x in m.get("lock") or []],
               "can": DF.player_can(m), "can_pass": m["phase"] == "play" and m.get("turn") == 0 and bool(f),
               "log": [{"name": seats[e["seat"]]["name"], "text": e["text"]} for e in (m.get("log") or [])[-6:]],
               "exchange": exv, "over": game.get("over"), "mode": tbl.get("mode")}
        if m.get("result"):
            r = m["result"]
            out["result"] = {"rows": [{"name": seats[i]["name"], "title": r["titles"][i], "foul": i in r["fouls"],
                                       "miyako": r.get("miyako") == i, "points": m["points"][i]} for i in r["order"]]}
        if m.get("final"):
            fn = m["final"]
            out["final"] = {"rows": sorted([{"name": seats[i]["name"], "rank": fn["ranks"][i], "points": fn["points"][i]}
                                            for i in range(n)], key=lambda x: x["rank"])}
        return out

    # ================================================================== 盤面ゲーム
    def _board_start(self, char, st, g, game):
        kind = g.get("kind")
        if kind == "connect4":
            game["board"] = BG.c4_new()
        elif kind == "hex":
            game["n"] = int(g.get("size", 7))
            game["board"] = BG.hex_new(game["n"])
        else:
            game["board"] = BG.rv_new()
        game["phase"] = "board"
        game["last"] = []
        game["moves"] = 0
        first = g.get("first", "me")
        if first == "her" or (first == "random" and random.random() < 0.5):
            self._snap(g, game, "%sが先手" % char.get("name", ""))
            self._board_ai(g, st, game)
        return None

    def _board_view(self, g, game):
        kind = g.get("kind")
        b = game.get("board") or []
        out = {"cells": b, "last": game.get("last", []), "line": game.get("line"), "over": game.get("over")}
        if kind == "connect4":
            out.update(w=BG.C4_W, h=BG.C4_H)
        elif kind == "hex":
            out.update(n=game.get("n", 7))
        else:
            out.update(legal=[] if game.get("over") else BG.rv_moves(b, BG.ME),
                       me=b.count(BG.ME), her=b.count(BG.HER))
        return out

    def _board_ai(self, g, st, game):
        kind, b = g.get("kind"), game["board"]
        skill, err = self._skill(g, st)
        if kind == "connect4":
            i = BG.c4_play(b, BG.c4_ai(b, skill, err), BG.HER)
            # 直前のあなたの一手も残し, 画面で「あなた → キャラ」の順に落とす
            game["last"] = [x for x in game.get("last", []) if b[x] == BG.ME][-1:] + [i]
        elif kind == "hex":
            i = BG.hex_ai(b, game["n"], skill, err)
            b[i] = BG.HER
            game["last"] = [i]
        else:
            i = BG.rv_ai(b, skill, err)
            if i is None:
                return False
            fl = BG.rv_play(b, i, BG.HER)
            game["last"] = [i] + fl
        game["moves"] += 1
        return True

    def _board_result(self, g, game):
        """None = 続行, 'win' / 'lose' / 'draw'."""
        kind, b = g.get("kind"), game["board"]
        if kind == "connect4":
            w, line = BG.c4_winner(b)
            game["line"] = line
            return None if w is None else {0: "draw", BG.ME: "win", BG.HER: "lose"}[w]
        if kind == "hex":
            w = BG.hex_winner(b, game["n"])
            return None if w is None else ("win" if w == BG.ME else "lose")
        if BG.rv_moves(b, BG.ME) or BG.rv_moves(b, BG.HER):
            return None
        d = b.count(BG.ME) - b.count(BG.HER)
        return "win" if d > 0 else "lose" if d < 0 else "draw"

    def _board_advantage(self, g, game):
        kind, b = g.get("kind"), game["board"]
        if kind == "connect4":
            return BG.c4_advantage(b)
        if kind == "hex":
            return BG.hex_advantage(b, game["n"]) * 10
        return BG.rv_advantage(b)

    def _move_board(self, cid, char, st, g, game, payload):
        kind, b = g.get("kind"), game["board"]
        if game.get("over"):
            raise ValueError("この対局は終わっています")
        if kind == "connect4":
            col = int(payload.get("col", -1))
            if col not in BG.c4_moves(b):
                raise ValueError("その列には置けません")
            mine = [BG.c4_play(b, col, BG.ME)]
        elif kind == "hex":
            i = int(payload.get("cell", -1))
            if not (0 <= i < len(b)) or b[i]:
                raise ValueError("そこには置けません")
            b[i] = BG.ME
            mine = [i]
        else:
            i = int(payload.get("cell", -1))
            if i not in BG.rv_moves(b, BG.ME):
                raise ValueError("そこには置けません")
            mine = [i] + BG.rv_play(b, i, BG.ME)
        game["moves"] += 1
        game["last"] = mine
        result = self._board_result(g, game)
        passed = False
        if result is None:
            name = char.get("name", "")
            self._snap(g, game, "%sの番…" % name)
            self._board_ai(g, st, game)
            result = self._board_result(g, game)
            # リバーシ: あなたが打てないあいだはキャラが続けて打つ
            while result is None and kind == "reversi" and not BG.rv_moves(b, BG.ME):
                passed = True
                self._snap(g, game, "あなたは打てる所がないのでパス。%sの番…" % name, w=1.5)
                if not self._board_ai(g, st, game):
                    break
                result = self._board_result(g, game)
        hint = None
        if result:
            game["over"] = result
            ctx = self._ctx(char, st, datetime.now(), game)
            line = self._line(g, result, ctx)
            extra = {}
            if kind == "reversi":
                extra = {"me": b.count(BG.ME), "her": b.count(BG.HER)}
            entry, job = self._record(cid, char, st, g, line, extra, "", result,
                                      "（%s）" % {"win": "あなたの勝ち", "lose": "あなたの負け", "draw": "引き分け"}[result])
            return {"entry": entry, "job": job, "ended": result}
        every = int(g.get("comment_every", 4))
        if passed:
            hint = self._say(char, st, g, "pass", game)
        elif every and game["moves"] % every < 2 and random.random() < 0.7:
            hint = self._say(char, st, g, "mid", game, advantage=self._board_advantage(g, game))
        return {"entry": None, "job": None, "hint": hint, "ended": None}

    # ================================================================== ヨット
    # 状態 game["yt"]: dice / hold / rolls_left / round / sheet{p,a} / her (直前のキャラの番の経過)
    def _yacht_start(self, char, st, g, game):
        game["phase"] = "yacht"
        game["yt"] = {"dice": None, "hold": [False] * 5, "rolls_left": 3, "round": 1,
                      "sheet": {"p": {}, "a": {}}, "her": None}
        first = g.get("first", "me")
        if first == "her" or (first == "random" and random.random() < 0.5):
            return self._yacht_her_turn(char, st, g, game)
        return None

    def _yacht_view(self, game):
        y = game.get("yt") or {}
        sheet = y.get("sheet", {"p": {}, "a": {}})
        preview = {}
        if y.get("dice"):
            preview = {c: YT.score(c, y["dice"]) for c in YT.CATS if c not in sheet["p"]}
        return {"dice": y.get("dice"), "hold": y.get("hold"), "rolls_left": y.get("rolls_left", 0),
                "round": y.get("round", 1), "sheet": sheet, "preview": preview,
                "totals": {k: YT.totals(v) for k, v in sheet.items()}, "her": y.get("her"),
                "cats": YT.CATS, "names": YT.NAMES, "over": game.get("over"),
                "bonus_line": YT.BONUS_LINE, "bonus": YT.BONUS}

    def _yacht_her_turn(self, char, st, g, game):
        y = game["yt"]
        skill, err = self._skill(g, st)
        steps, dice, cat = YT.ai_turn(y["sheet"]["a"], skill, err)
        sc = YT.score(cat, dice)
        # 一投ずつ見せる: 残すサイコロを選ぶ → 振る (あなたと同じサイコロの段で)
        name = char.get("name", "")
        her = {"dice": None, "hold": [False] * 5, "preview": {}, "rolls_left": 0, "turn": "her"}
        for k, stp in enumerate(steps):
            if k:
                kept = [v for v, hd in zip(steps[k - 1]["dice"], stp["hold"]) if hd]
                self._snap(g, game, "%sが残すサイコロを選んだ（%s）" % (name, "・".join(map(str, kept)) if kept else "全部振り直す"),
                           w=1.0, **dict(her, dice=steps[k - 1]["dice"], hold=stp["hold"], throw=k))
            self._snap(g, game, "%sの番：%d 投目" % (name, k + 1), w=1.2,
                       **dict(her, dice=stp["dice"], hold=stp["hold"] if k else [False] * 5, throw=k + 1, rolled=True))
        y["sheet"]["a"][cat] = sc
        self._snap(g, game, "%sは「%s」に %d 点" % (name, YT.NAMES[cat], sc), w=1.4,
                   **dict(her, dice=dice, hold=[False] * 5, pick=cat, throw=len(steps)))
        y["her"] = {"steps": steps, "cat": cat, "name": YT.NAMES[cat], "score": sc}
        if cat == "yacht" and sc:
            return self._say(char, st, g, "her_yacht", game)
        return None

    def _move_yacht(self, cid, char, st, g, game, payload):
        y = game["yt"]
        if game.get("over"):
            raise ValueError("この対局は終わっています")
        act = payload.get("act")
        hint = None
        if act == "roll":
            if y["rolls_left"] <= 0:
                raise ValueError("もう振れません。役を選んでください")
            hold = [bool(x) for x in (payload.get("hold") or [False] * 5)][:5]
            if not y["dice"]:
                hold = [False] * 5
            y["dice"] = YT.roll(y["dice"], hold)
            y["hold"] = hold
            y["rolls_left"] -= 1
            if YT.score("yacht", y["dice"]):
                hint = self._say(char, st, g, "my_yacht", game)
            return {"entry": None, "job": None, "hint": hint, "ended": None}
        if act != "score":
            raise ValueError("不明な操作です: %s" % act)
        cat = payload.get("cat")
        if not y["dice"]:
            raise ValueError("まずサイコロを振ってください")
        if cat not in YT.CATS or cat in y["sheet"]["p"]:
            raise ValueError("その役には入れられません")
        y["sheet"]["p"][cat] = YT.score(cat, y["dice"])
        y["dice"], y["hold"], y["rolls_left"] = None, [False] * 5, 3
        if len(y["sheet"]["a"]) < len(YT.CATS):
            hint = self._yacht_her_turn(char, st, g, game)
        if len(y["sheet"]["p"]) >= len(YT.CATS) and len(y["sheet"]["a"]) >= len(YT.CATS):
            me, her = YT.totals(y["sheet"]["p"])["total"], YT.totals(y["sheet"]["a"])["total"]
            result = "win" if me > her else "lose" if me < her else "draw"
            game["over"] = result
            line = self._line(g, result, self._ctx(char, st, datetime.now(), game))
            entry, job = self._record(cid, char, st, g, line, {"me": me, "her": her}, "", result,
                                      "（%d対%d）" % (me, her))
            return {"entry": entry, "job": job, "ended": result, "hint": hint}
        y["round"] = len(y["sheet"]["p"]) + 1
        if not hint and y["round"] % int(g.get("comment_every", 3)) == 0:
            diff = YT.totals(y["sheet"]["p"])["total"] - YT.totals(y["sheet"]["a"])["total"]
            hint = self._say(char, st, g, "mid", game, advantage=diff)
        return {"entry": None, "job": None, "hint": hint, "ended": None}

    # ================================================================== 数当て (Hit & Blow)
    def nm_strength(self, char, st):
        """推理の冴え (0〜1): 性格の traits.reason (控えめ) × 体力・眠気・機嫌."""
        p = st["params"]
        s = 0.75 * float(self.app.traits(char).get("reason", 1.0)) - max(0.0, p.get("sleepiness", 0) - 40) / 150.0 \
            - max(0.0, 40 - p.get("energy", 70)) / 150.0 - (0.1 if p.get("mood", 50) < 30 else 0.0)
        return max(0.0, min(1.0, s))

    def _nm_view(self, game):
        m = game.get("nm") or {}
        return {"phase": m.get("phase"), "mine": m.get("mine"), "p": m.get("p", []), "a": m.get("a", []),
                "hers": m.get("hers") if game.get("over") else None, "over": game.get("over")}

    def _move_numeron(self, cid, char, st, g, game, payload):
        m = game["nm"]
        if game.get("over"):
            raise ValueError("この勝負は終わっています")
        act, val = payload.get("act"), str(payload.get("value") or "")
        if act == "secret":
            if m["phase"] != "secret" or not NM.valid(val):
                raise ValueError("違う数字 3 つを選んでください")
            m["mine"], m["hers"], m["phase"] = val, random.choice(NM.ALL), "guess"
            return {"entry": None, "job": None, "hint": None, "ended": None}
        if act != "guess" or m["phase"] != "guess":
            raise ValueError("不明な操作です: %s" % act)
        if not NM.valid(val):
            raise ValueError("違う数字 3 つを言ってください")
        h, b = NM.hb(m["hers"], val)
        m["p"].append([val, h, b])
        _, err = self._skill(g, st)
        guess, left = NM.ai_guess([tuple(x) for x in m["a"]], self.nm_strength(char, st), err)
        ah, ab = NM.hb(m["mine"], guess)
        m["a"].append([guess, ah, ab])
        hint = self._say(char, st, g, "near" if ah == 2 and h < 3 else "guess", game, guess=guess)
        if h == 3 or ah == 3:
            result = "draw" if h == 3 and ah == 3 else "win" if h == 3 else "lose"
            game["over"] = result
            m["phase"] = "over"
            line = self._line(g, result, self._ctx(char, st, datetime.now(), game))
            entry, job = self._record(cid, char, st, g, line, {"turns": len(m["p"])}, "", result,
                                      "（%d 手目）" % len(m["p"]))
            return {"entry": entry, "job": job, "ended": result, "hint": None}
        return {"entry": None, "job": None, "hint": hint, "ended": None}

    # ================================================================== スピード (core/speedcards.py)
    def _speed_view(self, game):
        sp = game.get("sp") or {}
        v = SC.view(sp, time.time()) if sp else {}
        v["start_in"] = max(0.0, round(sp.get("start_at", 0) - time.time(), 2)) if sp else 0
        return v

    def _move_speed(self, cid, char, st, g, game, payload):
        sp = game["sp"]
        if game.get("over"):
            raise ValueError("この勝負は終わっています")
        now = time.time()
        _, err = self._skill(g, st)
        ev = SC.advance(sp, now, SC.quickness(st["params"]), miss=min(0.5, 0.08 + err))
        act = payload.get("act")
        hint = self._say(char, st, g, "speed", game) if "speed" in ev else None
        if act == "play" and not sp.get("over"):
            if now < sp.get("start_at", 0):
                raise ValueError("まだです（「せーの」まで待って）")
            i = int(payload.get("i", -1))
            if not 0 <= i < 4:
                raise ValueError("その札は出せません")
            j = payload.get("j")
            if j is None:
                c = sp["p"]["field"][i]
                j = next((k for k, top in enumerate(sp["center"]) if c is not None and SC.fits(c, top)), None)
                if j is None:
                    return {"entry": None, "job": None, "hint": hint, "ended": None, "speed": self._speed_view(game),
                            "error": "その札はどちらの台札にも出せません"}
            SC.play(sp, "p", i, int(j))
            if not SC.left(sp, "p"):
                sp["over"] = "win"
        elif act != "tick":
            raise ValueError("不明な操作です: %s" % act)
        if sp.get("over"):
            result = sp["over"]
            game["over"] = result
            line = self._line(g, result, self._ctx(char, st, datetime.now(), game))
            entry, job = self._record(cid, char, st, g, line, {}, "playing cards, table", result,
                                      "（%s）" % ("あなたの勝ち" if result == "win" else "あなたの負け"))
            return {"entry": entry, "job": job, "ended": result, "hint": None, "speed": self._speed_view(game)}
        return {"entry": None, "job": None, "hint": hint, "ended": None, "speed": self._speed_view(game),
                "_quiet": act == "tick" and not ev}

    # ================================================================== カード系 共通
    # game["cd"] にゲームごとの状態を持つ. phase = "round_end" で局の結果を見せ, act=next で次へ.
    def _cards_start(self, cid, char, st, g, game):
        game["phase"] = "cards"
        game["cd"] = {"round": 0}
        return getattr(self, "_%s_deal" % g["kind"])(cid, char, st, g, game)

    def _cards_view(self, g, game):
        return getattr(self, "_%s_view" % g["kind"])(g, game, game.get("cd") or {})

    def _move_cards(self, cid, char, st, g, game, payload):
        d = game["cd"]
        game.pop("_entry", None)
        game.pop("_job", None)
        act = payload.get("act")
        hint = None
        if act == "next":
            if d.get("phase") != "round_end":
                raise ValueError("まだ勝負の途中です")
            if game.get("over"):
                st["game"] = None
                return {"entry": None, "job": None, "ended": "closed"}
            hint = getattr(self, "_%s_deal" % g["kind"])(cid, char, st, g, game)
        else:
            if game.get("over"):
                raise ValueError("この勝負は終わっています")
            hint = getattr(self, "_%s_move" % g["kind"])(cid, char, st, g, game, d, act, payload)
        return {"entry": game.pop("_entry", None), "job": game.pop("_job", None), "hint": hint,
                "ended": game.get("over") if st.get("game") is game else None}

    def _round_end(self, cid, char, st, g, game, winner, steps=1, pts=None, extra=None, label="", act_pos=""):
        """1 局の決着. 脱衣 (stages あり) / 勝ち数 (match=wins) / 合計点 (match=points) を共通で処理."""
        d = game["cd"]
        d["phase"] = "round_end"
        extra = dict(extra or {})
        b = self.app.forfeit.bout(g, game)
        if winner in ("p", "a"):           # 画面の勝ち数・合計点 (こいこいは点. ほかは勝った数)
            game["me" if winner == "p" else "her"] += (pts if pts is not None else steps) if b.get("pts") else 1
        ended = self.app.forfeit.unit(cid, char, st, g, game, winner if winner in ("p", "a") else None,
                                      steps if self.strips(g, game) else 1, pts)
        extra.update(stage=(game.get("outfit") or {}).get("label", ""), me=game.get("me", 0), her=game.get("her", 0))
        if ended:
            game["over"] = ended
            event = ended
        else:
            event = {"p": "round_win", "a": "round_lose"}.get(winner, "round_draw")
        ctx = self._ctx(char, st, datetime.now(), game, **{k: v for k, v in extra.items() if isinstance(v, (int, float, bool))})
        line = self._line(g, event, ctx)
        entry, job = self._record(cid, char, st, g, line, extra, act_pos, event, label)
        game["_entry"], game["_job"] = entry, job
        return ended

    # ================================================================== ポーカー
    def _poker_deal(self, cid, char, st, g, game):
        d = game["cd"]
        deck = CD.new_deck()
        d.update(round=d["round"] + 1, deck=deck[10:], hands={"p": deck[:5], "a": deck[5:10]},
                 phase="exchange", result=None, her_ex=None, raised=False)
        return None

    def _poker_view(self, g, game, d):
        show = d.get("phase") == "round_end"
        out = {"phase": d.get("phase"), "round": d.get("round"), "hand": d.get("hands", {}).get("p", []),
               "her_count": len(d.get("hands", {}).get("a", [])), "her_ex": d.get("her_ex"),
               "result": d.get("result"), "over": game.get("over"),
               "my_name": CD.poker_eval(d["hands"]["p"])[2] if d.get("hands") else ""}
        if show:
            out["her_hand"] = d["hands"]["a"]
        return out

    def _poker_move(self, cid, char, st, g, game, d, act, payload):
        skill, err = self._skill(g, st)
        if act == "exchange":
            if d["phase"] != "exchange":
                raise ValueError("交換はもう終わっています")
            idx = sorted({int(i) for i in payload.get("discard") or [] if 0 <= int(i) < 5})
            for i in idx:
                d["hands"]["p"][i] = d["deck"].pop()
            dis = CD.poker_exchange(d["hands"]["a"], err)
            nm = char.get("name", "")
            self._snap(g, game, "%sが %d 枚交換する…" % (nm, len(dis)) if dis else "%sは交換しない" % nm,
                       w=1.3, phase="her_ex", her_pick=list(dis))
            for i in dis:
                d["hands"]["a"][i] = d["deck"].pop()
            d["her_ex"] = len(dis)
            d["phase"] = "bet"
            strong = CD.poker_strength(d["hands"]["a"]) >= 0.6
            if random.random() >= float(g.get("hint_honesty", 0.6)):
                strong = not strong               # ブラフ
            return self._say(char, st, g, "her_strong" if strong else "her_weak", game)
        if act in ("call", "raise"):
            if d["phase"] != "bet":
                raise ValueError("今は勝負できません")
            mine, hers = d["hands"]["p"], d["hands"]["a"]
            if act == "raise":
                d["raised"] = True
                self._snap(g, game, "倍プッシュ！ %sが考えている…" % char.get("name", ""), w=1.3, phase="her_think")
                s = CD.poker_strength(hers)
                if s + random.uniform(-0.15, 0.15) < float(g.get("call_line", 0.4)):
                    d["result"] = {"winner": "p", "fold": True, "my": CD.poker_eval(mine)[2], "her": CD.poker_eval(hers)[2]}
                    line_extra = {"my_hand": d["result"]["my"], "her_hand": d["result"]["her"]}
                    hint = self._say(char, st, g, "her_fold", game)
                    self._round_end(cid, char, st, g, game, "p", 1, extra=line_extra, label="（第%d回戦 %sが降りた）" % (d["round"], char.get("name", "")))
                    return hint
            res = CD.poker_compare(mine, hers)
            winner = "p" if res > 0 else "a" if res < 0 else None
            steps = 2 if d["raised"] else 1
            d["result"] = {"winner": winner, "fold": False, "my": CD.poker_eval(mine)[2], "her": CD.poker_eval(hers)[2],
                           "steps": steps}
            self._round_end(cid, char, st, g, game, winner, steps, extra={"my_hand": d["result"]["my"], "her_hand": d["result"]["her"]},
                            label="（第%d回戦%s）" % (d["round"], " 倍プッシュ" if d["raised"] else ""),
                            act_pos="holding cards, showing cards")
            return None
        raise ValueError("不明な操作です: %s" % act)

    # ================================================================== ブラックジャック
    def _blackjack_deal(self, cid, char, st, g, game):
        d = game["cd"]
        deck = CD.new_deck()
        d.update(round=d["round"] + 1, deck=deck[4:], hands={"p": deck[:2], "a": deck[2:4]},
                 phase="play", result=None, doubled=False)
        if CD.bj_natural(d["hands"]["p"]) or CD.bj_natural(d["hands"]["a"]):
            self._bj_settle(cid, char, st, g, game, d)
        return None

    def _blackjack_view(self, g, game, d):
        hands = d.get("hands", {"p": [], "a": []})
        show = d.get("phase") == "round_end"
        return {"phase": d.get("phase"), "round": d.get("round"), "hand": hands["p"], "value": CD.bj_value(hands["p"]),
                "dealer": hands["a"] if show else hands["a"][:1] + ["??"] * (len(hands["a"]) - 1),
                "dealer_value": CD.bj_value(hands["a"]) if show else CD.bj_value(hands["a"][:1]),
                "can_double": d.get("phase") == "play" and len(hands["p"]) == 2,
                "result": d.get("result"), "over": game.get("over")}

    def _bj_settle(self, cid, char, st, g, game, d):
        p, a = d["hands"]["p"], d["hands"]["a"]
        pv = CD.bj_value(p)
        if pv <= 21 and not CD.bj_natural(p):
            def dv():
                return dict(phase="dealer", dealer=list(a), dealer_value=CD.bj_value(a), can_double=False)
            self._snap(g, game, "ディーラーが伏せた札をめくる", w=1.2, **dv())
            while CD.bj_value(a) < int(g.get("dealer_stand", 17)):
                a.append(d["deck"].pop())
                self._snap(g, game, "ディーラーが引く（%d）" % CD.bj_value(a), w=1.1, **dv())
        av = CD.bj_value(a)
        pn, an = CD.bj_natural(p), CD.bj_natural(a)
        steps = 2 if d["doubled"] else 1
        if pv > 21:
            winner, why = "a", "バースト"
        elif pn and not an:
            winner, why, steps = "p", "ブラックジャック", int(g.get("natural_steps", 2))
        elif an and not pn:
            winner, why = "a", "ディーラーのブラックジャック"
        elif av > 21:
            winner, why = "p", "ディーラーのバースト"
        elif pv > av:
            winner, why = "p", "%d 対 %d" % (pv, av)
        elif pv < av:
            winner, why = "a", "%d 対 %d" % (pv, av)
        else:
            winner, why = None, "%d で引き分け" % pv
        d["result"] = {"winner": winner, "why": why, "steps": steps, "me": pv, "her": av}
        self._round_end(cid, char, st, g, game, winner, steps, extra={"why": why, "my_value": pv, "her_value": av},
                        label="（第%d回戦 %s）" % (d["round"], why), act_pos="holding cards, dealer")

    def _blackjack_move(self, cid, char, st, g, game, d, act, payload):
        if d["phase"] != "play":
            raise ValueError("今は操作できません")
        p = d["hands"]["p"]
        if act == "hit":
            p.append(d["deck"].pop())
            if CD.bj_value(p) >= 21:
                self._bj_settle(cid, char, st, g, game, d)
        elif act == "double":
            if len(p) != 2:
                raise ValueError("ダブルは最初の 2 枚のときだけです")
            d["doubled"] = True
            p.append(d["deck"].pop())
            self._bj_settle(cid, char, st, g, game, d)
        elif act == "stand":
            self._bj_settle(cid, char, st, g, game, d)
        else:
            raise ValueError("不明な操作です: %s" % act)
        return None

    # ================================================================== こいこい
    def _koikoi_deal(self, cid, char, st, g, game):
        d = game["cd"]
        hands, field, deck = HF.deal()
        dealer = "a" if d.get("dealer") == "p" else "p"
        d.update(round=d["round"] + 1, hands=hands, field=field, deck=deck, caps={"p": [], "a": []},
                 dealer=dealer, phase="p_play", koi={"p": 0, "a": 0}, prev={"p": 0, "a": 0},
                 sel=None, drawn=None, result=None, log=[])
        if dealer == "a":
            return self._kk_ai_turn(cid, char, st, g, game, d)
        return None

    def _koikoi_view(self, g, game, d):
        caps = d.get("caps", {"p": [], "a": []})
        sel = d.get("sel")
        drawn = d.get("drawn")
        choosing = drawn if d.get("phase") == "p_choose_draw" else sel if d.get("phase") == "p_choose_hand" else None
        return {"phase": d.get("phase"), "round": d.get("round"), "rounds": int(g.get("rounds", 3)),
                "hand": sorted(d.get("hands", {}).get("p", [])), "her_count": len(d.get("hands", {}).get("a", [])),
                "field": d.get("field", []), "deck": len(d.get("deck", [])), "caps": caps,
                "yaku": {k: HF.yaku(v) for k, v in caps.items()}, "points": {k: HF.points(v) for k, v in caps.items()},
                "koi": d.get("koi"), "dealer": d.get("dealer"), "choosing": choosing,
                "targets": HF.matches(choosing, d.get("field", [])) if choosing is not None else [],
                "result": d.get("result"), "log": d.get("log", [])[-6:], "over": game.get("over")}

    def _kk_show(self, g, game, d, char, who, card, target, deck=False):
        """札を場に出したところ (取る札を光らせて) を途中の 1 枚に."""
        got, _ = HF.capture(card, d["field"], target)
        taken = [c for c in got if c != card]
        name = "あなた" if who == "p" else char.get("name", "")
        cap = "%s：%s%s → %s" % (name, "山から " if deck else "", HF.card_label(card),
                                  ("%s を取る" % "・".join(HF.card_label(c) for c in taken)) if taken else "場に置く")
        field = list(d["field"])
        at = field.index(taken[0]) + 1 if taken and taken[0] in field else len(field)      # 取る札の隣に置く
        field.insert(at, card)
        self._snap(g, game, cap, w=0.9 if who == "p" else 1.3, field=field, hl=taken, play=card,
                   phase="show", choosing=None, targets=[])

    def _kk_capture(self, d, who, card, target):
        got, d["field"] = HF.capture(card, d["field"], target)
        d["caps"][who] += got
        return got

    def _kk_log(self, d, who, card, got, char):
        name = "あなた" if who == "p" else char.get("name", "")
        if got:
            d["log"].append("%s: %s で %s を取った" % (name, HF.card_label(card),
                                                    "・".join(HF.card_label(c) for c in got if c != card)))
        else:
            d["log"].append("%s: %s を場に出した" % (name, HF.card_label(card)))

    def _koikoi_move(self, cid, char, st, g, game, d, act, payload):
        ph = d["phase"]
        if act == "play":
            if ph != "p_play":
                raise ValueError("今は札を出せません")
            card = int(payload.get("card"))
            if card not in d["hands"]["p"]:
                raise ValueError("その札は手札にありません")
            m = HF.matches(card, d["field"])
            if len(m) == 2 and payload.get("target") is None:
                d["sel"], d["phase"] = card, "p_choose_hand"
                return None
            d["hands"]["p"].remove(card)
            self._kk_show(g, game, d, char, "p", card, payload.get("target"))
            got = self._kk_capture(d, "p", card, payload.get("target"))
            self._kk_log(d, "p", card, got, char)
            return self._kk_player_draw(cid, char, st, g, game, d)
        if act == "target":
            t = int(payload.get("target"))
            if ph == "p_choose_hand":
                card = d.pop("sel")
                d["sel"] = None
                d["hands"]["p"].remove(card)
                self._kk_show(g, game, d, char, "p", card, t)
                got = self._kk_capture(d, "p", card, t)
                self._kk_log(d, "p", card, got, char)
                return self._kk_player_draw(cid, char, st, g, game, d)
            if ph == "p_choose_draw":
                card = d["drawn"]
                d["drawn"] = None
                got = self._kk_capture(d, "p", card, t)
                self._kk_log(d, "p", card, got, char)
                return self._kk_after_player(cid, char, st, g, game, d)
            raise ValueError("今は取る札を選べません")
        if act == "cancel" and ph == "p_choose_hand":
            d["sel"], d["phase"] = None, "p_play"
            return None
        if act in ("koi", "stop"):
            if ph != "p_koi":
                raise ValueError("今はこいこいの判断はできません")
            if act == "stop":
                return self._kk_agari(cid, char, st, g, game, d, "p")
            d["koi"]["p"] += 1
            d["prev"]["p"] = HF.points(d["caps"]["p"])
            hint = self._say(char, st, g, "my_koi", game)
            return self._kk_ai_turn(cid, char, st, g, game, d) or hint
        raise ValueError("不明な操作です: %s" % act)

    def _kk_player_draw(self, cid, char, st, g, game, d):
        card = d["deck"].pop(0)
        m = HF.matches(card, d["field"])
        if len(m) == 2:
            d["drawn"], d["phase"] = card, "p_choose_draw"
            return None
        self._kk_show(g, game, d, char, "p", card, None, deck=True)
        got = self._kk_capture(d, "p", card, None)
        self._kk_log(d, "p", card, got, char)
        return self._kk_after_player(cid, char, st, g, game, d)

    def _kk_after_player(self, cid, char, st, g, game, d):
        pts = HF.points(d["caps"]["p"])
        if pts > d["prev"]["p"]:
            if not d["hands"]["p"]:          # 最後の 1 枚なら自動であがり
                return self._kk_agari(cid, char, st, g, game, d, "p")
            d["phase"] = "p_koi"
            return None
        return self._kk_ai_turn(cid, char, st, g, game, d)

    def _kk_ai_turn(self, cid, char, st, g, game, d):
        if not d["hands"]["a"]:
            return self._kk_nagare(cid, char, st, g, game, d)
        skill, err = self._skill(g, st)
        card, target = HF.choose_play(d["hands"]["a"], d["field"], d["caps"]["a"], d["caps"]["p"], err)
        d["hands"]["a"].remove(card)
        self._kk_show(g, game, d, char, "a", card, target)
        got = self._kk_capture(d, "a", card, target)
        self._kk_log(d, "a", card, got, char)
        dc = d["deck"].pop(0)
        tg = HF.choose_target(dc, d["field"], d["caps"]["a"], d["caps"]["p"])
        self._kk_show(g, game, d, char, "a", dc, tg, deck=True)
        got = self._kk_capture(d, "a", dc, tg)
        self._kk_log(d, "a", dc, got, char)
        hint = None
        pts = HF.points(d["caps"]["a"])
        if pts > d["prev"]["a"]:
            if not d["hands"]["a"] or not HF.decide_koi(d["caps"]["a"], d["caps"]["p"], len(d["hands"]["a"]),
                                                       st["params"].get("mood", 50)):
                return self._kk_agari(cid, char, st, g, game, d, "a")
            d["koi"]["a"] += 1
            d["prev"]["a"] = pts
            d["log"].append("%s: こいこい！" % char.get("name", ""))
            hint = self._say(char, st, g, "her_koi", game)
        if not d["hands"]["p"]:
            return self._kk_nagare(cid, char, st, g, game, d) or hint
        d["phase"] = "p_play"
        return hint

    def _kk_agari(self, cid, char, st, g, game, d, who):
        caps = d["caps"][who]
        ys = HF.yaku(caps)
        pts = sum(p for _, p in ys)
        mult = 1
        if g.get("double_7", True) and pts >= 7:
            mult *= 2
        other = "a" if who == "p" else "p"
        if d["koi"][other]:
            mult *= 2                      # こいこい返し
        total = pts * mult
        d["result"] = {"winner": who, "yaku": ys, "points": pts, "mult": mult, "total": total}
        steps = 1
        for lo, k in g.get("point_steps") or [[1, 1], [7, 2], [14, 3]]:
            if total >= lo:
                steps = k
        yaku_text = "・".join(n for n, _ in ys)
        self._round_end(cid, char, st, g, game, who, steps, pts=total,
                        extra={"yaku": yaku_text, "points": total},
                        label="（第%d局 %sのあがり %d文）" % (d["round"], "あなた" if who == "p" else char.get("name", ""), total),
                        act_pos="hanafuda, holding cards")
        return None

    def _kk_nagare(self, cid, char, st, g, game, d):
        d["result"] = {"winner": None, "yaku": [], "points": 0, "total": 0}
        self._round_end(cid, char, st, g, game, None, 0, pts=0, label="（第%d局 流れ）" % d["round"])
        return None

    # ================================================================== 神経衰弱
    def _concentration_deal(self, cid, char, st, g, game):
        d = game["cd"]
        d.update(round=1, cards=CD.concentration_deck(int(g.get("pairs", 12))), taken={}, up=[],
                 memory={}, phase="p_turn", her_steps=[], result=None)
        return None

    def _concentration_view(self, g, game, d):
        cards = d.get("cards", [])
        taken = {int(k): v for k, v in (d.get("taken") or {}).items()}
        shown = set(d.get("up", []))
        return {"phase": d.get("phase"), "n": len(cards), "cols": int(g.get("cols", 6)),
                "faces": [cards[i] if (i in shown or i in taken) else None for i in range(len(cards))],
                "taken": taken, "up": d.get("up", []), "her_steps": d.get("her_steps", []),
                "me": game.get("me", 0), "her": game.get("her", 0), "over": game.get("over")}

    def _cc_remember(self, g, st, d, idx):
        skill, _ = self._skill(g, st)
        if random.random() < 0.35 + 0.6 * skill:
            d["memory"][str(idx)] = d["cards"][idx]

    def _concentration_move(self, cid, char, st, g, game, d, act, payload):
        taken = d["taken"]
        if act == "flip":
            if d["phase"] != "p_turn":
                raise ValueError("今はめくれません")
            i = int(payload.get("idx"))
            if str(i) in taken or i in d["up"] or not 0 <= i < len(d["cards"]):
                raise ValueError("その札はめくれません")
            d["up"].append(i)
            d["her_steps"] = []                 # 相手の前の番の札は, あなたがめくり始めたら見せない (伏せてある)
            self._cc_remember(g, st, d, i)
            if len(d["up"]) < 2:
                return None
            a, b = d["up"]
            if CD.same_pair(d["cards"][a], d["cards"][b]):
                self._snap(g, game, "揃った！", w=1.0, phase="show")
                taken[str(a)] = taken[str(b)] = "p"
                game["me"] += 1
                d["up"] = []
                return self._cc_check_end(cid, char, st, g, game, d) or self._say(char, st, g, "my_pair", game)
            d["phase"] = "p_miss"
            return None
        if act == "ok":
            if d["phase"] != "p_miss":
                raise ValueError("今は進められません")
            d["up"] = []
            return self._cc_ai_turn(cid, char, st, g, game, d)
        raise ValueError("不明な操作です: %s" % act)

    def _cc_ai_turn(self, cid, char, st, g, game, d):
        skill, err = self._skill(g, st)
        forget = 0.05 + err + (1 - skill) * 0.15
        d["memory"] = {k: v for k, v in d["memory"].items() if random.random() > forget}
        steps, hint = [], None
        while len(d["taken"]) < len(d["cards"]):
            taken = {int(k) for k in d["taken"]}
            mem = {int(k): v for k, v in d["memory"].items()}
            a = CD.cc_ai_pick(d["cards"], taken, mem)
            self._cc_remember(g, st, d, a)
            mem = {int(k): v for k, v in d["memory"].items()}
            b = CD.cc_ai_pick(d["cards"], taken, mem, first=a)
            self._cc_remember(g, st, d, b)
            ok = CD.same_pair(d["cards"][a], d["cards"][b])
            name = char.get("name", "")
            d["up"] = [a]
            self._snap(g, game, "%sがめくる…" % name, w=1.0, phase="a_turn")
            d["up"] = [a, b]
            self._snap(g, game, "%s：揃った！" % name if ok else "%s：はずれ" % name, w=1.6, phase="a_turn")
            d["up"] = []
            steps.append({"a": a, "b": b, "ca": d["cards"][a], "cb": d["cards"][b], "match": ok})
            if not ok:
                break
            d["taken"][str(a)] = d["taken"][str(b)] = "a"
            game["her"] += 1
        d["her_steps"] = steps
        d["phase"] = "p_turn"
        if sum(1 for s in steps if s["match"]) >= 2:
            hint = self._say(char, st, g, "her_combo", game)
        return self._cc_check_end(cid, char, st, g, game, d) or hint

    def _cc_check_end(self, cid, char, st, g, game, d):
        if len(d["taken"]) < len(d["cards"]):
            return None
        me, her = game["me"], game["her"]
        result = "win" if me > her else "lose" if me < her else "draw"
        game["over"] = result
        d["phase"] = "round_end"
        line = self._line(g, result, self._ctx(char, st, datetime.now(), game))
        entry, job = self._record(cid, char, st, g, line, {"me": me, "her": her}, "", result, "（%d対%d）" % (me, her))
        game["_entry"], game["_job"] = entry, job
        return None

    # ================================================================== ダウト
    # 二人で 26 枚ずつ. 順番に A, 2, 3 … K, A … と数を言いながら札を伏せて出す (1〜4 枚. 嘘でもよい).
    # 相手は「ダウト」か「通す」. ダウトで嘘なら出した側が, 本当なら言った側が, 場の札をぜんぶ引き取る. 先に手札が無くなったら勝ち.
    # キャラの嘘のつき方・表情は性格の poker (顔に出る ↔ ポーカーフェイス) で, 見抜き方は機嫌・眠気 (_skill) で揺らぐ.
    DT_RANKS = "A23456789TJQK"

    def _doubt_deal(self, cid, char, st, g, game):
        d = game["cd"]
        deck = CD.new_deck()
        d.update(round=1, hands={"p": deck[:26], "a": deck[26:]}, pile=[], rank=0, phase="p_play", last=None, log=[],
                 face=None, result=None, a_seen=[], known_p=[])
        return None

    def _doubt_view(self, g, game, d):
        hands = d.get("hands", {"p": [], "a": []})
        last = d.get("last")
        return {"phase": d.get("phase"), "hand": sorted(hands["p"], key=lambda c: (self.DT_RANKS.index(c[0]), c[1])),
                "her_count": len(hands["a"]), "pile": len(d.get("pile", [])), "rank": self.DT_RANKS[d.get("rank", 0)],
                "last": {"who": last["who"], "n": len(last["cards"]), "rank": last["rank"],
                         "cards": last["cards"] if last.get("open") else None} if last else None,
                "face": d.get("face"), "log": d.get("log", [])[-5:], "over": game.get("over"),
                "her_hand": hands["a"] if game.get("over") else None}

    def _dt_lie(self, last):
        return any(c[0] != last["rank"] for c in last["cards"])

    def _dt_resolve(self, char, st, g, game, d, caller):
        """ダウト: 出した札をめくる. 嘘なら出した側が, 本当ならダウトした側が場を引き取る. (嘘だったか, 一言)."""
        last = d["last"]
        last["open"] = True
        lie = self._dt_lie(last)
        taker = last["who"] if lie else caller
        d["hands"][taker] += d["pile"]
        if taker == "p":            # キャラは, 自分が出した札と, いまめくった札があなたの手に入ったと覚えている
            d.setdefault("known_p", []).extend(set(d.get("a_seen") or []) | set(last["cards"]))
        d["a_seen"] = []
        name = char.get("name", "")
        who = {"p": "あなた", "a": name}
        d["log"].append("%s「ダウト！」→ %s（%s）。%sが場の %d 枚を引き取った" % (
            who[caller], " ".join(last["cards"]), "嘘" if lie else "本当", who[taker], len(d["pile"])))
        d["pile"] = []
        if caller == "a":
            event = "doubt_hit" if lie else "doubt_miss"
        else:
            event = "caught" if lie else "you_miss"
        return lie, self._say(char, st, g, event, game)

    @staticmethod
    def _dt_p_honest(d, r, n):
        """あなたが「r を n 枚」と出したのが本当である見込み. キャラに分かること (自分の手札・自分が場に出した札・
        あなたの手に入ったと覚えている札) から, 残りの札の中にあなたがそれだけ持っていた確率 (超幾何分布) で数える."""
        a = d["hands"]["a"]
        seen = d.get("a_seen") or []
        kp = [c for c in d.get("known_p") or []]
        kp_r = sum(1 for c in kp if c[0] == r)
        K = max(0, 4 - sum(1 for c in a if c[0] == r) - sum(1 for c in seen if c[0] == r) - kp_r)
        before = len(d["hands"]["p"]) + n
        pool = max(1, 52 - len(a) - len(seen) - len(kp))
        draws = max(0, min(pool, before - len(kp)))
        need = n - kp_r
        if need <= 0:
            return 1.0
        if need > K:
            return 0.0
        total = math.comb(pool, draws)
        return sum(math.comb(K, x) * math.comb(pool - K, draws - x) for x in range(need, min(K, draws) + 1)) / float(total)

    def _dt_her_call(self, char, st, g, game, d):
        """あなたが出した札に, キャラがダウトするか. 分かっていることから本当である見込みを数え, 場の札が多いほど慎重に
        (外れたら自分が引き取るので). 眠い・不機嫌だと揺らぎと読み違いが増える (いつも正しくはない)."""
        last = d["last"]
        n = len(last["cards"])
        skill, err = self._skill(g, st)
        if not d["hands"]["p"]:
            return random.random() < 0.97                # これで上がられる: ダウトするしかない
        est = 1 - self._dt_p_honest(d, last["rank"], n)
        est = max(0.0, min(1.0, est + random.uniform(-0.3, 0.3) * (1.1 - skill)))
        call = est > 0.5 + 0.012 * len(d["pile"])
        if random.random() < err:
            call = not call                               # 眠い・不機嫌だと読み違える
        return call

    def _dt_her_play(self, char, st, g, game, d):
        """キャラが出す: 持っていれば本当に (ポーカーフェイスほど 1 枚まぜて嘘も), 無ければ嘘で. 表情の一言を返す."""
        a = d["hands"]["a"]
        r = self.DT_RANKS[d["rank"]]
        pf = self.poker_face(char)
        mine = [c for c in a if c[0] == r]
        others = [c for c in a if c[0] != r]
        cards = list(mine)
        if mine and others and len(cards) < 4 and random.random() < 0.08 + 0.15 * max(0.0, pf - 0.8):
            cards.append(random.choice(others))           # まぜて嘘
        if not mine:
            cards = random.sample(others, min(len(others), 2 if len(others) > 3 and random.random() < 0.25 else 1))
        for c in cards:
            a.remove(c)
        d["pile"] += cards
        d.setdefault("a_seen", []).extend(cards)
        d["last"] = {"who": "a", "cards": cards, "rank": r}
        d["rank"] = (d["rank"] + 1) % 13
        lie = self._dt_lie(d["last"])
        _, err = self._skill(g, st)
        tell = (random.random() < max(0.15, min(0.85, 0.55 - 0.45 * (pf - 1) + err))) if lie else (random.random() < 0.12)
        d["face"] = self._say(char, st, g, "play_tell" if tell else "play_calm", game)
        d["log"].append("%s: 「%s」を %d 枚" % (char.get("name", ""), r, len(cards)))
        d["phase"] = "p_judge"

    def _dt_end(self, cid, char, st, g, game, d, winner):
        game["over"] = "win" if winner == "p" else "lose"
        d["phase"] = "round_end"
        result = game["over"]
        line = self._line(g, result, self._ctx(char, st, datetime.now(), game))
        entry, job = self._record(cid, char, st, g, line, {}, "playing cards", result,
                                  "（%s）" % ("あなたの勝ち" if result == "win" else "あなたの負け"))
        game["_entry"], game["_job"] = entry, job
        return result

    def _doubt_move(self, cid, char, st, g, game, d, act, payload):
        p, a = d["hands"]["p"], d["hands"]["a"]
        if act == "play":
            if d["phase"] != "p_play":
                raise ValueError("今は出せません")
            idx = sorted({int(x) for x in payload.get("idx") or []})
            hand = self._doubt_view(g, game, d)["hand"]           # 画面と同じ並び
            if not 1 <= len(idx) <= 4 or any(not 0 <= i < len(hand) for i in idx):
                raise ValueError("1〜4 枚選んでください")
            cards = [hand[i] for i in idx]
            for c in cards:
                p.remove(c)
            d["pile"] += cards
            r = self.DT_RANKS[d["rank"]]
            d["last"] = {"who": "p", "cards": cards, "rank": r}
            d["rank"] = (d["rank"] + 1) % 13
            d["log"].append("あなた: 「%s」を %d 枚" % (r, len(cards)))
            d["face"] = None
            hint = None
            name = char.get("name", "")
            self._snap(g, game, "%sが考えている…" % name, w=1.0, phase="a_think")
            if self._dt_her_call(char, st, g, game, d):
                lie, hint = self._dt_resolve(char, st, g, game, d, "a")
                self._snap(g, game, "%s「ダウト！」→ %s" % (name, "嘘だった。あなたが引き取る" if lie else "本当だった。%sが引き取る" % name),
                           w=1.8, phase="a_think")
                if not p:
                    self._dt_end(cid, char, st, g, game, d, "p")
                    return hint
            else:
                if not p:
                    self._dt_end(cid, char, st, g, game, d, "p")
                    return hint
                self._snap(g, game, "%sは通した" % name, w=0.9, phase="a_think")
                kp = d.setdefault("known_p", [])        # 通した: 覚えていた札を出したのかもしれない (本当とみて, その数だけ忘れる)
                for c in [x for x in kp if x[0] == r][:len(cards)]:
                    kp.remove(c)
            self._dt_her_play(char, st, g, game, d)
            return hint or d["face"]
        if act in ("doubt", "pass"):
            if d["phase"] != "p_judge":
                raise ValueError("今は選べません")
            hint = None
            if act == "doubt":
                _, hint = self._dt_resolve(char, st, g, game, d, "p")
            if not a:
                self._dt_end(cid, char, st, g, game, d, "a")
                return hint
            d["phase"] = "p_play"
            d["face"] = None
            return hint
        raise ValueError("不明な操作です: %s" % act)

    # ================================================================== ババ抜き
    def _oldmaid_deal(self, cid, char, st, g, game):
        d = game["cd"]
        deck = CD.new_deck(jokers=1)
        p, _ = CD.remove_pairs(deck[0::2])
        a, _ = CD.remove_pairs(deck[1::2])
        pile = [{"who": "p", "cards": x} for x in self._om_gone(deck[0::2], p)] + \
            [{"who": "a", "cards": x} for x in self._om_gone(deck[1::2], a)]
        d.update(round=1, hands={"p": p, "a": a}, phase="p_draw", peek=None, log=[], result=None, pile=pile)
        return None

    @staticmethod
    def _om_label(c):
        if c == CD.JOKER:
            return "ジョーカー"
        return "%s%s" % ({"S": "♠", "H": "♥", "D": "♦", "C": "♣"}.get(c[1], c[1]), "10" if c[0] == "T" else c[0])

    @staticmethod
    def _om_gone(before, after):
        """揃って捨てた札を 2 枚ずつ ([[c1, c2], ...])."""
        rest, gone = list(after), []
        for c in before:
            if c in rest:
                rest.remove(c)
            else:
                gone.append(c)
        by = {}
        for c in gone:
            by.setdefault(c[0], []).append(c)
        return [cs[k:k + 2] for cs in by.values() for k in range(0, len(cs) - 1, 2)]

    def _oldmaid_view(self, g, game, d):
        hands = d.get("hands", {"p": [], "a": []})
        order = "A23456789TJQKX"
        return {"phase": d.get("phase"), "hand": sorted(hands["p"], key=lambda c: order.index(c[0])),
                "her_count": len(hands["a"]), "peek": d.get("peek"), "log": d.get("log", [])[-4:], "pile": d.get("pile", []),
                "her_hand": hands["a"] if game.get("over") else None, "over": game.get("over")}

    def _oldmaid_move(self, cid, char, st, g, game, d, act, payload):
        if d["phase"] != "p_draw":
            raise ValueError("今は引けません")
        a, p = d["hands"]["a"], d["hands"]["p"]
        i = int(payload.get("idx", -1))
        if not 0 <= i < len(a):
            raise ValueError("その札は選べません")
        if act == "peek":
            d["peek"] = i
            joker = a[i] == CD.JOKER
            if random.random() >= self.honesty(char, g):
                joker = not joker            # 表情でごまかす
            return self._say(char, st, g, "peek_joker" if joker else "peek_safe", game)
        if act != "draw":
            raise ValueError("不明な操作です: %s" % act)
        d["peek"] = None
        name = char.get("name", "")
        pile = d.setdefault("pile", [])
        card = a.pop(i)
        p.append(card)
        pair = [c for c in p if c != card and c[0] == card[0] and card != CD.JOKER][:1]
        self._snap(g, game, "あなた：%s を引いた%s" % (self._om_label(card), "。揃った！" if pair else ""), w=1.1,
                   phase="show", new=card, pair=pair)
        before = list(p)
        p[:], removed = CD.remove_pairs(p)
        pile += [{"who": "p", "cards": x} for x in self._om_gone(before, p)]
        d["log"].append("あなた: %s を引いた%s" % (self._om_label(card),
                                               "（ペアで捨てた）" if removed else ""))
        hint = self._say(char, st, g, "my_joker", game) if card == CD.JOKER else None
        end = self._om_check_end(cid, char, st, g, game, d)
        if end is not None or game.get("over"):
            return hint
        j = random.randrange(len(p))
        self._snap(g, game, "%sがあなたの札を引く…" % name, w=1.3, phase="show", taking=p[j])
        card = p.pop(j)
        a.append(card)
        before = list(a)
        a[:], removed = CD.remove_pairs(a)
        pile += [{"who": "a", "cards": x} for x in self._om_gone(before, a)]
        d["log"].append("%s: あなたの %s を引いた%s" % (char.get("name", ""), self._om_label(card),
                                                  "（ペアで捨てた）" if removed else ""))
        if card == CD.JOKER:
            hint = self._say(char, st, g, "her_joker", game)
        self._om_check_end(cid, char, st, g, game, d)
        return hint

    def poker_face(self, char):
        """顔に出る (<1) ↔ ポーカーフェイス (>1). 性格の traits.poker (控えめ. 無ければ 1)."""
        return float(self.app.traits(char).get("poker", 1.0))

    def honesty(self, char, g):
        """表情が本当のことを表す確率 (ババ抜きの札に指をかけたとき). ポーカーフェイスほど当てにならない (半々に近づく)."""
        base = float(g.get("hint_honesty", 0.65))
        return max(0.5, min(0.9, base - 0.25 * (self.poker_face(char) - 1)))

    def _om_check_end(self, cid, char, st, g, game, d):
        p, a = d["hands"]["p"], d["hands"]["a"]
        if p and a:
            return None
        result = "win" if not p else "lose"
        game["over"] = result
        d["phase"] = "round_end"
        line = self._line(g, result, self._ctx(char, st, datetime.now(), game))
        entry, job = self._record(cid, char, st, g, line, {}, "holding cards, joker card" if result == "win" else "", result,
                                  "（%s）" % ("あなたの勝ち" if result == "win" else "あなたの負け"))
        game["_entry"], game["_job"] = entry, job
        return result
