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
- S123 (A103 段 1): 行為は「〈媒体〉で〈部位〉を〈型〉する」(core/intimbody.py. 定義は intimacy.json の body). あなたのコマンドは
  媒体 → 部位 → 型 の順に選ぶ (成り立つ組だけ出す). 相手の番は両方の向き (相手が媒体 = 相手がしてくる / あなたが媒体 = してほしいと導く).
  部位ごとの状態: 服で覆われている (garments の covers. 服の上からできる型 through だけ) / 着けた道具で塞がっている (c["gear"] = {部位: 道具}.
  媒体にも対象にも使えない). 脱がせる = 覆いを外す. 着けた道具は「道具」の列で着ける / 外す (着けている間, 一手ごとに高まりが少し上がる).
  あなたが達する所は部位の一覧から選ぶ (中 = いま入っている所. 膣は避妊具の中か, 聞く / 聞かずに). 精液はコマンドにしない.
  言葉・見せる / 見せさせる・してほしいと頼む向き (相手 → あなた の自律の応じる / 断る) は段 3.
- S124 (A103 段 2): 体勢 = 二人それぞれの姿勢の組 (c["posture"] = "<相手>.<あなた>[~]". core/intimbody.py) と場所 (c["at"] = 鏡の前・
  窓際・浴室. 無ければベッド). 始まりは並んで座って. 行為の中身は変えず, 呼び名 (名前の付く組) と絵の層と判定の役だけが変わる.
  いまの体勢で成り立たない行為を選んだら, いちばん移りやすい成り立つ体勢へ移ることも一緒に頼む (断られることもある).
  「体勢」の列: 行為の最中はその行為で成り立つ組・場所, 行為の無いときは pose_free (押し倒す など).
  古い形の場面 (この形より前に始めて, 途中のまま残ったもの) は静かに終える (値は動かさない).
"""
import random
import time
import uuid
from datetime import datetime

from . import nsfwlab as nsfwlab_mod
from .intimbody import Body, tag_mark

KEY = "intim"
VER = 3                                    # 場面の記録の形 (2 = 部位・型・媒体. S123 / 3 = 二人の姿勢の体勢. S124)
LOG_MAX = 40
OUT = "belly"                              # 「外で」終えるときに出す所 (中はだめと言われたとき・止められたとき)
FIN_LABEL = {"condom": "避妊具の中で", "ask": "中に出していいか聞く", "raw": "聞かずに中で", "onahole": "おもちゃの中で"}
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
    "fin_part": "（{part}に出して果てた）",
    "fin_condom": "（避妊具の中で果てた）",
    "fin_in": "（そのまま、中で果てた）",
    "fin_toy": "（おもちゃの中で果てた）",
    "gear_on": "（{name}に、{item}を着けた）",
    "gear_off": "（{name}の{item}を外した）",
    "fin_stopped": "（{name}に止められて、外で果てた）",
    "her_climax": "（{name}が、体を震わせて達した）",
    "her_undress": "（{name}が、自分で{part}を脱いだ）",
    "her_undress_you": "（{name}が、こちらの{part}を脱がせた）",
    "undress": "（{name}の{part}を脱がせた）",
    "self": "（自分の{part}を脱いだ）",
    "posture": "（体勢を変えた: {posture}）",
    "her_posture": "（{name}に合わせて、体勢を変えた: {posture}）",
    "ask_posture": "（{name}は、体勢を変えたそうだ: {posture}）",
    "ask_move": "（{posture}になってほしいと頼んだ）",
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
        p = self.app.presence.rec()
        c = p.get(KEY)
        if c and c.get("v") != VER:                   # 遡及: 段 1 (S123) より前の形の場面は, 静かに終える (値は動かさない)
            p.pop(KEY, None)
            self.app.presence.save()
            self.app.trace.add("intim", "前の形の場面を静かに終えた", c.get("cid"), time.time())
            return None
        return c

    def active(self, cid=None):
        c = self.rec()
        return bool(c) and (cid is None or c.get("cid") == cid)

    @property
    def body(self):
        cfg = self.I.cfg()
        b = getattr(self, "_body", None)
        if b is None or b.cfg is not cfg.get("body"):
            b = self._body = Body(cfg.get("body"))
        return b

    def acts(self):
        """行為の一覧 (二人のあいだの組と, 自分が自分に solo. 一覧を回す所は solo を分けて扱う)."""
        return self.body.every()

    @staticmethod
    def owner_tgt(a):
        """行為の対象の持ち主 (自分が自分にならする人, そうでなければもう片方)."""
        return a["who"] if a.get("solo") else ("her" if a["who"] == "you" else "you")

    def pos_of(self, a, key, at=None):
        """体勢の中身 (行為 a のとき. 呼び名は行為しだい). core/intimbody.py の posture."""
        return self.body.posture(a, key, at)

    def move_to(self, c, a):
        """行為 a を始めるときの体勢と場所: いまの体勢で成り立てばそのまま, 無ければいちばん移りやすい組. 場所は行為が決めるか,
        いまの場所にいられれば (相手の姿勢しだい) そのまま, 無ければベッド."""
        ps = a.get("postures") or []
        cur = c.get("posture")
        p = cur if cur in ps else (self.body.near(ps, cur or "sit.sit") or [None])[0]
        at = a.get("at") or (c.get("at") if self.body.place_ok(c.get("at"), p) else None)
        return p, at

    def part_defs(self, who):
        """服 (覆う部品. 相手: 上の服・下の服 / 1 枚の服・靴下・ブラ・ショーツ. あなた: 上・下・下着)."""
        return self.body.garments(who)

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
        if "shoes" in coord:                      # 靴のまま (外・ホテルの入り口など. 家ではふつう脱いでいる)
            h["shoes"] = True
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

    def covering(self, c, who, part):
        """その人の部位 part を覆っている服 (着ている部品の id の一覧. 1 枚の服 dress は上下の両方を覆う)."""
        return [g for g, on in c[who].items() if on and part in self.covers(c, who, g)]

    def covers(self, c, who, g):
        """服 g がいま覆う部位. 相手の服は, 着ている部品のタグで足す (タイツ: tag_covers) / めくれる服は下半身を覆わない
        (スカート・ワンピース: lift. その下のショーツ・タイツが覆う. 12/13 ユーザー「スカートだとショーツを見られない」)."""
        d = self.part_defs(who).get(g) or {}
        cv = list(d.get("covers") or [])
        if who != "her":
            return cv
        tags = ((c.get("her_items") or {}).get(g) or {}).get("tags") or []
        for tag, ps in (d.get("tag_covers") or {}).items():
            if tag in tags:
                cv += [p for p in ps if p not in cv]
        lf = d.get("lift")
        if lf and lf.get("tag") in tags:
            cv = [p for p in cv if p not in lf.get("parts", [])]
        return cv

    def lifted(self, c):
        """いま着ている, めくれる服 (相手の部品の id)."""
        defs = self.part_defs("her")
        return [g for g, on in c["her"].items() if on and (defs.get(g) or {}).get("lift")
                and defs[g]["lift"].get("tag") in (((c.get("her_items") or {}).get(g) or {}).get("tags") or [])]

    def her_items(self, char, coord, her):
        """着ている服の部品のうち, 場面の服 (garments) に当たる物の名前とタグ {服の id: {name, tags}} (めくれる・タイツ・呼び名).
        部品で表せない服・衣装は空 (めくれない・名前は服の呼び名のまま)."""
        from .wardrobe import key_slot
        defs, out = self.part_defs("her"), {}
        for k, key in (coord or {}).items():
            sl = key_slot(k)
            for g in her:
                if sl not in (defs.get(g) or {}).get("wear", []) or (g == "dress" and sl not in ("onepiece", "set")):
                    continue
                o = self.app.wardrobe.item(char, key) or {}
                x = out.setdefault(g, {"name": o.get("name"), "tags": []})
                x["tags"] = list(dict.fromkeys(x["tags"] + list(o.get("tags") or [])))
        return out

    def her_word(self, c, part, base):
        """相手の部位の呼び名 (12/13 ユーザー「局部をショーツ・ノーパンで切り替えればいい. ブラや靴下、靴、パンストも同じ」):
        覆っている物のいちばん外が下着類 (show) なら, その物 (ショーツ・ブラ・靴下 / タイツの名前・靴の名前). 下着類を外して
        外の服 (めくれる服も) だけ残っていれば「局部（ノーパン）」. 返り値 (呼び名, 下着類の id か None)."""
        defs = self.part_defs("her")
        cov = self.covering(c, "her", part)
        if cov and all(defs[g].get("show") for g in cov):
            g = max(cov, key=lambda x: float(defs[x].get("layer", 1)))
            return ((c.get("her_items") or {}).get(g) or {}).get("name") or defs[g]["label"], g
        for g, d in defs.items():
            if d.get("no") and g in c["her"] and not c["her"][g] and part in d.get("covers", [])                     and any(on and not defs.get(q, {}).get("show") and part in defs.get(q, {}).get("covers", []) for q, on in c["her"].items()):
                return "%s（%s）" % (base, d["no"]), None
        return base, None

    def her_cover_layer(self, c, part, base, side, has):
        """絵の層: 相手の部位が覆われているときの (呼び名, 層の鍵). 覆われていなければ (None, None).
        いちばん外が下着類 (ショーツ・ブラ・靴下 / タイツ・靴) で, その物が本来覆う所なら, その物の層 (intim.<t/m>.her.<物>).
        ほかは「服の上から」の層 (intim.<t/m>.her.<部位>.over). どちらも無ければ鍵は None (裸の部位の層は付けない.
        12/13 ユーザー「ショーツ着用なのに局部を口でを選ぶとパンツ消えてる」「靴下、靴も同じ. barefoot はだめ」)."""
        if not self.covering(c, "her", part):
            return None, None
        w, show = self.her_word(c, part, base)
        keys = []
        if show and part in (self.part_defs("her").get(show) or {}).get("covers", []):
            keys.append("intim.%s.her.%s" % (side, show))
        keys.append("intim.%s.her.%s.over" % (side, part))
        return w, next((k for k in keys if has(k)), None)

    def her_side(self, a):
        """行為 a で相手の体のどこが使われるか (対象か媒体. 道具なら None) と, その元の呼び名."""
        if self.owner_tgt(a) == "her":
            return a["target"], a["t_label"], "t"
        if a["who"] == "her" and a["mkind"] == "part":
            return a["media"], a["m_label"], "m"
        return None, None, None

    def words(self, c, a, text):
        """地の文の相手の部位を, いまの呼び名に (ショーツ・ノーパン など)."""
        part, base, _ = self.her_side(a)
        if not part or not text:
            return text
        w, _ = self.her_word(c, part, base)
        return text.replace(base, w, 1) if w != base else text

    def gear_at(self, c, who, part):
        """その人の部位 part を塞いでいる着けた道具 (無ければ None). 部位ごとに 1 つ (状態スロット)."""
        return ((c.get("gear") or {}).get(who) or {}).get(part)

    def part_free(self, c, who, part, through):
        """部位が使えるか: 着けた道具で塞がっていない・服で覆われていれば服の上からできる型 (through) だけ."""
        inner = (self.body.parts().get(part) or {}).get("inner")     # 体の内側 (膣・肛門・尿道) は服の上からは使えない
        return not self.gear_at(c, who, part) and ((through and not inner) or not self.covering(c, who, part))

    def needs_ok(self, c, a):
        """服・着けた道具で, その行為ができるか (押せる = できる). 媒体の側 (持ち主) と対象の側 (もう片方) の両方を見る."""
        who, tgt = a["who"], self.owner_tgt(a)
        if a.get("gear_media") and not any(g == a["gear_media"] for g in ((c.get("gear") or {}).get(who) or {}).values()):
            return False                              # ペニバン: 着けているときだけ
        if a["mkind"] == "part" and not self.part_free(c, who, a["media"], a["through"]):
            return False
        return self.part_free(c, tgt, a["target"], a["through"])

    def covered_now(self, c, a):
        """服の上からしているか (地の文・高まりの割り引き)."""
        tgt = self.owner_tgt(a)
        return bool(self.covering(c, tgt, a["target"]) or (a["mkind"] == "part" and self.covering(c, a["who"], a["media"])))

    def undress_for(self, c, a):
        """相手が自分から始めるときに外す服: [(誰の, 部品)]. 服の上からできない型か体の内側 (膣・肛門・尿道. part_free と同じ) で,
        覆っている服を外側から順に (12/13: 服の上から「見る」型で内側を選ぶと, 着たまま始まっていた)."""
        out = []
        tgt = self.owner_tgt(a)
        pairs = [(tgt, a["target"])] + ([(a["who"], a["media"])] if a["mkind"] == "part" else [])
        for who, part in pairs:
            if a["through"] and not (self.body.parts().get(part) or {}).get("inner"):
                continue
            for g in self.covering(c, who, part):
                if (who, g) not in out:
                    out.append((who, g))
        defs = {"her": self.part_defs("her"), "you": self.part_defs("you")}
        return sorted(out, key=lambda x: (-float(defs[x[0]].get(x[1], {}).get("layer", 0)) if x[0] == "her"
                                          else len(defs[x[0]].get(x[1], {}).get("after") or [])))     # 外側 (上の服) から

    def her_removable(self, c):
        """相手が脱げる / 脱がせられる服: 同じ所を覆う外の物 (layer が大きい) を着ていない物. スカートの下のショーツ・タイツは
        めくれば脱げる. ズボンの下のタイツ・靴の下の靴下は, 外を脱いでから."""
        defs = self.part_defs("her")
        on = [g for g, x in c["her"].items() if x and g in defs]
        ly = lambda g: float(defs[g].get("layer", 1))      # noqa: E731
        return [p for p in on if not any(q != p and ly(q) > ly(p) and set(self.covers(c, "her", q)) & set(self.covers(c, "her", p)) for q in on)]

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
        lk = self.lift_key(c)
        for k in (ck, lk):
            if k:
                pr = app.prompts.get(k)
                pos = ", ".join(x for x in (pos, pr["pos"]) if x)
                neg = ", ".join(x for x in (neg, pr["neg"]) if x)
        label = "・".join((app.prompts.item(k) or {}).get("label", "").replace("大人の場面の服: ", "") for k in (ck, lk) if k)
        return {"pos": pos, "neg": neg, "label": label or None}

    def lift_key(self, c):
        """めくれる服を着たまま, そのめくれる所 (下半身) にしているなら, めくった絵のタグ (intim.cloth.lift_panties / lift_bare)."""
        a = self.acts().get(c.get("act") or "")
        hp = self.her_side(a)[0] if a else None
        parts = set([hp] if hp else []) | set(((c.get("gear") or {}).get("her") or {}))
        defs = self.part_defs("her")
        if not any(set(defs[g]["lift"].get("parts", [])) & parts for g in self.lifted(c)):
            return None
        return "intim.cloth.lift_panties" if c["her"].get("panties") else "intim.cloth.lift_bare"

    def _set_dress(self, char, st, c, until=None):
        d = self.dress_of(char, st, c)
        if not self.cloth_key(c) and not c.get("costume") and not self.lift_key(c):     # 衣装に着替えたら, 脱いでいなくても絵の服は衣装 (12/13 直し)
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
        c = {"v": VER, "cid": char["id"], "name": char.get("name", ""), "t": now, "by": by, "feel": feel, "now": feel, "gave": bool(gave),
             "act": None, "posture": "sit.sit", "at": None, "her": self._her_parts(coord), "you": {"top": True, "bottom": True, "under": True},
             "gear": {"her": {}, "you": {}},
             "cond": None, "carry": random.random() < v["carry"], "turns": 0, "act_turns": 0, "her_climax": 0, "fin": None,
             "reluctant": 1 if feel == "reluctant" else 0, "deep": False, "raw_in": False, "last_in": now, "log": [],
             "base": {"pos": scene.get("outfit", ""), "neg": scene.get("outfit_neg", ""), "coord": coord}, "sig": None,
             "entry": None, "job": None, "pics": 0, "heart_t": now}
        c["her_items"] = self.her_items(char, coord, c["her"])     # めくれる服・タイツ・下着類の呼び名 (12/13)
        mode = app.bonds.mode(char["id"], now)
        c["hotel"] = bool(self.I.at_hotel(char["id"], now))
        c["closet"] = mode == "visit" or (mode == "home" and app.bonds.stage(char["id"]) == "live")     # 相手の服がある所 (段 4: 衣装)
        c["her_toys"] = self.I.toys(char) if c["closet"] else []          # 相手の道具は, 相手の家 (同居なら家) にだけある
        st.pop("intim_dress", None)
        ov = st.get("override") or {}
        if ov.get("activity") == "intim":
            ov["until"] = now + float(self.sc("max_min", 180)) * 60     # 場所の絵のタグは行動の定義 (intim_invite / intim_press の override) のまま
        pr = app.presence.rec()
        if pr.get("mode") == "busy" and (pr.get("solo") or {}).get("kind") == "bath" and self.body.place_ok("bathroom", c["posture"]):
            c["at"] = "bathroom"                      # 一緒にお風呂に入っている (A101) / あなたが入っている: 浴室で始まる
        pr[KEY] = c
        self._log(c, "note", self._fmt(char, "（{name}と、ホテルの部屋で二人きりになった）" if c["hotel"]
                                       else "（{name}と、浴室で二人きりになった）" if c["at"] == "bathroom"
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
        if self._heart(char, st, c, min(now, limit)):       # 着けている道具の心拍ごとの効き (S125). 進めたら残す (二重にしない)
            app.presence.save()
            app.save_state(cid)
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
        if k == "offer":                              # 相手から迫った (S125): 黙っていれば応じる
            return self._her_act(char, st, c, b.get("pick") or {}, t) if (b.get("pick") or {}).get("act") in self.acts() \
                else self._new_beat(c, "go", t)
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
        """あなたの番で選べるもの (画面のボタン). 押せる = できる (服・着けた道具・持ち物・行為の流れで決まる).
        acts: あなたが媒体の組 [{id, m, t, k}] (画面は 媒体 → 部位 → 型 の順に選ぶ. 言葉は labels). 入れる組は初めてなら
        避妊具を着けるか (id の後ろに :cond / :raw). gear: 着ける / 外す. dress: 衣装を着てもらう. fin: 達する所."""
        acts = self.acts()
        cur = acts.get(c.get("act") or "")
        out = {"acts": [], "labels": {"m": {}, "t": {}, "k": {}}, "postures": [], "undress": [], "self": [], "dress": [], "gear": [],
               "fin": [], "solo": [], "words": [], "ask": not c.get("asked")}
        seen = self.I.seen(st)
        L = out["labels"]
        for a in acts.values():
            if a.get("solo"):                                  # 自分が自分に (S125): 見せさせる (相手) / 見せつける (あなた)
                if a["id"] != c.get("act") and self.needs_ok(c, a) and self.items_ok(char, st, c, a):
                    x = {"id": a["id"], "label": a["ask"] if a["who"] == "her" else a["label"], "icon": a.get("icon", ""), "who": a["who"]}
                    mk = tag_mark(seen, a.get("tags"))
                    if mk:
                        x["mark"] = mk
                    out["solo"].append(x)
                continue
            if a["who"] != "you" or a["id"] == c.get("act") or not self.needs_ok(c, a) or not self.items_ok(char, st, c, a):
                continue                                       # 道具は, 持ち物にあるか, 相手が出してきて知っているときだけ
            x = {"id": a["id"], "m": a["media"], "t": a["target"], "k": a["type"]}
            L["m"].setdefault(a["media"], {"label": a["m_label"], "icon": (self.body.tools().get(a["media"]) or {}).get("icon", "")})
            w, show = self.her_word(c, a["target"], a["t_label"])     # 相手の部位はいまの呼び名 (ショーツ・局部（ノーパン） など)
            L["t"].setdefault(a["target"], {"label": w})
            L["k"].setdefault(a["type"], {"label": a["k_label"], "icon": self.body.types()[a["type"]].get("icon", "")})
            if a.get("named"):
                x["name"] = a["label"]
            if self.covered_now(c, a) and not show:
                x["over"] = True                               # 服の上から (下着類そのものにするときは出さない)
            mk = tag_mark(seen, a.get("tags"))
            if mk:
                x["mark"] = mk                                 # 知った好き / NG (段 3. 知らなければ印は無い)
            if a.get("insert") and not c.get("cond"):          # 初めて入れる: 着けるか (一度決めたら, その場面はそのまま)
                if self._cond_have(c):
                    out["acts"].append(dict(x, id=a["id"] + ":cond", how="cond"))
                x = dict(x, id=a["id"] + ":raw", how="raw")
            out["acts"].append(x)
        for g, gd in self.body.gear().items():                 # 着ける道具 (状態スロット): 着ける / 外す
            on = [p for p, x in (c["gear"].get("her") or {}).items() if x == g]
            if on:
                out["gear"].append({"id": "off:" + g, "label": "%sを外す" % gd["label"], "icon": gd.get("icon", "")})
                continue
            if not self.item_src(char, st, c, g):
                continue
            for i, slot in enumerate(gd.get("slots") or []):
                if all(not self.gear_at(c, "her", p) and (not gd.get("bare") or not self.covering(c, "her", p)) for p in slot):
                    lab = "%sを着ける" % gd["label"] + ("（%s）" % "・".join(self.body.parts()[p]["label"] for p in slot)
                                                    if len(gd["slots"]) > 1 else "")
                    x = {"id": "on:%s:%d" % (g, i), "label": lab, "icon": gd.get("icon", "")}
                    mk = tag_mark(seen, gd.get("tags"))
                    if mk:
                        x["mark"] = mk
                    out["gear"].append(x)
        cd = self.I.cfg().get("body", {}).get("costume") or {}
        for k, o in self.costumes(char, c):                    # 衣装 (段 4): 着られる衣装ごとに 1 つ
            if k != c.get("costume"):
                x = {"id": k, "label": "衣装を着てもらう（%s）" % o.get("name", k), "icon": "🎭"}
                mk = tag_mark(seen, cd.get("tags"))
                if mk:
                    x["mark"] = mk
                out["dress"].append(x)
        out["postures"] = self.posture_opts(c, cur, seen)
        if cur:
            out["fin"] = self.fin_opts(c, cur)
        hd, yd = self.part_defs("her"), self.part_defs("you")
        out["undress"] = [{"id": p, "label": "%sを脱がせる" % hd[p]["label"]} for p in self.her_removable(c)]
        out["self"] = [{"id": p, "label": "自分の%sを脱ぐ" % yd[p]["label"]} for p in self.you_removable(c)]
        out["solo"].sort(key=lambda x: x["who"] != "her")          # 見せてもらう (相手) を先に
        for w in self.body.words().values():                   # 言葉 (S125): 次の手に重ねる / 言葉だけでも. 嫌がるかは相手しだい
            x = {"id": w["id"], "label": w["label"], "icon": w.get("icon", "")}
            mk = tag_mark(seen, w.get("tags"))
            if mk:
                x["mark"] = mk
            out["words"].append(x)
        return out

    def posture_opts(self, c, cur, seen=None):
        """「体勢」の列: 行為の最中はその行為で成り立つ組と場所, 行為の無いときは pose_free (押し倒す など). id は体勢の id か
        "@<場所>" ("@" だけならベッドに戻る). 場所は, いまの相手の姿勢でいられる所だけ. 浴室でしかできない行為の最中は動かない."""
        out = []
        at = c.get("at")
        fixed = bool(cur and cur.get("at"))
        keys = [(k, None) for k in cur.get("postures") or []] if cur else self.body.free()
        for k, cmd in keys:
            if k == c.get("posture"):
                continue
            p = self.pos_of(cur, k, at if self.body.place_ok(at, k) else None)
            if p:
                out.append({"id": k, "label": cmd or p["label"]})
        if not fixed:
            for pid, pl in self.body.places().items():
                if pid != at and self.body.place_ok(pid, c.get("posture") or "sit.sit"):
                    x = {"id": "@" + pid, "label": pl.get("go", pl["label"]), "icon": "📍"}
                    mk = tag_mark(seen or {}, pl.get("tags"))
                    if mk:
                        x["mark"] = mk
                    out.append(x)
            if at:
                out.append({"id": "@", "label": "ベッドに戻る", "icon": "📍"})
        return out

    def fin_opts(self, c, cur):
        """あなたが達する所 (局部が関わる行為を fin_turns 手より続けたら). 中 = いま入っている所, 外 = 部位の一覧."""
        if not cur or not cur.get("fin") or c.get("act_turns", 0) < int(self.sc("fin_turns", 2)):
            return []
        P = self.body.parts()
        hole = cur.get("hole")
        out = []
        if hole == "vagina":
            out += [{"id": "condom", "label": FIN_LABEL["condom"]}] if c.get("cond") in ("mine", "hers") else \
                [{"id": "ask", "label": FIN_LABEL["ask"]}, {"id": "raw", "label": FIN_LABEL["raw"]}]
        elif hole == "anus":
            out.append({"id": "condom", "label": FIN_LABEL["condom"]} if c.get("cond") in ("mine", "hers")
                       else {"id": "anus", "label": "%sの中に" % P["anus"]["label"]})
        elif hole == "mouth":
            out.append({"id": "mouth", "label": "%sの中に" % P["mouth"]["label"]})
        elif hole == "onahole":
            out.append({"id": "onahole", "label": FIN_LABEL["onahole"]})
        for p in (self.I.cfg().get("body", {}).get("fin") or {}).get("outer") or []:
            if p in P and p != hole:
                out.append({"id": p, "label": "%sに" % P[p]["label"]})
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

    def _req(self, a, p):
        """行為 a・体勢 p (定義) の判定の中身 (段 3)."""
        return self.I.req_of(a, p)

    # ------------------------------------------------------------------ あなたが選ぶ
    def move(self, kind, arg=None, beat=None, now=None, word=None):
        """あなたの番で選ぶ. 場面の様子を返す (終わったら {"ended": …}). word: 同じ番に重ねる言葉 (S125. body.words の id.
        手が進んだときに言う. 頼みを断られたら言わずに終わる)."""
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
        if word and (word not in self.body.words() or kind in ("stop", "answer")):
            raise ValueError("その言葉はいまは言えません")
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
            if word:
                c["say"] = word                       # 手が進んだ一手 (_turn) で言う
            out = self._your_move(char, st, c, kind, arg, now)
            if not out and self.rec():
                self.rec().pop("say", None)           # 断られて手が進まなかった: 言わずに終わる
        if out:
            return {"ended": out}
        app.presence.save()
        app.save_state(char["id"])
        return {"intim": self.view(now)}

    def _your_move(self, char, st, c, kind, arg, now):
        acts = self.acts()
        if kind == "lead":                            # 任せる: 相手の番 (任せたので, 相手が選んだことは聞かずに始まる)
            return self._her_turn(char, st, c, now, trusted=True)
        if kind == "word":                            # 言葉だけ (S125): いまの手を続けながら言う
            if not c.get("say"):
                raise ValueError("言葉を選んでください")
            return self._turn(char, st, c, now)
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
        if kind in ("act", "solo"):                   # 〈媒体〉で〈部位〉を〈型〉する (あなたが媒体を持つ組だけ) / 自分が自分に (S125)
            aid, _, how = str(arg or "").partition(":")
            a = acts.get(aid)
            if not a or bool(a.get("solo")) != (kind == "solo") or (a["who"] != "you" and kind == "act") or aid == c.get("act") \
                    or not self.needs_ok(c, a):
                raise ValueError("いまはできません")
            if a.get("insert") and how == "cond" and not self._cond_have(c):
                raise ValueError("避妊具がありません")
            if not self.items_ok(char, st, c, a):
                raise ValueError("道具がありません")
            p, at = self.move_to(c, a)               # 成り立たない体勢なら, 移ることも一緒に頼む (断られることもある)
            pd = self.pos_of(a, p, at) or {}
            cond = (c["cond"] in ("mine", "hers") if c.get("cond") else how == "cond") if a.get("insert") else None
            req = {"kind": "act", "act": aid, "posture": p, "at": at, "cond": cond,
                   "bold": float(a["bold"]) + float(pd.get("bold", 0)), "j": self._req(a, pd)}
            if p != c.get("posture") or at != c.get("at"):
                self._log(c, "me", NOTE["ask_move"].replace("{posture}", pd.get("label", "")), now)
        elif kind == "costume":                       # 衣装を着てもらう (服の列. 段 4)
            o = dict(self.costumes(char, c)).get(arg)
            if not o or arg == c.get("costume"):
                raise ValueError("その衣装はありません")
            cd = self.I.cfg().get("body", {}).get("costume") or {}
            req = {"kind": "costume", "costume": arg,
                   "bold": float(cd.get("bold", 6)) + float(self.sc("costume_k", 0.5)) * float(o.get("bold") or 0),
                   "j": {"lead": float(cd.get("lead", 0.2)), "dom": float(cd.get("dom", -0.3)), "tags": list(cd.get("tags") or []),
                         "play": False, "like_only": False}}
        elif kind == "gear":                          # 着ける道具 (状態スロット): 着ける (頼む) / 外す (すぐ)
            ids = [x["id"] for x in self.options(char, st, c)["gear"]]
            if arg not in ids:
                raise ValueError("いまはできません")
            op, g, *rest = str(arg).split(":")
            if op == "off":
                return self._gear_off(char, st, c, g, now)
            gd = self.body.gear()[g]
            req = {"kind": "gear", "gear": g, "slot": int(rest[0]), "bold": float(gd.get("bold", 7)), "j": self.body.gear_req(g)}
        elif kind == "posture":                       # 体勢を変える (押し倒すも) / 場所を変える ("@<場所>". "@" はベッドへ)
            a = acts.get(c.get("act") or "")
            if arg not in [x["id"] for x in self.posture_opts(c, a)]:
                raise ValueError("いまはできません")
            if str(arg).startswith("@"):
                p, at = c.get("posture") or "sit.sit", str(arg)[1:] or None
            else:
                p, at = arg, (c.get("at") if self.body.place_ok(c.get("at"), arg) else None)
            pd = self.pos_of(a, p, at)
            base = a or {"bold": 0.0, "lead": 0.0, "dom": 0.0, "tags": [], "play": False, "like_only": False}
            req = {"kind": "posture", "posture": p, "at": at, "bold": float(base["bold"]) + float(pd["bold"]), "j": self._req(base, pd)}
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
        if req.get("kind") == "gear" and "anus" in self.body.gear()[req["gear"]]["slots"][req["slot"]]:
            a_req = {"lube": True}                     # 後ろに着ける道具も, ローションが要る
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
                    else "intim.s.refuse_play" if hard == "play"                     else "intim.s.pose_refuse" if req.get("kind") == "posture" else "intim.s.refuse"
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
        if req.get("kind") == "act" and feel != "reluctant" and random.random() < 0.6:     # ひと言: 自分が自分に・解釈・型ごと
            text = self._say(char, c, self._act_line(a_req, c, "you"), now)
        elif req.get("kind") == "posture" and feel != "reluctant" and random.random() < 0.6:     # 体勢を変えてと頼まれて受ける
            text = self._say(char, c, "intim.s.pose_ok", now)
        else:
            text = self._say(char, c, "intim.s.ok_" + feel, now) if random.random() < 0.4 or feel == "reluctant" else None
        if feel == "eager":                           # 好きなことで乗ってきた: 好きだと知ることがある
            for t in s.get("like") or []:
                note = self.I.learn_tag(char, st, t, float(self.I.P("learn_like_req", 0.3)), now)
                if note:
                    self._log(c, "note", note, now)
        return self._turn(char, st, c, now, said=text)

    def _act_line(self, a, c, init):
        """行為が始まったときの相手のひと言のキー. 自分が自分に (S125): 見せてもらう / 見せる / 見せつける / 見せてと言う.
        ほかは半分ほど解釈 (責め / 奉仕 / 強要. 媒体の持ち主ごと), 残りは型ごと (k = あなたがした / kh = 相手がした)."""
        from .intimacy import LINES
        if a.get("solo"):
            return {("you", "her"): "intim.s.solo_made", ("you", "you"): "intim.s.solo_watch",
                    ("her", "her"): "intim.s.solo_show", ("her", "you"): "intim.s.solo_order"}[(init, a["who"])]
        if c.get("interp") and random.random() < 0.5:
            return "intim.s.i.%s.%s" % (c["interp"], a["who"])
        key = ("intim.s.k." if a["who"] == "you" else "intim.s.kh.") + a["type"]
        return key if key in LINES else ("intim.s.her_lead" if init == "her" else "intim.s.ok_shy")

    def interp(self, char, st, c, a, pd, init):
        """解釈 (S125. コマンドにしない. セリフと値の動き方にだけ効く): 誰が始めたか × 媒体の持ち主の側の力 (行為・体勢の役 dom) ×
        その場の高まり × 関係. 始めた人が媒体を持つなら 責め (seme) / 奉仕 (service). もう片方にさせるなら 強要 (force) / 奉仕 (service.
        持ち主が頼まれて尽くす). あなたが頼んで渋々なら 強要. 自分が自分に は 見せつける (show) / 見せさせる (made)."""
        if a.get("solo"):
            return "show" if init == a["who"] else "made"
        if init == "you" and c.get("now") == "reluctant":
            return "force"
        j = self._req(a, pd)
        od = j["dom"] if a["who"] == "her" else -j["dom"]      # 媒体の持ち主の側の力 (+ = 持ち主が主導・支配)
        ten = self.I.rec(char, st)["arousal"] / 100.0
        if init == a["who"]:
            return "seme" if od + float(self.sc("seme_tension", 0.4)) * ten >= 0 else "service"     # 中立の行為は主導 (責め) に. 尽くす向きの行為は高まると責めに
        close = (0.5 if self.app.love.lover(char["id"]) else 0.0) + (st["params"].get("trust", 50) - 50) / 100.0
        f = -od + float(self.sc("interp_tension", 0.4)) * ten - float(self.sc("interp_close", 0.3)) * close
        return "force" if f > float(self.sc("force_at", 0.35)) else "service"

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
        acts = self.acts()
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
            moved = req.get("posture") and (req["posture"] != c.get("posture") or req.get("at") != c.get("at"))
            c["act"], c["act_turns"] = req["act"], 0
            if req.get("posture"):
                c["posture"], c["at"] = req["posture"], req.get("at")
            c["init"] = by                            # 誰が始めたか (S125: 解釈)
            c["interp"] = self.interp(char, st, c, a, self.pos_of(a, c.get("posture"), c.get("at")) or {}, by)
            if moved:
                self._note(char, c, "posture" if by == "you" else "her_posture", now, posture=self.pos_of(a, c["posture"], c["at"])["label"])
            hp, hb, _ = self.her_side(a)
            over = "服の上から、" if self.covered_now(c, a) and not (hp and self.her_word(c, hp, hb)[1]) else ""
            self._log(c, "me" if by == "you" else "note",
                      self._fmt(char, "（%s%s）" % (over, self.words(c, a, a["do"])) if by == "you" else "（%s）" % self.words(c, a, a["her_do"])), now)
            self._use_items(char, st, c, a, req, now, by)
        elif k == "costume":
            self._put_costume(char, st, c, req["costume"], now)
        elif k == "gear":
            g = req["gear"]
            gd = self.body.gear()[g]
            for p in gd["slots"][req["slot"]]:
                c["gear"].setdefault("her", {})[p] = g
            self._use_items(char, st, c, {"items": [g], "lube": "anus" in gd["slots"][req["slot"]]}, req, now, by)
            self._note(char, c, "gear_on", now, item=gd["label"])
            if c.get("act") and not self.needs_ok(c, self.acts()[c["act"]]):
                c["act"], c["act_turns"] = None, 0    # いまの行為の部位が塞がった: 行為は止まる (着けた道具だけが続く)
        elif k == "posture":
            c["posture"], c["at"] = req["posture"], req.get("at", c.get("at"))
            self._note(char, c, "posture" if by == "you" else "her_posture", now,
                       posture=self.pos_of(acts.get(c.get("act") or ""), c["posture"], c["at"])["label"])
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

    def _put_costume(self, char, st, c, key, now):
        """衣装を着てもらった (段 4): 衣装 1 枚と下着. ホテルなら貸し出しの代金."""
        app = self.app
        o = dict(self.costumes(char, c)).get(key) or {}
        c["costume"] = key
        c["costume_name"] = o.get("name", key)
        c["her"] = {"dress": True, "bra": True, "panties": True}      # 着替えた: 衣装 1 枚 (と下着)
        c["her_items"] = {}                                          # 衣装はめくれる服として扱わない (部品の形が無い)
        c["base"] = {"pos": o.get("pos", ""), "neg": o.get("neg", ""), "coord": None}
        if c.get("hotel"):
            fee = int(self.sc("costume_fee", 1000))
            app.life.move(None, dp=-fee, cat="social", note="衣装の貸し出し（%s）" % app.places.label("love_hotel"))
            self._log(c, "note", NOTE["costume_rent"].replace("{item}", o.get("name", "")) % format(fee, ","), now)
        self._note(char, c, "costume", now, item=o.get("name", ""))
        self._set_dress(char, st, c)
        if c.get("act") and not self.needs_ok(c, self.acts()[c["act"]]):
            c["act"], c["act_turns"] = None, 0        # 着替えて服で覆われた: いまの行為は止まる

    def _gear_off(self, char, st, c, g, now):
        """着けた道具を外す (あなたが外すのは頼まなくてよい)."""
        c["gear"]["her"] = {p: x for p, x in (c["gear"].get("her") or {}).items() if x != g}
        self._note(char, c, "gear_off", now, item=self.body.gear()[g]["label"])
        if c.get("act") and not self.needs_ok(c, self.acts()[c["act"]]):
            c["act"], c["act_turns"] = None, 0
        self._pic(char, st, c, now)
        self._new_beat(c, "go", now)
        return None

    @staticmethod
    def item_name(iid):
        from .items import CATALOG
        return (CATALOG.get(iid) or {}).get("name", iid)

    # ------------------------------------------------------------------ 一手 (時間・体・高まり)
    def _turn(self, char, st, c, t, said=None, her_word=None):
        """行為が一手ぶん進む: 二人の体力・清潔・相手の高まり. 相手が達する・合図・終えたい はここで決まる.
        言葉 (S125): あなたの言葉は c["say"] (move の word), 相手の言葉は her_word. 同じ一手に重ねて効く.
        着けた道具の高まり・苦痛・羞恥・不安は心拍ごと (_heart). ここでは不安で感じやすく・いやな人の合図にだけ効く."""
        app = self.app
        v, r = self.I.vals(char), self.I.rec(char, st)
        act = self.acts().get(c.get("act") or "")
        p = self.pos_of(act, c.get("posture"), c.get("at")) or {}
        gd = self.body.gear()
        worn = list(dict.fromkeys((c.get("gear") or {}).get("her", {}).values()))     # 着けている道具 (状態スロット)
        c["turns"] += 1
        ws = [w for w in (self._word(char, st, c, t, c.pop("say", None), "you"), self._word(char, st, c, t, her_word, "her")) if w]
        if any(w.get("said") for w in ws):
            said = said or next(w["said"] for w in ws if w.get("said"))
        climax_at = float(self.sc("climax_at", 100))
        if not act and not worn:
            wg = sum(w["gain"] for w in ws)            # 行為の無いときの言葉 (寄り添ってささやく など): 少しだけ高まる
            if wg:
                r["arousal"] = min(climax_at - 1, r["arousal"] + wg * random.uniform(0.8, 1.2))
            self._pic(char, st, c, t)
            self._new_beat(c, "go", t)
            return None
        a = act or {"energy": 0.05, "gain": 0.0, "bold": 0.0, "lead": -0.4, "dom": 0.0, "tags": [], "zone": None}
        if act:
            c["act_turns"] = c.get("act_turns", 0) + 1
        e = float(a.get("energy", 0.3)) + float(p.get("energy", 0))
        u = random.uniform(0.8, 1.2)
        fg = (self.sc("feel_gain", {}) or {}).get(c.get("now"), 1.0)
        j = self._req(a, p)                           # 段 3: 好みの役の合い方・好きなタグ・感じやすい所
        for g in worn:                                # 着けている道具のタグ・強引さも, その場の中身に入る
            j["tags"] = list(dict.fromkeys(j["tags"] + list(gd[g].get("tags") or [])))
            j["play"] = j["play"] or bool(gd[g].get("play"))
        stop_tags = list(j["tags"])                   # 合図の見込みに数えるタグ (相手が自分で言った・始めたことの分は数えない)
        if act and c.get("interp"):                   # 解釈 (S125): 奉仕なら「尽くす」, 強要なら「命令」の好み / いや が効く
            it = list((self.sc("interp_tags", {}) or {}).get(c["interp"]) or [])
            j["tags"] = list(dict.fromkeys(j["tags"] + it))
            if c.get("init") == "you":
                stop_tags += it
        for w in ws:                                  # 言葉 (S125): タグと役 (言った人の側の力) が, この一手の中身に重なる
            j["tags"] = list(dict.fromkeys(j["tags"] + list(w["tags"])))
            j["dom"] = _clip(j["dom"] + float(self.sc("word_k", 0.5)) * w["dom"], -1.0, 1.0)
            if w["by"] == "you":
                stop_tags += list(w["tags"])
        gain = float(a.get("gain", 5)) * (float(self.sc("over_k", 0.6)) if act and self.covered_now(c, act) else 1.0) \
            + sum(w["gain"] for w in ws)
        ts = self.I.tagset(char)
        fit = self.I.role_fit(char, j["lead"], j["dom"])
        liked = [x for x in j["tags"] if ts.get(x) == "like"]
        gk = (1 + float(self.I.P("gain_role", 0.25)) * max(-1.0, min(1.0, fit))) * (1 + (float(self.I.P("gain_like", 0.35)) if liked else 0.0)) \
            * float(self.I.zones(char).get(a.get("zone") or "", 1.0)) \
            * (1 + float(self.sc("anx_sense", 0.4)) * float(c.get("anx", 0)) / 100.0)     # 目隠しの不安で感じやすく (S125)
        r["arousal"] = min(100.0, r["arousal"] + gain * fg * gk * (0.7 + 0.6 * r["want"] / 100.0) * u)
        if r["arousal"] >= climax_at and any(w.get("edge") for w in ws):
            r["arousal"] = climax_at - float(self.sc("edge_hold", 3))      # 寸止めを言いつけた: 達する手前で止まる
            c["edged"] = c.get("edged", 0) + 1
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
                if j["play"] and random.random() < 0.6:     # 強引なプレイ: 乗っている側のひと言 (嫌がる演技はしない. 本当の合図は切れ目で)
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
        bold = max([float(a["bold"]) + float(p.get("bold", 0))] + [float(gd[g].get("bold", 0)) for g in worn])
        ps = float(self.sc("stop_base", 0.01)) + (float(self.sc("stop_reluctant", 0.06)) if c.get("now") == "reluctant" else 0.0) \
            + (float(self.sc("stop_wall", 0.08)) if lvl - bold < 0.8 else 0.0) \
            + float(self.sc("stop_tired", 0.004)) * max(0.0, 25 - st["params"].get("energy", 50)) \
            + float(self.I.P("stop_tag", 0.03)) * min(2, len([x for x in dict.fromkeys(stop_tags) if ts.get(x) != "like"])) \
            + float(self.I.P("stop_role", 0.02)) * max(0.0, -fit) \
            + (float(self.sc("lube_stop", 0.05)) if a.get("lube") and not c.get("lube") else 0.0) + float(a.get("risk", 0)) \
            + float(self.sc("stop_pain", 0.12)) * float(c.get("pain", 0)) / 100.0 * max(0.0, -self.I.lean(char, "pain")) \
            + float(self.sc("stop_shame", 0.06)) * float(c.get("shame", 0)) / 100.0 * max(0.0, -self.I.lean(char, "show")) \
            + (float(self.sc("word_stop", 0.05)) if any(w.get("bad") for w in ws) else 0.0)
        #   段 3: 好きでないタグ (NG に近い)・役が好みから外れている. 段 4: ローション無しの後ろ・尿道 (痛い), 道具の危うさ (risk)
        #   S125: 着けた道具の苦痛・羞恥 (快感にならない人ほど)・いやな言葉
        if random.random() < ps and not nsfwlab_mod.yes(app):     # 相手の合図 (やめてと言う. 確かめ用の「断らない」では出さない)
            return self._her_stop(char, st, c, t, p=round(ps, 3))
        self._new_beat(c, "go", t)
        return None

    # ------------------------------------------------------------------ 言葉 (S125)
    def _word(self, char, st, c, t, wid, by):
        """言葉を言う (by: you / her). 一手に重ねる中身 {tags, dom (キャラ側の役), gain, edge, bad, said}.
        あなたの言葉: いやなタグか壁の外の大胆さなら乗らずに嫌がる (bad. 高まらない・合図が出やすい・NG を知ることがある).
        乗れば役の合い方・好きなタグで高まる (好きだと知ることがある). 相手の言葉: 言いながら少し高まる (好きなタグなら多く)."""
        wd = self.body.words().get(wid or "")
        if not wd:
            return None
        I = self.I
        ts = I.tagset(char)
        tags = list(wd.get("tags") or [])
        cd = float(wd.get("dom", 0)) * (1.0 if by == "her" else -1.0)
        liked = [x for x in tags if ts.get(x) == "like"]
        out = {"tags": tags, "dom": cd, "gain": 0.0, "edge": False, "bad": False, "said": None, "by": by}
        if by == "her":
            out["gain"] = float(wd.get("gain", 2)) * (0.5 if liked else 0.2)
            out["said"] = self._say(char, c, "intim.s.wh." + wid, t)
            return out
        self._log(c, "me", "（%s）" % wd.get("note", wd["label"]), t)
        ng = [x for x in tags if ts.get(x) == "ng"]
        if ng or float(wd.get("bold", 0)) > I.vals(char)["open"] + I.rec(char, st)["fam"]:
            out["bad"] = True
            out["said"] = self._say(char, c, "intim.s.w_no", t)
            for x in ng:
                note = I.learn_tag(char, st, x, float(I.P("learn_ng", 0.7)) * 0.5, t)
                if note:
                    self._log(c, "note", note, t)
            return out
        fit = I.role_fit(char, -0.5 * abs(cd), cd)
        out["gain"] = float(wd.get("gain", 2)) * (1 + float(I.P("gain_role", 0.25)) * _clip(fit, -1.0, 1.0)) \
            * (1 + (float(I.P("gain_like", 0.35)) if liked else 0.0))
        out["edge"] = bool(wd.get("edge"))
        if random.random() < 0.7:
            out["said"] = self._say(char, c, "intim.s.w." + wid, t)
        for x in liked:
            note = I.learn_tag(char, st, x, float(I.P("learn_like_req", 0.3)), t)
            if note:
                self._log(c, "note", note, t)
        return out

    def _her_word(self, char, st, c):
        """相手がこの一手に添える言葉 (無ければ None): 見込み her_word で, 壁の内側・NG でない言葉から, 役の好み (言う側の力) と
        好きなタグで重みのくじ. 寸止め・おねだりさせる・命じる なども, 相手からあなたへ言う形になる."""
        if random.random() >= float(self.sc("her_word", 0.22)):
            return None
        I = self.I
        ts = I.tagset(char)
        lvl = I.vals(char)["open"] + I.rec(char, st)["fam"]
        cands, ws = [], []
        for w in self.body.words().values():
            tags = w.get("tags") or []
            if float(w.get("bold", 0)) > lvl or any(ts.get(x) == "ng" for x in tags):
                continue
            d = float(w.get("dom", 0))
            cands.append(w["id"])
            ws.append(2.718 ** (min(1.0, I.role_fit(char, 0.5 * abs(d), d)) - 1.0) * (2.0 if any(ts.get(x) == "like" for x in tags) else 1.0))
        return random.choices(cands, ws)[0] if cands else None

    # ------------------------------------------------------------------ 状態の寄与 (S125): 着けている道具の心拍ごとの効き
    def _heart(self, char, st, c, now):
        """着けている道具が, 心拍 (heart_sec) ごとに相手の高まりと, 場面の中の苦痛・羞恥・不安 (0〜100) を動かす. 外せば戻っていく.
        苦痛・羞恥が快感になるかは intimacy.lean (好み + 個人のくじの連続値). 不安は感じやすさ (_turn). 達するのは一手の中だけ.
        進めた時刻を場面の記録に持つ (heart_t) ので, 閉じる / 開き直す / 何度見ても, 同じ心拍は一度しか効かない. 動いたら True."""
        sec = float(self.sc("heart_sec", 30))
        if "heart_t" not in c:                       # この形より前に始めた場面: いまから数える (さかのぼらない)
            c["heart_t"] = now
            return True
        n = int((now - float(c["heart_t"])) // sec)
        if n <= 0:
            return False
        mx = int(self.sc("heart_max", 20))
        c["heart_t"] = now if n > mx else float(c["heart_t"]) + n * sec
        n = min(n, mx)
        gd = self.body.gear()
        worn = list(dict.fromkeys(((c.get("gear") or {}).get("her") or {}).values()))
        add = {"pain": 0.0, "shame": 0.0, "anx": 0.0}
        g_gain = 0.0
        for g in worn:
            for k in add:
                add[k] += float((gd[g].get("feel") or {}).get(k, 0))
            g_gain += float(gd[g].get("gain", 0))
        if not worn and all(float(c.get(k, 0)) < 0.5 for k in add):
            for k in add:
                c.pop(k, None)
            return True
        r = self.I.rec(char, st)
        lp, ls = self.I.lean(char, "pain"), self.I.lean(char, "show")
        top = float(self.sc("climax_at", 100)) - 1
        dec = {"pain": float(self.sc("pain_decay", 0.85)), "shame": float(self.sc("shame_decay", 0.9)), "anx": float(self.sc("anx_decay", 0.8))}
        for _ in range(n):
            for k in add:                            # 着けている間は溜まり (上限 100 に近づくほど溜まりにくい), 無ければ戻る
                x = float(c.get(k, 0))
                c[k] = round(x + add[k] * (1 - x / 100.0) if add[k] else x * dec[k], 2)
            inc = g_gain * float(self.sc("heart_gain_k", 0.5)) + float(self.sc("pain_joy", 0.12)) * c["pain"] * max(0.0, lp) \
                + float(self.sc("shame_joy", 0.1)) * c["shame"] * max(0.0, ls)
            inc *= 1 + float(self.sc("anx_sense", 0.4)) * c["anx"] / 100.0
            if inc > 0 and r["arousal"] < top:
                r["arousal"] = min(top, r["arousal"] + inc)
        return True

    def _her_stop(self, char, st, c, t, **kw):
        """相手の合図 (やめてと言う). 口枷を着けていれば, 言葉ではなく決めておいた手の合図で."""
        gd = self.body.gear()
        if any(gd[g].get("gag") for g in set(((c.get("gear") or {}).get("her") or {}).values())):
            self._note(char, c, "gag_sign", t)
            self._new_beat(c, "stop", t, text=self._fmt(char, NOTE["gag_sign"]))
            self.app.trace.add("intim", "相手の合図 (手で)", char["id"], t, act=c.get("act"), **kw)
            return None
        text = self._say(char, c, "intim.stop", t)
        self._new_beat(c, "stop", t, text=text)
        self.app.trace.add("intim", "相手の合図", char["id"], t, act=c.get("act"), **kw)
        return None

    # ------------------------------------------------------------------ 相手の番
    def _her_turn(self, char, st, c, t, trusted=False):
        """相手が選ぶ: 続ける / 行為を変える (自分で脱ぐ・こちらを脱がせることも) / 体勢を変えたいと言う / 自分で脱ぐ. 言葉を添えることも.
        行為を変えるのは, 相手からの自律の迫り (S125): あなたが「応じる / 断る」を選ぶ切れ目 (offer) になる. 黙っていれば応じる.
        あなたが任せた (trusted) ときだけ, 聞かずにそのまま始める.
        選んだ手は _her_offer・_her_act・_her_ask・_her_undress で場面に写す (🧪 で相手の手を選ぶ her_move も同じ道)."""
        v, r = self.I.vals(char), self.I.rec(char, st)
        acts = self.acts()
        lvl = v["open"] + r["fam"]
        cur = acts.get(c.get("act") or "")
        lead = float(self.sc("her_lead", 0.45)) * (1 + 0.6 * v["lead"])
        if cur and cur.get("insert"):
            lead *= 0.3                               # 入れている最中は, 行為は変えず体勢を変えるほうへ
        hw = self._her_word(char, st, c)
        if not cur or random.random() < lead * (0.4 if c.get("act_turns", 0) < 3 else 1.0):
            pick = self._her_pick(char, st, c, lvl)
            if pick:
                return self._her_act(char, st, c, pick, t, word=hw) if trusted else self._her_offer(char, st, c, pick, t)
        if cur and random.random() < float(self.sc("her_posture_ask", 0.12)) * (2.5 if cur.get("insert") else 1.0):
            ts = self.I.tagset(char)
            at = c.get("at")
            pd = {p: self.pos_of(cur, p, at if self.body.place_ok(at, p) else None) for p in cur.get("postures") or [] if p != c.get("posture")}
            cands = [p for p, d in pd.items() if d and float(cur["bold"]) + float(d["bold"]) <= lvl
                     and not any(ts.get(x) == "ng" for x in d.get("tags") or [])]
            if cands:
                p = max(cands, key=lambda x: self.I.role_fit(char, *self.I.role_of(cur, pd[x])) + random.uniform(0, 0.6))
                return self._her_ask(char, st, c, p, t)
        if r["arousal"] > 30 and random.random() < float(self.sc("her_undress", 0.18)):
            hd = self.part_defs("her")
            cands = [p for p in self.her_removable(c) if float(hd[p].get("bold", 4)) <= lvl]
            if cands:
                part = min(cands, key=lambda x: float(hd[x].get("bold", 4)))
                return self._her_undress(char, st, c, "her", part, t)
        return self._turn(char, st, c, t, her_word=hw)

    def _her_offer(self, char, st, c, pick, t):
        """相手から迫る (S125. キャラ → あなた の自律): してくる / してほしいと導く / 見せつける / 見せてと言う. 体勢も一緒に動かす
        (押し倒す・顔に座る・踏む など). あなたは 応じる / 断る (黙っていれば応じる)."""
        a = self.acts()[pick["act"]]
        pd = self.pos_of(a, pick.get("posture"), pick.get("at")) or {}
        moving = pick.get("posture") != c.get("posture") or pick.get("at") != c.get("at")
        pose = "・%s" % pd["label"] if moving and pd.get("label") else ""
        if a.get("solo") and a["who"] == "her":
            note = "（{name}が、こちらに見せようとしている: %s%s）" % (a["label"], pose)
        elif a.get("solo") or a["who"] == "you":
            note = "（%s%s）" % (self.words(c, a, a["her_do"]), pose)          # 見せてと言われた / してほしそうに身を寄せてきた
        else:
            note = "（{name}が、こちらに迫ってきた: %s%s）" % (self.words(c, a, a["label"]), pose)
        self._log(c, "note", self._fmt(char, note), t)
        key = self._act_line(a, c, "her") if a.get("solo") else "intim.s.her_lead" if a["who"] == "her" else "intim.s.offer_ask"
        text = self._say(char, c, key, t)
        self._new_beat(c, "offer", t, text=text, pick=pick)
        self.app.trace.add("intim", "相手から迫った", char["id"], t, act=pick["act"], posture=pick.get("posture"))
        return None

    def _offer_no(self, char, st, c, b, t):
        """相手から迫ったのを断った: その行為はこの場面ではもうしてこない. 動くのは相手の値だけ (気にする度 bother で少し)."""
        app = self.app
        r = self.I.rec(char, st)
        pick = b.get("pick") or {}
        c["no_acts"] = list(dict.fromkeys((c.get("no_acts") or []) + [pick.get("act")]))
        D = self.I.cfg().get("declined") or {}
        bother = _clip(self.I.vals(char)["bother"] * (0.6 + 0.4 * r["want"] / 100.0), 0.05, 1.3)
        eff, _ = app.bonds.realize(char, st, {"mood": float(D.get("mood", -6)) * float(self.sc("offer_bother", 0.5)) * bother}, "_intim_no", t)
        app.apply_effects(st, app.trait_effects(char, eff), t)
        r["unmet"] = min(100.0, r["unmet"] + float(self.sc("offer_unmet", 3)) * bother)
        self._log(c, "me", "（それは、いまはいい、と伝えた）", t)
        text = self._say(char, c, "intim.s.offer_no", t)
        self._new_beat(c, "go", t, text=text)
        app.trace.add("intim", "相手から迫ったのを断った", char["id"], t, act=pick.get("act"), bother=round(bother, 2))
        return None

    def _her_act(self, char, st, c, pick, t, word=None):
        """相手が行為を変える (pick: _her_pick の形). 要る服は自分で脱ぐ / こちらの服は脱がせてくる (外側から)."""
        a = self.acts()[pick["act"]]
        for who, g in self.undress_for(c, a):
            if c[who].get(g):
                c[who][g] = False
                self._note(char, c, "her_undress" if who == "her" else "her_undress_you", t, part=self.part_defs(who)[g]["label"])
        self._set_dress(char, st, c)
        self._apply(char, st, c, pick, t, by="her")
        c["now"] = "eager"                            # 自分から選んだ
        ts = self.I.tagset(char)
        for x in a.get("tags") or []:                 # 好きなことを自分から: 好きだと知ることがある (段 3)
            if ts.get(x) == "like":
                note = self.I.learn_tag(char, st, x, float(self.I.P("learn_like_her", 0.35)), t)
                if note:
                    self._log(c, "note", note, t)
        key = self._act_line(a, c, "her") if random.random() < 0.6 else "intim.s.her_lead"
        return self._turn(char, st, c, t, said=self._say(char, c, key, t), her_word=word)     # 解釈・型ごとのひと言 (相手がした)

    def _her_ask(self, char, st, c, p, t):
        """相手が体勢を変えたいと言う (いまの行為で成り立つ体勢 p. 答えは あなた: 応じる / このままがいい)."""
        cur = self.acts().get(c.get("act") or "")
        at = c.get("at") if self.body.place_ok(c.get("at"), p) else None
        self._note(char, c, "ask_posture", t, posture=self.pos_of(cur, p, at)["label"])
        text = self._say(char, c, "intim.s.ask_posture", t)
        self._new_beat(c, "ask", t, text=text, posture=p, at=at)
        return None

    def _her_undress(self, char, st, c, who, part, t):
        """相手が脱ぐ (who=her: 自分の服) / こちらの服を脱がせる (who=you)."""
        if who == "her":
            self._apply(char, st, c, {"kind": "undress", "part": part}, t, by="her")
        else:
            c["you"][part] = False
            self._note(char, c, "her_undress_you", t, part=self.part_defs("you")[part]["label"])
        return self._turn(char, st, c, t, said=self._say(char, c, "intim.s.her_undress", t))

    # ------------------------------------------------------------------ 相手の手を選ぶ (🧪 確かめ用の切り替え)
    def her_options(self, char, st, c):
        """相手の番で相手がとれる手 (🧪 で「相手」に切り替えたときのボタン). 体の条件 (着けた道具で塞がる・道具を持っているか) は
        本当のまま. 壁・NG・好きな人だけ・強引なプレイの条件は見ない (確かめたい手を選ぶため). 服は要れば自分で脱ぐ / 脱がせてくる.
        acts は あなたの番と同じ形 (m = 向き.媒体). 向き: 相手がしてくる (who=her) / してほしいと導く (who=you)."""
        acts = self.acts()
        cur = acts.get(c.get("act") or "")
        seen = self.I.seen(st)
        out = {"acts": [], "labels": {"m": {}, "t": {}, "k": {}}, "postures": [], "undress": [], "more": []}
        L = out["labels"]
        for a in acts.values():
            if a["id"] == c.get("act") or not self.items_ok(char, st, c, a, who="her") or not self.needs_ok(dict(c, her={}, you={}), a)                     or not self._her_posture(c, a):
                continue
            if a.get("solo"):                         # 自分が自分に (S125): 見せつける (相手) / 見せてと言う (あなたに)
                mk = "solo." + a["who"]
                L["m"].setdefault(mk, {"label": "相手が自分で（見せつける）" if a["who"] == "her" else "あなたに見せてと言う", "icon": "🪞"})
                L["t"].setdefault(a["id"], {"label": a["label"]})
                out["acts"].append({"id": a["id"], "m": mk, "t": a["id"], "k": a["type"], "name": a["label"]})
                L["k"].setdefault(a["type"], {"label": a["k_label"], "icon": self.body.types()[a["type"]].get("icon", "")})
                continue
            mine = a["who"] == "her"
            mk = "%s.%s" % (a["who"], a["media"])
            ml = self.her_word(c, a["media"], a["m_label"])[0] if mine and a["mkind"] == "part" else a["m_label"]
            L["m"].setdefault(mk, {"label": ("%sの%s" if mine else "あなたの%sで（%sが導く）") % (
                ("相手", ml) if mine else (a["m_label"], "相手")),
                "icon": (self.body.tools().get(a["media"]) or {}).get("icon", "")})
            tk = "%s.%s" % (a["who"], a["target"])
            L["t"].setdefault(tk, {"label": ("あなたの" + a["t_label"]) if mine else "相手の" + self.her_word(c, a["target"], a["t_label"])[0]})
            L["k"].setdefault(a["type"], {"label": a["k_label"], "icon": self.body.types()[a["type"]].get("icon", "")})
            x = {"id": a["id"], "m": mk, "t": tk, "k": a["type"]}
            if a.get("named"):
                x["name"] = a["label"]
            m = tag_mark(seen, a.get("tags"))
            if m:
                x["mark"] = m
            out["acts"].append(x)
        out["acts"].sort(key=lambda x: x["m"].split(".")[0] != "her")      # 相手がしてくる組を先に (導く組はあと)
        if cur:
            for p in cur.get("postures") or []:
                if p == c.get("posture"):
                    continue
                pd = self.pos_of(cur, p, c.get("at") if self.body.place_ok(c.get("at"), p) else None)
                if pd:
                    out["postures"].append({"id": p, "label": "体勢を変えたいと言う: %s" % pd["label"]})
        hd, yd = self.part_defs("her"), self.part_defs("you")
        out["undress"] = [{"id": "her:" + p, "label": "自分で%sを脱ぐ" % hd[p]["label"]} for p in self.her_removable(c)]             + [{"id": "you:" + p, "label": "あなたの%sを脱がせる" % yd[p]["label"]} for p in self.you_removable(c)]
        busy = cur or (c.get("gear") or {}).get("her")          # 行為も着けた道具も無ければ, 一手は進まない (達するは出さない)
        out["more"] = [{"id": "keep", "label": "このまま続ける"}] + ([{"id": "climax", "label": "達する"}] if busy else [])             + [{"id": "stop", "label": "やめてと合図する"}, {"id": "done", "label": "もう終えたいと言う"}]
        return out

    def _her_posture(self, c, a):
        """相手が行為 a を選んだときの体勢と場所: いまの体勢で成り立てばそのまま, でなければ成り立つ最初の組. 無ければ None."""
        at0 = a.get("at") or c.get("at")
        ps = [p for p in a.get("postures") or [] if self.pos_of(a, p, at0 if self.body.place_ok(at0, p) else None)]
        if not ps:
            return None
        p = c.get("posture") if c.get("posture") in ps else ps[0]
        return p, at0 if self.body.place_ok(at0, p) else None

    def her_move(self, kind, arg=None, beat=None, now=None):
        """🧪 相手の手を選ぶ: いまの「あなたの番」を, 相手がその手を選んだ相手の番にする (ふだんの相手の番と同じ道).
        kind: act (行為 id) / posture (体勢を変えたいと言う) / undress ("her:<部品>" / "you:<部品>") / more (keep・climax・stop・done)."""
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
        if b.get("kind") != "go":
            raise ValueError("いまは答えるところです（相手の手は、あなたの番のときに選べます）")
        char, st = app.char(c["cid"]), app.state(c["cid"])
        o = self.her_options(char, st, c)
        if not any(x["id"] == arg for x in o.get({"act": "acts", "posture": "postures", "undress": "undress", "more": "more"}.get(kind, ""), [])):
            raise ValueError("いまはできません")
        c["last_in"] = now
        app.presence.rec()["input"] = now
        app.trace.add("intim", "（確かめ用）相手の手を選んだ", char["id"], now, kind=kind, arg=arg)
        if kind == "act":                            # ふだんの相手の番と同じく, 迫って「応じる / 断る」を待つ (S125)
            a = self.acts()[arg]
            p, at = self._her_posture(c, a)
            out = self._her_offer(char, st, c, {"kind": "act", "act": arg, "posture": p, "at": at,
                                                "cond": self._cond_have(c) if a.get("insert") else None}, now)
        elif kind == "posture":
            out = self._her_ask(char, st, c, arg, now)
        elif kind == "undress":
            who, _, part = arg.partition(":")
            out = self._her_undress(char, st, c, who, part, now)
        elif arg == "keep":
            out = self._turn(char, st, c, now)
        elif arg == "climax":
            self.I.rec(char, st)["arousal"] = float(self.sc("climax_at", 100))
            out = self._turn(char, st, c, now)
        elif arg == "stop":
            out = self._her_stop(char, st, c, now, lab=True)
        else:
            self._new_beat(c, "done", now, text=self._say(char, c, "intim.s.done", now))
            out = None
        if out:
            return {"ended": out}
        app.presence.save()
        app.save_state(char["id"])
        return {"intim": self.view(now)}

    def _her_pick(self, char, st, c, lvl):
        """相手が次にしたい行為: 自分の壁 (open + fam) の内側で, いまより少し先へ (高まりが高いほど先へ). 主導の好みで寄せる.
        候補は両方の向き (相手が媒体 = 自分からしてくる / あなたが媒体 = してほしいと導く). 着けた道具で塞がった部位は使わない.
        要る服は, 自分の服なら壁の内側の物だけ自分で脱ぐ, あなたの服は脱がせてくる (undress_for)."""
        v, r = self.I.vals(char), self.I.rec(char, st)
        acts = self.acts()
        cur = acts.get(c.get("act") or "")
        target = (float(cur["bold"]) if cur else 2.0) + r["arousal"] / 40.0
        hd = self.part_defs("her")
        ts = self.I.tagset(char)
        I = self.I
        nk = float(self.sc("her_named_k", 2.5))
        cands, ws = [], []
        no = set(c.get("no_acts") or [])                  # この場面で迫って断られた行為は, もうしてこない (S125)
        for a in acts.values():
            if a["id"] == c.get("act") or a["id"] in no or float(a["bold"]) > lvl or not self.items_ok(char, st, c, a, who="her"):
                continue                              # 道具 (段 4): 持ち物にあるか, 自分の物
            if not self.needs_ok(dict(c, her={}, you={}), a):
                continue                              # 着けた道具で塞がっている (服は脱げるので見ない)
            if any(who == "her" and float(hd.get(g, {}).get("bold", 4)) > lvl for who, g in self.undress_for(c, a)):
                continue                              # 自分では脱げない (壁の外) 服が要る
            if a.get("insert") and not a.get("anal") and not self._cond_have(c) and v["raw"] < 0.3:
                continue                              # 避妊具なしでは, 自分からは入れない人
            tags = a.get("tags") or []
            if any(ts.get(x) == "ng" for x in tags) or (a.get("like_only") and not all(ts.get(x) == "like" for x in tags)):
                continue                              # NG のタグ (段 3) は自分からは選ばない
            at0 = a.get("at") or c.get("at")
            pd = {p: self.pos_of(a, p, at0 if self.body.place_ok(at0, p) else None) for p in a.get("postures") or []}
            ps = [p for p, d in pd.items() if d and float(a["bold"]) + float(d["bold"]) <= lvl
                  and not any(ts.get(x) == "ng" for x in d.get("tags") or [])]
            if not ps:
                continue
            fits = {p: I.role_fit(char, *I.role_of(a, pd[p])) for p in ps}
            if a.get("play"):                         # 強引なプレイは, 好みが合い, 乗っているときだけ (役が合う体勢だけ)
                ps = [p for p in ps if fits[p] >= float(I.P("play_match", 0.35))]
                if not ps or r["arousal"] < 35:
                    continue
                fits = {p: fits[p] for p in ps}
            fit = max(fits.values())
            w = 2.718 ** (-((float(a["bold"]) - target) ** 2) / 2.0) * 2.718 ** (min(1.0, fit) - 1.0)                 * (2.0 if any(ts.get(x) == "like" for x in tags) else 1.0) * (nk if a.get("named") else 1.0) * (float(self.sc("her_solo_k", 2.0)) if a.get("solo") else 1.0) * random.uniform(0.5, 1.5)
            if cur and float(a["bold"]) < float(cur["bold"]) - 0.25:
                w *= 0.3                              # 前の段へ戻るのは, 先へ進むより少ない
            cands.append((a, ps, fits))
            ws.append(w ** 2)
        if not cands:
            return None
        a, ps, fits = random.choices(cands, ws)[0]    # 重みのくじ (候補が多いので, いちばん重い 1 つに決め打ちしない)
        stay = c.get("posture") in ps and random.random() >= float(self.sc("her_pose_move", 0.25)) * (1 + v["lead"])
        #   いまの体勢で成り立てば, たいていはそのまま. 主導したい人ほど, 好みの役の体勢へ自分から動かす (押し倒す・顔に座る など. S125)
        p = c.get("posture") if stay else max(ps, key=lambda x: fits[x] + random.uniform(0, 0.6))
        at0 = a.get("at") or c.get("at")                  # いまの体勢で成り立てば, 体勢はそのまま
        return {"kind": "act", "act": a["id"], "posture": p, "at": at0 if self.body.place_ok(at0, p) else None, "cond": self._cond_have(c) if a.get("insert") else None}

    # ------------------------------------------------------------------ 答える
    def _answer(self, char, st, c, b, arg, now):
        k = b.get("kind")
        if k == "offer":                              # 相手から迫った (S125): 応じる / 断る
            if arg == "yes" and (b.get("pick") or {}).get("act") in self.acts():
                self._log(c, "me", "（応じた）", now)
                return self._her_act(char, st, c, b["pick"], now)
            if arg == "no":
                return self._offer_no(char, st, c, b, now)
            raise ValueError("応じるか、断るか を選んでください")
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
            self._apply(char, st, c, {"kind": "posture", "posture": b["posture"], "at": b.get("at")}, t, by="her")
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
        worn = ((c.get("gear") or {}).get("her") or {}).values()
        play = req.get("kind") == "continue" and (bool(cur.get("play")) or any(self.body.gear()[g].get("play") for g in worn))
        #   強引なプレイ (着けている道具も) の途中の合図: 頼んでも折れない (渋々では続けない)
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
        if b.get("kind") in ("go", "ask", "refused", "offer") and c.get("act") and not c.get("begged"):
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
        P = self.body.parts()
        if where == "out":                            # 中はだめと言われて外で (と, 聞かずに中で出そうとして止められた): お腹に
            where = OUT
        if where in P:                                # 出す所 (部位). 中 = いま入っている所 (後ろ・口)
            c["fin"] = where
            if where == (self.acts().get(c.get("act") or "") or {}).get("hole"):
                self._note(char, c, "fin_in", t)
            else:
                self._note(char, c, "fin_part", t, part=P[where]["label"])
        elif where == "onahole":
            c["fin"] = "onahole"
            self._note(char, c, "fin_toy", t)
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
                c["fin"] = OUT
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
        c["fin"] = (self.acts().get(c.get("act") or "") or {}).get("hole") or "vagina"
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
        gear = ",".join(sorted("%s=%s" % kv for kv in ((c.get("gear") or {}).get("her") or {}).items()))
        return "|".join(str(x) for x in (c.get("act"), c.get("posture"), c.get("at"), c.get("costume"), her, gear, c.get("cond"), c.get("fin"), bool(c.get("climax_now"))))

    def _pic(self, char, st, c, t, force=False):
        """行為・体勢・服・達したところ が変わったら絵の記録を作る. 生成中なら作らず次に回す (前の絵のまま).
        force: 変わっていなくても・自動生成がオフでも作る (NSFW の確かめ用の画面の「この絵を作り直す」. core/nsfwlab.py)."""
        app = self.app
        sig = self._sig(c)
        if (sig == c.get("sig") and not force) or not self.pic_act(c):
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
        """絵に使う行動の形. 行為の層は名前の付く組 (intim.n.<id>) か, 型 (intim.k) + 媒体 (intim.m.<誰>.<媒体>) + 部位
        (intim.t.<誰>.<部位>). 着けた道具 (intim.gear)・体勢・一人称・避妊具・出した所・達した の層を添える. 定義に無い層は足さない
        (あなたの体の層は作っていない: あなた (男) は描かない). 行為も着けた道具も無ければ None."""
        a = self.acts().get(c.get("act") or "")
        worn = list(dict.fromkeys(((c.get("gear") or {}).get("her") or {}).values()))
        if not a and not worn:
            return None
        has = lambda k: self.app.prompts.item(k) is not None     # noqa: E731
        more = []
        hp, hb, side = self.her_side(a) if a else (None, None, None)
        hw, sk = self.her_cover_layer(c, hp, hb, side, has) if hp else (None, None)
        named = a and a.get("named") and not self.covered_now(c, a)     # 服の上からなら名前の組 (裸のタグ入り) は使わない
        if a and a.get("solo") and a["who"] == "you":
            pass                                       # あなたが自分で (S125): あなたの体の層は付けない (相手が見ている層だけ. 下の solo)
        elif a and not named:
            tgt = self.owner_tgt(a)
            for src, k in (("媒体: " + a["m_label"], "intim.m.%s.%s" % (a["who"], a["media"])),
                           ("部位: " + a["t_label"], "intim.t.%s.%s" % (tgt, a["target"]))):
                if hw is not None and k == "intim.%s.her.%s" % (side, hp):
                    if not sk:
                        continue                       # 覆われているのに合う層が無い: 裸の部位の層は付けない
                    src, k = ("媒体: " if side == "m" else "部位: ") + hw, sk
                if has(k):
                    more.append({"src": src, "key": k})
        elif sk:
            more.append({"src": ("媒体: " if side == "m" else "部位: ") + hw, "key": sk})
        if a and a.get("solo") and has("intim.solo." + a["who"]):
            more.append({"src": "自分で: " + a["label"], "key": "intim.solo." + a["who"]})
        for g in worn:
            if has("intim.gear." + g):
                more.append({"src": "着けた道具: " + self.body.gear()[g]["label"], "key": "intim.gear." + g})
        pd = self.pos_of(a, c.get("posture"), c.get("at")) if c.get("posture") else None
        for k in (pd or {}).get("pic") or []:          # 体勢: 名前の付く組なら intim.posture.<id>, 無ければ二人の姿勢の層. 場所の層も
            if has(k):
                more.append({"src": "体勢: " + pd["label"], "key": k})
        more.append({"src": "一人称", "key": "intim.pov"})          # 絵は相手だけ: あなた (男) は映さない. あなたの服も絵には出ない
        if a and a.get("insert") and c.get("cond") in ("mine", "hers") and not c.get("fin"):
            more.append({"src": "避妊具", "key": "intim.condom"})
        if c.get("fin") and has("intim.fin." + c["fin"]):
            more.append({"src": "達した", "key": "intim.fin." + c["fin"]})
        if c.get("climax_now"):
            more.append({"src": "相手が達した", "key": "intim.her_climax"})
        if not a:
            return {"id": "_intim", "name": "・".join(self.body.gear()[g]["label"] for g in worn), "icon": "🌙", "pos": "", "neg": "", "more": more}
        pkey = "intim.n." + a["named"] if named and has("intim.n." + a["named"]) else \
            "intim.solo.you" if a.get("solo") and a["who"] == "you" else "intim.k." + a["type"]
        if pkey == "intim.solo.you":
            more = [x for x in more if x["key"] != pkey]
        return {"id": "_intim", "name": a["label"], "icon": "🌙", "pkey": pkey, "more": more}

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
        p = self.pos_of(a, c.get("posture"), c.get("at")) if c.get("posture") else None
        hd, yd = self.part_defs("her"), self.part_defs("you")
        out = {"cid": c["cid"], "name": c.get("name", ""), "t": c["t"], "mins": int((now - c["t"]) // 60), "entry": c.get("entry"),
               "act": a["label"] if a else None, "posture": p["label"] if p else None,
               "her_wear": [(c.get("costume_name") or hd[x]["label"]) if x == "dress" and c.get("costume") else hd[x]["label"]
                            for x, on in c["her"].items() if on and x in hd],
               "you_wear": [yd[x]["label"] for x, on in c["you"].items() if on],
               "her_gear": list(dict.fromkeys(self.body.gear()[g]["label"] for g in ((c.get("gear") or {}).get("her") or {}).values())),
               "cond": c.get("cond"), "log": c.get("log", [])[-10:], "known": self.I.known_words(st)}
        if b:
            out["beat"] = {"id": b["id"], "kind": b["kind"], "text": b.get("text"), "left": max(0, int(-(-(b["due"] - now) // 1)))}
            k = b["kind"]
            if k == "go":
                out["opts"] = self.options(char, st, c)
                if nsfwlab_mod.on() and getattr(app, "lab", None):      # 🧪 相手の手も選べる (画面の「あなた / 相手」の切り替え)
                    out["her_opts"] = self.her_options(char, st, c)
            else:
                out["answers"] = {
                    "offer": [{"id": "yes", "label": "応じる"}, {"id": "no", "label": "断る"}],
                    "ask": [{"id": "yes", "label": "応じる"}, {"id": "no", "label": "このままがいい"}],
                    "refused": [{"id": "drop", "label": "頼むのをやめる"}, {"id": "press", "label": "それでも頼む"}],
                    "stop": [{"id": "stop", "label": "やめる"}, {"id": "press", "label": "少しだけ続けたいと頼む"}],
                    "beg": [{"id": "yes", "label": "受ける"}, {"id": "no", "label": "やっぱりやめる"}],
                    "raw": [{"id": "out", "label": "外で終える（お腹に）"}, {"id": "press", "label": "それでも頼む"}],
                    "done": [{"id": "end", "label": "終える"}, {"id": "press", "label": "もう少しだけと頼む"}]}.get(k, [])
        return out
