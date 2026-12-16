"""店での飲食 (S75 = A70): 入るまで待つ → 注文 → 出てくるまで待つ → 食べる → 会計.

以前は店に着いた瞬間に食べ終わっていた (一緒の外食は献立もくじ). 現実性の公理に寄せて, 段を踏む.
- 記録はあなたの側に 1 つ (presence の "dine"). 一人の外食も, 誰かとの外食 (with = 相手の id) も同じ形.
  stage: seat (入るまで待つ) / order (注文を選ぶ) / food (出てくるまで) / eat (食べている). next: その段が終わる時刻.
- 入るまでの待ちは, 店の人の多さ (places の crowd. 時間帯 × 支店) から. 食事どきほど待ちやすく, 長い.
  待たされた相手の機嫌は, 性格 (hurt の mood)・空腹・疲れで揺れる (一律にしない).
- 注文: あなたは画面で選ぶ (「おまかせ」「同じもの」もある). 選ばないまま ORDER_MAX たてば おまかせ (閉じていた間も).
  相手は自分の好み (core/taste.py の系統の好き嫌い) とお腹の具合で選ぶ.
- 出てくるまで: 品ごとの時間 (body.MENU_INFO) × 混み具合. 食べる時間はお腹にたまる量から.
- 食べ終えたら, あなたの食事の記録・お腹, 相手のお腹 (以前は着いた時点で効いていた分), 会計 (費用の分担 plan の割合で, 実際の値段).
  食べる前に出たら: 注文前なら何も払わない. 注文したあとなら料理の代金は払う. 食べている途中なら, 食べた分だけ (3 割以上で).
- 一緒の外食では, 段ごとにお出かけの一時シーン (override) の名前と絵の語を変える. 絵を作るのは, 着いたとき (engine) と料理が来たとき.
- 一人の外食の途中は, ほかの一人のことは始められない (engine.doing_now. 「店を出る」でやめる).
"""
import random
import time
from datetime import datetime

from . import body as body_mod
from . import places as places_mod
from . import taste as taste_mod
from . import alcohol as alc_mod

ORDER_MAX = 12 * 60        # 注文を選ばないまま, この秒数たてば おまかせ
SEAT_MAX = 35              # 入るまでの待ちの上限 (分)
EAT_PART = 0.3             # 食べている途中で出たとき, この割合より食べていれば, 食べた分だけ食事にする
STAGE_LABEL = {"seat": "店に入るのを待っている", "order": "メニューを選んでいる", "food": "料理を待っている"}
STAGE_POS = {"seat": "waiting in line, standing, shop entrance", "order": "sitting at table, holding menu, reading menu",
             "food": "sitting at table, chatting, glass of water", "eat": "eating, food on table"}
# 相手のひと言 (性格プリセットで差し替え. core/keys.py)
LINES = {"dine.wait": "混んでますね。少し待ちましょうか。",
         "dine.wait_bad": "けっこう待ちましたね……。お腹がすいてきちゃいました。",
         "dine.order": "{fp}は{dish}にします。",
         "dine.served": "来ましたね。いただきます。",
         "dine.done_good": "おいしかったです。ここ、また来たいですね。",
         "dine.done_ok": "ごちそうさまでした。お腹いっぱいです。"}
SCENE_LABEL = {"dine.wait": "店が混んでいて、入るまで待つことになった",
               "dine.wait_bad": "入るまで長く待たされて、少し不機嫌（席に着いたとき）",
               "dine.order": "自分の注文を言う（{dish} = 頼んだもの）",
               "dine.served": "料理が来た",
               "dine.done_good": "食べ終えて、おいしかった（好みの系統だった）",
               "dine.done_ok": "食べ終えた（ふつう）"}


def _clip(x, lo, hi):
    return max(lo, min(hi, x))


class Dine:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ 記録
    def rec(self):
        return self.app.presence.rec().get("dine")

    def _save(self):
        self.app.presence.save()

    def solo_now(self):
        """一人の外食の途中なら, その記録 (ほかの一人のことは始められない). 無ければ None."""
        d = self.rec()
        return d if d and not d.get("with") else None

    # ------------------------------------------------------------------ 時間の見積もり
    def crowd(self, place, t):
        pl = places_mod.PLACES.get(place) or {}
        ph = self.app.phase_at(datetime.fromtimestamp(t)).get("id", "noon")
        return float((pl.get("crowd") or {}).get(ph, 0.8))

    def seat_wait(self, place, t):
        """入るまでに待つ分 (0 ならすぐ入れる). 人の多い時間帯ほど待ちやすく, 長い."""
        c = self.crowd(place, t)
        if random.random() >= _clip((c - 0.5) / 1.1, 0.0, 0.85):
            return 0.0
        return round(min(SEAT_MAX, random.uniform(3.0, 8.0 + 18.0 * max(0.0, c - 0.5))), 1)

    def wait_word(self, place, t):
        """店の前から見た混み具合 (画面に出す. 行列は外から見える)."""
        c = self.crowd(place, t)
        return "行列ができている" if c >= 1.25 else "少し並んでいる" if c >= 0.95 else "すいていそう"

    def _menu(self, place, t):
        return self.app.body.menu(place, t, any_time=True)

    @staticmethod
    def _item(m):
        info = body_mod.MENU_INFO.get(m["id"], ("yo", 10))
        return {"id": m["id"], "name": m["name"], "price": int(round(m["price"] * random.uniform(0.95, 1.08) / 10.0)) * 10,
                "nutri": m["nutri"], "full": m["full"], "genre": info[0], "serve": info[1]}

    def _serve_min(self, d, t):
        items = [x for x in (d.get("me"), d.get("her")) if x]
        base = max(x["serve"] for x in items) if items else 10
        return round(base * random.uniform(0.8, 1.3) * (1.0 + 0.3 * max(0.0, self.crowd(d["place"], t) - 1.0)), 1)

    @staticmethod
    def _eat_min(d):
        items = [x for x in (d.get("me"), d.get("her")) if x]
        full = max(x["full"] for x in items) if items else 30
        return round((8.0 + 0.3 * full) * random.uniform(0.85, 1.2), 1)

    # ------------------------------------------------------------------ 相手の注文
    def pick_for(self, char, st, place, t):
        """相手が自分で選ぶ: 系統の好き嫌い + お腹の具合 (すいていればしっかりしたもの) + 揺らぎ."""
        menu = self._menu(place, t)
        if not menu:
            return None
        g = taste_mod.prefs(char)["genre"]
        hungry = (50.0 - float(st["params"].get("satiety", 60))) / 50.0
        def score(m):
            info = body_mod.MENU_INFO.get(m["id"], ("yo", 10))
            return g.get(info[0], 0.0) + hungry * (m["full"] - 40) / 40.0 + random.gauss(0.0, 0.35)
        return self._item(max(menu, key=score))

    # ------------------------------------------------------------------ 始める
    def start(self, place, cid=None, now=None, plan=None, her_eff=None, aname="", ledger="eatout", pre=None):
        """店に着いた (一人: 「店に入る」/ 一緒: engine が着いたときに). 書き添える文を返す."""
        app = self.app
        now = now or time.time()
        if self.rec():
            self.finish_now(now)
        if not self._menu(place, now):
            return ""
        w = self.seat_wait(place, now)
        d = {"place": place, "with": cid, "stage": "seat", "t0": now, "t": now, "next": now + w * 60, "wait": w,
             "me": None, "her": None, "plan": plan, "her_eff": her_eff or {}, "aname": aname, "ledger": ledger}
        if pre:
            m = next((x for x in self._menu(place, now) if x["id"] == pre), None)
            d["me"] = self._item(m) if m else None
        if cid:
            ov = app.state(cid).get("override") or {}
            d["ov0"] = {"label": ov.get("label", ""), "pos": ov.get("pos", ""), "until": ov.get("until", now)}
        app.presence.rec()["dine"] = d
        lab = app.places.label(place)
        if w > 0:
            text = "（%sは混んでいて、入るまで%d分ほど待つことになった）" % (lab, max(1, round(w)))
            if cid:                            # 着いたときの記録の文に足すので, {fp} / {call} はここで置き換える
                char, st = app.chars[cid], app.state(cid)
                dt = datetime.fromtimestamp(now)
                text += "\n「%s」" % app.format_text(self._line(char, "dine.wait"), char, app.scene_at(char, st, dt), dt)
        else:
            text = "（%sにはすぐ入れた）" % lab
        self._stage_ov(d, now)
        self._save()
        if not cid:
            app.solo.note("meal", text.strip("（）"), now)
        self.tick(now, quiet=True)             # 待ちが無ければ, そのまま注文の段へ
        return text

    def enter(self, pre=None, now=None):
        """一人で店に入る (「食べる」の外食). pre: 先に決めた品 (無ければ, 入ってから選ぶ)."""
        app = self.app
        now = now or time.time()
        place = app.body.here(now)
        if place not in body_mod.EAT_OUT_PLACES:
            raise ValueError("ここには食べるところがありません")
        if not app.body.menu(place, now):
            raise ValueError("ここでは食べられません（閉まっているか、メニューにありません）")
        if app.out_with(now):
            raise ValueError("誰かと一緒のときは、「ご飯を食べに行く」で一緒に入ります")
        if self.rec():
            raise ValueError("もう店に入っています")
        why = app.blocked("solo")
        if why:
            raise ValueError(why)
        text = self.start(place, None, now, pre=pre)
        return {"text": text.strip("（）"), "dine": self.view(now)}

    # ------------------------------------------------------------------ 注文
    def order(self, mid=None, now=None, how="pick", drink=None):
        """あなたの注文. how: pick (mid を選ぶ) / auto (おまかせ) / same (相手と同じもの)."""
        app = self.app
        now = now or time.time()
        d = self.rec()
        if not d or d["stage"] != "order":
            raise ValueError("いまは注文するところではありません")
        menu = self._menu(d["place"], now)
        if how == "same" and d.get("her"):
            m = next((x for x in menu if x["id"] == d["her"]["id"]), None)
        elif how == "auto":
            m = random.choice(menu[:2])
        else:
            m = next((x for x in menu if x["id"] == mid), None)
        if not m:
            raise ValueError("メニューにありません")
        # お酒: 1 杯 (id) でも複数杯 (id の一覧) でも頼める. レストランは一人 2 杯まで (設計 A80).
        # 居酒屋・バーも画面の上限 (drink_max = 4) と同じだけに限る (画面で押せる = 本当にできる)
        drinks = []
        if drink:
            if places_mod.kind_of(d["place"]) not in alc_mod.DRINK_PLACES:
                raise ValueError("ここではお酒は頼めません")
            ids = drink if isinstance(drink, (list, tuple)) else [drink]
            ids = [x for x in ids if x]
            dmax = alc_mod.RESTAURANT_MAX if places_mod.kind_of(d["place"]) == "restaurant" else 4
            if len(ids) > dmax:
                raise ValueError("ここで頼めるお酒は%d杯までです" % dmax)
            for did in ids:
                dd = alc_mod.shop_drink(did)
                if not dd:
                    raise ValueError("お酒のメニューにありません")
                drinks.append({"id": dd[0], "name": dd[1], "price": dd[2], "grams": dd[3], "kind": dd[4]})
        if not d.get("with") and (m["price"] + sum(x["price"] for x in drinks)) * 1.08 > app.life.player_state()["money"]:
            raise ValueError("お金が足りません（%s円前後）" % format(m["price"] + sum(x["price"] for x in drinks), ","))
        d["me"] = self._item(m)
        d["auto"] = how == "auto"
        if drinks:
            d["me_drinks"] = drinks
            d["me_drink"] = drinks[0]
        self._to_food(d, now)
        self._save()
        return {"text": "%sを頼んだ" % d["me"]["name"], "dine": self.view(now)}

    def recommend(self, kind, now=None):
        """相手が料理を選んだあと、合いそうなお酒を勧める (S95). 受けるかは好き度とそのときの酔い具合しだい."""
        app = self.app
        now = now or time.time()
        d = self.rec()
        if not d or d["stage"] != "order" or not d.get("with") or not d.get("her"):
            raise ValueError("いまは勧められません")
        if places_mod.kind_of(d["place"]) not in alc_mod.DRINK_PLACES:
            raise ValueError("ここではお酒を頼めません")
        if d.get("rec_done"):
            raise ValueError("もう勧めました")
        dd = next((x for x in alc_mod.SHOP_DRINKS if x[4] == kind and x[0] != "softdrink"), None)
        if not dd:
            raise ValueError("お酒のメニューにありません")
        cid = d["with"]
        char, st = app.chars[cid], app.state(cid)
        d["rec_done"] = True
        if kind == "nonalcohol":
            ok = True                     # ノンアルなら飲まない人・20歳未満でも受けられる
        elif not alc_mod.can_drink(app, char, st):
            ok = False
        else:
            like = alc_mod.profile(app, char, st).get("like")
            stage = alc_mod.her_stage(app, char, st, now)
            p = {"like": 0.75, "social": 0.45}.get(like, 0.0) - 0.18 * stage
            if alc_mod.profile(app, char, st).get("fav") == kind:
                p += 0.15
            if float(st["params"].get("satiety", 50)) > 85:
                p -= 0.2
            ok = random.random() < max(0.0, min(0.95, p))
        if ok:
            d["her_drink"] = {"id": dd[0], "name": dd[1], "price": dd[2], "grams": dd[3], "kind": dd[4],
                              "recommended": True}
        line = alc_mod.line(app, char, "alc.recommend_yes" if ok else "alc.recommend_no")
        e = app.note_entry(char, st, now, "_dine_recommend", "お酒を勧めた", "🍺",
                           "（%sには%sが合いそうだと勧めた）\n「%s」" % (d["her"]["name"], alc_mod.KIND_LABEL[kind], line))
        app.save_state(cid)
        self._save()
        return {"ok": ok, "text": line, "entry": e, "dine": self.view(now)}

    def _to_food(self, d, t):
        d["stage"], d["t"] = "food", t
        d["next"] = t + self._serve_min(d, t) * 60
        self._stage_ov(d, t)

    # ------------------------------------------------------------------ 時間で進める
    def tick(self, now=None, quiet=False):
        """段を時刻で進める (心拍のたび. 閉じていた間も時刻で). 知らせの並び [{text, entry}] を返す (無ければ空)."""
        app = self.app
        now = now or time.time()
        d = self.rec()
        if not d:
            return []
        gone = self._gone(d, now)
        if gone:
            return [self.leave(now, why=gone)]
        out = []
        for _ in range(8):
            d = self.rec()
            if not d:
                break
            st = d["stage"]
            if st == "seat" and now >= d["next"]:
                out += self._seated(d, d["next"])
            elif st == "order" and not d.get("me") and now >= d["t"] + ORDER_MAX:
                m = random.choice(self._menu(d["place"], d["t"] + ORDER_MAX)[:2])
                d["me"], d["auto"] = self._item(m), True
                self._to_food(d, d["t"] + ORDER_MAX)
            elif st == "order" and d.get("me"):
                self._to_food(d, d["t"])
            elif st == "food" and now >= d["next"]:
                out += self._served(d, d["next"])
            elif st == "eat" and now >= d["next"]:
                out.append(self._done(d, d["next"]))
            else:
                break
        self._save()
        return [] if quiet else [x for x in out if x]

    def _gone(self, d, now):
        """店にもういない (移動した・相手と別れた) なら, その理由. いれば None."""
        app = self.app
        if d.get("with"):
            cid = d["with"]
            if cid not in app.chars or cid not in app.bonds.company(now):
                return "apart"
            ov = app.state(cid).get("override") or {}
            if not ov.get("outing") or ov.get("place") != d["place"] or app.outing_trip(app.state(cid), now):
                return "moved"
            return None
        if app.presence.rec().get("mode") != "out" or app.geo.moving(now) or app.geo.where(now) != d["place"]:
            return "moved"
        return None

    def _seated(self, d, t):
        """席に着いた: 待たされた相手の機嫌・相手の注文. 注文の段へ."""
        app = self.app
        d["stage"], d["t"] = "order", t
        out = []
        cid = d.get("with")
        if cid:
            char, st = app.chars[cid], app.state(cid)
            text = []
            if d.get("wait", 0) >= 5:
                pm = st["params"]
                hurt = float((app.traits(char).get("hurt") or {}).get("mood", 1.0))
                s = d["wait"] / 20.0 * hurt * (1.0 + 0.6 * (float(pm.get("satiety", 60)) < 40) + 0.4 * (float(pm.get("energy", 60)) < 35)) \
                    * random.uniform(0.4, 1.4)
                if s > 0.35:
                    app.apply_effects(st, {"mood": -min(8.0, 4.0 * s)}, t)
                if s > 0.8:
                    text.append("「%s」" % self._line(char, "dine.wait_bad"))
            d["her"] = self.pick_for(char, st, d["place"], t)
            if places_mod.kind_of(d["place"]) in alc_mod.DRINK_PLACES:
                dd = alc_mod.her_shop_drink(app, char, st, d["place"], t)
                d["her_drink"] = {"id": dd[0], "name": dd[1], "price": dd[2], "grams": dd[3], "kind": dd[4]}
            if d["her"]:
                text.append("「%s」" % self._line(char, "dine.order").replace("{dish}", d["her"]["name"]))
            self._stage_ov(d, t)
            e = app.note_entry(char, st, t, "_dine_order", "注文", "📋", "\n".join(text))
            app.save_state(cid)
            out.append({"text": None, "entry": e})
        return out

    def _served(self, d, t):
        """料理が来た: 食べる段へ (一緒なら, 相手のひと言と絵)."""
        app = self.app
        d["stage"], d["t"] = "eat", t
        d["eat_min"] = self._eat_min(d)
        d["next"] = t + d["eat_min"] * 60
        self._stage_ov(d, t)
        # 食べている間に, 二人ともお腹に少しずつ入る (家の食事と同じ記録. 店を出たら, そこまでの分. _close)
        if d.get("me"):
            m = d["me"]
            app.body.fill_start(t, d["next"], {"full": m["full"], "nutri": dict(m["nutri"])}, "dine")
        cid = d.get("with")
        if cid and d.get("her") and cid in app.chars:
            g = {"satiety": round(d["her"]["full"] * 0.75, 1)}
            if "hydration" in d.get("her_eff", {}):
                g["hydration"] = float(d["her_eff"]["hydration"])
            app.her_fill(app.state(cid), g, t, d["next"], "dine")
        # お酒 (S86): 料理が来たときに飲む. 乾杯のひと言もここで
        me_drinks = d.get("me_drinks") or ([d["me_drink"]] if d.get("me_drink") else [])
        if me_drinks and d.get("me"):
            for kind in dict.fromkeys(x["kind"] for x in me_drinks):   # 同じ食事で 1 種類 1 観測 (二重に入れない)
                alc_mod.observe_pair(app, d["me"]["genre"], kind, t)
        if me_drinks:
            alc_mod.add_player(app, sum(x["grams"] for x in me_drinks), t)
            for kind in dict.fromkeys(x["kind"] for x in me_drinks):
                alc_mod.note_player_drink(app, kind, t, alone=not d.get("with"))
        toast = ""
        if cid and d.get("her_drink") and cid in app.chars:
            char0, st0 = app.chars[cid], app.state(cid)
            if d["her_drink"]["grams"] > 0:
                alc_mod.add_her(app, char0, st0, d["her_drink"]["grams"], t)
                if alc_mod.profile(app, char0, st0).get("fav") == d["her_drink"]["kind"]:
                    app.apply_effects(st0, {"mood": 2}, t)
                alc_mod.apply_habit(app, char0, st0, t)   # 酒癖の振れ幅 (判定へ)
            toast = alc_mod.line(app, char0, "alc.toast")
            if d.get("her"):                    # ペアリングの項と教わる場面 (S95)
                term = alc_mod.pair_term(app, char0, st0, d["her"]["genre"], d["her_drink"]["kind"], t,
                                         her_satiety=float(st0["params"].get("satiety", 50)))
                if term:
                    app.apply_effects(st0, {"mood": 4.0 * term}, t)
                if d["her_drink"].get("recommended") and term >= 0.25:
                    toast += "\n「%s」" % alc_mod.line(app, char0, "alc.pair_good")
                elif d["her_drink"].get("recommended") and term <= -0.25:
                    toast += "\n「%s」" % alc_mod.line(app, char0, "alc.pair_bad")
                taught = alc_mod.teach_pair(app, char0, st0, d["her"]["genre"], t)
                if taught:
                    toast += "\n「%s」" % alc_mod.line(app, char0, "alc.teach_pair",
                                                       drink=alc_mod.KIND_LABEL[taught])
        names = [x["name"] for x in (d.get("me"), d.get("her")) if x]
        cid = d.get("with")
        if not cid:
            app.solo.note("meal", "%sが来た" % d["me"]["name"], t)
            return [{"text": "🍽 %sが来た" % d["me"]["name"], "entry": None}]
        char, st = app.chars[cid], app.state(cid)
        e = app.note_entry(char, st, t, "_dine_served", "料理が来た", "🍽",
                           "（%sが来た）\n「%s」%s" % ("と".join(dict.fromkeys(names)), self._line(char, "dine.served"),
                                                       ("\n「%s」" % toast) if toast else ""))
        st["last_auto"] = {"id": e["id"], "t": t}
        if app.settings.get("auto_generate") and app.bonds.together(cid):
            app._present_image(cid, e)
            app.save_log(cid)
        app.save_state(cid)
        return [{"text": None, "entry": e}]

    def _done(self, d, t):
        """食べ終えた: 食事の記録・お腹・会計."""
        return self._close(d, t, 1.0)

    def leave(self, now=None, why="leave"):
        """食べ終える前に店を出た (「店を出る」・移動した・相手と別れた・閉じていた)."""
        d = self.rec()
        if not d:
            return None
        now = now or time.time()
        frac = 0.0
        if d["stage"] == "eat":
            frac = _clip((now - d["t"]) / max(60.0, d["eat_min"] * 60), 0.0, 1.0)
        return self._close(d, now, frac, left=True)

    def finish_now(self, now):
        """閉じていた間など: いまの時刻まで進めて, 残っていればそこで店を出たことにする."""
        self.tick(now, quiet=True)
        if self.rec():
            self.leave(now, why="closed")

    def _close(self, d, t, frac, left=False):
        app = self.app
        cid = d.get("with")
        ordered = bool(d.get("me")) and d["stage"] in ("food", "eat")
        ate = frac >= (1.0 if not left else EAT_PART)
        lab = app.places.label(d["place"])
        lines = []
        # あなたの食事
        app.body.digest(t, "dine", cut=True)          # 食べた分までは食べている間に入っている. 途中で出たら, 残りは入らない
        if ate and d.get("me"):
            m = d["me"]
            f = 1.0 if frac >= 1.0 else frac
            r = app.body._eat(t, "out", m["name"], {}, 0, 0, d["place"],
                              "" if f >= 1.0 else "途中で切り上げた", hold=False, fill=False)     # 食べている時間は店の流れの中 (例外)
            if cid:
                r["text"] = "%sと%s" % (app.chars[cid].get("name", ""), r["text"])
            app.solo.note("meal", r["text"], t, id="e%d" % int(t * 1000), icon="🍽", name="外食")
            lines.append("（%sを食べた%s）" % (m["name"], "" if f >= 1.0 else "。途中で店を出た"))
        elif left:
            lines.append("（%s、%sを出た）" % ("料理を待っているうちに" if d["stage"] == "food" else "食べ始めたところで" if d["stage"] == "eat"
                                         else "注文する前に" if d["stage"] == "order" else "入る前に", lab))
        cur = app.presence.rec().get("solo")
        if cur and (ate or ordered):
            cur["ate"] = True                 # 一人の外出の「食べに行った」: 帰る前に何か食べることはしない
        # 会計 (頼んでいれば. 食べていなくても)
        pay = 0
        if ordered:
            items = [x for x in (d.get("me"), d.get("her")) if x]
            me_drinks = d.get("me_drinks") or ([d["me_drink"]] if d.get("me_drink") else [])
            total = sum(x["price"] for x in items) + sum(x["price"] for x in me_drinks) \
                + ((d.get("her_drink") or {}).get("price", 0))
            if cid:
                pl = d.get("plan") or {}
                pp, pa = -int(pl.get("p", 0)), -int(pl.get("a", 0))
                if pp + pa > 0:
                    mine = int(round(total * pp / float(pp + pa) / 10.0)) * 10
                else:
                    mine = d["me"]["price"] + sum(x["price"] for x in me_drinks)
                st = app.state(cid)
                app.life.move(st, -mine, -(total - mine), cat=d.get("ledger") or "eatout",
                              note="%s（%s）" % (d.get("aname") or "外食", app.chars[cid].get("name", "")))
                lines.append(app._pay_line(app.chars[cid], {"p": -mine, "a": -(total - mine)}).strip("\n"))
                pay = mine
            else:
                pay = d["me"]["price"] + sum(x["price"] for x in me_drinks)
                app.life.move(None, -pay, cat="eatout", note="%s（%s）" % (d["me"]["name"], lab))
                lines.append("（%s%s円を払った）" % ("頼んだ分の" if left and not ate else "", format(pay, ",")))
        # 相手の側: お腹 (以前は着いたときに効いていた分) と, 食べ終えたひと言
        e = None
        if cid and cid in app.chars:
            char, st = app.chars[cid], app.state(cid)
            her = d.get("her")
            if st.get("fill"):                        # 相手のお腹も, 食べた分までは食べている間に入っている
                body_mod.digest(st["fill"], t, lambda g, part: app._eat_in(st, g, part), "dine", cut=True)
            hf = (1.0 if frac >= 1.0 else frac) if (ate or (left and frac >= EAT_PART)) else 0.0
            eff = {}
            if hf > 0 and her:
                pair = 0.5 * alc_mod.pair_term(app, char, st, her["genre"], (d.get("her_drink") or {}).get("kind"), t,
                                               her_satiety=float(st["params"].get("satiety", 50))) \
                    if (d.get("her_drink") or {}).get("kind") else 0.0
                good = taste_mod.prefs(char)["genre"].get(her["genre"], 0.0) + pair + random.gauss(0.0, 0.3) > 0.25
                if not left:
                    eff["mood"] = 3 if good else 1
                    lines.insert(0, "「%s」" % self._line(char, "dine.done_good" if good else "dine.done_ok"))
            deltas = app.apply_effects(st, app.trait_effects(char, eff), t) if eff else {}
            ov = st.get("override") or {}
            if ov.get("outing") and d.get("ov0"):
                ov["label"], ov["pos"] = d["ov0"]["label"], d["ov0"]["pos"]
                if not left:
                    ov["until"] = max(d["ov0"]["until"], t + 10 * 60)
            text = "\n".join(x for x in lines if x)
            if text and cid in app.bonds.company(t):          # 別れたあとなら, 相手の記録には残さない (あなたの食事の記録だけ)
                e = app.note_entry(char, st, t, "_dine_done", "食べ終えた" if not left else "店を出た", "🍽", text, deltas)
                if not left:
                    st["last_auto"] = {"id": e["id"], "t": t}
            app.save_state(cid)
        elif left:
            app.solo.note("meal", "\n".join(lines).replace("（", "").replace("）", ""), t)
        app.presence.rec().pop("dine", None)
        self._save()
        text = "\n".join(x for x in lines if x)
        return {"text": ("🍽 " + text.replace("（", "").replace("）", "").replace("\n", " ")) if text else None, "entry": e, "ended": True}

    # ------------------------------------------------------------------ 一緒の外食の場面
    def _stage_ov(self, d, t):
        """一緒の外食: お出かけの一時シーンの名前と絵の語を段に合わせる. 途中で時間切れにならないよう, 終わりをのばす."""
        cid = d.get("with")
        if not cid or cid not in self.app.chars:
            return
        ov = self.app.state(cid).get("override") or {}
        if not ov.get("outing") or not d.get("ov0"):
            return
        base = d["ov0"]
        st = d["stage"]
        ov["label"] = STAGE_LABEL.get(st) or base["label"]
        ov["pos"] = ", ".join(x for x in (base["pos"], STAGE_POS[st]) if x)
        if st == "seat":
            end = d["next"] + ORDER_MAX + 60 * 60
        elif st == "order":
            end = d["t"] + ORDER_MAX + 60 * 60
        elif st == "food":
            end = d["next"] + 45 * 60
        else:
            end = d["next"] + 10 * 60
        ov["until"] = max(float(ov.get("until", t)), end)

    def _line(self, char, key):
        app = self.app
        return app.persona_text(char, key) or LINES[key]

    # ------------------------------------------------------------------ 画面
    def view(self, now=None):
        now = now or time.time()
        d = self.rec()
        if not d:
            return None
        app = self.app
        left = max(0, round(((d.get("next") or now) - now) / 60.0))
        out = {"place": d["place"], "place_label": app.places.label(d["place"]), "stage": d["stage"], "with": d.get("with"),
               "name": app.chars[d["with"]].get("name", "") if d.get("with") in app.chars else "",
               "me": d["me"]["name"] if d.get("me") else None, "her": d["her"]["name"] if d.get("her") else None,
               "her_id": d["her"]["id"] if d.get("her") else None, "left": left}
        if d["stage"] == "order":
            out["menu"] = [{"id": m["id"], "name": m["name"], "price": m["price"],
                            "genre": body_mod.GENRE_LABEL.get(body_mod.MENU_INFO.get(m["id"], ("yo",))[0], ""),
                            "ok": bool(d.get("with")) or m["price"] * 1.08 <= app.life.player_state()["money"]}
                           for m in self._menu(d["place"], now)]
            out["auto_in"] = max(0, round((d["t"] + ORDER_MAX - now) / 60.0))
            if places_mod.kind_of(d["place"]) in alc_mod.DRINK_PLACES:
                her_genre = (d.get("her") or {}).get("genre")
                out["drinks"] = [{"id": x[0], "name": x[1], "price": x[2], "kind": x[4],
                                  "pair": alc_mod.pair_word(app, her_genre, x[4]) if her_genre else "",
                                  "pair_all": {g: alc_mod.pair_word(app, g, x[4]) for g in body_mod.GENRE_LABEL}}
                                 for x in alc_mod.SHOP_DRINKS]
                out["drink_max"] = alc_mod.RESTAURANT_MAX if places_mod.kind_of(d["place"]) == "restaurant" else 4
                out["her_drink"] = (d.get("her_drink") or {}).get("name")
                out["can_recommend"] = bool(d.get("with") and d.get("her") and not d.get("rec_done"))
                out["her_genre"] = body_mod.GENRE_LABEL.get(her_genre, "") if her_genre else ""
        return out
