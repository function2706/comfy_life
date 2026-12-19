"""相手のメッセージへの返し (1.6.0). 「よかったね」「大変だったね」「もっと聞かせて」など.

- 相手の最後のメッセージに, まだ返していないとき (24 時間のうち) だけ, 送る欄の先頭に「返す」のまとまりが出る.
  何に返すかは, 相手の最後のメッセージ (target). その中身の向き (tone) は, 返信の場面の鍵と文面 (問いかけで終わるか) から決める.
- 合う・外すは, 向き × 返し方 (FIT)・性格の好み (msgreply.TASTE を半分)・機嫌と仲・話の上手さ・揺らぎ. 返事を待つ話 (問いかけ・
  聞いて・寂しい など) に遅れて返すと, そのぶん響きにくい. 合えば, スタンプよりはっきり効き, 外すとはっきり悪い (謝れる心当たりに).
  「了解」「そっか」で話が終わるのは自然なので, 相手は返さないことも多い (返さなくても, 受け取り方は決まる).
- 相手からのメッセージ (働きかけ: 「話そう」「会いたい」「聞いて」「今どこ？」) にも, この返し方で返す (以前の 4 択の代わり).
  判定はここ, 効き目と相手の返しは働きかけのまま (core/presence.py reply_land. セリフは msgr.<区分>.<結果>).
- 返さないことの重さ (ignore_tick): 働きかけの待ち時間が過ぎたあとも既読のままなら, 相手の起きている時間に応じて少しずつ重くなる
  (上限あり). あなたが送った話への相手の返事が, 問いかけ・話を聞かせてくれたもの なら, 既読のまま放っておくと少し気にする.
  遅れてでも返せば, 重くなった分の一部は戻る.
"""
import random
import re
import time
from datetime import datetime

from . import msgreply
from . import nori
from . import regard as regard_mod
from . import stance as stance_mod

# (id, 文言, 印, トークに残す要約, 働きかけへの返事としての区分 msgreply.KINDS)
REACTS = [
    ("re_glad", "一緒に喜ぶ", "😊", "（「よかったね」と返した）", "cheerful"),
    ("re_hard", "いたわる", "🫂", "（「大変だったね」といたわった）", "worry"),
    ("re_more", "続きを促す", "👂", "（「もっと聞かせて」と返した）", "expand"),
    ("re_agree", "共感する", "🤝", "（「わかる」と返した）", "cheerful"),
    ("re_really", "驚く", "😮", "（「ほんとに？」と返した）", "expand"),
    ("re_lol", "笑う", "😆", "（「笑」と返した）", "cheerful"),
    ("re_sokka", "軽く受け流す", "💭", "（「そっか」と返した）", "curt"),
    ("re_ok", "承知する", "👌", "（「了解」と返した）", "curt"),
    ("re_answer", "質問に答える", "💬", "（聞かれたことに答えた）", "expand"),
    ("re_nevermind", "許す", "🙆", "（「気にしないで」と返した）", "cheerful"),      # 謝られたときだけ
    ("re_late", "遅いとからかう", "😤", "（「遅いよ」と返した）", "tease"),                      # 返事が遅れて謝られたときだけ
    # 肯定・否定: 相手の言い分 (好き・苦手・意見・相談への答え. core/stance.py) か, はい・いいえで答える問いかけ (「観た？」) があるときだけ
    ("re_yes", "肯定する", "👍", "（肯定した）", "cheerful"),
    ("re_no", "否定する", "🤔", "（否定した）", "curt"),
]
IDS = tuple(r[0] for r in REACTS)
CAT = {r[0]: r[4] for r in REACTS}
CAT.update({"tease": "tease", "you_ok": "worry"})          # もとからある種類も, 相手のメッセージへの返しとして読む
AP_KINDS = IDS + ("tease", "you_ok")                       # 働きかけへの返事にできる種類
OPEN_H = 24                                                # これより前のメッセージには「返す」を出さない
GROUP = ("react", "↩", "返す")

TONE_LABEL = {"happy": "うれしい話", "down": "疲れた・沈んだ話", "upset": "不満・傷ついた", "lonely": "寂しい", "bored": "退屈",
              "question": "問いかけ", "where": "今どこ？", "news": "話を聞かせてくれた", "advice": "相談への答え",
              "notice": "予定・用件の連絡", "greet": "あいさつ", "close": "切り上げ", "plain": "ふつうの話",
              "sorry": "謝られた", "sorry_late": "返事が遅れて謝られた"}
SORRY = ("sorry", "sorry_late")
YN = ("re_yes", "re_no")                                  # 言い分が無く, はい・いいえの問いかけ (yn) への答えとしての肯定・否定
YN_FIT = {"re_yes": 10, "re_no": 6}                       # 聞かれたことへのまっとうな答え (否定のほうが少しだけ話が続きにくい)
YN_KEY = {"re_yes": "yes_ans", "re_no": "no_ans"}          # 答えとしての肯定・否定への相手の返し (chat.react_yes_ans_* / no_ans_*)
YN_TELL = {"re_yes": "{call}の答えが、適当に聞こえた", "re_no": "{call}に、そっけなく否定だけされた"}
_WH = re.compile("(?:何|なに|どこ|誰|だれ|どう|どれ)(?!か|も|ぞ)|なんで|なんの|どっち|どちら|どんな|どの|いつ(?!か|も)|いくら|いくつ")      # 「何か」「誰か」「どうか」「いつも」は問いの語ではない
# 返信の場面の鍵 → 向き (無ければ plain. 問いかけで終わる文面は question)
_TONES = {
    "happy": ("invite_yes", "appoint_yes", "visit_now_yes", "come_now_yes", "appoint_change_glad", "flirt", "tease", "photo", "selfie_yes", "stamp_heart", "smalltalk",
              "after_call", "favor_plants_thanks", "thanks", "stamp_thanks", "call_morning"),
    "upset": ("tease_hurt", "appoint_late_sour", "appoint_change_sour", "appoint_change_sour_late", "appoint_change_sour_again", "appoint_cancel_sour",
              "appoint_cancel_sour_late", "appoint_cancel_sour_again", "appoint_cancel_hurt", "appoint_cancel_favor_sour",
              "appoint_change_others", "appoint_missed", "visit_now_missed", "come_now_missed", "favor_missed", "money_distrust", "want_space", "own_time", "too_often",
              "too_often_mild", "too_often_again", "late_night", "selfie_pester", "stamp_spam", "nudge_bad", "fight_cold", "apology_refuse",
              "apology_irritated", "stamp_sorry_bad", "stamp_only", "what_doing_much", "consult_jealous", "apology_not_yet", "bd_fed_up",
              "vmr_press_deny", "vmr_press_hurt", "vmr_told_press"),
    "down": ("appoint_change_sad", "appoint_cancel_sad", "appoint_late_sad", "favor_plants_dead", "money_worry", "favor_lapsed", "vmr_press_confess"),
    "news": ("ask_how",),
    "advice": ("consult", "consult_good", "consult_off"),
    "notice": ("appoint_no_busy", "appoint_no_friends", "appoint_no_hot", "appoint_no_cold", "appoint_plan", "visit_now_no", "visit_now_out", "visit_now_busy", "visit_now_late", "visit_now_unwell", "visit_now_stale", "come_now_no", "come_now_out", "come_now_busy", "come_now_late", "come_now_unwell", "come_now_stale",
               "appoint_busy", "appoint_no", "appoint_counter", "appoint_cancel", "appoint_rearranged", "appoint_move_mine",
               "appoint_change_fine", "appoint_change_keep_want", "appoint_change_keep_busy", "appoint_change_counter", "appoint_change_gone",
               "appoint_cancel_fine", "appoint_cancel_favor", "appoint_late_fine", "appoint_late_also", "appoint_late_adjust", "appoint_late_gone", "appoint_her_late",
               "appoint_her_late_traffic", "appoint_her_late_oversleep", "appoint_her_near", "appoint_her_early", "appoint_drop_work",
               "appoint_drop_urgent", "appoint_drop_family", "appoint_drop_mood", "appoint_drop_weather", "appoint_drop_alt", "appoint_chg_time",
               "appoint_chg_place", "appoint_chg_place_weather", "appoint_chg_do", "appoint_chg_keep", "appoint_chg_grudge", "appoint_chg_drop",
               "appoint_where_soon", "appoint_where_coming", "appoint_where_coming_late", "appoint_where_notyet", "appoint_where_here",
               "appoint_where_cant", "appoint_where_much", "appoint_where_gone", "favor_ask_move", "favor_ask_offer", "favor_ask_when", "favor_ask_plants",
               "favor_yes", "favor_busy", "favor_counter", "favor_resched", "favor_cancel", "help_yes", "help_no", "help_busy", "help_counter",
               "help_iou_remind", "may_call_ok", "may_call_later", "invite_no", "invite_again", "care_call", "care_call_want", "repaid",
               "req_money_again", "selfie_no", "bind_ahead", "bd_drop", "bd_early", "bd_no", "bd_late", "bd_fun", "vmr_ans_honest", "vmr_joke_honest", "vmr_told"),
    "greet": ("greet_morning", "greet_night", "greet_odd_morning", "greet_odd_night", "greet_again", "otsukare", "otsukare_odd"),
    "close": ("close_busy", "close_night", "close_cold", "call_end"),
    "sorry": ("appoint_sorry", "call_sorry"),         # call_sorry: 電話を用事で切り上げて謝った (core/phonetalk.py)            # 約束をすっぽかしたあとで謝る. 返し忘れて謝った返事は, トークの印 sorry で sorry_late
}
TONE_OF = {k: t for t, ks in _TONES.items() for k in ks}
AP_TONE = {"msg_miss": "lonely", "msg_today": "news", "msg_where": "where", "msg_chat": "bored"}
WHY_TONE = {"bored": "bored", "tired": "down", "happy": "happy", "lonely": "lonely", "unsure": "question", "changed": "question", "grumble": "down",
            "pester": "down", "ex": "down", "fight": "down", "trace": "question"}
AWAIT = ("question", "where", "news", "lonely", "bored", "down", "happy", "sorry", "sorry_late")   # 返事を待っている話 (遅れると響きにくい)

# 返し方そのものの重み (msgreply.KIND_BASE と同じ目盛り: 10 以上で よく効く / -8 未満で よくない)
BASE = {"re_glad": 6, "re_hard": 4, "re_more": 6, "re_agree": 5, "re_really": 2, "re_lol": 1, "re_sokka": -5, "re_ok": -3, "re_answer": 3,
        "tease": 0, "you_ok": 3, "re_nevermind": 4, "re_late": -2,
        "re_yes": 2, "re_no": 0}            # 肯定・否定の合い方は, 向きではなく言い分で (stance.fit)
# 謝られたとき: 「気にしないで」がいちばん. 「了解」は可, 「そっか」は少し冷たい, 喜ぶ・笑う・掘り下げるのは外れ.
# 「遅いよ」は, からかいと同じく仲しだい (judge)
_FIT_SORRY = {"re_nevermind": 12, "re_ok": 2, "re_agree": -2, "re_sokka": -8, "re_glad": -12, "re_lol": -8, "re_more": -6,
              "re_really": -10, "re_hard": -4, "you_ok": -4, "tease": -10, "re_answer": -6, "re_late": 0}
FIT = {
    "happy": {"re_glad": 10, "re_more": 8, "re_agree": 4, "re_really": 4, "re_lol": 2, "re_hard": -14, "you_ok": -10, "re_sokka": -10,
              "re_ok": -10, "re_answer": -6},
    "down": {"re_hard": 12, "you_ok": 10, "re_more": 4, "re_agree": 4, "re_glad": -16, "re_lol": -18, "re_really": -6, "re_sokka": -8,
             "re_ok": -10, "tease": -14, "re_answer": -6},
    "upset": {"re_ok": 4, "re_sokka": -4, "re_agree": 0, "re_hard": -6, "re_glad": -16, "re_lol": -20, "re_more": -8, "re_really": -12,
              "tease": -16, "you_ok": -2, "re_answer": -4},
    "lonely": {"re_more": 6, "re_hard": 4, "you_ok": 6, "re_agree": 2, "re_glad": -4, "re_lol": -8, "re_sokka": -16, "re_ok": -14,
               "tease": -4, "re_answer": -6},
    "bored": {"re_more": 6, "re_lol": 6, "re_agree": 4, "re_really": 2, "tease": 4, "re_glad": 0, "re_hard": -6, "re_sokka": -12, "re_ok": -10,
              "re_answer": -4},
    "question": {"re_answer": 12, "re_more": -4, "re_glad": -6, "re_agree": -4, "re_really": -4, "re_lol": -6, "re_sokka": -10, "re_ok": -6,
                 "re_hard": -6, "you_ok": -6, "tease": -4},
    "where": {"re_answer": 14, "you_ok": 2, "re_ok": -10, "re_sokka": -14, "re_lol": -12, "tease": -10, "re_glad": -8, "re_more": -8,
              "re_agree": -8, "re_really": -10, "re_hard": -8},
    "news": {"re_more": 10, "re_really": 6, "re_glad": 4, "re_agree": 2, "re_hard": 2, "re_sokka": -6, "re_ok": -8, "re_lol": -4, "re_answer": -4},
    "advice": {"re_agree": 8, "re_ok": 6, "re_more": 4, "re_glad": -4, "re_lol": -10, "re_sokka": -2, "re_really": -2, "re_hard": -4,
               "re_answer": -2},
    "notice": {"re_ok": 12, "re_glad": 4, "re_sokka": 2, "re_more": -6, "re_really": -2, "re_lol": -4, "re_hard": -6, "re_answer": -2},
    "greet": {"re_ok": 2, "re_glad": 2, "re_sokka": 0, "re_more": -2, "re_hard": -4, "re_answer": -6},
    "close": {"re_ok": 10, "re_sokka": 4, "re_glad": 0, "re_more": -12, "re_really": -6, "re_lol": -4, "re_answer": -6},
    "plain": {"re_sokka": -2, "re_answer": -6},
    "sorry": _FIT_SORRY,
    "sorry_late": _FIT_SORRY,
}
# 返さなくても自然な返し (話がそこで終わる): 相手が返事をしてくる割合を下げる
QUIET = {"notice", "close", "greet", "advice", "upset"}
EFFECT = {"good": {"mood": 2.5, "loneliness": -4, "affection": 0.5}, "neutral": {"loneliness": -1.5},
          "bad": {"mood": -3, "trust": -0.5}}
BAD_TELL = {"re_glad": "{call}に、話を軽く流された", "re_hard": "{call}に、大げさに受け取られた", "re_more": "{call}に、しつこく聞かれた",
            "re_agree": "{call}に、分かったふうに言われた", "re_really": "{call}に、疑われた", "re_lol": "{call}に、笑われた",
            "re_sokka": "{call}の返事が素っ気なかった", "re_ok": "{call}の返事が事務的だった", "re_answer": "{call}の答えがずれていた",
            "re_nevermind": "{call}に、謝ったのを軽く流された", "re_late": "{call}に、遅いって責められた",
            "re_yes": stance_mod.TELL["re_yes"], "re_no": stance_mod.TELL["re_no"]}
# 共通の返し (性格プリセットに無ければ). 鍵は chat.react_<返し方>_<結果>
LINES = {
    "chat.react_glad_good": "📱『ありがとうございます。{call}にそう言ってもらえると、もっとうれしくなります』",
    "chat.react_glad_neutral": "📱『ふふ、ありがとうございます』",
    "chat.react_glad_bad": "📱『……よかった、っていう話じゃなかったんですけど』",
    "chat.react_hard_good": "📱『……うん。わかってもらえて、少し楽になりました』",
    "chat.react_hard_neutral": "📱『そこまでじゃないですよ。大丈夫です』",
    "chat.react_hard_bad": "📱『え？ ……別に、大変なことなんてないですけど』",
    "chat.react_more_good": "📱『聞いてくれるんですか？ えっと、それでですね……』",
    "chat.react_more_neutral": "📱『続きって言っても、それくらいなんですけど』",
    "chat.react_more_bad": "📱『……いまは、その話はもういいです』",
    "chat.react_agree_good": "📱『ですよね。わかってもらえて、うれしいです』",
    "chat.react_agree_neutral": "📱『そうですか？』",
    "chat.react_agree_bad": "📱『……本当にわかってます？』",
    "chat.react_really_good": "📱『ほんとなんです。{fp}もびっくりしました』",
    "chat.react_really_neutral": "📱『ほんとですよ』",
    "chat.react_really_bad": "📱『……嘘なんてついてないです』",
    "chat.react_lol_good": "📱『ふふ、笑ってもらえてよかったです』",
    "chat.react_lol_neutral": "📱『……そんなに面白かったですか？』",
    "chat.react_lol_bad": "📱『……笑うところじゃないです』",
    "chat.react_sokka_good": "📱『はい。また話しましょうね』",
    "chat.react_sokka_neutral": "📱『……はい』",
    "chat.react_sokka_bad": "📱『……それだけですか』",
    "chat.react_ok_good": "📱『はい、お願いしますね』",
    "chat.react_ok_neutral": "📱『はい』",
    "chat.react_ok_bad": "📱『……なんだか、事務的ですね』",
    "chat.react_answer_good": "📱『そうなんですね。教えてくれて、ありがとうございます』",
    "chat.react_answer_neutral": "📱『そうですか。わかりました』",
    "chat.react_answer_bad": "📱『……それ、答えになってないです』",
    "chat.react_nevermind_good": "📱『ありがとうございます。そう言ってもらえると、ほっとします』",
    "chat.react_nevermind_neutral": "📱『はい……次から気をつけますね』",
    "chat.react_nevermind_bad": "📱『……本当に気にしてないんですか？』",
    "chat.react_late_good": "📱『ふふ、ごめんなさいってば。次はすぐ返しますから』",
    "chat.react_late_neutral": "📱『……はい、すみません』",
    "chat.react_late_bad": "📱『……だから、謝ったじゃないですか』",
    "chat.react_yes_good": "📱『ですよね！ {call}もそう思います？ なんだかうれしいです』",
    "chat.react_yes_neutral": "📱『ふふ、ですよね』",
    "chat.react_yes_bad": "📱『……{call}、さっきからそうだねばっかりじゃないですか？』",
    "chat.react_no_good": "📱『えっ、そうですか？ ……でも、そうはっきり言ってもらえるの、嫌いじゃないです』",
    "chat.react_no_neutral": "📱『そうですか？ まあ、人それぞれですよね』",
    "chat.react_no_bad": "📱『……そこまで言わなくても』",
    "chat.react_yes_ans_good": "📱『そうなんですね。ちゃんと答えてくれて、うれしいです』",
    "chat.react_yes_ans_neutral": "📱『そうですか』",
    "chat.react_yes_ans_bad": "📱『……ほんとに？ なんだか、適当に返してません？』",
    "chat.react_no_ans_good": "📱『そうなんですね。正直に言ってくれて、ありがとうございます』",
    "chat.react_no_ans_neutral": "📱『そうですか。わかりました』",
    "chat.react_no_ans_bad": "📱『……そうですか。ずいぶんあっさりですね』",
}
_RES_LABEL = {"good": "よく効いた", "neutral": "ふつう", "bad": "よくなかった"}
SCENE_LABEL = {"react_%s_%s" % (r[0][3:], o): "相手のメッセージへの返し「%s」に %s" % (r[1], _RES_LABEL[o])
               for r in REACTS for o in ("good", "neutral", "bad")}
SCENE_LABEL.update({"react_%s_%s" % (YN_KEY[k], o): "はい・いいえの問いかけに「%s」と答えて %s" % (dict((r[0], r[1]) for r in REACTS)[k], _RES_LABEL[o])
                    for k in YN for o in ("good", "neutral", "bad")})

# 返さないことの重さ (ignore_tick)
IGNORE_RATE, IGNORE_CAP = 0.5, 5.0          # 働きかけを既読のまま: 起きている 1 時間あたり / 上限 (機嫌. 性格・依存・急ぎで変わる)
AWAIT_RATE, AWAIT_CAP = 0.25, 2.0           # 相手の問いかけ・話を既読のまま (あなたが始めた話への返事)
AWAIT_AFTER_H = 2.0                         # これより早く返せば, 何も起きない
IGNORE_SPAN_H = 48                          # これを過ぎたら数えない
REFUND = 1.0 / 3                            # 遅れてでも返したら, 重くなった分のうちこれだけ戻る (よくなかった返事なら戻らない)


def mame(app, char):
    """メッセージのマメさ (0〜1): 片付け好き・世話好き・時間に正確 から (性格の数値 mame があればそれ).
    マメな人ほど, 重ねて届いたメッセージに一つずつ返し, どれへの返事かを引用で示す."""
    tr = app.traits(char)
    if "mame" in tr:
        return max(0.0, min(1.0, float(tr["mame"])))
    neat = max(0.0, min(1.0, (float(tr.get("neat", 0)) + 8) / 16.0))
    punct = max(0.0, min(1.0, (float(tr.get("punctual", 0.75)) - 0.5) / 0.45))
    return max(0.0, min(1.0, 0.35 * neat + 0.35 * min(1.0, float(tr.get("carer", 0.3)) / 0.9) + 0.3 * punct))


def quote_chance(app, char, st):
    """返事に引用を付ける見込み: マメさしだい (機嫌が悪いと雑になる)."""
    m = mame(app, char)
    return max(0.03, min(0.95, 1.15 * m - 0.1 + (st["params"].get("mood", 50) - 50) / 250.0))


def answer_all_chance(app, char, st, now):
    """重ねて届いたメッセージに, 一つずつ返す見込み (そうでなければ, 最後の 1 通にだけ). マメさ・機嫌・ノリしだい."""
    lv = nori.level(st, now)
    lv = 0.5 if lv is None else lv
    return max(0.1, min(0.95, 0.3 + 0.45 * mame(app, char) + 0.3 * (lv - 0.5) + (st["params"].get("mood", 50) - 50) / 120.0))


def face_choices(tone):
    """対面で話しかけられたときの返し方 (メッセージの「返す」と同じ種類・同じ判定)."""
    return [{"id": r[0], "label": r[1]} for r in REACTS if r[0] in kinds_for(tone)]


def face_line(text):
    """メッセージの返しのセリフ (📱『…』) を, 対面のセリフにする (中身は同じ)."""
    t = (text or "").strip()
    if t.startswith("📱『") and t.endswith("』"):
        t = t[2:-1]
    return t


def said(kind):
    from .chat import KINDS
    return KINDS[kind][2] if kind in KINDS else ""


def text_question(text):
    """文面が問いかけで終わるか (性格ごとの文面しだい)."""
    t = (text or "").split("\n")[0].rstrip()
    if t.endswith("』"):
        t = t[:-1]
    t = t.rstrip("…。 　")
    return t.endswith(("？", "?"))


def text_yesno(text):
    """文面に, はい・いいえで答える問いかけがあるか (「昨日の〇〇、観た？」「何かあった？ 返事がいつもと違うから……」).
    文の途中の問いも見る. 「何してる？」「どこ？」のような問いが一つでもあれば違う."""
    t = (text or "").split("\n")[0].strip()
    if t.startswith("📱『"):
        t = t[2:]
    qs = re.findall("[^。！!？?]*[？?]", t)
    return bool(qs) and not any(_WH.search(q) for q in qs)


def tone_of(app, st, it):
    """相手のメッセージ (トークの 1 件) の向き."""
    kind = it.get("kind") or ""
    if kind == "approach":
        ap = it.get("ap")
        why = it.get("why")
        cur = st.get("approach") or {}
        if not ap and cur and abs(float(cur.get("t", 0)) - float(it.get("t", 0))) < 1:      # 以前のトーク: 印が無い. 待っている働きかけから
            ap, why = cur.get("id"), cur.get("why")
        if ap:
            if ap == "msg_chat" and why in WHY_TONE:
                return WHY_TONE[why]
            return AP_TONE.get(ap, "plain")
    if kind.startswith("react_"):
        return "plain"
    if it.get("sorry"):                     # 返し忘れていて, 謝ってから返した返事
        return "sorry_late"
    t = TONE_OF.get(kind)
    if t is None and kind.startswith("topic_"):
        t = "happy" if kind.endswith(("_good", "_like", "_yes")) else "plain"
    t = t or "plain"
    if t not in ("upset", "close") and text_question(it.get("text")):
        return "question"
    return t


def target(app, cid, st, now):
    """いま返すことのできる相手のメッセージ (相手の最後の発言. あなたがまだ返していない). 無ければ None."""
    items = [it for it in app.chat.load(cid)["items"] if it.get("who") in ("me", "her")]
    if not items or items[-1]["who"] != "her" or now - items[-1]["t"] > OPEN_H * 3600:
        return None
    it = items[-1]
    tg = {"t": it["t"], "kind": it.get("kind"), "tone": tone_of(app, st, it), "ap": it.get("ap")}
    sv = stance_of(it)
    if sv:
        tg["stance"] = sv
    if it.get("kind") == "approach":      # 「話そう」の文面が問いかけ (「いま何してます？」): 「答える」も並べる (kinds_for)
        tg["asks"] = bool(it["asks"]) if "asks" in it else text_question(it.get("text"))     # 印 (添えた近況で文面の終わりが変わっても) / 以前の記録は文面から
    if text_yesno(it.get("text")):
        tg["yn"] = True                   # 「観た？」「何かあった？ ……」: 「うん」「ううん」も並べる (文の途中の問いでも)
    return tg


def stance_of(it):
    """トークの 1 件にある相手の言い分 (core/stance.py). 好き・苦手・意見を口にした印 / 相談への答え. 無ければ None."""
    if it.get("stance"):
        return it["stance"]
    if it.get("kind") in ("consult_good", "consult_off"):
        return dict(stance_mod.ADVICE)
    return None


def ap_tone(aid, why):
    if aid == "msg_chat" and why in WHY_TONE:
        return WHY_TONE[why]
    return AP_TONE.get(aid, "plain")


def kinds_for(tone, asks=False, stance=None, yn=False):
    """「返す」に並べる種類 (「答える」は問いかけのときだけ. 「気にしないで」は謝られたときだけ, 「遅いよ」は返事が遅れて謝られたときだけ).
    asks: 話の向きは別 (退屈・寂しい など) だが, 文面が問いかけで終わる (「暇で。いま何してます？」). 「答える」も並べる.
    yn: はい・いいえで答える問いかけ (「観た？」). 「うん」「ううん」も並べる."""
    return [k for k in IDS if (k != "re_answer" or asks or tone in ("question", "where")) and (k != "re_nevermind" or tone in SORRY)
            and (k != "re_late" or tone == "sorry_late") and (k not in stance_mod.KINDS or stance or yn)]


# 問いかけで終わる「話そう」に「答える」(いま何をしているか・どうしているかを話す) で返したときの合い方 (FIT の代わり).
# 退屈の「いま何してます？」には, 答えるのがいちばん自然. 疲れた・寂しいときは, 気づかう返しのほうが合う.
ASK_FIT = {"bored": 15, "lonely": 4, "down": 2, "happy": -2}      # 退屈: ノリで「もっと聞かせて」が上がっても (最大 +6), 答えるのが上
ASK_FIT_ELSE = 6


def _ap_text(app, cid, ap):
    """待っている働きかけの文面 (トークから). 同じ働きかけの印 (ap) が付いたいちばん新しい文 / 印の無い以前の記録は時刻で.
    閉じていた間に来たメッセージは, トークでは届いた時刻にさかのぼるが, 待っている働きかけの時刻は開いた時刻のまま
    (offline._messages). 以前は時刻だけで探して見つからず,「観た？」に肯定・否定が出なかった."""
    t = float(ap.get("t") or 0)
    for it in reversed(app.chat.load(cid)["items"]):
        if it.get("who") == "her" and it.get("kind") == "approach" and (
                abs(float(it.get("t", 0)) - t) < 1 or (it.get("ap") and it["ap"] == ap.get("id") and float(it.get("t", 0)) <= t + 1)):
            return it.get("text") or ""
    return ""


def ap_asks(app, cid, ap):
    """相手から来たメッセージ (働きかけ) の文面が, 問いかけで終わるか. 送ったときの印 (asks) が無い以前のものは, トークの文面から."""
    if "asks" in ap:
        return bool(ap["asks"])
    return text_question(_ap_text(app, cid, ap))


def ap_yn(app, cid, ap):
    """相手から来たメッセージ (働きかけ) が, はい・いいえで答える問いかけか (トークの文面から)."""
    return text_yesno(_ap_text(app, cid, ap))


def group(app, cid, st, now):
    """送る欄の「返す」のまとまり (出さないときは None) と, 何に返すか."""
    tg = target(app, cid, st, now)
    ap = st.get("approach") or {}
    if ap and (app.presence.find(ap.get("id")) or {}).get("apart"):
        tone = ap_tone(ap.get("id"), ap.get("why"))
        tg = {"t": ap.get("t"), "kind": "approach", "tone": tone, "ap": ap.get("id"), "asks": ap_asks(app, cid, ap)}
        if ap_yn(app, cid, ap):
            tg["yn"] = True
    if not tg:
        return None, None
    return {"id": GROUP[0], "icon": GROUP[1], "label": GROUP[2], "kinds": kinds_for(tg["tone"], tg.get("asks"), tg.get("stance"), tg.get("yn"))}, tg


def judge(app, char, st, tone, kind, late_h=0.0, rng=random, noise=12, ease=1.0, asks=False, stance=None):
    """返しがどう受け取られるか: (good / neutral / bad, 点).
    ease: 遅れて返したことの重さへの倍率 (あなたの癖. core/regard.py ease: ふだんどおりの遅さなら 1 より小さい).
    asks: 向きは別だが文面が問いかけ (kinds_for). 「答える」の合い方は ASK_FIT で.
    stance: 相手の言い分 (肯定・否定の合い方は, 向きの FIT ではなく stance.fit で)."""
    p = st["params"]
    taste = msgreply.taste_of(char)
    cat = CAT.get(kind, "cheerful")
    skill = app.life.skill_mult("talk")
    fit = FIT.get(tone, FIT["plain"]).get(kind, 0)
    if asks and kind == "re_answer" and tone not in ("question", "where"):
        fit = ASK_FIT.get(tone, ASK_FIT_ELSE)
    lv = nori.level(st, time.time())         # 会話のノリ: 乗っているほど軽い返し・冗談が通じ, 素っ気ない返しは冷や水になる
    if kind in stance_mod.KINDS and not stance:     # 言い分が無い: はい・いいえの問いへの答え. 向き・性格の好みによらず, まっとうな答え
        fit, taste = YN_FIT[kind], {}
    elif kind in stance_mod.KINDS:
        fit = stance_mod.fit(app, char, st, stance, kind, lv=lv)
        if kind == stance_mod.NO:            # 否定の好みは, 性格の率直さ (stance.candor) で見る
            taste = {}
    score = BASE.get(kind, 0) + fit + 0.5 * taste.get(cat, 0) \
        + 0.25 * (p.get("mood", 50) - 50) + 0.3 * (p.get("affection", 45) - 45) + 8 * (skill - 1.0) + rng.uniform(-noise, noise)
    if kind in ("tease", "re_lol", "re_late"):     # 冗談・からかい (「遅いよ」も) は, 仲が深いほど通じる
        score += 0.3 * (p.get("affection", 45) - 60)
        if app.regard.teaser(char, st):      # よくからかう人だと分かっている (あなたの癖): 真に受けない
            score += regard_mod.TEASE_BONUS
    if lv is not None:
        if kind in ("tease", "re_lol", "re_late", "re_agree", "re_really", "re_more", "re_glad", "re_yes"):
            score += 12 * (lv - 0.5)
        elif kind in ("re_sokka", "re_ok") and tone not in QUIET:
            score -= 8 * (lv - 0.5)
    if kind in ("re_sokka", "re_ok") and tone not in QUIET:     # 素っ気ない返しは, 寂しいときほど刺さる
        score -= 0.2 * max(0.0, p.get("loneliness", 30) - 40)
    if tone in AWAIT and late_h > 1:         # 返事を待っていた話に, 遅れて返す
        score -= min(12.0, 1.5 * (late_h - 1)) * float(ease)
    res = "good" if score >= 10 else "neutral" if score >= -8 else "bad"
    if res == "good" and rng.random() < 0.1:   # 合う返しでも, 今日はそれほど響かないこともある
        res = "neutral"
    return res, score


def reply_chance(pr, kind, to):
    """相手が返事をしてくる割合: 「了解」「そっか」で話が終わるのは自然なので, 返さないことも多い."""
    tone = (to or {}).get("tone")
    if kind in ("re_ok", "re_sokka") and tone in QUIET:
        return pr * 0.35
    if tone in QUIET:
        return pr * 0.7
    return pr


def _refund(app, char, st, t_target, res, now):
    """遅れてでも返した: 返さないことで重くなった分の一部が戻る (よくなかった返事なら戻らない)."""
    back = 0.0
    for key in ("ap_ignored", "await_ignored"):
        rec = st.get(key)
        if not rec or abs(float(rec.get("t_msg", 0)) - float(t_target or 0)) > 1:
            continue
        st.pop(key, None)
        if res != "bad" and rec.get("applied"):
            back += float(rec["applied"]) * REFUND
    if back >= 0.1:
        app.apply_effects(st, {"mood": round(back, 2)})
        app.trace.add("react", "遅れてでも返した: 重くなった分の一部が戻った", char["id"], now, back=round(back, 2))
    return back


def land(app, char, st, kind, meta, now, silent=False):
    """返しを相手が読んだ: (場面の鍵, 効果, 置き換え). silent: 相手は返事をしない (受け取り方だけ決まる)."""
    to = (meta or {}).get("to") or {}
    tone = to.get("tone") or "plain"
    sent = float((meta or {}).get("sent") or now)
    late_h = max(0.0, (sent - float(to.get("t") or sent)) / 3600.0)
    # あなたの癖 (core/regard.py): ふだんどおりの遅さなら, 遅れた分は響きにくい. ふだんよりずっと遅いと, いつもより響く
    G = app.regard
    t_to = float(to.get("t") or 0)
    ez = G.ease(char, st, t_to, sent, waited=late_h * 60.0) if t_to and tone in AWAIT and late_h > 1 else 1.0
    res, score = judge(app, char, st, tone, kind, late_h, ease=ez, asks=bool(to.get("asks")), stance=to.get("stance"))
    if t_to and to.get("ap"):                # 待ち時間が切れたあとに, 相手からのメッセージへ返した: 「返さなかった」の記録を直す
        G.note_reply(char, st, t_to, sent, waited=late_h * 60.0, late=True)
    G.note_kind(char, st, kind)
    app.trace.add("react", "返しの受け取り方: %s → %s" % (kind, res), char["id"], now, tone=tone, score=round(score, 1),
                  late_h=round(late_h, 2), silent=silent, ease=round(ez, 2))
    eff = dict(EFFECT[res])
    ans = kind in YN and not to.get("stance")      # 言い分の無い, はい・いいえの問いへの答え (続けて肯定した数には数えない)
    for k, v in ({} if ans else stance_mod.note(app, char, st, kind, res, now)).items():
        eff[k] = eff.get(k, 0) + v
    if res == "bad":
        call = app.pronouns(char)[2]
        app.life.add_reason(st, "player", "bad", (YN_TELL if ans else BAD_TELL)[kind].replace("{call}", call), now, told=not silent,
                            delta=-3.0, action="_react")
    _refund(app, char, st, to.get("t"), res, now)
    if tone == "news" or (not silent and res == "good" and kind in ("re_more", "re_really")):
        app.manners.favor(st, "told", now)
    return "react_%s_%s" % (YN_KEY[kind] if ans else kind[3:], res), eff, {}


def land_silent(app, char, st, pend, now):
    """返事はしないが, 読んだ: 受け取り方だけ決まって効く."""
    _, eff, _ = land(app, char, st, pend["kind"], pend.get("meta") or {}, now, silent=True)
    eff, _ = app.bonds.realize(char, st, eff, "_chat_" + pend["kind"], now)
    app.apply_effects(st, app.trait_effects(char, eff))


# ------------------------------------------------------------------ 返さないことの重さ
def _awake_h(t0, t1):
    """t0〜t1 のうち, 相手が起きていそうな時間 (7 時〜24 時) の長さ (時間)."""
    if t1 <= t0:
        return 0.0
    h, t = 0.0, t0
    step = 900.0
    while t < t1:
        dt = min(step, t1 - t)
        if datetime.fromtimestamp(t + dt / 2).hour >= 7:
            h += dt / 3600.0
        t += dt
    return h


def _answered(items, t):
    return any(it.get("who") == "me" and it["t"] > t + 0.5 for it in items)


def ignore_tick(app, char, st, now):
    """画面を開いている間 (働きかけの抽せんのたび) に呼ぶ. 返さないまま既読で放っておくほど, 少しずつ重くなる. 変えたら True."""
    cid = char["id"]
    d = app.chat.load(cid)
    items = d["items"]
    seen = float(d.get("seen_t") or 0)
    changed = False
    since = st.setdefault("react_since", now)          # これより前のメッセージは数えない (以前のセーブ: 遡って重くしない)
    if since == now:
        changed = True
    tr = app.traits(char)
    call = app.pronouns(char)[2]
    # 1) 働きかけ (相手から来たメッセージ) を, 待ち時間が過ぎても既読のまま
    rec = st.get("ap_ignored")
    if rec:
        if _answered(items, rec["t_msg"]) or now - rec["t_msg"] > IGNORE_SPAN_H * 3600:
            st.pop("ap_ignored", None)
            rec, changed = None, True
        elif seen >= rec["t_msg"]:
            start = rec.setdefault("from", max(rec["t"], now if not rec.get("read") else rec["t"]))
            k = float(tr.get("absence", 1)) * float(rec.get("urgency", 1)) * (1 + 0.5 * app.attach.factor(char, st, "dependence")) \
                * float(rec.get("ease", 1.0))        # あなたの癖: ふだんどおりなら軽く (時間切れのときに決めた倍率. presence._expire)
            want = min(IGNORE_CAP * k, IGNORE_RATE * k * _awake_h(start, now))
            d_ = want - float(rec.get("applied", 0))
            if d_ >= 0.2:
                app.apply_effects(st, {"mood": -round(d_, 2), "loneliness": round(d_ * 0.5, 2)})
                rec["applied"] = round(want, 2)
                changed = True
                if want >= 3 and not rec.get("told"):
                    rec["told"] = True
                    app.regard.sign(char, st, "ignored_long", now)
                    app.life.add_reason(st, "player", "bad", "%sに既読のまま、ずっと放っておかれた" % call, now, told=False,
                                        delta=-want, action="_ap_ignored")
                app.trace.add("react", "働きかけを既読のまま放っておいた: 重くなった", cid, now, applied=rec["applied"], k=round(k, 2))
    # 2) あなたが始めた話への相手の返事が, 問いかけ・話を聞かせてくれたもの: 既読のまま放っておくと少し気にする
    tg = target(app, cid, st, now)
    aw = st.get("await_ignored")
    if aw and (not tg or abs(tg["t"] - aw["t_msg"]) > 1):
        st.pop("await_ignored", None)
        aw, changed = None, True
    if tg and tg["kind"] != "approach" and tg["tone"] in ("question", "news") + SORRY and tg["t"] >= since and seen >= tg["t"] \
            and now - tg["t"] > AWAIT_AFTER_H * 3600 and now - tg["t"] < IGNORE_SPAN_H * 3600:
        if not aw:
            aw = st["await_ignored"] = {"t_msg": tg["t"], "applied": 0.0, "tone": tg["tone"],
                                        "ease": round(app.regard.ease(char, st, float(tg["t"]), now, mark=False), 3)}
        k = float(tr.get("absence", 1)) * float(aw.get("ease", 1.0))       # あなたの癖: 気にしはじめたときに決めた倍率
        want = min(AWAIT_CAP * k, AWAIT_RATE * k * _awake_h(tg["t"] + AWAIT_AFTER_H * 3600, now))
        d_ = want - float(aw.get("applied", 0))
        if d_ >= 0.2:
            app.apply_effects(st, {"mood": -round(d_, 2)})
            aw["applied"] = round(want, 2)
            changed = True
            if want >= 1.5 and not aw.get("told"):
                aw["told"] = True
                tell = "%sに聞いたのに、返事がなかった" if tg["tone"] == "question" else "%sに謝ったのに、返事がなかった" \
                    if tg["tone"] in SORRY else "%sに話したのに、返事がなかった"
                app.life.add_reason(st, "player", "bad", tell % call, now, told=False, delta=-want, action="_ap_await")
            app.trace.add("react", "問いかけ・話を既読のまま: 少し気にした", cid, now, applied=aw["applied"], tone=tg["tone"])
    return changed
