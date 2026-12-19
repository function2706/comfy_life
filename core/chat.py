"""メッセージアプリ (離れている相手とのトーク).

- トークは相手ごと (data/worlds/<id>/chats/<cid>.json): {"seen_t": あなたが読んだところ, "items": [{t, who, kind, text, read_t?}]}
  who: me (あなたの発言. 要約「（挨拶をした）」) / her (相手の本文) / sys (電話の履歴・約束など)
- 送るメッセージの種類 (KINDS). 返信は既存の時間差の仕組み (msg_pending) に乗る: 相手が寝ている・手が離せないなら落ち着いてから,
  機嫌や仲しだいで遅れる・来ない (既読だけ付く). 返信の中身は種類 × 状況 (性格・間柄・機嫌・機嫌の理由・時間帯・頻度) で変わる.
  現実的に: 浅い仲で甘えると引かれる, からかいは逆効果のことも, 理由を知らずに謝ると戸惑われる, 夜中は迷惑, 送りすぎると冷たくなる.
  謝罪・お礼・あいさつ・スタンプ・「今いい？」などの受け止め方は core/manners.py (許し方の幅・心当たり・習慣・続け方).
  「会おう」に応じてくれたら, 会おうという話になる (date_promise. 半日のうちに約束を持ちかけると受けてもらいやすい).
  日時と行き先を決めて会うのは約束 (core/appoint.py). 約束の誘いの返事も, この時間差で届く.
- 電話 (出た・出なかった)・折り返し・相手からのメッセージ (働きかけ・オフライン中に届いたもの) も同じトークに並べる.
"""
import random
import re
import time
from datetime import datetime

from . import appoint as appoint_mod
from . import msgpick
from . import hima
from . import nori
from . import react
from . import regard as regard_mod
from . import store
from .anniv import SCENE_LABEL as ANNIV_SCENES

# id: (ボタン, 印, あなたの発言の要約)
KINDS = {
    "greet_morning": ("朝の挨拶をする", "☀", "（おはようと送った）"),
    "greet_night": ("おやすみを言う", "🌙", "（おやすみと送った）"),
    "thanks": ("お礼を言う", "🙏", "（お礼を言った）"),
    "apology": ("謝る", "🙇", "（謝った）"),
    "smalltalk": ("雑談を持ちかける", "💬", "（暇だから話したいと送った）"),      # 判定は core/hima.py (会って話すときと同じ)
    "ask_how": ("近況を聞く", "❓", "（近況を聞いた）"),
    "consult": ("相談する", "🤔", "（相談した）"),
    "tease": ("からかう", "😜", "（からかった）"),
    "flirt": ("甘える", "💕", "（甘えてみた）"),
    "invite": ("会おうと誘う", "📅", "（会おうと誘った）"),
    "photo": ("写真を送る", "📷", "（写真を送った）"),
    "ask_selfie": ("自撮りをねだる", "🤳", "（自撮りを送ってとお願いした）"),
    "stamp": ("スタンプを送る", "🐾", "（スタンプを送った）"),
    "may_call": ("電話していいか聞く", "☎", "（電話していいか聞いた）"),
    "otsukare": ("仕事をねぎらう", "🍵", "（お疲れさまと送った）"),
    "you_ok": ("様子を気づかう", "🩹", "（大丈夫？と気づかった）"),
    "take_care": ("暑さ・寒さを気づかう", "🧣", "（暑さ・寒さに気をつけてねと送った）"),      # 判定は manners (極端に暑い・寒い日か. S59)
    "what_doing": ("何してるか聞く", "👀", "（今何してるか聞いた）"),
    "who_with": ("誰といたか聞く", "🕵", "（誰といたのか聞いた）"),
    "ask_single": ("恋人がいるか聞く", "💭", "（付き合っている人がいるのか聞いた）"),      # 判定は manners (core/circle.py の段 2)
    "nudge": ("返事を催促する", "⏳", "（返事を催促した）"),
    "topic": ("話題を振る", "💬", "（話題を振った）"),          # どの話題かは選ぶ (topics.send)
    "ask_bday": ("誕生日を聞く", "🎂", "（誕生日を聞いた）"),
    "tell_bday": ("誕生日を伝える", "🎁", "（自分の誕生日を伝えた）"),
    "tell_free": ("空いている時間を伝える", "🗓", "（空いている時間を伝えた）"),
    "tell_plan": ("ほかの人と会うと伝える", "🗣", "（ほかの人と会うと伝えた）"),
    "confess_met": ("ほかの人と会ったと打ち明ける", "🫢", "（ほかの人と会っていたと打ち明けた）"),      # 誰と・何をしていたかを選ぶ (core/rivalview.py の confess. A116)      # 誰と・何をしにを選ぶ (core/rivalview.py. A75)     # どの枠かを選ぶ (core/regard.py の tell_free. A60)
    "bind_stay": ("引き止める", "🥺", "（行かないでほしいと送った）"),     # 交友の予定を前もって言われたときだけ (core/bind.py. A77)
    "bind_fun": ("快く送り出す", "👋", "（楽しんできてと送り出した）"),          # 同上
    "vm_ask": ("来客をさりげなく聞く", "🚪", "（誰か来ていたのか、さりげなく聞いた）"),     # 相手の家の来客に気づいた / 聞かされた / 鉢合わせたときだけ (core/visitmark.py. A85)
    "vm_joke": ("来客を冗談めかして聞く", "😏", "（誰か来ていたでしょ、と冗談めかして送った）"),     # 同上
    "vm_press": ("来客を問い詰める", "❗", "（誰が来ていたのか問い詰めた）"),          # 同上
    "congrats": ("お祝いを言う", "🎉", "（おめでとうと送った）"),
    "late": ("遅れると伝える", "⏰", "（約束に遅れると伝えた）"),
    "where_appoint": ("居場所を聞く", "📍", "（今どこにいるか聞いた）"),
    "ask_home": ("新しい家の場所を聞く", "🏠", "（新しい家の場所を聞いた）"),       # 家の場所を知らない家に行ける仲だけ (core/moving.py. S47)     # 待ち合わせの相手に (core/appoint.py の where_target. 約束の 30 分前から)          # 何分遅れるかを選ぶ (core/appoint.py の tell_late. 遅れそうな約束があるときだけ)
}
VM_KINDS = ("vm_ask", "vm_joke", "vm_press")      # 相手の家の来客のこと (A85)
# 送る欄の分類 (A2): (id, 印, 名前, 種類). スタンプは種類を選ぶ欄, 「返事まだ？」は返事待ちのときだけ (画面)
GROUPS = [
    ("chat", "💬", "話す", ["greet_morning", "greet_night", "otsukare", "ask_how", "what_doing", "who_with", "ask_single", "you_ok", "take_care", "smalltalk", "topic", "tease", "flirt", "vm_ask", "vm_joke", "vm_press"]),
    ("feel", "🙏", "気持ち", ["thanks", "apology", "consult", "congrats"]),
    ("invite", "📅", "誘う・約束", ["invite", "late", "where_appoint", "tell_free", "tell_plan", "confess_met", "bind_stay", "bind_fun", "ask_bday", "tell_bday", "ask_home"]),
    ("photo", "📷", "写真", ["photo", "ask_selfie"]),
    ("call", "☎", "電話", ["may_call"]),
]
# 共通の返信 (性格プリセットに無ければ). 鍵は chat.<場面>
LINES = {
    "chat.greet_morning": "📱『おはようございます、{call}。今日もがんばりましょうね』",
    "chat.greet_night": "📱『おやすみなさい、{call}。また明日』",
    "chat.thanks": "📱『どういたしまして。そう言ってもらえるとうれしいです』",
    "chat.apology": "📱『……うん、もういいですよ。ちゃんと言ってくれて、ありがとうございます』",
    "chat.apology_confused": "📱『え、何がですか？ ……何かあったんですか？』",
    "chat.smalltalk": "📱『いいですよ。{fp}もちょうど暇していました』",
    "chat.smalltalk_hit": "📱『え、ちょうど{fp}も暇だったんです。聞いてくださいよ、この前……』",
    "chat.smalltalk_flat": "📱『そうなんですね』",
    "chat.smalltalk_flat_close": "📱『ごめん、今日はあんまり話す気分じゃないや』",
    "chat.forgot": "📱『あっ、ごめんなさい。返したつもりになってました』",
    "chat.ask_how": "📱『最近ですか？ {news}』",
    # 「最近どう？」の {news} の中身 (一文のかけら. 性格ごとの言い方に差し替える). {tell} に出来事 (「友だちとケンカした」の形)
    "chat.ask_how_news": "{tell}んです。",
    "chat.ask_how_nothing": "特に変わりないですよ。",
    "chat.consult": "📱『そうだったんですね……。{fp}でよければ、いつでも聞きますよ』",
    "chat.tease": "📱『もう、からかわないでくださいよ〜』",
    "chat.tease_hurt": "📱『……そういうの、ちょっと傷つきます』",
    "chat.flirt": "📱『……もう。{fp}も、会いたいです』",
    "chat.flirt_cold": "📱『え……えっと、急にどうしたんですか……？』",
    "chat.invite_yes": "📱『いいですね！ 会いましょう』",
    "chat.invite_no": "📱『ごめんなさい、しばらくはちょっと……』",
    "chat.invite_again": "📱『さっき会おうって話しましたよね。いつにします？』",
    "chat.photo": "📱『わ、いい写真ですね！』",
    "chat.stamp": "📱『（スタンプが返ってきた）』",
    "chat.apology_half": "📱『……うん』",
    "chat.apology_deeds": "📱『謝るなら、態度で示してください』",
    "chat.apology_refuse": "📱『……今は、そういうのいいです』",
    "chat.apology_late": "📱『……今さらですか？ ……まあ、いいですけど』",
    "chat.apology_enough": "📱『もういいですって。何回も謝らないでください』",
    "chat.apology_irritated": "📱『……だから、もういいって言ってるじゃないですか』",
    "chat.too_often_again": "📱『……謝ったばかりなのに、またですか？』",
    "chat.thanks_what": "📱『え、何がですか？』",
    "chat.thanks_again": "📱『それ、もう聞きましたよ。何回言うんですか』",
    "chat.thanks_not_yet": "📱『……まだ、許したわけじゃないですけど』",
    "chat.thanks_unforgiven": "📱『……許してないですけど。お礼を言われても困ります』",
    "chat.greet_odd_morning": "📱『おはよう……って、もうそんな時間じゃないですよ？』",
    "chat.greet_odd_night": "📱『え、もう寝るんですか？ まだ明るいですよ？』",
    "chat.greet_again": "📱『さっきも言いましたよね？』",
    "chat.stamp_only": "📱『……スタンプだけですか？』",
    "chat.stamp_spam": "📱『スタンプ連打はやめてください……』",
    "chat.after_call": "📱『さっきは電話ありがとうございました。楽しかったです』",
    # 理由・中身を選んだメッセージ (core/msgpick.py)
    "chat.apology_near": "📱『……それもですけど。それだけじゃないです』",
    "chat.apology_unminded": "📱『え、それは気にしてないですよ。大丈夫です』",
    "chat.apology_wrong": "📱『……それ、{fp}じゃないですよね。誰と間違えてるんですか』",
    "chat.thanks_wrong": "📱『……それ、{fp}じゃないですよ。誰かと間違えてませんか』",
    "chat.stamp_heart": "📱『（ハートのスタンプが返ってきた）』",
    "chat.stamp_heart_cold": "📱『……え、ハートですか？』",
    "chat.stamp_sorry_bad": "📱『……スタンプで済ませるんですか』",
    "chat.stamp_thanks": "📱『（「どういたしまして」のスタンプが返ってきた）』",
    "chat.consult_good": "📱『{topic}のことなら、少しわかります。{fp}だったら、まず一つずつ片付けるかな……。また聞かせてください』",
    "chat.consult_off": "📱『{topic}のことは、{fp}にはよくわからないですけど……。話してくれて、うれしいです』",
    "chat.consult_jealous": "📱『……その人と、仲いいんですね。……ふうん』",
    "chat.may_call_ok": "📱『はい、大丈夫ですよ』",
    "chat.may_call_later": "📱『ごめんなさい、今はちょっと……あとでいいですか？』",
    "chat.otsukare": "📱『ありがとうございます。ちょうど終わったところです』",
    "chat.otsukare_odd": "📱『？ ……何がですか？』",
    "chat.you_ok": "📱『……気にしてくれてたんですね。ありがとうございます、少し楽になりました』",
    "chat.you_ok_what": "📱『え、何がですか？ 別に何もないですけど』",
    "chat.take_care": "📱『ありがとうございます。{call}も、気をつけてくださいね』",
    "chat.take_care_odd": "📱『？ 今日は、そんなにでもないですよ？』",
    "chat.take_care_again": "📱『ふふ、さっきも聞きましたよ。大丈夫です』",
    "chat.what_doing": "📱『今ですか？ {doing}ですよ』",
    "chat.what_doing_much": "📱『……なんで、そんなにいちいち聞くんですか？』",
    "chat.who_with": "📱『{where}のときですか？ {who}と一緒でしたよ』",
    "chat.who_with_vague": "📱『え？ ……ちょっと、知り合いとですけど』",
    "chat.who_with_none": "📱『誰とも？ 一人でしたよ』",
    "chat.nudge_ok": "📱『あ、ごめんなさい、今返します』",
    "chat.nudge_bad": "📱『……ちょっと待っててください。急かさないで』",
    "chat.nudge_huh": "📱『え？ 返しましたよね？』",
    "chat.selfie_yes": "📱『もう……しょうがないですね。はい、どうぞ』",
    "chat.selfie_no": "📱『え、自撮りですか？ ……今はちょっと』",
    "chat.selfie_pester": "📱『……さっきも言いましたよね？ しつこいです』",
    "chat.late_night": "📱『……こんな時間に、どうしたんですか？ もう寝ますね』",
    "chat.too_often": "📱『……ちょっと、連絡多くないですか？』",
    "chat.repaid": "📱『あ、確かに受け取りました。わざわざありがとうございます』",
    "chat.money_worry": "📱『……あの、{call}。お金のこと、大丈夫ですか？ 無理してないか、ちょっと心配で』",
    "chat.money_distrust": "📱『……{call}、お金のこと、ちゃんと考えてますか？ ……ちょっと気になってて』",
    "chat.appoint_yes": "📱『{when}、{place}ですね。楽しみにしてます！』",
    "chat.appoint_no": "📱『ごめんなさい、その日はちょっと……』",
    "chat.appoint_busy": "📱『その時間は予定があって……ごめんなさい』",
    "chat.appoint_no_busy": "📱『ごめんなさい、その日はやることが詰まっていて……』",
    "chat.appoint_no_friends": "📱『その日は友達と約束があって……ごめんなさい』",
    "chat.appoint_no_hot": "📱『{when}、すごく暑くなるみたいで……{place}はちょっと、ごめんなさい』",
    "chat.appoint_no_cold": "📱『{when}はかなり冷えるみたいで……外はちょっと厳しいです。ごめんなさい』",
    "chat.appoint_plan": "📱『その時間は{who}と約束があって……ごめんなさい』",
    "chat.wave_busy": "📱『最近ちょっと忙しくて、返事が遅くなったらごめんなさい』",
    "chat.wave_hooked": "📱『最近はまっていることがあって、気づくと夜中なんです』",
    "chat.wave_social": "📱『最近、友達と出かけることが多くて。毎週何かある感じです』",
    "chat.wave_down": "📱『……最近ちょっと、気分が上がらなくて。たいしたことじゃないんですけど』",
    "chat.wave_free": "📱『最近けっこう暇なんです。何かいいことないかなって』",
    # 知り合いと会ったあとの話 (core/circle.py. メッセージに添える / 対面の話に足すときは 📱 と『』を外す)
    "chat.circle_told": "📱『そういえば{when}、{who}と{did}んです。楽しかったですよ』",
    "chat.circle_told_uneasy": "📱『そういえば{when}、{who}と{did}んですけど……ちょっと気疲れしました』",
    # 付き合ってる人いるの？ (core/manners.py. 答えは画面に事実として出さない: 言ったことだけ)
    "chat.ask_single_no": "📱『え、いませんよ？ ……急にどうしたんですか』",
    "chat.ask_single_yes": "📱『……実は、いるんです。最近付き合い始めた人が。言ってなかったですね』",
    "chat.ask_single_vague": "📱『さあ、どうでしょう。……それ、聞きます？』",
    "chat.ask_single_bad": "📱『……そういうこと、いきなり聞くものじゃないと思います』",
    "chat.ask_single_much": "📱『……前にも聞きましたよね。なんでそんなに気にするんですか』",
    "chat.appoint_invite": "📱『{call}、{when}、{place}に行きませんか？』",
    "chat.appoint_withdraw": "📱『さっきの、やっぱり大丈夫です。忙しいですよね。また今度にしましょう』",
    "chat.free_ask": "📱『最近、なかなか予定が合わないですね。{call}って、いつなら空いてることが多いですか？』",
    "chat.free_told": "📱『分かりました。覚えておきますね』",
    "chat.free_told_asked": "📱『教えてくれてありがとうございます。じゃあ、次はそのあたりで誘いますね』",
    "chat.appoint_invite_myhome": "📱『{call}、{when}、うちに遊びに来ませんか？』",
    "chat.appoint_invite_yourhome": "📱『{call}、{when}、そっちに遊びに行ってもいいですか？』",
    "chat.appoint_invite_now": "📱『{call}、いま暇だったりします？ よかったら、これから{place}に行きませんか？』",
    "chat.appoint_invite_now_myhome": "📱『{call}、いま何してます？ よかったら、これからうちに来ませんか？』",
    "chat.help_yes": "📱『{when}ですね、{what}。いいですよ、手伝いに行きます』",
    "chat.help_no": "📱『ごめんなさい、{what}はちょっと……。ほかの人に頼めませんか？』",
    "chat.help_busy": "📱『その時間は予定があって……ごめんなさい、{what}は手伝えそうにないです』",
    "chat.help_counter": "📱『その時間はちょっと……。{when}なら、{what}手伝えますけど』",
    "chat.help_iou_remind": "📱『そういえば{call}、この前の{what}のおごり、まだですよね？』",
    "chat.care_call": "📱『{call}……ごめんなさい、風邪ひいちゃったみたいで……。もし大丈夫なら、来てもらえたりしますか？』",
    "chat.care_call_want": "📱『{call}……風邪ひいちゃって。もし来られたら、{items}を買ってきてもらえませんか……？』",
    "chat.appoint_invite_now_yourhome": "📱『{call}、いま近くにいるんですけど……ちょっと寄ってもいいですか？』",
    "chat.appoint_counter": "📱『その時間はちょっと……。{when}なら、{place}行けますけど、どうですか？』",
    "chat.appoint_cancel": "📱『ごめんなさい、ちょっと体調を崩しちゃって……今日の約束、また今度にしてもらえますか』",
    "chat.appoint_sorry": "📱『今日は本当にごめんなさい……行けなくて』",
    "chat.appoint_missed": "📱『……今日、どうしたんですか？ ずっと待ってたんですけど』",
    "chat.visit_now_yes": "📱『今からですか？ いいですよ。待ってますね』",
    "chat.visit_now_no": "📱『ごめんなさい、今日は部屋が散らかってて……また今度にしてもらえますか？』",
    "chat.visit_now_out": "📱『ごめんなさい、いま出かけてて家にいないんです』",
    "chat.visit_now_busy": "📱『ごめんなさい、いまちょっと手が離せなくて……』",
    "chat.visit_now_late": "📱『もう遅いので、今日はやめておきましょう？』",
    "chat.visit_now_unwell": "📱『ごめんなさい、今日はちょっと体調がよくなくて……』",
    "chat.visit_now_stale": "📱『ごめんなさい、いま気づきました……。今日はもう、ちょっと』",
    "chat.visit_now_missed": "📱『……来るって言ってたのに、どうしたんですか？ 待ってたんですけど』",
    "chat.come_now_yes": "📱『いいですよ。支度してから行くので、{min}分くらいで着くと思います』",
    "chat.come_now_no": "📱『ごめんなさい、今日はちょっと……また今度誘ってください』",
    "chat.come_now_out": "📱『ごめんなさい、いま出かけてて、すぐには行けないんです』",
    "chat.come_now_busy": "📱『ごめんなさい、いまちょっと手が離せなくて……』",
    "chat.come_now_late": "📱『もう遅いので、今日はやめておきます』",
    "chat.come_now_unwell": "📱『ごめんなさい、今日はちょっと体調がよくなくて……』",
    "chat.come_now_stale": "📱『ごめんなさい、いま気づきました……。今日はもう、ちょっと』",
    "chat.come_now_missed": "📱『……行ったんですけど、いなかったですよね？ 来てって言ってたのに』",
    "chat.favor_ask_move": "📱『{call}、お願いがあって……{when}に引っ越しなんですけど、手伝ってもらえませんか？ その日しか無理で……』",
    "chat.favor_ask_offer": "📱『{call}、{what}をお願いできませんか？ {when}はどうでしょう』",
    "chat.favor_ask_when": "📱『{call}、{what}をお願いしたいんですけど……いつなら空いてますか？』",
    "chat.favor_ask_plants": "📱『{from}から{to}まで家を空けるので、そのあいだに植木の水やりをお願いできませんか？ 鍵は預けますね』",
    "chat.favor_yes": "📱『助かります！ じゃあ{when}にお願いします』",
    "chat.favor_busy": "📱『ごめんなさい、その時間はちょっと……』",
    "chat.favor_counter": "📱『その時間はちょっと……{when}ならどうですか？』",
    "chat.favor_lapsed": "📱『{what}のこと、ほかの人に頼んだら片付きました。気にしないでくださいね』",
    "chat.favor_missed": "📱『……今日、来てくれると思って待ってたんですけど』",
    "chat.favor_plants_dead": "📱『……帰ったら、植木が枯れてました』",
    "chat.favor_plants_thanks": "📱『ただいま戻りました。植木、元気でした！ 水やり、ありがとうございました』",
    "chat.favor_resched": "📱『ごめんなさい、{what}の日、{when}にずらしてもらえませんか？』",
    "chat.favor_cancel": "📱『ごめんなさい、{what}は取りやめになりました。せっかくだったのに……』",
    "chat.want_space": "📱『ごめんなさい、今日はちょっと一人でいたい気分で……。また連絡しますね』",
    "chat.own_time": "📱『ふふ、うれしいです。でも、たまには{call}も自分の時間を大事にしてくださいね』",
    "chat.appoint_rearranged": "📱『その日、予定があったんですけど、ずらしました。{when}、{place}で大丈夫です！』",
    "chat.appoint_move_mine": "📱『ごめんなさい、その日やっぱり都合が悪くなっちゃって……{when}にしてもらえませんか？』",
    "chat.req_money_again": "またお願いしてもいいですか……？ 今月も、ちょっと足りなくて",
    "chat.appoint_change_fine": "📱『{when}、{place}ですね。大丈夫ですよ』",
    "chat.appoint_change_glad": "📱『{place}になるんですか？ うれしいです。{when}ですね』",
    "chat.appoint_change_sad": "📱『そうですか……楽しみにしてたんですけど。じゃあ、{when}に』",
    "chat.appoint_change_sour": "📱『……そうですか。わかりました、{when}で』",
    "chat.appoint_change_sour_late": "📱『今になってですか……。わかりました、{when}で』",
    "chat.appoint_change_sour_again": "📱『また変更ですか……。わかりました、{when}で』",
    "chat.appoint_change_keep_want": "📱『……できれば、最初の{when}のままがいいです』",
    "chat.appoint_change_keep_busy": "📱『ごめんなさい、その時間は予定があって……。{when}のままじゃだめですか？』",
    "chat.appoint_change_counter": "📱『その時間は予定があって……。{when}なら大丈夫ですけど、どうですか？』",
    "chat.appoint_change_others": "📱『そうですか……。じゃあ、{what}はほかの人に頼んでみますね』",
    "chat.appoint_change_gone": "📱『あ、その約束のこと……。もう、なしになってますよね』",
    "chat.appoint_cancel_fine": "📱『わかりました。また今度にしましょう』",
    "chat.appoint_late_fine": "📱『わかりました。気をつけて来てくださいね』",
    "chat.appoint_late_sad": "📱『そうですか……。じゃあ、待ってますね』",
    "chat.appoint_late_sour": "📱『……わかりました。待ってます』",
    "chat.appoint_late_also": "📱『あ、ちょうどよかった。{fp}も少し遅れそうだったんです』",
    "chat.appoint_late_adjust": "📱『わかりました。じゃあ{fp}も、ゆっくり向かいますね』",
    "chat.appoint_late_gone": "📱『あ、今見ました。もう大丈夫ですよ』",
    # 相手が遅れる: 自分から連絡してくる / 「今どこ？」への返事 (core/appoint.py)
    "chat.appoint_her_late": "📱『ごめんなさい、{min}分くらい遅れそうです。先に着いたら、待っていてもらえますか』",
    "chat.appoint_her_late_traffic": "📱『ごめんなさい、電車が遅れてて……。{min}分くらい遅れそうです』",
    "chat.appoint_her_late_oversleep": "📱『ごめんなさい、寝過ごしました……！ 急いで向かいます。{min}分くらい遅れます』",
    "chat.appoint_her_near": "📱『もうすぐ着きます。お待たせしてごめんなさい』",
    "chat.appoint_her_early": "📱『早く着いちゃいました。{place}にいるので、ゆっくり来てくださいね』",
    "chat.appoint_drop_work": "📱『ごめんなさい、急に仕事が入ってしまって……今日は行けそうにないです』",
    "chat.appoint_drop_urgent": "📱『ごめんなさい、急な用事ができてしまって……今日の約束、行けなくなりました』",
    "chat.appoint_drop_family": "📱『ごめんなさい、家のことでちょっとバタバタしてて……今日は行けそうにないです』",
    "chat.appoint_drop_mood": "📱『ごめんなさい、正直に言うと、今日はちょっと出かける気分になれなくて……。また今度にしてもらえますか』",
    "chat.appoint_drop_weather": "📱『ごめんなさい、この天気だと{place}はちょっと……。今日はやめておきませんか』",
    "chat.appoint_drop_alt": "📱『代わりに、{when}はどうですか？』",
    "chat.appoint_chg_time": "📱『ごめんなさい、ちょっと用事が入ってしまって……。{when}にずらしてもらってもいいですか？』",
    "chat.appoint_chg_place": "📱『この前の約束なんですけど、{place}にしませんか？ ちょっと行ってみたくなって』",
    "chat.appoint_chg_place_weather": "📱『その日、天気が悪そうなので……{place}に変えませんか？』",
    "chat.appoint_chg_do": "📱『この前の約束、{what}にしてもいいですか？ なんだかそういう気分で』",
    "chat.appoint_chg_keep": "📱『わかりました。じゃあ、そのままで行きますね』",
    "chat.appoint_chg_grudge": "📱『……そうですか。わかりました、もとのままで』",
    "chat.appoint_chg_drop": "📱『そうですか……。じゃあ、今回はやめておきます。ごめんなさい』",
    "chat.appoint_where_soon": "📱『これから出るところです。時間には間に合いますよ』",
    "chat.appoint_where_coming": "📱『今向かってます。あと{min}分くらいで着きます』",
    "chat.appoint_where_coming_late": "📱『ごめんなさい、今向かってます。あと{min}分くらいかかりそうです』",
    "chat.appoint_where_notyet": "📱『ごめんなさい、まだ家なんです。今から出るので、{min}分くらい遅れます』",
    "chat.appoint_where_here": "📱『もう{place}に着いてますよ。待ってますね』",
    "chat.appoint_where_cant": "📱『あっ……ごめんなさい、今日は行けなくなってしまって。連絡もしないで、本当にごめんなさい』",
    "chat.appoint_where_much": "📱『さっきも言いましたけど、ちゃんと向かってますから』",
    "chat.appoint_where_gone": "📱『あ、今見ました。もう大丈夫ですよ』",
    "chat.appoint_cancel_sad": "📱『そうですか……。楽しみにしてたんですけど。また今度ですね』",
    "chat.appoint_cancel_sour": "📱『……そうですか。わかりました』",
    "chat.appoint_cancel_sour_late": "📱『今になってですか……。……わかりました』",
    "chat.appoint_cancel_sour_again": "📱『また、ですか。……わかりました』",
    "chat.appoint_cancel_hurt": "📱『……そうですか。もういいです』",
    "chat.appoint_cancel_favor": "📱『そうですか……。じゃあ、{what}はほかの人に頼んでみます』",
    "chat.appoint_cancel_favor_sour": "📱『……当てにしてたんですけど。わかりました、ほかの人に頼みます』",
}
# 何もないときの共通の言い方 (性格プリセットに chat.ask_how_nothing が無ければ, ここから選ぶ)
NOTHING = ("特に変わりないですよ。", "相変わらずです。", "まあ、ぼちぼちです。")
SCENE_LABEL = {"greet_morning": "おはよう", "greet_night": "おやすみ", "thanks": "お礼", "apology": "謝罪 (理由を知っている)",
               "apology_confused": "謝罪 (理由がわからない)", "smalltalk": "話したい (ふつうに乗ってくれた)", "smalltalk_hit": "話したい (弾んだ. 相手が話してくれる)",
               "smalltalk_flat": "話したい (乗らない. 浅い仲: 取り繕った一言)",
               "smalltalk_flat_close": "話したい (乗らない. 近い仲: はっきり断る)",
               "forgot": "返し忘れていた (数時間後. 本来の返事の前に付く)", "ask_how": "近況 ({news} に下の 2 つのどちらか)",
               "ask_how_news": "近況の中身: 出来事があったとき ({tell} に出来事. 一文のかけら)",
               "ask_how_nothing": "近況の中身: 特に何もないとき (一文のかけら)",
               "consult": "相談", "tease": "からかい (笑ってくれた)", "tease_hurt": "からかい (傷ついた)", "flirt": "甘える (応えてくれた)",
               "flirt_cold": "甘える (引かれた)", "invite_yes": "会おう (応じた)", "invite_no": "会おう (断った)", "invite_again": "会おう (もう応じている話をまた)", "photo": "写真",
               "stamp": "スタンプ",
               "apology_half": "謝罪 (半分だけ許す. 理由は弱まるが残る)", "apology_deeds": "謝罪 (謝るなら態度で)",
               "apology_refuse": "謝罪 (受け付けない)", "apology_late": "謝罪 (日が経ってから. 今さら？)",
               "apology_enough": "謝罪 (続けて謝られて. もういいって)", "apology_irritated": "謝罪 (さらに続けて. 苛立つ)",
               "too_often_again": "謝ったばかりなのに, また連絡しすぎ",
               "thanks_what": "お礼 (心当たりがない)", "thanks_again": "お礼 (同じことに何度も)",
               "thanks_not_yet": "謝ったあとのお礼 (半分だけ許した. まだ許したわけじゃない)",
               "thanks_unforgiven": "謝ったあとのお礼 (許していない. 態度で・受け付けない)",
               "greet_odd_morning": "おはよう (昼・夜に)", "greet_odd_night": "おやすみ (朝・昼に)",
               "greet_again": "あいさつ (同じ朝・夜の 2 回目)", "stamp_only": "メッセージにスタンプだけで返された",
               "stamp_spam": "スタンプを続けて送られた",
               "apology_near": "謝られた (近いことを。それもだけど)", "apology_unminded": "謝られた (気にしていないことを)",
               "apology_wrong": "謝られた (ほかの人とのことを。人違い)", "thanks_wrong": "お礼 (ほかの人がしてくれたことを。人違い)",
               "stamp_heart": "ハートのスタンプ (うれしい)", "stamp_heart_cold": "ハートのスタンプ (浅い仲で、なれなれしい)",
               "stamp_sorry_bad": "ごめんのスタンプ (本当に怒っているとき)", "stamp_thanks": "ありがとうのスタンプ (心当たりあり)",
               "consult_good": "相談 (頼りになる返事。{topic} に中身)", "consult_off": "相談 (よくわからない。{topic} に中身)",
               "consult_jealous": "相談 (ほかの人との仲。嫉妬)", "after_call": "電話のあとのひとこと (楽しかった)", "may_call_ok": "今いい？ (いいよ)", "may_call_later": "今いい？ (あとで)",
               "otsukare": "お疲れさま (ちょうど終わった頃)", "otsukare_odd": "お疲れさま (的外れな時間)",
               "you_ok": "大丈夫？ (体調・落ち込みを知っていて)", "you_ok_what": "大丈夫？ (心当たりがない)",
               "take_care": "気をつけてね (極端に暑い・寒い日)", "take_care_odd": "気をつけてね (ふつうの日)",
               "take_care_again": "気をつけてね (同じ日の 2 通目)",
               "what_doing": "今何してる？ ({doing} に今していること)", "what_doing_much": "今何してる？ / 誰といたの？ (聞きすぎ. 束縛っぽい)",
               "who_with": "誰といたの？ (正直に. {who} に 職場の人・友達・名前, {where} にそのときの場面)",
               "who_with_vague": "誰といたの？ (はぐらかす)", "who_with_none": "誰といたの？ (一人だった)",
               "nudge_ok": "返事まだ？ (急ぎの話で. 多少許される)", "nudge_bad": "返事まだ？ (急かされて嫌がる)",
               "nudge_huh": "返事まだ？ (もう返している)",
               "want_space": "連絡が続いて, 一人でいたいと距離を置く (依存度が低い)",
               "own_time": "連絡が続いて, あなたの時間も大事にしてと気づかう (献身的で依存度が低い)",
               "appoint_rearranged": "約束の誘い (自分の予定をずらして合わせた. {when} {place})",
               "appoint_move_mine": "約束した日を, 自分の都合で動かしたいと言ってくる (自分優先. {when})",
               "req_money_again": "（そばで）お金のおねだり. しょっちゅう頼んでいるとき (自分優先. 文頭の 📱 なし)",
               "selfie_yes": "自撮り送って (送ってくれた. 自撮りが添えられる)",
               "selfie_no": "自撮り送って (断られた)", "selfie_pester": "自撮り送って (続けて頼みすぎ)", "late_night": "夜中のメッセージ", "too_often": "連絡しすぎ",
               "too_often_mild": "連絡しすぎ (好感度は下がらない. セリフは too_often と同じ)",
               "repaid": "借りたお金を返した (一緒にいればその場で)", "money_worry": "返済が遅くて心配する (一緒にいればその場で)",
               "money_distrust": "返済が遅くて不信感を持つ (一緒にいればその場で)",
               "appoint_yes": "約束の誘い (応じた. {when} {place})", "appoint_no": "約束の誘い (断った)",
               "appoint_busy": "約束の誘い (その時間は予定がある)",
               "appoint_no_busy": "約束の誘い (断った. 忙しい時期で, やることが詰まっている)",
               "appoint_no_friends": "約束の誘い (断った. その日に知り合いと会う予定がある. 時期しだいで言う)",
               "appoint_no_hot": "約束の誘い (断った. その日は暑く, 屋外の行き先は気が進まない. {when} {place})",
               "appoint_no_cold": "約束の誘い (断った. その日は寒く, 屋外の行き先は気が進まない. {when} {place})",
               "appoint_plan": "約束の誘い (その時間に知り合いと会う予定がある. {who} は 友達の佐藤さん / 職場の佐藤さん / 上司の佐藤さん / 母 など)",
               "wave_busy": "相手から送るメッセージに添える近況 (忙しい時期. 文頭の 📱 と『』は外して添える)",
               "wave_hooked": "相手から送るメッセージに添える近況 (何かにはまっている時期)",
               "wave_social": "相手から送るメッセージに添える近況 (人付き合いが多い時期)",
               "wave_down": "相手から送るメッセージに添える近況 (落ち込んでいる時期)",
               "wave_free": "相手から送るメッセージに添える近況 (暇な時期)",
               "circle_told": "知り合いと会ったことを話す (親しい・ふつうの人. {when} 昨日 / 今日 / さっき, {who} 友達の佐藤さん など, {did} ご飯に行った など. 文頭の 📱 と『』は外して添える)",
               "circle_told_uneasy": "知り合いと会ったことを話す (苦手な人. 置き換えは circle_told と同じ)",
               "ask_single_no": "付き合ってる人いるの？ (いない. 正直に / 隠している付き合いなら, うそ)",
               "ask_single_yes": "付き合ってる人いるの？ (いる. 正直に言う. core/circle.py 段 4)", "ask_single_vague": "付き合ってる人いるの？ (はぐらかす)",
               "ask_single_bad": "付き合ってる人いるの？ (聞き方・仲で気分を害した)", "ask_single_much": "付き合ってる人いるの？ (何度も聞かれた)", "appoint_invite": "相手から約束に誘う ({when} {place})", "appoint_withdraw": "相手が誘いの返事を待てずに引っ込める (やっぱりいい)",
               "appoint_invite_myhome": "相手から自分の家に呼ぶ ({when})", "appoint_invite_yourhome": "相手からあなたの家に行きたいと誘う ({when})",
               "appoint_invite_now": "相手から急に誘う (これから {place})", "appoint_invite_now_myhome": "相手から急に自分の家に呼ぶ (これから)",
               "appoint_invite_now_yourhome": "相手から急にあなたの家に寄りたいと言う (近くにいる)",
               "help_yes": "あなたが頼んだ手伝いを受ける ({when} {what})", "help_no": "あなたが頼んだ手伝いを断る ({what})",
               "help_busy": "あなたが頼んだ手伝い, その時間は予定がある ({what})", "help_counter": "あなたが頼んだ手伝い, 別の日時なら ({when} {what})",
               "help_iou_remind": "手伝ったお礼のおごりを催促する ({what})",
               "care_call": "風邪で寝込んで, 看病に来てほしいと頼む", "care_call_want": "風邪で寝込んで, 品物 ({items}) を買ってきてほしいと頼む",
               "appoint_counter": "約束のやりとりで, 相手が別の日時を返す ({when} {place})",
               "appoint_cancel": "約束の当日, 体調を崩してキャンセル", "appoint_sorry": "約束をすっぽかしたあとで謝る",
               "appoint_missed": "あなたが約束をすっぽかした",
               "visit_now_yes": "今から家に行っていい？ (いいよ. 待っている)", "visit_now_no": "今から家に行っていい？ (断る. 部屋が散らかっている・気が乗らない)",
               "visit_now_out": "今から家に行っていい？ (いま出先で家にいない)", "visit_now_busy": "今から家に行っていい？ (手が離せない)",
               "visit_now_late": "今から家に行っていい？ (もう遅い・寝ていた)", "visit_now_unwell": "今から家に行っていい？ (体調がよくない)",
               "visit_now_stale": "今から家に行っていい？ (読むのが遅れた. もう今からではない)",
               "visit_now_missed": "今から家に行っていい？ に いいと言ったのに, あなたが来なかった",
               "come_now_yes": "今からうちに来ない？ (行く. {min} は着くまでのおよその分)", "come_now_no": "今からうちに来ない？ (断る. 気が乗らない)",
               "come_now_out": "今からうちに来ない？ (いま出先ですぐには行けない)", "come_now_busy": "今からうちに来ない？ (手が離せない)",
               "come_now_late": "今からうちに来ない？ (もう遅い・寝ていた)", "come_now_unwell": "今からうちに来ない？ (体調がよくない)",
               "come_now_stale": "今からうちに来ない？ (読むのが遅れた. もう今からではない)",
               "come_now_missed": "今からうちに来ない？ で行ったのに, あなたが家にいなかった",
               "favor_ask_move": "頼まれごと: 引っ越しの手伝い ({when} その日しか無理)", "favor_ask_offer": "頼まれごと: 日時の案つき ({what} {when})",
               "favor_ask_when": "頼まれごと: いつなら空いているか聞く ({what})", "favor_ask_plants": "頼まれごと: 留守中の植木の水やり ({from}〜{to})",
               "favor_yes": "頼まれごとの日時を返した / 受けてくれた ({when})", "favor_busy": "頼まれごとの日時を返した / その時間は無理",
               "favor_counter": "頼まれごとの日時を返した / 別の日時を返してくる ({when})",
               "favor_lapsed": "頼まれごとの返事を放っておいた / ほかの人に頼んで済んだ ({what})",
               "favor_missed": "頼まれごとの約束をすっぽかした", "favor_plants_dead": "植木の水やりに行かず, 枯れていた",
               "favor_plants_thanks": "留守中の植木の水やりをした / 帰ってきてからのお礼",
               "favor_resched": "相手の都合で, 頼まれごとの日をずらしたい ({what} {when})", "favor_cancel": "相手の都合で, 頼まれごとが取りやめ ({what})",
               "appoint_change_fine": "約束を変えたい (すんなり応じた. {when} {place} は新しい日時・場所)",
               "appoint_change_glad": "約束を変えたい (変え方がうれしい: 好きな所へ・早く会える)",
               "appoint_change_sad": "約束を変えたい (応じたが, 少し残念)",
               "appoint_change_sour": "約束を変えたい (応じたが, 引っかかる)",
               "appoint_change_sour_late": "約束を変えたい (応じたが, 間際なので引っかかる)",
               "appoint_change_sour_again": "約束を変えたい (応じたが, 何度も変えられて引っかかる)",
               "appoint_change_keep_want": "約束を変えたい (応じない. もとの {when} のままがいい)",
               "appoint_change_keep_busy": "約束を変えたい (その時間は予定がある. もとの {when} のまま)",
               "appoint_change_counter": "約束を変えたい (その時間は予定がある. 別の {when} を返す)",
               "appoint_change_others": "頼まれごとの日を変えたい (それならほかの人に頼む. 取りやめ)",
               "appoint_change_gone": "約束を変えたい (返事を読んだときには, もう約束がなくなっていた)",
               "appoint_cancel_fine": "約束を取りやめたい (すんなり)",
               "appoint_cancel_sad": "約束を取りやめたい (残念がる)",
               "appoint_cancel_sour": "約束を取りやめたい (引っかかる)",
               "appoint_cancel_sour_late": "約束を取りやめたい (間際なので引っかかる)",
               "appoint_cancel_sour_again": "約束を取りやめたい (何度も取りやめられて引っかかる)",
               "appoint_cancel_hurt": "約束を取りやめたい (傷ついた)",
               "appoint_cancel_favor": "頼まれごとを取りやめたい (ほかの人に頼む)",
               "appoint_cancel_favor_sour": "頼まれごとを取りやめたい (当てにしていたので引っかかる)",
               "appoint_late_fine": "約束に遅れると伝えた (すんなり. {min} は遅れる分)",
               "appoint_late_sad": "約束に遅れると伝えた (少し残念)",
               "appoint_late_sour": "約束に遅れると伝えた (引っかかる)",
               "appoint_late_also": "約束に遅れると伝えた (相手もちょうど遅れそうだった)",
               "appoint_late_adjust": "約束に遅れると伝えた (まだ出ていないので, 合わせてゆっくり向かう)",
               "appoint_late_gone": "約束に遅れると伝えた (読んだときには, もう会えていた・約束がなくなっていた)",
               "appoint_her_late": "相手が約束に遅れそうで, 自分から連絡してきた ({min} は遅れる見込み)",
               "appoint_her_late_traffic": "相手が約束に遅れそうで連絡してきた: 電車・道の遅れ (向かう途中で. {min} は遅れる見込み)",
               "appoint_her_late_oversleep": "相手が約束に遅れそうで連絡してきた: 寝坊 (起きてすぐ. {min} は遅れる見込み)",
               "appoint_her_near": "遅れている相手が, 着く直前に連絡してきた",
               "appoint_her_early": "相手が約束より早く着いて, 待っていると連絡してきた ({place} は約束の場所)",
               "appoint_drop_work": "約束の直前の取りやめ: 仕事が入った",
               "appoint_drop_urgent": "約束の直前の取りやめ: 急な用事 (気分が乗らないのを, こう言うことも)",
               "appoint_drop_family": "約束の直前の取りやめ: 家族のこと",
               "appoint_drop_mood": "約束の直前の取りやめ: 気分が乗らない (正直に言う)",
               "appoint_drop_weather": "約束の直前の取りやめ: 暑さ・寒さ・天気 ({place} は約束の場所)",
               "appoint_drop_alt": "直前に取りやめたあと, 代わりの日を出す ({when})",
               "appoint_chg_time": "約束を変えたい: 時刻をずらす ({when} は新しい時刻)",
               "appoint_chg_place": "約束を変えたい: 場所を変える ({place} は新しい場所)",
               "appoint_chg_place_weather": "約束を変えたい: 天気・暑さ寒さで屋内に ({place} は新しい場所)",
               "appoint_chg_do": "約束を変えたい: することを変える ({what} は新しくすること)",
               "appoint_chg_keep": "約束を変えたいと言って断られた: もとのままで来る",
               "appoint_chg_grudge": "約束を変えたいと言って断られた: 渋々もとのままで来る",
               "appoint_chg_drop": "約束を変えたいと言って断られた: もとのままでは行けないので, やめる",
               "appoint_where_soon": "今どこ？ (まだ家. これから出る. 時間には間に合う)",
               "appoint_where_coming": "今どこ？ (向かっている. 時間どおり. {min} はあと何分)",
               "appoint_where_coming_late": "今どこ？ (向かっている. 遅れている. {min} はあと何分)",
               "appoint_where_notyet": "今どこ？ (まだ家. 今から出るので遅れる. {min} は遅れる見込み)",
               "appoint_where_here": "今どこ？ (もう約束の {place} に着いている. あなたがまだ)",
               "appoint_where_cant": "今どこ？ (来るつもりがなかった. 聞かれて, 今日は行けないと謝る)",
               "appoint_where_much": "今どこ？ (遅れてもいないのに, 何度も聞かれた)",
               "appoint_where_gone": "今どこ？ (読んだときには, もう会えていた・約束がなくなっていた)",
               "free_ask": "相手から: 誘いが合わないことが続いて, いつなら空いていることが多いかを聞いてくる",
               "free_told": "空いている時間を伝えられた (覚えておく)",
               "free_told_asked": "空いている時間を伝えられた (少し前に自分から聞いていた. 次はそこで誘う)"}
# 相手のメッセージへの返し (core/react.py): 「返す」のまとまりにだけ出す (GROUPS には入れない)
KINDS.update({r[0]: (r[1], r[2], r[3]) for r in react.REACTS})
LINES.update(react.LINES)
SCENE_LABEL.update(react.SCENE_LABEL)


class Chat:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ 記録
    def _path(self, cid):
        return store.wpath("chats", cid + ".json")

    def load(self, cid):
        d = store.load(self._path(cid), None) or {}
        d.setdefault("seen_t", 0)
        d.setdefault("items", [])
        return d

    def save(self, cid, d):
        d["items"] = d["items"][-500:]
        store.save(self._path(cid), d)

    def add(self, cid, who, text, kind=None, t=None, **extra):
        if who == "me":
            self.due(cid, t or time.time())               # 送る前に, もう届いているはずのものを先に (並びが逆にならない)
        d = self.load(cid)
        it = {"t": t or time.time(), "who": who, "kind": kind, "text": text}
        it.update(extra)
        d["items"].append(it)
        d["items"].sort(key=lambda x: x["t"])
        if who == "me":
            d["seen_t"] = max(d["seen_t"], it["t"])        # 自分で送った時点までは, 読んだことに
        self.save(cid, d)
        if who == "her":
            self.app.remote.note(cid, it)                   # いま届いたもの (スマホの通知・取り寄せ. core/remote.py)
        return it

    def later(self, cid, who, text, t, now, kind=None, **extra):
        """t に届くもの. 先の時刻のまま items に入れると, 届く前に見えて, あいだに送ったものと並びが逆になる.
        t が来るまでは置き場 (later) に置き, due で届ける. もう過ぎていれば, すぐ add."""
        if t <= now:
            return self.add(cid, who, text, kind=kind, t=t, **extra)
        d = self.load(cid)
        it = {"t": t, "who": who, "kind": kind, "text": text}
        it.update(extra)
        d.setdefault("later", []).append(it)
        self.save(cid, d)
        return None

    def due(self, cid, now):
        """置き場のうち, 時刻が来たものを届ける. 届けた数."""
        d = self.load(cid)
        ls = d.get("later") or []
        go = sorted((x for x in ls if x["t"] <= now), key=lambda x: x["t"])
        if not go:
            return 0
        d["later"] = [x for x in ls if x["t"] > now]
        self.save(cid, d)
        for x in go:
            x = dict(x)
            self.add(cid, x.pop("who"), x.pop("text"), kind=x.pop("kind"), t=x.pop("t"), **x)
        return len(go)

    def ref(self, cid, t, quote=True):
        """t のあなたのメッセージ (相手の返事が, どのメッセージへのものか). quote: 相手が引用を付けたか (マメさしだい.
        付けなければ, 何への返事かは読み取るしかない. 単一の返事には, 付けていても画面には出さない). 無ければ None."""
        if not t:
            return None
        it = next((x for x in reversed(self.load(cid)["items"]) if x.get("who") == "me" and abs(x["t"] - float(t)) < 0.01), None)
        return {"t": it["t"], "q": bool(quote)} if it else None

    def retime_last(self, cid, t, who="her"):
        d = self.load(cid)
        for it in reversed(d["items"]):
            if it["who"] == who:
                it["t"] = t
                break
        d["items"].sort(key=lambda x: x["t"])
        self.save(cid, d)

    def mark_read_by_her(self, cid, t):
        """相手が読んだ (既読が付く)."""
        d = self.load(cid)
        for it in d["items"]:
            if it["who"] == "me" and not it.get("read_t") and it["t"] <= t:
                it["read_t"] = t
        self.save(cid, d)

    def mark_seen(self, cid):
        d = self.load(cid)
        d["seen_t"] = time.time()
        self.save(cid, d)
        return {"ok": True}

    def unread(self, cid, d=None):
        d = d or self.load(cid)
        return sum(1 for it in d["items"] if it["who"] == "her" and it["t"] > d["seen_t"])

    # ------------------------------------------------------------------ 送る
    def send(self, cid, kind, extra=None):
        if self.app.call_now():                   # 電話で話している途中 (S8): 返事も含めて, 切ってから
            raise ValueError(self.app.call_block())
        if self.app.bonds.together(cid):          # そばにいる相手には, メッセージではなく直接 (連絡先にも出ない)
            raise ValueError("%sはそばにいます（「誰かと」から直接話しましょう）" % self.app.chars[cid].get("name", ""))
        if kind not in KINDS:
            raise ValueError("メッセージの種類が違います: %s" % kind)
        if kind == "topic" and not (extra or {}).get("topic"):
            raise ValueError("話題を選んでください")
        if kind == "late":                        # 遅れると伝える: 送った時点で, 相手はその分待つ (返事は読んでから)
            extra = dict(extra or {})
            x = self.app.appoint.tell_late(cid, extra.get("late") or 0, how="msg")
            extra["appoint"] = x["id"]
        if kind == "where_appoint":               # 今どこ？: 待ち合わせの相手に (返事は読んだときの様子で)
            x = self.app.appoint.where_target(cid)
            if not x:
                raise ValueError(self.app.appoint.where_why(cid))
            extra = dict(extra or {}, appoint=x["id"])
        if kind in ("bind_stay", "bind_fun") and not self.app.bind.open_any(self.app.chars[cid], self.app.state(cid), time.time()):
            raise ValueError("いまは返す予定がありません")
        if kind == "ask_single" and not self.app.manners.ask_single_ok(cid):
            raise ValueError("付き合っている相手には聞けません")
        if kind in VM_KINDS and not self.app.visitmark.q_open(self.app.chars[cid], self.app.state(cid), time.time()):
            raise ValueError("いまは聞くことがありません")
        if kind == "ask_home" and not self.app.moving.can_ask(cid):
            raise ValueError("いまは聞くことがありません")
        if kind == "tell_bday" and not self.app.anniv.my_birthday():
            raise ValueError("あなたの誕生日が決まっていません（設定 → あなた）")
        if kind in react.IDS or kind in react.AP_KINDS:
            st = self.app.state(cid)
            ap = st.get("approach") or {}
            if ap and (self.app.presence.find(ap.get("id")) or {}).get("apart"):
                return self.app.answer_approach("reply", cid, choice=kind)     # 相手から来たメッセージへの返事 (以前の 4 択の代わり)
            tg = react.target(self.app, cid, st, time.time()) if kind in react.IDS else None
            if kind in react.IDS and not tg:
                raise ValueError("返す相手のメッセージがありません")
            if tg and kind in react.YN and not (tg.get("stance") or tg.get("yn")):    # 肯定・否定は, 言い分か, はい・いいえの問いかけのあるメッセージにだけ
                raise ValueError("いまのメッセージには、その返し方はできません")
        extra = msgpick.check_extra(self.app, kind, extra, cid)
        if kind == "thanks":                      # 気づかいのメッセージへの返事を待たせたまま「ありがとう」: それが返事 (12/19)
            with self.app.lock:
                st = self.app.state(cid)
                if self.app.presence.thanked_by_msg(self.app.chars[cid], st, extra.get("reason"), time.time()):
                    self.app.save_state(cid)
        return self.app.act("message", cid, opts={"msg_kind": kind, "msg_extra": {k: v for k, v in extra.items() if k != "said" or v != KINDS[kind][2]} or None})

    TALKING_MIN = 30          # 相手からのメッセージがこれ以内なら, やりとりの最中 (夜中でも「こんな時間に」とは言わない)

    def talking(self, cid, sent):
        """sent の時点で, やりとりの最中か (相手から少し前に届いていた. 夜中でも相手が起きて話している)."""
        for it in reversed(self.load(cid)["items"]):
            if it.get("who") == "her" and it.get("t", 0) <= sent + 1:
                return sent - it["t"] <= self.TALKING_MIN * 60
        return False

    # ------------------------------------------------------------------ 返信の中身
    def reply(self, char, st, kind, now, ctx):
        """届いたメッセージを読んで, 返す内容と効果を決める. (場面の鍵, 効果, 置き換え) を返す."""
        app, L = self.app, self.app.life
        p = st["params"]
        cid = char["id"]
        stage = app.bonds.stage(cid)
        extra = {}
        if kind == "repaid":                    # 返したお金の受け取り (効き目は返したときに済んでいる)
            return "repaid", {}, extra
        meta = ctx.get("_meta") or {}
        if kind == "apology":       # 謝るのは, 連絡が多いうちに数えない (連絡しすぎを謝るのも). 許し方は manners
            return app.manners.reply(char, st, kind, now, ctx, meta)
        sent = ctx.get("_sent") or now
        if kind == "thanks" and (ctx.get("_after_apology") and not (st.get("apology_last") or {}).get("grace_used")
                                 or app.manners.thanks_grace(st, sent)):
            # 謝罪の返事のすぐあとのお礼 1 通目: 連絡が多いうちに数えない (心当たりのない謝罪のあとは記録が無い: 落ちていた)
            st.setdefault("apology_last", {})["grace_used"] = True
            st["contacts"] = [x for x in st.get("contacts") or [] if abs(app.bonds.contact_t(x) - sent) > 1e-6]
        elif ctx.get("too_often") and not ctx.get("_voice"):
            if app.manners.again(st, "_too_often", now):      # 謝ったばかりなのに, また連絡しすぎ: ふつうより強く響く
                st["apology_last"]["out_before"] = st["apology_last"].get("out")      # 謝罪の結果 (あとで当て直すとき用)
                st["apology_last"]["out"] = "broken"
                L.add_reason(st, "player", "bad", "謝ったばかりなのに、%sからまた連絡が多い" % app.pronouns(char)[2], now,
                             told=True, delta=-4.0, action="_too_often")
                return "too_often_again", {"mood": -5, "trust": -2, "affection": -1}, extra
            # 連絡が多くて少し疲れた: あなたのせいの理由として覚える (謝れば和らぐ)
            L.add_reason(st, "player", "bad", "%sからの連絡が多くて、少し疲れた" % app.pronouns(char)[2], now, told=True,
                         delta=-2.0, action="_too_often")
            if p.get("affection", 50) < 35:           # 好かれていないと, 好感度まで下がる
                return "too_often", {"mood": -2, "affection": -1}, extra
            return "too_often_mild", {"mood": -2}, extra
        if ctx.get("phase") in ("midnight", "dawn") and kind != "greet_night" and not ctx.get("_voice") and not self.talking(char["id"], sent):
            return "late_night", {"mood": -2, "stress": 2}, extra
        if kind == "topic":                     # 振った話題: 乗るか (好み・飽き・知っているか・機嫌)
            return app.topics.phone_reply(char, st, meta, now)
        if kind in react.IDS:                                   # 相手のメッセージへの返し (送ったときに, 何に返したかを覚えている)
            return react.land(app, char, st, kind, meta, now)
        if app.quarrel.cold_reply(st, kind, now):              # 言い争いのあと: 素っ気ない
            return "fight_cold", {"mood": -0.5}, {}
        if kind in ("ask_bday", "tell_bday", "congrats"):      # 誕生日・おめでとう (送った日で見る)
            return app.anniv.reply(char, st, kind, ctx.get("_sent") or now)
        if kind == "ask_home":                  # 新しい家どこ？ (教える / 濁す / しつこい. core/moving.py. S47)
            if app.moving.knows(cid, st):        # 読むまでに教えてもらっていた: 場所だけ返す
                return "moving.ask_ok", {}, {"place": app.moving.place_text(cid)}
            if not app.moving.can_ask(cid, st):
                return "moving.ask_vague", {}, {}
            return app.moving.asked(char, st, now)
        if kind == "tell_free":                 # 空いている時間 (覚えるのは読んだとき. engine._deliver_due. A60)
            if sent - float(app.regard.habit(char, st).get("free_asked") or 0) < regard_mod.FREE_ASK_REPLY:
                return "free_told_asked", {"mood": 2, "trust": 1}, extra
            return "free_told", {"mood": 0.5}, extra
        if kind in ("tell_plan", "confess_met"):     # X と〇〇してくるね / してた (受け止めは読んだときに決まっている. engine._deliver_due. A75・A116)
            r = meta.get("rv") or {}
            return "rv_" + r.get("key", "ok"), {}, {"who": r.get("who", ""), "what": r.get("what", "")}
        if kind in VM_KINDS:                     # 相手の家の来客のこと (結果は読んだときに決まっている. engine._deliver_due. A85)
            r = meta.get("vm") or {}
            return "vmr_" + r.get("key", "none"), {}, {"who": r.get("who", "")}
        if kind in ("bind_stay", "bind_fun"):    # 行かないでほしい / 楽しんできて (結果は読んだときに決まっている. engine._deliver_due. A77)
            r = meta.get("bd") or {}
            return "bd_" + r.get("key", "late"), {}, {k: r.get(k, "") for k in ("who", "did", "when")}
        space = None if ctx.get("_voice") else self._space(char, st, kind, now, ctx)     # 電話で話している最中 (S84) は見ない
        if space:
            return space, {}, extra
        got = app.manners.reply(char, st, kind, now, ctx, meta)
        if got:
            return got
        if kind == "ask_selfie":
            # 自撮りを頼む: 仲・機嫌・ドキドキ・恥じらい・間柄しだい (必ずではない). 続けて頼むと嫌がられる
            asks = [t for t in st.get("selfie_asks") or [] if now - t < 3 * 3600]
            st["selfie_asks"] = (asks + [now])[-6:]
            if len(asks) >= 2:
                return "selfie_pester", {"mood": -4, "affection": -1}, extra
            chance = 0.15 + (p.get("affection", 40) - 40) / 100.0 + (p.get("mood", 50) - 50) / 150.0 \
                + p.get("heart", 0) / 300.0 - app.wardrobe.modesty(char) / 40.0 + (0.1 if stage in ("visit", "live") else 0.0)
            if random.random() < max(0.03, min(0.85, chance)):
                return "selfie_yes", {"heart": 3, "loneliness": -4}, extra
            return "selfie_no", {"shyness": 3}, extra
        if kind == "consult":
            app.manners.favor(st, "consult", now)          # 相談にのってくれた (お礼の心当たり)
            if meta.get("consult") in msgpick.CONSULT_WORD:
                return self.consult_reply(char, st, meta["consult"], now, extra)
        if kind == "smalltalk":                 # 話したい: 乗ってくるか (会って話すときと同じ判定. core/hima.py)
            res, vals = hima.judge(app, char, st, now)
            sv = {}
            said = hima.settle(app, char, st, res, now, out=sv)
            app.trace.add("msg", "話したい: " + hima.LABEL[res], cid, now, said=said, **vals)
            key = "smalltalk" if res == "ok" else "smalltalk_" + res
            if res == "flat" and hima.close(app, char, st):
                key = "smalltalk_flat_close"
            extra["said"] = said or ""
            if sv.get("stance"):
                extra["stance"] = sv["stance"]          # 口にした好み・意見: トークに残して, 肯定・否定で返せる (core/stance.py)
            return key, dict(hima.EFFECT[res]), extra
        if kind == "ask_how":
            untold = [x for x in L.reasons(st, now) if not x["told"] and x.get("tell")]
            if untold:
                L.mark_told(untold[0])
                app.manners.favor(st, "told", now)
                news = app.persona_text(char, "chat.ask_how_news") or LINES["chat.ask_how_news"]
                extra["news"] = news.replace("{tell}", untold[0]["tell"])
            else:
                extra["news"] = app.persona_text(char, "chat.ask_how_nothing") or random.choice(NOTHING)
            return "ask_how", {"loneliness": -4, "trust": 1}, extra
        # 会話の流れ (1.6.0): 何に続けて送ったか (相手の最後のメッセージの向き) と, いまのノリ.
        # 以前は, 盛り上がっていても沈んだ話のあとでも, からかい・甘え・誘いの通じ方は機嫌と仲だけで決まっていた
        tone = (meta.get("to") or {}).get("tone")
        lv = nori.level(st, now)
        lv = 0.5 if lv is None else lv
        if kind == "tease":
            ch = 0.7 + 0.5 * (lv - 0.5) + (0.1 if tone in ("happy", "bored") else 0.0)
            if tone in ("down", "upset", "lonely"):          # 沈んだ話・不満・寂しい のあとにからかう: 流された
                ch *= 0.3
            if p.get("affection", 0) >= 55 and p.get("mood", 50) >= 50 and random.random() < ch:
                return "tease", {"heart": 3, "mood": 2, "boredom": -4}, extra
            return "tease_hurt", {"mood": -4, "trust": -1}, extra
        if kind == "flirt":
            if tone == "upset":                                # 不満を言われたあとに甘えて, ごまかす
                return "flirt_cold", {"shyness": 2, "affection": -2, "trust": -1}, extra
            close = stage in ("visit", "live") or p.get("affection", 0) >= 70
            warm = p.get("affection", 0) >= 60 and lv >= 0.75 and tone not in ("down", "notice")     # 盛り上がっているなら, 少し手前でも
            if close or warm:
                return "flirt", {"heart": 6, "affection": 2, "loneliness": -6}, extra
            return "flirt_cold", {"shyness": 5, "affection": -2, "trust": -1}, extra
        if kind == "invite":
            if st.get("date_promise", 0) > now:               # 「会おう」にもう応じている: 改めて聞かれても, その話の続き
                return "invite_again", {}, extra
            ok = p.get("affection", 0) >= float(app.bonds.cfg()["meet_min_affection"]) and p.get("mood", 50) >= 40 \
                and random.random() < (0.75 + (0.1 if tone in ("happy", "bored", "lonely") and lv >= 0.5 else 0.0)
                                       - (0.25 if tone == "upset" else 0.0))     # 楽しい話・寂しいのあとの「会おうよ」は乗りやすい
            if ok:
                st["date_promise"] = now + 12 * 3600
                app.manners.favor(st, "invite", now)          # 誘いに乗ってくれた (お礼の心当たり)
                return "invite_yes", {"heart": 3, "mood": 3}, extra
            return "invite_no", {}, extra
        eff = {"greet_morning": {"loneliness": -3, "mood": 1}, "greet_night": {"loneliness": -3, "mood": 1},
               "thanks": {"mood": 3, "trust": 1},
               "consult": {"trust": 2, "affection": 1}, "photo": {"mood": 2, "loneliness": -3},
               "stamp": {"loneliness": -2}}.get(kind, {})
        return kind, eff, extra

    def consult_reply(self, char, st, tp, now, extra):
        """相談の中身しだいの返事: 性格に合う中身ほど頼りになる返事 (世話焼きなら体調・暮らし, 貯める人ならお金 など).
        ほかの人との仲の相談は, 嫉妬しやすい相手だと面白くない."""
        tr, p = self.app.traits(char), st["params"]
        extra["topic"] = msgpick.CONSULT_WORD[tp]
        carer, neat = float(tr.get("carer", 0.3)), (float(tr.get("neat", 0)) + 10) / 20.0
        fit = {"health": carer, "house": max(carer, neat), "money": min(1.0, float(tr.get("savings", 1.0)) / 1.6),
               "people": 0.5, "future": 0.45 + (p.get("trust", 50) - 50) / 200.0}.get(tp, 0.45)
        if tp == "people" and p.get("affection", 0) >= 50 \
                and random.random() < 0.5 * max(0.0, min(1.0, (float(tr.get("jealousy", 1.0)) - 0.9) / 0.6)):     # 嫉妬しやすいほど (連続値)
            return "consult_jealous", {"mood": -2, "heart": 1}, extra
        sc = fit + (p.get("trust", 50) - 50) / 200.0 + random.gauss(0, 0.15)
        self.app.trace.add("msg", "相談の中身: %s" % tp, char["id"], now, fit=round(fit, 2), score=round(sc, 2))
        if sc >= 0.65:
            return "consult_good", {"trust": 3, "affection": 1}, extra
        if sc < 0.3:
            return "consult_off", {"trust": 1}, extra
        return "consult", {"trust": 2, "affection": 1}, extra

    def _space(self, char, st, kind, now, ctx):
        """連絡が続いたとき (多すぎるほどではない), 依存度が低い相手は距離を置き, 献身的で依存度が低い相手は気づかう.
        一日に一度まで. 必ずではない."""
        if kind not in ("smalltalk", "what_doing", "ask_how", "stamp", "tease", "flirt", "photo", "otsukare"):
            return None
        dep, dev = ctx.get("dependence", 50), ctx.get("devotion", 50)
        if dep >= 35:
            return None
        day = datetime.fromtimestamp(now).strftime("%Y%m%d")
        if st.get("space_day") == day:
            return None
        tol = self.app.bonds.tolerance(char, char["id"], st, now)
        if ctx.get("contacts_24h", 0) < 0.6 * tol or random.random() >= 0.5:
            return None
        st["space_day"] = day
        return "own_time" if dev >= 65 else "want_space" if dep < 25 else None

    def line(self, char, key, extra):
        app = self.app
        if key.startswith("topic_"):            # 話題への返し: 会って振ったときと同じ性格別のセリフを 📱 で
            return app.topics.phone_line(char, key[6:], extra)
        if key == "fight_cold":
            return app.quarrel.line(char, "cold", phone=True)
        if key.startswith("rv_"):                # お伺いへの返事: 会って伝えたときと同じセリフを 📱 で (A75)
            return "📱『%s』" % app.rivalview.line(char, "rv." + key[3:], extra)
        if key.startswith("vmr_"):               # 来客のことへの答え: 会って聞いたときと同じセリフを 📱 で (A85)
            return "📱『%s』" % app.visitmark.line(char, "vm." + key[4:], "", (extra or {}).get("who", ""))
        if key.startswith("bd_"):                # 行かないでほしい / 楽しんできて への返事: 会って言ったときと同じセリフを 📱 で (A77)
            return "📱『%s』" % app.bind.line(char, "bind." + key[3:], extra)
        if key.startswith("moving."):            # 引っ越し・家の場所 (core/moving.py): 会って話すのと同じセリフを 📱 で
            return "📱『%s』" % app.moving.line(char, key, extra)
        if key in ANNIV_SCENES:                  # 誕生日・記念日: 会ったときと同じセリフを 📱 で
            return app.anniv.line(char, key, extra, phone=True)
        if key == "too_often_mild":              # 好感度が下がらないだけで, 言うことは同じ
            key = "too_often"
        t = None
        if key in ("thanks", "apology") and (extra or {}).get("grp"):     # 何へのお礼・謝罪か (A119): 会ってのセリフを 📱 で
            t = self.grp_line(char, key, extra["grp"])
        t = t or app.persona_text(char, "chat." + key) or LINES["chat." + key]
        if key.startswith("smalltalk") and extra.get("said"):       # 話したい: 弾んで, 好き・苦手が口に出た
            t = t[:-1] + " " + extra["said"] + "』" if t.endswith("』") else t + " " + extra["said"]
        fp, _, call = app.pronouns(char)
        for k, v in dict(extra, fp=fp, call=call, name=char.get("name", "")).items():
            t = t.replace("{%s}" % k, str(v))
        return t

    def grp_line(self, char, key, grp):
        """お礼が届いた・謝罪を許した返事の, 何へのことかのまとまり別 (A119). 会って言われたときのセリフ
        (コマンドの反応 thank.thanks_<grp> / apologize.apology_<grp>) を 📱 で. 無ければ None (今までの返事)."""
        aid, rk = ("thank", "thanks_" + grp) if key == "thanks" else ("apologize", "apology_" + grp)
        t = self.app.persona_text(char, aid + "." + rk)
        if not t:                                          # 共通のセリフ: コマンドの反応の既定の文
            try:
                t = next((r.get("text") for r in self.app.action(aid).get("reactions") or [] if r.get("key") == rk), None)
            except KeyError:
                t = None
        if not t:
            return None
        t = re.sub(r"（[^）]*）", "", t).strip()            # 仕草の書き添えは落とす
        return "📱『%s』" % t if t else None

    # ------------------------------------------------------------------ 一覧・トーク
    def list_view(self):
        """トーク一覧 (連絡先を知っている人). 新しい順."""
        app = self.app
        out = []
        for cid, c in app.chars.items():
            if app.bonds.stage(cid) == "known":
                continue
            self.due(cid, time.time())
            d = self.load(cid)
            last = d["items"][-1] if d["items"] else None
            out.append({"id": cid, "name": c.get("name", ""), "face": self.face(cid), "unread": self.unread(cid, d),
                        "last": last, "together": app.bonds.together(cid),
                        "waiting": bool(app.state(cid).get("msg_pending"))})
        out.sort(key=lambda x: -(x["last"] or {}).get("t", 0))
        return out

    def face(self, cid):
        """顔: 顔だけのアイコンがあればそれ, 無ければログの最新の画像."""
        c = self.app.chars.get(cid) or {}
        if self.app.has_icon(c):
            return c["icon"]
        for e in reversed(self.app.log(cid)):
            if e.get("image"):
                return e["image"]
        return None

    def thread(self, cid):
        app = self.app
        self.due(cid, time.time())
        d = self.load(cid)
        st = app.state(cid)
        rg, tg = react.group(app, cid, st, time.time()) if not app.bonds.together(cid) else (None, None)
        late_ok = not app.bonds.together(cid) and bool(app.appoint.late_target(cid))       # 遅れそうな約束があるときだけ「遅れる」
        where_ok = not app.bonds.together(cid) and bool(app.appoint.where_target(cid))     # 待ち合わせの前後だけ「今どこ？」
        home_ok = not app.bonds.together(cid) and app.moving.can_ask(cid)                  # 家の場所を知らないときだけ (S47)
        bind_ok = not app.bonds.together(cid) and app.bind.open_any(app.chars[cid], st, time.time())     # 交友の予定を前もって言われたときだけ (A77)
        vm_ok = not app.bonds.together(cid) and app.visitmark.q_open(app.chars[cid], st, time.time())    # 相手の家の来客のことがあるときだけ (A85)
        single_ok = app.manners.ask_single_ok(cid)                                                       # 付き合っている相手には出さない (F43)
        return {"id": cid, "name": app.chars[cid].get("name", ""), "face": self.face(cid), "items": self.with_photos(cid, d["items"][-200:]),
                "seen_t": d["seen_t"], "waiting": bool(st.get("msg_pending")), "together": app.bonds.together(cid),
                "promise": st.get("date_promise", 0) if st.get("date_promise", 0) > time.time() else 0,
                "appoints": [x for x in app.appoint.view() if x["cid"] == cid],
                "appoint_choices": app.appoint.choices(cid) if app.bonds.stage(cid) in ("contact", "visit") else [],
                "visit_now": {"why": app.appoint.now_why(cid)} if app.bonds.stage(cid) == "visit" else None,     # 今から家に行っていい？ (A25)
                "come_now": {"why": app.appoint.come_why(cid)} if app.bonds.stage(cid) == "visit" else None,     # 今からうちに来ない？
                "call_ask": app.ring.ask_view(st, time.time()),          # 電話していい？ (A23 段 2. core/ring.py)
                "kinds": [{"id": k, "label": v[0], "icon": v[1]} for k, v in KINDS.items()],
                "groups": ([rg] if rg else []) + [{"id": g, "icon": ic, "label": lb, "kinds": [k for k in ks if (k != "late" or late_ok) and (k != "where_appoint" or where_ok)
                                                                                                and (k != "ask_home" or home_ok)
                                                                                                and (k not in ("bind_stay", "bind_fun") or bind_ok)
                                                                                                and (k not in VM_KINDS or vm_ok)
                                                                                                and (k != "ask_single" or single_ok)]}
                                                  for g, ic, lb, ks in GROUPS],
                "late_ok": late_ok,
                "react": {"t": tg["t"]} if rg else None,     # 返していない相手のメッセージ (「返す」のまとまりを出す)
                "pick": {"apology": "quiz", "thanks": "quiz",          # 謝る・お礼は記憶の問い (別の窓. core/memquiz.py)
                         "consult": [{"id": k, "label": w} for k, w, _ in msgpick.CONSULT],
                         "stamp": [{"id": k, "icon": i, "label": w} for k, i, w in msgpick.STAMPS],
                         "late": [{"id": m, "label": "%d分くらい" % m} for m in appoint_mod.LATE_MINS],
                         "tell_free": "free",          # 平日 / 休日 × 朝・昼・夕方・夜 の格子で選ぶ (画面. A60)
                         "tell_plan": app.rivalview.options(cid),
                         "confess_met": app.rivalview.options(cid, past=True)},     # 誰と・何をしていた (まだ言っていない会った日の中身を既定に. A116)     # 誰と・何をしに (約束があればその中身を既定に. A75)
                "actions": self.phone_actions(cid)}

    SELFIE_MARK = "（📷 自撮りが添えられていた）"

    def with_photos(self, cid, items):
        """自撮りが添えられた返事に, 記録 (ログ) の画像を付ける (トークのサムネイル). 返事と記録は同じ時刻に作られる.
        以前の返事にも, 記録に画像があれば付く. photo: {entry, im} (画像がある) / {pending: True} (作っている途中)."""
        app = self.app
        want = [i for i, it in enumerate(items) if it.get("who") == "her" and (it.get("selfie") or self.SELFIE_MARK in (it.get("text") or ""))]
        if not want:
            return items
        log = [e for e in app.log(cid) if e.get("selfie") or self.SELFIE_MARK in (e.get("text") or "")]
        out = list(items)
        for i in want:
            it = items[i]
            e = next((x for x in reversed(log) if abs(float(x.get("t", 0)) - float(it["t"])) < 0.5), None)
            if not e:
                continue
            ims = e.get("images") or []
            im = ims[-1] if ims else ({"path": e["image"], "seed": e.get("seed"), "pos": e.get("pos", ""), "neg": e.get("neg", ""), "t": e["t"]}
                                       if e.get("image") else None)
            j = app.jobs.get(e.get("job") or "")
            pending = bool(j and j.get("status") in ("queued", "running"))      # 再起動で消えたジョブは「生成中」にしない
            if not im and not pending:
                continue
            ent = {k: e.get(k) for k in ("id", "t", "text", "action_name", "icon", "scene")}
            out[i] = dict(it, photo={"entry": ent, "im": im, "pending": pending})
        return out

    def phone_actions(self, cid):
        """スマホからできる, メッセージ以外のこと (電話・「家に行ってもいい？」など. 離れている相手だけ)."""
        app = self.app
        if app.bonds.together(cid) or app.bonds.stage(cid) == "known":
            return []
        av = app.person_view(cid)["available"]
        return [{"id": a["id"], "name": a.get("name", a["id"]), "icon": a.get("icon", ""), "ok": True}
                for a in app.actions if a["id"] in av and av[a["id"]]["ok"] and a["id"] != "message" and a.get("category") in ("連絡", "会う")
                and not (a.get("override") or {}).get("outing") and not a.get("bond", "").endswith(("_start", "_end"))
                and app.bonds.allowed_apart(a, cid) and not app.appoint.needs(a, cid)]

    def unread_total(self):
        return sum(x["unread"] for x in self.list_view())
