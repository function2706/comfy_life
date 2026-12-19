"""反応・セリフのキー (性格プリセットでセリフを差し替えるときの目印).

コマンドの反応は "<コマンドid>.<キー>", ミニゲームのセリフは "mg.<ゲームid>.<場面>.<キー>",
キャラからの働きかけは "ap.<働きかけid>.<場面>" (場面 = call / accept / later / ignore / busy).
キーは各項目の "key" か, 無ければ条件式から作る (同じものが並んだら _2, _3 を付ける).
"""


def cond_slug(when):
    """条件式からキーを作る (例: "free=true, mood<35" → "free_true__mood_lt_35")."""
    s = (when or "").replace(" ", "")
    if not s:
        return "default"
    for a, b in ((">=", "_ge_"), ("<=", "_le_"), ("!=", "_ne_"), (">", "_gt_"), ("<", "_lt_"), ("=", "_"),
                 ("|", "_or_"), ("&&", "__"), (",", "__")):
        s = s.replace(a, b)
    return s.lower()


def line_keys(items):
    keys, seen = [], {}
    for it in items:
        k = it.get("key") or cond_slug(it.get("when", ""))
        seen[k] = seen.get(k, 0) + 1
        keys.append(k if seen[k] == 1 else "%s_%d" % (k, seen[k]))
    return keys


AP_SCENES = (("call", "話しかける"), ("accept", "応じた"), ("later", "あとで"), ("decline", "断った"), ("ignore", "返事なし"),
             ("busy", "返事なし (作業中)"))


def approach_text(a, scene):
    """働きかけの場面ごとの元のセリフ (無い場面は空)."""
    if scene == "call":
        return a.get("text", "")
    if scene == "busy":
        return (a.get("ignore") or {}).get("busy_text", "")
    return (a.get(scene) or {}).get("text", "")


INTIM_IDS = ("intim_",)          # NSFW モード (A90) のコマンド・働きかけ・セリフのキー (モードがオフなら一覧に出さない)


def is_intim(key):
    k = key[3:] if key.startswith("ap.") else key
    return k.startswith(INTIM_IDS) or k.startswith("intim.")


def all_keys(actions, minigames, approaches=()):
    """全キーと, その元のセリフ・条件・場面 (セリフ集づくりの参考用)."""
    out = {}
    for a in actions:
        rs = a.get("reactions") or []
        for k, r in zip(line_keys(rs), rs):
            out["%s.%s" % (a["id"], k)] = {"scene": "コマンド「%s」" % a.get("name", a["id"]),
                                           "when": r.get("when", ""), "text": r.get("text", "")}
    for g in minigames:
        for ev, lines in (g.get("lines") or {}).items():
            for k, r in zip(line_keys(lines), lines):
                out["mg.%s.%s.%s" % (g["id"], ev, k)] = {"scene": "%s / %s" % (g.get("name", g["id"]), ev),
                                                          "when": r.get("when", ""), "text": r.get("text", "")}
    for a in approaches or ():
        for sc, label in AP_SCENES:
            t = approach_text(a, sc)
            if t:     # セリフが無い場面 (応じたらコマンドに切り替わるだけ, など) は差し替えない
                out["ap.%s.%s" % (a["id"], sc)] = {"scene": "働きかけ「%s」/ %s" % (a.get("label", a["id"]), label),
                                                    "when": a.get("when", ""), "text": t}
    from .chat import LINES as CHAT_LINES, SCENE_LABEL as CHAT_SCENES     # メッセージアプリの返信 (種類 x 状況)
    for k, t in CHAT_LINES.items():
        out[k] = {"scene": "メッセージの返信 / %s" % CHAT_SCENES[k.split(".", 1)[1]], "when": "", "text": t}
    from .topics import Topics                                              # 読んだ本・観た映画の話で, ジャンルの好き・苦手を口にする
    for kind, label in (("like", "好き"), ("dislike", "苦手")):
        out["topic.genre_" + kind] = {"scene": "話題 / 本・映画のジャンルが%s ({genre} にジャンル)" % label, "when": "",
                                      "text": Topics.REVEAL[kind]}
    from .hima import REVEAL as HIMA_REVEAL                                 # 「話したい」で弾んで, 好き・苦手を口にする
    for kind, label in (("like", "好き"), ("dislike", "苦手")):
        out["hima.reveal_" + kind] = {"scene": "話したい / 弾んで, 自分の%sなものを口にする ({genre} に系統. 文のみ, 📱 なし)" % label,
                                      "when": "", "text": HIMA_REVEAL[kind]}
    from .hima import OPINION as HIMA_OPINION                               # 知っている好みを, 意見として口にする (肯定・否定で返せる)
    for kind, label in (("like", "好き"), ("dislike", "苦手")):
        out["hima.opinion_" + kind] = {"scene": "話したい・会話 / %sなものについての意見を言う ({genre} に系統. 文のみ, 📱 なし)" % label,
                                       "when": "", "text": HIMA_OPINION[kind]}
    from .engine import App                                                 # 一緒にお出かけ中, 次の場所へ誘われて断る
    for kind, label in (("tired", "疲れている"), ("late", "夜遅い"), ("no", "いまの場所にいたい"),
                        ("keep", "移動の途中で行き先を変えようと言われて, このまま行きたい"),
                        ("fickle", "何度も行き先を変えられて, うんざり")):
        out["outing.move_no_" + kind] = {"scene": "お出かけ / 次の場所へ誘われて断る (%s)" % label, "when": "", "text": App.MOVE_NO[kind]}
    from .aim import LINES as AIM_LINES, SCENE as AIM_SCENES     # いられる時間: 何時までいられる？・もう少しいて (A71)
    for k, t in AIM_LINES.items():
        out[k] = {"scene": "いられる時間 / %s" % AIM_SCENES[k], "when": "", "text": t}
    from .parting import LINES as LEAVE_LINES, SCENE as LEAVE_SCENES     # 相手からの切り上げを引き止められて (A41)
    for k, t in LEAVE_LINES.items():
        out[k] = {"scene": "別れぎわ / %s" % LEAVE_SCENES[k], "when": "", "text": t}
    from .parting import MEAL_TEXT                                   # 食事の途中でも切り上げる (よっぽど帰りたい. S100 F28)
    for why, t in MEAL_TEXT.items():
        out["ap.leave_%s.call_meal" % why] = {"scene": "働きかけ「相手から切り上げ (%s)」/ 一緒に食べている途中・料理を待っている途中に言い出す" % why,
                                              "when": "", "text": t}
    from .msgreply import LINES as MR_LINES, SCENE_LABEL as MR_SCENES     # メッセージへの返事 (選んだ返事 x 受け取り方)
    for k, t in MR_LINES.items():
        out[k] = {"scene": "メッセージの返事 / %s" % MR_SCENES[k], "when": "", "text": t}
    from .msgreply import WHY_TEXT, WHY_BAD, WHY_LABEL      # 向こうからの「話そう」の理由ごとの誘い / 返事がよくなかったときの返し
    for why, label in WHY_LABEL.items():
        out["ap.msg_chat.call_" + why] = {"scene": "働きかけ「メッセージが届いた」/ 話そう (理由: %s)" % label, "when": "", "text": WHY_TEXT[why]}
        out["msgr.why.%s.bad" % why] = {"scene": "メッセージの返事 / 話そう (理由: %s) への返事がよくなかった" % label, "when": "",
                                       "text": WHY_BAD[why]}
    from .moneytalk import LINES as MT_LINES, SCENE_LABEL as MT_SCENES     # お金の使い方への口出し・どっちが出すか
    for k, t in MT_LINES.items():
        out[k] = {"scene": "お金のこと / %s" % MT_SCENES[k.split(".", 1)[1]], "when": "", "text": t}
    from .asktalk import LINES as AK_LINES, SCENE_LABEL as AK_SCENES     # 会話で聞く・お金の貸し借り (S84)
    for k, t in AK_LINES.items():
        out[k] = {"scene": "聞く・お金の貸し借り / %s" % AK_SCENES[k], "when": "", "text": t}
    from .moving import LINES as MV_LINES, SCENE_LABEL as MV_SCENES     # 引っ越し・家の場所 (S47. メッセージでは 📱 で包む)
    for k, t in MV_LINES.items():
        out[k] = {"scene": "引っ越し / %s" % MV_SCENES[k], "when": "", "text": t}
    from .shopwant import LINES as SW_LINES, SCENE_LABEL as SW_SCENES     # 一緒にいる店で「何か欲しい？」・相手から買ってくれる
    for k, t in SW_LINES.items():
        out[k] = {"scene": "一緒に買い物 / %s" % SW_SCENES[k.split(".", 1)[1]], "when": "", "text": t}
    from .rivalview import LINES as RV_LINES, SCENE_LABEL as RV_SCENES     # 嫉妬 段 2: お伺いの受け止め・察した・嘘 (A75)
    for k, t in RV_LINES.items():
        out[k] = {"scene": "ほかの人と会う / %s" % RV_SCENES[k.split(".", 1)[1]], "when": "", "text": t}
    from .visitmark import LINES as VM_LINES, SCENE_LABEL as VM_SCENES     # 来客の跡に気づく・同居相手との鉢合わせ (A68)
    for k, t in VM_LINES.items():
        out[k] = {"scene": "ほかの人と会う / %s" % VM_SCENES[k.split(".", 1)[1]], "when": "", "text": t}
    from .bind import LINES as BD_LINES, SCENE_LABEL as BD_SCENES     # 嫉妬 段 3: 予定を前もって言う・行かないでほしいへの返し (A77)
    for k, t in BD_LINES.items():
        out[k] = {"scene": "ほかの人と会う / %s" % BD_SCENES[k.split(".", 1)[1]], "when": "", "text": t}
    from .love import LINES as LV_LINES, SCENE_LABEL as LV_SCENES     # あなたとの恋愛: 保留の返事・別れ (A82. メッセージでは 📱 で包む)
    for k, t in LV_LINES.items():
        out[k] = {"scene": "恋愛 / %s" % LV_SCENES[k], "when": "", "text": t}
    from .peers import LINES as PE_LINES, SCENE_LABEL as PE_SCENES     # キャラどうしの仲: 話す・聞かれて答える (A76)
    for k, t in PE_LINES.items():
        out[k] = {"scene": PE_SCENES[k], "when": "", "text": t}
    from .aircon import LINES as AC_LINES, SCENE_LABEL as AC_SCENES     # 同居のエアコン争い (S58)
    for k, t in AC_LINES.items():
        out[k] = {"scene": "冷暖房 / %s" % AC_SCENES[k.split(".", 1)[1]], "when": "", "text": t}
    from .clean import LINES as CL_LINES, SCENE_LABEL as CL_SCENES     # 清潔さ: すぐ流したい・あなたの汗くささ (S67)
    for k, t in CL_LINES.items():
        out[k] = {"scene": "清潔 / %s" % CL_SCENES[k.split(".", 1)[1]], "when": "", "text": t}
    from .ambience import Music as AMB_MU, Scent as AMB_SC     # 音楽・香り (S61)
    for cls, name in ((AMB_MU, "音楽"), (AMB_SC, "香り")):
        for k, t in cls.LINES.items():
            out[k] = {"scene": "%s / %s" % (name, cls.SCENE_LABEL[k.split(".", 1)[1]]), "when": "", "text": t}
    from .quarrel import LINES as QR_LINES, SCENE_LABEL as QR_SCENES     # 意見が割れる・言い争い・仲直り
    for k, t in QR_LINES.items():
        out[k] = {"scene": "言い合い / %s" % QR_SCENES[k.split(".", 1)[1]], "when": "", "text": t}
    from .chores import LINES as CH_LINES, SCENE_LABEL as CH_SCENES     # 同居相手との家事の分担・さぼりへの返事
    for k, t in CH_LINES.items():
        out[k] = {"scene": "家事の分担 / %s" % CH_SCENES[k.split(".", 1)[1]], "when": "", "text": t}
    from .anniv import LINES as AN_LINES, SCENE_LABEL as AN_SCENES     # 誕生日・記念日 (会って / メッセージでは 📱 で包む)
    for k, t in AN_LINES.items():
        out[k] = {"scene": "誕生日・記念日 / %s" % AN_SCENES[k.split(".", 1)[1]], "when": "", "text": t}
    from .nori import LINES as NORI_LINES, SCENE_LABEL as NORI_SCENES     # メッセージのやりとりのノリが下がって切り上げる
    for k, t in NORI_LINES.items():
        out[k] = {"scene": "メッセージの返信 / %s" % NORI_SCENES[k.split(".", 1)[1]], "when": "", "text": t}
    from .phonetalk import LINES as CALL_LINES, SCENE_LABEL as CALL_SCENES     # 電話の対話 (切れ目・黙った・切り上げ・寝落ち)
    for k, t in CALL_LINES.items():
        out[k] = {"scene": CALL_SCENES[k], "when": "", "text": t if isinstance(t, str) else t[0]}
    from .facetalk import LINES as FACE_LINES, SCENE_LABEL as FACE_SCENES     # 対面の会話 (上の空・うたた寝・切り上げ. 無い場面は電話のセリフ)
    for k, t in FACE_LINES.items():
        out[k] = {"scene": FACE_SCENES[k], "when": "", "text": t if isinstance(t, str) else t[0]}
    from .posing import LINES as PO_LINES, SCENE_LABEL as PO_SCENES     # 相手からのポーズ・見せて・持ちかけ・感想への返し
    for k, t in PO_LINES.items():
        out[k] = {"scene": "ポーズ・見せて / %s" % PO_SCENES[k], "when": "", "text": t}
    from .solo import LINES as COOK_LINES, SCENE_LABEL as COOK_SCENES     # 作ってあげている間の相手のひと言 (S74)
    for k, t in COOK_LINES.items():
        out[k] = {"scene": "料理 / %s" % COOK_SCENES[k].split(" / ", 1)[1], "when": "", "text": t}
    from .dine import LINES as DINE_LINES, SCENE_LABEL as DINE_SCENES     # 一緒に店で食べる: 待つ・注文・料理が来た・食べ終えた (S75)
    for k, t in DINE_LINES.items():
        out[k] = {"scene": "外食 / %s" % DINE_SCENES[k], "when": "", "text": t}
    from .taste import LINES as TASTE_LINES, SCENE_LABEL as TASTE_SCENES     # 作ってあげたご飯の受け止め・好物を聞く・台所を借りる (S55)
    for k, t in TASTE_LINES.items():
        out[k] = {"scene": "料理 / %s" % TASTE_SCENES[k], "when": "", "text": t}
    from .cookby import LINES as CB_LINES, SCENE_LABEL as CB_SCENES     # ご飯を作ってもらう: 引き受ける・断る・分担の夕飯・できた (S72)
    for k, t in CB_LINES.items():
        out[k] = {"scene": "料理 / %s" % CB_SCENES[k].split(" / ", 1)[1], "when": "", "text": t}
    from .home import LINES as HOME_LINES, SCENE_LABEL as HOME_SCENES     # 家の様子への反応 (招いた相手・同居相手)
    for k, t in HOME_LINES.items():
        out[k] = {"scene": "家の様子 / %s" % HOME_SCENES[k], "when": "", "text": t}
    from .places import LINES as DROP_LINES, SCENE_LABEL as DROP_SCENES     # 約束なしに家を訪ねたとき
    for k, t in DROP_LINES.items():
        out[k] = {"scene": "訪問 / %s" % DROP_SCENES[k].split(" / ", 1)[1], "when": "", "text": t}
    from .askhelp import LINES as AH_LINES, SCENE_LABEL as AH_SCENES     # あなたが頼んだ手伝い: 来た・終えて求める・お金・貸し
    for k, t in AH_LINES.items():
        out[k] = {"scene": "頼んだ手伝い / %s" % AH_SCENES[k], "when": "", "text": t}
    from .visit import LINES as FV_LINES, SCENE_LABEL as FV_SCENES     # 相手の家での手伝い: 終えたときのお礼のひとこと・切り上げ・休憩の誘い
    for k, t in FV_LINES.items():
        out[k] = {"scene": "相手の家の手伝い / %s" % FV_SCENES[k], "when": "", "text": t}
    from .forfeit import LINES as FF_LINES, SCENE_LABEL as FF_SCENES     # 罰ゲーム: 受ける・断る・払う・渋る・券・本音
    for k, t in FF_LINES.items():
        out[k] = {"scene": "罰ゲーム / %s" % FF_SCENES[k], "when": "", "text": t}
    from .care import CARE_LINES, CARE_SCENE_LABEL     # 相手の風邪: 看病に来てくれた・品を渡された・看病してもらった
    for k, t in CARE_LINES.items():
        out[k] = {"scene": "看病 / %s" % CARE_SCENE_LABEL[k], "when": "", "text": t}
    from .stay import LINES as STAY_LINES, SCENE_LABEL as STAY_SCENES     # お泊り (ナレーションの offer_yes は除く)
    for k, t in STAY_LINES.items():
        if k in STAY_SCENES:
            out[k] = {"scene": "お泊り / %s" % STAY_SCENES[k], "when": "", "text": t}
    from .intimacy import LINES as IN_LINES, SCENE_LABEL as IN_SCENES     # NSFW モード (A90 段 1)
    for k, t in IN_LINES.items():
        out[k] = {"scene": "二人で過ごす (NSFW) / %s" % IN_SCENES[k], "when": "", "text": t}
    from .circle import LINES as CI_LINES, SCENE_LABEL as CI_SCENES     # 相手の交友関係 段 4 (打ち明ける・出ていく)
    for k, t in CI_LINES.items():
        out[k] = {"scene": "相手の交友関係 / %s" % CI_SCENES[k], "when": "", "text": t}
    from .familiar import LINES as FM_LINES, SCENE_LABEL as FM_SCENES     # 付き合いの長さの慣れ (A118)
    for k, t in FM_LINES.items():
        out[k] = {"scene": "デート / %s" % FM_SCENES[k], "when": "", "text": t}
    from .street import LINES as ENC_LINES     # 出先でのばったり (声をかけられる・立ち話・断られる)
    for k, t in ENC_LINES.items():
        out[k] = {"scene": "出先でのばったり / %s" % {"enc.call.first": "知らない人が声をかけてくる", "enc.call.again": "顔なじみが声をかけてくる",
                                                   "enc.call.known": "知り合いが声をかけてくる", "enc.chat": "立ち話",
                                                   "enc.decline": "急いでいると断られた",
                                                   "enc.join.invite": "立ち話のあと, 一緒に過ごそうと誘ってくる",
                                                   "enc.join.yes": "一緒に過ごそうと誘ったら, 応じた",
                                                   "enc.join.no": "一緒に過ごそうと誘ったら, 断られた",
                                                   "enc.spot_hi": "知り合いと一緒のところで声をかけられ, 紹介する ({who} に 友達の佐藤さん など)",
                                                   "enc.spot_hi_uneasy": "苦手な人と一緒のところで声をかけられた ({who} に 上司の佐藤さん など)"}[k], "when": "", "text": t}
    return out
