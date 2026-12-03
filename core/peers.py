"""キャラどうしの仲を知る手立て (A76).

キャラどうしの関係 (engine.relation: a から見た b の knows / affinity) は裏の値で, 画面に数値は出さない.
あなたが知るのは, 相手が口にしたこと・聞いて答えてくれたこと・三人でいたときの様子だけ.

- 好意の帯 (band): affinity 60 以上 warm (仲がいい) / 40 以上 plain (ふつう) / それ未満 uneasy (苦手). 知らなければ None.
- 知ったこと: st["peers"][b] = {t0 (初めて), t (最後に知った), feel, via}. st["known"] は 30 件で消えるので, 別に持つ.
  via: talk (会って話して) / message / phone / ask (聞いた) / seen (三人でいたときに見た).
  関係性タブの A の欄に言葉で出す (数値は出さない). OLD_DAYS より前に知ったことは「前は〜」.
- 話す (tell): 会話・メッセージ・電話の切れ目で, 知っている B のことを話す. 1 日に一度まで. くじだけ (TELL_P).
  あなたと B の仲に嫉妬して気づいた直後 (JEALOUS_SPAN) は, B の話が出やすい (×JEALOUS_F. B を選ぶ重みも上げる).
- 聞く (ask. 対面のコマンド「〇〇のこと、どう思う？」): 知らなければ「知らない」. 知っていれば帯のとおりに答えるか, ぼかす.
  ぼかしやすさは性格 (poker: 顔に出さない)・あなたへの信頼の低さ・B を恋敵と見ているか (bonds.rival_w) で決まる.
  ぼかした答えからは何も知ったことにならない.
- 三人でいるとき (together): A と B が同時にそばにいて, 二人が互いを知っていれば, 日に一度, 二人のやりとりの様子が記録に出る.
  どちらかが苦手なら ぎこちない / どちらも好きなら 仲よさそう / ほかは ふつう. 二人の欄の両方に残る.
- 効き目は無い (知るだけ. bonds.realize を通す交流ではない). 遡及: しない (知ったことはこの版から).
"""
import random
import time
from datetime import datetime

BANDS = ((60.0, "warm"), (40.0, "plain"))
TELL_P = {"talk": 0.12, "message": 0.08, "phone": 0.15}
JEALOUS_SPAN = 2 * 86400
JEALOUS_F = 3.0
OLD_DAYS = 30
DODGE_BASE = 0.12
VIA_WORD = {"talk": "会って話して", "message": "メッセージで", "phone": "電話で", "ask": "聞いて", "seen": "そばで見て",
            "spot": "出先で二人を見かけて", "fight": "喧嘩の愚痴を聞いて"}
FEEL_WORD = {"warm": "仲がよさそう", "plain": "ふつうの仲", "uneasy": "あまり合わないらしい"}
FEEL_OLD = {"warm": "仲がよさそうだった", "plain": "ふつうの仲だった", "uneasy": "あまり合わないらしかった"}

LINES = {
    "peer.talk_warm": "そういえば、この前{who}と話したんです。やっぱり話しやすい人ですね。",
    "peer.talk_plain": "そういえば、{who}とこの前ちょっと話しました。特に何ってわけでもないですけど。",
    "peer.talk_uneasy": "……{who}って、ちょっと苦手なんですよね。悪い人じゃないとは思うんですけど。",
    "peer.ask_warm": "{who}ですか？ 好きですよ。一緒にいて楽な人です。",
    "peer.ask_plain": "{who}？ ……ふつう、ですかね。よくも悪くも。",
    "peer.ask_uneasy": "……正直、{who}はちょっと苦手です。",
    "peer.ask_dodge": "{who}のこと？ ……さあ、どうでしょう。なんでそんなこと聞くんですか。",
    "peer.ask_unknown": "{who}？ ……会ったことないと思います。どんな人なんですか？",
}
SCENE_LABEL = {
    "peer.talk_warm": "ほかのキャラ / 知っている X のことを話す: 好き ({who} に X の名前. 会話・メッセージ・電話の切れ目. 文のみ, 📱 なし)",
    "peer.talk_plain": "ほかのキャラ / 知っている X のことを話す: ふつう",
    "peer.talk_uneasy": "ほかのキャラ / 知っている X のことを話す: 苦手",
    "peer.ask_warm": "ほかのキャラ / 「X のこと、どう思う？」と聞かれて正直に答える: 好き ({who})",
    "peer.ask_plain": "ほかのキャラ / 聞かれて正直に答える: ふつう",
    "peer.ask_uneasy": "ほかのキャラ / 聞かれて正直に答える: 苦手",
    "peer.ask_dodge": "ほかのキャラ / 聞かれて, はぐらかす (本当の気持ちは言わない)",
    "peer.ask_unknown": "ほかのキャラ / 聞かれたが, X を知らない",
}
NOTE = {"warm": "（{a}と{b}は、楽しそうに話していた）", "plain": "（{a}と{b}は、ふつうに言葉を交わしていた）",
        "uneasy": "（{a}と{b}の間は、どこかぎこちなかった）"}


def band(aff):
    for lo, k in BANDS:
        if aff >= lo:
            return k
    return "uneasy"


class Peers:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ 裏の値を読む
    def feel(self, a, b):
        """a から見た b の帯 (知らなければ None)."""
        r = self.app.relation(a, b)
        return band(r["affinity"]) if r["knows"] else None

    def knows(self, cid):
        return [b for b in self.app.chars if b != cid and self.app.relation(cid, b)["knows"]]

    # ------------------------------------------------------------------ 知ったこと
    def learn(self, st, b, feel, via, now):
        rec = st.setdefault("peers", {})
        k = rec.get(b)
        if not k:
            k = rec[b] = {"t0": now}
        k.update(t=now, feel=feel, via=via)
        return k

    def view(self, char, st, now=None):
        """関係性タブ: 知っている, この人とほかのキャラの仲 (新しく知った順. 言葉だけ)."""
        now = now or time.time()
        out = []
        for b, k in (st.get("peers") or {}).items():
            if b not in self.app.chars or k.get("feel") not in FEEL_WORD:
                continue
            old = now - float(k.get("t") or 0) > OLD_DAYS * 86400
            out.append({"id": b, "name": self.app.chars[b].get("name", b), "t": k.get("t"), "via": VIA_WORD.get(k.get("via"), ""),
                        "text": (FEEL_OLD if old else FEEL_WORD)[k["feel"]], "old": old})
        out.sort(key=lambda x: -(x["t"] or 0))
        return out

    # ------------------------------------------------------------------ 話す
    def tell(self, char, st, now, via):
        """会話・メッセージ・電話の切れ目に, 知っている B の話をするか. (セリフの文, キー) か None. 1 日に一度まで."""
        cid = char["id"]
        day = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
        if st.get("peers_told") == day:
            return None
        cands = self.knows(cid)
        if not cands:
            return None
        jl = st.get("jealous") or {}
        hot = [b for b in cands if now - float(jl.get(b, -1e18)) < JEALOUS_SPAN]
        p = TELL_P.get(via, 0.1) * (JEALOUS_F if hot else 1.0)
        if random.random() >= p:
            return None
        b = random.choices(cands, [4.0 if x in hot else 1.0 for x in cands])[0]
        f = self.feel(cid, b)
        st["peers_told"] = day
        self.learn(st, b, f, via, now)
        key = "peer.talk_" + f
        self.app.trace.add("peers", "ほかのキャラのことを話した: %s (%s)" % (b, f), cid, now, via=via, jealous=b in hot)
        return self.line(char, key, b), key

    # ------------------------------------------------------------------ 聞く
    def options(self, cid):
        """「〇〇のこと、どう思う？」の候補: あなたが知っている, cid 以外のキャラ (cid が知っているかは見せない)."""
        return [{"id": o, "label": self.app.chars[o].get("name", o)} for o in self.app.chars
                if o != cid and self.app.bonds.stage(o)]

    def dodge_p(self, char, st, b, now):
        cid = char["id"]
        poker = float(self.app.traits(char).get("poker", 1.0))
        p = DODGE_BASE + 0.35 * (poker - 1.0)
        trust = float(st["params"].get("trust", 50))
        p += max(0.0, 50.0 - trust) / 100.0                       # 信頼が低いと本音を言わない
        if self.app.bonds.rival_w(cid, b, now) > 0:
            p += 0.3                                              # 恋敵と見ている相手のことは正直に言わないことも
        return max(0.03, min(0.85, p))

    def ask(self, char, st, b, now):
        """聞かれて答える. セリフの文を返す."""
        cid = char["id"]
        if b == cid or b not in self.app.chars or not self.app.bonds.stage(b):
            raise ValueError("誰のことを聞くのかを選んでください")
        f = self.feel(cid, b)
        if f is None:
            key = "unknown"
        elif random.random() < self.dodge_p(char, st, b, now):
            key = "dodge"
        else:
            key = f
            self.learn(st, b, f, "ask", now)
        self.app.trace.add("peers", "どう思う？と聞かれた: %s → %s" % (b, key), cid, now)
        return self.line(char, "peer.ask_" + key, b)

    # ------------------------------------------------------------------ 三人でいるとき
    def together(self, cid, now):
        """cid がそばにいて, ほかにもそばにいるキャラがいれば, 二人の様子を日に一度だけ記録に出す. 文か None."""
        app = self.app
        comp = app.bonds.company(now)
        if cid not in comp or len(comp) < 2:
            return None
        day = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
        for b in comp:
            if b == cid:
                continue
            fa, fb = self.feel(cid, b), self.feel(b, cid)
            if fa is None or fb is None:
                continue
            sa, sb = app.state(cid), app.state(b)
            seen = sa.setdefault("peers_seen", {})
            if seen.get(b) == day:
                continue
            seen[b] = day
            sb.setdefault("peers_seen", {})[cid] = day
            f = "uneasy" if "uneasy" in (fa, fb) else "warm" if fa == fb == "warm" else "plain"
            self.learn(sa, b, f, "seen", now)
            self.learn(sb, cid, f, "seen", now)
            app.save_state(b)
            app.trace.add("peers", "三人でいて, %s と %s の様子を見た (%s)" % (cid, b, f), cid, now)
            return NOTE[f].format(a=app.chars[cid].get("name", cid), b=app.chars[b].get("name", b))
        return None

    # ------------------------------------------------------------------ セリフ
    def line(self, char, key, b):
        app = self.app
        t = app.persona_text(char, key) or LINES[key]
        fp, _, call = app.pronouns(char)
        return t.replace("{fp}", fp).replace("{call}", call).replace("{who}", app.chars[b].get("name", b))
