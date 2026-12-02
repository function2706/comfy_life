"""家の中で靴を履いてもらう (A64. S68).

- 頼み: 家の中で着せ替えを頼むとき,「家でも靴を履いてもらう」を付けたときだけ (外から帰ってきた靴・「いまの服から」で
  入った靴は頼みにしない). 靴は組み合わせの靴の欄か, 一式 (ドレス類・コスプレ) の自分の靴.
- 応じるかは本人しだい (feel): eager (面白がる) / ok / reluctant (渋々) / refuse (服は着るが靴は脱ぐ) / angry (しつこくて怒る).
  嫌がる強さは性格から. 向きを家で決め打ちしない:
  - own (相手の家 = 自分の床): 不潔耐性 clean.fussy とマナー重視 manners がそのまま出る. どちらも緩い人は平気.
  - ours (同居の家・あなたの家): 汚れの気持ち悪さは弱め (自分だけの床ではない), manners が高いと気兼ねする.
    遊び好き (play) で manners の低い人は, 家の中で靴という普段しないことを面白がる (ノリノリにもなる).
    あなたの家に来ているお客は着替えを持っていない (engine._dress_view) ので, いま頼めるのは同居の家だけ.
  下ろしたて (外でまだ履いていない)・ルームシューズ・コスプレの一式の靴は応じやすい.
- 印: st.dress.shoes_in = 靴の鍵 (一式の自分の靴は "set"). 印があれば家の中でも靴を描く (wardrobe.drawn の shoes・
  engine._feet_part は何も足さない).
- 後始末 (step): 寝る・お風呂・外に出る (外出の場面)・着替え (st.dress の差し替え) で印は消える. 履いている間,
  あなたの家 (同居の家も) は少しずつ散らかる. 相手の家では, 嫌がる人ほど機嫌が下がる.
- 何度も頼むと, 嫌がる人には響く (7 日の頼んだ回数). 回数で慣れる道は作らない.
- 遡及: しない (新しい頼み). 下ろしたての見分けは NEW_FROM より前に手に入れた靴を「外で履いた」とみなす.
"""
import random

from . import clean as clean_mod

NEW_FROM = 1796137200.0         # 2026-12-02. これより前に手に入れた靴は, 外で履いたものとみなす (遡及の代わり)
ROOM = ("p_room_shoes",)        # 室内履き
ASK_WIN = 7 * 86400
FEELS = ("eager", "ok", "reluctant", "refuse", "angry")
OK_FEELS = ("eager", "ok", "reluctant")
MESS_PER_H = 0.6                # あなたの家の散らかり (1 時間あたり)
MOOD_PER_H = 2.0                # 相手の家で, 嫌がる強さ 25 あたりの機嫌の下がり (1 時間あたり)


def place(app, cid, t=None):
    """own (相手の家 = 自分の床) / ours (同居の家・あなたの家)."""
    return "own" if app.bonds.mode(cid, t) == "visit" else "ours"


def dislike(app, char, where):
    """家の中で靴を履くのを嫌がる強さ (点. 負なら平気)."""
    m = float(app.traits(char).get("manners", 0) or 0)
    f = clean_mod.fussy(app, char) - 0.5            # −0.5〜0.5
    return (30 * f + 2.5 * m) if where == "own" else (16 * f + 2.2 * m)


def fun(app, char, where):
    """面白がる強さ (点. 0 以上): 遊び好きで, マナーにこだわらない人ほど. 自分だけの床でないほうが大きい."""
    tr = app.traits(char)
    play = max(0.0, float(tr.get("play", 0) or 0))
    loose = max(0.0, min(1.0, (4 - float(tr.get("manners", 0) or 0)) / 8.0))
    return (12.0 if where == "ours" else 5.0) * play * loose


def is_new(o):
    """下ろしたて: あなたか本人が手に入れて, まだ外で履いていない靴 (NEW_FROM より前のものは履いたとみなす)."""
    return bool(o and o.get("owned_from") in ("player", "self") and float(o.get("owned_t") or 0) >= NEW_FROM
                and not o.get("owned_out"))


def kind_bonus(o, own_set=False):
    """靴の種類による応じやすさ (点)."""
    if not o:
        return 0.0
    if o.get("id") in ROOM:
        return 30.0
    b = 10.0 if is_new(o) else 0.0
    if own_set and o.get("group") == "costume":
        b += 8.0                                     # コスプレの一式の靴 (役の一部)
    return b


def feel(app, char, st, o, now, own_set=False, record=True):
    """頼まれたときの気持ち (FEELS のどれか) と場所 (own / ours)."""
    where = place(app, char["id"], now)
    p = st["params"]
    asks = [a for a in st.get("shoe_asks") or [] if now - a["t"] < ASK_WIN]
    refused = sum(1 for a in asks if not a["ok"] and now - a["t"] < 2 * 3600)
    dis = dislike(app, char, where)
    rel = 0.25 * (p.get("affection", 40) - 40) + 0.2 * (p.get("trust", 40) - 40) + 0.2 * (p.get("mood", 50) - 50)
    fn = fun(app, char, where)
    score = rel + fn + kind_bonus(o, own_set) - dis - 12 * refused - (3 * len(asks) if dis > 0 else 0) + random.uniform(-12, 12)
    if random.random() < 0.04:                       # 今日はそういう気分じゃないこともある
        score = min(score, -1.0)
    if score >= 10 and random.random() < min(0.8, fn / 15.0):     # 面白がるかは, その時の気分も
        f = "eager"
    elif score >= 0:
        f = "ok"
    elif score >= -14:
        f = "reluctant"
    else:
        f = "angry" if refused >= 2 else "refuse"
    if record:
        st["shoe_asks"] = (asks + [{"t": now, "ok": f in OK_FEELS}])[-10:]
    return f, where


def target(wardrobe, char, coord, set_key):
    """頼んだ靴: (印にする鍵, 靴の服, 一式の自分の靴か). 靴が無ければ None."""
    if coord and coord.get("shoes"):
        o = wardrobe.item(char, coord["shoes"])
        return (o["key"], o, False) if o else None
    s = wardrobe.item(char, set_key) if set_key else None
    if s and s.get("slot") == "set" and s.get("shoes"):
        return ("set", s, True)
    return None


def mark_out(app, char, st, scene):
    """外にいる: いま着ている靴を「外で履いた」にする (下ろしたてでなくなる). 一度だけ書く."""
    w = app.wardrobe.worn(char, st, outing=True)
    keys = []
    if w and w.get("coord"):
        keys = [k for s, k in w["coord"].items() if s in ("shoes", "set") and k]
    elif (st.get("dress") or {}).get("id"):
        keys = [st["dress"]["id"]]
    for k in keys:
        o = app.wardrobe.item(char, k)
        if o and is_new(o) and (o["slot"] == "shoes" or o.get("shoes")):
            app.wardrobe.mark_out(char, o["key"])


def step(app, char, st, t, h, scene):
    """時間が進む: 印を消すきっかけ・履いている間の後始末. 外では下ろしたての靴を履いたことにする."""
    if scene.get("outing"):
        mark_out(app, char, st, scene)
    d = st.get("dress") or {}
    if not d.get("shoes_in"):
        return
    if scene.get("asleep") or scene.get("outing") or scene.get("away") or scene.get("activity") in ("bath", "sick"):
        d.pop("shoes_in", None)
        return
    cid = char["id"]
    mode = app.bonds.mode(cid, t)
    if mode not in ("guest", "home", "visit"):         # あなたがいなくなった: 頼みはそこまで (脱ぐ)
        d.pop("shoes_in", None)
        return
    if mode in ("guest", "home"):                      # あなたの家 (同居の家も): 床が汚れる
        app.home.add(mess=MESS_PER_H * h)
    elif mode == "visit":                              # 相手の家: 嫌がる人ほど気になる
        dis = dislike(app, char, "own")
        if dis > 0:
            p = st["params"]
            p["mood"] = max(0.0, float(p.get("mood", 50)) - MOOD_PER_H * h * dis / 25.0)
