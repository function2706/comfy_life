"""行為の文法 (S123 = A103 段 1): 行為 = 「〈媒体〉で〈部位〉を〈型〉する」. 定義は defaults/intimacy.json の body.

- 主導は媒体の持ち主 (who). you = あなたが媒体を持つ (あなたのコマンド) / her = 相手が媒体を持つ (相手が自分から. 段 1 では相手の番で選ぶだけ.
  応じる / 断る の自律は段 3).
- 成り立つ組 = 媒体が出せる型 (do) と 部位が受けられる型 (take) の突き合わせ. 表を部位 × 部位で持たない. 道具は型を書くだけ.
- 体は男女で違う (膣は相手だけ・局部の出せる型 / 受けられる型が違う). あなたが男・相手が女 (いまのキャラは全員そう).
- ここは場面の状態を見ない (どの組が成り立つか・その組の中身だけ). 服・着けた道具 (状態スロット)・持ち物で使えるかは core/intimscene.py.
- 一覧 (catalog) は定義から一度だけ作る. 行為の id は "<who>.<媒体>.<部位>.<型>" (媒体は部位の id か道具の id).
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
        a["postures"] = self._postures(who, mid, tid, k, tool)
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

    def _postures(self, who, mid, tid, k, tool):
        for r in self.cfg.get("post_rules") or []:
            if _hit(r.get("who"), who) and _hit(r.get("media"), mid) and _hit(r.get("target"), tid) and _hit(r.get("type"), k):
                return list(r["postures"])
        key = "%s>%s" % (self.region(mid), self.parts()[tid].get("region", "upper"))
        return list(((self.cfg.get("post_regions") or {}).get(who) or {}).get(key) or ["sit", "lie"])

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
