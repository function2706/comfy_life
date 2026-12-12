"""行為の文法 (S123 = A103 段 1): 行為 = 「〈媒体〉で〈部位〉を〈型〉する」. 定義は defaults/intimacy.json の body.

- 主導は媒体の持ち主 (who). you = あなたが媒体を持つ (あなたのコマンド) / her = 相手が媒体を持つ (相手が自分から. 段 1 では相手の番で選ぶだけ.
  応じる / 断る の自律は段 3).
- 成り立つ組 = 媒体が出せる型 (do) と 部位が受けられる型 (take) の突き合わせ. 表を部位 × 部位で持たない. 道具は型を書くだけ.
- 体は男女で違う (膣は相手だけ・局部の出せる型 / 受けられる型が違う). あなたが男・相手が女 (いまのキャラは全員そう).
- ここは場面の状態を見ない (どの組が成り立つか・その組の中身だけ). 服・着けた道具 (状態スロット)・持ち物で使えるかは core/intimscene.py.
- 一覧 (catalog) は定義から一度だけ作る. 行為の id は "<who>.<媒体>.<部位>.<型>" (媒体は部位の id か道具の id).
- 体勢 (S124 = A103 段 2) = 二人それぞれの姿勢の組. id は "<相手の姿勢>.<あなたの姿勢>" (後ろに ~ = 後ろから. 向き合っていない).
  行為ごとに成り立つ組は pose_rules (先に合うもの) か, 部位の領域の表 pose_regions ("媒体の領域>対象の領域" → "媒体の持ち主の姿勢/対象の
  持ち主の姿勢") で決まる. 行為の中身は変えず, 呼び名 (pose_names. 無ければ「相手が〜、あなたが〜」)・絵の層・判定の役だけを変える.
  場所 (鏡の前・窓際・浴室. places) は体勢に添えるもの (相手の姿勢しだいで行ける. 浴室でしかできない行為は place_rules).
"""
import math

SEX = {"you": "you", "her": "her"}         # 媒体の持ち主の体. 対象はもう片方
OTHER = {"you": "her", "her": "you"}


def _clip(x, lo, hi):
    return max(lo, min(hi, x))


def _hit(rule_v, v):
    return rule_v is None or (v in rule_v if isinstance(rule_v, list) else v == rule_v)


class Body:
    def __init__(self, cfg):
        self.cfg = cfg or {}
        self._cat = None

    # ------------------------------------------------------------------ 定義
    def parts(self):
        return {p["id"]: p for p in self.cfg.get("parts") or []}

    def types(self):
        return {t["id"]: t for t in self.cfg.get("types") or []}

    def tools(self):
        return {t["id"]: t for t in self.cfg.get("tools") or []}

    def gear(self):
        return {g["id"]: g for g in self.cfg.get("gear") or []}

    def garments(self, who):
        return {g["id"]: g for g in (self.cfg.get("garments") or {}).get(who) or []}

    def named(self):
        return {(n["who"], n["media"], n["target"], n["type"]): n for n in self.cfg.get("named") or []}

    def poses(self):
        return {p["id"]: p for p in self.cfg.get("poses") or []}

    def places(self):
        return {p["id"]: p for p in self.cfg.get("places") or []}

    def words(self):
        """言葉の軸 (S125): {id: 定義}. 行為と同じ番に重ねて言う."""
        return {w["id"]: w for w in self.cfg.get("words") or []}

    def solos(self):
        """自分が自分に (S125 の特例): 行為と同じ形の {id: 行為}. id は "solo.<定義の id>". 媒体も対象も, する人 (who) の体.
        solo = True. ask = 見せてと頼むときの呼び名. 一度だけ作る."""
        if getattr(self, "_solo", None) is None:
            self._solo = {}
            for s in self.cfg.get("solo") or []:
                a = self._solo_act(s)
                if a:
                    self._solo[a["id"]] = a
        return self._solo

    def has_part(self, who, pid):
        p = self.parts().get(pid) or {}
        return bool(p) and p.get("sex") in (None, SEX[who])

    def take(self, who, pid):
        """その人の部位 pid が受けられる型."""
        p = self.parts().get(pid) or {}
        if not self.has_part(who, pid):
            return []
        return list(p.get("take_" + who, p.get("take")) or [])

    def does(self, who, pid):
        """その人の部位 pid が媒体として出せる型."""
        p = self.parts().get(pid) or {}
        if not self.has_part(who, pid):
            return []
        return list(p.get("do_" + who, p.get("do")) or [])

    def media_of(self, mid):
        """媒体の定義 (部位 / 手で持つ道具 / 着けた道具の媒体 = ペニバン): {kind: part / tool / gear, def}."""
        if mid in self.parts():
            return {"kind": "part", "def": self.parts()[mid]}
        if mid in self.tools():
            return {"kind": "tool", "def": self.tools()[mid]}
        for g in self.gear().values():
            if (g.get("media") or {}).get("id") == mid:
                return {"kind": "gear", "def": dict(g["media"], gear=g["id"])}
        return None

    def m_label(self, mid):
        m = self.media_of(mid) or {}
        return (m.get("def") or {}).get("label", mid)

    def region(self, mid):
        m = self.media_of(mid) or {}
        if m.get("kind") == "part":
            return m["def"].get("region", "upper")
        return "lower" if m.get("kind") == "gear" else "upper"      # 手で持つ道具は手の領域, 着けた道具 (ペニバン) は下半身

    # ------------------------------------------------------------------ 一覧
    def catalog(self):
        if self._cat is None:
            self._cat = self._build()
        return self._cat

    def get(self, aid):
        return self.catalog().get(aid)

    def every(self):
        """二人のあいだの組 (catalog) と 自分が自分に (solos) を合わせた一覧 (場面が引く. 一度だけ作る)."""
        if getattr(self, "_every", None) is None:
            self._every = dict(self.catalog(), **self.solos())
        return self._every

    def _build(self):
        out = {}
        P, K = self.parts(), self.types()
        for who in ("you", "her"):
            tgt = OTHER[who]
            medias = [(pid, self.does(who, pid)) for pid in P] + [(tid, list(t.get("do") or [])) for tid, t in self.tools().items()]
            if who == "her":                  # 着けた道具の媒体 (ペニバン): 段 1 は相手が着けるだけ
                medias += [((g["media"])["id"], list(g["media"].get("do") or [])) for g in self.gear().values() if g.get("media")]
            for mid, mdo in medias:
                m = self.media_of(mid)
                for tid in P:
                    takes = self.take(tgt, tid)
                    for k in mdo:
                        if k not in takes or k not in K:
                            continue
                        only = (P[tid].get("only") or {}).get(k)
                        if only and mid not in only:
                            continue
                        if m["kind"] == "tool" and m["def"].get("only") and tid not in m["def"]["only"]:
                            continue
                        a = self._act(who, mid, m, tid, k)
                        out[a["id"]] = a
        return out

    def _act(self, who, mid, m, tid, k):
        P, K = self.parts(), self.types()
        t, kd, md = P[tid], K[k], m["def"]
        tool = md if m["kind"] == "tool" else None
        mpart = md if m["kind"] == "part" else None
        nm = self.named().get((who, mid, tid, k))
        bold = float(t.get("bold", 3)) + float(kd.get("bold", 0)) + float((t.get("extra") or {}).get(k, 0)) \
            + float((mpart or {}).get("bold_m", 0)) + float((tool or {}).get("bold", 0)) + (1.5 if m["kind"] == "gear" else 0.0)
        if who == "you":                       # 相手が対象: 相手の部位の感じ方
            gain = float(t.get("gain", 2)) * float(kd.get("gain", 1)) * float((tool or {}).get("gain_k", 1))
            zone = t.get("zone")
        else:                                  # 相手が媒体: 相手がその部位で感じる分 (してあげている分は少し)
            gain = max(2.0, float((mpart or {}).get("gain_m", 2)) * float(kd.get("gain", 1)))
            zone = (mpart or {}).get("zone")
        actor_dom = float(kd.get("dom", 0)) + float((t.get("dom_t") or {}).get(k, 0))
        sign = -1 if who == "you" else 1      # キャラ側の役 (+ = キャラが動く / 力を持つ)
        a = {"id": "%s.%s.%s.%s" % (who, mid, tid, k), "who": who, "media": mid, "target": tid, "type": k,
             "mkind": m["kind"], "named": nm["id"] if nm else None,
             "bold": round(bold, 2), "gain": round(gain, 2), "energy": float(kd.get("energy", 0.2)) + (0.15 if mid in ("genital", "vagina", "anus", "strapon") else 0.0),
             "lead": float((self.cfg.get("lead") or {}).get(who, 0)), "dom": round(_clip(sign * actor_dom, -1, 1), 2),
             "zone": zone, "through": bool(kd.get("through")), "play": bool(kd.get("play")) or bool((tool or {}).get("play"))}
        tags = list((tool or {}).get("tags") or [])
        for r in self.cfg.get("tag_rules") or []:
            if r.get("part") and r["part"] not in (mid, tid):
                continue
            if _hit(r.get("media"), mid) and _hit(r.get("target"), tid) and _hit(r.get("type"), k):
                tags += r.get("tags") or []
        a["tags"] = list(dict.fromkeys(tags))
        a["like_only"] = any(_hit(r.get("media"), mid) and _hit(r.get("target"), tid) and _hit(r.get("type"), k) and _hit(r.get("who"), who)
                             for r in self.cfg.get("like_only") or [])
        # あなたの局部が関わる (達することができる)・入る所 (避妊具を決める / 中に出す)
        yg = (who == "you" and mid == "genital") or (who == "her" and tid == "genital")
        a["fin"] = yg
        hole = None
        if who == "you" and mid == "genital" and k == "insert":
            hole = tid                                        # vagina / anus / mouth
        elif who == "her" and tid == "genital" and k == "take":
            hole = "onahole" if mid == "onahole" else mid     # vagina / anus / mouth
        a["hole"] = hole
        a["insert"] = hole in ("vagina", "anus")
        a["anal"] = hole == "anus" or (who == "her" and mid == "strapon")
        lube_t = k in (t.get("lube") or []) and mid not in (t.get("lube_free") or [])
        a["lube"] = bool(lube_t or (a["insert"] and hole == "anus") or (who == "her" and mid == "strapon"))
        a["risk"] = float((t.get("risk") or {}).get(k, 0)) + float((tool or {}).get("risk", 0))
        a["items"] = [mid] if tool and tool.get("item", mid) else []
        a["use"] = [mid] if tool and tool.get("use") else []
        a["gear_media"] = md.get("gear") if m["kind"] == "gear" else None
        a["postures"] = list(dict.fromkeys(p for p in self._postures(who, mid, tid, k, tool, a["insert"])
                                           if self.place_ok(self.place_of(who, mid, tid, k), p)))
        a["at"] = self.place_of(who, mid, tid, k)
        ml, tl, kl = self.m_label(mid), t["label"], kd["label"]
        a["m_label"], a["t_label"], a["k_label"] = ml, tl, kl
        a["icon"] = (tool or {}).get("icon") or kd.get("icon", "")
        if who == "you":
            a["label"] = nm["label"] if nm else "%sで%s%s%s" % (ml, tl, kd.get("pt", "を"), kl)
            a["do"] = (nm or {}).get("do") or "%sで%s%s%s" % (ml, tl, kd.get("pt", "を"), kd.get("ta", kl))
            a["her_do"] = (nm or {}).get("her_do") or "{name}が、%s%sこちらの%sで%sほしそうに、身を寄せてきた" % (tl, kd.get("pt", "を"), ml, kd.get("te", kl))
        else:
            a["label"] = nm["label"] if nm else "%sでこちらの%s%s%s" % (ml, tl, kd.get("pt", "を"), kl)
            a["do"] = (nm or {}).get("do") or ""
            a["her_do"] = (nm or {}).get("her_do") or "{name}が、%sでこちらの%s%s%sきた" % (ml, tl, kd.get("pt", "を"), kd.get("te", kl))
        return a

    def _solo_act(self, s):
        P, K = self.parts(), self.types()
        who, mid, tid, k = s["who"], s["media"], s["target"], s["type"]
        m = self.media_of(mid)
        if not m or tid not in P or k not in K or not self.has_part(who, tid):
            return None
        kd, md = K[k], m["def"]
        role = (self.cfg.get("solo_role") or {}).get(who) or {}
        a = {"id": "solo." + s["id"], "solo": True, "who": who, "media": mid, "target": tid, "type": k, "mkind": m["kind"], "named": None,
             "bold": float(s.get("bold", 6)), "gain": float(s.get("gain", 3)),
             "energy": float(kd.get("energy", 0.2)), "lead": float(role.get("lead", 0)), "dom": float(role.get("dom", 0)),
             "zone": (P[tid].get("zone") if who == "her" else None), "through": bool(s.get("through", kd.get("through"))),
             "play": False, "tags": list(s.get("tags") or []), "like_only": bool(s.get("like_only")),
             "fin": who == "you" and tid == "genital" and k == "rub", "hole": None, "insert": False, "anal": False, "lube": False,
             "risk": 0.0, "items": [mid] if m["kind"] == "tool" and md.get("item", mid) else [], "use": [], "gear_media": None,
             "at": s.get("at"), "m_label": self.m_label(mid), "t_label": P[tid]["label"], "k_label": kd["label"],
             "icon": md.get("icon") or kd.get("icon", ""), "label": s["label"], "ask": s.get("ask") or s["label"]}
        a["postures"] = [x for x in (self._mt(who, p) for p in ((self.cfg.get("solo_poses") or {}).get(who) or ["sit/sit"]))
                         if self.place_ok(a["at"], x)]
        a["do"] = s.get("do") or a["label"]              # あなたが始めた (見せてもらった / 自分で見せた) ときの地の文
        a["her_do"] = s.get("her_do") or a["label"]      # 相手が始めた (見せつけてきた / 見せてと言われた) ときの地の文
        return a

    @staticmethod
    def pkey(her, you, away=False):
        return "%s.%s%s" % (her, you, "~" if away else "")

    @staticmethod
    def psplit(key):
        """体勢の id → (相手の姿勢, あなたの姿勢, 後ろからか)."""
        k = str(key or "")
        away = k.endswith("~")
        her, _, you = k.rstrip("~").partition(".")
        return her, you, away

    def _mt(self, who, s):
        """「媒体の持ち主の姿勢/対象の持ち主の姿勢」→ 体勢の id (相手.あなた)."""
        away = s.endswith("~")
        m, _, t = s.rstrip("~").partition("/")
        return self.pkey(m, t, away) if who == "her" else self.pkey(t, m, away)

    def _postures(self, who, mid, tid, k, tool, insert=False):
        for r in self.cfg.get("pose_rules") or []:
            if _hit(r.get("who"), who) and _hit(r.get("media"), mid) and _hit(r.get("target"), tid) and _hit(r.get("type"), k)                     and (r.get("insert") is None or bool(r["insert"]) == bool(insert)):
                return [self._mt(who, x) for x in r["poses"]]
        key = "%s>%s" % (self.region(mid), self.parts()[tid].get("region", "upper"))
        return [self._mt(who, x) for x in ((self.cfg.get("pose_regions") or {}).get(key) or ["sit/sit"])]

    def regs(self, a):
        """行為の, 相手の側の領域とあなたの側の領域."""
        m, t = self.region(a["media"]), self.parts()[a["target"]].get("region", "upper")
        return (m, t) if a["who"] == "her" else (t, m)

    def pose_name(self, a, key):
        """名前の付く組 (無ければ None)."""
        her, you, away = self.psplit(key)
        hr, yr = self.regs(a) if a else (None, None)
        for n in self.cfg.get("pose_names") or []:
            if n["her"] != her or n["you"] != you or bool(n.get("away")) != away or not a:
                continue
            if not (_hit(n.get("who"), a["who"]) and _hit(n.get("media"), a["media"]) and _hit(n.get("target"), a["target"])
                    and _hit(n.get("type"), a["type"]) and _hit(n.get("her_reg"), hr) and _hit(n.get("you_reg"), yr)):
                continue
            if n.get("insert") is not None and bool(n["insert"]) != bool(a.get("insert")):
                continue
            return n
        return None

    def free(self):
        """行為の無いときに選べる組 [(id, コマンドの呼び名 or None)]."""
        return [(x["pose"], x.get("cmd")) for x in self.cfg.get("pose_free") or []]

    def pose_label(self, key):
        her, you, away = self.psplit(key)
        P = self.poses()
        if her == you and her in ("sit", "stand", "back"):
            base = {"sit": "並んで座って", "stand": "二人とも立って", "back": "並んで横になって"}[her]
        else:
            base = "相手が%s、あなたが%s" % (P[her]["her_l"], P[you]["you_l"])
        return base + ("（%s）" % (self.cfg.get("away") or {}).get("label", "後ろから") if away else "")

    def posture(self, a, key, at=None):
        """体勢の中身 (行為 a のときの. a が None なら行為の無いとき): 呼び名・判定の役・体力・タグ・絵の層."""
        her, you, away = self.psplit(key)
        P = self.poses()
        if her not in P or you not in P:
            return None
        n = self.pose_name(a, key)
        hv, yv = P[her].get("her") or {}, P[you].get("you") or {}
        out = {"id": key, "named": n["id"] if n else None, "label": n["label"] if n else self.pose_label(key), "tags": [], "pic": []}
        for x in ("bold", "lead", "dom", "energy"):
            v = float(hv.get(x, 0)) + float(yv.get(x, 0)) + (float((self.cfg.get("away") or {}).get(x, 0)) if away else 0.0)
            out[x] = float(n[x]) if n and x in n else v
        out["pic"] = ["intim.posture." + n["id"]] if n else ["intim.pose.her." + her, "intim.pose.you." + you] + (["intim.pose.away"] if away else [])
        pl = self.places().get(at or "")
        if pl:
            for x in ("bold", "lead", "dom", "energy"):
                out[x] += float(pl.get(x, 0))
            out["tags"] = list(pl.get("tags") or [])
            out["pic"].append("intim.posture." + pl["id"])
            out["label"] = pl["label"] + "、" + out["label"]
        out["lead"], out["dom"] = _clip(out["lead"], -1, 1), _clip(out["dom"], -1, 1)
        return out

    def place_ok(self, at, key):
        """その場所に, この体勢でいられるか (相手の姿勢)."""
        pl = self.places().get(at or "")
        return not at or (bool(pl) and self.psplit(key)[0] in (pl.get("her") or []))

    def place_of(self, who, mid, tid, k):
        for r in self.cfg.get("place_rules") or []:
            if _hit(r.get("who"), who) and _hit(r.get("media"), mid) and _hit(r.get("target"), tid) and _hit(r.get("type"), k):
                return r["at"]
        return None

    def near(self, keys, cur):
        """いまの体勢から移りやすい順 (変わる人の数・向き). 同じなら表の順."""
        h0, y0, w0 = self.psplit(cur)

        def d(k):
            h, y, w = self.psplit(k)
            return (h != h0) + (y != y0) + 0.5 * (w != w0)
        return sorted(keys, key=lambda k: (d(k), keys.index(k)))

    # ------------------------------------------------------------------ 着ける道具
    def gear_req(self, gid):
        """着ける道具を頼むときの判定の中身 (キャラ側の役. 着けられる側)."""
        g = self.gear()[gid]
        dom = float(g.get("dom", -0.7 if g.get("play") else -0.4))
        return {"lead": -0.4, "dom": dom, "tags": list(g.get("tags") or []), "play": bool(g.get("play")), "like_only": False}

    @staticmethod
    def label_join(*xs):
        return "".join(x for x in xs if x)


def tag_mark(seen, tags):
    """知った好き / NG の印 (NG が 1 つでもあれば ng)."""
    vals = [seen.get(t) for t in tags or []]
    return "ng" if "ng" in vals else "like" if "like" in vals else None


def gauss_w(x, mu, sd=1.0):
    return math.exp(-((x - mu) ** 2) / (2 * sd * sd))
