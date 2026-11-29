"""一緒にいる店でのやりとり (一緒の買い物の続き. 2026-11-29): 「何か欲しい？」と聞く / 相手から買ってくれる.

- 聞く (ask): その店で売っている贈れる品 (engine.shop_gift_view) から, 欲しいものを言ってくれるか.
  機嫌が悪ければ「いまはいい」. 言う気 = 受け止め (bonds.gift_feel: 仲・最近の贈り物の多さ・機嫌・揺らぎ) + 欲 (traits.greed)
  − 遠慮 (traits.modesty). 言わないことも多い (何もいらない). 言うのは苦手でない品で, 値段の上限 (欲・仲・遠慮・揺らぎ) まで.
  好きなものほど選ばれやすい. 服は, 贈られて困るもの (wardrobe.gift_feel が meh / fussy / bold_no) を言わない.
  上限までに言える品が無ければ「ここには特にない」. 同じ店で WANT_MIN 分以内にまた聞くと「さっきも聞いてくれた」.
  言った品は st["want"] = {id, place, t}. この店にいる間 (WANT_MIN 分まで) にそれを買って渡せば, 断らない (engine.buy_for).
  聞くこと自体では値は動かさない (聞いただけで深まる道を作らない).
- 相手から (tick): 一緒に店にいる間, その店で一度だけくじを引く (st["shop_me"] = {place, t, due}. 店を出て同じ店に
  VISIT_GAP 以内に戻っても引き直さない). 家に行ける仲か好感度 55 以上・機嫌 40 以上・懐が苦しくない ときだけ.
  確率は 好感度・信頼・機嫌・世話焼き (traits.carer)・お返し (traits.repay × この 7 日にあなたから受け取った贈り物の数).
  当たれば 3〜20 分あとに (まだその店で一緒にいれば), 自分のお金で, あなた向けの品 (FOR_YOU の種類. 自分の好きな種類を選びやすい)
  を値段の上限 (所持金の 5%・仲・世話焼き) までで買って渡してくれる. あなたの持ち物に入り, お礼の心当たり (present) になる.
  相手の値は動かさない (相手がしたこと. あなたの心理の値は作らない).
- 遡及: しない (これからの買い物から).
"""
import random
import time
from datetime import datetime

from . import items as items_mod

WANT_MIN = 60              # 言ってくれた品を覚えている間 / 同じ店でまた聞くと「さっきも」になる間 (分)
VISIT_GAP = 3 * 3600       # 同じ店に戻っても, くじを引き直さない間 (秒)
PRICE_BASE = 2500          # 欲しいと言う品の値段の上限の元 (円)
NO_FOR_YOU = ("accessories",)          # 相手からあなたへは選ばない好みの印 (ヘアピン・ネックレス)

LINES = {
    "shop.want_item": "え、いいんですか？ ……じゃあ、{item}がちょっと気になってて",
    "shop.want_none": "ううん、大丈夫です。見てるだけで楽しいので",
    "shop.want_nofit": "うーん……ここには、特に欲しいものはないかな。ありがとうございます",
    "shop.want_mood": "……いまは、いいです",
    "shop.want_again": "さっきも聞いてくれましたよね。ほんとに大丈夫ですよ",
    "shop.want_again_item": "さっき言った{item}、気になってるだけなので。無理しないでくださいね",
    "shop.give": "これ、よかったら。{item}、{call}にと思って",
    "shop.give_return": "この前いろいろもらったので、お返しです。{item}、よかったら",
}
SCENE_LABEL = {"want_item": "店で「何か欲しい？」と聞かれて, 欲しいもの ({item}) を言う",
               "want_none": "店で「何か欲しい？」と聞かれて, 何もいらないと言う",
               "want_nofit": "店で「何か欲しい？」と聞かれたが, この店には欲しいものがない",
               "want_mood": "店で「何か欲しい？」と聞かれたが, 機嫌が悪くて, いまはいいと言う",
               "want_again": "店で続けて「何か欲しい？」と聞かれる (さっき何もいらないと言った)",
               "want_again_item": "店で続けて「何か欲しい？」と聞かれる (さっき {item} と言った)",
               "give": "一緒にいる店で, あなたに {item} を買って渡す",
               "give_return": "一緒にいる店で, この前の贈り物のお返しに {item} を買って渡す"}


class ShopWant:
    def __init__(self, app):
        self.app = app

    def line(self, char, key, extra=None):
        app = self.app
        t = app.persona_text(char, "shop." + key) or LINES["shop." + key]
        fp, _, call = app.pronouns(char)
        for k, v in dict(extra or {}, fp=fp, call=call, name=char.get("name", "")).items():
            t = t.replace("{%s}" % k, str(v))
        return t

    def _entry(self, char, st, t, key, text):
        app = self.app
        dt = datetime.fromtimestamp(t)
        scene = app.scene_at(char, st, dt)
        act = {"id": "_shop_talk", "name": "店で", "icon": "🛍", "pos": "", "neg": ""}
        pos, neg, parts = app.build_prompt(char, st, dt, act)
        e = app._new_entry(char["id"], t, act, app.format_text(text, char, scene, dt), {}, scene, dt, pos, neg, parts)
        e["shop_talk"] = key
        app.save_log(char["id"])
        return e

    def wanted(self, char, st, place, now):
        """この店で言ってくれた品の id (覚えている間だけ). 無ければ None."""
        w = st.get("want") or {}
        return w.get("id") if w.get("place") == place and now - w.get("t", 0) < WANT_MIN * 60 else None

    # ------------------------------------------------------------------ 「何か欲しい？」
    def pick(self, char, st, v, now):
        """(key, 品 or None). key: item / none / nofit / mood."""
        app = self.app
        p = st["params"]
        tr = app.traits(char)
        if p.get("mood", 50) < 30:
            return "mood", None
        greed, modesty = float(tr.get("greed", 0.3)), float(tr.get("modesty", 0))
        score = (app.bonds.gift_feel(char, st, now) - 45) / 50.0 + greed - modesty / 20.0
        pr = max(0.05, min(0.85, 0.35 + 0.3 * score))
        if random.random() >= pr:
            app.trace.add("shop", "何か欲しい？: 言わない", char["id"], now, p=round(pr, 2))
            return "none", None
        near = app.bonds.stage(char["id"]) in ("live", "visit")
        cap = PRICE_BASE * (0.6 + 2 * greed) * (0.5 + p.get("affection", 40) / 100.0) * (1.0 if near else 0.6) \
            * max(0.5, 1 - modesty / 25.0) * random.uniform(0.7, 1.4)
        cands = []
        for it in v["items"]:
            if it["price"] > cap:
                continue
            f = app.items.feel(char, it["id"])
            if f["disliked"]:
                continue
            w = 3 if f["liked"] else 1
            oid = (items_mod.CATALOG.get(it["id"]) or {}).get("outfit")
            if oid:
                g = app.wardrobe.gift_feel(char, st, oid, now)
                if g in ("meh", "fussy", "bold_no"):
                    continue
                w = 3 if g == "love" else 1
            cands.append((it, w))
        app.trace.add("shop", "何か欲しい？: 言う気になった", char["id"], now, p=round(pr, 2), cap=int(cap), n=len(cands))
        if not cands:
            return "nofit", None
        return "item", random.choices([c[0] for c in cands], [c[1] for c in cands])[0]

    def ask(self, cid=None):
        app = self.app
        with app.lock:
            char = app.char(cid)
            cid = char["id"]
            app.tick(cid)
            st = app.state(cid)
            now = time.time()
            v = app.shop_gift_view(char, st, now)
            if not v:
                raise ValueError("いまは、一緒に店にいません")
            why = app.blocked("social")
            if why:
                raise ValueError(why)
            sc = app.scene_at(char, st, datetime.fromtimestamp(now))
            if sc["asleep"] or sc["away"]:
                raise ValueError("いまは聞けません")
            if not app.from_phone():
                pr = app.presence.rec()
                pr["beat"] = pr["input"] = now
            asked = st.get("want_ask") or {}
            it = None
            if asked.get("place") == v["place"] and now - asked.get("t", 0) < WANT_MIN * 60:
                wid = self.wanted(char, st, v["place"], now)
                it = next((x for x in v["items"] if x["id"] == wid), None)
                key = "want_again_item" if it else "want_again"
            else:
                k, it = self.pick(char, st, v, now)
                key = "want_" + k
                st["want_ask"] = {"place": v["place"], "t": now}
                st.pop("want", None)
                if it:
                    st["want"] = {"id": it["id"], "place": v["place"], "t": now}
            text = "（「何か欲しいもの、ある？」と聞いてみた）\n" + self.line(char, key, {"item": it["name"] if it else ""})
            e = self._entry(char, st, now, key, text)
            app.save_state(cid)
            return {"entry": e, "want": {"id": it["id"], "name": it["name"], "price": it["price"]} if it else None}

    # ------------------------------------------------------------------ 相手から買ってくれる
    def chance(self, char, st, now):
        app = self.app
        p = st["params"]
        if app.bonds.stage(char["id"]) not in ("live", "visit") and p.get("affection", 0) < 55:
            return 0.0
        if p.get("mood", 50) < 40 or app.purse.tight(char, st):
            return 0.0
        tr = app.traits(char)
        recent = sum(1 for t in st.get("gifts") or [] if now - t < 7 * 86400)
        pr = 0.6 * (0.03 + max(0.0, p.get("affection", 40) - 50) / 250.0 + max(0.0, p.get("trust", 40) - 50) / 400.0
                    + 0.08 * float(tr.get("carer", 0.3)) + (p.get("mood", 50) - 50) / 500.0) \
            + 0.05 * min(2, recent) * float(tr.get("repay", 1.0))
        return max(0.0, min(0.3, pr))

    def tick(self, char, st, now):
        """一緒に店にいる間: その店で一度だけくじを引き, 当たっていれば少しあとに買って渡してくれる. 何か変えたら True."""
        app = self.app
        pl = app.here_shop(char["id"], now)
        if not pl:
            return False
        sm = st.get("shop_me") or {}
        if sm.get("place") != pl or now - sm.get("t", 0) > VISIT_GAP:
            pr = self.chance(char, st, now)
            hit = random.random() < pr
            st["shop_me"] = {"place": pl, "t": now, "due": now + random.uniform(3, 20) * 60 if hit else None}
            app.trace.add("shop", "店で相手から買ってくれるか", char["id"], now, place=pl, p=round(pr, 3), hit=hit)
            return True
        if sm.get("due") and now >= sm["due"]:
            sm["due"] = None
            self.give_me(char, st, pl, now)
            return True
        return False

    def give_me(self, char, st, pl, now):
        app = self.app
        v = app.shop_gift_view(char, st, now)
        sc = app.scene_at(char, st, datetime.fromtimestamp(now))
        if not v or v["place"] != pl or sc["asleep"] or sc["away"]:
            return None
        p = st["params"]
        tr = app.traits(char)
        purse = app.life.her_money(st)
        cap = min(purse["a"] * 0.05, (1500 + 60 * max(0.0, p.get("affection", 40) - 50)) * (1 + float(tr.get("carer", 0.3))))
        lk, _ = app.items.likes(char)
        cands = [(it, 3 if any(t in lk for t in items_mod.CATALOG[it["id"]]["tags"]) else 1) for it in v["items"]
                 if it["kind"] != "outfit" and it["price"] <= cap
                 and not any(t in NO_FOR_YOU for t in items_mod.CATALOG[it["id"]]["tags"])]
        if not cands:
            app.trace.add("shop", "相手から: 買えるものが無かった", char["id"], now, cap=int(cap))
            return None
        it = random.choices([c[0] for c in cands], [c[1] for c in cands])[0]
        purse["a"] -= it["price"]
        app.items.add(it["id"])
        app.life.save_player()
        app.manners.favor(st, "present", now)           # プレゼントをくれた (お礼の心当たり)
        recent = sum(1 for t in st.get("gifts") or [] if now - t < 7 * 86400)
        key = "give_return" if recent and random.random() < 0.6 else "give"
        text = "（%sが%sで%sを買って、渡してくれた）\n%s\n（%sが、あなたの持ち物に入った）" % (
            char.get("name", ""), v["label"], it["name"], self.line(char, key, {"item": it["name"]}), it["name"])
        app.trace.add("shop", "相手から買ってくれた", char["id"], now, item=it["id"], price=it["price"], cap=int(cap))
        return self._entry(char, st, now, key, text)
