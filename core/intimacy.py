"""NSFW モード 段 1 (S101 = A90 段 1): 大人どうしの行為を誘う / 誘われる・断る・迫る・折れる・やめるの代償.

- モード: settings.json の nsfw (既定 false). オフなら, コマンド・働きかけ・行動の一覧・セリフのキー・避妊具の品のどこにも出さない.
- 対象: 年齢が 20 以上と入っているキャラだけ (eligible. 年齢が空なら対象外. posing.adult とは別).
- 個人の値 vals(): キャラ id のくじが主. 性格の traits (modesty・caution・play・pride・carer・approach) は平均を少し寄せるだけ.
  キャラの定義に intim があればそちらで上書き. セーブには持たない (毎回同じに決まる).
  libido (欲求の落ち着く先 0〜100)・open (基本の開放度. wardrobe.bold_need と同じ大胆さの尺度)・cap (慣れ fam の上限)・
  refract (達したあとも続けたい度 0〜1)・invite (自分から誘う度. 0 近くは誘われ待ち)・raw (避妊具なしの中を受ける度. 段 2)・
  casual (付き合う前でも受ける・誘う度)・lead / dom (段 3)・carry (避妊具を自分で持っている見込み)・stress_k (ストレスで乗る / 引く).
- 相手の状態 st["intim"] (初めて使うときに作る. 画面に出さない): want (欲求)・arousal (高まり)・ref_until (戻り)・fam (慣れ)・
  last・n・asks (断りの記録)・pushed (迫って折れなかった. 90 日)・gave_in (折れて受けた. 30 日)・unmet (欲求不満)・
  stops (やめた記録)・you_no (あなたが相手の誘いを断った. 30 日)・refused (いま断られたところ. 「それでも頼む」の窓)・
  cur (いま一緒に過ごしているひとまとまり)・shut_until (連絡を絶っている)・log (避妊具なしで中に出した記録. 段 2. いまは空).
- 段 2 (S117) から, 誘いを受けたら行為の場面 (core/intimscene.py. 切れ目ごとに選ぶ) になる. 場面の終わりのあとの値は after / cut (段 1 と共通).
  日常のちょっかい (行動 intim_tease・働きかけ intim_tease_her) もここ (tease_why / tease_done).
- ひとまとまり (段 1. 以前の版で始めた途中のものだけ残る): 一連の行為をひとまとまりとして過ごす (行動の override. 絵は作らない).
  どこまで進むかは open + fam: min_bold (触れ合う) に届かなければ断る (開放度の壁. 点に関わらず), deep_bold に届けば最後まで
  (避妊具を持っていれば使い, 相手が持っていればそれ, 無ければ外で終える), 届かなければ触れ合うところまで.
  結果 (達したか・欲求・慣れ・体力・清潔) は過ごし終えたとき (finish) に決まる. 途中で「切り上げる」と cut (やめるの代償).
  閉じて開き直したら, 次の時間の進み (tick) で終えたことにする. モードをオフにした・年齢を 20 未満にしたら, その場で終える.
- 断られたら: 10 分のあいだ「それでも頼む」(press). 折れるのは, 壁の内側・angry でない・点が要る点の near 以内のときだけ,
  確率で (渋々. gave_in に残る). 折れなければ相手の値が大きく動く (信頼・好感度・慣れ・帰る / 帰らされる・連絡を絶つ・
  連絡先まで下がる・別れる・同居なら出ていく. どれも確率). 拒否を越えて行為が進む道は無い.
- 相手から: 働きかけ intim_ask (重み ask_w: invite × 欲求・高まり・欲求不満・寂しさ・見立て・雰囲気・付き合っているか).
  あなたが断ると相手の値が動き (you_declined), 相手が頼み込むことがある (intim_beg). それも断れば必ず引き下がる.
  誘われ待ちのサイン: 欲求が高く invite が低い人は, 寄り添う・帰りたがらない (intim_hint / intim_hint_night). 答えは出さない.
  離れているときは「今夜、会えない？」のにおわせ (intim_msg) だけ.
- 動くのは相手の値と, あなたが払うもの (体力・清潔・時間) だけ. あなたの心理の値は作らない.
- 段 3 (S118): 主導 / 支配の好み (vals の lead / dom / width. role_fit で比べるだけ)・倒錯のタグの好き / NG (tagset. くじが主)・
  感じやすい所 (zones)・あなたが知った好み (st["intim"]["seen"]. learn_tag / ask_pref). 判定は score / feel の req.
  ふだんの会話の「どういうのが好き？」は行動 intim_pref (intim: talk. 一日に一度ほど. 答えるかは気分・性格・状態・関係).
"""
import hashlib
import math
import os
import random
import time
from datetime import datetime, timedelta

from . import nsfwlab as nsfwlab_mod
from . import alcohol as alc_mod
from . import store
from .wardrobe import bold_need

DAY = 86400
HOME_MODES = ("home", "visit", "guest")
FEELS = ("eager", "shy", "reluctant", "refuse", "angry")

LINES = {
    # 過ごし終えて (相手のひと言)
    "intim.after_glow": "……ふふ。なんだか、ずっとこうしていたいです。",
    "intim.after_ok": "……うん。今日は、これくらいで。",
    "intim.after_quiet": "……。……シャワー、先に借りますね。",
    "intim.after_gave_good": "……しょうがないって言ったけど。……悪くなかった、です。",
    "intim.after_more": "……ねえ。もう少しだけ、くっついていてもいいですか。",
    # 相手が途中でやめてと言う (ひとまとまりの中の合図)
    "intim.stop": "……ごめんなさい、今日はここまでにしてもらえますか。",
    # あなたが途中でやめた
    "intim.cut_short": "え……もう、ですか？ ……そうですか。",
    "intim.cut_relief": "……ううん、大丈夫です。……ありがとうございます。",
    "intim.cut_ok": "はい。……今日はゆっくりしましょうか。",
    # 相手の誘いを断った
    "intim.declined_hurt": "……そう、ですよね。ごめんなさい、変なこと言って。",
    "intim.declined_ok": "あ、うん。全然いいですよ。また今度。",
    "intim.declined_final": "……わかりました。もう言いません。",
    "intim.declined_final_angry": "……そんなに嫌なんですか。……もういいです。",
    # 行為の場面 (段 2. core/intimscene.py)
    "intim.s.ok_eager": "……うん。……{fp}も、そうしてほしかった。",
    "intim.s.ok_shy": "……は、はい。……恥ずかしいけど、いいですよ。",
    "intim.s.ok_reluctant": "……う、うん。……少しだけなら。",
    "intim.s.refuse": "……それは、ちょっと。……ごめんなさい。",
    "intim.s.refuse_angry": "だめです。……それは、いやだって言いましたよね。",
    "intim.s.gave_in": "……もう。……少しだけ、ですよ。",
    "intim.s.moan_low": "……ん……。",
    "intim.s.moan_high": "……っ、あ……そこ、だめ……。",
    "intim.s.climax": "……っ、……ぁ……！",
    "intim.s.more": "……はぁ……。……まだ、やめないで。",
    "intim.s.done": "……はぁ……。……今日は、もうこれ以上は……。",
    "intim.s.her_lead": "……ねえ。……こうしても、いいですか？",
    "intim.s.her_undress": "……邪魔だから、脱いじゃいますね。",
    "intim.s.ask_posture": "……ねえ。……こっちのほうが、いいな。",
    "intim.s.posture_no": "……そっか。じゃあ、このままで。",
    "intim.s.pose_ok": "……うん。……こう？",
    "intim.s.pose_refuse": "……その格好は、ちょっと。……このままがいいです。",
    "intim.s.beg": "……え、もう？ ……もう少しだけ、だめですか？",
    "intim.s.beg_no": "……わかりました。……ちょっと、残念。",
    "intim.s.raw_yes": "……いいですよ。……今日は、そのまま。",
    "intim.s.raw_no": "……だめ。……中は、だめです。",
    "intim.s.noticed": "っ、待って……！ 中はだめって……！",
    "intim.s.stop_ok": "……ありがとうございます。止めてくれて。",
    "intim.s.after_worry": "……さっきの、大丈夫かな。……ううん、なんでもないです。",
    # 段 3 (S118): NG・強引なプレイ・好みを聞く
    "intim.s.refuse_ng": "……ごめんなさい。それだけは、本当に無理なんです。",
    "intim.s.refuse_play": "……そういうのは、いまはちょっと。……ふつうがいいです。",
    "intim.s.play_top": "……ほら。……どうしてほしいか、ちゃんと言ってみてください。",
    "intim.s.play_sub": "……ん……。……もっと、強くしても、いいですよ。",
    "intim.s.pref": "……{fp}ですか。……{ans}、です。",
    "intim.s.pref_dodge": "……そ、そんなの、いま言わせないでください。",
    "intim.s.pref_all": "……もう、だいたい知ってるじゃないですか。",
    # 型ごとのひと言 (S123 = A103 段 1). k = あなたがした (相手がされた), kh = 相手がした
    "intim.s.k.touch": "……ん。……手、あったかいですね。",
    "intim.s.k.lick": "……っ、そこ……くすぐったい……。",
    "intim.s.k.insert": "……ん、っ……ゆっくり、ですよ……。",
    "intim.s.k.rub": "……ん……それ、なんか、ずるい……。",
    "intim.s.k.hit": "……っ。……もう一回、いいですよ。",
    "intim.s.k.hold": "……動けない、ですね。……ふふ。",
    "intim.s.k.pour": "……っ、わ……。……もう。",
    "intim.s.k.look": "……そんなに、じっと見ないでください……。",
    "intim.s.k.smell": "……え、嗅がないで……恥ずかしい……。",
    "intim.s.kh.touch": "……触っても、いいですよね。",
    "intim.s.kh.lick": "……ん。……こういうの、どうですか？",
    "intim.s.kh.insert": "……力、抜いててくださいね。",
    "intim.s.kh.sandwich": "……こうやって、挟んでみたり。",
    "intim.s.kh.rub": "……これ、気持ちいいですか？",
    "intim.s.kh.hit": "……ふふ。いい音。",
    "intim.s.kh.hold": "……今日は、{fp}の番ですから。",
    "intim.s.kh.pour": "……ごめんなさい。……でも、止まらなくて。",
    "intim.s.kh.look": "……ちゃんと、見せてください。",
    "intim.s.kh.smell": "……ん。……好きな匂い。",
    "intim.s.kh.take": "……っ、……ぜんぶ、入っちゃった……。",
    # S125 (A103 段 3): 相手から迫る (応じる / 断る)・解釈・言葉・自分が自分に
    "intim.s.offer_ask": "……ねえ。……ここ、してほしいな。",
    "intim.s.offer_no": "……そっか。……じゃあ、また今度。",
    "intim.s.i.seme.her": "……逃げないでくださいね。……まだ、これからですから。",
    "intim.s.i.seme.you": "……っ、そんなに、されたら……。",
    "intim.s.i.service.her": "……{fp}がしてあげたいんです。……楽にしていてください。",
    "intim.s.i.service.you": "……そんなに、丁寧にしてくれるんですね。",
    "intim.s.i.force.her": "……もう。……言われたから、するんですからね。",
    "intim.s.i.force.you": "……ほら。……ちゃんとしてください。",
    "intim.s.w.whisper": "……耳、くすぐったい。……でも、もっと聞きたいです。",
    "intim.s.w.praise": "……そんなこと言われたら、照れます。",
    "intim.s.w.tease": "……っ、そんな言い方、ずるいです……。",
    "intim.s.w.order": "……はい。……言われたとおりに、します。",
    "intim.s.w.beg": "……っ。……お願い、です。……もっと、してください。",
    "intim.s.w.edge": "……っ、まだ、だめなんですか……？",
    "intim.s.w_no": "……そういう言い方は、いやです。",
    "intim.s.wh.whisper": "……好きですよ。……ちゃんと、聞こえてますか。",
    "intim.s.wh.praise": "……上手ですね。……すごく、いいです。",
    "intim.s.wh.tease": "……こんなになって。……正直ですね。",
    "intim.s.wh.order": "……動かないでください。……いいって言うまで。",
    "intim.s.wh.beg": "……欲しいなら、ちゃんと言ってください。",
    "intim.s.wh.edge": "……まだ、だめですよ。……もう少し、我慢してください。",
    "intim.s.solo_show": "……見ていてください。……目、そらさないで。",
    "intim.s.solo_made": "……そんなに見られたら、恥ずかしいです……。",
    "intim.s.solo_order": "……ねえ。……自分でするところ、見せてください。",
    "intim.s.solo_watch": "……そんなふうに、するんですね。……目が離せないです。",
}
TYPE_SCENE = {"touch": "触れる", "lick": "舐める", "insert": "入れる (指・道具・局部)", "sandwich": "挟む (胸・太もも)", "rub": "こする",
              "hit": "叩く (強引な遊び)", "hold": "押さえる (手首・顔に座る・踏む など. 強引な遊び)", "pour": "掛ける (唾・尿・ろう. 強引な遊び)",
              "look": "見る (視姦・カメラ)", "smell": "嗅ぐ", "take": "受け入れる (自分から咥える・腰を沈める)"}
SCENE_LABEL = {
    "intim.after_glow": "誘いを受けて二人で過ごし終えて, 満ちたりて",
    "intim.after_ok": "二人で過ごし終えて, 満ちたりはしなかったが落ち着いて",
    "intim.after_quiet": "渋々だったまま過ごし終えて, 口数少なく",
    "intim.after_gave_good": "迫られて渋々受けたが, 終わってみればよかった",
    "intim.after_more": "過ごし終えても, まだ続けたい・離れたくない",
    "intim.stop": "過ごしている途中で, やめてほしいと言う",
    "intim.cut_short": "あなたが途中でやめた. まだ続けたかった",
    "intim.cut_relief": "あなたが途中でやめた. 渋々だったので, ほっとした",
    "intim.cut_ok": "あなたが途中でやめた. 気にしていない",
    "intim.declined_hurt": "自分から誘ったのを断られて, 気まずい",
    "intim.declined_ok": "自分から誘ったのを断られたが, 気にしていない",
    "intim.declined_final": "頼み込んでも断られて, 引き下がる",
    "intim.declined_final_angry": "頼み込んでも断られて, 腹を立てて引き下がる",
    "intim.s.ok_eager": "場面の中で, あなたが頼んだこと (行為・体勢・脱がせる) を, 乗り気で受ける",
    "intim.s.ok_shy": "場面の中で, あなたが頼んだことを, 照れながら受ける",
    "intim.s.ok_reluctant": "場面の中で, あなたが頼んだことを, 渋々受ける",
    "intim.s.refuse": "場面の中で, あなたが頼んだことを断る",
    "intim.s.refuse_angry": "場面の中で, あなたが頼んだことを, 続けて頼まれて強く断る",
    "intim.s.gave_in": "場面の中で, 断ったのに頼み込まれて, 折れる",
    "intim.s.moan_low": "場面の中で, 行為が続いている (まだ高まりは低い. 声・吐息)",
    "intim.s.moan_high": "場面の中で, 行為が続いている (高まっている. 声・吐息)",
    "intim.s.climax": "場面の中で, 達した (声・吐息)",
    "intim.s.more": "場面の中で, 達したあと, まだ続けたい",
    "intim.s.done": "場面の中で, 達した・疲れたので, もう終えたい",
    "intim.s.her_lead": "場面の中で, 自分から次のことを始める",
    "intim.s.her_undress": "場面の中で, 自分で服を脱ぐ",
    "intim.s.ask_posture": "場面の中で, 体勢を変えたいと言う",
    "intim.s.posture_no": "場面の中で, 体勢を変えたいと言ったら, あなたにこのままがいいと言われた",
    "intim.s.pose_ok": "場面の中で, あなたに体勢 (姿勢・場所) を変えてと頼まれて, 受ける",
    "intim.s.pose_refuse": "場面の中で, あなたに体勢 (姿勢・場所) を変えてと頼まれて, 断る",
    "intim.s.beg": "場面の中で, あなたにやめようと言われて, もう少しだけと頼み込む",
    "intim.s.beg_no": "場面の中で, 頼み込んでも断られて, 引き下がる",
    "intim.s.raw_yes": "場面の中で, 中に出していいかと聞かれて, いいと言う",
    "intim.s.raw_no": "場面の中で, 中に出していいかと聞かれて, 断る",
    "intim.s.noticed": "場面の中で, あなたが聞かずに中で出そうとしたのに気づいて, 止める",
    "intim.s.stop_ok": "場面の中で, 自分がやめてと言ったら, あなたが止めてくれた",
    "intim.s.after_worry": "過ごし終えて, 避妊具なしで中に出されたことを, 少し不安そうに口にする",
    "intim.s.refuse_ng": "場面の中で, あなたが頼んだことが, どうしても受け入れられないこと (NG) で, はっきり断る",
    "intim.s.refuse_play": "場面の中で, あなたが頼んだ強引な遊び (押し倒す・命令・言葉で責める など) を, いまは乗れないと断る",
    "intim.s.play_top": "場面の中で, 強引な遊びの途中, 自分が主導して責めている側のひと言 (挑発・言いつけ. 嫌がる言葉は使わない)",
    "intim.s.play_sub": "場面の中で, 強引な遊びの途中, 責められている側で乗っているひと言 (嫌がる言葉・やめて は使わない. 本当にやめたいときは合図の切れ目で言う)",
    "intim.s.pref": "場面の中で「どういうのが好き？」と聞かれて答える ({ans} = 答えの中身. 「焦らされるのが好き」「後ろは無理」のような語尾なしの形)",
    "intim.s.pref_dodge": "場面の中で「どういうのが好き？」と聞かれて, 恥ずかしくてはぐらかす",
    "intim.s.pref_all": "場面の中で「どういうのが好き？」と聞かれたが, もう話したことでほとんど全部",
    "intim.s.offer_ask": "場面の中で, 自分の体のどこかに, あなたにしてほしいと自分から求める (あなたは応じる / 断る を選ぶ)",
    "intim.s.offer_no": "場面の中で, 自分から迫った / 求めたことを, あなたに断られた",
    "intim.s.i.seme.her": "場面の中で, 自分から主導してあなたを責めている (楽しんで攻める側のひと言)",
    "intim.s.i.seme.you": "場面の中で, あなたから主導して責められている (感じて受けている側のひと言)",
    "intim.s.i.service.her": "場面の中で, あなたに尽くしてしている (奉仕する側のひと言)",
    "intim.s.i.service.you": "場面の中で, あなたが尽くすようにしてくれている (大事にされて受ける側のひと言)",
    "intim.s.i.force.her": "場面の中で, あなたに言われて, 押し切られる形でしている (嫌がる演技はしない. 渋々・言われたから の温度)",
    "intim.s.i.force.you": "場面の中で, 自分があなたに言いつけて, させている (主導して言いつける側のひと言)",
    "intim.s.w.whisper": "場面の中で, あなたに耳元で甘い言葉をささやかれて",
    "intim.s.w.praise": "場面の中で, あなたに褒められて",
    "intim.s.w.tease": "場面の中で, あなたに言葉で責められて (乗っている側)",
    "intim.s.w.order": "場面の中で, あなたに命じられて (乗っている側. 従う)",
    "intim.s.w.beg": "場面の中で, あなたに「欲しいならねだって」と言われて, ねだる",
    "intim.s.w.edge": "場面の中で, 達しそうなところで, あなたに「まだだめ」と止められて",
    "intim.s.w_no": "場面の中で, あなたの言葉 (責める・命じる など) が, いやだった・乗れなかった",
    "intim.s.wh.whisper": "場面の中で, 自分からあなたに甘い言葉をささやく",
    "intim.s.wh.praise": "場面の中で, 自分からあなたを褒める",
    "intim.s.wh.tease": "場面の中で, 自分からあなたを言葉で責める",
    "intim.s.wh.order": "場面の中で, 自分からあなたに命じる (動かないで など)",
    "intim.s.wh.beg": "場面の中で, あなたに「欲しいならちゃんと言って」とねだらせる",
    "intim.s.wh.edge": "場面の中で, あなたに「まだだめ」と寸止めを言いつける",
    "intim.s.solo_show": "場面の中で, 自分から, 自分でしているところをあなたに見せつける",
    "intim.s.solo_made": "場面の中で, あなたに頼まれて, 自分でしているところを見せる",
    "intim.s.solo_order": "場面の中で, あなたに「自分でするところを見せて」と言う",
    "intim.s.solo_watch": "場面の中で, あなたが自分でしているところを見ている",
}
for _k, _v in TYPE_SCENE.items():
    if "intim.s.k." + _k in LINES:              # あなたがする向きに無い型 (挟む・受け入れる) は無い
        SCENE_LABEL["intim.s.k." + _k] = "場面の中で, あなたに%s ことをされて (受けたところで) のひと言" % _v
    SCENE_LABEL["intim.s.kh." + _k] = "場面の中で, 自分から%s ことをしながらのひと言 (あなたに)" % _v
NOTE = {   # ナレーション (性格のセリフではない)
    "condom": "（持っていた避妊具を使った）",
    "hers": "（{name}が持っていた避妊具を使った）",
    "outside": "（避妊具がなかったので、外で終えた）",
    "light": "（触れ合うところまでで、ゆっくり過ごした）",
    "leave_visit": "（今日はもう帰ってほしい、と言われた）",
    "leave_guest": "（{name}は黙って荷物をまとめ、帰っていった）",
    "leave_home": "（{name}は黙って部屋を出ていった）",
    "shut": "（しばらく、{name}から連絡が来なくなりそうだ）",
    "down": "（{name}との間に、はっきりと距離ができた）",
    "split": "（{name}に、もう付き合えないと言われた）",
    "move_out": "（{name}は、この家を出ていくと言った）",
}
SIGNS = ("intim_yes", "intim_no", "intim_pushed", "intim_cut")     # 見立て (core/regard.py SIGNS)


def _cfg_load():
    return store.load(os.path.join(store.DEFAULTS, "intimacy.json"), {}) or {}


def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def _age(char):
    try:
        return int(str(char.get("age")).strip())
    except (TypeError, ValueError):
        return None


class Intimacy:
    def __init__(self, app):
        self.app = app
        self._cfg = None
        self.last_judge = None

    def cfg(self):
        if self._cfg is None:
            self._cfg = _cfg_load()
        return self._cfg

    def c(self, sect, key, default=0.0):
        return (self.cfg().get(sect) or {}).get(key, default)

    # ------------------------------------------------------------------ モード・対象
    def on(self):
        return bool((self.app.settings or {}).get("nsfw"))

    def eligible(self, char):
        a = _age(char or {})
        return a is not None and a >= int(self.cfg().get("eligible_age", 20))

    def shown(self, char):
        """この人に NSFW のものを出してよいか (モードがオン・20 歳以上)."""
        return self.on() and self.eligible(char)

    # ------------------------------------------------------------------ 個人の値
    def vals(self, char):
        cid = char.get("id") or ""
        rng = random.Random(int(hashlib.md5(("%s|%s|intim" % (cid, char.get("persona_id") or "")).encode("utf-8")).hexdigest()[:8], 16))
        tr = self.app.traits(char) or {}
        m = float(tr.get("modesty", 0) or 0)
        cau = float(tr.get("caution", 0) or 0)
        play = float(tr.get("play", 0) or 0)
        pride = float(tr.get("pride", 0) or 0)
        carer = float(tr.get("carer", 0.3) or 0)
        appr = float(tr.get("approach", 1) or 1)
        v = {"libido": _clip(rng.gauss(50, 18) - 0.5 * m, 5, 95),
             "open": _clip(rng.gauss(4.6, 1.4) - 0.08 * m + 0.3 * play, 2.0, 9.5),
             "cap": _clip(abs(rng.gauss(3.6, 1.6)), 0.0, 6.5),
             "refract": _clip(rng.betavariate(2, 4) + 0.05 * play),
             "invite": _clip(rng.gauss(0.45, 0.28) + 0.08 * (appr - 1) - 0.01 * m),
             "raw": _clip(rng.betavariate(1.3, 4.5) - 0.01 * m),
             "casual": _clip(rng.betavariate(1.4, 4) + 0.01 * cau - 0.01 * m),
             "lead": _clip(rng.gauss(0, 0.45) + 0.1 * (appr - 1), -1, 1),
             "dom": _clip(rng.gauss(0, 0.45) + 0.2 * pride - 0.1 * carer, -1, 1),
             "width": rng.uniform(0.3, 0.9),
             "carry": _clip(rng.betavariate(1.5, 3) + 0.01 * cau),
             "stress_k": rng.gauss(0, 1),
             "bother": _clip(rng.gauss(0.6, 0.25), 0.05, 1.0)}
        if rng.random() < 0.18:              # 自分からは全く誘わない人 (誘われ待ち)
            v["invite"] = rng.uniform(0.0, 0.06)
        for k, x in (char.get("intim") or {}).items():     # キャラの定義で直したもの
            if k in v and isinstance(x, (int, float)) and not isinstance(x, bool):
                v[k] = float(x)
        return v

    # ------------------------------------------------------------------ 段 3: 好みの役・倒錯のタグ・感じやすい所
    def P(self, key, default=0.0):
        return (self.cfg().get("pref") or {}).get(key, default)

    def tag_defs(self):
        """使うタグ (外したタグ retired は除く. くじの並びを崩さないため, 定義には残して tagset が引くだけ引く)."""
        return {k: d for k, d in (self.cfg().get("tags") or {}).items() if not d.get("retired")}

    @staticmethod
    def _rng(char, salt):
        return random.Random(int(hashlib.md5(("%s|%s|%s" % (char.get("id") or "", char.get("persona_id") or "", salt))
                                             .encode("utf-8")).hexdigest()[:8], 16))

    def tagset(self, char):
        """その人の倒錯のタグの好き / NG (毎回同じ. セーブに持たない). {tag: "like" | "ng" | "none"}.
        キャラ id のくじが主. 個人の散らばり kink (好きが多い人・NG ばかりの人) を掛け, 恥じらい・遊び心・世話焼きで少し寄せるだけ.
        キャラの定義の intim.tags ({tag: like / ng / none}) があればそちらを使う."""
        rng = self._rng(char, "intimtag")
        tr = self.app.traits(char) or {}
        m = float(tr.get("modesty", 0) or 0)
        play = float(tr.get("play", 0) or 0)
        carer = float(tr.get("carer", 0.3) or 0)
        kink = rng.gauss(0, float(self.P("kink_sd", 0.6)))
        out = {}
        allt = self.cfg().get("tags") or {}
        for k in sorted(allt):                    # 外したタグ (retired) も引く: 抜くと, ほかのタグの好き / NG (知ったものも) が入れ替わる
            d = allt[k]
            r = self._rng(char, "intimtag:" + k) if d.get("late") else rng     # 段 4 で足したタグ (late): タグごとの乱数で引く.
            #   前からのタグと同じ 1 本の並びで引くと, いまの人の好き / NG (知ったものも) が入れ替わってしまう
            ng = _clip(float(d.get("ng", 0.3)) * math.exp(-kink) + float(self.P("trait_ng_m", 0.012)) * m
                       - float(self.P("trait_ng_play", 0.06)) * play, 0.01, 0.97)
            like = _clip(float(d.get("like", 0.15)) * math.exp(kink) - float(self.P("trait_like_m", 0.006)) * m
                         + float(self.P("trait_like_play", 0.05)) * play + float(d.get("carer", 0)) * (carer - 0.3), 0.0, 1.0 - ng)
            u = r.random()
            if not d.get("retired"):
                out[k] = "ng" if u < ng else "like" if u < ng + like else "none"
        for k, x in ((char.get("intim") or {}).get("tags") or {}).items():
            if k in out and x in ("like", "ng", "none"):
                out[k] = x
        return out

    def lean(self, char, tag):
        """そのタグの刺激 (苦痛 pain・羞恥 show など) が快感になる度合い -1〜1 (S125. 毎回同じ. 見えない値).
        好き / NG (tagset) で平均を寄せ, 個人のくじで散らす (同じ「好き」でも強さが違う・どれでもない人も両方に振れる).
        好きなら快感の側, NG なら嫌な側からは出ない (向きは好み, 強さがくじ)."""
        val = self.tagset(char).get(tag)
        base = {"like": 0.55, "ng": -0.6}.get(val, 0.0)
        lo, hi = {"like": (0.1, 1.0), "ng": (-1.0, -0.1)}.get(val, (-1.0, 1.0))
        sd = float((self.cfg().get("scene") or {}).get("lean_sd", 0.35))
        return _clip(base + self._rng(char, "intimlean:" + tag).gauss(0, sd), lo, hi)

    def toys(self, char):
        """その人が自分で持っている道具 (段 4. 毎回同じ. 個人のくじが主で, 開放度と欲求で少し). 見えるのは本人が場面で出したときだけ
        (intimscene: 相手の家か, 同居していて家にいるときに使う). キャラの定義の intim.toys (id の一覧) があればそちらを使う."""
        own = (char.get("intim") or {}).get("toys")
        if isinstance(own, list):
            return [x for x in own if isinstance(x, str)]
        rng = self._rng(char, "intimtoys")
        v = self.vals(char)
        lean = (v["open"] - 4.6) / 3.0 + (v["libido"] - 50) / 60.0
        out = []
        for k, base in sorted(((self.P("own_toys", {}) or {}).items())):
            if rng.random() < _clip(float(base) * math.exp(0.6 * lean), 0.0, 0.9):
                out.append(k)
        return out

    def zones(self, char):
        """感じやすい所 (毎回同じ. 行為の zone の高まりの上がりに掛ける 0.5〜1.7). 見えない値."""
        rng = self._rng(char, "intimzone")
        sd = float(self.P("zone_sd", 0.25))
        return {z: _clip(rng.gauss(1.0, sd), 0.5, 1.7) for z in self.P("zones", []) or []}

    @staticmethod
    def role_of(act, posture=None):
        """頼んだ行為 + 体勢の役 (キャラ側. + = キャラが動く / 力を持つ)."""
        p = posture or {}
        return (_clip(float(act.get("lead", 0)) + float(p.get("lead", 0)), -1, 1),
                _clip(float(act.get("dom", 0)) + float(p.get("dom", 0)), -1, 1))

    def role_fit(self, char, lead, dom):
        """役の合い方 (1 = 好みの点ぴったり. 0 = 幅の端. 負 = 幅の外). 比べるだけ (強い好みほど極端を喜ぶ, を作らない)."""
        v = self.vals(char)
        return 1.0 - math.hypot(lead - v["lead"], dom - v["dom"]) / (v["width"] + float(self.P("role_w", 0.3)))

    def req_of(self, act, posture=None):
        """場面で頼む / 相手が選ぶ行為の, 判定に使う中身 (役・タグ・強引なプレイか)."""
        lead, dom = self.role_of(act, posture)
        tags = list(dict.fromkeys(list(act.get("tags") or []) + list((posture or {}).get("tags") or [])))
        return {"lead": lead, "dom": dom, "tags": tags, "play": bool(act.get("play")), "like_only": bool(act.get("like_only"))}

    def seen(self, st):
        """あなたが知った好き / NG ({tag: like / ng})."""
        return (st.get("intim") or {}).get("seen") or {}

    def learn_tag(self, char, st, tag, p, now, rng=random):
        """好き / NG を知る (見込み p). 知ったら, そのナレーションを返す."""
        val = self.tagset(char).get(tag)
        if val not in ("like", "ng"):
            return None
        r = self.rec(char, st)
        seen = r.setdefault("seen", {})
        if seen.get(tag) == val or rng.random() >= p:
            return None
        seen[tag] = val
        d = self.tag_defs().get(tag) or {}
        self.app.trace.add("intim", "好み / NG を知った", char["id"], now, tag=tag, val=val)
        return "（%sは、%sらしい）" % (char.get("name", ""), d.get("say_like" if val == "like" else "say_ng", ""))

    def known_words(self, st):
        """知った好き / NG の言葉 (場面の欄に出す)."""
        out = []
        for t, val in sorted(self.seen(st).items()):
            d = self.tag_defs().get(t)
            if d and val in ("like", "ng"):
                out.append({"tag": t, "val": val, "text": d.get("say_like" if val == "like" else "say_ng", "")})
        return out

    def ask_pref(self, char, st, now, scene, rng=random):
        """「どういうのが好き？」: 答えるか (気分・性格・状態・関係. 場面の中のほうが答えやすい) と, 答えたなら知ったタグ 1 つ.
        {kind: answer / dodge / all / off, ans, tag, p}. off = ふだんの会話で, 急に聞かれて引かれた (場面の中では無い)."""
        v, r = self.vals(char), self.rec(char, st)
        p_ = st["params"]
        m = float(self.app.traits(char).get("modesty", 0) or 0)
        P = self.P
        p = float(P("ask_base", 0.15)) + (float(P("ask_scene", 0.3)) if scene else 0.0) \
            + float(P("ask_aff", 0.25)) * (p_.get("affection", 50) - 50) / 50.0 + float(P("ask_trust", 0.2)) * (p_.get("trust", 50) - 50) / 50.0 \
            + (float(P("ask_lover", 0.15)) if self.app.love.lover(char["id"]) else 0.0) \
            + float(P("ask_mood", 0.15)) * (p_.get("mood", 50) - 50) / 50.0 + float(P("ask_arousal", 0.2)) * r["arousal"] / 100.0 \
            - float(P("ask_modesty", 0.03)) * m + _clip(float(P("ask_open", 0.07)) * (v["open"] + r["fam"] - 4.6), -0.2, 0.3)
        if not scene:
            r["asked"] = now
        ts, seen = self.tagset(char), self.seen(st)
        unknown = [t for t, val in sorted(ts.items()) if val in ("like", "ng") and seen.get(t) != val]
        out = {"kind": "answer", "ans": "", "tag": None, "p": p}
        if not scene and p < float(P("ask_off", -0.05)):
            out["kind"] = "off"
        elif rng.random() >= _clip(p, 0.03, 0.95):
            out["kind"] = "dodge"
        elif not unknown:
            out["kind"] = "all"
        else:
            t = rng.choices(unknown, [1.5 if ts[x] == "like" else 1.0 for x in unknown])[0]
            r.setdefault("seen", {})[t] = ts[t]
            d = self.tag_defs()[t]
            out.update(tag=t, ans=d.get("say_like" if ts[t] == "like" else "say_ng", ""))
        self.app.trace.add("intim", "どういうのが好きか聞いた", char["id"], now, scene=scene, kind=out["kind"], tag=out["tag"], p=round(p, 3))
        return out

    def ask_open(self, char, st, now):
        """ふだんの会話で「どういうのが好き？」と聞けるか (一日に一度ほど)."""
        h = float(self.P("ask_cool_h", 20))
        return now - float((st.get("intim") or {}).get("asked", 0)) >= h * 3600

    def rec(self, char, st):
        r = st.get("intim")
        if r is None:
            v = self.vals(char)
            r = st["intim"] = {"want": round(v["libido"], 1), "arousal": 0.0, "ref_until": 0, "fam": 0.0, "last": 0, "n": 0,
                               "asks": [], "pushed": [], "gave_in": [], "unmet": 0.0, "stops": [], "you_no": [], "log": []}
        return r

    @staticmethod
    def _recent(lst, now, days):
        return [x for x in lst or [] if now - (x["t"] if isinstance(x, dict) else x) < days * DAY]

    # ------------------------------------------------------------------ 出す条件
    def offer_why(self, char, st, now, ctx=None):
        """二人で過ごす誘いを出せない理由 (出せるなら None). 満たさなければコマンドも働きかけも出さない."""
        app = self.app
        cid = char["id"]
        if not self.shown(char):
            return "いまはできません"
        hotel = self.at_hotel(cid, now)
        if (app.bonds.mode(cid, now) not in HOME_MODES and not hotel) or not app.bonds.alone_with(cid, now):
            return "どちらかの家か、ホテルの部屋で、二人きりのときだけです"
        if ctx is None:
            ctx = app.context(char, st, datetime.fromtimestamp(now))
        if (ctx.get("outing") and not hotel) or ctx.get("asleep") or ctx.get("away"):
            return "いまはできません"
        if float(st["params"].get("health", 100)) < 50:
            return "具合が悪そうです"
        if alc_mod.her_stage(app, char, st, now) >= 3:      # ひどく酔っていれば出さない (S86)
            return "ひどく酔っているので、いまはできません"
        if (st.get("intim") or {}).get("cur") or app.intimscene.active():
            return "いま一緒に過ごしているところです"
        if ctx.get("cuttable"):              # 一緒にしていること (映画・ゲームなど). 来客・訪問の場面そのものは止めない
            return "いましていることを終えてから"
        return None

    def tease_why(self, char, st, now, ctx=None):
        """日常のちょっかい (段 2) を出せない理由. 誘いと同じく二人きりの家だけ. 映画・料理などの最中でもできる (邪魔の重さは点で)."""
        app = self.app
        cid = char["id"]
        if not self.shown(char):
            return "いまはできません"
        hotel = self.at_hotel(cid, now)
        if (app.bonds.mode(cid, now) not in HOME_MODES and not hotel) or not app.bonds.alone_with(cid, now):
            return "どちらかの家か、ホテルの部屋で、二人きりのときだけです"
        if ctx is None:
            ctx = app.context(char, st, datetime.fromtimestamp(now))
        if (ctx.get("outing") and not hotel) or ctx.get("asleep") or ctx.get("away"):
            return "いまはできません"
        if float(st["params"].get("health", 100)) < 50:
            return "具合が悪そうです"
        if (st.get("intim") or {}).get("cur") or app.intimscene.active():
            return "いま一緒に過ごしているところです"
        return None

    # ------------------------------------------------------------------ 段 4: ホテル
    def at_hotel(self, cid, now=None):
        """いま二人でホテルの部屋にいるか (外で会っていて, お出かけの行き先がホテルで, 着いていて, まだ出ていない)."""
        app = self.app
        now = now or time.time()
        w = app.bonds.with_rec()
        if not self.on() or not w or w.get("cid") != cid or w.get("mode") != "meet" or cid not in app.chars:
            return False
        ov = app.state(cid).get("override") or {}
        if ov.get("place") != "love_hotel" or not ov.get("outing") or ov.get("until", 0) <= now:
            return False
        if ov.get("arr", 0) > now or (ov.get("leave") and now >= ov["leave"]) or app.outing_moving(app.state(cid), now):
            return False
        return True

    def hotel_night(self, cid, now=None):
        """ホテルに泊まっている夜 (あなたが寝ても別れない. 相手もいつもの寝る時間には寝る)."""
        now = now or time.time()
        w = self.app.bonds.with_rec()
        if not self.on() or not w or w.get("cid") != cid or w.get("mode") != "meet" or cid not in self.app.chars:
            return False
        ov = self.app.state(cid).get("override") or {}
        return bool(ov.get("hotel_night")) and ov.get("place") == "love_hotel" and ov.get("until", 0) > now

    def hotel_why(self, char, st, now, ctx=None):
        """ホテルに誘えない理由 (誘えるなら None): 外で二人きりで会っていて, 起きていて, まだホテルにいない・向かっていない."""
        app = self.app
        cid = char["id"]
        if not self.shown(char):
            return "いまはできません"
        w = app.bonds.with_rec()
        if not w or w.get("cid") != cid or w.get("mode") != "meet" or not app.bonds.alone_with(cid, now):
            return "外で二人で会っているときだけです"
        ov = st.get("override") or {}
        if ov.get("place") == "love_hotel" and ov.get("until", 0) > now:
            return "もうホテルにいます"
        if ctx is None:
            ctx = app.context(char, st, datetime.fromtimestamp(now))
        if ctx.get("asleep"):
            return "いまはできません"
        if float(st["params"].get("health", 100)) < 50:
            return "具合が悪そうです"
        if (st.get("intim") or {}).get("cur") or app.intimscene.active():
            return "いま一緒に過ごしているところです"
        return None

    def hotel_until(self, kind, now):
        """ホテルを出る時刻: 休憩は stay_h 時間, 泊まりは翌朝の checkout 時 (夜中の 0〜5 時に入ればその日の朝)."""
        H = self.cfg().get("hotel") or {}
        if kind != "night":
            return now + float(H.get("rest_h", 3)) * 3600
        dt = datetime.fromtimestamp(now)
        day = dt.date() if dt.hour < 5 else dt.date() + timedelta(days=1)
        return datetime(day.year, day.month, day.day).timestamp() + float(H.get("checkout_h", 10)) * 3600

    def tease_kinds(self):
        return {k["id"]: k for k in (self.cfg().get("tease") or {}).get("kinds") or []}

    def _busy(self, ctx):
        """相手が何かしている最中 (一緒の映画・ゲーム・料理・家事など): ちょっかいは邪魔になる."""
        return bool(ctx.get("cuttable") or ctx.get("busy") or ctx.get("activity") in ("cook", "chores", "work", "study"))

    def press_open(self, char, st, now):
        rf = (st.get("intim") or {}).get("refused")
        return bool(rf and now - rf["t"] < float(self.c("press", "window_min", 10)) * 60 and self.shown(char)
                    and self.app.bonds.alone_with(char["id"], now))

    def avail(self, char, st, a, ctx, now):
        """コマンドを出すか (出すなら True). 出せないものは一覧から外す (押せるのにできない, を作らない)."""
        k = a.get("intim")
        if not self.shown(char):
            return False
        if k == "invite":
            return self.offer_why(char, st, now, ctx) is None
        if k == "hotel":                      # ホテルに誘う (段 4): 外で二人で会っているとき
            return self.hotel_why(char, st, now, ctx) is None
        if k == "press":
            return self.press_open(char, st, now)
        if k == "tease":
            return self.tease_why(char, st, now, ctx) is None
        if k == "talk":                       # 「どういうのが好き？」(段 3): 二人きりの家で, 一日に一度ほど
            return self.tease_why(char, st, now, ctx) is None and self.ask_open(char, st, now)
        return False

    # ------------------------------------------------------------------ 受けるか
    def score(self, char, st, ctx, now, rng=random, bold=None, extra=0.0, req=None):
        """誘いを受ける気持ちの点と要る点・壁. wardrobe.accept と同じ形の点に, 欲求・高まり・戻り・体・雰囲気・付き合う前 などを足し引き.
        bold: 場面の中で頼んだ行為・体勢・脱ぐの大胆さ (段 2). 壁はその大胆さ, 要る点は誘いの点に (bold - min_bold) × need_k を足したもの
        (行為ごとに bold_need で測ると, 場面に入ったあとも挿入などが届かない点になるため. 主な関門は開放度の壁). extra: 足し引き.
        req: 場面の行為の中身 (段 3. req_of: 役・タグ・強引なプレイか). 好みの役の合い方・好きなタグを足し, NG は hard (壁と同じ)."""
        app = self.app
        v, r = self.vals(char), self.rec(char, st)
        p = st["params"]
        S = self.cfg().get("score") or {}
        lvl = v["open"] + r["fam"]
        asks = [a for a in r.get("asks") or [] if now - a["t"] < 2 * 3600]
        refused = sum(1 for a in asks if not a["ok"])
        nb = float(self.c("bundle", "need_bold", 3.0))
        mb = float(self.c("bundle", "min_bold", 4.0))
        need = bold_need(nb) + (float(S.get("need_k", 4.0)) * max(0.0, float(bold) - mb) if bold is not None else 0.0)
        m = float(app.traits(char).get("modesty", 0) or 0)
        terms = []                           # 内訳 (足した順. NSFW の確かめ用の画面 core/nsfwlab.py が見る. 計算は足し上げるだけ)

        def add(label, x):
            terms.append((label, x))
            return x
        sc = add("好意", 0.5 * (p.get("affection", 40) - 40)) + add("信頼", 0.4 * (p.get("trust", 40) - 40)) \
            + add("間柄", {"known": -10, "contact": 0, "visit": 8, "live": 15}.get(app.bonds.stage(char["id"]), 0)) \
            + add("機嫌", 0.3 * (p.get("mood", 50) - 50)) - add("恥じらい", m * S.get("modesty_k", 1.0)) \
            - add("さっき断った回数", S.get("asks_k", 12) * refused) + add("ゆらぎ", rng.uniform(-15, 15)) \
            + add("付き合い", app.love.bold_bonus(char)) \
            + add("開放度", S.get("level_k", 4.0) * max(-2.0, min(4.0, lvl - float(self.c("bundle", "min_bold", 4.0)))))     # その人の開放度 (個人のくじが主)
        sc += add("欲求", S.get("want", 0.35) * (r["want"] - 50)) + add("高まり", S.get("arousal", 0.25) * r["arousal"]) \
            + add("満たされなさ", S.get("unmet", 0.15) * r["unmet"])
        if now < r.get("ref_until", 0):
            sc -= add("終えたばかり", (1 - v["refract"]) * S.get("refract", 40))
        sc -= add("疲れ", max(0.0, S.get("tired_energy", 30) - p.get("energy", 60)) * S.get("tired_k", 0.8))
        sc -= add("眠気", max(0.0, p.get("sleepiness", 0) - S.get("sleepy_from", 70)) * S.get("sleepy_k", 0.6))
        ph = ctx.get("phase", "")
        sc += add("時間帯", S.get("night", 6) if ph in ("night", "midnight") else S.get("daytime", -6) if ph in ("morning", "noon") else 0)
        if ctx.get("staying") or (st.get("stay") or {}).get("on"):
            sc += add("泊まり", S.get("staying", 8))
        if self.at_hotel(char["id"], now):          # ホテルの部屋 (段 4): ここまで来た
            sc += add("ホテル", S.get("hotel", 10))
        E = self.anniv_e(st, now)
        if E and ph in ("evening", "night", "midnight"):     # 誕生日・記念日の夜 (段 4): その日をどれだけ気にしているか
            sc += add("記念日の夜", S.get("anniv", 8) * E)
        fussy = self._fussy(char)
        if p.get("hygiene", 80) < S.get("dirty_from", 40):
            sc -= add("相手の汚れ", S.get("dirty_k", 10) * fussy)
        if app.body.clean() < S.get("you_dirty_from", 45):
            sc -= add("あなたの汚れ", S.get("dirty_k", 10) * fussy)
        sc += add("ストレス", S.get("stress_k", 0.15) * (p.get("stress", 30) - 30) * v["stress_k"])
        if alc_mod.her_stage(app, char, st, now) == 1:      # ほろ酔いは雰囲気の足し (S86. 泥酔は offer_why で出さない)
            sc += add("ほろ酔い", S.get("tipsy", 6))
        if not app.love.lover(char["id"]):
            sc -= add("付き合う前", (1 - v["casual"]) * S.get("casual", 40))
        sc -= add("迫って断られた", S.get("pushed", 25) * len(self._recent(r.get("pushed"), now, self.c("push_no", "pushed_days", 90))))
        sc -= add("渋々受けた", S.get("gave_in", 6) * len(self._recent(r.get("gave_in"), now, self.c("push_no", "gave_in_days", 30))))
        sc -= add("迫ったと聞いた", float((self.cfg().get("rumor") or {}).get("score", 12)) * self.heard(st, now))     # 段 4: 人づての噂
        sc += add("場面の足し引き", extra)
        info = {"ng": [], "like": [], "fit": None, "play": False, "hard": None}
        if req:                                       # 段 3: 好みの役 (比べるだけ) と倒錯のタグ
            ts = self.tagset(char)
            tags = list(req.get("tags") or [])
            fit = self.role_fit(char, float(req.get("lead", 0)), float(req.get("dom", 0)))
            info.update(ng=[t for t in tags if ts.get(t) == "ng"], like=[t for t in tags if ts.get(t) == "like"], fit=fit,
                        play=bool(req.get("play")))
            sc += add("好みの役", float(self.P("role_k", 8)) * max(float(self.P("role_floor", -1.5)), min(1.0, fit)))
            if info["like"]:
                sc += add("好きなこと", float(self.P("like_k", 9)))
            if info["ng"]:
                info["hard"] = "ng"                  # NG: どれだけ親しくても断る (壁と同じ. 迫っても折れない)
            elif req.get("like_only") and len(info["like"]) < len(tags):
                info["hard"] = "like_only"           # 好きな人にだけ通る行為 (軽く頬を叩く など)
        not_now = False
        if rng.random() < S.get("not_now", 0.04) * (nb if bold is None else 1.0):      # 仲が深くても, 今日はそういう気分じゃないこともある
            sc = min(sc, need - 13)
            not_now = True
        neg = {"恥じらい", "さっき断った回数", "終えたばかり", "疲れ", "眠気", "相手の汚れ", "あなたの汚れ", "付き合う前", "迫って断られた", "渋々受けた",
               "迫ったと聞いた"}
        return dict(info, score=sc, need=need, level=lvl, wall=lvl < (mb if bold is None else float(bold)), refused=refused,
                    wall_at=mb if bold is None else float(bold), not_now=not_now,
                    terms=[(k, -x if k in neg else x) for k, x in terms if x])

    @staticmethod
    def anniv_e(st, now):
        """今日が相手の誕生日・記念日なら, その日を気にしている度合い (core/anniv.py の celeb の E. 0〜1). 違えば 0."""
        cel = st.get("celeb") or {}
        if cel.get("date") != datetime.fromtimestamp(now).date().isoformat():
            return 0.0
        return _clip(float(cel.get("E", 0) or 0))

    def _fussy(self, char):
        from . import clean as clean_mod
        try:
            return clean_mod.fussy(self.app, char)
        except Exception:      # noqa: BLE001
            return 0.5

    def feel(self, char, st, ctx, now, record=True, rng=random, bold=None, extra=0.0, req=None):
        s = self.score(char, st, ctx, now, rng, bold=bold, extra=extra, req=req)
        m = float(self.app.traits(char).get("modesty", 0) or 0)
        if s["wall"] or s.get("hard"):   # 開放度の壁・NG のタグ: 点に関わらず断る
            f = "angry" if s["refused"] >= 2 else "refuse"
        elif s["score"] >= s["need"] + 25:
            f = "eager" if rng.random() < 0.55 - m / 40.0 + 0.25 * (self.vals(char)["libido"] - 50) / 50.0 else "shy"
        elif s["score"] >= s["need"]:
            f = "shy"
        elif s["score"] >= s["need"] - 12:
            f = "reluctant"
        else:
            f = "angry" if s["refused"] >= 2 else "refuse"
        if s.get("play") and not s.get("hard") and \
                (s["fit"] < float(self.P("play_match", 0.35)) or s["score"] < s["need"] + float(self.P("play_margin", 12))):
            if f not in ("refuse", "angry"):     # 強引なプレイ: 好みが合い, 点が十分なときだけ. 渋々では始めない
                f = "refuse"
            s["hard"] = "play"           # どの理由で断っても, 迫って折れる道は無い (「今日はそういう気分じゃない」で断ったときも)
        if record and f in ("refuse", "angry") and nsfwlab_mod.yes(self.app):
            s["lab_forced"], f, s["hard"] = f, "shy", None      # 確かめ用の起動の「断らない」: 受ける (本当の結果は last_judge に)
        if record:
            r = self.rec(char, st)
            r["asks"] = ([a for a in r.get("asks") or [] if now - a["t"] < 2 * 3600]
                         + [{"t": now, "ok": f not in ("refuse", "angry")}])[-10:]
        s["feel"] = f
        if record:                       # 最後の判定 (メモリだけ. NSFW の確かめ用の画面 core/nsfwlab.py が見る)
            self.last_judge = dict(s, cid=char["id"], t=now, bold=bold, extra=extra)
        return s

    # ------------------------------------------------------------------ 行動の前後 (engine.act)
    def pre(self, char, st, a, ctx, opts, now):
        """反応を選ぶ前: 出せるかを確かめ, 反応の条件 intim_feel / intim_press を入れる."""
        k = a.get("intim")
        self._last = None
        self._hotel_ov = dict(st["override"]) if k in ("invite", "press") and self.at_hotel(char["id"], now) else None
        #   ホテルの部屋で誘った: このあと行動の一時シーン (寝室) に置き換わるので, ホテルの一時シーンを控えて場面の始まりで戻す
        if k == "hotel":                              # ホテルに誘う (段 4): 受けるかは誘いと同じ判定 (場所の足しはホテルに着いてから)
            why = self.hotel_why(char, st, now, ctx)
            if why:
                raise ValueError(why)
            s = self.feel(char, st, ctx, now)
            ctx["intim_feel"] = s["feel"]
            self._last = dict(s, by="you", hotel=True)
            return
        if k == "invite":
            why = self.offer_why(char, st, now, ctx)
            if why:
                raise ValueError(why)
            if opts.get("approach"):              # 相手から誘ってきた (頼み込まれて受けたときも)
                ctx["intim_feel"] = "invited"
                self._last = {"feel": "invited", "by": "her"}
                return
            s = self.feel(char, st, ctx, now)
            ctx["intim_feel"] = s["feel"]
            self._last = dict(s, by="you")
        elif k == "press":
            if not self.press_open(char, st, now):
                raise ValueError("いまは頼めません")
            out = self.press(char, st, now)
            ctx["intim_press"] = out["out"]
            self._last = out
        elif k == "tease":                            # 日常のちょっかい (段 2): 何をするかは選ぶ (pick)
            why = self.tease_why(char, st, now, ctx)
            if why:
                raise ValueError(why)
            kd = self.tease_kinds().get(opts.get("pick") or "")
            if not kd:
                raise ValueError("何をするか選んでください")
            busy = self._busy(ctx)
            extra = -float((self.cfg().get("tease") or {}).get("busy", 14)) * self.vals(char)["bother"] if busy else 0.0
            s = self.feel(char, st, ctx, now, bold=float(kd["bold"]), extra=extra)
            ctx["intim_feel"] = s["feel"]
            ctx["intim_busy"] = busy
            opts.setdefault("extra", {})["item"] = kd["label"]
            self._last = dict(s, tease=kd["id"], by="you")
        elif k == "talk":                             # 「どういうのが好き？」(段 3): 答えは反応の文の {ans}
            why = self.tease_why(char, st, now, ctx)
            if why:
                raise ValueError(why)
            if not self.ask_open(char, st, now):
                raise ValueError("さっき聞いたばかりです")
            out = self.ask_pref(char, st, now, scene=False)
            ctx["intim_talk"] = out["kind"]
            opts.setdefault("extra", {})["ans"] = out["ans"]
            self._last = {"talk": out["kind"]}
        else:
            raise ValueError("いまはできません")

    def post(self, char, st, a, r, now):
        """反応のあと: 受けたらひとまとまりを始め, 断られたら「それでも頼む」の窓を開く. 迫って折れなければ代償. 付け足す文を返す."""
        last, self._last = getattr(self, "_last", None) or {}, None
        k = a.get("intim")
        rr = self.rec(char, st)
        hov, self._hotel_ov = getattr(self, "_hotel_ov", None), None
        if hov and not r.get("override"):             # ホテルの部屋で受けた: 行動の一時シーンを, ホテルの一時シーンに戻す
            st["override"] = hov
        if k == "talk":
            return None
        if k == "hotel":                              # ホテルに誘った: 受けたら一緒に向かう (行き先の一時シーンは engine). 断られたら
            if r.get("override"):                     # 誘いの断りと同じく記録だけ (feel が asks に残す. 外では迫る窓は開かない)
                self.app.trace.add("intim", "ホテルへの誘いを断られた", char["id"], now, feel=last.get("feel"),
                                   score=round(last.get("score", 0), 1), need=last.get("need"))
                return None
            ov = st.get("override") or {}           # 居る長さ (休憩 / 翌朝まで) は engine.act が一時シーンを作るときに決めてある
            self.app.trace.add("intim", "ホテルへ", char["id"], now, kind=a.get("hotel"), feel=last.get("feel"), until=ov.get("until"))
            return None
        if k in ("invite", "tease"):
            if r.get("override"):
                rr["refused"] = {"t": now, "kind": last.get("feel", "refuse"), "score": last.get("score", 0),
                                 "need": last.get("need", 0), "wall": bool(last.get("wall")), "tease": last.get("tease")}
                self.app.trace.add("intim", "誘いを断られた" if k == "invite" else "ちょっかいを断られた", char["id"], now,
                                   feel=last.get("feel"), score=round(last.get("score", 0), 1), need=last.get("need"), wall=last.get("wall"))
                return None
            if k == "tease":
                return self.tease_done(char, st, last.get("tease"), last.get("feel", "shy"), now)
            if last.get("by") == "her":
                self.app.regard.sign(char, st, "intim_yes", now)
            self.app.intimscene.begin(char, st, "eager" if last.get("feel") == "invited" else last.get("feel", "shy"), last.get("by", "you"), now)
            return None
        if k == "press":
            rf = last.get("rf") or {}
            if last.get("out") == "gave_in":
                rr["gave_in"] = self._recent(rr.get("gave_in"), now, self.c("push_no", "gave_in_days", 30)) + [{"t": now}]
                if rf.get("tease"):                   # ちょっかいに折れた: 場面には入らない
                    if (st.get("override") or {}).get("activity") == "intim":
                        st["override"] = None
                    return self.tease_done(char, st, rf["tease"], "reluctant", now)
                self.app.intimscene.begin(char, st, "reluctant", "you", now, gave=True)
                return None
            return self.push_no(char, st, rf, now)
        return None

    def tease_done(self, char, st, kind, feel, now, by="you", rng=random):
        """ちょっかいを受けてくれた: 高まりが上がる. 乗ってきたら, 相手から「このまま…」と誘ってくることがある (場面へ). ナレーションを返す."""
        app = self.app
        T = self.cfg().get("tease") or {}
        kd = self.tease_kinds().get(kind or "") or {}
        r = self.rec(char, st)
        fg = ((self.cfg().get("scene") or {}).get("feel_gain") or {}).get(feel, 1.0)
        r["arousal"] = min(95.0, r["arousal"] + float(kd.get("gain", 6)) * float(T.get("gain", 0.8)) * fg * 2)
        if feel == "reluctant":
            self.app.regard.sign(char, st, "intim_cut", now, k=0.3)
        app.trace.add("intim", "ちょっかい", char["id"], now, kind=kind, feel=feel, by=by, arousal=round(r["arousal"], 1))
        p = float(T.get("scene_p", 0.25)) * (r["arousal"] / 50.0) * (r["want"] / 60.0) * (1.5 if feel == "eager" else 1.0 if feel == "shy" else 0.0)
        if rng.random() < min(0.8, p) and not self.offer_why(char, st, now):
            app.trace.add("intim", "ちょっかいから, 相手が誘ってきた", char["id"], now, p=round(p, 3))
            st["approach"] = None
            app.presence.fire(char, st, now, app.context(char, st, datetime.fromtimestamp(now)), force="intim_ask")
        return None

    def tease_her_answer(self, char, st, ans, now):
        """相手からのちょっかい (働きかけ intim_tease_her) に答えた: 受けたら高まり, 断ったら相手の値が少し動く."""
        r = self.rec(char, st)
        if ans == "accept":
            return self.tease_done(char, st, "breast", "eager", now, by="her")
        r["you_no"] = self._recent(r.get("you_no"), now, 30) + [now]
        r["unmet"] = min(100.0, r["unmet"] + 2.0)
        return None

    # ------------------------------------------------------------------ ひとまとまり
    def tick(self, char, st, now):
        """毎回の時間の進みで: 終わったあとの服の乱れを戻す (段 2) と, 以前の版で始めた途中のひとまとまり (段 1) を片付ける
        (遡及: 途中のひとまとまりは, 段 1 の形のまま終える)."""
        if st.get("intim_dress"):
            self.app.intimscene.mess_tick(char, st, now)
        r = st.get("intim") or {}
        cur = r.get("cur")
        if not cur:
            return None
        ov = st.get("override") or {}
        if not self.shown(char) or not self.app.bonds.together(char["id"], now):
            r.pop("cur", None)               # モードを切った・年齢を変えた・離れた: その場で終える (値は終わったところまで)
            if ov.get("activity") == "intim":
                st["override"] = None
            self.app.trace.add("intim", "ひとまとまりを打ち切った (モード・対象・離れた)", char["id"], now)
            return None
        if ov.get("activity") != "intim" and now < cur["until"] - 60:
            return self.cut(char, st, now, said=False)      # ほかのことで終わった: 途中でやめたのと同じ
        if now >= cur["until"]:
            if ov.get("activity") == "intim":
                st["override"] = None
            return self.finish(char, st, cur["until"])
        return None

    def finish(self, char, st, t, rng=random):
        """段 1 のひとまとまりを終える (以前の版で始めた途中のものだけ. 段 2 からは場面 core/intimscene.py). 相手のひと言の鍵を返す."""
        app = self.app
        r = self.rec(char, st)
        cur = r.pop("cur")
        feel, stop = cur["feel"], cur["stop"]
        pc = {"eager": 0.6, "shy": 0.45, "reluctant": 0.15}.get(feel, 0.3) + 0.003 * r["want"] + 0.002 * r["arousal"]
        climax = not stop and rng.random() < _clip(pc, 0.05, 0.9)
        notes = []
        if not stop:
            if cur["deep"]:
                if app.items.count("condom") > 0:
                    app.items.add("condom", -1)
                    notes.append(NOTE["condom"])
                elif rng.random() < self.vals(char)["carry"]:
                    notes.append(NOTE["hers"])
                else:
                    notes.append(NOTE["outside"])
            else:
                notes.append(NOTE["light"])
        line = self.after(char, st, t, {"feel": feel, "gave": cur["gave"], "stop": stop, "climax": climax, "frac": 1.0}, rng=rng)
        key = self._after_key
        text = "\n".join(n.replace("{name}", char.get("name", "")) for n in notes)
        text = (text + "\n" if text else "") + "「%s」" % line
        app.her_says(char["id"], text, "二人で過ごした", "🌙", t)
        app.save_state(char["id"])
        return key

    def after(self, char, st, t, s, rng=random):
        """二人で過ごし終えた (段 1 のひとまとまり・段 2 の場面): 欲求・慣れ・関係の値と, 相手のひと言 (文) を返す.
        s: feel・gave・stop (相手の合図で止まった)・climax (相手が達した)・frac (どこまで過ごしたか 0〜1)・scene (段 2 の場面:
        体力・清潔・達したときの欲求は一手ごとに済んでいる)・raw_in (避妊具なしで中に出した: あとで不安を口にすることがある)."""
        app = self.app
        v, r = self.vals(char), self.rec(char, st)
        B, A, F = self.cfg().get("bundle") or {}, self.cfg().get("after") or {}, self.cfg().get("fam") or {}
        feel, stop, climax = s.get("feel"), bool(s.get("stop")), bool(s.get("climax"))
        scene = bool(s.get("scene"))
        frac = float(s.get("frac", 1.0))
        u = rng.uniform(0.7, 1.2)
        key = None
        if climax and not scene:
            r["want"] = max(0.0, r["want"] - float(A.get("want_drop", 40)) * u)
            r["arousal"] = 0.0
            lo, hi = A.get("refract_h", [0.5, 3.0])
            r["ref_until"] = t + (lo + (hi - lo) * (1 - v["refract"])) * 3600
            r["unmet"] = r["unmet"] * float(A.get("unmet_keep", 0.4))
        elif not climax:
            r["want"] = max(0.0, r["want"] - float(A.get("want_drop_flat", 12)) * u * frac)
            r["unmet"] = min(100.0, r["unmet"] + float(A.get("unmet_flat", 6)) * r["want"] / 100.0)
        cap = v["cap"]
        gave = bool(s.get("gave"))
        if stop:
            r["fam"] = max(0.0, r["fam"] - float(F.get("stop_drop", 0.3)))
            r.setdefault("stops", []).append({"t": t, "by": "her"})
            r["stops"] = r["stops"][-20:]
            if not scene:                             # 段 1: 合図のあと「それでも頼む」の窓 (場面では, 合図の切れ目で選べた)
                r["refused"] = {"t": t, "kind": "stop", "score": 0, "need": 0, "wall": False}
            eff, key = dict(B.get("stop") or {}), "intim.stop" if not scene else "intim.s.stop_ok"
        elif gave:
            r["fam"] = min(cap, r["fam"] + ((cap - r["fam"]) * float(F.get("gave_in_grow", 0.04)) if climax else 0.0))
            eff = dict(B.get("glow") or {}) if climax else dict(B.get("quiet") or {})
            if climax:
                eff = {k: x * 0.5 for k, x in eff.items()}
                eff["trust"] = -1
            key = "intim.after_gave_good" if climax else "intim.after_quiet"
        elif feel == "reluctant":
            eff, key = dict(B.get("quiet") or {}), "intim.after_quiet"
        else:
            if climax:
                r["fam"] = min(cap, r["fam"] + (cap - r["fam"]) * float(F.get("grow", 0.15)) * u)
            eff = dict(B.get("glow") or {}) if climax else dict(B.get("flat") or {})
            key = "intim.after_glow" if climax else "intim.after_ok"
            if climax and v["refract"] > 0.55 and r["want"] > 35 and rng.random() < v["refract"] - 0.3:
                key = "intim.after_more"
        if s.get("raw_in") and not stop and rng.random() < float(self.c("scene", "worry", 0.6)) * (1 - v["raw"]):
            key = "intim.s.after_worry"                # 避妊具なしで中に: あとで不安を口にする (数値や結果は出さない. 妊娠は無い)
        eff, _ = app.bonds.realize(char, st, eff, "_intim", t)
        app.apply_effects(st, app.trait_effects(char, eff), t)
        if not scene:                                  # 段 1: 体・清潔はまとめて (場面は一手ごとに済んでいる)
            app.apply_effects(st, {k: x * (0.4 if stop else 1.0) for k, x in (B.get("her") or {}).items()}, t)
            app.life.tire(float(B.get("you_stamina", 16)) * (0.4 if stop else 1.0))
            b = app.body.rec()
            b["clean"] = max(0.0, float(b["clean"]) - float(B.get("you_clean", 18)) * (0.4 if stop else 1.0))
            r["last"] = t
            r["n"] = int(r.get("n", 0)) + 1
        app.life.save_player()
        if feel == "reluctant" and not gave:           # 渋々続けた: あとに響く (言わない不満)
            app.regard.sign(char, st, "intim_cut", t, k=0.5)
        self._mark_morning(char, st, t, "awkward" if stop else "quiet" if (gave or feel == "reluctant") else "glow")
        app.trace.add("intim", "過ごし終えた", char["id"], t, feel=feel, climax=climax, stop=stop, gave=gave,
                      key=key, fam=round(r["fam"], 2), want=round(r["want"], 1), scene=scene)
        self._after_key = key
        return self.line(char, key)

    def _mark_morning(self, char, st, t, kind):
        """夜に過ごして, そのまま一緒に朝を迎える (泊まり・ホテルの泊まり・同居): 翌朝の様子 (働きかけ intim_morning_*) の元.
        値は場面の終わりで動いているので, 翌朝は様子とひと言だけ (段 4)."""
        cid = char["id"]
        h = datetime.fromtimestamp(t).hour
        if not (h >= 20 or h < 5):
            return
        app = self.app
        if not (app.stay.staying(cid) or self.hotel_night(cid, t) or app.bonds.mode(cid, t) == "home"):
            return
        self.rec(char, st)["morning"] = {"t": t, "kind": kind}

    def cut(self, char, st, now, said=True, cur=None):
        """あなたが途中でやめた (「切り上げる」. ほかのことで場面が終わったときも). 動くのは相手の値だけ. 相手のひと言を返す.
        cur: 段 2 の場面 (feel・gave・frac. 体・清潔は一手ごとに済んでいる). 無ければ段 1 のひとまとまり (st["intim"]["cur"])."""
        app = self.app
        r = self.rec(char, st)
        scene = cur is not None
        if not scene:
            cur = r.pop("cur", None)
        if not cur:
            return None
        C = self.cfg().get("cut") or {}
        f = _clip(cur["frac"]) if scene else _clip((now - cur["t"]) / max(60.0, cur["until"] - cur["t"]))
        if cur["feel"] == "reluctant" or cur["gave"]:
            eff, key = {"trust": float(C.get("relief_trust", 1))}, "intim.cut_relief"
        elif r["want"] >= 55 or r["arousal"] >= 40:
            eff, key = {"mood": float(C.get("mood", -4)) * (1 - f)}, "intim.cut_short"
            r["unmet"] = min(100.0, r["unmet"] + float(C.get("unmet", 10)) * (1 - f))
            app.regard.sign(char, st, "intim_cut", now, k=1 - f)
        else:
            eff, key = {}, "intim.cut_ok"
        r.setdefault("stops", []).append({"t": now, "by": "you"})
        r["stops"] = r["stops"][-20:]
        r["arousal"] = max(0.0, r["arousal"] * 0.5)
        if eff:
            eff, _ = app.bonds.realize(char, st, eff, "_intim_cut", now)
            app.apply_effects(st, app.trait_effects(char, eff), now)
        B = self.cfg().get("bundle") or {}
        if not scene:
            app.apply_effects(st, {k: x * f for k, x in (B.get("her") or {}).items()}, now)
            app.life.tire(float(B.get("you_stamina", 16)) * f)
        app.trace.add("intim", "途中でやめた (あなた)", char["id"], now, done=round(f, 2), key=key, scene=scene)
        text = self.line(char, key)
        if not said:
            app.save_state(char["id"])
        return text

    # ------------------------------------------------------------------ 迫る (あなたから)
    def press(self, char, st, now, rng=random):
        """断られた直後の「それでも頼む」: 相手がもう一度決める. gave_in (渋々受ける) / no."""
        P = self.cfg().get("press") or {}
        v, r = self.vals(char), self.rec(char, st)
        rf = r.pop("refused", None) or {}
        p = st["params"]
        ok_state = rf.get("kind") in ("refuse", "stop") and not rf.get("wall") and \
            (rf.get("kind") == "stop" or rf.get("score", -999) >= rf.get("need", 0) - float(P.get("near", 25)))
        pr = 0.0
        if ok_state:
            near = rf.get("score", 0) - (rf.get("need", 0) - float(P.get("near", 25))) if rf.get("kind") != "stop" else 5
            pr = float(P.get("base", 0.15)) + float(P.get("per_point", 0.02)) * near \
                + float(P.get("carer", 0.15)) * float(self.app.traits(char).get("carer", 0.3) or 0) \
                + float(P.get("want", 0.1)) * (r["want"] - 50) / 50.0 + (float(P.get("lover", 0.1)) if self.app.love.lover(char["id"]) else 0.0) \
                - float(P.get("pushed", 0.1)) * len(self._recent(r.get("pushed"), now, self.c("push_no", "pushed_days", 90))) \
                + 0.002 * (p.get("mood", 50) - 50)
            pr = _clip(pr, 0.03, float(P.get("max", 0.6)))
        out = "gave_in" if ok_state and rng.random() < pr else "no"
        self.app.trace.add("intim", "それでも頼んだ: %s" % out, char["id"], now, kind=rf.get("kind"), p=round(pr, 3), ok_state=ok_state)
        return {"out": out, "rf": rf, "p": pr}

    def push_no(self, char, st, rf, now, rng=random):
        """迫って折れなかった: 行為は進まない. 相手の値が大きく動く (重さは連続値, どうなるかは確率)."""
        app = self.app
        cid = char["id"]
        N = self.cfg().get("push_no") or {}
        r = self.rec(char, st)
        pushed = self._recent(r.get("pushed"), now, N.get("pushed_days", 90))
        tr = app.traits(char)
        s = 1.0 + (N.get("angry", 0.8) if rf.get("kind") == "angry" else 0) + (N.get("wall", 1.0) if rf.get("wall") else 0) \
            + N.get("per_pushed", 0.6) * len(pushed) + N.get("grudge", 1.0) * (float(tr.get("grudge", 1) or 1) - 1) \
            + (N.get("not_close", 0.5) if app.bonds.stage(cid) in ("known", "contact") else 0) \
            + (N.get("lover", -0.3) if app.love.lover(cid) else 0)
        s = _clip(s * rng.uniform(0.8, 1.25), 0.6, 4.0)
        eff = {"trust": N.get("trust", -6) * s, "affection": N.get("affection", -5) * s, "mood": N.get("mood", -15)}
        eff, _ = app.bonds.realize(char, st, eff, "_intim_push", now)
        app.apply_effects(st, app.trait_effects(char, eff), now)
        r["fam"] = r["fam"] * float(self.c("fam", "push_keep", 0.4))
        r["pushed"] = pushed + [{"t": now, "where": app.bonds.mode(cid, now)}]
        app.regard.sign(char, st, "intim_pushed", now, k=s / 2.0)
        app.life.add_reason(st, "player", "bad", "%sに、断ったのに迫られた" % app.pronouns(char)[2], now, told=True,
                            delta=round(eff.get("mood", 0), 1), action="_intim_push")
        notes = []
        mode, stage = app.bonds.mode(cid, now), app.bonds.stage(cid)
        if stage == "live" and rng.random() < min(0.6, N.get("move_out", 0.12) * s):
            app.moving.move_out(char, st, now, "visit")
            notes.append(NOTE["move_out"])
        elif app.love.lover(cid) and rng.random() < min(0.5, N.get("split", 0.1) * s):
            app.love.end(cid, now, "her")
            notes.append(NOTE["split"])
        elif stage == "visit" and rng.random() < min(0.5, N.get("down", 0.07) * s * s):
            app.bonds.move_out(cid, now, "contact")
            notes.append(NOTE["down"])
            mode = app.bonds.mode(cid, now)
        if rng.random() < min(0.8, N.get("shut", 0.3) * s):
            lo, hi = N.get("shut_days", [1, 4])
            r["shut_until"] = now + rng.uniform(lo, hi) * s * DAY
            st["ap_ignored_until"] = max(st.get("ap_ignored_until", 0), r["shut_until"])
            notes.append(NOTE["shut"])
        if mode in ("visit", "guest") and rng.random() < min(0.9, N.get("leave", 0.35) * s):
            notes.append(NOTE["leave_visit" if mode == "visit" else "leave_guest"])
            app.bonds.end(go_home=True)
        elif mode == "home" and rng.random() < min(0.9, N.get("leave", 0.35) * s):
            notes.append(NOTE["leave_home"])
        app.trace.add("intim", "迫って折れなかった", cid, now, sev=round(s, 2), notes=len(notes), pushed=len(r["pushed"]))
        self.spread(char, st, s, now, rng)
        return "\n".join(n.replace("{name}", char.get("name", "")) for n in notes) or None

    def spread(self, char, st, sev, now, rng=random):
        """迫った噂 (段 4): 相手が, 知っている人 (登録しているキャラ) に話すことがある. 話すかは仲のよさ・人付き合い (approach)・
        重さで, 確率. 聞いた人は, あなたへの見立て・信頼・好意が下がり, あなたの誘いを受けにくく・誘わなくなる (90 日).
        聞く人は NSFW の対象の人だけ (20 歳以上). あなたに見えるのは, 聞いた人がそのことに触れたときだけ (働きかけ intim_heard)."""
        app = self.app
        cid = char["id"]
        H = self.cfg().get("rumor") or {}
        talk = max(0.3, float(app.traits(char).get("approach", 1) or 1))
        told = []
        for b, rel in sorted((app.relations.get(cid) or {}).items()):
            ob = app.chars.get(b)
            if b == cid or not ob or not rel.get("knows") or not self.shown(ob):
                continue
            p = float(H.get("base", 0.3)) * max(0.0, float(rel.get("affinity", 50))) / 100.0 * talk * min(2.0, sev / 1.5)
            if rng.random() >= min(0.8, p):
                continue
            sb = app.state(b)
            rb = self.rec(ob, sb)
            rb["heard"] = self._recent(rb.get("heard"), now, H.get("days", 90)) + [{"t": now, "from": cid}]
            k = min(2.0, sev / 1.5)
            app.apply_effects(sb, app.trait_effects(ob, {"trust": H.get("trust", -3) * k, "affection": H.get("affection", -2) * k}), now)
            app.regard.sign(ob, sb, "intim_heard", now, k=k)
            app.save_state(b)
            told.append(b)
        if told:
            app.trace.add("intim", "迫った噂が伝わった", cid, now, to=told, sev=round(sev, 2))
        return told

    def heard(self, st, now):
        """人づてに, あなたが迫ったと聞いた回数 (直近 rumor.days 日. 2 まで)."""
        r = st.get("intim") or {}
        return min(2, len(self._recent(r.get("heard"), now, (self.cfg().get("rumor") or {}).get("days", 90))))

    def shut_until(self, st, now):
        u = (st.get("intim") or {}).get("shut_until", 0)
        return u if u > now else 0

    # ------------------------------------------------------------------ 相手から
    def ap_ok(self, char, st, a, ctx, now):
        """働きかけ (approaches の intim) を候補に入れるか."""
        if not self.shown(char):
            return False
        k = a.get("intim")
        r = self.rec(char, st)
        if k == "msg":
            return bool(ctx.get("apart")) and now >= r.get("shut_until", 0) and r["want"] >= 55 and v_ok(self.vals(char), "invite", 0.1) \
                and (self.app.love.lover(char["id"]) or self.vals(char)["casual"] > 0.5)
        if k == "beg":
            return False                     # 相手が頼み込むのは, 断られた直後だけ (you_declined が force で出す)
        if k == "heard":                     # 迫った噂を聞いた (段 4): 聞いたあと, 一緒にいるときに一度だけ触れる
            last = max([x["t"] for x in self._recent(r.get("heard"), now, (self.cfg().get("rumor") or {}).get("days", 90))] or [0])
            return bool(last) and (st.get("ap_last") or {}).get(a["id"], 0) < last and not ctx.get("apart") and not ctx.get("asleep")
        if str(k).startswith("morning_"):    # 翌朝の様子 (段 4): その夜のあと, まだ出ていなくて, 朝に一緒にいて起きているとき
            m = r.get("morning") or {}
            if not m or now - m["t"] > 16 * 3600:
                r.pop("morning", None)
                return False
            return k == "morning_" + m.get("kind", "") and (st.get("ap_last") or {}).get(a["id"], 0) < m["t"] \
                and not ctx.get("apart") and not ctx.get("asleep") and datetime.fromtimestamp(now).hour >= 5
        if k == "tease_her":                 # 相手からのちょっかい (段 2): 映画・料理の最中でも出る
            return not self.tease_why(char, st, now, ctx) and self.ask_w(char, st, ctx, now) > 0
        if self.offer_why(char, st, now, ctx):
            return False
        if k in ("hint", "hint_night"):
            return self.hint_w(char, st, now) > 0
        return k == "ask" and self.ask_w(char, st, ctx, now) > 0

    def ask_w(self, char, st, ctx, now):
        """相手から誘う重み (働きかけの weight に掛ける)."""
        K = self.cfg().get("ask") or {}
        v, r = self.vals(char), self.rec(char, st)
        p = st["params"]
        base = _clip((r["want"] - K.get("want_from", 35)) / float(K.get("want_span", 35)), 0, 2.5)
        if base <= 0 or v["invite"] <= 0.01:
            return 0.0
        w = v["invite"] * base * (1 + r["arousal"] / 50.0) * (1 + r["unmet"] / 60.0) \
            * (1 + max(0.0, p.get("loneliness", 30) - 40) / 60.0)
        try:
            w *= 0.6 + 0.8 * float(self.app.regard.get(char, st)["v"]) / 100.0
        except Exception:     # noqa: BLE001
            pass
        ph = ctx.get("phase", "")
        w *= K.get("night", 1.6) if ph in ("night", "midnight") else K.get("evening", 1.0) if ph == "evening" else K.get("day", 0.4)
        if ctx.get("staying") or self.hotel_night(char["id"], now):
            w *= K.get("staying", 1.3)
        if self.at_hotel(char["id"], now):
            w *= K.get("hotel", 2.0)
        if ph in ("evening", "night", "midnight"):
            w *= 1 + K.get("anniv", 0.6) * self.anniv_e(st, now)
        if not self.app.love.lover(char["id"]):
            w *= v["casual"]
        if self._recent(r.get("pushed"), now, self.c("push_no", "pushed_days", 90)):
            w *= K.get("pushed", 0.1)
        w *= float((self.cfg().get("rumor") or {}).get("ask", 0.3)) ** self.heard(st, now)     # 段 4: 迫ったと人づてに聞いた
        w *= self.c("declined", "you_no_k", 0.7) ** len(self._recent(r.get("you_no"), now, self.c("declined", "you_no_days", 14)))
        if now < r.get("ref_until", 0):
            w *= v["refract"]
        return w

    def hint_w(self, char, st, now):
        """誘われ待ちのサイン (自分からは言わない人の, 欲求の高さ). 答えは出さない."""
        K = self.cfg().get("ask") or {}
        v, r = self.vals(char), self.rec(char, st)
        if v["invite"] >= K.get("hint_invite", 0.35):
            return 0.0
        return _clip((r["want"] - K.get("hint_from", 55)) / 30.0, 0, 2) * (1 - v["invite"]) ** 2

    def ap_weight(self, char, st, a, ctx, now):
        k = a.get("intim")
        if k == "ask":
            return self.ask_w(char, st, ctx, now)
        if k == "tease_her":
            return self.ask_w(char, st, ctx, now) * float((self.cfg().get("tease") or {}).get("her_w", 0.35))
        if k in ("hint", "hint_night"):
            return self.hint_w(char, st, now)
        if k == "msg":
            r = self.rec(char, st)
            return self.vals(char)["invite"] * _clip((r["want"] - 55) / 30.0, 0, 2)
        return 1.0

    def you_declined(self, char, st, a, now, rng=random):
        """相手の誘いをあなたが断った: 相手の値が動き, 頼み込むことがある. (記録, None) を返す (presence.answer の形)."""
        app = self.app
        D = self.cfg().get("declined") or {}
        v, r = self.vals(char), self.rec(char, st)
        final = a.get("intim") == "beg"
        r["you_no"] = self._recent(r.get("you_no"), now, 30) + [now]
        bother = _clip(v["bother"] * (0.6 + 0.4 * r["want"] / 100.0 + 0.3 * r["unmet"] / 100.0) * rng.uniform(0.7, 1.3), 0.05, 1.3)
        st["approach"] = None
        st["ap_quiet_until"] = now + 30 * 60
        app.presence.touch(now)
        st["last_interaction"] = now
        if not final:
            pp = D.get("press_base", 0.08) + D.get("press_want", 0.35) * max(0.0, (r["want"] - 55) / 45.0) \
                + D.get("press_dom", 0.25) * max(0.0, v["dom"]) + D.get("press_unmet", 0.15) * r["unmet"] / 100.0 \
                + (D.get("press_lover", 0.1) if app.love.lover(char["id"]) else 0.0)
            if rng.random() < min(D.get("press_max", 0.55), pp):
                app.trace.add("intim", "誘いを断られて, 頼み込む", char["id"], now, p=round(pp, 3))
                e = app.presence.fire(char, st, now, app.context(char, st, datetime.fromtimestamp(now)), force="intim_beg")
                app.save_state(char["id"])
                return e, None
        eff = {"mood": (D.get("final_mood", -10) if final else D.get("mood", -6)) * bother}
        tr = app.traits(char)
        angry = final and (float(tr.get("pride", 0) or 0) + float(tr.get("grudge", 1) or 1) - 1) * bother > 0.5
        if angry:
            eff["affection"] = D.get("final_pride", -2) * bother
        r["unmet"] = min(100.0, r["unmet"] + D.get("unmet", 8) * bother)
        eff, _ = app.bonds.realize(char, st, eff, "_intim_no", now)
        deltas = app.apply_effects(st, app.trait_effects(char, eff), now)
        app.regard.sign(char, st, "intim_no", now, k=bother)
        key = ("intim.declined_final_angry" if angry else "intim.declined_final") if final else \
            ("intim.declined_hurt" if bother >= 0.45 else "intim.declined_ok")
        e = app.presence._entry(char, st, now, a, "later", self.line(char, key), deltas, None, gen=False)
        app.trace.add("intim", "誘いを断った", char["id"], now, final=final, bother=round(bother, 2), key=key)
        app.save_state(char["id"])
        return e, None

    # ------------------------------------------------------------------ 時間で
    def step(self, char, st, t, h):
        """毎時: 欲求が落ち着く先へ寄る・高まりが冷める・欲求不満がたまる / 抜ける. 対象でなければ何もしない (値も作らない)."""
        if not self.shown(char):
            return
        D = self.cfg().get("drift") or {}
        v, r = self.vals(char), self.rec(char, st)
        days = (t - r["last"]) / DAY if r.get("last") else 3.0
        wob = random.Random("%s|%s" % (char.get("id"), datetime.fromtimestamp(t).strftime("%Y%m%d"))).uniform(-8, 8)
        target = v["libido"] + min(D.get("want_days_cap", 15), D.get("want_days_k", 2.0) * days) + wob
        r["want"] = round(_clip(r["want"] + (target - r["want"]) * (1 - math.exp(-h / D.get("want_tau_h", 48))), 0, 100), 2)
        r["arousal"] *= math.exp(-h / D.get("arousal_tau_h", 1.0))
        heart = st["params"].get("heart", 0)
        if heart > 50 and self.app.bonds.alone_with(char["id"], t):
            r["arousal"] = min(100.0, r["arousal"] + (heart - 50) * D.get("heart_arousal", 0.05) * h * (r["want"] / 50.0))
        r["arousal"] = round(r["arousal"], 2)
        if r["want"] >= D.get("unmet_from", 70) and days >= 1:
            r["unmet"] = min(100.0, r["unmet"] + D.get("unmet_rate", 0.5) * h * (r["want"] - D.get("unmet_from", 70)) / 30.0)
        else:
            r["unmet"] = max(0.0, r["unmet"] - D.get("unmet_fall", 0.3) * h)
        if r["unmet"] > 60:
            self.app.apply_effects(st, {"mood": -D.get("unmet_mood", 0.15) * h * (r["unmet"] - 60) / 40.0}, t)

    def daily(self, char, st, t):
        if not self.shown(char) or not st.get("intim"):
            return
        D = self.cfg().get("drift") or {}
        r = self.rec(char, st)
        if r.get("last") and (t - r["last"]) / DAY > D.get("fam_idle_days", 10):
            r["fam"] = round(r["fam"] * (1 - D.get("fam_idle_k", 0.02)), 3)
        r["pushed"] = self._recent(r.get("pushed"), t, self.c("push_no", "pushed_days", 90))
        r["gave_in"] = self._recent(r.get("gave_in"), t, self.c("push_no", "gave_in_days", 30))
        r["you_no"] = self._recent(r.get("you_no"), t, 30)
        r["log"] = (r.get("log") or [])[-60:]

    def touched(self, char, st, a, feel, now):
        """キス・ハグなどのふれあいを受けてくれた: 慣れがそのふれあいの少し先まで寄る (cap で止まる)."""
        if not self.shown(char) or feel not in ("eager", "shy"):
            return
        F = self.cfg().get("fam") or {}
        v, r = self.vals(char), self.rec(char, st)
        bold = float((a.get("touch") or {}).get("bold", 1) or 1)
        reach = min(v["cap"], max(0.0, bold + float(F.get("touch_reach", 2.0)) - v["open"]))
        if reach > r["fam"]:
            r["fam"] = round(r["fam"] + (reach - r["fam"]) * float(F.get("touch_grow", 0.08)), 3)

    def sweep(self, now, cids=None):
        """モードを切った / 年齢を変えた: 待っている大人の働きかけ・「それでも頼む」の窓・過ごしている途中の場面を片付ける (値は残す).
        cids: 見る人 (年齢を変えた人だけ). 無ければ, 状態を読み込んである全員."""
        app = self.app
        for cid in list(cids or app.states):
            char = app.chars.get(cid)
            if not char or self.shown(char):
                continue
            st = app.state(cid)
            changed = False
            ap = st.get("approach") or {}
            if (app.presence.find(ap.get("id")) or {}).get("intim"):
                st["approach"] = None
                changed = True
            r = st.get("intim") or {}
            if r.pop("refused", None):
                changed = True
            if r.get("cur"):
                self.tick(char, st, now)
                changed = True
            if app.intimscene.active(cid):           # 段 2 の場面: その場で終える (値は終わったところまで)
                app.intimscene.tick(now)
                changed = True
            if st.pop("intim_dress", None):
                changed = True
            ov = st.get("override") or {}
            if ov.get("place") == "love_hotel" and ov.get("until", 0) > now:
                ov["until"] = now                     # ホテル (段 4) にいた / 向かっていた: 出る (一緒の外出はいつもの別れ方で終わる)
                ov.pop("hotel_night", None)
                changed = True
            r.pop("morning", None)                    # 翌朝の様子 (段 4) も出さない
            if changed:
                app.save_state(cid)

    # ------------------------------------------------------------------ セリフ
    def line(self, char, key):
        t = self.app.persona_text(char, key) or LINES[key]
        fp, _, call = self.app.pronouns(char)
        return t.replace("{fp}", fp).replace("{call}", call).replace("{name}", char.get("name", ""))

    def debug(self, char, st):
        """確かめ用 (テスト・トレース). 画面には出さない."""
        return {"vals": self.vals(char), "rec": {k: x for k, x in (st.get("intim") or {}).items() if k != "log"}}


def v_ok(v, key, lo):
    return v.get(key, 0) >= lo
