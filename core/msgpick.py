"""メッセージで「何について」を選ぶ: 謝る理由・お礼の理由・相談の中身・スタンプの種類 (A1/A2).

- 謝る・お礼の理由: 選ぶのは記憶の問い (core/memquiz.py. A20). ここは, 機嫌の理由 (life.add_reason) の action を
  項目に当てる表 (reason_item. 問いの文の型と, 細部をずらすときの近いもの NEAR) と, してくれたことの文言 (FAVORS).
- 相談の中身 (CONSULT): 一人でやること (仕事・勉強・家事 など) と, ほかの人との仲・将来・趣味. 合うかは性格しだい (chat.consult_reply).
- スタンプ (STAMPS): よくある種類. 返事は manners.reply の stamp.
"""

# 謝る理由: (id, 画面の文言). 状況のことを先に, そのあとメッセージの種類・コマンド (決まった順)
SITUATIONS = [
    ("no_reply", "返事をしなかった"),
    ("too_often", "連絡しすぎた"),
    ("late_night", "夜中に連絡した"),
    ("stamp_spam", "スタンプばかり送った"),
    ("selfie_pester", "自撮りをしつこく頼んだ"),
    ("reply_manner", "返事のしかたがよくなかった"),
    ("greet_miss", "あいさつをしなかった"),
    ("appoint", "約束に遅れた・行けなかった"),
    ("drop_in", "約束なしに家に行った"),
    ("drift", "しばらく会っていない"),
    ("street", "外で会ったのに、急いでいると流した"),
    ("anniv_forgot", "誕生日・記念日を忘れていた"),
    ("home", "家が散らかっていた"),
    ("chores", "家事をためていた"),
    ("chores_scold", "家事のことで責めた"),
    ("borrow", "お金のこと（貸し借り）"),
    ("pay", "支払いのこと"),
    ("help", "手伝いのお礼のこと"),
    ("fight", "言い争いをした"),
    ("jealous", "ほかの人と仲よくしていた"),
    ("call_silent", "電話の途中で黙った"),
    ("call_cut", "電話をすぐ切った"),
    ("call_missed", "かかってきた電話に出なかった"),
    ("face_silent", "話の途中で上の空だった"),
    ("face_cut", "話の途中でほかのことを始めた"),
]
# 理由の action → 項目 (メッセージの種類・コマンドの id は, そのまま msg: / cmd: の項目に)
ACTION_ITEM = {
    "_too_often": "too_often", "_chat_late_night": "late_night", "_chat_stamp_spam": "stamp_spam",
    "_chat_selfie_pester": "selfie_pester", "_chat_flirt_cold": "msg:flirt", "_chat_tease_hurt": "msg:tease",
    "_nudge": "msg:nudge", "_what_doing": "msg:what_doing", "_greet_miss": "greet_miss", "_offline": "no_reply",
    "_appoint": "appoint", "_drop_in": "drop_in", "_drift": "drift", "_street": "street", "_anniv_forgot": "anniv_forgot",
    "_home": "home", "_chores": "chores", "_chores_mine": "chores", "_chores_scold": "chores_scold",
    "_borrow": "borrow", "_money_concern": "borrow", "_pay": "pay", "_help": "help", "_fight": "fight", "_jealous": "jealous",
    "_react": "reply_manner", "_call_silent": "call_silent", "_call_cut": "call_cut", "_ring_missed": "call_missed",
    "_face_silent": "face_silent", "_face_cut": "face_cut",
}
# 「近い」(それもだけど……) とみなすまとまり. 画面には出さない
NEAR = [
    {"no_reply", "greet_miss", "reply_manner", "msg:nudge", "call_silent", "call_cut", "call_missed", "face_silent", "face_cut"},
    {"too_often", "late_night", "stamp_spam", "selfie_pester", "msg:what_doing", "msg:nudge", "msg:stamp"},
    {"msg:tease", "msg:flirt", "reply_manner"},
    {"appoint", "drop_in", "drift", "street"},
    {"home", "chores", "chores_scold"},
    {"borrow", "pay", "help"},
    {"fight", "jealous", "anniv_forgot"},
]
# 謝る理由に並べるメッセージの種類 (あいさつ・お礼など, 謝ることになりにくいものも混ぜる. 選ぶ手間のうち)
MSG_KINDS = ("greet_morning", "greet_night", "smalltalk", "ask_how", "consult", "tease", "flirt", "invite", "photo", "ask_selfie",
             "stamp", "may_call", "what_doing", "who_with", "nudge", "topic", "otsukare", "you_ok")

# お礼の理由: manners.favor の what と「許してくれた」
FAVORS = [
    ("forgave", "許してくれた"),
    ("selfie", "自撮りを送ってくれた"),
    ("call", "電話に出てくれた"),
    ("consult", "相談にのってくれた"),
    ("told", "話してくれた"),
    ("invite", "会おうと言ってくれた"),
    ("appoint", "約束してくれた"),
    ("change", "約束を変えてくれた"),
    ("met", "会ってくれた"),
    ("treat", "おごってくれた"),
    ("lent", "お金を貸してくれた"),
    ("help", "手伝ってくれた"),
    ("tidy", "片付けてくれた"),
    ("care", "看病してくれた"),
    ("cook", "ご飯を作ってくれた"),
    ("celebrate", "お祝いしてくれた"),
    ("present", "プレゼントをくれた"),
    ("drink", "飲み物を淹れてくれた"),
    ("snack", "差し入れをくれた"),
    ("worry", "気づかってくれた"),
    ("bed", "寝床を用意してくれた"),
    ("host", "家に上げてくれた"),
    ("stay", "泊めてくれた"),
]
# お礼・謝罪の返事を分ける, 何へのことかの大まかなまとまり (A119). 受け入れたとき (お礼が届いた・許した) の返事だけを分ける.
# してくれたこと → 気づかい (care) / 手間 (effort) / お金 (money) / 時間・付き合い (time). 許してくれた (forgave) は今の返事のまま
FAVOR_GRP = {"consult": "care", "told": "care", "care": "care", "worry": "care", "change": "care",
             "cook": "effort", "help": "effort", "tidy": "effort", "celebrate": "effort", "drink": "effort", "snack": "effort",
             "bed": "effort", "host": "effort", "stay": "effort",
             "treat": "money", "lent": "money", "present": "money",
             "selfie": "time", "call": "time", "invite": "time", "appoint": "time", "met": "time"}
THANKS_GRP_LABEL = {"care": "気づかい", "effort": "手間", "money": "お金", "time": "時間・付き合い"}
# 謝る理由 (項目) → 急に訪ねた (visit) / ほかの迷惑 (trouble) / 約束・日 (promise) / 連絡 (contact) / 言い方・態度 (hurt) / お金 (money)
FAULT_GRP = {"drop_in": "visit", "home": "trouble", "chores": "trouble", "late_night": "trouble", "selfie_pester": "trouble",
             "appoint": "promise", "drift": "promise", "anniv_forgot": "promise", "street": "promise",
             "no_reply": "contact", "too_often": "contact", "stamp_spam": "contact", "greet_miss": "contact",
             "call_silent": "contact", "call_cut": "contact", "call_missed": "contact",
             "reply_manner": "hurt", "fight": "hurt", "jealous": "hurt", "chores_scold": "hurt", "face_silent": "hurt", "face_cut": "hurt",
             "borrow": "money", "pay": "money", "help": "money"}
APOLOGY_GRP_LABEL = {"visit": "急に訪ねた", "trouble": "迷惑", "promise": "約束・日", "contact": "連絡", "hurt": "言い方・態度", "money": "お金"}


def fault_grp(item):
    """謝る理由の項目 → まとまり. メッセージの種類 (msg:) は, からかい・口説きなら言い方, ほかは連絡. コマンド (cmd:) は言い方・態度."""
    if not item:
        return None
    if item in FAULT_GRP:
        return FAULT_GRP[item]
    if item.startswith("msg:"):
        return "hurt" if item[4:] in ("tease", "flirt") else "contact"
    if item.startswith("cmd:"):
        return "hurt"
    return None

# 相談の中身: (id, 文言, 話の言い方 {topic})
CONSULT = [
    ("work", "仕事のこと", "仕事"),
    ("study", "勉強・資格のこと", "勉強"),
    ("house", "家事・暮らしのこと", "暮らし"),
    ("money", "お金のこと", "お金"),
    ("health", "体調のこと", "体調"),
    ("people", "ほかの人との仲のこと", "人間関係"),
    ("future", "将来・進路のこと", "将来"),
    ("hobby", "趣味のこと", "趣味"),
]
CONSULT_WORD = {k: w for k, _, w in CONSULT}

# スタンプ: (id, 印, 文言)
STAMPS = [
    ("like", "👍", "いいね"),
    ("thanks", "🙏", "ありがとう"),
    ("wow", "😮", "びっくり"),
    ("think", "🤔", "考え中"),
    ("lol", "😂", "笑"),
    ("ok", "👌", "OK"),
    ("sorry", "🙇", "ごめん"),
    ("heart", "❤", "ハート"),
    ("cheer", "💪", "がんばれ"),
    ("sleep", "💤", "おやすみ"),
]
STAMP = {k: (i, w) for k, i, w in STAMPS}


def reason_item(r):
    """機嫌の理由 (あなたのせい) が, 謝る理由のどの項目にあたるか. 当てられなければ None (以前のセーブの, 印の無い理由)."""
    a = r.get("action") or ""
    if a in ACTION_ITEM:
        return ACTION_ITEM[a]
    if a.startswith("_ap_"):           # 相手からの働きかけ: 放っておいた / 返事のしかた
        return "no_reply" if any(w in (r.get("tell") or "") for w in ("返事がなかった", "放っておかれた", "構ってもらえなかった")) \
            else "reply_manner"
    if a.startswith("_chat_"):
        return "msg:" + a[6:]
    if a and not a.startswith("_"):    # コマンドが原因 (あなたの行動で機嫌が大きく動いた)
        return "cmd:" + a
    return None


def near(a, b, app=None):
    """2 つの項目が近いか (同じまとまり / 同じ分類のコマンド)."""
    if a == b:
        return True
    if any(a in g and b in g for g in NEAR):
        return True
    if app and a.startswith("cmd:") and b.startswith("cmd:"):
        try:
            return app.action(a[4:]).get("category") == app.action(b[4:]).get("category")
        except KeyError:
            return False
    return False


# 送るときに受け取る欄 (サーバーの /api/chat/send はこれだけを通す. 欄を足したらここにも. 以前は late・who/what を落としていた)
EXTRA_KEYS = ("reason", "consult", "stamp", "late", "free", "who", "what")


def check_extra(app, kind, extra, cid=None):
    """選んだ理由・中身を確かめて, トークに残す要約 (said) を付ける (メッセージ・電話で共通). 違えば ValueError.
    謝る・お礼の理由は, 記憶の問い (core/memquiz.py) の札: 選んだ出来事に置きかえる (問いは捨てる)."""
    from .chat import KINDS
    from . import memquiz
    extra = dict(extra or {})
    rs = extra.get("reason")
    if kind in ("apology", "thanks") and rs:
        if cid is None or not isinstance(rs, str):
            raise ValueError("謝る理由が違います" if kind == "apology" else "お礼の理由が違います")
        e = memquiz.resolve(app, cid, kind, rs)
        extra["reason"] = e
        extra["said"] = ("（謝った: %s）" if kind == "apology" else "（お礼を言った: %s）") % e["label"]
    elif kind == "consult" and extra.get("consult"):
        if extra["consult"] not in CONSULT_WORD:
            raise ValueError("相談の中身が違います")
        extra["said"] = "（%sを相談した）" % dict((k, w) for k, w, _ in CONSULT)[extra["consult"]]
    elif kind == "stamp" and extra.get("stamp"):
        if extra["stamp"] not in STAMP:
            raise ValueError("スタンプの種類が違います")
        ic, w = STAMP[extra["stamp"]]
        extra["said"] = "（%s %sのスタンプを送った）" % (ic, w)
    elif kind == "late":
        from .appoint import LATE_MINS
        try:
            m = int(extra.get("late") or 0)
        except (TypeError, ValueError):
            m = 0
        if m not in LATE_MINS:
            raise ValueError("どのくらい遅れるかを選んでください")
        extra["late"] = m
        extra["said"] = "（約束に%d分くらい遅れると伝えた）" % m
    elif kind == "tell_free":
        from .regard import Regard
        extra["free"] = fr = Regard.parse_free(extra.get("free"))       # 会って伝えるのと同じ確かめ (F44)
        extra["said"] = "（%s、と伝えた）" % Regard.free_label(fr)
    elif kind == "tell_plan":
        from .rivalview import LABEL
        other, what = app.rivalview.parse(cid, extra)
        extra = {"who": other, "what": what, "said": "（%sと会う（%s）と伝えた）" % (app.chars[other].get("name", other), LABEL[what])}
    elif kind == "confess_met":         # あとから打ち明ける (A116): 選び方はお伺いと同じ
        from .rivalview import LABEL
        other, what = app.rivalview.parse(cid, extra)
        extra = {"who": other, "what": what, "said": "（%sと会っていた（%s）と打ち明けた）" % (app.chars[other].get("name", other), LABEL[what])}
    extra.setdefault("said", KINDS[kind][2] if kind in KINDS else "")
    return extra
