"""一人の時間 (誰とも一緒にいないとき / 同居していても「ちょっと一人になる」とき).

休む・家事・研鑽・外出は「始めて, 戻るまで」. 過ごした時間で結果が決まる.
- 休む / 家事 / 研鑽: 在席状態は「作業中」(busy) と同じ扱い (家にいる)
- 外出:             行き先 (core/places.py の表) を選ぶ. 行き先しだいですることが決まる (公園・河川敷ならぶらぶら歩く,
                    カフェならお茶, 店なら買い物, 水族館などは見て回る, 相手の家なら訪ねる). 在席状態は「外出中」(out).
                    店では, しばらくいると (品を選び終えたら) その場で買い物が済み, 済んだことが分かる (shop_tick).
                    済む前に店を出れば「まだ買い物の途中だった」. 済んだあともその場にいてよい. 行動パターンの買い物は今どおりまとめて
                    出かけている間 (画面を開いている間だけ) に偶然の出会いが起こりうる (補正はしない)
                    以前の「一人で散歩・一人で買い物・カフェで過ごす」(walk / shopping / cafe) は, 外出 + 行き先に読み替える
- 日記:              その場で書く. その日のログ (全キャラ + 一人の時間) から. LLM が有効なら LLM, 無ければ定型

一緒にいる相手がいれば, 既存の「ちょっと作業するね」「ちょっと出かけてくる」として声をかけ, 相手が反応する.
離れているなら, あなたの行動だけが記録される.
作業する・出かける・仕事に行く・寝る・席を外す (PLAIN) も同じ: そばに誰かいれば「〜してくるね」と告げ,
誰もいなければ告げる相手なしで, あなたの予定としてそうする. 一人の時間の記録と日記は data/worlds/<id>/mylog.json / diary.json.
"""
import math
import random
import re
import time
from datetime import date, datetime, timedelta

from . import cond, llm, store
from . import body as body_mod
from . import geo as geo_mod
from . import places as places_mod
from . import season as season_mod
from .home import PART_LABEL


def _lot_of(sl, iid):
    """料理をやめて食材をしまうとき: 取り出したときの日持ち (S83) を 1 回分返す (しまっても新しくはならない)."""
    for k in ("lots", "more_lots"):
        ls = sl.get(k) or []
        for x in ls:
            if x.get("id") == iid and int(x.get("n", 0)) > 0:
                x["n"] = int(x["n"]) - 1
                if x["n"] <= 0:
                    ls.remove(x)
                return [dict(x, n=1)]
    return None


STEP_HOME_WHY = "泊めてもらっている間は、家へは行けません（ほかの行き先なら出かけられます）"      # 地図 (core/outdoor.py) でも同じ文

KINDS = {
    "rest": {"label": "休む", "icon": "🛋", "mode": "busy", "doing": "休憩中", "go": "go_busy"},
    "chores": {"label": "家事をする", "icon": "🧹", "mode": "busy", "doing": "片付け中", "go": "go_busy"},
    "practice": {"label": "研鑽する", "icon": "📚", "mode": "busy", "doing": "研鑽中", "go": "go_busy"},
    "out": {"label": "外出", "icon": "🚶", "mode": "out", "doing": "外出中", "go": "go_out"},
    "jog": {"label": "ジョギング", "icon": "🏃", "mode": "out", "doing": "ジョギング中", "go": "go_out"},
    "read": {"label": "本を読む", "icon": "📖", "mode": "busy", "doing": "読書中", "go": "go_busy"},
    "movie": {"label": "映画を観る", "icon": "🎬", "mode": "busy", "doing": "映画を観ている", "go": "go_busy"},
    "tv": {"label": "テレビを観る", "icon": "📺", "mode": "busy", "doing": "テレビを観ている", "go": "go_busy"},
    "bath": {"label": "お風呂に入る", "icon": "🛁", "mode": "busy", "doing": "入浴中", "go": "go_busy"},     # S67. 家でだけ (泊まった相手の家では, 借りてから. core/stay.py)
    # 料理 (S74): 「食べる」の自炊・お世話の「ご飯を作る」から始める (一人の時間の一覧からは始めない). 時間が来たら出来上がる (cook_tick)
    "cook": {"label": "料理する", "icon": "🍳", "mode": "busy", "doing": "料理中", "go": "go_busy"},
}
# 料理の途中でも, 台所に立ったままできる誰かとのこと (コマンドの分類). これは料理を止めない. ほかは「料理をやめる」で終えてから.
# 相手からの話しかけに応じても料理は続く (応じた先のコマンドがこれ以外なら, そのコマンドで料理は途中でやめたことになる)
COOK_SIDE = ("会話", "見る")
COOK_PLAIN = 30.0    # 献立を選ばずに相手に作る (お世話の「ご飯を作る」) ときのふだんの分. 献立を選ぶのは S55
COOK_KEEP = 5.0       # 始めてこの分までにやめたら, 食材は戻す (まだ手をつけていない)
COOK_EARLY = 0.75     # 作る分のこの割合を過ぎてやめたら, 少し早めに切り上げて食べる
# 作ってあげている間の相手のひと言 (性格プリセットで差し替え. core/keys.py)
LINES = {"cook.wait": "ありがとうございます。楽しみに待ってますね。",
         "cook.help": "{fp}も何か手伝いましょうか？ 野菜を切るくらいならできますよ。",
         "cook.peek": "いい匂いがしてきました。あと少しですか？"}
SCENE_LABEL = {"cook.wait": "作ってあげる / 料理を始めたとき、待つと言う",
               "cook.help": "作ってあげる / 料理を始めたとき、手伝いを申し出る（申し出るだけ）",
               "cook.peek": "作ってあげる / 料理の途中に台所をのぞきに来る"}
# 店で買い物を済ませる時間 (分): 店ごとの, 見て回るふだんの長さ (中央値)・揺れ (長いほうに裾がある. 本屋・モールは長居しがち)・
# リストの品 1 つあたり (その店に売っているものだけ). コンビニに 15 分いることはまず無く, モールは 30 分ほどいることが多い
SHOP_BASE = {"convenience": (3, 0.3, 0.5), "station": (3, 0.3, 0.5), "drugstore": (7, 0.35, 0.8), "bookstore": (10, 0.5, 0.8),
             "supermarket": (10, 0.3, 0.9), "shopping_street": (15, 0.4, 1.0), "electronics": (20, 0.45, 1.0), "mall": (25, 0.45, 1.0),
             "car_dealer": (45, 0.35, 1.0), "boutique": (15, 0.45, 1.0), "used_clothes": (20, 0.5, 1.0),
             "sports_shop": (20, 0.4, 1.0), "costume_shop": (15, 0.45, 1.0), "kimono_shop": (20, 0.4, 1.0),
             "greengrocer": (7, 0.3, 0.8), "butcher": (7, 0.3, 0.8), "fishmonger": (7, 0.3, 0.8), "bakery": (7, 0.4, 0.9),
             "adult_shop": (12, 0.45, 0.8)}
places_mod.expand_keys(SHOP_BASE)   # 2 店目以降も同じ (A10)
READ_H, MOVIE_H = 1.5, 2.0      # 読み終える・観終わるのにかかる時間 (合計. 途中でやめても続きから. core/topics.py)
JOG_PLACES = ("park", "riverside", "town")       # 走れる行き先
# 以前の一人の外出 (行き先しだいの「外出」に吸収した). 戻ったときの結果の種類としては使う
LEGACY = {
    "walk": {"label": "一人で散歩", "icon": "🚶", "mode": "out", "doing": "散歩中", "go": "go_out"},
    "shopping": {"label": "一人で買い物", "icon": "🛍", "mode": "out", "doing": "買い物中", "go": "go_out"},
    "cafe": {"label": "カフェで過ごす", "icon": "☕", "mode": "out", "doing": "カフェで過ごし中", "go": "go_out"},
}
ALL_KINDS = dict(KINDS, **LEGACY)
# 外出は「何をしに出るか」で選ぶ (目的のない「出かける」は置かない). 同居相手がそばにいれば「ちょっと出かけてくる」と告げてから
# 告げる相手がいなくてもできる, あなたの予定 (そばに誰かいれば go_* として告げる)
PLAIN = {
    "busy": {"label": "作業する", "icon": "🖥", "mode": "busy", "go": "go_busy", "text": "作業を始めた"},
    "work": {"label": "仕事に行く", "icon": "💼", "mode": "work", "go": "go_work", "text": "仕事に出かけた"},
    "sleep": {"label": "寝る", "icon": "🌙", "mode": "sleep", "go": "go_sleep", "text": "寝ることにした"},
}
# 誰かと出かけている・相手の家にいる途中でもできる (寝る: 泊まっているとき).
# 「席を外す」(またね) は 11/29 になくした: 泊まっていない相手には解散と同じで, 同居相手には黙って閉じたときの罰を避けるためだけだった
OUT_WITH_OK = ("sleep",)
# 相手の家に泊まっている間は, 一人で外へ出られる (戻る先は相手の家. core/stay.py). 家ですることは相手の家ではしない
STEP_OUT_KINDS = ("out", "jog", "walk", "shopping", "cafe")
# 始める前のひと言 (core/home.py ask)
SAY = {"rest": "ちょっと休むね", "chores": "ちょっと家事するね", "practice": "ちょっと勉強するね", "read": "ちょっと本読むね",
       "movie": "ちょっと映画観るね", "tv": "ちょっとテレビ観るね", "out": "ちょっと出かけてくるね", "jog": "ちょっと走ってくるね",
       "task": "ちょっと内職するね", "cook": "ちょっとご飯作るね",
       "bath": "ちょっとお風呂入ってくるね"}
START_TEXT = {"rest": "ひと休みすることにした", "chores": "家事を始めた", "practice": "{skill}の練習を始めた",
              "walk": "一人で散歩に出た", "shopping": "一人で買い物に出た", "cafe": "一人でカフェに出かけた",
              "out": "{place}へ出かけた", "jog": "{place}へ走りに出た", "read": "本を読み始めた", "movie": "家で映画を観始めた",
              "tv": "テレビをつけた", "cook": "料理を始めた", "bath": "お風呂に入った"}
OWN_ACTIONS = ("_back", "work", "_return")
SKILL_LABEL = {"talk": "会話", "touch": "スキンシップ", "cook": "料理", "work": "仕事",
               "house": "家事", "care": "気配り", "groom": "身だしなみ", "budget": "やりくり", "write": "文章"}
PRACTICE_TEXT = {"talk": "話し方の本を読んだ", "touch": "マッサージのやり方を調べた", "cook": "料理の練習をした",
                 "work": "仕事の勉強をした",
                 "house": "家事の段取りを考えた", "care": "人の気持ちについての本を読んだ", "groom": "身だしなみを整える練習をした",
                 "budget": "家計の組み立て方を調べた", "write": "文章を書く練習をした"}


class Solo:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ 記録
    def mylog(self):
        return store.load(store.wpath("mylog.json"), []) or []

    def note(self, kind, text, now=None, **extra):
        log = self.mylog()
        e = {"t": now or time.time(), "kind": kind, "text": text}
        e.update(extra)
        log.append(e)
        store.save(store.wpath("mylog.json"), log[-500:])
        return e

    def current(self):
        p = self.app.presence.rec()
        return p.get("solo") if p.get("mode") in ("busy", "out") else None

    # ------------------------------------------------------------------ 始める
    def tell(self, kind, cid=None, tell=True):
        """一人のことを始める前に, そばにいる同居相手・家に招いている相手にひと言 (core/home.py ask).
        (告げた結果 or None, 黙って始める相手 or None). tell=False なら声をかけない (その間, 相手の寂しさが募る)."""
        group = "out" if ALL_KINDS.get(kind, {}).get("mode") == "out" or kind in LEGACY else "home"
        if tell is None:                    # 出先から次の行き先へ移るだけ (solo._move): 声はかけず, 黙って出たことにもしない
            return None, None
        if not tell:
            return None, self.app.home.tell_target(cid)[0]
        return self.app.home.ask(group, cid, time.time(), say=SAY.get(kind)), None

    def untold(self, who):
        """黙って始めた: 相手を覚えておく (その間の寂しさ. 次に在席が変わるまで). 招いた相手を残して出たなら, 留守番にも印."""
        if not who:
            return
        app = self.app
        p = app.presence.rec()
        p["untold"] = who
        w = app.bonds.with_rec()
        if w and w.get("cid") == who and w.get("mode") in ("guest", "visit") and w.get("left_t"):
            w["left_untold"] = True
        app.presence.save()

    def near(self, cid=None):
        """告げる相手: いまそばにいる人 (家にいる同居相手 / 会っている / 来ている) のうち,「誰かと」で選んでいる相手.
        いなければ None (一人)."""
        return self.app.target(cid)

    def _plain_ok(self, go, cid):
        """告げる相手がいなくても, その予定の条件 (時刻・あなたの体力・在席) を満たすか."""
        app = self.app
        try:
            a = app.action(go)
        except KeyError:
            return False
        if not cid:                   # 告げる相手がいない: あなた一人の条件 (時刻・在席・体力)
            return cond.check(a.get("when", ""), app.you_context())
        char, st = app.char(cid), app.state(cid)
        return cond.check(a.get("when", ""), app.context(char, st, datetime.now()))

    def _place(self, kind, place):
        if kind == "jog":
            if place not in JOG_PLACES:
                raise ValueError("どこを走るか選んでください")
            return place
        if kind != "out":
            return None
        if place not in self.app.places.out_choices():
            raise ValueError("行き先を選んでください")
        o = places_mod.open_state(place, datetime.now())
        if not o["open"]:
            raise ValueError("%sは閉まっています（%s）" % (self.app.places.label(place), o["note"]))
        return place

    def start(self, kind, skill=None, place=None, cid=None, how=None, frm=None, tell=True):
        """cid: 告げる相手 (そばにいる人の中から. 無ければ「誰かと」で選んでいる相手).
        how: 行き方 (walk / transit. 無ければおまかせ). frm: 出るところ (出先から移るとき. 無ければいまいる場所)."""
        app = self.app
        frm = frm or app.geo.where()
        why = app.blocked("solo")
        step = kind in STEP_OUT_KINDS and app.stay.can_step_out()       # 泊めてもらっている家から, 一人で出る
        if why and not ((kind in OUT_WITH_OK or step) and why == app.out_with()):
            raise ValueError(why)
        if step and places_mod.is_home(place or ""):
            raise ValueError(STEP_HOME_WHY)
        if app.call_now():                  # 電話の途中: 手が空くこと (家事・休む・歩き / 電車) だけ, ながらでできる (core/phonetalk.py)
            why = app.phonetalk.nagara_why("out" if kind in LEGACY else kind, how)
            if why:
                raise ValueError(why)
        if kind in ("out", "jog", "work") or kind in LEGACY:      # 家を出る (内職を一時停止したままなら, 先に終える)
            if app.stay_home():
                raise ValueError(app.stay_home())
        if kind == "cook":
            raise ValueError("料理は「食べる」の自炊か、お世話の「ご飯を作る」から始めます")
        if kind in PLAIN:
            return self.start_plain(kind, place, cid, how=how)
        if kind == "kakeibo":
            return self.kakeibo()
        if kind == "read" and str(skill or "").startswith("book:"):     # 技能の本を読む: その技能の研鑽 (本があると伸びやすい)
            from .items import PRACTICE_BOOK
            sk = skill[5:]
            if sk not in PRACTICE_BOOK or app.items.count(PRACTICE_BOOK[sk]) <= 0:
                raise ValueError("その本を持っていません")
            kind, skill = "practice", sk
        if kind == "read" and app.life.player_state().get("reading") and not app.items.reading_here():
            raise ValueError("読みかけの本は家に置いてある（カバンに入れておけば外でも読めます）")
        if kind == "read" and app.items.count("novel") <= 0 and not app.life.player_state().get("reading"):
            raise ValueError("読む本がない（小説は本屋や駅前などで買えます）")
        if kind in LEGACY:              # 以前の「散歩・買い物・カフェ」: 外出 + 行き先
            place = place or places_mod.LEGACY_DO[kind]
            kind = "out"
        if kind == "out" and places_mod.is_home(place):      # 相手の家を訪ねる
            self._place(kind, place)
            if app.places.with_why(place):
                raise ValueError(app.places.with_why(place))
            told, silent = self.tell("out", cid, tell)          # 家にいる相手に, 出る前にひと言 (core/home.py)
            if told and told["ans"] == "no":
                return {"started": None, "refused": True, "label": None, "act": None, "done": told["text"], "text": told["text"]}
            if frm != place:                                  # まず相手の家まで移動する (着いたら arrive_then)
                now = time.time()
                app.presence.declare("out", now)
                pr = app.presence.rec()
                pr["solo"] = {"kind": "out", "skill": None, "t": now}
                pr["place"] = place
                self.untold(silent)
                tr = app.geo.depart(place, how, now, then="visit", frm=frm)
                if tr:
                    text = "%sへ向かった（%sで%d分ほど）" % (app.places.label(place), geo_mod.HOW_LABEL[tr["how"]],
                                                     max(1, round((tr["arr"] - now) / 60)))
                    self.note("out", text, now)
                    return {"started": "out", "label": "%sへ移動中" % app.places.label(place), "act": None, "done": "（%s）" % text}
                return self.arrive_then("visit", place, now)          # 移動がいらなかった (すぐ着いた)
            return self._at_home_of(place)
        return self._start(kind, skill, place, cid, how, frm, tell)

    # ------------------------------------------------------------------ 料理 (S74)
    def cook_start(self, did=None, cid=None, now=None, koi=0, kara=0, n=1, eat=True):
        """料理を始める. did: 献立 (食材はここで取り出す). cid: 作ってあげる相手 (お世話の「ご飯を作る」).
        献立と相手の両方なら, 二人ぶん作って一緒に食べる (S55. koi / kara: 味付けの加減 -1〜1). 相手だけなら献立なし (ありあわせ).
        条件 (家にいる・食材がある・行動の条件) は呼ぶ側で確かめてある. 休んでいる途中なら, 休むは先に終える.
        n: 自分の自炊でまとめて作る回数 (S77. 1 回分を食べ, 残りは出来上がりで作り置きに).
        eat=False: 作るだけ (A87. 自分の自炊だけ. 食べる時間は無く, 出来上がりで n 回分すべてを作り置きに)."""
        app = self.app
        now = now or time.time()
        if app.call_now():
            why = app.phonetalk.nagara_why("cook")
            if why:
                raise ValueError(why)
        d = app.doing_now()
        if d and d["kind"] == "rest":
            app.come_back(quiet=True)
        p = app.presence.rec()
        if p.get("mode") != "none" and app.presence.at(now) not in ("here", "idle"):
            raise ValueError("いまは始められません（%s）" % app.presence.view(now)["label"])
        told, silent, res, said = None, None, None, None
        keep = False
        used2 = []
        fr_used = []                              # 相手の家: 相手の冷蔵庫から使った品 (S99. やめたときはそこへ戻す)

        def take():
            if cid and did and app.bonds.mode(cid) == "visit":       # 相手の家: カバンを先に, 足りない分を相手の冷蔵庫から
                got, fr = app.cookby.take_hers(app.chars[cid], app.state(cid), did, now)
                fr_used.extend(fr)
                return got
            return app.body.take(did)

        if cid and did:                           # 献立を選んで作ってあげる (S55): 二人ぶんの食材と時間. 出来上がったら一緒に食べる
            need = app.body.cook_minutes(did, two=True)
            eat = 0.0
            label = "%s（二人ぶん）" % next(x for x in body_mod.DISHES if x[0] == did)[1]
            used2 = take()
            lots2 = app.body.last_lots
        elif cid:                                 # 作ってあげる: 相手のひと言が答え (待つ・手伝いを申し出る)
            need = COOK_PLAIN * (1.0 - body_mod.COOK_SKILLED * min(1.0, app.life.skill("cook") / 100.0)) * body_mod.COOK_TWO \
                * random.uniform(0.9, 1.15)
            eat = 0.0                             # 食べる場面は, 出来上がりの「ご飯を作る」の反応で
            label = "%sのぶんのご飯" % app.chars[cid].get("name", "")
        else:
            told, silent = self.tell("cook", None, True)       # そばにいる相手に「ちょっとご飯作るね」(家事と同じ. core/home.py)
            if told and told["ans"] == "no":
                return {"started": None, "refused": True, "text": told["text"].strip("（）")}
            n = max(1, int(n or 1)) if did else 1
            keep = not eat
            need = app.body.cook_minutes(did, n=n)
            eat = 0.0 if keep else random.uniform(*body_mod.EAT_MIN[False])
            how = [x for x in ("%d回分" % n if n > 1 else "", "作り置き" if keep else "") if x]
            label = next(x for x in body_mod.DISHES if x[0] == did)[1] + ("（%s）" % "・".join(how) if how else "")
            near = self.near(None) if (told and told["live"] and told["ans"] == "ok") or not told else None
            if near:
                try:
                    res = app.act("go_busy", near)
                except ValueError:
                    res = None
            said = (told.get("entry") or {}).get("text") if told else None
        if not res:
            app.presence.declare("busy", now)
        p = app.presence.rec()
        p["solo"] = {"kind": "cook", "skill": None, "t": now, "dish": did, "need": round(need, 1), "eat": round(eat, 1),
                     "for": cid, "label": label, "used": take() if did else []}
        p["solo"]["lots"] = list(app.body.last_lots) if did else []      # 取り出した食材の日持ち (S83)
        if fr_used:
            p["solo"]["fridge"] = list(fr_used)
            app.save_state(cid)
        if did and not cid and keep:
            p["solo"]["keep"] = True              # 作るだけ (A87)
        if used2:
            p["solo"].update(used2=used2, koi=int(koi), kara=int(kara))
            p["solo"]["lots"] += lots2
        if did and not cid and int(n or 1) > 1:     # まとめて作る (S77): 残りの回数ぶんの食材も, ここで取り出す
            more, more_lots = [], []
            for _k in range(int(n) - 1):
                more.append(app.body.take(did))
                more_lots += app.body.last_lots
            p["solo"]["more"], p["solo"]["more_lots"] = more, more_lots
        app.presence.save()
        self.untold(silent)
        text = "%sを作り始めた（%d分ほど）" % (label, max(1, round(need)))
        self.note("cook", text, now)
        out = {"started": "cook", "label": "料理中", "act": res, "done": said, "text": text}
        if cid:
            out["entry"] = self._cook_line(cid, now, "wait")
        return out

    def _cook_line(self, cid, now, what):
        """作ってあげている間の相手のひと言 (wait: 始めたとき. 献身度・好意が高ければ手伝いを申し出る / peek: のぞきに来る)."""
        app = self.app
        char, st = app.chars[cid], app.state(cid)
        pm = st["params"]
        if what == "wait" and random.random() < min(0.6, max(0.0, 0.15 + 0.15 * app.attach.factor(char, st, "devotion")
                                                         + 0.2 * (float(app.traits(char).get("carer", 0.5)) - 0.5)
                                                         + (float(pm.get("affection", 50)) - 50) / 150.0)):
            what = "help"              # 献身度・世話焼き (carer)・好意が高いほど, 手伝いを申し出る (申し出るだけ)
        name = char.get("name", "")
        line = app.persona_text(char, "cook." + what) or LINES["cook." + what]
        text = "（%sが台所をのぞきに来た）「%s」" % (name, line) if what == "peek" else "「%s」" % line
        e = app.note_entry(char, st, now, "_cook_" + what, {"wait": "待っている", "help": "手伝いを申し出た", "peek": "台所をのぞきに来た"}[what],
                           "🍳", text)
        app.save_state(cid)
        return e

    def cooking(self):
        """料理の途中なら, その記録 (presence の solo). 無ければ None."""
        p = self.app.presence.rec()
        sl = p.get("solo") or {}
        return sl if p.get("mode") == "busy" and sl.get("kind") == "cook" else None

    def _cook_back(self, t):
        """料理を終えて, 何も重ねずに戻る (t に戻った. 心拍の時刻はそのまま)."""
        p = self.app.presence.rec()
        keep = {k: p.get(k) for k in ("beat", "input")}
        ll = self.app.presence.back(t)
        p.update({k: v for k, v in keep.items() if v})
        self.app.presence.save()
        return ll

    def cook_tick(self, now=None):
        """料理の途中: 作る分がたったら出来上がり, 料理の枠を終える (食べるなら, そこからは食事中. body.meal_begin) (心拍のたび. 閉じていた間も時刻で).
        作ってあげているなら, 途中で一度だけ相手がのぞきに来ることがあり, 出来上がったら「ご飯を作る」の反応. 知らせを返す (無ければ None)."""
        app = self.app
        now = now or time.time()
        sl = self.cooking()
        if not sl:
            return None
        done_t = sl["t"] + sl["need"] * 60
        cid = sl.get("for")
        if cid:
            if now < done_t:
                if "peek" not in sl and now >= sl["t"] + sl["need"] * 30:
                    pm = app.state(cid)["params"]
                    sl["peek"] = random.random() < min(0.5, 0.1 + float(pm.get("loneliness", 30)) / 250.0 + float(pm.get("affection", 50)) / 500.0)
                    app.presence.save()
                    if sl["peek"] and cid in app.bonds.company(now):
                        return {"text": None, "entry": self._cook_line(cid, now, "peek")}
                return None
            return self._cook_for_done(sl, done_t)
        if sl.get("ate"):                         # 以前の形 (食べている段が料理の枠の中にあった): 一度だけ食事中へ移す
            until = sl["ate"] + sl.get("eat", 0) * 60
            self._cook_back(min(now, sl["ate"]))
            if until > now:
                app.presence.rec()["meal"] = {"label": sl.get("label") or "ご飯", "t": round(sl["ate"], 1), "until": round(until, 1)}
                app.presence.save()
            return None
        if now < done_t:
            return None
        out = {}
        r = app.body.cook_at(sl["dish"], done_t, used=sl.get("used") or [], lots=sl.get("lots"), eat=not sl.get("keep"))
        extra = self._cook_keep(sl, done_t, r)
        app.life.tire(2)
        if sl.get("keep"):                    # 作るだけ (A87): 食事の記録ではなく, 料理の記録に
            self.note("cook", r["text"] + extra, done_t)
            rest = r["text"].split("。", 1)[1] + "。" if "。" in r["text"] else ""      # 「〜を作った」は「〜ができた」と重なる
            out["text"] = "🍳 %sができた。%s%s" % (sl["label"], rest, extra.lstrip("。"))
        else:
            self.note("meal", r["text"] + extra, done_t, id="e%d" % int(done_t * 1000), icon="🍳", name="自炊")
            out["text"] = "🍳 %sができた。%s%s" % (sl["label"], r["text"], extra)
        self._cook_back(done_t)
        out["ended"] = True                   # 料理の枠はここで終わる (食べ終えるまでは食事中)
        return out

    def _cook_keep(self, sl, t, r):
        """まとめて作った残りを作り置きにする (S77. 一度だけ). 書き足す言葉を返す.
        作るだけ (A87) なら, 食べるはずだった 1 回分も作り置きに."""
        more = sl.pop("more", None) or []
        lots = sl.pop("more_lots", None) or []
        if sl.get("keep") and not sl.get("kept"):
            sl["kept"] = True
            more = [sl.get("used") or []] + more
            lots = list(sl.get("lots") or []) + lots
            self.app.body.stock_add(sl["dish"], t, r["q"], r["fail"], more, lots=lots)
            return "。%d回分を作り置きにした" % len(more)
        if not more:
            return ""
        self.app.body.stock_add(sl["dish"], t, r["q"], r["fail"], more, lots=lots)
        return "。残りの%d回分は作り置きにした" % len(more)

    def _cook_for_done(self, sl, done_t):
        """作ってあげていたご飯ができた: 戻って, 相手に「ご飯を作る」(いまの反応・効き目・費用・画像). 相手がいなければ, 作っただけ."""
        app = self.app
        cid = sl["for"]
        self._cook_back(done_t)
        name = app.chars[cid].get("name", "")
        here = cid in app.bonds.company(done_t)
        meal = None
        if sl.get("dish"):                        # 献立つき (S55): あなたも食べる (食事の記録・お腹・栄養). 出来ばえは相手の手ごたえにも
            r = app.body.cook_at(sl["dish"], done_t, used=sl.get("used") or [], dirty=not here, lots=sl.get("lots"),
                                 share=cid if here else None)
            app.life.tire(2)
            self.note("meal", r["text"], done_t, id="e%d" % int(done_t * 1000), icon="🍳", name="自炊")
            meal = {"did": sl["dish"], "koi": sl.get("koi", 0), "kara": sl.get("kara", 0), "q": r["q"], "fail": r["fail"]}
        if here:
            app.cookby.fed_her(cid, done_t)          # 夕飯があなたの担当の日は, これで済み (S72)
            try:
                r = app.act("cook", cid, opts={"cooked": True, "meal": meal} if meal else {"cooked": True})
                return {"text": "🍳 %sのぶんのご飯ができた" % name, "act": r}
            except ValueError:
                pass
        text = "%sのぶんのご飯を作ったが、%sはもういなかった%s" % (name, name, "（一人で食べた）" if meal else "")
        self.note("cook", text, done_t)
        return {"text": "🍳 " + text}

    def cook_stop(self, sl, t):
        """料理を途中でやめた (戻る = 「料理をやめる」. 閉じていた間に戻ったときも). 結果 (一人の時間の結果の形) を返す."""
        app = self.app
        el = max(0.0, (t - sl["t"]) / 60.0)
        label = sl.get("label") or "料理"
        ate = False
        if sl.get("ate"):
            text = "食べ終えた"
        elif sl.get("for") and sl.get("used2") and el < COOK_KEEP:     # 献立つきで作ってあげる: 手をつける前なら食材はしまえる
            fr = list(sl.get("fridge") or [])          # 相手の冷蔵庫から使った品は, 冷蔵庫へ (S99)
            back = []
            for i in (sl.get("used") or []) + sl["used2"]:
                if i in fr:
                    fr.remove(i)
                    back.append(i)
                else:
                    app.items.add(i, 1, lots=_lot_of(sl, i))
            if back and sl["for"] in app.chars:
                app.cookby.fridge_put(app.chars[sl["for"]], app.state(sl["for"]), back)
                app.save_state(sl["for"])
            text = "%sを作るのをやめた。まだ手をつける前だったので、食材はしまった" % label
        elif sl.get("for"):
            text = "%sを作るのを途中でやめた" % label
        elif el < COOK_KEEP:
            for i in (sl.get("used") or []) + [x for u in sl.get("more") or [] for x in u]:
                app.items.add(i, 1, lots=_lot_of(sl, i))
            text = "%sを作るのをやめた。まだ手をつける前だったので、食材はしまった" % label
        elif el >= sl["need"] * COOK_EARLY:
            done = min(t, sl["t"] + sl["need"] * 60)
            r = app.body.cook_at(sl["dish"], done, used=sl.get("used") or [], lots=sl.get("lots"), q_mult=1.0 if el >= sl["need"] else 0.9,
                                 note="" if el >= sl["need"] else "少し早めに切り上げた", eat=not sl.get("keep"))
            app.life.tire(2)
            extra = self._cook_keep(sl, done, r)
            if sl.get("keep"):                    # 作るだけ (A87): 食べてはいない. 記録は下の「料理」で
                text = r["text"] + extra
            else:
                self.note("meal", r["text"] + extra, done, id="e%d" % int(done * 1000), icon="🍳", name="自炊")
                text, ate = r["text"] + extra, True
        else:
            app.home.add(dishes=3)
            text = "%sを作りかけでやめた。使った食材は戻らない" % label
        if not sl.get("ate") and not ate:
            self.note("cook", text, t)
        return {"kind": "cook", "hours": round(el / 60.0, 2), "place": None, "text": "（%s）" % text, "ate": ate}

    # ------------------------------------------------------------------ 出先に置いた乗り物を取りに行く (F14)
    FETCH_HOW = {"bicycle": "bike", "car": "car"}
    FETCH_LABEL = {"bicycle": "自転車", "car": "車"}

    def fetch_why(self, vid, now=None):
        """出先に置いてある自転車・車を, いま取りに行けない理由 (行けるなら None). 取りに行けるのは家にいるときだけ."""
        app = self.app
        now = now or time.time()
        if vid not in self.FETCH_HOW or app.items.count(vid) <= 0:
            return "持っていません"
        at = app.geo.veh_at(vid, now)
        if at == places_mod.HOME_ME:
            return "家にあります"
        if app.presence.rec().get("mode") != "none" or app.geo.where(now) != places_mod.HOME_ME or app.geo.moving(now):
            return "家にいるときに取りに行けます"
        why = app.blocked("solo") or app.stay_home() or (app.call_block() if app.call_now() else None)
        return why

    def fetch(self, vid, how=None, now=None):
        """出先 (店・駅など) に置いてきた自転車・車を取りに行く: そこまで歩き・電車・バス・タクシーで行き, 着いたらそれに乗って家へ.
        行き先の店が閉まっていても行ける (店の前の駐輪場・駐車場まで. 店の中のことはしない). 1 回の操作で, 取ってそのまま帰る."""
        app = self.app
        now = now or time.time()
        why = self.fetch_why(vid, now)
        if why:
            raise ValueError("%sを取りに行けません（%s）" % (self.FETCH_LABEL.get(vid, "乗り物"), why))
        if how in ("bike", "car", "run"):
            raise ValueError("取りに行く行き方は、歩き・電車・バス・タクシーから選んでください")
        at = app.geo.veh_at(vid, now)
        app.presence.declare("out", now)
        pr = app.presence.rec()
        pr["solo"] = {"kind": "out", "skill": None, "t": now, "fetch": vid}
        pr["place"] = at
        app.presence.save()
        tr = app.geo.depart(at, how, now, then="fetch:" + vid, frm=places_mod.HOME_ME)    # 家から (pos が無いと place = 行き先から出たことになる)
        if not tr:
            return self.arrive_then("fetch:" + vid, at, now)
        text = "%sを取りに%sへ向かった（%sで%d分ほど）" % (self.FETCH_LABEL[vid], app.places.label(at), geo_mod.HOW_LABEL[tr["how"]],
                                                max(1, round((tr["arr"] - now) / 60)))
        self.note("out", text, now)
        return {"started": "out", "label": "%sへ移動中" % app.places.label(at), "act": None, "done": "（%s）" % text, "travel": app.geo.view(now)}

    def _fetch_ride(self, vid, place, t):
        """取りに来た乗り物に乗って, 家へ向かう (着いたら come_back で戻る)."""
        app = self.app
        pr = app.presence.rec()
        pr["left"] = t
        lab = self.FETCH_LABEL.get(vid, "乗り物")
        try:
            tr = app.geo.depart(places_mod.HOME_ME, self.FETCH_HOW[vid], t, frm=place, direction="home")
            how_note = "%sに乗って" % lab
        except ValueError:                        # 家まで乗って帰るには遠い: おまかせで (駅まで乗って停める経路もある)
            tr = app.geo.depart(places_mod.HOME_ME, None, t, frm=place, direction="home")
            how_note = "家まで%sで帰るには遠いので、%sで" % (lab, geo_mod.HOW_LABEL[tr["how"]] if tr else "歩いて")
        if not tr:
            return self.app.come_back(at=t, arrived=True)
        text = "%sに着いて、%s家へ向かった（%d分ほど）" % (app.places.label(place), how_note, max(1, round((tr["arr"] - t) / 60)))
        self.note("out", text, t)
        return {"started": "out", "label": "家へ移動中", "act": None, "done": "（%s）" % text}

    def arrive_then(self, then, place, t):
        """移動して着いたときにすること (core/geo.py の tick から). 相手の家なら, 着いてから訪ねる.
        fetch:<乗り物>: 置いてきた乗り物を取りに来た. それに乗って家へ (F14)."""
        if str(then or "").startswith("fetch:"):
            return self._fetch_ride(then[6:], place, t)
        if then == "visit":
            p = self.app.presence.rec()
            p["mode"] = "none"                 # 玄関先に着いた (訪ねる処理は家を出るところから)
            p.pop("solo", None)
            return self._at_home_of(place, t)
        return None

    def _at_home_of(self, place, now=None):
        """相手の家に着いた: 植木の水やり / 約束の訪問 (玄関先で待つ) / 約束なしの訪問."""
        app = self.app
        if True:
            done = app.appoint.water_plants(place, now)       # 留守中の植木の水やり (会わない. 鍵を預かっている)
            if done:
                now = now or time.time()
                app.presence.declare("out", now)
                pr = app.presence.rec()
                pr["solo"] = {"kind": "out", "skill": None, "t": now}
                pr["place"] = place
                app.presence.save()
                app.solo.note("out", done.strip("（）"), now)
                return {"started": "out", "label": "%sへ" % app.places.label(place), "act": None, "done": done}
            if app.appoint.due_at(place, now):                # 約束の訪問: 玄関先で約束の時刻を待つ
                return app.appoint.arrive_home_of(place, now)
            return self._at_door(place, now)                  # 約束なし: 家の前まで. 会うかどうかはインターホンを鳴らしてから

    def _at_door(self, place, now=None):
        """約束なしに相手の家の前に着いた. まだ鳴らしていないので, 相手は来たことを知らない (判定なし).
        次は インターホンを鳴らす (door_ring) / 帰る / ほかへ / メッセージ."""
        app = self.app
        now = now or time.time()
        cid = places_mod.home_of(place)
        name = (app.chars.get(cid) or {}).get("name", "")
        text = "（%sの家の前に着いた）" % name
        app.presence.declare("out", now)
        pr = app.presence.rec()
        pr["solo"] = {"kind": "out", "skill": None, "t": now,
                      "door": {"cid": cid, "name": name, "kind": "front", "text": text, "t": now, "seen": False}}
        pr["place"] = pr["pos"] = place
        app.presence.save()
        self.note("out", text.strip("（）"), now)
        return {"started": "out", "label": "%sの家の前" % name, "act": None, "done": text, "text": text}

    def door_ring(self, now=None, sorry=False):
        """家の前でインターホンを鳴らす: ここで初めて, 在宅か・出てくるか・迎えてくれるかの判定 (App.drop_in). 着くごとに一度.
        sorry: 出てきたら「急にごめんね」と先に謝る (A119)."""
        app = self.app
        now = now or time.time()
        pr = app.presence.rec()
        d = (pr.get("solo") or {}).get("door") or {}
        if pr.get("mode") != "out" or app.geo.moving(now) or d.get("kind") != "front" \
                or app.geo.where(now) != "home:" + str(d.get("cid")):
            raise ValueError("相手の家の前にいるときに鳴らせます")
        was = {k: pr.get(k) for k in ("mode", "solo", "since")}
        pr["mode"] = "none"                    # 玄関先から訪ねる (arrive_then の visit と同じ. 出てこなければ drop_in がまた外出にする)
        pr.pop("solo", None)
        try:
            return app.drop_in(d["cid"], now, sorry=bool(sorry))
        except Exception:                      # 途中で落ちたら玄関先に戻す (戻さないと「家にいる」になり, 自宅へ移ったように見えた)
            pr.update(was)
            app.presence.save()
            raise

    def bath_at_host(self):
        """相手の家に泊まっていて, お風呂を借りた (core/stay.py が頼み・答えを済ませてから). 声はもうかけてある."""
        return self._start("bath", None, None, None, None, None, tell=False, host=True)

    def bath_with(self, host=False):
        """相手と一緒にお風呂に入る (core/stay.py together_done. A101): 一緒に入るので, 声をかけず・黙って始めたことにもしない (tell=None).
        host: 相手の家 (泊まっている夜). あなたの家・同居の家なら False."""
        return self._start("bath", None, None, None, None, None, tell=None, host=host)

    def _start(self, kind, skill, place, cid, how, frm, tell=True, host=False):
        app = self.app
        k = KINDS.get(kind)
        if not k:
            raise ValueError("一人でできることではありません: %s" % kind)
        if kind == "practice" and str(skill or "").startswith("qual:"):
            from .quals import QUALS
            if skill[5:] not in QUALS or app.quals.has(skill[5:]):
                raise ValueError("その資格の勉強はできません")
            if QUALS[skill[5:]].get("place"):
                raise ValueError("%sは家では勉強できません（%sに通う）" % (QUALS[skill[5:]]["label"], app.places.label(QUALS[skill[5:]]["place"])))
        elif kind == "practice" and skill not in SKILL_LABEL:
            raise ValueError("何を練習するか選んでください")
        if kind == "chores" and skill and skill not in PART_LABEL:
            raise ValueError("何を片付けるか選んでください")
        if kind == "bath":
            why = app.body.bath_why(home=host or app.body.at_home())
            if why:
                raise ValueError(why)
        place = self._place(kind, place)
        p = app.presence.rec()
        if p.get("mode") not in ("none",) and app.presence.at(time.time()) not in ("here", "idle"):
            raise ValueError("いまは始められません（%s）" % app.presence.view(time.time())["label"])
        told, silent = self.tell(kind, cid, tell)                    # そばにいる相手に, 始める前にひと言 (core/home.py)
        if told and told["ans"] == "no":
            return {"started": None, "refused": True, "label": None, "act": None, "done": told["text"], "text": told["text"]}
        now = time.time()
        res = None
        # 同居相手が「どうぞ」: いつもの「ちょっと出かけてくる」「作業するね」の反応で. 招いた相手の答え・黙って始めるなら, 反応は重ねない
        cid = self.near(cid) if (told and told["live"] and told["ans"] == "ok") or (not told and tell) else None
        if cid:
            # 一緒にいる相手には声をかけていく (既存の「ちょっと作業するね」「ちょっと出かけてくる」と同じ)
            try:
                res = app.act(k["go"], cid)
            except ValueError:
                res = None
        if not res:
            app.presence.declare(k["mode"], now)
        p = app.presence.rec()
        p["solo"] = {"kind": kind, "skill": skill, "t": now}
        if place:
            p["place"] = place
            if not places_mod.is_home(place) and places_mod.solo_kind(place) == "shopping":    # 店: 品を選び終えるまでの時間
                p["solo"]["shop_need"] = round(self.shop_minutes(place, now), 1)
        app.presence.save()
        self.untold(silent)
        tr = app.geo.depart(place, "run" if kind == "jog" else how, now, frm=frm) if place else None
        if k["mode"] == "out":
            app.life.train("groom", 0.15)           # 出かける前に整える
        self.note(kind, ("資格の勉強を始めた" if str(skill or "").startswith("qual:") else START_TEXT[kind]).replace("{skill}", SKILL_LABEL.get(skill or "", ""))
                  .replace("{place}", app.places.label(place) if place else ""), now)
        said = (told.get("entry") or {}).get("text") if told else None      # 招いた相手の答え (同居相手の「どうぞ」は act の反応で)
        if tr:
            mins = max(1, round((tr["arr"] - now) / 60))
            return {"started": kind, "label": "%sへ移動中" % app.places.label(place), "act": res, "travel": app.geo.view(now),
                    "done": None if res else (said + "\n" if said else "") + "（%sへ向かった。%sで%d分ほど%s）" % (
                        app.places.label(place), geo_mod.HOW_LABEL[tr["how"]], mins, "・%s円" % format(tr["fare"], ",") if tr["fare"] else "")}
        return {"started": kind, "label": k["doing"], "act": res, "done": said}

    def kakeibo(self, now=None):
        """家事の「家計簿をつける」(15 分ほど. その場で済む): 前につけたときから今までの出入りを書き込む (日を空けるほど, うろ覚え)."""
        app = self.app
        now = now or time.time()
        if not app.activity.home_free(now):
            raise ValueError("家計簿は家でつけます")
        r = app.kakeibo.write(now)
        app.life.tire(1)
        self.note("kakeibo", r["text"], now, id="k%d" % int(now * 1000), icon="📒", name="家計簿")
        return {"started": None, "label": "家計簿", "done": r["text"], "kakeibo": r}

    # ------------------------------------------------------------------ 店での買い物 (画面を開いている外出)
    def _shop_items_here(self, place):
        from .items import CATALOG
        from .items import sold_at
        return sum(1 for i in self.app.items.ps()["shop_list"] if CATALOG.get(i) and sold_at(CATALOG[i], place))

    def shop_minutes(self, place, now=None, more=False):
        """店に着いてから買い物を済ませるまでの時間 (分): 店ごとの見て回る長さ (ふだんの長さのまわりに揺れる. 長居することも) +
        その店に売っているリストの品の数 + レジ (混む時間は長め). 売っていない品は数えない.
        more: 買い足し (一度済ませたあと, 同じ店で): 見て回る長さは入れず, 品の数とレジだけ."""
        med, sigma, per = SHOP_BASE.get(place, (6, 0.35, 0.8))
        crowd = 1.0
        pl = places_mod.PLACES.get(place)
        if pl:
            crowd = float(pl["crowd"].get(self.app.phase_at(datetime.fromtimestamp(now or time.time())).get("id", "noon"), 1.0))
        browse = 0.0 if more else min(random.lognormvariate(math.log(med), sigma), 3 * med)
        return browse + per * random.uniform(0.8, 1.2) * min(self._shop_items_here(place), 15) + random.uniform(0.5, 2.0) * max(0.5, crowd)

    def shop_typical(self, place):
        """その店でのふだんの買い物の長さ (分. 揺れなし): 閉じていた間に「切り上げた」かを見る目安."""
        med, _, per = SHOP_BASE.get(place, (6, 0.35, 0.8))
        return med + per * min(self._shop_items_here(place), 15) + 1.2

    def shop_tick(self, now=None):
        """店に出かけていて, 品を選び終える時間がたったら, その場で買い物を済ませる (心拍のたび). 済んだら結果を返す."""
        app = self.app
        now = now or time.time()
        p = app.presence.rec()
        sl = p.get("solo") or {}
        place = p.get("place")
        if p.get("mode") != "out" or sl.get("kind") != "out" or sl.get("shop_done") \
                or places_mod.is_home(place or "") or places_mod.solo_kind(place) != "shopping" or p.get("travel"):
            return None
        need = sl.setdefault("shop_need", round(self.shop_minutes(place, now), 1))
        t_at = sl.get("shop_from") or p.get("arrived", sl.get("t", now))      # 店に着いてから (買い足しなら, 買い足すと決めてから)
        if now - t_at < need * 60:
            return None
        res = self.merge_prev(sl, self._shop_now(place, (now - t_at) / 3600.0, now))
        sl["shop_done"] = res
        app.presence.save()
        self.note("shopping", "%sで%sを終えた。%s" % (res["label"], "買い足し" if res.get("again") else "買い物", res["round_text"]), now, place=place)
        return res

    @staticmethod
    def merge_prev(sl, res):
        """買い足しの結果に, それまでの買い物 (sl["shop_prev"]) を合わせる (帰ったときの記録は両方. 知らせは今回の分も分かる)."""
        res["round_text"] = res["text"]
        res["round"] = list(res["bought"])
        prev = sl.pop("shop_prev", None)
        if not prev:
            return res
        res["again"] = True
        res["bought"] = list(prev.get("bought") or []) + res["bought"]
        res["total"] = int(prev.get("total") or 0) + res["total"]
        if not prev.get("bought"):                     # 前は何も買えなかった (リストに無かった など): 今回の分だけ
            return res
        res["text"] = "%s。そのあと買い足した（%s）" % (prev.get("text", ""), res["text"]) if res["round"] or not res.get("nothing") \
            else "%s。買い足そうとしたが、%s" % (prev.get("text", ""), res["nothing"])
        return res

    def shop_more_why(self, now=None):
        """いまの店で買い足せない理由 (買い足せるなら None): 店で一度買い物を済ませたあと, その店で売っている品がリストにあるとき."""
        p = self.app.presence.rec()
        sl = p.get("solo") or {}
        place = p.get("place")
        if p.get("mode") != "out" or sl.get("kind") != "out" or not sl.get("shop_done") or p.get("travel") \
                or places_mod.is_home(place or "") or places_mod.solo_kind(place) != "shopping":
            return "店で買い物を済ませたあとに買い足せます"
        if not self._shop_items_here(place):
            return "この店で売っている品が買うものリストにありません"
        return None

    def shop_more(self, now=None):
        """同じ店で買い足す: 済んだ買い物を取っておき, リストのこの店の品を選び直す (品の数とレジの時間. 済んだら shop_tick で知らせる)."""
        app = self.app
        now = now or time.time()
        why = self.shop_more_why(now)
        if why:
            raise ValueError(why)
        p = app.presence.rec()
        sl = p["solo"]
        sl["shop_prev"] = sl.pop("shop_done")
        sl["shop_from"] = now
        sl["shop_need"] = round(self.shop_minutes(p["place"], now, more=True), 1)
        app.presence.save()
        self.note("shopping", "%sで買い足すことにした" % app.places.label(p["place"]), now, place=p["place"])
        return {"ok": True, "shop_wait": int(sl["shop_need"] * 60)}

    def _shop_now(self, place, h, now):
        """店で買い物を済ませる. 買うものがなかったとき (リストが空・この店に売っていない・全部品切れ) も, そうと分かる結果に."""
        from .items import CATALOG, sold_at
        app = self.app
        want = dict(app.items.ps()["shop_list"])
        here = [i for i in want if i in CATALOG and sold_at(CATALOG[i], place)]      # 2 店目 (supermarket:2 など) も種類で見る
        bought, missed = app.items.shop(place, h, now)
        listed = [b for b in bought if not b.get("impulse")]
        nothing = None
        if not listed:
            if not want:
                nothing = "買うものリストは空だった"
            elif not here:
                nothing = "リストの品（%s）は、この店には売っていなかった" % "、".join(CATALOG[i]["name"] for i in want if i in CATALOG)
            else:
                nothing = "リストの品は、品切れ・お金が足りない・安くなっていない（安ければの品）で買わなかった"
        text = app.items.describe(bought, missed)
        if nothing:
            text = "この店で買うものはなかった（%s）" % nothing + ("。" + text if text else "")
        elsewhere = [CATALOG[i]["name"] for i in want if i in CATALOG and i not in here] if listed or here else []
        return {"t": now, "place": place, "label": app.places.label(place), "bought": bought, "missed": missed,
                "total": sum(b["price"] for b in bought), "nothing": nothing, "text": text, "seen": False,
                "elsewhere": elsewhere}

    def shop_ack(self):
        """買い物を終えた知らせを読んだ (閉じる)."""
        sl = self.app.presence.rec().get("solo") or {}
        if sl.get("shop_done"):
            sl["shop_done"]["seen"] = True
            self.app.presence.save()
        return {"ok": True}

    def door_ack(self):
        """相手の家の玄関先での知らせ (留守・出てこない・断られた) を読んだ (閉じる. 残件 F17)."""
        sl = self.app.presence.rec().get("solo") or {}
        if sl.get("door"):
            sl["door"]["seen"] = True
            self.app.presence.save()
        return {"ok": True}

    def move(self, place, now=None, how=None):
        if self.app.freetable.busy():
            raise ValueError("%sの途中です（終えるか、卓の「やめる」で抜けてから）" % self.app.freetable.busy())
        return self._move(place, now, how)

    def _move(self, place, now=None, how=None):
        """出かけている先・職場から, ほかの行き先へ (いまの外出・仕事の結果を出して, そのまま出かける. 場所どうしの距離の移動).
        向かう途中・帰る途中なら, いまの地点から (電車・バスに乗っていれば次の駅で降りて. core/geo.py の midway)."""
        app = self.app
        now = now or time.time()
        p = app.presence.rec()
        mode = p.get("mode")
        if mode not in ("out", "work") or (mode == "work" and not p.get("travel") and not app.geo.away(now)):
            raise ValueError("いまは出かけていません")
        if app.stay_home():
            raise ValueError(app.stay_home())
        if mode == "out" and place != places_mod.HOME_ME and place == app.geo.base():
            return app.come_back(how=how)      # 泊めてもらっている家を選んだ: 戻る (core/stay.py)
        self._place("out", place)
        frm = app.geo.where(now)
        tr = p.get("travel")
        if tr and tr.get("to") == place:
            raise ValueError("いま%sへ向かっています" % app.places.label(place))
        if not tr and frm == place:
            raise ValueError("いまここにいます")
        refund = 0
        if tr:                                 # 向かう途中・帰る途中で行き先を変える: いまの地点から
            frm = app.geo.cut(now)
            refund = app.geo.last_refund
            if tr.get("dir") == "go":          # 着く前にやめた: その場所にはいなかった (帰る途中なら, 着いた・出た時刻は入っている)
                p["arrived"] = p["left"] = now
        if mode == "work":                     # 仕事・バイト・頼まれごとを終えて (働いた時間ぶん), そのまま
            res = app.come_back(arrived=True, onward=True)
            res = {"text": self._entry_text(res)} if res else None
        else:
            ll = app.presence.back(now)
            res = self.finish(ll) if ll else None
        r = self.start("out", place=place, how=how, frm=frm, tell=None)     # もう出ている: 家にいる人に声をかけ直さない
        r["solo"] = res
        if refund and r.get("done"):
            r["done"] = r["done"].rstrip("）") + "。途中でやめた分の%s円は払わずに済んだ）" % format(refund, ",")
        return r

    @staticmethod
    def _entry_text(r):
        """come_back の結果から, 画面に出す一行."""
        e = r.get("entry") or {}
        t = (e.get("text") or r.get("text") or "").replace("\n", " ")
        return t[1:-1] if t.startswith("（") and t.endswith("）") else t

    def start_plain(self, kind, place=None, cid=None, how=None, dest=None):
        """作業する・出かける・仕事に行く・寝る・席を外す. そばに誰かいれば告げて, いなければ一人で.
        仕事は職場 (dest: アルバイト先など) まで通う (core/geo.py)."""
        app = self.app
        k = PLAIN[kind]
        frm = app.geo.where()
        if kind == "busy" and not app.bonds.living():
            raise ValueError("一人暮らしでは「作業する」はありません（同居している相手に、作業中と伝えるためのものです）")
        place = self._place(kind, place)
        if kind == "work" and app.body.level() >= 3:
            raise ValueError("寝込むほどつらくて、仕事に行けそうにない（休むか、病院へ）")
        cid = self.near(cid)
        if cid:
            r = app.act(k["go"], cid)
            if place and app.presence.rec().get("mode") == "out":
                app.presence.rec()["place"] = place
                app.presence.save()
            if kind == "work" and app.presence.rec().get("mode") == "work":
                app.geo.depart(dest or "office", how, frm=frm)
            return {"started": kind, "label": k["label"], "act": r}
        if not self._plain_ok(k["go"], None):
            raise ValueError("いまは「%s」できません（%s）" % (k["label"], app.action(k["go"]).get("when", "")))
        now = time.time()
        app.presence.declare(k["mode"], now)
        if place:
            app.presence.rec()["place"] = place
            app.presence.save()
        tr = app.geo.depart(dest or "office", how, now, frm=frm) if kind == "work" else None
        self.note(kind, k["text"], now)
        if tr:
            return {"started": kind, "label": k["label"], "act": None, "travel": app.geo.view(now),
                    "done": "（%sへ向かった。%sで%d分ほど）" % ("職場" if not dest else app.places.label(dest), geo_mod.HOW_LABEL[tr["how"]],
                                                       max(1, round((tr["arr"] - now) / 60)))}
        return {"started": kind, "label": k["label"], "act": None}

    # ------------------------------------------------------------------ 戻ったとき (come_back から)
    def finish(self, ll):
        """ll: presence.back() の結果. 一人の時間だったら結果を返す (なければ None)."""
        sl = ll.get("solo")
        if not sl or sl.get("parted"):          # 別れて家へ帰ってきただけ (core/bonds.py)
            return None
        if sl.get("fetch"):                     # 置いてきた乗り物を取りに行った (F14): 店の中のこと (食事・買い物・入場) はしていない
            vid = sl["fetch"]
            place = ll.get("place")
            now_at = self.app.geo.veh_at(vid, ll.get("back", time.time()))
            where, lab = self.app.places.label(place) if place else "出先", self.FETCH_LABEL.get(vid, "乗り物")
            text = "%sに置いていた%sを取ってきた" % (where, lab) if now_at == places_mod.HOME_ME \
                else "%sに置いていた%sを、%sまで乗ってきた" % (where, lab, self.app.places.label(now_at)) if now_at != place \
                else "%sに置いている%sを取りに行ったが、乗って帰らなかった" % (where, lab)
            self.note("out", text, ll.get("back", time.time()), hours=0, place=place)
            return {"kind": "out", "hours": 0, "place": place, "text": "（%s）" % text, "fetch": vid}
        if sl.get("kind") == "cook":            # 料理を途中でやめた (S74)
            return self.cook_stop(sl, ll.get("back", time.time()))
        h = max(0.0, float(ll.get("h_at", ll.get("h", 0))))     # その場所にいた時間 (移動の時間は入れない)
        shop = sl.get("shop_done")
        if sl["kind"] == "out" and "arr" in ll and ll.get("left", ll["arr"]) - ll["arr"] < 30 and not shop:
            # 着く前に引き返した・行き先を変えた: その場所でのこと (入場料・食事・買い物など) はしていない
            place = ll.get("place")
            text = "%sには行かなかった" % self.app.places.label(place) if place else "出かけるのをやめた"
            self.note("out", text, ll.get("back", time.time()), hours=0, place=place)
            return {"kind": "out", "hours": 0, "place": place, "text": "（%s）" % text}
        back = ll.get("back", time.time())
        if not shop and sl.get("shop_prev"):          # 買い足しの途中で出た / 閉じていた: 選び終える時間がたっていれば済んでいる
            hm = max(0.0, (min(back, ll.get("left", back)) - sl.get("shop_from", back)) / 3600.0)
            if hm * 60 >= sl.get("shop_need", 0):
                shop = self.merge_prev(sl, self._shop_now(ll.get("place"), hm, back))
            else:
                shop = dict(sl["shop_prev"])
                shop["text"] = (shop.get("text") or "") + "（買い足しは途中でやめた）"
        if not shop and sl.get("shop_need") and h * 60 >= sl["shop_need"]:
            # 品を選び終える時間は店にいた (心拍の間に済んでいた / 画面を閉じた時点で済んでいた): そこで買い物は済んでいる
            shop = self._shop_now(ll.get("place"), h, back)
        return self.result(sl["kind"], h, ll.get("back", time.time()), sl.get("skill"), ll.get("place"), phone=bool(sl.get("phone")),
                           ate=bool(sl.get("ate")), shop=shop or "pending")

    def result(self, kind, h, now, skill=None, place=None, ate=False, shop=None, phone=False):
        """shop: 店での買い物の済み具合 (画面を開いての外出から). None = その場で買う (行動パターン) / "pending" = 済む前に店を出た /
        辞書 = 店にいる間に済んだ結果 (shop_tick)."""
        """一人の時間を h 時間過ごした結果 (画面を開いての一人の時間と, オフラインの行動パターンの両方で使う)."""
        app, L = self.app, self.app.life
        jit = random.uniform(0.6, 1.2)          # 同じ時間でも, はかどる日とそうでない日がある
        note_kind = kind
        if kind == "out":                       # 外出: 行き先しだいで, したことが決まる
            place = place if place in places_mod.PLACES else "town"
            kind = places_mod.solo_kind(place)
        elif kind in LEGACY:
            place = place or places_mod.LEGACY_DO[kind]
        where = places_mod.PLACES.get(place, {}).get("label", "") if place else ""
        out = {"kind": kind, "hours": round(h, 2), "place": place}
        if kind == "rest":
            text = "%s休んだ。少し体が軽くなった" % _dur(h)       # 回復は時間経過 (life.tick_world) で済んでいる
        elif kind == "bath":                    # お風呂 (S67): 18 分ほどで, すっかりきれいに
            got = app.body.bathe(h, now)
            text = "%sお風呂に入った%s" % (_dur(h), "。さっぱりした" if app.body.clean() >= 95 else "。汗は少し流せた" if got >= 5 else "けれど、すぐに出た")
        elif kind == "read":                    # 小説を読む (読みかけは続きから. 読み終えると話題に. 開いた本は使う)
            try:
                text = "%s%s" % (_dur(h), app.topics.read(h, now, READ_H, genre=skill))
            except ValueError as e:
                text = str(e)
        elif kind == "movie":                   # 家で映画を観る (配信. 観かけは続きから. 観終えると話題に)
            text = "%s%s" % (_dur(h), app.topics.watch(h, now, MOVIE_H, genre=skill))
        elif kind == "tv":                      # テレビ: 観ていた間の番組 (時間帯で決まる). 観た番組は話題に・連続ドラマの回 (S61 段 2)
            text = "%s%s" % (_dur(h), app.tv.watch_solo(now - h * 3600, now))
        elif kind == "chores":
            L.tire(4 * h)
            soap = app.items.use_time("detergent", h)           # 洗剤があるとはかどる (家事の時間ぶん減る. 途中で切れたら, そのぶんだけ)
            part = skill if skill in PART_LABEL else None        # 一つだけ (洗い物・洗濯など) なら, そこだけ
            how = app.home.chores(h, soap, jit * (0.85 + 0.35 * L.skill_soft("house")) * (0.85 if phone else 1.0), part, now)   # 電話しながらだと, 少しはかどらない   # 家が片付く (家事スキルで少しはかどる)
            app.chores.did_mine(part, h, now)              # 同居の分担: あなたの担当を片付けた / 相手の担当を代わりにやった
            L.train("house", min(2.0, 0.8 * h)) if h >= 0.25 else 0
            text = "%s家事をした。%s（%s）" % (_dur(h), "部屋がすっきりした" if soap >= 1 else "途中で洗剤が切れて、終わりのほうははかどらなかった" if soap > 0
                                              else "洗剤が切れていて、思うようにははかどらなかった", how)
            text += app.home.notice_chores(h, soap, now, jit)      # 同居相手が気づくかどうかは偶然
        elif kind == "practice" and str(skill or "").startswith("qual:"):      # 資格の勉強
            L.tire(3 * h)
            text, gain = app.quals.study(skill[5:], h * jit)
            out["skill"] = gain
            text = "%s%s" % (_dur(h), text)
        elif kind == "practice":
            sk = skill or "talk"
            L.tire(3 * h)
            from .items import PRACTICE_BOOK
            book = app.items.count(PRACTICE_BOOK[sk]) > 0           # その分野の本・教材があると伸びやすい (減らない)
            gain = L.train(sk, min(3.0, 1.2 * h) * jit * (1.5 if book else 1.0)) if h >= 0.25 else 0
            out["skill"] = {sk: gain}
            text = "%s%s%s。%sが%s" % (_dur(h), "本を見ながら" if book else "", PRACTICE_TEXT[sk], SKILL_LABEL[sk],
                                       "少し伸びた" if gain >= 0.1 else "伸びた気はあまりしない")
        elif kind == "jog":
            hv = season_mod.tire_mult(season_mod.temp(datetime.fromtimestamp(now - h * 1800)))     # 猛暑・極寒はこたえる (S39)
            L.tire(min(40.0 * hv, 8 * h * hv))       # 走るのは疲れる (体は動かした: body.step)
            text = "%s%sを走った。%s" % (_dur(h), where, "息が上がったけれど、すっきりした" if h < 1.5 else "走りすぎて、へとへとだ")
            text += self._wet(place, h, now)
        elif kind == "walk":
            ef = places_mod.effort(place)            # 山道・砂浜は, 同じ時間でも疲れる (運動にもなる: body.step)
            L.tire(2 * h * ef * season_mod.tire_mult(season_mod.temp(datetime.fromtimestamp(now - h * 1800))))   # 猛暑・極寒 (S39)
            text = "%s%s一人で%s" % (_dur(h), where + "を" if where else "",
                                   "歩いた。足が重い" if ef >= 1.8 and h >= 1 else "ぶらぶらした")
            text += self._wet(place, h, now)
        elif kind == "eat":                     # 食べに行った: そこで食べていなければ, 帰る前に何か食べる
            L.tire(1 * h)
            if ate:
                text = "%s%sで食事をした" % (_dur(h), where)
            else:
                menu = [m for m in app.body.menu(place, now) if m["price"] <= L.player_state()["money"]]
                if menu:
                    t_eat = max(now - h * 3600, now - max(x[1] for x in body_mod.EAT_MIN.values()) * 60)     # 店にいた間に食べ終えて出た (食事中は家に持ち越さない)
                    r = app.body.eat_at(min(menu, key=lambda m: m["price"])["id"], place, t_eat, log=False)
                    text = "%s%sで%s" % (_dur(h), where, r["text"])
                    out["money"] = -r["price"]
                else:
                    text = "%s%sに行ったが、何も食べなかった" % (_dur(h), where)
        elif kind == "learn":                   # 教習所: 入校していれば教習を受ける (免許の勉強時間)
            if app.quals.enrolled("drive"):
                L.tire(3 * h)
                text, gain = app.quals.study("drive", h * jit)
                out["skill"] = gain
                text = "%s%sで教習を受けた（%s）" % (_dur(h), where, text.split("（", 1)[-1].rstrip("）"))
            elif app.quals.has("drive"):
                text = "%s%sに寄った（もう免許は持っている）" % (_dur(h), where)
            else:
                text = "%s%sで入校の案内を聞いた（入校は資格の欄から申し込む）" % (_dur(h), where)
        elif kind == "clinic":                  # 病院で診てもらう
            r = app.body.clinic(now)
            out["money"] = r["money"]
            text = "%s%s" % (_dur(h), r["text"])
        elif kind == "see" and places_mod.TABLES.get(places_mod.kind_of(place)):     # 卓のある店 (雀荘): フリー卓で打った分 (core/freetable.py)
            gs = self.app.freetable.played(place, now - h * 3600, now)
            L.tire(h * (1.0 if gs else 0.5))              # 座っている
            out["money"] = 0                              # ゲーム代・勝ち負けは打つたびに払った
            if gs:
                net = sum(g["money"] - g["fee"] for g in gs)
                text = "%s一人で%sに寄り、フリーで %d 回打った（%s）" % (_dur(h), where, len(gs), "・".join(
                    "%s位" % g["rank"] if not g.get("abandoned") else "途中で抜けた" for g in gs)) +                     ("。ゲーム代こみの収支 %s%s円" % ("+" if net > 0 else "", format(net, ",")) if any(g["rate"] != "none" for g in gs)
                     else "。ゲーム代 %s円" % format(-net, ","))
            else:
                text = "%s一人で%sに寄ったが、卓には着かなかった" % (_dur(h), where)
        elif kind == "see":
            L.tire(2 * h * places_mod.effort(place))      # 遊園地は歩き回って並ぶ
            ps = L.player_state()
            fee = min(int(ps["money"]), int(places_mod.PLACES[place].get("fee", 0)))
            if fee > 0:
                ps["money"] -= fee
                L.ledger(now, -fee, "fun", "%sの入場料" % where)
                L.save_player()
            out["money"] = -fee
            text = "%s一人で%sを見て回った（%s円）" % (_dur(h), where, format(fee, ",")) if fee else "%s一人で%sを見て回った" % (_dur(h), where)
        elif kind == "cafe":
            ps = L.player_state()
            spend = min(int(ps["money"]), int(random.randint(5, 12) * 100 * (1 + min(h, 3) * 0.3)))
            if spend > 0:
                ps["money"] -= spend
                L.ledger(now, -spend, "eatout", "カフェ")
                L.save_player()
            bought, missed = app.items.shop(place or "cafe", h, now)       # 買うものリストの品がカフェにあれば
            out["money"] = -spend - sum(b["price"] for b in bought)
            out["bought"] = bought
            ps["stamina"] = min(app.body.stamina_cap(), float(ps.get("stamina", 100)) + 3 * min(h, 3))    # 座って一息: 休むのと同じくらい戻る
            text = "%s一人でカフェで過ごした（%s円）。座って一息ついて、少し疲れがとれた" % (_dur(h), format(spend, ","))
            if bought or missed:
                text += "。" + app.items.describe(bought, missed)
        elif shop == "pending":     # 品を選び終える前に店を出た
            L.tire(2 * h)
            out["money"] = 0
            out["bought"] = []
            out["shop_pending"] = True
            text = "%s%sにいたが、まだ買い物の途中だった（何も買わずに出た）" % (_dur(h), where)
        elif isinstance(shop, dict):    # 店にいる間に買い物が済んでいた
            L.tire(2 * h)
            out["money"] = -shop["total"]
            out["bought"] = shop["bought"]
            text = "%s%s一人で買い物をした。%s" % (_dur(h), where + "で" if where else "", shop["text"])
        else:   # shopping (行動パターン: その場で買う)
            L.tire(2 * h)
            # 買うものリストの品が, この店にあれば買う (品切れ・値段の上下・お金しだい. 衝動買いも少し)
            bought, missed = app.items.shop(place or "shopping_street", h, now)
            out["money"] = -sum(b["price"] for b in bought)
            out["bought"] = bought
            text = "%s%s一人で買い物をした。%s" % (_dur(h), where + "で" if where else "",
                                                app.items.describe(bought, missed) or "買うものリストの品は見つからず、何も買わなかった")
        out["text"] = "（%s）" % text
        self.note(note_kind, text, now, hours=round(h, 2), place=place)
        try:
            app.topics.from_solo(note_kind, kind, place, h, now)     # 出かけた先・走った先は話題になる
        except Exception:  # noqa: BLE001 - 話題が残せなくても一人の時間は済んでいる
            pass
        return out

    def _wet(self, place, h, now):
        """雨・雪の日に外 (屋外の行き先) で過ごした: 体が冷えて, その日は体調を崩しやすい (body.risk). 添える一文."""
        from .outdoor import weather
        pl = places_mod.PLACES.get(place or "") or {}
        w = weather(datetime.fromtimestamp(now - h * 1800))
        if not pl.get("outdoor") or w["id"] not in ("rain", "snow") or h < 0.25:
            return ""
        self.app.body.add_wet(h)
        self.app.life.tire(1 * h)
        return "。%sに濡れて、体が冷えた" % w["label"]

    # ------------------------------------------------------------------ 日記
    def diary_list(self):
        return store.load(store.wpath("diary.json"), []) or []

    # 始めたときの一行 (「料理の練習を始めた」「仕事に出かけた」など). 結果の一行が別に残るので, 日記には出さない
    _START = re.compile("^(%s)$" % "|".join(
        [re.escape(x).replace(re.escape("{skill}"), ".+?").replace(re.escape("{place}"), ".+?") for x in START_TEXT.values()]
        + [re.escape(k["text"]) for k in PLAIN.values()]))
    SKIP_KINDS = ("diary", "offline", "plan")

    def day_mine(self, day):
        """その日の一人の時間の記録 [(時刻, 一行)] (日記のもと). 始めたときの一行・同じ一行の重複 (結果と「戻る」) ・
        仕事に置き換えた記録は除き, 閉じていた間のまとめは行動ごとに, それぞれの日へ振り分ける."""
        from .offline import parse_summary
        out = []
        d0 = datetime.strptime(day, "%Y-%m-%d")
        d1 = d0 + timedelta(days=1)
        for e in self.mylog():
            if e.get("kind") == "offline":       # 戻った日の記録だが, 中身はそれぞれの日の出来事
                voids = e.get("void_parts") or []
                for p in parse_summary(e):
                    if d0.timestamp() <= p["s"] < d1.timestamp() and not any(a <= p["s"] < b for a, b in voids):
                        out.append((p["s"], p["text"]))
                continue
            if e.get("kind") in self.SKIP_KINDS or e.get("void") or not (d0.timestamp() <= e["t"] < d1.timestamp()):
                continue
            text = (e.get("text") or "").strip()
            if not text or self._START.match(text):
                continue
            out.append((e["t"], text))
        out.sort()
        res = []
        for t, x in out:                         # 同じ出来事の重複 (一方がもう一方の書き出し) は, 長いほうを一つだけ
            k = x.strip("（）")
            hit = next((i for i, (_, y) in enumerate(res) if y.strip("（）").startswith(k) or k.startswith(y.strip("（）"))), None)
            if hit is None:
                res.append((t, x))
            elif len(k) > len(res[hit][1].strip("（）")):
                res[hit] = (res[hit][0], x)
        return res

    def write_diary(self, day=None, regen=False):
        """その日の出来事から日記を書く. LLM が有効なら LLM, 無ければ定型でまとめる.
        regen: 以前の日記を書き直す (定型だけ. 書いた時刻はそのまま, 「日記をつけた」は残さない)."""
        app = self.app
        day = day or date.today().isoformat()
        items = []
        for cid, char in app.chars.items():
            for e in app.log(cid):
                # 離れている相手のログに残る「あなたの行動だけ」の記録 (（戻ってきた）など) は, 一緒に過ごしたうちに入れない
                if e.get("text", "").startswith("（") and (e.get("action") in OWN_ACTIONS or e.get("action", "").startswith("go_")):
                    continue
                if datetime.fromtimestamp(e["t"]).date().isoformat() == day and e.get("text"):
                    items.append((e["t"], char.get("name", ""), e.get("action_name", ""), e["text"]))
        mine = [(t, "", "", x) for t, x in self.day_mine(day)]
        items = sorted(items + mine)
        player = app.player_name()
        text, src = None, "template"
        cfg = app.settings.get("llm") or {}
        if cfg.get("enabled") and items and not regen:
            lines = "\n".join("- %s %s%s: %s" % (datetime.fromtimestamp(t).strftime("%H:%M"), n + "／" if n else "", a, x)
                              for t, n, a, x in items[-40:])
            try:
                text = llm.chat(cfg, "あなたは%s。一日の終わりに、短い日記を一人称で書く。いいことも、うまくいかなかったことも、そのまま書く。" % player,
                                "%s の出来事:\n%s\n\n200字ほどの日記だけを返して。" % (day, lines))
                src = "llm" if text else "template"
            except Exception:  # noqa: BLE001 - LLM が使えなければ定型で
                text = None
        if not text:
            text = self._template(items)
        old = next((x for x in self.diary_list() if x["day"] == day), None)
        d = {"day": day, "t": old["t"] if regen and old else time.time(), "text": text, "src": src}
        lst = [x for x in self.diary_list() if x["day"] != day] + [d]
        store.save(store.wpath("diary.json"), sorted(lst, key=lambda x: x["day"])[-365:])
        if not regen:
            self.note("diary", "日記をつけた", d["t"])
        return d

    @staticmethod
    def _template(items):
        if not items:
            return "今日は特に何もなかった。静かな一日だった。"
        names = []
        for _, n, _, _ in items:
            if n and n not in names:
                names.append(n)
        mine = [x for _, n, _, x in items if not n]
        parts = []
        if names:
            parts.append("今日は%sと過ごした（記録 %d 件）。" % ("、".join(names), sum(1 for i in items if i[1])))
        else:
            parts.append("今日は一人で過ごした。")
        for t, n, a, x in [i for i in items if i[1]][-3:]:
            parts.append("%s %sの「%s」: %s" % (datetime.fromtimestamp(t).strftime("%H:%M"), n, a, x.replace("\n", " ")[:60]))
        if mine:
            # 多ければ, 仕事・稼ぎの一行は残して, あとは新しいほうから (6 件まで. 順番は時刻のまま)
            keep = set(i for i, m in enumerate(mine) if m.startswith("仕事") or "円）" in m[:40] and "仕事" in m)
            for i in range(len(mine) - 1, -1, -1):
                if len(keep) >= 6:
                    break
                keep.add(i)
            parts.append("一人の時間: " + "／".join(Solo._short(m) for i, m in enumerate(mine) if i in keep))
        return "\n".join(parts)

    @staticmethod
    def _short(m, limit=48):
        """日記の一行を短く. 文の途中では切らない (最初の文まで. それでも長ければ, 読点で切って「…」)."""
        m = m.replace("\n", " ").strip("（）")
        if len(m) <= limit:
            return m
        depth, end = 0, len(m)
        for i, ch in enumerate(m):              # 括弧の中の「。」では切らない
            depth += 1 if ch == "（" else -1 if ch == "）" else 0
            if ch == "。" and depth <= 0:
                end = i
                break
        first = m[:end]
        if len(first) <= limit:
            return first
        cut = first[:limit]
        i = cut.rfind("、")
        cut = cut[:i] if i >= limit // 2 else cut
        return cut + "…" + ("）" if cut.count("（") > cut.count("）") else "")

    def view(self):
        cur = self.current()
        near = self.near()
        plain = []
        for kid, k in PLAIN.items():
            if kid == "busy" and not self.app.bonds.living():
                continue              # 一人暮らしでは「作業する」はいらない (同居相手に遠慮してもらうためのもの)
            try:
                go = self.app.action(k["go"])
            except KeyError:
                continue
            ok = self._plain_ok(k["go"], near)
            plain.append({"id": kid, "icon": k["icon"], "label": go.get("name", k["label"]) if near else k["label"], "ok": ok,
                          "out_ok": kid in OUT_WITH_OK,
                          "why": None if ok else self.app.cond_why(go.get("when", ""), self.app.you_context(roll=False))})
        return {"current": dict(cur, **{k: ALL_KINDS.get(cur["kind"], KINDS["out"])[k] for k in ("label", "icon", "doing")}) if cur else None,
                "near": {"cid": near, "name": self.app.chars[near].get("name", "")} if near else None, "plain": plain,
                "out_with": self.app.out_with(),
                "kinds": [{"id": k, "label": v["label"], "icon": v["icon"], "mode": v["mode"],
                           "out_ok": k in STEP_OUT_KINDS and self.app.stay.can_step_out()} for k, v in KINDS.items() if k != "cook"],
                "skills": SKILL_LABEL, "diary_today": any(d["day"] == date.today().isoformat() for d in self.diary_list()),
                "genres": self.app.topics.genres_view(), "novels": self.app.items.count("novel"),
                "reading": [(x or {}).get("title") for x in self.app.topics.reading()],
                "skill_books": self._skill_books()}

    def _skill_books(self):
        """持っている技能の本 [{skill, label}] (「本を読む」で選べる. 読むのはその技能の研鑽)."""
        from .items import PRACTICE_BOOK, CATALOG
        return [{"skill": sk, "label": (CATALOG.get(iid) or {}).get("name", SKILL_LABEL.get(sk, sk))}
                for sk, iid in PRACTICE_BOOK.items() if self.app.items.count(iid) > 0]


def _dur(h):
    m = int(round(h * 60))
    if m < 60:
        return "%d分ほど" % max(1, m)
    return "%d時間%s" % (m // 60, "%d分" % (m % 60) if m % 60 else "") + "ほど"
