"""向こうから来たメッセージ (離れている相手からの働きかけ) への返事を, 選択肢から選ぶ.
(1.6.0 から, 画面では送る欄の「返す」の種類で返す (core/react.py). ここは画面を閉じていた間の自動の返事・返したあとのセリフ・以前の 4 択)

- 選択肢は, メッセージの内容に合ったものを 3〜4 つ (明るく乗る / 話を広げる / 心配する / からかう / 素っ気なく).
- どれが良く・悪く効くかは, 性格の好み (TASTE)・メッセージとの合い方 (FIT)・その時の機嫌・仲 (好感度)・揺らぎで決まる
  (good / neutral / bad). 返事をすれば必ず良くなる, ではない (公理). からかいは仲が深いほど通じ, 素っ気ない返事は寂しいときほど刺さる.
- 相手は選んだ返事に返す (性格プリセットの msgr.<種類>.<結果> があればそちら). ときどき, もう一言 (msgr.more.<結果>).
- 返事をしないまま時間が過ぎたとき (presence._expire): 性格 (traits.absence)・既読のまま放っておいたか・急ぎの内容か (approach の urgency)
  ・寂しさで重さが変わる. 気にしない性格もいる.
"""
import random

from . import traitvar

# 「話そう」(msg_chat) の理由 (1.6.0): 相手のいまの状態から決めて, 誘いの文に出す (どの返事が合うかの手がかり).
# 以前は理由が書かれておらず, どれが効くかは画面に出ない性格の好みと揺らぎで決まって, 当てもののようになっていた.
WHY_AIDS = ("msg_chat",)
WHY_LABEL = {"bored": "退屈", "tired": "疲れている", "happy": "いいことがあった", "lonely": "寂しい",
             "unsure": "あなたの気持ちが気になる (探り)", "changed": "あなたの返し方がいつもと違った (何かあった？)",
             "grumble": "苦手な人と会ったあとの愚痴 ({who} に 上司の佐藤さん など)",
             "pester": "しつこく言い寄られている相談 (core/circle.py 段 3)", "ex": "元恋人から連絡が来た相談 (core/circle.py 段 3)",
             "fight": "ほかのキャラと喧嘩したあとの愚痴 ({who} にそのキャラの名前. core/pairs.py)",
             "trace": "あなたの家でほかの人が来た跡を見て, 黙っていたことを聞く ({who} に見つけた物「洗面所に歯ブラシがもう一本あって」など. core/visitmark.py)"}
WHY_TEXT = {      # 誘いの文 (性格プリセットの ap.msg_chat.call_<理由> があればそちら)
    "bored": "📱『{call}、暇すぎて……。いま何してます？』",
    "tired": "📱『今日ちょっと疲れちゃって。……少しだけ話せます？』",
    "happy": "📱『{call}、ちょっと聞いてほしいことがあって！』",
    "lonely": "📱『なんとなく、{call}と話したくなって』",
    # 探り (core/regard.py): 好きなのに, 思われていない気がするとき. pick_why では選ばれない (presence.fire が決める)
    "unsure": "📱『{call}、最近忙しいですか？』",
    # あなたの癖 (core/regard.py): ふだんはよく返す時間帯に返ってこなかった・ふだんよりずっと遅かったあと. これも presence.fire が決める
    "changed": "📱『{call}、何かありました？ いつもと少し違う気がして』",
    # 愚痴 (core/circle.py): 苦手な人・こじれた人と会ったあと. pick_why では選ばれない (presence.fire が決める). {who} にその人
    "grumble": "📱『{call}、ちょっと聞いてもらえます？ さっきまで{who}と一緒だったんですけど、なんだか疲れてしまって』",
    # 相談 (core/circle.py 段 3): 言い寄る人・元恋人から連絡が来たあと. これも presence.fire が決める. 名前は言わない
    "pester": "📱『{call}、ちょっと聞いてもらえます？ 何度も誘ってくる人がいて、今日もまた連絡が来て……断ってるんですけど、困ってしまって』",
    "ex": "📱『{call}、少しいいですか。前に付き合ってた人から、急に連絡が来て……なんだか落ち着かなくて』",
    # 喧嘩の愚痴 (core/pairs.py): ほかのキャラと会って喧嘩したあと. これも presence.fire が決める. {who} にそのキャラの名前
    "fight": "📱『{call}、ちょっと聞いてもらえます？ {who}と言い合いになっちゃって……まだもやもやしてて』",
    # 来客の跡 (core/visitmark.py): あなたの家で見た跡を, その場では言わずにいた. これも presence.fire が決める. {who} に見つけた物
    "trace": "📱『{call}、聞いてもいいですか。この前、{who}……誰か来てたんですか？』",
}
CONFIDE = ("grumble", "pester", "ex", "fight", "trace")      # 愚痴・相談: 電話にしない・近況を添えない・聞けばストレスが下がる (GRUMBLE_EASE)
WHY_OPTIONS = {
    "bored": [("cheerful", "「いいよ、話そう」と返す"), ("expand", "「何して暇つぶしてたの？」と聞き返す"),
              ("tease", "「暇人だなぁ」とからかう"), ("curt", "「ちょっと忙しい」とだけ返す")],
    "tired": [("worry", "「お疲れさま。何かあった？」と返す"), ("cheerful", "「いいよ、気晴らしになるなら」と返す"),
              ("tease", "「もうバテたの？」とからかう"), ("curt", "「いまはちょっと無理」とだけ返す")],
    "happy": [("expand", "「なになに？ 聞かせて」と返す"), ("cheerful", "「お、ご機嫌だね」と返す"),
              ("tease", "「どうせ大したことないんでしょ」とからかう"), ("curt", "「あとでね」とだけ返す")],
    "lonely": [("cheerful", "「うん、話そう」と返す"), ("worry", "「どうしたの？ 何かあった？」と返す"),
               ("expand", "「今日はどんな一日だった？」と聞き返す"), ("curt", "「眠いからまた今度」とだけ返す")],
    "unsure": [("expand", "「ちょっとバタバタしてた。そっちはどう？」と返す"), ("cheerful", "「元気だよ。また話そう」と返す"),
               ("worry", "「どうしたの？ 何かあった？」と返す"), ("curt", "「まあね」とだけ返す")],
    "changed": [("expand", "「ちょっと立て込んでて。心配かけてごめん」と返す"), ("cheerful", "「大丈夫、元気だよ」と返す"),
                ("tease", "「心配性だなぁ」とからかう"), ("curt", "「別に」とだけ返す")],
    "grumble": [("worry", "「お疲れさま。何があったの？」と聞く"), ("expand", "「うん、聞くよ」と返す"),
                ("cheerful", "「まあまあ、気にしない気にしない」と流す"), ("curt", "「そっか」とだけ返す")],
    "pester": [("worry", "「大丈夫？ 困ってるなら話して」と返す"), ("expand", "「どんなふうに誘われてるの？」と聞く"),
               ("cheerful", "「モテるんだね」と流す"), ("curt", "「そっか」とだけ返す")],
    "ex": [("expand", "「何て言ってきたの？」と聞く"), ("worry", "「大丈夫？ 無理しないでね」と返す"),
           ("cheerful", "「昔のことだし、気にしなくていいんじゃない」と流す"), ("curt", "「ふーん」とだけ返す")],
    "fight": [("worry", "「大丈夫？ 何があったの？」と聞く"), ("expand", "「うん、聞くよ」と返す"),
              ("cheerful", "「まあ、そのうち仲直りできるって」と流す"), ("curt", "「そっか」とだけ返す")],
    "trace": [("expand", "誰が来ていたか、正直に話す"), ("worry", "「気にさせたならごめん」と返す"),
              ("cheerful", "「ちょっと人が来てただけだよ」と軽く返す"), ("curt", "「別に」とだけ返す")],
}
WHY_FIT = {"bored": {"cheerful": 6, "expand": 6, "tease": 4, "curt": -12},
           "tired": {"worry": 10, "cheerful": 2, "tease": -20, "curt": -6},
           "happy": {"expand": 10, "cheerful": 6, "tease": -20, "curt": -10},
           "lonely": {"cheerful": 8, "worry": 6, "expand": 6, "curt": -16, "tease": -6},
           "unsure": {"expand": 10, "cheerful": 6, "worry": 2, "curt": -16, "tease": -10},
           "changed": {"expand": 10, "cheerful": 6, "tease": -8, "curt": -16},
           "grumble": {"worry": 10, "expand": 8, "cheerful": -4, "curt": -16, "tease": -16},
           "pester": {"worry": 10, "expand": 6, "cheerful": -10, "curt": -16, "tease": -18},
           "ex": {"expand": 8, "worry": 8, "cheerful": -4, "curt": -16, "tease": -18},
           "fight": {"worry": 10, "expand": 8, "cheerful": -4, "curt": -16, "tease": -18},
           "trace": {"expand": 10, "worry": 6, "cheerful": -2, "curt": -18, "tease": -18}}
GRUMBLE_EASE = {"good": 8, "neutral": 3}     # 愚痴を聞いてもらえた: 相手のストレスが下がる (流されたら下がらない)
# よくなかったときの返し: 理由をにじませる (次から読めるように. 性格プリセットの msgr.why.<理由>.bad があればそちら)
WHY_BAD = {"bored": "📱『……そんなに忙しいなら、いいです』",
           "tired": "📱『……今日はちょっと、そういう気分じゃなくて。疲れてて』",
           "happy": "📱『……せっかく話したかったのに』",
           "lonely": "📱『……そっか。ごめんなさい、急に』",
           "unsure": "📱『……そうですか。なら、いいんです』",
           "changed": "📱『……そうですか。何もないなら、いいんですけど』",
           "grumble": "📱『……そうですよね。愚痴なんて聞きたくないですよね。もういいです』",
           "pester": "📱『……そうですよね。こんな話されても困りますよね。もういいです』",
           "ex": "📱『……話すことじゃなかったですね。忘れてください』",
           "fight": "📱『……そうですよね。人の喧嘩の話なんて、聞いてもしょうがないですよね』",
           "trace": "📱『……そうですか。言いたくないなら、いいです』"}


def pick_why(char, st):
    """いまの状態から「話そう」の理由を決める (いちばん当てはまるものを, 少し揺らして)."""
    p = st["params"]
    sc = {"bored": (p.get("boredom", 30) - 40) / 30.0,
          "tired": max((45 - p.get("energy", 60)) / 25.0, (p.get("stress", 20) - 55) / 25.0),
          "happy": (p.get("mood", 50) - 62) / 18.0,
          "lonely": (p.get("loneliness", 30) - 45) / 25.0}
    return max(sc, key=lambda k: sc[k] + random.uniform(0, 0.35))


KINDS = {"cheerful": "明るく乗る", "expand": "話を広げる", "worry": "心配する", "tease": "からかう", "curt": "素っ気なく"}
# メッセージごとの選択肢と, あなたの返事 (トークに残る要約)
OPTIONS = {
    "msg_chat": [("cheerful", "「話そう話そう！」と返す"), ("expand", "「いま何してたの？」と聞き返す"),
                 ("tease", "「暇なの？」とからかう"), ("curt", "「ちょっと忙しい」とだけ返す")],
    "msg_miss": [("cheerful", "「会いたいね」と返す"), ("worry", "「何かあった？ 大丈夫？」と返す"),
                 ("tease", "「寂しがり屋だなぁ」とからかう"), ("curt", "「そっか」とだけ返す")],
    "msg_today": [("expand", "「それで？ もっと聞かせて」と返す"), ("cheerful", "「よかったね！」と返す"),
                  ("tease", "「長いよ（笑）」とからかう"), ("curt", "「へえ」とだけ返す")],
    "msg_where": [("expand", "どこで誰といるか、正直に答える"), ("worry", "「心配しなくても、すぐ帰るよ」と返す"),
                  ("cheerful", "「ちょっと出てるだけ」と軽く返す"), ("curt", "「なんで？」とだけ返す")],
    "msg_cold": [("worry", "「そっちこそ暖かくしてね」と返す"), ("cheerful", "「ありがとう、気をつける」と返す"),
                 ("tease", "「心配性だなぁ」とからかう"), ("curt", "「うん」とだけ返す")],
    "msg_hot": [("worry", "「そっちこそ無理しないでね」と返す"), ("cheerful", "「ありがとう、気をつける」と返す"),
                ("tease", "「心配性だなぁ」とからかう"), ("curt", "「うん」とだけ返す")],
}
OPTIONS["intim_msg"] = [("cheerful", "「会いたい」と返す"), ("worry", "「どうしたの？」と返す"),
                        ("tease", "「何かあった？」とからかう"), ("curt", "「今日は無理かな」と返す")]     # 今夜、会えない？ (A90)
DEFAULT_OPTIONS = [("cheerful", "明るく返す"), ("expand", "話を広げる"), ("tease", "からかう"), ("curt", "素っ気なく返す")]
KIND_BASE = {"cheerful": 8, "expand": 8, "worry": 4, "tease": 0, "curt": -12}
FIT = {"msg_chat": {"cheerful": 4, "expand": 6, "tease": 2, "curt": -4},
       "msg_miss": {"worry": 8, "cheerful": 6, "tease": -6, "curt": -10, "expand": -2},
       "msg_today": {"expand": 10, "cheerful": 5, "curt": -8, "worry": -4},
       "msg_where": {"expand": 10, "worry": 6, "cheerful": -4, "curt": -14},
       "msg_cold": {"worry": 8, "cheerful": 6, "tease": -2, "curt": -8, "expand": -2},     # 気づかい (S59): 気づかい返すのがいちばん
       "msg_hot": {"worry": 8, "cheerful": 6, "tease": -2, "curt": -8, "expand": -2},
       "intim_msg": {"cheerful": 10, "worry": 2, "tease": -4, "curt": -10, "expand": -2}}
# 性格ごとの好み (控えめに. 決め打ちにしない)
TASTE = {
    "teinei": {"cheerful": 4, "worry": 4, "tease": -4}, "osananajimi": {"tease": 8, "curt": 2},
    "aneki": {"expand": 4, "worry": -2}, "kedakai": {"curt": -10, "tease": -6, "cheerful": 2},
    "sadist": {"tease": 6, "curt": -6, "worry": -4}, "itazura": {"tease": 10}, "mukuchi": {"curt": 10, "cheerful": -2},
    "jimuteki": {"curt": 8, "expand": 4}, "rikejo": {"expand": 10}, "otokomae": {"curt": 4, "worry": -4},
    "fushigi": {"expand": 6, "tease": -2}, "hitonatsukko": {"cheerful": 8, "curt": -14}, "hikutsu": {"worry": 8, "tease": -10, "curt": -12},
    "byoujaku": {"worry": 10, "tease": -6}, "tenshin": {"cheerful": 6, "expand": 6}, "tsundere": {"tease": 6, "worry": 2, "cheerful": -2},
    "uchiki": {"worry": 6, "tease": -10, "cheerful": 2}, "amaenbo": {"cheerful": 6, "worry": 8, "curt": -16},
    "genki": {"cheerful": 10, "curt": -8}, "ottori": {"worry": 4, "expand": 4}, "boyish": {"tease": 6, "curt": 2},
    "cool": {"curt": 8, "cheerful": -4}, "ojousama": {"cheerful": 4, "tease": -8, "curt": -8},
    "shikkari": {"tease": 4, "worry": 2, "expand": 4}, "yareyare": {"cheerful": 4, "expand": 6, "curt": 2},
    "rakuten": {"cheerful": 10, "tease": 4, "worry": -4}, "seijitsu": {"worry": 6, "expand": 4, "tease": -4, "curt": -6},
    "mujaki": {"cheerful": 6, "tease": 4, "curt": -8},
}
TASTE_KINDS = ("cheerful", "worry", "tease", "curt", "expand")


def taste_of(char):
    """返事の型の好み {型: 点}: 性格の表 TASTE は寄せだけ, 個人のくじが主 (F35. traitvar.table)."""
    t = TASTE.get(char.get("persona_id") or "", {})
    return {k: traitvar.table(char, "taste." + k, float(t.get(k, 0))) for k in TASTE_KINDS}


OUTCOMES = ("good", "neutral", "bad")
MORE_RATE = {"good": 0.55, "neutral": 0.3, "bad": 0.45}       # もう一言返ってくる割合
# 共通のセリフ (性格プリセットに無ければ). 鍵は msgr.<種類>.<結果> と msgr.more.<結果>
LINES = {
    "msgr.cheerful.good": "📱『ふふ、そう言ってもらえるとうれしいです！』",
    "msgr.cheerful.neutral": "📱『あ、はい。……そうですね』",
    "msgr.cheerful.bad": "📱『……なんか、軽いですね』",
    "msgr.expand.good": "📱『聞いてくれるんですか？ えっとですね……』",
    "msgr.expand.neutral": "📱『うーん、大したことじゃないんですけど』",
    "msgr.expand.bad": "📱『……別に、そこまで聞かなくても』",
    "msgr.worry.good": "📱『……ありがとうございます。そう言ってもらえるだけで、ほっとします』",
    "msgr.worry.neutral": "📱『大丈夫ですよ。心配しすぎです』",
    "msgr.worry.bad": "📱『……そういうのじゃないです。大げさです』",
    "msgr.tease.good": "📱『もう、からかわないでくださいよ〜。……ふふ』",
    "msgr.tease.neutral": "📱『……はいはい』",
    "msgr.tease.bad": "📱『……そういう言い方、ちょっと傷つきます』",
    "msgr.curt.good": "📱『ふふ、忙しいんですね。またあとで』",
    "msgr.curt.neutral": "📱『……そうですか』",
    "msgr.curt.bad": "📱『……なんか、冷たくないですか』",
    "msgr.more.good": "📱『ふふ、なんだか今日はいい日になりそうです』",
    "msgr.more.neutral": "📱『（スタンプが届いた）』",
    "msgr.more.bad": "📱『……もういいです』",
    # 「今どこ？誰と？」への返事の受け止め (選んだ返事の種類によらず, この場面はこちら)
    "msgr.msg_where.good": "📱『……そうなんですね。ならいいです。早く帰ってきてくださいね』",
    "msgr.msg_where.neutral": "📱『……ふうん。わかりました』",
    "msgr.msg_where.bad": "📱『……なんで隠すんですか。もういいです』",
}
AP_REPLY = {"msg_where"}       # 選んだ返事の種類によらず, msgr.<働きかけ>.<受け止め> で返す働きかけ
SCENE_LABEL = {"msgr.%s.%s" % (k, o): "メッセージへの返事「%s」に %s" % (KINDS[k], {"good": "よく効いた", "neutral": "ふつう",
                                                                                     "bad": "よくなかった"}[o])
               for k in KINDS for o in OUTCOMES}
SCENE_LABEL.update({"msgr.more.good": "返事のあとのもう一言 (よく効いた)", "msgr.more.neutral": "返事のあとのもう一言 (ふつう)",
                    "msgr.more.bad": "返事のあとのもう一言 (よくなかった)",
                    "msgr.msg_where.good": "「今どこ？誰と？」への返事 (納得した)", "msgr.msg_where.neutral": "「今どこ？誰と？」への返事 (ふつう)",
                    "msgr.msg_where.bad": "「今どこ？誰と？」への返事 (疑った・不満)"})
EFFECT = {"neutral": {"loneliness": -3}, "bad": {"mood": -4, "affection": -1, "trust": -1}}
BAD_TELL = {"cheerful": "{call}の返事が軽かった", "expand": "{call}にしつこく聞かれた", "worry": "{call}に大げさに心配された",
            "tease": "{call}にからかわれた", "curt": "{call}の返事が素っ気なかった"}


def _opts(aid, why=None):
    return WHY_OPTIONS[why] if why in WHY_OPTIONS and aid in WHY_AIDS else OPTIONS.get(aid, DEFAULT_OPTIONS)


def options(aid, why=None):
    return [{"id": k, "label": label} for k, label in _opts(aid, why)]


def label(aid, kind, why=None):
    return dict(_opts(aid, why)).get(kind, KINDS.get(kind, kind))


def said(aid, kind, why=None):
    """トークに残す, あなたの返事の要約 (過去形)."""
    t = label(aid, kind, why)
    for a, b in (("返す", "返した"), ("からかう", "からかった"), ("聞き返す", "聞き返した")):
        if t.endswith(a):
            return t[:-len(a)] + b
    return t


def judge(char, st, aid, kind, skill_mult=1.0, rng=random, noise=15, why=None):
    """返事がどう受け取られるか: good / neutral / bad (揺らぎあり).
    why (「話そう」の理由) があるときは, 合い方を主に理由で決める (誘いの文に出ているので読める). 性格の好みは半分に弱め, 揺らぎも小さく."""
    p = st["params"]
    taste = taste_of(char)
    fit = FIT.get(aid, {}).get(kind, 0)
    if why in WHY_FIT and aid in WHY_AIDS:
        fit = WHY_FIT[why].get(kind, 0)
        taste = {k: v * 0.5 for k, v in taste.items()}
        noise = min(noise, 8)
    score = KIND_BASE[kind] + fit + taste.get(kind, 0) \
        + 0.25 * (p.get("mood", 50) - 50) + 0.3 * (p.get("affection", 45) - 45) + 8 * (skill_mult - 1.0) \
        + rng.uniform(-noise, noise)
    if kind == "tease":                    # からかいは仲が深いほど通じる
        score += 0.4 * (p.get("affection", 45) - 60)
    if kind == "curt":                     # 素っ気ない返事は, 寂しいときほど刺さる
        score -= 0.2 * max(0.0, p.get("loneliness", 30) - 40)
    res = "good" if score >= 10 else "neutral" if score >= -8 else "bad"
    if res == "good" and rng.random() < 0.1:   # 合う返事でも, 今日はそれほど響かないこともある (確定させない)
        res = "neutral"
    return res
