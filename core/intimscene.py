"""NSFW モード 段 2 (S117 = A90 段 2): 行為の場面. 段 1 の「ひとまとまり」を, 切れ目ごとに選ぶ場面に置き換えたもの.
対面の会話 (core/facetalk.py) と同じく, 記録は presence.rec()["intim"] に 1 つ (同時に 2 つの場面は無い). 閉じたら終わる.

- 始まり: 誘い (intim_invite) を受けた / 相手の誘いに応じた / 迫って折れた (intimacy.post → begin).
- あなたの番 (beat "go"): 行為を変える・体勢を変えてと頼む・脱がせる・自分が脱ぐ・任せる・達する・やめる. 待つ秒 (scene.wait) が
  過ぎると相手の番 (任せると同じ). 相手は続ける / 行為を変える / 体勢を変えたいと言う / 自分で脱ぐ / 合図 / 終えたい を選ぶ.
- あなたが頼んだこと (行為・体勢・脱がせる) は, 相手が決める (intimacy.feel. 大胆さ = 行為 + 体勢 / 部品. 開放度の壁は越えない).
  断られたら「頼むのをやめる」/「それでも頼む」(intimacy.press: 折れれば渋々続く, 折れなければ代償 push_no で場面は終わる).
- 合図は両方向: 相手の合図 (stop) は「やめる」/「少しだけ続けたいと頼む」(迫ると同じ). あなたが「やめる」と相手が止まり,
  頼み込むことがある (beg: 受ける / やっぱりやめる. 相手が押し切る道は無い).
- 達する (あなた): 外 / 避妊具の中 / 中に出していいか聞く (相手が raw で決める) / 聞かずに中で (気づいて止められるか,
  止められずに終われば「迫って折れなかった」と同じ重さ). 避妊具なしで中に出したら intim.log に残す (妊娠は作らない).
- 服: 相手の部品 (上の服・下の服 / ワンピースなど 1 枚・靴下・ブラ・ショーツ) とあなたの部品 (上・下・下着). 行為の her / you に
  挙げた部品が外れていないと, その行為は選べない (押せるのにできない を作らない). 絵の服は wardrobe.without (脱衣ゲームと同じ) +
  タグ (intim.cloth.<上>_<下>). 終わったあとも乱れたまま (st["intim_dress"]): 少しして本人が直す・離れる・出かける・朝・着せ替えで戻る.
- 絵: 行為・体勢・服 (と達したところ) が変わったら作る. 生成中なら前の絵のまま (facetalk と同じ). モードがオンで自動生成のときだけ.
- 中断: ほかのコマンド・電話 (かける / 出る)・離れた・ほかの人が来た・何も選ばずに idle_sec 過ぎた (閉じた)・モードを切った.
- 動くのは相手の値と, あなたが払うもの (体力・清潔・時間) だけ. あなたの心理の値は作らない.
- 段 3 (S118): 行為・体勢の役 (lead / dom) とその人の好みの点の合い方, 倒錯のタグ (好き / NG) が, 受けるか・高まり・合図・
  相手の選び方に効く (intimacy.req_of / role_fit / tagset. 感じやすい所 zones も高まりに). NG は壁と同じで, 迫っても折れない.
  強引なプレイ (行為の play) は, 好みが合い点が十分なときだけ始まり, 渋々では始めない・続けない (合図のあと頼んでも折れない).
  嫌がる演技はさせない (乗っている側の言葉だけ. 本当の合図は切れ目). 好き / NG は最初は見えず, 断られ方・乗り方・相手が自分から選ぶ・
  「どういうのが好き？」(一つの場面に一度. 答えるかは相手しだい) で知る (st["intim"]["seen"]). 知った分は行為のボタンの印と欄の一行.
  後ろ (行為の anal) は妊娠に関わらないので, 中で出しても log に残さない.
"""
import random
import time
import uuid
from datetime import datetime

from . import nsfwlab as nsfwlab_mod

KEY = "intim"
LOG_MAX = 40
FIN_LABEL = {"out": "外で", "condom": "避妊具の中で", "ask": "中に出していいか聞く", "raw": "聞かずに中で"}
END_NOTE = {
    "apart": "（離れて、二人の時間は終わった）",
    "someone": "（人の気配がして、慌てて体を離した）",
    "phone": "（電話のために、途中でやめた）",
    "other": "（ほかのことを始めて、途中でやめた）",
    "idle": "（{call}の反応がなくなって、{name}はそっと体を離した）",
    "you_tired": "（くたくたになって、そこまでにした）",
}
NOTE = {
    "cond_mine": "（持っていた避妊具を着けた）",
    "cond_hers": "（{name}が持っていた避妊具を着けた）",
    "cond_none": "（避妊具は着けなかった）",
    "fin_out": "（外で果てた）",
    "fin_condom": "（避妊具の中で果てた）",
    "fin_in": "（そのまま、中で果てた）",
    "fin_stopped": "（{name}に止められて、外で果てた）",
    "her_climax": "（{name}が、体を震わせて達した）",
    "her_undress": "（{name}が、自分で{part}を脱いだ）",
    "her_undress_you": "（{name}が、こちらの{part}を脱がせた）",
    "undress": "（{name}の{part}を脱がせた）",
    "self": "（自分の{part}を脱いだ）",
    "posture": "（{posture}になった）",
    "her_posture": "（{name}が、{posture}に変えた）",
    "ask_posture": "（{name}は、{posture}になりたそうだ）",
    "her_toy": "（{name}が、自分の{item}を出してきた）",
    "lube": "（ローションを使った）",
    "costume": "（{name}が、{item}に着替えた）",
    "costume_rent": "（ホテルの貸し出しの{item}を借りた。%s円）",
    "gag_sign": "（{name}が、手で合図をした）",
}


def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


class IntimScene:
    def __init__(self, app):
        self.app = app
        self._last = None

    # ------------------------------------------------------------------ 道具
    @property
    def I(self):
        return self.app.intimacy

    def sc(self, key, default=0.0):
        return (self.I.cfg().get("scene") or {}).get(key, default)

    def rec(self):
        return self.app.presence.rec().get(KEY)

    def active(self, cid=None):
        c = self.rec()
        return bool(c) and (cid is None or c.get("cid") == cid)

    def acts(self):
        return {a["id"]: a for a in self.I.cfg().get("acts") or []}

    def postures(self):
        return {p["id"]: p for p in self.I.cfg().get("postures") or []}

    def part_defs(self, who):
        return {p["id"]: p for p in (self.I.cfg().get("parts") or {}).get(who) or []}

    def last_end(self):
        x = self._last
        return x if x and time.time() - x.get("at", 0) < 120 else None

    def _fmt(self, char, text, **kw):
        fp, _, call = self.app.pronouns(char)
        t = text.replace("{name}", char.get("name", "")).replace("{call}", call).replace("{fp}", fp)
        for k, v in kw.items():
            t = t.replace("{%s}" % k, v)
        return t

    def _log(self, c, who, text, t):
        if not text:
            return
        lg = c.setdefault("log", [])
        lg.append({"who": who, "text": text, "t": t})
        del lg[:-LOG_MAX]

    def _note(self, char, c, key, t, **kw):
        self._log(c, "note", self._fmt(char, NOTE[key], **kw), t)

    def _say(self, char, c, key, t):
        text = self.I.line(char, key)
        said = [x["text"] for x in (c.get("log") or [])[-6:] if x["who"] == "her"]
        if text in said and not key.startswith(("intim.s.refuse", "intim.stop", "intim.s.beg", "intim.s.raw_no", "intim.s.done")):
            return None                               # さっきと同じことは言わない (返事を待つ切れ目の言葉は別)
        self._log(c, "her", text, t)
        return text

    # ------------------------------------------------------------------ 服
    def _her_parts(self, coord):
        """着ている服から, 場面の中の相手の部品 (True = 着ている)."""
        h = {}
        if "top" in coord:
            h["top"] = True
        if "bottom" in coord:
            h["bottom"] = True
        if not coord or "onepiece" in coord or "set" in coord or not h:
            h["dress"] = True
        if "legwear" in coord:
            h["legwear"] = True
        h["bra"] = h["panties"] = True
        return h

    @staticmethod
    def her_off(c, part):
        """相手のその部品が外れているか (無い部品は外れている扱い. top / bottom は 1 枚の服 dress が外れていれば外れている)."""
        h = c["her"]
        if part in ("top", "bottom") and part not in h:
            return not h.get("dress", False)
        return not h.get(part, False)

    @staticmethod
    def you_off(c, part):
        return not c["you"].get(part, False)

    def needs_ok(self, c, a):
        return all(self.her_off(c, p) for p in a.get("her") or []) and all(self.you_off(c, p) for p in a.get("you") or [])

    def her_removable(self, c):
        defs = self.part_defs("her")
        return [p for p, on in c["her"].items() if on and p in defs and all(self.her_off(c, q) for q in defs[p].get("after") or [])]

    def you_removable(self, c):
        defs = self.part_defs("you")
        return [p for p, on in c["you"].items() if on and all(self.you_off(c, q) for q in defs[p].get("after") or [])]

    def cloth_key(self, c):
        """相手の服の乱れのタグの鍵 (intim.cloth.<上>_<下>). 着たままなら None."""
        up = "clothed" if not self.her_off(c, "top") else "bra" if c["her"].get("bra") else "bare"
        lo = "clothed" if not self.her_off(c, "bottom") else "panties" if c["her"].get("panties") else "bare"
        return None if up == lo == "clothed" else "intim.cloth.%s_%s" % (up, lo)

    def dress_of(self, char, st, c):
        """いまの相手の服 {pos, neg, label} (絵の服装. 脱衣ゲームの段階と同じ wardrobe.without + 服の乱れのタグ)."""
        app = self.app
        defs = self.part_defs("her")
        off = set()
        for p, on in c["her"].items():
            if not on:
                off.update(defs.get(p, {}).get("wear") or [])
        if not c["her"].get("bra") and not c["her"].get("panties"):
            off.add("lingerie")
        base = c.get("base") or {}
        v = app.wardrobe.without(char, st, off, coord=base.get("coord") or {}) if base.get("coord") else None
        if v is not None:
            pos, neg = v["pos"], v["neg"]
        elif self.her_off(c, "top") and self.her_off(c, "bottom"):
            pos, neg = "", ""                         # 部品で表せない服 (一式・文の服装): 上下とも脱いだら服の文を外す
        else:
            pos, neg = base.get("pos", ""), base.get("neg", "")
        ck = self.cloth_key(c)
        if ck:
            pr = app.prompts.get(ck)
            pos = ", ".join(x for x in (pos, pr["pos"]) if x)
            neg = ", ".join(x for x in (neg, pr["neg"]) if x)
        label = (app.prompts.item(ck) or {}).get("label", "").replace("大人の場面の服: ", "") if ck else ""
        return {"pos": pos, "neg": neg, "label": label or None}

    def _set_dress(self, char, st, c, until=None):
        d = self.dress_of(char, st, c)
        if not self.cloth_key(c):
            st.pop("intim_dress", None)
            return
        d["until"] = until
        st["intim_dress"] = d

    def mess_tick(self, char, st, now):
        """終わったあとの服の乱れ: 本人が直す時刻・離れた・出かけた・モードを切った で戻る."""
        d = st.get("intim_dress")
        if not d or self.active(char["id"]):
            return
        if not d.get("until") or now >= d["until"] or not self.I.shown(char) or not self.app.bonds.together(char["id"], now) \
                or ((st.get("override") or {}).get("outing")):
            st.pop("intim_dress", None)

    def mess_until(self, char, st, now):
        """乱れたままでいる時刻: 夜にそのまま寝る (泊まり・同居) なら翌朝, それ以外は少しして本人が直す."""
        h = datetime.fromtimestamp(now).hour
        staying = (st.get("stay") or {}).get("on") or self.app.bonds.stage(char["id"]) == "live"
        if staying and (h >= 21 or h < 5):
            dt = datetime.fromtimestamp(now)
            nxt = dt.replace(hour=7, minute=0, second=0, microsecond=0).timestamp()
            return nxt if nxt > now else nxt + 86400
        return now + random.uniform(*self.sc("mess_min", [20, 70])) * 60

    # ------------------------------------------------------------------ 始まる
    def begin(self, char, st, feel, by, now, gave=False):
        """誘いを受けた (feel: eager / shy / reluctant. 相手から誘ってきたなら by=her). 場面を作る."""
        app = self.app
        if self.rec():                                # 前の場面が残っていれば終える (二重にしない)
            self.interrupt(now, "other")
        scene = app.scene_at(char, dict(st, override=None), datetime.fromtimestamp(now))
        coord = app.wardrobe.current_coord(char, st, scene)
        v = self.I.vals(char)
        c = {"cid": char["id"], "name": char.get("name", ""), "t": now, "by": by, "feel": feel, "now": feel, "gave": bool(gave),
             "act": None, "posture": None, "her": self._her_parts(coord), "you": {"top": True, "bottom": True, "under": True},
             "cond": None, "carry": random.random() < v["carry"], "turns": 0, "act_turns": 0, "her_climax": 0, "fin": None,
             "reluctant": 1 if feel == "reluctant" else 0, "deep": False, "raw_in": False, "last_in": now, "log": [],
             "base": {"pos": scene.get("outfit", ""), "neg": scene.get("outfit_neg", ""), "coord": coord}, "sig": None,
             "entry": None, "job": None, "pics": 0}
        mode = app.bonds.mode(char["id"], now)
        c["hotel"] = bool(self.I.at_hotel(char["id"], now))
        c["closet"] = mode == "visit" or (mode == "home" and app.bonds.stage(char["id"]) == "live")     # 相手の服がある所 (段 4: 衣装)
        c["her_toys"] = self.I.toys(char) if c["closet"] else []          # 相手の道具は, 相手の家 (同居なら家) にだけある
        st.pop("intim_dress", None)
        ov = st.get("override") or {}
        if ov.get("activity") == "intim":
            ov["until"] = now + float(self.sc("max_min", 180)) * 60     # 場所の絵のタグは行動の定義 (intim_invite / intim_press の override) のまま
        app.presence.rec()[KEY] = c
        self._log(c, "note", self._fmt(char, "（{name}と、ホテルの部屋で二人きりになった）" if c["hotel"]
                                       else "（{name}と、寝室で二人きりになった）"), now)
        if by == "her":                               # 相手から誘ってきた: 相手が先に動く
            self._new_beat(c, "go", now, wait=random.uniform(3, 6))
        else:
            self._new_beat(c, "go", now)
        app.presence.save()
        app.trace.add("intim", "場面が始まった", char["id"], now, feel=feel, by=by, gave=gave, parts=sorted(c["her"]))
        return c

    def _new_beat(self, c, kind, t, wait=None, **kw):
        if wait is None:
            lo, hi = self.sc("wait", [10, 22])
            wait = random.uniform(lo, hi)
        c["beat"] = dict({"id": uuid.uuid4().hex[:8], "kind": kind, "t": t, "due": t + wait}, **kw)

    # ------------------------------------------------------------------ 進める
    def tick(self, now=None):
        """場面を now まで進める (待つ秒が過ぎたら相手の番). 終わったら終わりの結果を返す."""
        now = now or time.time()
        app = self.app
        c = self.rec()
        if not c:
            return None
        cid = c["cid"]
        if cid not in app.chars:
            app.presence.rec().pop(KEY, None)
            app.presence.save()
            return None
        char, st = app.char(cid), app.state(cid)
        if not self.I.shown(char):
            return self._end(char, st, c, now, "mode")
        if not app.bonds.together(cid, now):
            return self._end(char, st, c, now, "apart")
        if not app.bonds.alone_with(cid, now):
            return self._end(char, st, c, now, "someone")
        limit = min(c.get("last_in", c["t"]) + float(self.sc("idle_sec", 240)), c["t"] + float(self.sc("max_min", 180)) * 60)
        for _ in range(16):
            b = c.get("beat") or {}
            if not b or b["due"] > min(now, limit):
                break
            out = self._timeout(char, st, c, b, b["due"])
            if out:
                return out
            c = self.rec()
            if not c:
                return None
        if now >= limit:
            return self._end(char, st, c, limit, "idle")
        return None

    def _timeout(self, char, st, c, b, t):
        """あなたが選ばずに待つ秒が過ぎた: 切れ目の種類ごとに, 相手が決める."""
        k = b["kind"]
        if k == "go":
            return self._her_turn(char, st, c, t)
        if k == "ask":                                # 体勢を変えたい: 黙っていれば変える
            return self._answer_ask(char, st, c, "yes", t)
        if k == "refused":                            # 断られたまま: 頼むのをやめた
            self._new_beat(c, "go", t)
            return None
        if k == "stop":                               # 相手の合図に黙っていた: 止まる
            return self._end(char, st, c, t, "stop")
        if k == "beg":                                # 頼み込まれて黙っていた: 相手は引き下がる
            return self._beg_no(char, st, c, t)
        if k == "raw":                                # 中はだめと言われて黙っていた: 外で
            return self._finish_you(char, st, c, "out", t)
        if k == "done":
            return self._end(char, st, c, t, "done")
        self._new_beat(c, "go", t)
        return None

    # ------------------------------------------------------------------ 選べるもの
    def options(self, char, st, c):
        """あなたの番で選べるもの (画面のボタン). 押せる = できる (服・体勢・行為の流れで決まる)."""
        acts, pos = self.acts(), self.postures()
        cur = acts.get(c.get("act") or "")
        groups = self.I.cfg().get("groups") or {}
        out = {"acts": [], "postures": [], "undress": [], "self": [], "fin": [], "ask": not c.get("asked")}
        seen = self.I.seen(st)
        gorder = {g: i for i, g in enumerate(groups)}
        for a in sorted(acts.values(), key=lambda a: gorder.get(a.get("group"), len(gorder))):     # 群の順 (同じ群の見出しを二度出さない)
            if a["id"] == c.get("act") or not self.needs_ok(c, a) or not self.items_ok(char, st, c, a):
                continue                                       # 道具 (段 4) は, 持ち物にあるか, 相手が出してきて知っているときだけ
            x = {"id": a["id"], "label": a["label"], "icon": a.get("icon", ""), "group": groups.get(a.get("group"), "")}
            mk = self._mark(seen, a.get("tags"))
            if mk:
                x["mark"] = mk                                 # 知った好き / NG (段 3. 知らなければ印は無い)
            if a.get("cosplay"):                               # 衣装 (段 4): 着られる衣装ごとに 1 つ
                for k, o in self.costumes(char, c):
                    if k != c.get("costume"):
                        out["acts"].append(dict(x, id="cosplay:" + k, label="%s（%s）" % (a["label"], o.get("name", k))))
                continue
            if a.get("insert") and not c.get("cond"):          # 初めて入れる: 着けるか (一度決めたら, その場面はそのまま)
                if self._cond_have(c):
                    out["acts"].append(dict(x, id=a["id"] + ":cond", label=a["label"] + "（避妊具を着けて）"))
                x = dict(x, id=a["id"] + ":raw", label=a["label"] + "（着けずに）")
            out["acts"].append(x)
        if cur:
            out["postures"] = [dict({"id": p, "label": pos[p]["label"]}, **({"mark": self._mark(seen, pos[p].get("tags"))}
                                                                            if self._mark(seen, pos[p].get("tags")) else {}))
                               for p in cur.get("postures") or [] if p in pos and p != c.get("posture")]
            if cur.get("fin") and c.get("act_turns", 0) >= int(self.sc("fin_turns", 2)):
                out["fin"] = [{"id": "out", "label": FIN_LABEL["out"]}]
                if cur.get("insert"):
                    if c.get("cond") in ("mine", "hers"):
                        out["fin"].append({"id": "condom", "label": FIN_LABEL["condom"]})
                    else:
                        out["fin"] += [{"id": "ask", "label": FIN_LABEL["ask"]}, {"id": "raw", "label": FIN_LABEL["raw"]}]
        hd, yd = self.part_defs("her"), self.part_defs("you")
        out["undress"] = [{"id": p, "label": "%sを脱がせる" % hd[p]["label"]} for p in self.her_removable(c)]
        out["self"] = [{"id": p, "label": "自分の%sを脱ぐ" % yd[p]["label"]} for p in self.you_removable(c)]
        return out

    def _cond_have(self, c):
        return self.app.items.count("condom") > 0 or c.get("carry")

    # ------------------------------------------------------------------ 道具・衣装 (段 4)
    def item_src(self, char, st, c, iid, who="you"):
        """道具 iid を出せる所: "mine" (あなたの持ち物. 家なら家の物とカバン, 外ならカバン) / "hers" (相手の物: 相手の番か,
        前に出してきて知っているとき) / None."""
        if self.app.items.count(iid) > 0:
            return "mine"
        if iid in (c.get("her_toys") or []) and (who == "her" or iid in (self.I.rec(char, st).get("toys_seen") or [])):
            return "hers"
        return None

    def items_ok(self, char, st, c, a, who="you"):
        return all(self.item_src(char, st, c, i, who) for i in a.get("items") or [])

    def costumes(self, char, c):
        """場面で着てもらえる衣装 [(鍵, 服)]: ホテルなら貸し出し (一覧のコスプレの服すべて), 相手の家 (同居なら家) なら持っている衣装."""
        W = self.app.wardrobe
        if c.get("hotel"):
            return [(o["id"], o) for o in W.all() if o.get("group") == "costume"]
        if not c.get("closet"):
            return []
        return [(o.get("key") or o["id"], o) for o in W.owned(char) if o.get("group") == "costume"]

    def lube_ok(self, char, st, c, who="you"):
        return bool(c.get("lube")) or bool(self.item_src(char, st, c, "lotion", who))

    @staticmethod
    def _mark(seen, tags):
        """知った好き / NG の印 (NG が 1 つでもあれば ng)."""
        vals = [seen.get(t) for t in tags or []]
        return "ng" if "ng" in vals else "like" if "like" in vals else None

    def _req(self, a, p):
        """行為 a・体勢 p (定義) の判定の中身 (段 3)."""
        return self.I.req_of(a, p)

    # ------------------------------------------------------------------ あなたが選ぶ
    def move(self, kind, arg=None, beat=None, now=None):
        """あなたの番で選ぶ. 場面の様子を返す (終わったら {"ended": …})."""
        now = now or time.time()
        app = self.app
        ended = self.tick(now)
        if ended:
            return {"ended": ended}
        c = self.rec()
        if not c:
            raise ValueError("いまは二人で過ごしていません")
        b = c.get("beat") or {}
        if beat and beat != b.get("id"):
            raise ValueError("もう次に進んでいます（もう一度選んでください）")
        char, st = app.char(c["cid"]), app.state(c["cid"])
        c["last_in"] = now
        app.presence.rec()["input"] = now
        if kind == "stop":
            out = self._you_stop(char, st, c, now)
        elif kind == "answer":
            out = self._answer(char, st, c, b, arg, now)
        else:
            if b.get("kind") != "go":
                raise ValueError("いまは答えるところです")
            out = self._your_move(char, st, c, kind, arg, now)
        if out:
            return {"ended": out}
        app.presence.save()
        app.save_state(char["id"])
        return {"intim": self.view(now)}

    def _your_move(self, char, st, c, kind, arg, now):
        acts, pos = self.acts(), self.postures()
        if kind == "lead":                            # 任せる: 相手の番
            return self._her_turn(char, st, c, now)
        if kind == "self":
            if arg not in self.you_removable(c):
                raise ValueError("いまは脱げません")
            c["you"][arg] = False
            self._note(char, c, "self", now, part=self.part_defs("you")[arg]["label"])
            self._pic(char, st, c, now)
            self._new_beat(c, "go", now)
            return None
        if kind == "finish":
            ok = [x["id"] for x in self.options(char, st, c)["fin"]]
            if arg not in ok:
                raise ValueError("いまはできません")
            return self._finish_you(char, st, c, arg, now)
        if kind == "ask":                             # 「どういうのが好き？」(段 3. 一つの場面に一度)
            if c.get("asked"):
                raise ValueError("さっき聞いたばかりです")
            return self._ask_pref(char, st, c, now)
        if kind == "act":
            aid, _, how = str(arg or "").partition(":")
            a = acts.get(aid)
            if not a or aid == c.get("act") or not self.needs_ok(c, a):
                raise ValueError("いまはできません")
            if a.get("insert") and how == "cond" and not self._cond_have(c):
                raise ValueError("避妊具がありません")
            if not self.items_ok(char, st, c, a):
                raise ValueError("道具がありません")
            extra_bold = 0.0
            if a.get("cosplay"):
                o = dict(self.costumes(char, c)).get(how)
                if not o or how == c.get("costume"):
                    raise ValueError("その衣装はありません")
                extra_bold = float(self.sc("costume_k", 0.5)) * float(o.get("bold") or 0)
            p = c.get("posture") if c.get("posture") in (a.get("postures") or []) else (a.get("postures") or [None])[0]
            cond = (c["cond"] in ("mine", "hers") if c.get("cond") else how == "cond") if a.get("insert") else None
            req = {"kind": "act", "act": aid, "posture": p, "cond": cond,
                   "bold": float(a["bold"]) + float(pos.get(p, {}).get("bold", 0)) + extra_bold, "j": self._req(a, pos.get(p))}
            if a.get("cosplay"):
                req["costume"] = how
        elif kind == "posture":
            a = acts.get(c.get("act") or "")
            if not a or arg not in (a.get("postures") or []) or arg == c.get("posture"):
                raise ValueError("いまはできません")
            req = {"kind": "posture", "posture": arg, "bold": float(a["bold"]) + float(pos[arg].get("bold", 0)),
                   "j": self._req(a, pos[arg])}
        elif kind == "undress":
            if arg not in self.her_removable(c):
                raise ValueError("いまは脱がせられません")
            req = {"kind": "undress", "part": arg, "bold": float(self.part_defs("her")[arg].get("bold", 4))}
        else:
            raise ValueError("選べないものです")
        return self._request(char, st, c, req, now)

    def _request(self, char, st, c, req, now, gave=False):
        """あなたが頼んだこと: 相手が決める (渋々も含めて受ければ進む). 断られたら「それでも頼む」の窓."""
        app = self.app
        extra = 0.0
        a_req = self.acts()[req["act"]] if req.get("kind") == "act" else {}
        if a_req.get("insert") and not a_req.get("anal") and not req.get("cond"):
            extra = -(1 - self.I.vals(char)["raw"]) * float(self.sc("raw_insert", 14))     # 着けずに: 嫌がる人が多い
        if a_req.get("lube") and not self.lube_ok(char, st, c):
            extra -= float(self.sc("lube_k", 14))      # ローションが無い: 後ろ・尿道はほぼ受けない人が多い (段 4)
        s = {}
        if gave:
            feel = "reluctant"
        else:
            ctx = app.context(char, st, datetime.fromtimestamp(now))
            s = self.I.feel(char, st, ctx, now, bold=req["bold"], extra=extra, req=req.get("j"))
            feel = s["feel"]
            if feel in ("refuse", "angry"):
                hard = s.get("hard")
                c["req"] = dict(req, feel=feel, score=s["score"], need=s["need"], wall=bool(s["wall"] or hard))
                key = "intim.s.refuse_angry" if feel == "angry" else "intim.s.refuse_ng" if hard in ("ng", "like_only") \
                    else "intim.s.refuse_play" if hard == "play" else "intim.s.refuse"
                text = self._say(char, c, key, now)
                if hard == "ng":                      # はっきり断られて, NG だと知ることがある
                    for t in s.get("ng") or []:
                        note = self.I.learn_tag(char, st, t, float(self.I.P("learn_ng", 0.7)), now)
                        if note:
                            self._log(c, "note", note, now)
                self._new_beat(c, "refused", now, text=text)
                app.trace.add("intim", "場面で断られた", char["id"], now, req={k: x for k, x in req.items() if k != "j"}, feel=feel,
                              score=round(s["score"], 1), need=round(s["need"], 1), wall=s["wall"], hard=hard)
                return None
        c["now"] = feel
        if feel == "reluctant":
            c["reluctant"] = c.get("reluctant", 0) + 1
        self._apply(char, st, c, req, now, by="you")
        text = self._say(char, c, "intim.s.ok_" + feel, now) if random.random() < 0.4 or feel == "reluctant" else None
        if feel == "eager":                           # 好きなことで乗ってきた: 好きだと知ることがある
            for t in s.get("like") or []:
                note = self.I.learn_tag(char, st, t, float(self.I.P("learn_like_req", 0.3)), now)
                if note:
                    self._log(c, "note", note, now)
        return self._turn(char, st, c, now, said=text)

    def _ask_pref(self, char, st, c, now):
        """場面の中で「どういうのが好き？」と聞く. 答えるかは相手しだい (場面の中のほうが答えやすい). 相手の番には回さない."""
        c["asked"] = True
        self._log(c, "me", "（どういうのが好きか、聞いてみた）", now)
        out = self.I.ask_pref(char, st, now, scene=True)
        key = {"answer": "intim.s.pref", "all": "intim.s.pref_all"}.get(out["kind"], "intim.s.pref_dodge")
        text = self.I.line(char, key).replace("{ans}", out["ans"] or "")
        self._log(c, "her", text, now)
        self._new_beat(c, "go", now, text=text)
        return None

    def _apply(self, char, st, c, req, now, by):
        """頼んだこと / 相手が決めたこと を場面に写す (行為・体勢・脱ぐ・避妊具)."""
        acts, pos = self.acts(), self.postures()
        k = req["kind"]
        if k == "act":
            a = acts[req["act"]]
            if a.get("insert") and c.get("cond") is None:
                if req.get("cond"):
                    if self.app.items.count("condom") > 0:
                        self.app.items.add("condom", -1)
                        c["cond"] = "mine"
                        self._note(char, c, "cond_mine", now)
                    else:
                        c["cond"] = "hers"
                        self._note(char, c, "cond_hers", now)
                else:
                    c["cond"] = "none"
                    self._note(char, c, "cond_none", now)
            if a.get("insert"):
                c["deep"] = True
            c["act"], c["posture"], c["act_turns"] = req["act"], req.get("posture"), 0
            self._log(c, "me" if by == "you" else "note", self._fmt(char, "（%s）" % (a["do"] if by == "you" else a["her_do"])), now)
            self._use_items(char, st, c, a, req, now, by)
        elif k == "posture":
            c["posture"] = req["posture"]
            self._note(char, c, "posture" if by == "you" else "her_posture", now, posture=pos[req["posture"]]["label"])
        elif k == "undress":
            c["her"][req["part"]] = False
            self._note(char, c, "undress" if by == "you" else "her_undress", now, part=self.part_defs("her")[req["part"]]["label"])
            self._set_dress(char, st, c)

    def _use_items(self, char, st, c, a, req, now, by):
        """道具・ローション・衣装を場面に写す (段 4). 減る物 (浣腸・ローション) はあなたの物なら減らす."""
        app = self.app
        r = self.I.rec(char, st)
        for iid in a.get("items") or []:
            if self.item_src(char, st, c, iid, by) == "hers" and iid not in (c.get("shown") or []):
                c.setdefault("shown", []).append(iid)            # 相手が自分の道具を出してきた: 知る (次からは頼める)
                seen = r.setdefault("toys_seen", [])
                if iid not in seen:
                    seen.append(iid)
                self._note(char, c, "her_toy", now, item=self.item_name(iid))
        for iid in a.get("use") or []:
            if self.item_src(char, st, c, iid, by) == "mine":
                app.items.add(iid, -1)
        if a.get("lube") and not c.get("lube"):
            src = self.item_src(char, st, c, "lotion", by)
            if src:
                c["lube"] = src
                if src == "mine":
                    app.items.add("lotion", -1)
                self._note(char, c, "lube", now)
        if a.get("cosplay") and req.get("costume"):
            o = dict(self.costumes(char, c)).get(req["costume"]) or {}
            c["costume"] = req["costume"]
            c["her"] = {"dress": True, "bra": True, "panties": True}      # 着替えた: 衣装 1 枚 (と下着)
            c["base"] = {"pos": o.get("pos", ""), "neg": o.get("neg", ""), "coord": None}
            if c.get("hotel"):
                fee = int(self.sc("costume_fee", 1000))
                app.life.move(None, dp=-fee, cat="social", note="衣装の貸し出し（%s）" % app.places.label("love_hotel"))
                self._log(c, "note", NOTE["costume_rent"].replace("{item}", o.get("name", "")) % format(fee, ","), now)
            self._note(char, c, "costume", now, item=o.get("name", ""))
            self._set_dress(char, st, c)

    @staticmethod
    def item_name(iid):
        from .items import CATALOG
        return (CATALOG.get(iid) or {}).get("name", iid)

    # ------------------------------------------------------------------ 一手 (時間・体・高まり)
    def _turn(self, char, st, c, t, said=None):
        """行為が一手ぶん進む: 二人の体力・清潔・相手の高まり. 相手が達する・合図・終えたい はここで決まる."""
        app = self.app
        v, r = self.I.vals(char), self.I.rec(char, st)
        a = self.acts().get(c.get("act") or "")
        p = self.postures().get(c.get("posture") or "") or {}
        c["turns"] += 1
        if not a:
            self._pic(char, st, c, t)
            self._new_beat(c, "go", t)
            return None
        c["act_turns"] = c.get("act_turns", 0) + 1
        e = float(a.get("energy", 0.3)) + float(p.get("energy", 0))
        u = random.uniform(0.8, 1.2)
        fg = (self.sc("feel_gain", {}) or {}).get(c.get("now"), 1.0)
        j = self._req(a, p)                           # 段 3: 好みの役の合い方・好きなタグ・感じやすい所
        ts = self.I.tagset(char)
        fit = self.I.role_fit(char, j["lead"], j["dom"])
        liked = [x for x in j["tags"] if ts.get(x) == "like"]
        gk = (1 + float(self.I.P("gain_role", 0.25)) * max(-1.0, min(1.0, fit))) * (1 + (float(self.I.P("gain_like", 0.35)) if liked else 0.0)) \
            * float(self.I.zones(char).get(a.get("zone") or "", 1.0))
        r["arousal"] = min(100.0, r["arousal"] + float(a.get("gain", 5)) * fg * gk * (0.7 + 0.6 * r["want"] / 100.0) * u)
        if liked and r["arousal"] > 40:
            for x in liked:
                note = self.I.learn_tag(char, st, x, float(self.I.P("learn_like_turn", 0.08)), t)
                if note:
                    self._log(c, "note", note, t)
        app.apply_effects(st, {"energy": -e * float(self.sc("her_energy", 0.9)), "hygiene": -e * float(self.sc("her_hygiene", 1.0))}, t)
        app.life.tire(e * float(self.sc("you_stamina", 0.9)))
        bd = app.body.rec()
        bd["clean"] = max(0.0, float(bd["clean"]) - e * float(self.sc("you_clean", 1.0)))
        if r["arousal"] >= float(self.sc("climax_at", 100)):
            A = self.I.cfg().get("after") or {}
            c["her_climax"] += 1
            r["arousal"] = 0.0
            r["want"] = max(0.0, r["want"] - float(A.get("want_drop", 40)) * random.uniform(0.7, 1.2))
            lo, hi = A.get("refract_h", [0.5, 3.0])
            r["ref_until"] = t + (lo + (hi - lo) * (1 - v["refract"])) * 3600
            r["unmet"] = r["unmet"] * float(A.get("unmet_keep", 0.4))
            self._note(char, c, "her_climax", t)
            c["climax_now"] = True
            self._say(char, c, "intim.s.climax", t)
            self._pic(char, st, c, t)
            c["climax_now"] = False
            if random.random() > v["refract"] or r["want"] < 25:
                text = self._say(char, c, "intim.s.done", t)
                self._new_beat(c, "done", t, text=text)
                return None
            self._say(char, c, "intim.s.more", t)
        else:
            if said is None and random.random() < 0.5:
                if a.get("play") and random.random() < 0.6:     # 強引なプレイ: 乗っている側のひと言 (嫌がる演技はしない. 本当の合図は切れ目で)
                    self._say(char, c, "intim.s.play_top" if j["dom"] > 0 else "intim.s.play_sub", t)
                else:
                    self._say(char, c, "intim.s.moan_high" if r["arousal"] >= 60 else "intim.s.moan_low", t)
            self._pic(char, st, c, t)
        if app.life.stamina() < float(self.sc("you_tired", 6)):
            return self._end(char, st, c, t, "you_tired")
        if st["params"].get("energy", 50) < float(self.sc("done_tired", 8)):
            text = self._say(char, c, "intim.s.done", t)
            self._new_beat(c, "done", t, text=text)
            return None
        lvl = v["open"] + r["fam"]
        bold = float(a["bold"]) + float(p.get("bold", 0))
        ps = float(self.sc("stop_base", 0.01)) + (float(self.sc("stop_reluctant", 0.06)) if c.get("now") == "reluctant" else 0.0) \
            + (float(self.sc("stop_wall", 0.08)) if lvl - bold < 0.8 else 0.0) \
            + float(self.sc("stop_tired", 0.004)) * max(0.0, 25 - st["params"].get("energy", 50)) \
            + float(self.I.P("stop_tag", 0.03)) * min(2, len([x for x in j["tags"] if ts.get(x) != "like"])) \
            + float(self.I.P("stop_role", 0.02)) * max(0.0, -fit) \
            + (float(self.sc("lube_stop", 0.05)) if a.get("lube") and not c.get("lube") else 0.0) + float(a.get("risk", 0))
        #   段 3: 好きでないタグ (NG に近い)・役が好みから外れている. 段 4: ローション無しの後ろ・尿道 (痛い), 道具の危うさ (risk)
        if random.random() < ps and not nsfwlab_mod.yes(app):     # 相手の合図 (やめてと言う. 確かめ用の「断らない」では出さない)
            if a.get("gag"):                          # 口枷: 言葉では言えない. 決めておいた手の合図で
                self._note(char, c, "gag_sign", t)
                self._new_beat(c, "stop", t, text=self._fmt(char, NOTE["gag_sign"]))
                app.trace.add("intim", "相手の合図 (手で)", char["id"], t, p=round(ps, 3), act=c["act"])
                return None
            text = self._say(char, c, "intim.stop", t)
            self._new_beat(c, "stop", t, text=text)
            app.trace.add("intim", "相手の合図", char["id"], t, p=round(ps, 3), act=c["act"])
            return None
        self._new_beat(c, "go", t)
        return None

    # ------------------------------------------------------------------ 相手の番
    def _her_turn(self, char, st, c, t):
        """相手が選ぶ: 続ける / 行為を変える (自分で脱ぐ・こちらを脱がせることも) / 体勢を変えたいと言う / 自分で脱ぐ."""
        v, r = self.I.vals(char), self.I.rec(char, st)
        acts, pos = self.acts(), self.postures()
        lvl = v["open"] + r["fam"]
        cur = acts.get(c.get("act") or "")
        lead = float(self.sc("her_lead", 0.45)) * (1 + 0.6 * v["lead"])
        if cur and cur.get("insert"):
            lead *= 0.3                               # 入れている最中は, 行為は変えず体勢を変えるほうへ
        if not cur or random.random() < lead * (0.4 if c.get("act_turns", 0) < 3 else 1.0):
            pick = self._her_pick(char, st, c, lvl)
            if pick:
                a = acts[pick["act"]]
                for p in a.get("her") or []:          # 要る服は, 自分で脱ぐ
                    for q in ([p] if p in c["her"] else ["dress"] if p in ("top", "bottom") and "dress" in c["her"] else []):
                        if c["her"].get(q):
                            c["her"][q] = False
                            self._note(char, c, "her_undress", t, part=self.part_defs("her")[q]["label"])
                for p in a.get("you") or []:          # こちらの服は, 脱がせてくる
                    if c["you"].get(p):
                        c["you"][p] = False
                        self._note(char, c, "her_undress_you", t, part=self.part_defs("you")[p]["label"])
                self._set_dress(char, st, c)
                self._apply(char, st, c, pick, t, by="her")
                c["now"] = "eager"                    # 自分から選んだ
                ts = self.I.tagset(char)
                for x in a.get("tags") or []:         # 好きなことを自分から: 好きだと知ることがある (段 3)
                    if ts.get(x) == "like":
                        note = self.I.learn_tag(char, st, x, float(self.I.P("learn_like_her", 0.35)), t)
                        if note:
                            self._log(c, "note", note, t)
                return self._turn(char, st, c, t, said=self._say(char, c, "intim.s.her_lead", t))
        if cur and random.random() < float(self.sc("her_posture_ask", 0.12)) * (2.5 if cur.get("insert") else 1.0):
            ts = self.I.tagset(char)
            cands = [p for p in cur.get("postures") or [] if p != c.get("posture") and p in pos
                     and float(cur["bold"]) + float(pos[p].get("bold", 0)) <= lvl
                     and not any(ts.get(x) == "ng" for x in pos[p].get("tags") or [])]
            if cands:
                p = max(cands, key=lambda x: self.I.role_fit(char, *self.I.role_of(cur, pos[x])) + random.uniform(0, 0.6))
                self._note(char, c, "ask_posture", t, posture=pos[p]["label"])
                text = self._say(char, c, "intim.s.ask_posture", t)
                self._new_beat(c, "ask", t, text=text, posture=p)
                return None
        if r["arousal"] > 30 and random.random() < float(self.sc("her_undress", 0.18)):
            hd = self.part_defs("her")
            cands = [p for p in self.her_removable(c) if float(hd[p].get("bold", 4)) <= lvl]
            if cands:
                part = min(cands, key=lambda x: float(hd[x].get("bold", 4)))
                self._apply(char, st, c, {"kind": "undress", "part": part}, t, by="her")
                return self._turn(char, st, c, t, said=self._say(char, c, "intim.s.her_undress", t))
        return self._turn(char, st, c, t)

    def _her_pick(self, char, st, c, lvl):
        """相手が次にしたい行為: 自分の壁 (open + fam) の内側で, いまより少し先へ (高まりが高いほど先へ). 主導の好みで寄せる."""
        v, r = self.I.vals(char), self.I.rec(char, st)
        acts, pos = self.acts(), self.postures()
        cur = acts.get(c.get("act") or "")
        target = (float(cur["bold"]) if cur else 2.0) + r["arousal"] / 40.0
        hd = self.part_defs("her")
        ts = self.I.tagset(char)
        I = self.I
        best, bw = None, 0.0
        for a in acts.values():
            if a["id"] == c.get("act") or float(a["bold"]) > lvl or a.get("you_only") or not self.items_ok(char, st, c, a, who="her"):
                continue                              # 道具 (段 4): 持ち物にあるか, 自分の物
            if a.get("cosplay") and not [k for k, _o in self.costumes(char, c) if k != c.get("costume")]:
                continue
            if any(not self.her_off(c, p) and float(hd.get(p, hd.get("dress", {})).get("bold", 4)) > lvl for p in a.get("her") or []):
                continue                              # 自分では脱げない (壁の外) 服が要る
            if a.get("insert") and not a.get("anal") and not self._cond_have(c) and v["raw"] < 0.3:
                continue                              # 避妊具なしでは, 自分からは入れない人
            tags = a.get("tags") or []
            if any(ts.get(x) == "ng" for x in tags) or (a.get("like_only") and not all(ts.get(x) == "like" for x in tags)):
                continue                              # NG のタグ (段 3) は自分からは選ばない
            ps = [p for p in a.get("postures") or [] if p in pos and float(a["bold"]) + float(pos[p].get("bold", 0)) <= lvl
                  and not any(ts.get(x) == "ng" for x in pos[p].get("tags") or [])]
            if not ps:
                continue
            fits = {p: I.role_fit(char, *I.role_of(a, pos[p])) for p in ps}
            if a.get("play") and (max(fits.values()) < float(I.P("play_match", 0.35)) or r["arousal"] < 35):
                continue                              # 強引なプレイは, 好みが合い, 乗っているときだけ
            fit = max(fits.values())
            w = 2.718 ** (-((float(a["bold"]) - target) ** 2) / 2.0) * 2.718 ** (min(1.0, fit) - 1.0) \
                * (2.0 if any(ts.get(x) == "like" for x in tags) else 1.0) * random.uniform(0.5, 1.5)
            if cur and float(a["bold"]) < float(cur["bold"]) - 0.25:
                w *= 0.3                              # 前の段へ戻るのは, 先へ進むより少ない
            if w > bw:
                p = max(ps, key=lambda x: fits[x] + random.uniform(0, 0.6))
                best, bw = {"kind": "act", "act": a["id"], "posture": p, "cond": self._cond_have(c) if a.get("insert") else None}, w
                if a.get("cosplay"):
                    best["costume"] = random.choice([k for k, _o in self.costumes(char, c) if k != c.get("costume")])
        return best

    # ------------------------------------------------------------------ 答える
    def _answer(self, char, st, c, b, arg, now):
        k = b.get("kind")
        if k == "ask":
            if arg not in ("yes", "no"):
                raise ValueError("応じるか、このままか を選んでください")
            return self._answer_ask(char, st, c, arg, now)
        if k == "refused":
            if arg == "drop":
                self._log(c, "me", "（頼むのをやめた）", now)
                c.pop("req", None)
                self._new_beat(c, "go", now)
                return None
            if arg == "press":
                return self._press(char, st, c, c.get("req") or {}, now)
            raise ValueError("頼むのをやめるか、それでも頼むか を選んでください")
        if k == "stop":
            if arg == "stop":
                return self._end(char, st, c, now, "stop")
            if arg == "press":
                return self._press(char, st, c, {"kind": "continue", "feel": "stop"}, now)
            raise ValueError("やめるか、少しだけ続けたいと頼むか を選んでください")
        if k == "beg":
            if arg == "yes":
                self._log(c, "me", "（もう少しだけ、続けることにした）", now)
                c["now"] = "eager"
                return self._turn(char, st, c, now)
            if arg == "no":
                return self._beg_no(char, st, c, now)
            raise ValueError("受けるか、やっぱりやめるか を選んでください")
        if k == "raw":
            if arg == "out":
                return self._finish_you(char, st, c, "out", now)
            if arg == "press":
                return self._press(char, st, c, {"kind": "raw", "feel": "refuse"}, now)
            raise ValueError("外で終えるか、それでも頼むか を選んでください")
        if k == "done":                               # 相手がもう終えたい (達した・疲れた): 頼むのは合図と同じく「迫る」
            if arg == "end":
                return self._end(char, st, c, now, "done")
            if arg == "press":
                return self._press(char, st, c, {"kind": "continue", "feel": "stop"}, now)
            raise ValueError("終えるか、もう少しだけと頼むか を選んでください")
        raise ValueError("いまは答えるところではありません")

    def _answer_ask(self, char, st, c, ans, t):
        b = c.get("beat") or {}
        if ans == "yes" and b.get("posture"):
            self._apply(char, st, c, {"kind": "posture", "posture": b["posture"]}, t, by="her")
            c["now"] = "eager"
        else:
            self._log(c, "me", "（このままがいい、と伝えた）", t)
            self._say(char, c, "intim.s.posture_no", t)
        return self._turn(char, st, c, t)

    def _press(self, char, st, c, req, t):
        """断られた / 合図された / 中はだめと言われたあとに頼む (迫る): intimacy.press が決める. 折れなければ代償で終わる."""
        app = self.app
        r = self.I.rec(char, st)
        feel = req.get("feel", "refuse")
        cur = self.acts().get(c.get("act") or "") or {}
        play = req.get("kind") == "continue" and bool(cur.get("play"))     # 強引なプレイの途中の合図: 頼んでも折れない (渋々では続けない)
        r["refused"] = {"t": t, "kind": "stop" if feel == "stop" else "angry" if feel == "angry" else "refuse",
                        "score": req.get("score", 0), "need": req.get("need", 0), "wall": bool(req.get("wall")) or play}
        if req.get("kind") == "raw":                  # 中で出すのを断られた: 折れる近さは raw で (低い人ほど遠い)
            r["refused"].update(kind="refuse", score=(self.I.vals(char)["raw"] - 0.5) * 50, need=0, wall=False)
        out = self.I.press(char, st, t)
        c.pop("req", None)
        self._log(c, "me", "（それでも、と頼んだ）", t)
        if out["out"] == "gave_in":
            r["gave_in"] = self.I._recent(r.get("gave_in"), t, self.I.c("push_no", "gave_in_days", 30)) + [{"t": t}]
            c["gave"] = True
            text = self._say(char, c, "intim.s.gave_in", t)
            if req.get("kind") == "raw":
                return self._fin_in(char, st, c, t, asked=True)
            if req.get("kind") in ("act", "posture", "undress"):
                if (req.get("j") or {}).get("play"):   # 守り: 渋々の強引なプレイは作らない (折れても, その頼みは進めない)
                    c["now"] = "reluctant"
                    c["reluctant"] = c.get("reluctant", 0) + 1
                    return self._turn(char, st, c, t, said=text)
                return self._request(char, st, c, req, t, gave=True)
            c["now"] = "reluctant"
            c["reluctant"] = c.get("reluctant", 0) + 1
            return self._turn(char, st, c, t, said=text)
        note = self.I.push_no(char, st, out["rf"], t)
        if note:
            self._log(c, "note", note, t)
        return self._end(char, st, c, t, "push_no", effects=False)

    # ------------------------------------------------------------------ あなたがやめる
    def _you_stop(self, char, st, c, t):
        """あなたがやめる (合図): 相手は止まる. 高まり・欲求が高いと「もう少しだけ」と頼み込むことがある."""
        v, r = self.I.vals(char), self.I.rec(char, st)
        self._log(c, "me", "（ここでやめよう、と伝えた）", t)
        b = c.get("beat") or {}
        if b.get("kind") in ("go", "ask", "refused") and c.get("act") and not c.get("begged"):
            pb = float(self.sc("beg_base", 0.08)) + float(self.sc("beg_want", 0.35)) * max(0.0, (r["want"] - 55) / 45.0) \
                + float(self.sc("beg_arousal", 0.25)) * r["arousal"] / 100.0 + float(self.sc("beg_dom", 0.2)) * max(0.0, v["dom"])
            if random.random() < min(float(self.sc("beg_max", 0.6)), pb):
                c["begged"] = True
                text = self._say(char, c, "intim.s.beg", t)
                self._new_beat(c, "beg", t, text=text)
                self.app.trace.add("intim", "やめると言ったら, 頼み込まれた", char["id"], t, p=round(pb, 3))
                return None
        return self._end(char, st, c, t, "cut")

    def _beg_no(self, char, st, c, t):
        """頼み込まれても断った: 相手は必ず引き下がる. 動くのは相手の値だけ."""
        app = self.app
        r = self.I.rec(char, st)
        D = self.I.cfg().get("declined") or {}
        bother = _clip(self.I.vals(char)["bother"] * (0.6 + 0.4 * r["want"] / 100.0), 0.05, 1.3)
        eff, _ = app.bonds.realize(char, st, {"mood": float(D.get("mood", -6)) * bother}, "_intim_no", t)
        app.apply_effects(st, app.trait_effects(char, eff), t)
        r["unmet"] = min(100.0, r["unmet"] + float(D.get("unmet", 8)) * bother)
        app.regard.sign(char, st, "intim_no", t, k=bother * 0.5)
        self._log(c, "me", "（やっぱり、やめておいた）", t)
        self._say(char, c, "intim.s.beg_no", t)
        return self._end(char, st, c, t, "cut", effects=True, quiet_line=True)

    # ------------------------------------------------------------------ 達する (あなた)
    def _finish_you(self, char, st, c, where, t):
        app = self.app
        v, r = self.I.vals(char), self.I.rec(char, st)
        if where == "out":
            c["fin"] = "out"
            self._note(char, c, "fin_out", t)
        elif where == "condom":
            c["fin"] = "condom"
            self._note(char, c, "fin_condom", t)
        elif where == "ask":                          # 中に出していいか聞く: 相手が決める (raw が主. 低い人は高まりでも動かない)
            self._log(c, "me", "（中に出してもいいか、聞いた）", t)
            p = self.raw_p(char, st)
            app.trace.add("intim", "中に出していいか聞いた", char["id"], t, p=round(p, 3), raw=round(v["raw"], 3))
            if random.random() < _clip(p, 0.0, 0.97) or nsfwlab_mod.yes(app):
                self._say(char, c, "intim.s.raw_yes", t)
                return self._fin_in(char, st, c, t, asked=True)
            text = self._say(char, c, "intim.s.raw_no", t)
            self._new_beat(c, "raw", t, text=text)
            return None
        elif where == "raw":                          # 聞かずに中で: 気づいて止められるか, 止められずに終われば重く響く
            p = float(self.sc("notice_base", 0.45)) + float(self.sc("notice_raw", 0.35)) * (1 - v["raw"])
            if random.random() < _clip(p, 0.05, 0.95):
                c["fin"] = "out"
                self._say(char, c, "intim.s.noticed", t)
                self._note(char, c, "fin_stopped", t)
                eff, _ = app.bonds.realize(char, st, {"mood": -6, "trust": -3}, "_intim_push", t)
                app.apply_effects(st, app.trait_effects(char, eff), t)
                app.regard.sign(char, st, "intim_pushed", t, k=0.5)
                c["reluctant"] = c.get("reluctant", 0) + 1
                app.trace.add("intim", "聞かずに中で出そうとして, 止められた", char["id"], t, p=round(p, 3))
            else:
                app.trace.add("intim", "聞かずに中で出した", char["id"], t, p=round(p, 3))
                self._fin_in(char, st, c, t, asked=False, end=False)
                note = self.I.push_no(char, st, {"kind": "refuse", "wall": False}, t)
                if note:
                    self._log(c, "note", note, t)
                return self._end(char, st, c, t, "push_no", effects=False)
        self._pic(char, st, c, t)
        return self._end(char, st, c, t, "fin")

    def raw_p(self, char, st):
        """避妊具なしで中に出していいかと聞かれて, いいと言う見込み. raw (個人のくじ) が主で, 付き合っている・信頼・慣れで少し.
        その場の高まりで受けやすくなるのは raw がもともと raw_arousal_from 以上の人だけ (低い人は高まっても動かない)."""
        v, r = self.I.vals(char), self.I.rec(char, st)
        S = lambda k, d: float(self.sc(k, d))     # noqa: E731
        p = v["raw"] + (S("raw_lover", 0.12) if self.app.love.lover(char["id"]) else 0.0) \
            + S("raw_trust", 0.1) * (st["params"].get("trust", 50) - 50) / 50.0 \
            + S("raw_fam", 0.1) * r["fam"] / max(1.0, v["cap"]) \
            + (S("raw_arousal", 0.15) * r["arousal"] / 100.0 if v["raw"] >= S("raw_arousal_from", 0.25) else 0.0)
        return _clip(p, 0.0, 0.97)

    def _fin_in(self, char, st, c, t, asked, end=True):
        r = self.I.rec(char, st)
        c["fin"] = "in"
        self._note(char, c, "fin_in", t)
        if not (self.acts().get(c.get("act") or "") or {}).get("anal"):     # 後ろ (段 3) は妊娠に関わらない: 記録しない・あとで不安を言わない
            c["raw_in"] = True
            r["log"] = ((r.get("log") or []) + [{"t": t, "asked": bool(asked)}])[-60:]     # 将来の妊娠の機能のため. いまは何にも使わない
        self._pic(char, st, c, t)
        if end:
            return self._end(char, st, c, t, "fin")
        return None

    # ------------------------------------------------------------------ 中断
    def interrupt(self, now, why="other"):
        """ほかのコマンド (other) / 電話 (phone) で, 途中で終わる. 終わったらその結果."""
        c = self.rec()
        if not c:
            return None
        app = self.app
        if c["cid"] not in app.chars:
            app.presence.rec().pop(KEY, None)
            return None
        ended = self.tick(now)
        if ended:
            return ended
        c = self.rec()
        if not c:
            return None
        return self._end(app.char(c["cid"]), app.state(c["cid"]), c, now, why)

    def end(self, now=None):
        """画面の「やめる」(合図と同じ)."""
        r = self.move("stop", now=now)
        return r.get("ended")

    # ------------------------------------------------------------------ 終わる
    def _end(self, char, st, c, t, why, effects=True, quiet_line=False):
        """場面を終える: あとの値 (intimacy.after / cut) と, 相手のひと言・要約を相手のログに."""
        app = self.app
        cid = char["id"]
        app.presence.rec().pop(KEY, None)
        ov = st.get("override") or {}
        if ov.get("activity") == "intim":
            st["override"] = None
        r = self.I.rec(char, st)
        mins = max(1, int(round((t - c["t"]) / 60.0)))
        frac = _clip(c.get("turns", 0) / 12.0, 0.15, 1.0)
        s = {"feel": "reluctant" if c.get("reluctant", 0) >= 2 else c.get("feel"),      # 渋々が重なった場面は, 渋々だったことに
             "by": c.get("by"), "gave": c.get("gave"), "climax": c.get("her_climax", 0) > 0, "deep": c.get("deep"),
             "frac": frac, "fin": c.get("fin"), "raw_in": c.get("raw_in"), "t0": c["t"], "scene": True}
        last = None
        if why == "mode":
            st.pop("intim_dress", None)
            app.trace.add("intim", "場面を打ち切った (モード・対象)", cid, t)
        elif effects and why in ("fin", "done", "you_tired"):
            last = self.I.after(char, st, t, dict(s, stop=False))
        elif effects and why == "stop":              # 相手の合図で止まった
            last = self.I.after(char, st, t, dict(s, stop=True))
        elif effects and why in ("cut", "phone", "other", "idle", "apart", "someone"):
            last = self.I.cut(char, st, t, said=False, cur={"t": c["t"], "until": c["t"] + 12 * 60, "feel": s["feel"],
                                                             "gave": c.get("gave"), "frac": frac})
            if why == "someone":
                app.apply_effects(st, {"shyness": 10, "mood": -2}, t)
            if quiet_line:
                last = None
        if why != "mode":
            if self.cloth_key(c) and why not in ("apart",):
                self._set_dress(char, st, c, until=self.mess_until(char, st, t))
            else:
                st.pop("intim_dress", None)
            r["last"] = t
            if c.get("turns", 0) >= 2:
                r["n"] = int(r.get("n", 0)) + 1
        note = END_NOTE.get(why)
        lines = [x["text"] for x in c.get("log", [])[-3:] if x["who"] == "note" and x["t"] >= t - 1]
        text = "（%d分ほど、二人で過ごした）" % mins
        if note:
            text += "\n" + self._fmt(char, note)
        elif lines:
            text += "\n" + "\n".join(lines)
        if last:
            text += "\n「%s」" % last
            self._log(c, "her", last, t)
        if why != "mode":
            app.her_says(cid, text, "二人で過ごした", "🌙", t)
        app.trace.add("intim", "場面が終わった", cid, t, why=why, mins=mins, turns=c.get("turns", 0), climax=c.get("her_climax", 0),
                      fin=c.get("fin"), gave=c.get("gave"), reluctant=c.get("reluctant", 0), pics=c.get("pics", 0))
        app.presence.save()
        app.save_state(cid)
        out = {"cid": cid, "name": char.get("name", ""), "why": why, "mins": mins, "last": last,
               "note": self._fmt(char, note) if note else "", "id": uuid.uuid4().hex[:8]}
        self._last = dict(out, at=time.time())
        return out

    # ------------------------------------------------------------------ 絵
    def _sig(self, c):
        her = ",".join(sorted(p for p, on in c["her"].items() if not on))
        return "|".join(str(x) for x in (c.get("act"), c.get("posture"), her, c.get("cond"), c.get("fin"), bool(c.get("climax_now"))))

    def _pic(self, char, st, c, t, force=False):
        """行為・体勢・服・達したところ が変わったら絵の記録を作る. 生成中なら作らず次に回す (前の絵のまま).
        force: 変わっていなくても・自動生成がオフでも作る (NSFW の確かめ用の画面の「この絵を作り直す」. core/nsfwlab.py)."""
        app = self.app
        sig = self._sig(c)
        if (sig == c.get("sig") and not force) or not c.get("act"):
            return None
        if (not app.settings.get("auto_generate") and not force) or not self.I.shown(char):
            c["sig"] = sig
            return None
        j = app.jobs.get(c.get("job") or "")
        if j and j.get("status") in ("queued", "running"):
            return None
        act = self.pic_act(c)
        dt = datetime.fromtimestamp(t)
        self._set_dress(char, st, c)
        pos, neg, parts = app.build_prompt(char, st, dt, act)
        scene = app.scene_at(char, st, dt)
        last = next((x["text"] for x in reversed(c.get("log") or []) if x["who"] == "her"), "")
        e = app._new_entry(char["id"], t, act, ("「%s」" % last) if last else "", {}, scene, dt, pos, neg, parts)
        e["intim"] = True
        job = app._present_image(char["id"], e)
        app.save_log(char["id"])
        c.update(sig=sig, entry=e["id"], job=job)
        c["pics"] = c.get("pics", 0) + 1
        return e

    def pic_act(self, c):
        """絵に使う行動の形 (行為の層 + 体勢・一人称・避妊具・達した の層). 行為が無ければ None. あなた (男) は描かない."""
        if not c.get("act"):
            return None
        a = self.acts()[c["act"]]
        more = []
        if c.get("posture"):
            more.append({"src": "体勢: " + self.postures()[c["posture"]]["label"], "key": "intim.posture." + c["posture"]})
        more.append({"src": "一人称", "key": "intim.pov"})          # 絵は相手だけ: あなた (男) は映さない. あなたの服も絵には出ない
        if a.get("insert") and c.get("cond") in ("mine", "hers") and not c.get("fin"):
            more.append({"src": "避妊具", "key": "intim.condom"})
        if c.get("fin"):
            more.append({"src": "達した", "key": "intim.fin." + c["fin"]})
        if c.get("climax_now"):
            more.append({"src": "相手が達した", "key": "intim.her_climax"})
        return {"id": "_intim", "name": a["label"], "icon": "🌙", "pkey": "intim.act." + a["id"], "more": more}

    # ------------------------------------------------------------------ 画面
    def view(self, now=None):
        now = now or time.time()
        c = self.rec()
        if not c or c["cid"] not in self.app.chars:
            return None
        app = self.app
        char, st = app.char(c["cid"]), app.state(c["cid"])
        b = c.get("beat") or {}
        a = self.acts().get(c.get("act") or "")
        p = self.postures().get(c.get("posture") or "")
        hd, yd = self.part_defs("her"), self.part_defs("you")
        out = {"cid": c["cid"], "name": c.get("name", ""), "t": c["t"], "mins": int((now - c["t"]) // 60), "entry": c.get("entry"),
               "act": a["label"] if a else None, "posture": p["label"] if p else None,
               "her_wear": [hd[x]["label"] for x, on in c["her"].items() if on and x in hd],
               "you_wear": [yd[x]["label"] for x, on in c["you"].items() if on],
               "cond": c.get("cond"), "log": c.get("log", [])[-10:], "known": self.I.known_words(st)}
        if b:
            out["beat"] = {"id": b["id"], "kind": b["kind"], "text": b.get("text"), "left": max(0, int(-(-(b["due"] - now) // 1)))}
            k = b["kind"]
            if k == "go":
                out["opts"] = self.options(char, st, c)
            else:
                out["answers"] = {
                    "ask": [{"id": "yes", "label": "応じる"}, {"id": "no", "label": "このままがいい"}],
                    "refused": [{"id": "drop", "label": "頼むのをやめる"}, {"id": "press", "label": "それでも頼む"}],
                    "stop": [{"id": "stop", "label": "やめる"}, {"id": "press", "label": "少しだけ続けたいと頼む"}],
                    "beg": [{"id": "yes", "label": "受ける"}, {"id": "no", "label": "やっぱりやめる"}],
                    "raw": [{"id": "out", "label": "外で終える"}, {"id": "press", "label": "それでも頼む"}],
                    "done": [{"id": "end", "label": "終える"}, {"id": "press", "label": "もう少しだけと頼む"}]}.get(k, [])
        return out
