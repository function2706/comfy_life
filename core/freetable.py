"""フリー卓: 卓のある店 (雀荘など) に一人で行き, 知らない客・常連と同じ卓で打つ (12/05. A52 の雀荘の分).

相手キャラは座らない (キャラと打つ卓は core/games.py の卓のゲーム). 席はあなた + 店の客 3 人. 客の顔ぶれは店ごとに
ワールドで一度だけくじで決め (名前・強さ・押し引き・リーチ・鳴きの癖. 強さは見せない), 1 試合ごとにそこから 3 人が座る.
決まりは店の定義 (places.TABLES の free): 遊ぶゲーム (いまは mahjong4. ポーカールームは holdem を足す)・レートの選択肢・トップ賞.
  レート: 1,000 点あたりの円と祝儀 1 枚の円 (RATES). ノーレートは賭けなし (場代だけ).
  精算: 終わりの成績 (素点 + ウマ・オカ. 千点単位) × レート + 祝儀. ゲーム代は始めるときに払う. トップ賞ありならトップはもう 1 回分.
  祝儀 (レートありのとき): 和了の赤ドラ・裏ドラ・一発 1 枚ずつ (役満はツモ 5 枚オール / ロン 10 枚). ツモは 3 人から, ロンは振った人から.
    トビ賞: 箱を割った人は, その局の和了者に 1 枚.
  途中で抜ける (やめる・行き先を離れる・画面を長く閉じた): ラス (4 位) 扱いで精算し, 成績には「途中で抜けた」として残す.
状態は data/worlds/<id>/freetable.json: {"current": 打っている卓 (無ければ None), "pool": {店の種類: [客]}, "games": [試合の記録]}.
試合の記録から, 牌譜屋 (雀魂の統計サイト) のような成績 (順位率・和了率・放銃率・立直率・副露率・平均打点・収支など) を出す (stats).
あなたの値は作らない (WORKFLOW 3 章): 動くのはお金と時間だけ. 賭けの記録は player.json の gamble_log (相手の口出し. core/moneytalk.py).
"""
import random
import time
from datetime import datetime

from . import mj4 as MJ4
from . import places as places_mod
from . import store
from . import table as table_mod

# レート: (表示, 1,000 点あたりの円, 祝儀 1 枚の円の既定). 祝儀は始める画面で別に選べる (CHIPS. 0 = 祝儀なし)
RATES = {"none": ("ノーレート", 0, 0), "ten1": ("点1", 10, 20), "ten2": ("点2", 20, 50), "ten3": ("点3", 30, 50),
         "ten4": ("点4", 40, 100), "ten5": ("点5", 50, 100), "ten7": ("点7", 70, 200), "pin": ("点ピン", 100, 200),
         "ryanpin": ("リャンピン", 200, 500), "uupin": ("ウーピン", 500, 1000), "dekapin": ("デカピン", 1000, 2000)}
CHIPS = (0, 20, 50, 100, 200, 300, 500, 1000, 2000, 5000)
KINDS = {"mahjong4": "麻雀"}            # フリー卓で遊べるゲーム (ポーカールームのホールデムはここに足す)
NAMES = ("三浦", "小野", "宮下", "石田", "吉井", "松本", "河合", "早川", "西村", "大塚", "小池", "原田")
POOL = 8                                # 店ごとの客の顔ぶれの数
LIVE_WALL = 70
KEEP = 500                              # 残す試合の記録の数 (古いものから消す)
LAST_GAME = {"tonpu": 35, "hanchan": 70}     # 閉店までこの分を切ったら, 新しい卓は立たない (分)
YAKUMAN_CHIPS = {"tsumo": 5, "ron": 10}


def _path():
    return store.wpath("freetable.json")


def venue(pid):
    """フリー卓のある店の定義 (places.TABLES の free と, 場代). 無ければ None."""
    t = table_mod.place_table(pid)
    if not t or not t.get("free"):
        return None
    return dict(t["free"], fee=t.get("fee") or {}, needs=t.get("needs") or [])


def make_pool(rnd=random):
    """客の顔ぶれ: 強さ・癖はくじ (強さは見せない)."""
    out = []
    for nm in rnd.sample(NAMES, POOL):
        out.append({"name": "%sさん" % nm, "skill": round(rnd.uniform(0.3, 0.9), 2), "attack": round(rnd.uniform(0.2, 0.9), 2),
                    "riichi": round(rnd.uniform(0.4, 0.95), 2), "call": round(rnd.uniform(0.2, 0.8), 2)})
    return out


def chips_of(win):
    """その和了の祝儀の枚数 (赤ドラ・裏ドラ・一発. 役満は別)."""
    if win.get("yakuman"):
        return YAKUMAN_CHIPS["tsumo" if win.get("from") is None else "ron"]
    n = 0
    for name, v in win.get("yaku") or []:
        if name in ("赤ドラ", "裏ドラ"):
            n += int(v)
        elif name == "一発":
            n += 1
    return n


def hand_chips(m):
    """局の祝儀の動き (枚. 席ごと). ツモは和了者以外の全員から, ロンは振った人から. トビ賞も."""
    n = m["n"]
    moved = [0] * n
    res = m.get("result") or {}
    wins = res.get("wins") or []
    for w in wins:
        c = chips_of(w)
        if not c:
            continue
        payers = [s for s in range(n) if s != w["winner"]] if w.get("from") is None else [w["from"]]
        for s in payers:
            moved[s] -= c
            moved[w["winner"]] += c
    if wins and m.get("over") and MJ4.rules_of(m)["tobi"]:
        for s in range(n):
            if m["points"][s] < 0 and s != wins[0]["winner"]:
                moved[s] -= 1
                moved[wins[0]["winner"]] += 1
    return moved


def settle(m, rate, chips, abandoned=False, chip_yen=None):
    """精算 (席ごとの円. ゲーム代は入れない). 途中で抜けたら, あなた (席 0) はラス扱い. chip_yen: 祝儀 1 枚 (無ければレートの既定)."""
    _label, yen, chip0 = RATES[rate]
    chip_yen = chip0 if chip_yen is None else int(chip_yen)
    scores = MJ4.final_scores(m)
    if abandoned:
        r = MJ4.rules_of(m)
        back = MJ4.TARGET if r["oka"] else MJ4.START_POINTS
        hi = MJ4.UMA.get(r["uma"], (0, 0))[1]
        scores[0] = round((min(m["points"][0], back) - back) / 1000.0 - hi, 1)
    return [int(round(scores[s] * yen)) + chips[s] * chip_yen for s in range(m["n"])], scores


class FreeTable:
    def __init__(self, app):
        self.app = app
        self._d = None
        self._wid = None

    # ------------------------------------------------------------------ 保存
    def data(self):
        if self._d is None or self._wid != store.WORLD:
            self._d = store.load(_path(), None) or {}
            self._wid = store.WORLD
            self._d.setdefault("current", None)
            self._d.setdefault("pool", {})
            self._d.setdefault("games", [])
        return self._d

    def save(self):
        store.save(_path(), self.data())

    def current(self):
        return self.data().get("current")

    def pool(self, pid):
        kind = places_mod.kind_of(pid)
        d = self.data()
        if not d["pool"].get(kind):
            d["pool"][kind] = make_pool()
            self.save()
        return d["pool"][kind]

    # ------------------------------------------------------------------ いまの場所
    def here(self, now=None):
        """一人で外出していて, フリー卓のある店に着いている → その店の id. そうでなければ (None, 理由)."""
        app = self.app
        now = now or time.time()
        p = app.presence.rec()
        sl = p.get("solo") or {}
        if p.get("mode") != "out" or sl.get("kind") != "out":
            return None, "一人で出かけて、雀荘に着いてから"
        if p.get("travel"):
            return None, "着いてから"
        pl = p.get("place")
        if not venue(pl):
            return None, "フリー卓のある店（雀荘）で"
        if app.bonds.company(now):
            return None, "誰かといるときは、その人と打つ卓で（ゲームのタブ）"
        return pl, None

    def offer(self, now=None):
        """始める画面 (店に着いていて, 打っていないとき)."""
        now = now or time.time()
        if self.current():
            return None
        pl, _why = self.here(now)
        if not pl:
            return None
        v = venue(pl)
        last = self.app.settings.get("free_table") or {}
        why = self.start_why(pl, None, now)
        return {"place": pl, "label": self.app.places.label(pl), "game": v["game"], "game_label": KINDS.get(v["game"], ""),
                "rates": [{"id": k, "label": RATES[k][0], "yen": RATES[k][1], "chip": RATES[k][2]} for k in v["rates"]],
                "chips": list(CHIPS),
                "fee": v["fee"], "top_prize": bool(v.get("top_prize")),
                "lengths": [{"id": k, "label": x[0]} for k, x in MJ4.LENGTH.items()],
                "rules": [{"id": k, "label": lb, "choices": [{"id": c, "label": cl} for c, cl in ch]} for k, lb, ch in MJ4.RULE_CHOICES],
                "last": {"length": last.get("length") if last.get("length") in MJ4.LENGTH else "hanchan",
                         "rate": last.get("rate") if last.get("rate") in v["rates"] else v["rates"][0],
                         "chip": last.get("chip") if last.get("chip") in CHIPS else None,
                         "rules": MJ4.norm_rules(last.get("rules"))},
                "why": why}

    def need(self, v, length, rate, chip=None):
        """始めるのに要る持ち合わせ (ゲーム代・トップ賞と, 大きく負けたときの払い)."""
        fee = int(v["fee"].get(length, 0))
        _l, yen, chip0 = RATES[rate]
        chip = chip0 if chip is None else chip
        return fee * (2 if v.get("top_prize") else 1) + yen * 80 + chip * 20

    def start_why(self, pl, length, now):
        """いま卓に着けない理由 (閉店間際). length が None なら短い方で見る."""
        o = places_mod.open_state(places_mod.kind_of(pl), datetime.fromtimestamp(now))
        if not o["open"]:
            return "閉まっています"
        mins = LAST_GAME.get(length) or min(LAST_GAME.values())
        if o["until"] and o["until"] - now < mins * 60:
            return "閉店が近いので、新しい卓は立ちません"
        return None

    # ------------------------------------------------------------------ 始める・打つ・やめる
    def start(self, opts):
        app = self.app
        opts = opts or {}
        now = time.time()
        with app.lock:
            if self.current():
                raise ValueError("もう卓に着いています")
            pl, why = self.here(now)
            if not pl:
                raise ValueError("フリー卓は%s" % why)
            v = venue(pl)
            length = opts.get("length") or "hanchan"
            if length not in MJ4.LENGTH:
                raise ValueError("東風戦か半荘を選んでください")
            rate = opts.get("rate") or v["rates"][0]
            if rate not in v["rates"]:
                raise ValueError("レートを選んでください")
            why = self.start_why(pl, length, now)
            if why:
                raise ValueError(why)
            chip = RATES[rate][2] if opts.get("chip") in (None, "") else opts.get("chip")
            try:
                chip = int(chip)
            except (TypeError, ValueError):
                chip = -1
            if chip not in CHIPS:
                raise ValueError("祝儀の額を選んでください")
            if not RATES[rate][1]:
                chip = 0                                  # ノーレートは賭けなし
            fee = int(v["fee"].get(length, 0))
            money = int(app.life.player_state()["money"])
            need = self.need(v, length, rate, chip)
            if money < need:
                raise ValueError("持ち合わせが足りません（%sの%sは %s円ほど要ります）" % (RATES[rate][0], MJ4.LENGTH[length][0], format(need, ",")))
            rules = MJ4.norm_rules(opts.get("rules"))
            app.settings["free_table"] = {"length": length, "rate": rate, "chip": opts.get("chip") if opts.get("chip") in CHIPS else None,
                                          "rules": rules}      # 次の初期値
            store.save_settings(app.settings)
            seats = [{"who": "you"}]
            for r in random.sample(self.pool(pl), 3):
                s = table_mod.npc_from(r)
                s["call"] = float(r.get("call", 0.5))
                seats.append(s)
            m = MJ4.new_match(4, length, rules=rules)
            game = {"kind": v["game"], "place": pl, "rate": rate, "chip": chip, "length": length, "fee": fee, "top_prize": bool(v.get("top_prize")),
                    "t": now, "table": {"seats": seats, "mode": "real", "place": pl, "cpu": None}, "mj4": m, "over": None,
                    "counted": [], "acc": {}, "chips": [0] * 4}
            if fee:
                app.life.move(None, dp=-fee, cat="fun", note="%sのゲーム代" % app.places.label(pl))
            MJ4.start_hand(m, LIVE_WALL)
            MJ4.begin_steps(m)
            self.data()["current"] = game
            self._run(game)
            self.save()
            return {"entry": None, "job": None}

    def _ai(self, game):
        seats = game["table"]["seats"]

        def ai(seat):
            s = seats[seat]
            return {"err": float(s.get("err", 0.08)), "attack": float(s.get("attack", 0.5)), "riichi": float(s.get("riichi", 0.7)),
                    "call": float(s.get("call", 0.5))}
        return ai

    def _run(self, game):
        m = game["mj4"]
        MJ4.run(m, self._ai(game))
        m["events"] = []
        if m["phase"] == "hand_end" and m["hand_no"] not in game["counted"]:
            self._count_hand(game)
        if m["phase"] == "hand_end" and m.get("over") and not game.get("over"):
            self._finish(game)

    def _count_hand(self, game):
        """局の終わり: あなたの成績の数 (和了・放銃・リーチ・副露・流局) と祝儀."""
        m = game["mj4"]
        game["counted"] = (game["counted"] + [m["hand_no"]])[-8:]
        a = game["acc"]
        res = m.get("result") or {}
        wins = res.get("wins") or []

        def inc(k, v=1):
            a[k] = a.get(k, 0) + v
        inc("hands")
        riichi = bool(m["riichi"][0])
        called = any(md["type"] != "ankan" for md in (m.get("melds") or [[]])[0])
        if riichi:
            inc("riichi")
        if called:
            inc("calls")
        for w in wins:
            if w["winner"] == 0:
                inc("wins")
                inc("win_pts", int(w.get("points") or 0))
                if w.get("from") is None:
                    inc("tsumo")
                if not riichi and not called:
                    inc("dama")
                if w.get("yakuman"):
                    inc("yakuman")
            elif w.get("from") == 0:
                inc("deal_in")
                inc("deal_pts", -int(res["moved"][0]) if len(wins) == 1 else int(w.get("points") or 0))
        if not wins:
            inc("draws")
            if (res.get("tenpai") or [False])[0]:
                inc("draw_tenpai")
        if game.get("chip"):
            ch = hand_chips(m)
            game["chips"] = [game["chips"][i] + ch[i] for i in range(4)]

    def _finish(self, game, abandoned=False):
        """試合の終わり (途中で抜けたときも): 精算・記録."""
        app = self.app
        m = game["mj4"]
        now = time.time()
        if not abandoned:
            rk = MJ4.ranks(m)
            m["points"][rk.index(1)] += MJ4.RIICHI_COST * m["sticks"]
            m["sticks"] = 0
        rk = MJ4.ranks(m)
        money, scores = settle(m, game["rate"], game["chips"], abandoned, game.get("chip", 0))
        rank = 4 if abandoned else rk[0]
        label = app.places.label(game["place"])
        rate_label = RATES[game["rate"]][0]
        net = money[0]
        pay = net
        ps = app.life.player_state()
        if net < 0 and -net > int(ps["money"]):
            pay = -int(ps["money"])                     # 持ち合わせを超えた分は払えなかった (店に借りを残す体. まれ)
        if pay:
            app.life.move(None, dp=pay, cat="fun", note="%sの勝ち負け（%s）" % (label, rate_label))
        top_fee = game["fee"] if game["top_prize"] and rank == 1 else 0
        if top_fee:
            app.life.move(None, dp=-min(top_fee, int(app.life.player_state()["money"])), cat="fun", note="%sのトップ賞" % label)
        if RATES[game["rate"]][1]:
            ps = app.life.player_state()
            ps["gamble_log"] = ((ps.get("gamble_log") or []) + [{"t": now, "net": net - top_fee - game["fee"], "rate": game["rate"]}])[-40:]
            app.life.save_player()
        rec = {"t": now, "t0": game["t"], "place": game["place"], "kind": game["kind"], "length": game["length"], "rate": game["rate"],
               "chip_yen": game.get("chip", 0), "rank": rank, "points": m["points"][0], "score": scores[0], "money": net, "short": net - pay, "chips": game["chips"][0],
               "fee": game["fee"] + top_fee, "abandoned": abandoned, "tobi": m["points"][0] < 0,
               "opps": [s["name"] for s in game["table"]["seats"][1:]]}
        rec.update(game["acc"])
        d = self.data()
        d["games"] = (d["games"] + [rec])[-KEEP:]
        m["final"] = {"ranks": rk, "points": list(m["points"]), "scores": scores}
        game["settle"] = {"money": money, "chips": game["chips"], "chip": game.get("chip", 0), "rate": rate_label, "fee": game["fee"], "top_fee": top_fee,
                          "short": net - pay, "abandoned": abandoned}
        game["over"] = "done"
        app.solo.note("out", "%sで%s（%s）を打った: %s" % (label, MJ4.LENGTH[game["length"]][0], rate_label, self.rec_text(rec)), now)
        return rec

    @staticmethod
    def rec_text(rec):
        s = "途中で抜けた（ラス扱い）" if rec.get("abandoned") else "%d 位・%s 点" % (rec["rank"], format(rec["points"], ","))
        if rec["rate"] != "none":
            s += "・収支 %s%s円" % ("+" if rec["money"] > 0 else "", format(rec["money"], ","))
        return s

    def move(self, payload):
        app = self.app
        payload = payload or {}
        with app.lock:
            game = self.current()
            if not game:
                raise ValueError("卓に着いていません")
            m = game["mj4"]
            MJ4.begin_steps(m)
            if payload.get("act") == "next" and m["phase"] == "hand_end" and game.get("over"):
                self.data()["current"] = None
                self.save()
                return {"entry": None, "job": None, "ended": "closed"}
            from .games import mj4_player_act
            mj4_player_act(m, payload, LIVE_WALL)
            self._run(game)
            self.save()
            return {"entry": None, "job": None, "hint": None, "ended": None}

    def quit(self):
        """やめる: 決着後なら閉じるだけ. 途中ならラス扱いで抜ける."""
        with self.app.lock:
            game = self.current()
            if not game:
                return {"entry": None, "job": None}
            ended = "closed" if game.get("over") else "quit"
            if not game.get("over"):
                self._finish(game, abandoned=True)
            self.data()["current"] = None
            self.save()
            return {"entry": None, "job": None, "ended": ended}

    def leave(self):
        """店を離れることになった (画面を長く閉じていた など): 打っている途中ならラス扱いで抜ける. 文を返す."""
        game = self.current()
        if not game:
            return None
        rec = None if game.get("over") else self._finish(game, abandoned=True)
        self.data()["current"] = None
        self.save()
        return "（%sの卓を途中で抜けた: %s）" % (self.app.places.label(game["place"]), self.rec_text(rec)) if rec else None

    def check(self, now=None):
        """卓に着いたまま店を離れた (帰った・話しかけられて一人の時間が終わった など) → ラス扱いで抜けたことに. 何かあれば文を返す."""
        game = self.current()
        if not game:
            return None
        if game.get("over"):
            pl, _ = self.here(now)
            if pl != game["place"]:
                self.data()["current"] = None
                self.save()
            return None
        pl, _ = self.here(now)
        if pl == game["place"]:
            return None
        return self.leave()

    def busy(self):
        """打っている途中 (決着していない) なら, その表示."""
        game = self.current()
        if game and not game.get("over"):
            return "%sの対局" % self.app.places.label(game["place"])
        return None

    def played(self, place, since, until):
        """その行き先で, その間に打った試合の記録 (一人の外出の結果に)."""
        return [g for g in self.data()["games"] if g["place"] == place and since - 60 <= g["t0"] and g["t"] <= until + 60]

    # ------------------------------------------------------------------ 画面
    def game_view(self):
        game = self.current()
        if not game:
            return None
        mv = self.app.games._mj4_view(game, {})
        if mv is None:
            return None
        mv["free"] = True
        mv["settle"] = game.get("settle")
        mv["rate"] = RATES[game["rate"]][0] + ("・祝儀 %s円" % format(game["chip"], ",") if game.get("chip") else "")
        label = self.app.places.label(game["place"])
        return {"kind": game["kind"], "name": "%sのフリー卓（%s）" % (label, RATES[game["rate"]][0]), "mj4": mv, "free": True}

    def view(self, now=None):
        try:
            return {"current": self.game_view(), "offer": self.offer(now), "has_stats": bool(self.data()["games"]),
                    "n_games": len(self.data()["games"])}
        except Exception as e:        # 画面の一部. 壊れたデータで全体を止めない
            self.app.trace.add("free_table", "表示できない", None, time.time(), err=str(e))
            return {"current": None, "offer": None, "has_stats": False}

    # ------------------------------------------------------------------ 成績 (牌譜屋のような)
    def stats(self, length=None, rate=None):
        """あなたの成績. length: tonpu / hanchan / None (全部). rate: レートの id / "bet" (レートあり) / None."""
        gs = [g for g in self.data()["games"] if g.get("kind", "mahjong4") == "mahjong4"
              and (not length or g["length"] == length)
              and (not rate or (g["rate"] != "none" if rate == "bet" else g["rate"] == rate))]
        full = [g for g in gs if not g.get("abandoned")]
        n = len(full)

        def tot(k, src=None):
            return sum(int(g.get(k) or 0) for g in (gs if src is None else src))
        hands = tot("hands")

        def pct(a, b):
            return round(100.0 * a / b, 1) if b else None
        ranks = [g["rank"] for g in full]
        wins, deal = tot("wins"), tot("deal_in")
        out = {"games": n, "abandoned": len(gs) - n, "hands": hands,
               "rank_rate": [pct(ranks.count(r), n) for r in (1, 2, 3, 4)],
               "avg_rank": round(sum(ranks) / float(n), 2) if n else None,
               "tobi": pct(sum(1 for g in full if g.get("tobi")), n),
               "win": pct(wins, hands), "deal_in": pct(deal, hands), "tsumo": pct(tot("tsumo"), wins),
               "dama": pct(tot("dama"), wins), "riichi": pct(tot("riichi"), hands), "call": pct(tot("calls"), hands),
               "draw": pct(tot("draws"), hands), "draw_tenpai": pct(tot("draw_tenpai"), tot("draws")),
               "avg_win": int(round(tot("win_pts") / float(wins))) if wins else None,
               "avg_deal": int(round(tot("deal_pts") / float(deal))) if deal else None,
               "yakuman": tot("yakuman"), "score": round(sum(float(g.get("score") or 0) for g in gs), 1),
               "money": tot("money"), "chips": tot("chips"), "fee": tot("fee"),
               "recent": [{"rank": g["rank"], "abandoned": bool(g.get("abandoned")), "t": g["t"]} for g in gs[-30:]],
               "best": max((g["points"] for g in full), default=None)}
        out["net"] = out["money"] - out["fee"]
        return out

    def stats_view(self, length=None, rate=None):
        return {"stats": self.stats(length or None, rate or None),
                "games": [dict(g, rate_label=RATES.get(g["rate"], ("",))[0], length_label=MJ4.LENGTH.get(g["length"], ("",))[0],
                               place_label=self.app.places.label(g["place"])) for g in self.data()["games"][-20:]][::-1],
                "lengths": [{"id": k, "label": x[0]} for k, x in MJ4.LENGTH.items()],
                "rates": [{"id": k, "label": x[0]} for k, x in RATES.items()]}
