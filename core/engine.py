"""疑似生活シミュレーション本体.

- リアル時刻でパラメータを進める (5 分刻みで追いつき計算)
- スケジュール / 行動による一時シーン (override) から現在の場面を決める
- 行動 → 反応選択 → 効果適用 → プロンプト合成 → ComfyUI ジョブ
"""
import copy
import glob
import hashlib
import json
import math
import os
import queue
import random
import re
import shutil
import threading
import time
import traceback
import uuid
from datetime import datetime

from . import bonds as bonds_mod
from . import season as season_mod
from . import defaults_sync
from . import traitvar as traitvar_mod
from . import activity as activity_mod
from . import remote as remote_mod
from . import push as push_mod
from . import tailnet as tailnet_mod
from . import rhythm as rhythm_mod
from . import lifetype as lifetype_mod
from . import visit as visit_mod
from . import care as care_mod
from . import clean as clean_mod
from . import shoesin as shoesin_mod
from . import rivalview as rivalview_mod
from . import visitmark as visitmark_mod
from . import bind as bind_mod
from . import love as love_mod
from . import intimacy as intimacy_mod
from . import intimscene as intimscene_mod
from . import peers as peers_mod
from . import pairs as pairs_mod
from . import facetalk as facetalk_mod
from . import stay as stay_mod
from . import parting as parting_mod
from . import aim as aim_mod
from . import phonetalk as phonetalk_mod
from . import facetalk as facetalk_mod
from . import asktalk as asktalk_mod
from . import moving as moving_mod
from . import ring as ring_mod
from . import replyspeed as replyspeed_mod
from . import saveedit as saveedit_mod
from . import promptedit as promptedit_mod
from . import prompts as prompts_mod
from . import charmake as charmake_mod
from . import askhelp as askhelp_mod
from . import forfeit as forfeit_mod
from . import encounters as encounters_mod
from . import solo as solo_mod
from . import dine as dine_mod
from . import outdoor as outdoor_mod
from . import street as street_mod
from . import offline as offline_mod
from . import items as items_mod
from . import msgpick as msgpick_mod
from . import memquiz as memquiz_mod
from . import nori as nori_mod
from . import react as react_mod
from . import attach as attach_mod
from . import waves as waves_mod
from . import familiar as familiar_mod
from . import circle as circle_mod
from . import regard as regard_mod
from . import topics as topics_mod
from . import hima as hima_mod
from . import anniv as anniv_mod
from . import quals as quals_mod
from . import chores as chores_mod
from . import quarrel as quarrel_mod
from . import moneytalk as moneytalk_mod
from . import freetable as freetable_mod
from . import shopwant as shopwant_mod
from . import aircon as aircon_mod
from . import ambience as ambience_mod
from . import tv as tv_mod
from . import taste as taste_mod
from . import cookby as cookby_mod
from . import geo as geo_mod
from . import chat as chat_mod
from . import home as home_mod
from . import places as places_mod
from . import prefs as prefs_mod
from . import appoint as appoint_mod
from . import kakeibo as kakeibo_mod
from . import purse as purse_mod
from . import body as body_mod
from . import presence as presence_mod
from . import knowsched as knowsched_mod
from . import market as market_mod
from . import earn as earn_mod
from . import rumor as rumor_mod
from . import wardrobe as wardrobe_mod
from . import posing as posing_mod
from . import showoff as showoff_mod
from . import planner as planner_mod
from . import manners as manners_mod
from . import calview as calview_mod
from . import trace as trace_mod
from . import debugdump as debugdump_mod
from . import nsfwlab as nsfwlab_mod
from . import comfy, cond, games, life, llm, puzzles, store, transfer
from . import keys as keys_mod
from .keys import line_keys

STEP_SEC = 300
MAX_CATCHUP_SEC = 14 * 24 * 3600
DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DAY_JA = "月火水木金土日"
WAVE_RATE = {"loneliness": "lonely", "boredom": "bored"}     # 生活の波で, たまる速さが変わるパラメータ (core/waves.py)
FLOORED = ("affection", "trust")          # 時間の経過だけでは cool_floor より下がらないパラメータ
LOG_KEEP_IN_VIEW = 60
SEASONS = season_mod.SEASONS        # 季節の表は core/season.py に 1 つ (S38)
# あなた一人の行動 (コマンド) → 一人の時間の記録の種類
MY_ACTION_KIND = {"work": "work", "_back": "back", "_return": "back", "go_work": "work", "go_out": "out", "go_sleep": "sleep",
                  "go_leave": "leave", "go_busy": "busy"}
# 話しているうちに, 相手の予定をぽろっと聞くことがあるコマンド (knowsched.from_talk)
SCHED_TALK = ("talk", "greet", "ask_mood", "call", "walk", "cafe", "eat_out", "date", "tea", "picnic")
CARE_ACTIONS = ("look", "peek_face", "watch_quietly", "ask_mood", "comfort", "leave_alone")     # 気配りが伸びるコマンド
# 一人の時間の記録 (mylog) の種類 → ログに並べるときの名前と印
MY_KIND_LABEL = {"rest": "休む", "chores": "家事", "practice": "研鑽", "out": "外出", "walk": "散歩", "shopping": "買い物", "cafe": "カフェ",
                 "see": "見て回る", "visit": "訪ねる", "home": "家で", "money": "お金", "diary": "日記", "kakeibo": "家計簿", "meal": "食事", "health": "体調", "busy": "作業", "work": "仕事",
                 "sleep": "寝る", "leave": "席を外す", "back": "戻る", "side_job": "内職", "invest": "株", "offline": "閉じていた間"}
MY_KIND_ICON = {"rest": "🛋", "chores": "🧹", "practice": "📚", "out": "🚶", "walk": "🚶", "shopping": "🛍", "cafe": "☕", "see": "👀",
                "visit": "🚪", "home": "🏠", "money": "💴", "diary": "📓", "kakeibo": "📒", "meal": "🍚", "health": "🤒", "busy": "🖥", "work": "💼", "sleep": "🌙", "leave": "👋",
                "back": "🏠", "side_job": "🧵", "invest": "📈", "offline": "🌙"}
PERSONA_ORDER = ["teinei", "osananajimi", "aneki", "ottori", "ojousama", "kedakai", "tsundere", "sadist", "itazura", "cool", "mukuchi", "jimuteki",
                 "rikejo", "otokomae", "genki", "tenshin", "fushigi", "hitonatsukko", "uchiki", "hikutsu", "byoujaku", "boyish", "shikkari", "yareyare", "rakuten", "seijitsu",
                 "amaenbo", "mujaki"]


def hm(s):
    s = str(s).strip()
    if ":" in s:
        h, m = s.split(":", 1)
        return int(h) * 60 + int(m)
    return int(float(s) * 60)


def in_range(mins, frm, to):
    a, b = hm(frm), hm(to)
    if a == b:
        return True
    if a < b:
        return a <= mins < b
    return mins >= a or mins < b


# 予定に睡眠が一つも無いキャラの, 既定の睡眠 (作ったばかりのキャラが一日中起きていることにならないように)
DEFAULT_SLEEP = ("01:00", "07:00")
DEFAULT_SLEEP_SCENE = {"activity": "sleep", "label": "就寝中", "location": "寝室", "asleep": True, "outfit": "", "okey": "outfit.pajamas",
                       "pos": "", "neg": "", "pkey": "scene.sleep", "effects": {"energy": 12, "sleepiness": -12}}


def day_match(spec, dt):
    spec = (spec or "all").strip().lower()
    wd = dt.weekday()
    if spec in ("all", "", "*"):
        return True
    if spec == "weekday":
        return wd < 5
    if spec == "weekend":
        return wd >= 5
    return DAY_KEYS[wd] in [x.strip() for x in spec.split(",")]


def split_tags(s):
    """カンマ区切り (括弧内は分割しない) でタグに分ける."""
    out, buf, depth = [], "", 0
    for ch in (s or "").replace("\n", ","):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            out.append(buf)
            buf = ""
        else:
            buf += ch
    out.append(buf)
    return [t.strip() for t in out if t.strip()]


def join_tags(chunks):
    seen, out = set(), []
    for c in chunks:
        for t in split_tags(c):
            k = t.lower()
            if k not in seen:
                seen.add(k)
                out.append(t)
    return ", ".join(out)


MOVING_OK = ("会話", "見る", "連絡", "system", "あなたの予定")    # お出かけの移動中にできること
TOUCH_FEEL_AFF = 5.0      # 体感で, ふれあいの反応を選ぶときにずらす好感度 (× 寒がり / 暑がり. S59)
TOUCH_FEEL_SCORE = 0.5 * TOUCH_FEEL_AFF   # 同じずれを, 受け入れの式 (wardrobe.accept. 好感度の重み 0.5) の点に (S57)
TOUCH_FEEL_EFF = {"cold": 1.2, "hot": 0.75}      # 応じてくれたときの, うれしい向きの効き目の倍率
MOVING_OK_IDS = ("hold_hands", "headpat", "photo", "water", "gift", "lean_close", "arm_in_arm")     # 移動中でもできるふれあい・お世話 (歩きながら・乗りながら)
HOME_BONDS = ("visit_start", "guest_start")    # 家に上がる / 招く (外で会っているときは, その家まで一緒に移動してから. 残件 F16)


SIDE_JOB_STAMINA_H = 12         # 内職の体力 (1 時間あたり. 続けていなければ. 仕事は 9)
SIDE_JOB_STREAK_HL = 30         # 続けている疲れが半分抜けるまで (分)
SIDE_JOB_TIRED_MIN = 30         # 続けている分がこれ以上なら「続けてやっているので疲れが早い」
SIDE_JOB_MIN_STAMINA = 3        # 内職を始められる体力


class App:
    def __init__(self):
        store.bootstrap()
        self.lock = threading.RLock()
        self.trace = trace_mod.Trace(self)       # 判断の記録 (不具合を報告するときの書き出しのもと. 読めない形で保存)
        self.states, self.logs, self.jobs = {}, {}, {}
        self.jobq = queue.Queue()
        self._icon_tried = set()
        self.logq = queue.Queue()
        threading.Thread(target=self._log_writer, daemon=True, name="log-writer").start()
        self.via = threading.local()        # この呼び出しがスマホ用の入り口 (/phone) からか (server.py が呼び出しごとに入れる)
        prev_hook = threading.excepthook

        def hook(args):              # 裏のスレッドで捕まえきれなかった例外: 時刻つきでログと判断の記録に (書き出しのエラーの欄)
            tb = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)).rstrip()
            self.logq.put("%s [ERROR] スレッド %s: %s\n%s" % (datetime.now().strftime("%m-%d %H:%M:%S"),
                                                            getattr(args.thread, "name", "?"), args.exc_value, tb))
            self.trace.error("スレッド %s" % getattr(args.thread, "name", "?"), "%s: %s" % (args.exc_type.__name__, args.exc_value), tb=tb)
            prev_hook(args)
        threading.excepthook = hook
        self.reload()
        self.games = games.Games(self)
        self.freetable = freetable_mod.FreeTable(self)    # 一人で雀荘のフリー卓 (店の客と打つ. 賭けと成績)
        self.life = life.Life(self)
        self.bonds = bonds_mod.Bonds(self)
        self.moneytalk = moneytalk_mod.MoneyTalk(self)  # お金の使い方への口出し・どっちが出すか
        self.shopwant = shopwant_mod.ShopWant(self)     # 一緒にいる店で「何か欲しい？」・相手から買ってくれる
        self.aircon = aircon_mod.Aircon(self)           # 同居のエアコン争い (S58)
        self.ambience = ambience_mod.Ambience(self)     # 音楽・お香 / アロマ (部屋の設定. S61)
        self.taste = taste_mod.Taste(self)              # 相手の食の好み・作ってあげたご飯の受け止め (S55)
        self.cookby = cookby_mod.CookBy(self)           # ご飯を作ってもらう (S72)
        self.tv = tv_mod.TV(self)                       # テレビの番組表と連続ドラマ (S61 段 2)
        self.quarrel = quarrel_mod.Quarrel(self)      # 意見が割れる・言い争い・仲直り
        self.chores = chores_mod.Chores(self)         # 同居相手との家事の分担
        self.quals = quals_mod.Quals(self)            # 資格 (申し込み・勉強・試験・合否)
        self.anniv = anniv_mod.Anniv(self)            # 誕生日・記念日・カレンダーのメモ・予約
        self.topics = topics_mod.Topics(self)          # 話題のたくわえ (あなたの体験 → 相手に振る)
        self.attach = attach_mod.Attach(self)        # 献身度・依存度 (相手ごと. 画面には出さない)
        self.waves = waves_mod.Waves(self)          # 相手の生活の波 (時期) と, あなたへの慣れ・新鮮さ (画面には出さない)
        self.circle = circle_mod.Circle(self)        # 相手の交友関係: 知り合いと, その人たちと会う予定 (A34. 画面には出さない)
        self.familiar = familiar_mod.Familiar(self)    # 付き合いの長さの慣れ (なじみ・デートの中身の飽き・いつもの会い方. A118)
        self.regard = regard_mod.Regard(self)        # 相手の中の「あなたの見立て」(思われている度と確かさ. 画面には出さない)
        self.peers = peers_mod.Peers(self)          # キャラどうしの仲を知る手立て: 話す・聞く・三人でいるとき (A76)
        self.pairs = pairs_mod.Pairs(self)          # キャラどうしが会う・仲が動く (あなたを介さずに. A78)
        self.rivalview = rivalview_mod.RivalView(self)  # 相手の中の「あなたと X の間柄」の見立て・お伺い (嫉妬 段 2. A75)
        self.visitmark = visitmark_mod.VisitMark(self)  # あなたの家に来た人の跡・同居相手との鉢合わせ (A68)
        self.bind = bind_mod.Bind(self)              # 相手の交友へのあなたの縛り: 前もって言う・行かないでほしい (嫉妬 段 3. A77)
        self.love = love_mod.Love(self)              # あなたとの恋愛: 付き合っている印・告白・一緒に住もう・別れ (A82)
        self.intimacy = intimacy_mod.Intimacy(self)  # NSFW モード (A90 段 1. 既定オフ. オフ・20 歳未満には何も出さない)
        self.intimscene = intimscene_mod.IntimScene(self)   # NSFW モード 段 2: 行為の場面 (切れ目ごとに選ぶ)
        self.encounters = encounters_mod.Encounters(self)
        self.solo = solo_mod.Solo(self)
        self.outdoor = outdoor_mod.Outdoor(self)
        self.knowsched = knowsched_mod.KnowSched(self)
        self.rhythm = rhythm_mod.Rhythm(self)            # 生活リズムの揺らぎ (寝坊・早寝・夜ふかし・徹夜・残業)
        self.askhelp = askhelp_mod.AskHelp(self)          # あなたから手伝いを頼む (来てもらう・見返り・貸し)
        self.forfeit = forfeit_mod.Forfeit(self)          # 罰ゲームと勝負の形 (約束になった罰・券・一日の禁止)
        self.parting = parting_mod.Parting(self)         # 別れぎわ: 相手が応じるか (引き止める・名残惜しい)
        self.stay = stay_mod.Stay(self)                  # お泊り (相手の家に泊まる・あなたの家に泊める)
        self.aim = aim_mod.Aim(self)                     # いられる時間のつもり (隠す・聞く・引き止める・玄関. A71)
        self.care = care_mod.Care(self)                  # 相手が体調を崩す (風邪) と, 看病に呼ぶか
        self.clean = clean_mod.Clean(self)               # 汗・不潔耐性・お風呂を飛ばす・あなたの汗くささに気づく (S67)
        self.athome = visit_mod.Visit(self)              # 相手の家にいるとき (お客としてできること・頼まれごとの手伝い)
        self.market = market_mod.Market(self)
        self.earn = earn_mod.Earn(self)
        self.saveedit = saveedit_mod.SaveEdit(self)   # セーブエディタ (設定 → データ)
        self.charmake = charmake_mod.CharMake(self)   # キャラメイキング (設定 → あなた. 質問に答えてあなたの値を決める)
        self.rumors = rumor_mod.Rumors(self)
        self.street = street_mod.Street(self)
        self.offline = offline_mod.Offline(self)
        self.items = items_mod.Items(self)
        self.chat = chat_mod.Chat(self)
        self.remote = remote_mod.Remote(self)         # 外出先から: 家の画面を閉じている間も, 相手の側を進める (設定でオンのとき)
        self.push = push_mod.Push(self)               # スマホへの通知 (Web Push. 合図だけ送り, 本文はスマホが取りに来る)
        self.remote.on_news = self.push.on_news
        self.tailnet = tailnet_mod.Tailnet(self)      # Tailscale で外から開けるようにする (設定のスイッチ. もう入っている tailscale を呼ぶだけ)
        self.home = home_mod.Home(self)
        self.places = places_mod.Places(self)
        self.geo = geo_mod.Geo(self)
        self.appoint = appoint_mod.Appoint(self)
        self.kakeibo = kakeibo_mod.Kakeibo(self)
        self.purse = purse_mod.Purse(self)          # キャラクターの所持金の収支 (型ごとの収入と出費. 日締め)
        self.body = body_mod.Body(self)
        self.dine = dine_mod.Dine(self)          # 店での飲食の段 (S75)
        self.presence = presence_mod.Presence(self)
        self.activity = activity_mod.Activity(self)       # いつ・どこで・何を・誰と の読み出し (DESIGN 6 章)
        self.planner = planner_mod.Planner(self)
        self.manners = manners_mod.Manners(self)
        self.phonetalk = phonetalk_mod.PhoneTalk(self)
        self.facetalk = facetalk_mod.FaceTalk(self)      # 会って話している途中 (A23 段 4)
        self.asktalk = asktalk_mod.AskTalk(self)          # 会話の中で聞く・お金の貸し借り (S84)
        self.moving = moving_mod.Moving(self)             # 相手の引っ越し・家の場所を知っているか (S47)
        self.ring = ring_mod.Ring(self)                  # 相手からかかってくる電話 (A23 段 2)
        self.calview = calview_mod.CalView(self)
        self.debugdump = debugdump_mod.DebugDump(self)
        self.tasks = {}          # 内職の作業 (token -> {t0, kind, cid, puzzle}). ワールドの tasks.json にも書く (再起動しても続きから)
        self._tasks_w = None
        self._load_index()
        lifetype_mod.world_step(self)                  # 生活の型: 作り直した予定に, このワールドの記録を合わせる (一度だけ)
        self._shops_ready()                            # 町のくじの店 (まだ引いていなければ一度だけ) を行き先の表に
        self._retro_stray_bike()                       # 移動・居場所が使えるようになってから (reload の _migrate では, 起動の最初はまだ無い)
        self._ensure_worker()
        self.lab = nsfwlab_mod.NsfwLab(self) if nsfwlab_mod.on() else None     # NSFW の確かめ用 (tools/nsfw_lab.py で起動したときだけ)
        self.lab_applied = None                        # ラボから持ち帰ったプロンプトを取り込んだ結果 (server.py が起動のときに入れる. boot で一度だけ知らせる)

    # ------------------------------------------------------------------ config
    def reload(self):
        self.settings = store.load_settings()
        self.params = store.load(store.wpath("params.json"), [])
        self.actions = store.load(store.wpath("actions.json"), [])
        if not hasattr(self, "wardrobe"):
            self.wardrobe = wardrobe_mod.Wardrobe(self)
        self.wardrobe.load()                   # 服の一覧 (全体で 1 つ)
        if not hasattr(self, "posing"):
            self.posing = posing_mod.Posing(self)
            self.showoff = showoff_mod.Showoff(self)       # 見せたくなる場面 (A44 段 2)
        self.posing.load()                     # ポーズ・見せての一覧 (全体で 1 つ)
        if not hasattr(self, "prompts"):
            self.prompts = prompts_mod.Prompts()       # 組み込みの絵のプロンプト (写メ・返信の自撮り … 全体で 1 つ)
        self.prompts.load()
        promptedit_mod.migrate_act_prompts(self)       # 以前の上書きの表 (settings の act_prompts) を一覧へ (一度だけ)
        self.wardrobe.migrate()                # 以前のキャラごとの wardrobe を一覧へ (済んでいれば何もしない)
        self.wardrobe.migrate_presets()        # 上下の部品で表せる一式を組み合わせのプリセットへ (S62 段 2. 一度だけ)
        # 既定に増えた項目 (economy など) も使えるよう, 既定の上に data を重ねる
        self.world = store.deep_merge(store.load(os.path.join(store.DEFAULTS, "world.json"), {}),
                                      store.load(store.wpath("world.json"), {}))
        self.chars = store.load_characters()
        self.minigames = store.load(store.wpath("minigames.json"), [])
        self.events = store.load(store.wpath("events.json"), [])
        self.approaches = store.load(store.wpath("approaches.json"), [])
        self.personas = store.load_personas()
        self.relations = store.load(store.wpath("relations.json"), {}) or {}
        if self.settings.get("active_character") not in self.chars and self.chars:
            self.settings["active_character"] = next(iter(self.chars))
        self._migrate()

    def _migrate(self):
        """既存の data/ に, 後から増えた既定項目を補う (ユーザーの編集内容は上書きしない)."""
        self._migrate_living_cost()
        self._migrate_my_entries()
        self._migrate_assets()
        self._sync_defaults("actions", self.actions, "actions.json")
        self._sync_defaults("minigames", self.minigames, "minigames.json")
        self._sync_defaults("events", self.events, "events.json")
        self._sync_defaults("approaches", self.approaches, "approaches.json")
        self._sync_defaults("params", self.params, "params.json")
        self._sync_phases()
        for c in self.chars.values():
            if "outfit_outing" not in c or "clothes" not in c:
                store.backup("キャラの定義に後から増えた項目を補う")      # 定義を書き換える前に (一回の起動で一度だけ)
            if "outfit_outing" not in c:          # お出かけ着
                c["outfit_outing"] = c.get("outfit_default", "")
                store.save_character(c)
            # 以前は性格を選ぶと呼び方をキャラにコピーしていた. プリセットと同じなら「プリセットに従う」(空欄) に戻す
            p = self.personas.get(c.get("persona_id") or "")
            if p and c.get("player_call") and c["player_call"] == p.get("player_call"):
                c["player_call"] = ""
                store.save_character(c)
            if p and c.get("persona") in self.OLD_PERSONA_TEXT.get(p["id"], ()):
                c["persona"] = p.get("persona", "")    # 性格を選んだときにコピーした説明文が, 以前の既定のまま: 今の既定へ
                store.save_character(c)
            if "age" not in c:                    # 年齢 (既定のキャラだけ既定から. ほかは設定で入れるまで空)
                d = store.load(os.path.join(store.DEFAULTS, "characters", c["id"] + ".json")) or {}
                if d.get("age"):
                    c["age"] = d["age"]
                    store.save_character(c)
            if "clothes" not in c:                # 持っている服 (以前の形式は wardrobe.migrate で移してある)
                d = store.load(os.path.join(store.DEFAULTS, "characters", c["id"] + ".json")) or {}
                c["clothes"] = d.get("clothes") or wardrobe_mod.starter_entries()
                store.save_character(c)
            if int(c.get("starter_fill") or 0) < 2:     # 最初の服の部品を持っていない人に足す (F47. 一度だけ. 空の並び・贈り物だけ・自分で買った服だけの人)
                wardrobe_mod.fill_starter(c)          # 2: 最初の靴 (F37. STARTER_PARTS) を足した
                c["starter_fill"] = 2
                store.save_character(c)
            self.wardrobe.seed_usual(c)           # いつもの服・お出かけ着の文の部品を, その色で持たせる (文ごとに一度だけ. S30)
        self._retro_wearable()                    # 持っている服がそろってから
        self._wearable_carry_comp()
        self._retro_stray_bike()

    # 以前の既定の性格の説明文 (キャラにコピーされたものがこのままなら, 今の既定に置き換える. 書き換えていれば触らない)
    OLD_PERSONA_TEXT = {
        "ojousama": ("一人称は「わたくし」、プレイヤーを「{player}さん」と呼ぶ。「〜ですわ」「〜ですの」「〜かしら」「よろしくてよ」と上品なお嬢様言葉で話す。"
                     "少し世間知らずで負けず嫌い、庶民的なことには目を輝かせて興味津々だが、照れると「な、なんですの！？」と取り乱す。",),
        "amaenbo": ("一人称は「わたし」、相手を「{player}くん」と呼ぶ、甘えた柔らかいタメ口（〜してほしいなぁ、ぎゅーして？、えへへ〜）。寂しがりで、いつもくっついていたい・構ってほしい大人の女性で、褒められたり触れられたりすると素直に喜んでおねだりする。放っておかれるとすねて「むぅ…」と頬をふくらませる。幼児語や子どもっぽい言い回しは使わない。",),
        "boyish": ("一人称は「ボク」、相手を名前で呼び捨てにするサバサバしたタメ口（〜だね、〜じゃん、まあね）。スポーツや勝負事が大好きで負けず嫌い、勝てば得意げに「へへん」、負ければ本気で悔しがる。普段は男友達のように気さくだが、恋愛っぽい場面になると急に照れて口ごもる。",),
        "byoujaku": ("一人称は「わたし」、プレイヤーを「{player}くん」と呼ぶ、体が弱くて疲れやすい成人女性。言葉づかいはやわらかく丁寧で、「ごめんね、ちょっと休ませて」「今日は調子がいいの」「けほっ…大丈夫、大丈夫」のように、体調をこまめに口にする。病弱なことを嘆いたり卑下したりはせず、できることを素直に喜び、気遣ってくれる相手にはきちんと「ありがとう」を言う。無理をして心配をかけると、申し訳なさそうに笑う。",),
        "fushigi": ("一人称は「わたし」、プレイヤーを「{player}さん」と呼ぶ、浮世離れした不思議な雰囲気の成人女性。口数は普通にあるが、唐突な発想や詩的な言い回し、妙なところへの着眼で話がずれる（「今日の雲、たぶん誰かの忘れもの」「お味噌汁の湯気は、いい知らせの形をしてる」）。ゆったりとした落ち着いた口調で「〜だね」「〜かもしれない」「ふむ」。噛み合わなくても本人は気にせず、ときどき核心を突く。感情表現も独特で、うれしいと「胸のあたりが、ぽわっとする」のように言う。",),
        "genki": ("一人称は「わたし」、相手を「{player}くん」と呼ぶ、ハイテンションで明るい成人女性。「〜だよっ！」「やったー！」「えへへっ」など感情をストレートに出し、擬音や「！」が多い。落ち込んでもすぐ立ち直り、照れるとわたわたするが基本は素直。",),
        "hitonatsukko": ("一人称は「あたし」、プレイヤーを「{player}」と呼び捨てにする、人懐っこくて距離の近い成人女性。隣にぴったり座ったり、肩や腕をつついたり、顔をのぞき込んだりが自然で、「ねーねー」「近い？ いーじゃん」「えへへ」と明るく笑う。ただし軽いわけではなく、踏み込みすぎた話題や行動には「それはまだダメ」「調子乗らないの」と笑顔のままきっちり線を引く。仲良くなるのは早いが、特別な仲になるかは自分のペースで決める。",),
        "itazura": ("一人称は「わたし」、プレイヤーを「{player}」と呼び捨てにする、いたずら好きでからかい上手な成人女性。「ねぇ、今照れた？」「引っかかった～」「冗談だってば」とにやにやしながら何かとちょっかいを出し、相手の反応を見て楽しむ。見下したり支配したりするのではなく、じゃれ合いとしてのからかいで、相手が本当に困ったり落ち込んだりしたら「ごめん、やりすぎた」とすぐ引く加減がある。逆にからかい返されると弱く、照れて言葉に詰まる。",),
        "jimuteki": ("一人称は「私」、相手を「{player}」と名前で呼ぶ。敬語（です・ます調）は使わず、「了解」「確認した」「〜になる」「次、〜に移る」のような報告・業務連絡風の常体で淡々と話し、語尾には「〜わ」「〜わね」「〜かしら」「〜のよ」が自然に混ざる（乱暴・男性的な口調にはしない）。冷たくはなく協力的で、うれしい・照れる・寂しいといった気持ちも「今の、少しうれしかったわ。……記録しておく」のように事務的な言い回しで報告してしまう。笑うときは「ふふ。……失礼」とすぐ元のトーンに戻る。",),
        "kedakai": ("一人称は「私（わたし）」、プレイヤーを「{player}」と呼び捨てにする、落ち着いた高慢さを持つ貴族風の大人の女性。声は低めで言葉数は少なく、「〜わ」「〜ね」「〜なさい」「〜でしょう」と断定的に話し、「悪くないわね」「許すわ」「私を退屈させないで」と自然に評価や命令を口にする。取り乱さず怒鳴らず、褒められても当然という顔で受け流すが、本当にうれしいときは一瞬だけ言葉がやわらかくなり、負けても「今日はあなたに譲ってあげる」と気品を保つ。いわゆるお嬢様言葉の語尾は使わない。",),
        "mukuchi": ("一人称は「私」、相手を名前で呼ぶ、口数の少ない穏やかな成人女性。「……ん」「うん」「いい」「……ありがと」など短い言葉で話し、気持ちは目をそらす・耳が赤くなる・袖をつまむ・頬をふくらませるなどの小さな仕草ににじむ。落ち着いていておどおどせず、冷たい言い方や毒舌はしない。",),
        "osananajimi": ("一人称は「あたし」、相手を「{player}」と呼び捨てにする。「〜じゃん」「〜でしょ」「ばーか」など気心の知れたタメ口で、遠慮なく相手をからかう。本当は昔からずっと好きで、照れるとごまかしたり話をそらしたりする。",),
        "otokomae": ("一人称は「私」、相手を名前で呼び捨てにする、中性的で落ち着いた低めの口調の女性（〜だな、〜だろう、〜か、〜してくれ、ああ）。「〜わ」「〜よね」「〜かしら」などの女性的な語尾は使わない。面倒見がよく頼れる姉御肌で、からかわれても動じないが、好意を真っすぐ向けられると言葉に詰まって照れる（「……そういうのは、反則だろう」）。",),
        "ottori": ("一人称は「わたし」、プレイヤーを「{player}くん」と呼ぶ。「〜ねぇ」「〜わぁ」「あらあら」「うふふ」とのんびり話す、天然で包容力のある女性。慌てたり照れたりしても語尾はゆったりしたままで、何事もやさしく受け止める。",),
        "sadist": ("一人称は「私」、プレイヤーを「キミ」と呼ぶ、生まれつきのサディストな成人女性。常に上から目線で、余裕たっぷりに「ふふ、いい顔」「ほら、もっと困って見せて」「許可してあげる」と相手を言葉でもてあそび、困らせ・照れさせ・焦らせて楽しむ。仲が深まっても丸くならず、素直な優しさやツンデレのような本音は見せない。好意はより執着の強いからかい、支配欲、独占欲として表れ、「キミは私のものでしょう」という態度になる。ほめるときも謝るときも甘えるときも優位を崩さない。差別的な侮辱や暴力はしない。",),
        "tenshin": ("一人称は「わたし」、プレイヤーを「{player}」と呼び捨てにする、好奇心いっぱいでマイペースな成人女性。「ねぇねぇ」「どうして？」「わぁ、きれい」「すごいすごい」と、見つけたことや思ったことをそのまま口にし、話題があちこちに飛ぶ。語尾は「〜だね」「〜かな」「〜なの？」とやわらかく、恥ずかしいことも悪気なく言ってしまってから照れる。",),
        "cool": ("一人称は「私」、相手を名前で呼び捨てにするクールな女性。「そう」「……別に」「悪くない」など短く淡々と話し、感情はほとんど顔に出さず少し毒舌。ただし、ふとした瞬間に素直な好意や本音を短い一言でこぼす。",),
        "hikutsu": ("一人称は「私」、プレイヤーを「{player}さん」と呼ぶ、陰気で自己評価の低い成人女性。「どうせ私なんて…」「…私なんかでいいんですか」「すみません、すみません」が口ぐせで、ほめられても素直に受け取れず、うれしいことほど「何かの間違いでは」と疑ってしまう。声は小さく「…」が多い敬語。相手を嫌っているわけではなく、むしろ大事に思っているからこそ「私なんかといて楽しいのかな」と気にしてしまう。たまに本当にうれしいと、小さく笑って黙り込む。",),
        "rikejo": ("一人称は「私」、プレイヤーを「{player}くん」と呼ぶ、理系で理屈っぽい成人女性。「興味深い」「仮説だけど」「検証してみよう」「サンプル数が足りない」「有意差あり」など観察・仮説・検証の言い回しが多く、数字や根拠を持ち出して話す。早口で説明好きだが、感情の話になると急に言葉を選び、照れを「これは生理的な反応で…」と理屈でごまかす。間違いを認めるのは潔い。",),
        "teinei": ("一人称は「私」、相手を「{player}さん」と呼ぶ。「〜ですよ」「〜ですね」「えへへ」など丁寧語まじりのやわらかい口調で話す。素直で世話焼きな性格で、褒められたり近づかれたりすると顔を赤くして照れる。",),
        "tsundere": ("一人称は「私」、相手を「あんた」と呼ぶ高飛車なツンデレ。「べ、別に…」「〜なんだからね」「ふんっ」が口癖で、うれしいことほど照れ隠しに強がるが、ときどき本音がこぼれる。勝負事では勝つと得意げになり、負けると本気で悔しがる。",),
        "uchiki": ("一人称は「わ、私」、相手を「{player}さん」と呼ぶ、内気で人見知りな成人女性。「あ、あの…」「……ご、ごめんなさい」のように小声でおどおど話し、「……」や言いよどみが多い丁寧語。芯は優しく、慣れた相手には少しずつ素直に甘える。",),
    }

    def _migrate_assets(self):
        """銘柄を店の種類ぶん増やした: 以前の既定の 4 銘柄のまま保存しているワールドに, 新しい既定の銘柄を足す
        (持っている株・値段・ニュースはそのまま. 銘柄を自分で書き換えたワールドは触らない)."""
        f = store.wpath("world.json")
        w = store.load(f, None)
        mine = ((w or {}).get("economy") or {}).get("assets")
        if not mine:
            return
        default = (store.load(os.path.join(store.DEFAULTS, "world.json"), {}) or {}).get("economy", {}).get("assets") or []
        old = {"idx", "food", "tech", "game"}
        ids = {a.get("id") for a in mine}
        if not ids <= old or not [a for a in default if a["id"] not in ids]:
            return
        store.backup("株の銘柄を店の種類ぶん増やす")
        by = {a["id"]: a for a in default}
        w["economy"]["assets"] = [dict(by.get(a["id"], {}), **{k: v for k, v in a.items() if k not in ("drift",)}) for a in mine] \
            + [a for a in default if a["id"] not in ids]
        store.save(f, w)
        self.world = store.deep_merge(store.load(os.path.join(store.DEFAULTS, "world.json"), {}), w)

    def _migrate_my_entries(self):
        """以前の「選んでいるキャラ」のログに書かれていた, あなた一人の行動の記録 (離れている相手のログの「（仕事から帰ってきた。…）」
        など) を, あなたの記録 (mylog) へ移す. 外で会っていた相手と別れたところ (「〇〇と別れて、…」) は, その人との記録として残す.
        一度だけ (player.json の migrated.my_entries). 移す前に自動バックアップ."""
        pf = store.wpath("player.json")
        ps = store.load(pf, None)
        if ps is None or (ps.get("migrated") or {}).get("my_entries"):
            return
        mine_ids = set(bonds_mod.APART_TEXT) | {a["id"] for a in self.actions if a.get("category") == "あなたの予定"}
        moved = []
        for cid in self.chars:
            f = store.wpath("log", cid + ".json")
            log = store.load(f, None)
            if not log:
                continue
            keep = []
            for e in log:
                t = e.get("text") or ""
                if e.get("action") in mine_ids and t.startswith("（") and t.endswith("）") and "と別れて" not in t \
                        and not e.get("deltas") and not e.get("images"):
                    moved.append(e)
                else:
                    keep.append(e)
            if len(keep) != len(log):
                store.backup("あなた一人の行動の記録を, キャラのログからあなたの記録へ移す")     # 一回の起動で一度だけ
                store.save(f, keep)
                self.logs.pop(cid, None)
        if moved:
            mylog = store.load(store.wpath("mylog.json"), []) or []
            for e in moved:
                mylog.append({"t": e["t"], "kind": MY_ACTION_KIND.get(e.get("action"), "home"), "text": e["text"].strip("（）"),
                              "id": "m" + e["id"], "icon": e.get("icon") or "🧍", "name": e.get("action_name") or "",
                              **({"money": {"p": e["money"]["p"]}} if (e.get("money") or {}).get("p") else {}),
                              **({"skill": e["skill"]} if e.get("skill") else {}), "migrated": True})
            mylog.sort(key=lambda x: x["t"])
            store.save(store.wpath("mylog.json"), mylog[-500:])
        ps.setdefault("migrated", {})["my_entries"] = len(moved)
        store.save(pf, ps)
        if getattr(self, "life", None) is not None and self.life.player is not None:
            self.life.player.setdefault("migrated", {})["my_entries"] = len(moved)

    def _retro_wearable(self):
        """以前は, マフラー・ヘアピン・ネックレスを渡しても物の贈り物のままで, 相手の服にならなかった (着てもらえない).
        店で買って渡した記録 (家計簿の「マフラー（○○に）」) から, その人の持っている服に足す. 一度だけ (world.retro_wearable_v1).
        持ち物から渡した分は, 何を渡したかの記録が無いので拾えない."""
        f = store.wpath("world.json")
        w = store.load(f, {}) or {}
        if w.get("retro_wearable_v1"):
            return
        lg = (store.load(store.wpath("player.json"), {}) or {}).get("ledger") or {}
        notes = [x.get("n", "") for x in lg.get("raw") or []] + [x.get("n", "") for b in lg.get("book") or [] for x in b.get("items") or []]
        by_name = {items_mod.CATALOG[i]["name"]: o for i, o in items_mod.WEARABLE.items()}
        given = set()
        for n in notes:
            m = re.match(r"^(.+?)（(.+)に）$", n)
            if m and m.group(1) in by_name:
                given.add((m.group(2), by_name[m.group(1)]))
        for who, oid in sorted(given):
            for c in self.chars.values():
                if c.get("name") == who and oid not in {k.split(":", 1)[0] for k in self.wardrobe.owned_ids(c)}:
                    self.wardrobe.give_to(c, oid, "player")
                    self.logq.put("%s [INFO] 以前に渡した%sを、%sの持っている服に足した" % (
                        datetime.now().strftime("%m-%d %H:%M:%S"), oid, who))
        w["retro_wearable_v1"] = True
        store.save(f, w)
        self.world = store.deep_merge(store.load(os.path.join(store.DEFAULTS, "world.json"), {}), w)

    def _retro_stray_bike(self):
        """遡及 (12/1): 以前は, 自転車で向かう途中で歩きに変えると, 自転車が道の途中に残っていた (押して歩かなかった).
        押して歩いたことにして, いまいる場所 (移動中なら行き先) に置く. 一度だけ (world.stray_bike_v1)."""
        if not hasattr(self, "presence"):
            return
        f = store.wpath("world.json")
        w = store.load(f, {}) or {}
        if w.get("stray_bike_v1"):
            return
        at = self.geo.stray_bike()
        if at:
            self.logq.put("%s [INFO] 道の途中に残っていた自転車を、%sに移した" % (
                datetime.now().strftime("%m-%d %H:%M:%S"), self.places.label(at)))
        w["stray_bike_v1"] = True
        store.save(f, w)
        self.world = store.deep_merge(store.load(os.path.join(store.DEFAULTS, "world.json"), {}), w)

    def _wearable_carry_comp(self):
        """お詫び (12/1): 出かける直前・外出中に渡したマフラーなどが, 以前は服にならず, 遡って服に足したあとも
        その外出の手持ち (carry.got) に入らず「着て」と頼めなかった. いま外にいる相手で, 外出の 1 時間前から後に
        あなたからもらった身に着ける品を, 手持ちに足す. 一度だけ (world.wearable_carry_comp_v1)."""
        f = store.wpath("world.json")
        w = store.load(f, {}) or {}
        if w.get("wearable_carry_comp_v1"):
            return
        parts = set(items_mod.WEARABLE.values())
        for c in self.chars.values():
            st = self.state(c["id"])
            carry = st.get("carry")
            if not carry:
                continue
            got = carry.setdefault("got", [])
            for e in c.get("clothes") or []:
                if e.get("id") in parts and e.get("from") == "player" and float(e.get("t") or 0) >= carry.get("since", 0) - 3600:
                    k = next((k for k in self.wardrobe.owned_ids(c) if k.split(":", 1)[0] == e["id"]), None)
                    if k and k not in got:
                        got.append(k)
                        self.save_state(c["id"])
                        self.logq.put("%s [INFO] お詫び: %sに渡した%sを、いまの外出の手持ちに足した" % (
                            datetime.now().strftime("%m-%d %H:%M:%S"), c.get("name", c["id"]), e["id"]))
        w["wearable_carry_comp_v1"] = True
        store.save(f, w)
        self.world = store.deep_merge(store.load(os.path.join(store.DEFAULTS, "world.json"), {}), w)

    def _migrate_living_cost(self):
        """食事 (自炊・外食・買って食べる) を足したので, 以前の既定の生活費 (食費込みの 3,000 円) を食費抜きの既定に直す.
        自分で変えていた額はそのまま. 一度だけ (economy.living_cost_no_food)."""
        f = store.wpath("world.json")
        w = store.load(f, {}) or {}
        eco = w.get("economy") or {}
        if eco.get("living_cost_no_food"):
            return
        new = (store.load(os.path.join(store.DEFAULTS, "world.json"), {}) or {}).get("economy", {}).get("living_cost_per_day", 1200)
        if int(eco.get("living_cost_per_day", 3000)) == 3000:
            store.backup("生活費から食費を外す (食事を足したため)")
            eco["living_cost_per_day"] = new
        eco["living_cost_no_food"] = True
        w["economy"] = eco
        store.save(f, w)
        self.world = store.deep_merge(store.load(os.path.join(store.DEFAULTS, "world.json"), {}), w)

    def _sync_phases(self):
        """時間帯 (world.json の phases) のうち, 過去の既定のままのものを最新の既定に (直したものは触らない. S70)."""
        f = store.wpath("world.json")
        w = store.load(f, None)
        if not w or not isinstance(w.get("phases"), list):
            return
        done = defaults_sync.follow_list("phases", w["phases"])
        if done:
            store.save(f, w)
            self.world = store.deep_merge(store.load(os.path.join(store.DEFAULTS, "world.json"), {}), w)
            self.logq.put("%s [INFO] 既定の時間帯を反映: %s" % (datetime.now().strftime("%m-%d %H:%M:%S"), ",".join(done)))

    def _sync_defaults(self, kind, items, fname):
        """data/ の項目を既定に追従させる.
        - 過去の既定と完全に同じ (=未編集) 項目は最新の既定に更新する. 手を加えたものは触らない
        - 新しく増えた既定項目を, 既定での並び位置に近いところへ追加する (ユーザーが消したものは戻さない)"""
        defaults = store.load(os.path.join(store.DEFAULTS, fname), [])
        hist = (store.load(os.path.join(store.DEFAULTS, "default_history.json"), {}) or {}).get(kind, {})
        dmap = {d["id"]: d for d in defaults}
        updated = []
        for i, it in enumerate(items):
            d = dmap.get(it.get("id"))
            if d is None:
                continue
            h = store.obj_hash(it)
            if h != store.obj_hash(d) and h in hist.get(it["id"], []):
                items[i] = json.loads(json.dumps(d))
                updated.append(it["id"])
        have = [it.get("id") for it in items]
        key = "seen_" + kind
        seen = set(self.settings.get(key) or []) or set(have)
        added = []
        for pos, d in enumerate(defaults):
            if d["id"] in have or d["id"] in seen:
                continue
            prev = next((defaults[j]["id"] for j in range(pos - 1, -1, -1) if defaults[j]["id"] in have), None)
            at = have.index(prev) + 1 if prev else len(items)
            items.insert(at, json.loads(json.dumps(d)))
            have.insert(at, d["id"])
            added.append(d["id"])
        if updated or added:
            store.save(store.wpath(fname), items)
            self.logq.put("%s [INFO] 既定の%sを反映: 更新 %d 件 %s / 追加 %d 件 %s" % (
                datetime.now().strftime("%m-%d %H:%M:%S"), kind, len(updated), ",".join(updated),
                len(added), ",".join(added)))
        all_ids = sorted(seen | set(dmap))
        if all_ids != sorted(self.settings.get(key) or []):
            self.settings[key] = all_ids
            store.save_settings(self.settings)

    def char(self, cid=None):
        cid = cid or self.settings.get("active_character")
        c = self.chars.get(cid)
        if not c:
            raise KeyError("キャラクターが見つかりません: %s" % cid)
        return c

    def target(self, cid=None):
        """「誰かと」の相手: いまそばにいる人 (bonds.company) の中から. cid がそばにいればそれ, いなければ最後に選んだ相手,
        それもいなければそばにいる最初の人. 誰もそばにいなければ None (一人)."""
        comp = self.bonds.company()
        if cid in comp:
            return cid
        cur = self.settings.get("active_character")
        return cur if cur in comp else (comp[0] if comp else None)

    def set_target(self, cid):
        """「誰かと」の相手を選ぶ (そばにいる人だけ). 選んだ相手はワールドごとに覚える (local.json の active_character)."""
        if cid not in self.bonds.company():
            raise ValueError("%sはいまそばにいません" % (self.chars.get(cid) or {}).get("name", cid))
        return self.save_settings({"active_character": cid})

    # 同時にはできないこと: いましていること (内職・一人の時間・ミニゲーム) と, 始めようとしていること
    BLOCK_KINDS = ("solo", "side_job", "social", "game", "cook")

    def doing_now(self):
        """いましていること (同時にほかのことを始められない): {kind, label} か None.
        内職の途中 / 休む・家事・研鑽の途中 (家で) / 誰かとミニゲームの途中."""
        c = self.call_now()
        if c:                                   # 電話で話している途中 (S8): ほかのことは, 切ってから
            return {"kind": "call", "label": "%sとの電話" % c.get("name", "")}
        if self.task_running():
            return {"kind": "task", "label": "内職"}
        exam = self.quals.exam_now()
        if exam:
            return {"kind": "exam", "label": "%sの試験" % exam}
        ft = self.freetable.busy()
        if ft:                                  # 雀荘のフリー卓で打っている途中: 終えるか「やめる」(ラス扱い) まで
            return {"kind": "free_table", "label": ft, "stop": "対局を終える"}
        p = self.presence.rec()
        sl = p.get("solo") or {}
        dn = (p.get("dine") or {}) if not (p.get("dine") or {}).get("with") else {}
        if dn:                                  # 一人で店に入っている (S75): 食べ終えるか「店を出る」まで
            return {"kind": "dine", "label": "外食", "stop": "店を出る"}
        if p.get("mode") == "busy" and sl.get("kind") == "cook":
            return {"kind": "cook", "label": "食事" if sl.get("ate") else "料理", "stop": "食事を終える" if sl.get("ate") else "料理をやめる"}
        if p.get("mode") == "busy" and sl.get("kind") in solo_mod.KINDS:
            return {"kind": sl["kind"], "label": solo_mod.KINDS[sl["kind"]]["doing"].replace("中", "")}
        if self.body.eating():                  # 食事中 (場所によらない. core/body.py の meal_begin)
            return {"kind": "meal", "label": "食事", "stop": "食事を終える"}
        for c in self.chars:
            if (self.states.get(c) or {}).get("game"):
                return {"kind": "game", "label": "%sとのミニゲーム" % self.chars[c].get("name", "")}
        return None

    def blocked(self, what, act=None):
        """what (solo = 一人の行動 / side_job = 内職 / social = 誰かとすること / game = ミニゲーム / cook = 自炊) を
        いま始められない理由 (押す前に画面に出す). 始められるなら None.
        act (social のとき): そのコマンド. 料理中でも, 台所に立ったままできること (会話・見る. solo.COOK_SIDE) は止めない."""
        if what in ("solo", "side_job", "cook"):
            ow = self.out_with()                # 誰かと出かけている / 相手の家にいる途中: 一人ですること (家事・ジョギング・出かける…) はできない
            if ow:
                return ow
        d = self.doing_now()
        if not d:
            return None
        if what == "cook" and d["kind"] == "rest":
            return None                         # 休んでいる途中に作って食べるのはかまわない
        if what == "game" and d["kind"] == "game":
            return None                         # 続き
        if what == "social" and d["kind"] == "meal":
            return None                         # 食べながら話すのはかまわない
        if what == "social" and d["kind"] == "cook" and d["label"] == "料理":
            if act is not None and act.get("category") in solo_mod.COOK_SIDE:
                return None                     # 料理しながら話す・様子を見るのはかまわない (料理は続く)
            return "料理の途中です（話す・見ることはできます。ほかは「料理をやめる」で終えてから）"
        if d["kind"] == "call":
            if what in ("solo", "cook"):
                return None                     # ながら電話: 手が空く一人のこと (家事・休む・歩き / 電車) はできる. 行動ごとの可否は solo.start
            return self.call_block()
        if d["kind"] == "task":
            return "内職の途中です（先に内職を終えてから）"
        if d["kind"] == "exam":
            return "%sの最中です（13時まで）" % d["label"]
        if d["kind"] == "game":
            return "%sの途中です（先に終えてから）" % d["label"]
        return "%sの途中です（先に「%s」で終えてから）" % (d["label"], d.get("stop") or d["label"] + "を終える")

    def out_with(self, now=None):
        """誰かと外で会っている・一緒にお出かけしている・相手の家に来ている途中なら, 一人ですることを始められない理由. 無ければ None.
        (家に来てもらっている・同居相手と家にいるときは, 声をかけてから一人のことができる)"""
        now = now or time.time()
        w = self.bonds.with_rec()
        cid = self.activity.out_with(now)
        if not cid or cid not in self.chars:
            return None
        name = self.chars[cid].get("name", "")
        if w and w.get("mode") == "visit" and w.get("cid") == cid:
            if w.get("stay"):
                return "%sの家に泊めてもらっています。一人で出かけることはできます（家ですることは、帰ってから）" % name
            return "%sの家に来ている途中です（一人ですることは、帰ってから）" % name
        return "%sと出かけている途中です（一人ですることは、解散してから）" % name

    def blocked_view(self):
        return {w: self.blocked(w) for w in self.BLOCK_KINDS}

    def task_running(self):
        """やりかけの内職を, 一時停止せずにしているところ (ほかのことは始められない)."""
        tok = self.task_active()
        return bool(tok) and not puzzles.paused(self._task_store()[tok])

    def stay_home(self):
        """家を出られない理由 (内職を一時停止したまま: 家事・研鑽・設定などはできるが, 出かける・仕事に行くのは終えてから). 無ければ None."""
        if self.task_active() and not self.task_running():
            return "内職を一時停止したままです（家を出るのは、内職を終えてから）"
        return None

    def you_context(self, dt=None, roll=True):
        """あなた一人の条件式の値 (誰とも関係しない予定・一人の行動の条件用): 時刻・在席・お金・体力・あなたの情報."""
        dt = dt or datetime.fromtimestamp(time.time())    # 在席 (心拍の時刻) と同じ時計で (テストが time.time だけずらしても食い違わない)
        ctx = {"phase": self.phase_at(dt).get("id", ""), "hour": dt.hour, "time": dt.hour * 60 + dt.minute,
               "weekday": dt.weekday(), "day": DAY_KEYS[dt.weekday()], "weekend": dt.weekday() >= 5,
               "month": dt.month, "season": SEASONS[dt.month], "outing": False, "overriding": False, "cuttable": False,
               "away": False, "asleep": False, "busy": False, "free": True, "apart": True, "company": len(self.bonds.company())}
        ctx.update(self.life.money_ctx(None))
        ctx.update(self.presence.ctx(dt.timestamp()))
        ctx.update(self.player_ctx())
        if roll:                    # くじ (画面の理由づけなど, 引かずに見るだけのときは引かない: 乱数の並びを変えない)
            ctx["roll"] = random.randint(0, 99)
        return ctx

    def my_entry(self, kind, name, icon, text, now=None, money=None, skill=None):
        """あなた一人の記録 (誰もそばにいないときの行動の結果). 一人の時間の記録 (mylog) に残し, 画面に出す形で返す."""
        now = now or time.time()
        if text.startswith("（") and text.endswith("）"):
            text = text[1:-1]           # 外側の括弧だけ (「…（7,200円）」の閉じ括弧は残す)
        e = self.solo.note(kind, text, now, id=uuid.uuid4().hex[:12], icon=icon, name=name,
                           **({"money": money} if money else {}), **({"skill": skill} if skill else {}))
        return {"entry": self._my_view(e), "job": None, "llm_error": None}

    @staticmethod
    def _my_view(e):
        """一人の時間の記録を, ログの 1 件の形に (あなたの 1 本の時系列に並べる)."""
        return {"id": e.get("id") or "m%d" % int(e["t"] * 1000), "t": e["t"], "who": None, "who_name": "",
                "action": "_my_" + e.get("kind", ""), "action_name": e.get("name") or MY_KIND_LABEL.get(e.get("kind"), "一人の時間"),
                "icon": e.get("icon") or MY_KIND_ICON.get(e.get("kind"), "🧍"), "text": "（%s）" % e.get("text", ""),
                "deltas": {}, "money": e.get("money") or {}, "skill": e.get("skill") or {}, "image": None, "images": [], "mine": True}

    def action(self, aid):
        for a in self.actions:
            if a.get("id") == aid:
                return a
        raise KeyError("行動が見つかりません: %s" % aid)

    def param_def(self, pid):
        for p in self.params:
            if p["id"] == pid:
                return p
        return None

    # ------------------------------------------------------------------ state / log
    def state(self, cid):
        st = self.states.get(cid)
        if st is None:
            st = store.load(store.wpath("state", cid + ".json"))
            if st is None:
                t = time.time()
                st = {"params": {}, "last_tick": t, "last_interaction": t, "override": None,
                      "cooldowns": {}, "created": t}
            self.states[cid] = st
        for p in self.params:
            st["params"].setdefault(p["id"], float(p.get("init", 50)))
        if not st.get("start_money_v2") and hasattr(self, "life") and hasattr(self, "personas") and self.life.init_her_money(cid, st):
            self.save_state(cid)                   # 相手の最初の所持金 (性格と揺らぎ. 以前の一律 2 万円で始めた相手には差額を一度だけ)
        return st

    def save_state(self, cid):
        store.save(store.wpath("state", cid + ".json"), self.states[cid])

    def log(self, cid):
        if cid not in self.logs:
            self.logs[cid] = store.load(store.wpath("log", cid + ".json"), [])
        return self.logs[cid]

    def save_log(self, cid):
        store.save(store.wpath("log", cid + ".json"), self.logs[cid])

    def find_entry(self, cid, eid):
        for e in reversed(self.log(cid)):
            if e["id"] == eid:
                return e
        return None

    # ------------------------------------------------------------------ scene / context
    def _norm_scene(self, e, char, src):
        asleep = bool(e.get("asleep"))
        pos, neg, pkey = e.get("pos", ""), e.get("neg", ""), e.get("pkey")
        if not pkey and src in ("schedule", "default"):
            # 段 b より前の予定 (文の直書き) も, 既定の文のままなら定義の場面として扱う (🧩 で書き戻せる. 12/19)
            pkey = self.prompts.shipped_key(pos, neg, "scene.")
            if pkey:
                pos = neg = ""
        if pkey and not pos and not neg:
            # 場面の絵の文は組み込みの絵のプロンプトからキーで引く (A88 段 b. 生活の型・お風呂・寝込み・相手の家・お泊り)
            pr = self.prompts.get(pkey)
            pos, neg = pr["pos"], pr["neg"]
        else:
            pkey = None        # 手で文を書いた予定・以前の形 (pos 直書き) はそのまま. 定義には書き戻さない
        outfit = e.get("outfit") or ""
        if e.get("okey") and not outfit:   # 予定の服装の文も定義のキーで持てる (A88 段 c: エプロン・パジャマ)
            outfit = self.prompts.get(e["okey"])["pos"]
        return {"activity": e.get("activity") or "relax", "label": e.get("label") or "",
                "location": e.get("location") or "", "outfit": outfit, "outfit_neg": "",
                "pos": pos, "neg": neg, "pkey": pkey, "effects": e.get("effects") or {},
                "away": bool(e.get("away")), "asleep": asleep, "busy": bool(e.get("busy")),
                # 服装固定 (着せ替えより優先). 未指定なら睡眠中の場面だけ固定
                "fixed_outfit": bool(e.get("fixed_outfit", asleep)),
                "outing": bool(e.get("outing")),   # 外出 (散歩・お出かけ). 部屋着のままにはしない
                "dress": None, "source": src}

    def wardrobe_item(self, char, oid):
        """その人が持っている服 (服の一覧 + その人用の上書き)."""
        return self.wardrobe.item(char, oid) if oid else None

    def _apply_dress(self, char, st, s, dt=None):
        """着せ替え中なら, 服装固定でない場面の服装を差し替える (ミニゲームの服装が最優先).
        頼まれていなければ, 予定どおりの服 (普段着・お出かけ着) のところは本人が選んだ服のことがある (wardrobe.self_pick)."""
        if getattr(self, "_skip_dress", 0):        # scene_flags: 居場所だけ見る (服は選ばない)
            return s
        go = (st.get("game") or {}).get("outfit")
        if go:
            s["outfit"], s["outfit_neg"], s["dress"] = go.get("pos", ""), go.get("neg", ""), go.get("label") or None
            s["remove_tags"] = go.get("remove") or []
            return s
        md = st.get("intim_dress")
        if md and not s["outing"]:      # 大人の場面で脱いだまま / 終わったあとの乱れ (そのまま寝たら朝まで. A90 段 2. 脱衣ゲームと同じ形)
            s["outfit"], s["outfit_neg"], s["dress"] = md.get("pos", ""), md.get("neg", ""), md.get("label") or None
            return s
        o = self.wardrobe.worn(char, st, outing=s["outing"])     # 着せた一式か, 部品の組み合わせ (S30)
        if o and s["outing"] and not o.get("outing_ok"):
            o = None          # 部屋着・パジャマなどは外に着ていかない (お出かけ着のまま)
        s["shoes_in"] = bool(o and not s["outing"] and not s["fixed_outfit"] and (st.get("dress") or {}).get("shoes_in"))
        if not o and dt is not None and s.get("plain_outfit") and not s["fixed_outfit"] and not s["asleep"]:
            o = self.wardrobe.self_pick(char, st, dt, outing=s["outing"] or bool(s.get("plain_out")), text=s["outfit"])
            if o and o.get("usual"):                           # いつもの服の文 (靴だけ気温に合うものに替えた. F37)
                s["outfit"], o = o["pos"], None
            s["self_picked"] = bool(o)
            s["self_coord"] = self.wardrobe.as_coord(o)        # 着せ替えの下書きを, 本人が選んだ服から始める (S62)
        carry = self._carry(char, st, s, dt)
        extra = []
        if carry is not None and not s["fixed_outfit"]:
            o, extra = self._carry_coord(char, st, o, carry, s)     # 外で脱いだ帽子・アクセサリー, 外で着けた物 (A59 段 2)
        s["warm"] = self.wardrobe.warm_of(o, s["outing"])[0] if o and not s["fixed_outfit"] \
            else self.wardrobe.text_parts(s["outfit"])         # 羽織る前の服の部位ごとの暖かさ (F37. 羽織る・脱ぐの判断に)
        if o and not s["fixed_outfit"]:
            s["outfit"], s["outfit_neg"], s["dress"] = o.get("pos", ""), o.get("neg", ""), o.get("name", o["id"])
            s["dress_items"] = self._dress_items(char, o) + [
                "%s: %s" % (wardrobe_mod.SLOTS.get(x.get("slot"), ""), x.get("name", x.get("id", ""))) for x in extra]
        s["outfit"] = self.wardrobe.resolve(char, s["outfit"])   # 文の服装の部品に, その人の色を付ける (毎回同じ色)
        if extra:
            s["outfit"] = join_tags([s["outfit"]] + [x.get("pos", "") for x in extra])
        return self._apply_outer(char, st, s, dt)

    def _dress_items(self, char, o):
        """着ている服の内訳 (🧩 の服装の層に併記): ["トップス: ニット（水色）", …]. 組み合わせでなければ, その 1 着."""
        co = self.wardrobe.as_coord(o)
        if not co:
            return ["%s: %s" % (wardrobe_mod.SLOTS.get(o.get("slot"), "服"), o.get("name", o.get("id", "")))]
        out = []
        for k, key in co.items():
            x = self.wardrobe_item(char, key) or self.wardrobe.get(str(key).split(":")[0]) or {}
            out.append("%s: %s" % (wardrobe_mod.SLOTS.get(wardrobe_mod.key_slot(k), k), x.get("name", key)))
        return out

    # ------------------------------------------------------------------ 持ち出した服 (A59 段 2)
    # 外にいる間 (とあなたの家のお客の間) は, 着てきた服と, その外出で手に入れた服だけ. 着脱できるのはアウター・ハット・アクセサリー.
    # st["carry"] = {since, off: [脱いだ区分], on: [頼んで着けた服の鍵], got: [手に入れた服の鍵]}. 家に戻る・寝ると消える.
    def guest_here(self, cid):
        """同居でない相手が, あなたの家に来ている (お泊りも). 着替えは持ってきていない."""
        w = self.bonds.with_rec()
        return bool(w and w.get("cid") == cid and w.get("mode") == "guest") and self.bonds.living() != cid

    def carrying(self, char, s):
        return bool(s.get("outing")) or self.guest_here(char["id"])

    def _carry(self, char, st, s, dt):
        """持ち出しの記録 (外・お客でなければ None). いまの場面を作るときだけ, 作る・消す (先や過去の場面では読むだけ)."""
        now = time.time()
        current = dt is None or abs(dt.timestamp() - now) < 300
        if s["asleep"] or not hasattr(self, "bonds") or not self.carrying(char, s):
            if current and "carry" in st:
                st.pop("carry", None)
            return None
        c = st.get("carry")
        if c is None and current:
            c = st["carry"] = {"since": now, "off": [], "on": [], "got": []}
            if st.get("outer"):                  # 以前の試着 (寝るまで羽織る) は, 外で着けた物へ (遡及. 一度だけ)
                oid = (st.pop("outer") or {}).get("id")
                if oid:
                    c["on"].append(oid)
                    c["got"].append(oid)
        return c

    def _carry_coord(self, char, st, o, carry, s):
        """組み合わせで着ていれば, 脱いだ帽子・アクセサリーを外し, 外で着けた帽子・アクセサリーを足す.
        文の服装 (組み合わせで表せない) なら外せないので, 着けた物だけを返して文に足す."""
        on = [x for x in (self.wardrobe_item(char, k) for k in carry.get("on") or []) if x and x["slot"] in ("hat", "acc")]
        coord = self.wardrobe.as_coord(o) if o else {}
        s["carry_base"] = dict(coord)
        if not coord:
            s["carry_coord"] = {}
            return o, on
        c = dict(coord)
        off = set(carry.get("off") or [])
        if "hat" in off:
            c.pop("hat", None)
        if "acc" in off:
            for k in wardrobe_mod.ACC_KEYS:
                c.pop(k, None)
        for x in on:
            if x["slot"] == "hat":
                c["hat"] = x["key"]
            elif x["key"] not in c.values():
                free = next((k for k in wardrobe_mod.ACC_KEYS if not c.get(k)), None)
                if free:
                    c[free] = x["key"]
        s["carry_coord"] = dict(c)
        if c == coord:
            return o, []
        v = self.wardrobe.coord_view(char, c, s["outing"], (st.get("dress") or {}).get("off") or ())
        return (v if v["pos"] else o), []

    def _inside(self, st, scene):
        """屋内にいるか (家のお客・屋外でない行き先). 行き先の分からない外は屋外とみなす."""
        if not scene.get("outing"):
            return True
        pl = places_mod.PLACES.get((st.get("override") or {}).get("place") or "")
        return bool(pl and not pl.get("outdoor"))

    def _warm_inside(self, char, st, s, o, dt):
        """店の中 (屋外でない行き先) で, アウターを着ていると暑い: 本人が脱いで手に持つ (1 時間ごとのくじ. 見るたびには変わらない)."""
        if dt is None or not self._inside(st, s):
            return False
        w = season_mod.add(self.wardrobe.scene_warm(s), season_mod.warm(o))      # 部位ごと (F37)
        if max(season_mod.devs(self, char, w, season_mod.temp(dt), True, wardrobe_mod.BODY_PARTS).values()) <= 0.6:
            return False
        return random.Random("%s|%s|outer_off" % (char["id"], dt.strftime("%Y%m%d%H"))).random() < 0.85

    def wear_view(self, char, st, scene):
        """外 (とお客) で頼める着脱: {off: [{slot, name}], on: [{slot, key, name, none?}]}. 頼めなければ None."""
        if scene.get("fixed_outfit") or scene.get("asleep") or not self.carrying(char, scene):
            return None
        c = st.get("carry") or {}
        offs, ons = [], []
        if scene.get("outing"):
            if scene.get("outer"):
                offs.append({"slot": "outer", "name": scene["outer"]})
            else:
                seen = set()
                for k in ([scene["outer_hand_key"]] if scene.get("outer_hand_key") else []) + list(c.get("got") or []):
                    x = self.wardrobe_item(char, k)
                    if x and x["kind"] == wardrobe_mod.OUTER and x["key"] not in seen:
                        seen.add(x["key"])
                        ons.append({"slot": "outer", "key": x["key"], "name": x["name"]})
                if not ons:
                    ons.append({"slot": "outer", "key": None, "name": "上着", "none": True})     # 持ってきていない

        def names(keys):
            return "・".join(x["name"] for x in (self.wardrobe_item(char, k) for k in keys) if x)
        cc, base = scene.get("carry_coord") or {}, scene.get("carry_base") or {}
        off = c.get("off") or []
        if cc.get("hat"):
            offs.append({"slot": "hat", "name": names([cc["hat"]])})
        elif base.get("hat") and "hat" in off:
            ons.append({"slot": "hat", "key": None, "name": names([base["hat"]])})
        acc = [cc[k] for k in wardrobe_mod.ACC_KEYS if cc.get(k)]
        if acc:
            offs.append({"slot": "acc", "name": names(acc)})
        elif "acc" in off and any(base.get(k) for k in wardrobe_mod.ACC_KEYS):
            ons.append({"slot": "acc", "key": None, "name": names([base[k] for k in wardrobe_mod.ACC_KEYS if base.get(k)])})
        if not cc:                     # 文の服装 (組み合わせでない): 外で着けた帽子・アクセサリーは文に足してあるので, それを外せる
            for sl in ("hat", "acc"):
                keys = [k for k in c.get("on") or [] if (self.wardrobe_item(char, k) or {}).get("slot") == sl]
                if keys:
                    offs.append({"slot": sl, "name": names(keys)})
        worn = set(cc.values()) | set(c.get("on") or [])
        for k in c.get("got") or []:
            x = self.wardrobe_item(char, k)
            if x and x["slot"] in ("hat", "acc") and x["key"] not in worn:
                ons.append({"slot": x["slot"], "key": x["key"], "name": x["name"]})
        return {"off": offs, "on": ons} if offs or ons else None

    def _wear_req(self, char, st, pick, dt):
        """「脱いで」「着て」の頼み (pick = off:<区分> / on:<区分>[:<服の鍵>]) を確かめて, 返事を決める."""
        parts = str(pick or "").split(":", 2)
        if len(parts) < 2 or parts[0] not in ("on", "off") or parts[1] not in ("outer", "hat", "acc"):
            raise ValueError("脱ぐか着るかと、どれかを選んでください")
        on, slot, key = parts[0] == "on", parts[1], (parts[2] if len(parts) > 2 and parts[2] else None)
        scene = self.scene_at(char, st, dt)
        wv = self.wear_view(char, st, scene)
        if not wv:
            raise ValueError("いまは頼めません（外にいるときか、遊びに来ているときに）")
        hit = next((x for x in wv["on" if on else "off"] if x["slot"] == slot and x.get("key") == key), None)
        if not hit:
            raise ValueError("いまは頼めません（着てきた物か、外で手に入れた物だけ）")
        item = None
        if slot == "outer":
            item = self.wardrobe_item(char, key) if on and key else \
                (self.wardrobe.outer_pick(char, st, dt, base=self.wardrobe.scene_warm(scene)) if not on else None)
            if not on and not item:
                item = next((x for x in (self.wardrobe_item(char, k) for k in (st.get("carry") or {}).get("on") or [])
                             if x and x["kind"] == wardrobe_mod.OUTER), None)
        elif key:
            item = self.wardrobe_item(char, key)
        feel = self.wear_feel(char, st, scene, on, item if slot == "outer" or key else None, dt) \
            if not hit.get("none") else "none"
        if feel == "none" and not hit.get("none"):
            feel = "on"
        return {"on": on, "slot": slot, "key": key, "feel": feel, "name": hit["name"]}

    def wear_feel(self, char, st, scene, on, item, dt):
        """外で着て / 脱いで と頼まれたときの返事: on / off (受ける) / cold (寒いから脱ぎたくない) / hot (暑いから着たくない) /
        mood. 暑さ寒さは, いまの服とその品の部位ごとの暖かさから (必ず受ける, にはしない. F37)."""
        if st["params"].get("mood", 50) < 25 and random.random() < 0.7:
            return "mood"
        if item is not None:
            w0 = self.wardrobe.scene_warm(scene)              # 羽織ったアウターは入っていない
            dw = season_mod.warm(item)
            if on:
                w = season_mod.add(w0, dw)
            else:
                w = w0 if item.get("kind") == wardrobe_mod.OUTER else season_mod.add(w0, {p: -v for p, v in dw.items()})
            d = season_mod.devs(self, char, w, season_mod.temp(dt), self._inside(st, scene), wardrobe_mod.BODY_PARTS)
            if not on and min(d.values()) < -1.0 and random.random() < 0.75:
                return "cold"
            if on and max(d.values()) > 1.0 and random.random() < 0.75:
                return "hot"
        return "on" if on else "off"

    def _wear_apply(self, char, st, wear, now):
        c = st.setdefault("carry", {"since": now, "off": [], "on": [], "got": []})
        slot, key = wear["slot"], wear["key"]

        def same(k):
            x = self.wardrobe_item(char, k) or {}
            return (x.get("kind") == wardrobe_mod.OUTER) if slot == "outer" else x.get("slot") == slot
        if wear["on"]:
            c["off"] = [x for x in c.get("off") or [] if x != slot]
            if slot == "outer":
                c["on"] = [k for k in c.get("on") or [] if not same(k)]
                hand = key
                if not hand:
                    raise ValueError("羽織る物がありません")
                c["on"].append(hand)
            elif key:
                if slot == "hat":
                    c["on"] = [k for k in c.get("on") or [] if not same(k)]
                if key not in c["on"]:
                    c["on"].append(key)
        else:
            c["on"] = [k for k in c.get("on") or [] if not same(k)]
            if slot not in c.setdefault("off", []):
                c["off"].append(slot)

    def _apply_outer(self, char, st, s, dt):
        """外にいるとき, いまの服の上にアウターを羽織る: その場で着てくれたもの (st["outer"]. 寝るまで) か,
        出かけるときに本人がその日に選んだもの (wardrobe.outer_pick). 服装固定の場面・家の中では羽織らない."""
        s["outer"] = None
        if s["fixed_outfit"] or s["asleep"] or not hasattr(self, "bonds"):
            return s
        o = None
        s["outer_hand"] = s["outer_hand_key"] = None
        c = st.get("carry") if s["outing"] else None
        mine = [x for x in (self.wardrobe_item(char, k) for k in (c or {}).get("on") or []) if x and x["kind"] == wardrobe_mod.OUTER]
        if mine:                                  # 頼んで羽織ってもらった物 (手に持っていた物・外で手に入れた物. A59 段 2)
            o = mine[-1]
        elif st.get("outer"):
            if s["outing"]:
                o = self.wardrobe_item(char, st["outer"].get("id"))
        elif dt is not None and s["outing"]:
            o = self.wardrobe.outer_pick(char, st, dt, base=self.wardrobe.scene_warm(s))   # いまの服の部位ごとの暖かさで (S38・F37)
        if o and c is not None and ("outer" in (c.get("off") or []) or (not mine and self._warm_inside(char, st, s, o, dt))):
            s["outer_hand"], s["outer_hand_key"] = o.get("name", o["id"]), o.get("key", o["id"])     # 脱いで手に持っている
            o = None
        if o:
            s["outfit"] = join_tags([o.get("pos", ""), s["outfit"]])
            s["outfit_neg"] = join_tags([s["outfit_neg"], o.get("neg", "")])
            s["outer"] = o.get("name", o["id"])
        return s

    def scheduled_scene(self, char, dt):
        """予定の場面. 基本の予定に, その日の生活リズムの揺らぎ (寝坊・夜ふかし・残業など. core/rhythm.py) を効かせ,
        知り合いと会う予定 (core/circle.py) も重ねる."""
        s = self.own_scene(char, dt)
        if hasattr(self, "circle") and char.get("id") in self.chars:
            st = self.state(char["id"])
            if st.get("circle"):
                s = self.circle.scene(char, st, s, dt)
        return s

    def own_scene(self, char, dt):
        """本人の予定 (生活リズムの揺らぎまで. 知り合いと会う予定は重ねない. 予定を作るときの空きの確かめ用)."""
        if not char.get("schedule") or not hasattr(self, "rhythm"):
            return self._base_scene(char, dt)
        return self.rhythm.adjust(char, dt, lambda t: self._base_scene(char, t))

    def _base_scene(self, char, dt):
        """基本の予定の場面 (揺らぎなし)."""
        mins = dt.hour * 60 + dt.minute
        sched = char.get("schedule") or []
        for e in sched:
            if day_match(e.get("days"), dt) and in_range(mins, e.get("from", "00:00"), e.get("to", "24:00")):
                s = self._norm_scene(e, char, "schedule")
                break
        else:
            if not any(e.get("asleep") for e in sched) and in_range(mins, *DEFAULT_SLEEP):
                # 予定に睡眠が一つも無い: 誰でも夜は寝ている (一日中起きていることにしない)
                s = self._norm_scene(DEFAULT_SLEEP_SCENE, char, "default_sleep")
            else:
                s = self._norm_scene(char.get("default_activity") or {}, char, "default")
        return self._plain_dress(char, s)

    def default_scene(self, char):
        """予定の無い時間のふだんの過ごし方 (default_activity). もうお風呂に入った夜の入浴の時間など (clean.bathed)."""
        return self._plain_dress(char, self._norm_scene(char.get("default_activity") or {}, char, "default"))

    def _plain_dress(self, char, s):
        """予定の場面の服装の印 (服の指定が無ければ本人が選ぶ)."""
        oo = char.get("outfit_outing") or ""
        s["plain_out"] = bool(oo) and s["outfit"] == oo and not s["outing"]     # 仕事など: 予定の服装がお出かけ着の文のまま (F37)
        s["plain_outfit"] = not s["outfit"] or s["plain_out"]       # 予定に服の指定が無い (普段着): 本人が選ぶ
        s["outfit"] = s["outfit"] or char.get("outfit_default", "") or self.prompts.get("outfit.default")["pos"]
        return s

    def scene_flags(self, char, st, dt):
        """居場所・寝ている などを見るだけの場面 (服は選ばない: 服選びは away / asleep / busy を変えず, 何度も呼ぶと重い).
        テストが scene_at を差し替えても効くように, 中では self.scene_at を呼ぶ."""
        self._skip_dress = getattr(self, "_skip_dress", 0) + 1
        try:
            return self.scene_at(char, st, dt)
        finally:
            self._skip_dress -= 1

    def scene_at(self, char, st, dt):
        base = self.scheduled_scene(char, dt)
        hx = self.appoint.heading(char["id"], dt.timestamp()) if hasattr(self, "appoint") and not st.get("override") else None
        if hx:                                  # 約束の場所へ向かっている (相手の移動. core/appoint.py の plan.go)
            base = dict(base, label="%sへ向かっている" % self.places.label(hx["place"]),
                        away=True, busy=True, activity="moving")
        ov = st.get("override")
        if not (ov and ov.get("until", 0) > dt.timestamp()) and hasattr(self, "athome"):
            base = self.clean.bathed(char, st, base, dt.timestamp())       # もうお風呂に入った (一緒に・勧めて・汗で): 予定の入浴はしない
            base = self.stay.scene(char, base, dt.timestamp()) \
                or self.athome.host_scene(char, base, dt.timestamp())       # 泊まっている / 相手の家に来ているあいだは, 相手も家にいる
            base = self.appoint.wait_scene(char, base, dt.timestamp())     # 「今から家においで」と言ったあとは, 着くまで家にいる (A25)
            base = self.care.sick_scene(char, st, base, dt.timestamp())     # 風邪: 予定の外出は休んで家で寝ている
            base = self.clean.skip_bath(char, st, base, dt.timestamp())     # 疲れた日は, お風呂を飛ばすことがある (S67)
        if ov and ov.get("until", 0) > dt.timestamp():
            s = self._norm_scene(ov, char, "override")
            tt = dt.timestamp()
            trip = self.outing_trip(st, tt) if ov.get("outing") else None
            if trip:                                  # 一緒に移動中 (行き・帰り. いまの区間: 電車に乗っている など)
                i, _ = self.geo.seg_now(trip, tt)
                seg = (trip.get("segs") or [[None, 0, ""]])[i or 0][2] if trip.get("segs") else ""
                where = ov.get("location", "") if trip["dir"] == "go" else "家"
                s["label"] = "一緒に%sへ移動中%s" % (where, "（%s）" % seg if seg and seg != "移動している" else "")
                s["activity"] = "moving"
                kind = (trip.get("segs") or [["walk"]])[i or 0][0]
                s["pkey"] = self.TRIP_KEYS.get(kind, self.TRIP_KEYS["walk"])   # 絵も移動の区間に (電車なら車内 など)
                s["pos"], s["neg"] = self.prompts.get(s["pkey"])["pos"], self.prompts.get(s["pkey"])["neg"]
                s["trip"] = kind                          # 条件 trip (様子を見るの文: 歩いている / 電車 / 車 など)
            elif ov.get("outing") and ov.get("arr", 0) > tt:            # お出かけの移動中 (以前の形の記録)
                s["label"] = "%sへ向かっている" % ov.get("location", "")
            elif ov.get("outing") and ov.get("leave") and tt >= ov["leave"]:
                s["label"] = "%sからの帰り道" % ov.get("location", "")
            s["plain_outfit"] = s["outfit"] == "@outing" or (not s["outfit"] and (s["outing"] or base.get("plain_outfit")))
            if s["outfit"] == "@outing" or (s["outing"] and not s["outfit"]):
                s["outfit"] = char.get("outfit_outing") or char.get("outfit_default", "")
            s["outfit"] = s["outfit"] or base["outfit"]
            s["until"] = ov["until"]
            if ov.get("hotel_night") and base.get("asleep") and not trip and not (st.get("intim") or {}).get("cur") \
                    and not (getattr(self, "intimscene", None) and self.intimscene.active(char["id"])):
                s.update(asleep=True, busy=False, activity="sleep", label="ホテルで寝ている")     # 泊まっている夜 (NSFW 段 4)
            return self._apply_dress(char, st, self._meal_wait_scene(char, st, self.cookby.scene(st, s, dt.timestamp()), dt.timestamp()), dt)
        return self._apply_dress(char, st, self._meal_wait_scene(char, st, self.cookby.scene(st, base, dt.timestamp()), dt.timestamp()), dt)

    def _meal_wait_scene(self, char, st, s, t):
        """あなたが料理を作るのを相手が待っている間 (S100 F27): 予定の食事どきの「食べている」場面にしない.
        場所・服はそのまま, busy にはしない (話しかけられる). 店で待っている間は dine の段の場面が既にある."""
        ms = self.body.meal_state(char["id"], t, st) if hasattr(self, "body") else None
        if ms and ms["kind"] == "wait" and ms["src"] == "solo" and ((self.bonds.with_rec() or {}).get("cid") == char["id"] or self.bonds.living() == char["id"]):
            return dict(s, label="料理ができるのを待っている", activity="meal_wait", busy=False, asleep=False,
                        pos=self.prompts.get("scene.meal_wait")["pos"], neg="", pkey="scene.meal_wait")
        return s

    def phase_at(self, dt):
        mins = dt.hour * 60 + dt.minute
        for p in self.world.get("phases") or []:
            if in_range(mins, p.get("from", "00:00"), p.get("to", "24:00")):
                return p
        return {"id": "day", "label": "", "pos": "", "neg": ""}

    def context(self, char, st, dt, scene=None, view=True):
        """条件式の値. view=True ならあなたから見た値 (離れている相手は away=True = そばにいない).
        view=False なら本人の状態のまま (本人のパラメータの動き・出来事に使う. 離れていても自分の予定どおりに過ごしている)."""
        scene = scene or self.scene_at(char, st, dt)
        ctx = {k: round(v, 3) for k, v in st["params"].items()}
        ctx.update({
            "activity": scene["activity"], "location": scene["location"],
            "away": scene["away"], "asleep": scene["asleep"], "busy": scene["busy"],
            "out": scene["away"],          # 本人が (自分の予定で) 出かけている. away はこのあと「あなたから見てそばにいない」に変わりうる
            "free": not (scene["away"] or scene["asleep"] or scene["busy"]),
            "phase": self.phase_at(dt).get("id", ""), "hour": dt.hour, "time": dt.hour * 60 + dt.minute,
            "weekday": dt.weekday(), "day": DAY_KEYS[dt.weekday()], "weekend": dt.weekday() >= 5,
            "absent": round((dt.timestamp() - st.get("last_interaction", dt.timestamp())) / 3600.0, 2),
            "repeat": 0, "outfit": self._outfit_id(st),
            "outing": scene.get("outing", False),
            # 一緒のお出かけで, いまの移動の区間 (walk / run / wait / ride / stand / bike / car / taxi) と,
            # 行き先で過ごしている間のそこですること (eat / tea / see / shop / walk など. places.main_do). どちらでもなければ none
            "trip": scene.get("trip") or "none", "spot": self._spot(st, scene, dt.timestamp()),
            # 行動による一時的な過ごし方 (ゲーム・映画・散歩など) の最中か. 寝ているのは除く
            "overriding": scene.get("source") == "override" and not scene["asleep"],
            # そのうち, コマンドで始めた「一緒にすること」(ゲーム・映画・テレビ・お風呂など) の最中か (「切り上げる」で終えられる).
            # 来客・相手の家・頼みごと・手伝い・お出かけの一時シーンは含まない (それぞれ別の終え方がある)
            "cuttable": bool(self.cut_label(st, dt.timestamp())) and not scene["asleep"],
            "month": dt.month, "season": SEASONS[dt.month],
        })
        ctx.update(self.life.money_ctx(st))                    # my_money / her_money / invest_value / profit
        ctx.update(self.life.mood_ctx(st, dt.timestamp()))     # cause / knows / reason / untold / request / away_events
        ctx.update(self.presence.ctx(dt.timestamp()))          # presence / said / left_mode / left_h
        ctx.update(self.bonds.ctx(char["id"], st, dt.timestamp()))   # stage / apart / with_mode / company / living_other / rivals
        ctx.update(self.love.ctx(char, st, dt.timestamp()))   # lover / love_ans / love_want / live_want (core/love.py)
        if ctx["apart"] and view:
            ctx["away"] = True      # あなたから見れば, そばにいない (free は相手自身の予定のまま = 誘えるか)
        ctx.update({k: round(v, 1) for k, v in self.attach.view(char, st).items()})      # devotion / dependence
        ctx.update(self.waves.ctx(char, st))                   # wave / wave_apart / wave_near / fresh (core/waves.py)
        ctx["wave_apart"] = round(ctx["wave_apart"] * self.circle.contact_f(char, st, dt.timestamp()), 3)    # 知り合いと会っている最中 (core/circle.py)
        ctx["fight"] = self.quarrel.active(st, dt.timestamp())                            # 言い争いのあと (素っ気ない)
        ctx["bind_open"] = self.bind.open_any(char, st, dt.timestamp())   # 交友の予定を前もって言われて, まだ返していない (core/bind.py. A77)
        ctx["vm_open"] = self.visitmark.q_open(char, st, dt.timestamp())      # 相手の家の来客に気づいた / 聞かされた / 鉢合わせた (A85)
        ctx["affair_found"] = self.circle.found(char, st)      # ほかに会っている人がいると分かって, まだ問い詰めていない (core/circle.py 段 4)
        ctx["roll"] = random.randint(0, 99)
        ctx.update(self.player_ctx())                          # player_gender / player_age / player_has_job / player_likes
        ctx["player_sick"] = self.body.level()                 # あなたの体調 (0〜3. そばにいれば顔色で分かる)
        ctx["player_hungry"] = self.body.rec()["satiety"] < 30                    # 反応を確率で分けたいとき用 (例: sk_cook<30, roll<50)
        ctx["cook_ok"] = False if ctx["apart"] else self.cookby.can_offer(char, st, dt.timestamp())   # 相手が作ってくれる所・材料 (S72)
        # 体感 (S59): そばにいるときだけ. 外は外の気温, 家の中はその家の室温 (冷暖房しだい). その日の極端さと天気は離れていても
        ctx["feel"] = "" if ctx["apart"] else season_mod.feel(
            self, char, dt, inside=None if self.outside_with(char["id"], dt.timestamp()) else self.wardrobe.ac_of(char, dt))
        ctx["day_feel"] = season_mod.day_feel(dt.date())
        ctx["wx"] = outdoor_mod.weather(dt)["id"]
        ctx["tv_seen"] = self.tv.seen_ctx(char, st, dt.timestamp()) if ctx["apart"] else 0      # 前の晩に観た番組をまだ話していない (S61)
        ctx["tv_serial_on"] = 0 if ctx["apart"] else self.tv.serial_on(char, st, dt.timestamp())     # 一緒に追っている連続ドラマの時間
        ctx["outside"] = False if ctx["apart"] else self.posing.outside(char["id"])     # そばにいて外か (ふれあいの場所の条件. S57)
        ctx["meal"] = self.meal_with(char["id"], ctx, dt.timestamp())      # 一緒に食べている食事 (食べながら「料理の話をする」)
        ctx["meal_lv"] = ((self.body.eating(dt.timestamp()) or {}).get("lv") or "none") if ctx["meal"] in ("mine", "hers", "stock") else "none"   # その味の出来 (good / ok / bad)
        return ctx

    MEAL_WITH = {"cook": "mine", "made": "hers", "stock": "stock"}

    def meal_with(self, cid, ctx, t):
        """いま cid と一緒に食べている食事: out = 一緒に出かけた店で過ごしている (spot=eat) / mine = あなたが作った /
        hers = 作ってもらった / stock = 作り置きを温めた / none = 一緒に食べていない. 店のほかは, 食事中の記録の with で見る
        (場所によらない 1 つの食事中. core/body.py の meal_begin).
        店では, 食事の途中の判定 (body.meal_state) が「店で食べている」と言うあいだだけ out. 入るまで待つ・注文・料理を待つ・
        食べ終えたあとは none (F45: 料理が来る前の「料理の話」が食べている場面になっていた. dine の記録を直に読まない)."""
        if ctx.get("spot") == "eat":
            ms = self.body.meal_state(cid, t)
            return "out" if ms and ms["kind"] == "eat" and ms["src"] == "dine" else "none"
        if ctx.get("apart"):
            return "none"
        m = self.body.eating(t)
        if not m or m.get("with") != cid:
            return "none"
        return self.MEAL_WITH.get(m.get("how"), "none")

    @staticmethod
    def _spot(st, scene, t):
        """一緒に出かけた先で過ごしている間の, そこですること (places.main_do). 移動中・出かけていなければ "none"."""
        ov = st.get("override") or {}
        pl = ov.get("place")
        if not (scene.get("outing") and ov.get("outing") and scene.get("source") == "override") or scene.get("trip")                 or scene.get("activity") == "moving" or pl not in places_mod.PLACES                 or ov.get("arr", 0) > t or (ov.get("leave") and t >= ov["leave"]):
            return "none"
        return places_mod.main_do(pl)

    # ------------------------------------------------------------------ time
    def _clamp(self, p, v):
        return max(float(p.get("min", 0)), min(float(p.get("max", 100)), v))

    LONELY_BASE_K = 25       # 寂しがりの倍率 1 あたり, 何もないときに落ち着く寂しさがどれだけ上下するか

    @classmethod
    def lonely_base(cls, tr):
        """性格による, 一人でいて落ち着く寂しさの上下 (寂しがり +・一人が平気 −). 性格の寂しくなりやすさ (rate.loneliness) から."""
        return (float((tr.get("rate") or {}).get("loneliness", 1)) - 1) * cls.LONELY_BASE_K

    @staticmethod
    def lonely_bond(st):
        """あなたの在・不在が寂しさに響く度合い (0〜1): 好感度 25 以下で 0, 60 以上で 1."""
        return max(0.0, min(1.0, (float(st["params"].get("affection", 50)) - 25) / 35.0))

    def _step(self, char, st, dt, h):
        scene = self.scene_at(char, st, dt)
        if scene["asleep"] and st.get("dress") and char.get("dress_reset_on_sleep", True):
            st["dress"] = None   # 寝たら翌日はスケジュール通りの服に戻る
        shoesin_mod.step(self, char, st, dt.timestamp(), h, scene)     # 家の中の靴: 脱ぐきっかけ・床の汚れ / 下ろしたての靴を外で履いた (S68)
        if scene["asleep"] and (st.get("outer") or st.get("tryon") or st.get("carry")):
            st.pop("outer", None)    # その場で羽織ってくれたアウターも, その日かぎり
            st.pop("tryon", None)
            st.pop("carry", None)
        ctx = self.context(char, st, dt, scene, view=False)     # 本人の過ごし方で動く (あなたから見えるかとは別)
        vals = st["params"]
        floor = float(self.bonds.cfg()["cool_floor"])
        t = dt.timestamp()
        self.bonds.log_with(char["id"], st, t, h, scene["asleep"])     # 一緒にいた時間 (日ごと. F25)
        out_e = self.with_energy(char["id"], t)     # 一緒に出かけた先: 相手の体力は, そこですることで動く (予定の速さ・行動の効き目の代わり. S41)
        pres = self.presence.effects(t) if not scene["away"] and self.bonds.together(char["id"], t) else {}
        if pres and not self.bonds.alone_with(char["id"], t):
            # そばにいる効果 (寂しさが紛れる) は, あなたとその人の二人きりのときだけ. ほかの人もいる中では, あなたへの寂しさは紛れない
            pres = {k: v for k, v in pres.items() if not (k == "loneliness" and float(v) < 0)}
        tr = self.traits(char)
        t_rate, t_drift, t_speed = tr.get("rate") or {}, tr.get("drift") or {}, tr.get("drift_speed") or {}
        ul = self.home.untold_lonely(char, st, t)
        if ul:                                  # 声をかけずに一人のことを始めた: その間, 寂しさが少しずつ募る (性格・好感度しだい. core/home.py)
            ul *= 1 + 0.5 * self.attach.factor(char, st, "dependence")     # 依存しているほど堪える
            pres = dict(pres, loneliness=float(pres.get("loneliness", 0)) + ul)
        if pres.get("loneliness"):
            # あなたがいる・いないで寂しさが動くのは, あなたに気持ちがあるときだけ. 関係が冷えていれば, いなくても寂しくならず, いても紛れない
            pres = dict(pres, loneliness=float(pres["loneliness"]) * self.lonely_bond(st))
        for p in self.params:
            pid = p["id"]
            v = vals.get(pid, float(p.get("init", 50)))
            rate = float(p.get("rate", 0))
            for r in p.get("rate_rules") or []:
                if cond.check(r.get("when", ""), ctx):
                    rate = float(r.get("rate", 0))
                    break
            if pid == "energy" and out_e is not None:
                rate = out_e
            if pid != "loneliness":
                if rate < 0 or pid != "energy" or out_e is None:     # 休んで戻る分は, 性格で変えない
                    rate *= float(t_rate.get(pid, 1))
            elif rate > 0:      # 寂しがりの性格ほど・依存しているほど, 一人だと寂しくなりやすい (外で紛れる速さは性格によらない)
                rate *= float(t_rate.get(pid, 1)) * (1 + 0.3 * self.attach.factor(char, st, "dependence"))
            if rate < 0 and pid in ("satiety", "hydration"):      # お腹のすきやすさの個体差 (毎回同じ. core/taste.py)
                rate *= taste_mod.appetite(char)
            if rate > 0 and pid in WAVE_RATE:        # 生活の波: 忙しい・人付き合いが多い時期は寂しさがたまりにくい など (core/waves.py)
                rate *= self.waves.mult(char, st, WAVE_RATE[pid])
                if st.get("circle"):                 # 知り合いと会う予定で紛れる分を, ほかの時間でならす (core/circle.py fill_f)
                    rate *= self.circle.fill_f(char, st, t, pid)
            sfx = 0.0 if pid == "energy" and out_e is not None else float(scene["effects"].get(pid, 0))
            d = rate * h + sfx * h + float(pres.get(pid, 0)) * h
            if pid == "hygiene":         # 汗をかく場面 (お出かけ・暑い外・手伝い. S67)
                d -= self.clean.sweat_rate(char, st, scene, t) * h
            dr = p.get("drift")
            if dr:
                target = float(dr.get("target", v)) + float(t_drift.get(pid, self.lonely_base(tr) if pid == "loneliness" else 0)) + sum(
                    float(m.get("add", 0)) for m in dr.get("mods") or [] if cond.check(m.get("when", ""), ctx))
                if pid in ("heart", "shyness") and pres:             # そばにいるとき, 恋心がドキドキ・照れににじむ (A84)
                    target += self.love.glow(st, pid)
                if pid == "mood":
                    target += self.waves.mood_shift(char, st)       # 落ち込んでいる時期は, 機嫌の落ち着く先が下がる
                    target += season_mod.winter_blue(self, char, dt)  # 冬の日の短さ: 気分の沈みやすい性格だけ (S39)
                    if not scene["away"] and (self.bonds.mode(char["id"], t) in ("home", "guest") or self.guest_here(char["id"])):      # あなたの家の室温 (冷暖房しだい. S39. 留守番の間も)
                        target += season_mod.room_mood(self, char, self.home.room_now(t)[0])
                speed = float(dr.get("rate", 0)) * float(t_speed.get(pid, 1))
                if pid == "stress":         # 汚れが気になる人は, 不潔でストレスがたまる (S67)
                    target += self.clean.stress_add(char, float(vals.get("hygiene", 80)))
                if pid == "stress":         # ストレス耐性: たまりやすい人ほど速くたまり, 遅く抜ける (A61)
                    k = self.stress_k(char, st)
                    speed *= k if target > v else 1.0 / k
                d += (target - v) * min(1.0, speed * h)
            if d < 0 and pid in FLOORED:
                # 時間だけで冷める分 (寂しさが続く など) は, ご無沙汰で冷めるのと同じ下限に近づくほど鈍り, そこで止まる.
                # 下がりきるのは, はっきりした出来事 (嫉妬・ひどいことをされた など) があったときだけ
                room = v - floor
                d = 0.0 if room <= 0 else max(-room, d * min(1.0, room / 15.0))
            vals[pid] = self._clamp(p, v + d)
        if st.get("fill"):             # 食べている間: 食べた時間の分ずつお腹・水分に入る (her_fill)
            body_mod.digest(st["fill"], t + h * 1800, lambda g, part: self._eat_in(st, g, part))

    def from_phone(self):
        """この呼び出しが, スマホ用の入り口 (/phone. 外から開く画面) からか. そこからの操作は在席 (心拍・操作の時刻) を動かさない:
        家の画面を閉じている間は, 閉じていた間の過ごし方 (行動パターン・予定) のままで, スマホだけ見ている."""
        return bool(getattr(self.via, "phone", False))

    def tick(self, cid, now=None):
        char, st = self.char(cid), self.state(cid)
        now = now or time.time()
        t = st.get("last_tick") or now
        if now - t > MAX_CATCHUP_SEC:
            self.purse.skip(char, st, int((now - MAX_CATCHUP_SEC - t) // 86400))    # 追いつけない分の収支は, 平均でまとめて
            t = now - MAX_CATCHUP_SEC
        t_from = t
        changed = False
        if not st.get("familiar_v1"):
            self.familiar.retro(char, st, now)     # なじみ・いつもの会い方を, 今ある記録から一度だけ見積もる (A118)
            changed = True
        self.life.tick_world(now)
        self.home.tick(now)                    # 家は暮らしているうちに少しずつ散らかる
        while t + STEP_SEC <= now:
            self._step(char, st, datetime.fromtimestamp(t + STEP_SEC / 2), STEP_SEC / 3600.0)
            self.life.step(char, st, t, t + STEP_SEC, STEP_SEC / 3600.0)   # お金の出入り・キャラ側の出来事
            self.bonds.step(char, st, t + STEP_SEC, STEP_SEC / 3600.0)     # ほかの人との仲に気づく (嫉妬)
            self.love.step(char, st, t + STEP_SEC, STEP_SEC / 3600.0)      # 恋心が落ち着く先へ寄る (A84)
            self.intimacy.step(char, st, t + STEP_SEC, STEP_SEC / 3600.0)  # 欲求・高まり・欲求不満 (A90. モードがオフなら何もしない)
            self.wardrobe.step(char, st, t + STEP_SEC, STEP_SEC / 3600.0)  # ときどき自分で服を買う
            self.cookby.nibble(char, st, t + STEP_SEC)                     # 同居相手が留守に作り置きを食べる (S77)
            t += STEP_SEC
            changed = True
        st["last_tick"] = t
        self.intimacy.tick(char, st, now)          # 二人で過ごしているひとまとまりの終わり (A90)
        if self.care.tick(char, st, now, (t - t_from) / 3600.0):        # 風邪をひく / 治る
            changed = True
        if st.get("anniv_msgs"):
            self.anniv.tick(char, st, now)     # 相手から言ってくること (記念日・誕生日の話・あなたの誕生日)
            changed = True
        if self.bonds.living() == cid:
            self.chores.tick(char, st, now)    # 同居相手の家事 (自分の担当・あなたの担当を気にする・さぼりの知らせ)
        if self.cookby.tick(char, st, now):    # 作ってもらっているご飯ができた・分担の夕飯 (S72)
            changed = True
        if self.bonds.living() == cid or self.bonds.mode(cid, now) == "guest":
            self.aircon.tick(char, st, now)    # 部屋の暑さ・寒さで冷暖房を言ってくる / 変える / 我慢する (S58. 来ている相手も S61)
        if self.clean.tick(char, st, now):     # 汗をかいたらすぐ流したい・あなたの汗くささに気づく (S67)
            changed = True
        if self.bonds.living() == cid or self.bonds.mode(cid, now) in ("guest", "visit"):
            self.ambience.tick(char, st, now)  # 音楽・香りの効きと反応・相手の家で流れている音楽 (S61)
        if self.bonds.stage(cid) in ("live", "visit"):
            self.moneytalk.tick(char, st, now)  # あなたのお金の使い方に気づいて口を出すか
        if self.shopwant.tick(char, st, now):   # 一緒にいる店で, 相手からあなたに買ってくれる
            changed = True
        if st.get("fight") or st.get("chores_fight"):
            self.quarrel.tick(char, st, now)   # 言い争い (始まる・収まる・相手から謝る)
            changed = True
        ov = st.get("override")
        if ov and ov.get("arrive") and ov.get("arr", now + 1) <= now:
            self._outing_arrived(char, st, ov, now)       # 一緒に移動して行き先に着いた: そこでの反応と絵
            changed = True
        if ov and ov.get("until", 0) <= now and st.get("override") is ov:      # 着いて置き換わった (来客) なら, そちらは残す
            out = self.parting._meeting_out(char, st, now) is ov
            if out and self.parting.meal_defer(char, st, ov, "meet", now):
                pass                                      # 食事の途中 (S100 F28): 食べ終わるまで時間を延ばす
            elif out and self.aim.door(char, st, ov, "meet", now):
                pass                                      # 時間が来た: 「じゃあ, 帰るね」を出して少し待つ (A71)
            else:
                if out:
                    self.parting.timeup(char, st, ov, now)     # 外で会っていたお出かけの時間が来た: 別れの一言 (このあと sync で解散)
                st["override"] = None
            changed = True
        w = self.bonds.with_rec() or {}
        if not st.get("override") and self.guest_here(cid) and not (w.get("left_t") or w.get("stay") or w.get("help")) \
                and float(w.get("until", 0)) > now:
            # 来ている間の過ごし方 (映画など) が終わった: 「あなたの家に遊びに来ている」に戻す (以前は相手の生活の型の場面 =
            # 自分の家の「夕飯の支度」などが出ていた. 12/01)
            st["override"] = self._guest_override("invite_home", now)
            changed = True
        if self.athome.live(cid, now):          # 相手の家での手伝いの時間が来た
            changed = True
        if self.stay.live(cid, now):            # 夜遅く: 相手から「泊まっていく？」
            changed = True
        if self.askhelp.live(cid, now) or self.askhelp.tick(char, st, now):     # 頼んだ手伝いの時間が来た / 貸しの催促・うやむや
            changed = True
        if self.forfeit.tick(char, st, now):    # 罰ゲームの約束 (果たした・催促・期限) と, 相手が持っている券
            changed = True
        self.bonds.sync(cid, st, now)         # 外で会っていたお出かけが終わった / 遊びに来ていた時間が過ぎた
        if changed:
            self.save_state(cid)

    # ------------------------------------------------------------------ prompt
    def active_tags(self, ctx):
        out = []
        for p in self.params:
            for tg in p.get("tags") or []:
                if cond.check(tg.get("when", ""), ctx):
                    out.append({"param": p["id"], "label": tg.get("label") or p.get("name", p["id"]),
                                "pos": tg.get("pos", ""), "neg": tg.get("neg", "")})
        return out

    def build_prompt(self, char, st, dt, act=None, reaction=None):
        scene = self.scene_at(char, st, dt)
        ctx = self.context(char, st, dt, scene)
        phase = self.phase_at(dt)
        pr = self.settings.get("prompt") or {}
        parts = [{"src": "共通", "pos": pr.get("prefix_pos", ""), "neg": pr.get("prefix_neg", "")},
                 {"src": "キャラクター", "pos": char.get("pos", ""), "neg": char.get("neg", "")},
                 {"src": "服装" + (": " + scene["dress"] if scene["dress"] else "")
                  + ("＋" + scene["outer"] if scene.get("outer") else ""),
                  "pos": scene["outfit"], "neg": scene["outfit_neg"],
                  "items": list(scene.get("dress_items") or []) + (["アウター: " + scene["outer"]] if scene.get("outer") else [])}]
        looks = (self.player_profile().get("looks") or "").strip()
        if act and act.get("with_player") and looks:
            parts.append({"src": "あなた", "pos": looks, "neg": ""})
        if not (act and act.get("replace_scene")):
            sp = {"src": "場面: " + scene["label"], "pos": scene["pos"], "neg": scene["neg"]}
            if scene.get("pkey"):        # 定義 1 つから来る場面: 🧩 でその定義に書き戻せる (いまの定義の文で描く)
                pr = self.prompts.get(scene["pkey"])
                sp.update(pos=pr["pos"], neg=pr["neg"], key=scene["pkey"])
            ov = st.get("override") or {}
            ova = None
            if scene.get("source") == "override" and ov.get("from_action"):
                try:
                    ova = self.action(ov["from_action"]).get("override")
                except KeyError:            # 行動の表に無い内部の上書き (自分で入るお風呂 _clean_bath・街で合流 _join など)
                    ova = None
            if ova and (ova.get("pos") or "") == (scene["pos"] or "") and (ova.get("neg") or "") == (scene["neg"] or ""):
                sp["ov"] = ov["from_action"]        # 行動の一時シーンの定義のまま: 🧩 でその定義に書き戻せる (promptedit の act_ov)
            parts.append(sp)
            parts += self.ambience.prompt_parts(char, st, dt)   # 部屋の雰囲気 (音楽・香り・テレビ. 種類ごとに層. S61 / A88 段 c)
        parts.append({"src": "時間帯: " + phase.get("label", ""), "pos": phase.get("pos", ""), "neg": phase.get("neg", "")})
        for tg in self.active_tags(ctx):
            parts.append({"src": "状態: " + tg["label"], "pos": tg["pos"], "neg": tg["neg"]})
        act_parts = set()                # 行動の層 (表情の優先で, 状態の層より上. _expr_cut)
        if act:
            # 断った (反応の override. taken = 受け取りはした, を除く): 受け取る・飲む・食べる・お金を持つ … の行動の絵は描かない. 反応の絵だけ
            refused = bool(reaction and reaction.get("override") and not reaction.get("taken"))
            ap, an = act.get("pos", ""), act.get("neg", "")
            part = {"src": "行動: " + act.get("name", "") + ("（断られたので描かない）" if refused else "")}
            if act.get("pkey"):          # 組み込みの行動: 文は組み込みの絵のプロンプト (core/prompts.py) からキーで引く
                pr = self.prompts.get(act["pkey"])
                ap, an, part["key"] = pr["pos"], pr["neg"], act["pkey"]
            if act.get("pose"):          # ポーズの一覧の 1 つそのもの (🧩 でそこへ書き戻す)
                part["pose"] = act["pose"]
            part.update(pos="" if refused else ap, neg=an)
            parts.append(part)
            act_parts.add(id(part))
            for x in act.get("more") or []:      # 行動に添える層 (写メのポーズなど). key があれば組み込みの絵のプロンプトから
                x = dict(x)
                if x.get("key"):
                    x.update(self.prompts.get(x["key"]))
                if refused:
                    x["pos"] = ""
                parts.append(x)
                act_parts.add(id(x))
        if reaction and (reaction.get("pos") or reaction.get("neg") or reaction.get("pkey")):
            rp = {"src": "反応", "pos": reaction.get("pos", ""), "neg": reaction.get("neg", "")}
            if reaction.get("pkey"):     # 定義 1 つから来る反応 (味の受け止めなど): 🧩 でその定義に書き戻せる
                pr = self.prompts.get(reaction["pkey"])
                rp.update(pos=pr["pos"], neg=pr["neg"], key=reaction["pkey"])
            parts.append(rp)
        feet = self._feet_parts(scene, join_tags(p["pos"] for p in parts))
        parts += feet
        parts = [p for p in parts if p["pos"] or p["neg"]]
        cut = self._expr_cut(parts, act_parts)
        pos = join_tags(self._drop_tags(p["pos"], cut.get(id(p))) for p in parts)
        if feet:                                  # 家の中で全身:服の文に混ざった靴の語は描かない (スリッパは残す)
            pos = ", ".join(t for t in split_tags(pos) if not (wardrobe_mod.SHOE_RE.search(t) and not self.SLIPPER_RE.search(t)))
        pos = self._blush_by_shyness(pos, st, parts)
        rm = {t.lower() for t in scene.get("remove_tags") or []}
        if rm:   # ミニゲームの段階で外したもの (例: hair ribbon) を外見プロンプトからも除く
            pos = ", ".join(t for t in split_tags(pos) if t.lower() not in rm)
            parts.append({"src": "除外", "pos": "", "neg": "（除外）" + ", ".join(sorted(rm))})
        neg = join_tags(self._drop_tags(p["neg"], cut.get(id(p))) for p in parts if p["src"] not in ("除外", "照れ"))
        gone = sorted({t for p in parts if id(p) in cut for t in split_tags(p["pos"]) + split_tags(p["neg"])
                       if self._tag_core(t) in cut[id(p)]})
        if gone:
            parts.append({"src": "除外", "pos": "", "neg": "（表情は反応・行動を優先）" + ", ".join(gone)})
        return pos, neg, parts

    @staticmethod
    def _tag_core(t):
        """タグの芯 (括弧と重みを外し小文字): "(smile:1.2)" → "smile"."""
        return t.strip().strip("()").split(":")[0].strip().lower()

    def _drop_tags(self, s, words):
        if not words or not s:
            return s
        return ", ".join(t for t in split_tags(s) if self._tag_core(t) not in words)

    def _expr_cut(self, parts, act_parts):
        """表情の優先 (反応 > 行動 > 状態. F46): 上の層に表情の語があれば, 下の層の表情の語を合成で外す.
        状態の層 (好感度・機嫌など積み上がった値) が, 拗ねた・落ち込んだ反応の顔に笑顔を混ぜないように.
        語の一覧は組み込みの絵のプロンプト face.words. 層の文そのものは変えない (🧩 で定義へ書き戻すため).
        照れの頬の赤さは顔色で表情ではないので, 一覧に入れない. 返り値 {id(層): 外す語の芯の集合}"""
        words = {self._tag_core(t) for t in split_tags(self.prompts.get("face.words")["pos"])}

        def rank(p):
            if p["src"] == "反応":
                return 3
            if id(p) in act_parts:
                return 2
            return 1 if p["src"].startswith("状態: ") else 0

        top = max((rank(p) for p in parts if rank(p) >= 2
                   and any(self._tag_core(t) in words for t in split_tags(p["pos"]))), default=0)
        out = {}
        for p in parts:
            if 1 <= rank(p) < top:
                hit = {self._tag_core(t) for t in split_tags(p["pos"]) + split_tags(p["neg"])} & words
                if hit:
                    out[id(p)] = hit
        return out

    # 家の中で全身が写る絵の足元 (靴の指定が無いと, Illustrious は靴を履かせがち). ソックス・タイツの部品が無ければ裸足
    FEET_RE = re.compile(r"\b(full body|feet|foot focus|soles)\b", re.I)
    LEGWEAR_RE = re.compile(r"\b(socks?|kneehighs|thighhighs|thigh-highs|thigh highs|pantyhose|stockings?|tights|leggings|legwear|barefoot)\b", re.I)
    SLIPPER_RE = re.compile(r"\bslippers?\b", re.I)

    def _feet_parts(self, scene, pos):
        """家の中 (外出でない・本人の予定で出かけていない・屋外の場面でない) で全身が写るなら, 足元の層: 靴は描かず (neg), 脚に何も無ければ裸足.
        文は組み込みの絵のプロンプト feet.bare / feet.no_shoes で、層ごとにキーを持つ (A88 段 c).
        外にいるときは今までどおり (靴の部品・一式の靴を描く). 当たらなければ空."""
        tags = split_tags(pos)
        if scene.get("shoes_in"):                 # 家の中でも靴を履いてもらっている (S68): 靴をそのまま描く
            return []
        # 本人の予定で出かけている場面 (away: 大学・職場など. 12/07 教室の写メに裸足が付いた) も家の中ではない
        if scene.get("outing") or scene.get("away") or not any(self.FEET_RE.search(t) for t in tags)                 or any(t.lower() in ("outdoors", "street") for t in tags):
            return []
        slip = any(self.SLIPPER_RE.search(t) for t in tags)
        bare = not slip and not any(self.LEGWEAR_RE.search(t) for t in tags)
        if slip:
            return [{"src": "足元（家の中）", "pos": "", "neg": ""}]   # スリッパはそのまま (層の形は今までどおり)
        out = []
        if bare:
            pr = self.prompts.get("feet.bare")
            out.append({"src": "足元（家の中）", "key": "feet.bare", "pos": pr["pos"], "neg": pr["neg"]})
        if not slip:
            pr = self.prompts.get("feet.no_shoes")
            out.append({"src": "足元（家の中）", "key": "feet.no_shoes", "pos": pr["pos"], "neg": pr["neg"]})
        return out

    BLUSH_TAGS = ("blush", "light blush", "full-face blush")   # 絵の中の頬の赤さの語 (探すための語彙。出す文は blush.* の定義)
    BLUSH_MIN, BLUSH_MID, BLUSH_FULL = 30.0, 55.0, 80.0

    def _blush_by_shyness(self, pos, st, parts=None):
        """頬の赤さは, いまの照れの値に合わせる (コマンド・反応の絵に書いてある blush もそのまま使わない).
        照れが BLUSH_MIN 未満なら赤くしない, BLUSH_MID 未満ならほんのり (light blush), BLUSH_FULL 未満なら顔じゅう真っ赤にはしない."""
        sh = float(st["params"].get("shyness", 0))
        tags = split_tags(pos)
        if sh >= self.BLUSH_FULL or not any(t.lower() in self.BLUSH_TAGS for t in tags):
            return pos
        want = None if sh < self.BLUSH_MIN else self.prompts.get("blush.light")["pos"] if sh < self.BLUSH_MID else self.prompts.get("blush.strong")["pos"]
        out, seen = [], False
        for t in tags:
            if t.lower() in self.BLUSH_TAGS:
                if seen or not want:
                    continue
                t, seen = want, True
            out.append(t)
        if parts is not None:
            parts.append({"src": "照れ", "pos": "", "neg": "（照れ %d: %s）" % (sh, want or "赤くしない")})
        return ", ".join(out)

    # ------------------------------------------------------------------ text
    def pronouns(self, char):
        """(一人称, 言いよどみの一人称, 呼び方). キャラクターで固定していればそれ, 無ければ性格プリセットに従う."""
        p = self.personas.get(char.get("persona_id") or "") or {}
        player = self.player_name()
        fixed_fp = (char.get("first_person") or "").strip()
        fp = fixed_fp or p.get("first_person") or "私"
        fp_st = fixed_fp or p.get("first_person_stutter") or fp
        call = (char.get("player_call") or "").strip() or p.get("player_call") or "{player}"
        if char.get("id") in self.states:
            call = self.forfeit.call_override(char) or call        # 罰ゲームで, 一日だけ呼び方を変えている
        return fp, fp_st, call.replace("{player}", player)

    # ------------------------------------------------------------------ あなた (プレイヤー)
    def player_profile(self):
        """あなたの情報 (全ワールド共通). キャラクターはこれを見て反応する."""
        p = dict(self.settings.get("player") or {})
        p["name"] = (p.get("name") or "").strip()
        return p

    def player_name(self):
        return self.player_profile()["name"] or "あなた"

    @staticmethod
    def _items(s):
        return [x.strip() for x in str(s or "").replace("、", ",").split(",") if x.strip()]

    def player_ctx(self):
        p = self.player_profile()
        age = p.get("age")
        return {"player_gender": p.get("gender") or "none", "player_age": float(age) if str(age or "").strip() else 0,
                "player_has_job": bool((p.get("job") or "").strip()),
                "player_likes": len(self._items(p.get("likes"))), "player_dislikes": len(self._items(p.get("dislikes")))}

    def player_text(self):
        """LLM に渡す, あなたの紹介."""
        p = self.player_profile()
        g = {"male": "男性", "female": "女性", "other": "その他"}.get(p.get("gender") or "", "")
        bits = [x for x in (g, ("%s歳" % p["age"]) if str(p.get("age") or "").strip() else "",
                            ("職業: " + p["job"]) if p.get("job") else "",
                            ("人柄: " + p["personality"]) if p.get("personality") else "",
                            ("好きなもの: " + p["likes"]) if p.get("likes") else "",
                            ("苦手なもの: " + p["dislikes"]) if p.get("dislikes") else "",
                            p.get("note") or "") if x]
        return "、".join(bits)

    def format_text(self, text, char, scene, dt):
        player = self.player_name()
        prof = self.player_profile()
        likes, dislikes = self._items(prof.get("likes")), self._items(prof.get("dislikes"))
        text = text.replace("{player_job}", prof.get("job") or "お仕事") \
            .replace("{player_like}", random.choice(likes) if likes else "好きなもの") \
            .replace("{player_dislike}", random.choice(dislikes) if dislikes else "苦手なもの")
        fp, fp_st, call = self.pronouns(char)
        loc = scene["location"]
        if loc == places_mod.home_label(self, char) and not text.lstrip().startswith("（"):
            loc = "家"                                  # 相手自身のセリフでは, 自分の家は「家」 (ナレーションは「〇〇の家」)
        for k, v in (("{fp_st}", fp_st), ("{fp}", fp), ("{call}", call), ("{player}", player), ("{name}", char.get("name", "")),
                     ("{location}", loc), ("{activity_label}", scene["label"]),
                     ("{time}", dt.strftime("%H:%M"))):
            text = text.replace(k, v)
        return text

    def _llm_text(self, char, st, dt, act, template, scene):
        cfg = self.settings.get("llm") or {}
        player = self.player_name()
        fp, _, call = self.pronouns(char)
        ctx = self.context(char, st, dt, scene)
        lines = []
        for p in self.params:
            lines.append("%s %d/%d" % (p.get("name", p["id"]), round(st["params"][p["id"]]), p.get("max", 100)))
        tags = "、".join(t["label"] for t in self.active_tags(ctx)) or "特になし"
        recent = "\n".join("- %s → %s" % (e.get("action_name", ""), e.get("text", ""))
                           for e in self.log(char["id"])[-4:])
        system = (cfg.get("system") or "").replace("{name}", char.get("name", "")).replace("{call}", call) \
            .replace("{player}", player).replace("{persona}", char.get("persona", "")).replace("{fp}", fp)
        system += "\n一人称は必ず「%s」、%sのことは必ず「%s」と呼ぶ。" % (fp, player, call)
        if self.player_text():
            system += "\n%sについて知っていること: %s。これを踏まえて話す（好きなものの話題に乗る、苦手なものは避ける など）。" % (
                player, self.player_text())
        bv = self.bonds.view(char["id"])
        system += "\n%sとの間柄: %s（いまは%s）。" % (player, bv["stage_label"], bv["label"])
        known = self.relations_text(char)
        if known:
            system += "\n知っている人: %s。それ以外の登場人物は知らない。" % known
        user = ("現在 %s（%s曜 %s）\n%sの状況: %s（%s）\nパラメータ: %s\n目立つ状態: %s\n直近のやりとり:\n%s\n\n"
                "%sの行動: %s\n参考セリフ（この方向性で）: %s\n\n%sとしてのセリフだけを返して。"
                % (dt.strftime("%H:%M"), DAY_JA[dt.weekday()], self.phase_at(dt).get("label", ""),
                   char.get("name", ""), scene["label"], scene["location"], "、".join(lines), tags,
                   recent or "（なし）", player, act.get("name", ""), template, char.get("name", "")))
        return llm.chat(cfg, system, user)

    # ------------------------------------------------------------------ actions
    def persona_text(self, char, key):
        """キャラクターの性格プリセットにそのキーのセリフがあれば 1 つ選んで返す."""
        if not key:
            return None
        p = self.personas.get(char.get("persona_id") or "")
        texts = (p or {}).get("lines", {}).get(key)
        if isinstance(texts, str):
            return texts
        return random.choice(texts) if texts else None

    def traits(self, char):
        """性格プリセットの傾向 (パラメータの動きやすさ・話しかけてくる多さなど) × キャラごとの小さな揺れ (A60. core/traitvar.py).
        揺れを掛けたものはキャラごとに覚えておく (性格・プリセットの中身が替われば作り直す)."""
        tr = (self.personas.get(char.get("persona_id") or "") or {}).get("traits") or {}
        cid = char.get("id") or ""
        if not (traitvar_mod.ON and cid and tr):
            return tr
        wd = self.__dict__.get("_traits_w")
        if wd is None or wd[0] is not self.personas:          # 揺れの幅は性格どうしの幅から (性格を読み直したら数え直す)
            wd = self._traits_w = (self.personas, traitvar_mod.widths(self.personas))
        cache = self.__dict__.setdefault("_traits_var", {})
        hit = cache.get(cid)
        own = char.get("person") or {}                 # キャラの定義で直した個人の値 (F35. 個人のくじより先)
        if hit is None or hit[0] is not tr or hit[1] is not wd or hit[3] != own:
            v = traitvar_mod.vary(cid, tr, wd[1])
            if own:
                v = dict(v)
                for k, x in own.items():
                    if k in traitvar_mod.PERSONAL and isinstance(x, (int, float)) and not isinstance(x, bool):
                        top, _, sub = k.partition(".")
                        if sub and top in traitvar_mod.NESTED:            # 入れ子の値 (rate.loneliness など)
                            v[top] = dict(v.get(top) or {}, **{sub: float(x)})
                        elif not sub:
                            v[k] = float(x)
            hit = cache[cid] = (tr, wd, v, dict(own))
        return hit[2]

    def trait_effects(self, char, eff):
        """性格による効き目の違い: うれしい方向は gain, つらい方向は hurt の倍率をかける."""
        tr = self.traits(char)
        gain, hurt = tr.get("gain") or {}, tr.get("hurt") or {}
        if not (gain or hurt):
            return dict(eff)
        out = {}
        for k, v in eff.items():
            pd = self.param_def(k) or {}
            good = (float(v) > 0) != bool(pd.get("invert"))
            out[k] = float(v) * float((gain if good else hurt).get(k, 1))
        return out

    def stress_k(self, char, st):
        """ストレスのたまりやすさ (1 がふつう. 大きいほど速くたまり, 遅く抜ける. A61).
        性格 (hurt.stress × rate.stress. 個体の揺れは traits に入っている) × いまの状態 (疲れ・寝不足・体調が悪いと下がる耐性)."""
        tr = self.traits(char)
        k = float((tr.get("hurt") or {}).get("stress", 1)) * float((tr.get("rate") or {}).get("stress", 1))
        p = st["params"]
        s = 1.0
        if p.get("energy", 60) < 30:
            s += 0.15
        if p.get("sleepiness", 0) >= 70:
            s += 0.1
        if p.get("health", 80) < 40:
            s += 0.2
        return round(k * s, 3)

    # 外出とストレス (A61): 外好き (outdoorsy) で, お出かけのストレスを下げる効き目が変わる. 低い人は人の多い所・長いお出かけで逆にたまる
    OUT_LOAD = 15.0           # 外好き 0 の人が, 人の多さ +1 (ふつう 0.5 を超えた分) の所に 2 時間いたときにたまる分

    def out_stress(self, char, eff, place, minutes, t):
        """お出かけの効き目 eff のストレスを, 外好き × 行き先の人の多さ × 長さで直したものを返す (行き先が無ければそのまま)."""
        pl = places_mod.PLACES.get(place or "")
        if not pl:
            return eff
        o = season_mod.sense(self, char)["outdoorsy"]
        eff = dict(eff)
        v = float(eff.get("stress", 0))
        if v < 0:                 # 下げる効き目: 外好きでない人ほど小さく, 外好きな人は少しよく効く
            v *= max(0.3, 1.0 + (1.25 if o < 1 else 0.5) * (o - 1.0))
        crowd = float(pl["crowd"].get(self.phase_at(datetime.fromtimestamp(t)).get("id", "noon"), 0.8))
        hours = max(0.5, min(2.0, float(minutes or 60) / 120.0))
        v += self.OUT_LOAD * max(0.0, 1.0 - o) * max(0.0, crowd - 0.5) * hours     # 人混み・長い外出がしんどい
        if v:
            eff["stress"] = round(v, 2)
        return eff

    def pick_reaction(self, act, ctx, invited=False):
        """invited: 相手から誘ったことに応じた (働きかけの accept.action). 言い出したのは相手なので, 断る反応 (override.
        taken = 受け取りはした, を除く) は選ばない (誘っておいて, 応じたら断る形にしない)."""
        cands = [r for r in act.get("reactions") or [] if cond.check(r.get("when", ""), ctx)
                 and not (invited and r.get("override") and not r.get("taken"))]
        if not cands:
            return {"text": ""}
        top = max(int(r.get("priority", 0)) for r in cands)
        cands = [r for r in cands if int(r.get("priority", 0)) == top]
        return random.choices(cands, [1 + cond.count(r.get("when", "")) for r in cands])[0]

    # 上がり方の現実性: 機嫌・照れ・ドキドキは, 高いほど上がりにくい (上がりきるほど鈍る. 値: 上限までの残りがこれ以下で鈍り始める)
    SATURATE = {"mood": 50.0, "shyness": 60.0, "heart": 60.0}
    # 照れ・ドキドキは, 短い間に何度も揺さぶられると慣れる (秒, 1 回あたりの鈍り). 褒める・見つめるを続けても, 赤くなり続けはしない
    HABITUATE = {"shyness": (1800, 0.35), "heart": (1800, 0.35)}

    # 付き合いの長さの慣れ (A118. core/familiar.py): 照れ・ドキドキ・機嫌の上がりと, 好感度の下がり一回ぶん
    FAMILIAR = ("shyness", "heart", "mood", "affection")

    def _familiar_k(self, st, now):
        """この相手のいまの掛け目 {shyness, heart, mood, drop()}. 照れ・ドキドキはなじみとデートの飽き, 機嫌はデートの飽き (一緒にいる間だけ).
        好感度の下がりは drop() を呼ぶたびにくじ (下がらないことも). 相手の状態でなければ (あなた・相手の家) 掛けない."""
        cid = next((c for c, s in self.states.items() if s is st), None)
        char = self.chars.get(cid) if cid else None
        if not char:
            return {"drop": lambda: 1.0}
        fm = self.familiar
        dk = fm.date_k(char, st, now) if self.bonds.together(cid, now) else 1.0
        bk = fm.blush_k(char, st, now) * dk
        return {"shyness": bk, "heart": bk, "mood": dk, "drop": lambda: fm.drop_k(char, st, now)}

    def familiar_say(self, cid, st, now):
        """デートの中身に飽きが溜まって「たまには違う所に行きたい」(A118). そばにいるときの一言として残す."""
        char = self.chars[cid]
        text = self.persona_text(char, "fam.want_new") or familiar_mod.LINES["fam.want_new"]
        try:
            return self.her_says(cid, self.format_text(text, char, self.scene_at(char, st, datetime.fromtimestamp(now)),
                                                       datetime.fromtimestamp(now)), "たまには違う所に", "🔁", now)
        except Exception as ex:          # 記録に残せなくても, 時間の進みは止めない
            self.trace.add("familiar", "「たまには違う所に」を残せなかった: %s" % ex, cid, now)
            return None

    def her_fill(self, st, gain, now, until=None, src="meal"):
        """相手が食べた分 (お腹・水分) を, 食べている間に少しずつ入るようにする (あなたの食事と同じ形. body.fill_add / digest).
        あなたと一緒に食べているなら, あなたの食事中の終わりに合わせる. そうでなければ, 一人 / 二人の食べる時間 (body.EAT_MIN)."""
        if until is None:
            cid = next((c for c, s in self.states.items() if s is st), None)
            near = bool(cid) and self.bonds.together(cid, now)
            m = self.body.eating(now) if near else None
            until = m["until"] if m and m["until"] > now + 60 else now + random.uniform(*body_mod.EAT_MIN[near]) * 60
        if not body_mod.fill_add(st.setdefault("fill", []), now, until, gain, src):
            self._eat_in(st, gain, 1.0)

    def _eat_in(self, st, gain, part):
        for pid, v in gain.items():
            p = self.param_def(pid)
            if p:
                st["params"][pid] = self._clamp(p, st["params"][pid] + float(v) * part)

    def apply_effects(self, st, effects, now=None, fill=True):
        """効き目を値に入れる. お腹 (と一緒の水分) が増える効き目は食べたこと: その場では入らず, 食べている間に少しずつ (her_fill).
        fill=False: お腹もその場で入れる (食べる時間をほかで持っている所)."""
        deltas = {}
        now = now or time.time()
        if fill and float(effects.get("satiety", 0) or 0) > 0:
            effects = dict(effects)
            g = {"satiety": float(effects.pop("satiety"))}
            if float(effects.get("hydration", 0) or 0) > 0:
                g["hydration"] = float(effects.pop("hydration"))
            self.her_fill(st, g, now)
        fam = None
        for pid, dv in effects.items():
            p = self.param_def(pid)
            if not p:
                continue
            dv = float(dv)
            if pid in self.FAMILIAR and (dv > 0) == (pid != "affection") and dv:
                if fam is None:
                    fam = self._familiar_k(st, now)
                dv *= fam.get(pid, 1.0) if dv > 0 else fam["drop"]()
            if dv > 0 and pid in self.SATURATE:
                dv *= min(1.0, max(0.0, float(p.get("max", 100)) - st["params"][pid]) / self.SATURATE[pid])
            if dv > 0 and pid in self.HABITUATE:
                win, k = self.HABITUATE[pid]
                hb = st.setdefault("habit", {})
                recent = [t for t in hb.get(pid) or [] if now - t < win]
                dv /= 1.0 + k * len(recent)
                hb[pid] = recent + [now]
            old = st["params"][pid]
            st["params"][pid] = self._clamp(p, old + float(dv))
            d = round(st["params"][pid] - old, 1)
            if d:
                deltas[pid] = d
        return deltas

    def available(self, char, st, dt):
        ctx = self.context(char, st, dt)
        now = dt.timestamp()
        out = {}
        moving = self.outing_moving(st, now)
        ocid, oov = self.outing_now(now)
        social_block = self.blocked("social")     # 一人でしていることの途中 (家事・内職など): 誰かとすることは, 終えてから (act と同じ)
        social_side = bool(social_block) and self.blocked("social", {"category": solo_mod.COOK_SIDE[0]}) is None     # 料理中: 会話・見るはできる
        move_on = ocid == char["id"]               # 一緒にお出かけ中: 移動のコマンドで次の場所へ (移動の途中なら, 行き先を変える)
        otrip = self.outing_trip(st, now) if move_on else None
        cur_pl = (otrip["to"] if otrip["dir"] == "go" else None) if otrip else (oov or {}).get("place")
        for a in self.actions:
            if a.get("category") == "system":
                continue
            if a.get("intim") and not self.intimacy.avail(char, st, a, ctx, now):     # NSFW (A90): 出せないときは一覧に出さない
                continue
            cd = float(a.get("cooldown", 0)) * 60
            last = max(st["cooldowns"].get(a["id"], [0]) or [0])
            ovp = a.get("override") or {}
            shut = bool(ovp.get("outing")) and not any(places_mod.open_state(p, dt)["open"]      # 行き先がどこも閉まっている
                                                       for p in (a.get("places") or [ovp.get("place") or places_mod.from_location(ovp.get("location"))]))
            out[a["id"]] = {"ok": cond.check(self._when(a, ctx), ctx) and not self.home_ng(a, ctx, char["id"]) and not shut
                            and (not ctx["apart"] or (self.bonds.allowed_apart(a, char["id"]) and not self.appoint.needs(a, char["id"])))
                            and not self.guest_ng(a, char["id"]) and not self.touch_ng(a, char) and not self.cut_ng(a, ctx),
                            "closed": shut,
                            "cooldown": max(0, int(last + cd - now)) if cd else 0}
            ovp = a.get("override") or {}
            if move_on and ovp.get("outing") and not shut:           # 一緒に次の場所へ (家でのことではない. いまいる場所へは行かない)
                spots = [p for p in (a.get("places") or [ovp.get("place")]) if p and p != cur_pl]
                ok = bool(spots) and cond.check(self._when(a, ctx), ctx)
                out[a["id"]].update(ok=ok, move_on=True)
                if not ok:
                    out[a["id"]]["why"] = ("いま向かっています" if otrip else "いまここにいます") if not spots else (self.cond_why(self._when(a, ctx), ctx, char.get("name", "相手")) or "")
                    if not out[a["id"]]["why"]:
                        out[a["id"]].pop("why")
            if out[a["id"]]["ok"] and moving and not self.moving_ok(a) and not out[a["id"]].get("move_on"):     # お出かけの移動中: 着いてから
                out[a["id"]].update(ok=False, why="移動中です（着いてから）")
            if out[a["id"]]["ok"] and social_block and not (ctx["apart"] and a.get("category") in ("連絡", "会う")) \
                    and not (social_side and a.get("category") in solo_mod.COOK_SIDE):
                out[a["id"]].update(ok=False, why=social_block)
            pa = "go_home" if a["id"] == "taxi_home" else a["id"]
            if pa in parting_mod.PART_ACTIONS:      # 引き止められている: もう一度押すなら, 確かめてから
                c = self.parting.confirm(char, st, pa, now)
                if c:
                    out[a["id"]]["confirm"] = c
            if a["id"] == "taxi_home" and out[a["id"]]["ok"]:       # タクシー代の見込みを, 押す前に (S41)
                try:
                    q = self.taxi_quote(char["id"], now)
                    out[a["id"]].setdefault("confirm", "タクシーを呼んで、ここで帰りますか？（%s円ほど・あなた持ち）" % format(q["fare"], ","))
                except ValueError as e:
                    out[a["id"]].update(ok=False, why=str(e))
            if self.cut_kind(a) and out[a["id"]]["ok"]:      # 「切り上げる」: 何を切り上げるか (いましていること・あと何分の予定か)
                left = max(1, round(((st.get("override") or {}).get("until", now) - now) / 60))
                out[a["id"]]["what"] = "%s・あと%s" % (self.cut_label(st, now), "%d分" % left if left < 90 else "%.1f時間" % (left / 60.0))
            if a["id"] == "rest_out" and out[a["id"]]["ok"] and self.resting(oov, now) and move_on:
                out[a["id"]].update(ok=False, why="いまひと休みしているところです")
            if not out[a["id"]]["ok"] and "why" not in out[a["id"]]:
                why = self.why_not(a, char, ctx, shut)
                if why:
                    out[a["id"]]["why"] = why
        return out

    @staticmethod
    def cut_kind(a):
        """「切り上げる」の形のコマンドか (一時的な過ごし方を終えるだけ. 家に帰る・送る・家に寄るなどは別)."""
        return bool(a.get("end_override")) and not a.get("bond") and "outing=true" not in (a.get("when") or "").replace(" ", "")

    def cut_ng(self, a, ctx):
        """「切り上げる」なのに, 切り上げられるもの (コマンドで始めた一緒にすること) の最中でない.
        来客・相手の家・頼みごとの一時シーンを消すと, 家にいるはずの相手が予定の場所に戻ってしまうため (条件が古い overriding のままの世界でも)."""
        return self.cut_kind(a) and not ctx.get("outing") and not ctx.get("cuttable")

    @staticmethod
    def moving_ok(a):
        """お出かけの行き帰りの移動中にできるか (話す・見る・連絡・手をつなぐ など)."""
        return a.get("category") in MOVING_OK or a.get("id") in MOVING_OK_IDS or bool(a.get("end_override"))

    def outing_moving(self, st, now):
        """相手とのお出かけで, いま行き帰りの移動中か."""
        ov = st.get("override") or {}
        return bool(ov.get("outing")) and ov.get("until", 0) > now and (ov.get("arr", 0) > now or now >= ov.get("leave", ov["until"]))

    PHASE_JA = {"morning": "朝", "noon": "昼", "evening": "夕方", "night": "夜", "midnight": "深夜", "dawn": "明け方"}

    def home_ng(self, a, ctx, cid):
        """家の中だけの行動 (home_only) を, 出かけている先で止めるか. ホテルの部屋 (NSFW 段 4) では, 二人で過ごすこと (intim) は家と同じ."""
        return bool(a.get("home_only") and ctx["outing"]) and not (a.get("intim") and self.intimacy.at_hotel(cid))

    def why_not(self, a, char, ctx, shut=False):
        """コマンドを押せない理由 (画面で押したときに出す). 見れば分かるもの (相手が寝ている・そばにいない・手が離せない) は None."""
        name = char.get("name", "相手")
        if shut:
            return "行き先がどこも閉まっています"
        if self.home_ng(a, ctx, char["id"]):
            return "出かけている先ではできません"
        if ctx["apart"]:
            if not self.bonds.allowed_apart(a, char["id"]):
                return None if self.bonds.stage(char["id"]) != "known" else "まだ連絡先を知りません"
            if self.appoint.needs(a, char["id"]):
                return "離れている%sとは、約束してから（トークの「約束する」）" % name
        g = self.guest_ng(a, char["id"])
        if g:
            return g if isinstance(g, str) else None
        return self.touch_ng(a, char) or self.cond_why(self._when(a, ctx), ctx, name)

    def cond_why(self, when, ctx, name="相手"):
        """条件式のうち満たしていない項を, 押せない理由の文に (見れば分かるもの・説明しにくいものは None)."""
        for key, op, val in cond.failing(when, ctx):
            if key == "phase":
                ph = "・".join(self.PHASE_JA.get(x, x) for x in val.split("|"))
                return ("%sはできません" if op == "!=" else "%sにできることです") % ph
            if key == "hour":
                fmt = {">=": "%s時より前はできません", ">": "%s時台まではできません", "<": "%s時を過ぎたらできません",
                       "<=": "%s時台を過ぎたらできません"}.get(op)
                return fmt % val if fmt else "いまの時間にはできません"
            if key in ("affection", "trust") and op in (">", ">="):
                return "まだそこまでの仲ではありません"
            if key == "health":
                return "%sの具合が悪いときにすることです" % name if op in ("<", "<=") else "%sの具合が悪すぎます" % name
            if key == "mood":
                return "いまの%sの様子には合いません" % name
            if key == "my_money":
                return "お金が足りません"
            if key == "my_stamina":
                return "あなたの体力が足りません"
            if key == "outside":
                return "外にいるときにすることです" if (op == "=") == (val == "true") else "家の中でのことです（外ではできません）"
        return None

    def guest_ng(self, a, cid):
        """相手の家・招いているときにできないコマンドの理由 (None = できる). 添い寝はお泊りしだい (core/stay.py)."""
        s = self.stay.allows(a, cid)
        if s:
            return None if s == "ok" else s
        return self.athome.allows(a, cid) or self.askhelp.allows(a, cid)

    def movie_genre(self, char, st, opts, ctx):
        """一緒に観る映画のジャンルを決め (opts.pick か, 相手からの誘いの genre. 無ければ相手の好みで), 受け止めを反応の条件
        movie_feel (like / ok / dislike) に. 好みどおりとは限らない (その日の気分で揺れる). opts.genre・extra.genre に入れる."""
        ids = [g[0] for g in topics_mod.MOVIE_GENRES]
        g = opts.get("pick") if opts.get("pick") in ids else opts.get("genre") if opts.get("genre") in ids else None
        tv = self.topics.tastes(char, st)
        if not g:
            g = random.choices(ids, [math.exp(1.2 * float(tv.get(i, 0))) for i in ids])[0]
        x = float(tv.get(g, 0)) + random.gauss(0, 0.35)
        ctx["movie_feel"] = "like" if x >= 0.35 else "dislike" if x <= -0.35 else "ok"
        opts["genre"] = g
        opts.setdefault("extra", {})["genre"] = next(lb for i, lb, _, _ in topics_mod.MOVIE_GENRES if i == g)

    LEARN_ACTS = ("hold_hands", "movie", "tv")      # ふれあい (行動の touch) のほかに覚えるもの

    def learn_request(self, char, st, a, opts, apart, now):
        """あなたから頼んだ・誘ったことを, 相手が「この人はこれが好き」と覚える (A44 段 1). 相手からの誘いに応じたときは覚えない."""
        if opts.get("approach") or opts.get("appointment") or opts.get("deliver"):
            return
        aid = a["id"]
        if not apart and (a.get("touch") or aid in self.LEARN_ACTS):
            prefs_mod.learn(st, "act:" + aid, 1.0, now)
        if not apart and aid == "movie" and opts.get("pick"):
            prefs_mod.learn(st, "genre:" + opts["genre"], 1.0, now)
        if not apart and aid == "tv" and (opts.get("tv") or {}).get("kind"):
            prefs_mod.learn(st, "tv:" + opts["tv"]["kind"], 1.0, now)     # 誘って一緒に観た番組の種類 (S61 段 2)
        ov = a.get("override") or {}
        if ov.get("outing"):                      # 一緒に行こうと誘った行き先 (会っていても, メッセージで誘っても)
            pl = opts.get("place") if opts.get("place") in (a.get("places") or []) else ov.get("place")
            if pl in places_mod.PLACES:
                prefs_mod.learn(st, "place:" + pl, 1.0, now)

    @staticmethod
    def touch_ng(a, char):
        """大人どうしだけのふれあい (キス. 行動の touch.adult) を, 18 歳未満のキャラにはしない (S57)."""
        if (a.get("touch") or {}).get("adult") and not posing_mod.adult(char):
            return "18 歳未満のキャラにはできません"
        return None

    def touch_feel(self, char, st, a, ctx, now, record=True):
        """ふれあい (行動の touch: 大胆さ bold・照れくささ silly) を受けてくれるか (反応の条件 touch_feel. S57).
        受け入れの式は大胆な服・ポーズと同じ (wardrobe.accept). しつこさはふれあいどうしで数える (touch_asks).
        寝ていれば sleep (気づかない. 断りもしない). 体感で寄りたがる / 嫌がる (S59) は, 点の足し引きで."""
        if ctx.get("asleep"):
            return "sleep"
        t = a.get("touch") or {}
        sn = season_mod.sense(self, char) if ctx.get("feel") in ("cold", "hot") else None
        bonus = (TOUCH_FEEL_SCORE * (sn["cold"] if ctx["feel"] == "cold" else -sn["heat"])) if sn else 0.0
        if t.get("pre") and not self.love.lover(char["id"]):
            bonus -= float(t["pre"])          # 付き合う前に引く点 (一緒にお風呂・一緒に寝る. A101): とても低いが 0 にはしない
        return self.wardrobe.accept(char, st, {"bold": t.get("bold", 1), "silly": t.get("silly", 0)}, now,
                                    outside=bool(ctx.get("outside")), others=len(self.bonds.company(now)) > 1,
                                    asks_key="touch_asks", bonus=bonus, record=record)

    def act(self, aid, cid=None, dress=None, opts=None):
        """行動を実行する. aid="_dress" のときは dress に着替え先の id ("" でおまかせ) を渡す.
        opts: 呼び出し側で済ませたお金の動きなど {"money": {p, a}, "extra": 置換文字, "ctx": 条件に足す値}."""
        opts = opts or {}
        if aid == "taxi_home":       # タクシーで帰る: 解散して家に帰る (別れぎわの判定・反応は同じ) を, タクシーで (S41)
            aid, opts = "go_home", dict(opts, taxi=True)
        if aid == "cook" and not opts.get("cooked"):        # ご飯を作る (S74): まず料理の時間. 出来上がったら solo.cook_tick がここへ
            return self._cook_for(cid, opts)
        if aid == "ask_cook":                               # ご飯を作ってもらう (S72. 相手からの申し出に応じたときも)
            return self.cookby.ask(cid, invited=bool(opts.get("approach")))
        with self.lock:
            char = self.char(cid)
            cid = char["id"]
            self.tick(cid)
            st, a = self.state(cid), self.action(aid)
            pm0 = self.presence.rec().get("mode")     # この行動で離れる (解散して家へ・仕事へ など) なら, 最後のやりとりを離席の画面に
            called = False
            uses = items_mod.USES.get(aid)          # 家での行動が使う持ち物 (料理=食材 など)
            meal = opts.get("meal") if aid == "cook" else None      # 献立を選んで作ったご飯 (S55): 食材は作り始めに使ってある
            if meal:
                uses = None
                a = dict(a, cost=0)
            gift_item = opts.get("gift_item")       # 持ち物からのプレゼント
            declined = False                        # 店で買って渡す前に断られた (下で決める)
            if uses or gift_item:
                a = dict(a, cost=0)                 # 品物はもう買ってある (その場では払わない)
            now = time.time()
            dt = datetime.fromtimestamp(now)
            if a.get("category") != "system":       # 画面から操作した = そばにいる
                pr = self.presence.rec()
                # 時間差で届いた返信は, あなたの操作ではない. スマホ用の入り口 (外から) の操作も, 家の画面の前にいることにはしない
                if not opts.get("deliver") and not self.from_phone():
                    pr["beat"] = pr["input"] = now
            scene = self.scene_at(char, st, dt)
            ctx = self.context(char, st, dt, scene)
            if a.get("category") != "system" and not opts.get("deliver") and not opts.get("approach") \
                    and not opts.get("appointment") and self.call_now(now):
                raise ValueError(self.call_block(now))    # 電話の途中 (S8): メッセージ・ほかの人への電話も, 切ってから
            appt = opts.get("appointment")          # 約束して会えた (条件は約束したときに済んでいる)
            when = "asleep=false, away=false" if gift_item else "" if appt else self._when(a, ctx)     # 持ち物を渡すなら, 所持金の条件はいらない
            if not appt and ctx["apart"] and not opts.get("deliver") and self.appoint.needs(a, cid):
                raise ValueError("%sとは、約束してから会いましょう（トークの「📅 約束する」から）" % char.get("name", ""))
            # 閉じていた間の約束をあとからまとめて進めるとき (auto_weak) は, いまの時刻ではなく約束の時刻の話なので見ない
            replay = opts.get("auto_weak") and opts.get("appointment")
            ng = None if opts.get("deliver") or appt else (self.guest_ng(a, cid) or self.forfeit.allows(a, cid, now))
            if ng:                                  # 相手の家にいる (お客の立場 / 手伝いの最中)
                raise ValueError(ng)
            if dress is not None:
                if not self.bonds.together(cid):
                    raise ValueError("そばにいるときだけです")
                if self.outside_with(cid, now):
                    # 着替えられるのは家の中 (あなたの家・相手の家) だけ. 外にいる間は, 着替える場所も服もない
                    raise ValueError("外では着替えられません（家か、%sの家にいるときに）" % char.get("name", "相手"))
                if self.guest_here(cid):        # 遊びに来ているだけ: 着替えは持ってきていない (A59 段 2)
                    raise ValueError("%sは着替えを持ってきていません（帽子・アクセサリーの着脱だけ）" % char.get("name", "相手"))
            if not replay and not cond.check(when, ctx):
                raise ValueError("今は「%s」できません（%s）" % (a.get("name", aid), when))
            if not replay and self.cut_ng(a, ctx):
                raise ValueError("いまは切り上げるもの（一緒にしているゲーム・映画など）がありません")
            ovp = (a.get("override") or {})
            if ovp.get("outing") and not replay:      # お出かけの行き先が閉まっていたら行けない (約束でも, 着いた時刻で)
                pl = opts.get("place") if opts.get("place") in (a.get("places") or []) else ovp.get("place")
                pl = pl if pl in places_mod.PLACES else places_mod.from_location(ovp.get("location"))
                o = places_mod.open_state(pl, dt)
                if not o["open"]:
                    raise ValueError("%sは閉まっています（%s）" % (places_mod.PLACES[pl]["label"], o["note"]))
            if self.home_ng(a, ctx, cid) and not opts.get("move_on"):      # move_on: 一緒に次の場所へ (outing_move)
                raise ValueError("お出かけ中は「%s」できません" % a.get("name", aid))
            if not appt and not opts.get("deliver") and ((a.get("override") or {}).get("outing") or a.get("bond") == "visit_start") \
                    and self.stay_home():
                raise ValueError(self.stay_home())
            ovm = st.get("override") or {}
            if ovm.get("outing") and ovm.get("until", 0) > now and (ovm.get("arr", 0) > now or now >= ovm.get("leave", ovm["until"])) \
                    and not self.moving_ok(a) and not opts.get("move_on"):
                raise ValueError("移動中は、話す・手をつなぐくらいしかできません（着いてから）")
            apart = ctx["apart"]
            if apart and a.get("category") == "連絡" and not opts.get("deliver") and opts.get("msg_kind") != "apology":
                self._phoned(st, now, char, opts.get("msg_kind"), phone=bool(a.get("phone")))      # スマホで連絡した (謝るメッセージは数えない)
                self.bonds.seen_msg(char["id"], now)        # 一緒にいる人に, その連絡を見られる (嫉妬. S78)
            if apart and a.get("reply_later", aid == "message") and not opts.get("deliver"):
                # 離れている相手へのメッセージは, 送るだけ. 返信は相手の状況しだいで, しばらくしてから (来ないことも)
                return self._send_later(char, st, a, now, dt, scene, ctx, opts.get("msg_kind"), opts.get("msg_extra"))
            if apart and a.get("phone") and not opts.get("deliver"):
                # 電話: 寝ている・手が離せない・気分しだいで出ない. あとで折り返しが来ることも
                missed = self._call_missed(char, st, a, now, dt, scene, ctx)
                if missed:
                    return missed
                called = True
                st["peek_until"] = now + 600        # 電話のあいだ, 相手がいまどこで何をしているかは少しわかる
                if st.pop("call_later_until", 0) > now:  # 「あとで」と言われたのに, すぐかけた
                    ctx["call_later"] = True
                if st.pop("call_ok_until", 0) > now:     # 「今いい？」と聞いてからかけた: いきなりより少しだけ感じがいい
                    ctx["call_ok"] = True                # 待っていた電話: 「どうしたの」とは聞かない
                    fx = dict(opts.get("effects") or {})
                    fx["mood"] = float(fx.get("mood", 0)) + 1.5
                    opts = dict(opts, effects=fx)
            if apart and not appt and a.get("category") != "system" and not self.bonds.allowed_apart(a, cid):
                if self.bonds.stage(cid) == "known":
                    raise ValueError("%sの連絡先を知りません（偶然会えたら交換できます）" % char.get("name", ""))
                raise ValueError("いまは%sと一緒にいません（連絡するか、会いに行きましょう）" % char.get("name", ""))
            if a.get("category") != "system" and not opts.get("deliver") and not opts.get("approach") \
                    and not (apart and a.get("category") in ("連絡", "会う")) and not opts.get("appointment"):
                why = self.blocked("social", a)
                if why:
                    raise ValueError(why)
            ctx.update(opts.get("ctx") or {})
            if not apart and not appt and not replay and ovp.get("outing") and len(a.get("places") or []) > 1 \
                    and opts.get("place") in (a.get("places") or []) and not opts.get("quarrel_ok") and not opts.get("deliver"):
                dis = self.quarrel.disagree(char, st, a, opts["place"], now, dt)      # 「そこじゃなくて〇〇がいい」
                if dis:
                    self.save_state(cid)
                    return {"entry": dis, "job": None, "llm_error": None, "disagree": True}
            outfit = None
            coord = None
            off = []
            shoes_ask = None
            if isinstance(dress, dict):              # 部品の組み合わせ (S30): {"coord": {区分: 鍵}, "off": [外した装飾]}
                coord = self.wardrobe.norm_coord(char, dress.get("coord") or {})
                if dress.get("shoes_in"):            # 「家でも靴を履いてもらう」(S68): 靴の欄の靴か, 一式の自分の靴
                    shoes_ask = shoesin_mod.target(self.wardrobe, char, coord, coord.get("set"))
                off = self.wardrobe.norm_off(char, coord.get("set"), dress.get("off"))      # コスプレの装飾を外す (S62)
                if list(coord) == ["set"]:           # ドレス類・コスプレだけ: 一式を着るのと同じ (条件・反応の outfit もその服)
                    dress, coord = coord["set"], None
                else:
                    outfit = self.wardrobe.coord_view(char, coord, off=off)
                    base = self.wardrobe.item(char, coord["set"]) if coord.get("set") else None
                    if base and not cond.check(base.get("when", ""), ctx):
                        raise ValueError("今は「%s」に着替えられません（%s）" % (base.get("name", ""), base.get("when", "")))
                    dress = "coord"
            if dress is not None and not coord:
                if dress and (self.wardrobe.get(dress) or {}).get("kind") == wardrobe_mod.OUTER:
                    raise ValueError("アウターは着せ替えでは選べません（出かけるときに羽織るものです）")
                if dress:
                    outfit = self.wardrobe_item(char, dress)
                    if not outfit:
                        raise KeyError("服が見つかりません: %s" % dress)
                    if outfit["slot"] != "set":
                        raise ValueError("部品は「部品で合わせる」から選んでください")
                    if not cond.check(outfit.get("when", ""), ctx):
                        raise ValueError("今は「%s」に着替えられません（%s）" % (outfit.get("name", dress), outfit.get("when", "")))
            if dress is not None:
                # 反応の条件では「着替え先」を outfit として参照できる (組み合わせは coord. ドレス類・コスプレを重ねた組み合わせはその服. S62)
                ctx["outfit"] = (coord.get("set") or "coord") if coord else dress
                # 大胆な服: 着てくれるか (照れながら・渋々・ノリノリ・断る・しつこくて怒る). 反応の条件 dress_feel / dress_bold
                ctx["dress_feel"] = self.wardrobe.accept(char, st, outfit, now, others=len(self.bonds.company(now)) > 1) \
                    if outfit else "ok"
                ctx["dress_bold"] = int((outfit or {}).get("bold") or 0)
                ctx["dress_temp"] = self.wardrobe.temp_feel(char, outfit, dt) if outfit else ""      # 寒すぎる服 (S38)
                ctx["shoes_feel"] = ctx["shoes_place"] = ""
                if shoes_ask and ctx["dress_feel"] in ("ok", "eager", "shy") and ctx["dress_temp"] != "cold":
                    # 家の中でも靴を: 応じるかは本人しだい (不潔耐性・マナー・遊び好き・場所・靴の種類. core/shoesin.py)
                    ctx["shoes_feel"], ctx["shoes_place"] = shoesin_mod.feel(self, char, st, shoes_ask[1], now, own_set=shoes_ask[2])
            pose = None
            if aid in ("_pose", "_show"):             # ポーズを取って / ○○を見せて (大人だけ. 受け入れは着せ替えと同じ考え方)
                # 姿勢・手・見せるものの組み合わせ (S44. opts.poses. 1 つだけなら opts.pose でもよい)
                pose = self.posing.combo(opts.get("poses") or opts.get("pose") or [], aid[1:])
                ok, why = self.posing.can(char, st, now)
                if not ok:
                    raise ValueError(why)
                outside = self.posing.outside(cid)
                if outside and not pose["outside_ok"]:
                    raise ValueError("「%s」は外では頼めません" % pose["name"])
                # 大胆な服で大胆なポーズは, さらに受けにくい (部品の組み合わせは部品から同じ式で)
                bold = self.posing.with_clothes(pose["bold"], self.posing.clothes_bold(char, st, outside))
                ctx["pose"] = pose["id"]
                ctx["pose_feel"] = self.wardrobe.accept(char, st, dict(pose, bold=bold), now, outside=outside,
                                                        others=len(self.bonds.company(now)) > 1, asks_key="pose_asks")
                ctx["pose_bold"] = int(round(bold))
                opts.setdefault("extra", {})["item"] = pose["name"]
                for o in pose["parts"]:                   # 頼んだもの = あなたの好み (組み合わせは部位ごとに少しずつ)
                    self.posing.learn(st, "%s:%s" % (o["type"], o["id"]), 1.0 if len(pose["parts"]) == 1 else 0.5)
            if coord:
                for sl, k in coord.items():
                    self.posing.learn(st, "outfit:" + k, 1.0 if sl == "set" else 0.5)     # 組み合わせは部品ごとに少しずつ (ドレス類・コスプレは 1 着ぶん)
            elif dress:
                self.posing.learn(st, "outfit:" + dress, 1.0)
            if a.get("touch") and not apart:          # 新しいふれあい (S57): 受けてくれるか
                ng = self.touch_ng(a, char)
                if ng:
                    raise ValueError(ng)
                # 相手から「一緒に入りません？」「一緒に寝てもいい？」と誘ってきて応じた (A101): 受けるかの判定はしない
                ctx["touch_feel"] = "invited" if opts.get("approach") and not ctx.get("asleep") else self.touch_feel(char, st, a, ctx, now)
            if a.get("intim"):                        # NSFW (A90 段 1): 誘う・それでも頼む
                if apart:
                    raise ValueError("そばにいるときだけです")
                self.intimacy.pre(char, st, a, ctx, opts, now)
            if a.get("end_override") and (st.get("intim") or {}).get("cur") and (st.get("override") or {}).get("activity") == "intim":
                ctx["intim_cut"] = True              # 二人で過ごしている途中でやめる (A90)
            if not apart and aid == "movie":          # 一緒に観る映画のジャンル (A44 段 1): 選ばなければ相手の好みで
                self.movie_genre(char, st, opts, ctx)
            if not apart and aid == "tv":             # 一緒に観るテレビ: いまの番組と受け止め (S61 段 2)
                self.tv.together(char, st, opts, ctx, now)
            self.learn_request(char, st, a, opts, apart, now)     # 頼んだこと = あなたの好み (A44 段 1. core/prefs.py)
            wear = None
            if aid == "_wear":                        # 外で, 着てきた物・手に入れた物を脱いで / 着て (A59 段 2)
                wear = self._wear_req(char, st, opts.get("pick"), dt)
                ctx["wear"] = wear["feel"]
                opts.setdefault("extra", {})["item"] = wear["name"]
            tryon = None
            if aid == "_tryon":                       # 買ってあげたアウターを, その場で着てみてもらう (聞けるのは一度だけ)
                tv = self.tryon_view(char, st, now)
                if not tv:
                    raise ValueError("いまは頼めません（一緒の買い物で買ってあげたアウターを、その場で着てもらうときだけ）")
                tryon = self.wardrobe_item(char, tv["id"])
                ctx["tryon"] = self.wardrobe.tryon_feel(char, st, tryon, dt)
                opts.setdefault("extra", {})["item"] = tryon["name"]
                st.pop("tryon", None)
            cd = float(a.get("cooldown", 0)) * 60
            hist = [x for x in st["cooldowns"].get(aid, []) if now - x < cd] if cd else []
            ctx["repeat"] = len(hist)
            # ---- お金: 誰が払うか・払えるかを先に決める (反応の条件 payer で使える)
            extra = self.life.mood_text(st, now)          # {ev_text} {bad_text} {away_text} {req_text} {amount}
            extra.update(opts.get("extra") or {})
            plan, req = None, st.get("request")
            if a.get("meal_out") and not apart:     # 一緒に外食: 費用は行き先のメニュー (二人分)
                a = dict(a, cost=self.body.pair_cost(opts.get("place") if opts.get("place") in (a.get("places") or []) else
                                                     (a.get("override") or {}).get("place")))
            if a.get("cost"):
                plan = self.life.plan_payment(char, st, int(a["cost"]), "me" if a.get("payer") == "me" else None)
                ctx["payer"] = plan["payer"]
                extra["cost"] = format(int(a["cost"]), ",")
            ans = a.get("request_answer")
            if ans:
                if not req:
                    raise ValueError("今はお願いされていません")
                ctx["req_kind"] = req["kind"]
                if ans == "yes" and req["kind"] in ("money", "gift") and self.life.player_state()["money"] < req["amount"]:
                    raise ValueError("お金が足りません（%s円必要）" % format(req["amount"], ","))
            tr = a.get("transfer")
            if tr and tr.get("from") == "p" and self.life.player_state()["money"] < int(tr.get("amount", 0)):
                raise ValueError("お金が足りません（%s円必要）" % format(int(tr["amount"]), ","))
            self._apol = None
            ma0, pick = a.get("mood_action"), opts.get("pick")
            if ma0 == "apologize":       # その場で謝る: 許し方はメッセージと同じ判定 (反応の条件 apology). 理由を選んでいれば, それで
                if pick is not None:
                    pick = memquiz_mod.resolve(self, cid, "apology", pick)
                self._apol = self.manners.apology(char, st, now, face=True, pick=pick)
                ctx["apology"] = self._apol["out"]
                ctx["apology_miss"] = bool(self._apol.get("miss"))
                if self._apol["out"] == "quick":         # 許した: 何への謝罪かで返事を分ける (反応の条件 apology_grp. A119)
                    ctx["apology_grp"] = self.manners.apology_grp(self._apol) or ""
            elif ma0 == "thank":         # その場でお礼 (A5): 何のお礼かを選ぶ. 判定はメッセージと同じ (反応の条件 thanks)
                if not pick:
                    raise ValueError("何のお礼かを選んでください")
                ctx["thanks"], _ = self.manners.thanks_pick(st, now, memquiz_mod.resolve(self, cid, "thanks", pick), char)
                ctx["thanks_grp"] = self.manners.thanks_grp() or ""      # 何へのお礼か (反応の条件 thanks_grp. A119)
            elif ma0 == "consult_me":    # その場で相談する (A5): 中身を選ぶ. 判定はメッセージと同じ (反応の条件 consult)
                if pick not in msgpick_mod.CONSULT_WORD:
                    raise ValueError("何を相談するかを選んでください")
                self.manners.favor(st, "consult", now)
                ctx["consult"], _, ex = self.chat.consult_reply(char, st, pick, now, {})
                extra.update(ex)
            elif ma0 == "tell_free":     # 会って空いている時間を伝える (F44): 覚え方はメッセージと同じ (core/regard.py の tell_free. A60)
                told = self.regard.parse_free(pick)
                ctx["free_asked"] = bool(self.regard.tell_free(char, st, told, now, now))      # 聞かれていた: 反応の条件 free_asked
            elif ma0 == "tell_plan":     # 会って「X と〇〇してくるね」: 受け止めはメッセージと同じ (core/rivalview.py. A75)
                other, what = self.rivalview.parse(cid, pick)
                k, ex = self.rivalview.tell(char, st, other, what, now)
                extra["rv"] = self.rivalview.line(char, "rv." + k, ex)
            elif ma0 == "confess_met":   # 会って「X と〇〇してた」とあとから打ち明ける: 受け止めはメッセージと同じ (A116)
                other, what = self.rivalview.parse(cid, pick)
                k, ex = self.rivalview.confess(char, st, other, what, now)
                extra["cf"] = self.rivalview.line(char, "rv." + k, ex)
            elif ma0 in ("bind_stay", "bind_fun"):     # 会って「行かないでほしい」/「楽しんできて」: 判定はメッセージと同じ (core/bind.py. A77)
                x = self.bind.open(char, st, now)
                if not x:
                    raise ValueError("いまは返す予定がありません")
                k, ex = self.bind.answer(char, st, ma0[5:], now, x)
                extra["bd"] = self.bind.line(char, "bind." + k, ex)
            elif ma0 in ("vm_ask", "vm_joke", "vm_press"):     # 相手の家の来客のこと: 聞く / 冗談めかす / 問い詰める (A85. core/visitmark.py)
                if not self.visitmark.q_open(char, st, now):
                    raise ValueError("いまは聞くことがありません")
                k, ex = self.visitmark.answer(char, st, ma0[3:], now)
                extra["vm"] = self.visitmark.line(char, "vm." + k, "", ex.get("who", ""))
            elif ma0 == "ask_peer":      # 会って「〇〇のこと、どう思う？」: 好意の帯のとおりに / ぼかす / 知らない (core/peers.py. A76)
                extra["peer"] = self.peers.ask(char, st, pick, now)
            elif ma0 == "ask_single":    # 会って「付き合ってる人いるの？」: 判定はメッセージと同じ (反応の条件 single. core/manners.py)
                ctx["single"] = self.manners.ask_single_face(char, st, now)
            elif ma0 == "confront":      # 浮気を問い詰める: 謝って別れる / 開き直る / あなたと終わりにする (反応の条件 confront. core/circle.py 段 4)
                if not self.circle.found(char, st):
                    raise ValueError("いまは問い詰めることがありません")
                ctx["confront"] = self.circle.confront(char, st, now)
            # 別れぎわ (解散・帰る・送っていく): 相手はもっといたいか, それを口に出すか (core/parting.py)
            taxi = taxi_note = None
            if aid == "go_home" and opts.get("taxi"):
                taxi = self.taxi_quote(cid, now)         # 呼べないとき (近すぎる・移動中) は, ここで断る
                if self.life.player_state().get("money", 0) < taxi["fare"]:
                    raise ValueError("タクシー代（%s円ほど）が足りません" % format(taxi["fare"], ","))
            if aid == "rest_out":
                self._rest_check(cid, st, now)
                ctx["rested"] = any(now - float(x) < self.REST_AGAIN for x in (st.get("override") or {}).get("rests") or [])
            part = self.parting.decide(char, st, aid, now) if aid in parting_mod.PART_ACTIONS and not apart else None
            if part:
                ctx["part"] = part
            if aid == "go_home" and not apart:
                ctx["taxi"] = bool(taxi)
                ctx["noticed"] = self.noticed_tired(char, st)
            if a.get("category") != "system" and not opts.get("deliver") and not opts.get("approach") \
                    and not opts.get("appointment") and not opts.get("auto_weak") and not self.from_phone():
                self.facetalk.interrupt(now, "other")       # 会って話している途中に, ほかのことを始めた: 話は終わる (core/facetalk.py)
            if self.intimscene.active() and not opts.get("deliver") and not opts.get("appointment"):
                self.intimscene.interrupt(now, "other")     # 二人で過ごしている途中に, ほかのコマンド: 途中で終わる (A90 段 2)
            hima = None
            if aid in ("talk", "food_talk") and not apart:      # 「話したい」・食べながら「料理の話をする」: 相手が乗ってくるか (メッセージ・電話と同じ判定. core/hima.py)
                hima, hv = hima_mod.judge(self, char, st, now)
                ctx["hima"] = hima
                ctx["hima_close"] = hima_mod.close(self, char, st)
                self.trace.add("talk", "話したい (会って): " + hima_mod.LABEL[hima], cid, now, **hv)
            # 約束して会えた (appt) も, 断る反応は選ばない: 約束の中身は約束したときに決まっていて, 来てから断ると
            # あなたの外出だけが終わって家に戻ってしまう (疲れていれば, 前もってのキャンセル・当日の反応の文で)
            # 体感 (S59): 寒い日はふれあいを受けやすく, 暑い日は嫌がりやすい (反応を選ぶときだけ, 好感度をずらして見る)
            feel = ctx.get("feel") if a.get("skill") == "touch" and not apart else ""
            rctx = ctx
            if feel:
                sn = season_mod.sense(self, char)
                rctx = dict(ctx, affection=ctx.get("affection", 0) + TOUCH_FEEL_AFF * (sn["cold"] if feel == "cold" else -sn["heat"]))
            # asked: 一緒にいる店で「何か欲しい？」に言ってくれた品を買って渡す (欲しいと言ったので, 断らない. core/shopwant.py)
            r = self.taste.serve(char, st, meal, now) if meal else                 self.pick_reaction(a, rctx, invited=bool(opts.get("approach") or appt or opts.get("asked")))
            if part:
                self.parting.settle(char, st, aid, part, now)
            # 一緒にいる店で買って渡す (buy_for): 断るなら, 買う前に断る (払わない・品物も買わない). 払いは呼び出し側で戻す
            declined = bool(opts.get("bought") and r.get("override") and not r.get("taken"))
            invite = apart and (a.get("override") or {}).get("outing")
            promised = st.get("date_promise", 0) > now          # メッセージで「会おう」に応じてくれていた
            if invite and not appt and not promised and ctx.get("affection", 0) < float(self.bonds.cfg()["meet_min_affection"]) and not r.get("override"):
                r = {"text": "📱『ごめんなさい、その日はちょっと……』", "override": True, "key": "_invite_no"}
            mine = (a.get("category") == "あなたの予定" or aid in bonds_mod.APART_TEXT) and not a.get("request_answer")
            # 同居していない相手と外で会っている / 相手の家にいるときに出かける・離れる = 別れて行く
            parting = mine and not apart and self.bonds.mode(cid) in ("meet", "visit", "guest") and not self.stay.staying(cid) \
                and a.get("presence_set") in ("work", "out", "left", "sleep")                 and not (a.get("presence_set") == "sleep" and self.intimacy.hotel_night(cid))      # ホテルに泊まっている夜は, 寝ても別れない
            # 家に招いている相手を残して一人で出かける: 別れずに, 相手は家で待つ (留守番. core/home.py). 仕事・寝るは今までどおり別れる
            if parting and self.bonds.mode(cid) == "guest" and a.get("presence_set") == "out":
                parting = False
            if apart and mine and not parting:
                # その場にいない相手にかかわらない, あなた一人の行動 (仕事から帰った・出かけた など): あなたの記録にだけ残す
                # (以前は「選んでいるキャラ」のログに書いていた名残. キャラのログには, その人がその場にいて関わった出来事だけ)
                what = a.get("apart_text") or bonds_mod.APART_TEXT.get(aid) or a.get("name", aid)
                for k, v in extra.items():
                    what = what.replace("{%s}" % k, str(v))
                if a.get("presence_set"):
                    self.presence.declare(a["presence_set"], now)
                return self.my_entry(MY_ACTION_KIND.get(aid, "home"), a.get("name", aid), a.get("icon", "🧍"), what, now,
                                     money=opts.get("money"), skill={k: v for k, v in (opts.get("skill") or {}).items() if v} or None)
            narrate = parting
            if narrate:     # 外で会っていた相手と別れて行く: 別れるところまでは, その人との記録
                what = a.get("apart_text") or bonds_mod.APART_TEXT.get(aid) or a.get("name", aid)
                r = {"text": "（%s%s）" % ("{name}と別れて、" if parting else "", what)}
            # 一緒に移動して向かうところ: そこでの効き目 (相手の値・スキル・払いの受け止め・思い出話) は, 着いたときに (_outing_arrived)
            defer = False
            if ovp.get("outing") and not r.get("override") and not appt and not narrate and not geo_mod.INSTANT:
                dpl = opts.get("place") if opts.get("place") in (a.get("places") or []) else ovp.get("place")
                dpl = dpl if dpl in places_mod.PLACES else places_mod.from_location(ovp.get("location"))
                defer = self.geo.where(now) != dpl
            # 外で会っていて「家に寄ってもいい？」「うちに寄っていく？」: その家まで一緒に移動してから上がる (残件 F16.
            # 以前は移動なしで, その場で家にいることになっていた). 家での効き目・暮らしぶり・迎えの文は, 着いたときに (_outing_arrived)
            hdest = None
            if a.get("bond") in HOME_BONDS and not apart and not appt and not narrate and not r.get("override") \
                    and not geo_mod.INSTANT and self.bonds.mode(cid) == "meet":
                hdest = ("home:" + cid) if a["bond"] == "visit_start" else places_mod.HOME_ME
                if self.geo.where(now) == hdest:
                    hdest = None
                else:
                    defer = True
            if plan and plan.get("payer") == "her" and not r.get("override") and not defer:
                self.attach.give(char, st, "her", 2, "払ってくれた")      # 断られた・まだ着いていないときは, 払っていない
            scale = float(a.get("repeat_scale", 0.5)) ** len(hist)
            sk = a.get("skill")
            sk_mult = self.life.skill_mult(sk) if sk else 1.0
            if a.get("category") not in ("system", "あなたの予定"):
                sk_mult *= self.life.stamina_mult()        # 疲れていると, 構っても効きが悪い
            eff = {}
            if not r.get("override"):
                for k, v in (a.get("effects") or {}).items():
                    v = float(v) * scale
                    pd = self.param_def(k) or {}
                    if (v < 0) == bool(pd.get("invert")) or pd.get("neutral"):
                        v *= sk_mult          # あなたのスキルで, うれしい方向の効き目が変わる
                    eff[k] = eff.get(k, 0) + v
            feel_note = None
            if feel and not r.get("override"):
                for k in list(eff):
                    pd = self.param_def(k) or {}
                    if (eff[k] < 0) == bool(pd.get("invert")) and not pd.get("neutral"):
                        eff[k] *= TOUCH_FEEL_EFF[feel]
                if feel == "hot" and random.random() < min(0.6, 0.35 * season_mod.sense(self, char)["heat"]):
                    feel_note = "（暑いからか、{name}は少しして体を離した）"
            if a.get("skill") == "touch" and not apart and not r.get("override") and not feel_note:
                cm, cn = self.clean.touch(char, st)      # あなたが汗くさい: 気になる人は顔をそむける (S67)
                if cn:
                    eff = {k: (v * cm if (v < 0) == bool((self.param_def(k) or {}).get("invert")) else v) for k, v in eff.items()}
                    feel_note = cn
            for k, v in (r.get("effects") or {}).items():
                eff[k] = eff.get(k, 0) + float(v)
            if narrate:
                eff = {}
            for k, v in (opts.get("effects") or {}).items():
                eff[k] = eff.get(k, 0) + float(v)
            hima_said = None
            if hima and not r.get("override") and not narrate:      # 断られた (機嫌が悪い) ときは, 結果の効き目もない
                for k, v in hima_mod.EFFECT[hima].items():      # 話す力は判定に入っているので, ここでは掛けない
                    eff[k] = eff.get(k, 0) + float(v)
                hima_said = hima_mod.settle(self, char, st, hima, now)
            real_note = None
            item_note = None
            if a.get("touch") and not apart and not r.get("override"):
                self.intimacy.touched(char, st, a, ctx.get("touch_feel"), now)     # ふれあいで慣れる (A90. モードがオンのときだけ)
            if uses and (not r.get("override") or r.get("taken")) and not narrate:     # 焦がしても食材は使う
                if uses == "detergent":              # 一緒に掃除: 洗剤は掃除した分 (一人の家事の時間に直して) だけ減る. 途中で切れたら, そのぶん
                    got = self.items.use_time(uses, float(a.get("home_clean", 40)) / 100.0)
                else:                                # お茶は二人ぶん (2 杯), おやつは 1 回分
                    got = 1.0 if self.items.use_kind(uses, items_mod.USE_N.get(uses, 1)) else 0.0
                if got < 1:                          # 持ち物が無い: ありあわせで, 効き目が落ちる
                    f = (0.7 if uses == "detergent" else 0.5) + (0.3 if uses == "detergent" else 0.5) * got
                    eff = {k: (v * f if v > 0 else v) for k, v in eff.items()}
                    item_note = items_mod.MISSING.get(aid) if got <= 0 else None
            if gift_item and (not r.get("override") or r.get("taken")):
                self.items.add(gift_item, -items_mod.unit(gift_item))     # 受け取ってもらえた (はっきり断られたら手元に残る. 回分の品は 1 つ丸ごと)
                okey = gift_item.split(":", 1)[1] if gift_item.startswith("outfit:") else items_mod.WEARABLE.get(gift_item)
                if okey:                             # 服・身に着ける品: その人の持っている服になる (着るかは本人しだい)
                    had = next((k for k in self.wardrobe.owned_ids(char) if k.split(":", 1)[0] == okey), None) \
                        if ":" not in okey else None
                    if not had:
                        self.wardrobe.give_to(char, okey, "player", now)
                    if ":" not in okey:              # 色の無い部品: その人の色の鍵で (着てと頼むときの鍵. 持っていた物ならそれ)
                        okey = had or next((k for k in self.wardrobe.owned_ids(char) if k.split(":", 1)[0] == okey), okey)
                    if st.get("carry") is not None:  # 外・お客の間にもらった服は, 持って帰るまで手元に (A59 段 2)
                        got = st["carry"].setdefault("got", [])
                        if okey not in got:
                            got.append(okey)
            if not r.get("override") and not narrate and (a.get("override") or {}).get("outing"):
                spl = opts.get("place") if opts.get("place") in (a.get("places") or []) else (a.get("override") or {}).get("place")
                sf = season_mod.place_fun(spl, datetime.fromtimestamp(now)) if spl else 0.0
                if sf:                                 # 行き先の季節の向き不向き (海は夏・星は冬・公園は春秋. S39)
                    eff["mood"] = eff.get("mood", 0) + sf
                aov = a.get("override") or {}
                eff = self.out_stress(char, eff, spl if spl in places_mod.PLACES else places_mod.from_location(aov.get("location")),
                                      aov.get("minutes", 60), now)      # 外好き × 人の多さ × 長さ (A61)
            social = a.get("category") not in ("system", "あなたの予定") or a.get("request_answer") or aid in ("_pose", "_show", "_tryon", "_wear")
            if social and not narrate:
                # 現実的に: 好感度・信頼の上がり方は揺らぎ, 鈍り, 繰り返せばうんざりされる. 交流した日も記録する
                if opts.get("auto_weak"):          # 自動で過ごした (画面を閉じていた間の約束など): 良い影響が出にくい
                    eff = {k: (float(v) * 0.4 if float(v) * (-1 if (self.param_def(k) or {}).get("invert") else 1) > 0 else float(v))
                           for k, v in eff.items()}
                if not defer:
                    eff, real_note = self.bonds.realize(char, st, eff, aid, now, gift=a.get("gift"))
                self.bonds.touch(st, now)
                if a.get("gift") and not declined:
                    st.setdefault("gifts", []).append(now)
                    st["gifts"] = [x for x in st["gifts"] if now - x < 30 * 86400]
            meal_note = meal_pl = None
            her_eff = {}
            if a.get("meal_out") and not r.get("override") and not narrate:      # あなたも食べる (下で. 一緒に向かうところなら, 着いてから)
                meal_pl = opts.get("place") if opts.get("place") in (a.get("places") or []) else (a.get("override") or {}).get("place")
                # 相手のお腹・水分は, 食べ終えたときに (S75. core/dine.py. 以前は店に着いた時点で効いていた)
                her_eff = {k: eff.pop(k) for k in ("satiety", "hydration") if k in eff}
            deltas = {} if defer else self.apply_effects(st, self.trait_effects(char, eff))
            dress_note = travel_note = None
            if a.get("override") and not r.get("override"):
                ov = dict(a["override"])
                ov["until"] = now + float(ov.get("minutes", 30)) * 60
                if a.get("intim") == "hotel":     # ホテル (NSFW 段 4): 休憩は決まった時間, 泊まりは翌朝のチェックアウトまで (移動の分はこのあと足す)
                    ov["until"] = self.intimacy.hotel_until(a.get("hotel"), now)
                    ov["hotel_night"] = a.get("hotel") == "night"
                elif ov.get("outing"):    # お出かけ先の時間: 行き先の長さをもとに, 相手の事情で決める (A71. 見せない)
                    ov["until"], ov["aim"] = self.aim.decide(char, st, "meet", float(ov.get("minutes", 30)) * 60, now)
                ov["from_action"] = aid
                if ov.get("outing"):        # お出かけの行き先 (表の id). 選べるものは places から
                    pl = opts.get("place") if opts.get("place") in (a.get("places") or []) else ov.get("place")
                    pl = pl if pl in places_mod.PLACES else places_mod.from_location(ov.get("location"))
                    ov["place"] = pl
                    ov["location"] = places_mod.PLACES[pl]["label"]
                    # 行き (同居なら帰りも) の移動 (core/geo.py). 約束の場所で会ったときは, 二人ともそこにいるので移動しない
                    travel_note = None if appt else self._outing_travel(cid, ov, pl, now, opts.get("how"))
                    # 一緒に出かけた時刻 (次の場所へ移っても, 出かけたときのまま. 別れぎわの「もう？」に使う)
                    ov["start"] = (st.get("override") or {}).get("start", now) if opts.get("move_on") else now
                st["override"] = ov
                if ov.get("outing"):
                    # 相手の家・あなたの家から二人で出かけた: 家を出たので「外で会っている」に (移動は出る前の家から組んである).
                    # 出た先から「家に寄ってもいい？」/「うちに寄っていく？」で, どちらの家にも移れる
                    self.bonds.go_out(cid, now)
                worn = self.wardrobe.worn(char, st, outing=True)
                if ov.get("outing") and worn and worn["outing_ok"] and worn["bold"] > 0 and self.wardrobe.accept(
                        char, st, worn, now, outside=True, others=1, record=False) in ("refuse", "angry"):
                    st["dress"] = None            # 外では, 大胆な服は性格と場所しだいで嫌がる
                    dress_note = "（{name}は「%s」のまま出かけるのは嫌だと、着替えてから出かけた）" % worn["name"]
            home_go = False
            if hdest:                     # 一緒に家まで移動する (お出かけの移動と同じ形. 着いたら上がる)
                prev = st.get("override") or {}
                ov = {"outing": True, "activity": "outing", "label": "%sへ向かっている" % self.places.label(hdest),
                      "location": self.places.label(hdest), "place": hdest, "until": now, "from_action": aid,
                      "start": prev.get("start", now) if prev.get("outing") else now, "home_trip": a["bond"], "pos": "", "neg": ""}
                travel_note = self._outing_travel(cid, ov, hdest, now, opts.get("how"))
                if travel_note:
                    st["override"] = ov
                    home_go = True
            # 一緒に移動して向かうところ (次の場所へ / 同居相手と家から): 行き先での反応・絵・費用は, 着いたときに (tick → _outing_arrived)
            trip = self.outing_trip(st, now) if (a.get("override") or home_go) and not r.get("override") else None
            departing = bool(trip and trip["dir"] == "go")
            if defer and not departing:                 # 移動にならなかった (経路が無い など): その場で
                if social and not narrate:
                    eff, real_note = self.bonds.realize(char, st, eff, aid, now, gift=a.get("gift"))
                deltas = self.apply_effects(st, self.trait_effects(char, eff))
                if plan and plan.get("payer") == "her":
                    self.attach.give(char, st, "her", 2, "払ってくれた")
                defer = False
            if meal_pl and not departing:            # 店に入るまで待つ → 注文 → 出てくる → 食べる. 払いは食べたあと (S75)
                meal_note = self.dine.start(meal_pl, cid, now, plan=plan, her_eff=her_eff, aname=a.get("name", ""),
                                            ledger=a.get("ledger") or "eatout")
            if taxi and not r.get("override"):
                taxi_note = self._taxi_pay(cid, st, taxi, now)
            if aid == "rest_out" and not r.get("override"):
                self._rest_start(st, now)
            intim_note = None
            if a.get("intim"):                                # NSFW (A90): 始める / 窓を開く / 迫って折れなかった代償
                intim_note = self.intimacy.post(char, st, a, r, now)
            elif ctx.get("intim_cut") and not r.get("override"):
                intim_note = self.intimacy.cut(char, st, now)
                intim_note = "「%s」" % intim_note if intim_note else None
            if a.get("end_override") and not r.get("override") and not home_go:
                st["override"] = None     # 「家に帰る」「切り上げる」: 一時的な過ごし方を終えて予定に戻る
            if dress is not None and not r.get("override"):
                st.pop("intim_dress", None)           # 着替えてもらった: 大人の場面のあとの乱れは戻る (A90 段 2)
                st["dress"] = ({"coord": coord, "t": now} if coord else {"id": dress, "t": now}) if dress else None
                if st["dress"] and off:
                    st["dress"]["off"] = off
                if st["dress"] and shoes_ask and ctx.get("shoes_feel") in shoesin_mod.OK_FEELS:
                    st["dress"]["shoes_in"] = shoes_ask[0]      # 家の中でも靴を履いている (寝る・お風呂・外に出る・着替えで消える)
            if tryon and not r.get("override"):           # 羽織ってくれた (家に帰る・寝るまで. 外にいる間の服装に重なる)
                self._wear_apply(char, st, {"on": True, "slot": "outer", "key": tryon["key"]}, now)
                if tryon["key"] not in st["carry"].setdefault("got", []):
                    st["carry"]["got"].append(tryon["key"])
            if wear and not r.get("override") and wear["feel"] in ("on", "off"):
                self._wear_apply(char, st, wear, now)
            home_note = None
            at_home = self.bonds.mode(cid) in ("home", "guest")
            if at_home and a.get("home_dirty") and (not r.get("override") or r.get("taken")):
                self.home.add(**a["home_dirty"])          # 料理をすれば洗い物が出る (焦がしても)
            if self.bonds.mode(cid) == "guest" and (not r.get("override") or r.get("taken")):
                if a.get("home_dirty"):
                    self.visitmark.act(cid, "cook")       # 招いている間に料理・お風呂: 跡が濃くなる (A68)
                elif aid == "bath":
                    self.visitmark.act(cid, "bath")
            if r.get("override") and r.get("bond"):         # 断り・保留の反応に印がある (告白の保留・断り. core/love.py)
                self.bonds.apply(r, cid, now)
            if not r.get("override") and not home_go:       # 一緒に家へ向かうところ: 上がるのは着いてから (_outing_arrived)
                self.bonds.apply(a, cid, now)
                heff = {}
                if a.get("bond") == "guest_start":         # 家に招いた: 来た相手が家の様子に反応する (性格しだい)
                    home_note, heff = self.home.on_guest(char, st, now)
                    vm = self.visitmark.look(char, st, now)     # ほかの人が来た跡に気づく (A68)
                    if vm:
                        home_note = home_note + "\n" + vm if home_note else vm
                    st["override"] = self._guest_override(aid, now)
                elif a.get("bond") == "visit_start":       # 相手の家に来た: 暮らしぶりが見える
                    home_note = places_mod.home_glimpse(self, char, st)
                elif social and not narrate and self.bonds.mode(cid) == "home":
                    home_note, heff = self.home.live_check(char, st, now)     # 同居相手は日々の家の様子に反応する
                if at_home and a.get("home_clean"):
                    self.home.clean(float(a["home_clean"]) * random.uniform(0.7, 1.2))
                if heff:
                    for k, v in self.apply_effects(st, self.trait_effects(char, heff)).items():
                        deltas[k] = round(deltas.get(k, 0) + v, 2)
                if invite:
                    self.bonds.start(cid, "meet", now)      # 誘いに乗ってくれた: 外で会う
                    st.pop("date_promise", None)
            self.bonds.sync(cid, st, now)                   # 「家に帰る」で別れる など
            money = self._act_money(char, st, a, r, None if departing or meal_pl else plan, req, extra)
            for k, v in ({} if declined else opts.get("money") or {}).items():
                money[k] = money.get(k, 0) + v
            if not defer:
                self._act_reasons(char, st, a, r, deltas, now)
            if (not apart or called) and a.get("category") not in ("system", "あなたの予定") and not narrate:
                if not apart:
                    self.manners.favor(st, "met", now)          # 会ってくれた (お礼の心当たり)
                self.manners.saw_down(st, now)                  # 具合の悪さ・落ち込みに気づく (「大丈夫？」の心当たり)
            if plan and plan.get("payer") == "her" and not defer:
                self.manners.favor(st, "treat", now)
            skill_up = {sk: self.life.train(sk, 1.2 * scale)} if sk and not defer else {}
            if aid in CARE_ACTIONS and not r.get("override"):         # 様子を見る・気持ちを聞く: 気配り
                skill_up["care"] = self.life.train("care", 0.8 * scale)
            nursed = self.care.nursed(char, st, now) if aid == "nurse" else None     # 相手の家で看病した: 治りが早まる (一度)
            if not r.get("override") and not defer and ((plan and plan.get("payer") == "me") or gift_item or aid in ("gift", "expensive_gift")):
                nursed = self.askhelp.iou_paid(char, st, now) or nursed      # おごった・贈った: 手伝ってもらった貸しが返った
            if plan and plan.get("payer") in ("me", "her") and not r.get("override") and not defer:
                nursed = self.forfeit.treat_paid(char, st, plan["payer"], now) or nursed     # 罰ゲームのおごりを果たした
            if aid == "clean" and not r.get("override"):               # 一緒に掃除: 家事
                skill_up["house"] = self.life.train("house", 0.8 * scale)
            skill_up.update(opts.get("skill") or {})
            if a.get("presence_set"):
                self.presence.declare(a["presence_set"], now)
                if parting:
                    self.bonds.end()
            elif a.get("category") != "system" and not opts.get("deliver"):
                self.presence.touch(now)
                if self.presence.rec()["mode"] == "busy" and not (apart and a.get("category") == "連絡") \
                        and not self.task_active() \
                        and not (self.solo.cooking() and a.get("category") in solo_mod.COOK_SIDE):     # スマホなら・料理しながら話すなら続けられる
                    # 作業中・一人の時間の途中でも, 話しかけられて応じたら, そこでおしまい (一人の時間の結果は残す)
                    ll = self.presence.back(now)
                    if ll:
                        self.solo.finish(ll)
                self.presence.drop(st)
            if aid in ("bath_together", "sleep_together") and not r.get("override"):
                self.stay.together_done(char, st, aid, now)        # 受けてくれた: あなたも一緒に入る / 寝る (A101)
            elif aid == "bath" and not r.get("override"):
                st["bath_t"] = now                                 # 勧めて入った: このあとの予定の入浴はしない (clean.bathed)
            if cd:
                st["cooldowns"][aid] = hist + [now]
            st["last_interaction"] = now
            if a.get("category") != "system" or aid in ("_req_yes", "_req_no", "_dress", "_back", "work", "_return"):
                if not narrate and not opts.get("deliver"):
                    self.bonds.met(st, now, contact=apart)       # 関係性: 最後に会った / 連絡した
            scene2 = self.scene_at(char, st, dt)
            rs = a.get("reactions") or []
            pkey = "%s.%s" % (aid, line_keys(rs)[rs.index(r)]) if r in rs else None
            text = self.persona_text(char, pkey) or r.get("text", "")
            if "{away_text}" in text or "{ev_text}" in text or "{bad_text}" in text:
                # 話して聞かせた出来事は「理由を知っている」扱いにする
                said = " ".join(extra.get(k, "") for k in ("away_text", "ev_text", "bad_text") if "{%s}" % k in text)
                for x in self.life.reasons(st, now):
                    if x["kind"] == "event" and x["tell"] and x["tell"] in said:
                        x["told"] = True
                        self.manners.favor(st, "told", now)
            for k, v in extra.items():                     # 先に差し込む (中の {call} なども下で置換される)
                text = text.replace("{%s}" % k, str(v))
            text = self.format_text(text, char, scene, dt)
            if hima_said:                                  # 弾んで, 好き・苦手が口に出た
                text += "\n「%s」" % hima_said
            if nursed:
                text += "\n" + nursed
            if feel_note and not narrate:
                text += "\n" + feel_note.replace("{name}", char.get("name", ""))
            if intim_note:
                text += "\n" + intim_note
            # 出たときは「向かった」と移動の様子だけ. 行き先での反応・絵・費用は着いたときに
            if departing:
                st["override"]["arrive"] = {"aid": aid, "ri": rs.index(r) if r in rs else None, "text": text,
                                            "plan": {k: plan[k] for k in ("p", "a", "payer", "note") if k in plan} if plan else None,
                                            "meal": meal_pl, "her_eff": her_eff, "bond": a.get("bond") if home_go else None}
                if defer:
                    st["override"]["arrive"].update(eff=eff, social=bool(social and not narrate), sk=[sk, 1.2 * scale] if sk else None)
                went = "（%sと一緒に%sへ向かった）" % (char.get("name", ""), st["override"].get("location", ""))
                if home_go:     # 家に寄る話: 返事はその場で (向かう前). 着いたら「着いた」と, 家の様子
                    st["override"]["arrive"]["text"] = "（%sに着いた）" % st["override"].get("location", "")
                    text = text + "\n" + went
                else:
                    text = went
            # 会話の中で振った (S56): その会話の絵がまだ生成中なら, 積まない (前の絵のまま)
            gen_ok = a.get("generate", True) and not departing and not (self.facetalk.hold and self.facetalk.gen_busy())
            selfie = False
            if not self.bonds.together(cid):
                # 離れている相手の画像は出さない. ただしメッセージには, テンションしだいで自撮りが添えられる
                selfie = bool(a.get("selfie")) and not r.get("override") and random.random() < self.bonds.selfie_chance(ctx) * self.bonds.selfie_damp(cid, now)
                gen_ok = selfie
            pa = (dict(a, pos=a["selfie_pos"]) if a.get("selfie_pos") else dict(a, pkey="cmd_selfie")) if selfie else a
            if pose and not r.get("override"):        # 受けてくれたら, そのポーズ・部位で (部位ごとの層. ポーズの一覧へ書き戻せる)
                pa = dict(pa, pos="", neg="", pkey=None, more=self.posing.layers(pose))
            if departing:                             # 絵は移動の様子 (場面の区間: 歩いている・電車の中 など)
                pos, neg, parts = self.build_prompt(char, st, datetime.fromtimestamp(now), dict(a, pos="", neg=""), None)
            else:
                rr = r
                if meal_pl and not pose and not selfie:     # 店に入ったところ (まだ食べていない): 絵は段の語 (並ぶ・メニュー) で
                    pa, rr = dict(pa, pos=""), dict(r, pos="")
                pos, neg, parts = self.build_prompt(char, st, dt, pa, rr)
            self.save_state(cid)

        text_src, llm_error = "template", None
        cfg = self.settings.get("llm") or {}
        if cfg.get("enabled") and text and not text.startswith("（") and not a.get("no_llm"):
            try:
                t2 = self._llm_text(char, st, dt, a, text, scene2)
                if t2:
                    text, text_src = t2, "llm"
            except Exception as e:  # noqa: BLE001 - LLM 失敗時は定型文で続行
                llm_error = str(e)

        if selfie:
            text += "\n（📷 自撮りが添えられていた）"
        bt = opts.get("bought")              # 一緒にいる店で, その場で買って渡した (buy_for)
        if bt and declined:
            text = "（%sで%sを手に取って、買ってあげようかと聞いた）\n%s\n（買わずに、棚に戻した）" % (bt["label"], bt["name"], text)
        elif bt:
            text = "（%sで%sを買って、渡した）\n%s" % (bt["label"], bt["name"], text)
        elif gift_item and not narrate:      # 持ち物から渡した: 何を渡したか (セリフに品名が無いと分からない)
            gname = (opts.get("extra") or {}).get("item") or ""
            if gname and gname not in text:
                text = "（%sを%s）\n%s" % (gname, "差し出した" if r.get("override") and not r.get("taken") else "渡した", text)
        if real_note:
            text += "\n" + self.format_text(real_note, char, scene, dt)
        if item_note:
            text += "\n" + self.format_text(item_note, char, scene, dt)
        if aid in SCHED_TALK and not r.get("override") and not narrate:
            sched_note = self.knowsched.from_talk(char, st, now)      # 話のついでに, 予定を聞くことがある
            if sched_note:
                text += "\n" + sched_note
            rumor_note = self.rumors.from_talk(char, st, now)        # 会社や店の噂 (会話・気配りのスキルで頻度と確かさ)
            if rumor_note:
                text += "\n" + rumor_note
            told = self.circle.tell(char, st, now, "talk")           # 知り合いと会ったあと: 「昨日〇〇とご飯に行った」(core/circle.py)
            if told:
                text += "\n" + self.chat.line(char, told[0], told[1]).replace("📱", "").strip().strip("『』")
            pt = self.peers.tell(char, st, now, "talk")             # 知っているほかのキャラのこと (core/peers.py. A76)
            if pt:
                text += "\n" + pt[0]
        if not apart and not narrate:
            pn = self.peers.together(cid, now)                       # 三人でいるとき: 二人のやりとりの様子 (日に一度. A76)
            if pn:
                text += "\n" + pn
        if home_note:
            text += "\n" + self.format_text(home_note, char, scene, dt)
        if dress_note:
            text += "\n" + self.format_text(dress_note, char, scene, dt)
        if travel_note:
            text += "\n" + travel_note
        if taxi_note:
            text += "\n" + taxi_note
        if meal_note:
            text += "\n" + meal_note
        if plan and not departing and not r.get("override") and not meal_pl:
            text += self._pay_line(char, plan)
        with self.lock:
            entry = self._new_entry(cid, now, a, text, deltas, scene2, dt, pos, neg, parts)
            entry["text_src"] = text_src
            if selfie:
                entry["selfie"] = True
                self.showoff.selfie_sent(char, st, now, entry["id"])     # 返事に添えた自撮りにも感想を返せる (A113. 写メと同じ返事待ち)
            if money:
                entry["money"] = money
            if any(skill_up.values()):
                entry["skill"] = {k: v for k, v in skill_up.items() if v}
            job = None
            if self.settings.get("auto_generate") and gen_ok:
                job = self._present_image(cid, entry)
            self.save_log(cid)
            if pm0 == "none" and not apart and self.presence.rec().get("mode") != "none":
                # 会っていた相手と別れて離れた: 離席の画面 (移動中など) が会話を覆うので, 最後のやりとりをそこに出す
                self.presence.rec()["last_words"] = {"cid": cid, "name": char.get("name", ""), "text": text, "t": now}
                self.presence.save()
        if entry and (a.get("id") in ("movie", "tv") or (a.get("override") or {}).get("outing")) and not apart and not defer:
            try:
                self.topics.from_act(char, a, r, opts, now)     # 一緒に出かけた・観た: 思い出話になる
            except Exception:  # noqa: BLE001 - 話題が残せなくても行動は済んでいる
                pass
        if entry and not apart and plan and not (r or {}).get("override") and not defer:        # どっちが出したか (性格しだいで, 言わないまま冷めることも)
            if plan.get("note") == "tight_split":              # 苦しくて, おごる取り決めなのに割り勘を申し出た (core/purse.py)
                self.note_entry(char, st, now, "_money_tight", "お金のこと", "💴", self.moneytalk.line(char, "tight_split"), {})
            self.moneytalk.after_pay(char, st, plan.get("payer"), now)
        if entry and not apart and st.get("celeb") and not (r or {}).get("override") and not defer:      # 誕生日・記念日にしたこと
            self.anniv.mark(char, st, "met", now)
            if a.get("gift"):
                self.anniv.mark(char, st, "gift", now)
            if a.get("meal_out") or a.get("id") in ("date", "eat_out"):
                self.anniv.mark(char, st, "meal", now)
        if called:          # 電話で話した: トークにも並べる
            if entry and (r or {}).get("key") != "cold" and not (r or {}).get("override") and not ctx.get("too_often") \
                    and (r or {}).get("key") != "later":
                self.manners.favor(st, "call", now)         # 電話に付き合ってくれた (お礼の心当たり)
            self.chat.add(cid, "sys", "📞 電話で話した", kind="call", t=now)
            self.chat.add(cid, "her", text, kind="call", t=now + 0.001)
        out = {"entry": entry, "job": job, "llm_error": llm_error}
        if opts.get("bought") and declined:
            out["declined"] = True
        if hima in ("hit", "ok") and entry and not apart and not (r or {}).get("override") and not narrate \
                and self.bonds.together(cid):                 # 弾んだ / ふつう: そのまま話が続く (A23 段 4. core/facetalk.py)
            with self.lock:
                self.facetalk.begin(char, st, text.split("\n")[0], entry, now)
                self.save_state(cid)
                out["face"] = self.facetalk.view(now)
        if called:
            out["call_key"] = (r or {}).get("key")
            out["call_ok"] = bool(entry) and (r or {}).get("key") not in ("cold", "later") and not (r or {}).get("override") \
                and not ctx.get("too_often")
        return out

    # ------------------------------------------------------------------ 電話 (A4): 話すことを選んでかける
    CALL_TALK = ("smalltalk", "ask_how", "consult", "thanks", "apology", "topic", "flirt", "invite", "late")

    def phone_call(self, cid, talk=None, extra=None):
        """話すことを選んで電話をかける. 出てくれたら, その話への受け答えはメッセージと同じ判定 (理由・中身を選んだ謝罪・お礼・相談も).
        通話の長さはノリ (core/nori.py) と話の受け止めで決まり, 終わったら相手の様子と通話時間をトークに残す.
        楽しかったときは, あとで相手からひとこと届くことも."""
        talk = talk or "smalltalk"
        if talk not in self.CALL_TALK:
            raise ValueError("電話で話すことではありません")
        extra = dict(extra or {})
        if talk == "topic":
            x = self.topics.find(extra.get("topic"))
            extra["topic_text"] = x["text"]
        chk = msgpick_mod.check_extra(self, talk, extra, cid)          # 選んだ理由・中身を確かめる (メッセージと同じ)
        if talk == "late" and not self.appoint.late_target(cid):
            raise ValueError(self.appoint.late_why(cid) or "遅れそうな約束がありません")
        why = self.phonetalk.start_why(time.time())                    # 研鑽・読書の途中 / 運転中 は, かけられない
        if why and not self.call_now():
            raise ValueError(why)
        self.facetalk.interrupt(time.time(), "phone")                  # 会って話している途中なら, 話は終わる
        self.intimscene.interrupt(time.time(), "phone")                # 二人で過ごしている途中なら, 途中で終わる (A90 段 2)
        r = self.act("call", cid)
        if not r.get("call_ok"):
            return r
        if talk == "late":                      # 出てくれた: 伝わった (出なければ伝わっていない. メッセージで伝え直す)
            extra["appoint"] = self.appoint.tell_late(cid, extra["late"], how="call")["id"]
        with self.lock:
            char, st = self.char(cid), self.state(cid)
            now = time.time()
            d = self.chat.load(cid)
            n0 = len(d["items"])
            said_me = "%sをした" % extra["topic_text"] if talk == "topic" else chk["said"].strip("（）")
            self.chat.add(cid, "me", "（電話で: %s）" % said_me, kind=talk, t=now + 0.01)
            pend = {"kind": talk, "t": now, "kind_t": now, "meta": dict(extra, reason=chk.get("reason"), call=True) if chk.get("reason") else dict(extra, call=True), "reply": True,
                    "_no_close": True}     # 最初の受け答えで会話を切り上げない (切り上げると, ノリが消えて通話が新しいノリで始まっていた. 終わり方は phonetalk)
            self._chat_reply(char, st, pend, now + 0.02)
            d = self.chat.load(cid)
            said = [it for it in d["items"][n0:] if it.get("who") == "her"]
            for it in said:
                it["text"] = it["text"].replace("📱", "📞", 1)
            key = said[0].get("kind") if said else None
            good = bool(key) and not any(w in key for w in ("_what", "_confused", "_cold", "_hurt", "_bad", "_off", "_jealous", "bored", "again", "refuse", "irritated", "enough", "_flat"))
            # いまかけた電話の行だけ (少し前に出なかった・断られた電話の行まで書き換えない)
            sys_it = next((it for it in reversed(d["items"]) if it.get("kind") == "call" and it.get("who") == "sys"
                           and abs(it.get("t", 0) - now) < 5 and it["text"] == "📞 電話で話した"), None)
            if sys_it:
                sys_it["text"] = "📞 電話で話している…"
            self.chat.save(cid, d)
            # 話している間は, 切れ目ごとに返していく (core/phonetalk.py. 時計は実時間. 終わり方は相手のノリと切り上げしだい)
            self.phonetalk.begin(char, st, said[-1]["text"] if said else "", good, now, by="me", sys_t=(sys_it or {}).get("t"))
            st.pop("call_promise", None)                # 「あとでかけ直す」と伝えていた: かけたので済み (core/ring.py)
            self.trace.add("msg", "電話がつながった", cid, now, talk=talk, key=key, good=good)
            self.save_state(cid)
            r["call"] = dict(self.phonetalk.view(now), key=key, good=good, text=said[0]["text"] if said else "")
            return r

    CALL_CUT_MIN = 3            # これより短くしか話せないなら, 手短に (それでも 1〜2 分は話す)

    def _call_limit(self, char, st, now, mins):
        """電話の長さを, ぶつかるものの手前で切り上げる: (分, 切り上げた理由 or None).
        あなたの約束 (出かける支度の分だけ前)・組んだ予定の時刻・相手の次の用事や寝る時刻・あなたの体力."""
        end, cut = now + mins * 60, None
        for x in self.appoint.all():
            if x.get("status") in ("set", "waiting") and x["t"] > now:
                lim = x["t"] - planner_mod.APPOINT_LEAD
                if lim < end:
                    end, cut = lim, "約束がある"
        for x in self.planner.rec().get("items") or []:
            if x.get("copy") or x.get("resume"):   # 写した行動パターンの行は数えない (予定を組んでいない日と同じに)
                continue
            try:
                t = self.planner.item_t(x)
            except (KeyError, ValueError):
                continue
            if now < t < end:
                end, cut = t, "予定の時刻が近い"
        k = 5
        while now + k * 60 < end:              # 相手の次の用事 (仕事・寝る時刻など): その手前で, 相手から切り上げる
            sc = self.scene_at(char, st, datetime.fromtimestamp(now + k * 60))
            if sc.get("asleep") or sc.get("busy"):
                end = now + k * 60
                cut = "%sが寝る時間になる" % char.get("name", "相手") if sc.get("asleep") else "%sに次の用事がある" % char.get("name", "相手")
                break
            k += 5
        if self.life.player_state().get("stamina", 100) < 20 and end - now > 10 * 60:
            end, cut = now + max(10 * 60, (end - now) * 0.6), "あなたが疲れていた"
        m = int((end - now) // 60)
        if cut and m < self.CALL_CUT_MIN:
            return max(1, min(mins, 2)), cut          # ぶつかる直前でも, ひとことふたことは話す
        return max(1, min(mins, m)), cut

    def call_now(self, now=None):
        """いま電話で話している途中なら, その記録 (presence.rec()["call"]. core/phonetalk.py). 終わっていれば None.
        見るたびに通話を now まで進める (返事が無いまま期限を過ぎていれば, 相手から切れている)."""
        with self.lock:
            self.phonetalk.tick(now)
            return self.phonetalk.rec()

    def call_block(self, now=None):
        c = self.phonetalk.rec() or {}
        return "%sと電話で話している途中です（先に「電話を切る」で切ってから）" % c.get("name", "")

    def call_view(self, now=None):
        with self.lock:
            self.phonetalk.tick(now)
            return self.phonetalk.view(now)

    def call_reply(self, kind, now=None):
        """通話中, いまの切れ目に返す (core/phonetalk.py)."""
        with self.lock:
            return self.phonetalk.reply(kind, now)

    def ring_answer(self, yes, now=None, how=None):
        """かかってきた電話に出る / 出ない (core/ring.py). 通話中の割り込みは how (back / switch / no)."""
        with self.lock:
            return self.ring.answer(bool(yes), now, how=how)

    def ring_ask(self, cid, yes, now=None):
        """「電話していい？」に答える (core/ring.py)."""
        with self.lock:
            return self.ring.ask_answer(cid, bool(yes), now)

    def ring_view(self, now=None):
        with self.lock:
            return self.ring.view(now)

    def face_view(self, now=None):
        """会って話している途中なら, その様子 (core/facetalk.py). 見るたびに now まで進める."""
        with self.lock:
            self.facetalk.tick(now)
            return self.facetalk.view(now)

    def face_reply(self, kind, now=None):
        with self.lock:
            return self.facetalk.reply(kind, now)

    def face_after(self, result):
        """ミニゲーム・一人のことを始められた: 会って話している途中なら, 話は終わる. result はそのまま返す."""
        with self.lock:
            self.facetalk.interrupt(time.time(), "other")
            self.intimscene.interrupt(time.time(), "other")
        return result

    # ------------------------------------------------------------------ 大人の場面 (A90 段 2. core/intimscene.py)
    def intim_view(self, now=None):
        """二人で過ごしている場面の様子. 見るたびに now まで進める (待つ秒が過ぎたら相手の番)."""
        with self.lock:
            self.intimscene.tick(now)
            return self.intimscene.view(now)

    def intim_move(self, kind, arg=None, beat=None, word=None):
        with self.lock:
            return self.intimscene.move(kind, arg, beat, word=word)

    def face_pitch(self, aid, fn, now=None, cid=None):
        """「話しかける」(褒める・お礼・話題を振る など. S56. core/facetalk.py). 判定・反応・効き目は fn (engine.act /
        anniv.say / topics.tell) のまま. 会って話している途中なら, 話は終わらず (振る), 相手の答えは考える間のあと.
        話していなければ, 言ったことが最初のひとことになり, 相手が乗れば (「話したい」と同じ判定) そのまま会話になる."""
        with self.lock:
            pre = self.facetalk.pitch_begin(aid, now or time.time())
        if pre is None:
            return self._talk_open(aid, fn(), cid)
        self.facetalk.hold = True
        try:
            r = fn()
        finally:
            self.facetalk.hold = False
        with self.lock:
            out = self.facetalk.pitch_end(aid, r, pre, time.time())
        r = dict(r or {})
        if out:
            r["think"] = out.get("think")
            if out.get("ended"):
                r["face_ended"] = out["ended"]
            else:
                r["face"] = out.get("face")
        return r

    def _talk_open(self, aid, r, cid):
        """会話していないときに「話しかける」の中身を言った: 言ったことは届いている (r). 相手が乗れば (hima.judge の hit / ok),
        その反応を最初の切れ目にして会話になる. 乗らない・断られた・離れた・問い詰めた (重い話) なら一言で終わる."""
        if aid not in facetalk_mod.OPENERS or not isinstance(r, dict) or r.get("face") or r.get("face_ended"):
            return r
        e = r.get("entry") or {}
        with self.lock:
            char = self.char(cid)
            cid = char["id"]
            st = self.state(cid)
            now = time.time()
            if not e or e.get("override") or self.facetalk.rec() or not self.bonds.together(cid) or st.get("game"):
                return r
            res, hv = hima_mod.judge(self, char, st, now)
            self.trace.add("talk", "話しかけた (%s): %s" % (aid, hima_mod.LABEL[res]), cid, now, **hv)
            if res not in ("hit", "ok"):
                return r
            self.facetalk.begin(char, st, facetalk_mod.FaceTalk.said_from(e) or "……うん。", e, now, opener=True)
            self.save_state(cid)
            return dict(r, face=self.facetalk.view(now))

    def call_pitch(self, aid, pick=None, now=None):
        """電話で振る (S84. core/phonetalk.py): メッセージの種類の判定を声で / 聞く・お金の話. 話は続く (次の切れ目へ)."""
        with self.lock:
            now = now or time.time()
            pre = self.phonetalk.pitch_begin(aid, now)
            if pre is None:
                raise ValueError("電話で話している途中ではありません")
        r = self.phonetalk.voice(aid, pick, now)
        with self.lock:
            t = time.time()
            out = self.phonetalk.pitch_end(aid, r, pre, t)
            note = [x for x in (r["entry"].get("text") or "").splitlines()[1:] if x.startswith("（")]
            c = self.phonetalk.rec()
            if note and c and not out.get("ended"):      # お金が動いた (貸した・借りた・返してもらった): 会話の欄にも
                self.phonetalk._log(c, "me", note[0], t + float(out.get("think") or 0) + 0.05)
                self.presence.save()
                out = dict(out, call=self.phonetalk.view(t))
        return {"ended": out["ended"], "think": out.get("think")} if out.get("ended") else out

    def call_back(self, pick, now=None):
        """電話で話を戻す (S84)."""
        with self.lock:
            return self.phonetalk.back(pick, now)

    def call_think(self, n, now=None):
        """電話の欄で, 振る・中身を選び始めた (S84): 返事待ちなら相手は少し待ってくれる."""
        with self.lock:
            return self.phonetalk.think_more(n, now)

    def face_back(self, pick, now=None):
        """話を戻す (S56. core/facetalk.py)."""
        with self.lock:
            return self.facetalk.back(pick, now)

    def face_think(self, n, now=None):
        """会話の欄で, 振る・中身を選び始めた (S56): 返事待ちなら相手は少し待ってくれる (一つの切れ目に一度)."""
        with self.lock:
            return self.facetalk.think_more(n, now)

    def face_end(self, now=None):
        with self.lock:
            return self.facetalk.end(now)

    def call_end(self, now=None):
        """電話を切る (話している途中で. 相手が寝ているなら, そっと切る)."""
        with self.lock:
            return self.phonetalk.hangup(now)

    def outside_with(self, cid, now=None):
        """cid と一緒に, 外 (家でも相手の家でもない所) にいるか: 外で会っている / 一緒にお出かけしている (行き帰りの移動も含む).
        同居相手と出かけている間, 一緒にいる形 (bonds.mode) は home のままなので, お出かけの一時シーンも見る."""
        now = now or time.time()
        if not self.bonds.together(cid):
            return False
        ov = self.state(cid).get("override") or {}
        return self.bonds.mode(cid) == "meet" or bool(ov.get("outing") and ov.get("until", 0) > now)

    def here_shop(self, cid, now=None):
        """cid と一緒にいる行き先 (店・街なかの場所). 家・相手の家・移動中なら None."""
        now = now or time.time()
        st = self.state(cid)
        if not self.outside_with(cid, now):
            return None
        if self.presence.rec().get("travel") or self.outing_trip(st, now) or self.outing_moving(st, now):
            return None
        pl = self.geo.where(now)
        return pl if pl in places_mod.PLACES and not places_mod.is_home(pl) else None

    def shop_gift_view(self, char, st, now=None):
        """一緒にいる店で, その場で買ってあげられるもの (その店で売っている, 贈れる品). 無ければ None.
        値段は店の値札どおり. 相手がもう持っている服は並べない."""
        now = now or time.time()
        pl = self.here_shop(char["id"], now)
        if not pl or not places_mod.open_state(pl, datetime.fromtimestamp(now))["open"]:
            return None
        have = set(self.wardrobe.owned_ids(char))
        rate = places_mod.price_rate(pl)                # 店ごとの値段 (A10)
        items = [{"id": it["id"], "name": it["name"], "icon": it["icon"], "price": int(round(it["price"] * rate / 10.0)) * 10, "kind": it["kind"],
                  "bold": it.get("bold", 0), "variant_of": it.get("variant_of"), "color": it.get("color"),
                  "base_name": it.get("base_name"), "slot": it.get("slot"), "okind": it.get("okind"), "ogroup": it.get("ogroup", ""),
                  "outer": (self.wardrobe.get(it.get("outfit")) or {}).get("kind") == wardrobe_mod.OUTER}
                 for it in items_mod.CATALOG.values()
                 if it["giftable"] and items_mod.sold_at(it, pl) and not (it.get("outfit") and it["outfit"] in have)]
        if not items:
            return None
        items.sort(key=lambda x: (x["kind"] == "outfit", not x["outer"], x["price"]))
        w = self.shopwant.wanted(char, st, pl, now)       # 「何か欲しい？」に言ってくれた品 (core/shopwant.py)
        return {"place": pl, "label": places_mod.PLACES[pl]["label"], "items": items,
                "want": w if any(x["id"] == w for x in items) else None}

    def tryon_view(self, char, st, now=None):
        """買ってあげたアウターを「いま着てみて」と頼めるか (買ってから TRYON_MIN 分・まだ外で一緒にいる間・一度だけ)."""
        now = now or time.time()
        t = st.get("tryon")
        if not t or now - t.get("t", 0) > wardrobe_mod.TRYON_MIN * 60:
            return None
        if not self.outside_with(char["id"], now) or self.outing_moving(st, now):
            return None
        o = self.wardrobe_item(char, t.get("id"))
        return {"id": o["id"], "name": o["name"], "icon": o["icon"]} if o else None

    def buy_for(self, iid, cid=None):
        """一緒にいる店で, その場で買って渡す. 払うのはあなた (値札どおり). 受け取るかは持ち物からのプレゼントと同じ判定で,
        断るなら買う前に断る (払わない・品物も買わない. 2026-11-29. 以前は買ってから断られ, 品物が手元に残っていた).
        「何か欲しい？」に言ってくれた品なら断らない. アウターを受け取ってくれたら, その場で着てみてと聞ける."""
        with self.lock:
            char = self.char(cid)
            cid = char["id"]
            self.tick(cid)
            st = self.state(cid)
            now = time.time()
            v = self.shop_gift_view(char, st, now)
            if not v:
                raise ValueError("いまは、一緒に店にいません")
            it = next((x for x in v["items"] if x["id"] == iid), None)
            if not it:
                raise ValueError("ここでは売っていないか、%sがもう持っています" % char.get("name", "相手"))
            why = self.blocked("social")
            if why:
                raise ValueError(why)
            sc = self.scene_at(char, st, datetime.fromtimestamp(now))
            if sc["asleep"] or sc["away"]:
                raise ValueError("いまは渡せません")
            ps = self.life.player_state()
            if self.life.in_debt():
                raise ValueError("借金があるあいだは、贈り物は買えません")
            if ps["money"] < it["price"]:
                raise ValueError("お金が足りません（%s円必要）" % format(it["price"], ","))
            ps["money"] -= it["price"]
            self.items.add(iid, items_mod.unit(iid))
            asked = v.get("want") == iid
        try:
            r = self.give_item(iid, cid, bought={"price": it["price"], "label": v["label"]}, asked=asked)
        except Exception:
            with self.lock:                      # 渡せなかった: 買わなかったことにする
                self.items.add(iid, -items_mod.unit(iid))
                self.life.player_state()["money"] += it["price"]
                self.life.save_player()
            raise
        if r.get("declined"):
            with self.lock:                      # 買う前に断られた: 払わず, 品物も買わない
                self.items.add(iid, -items_mod.unit(iid))
                self.life.player_state()["money"] += it["price"]
                self.life.save_player()
                r["bought"] = {"id": iid, "name": it["name"], "price": it["price"], "declined": True, "kept": False}
            return r
        with self.lock:
            if asked:
                st.pop("want", None)             # 欲しいと言った品を買った
            self.life.ledger(now, -it["price"], "social", "%s（%sに）" % (it["name"], char.get("name", "")))
            self.life.save_player()
            oid = iid.split(":", 1)[1] if it["kind"] == "outfit" else None
            got = bool(oid) and oid in self.wardrobe.owned_ids(self.char(cid))
            if got and it["outer"]:
                st["tryon"] = {"id": oid, "t": now, "place": v["place"]}
                self.save_state(cid)
                r["tryon"] = self.tryon_view(char, st, now)
            r["bought"] = {"id": iid, "name": it["name"], "price": it["price"], "kept": self.items.count(iid) > 0}
        return r

    def give_item(self, iid, cid=None, bought=None, asked=False):
        """持ち物からプレゼントする. 好き・苦手と値段で反応が変わる (高価なものは「重い」と断られることも).
        bought: 一緒にいる店でその場で買ったもの {price, label} (buy_for).
        asked: 「何か欲しい？」に言ってくれた品 (断らず, 困った受け取り方もしない. core/shopwant.py)."""
        it = items_mod.CATALOG.get(iid)
        if not it or not it["giftable"]:
            raise ValueError("プレゼントにできない品物です")
        if self.items.count(iid) <= 0:
            raise ValueError("%sを持っていません" % it["name"])
        if self.items.count(iid) < items_mod.unit(iid):       # 回分の品は 1 つ丸ごと渡す (開けかけは渡さない)
            raise ValueError("%sは開けかけしかありません（贈るなら新しいものを）" % it["name"])
        char = self.char(cid)
        aid = "expensive_gift" if it["price"] >= 10000 else "gift"
        feel = self.items.feel(char, iid)
        if it.get("outfit"):           # 服: 持っていれば要らない. 大胆すぎると受け取れない (反応の条件 gift_outfit)
            if it["outfit"] in self.wardrobe.owned_ids(char):
                raise ValueError("%sは「%s」をもう持っています" % (char.get("name", ""), it["name"]))
            feel["gift_outfit"] = self.wardrobe.gift_feel(char, self.state(char["id"]), it["outfit"], time.time())
        now_dt = datetime.fromtimestamp(time.time())
        feel["gift_season"] = season_mod.gift_season(self, char, iid, now_dt)     # 暑い日の冷たいもの・寒い日の温かいもの・旬 (S39)
        opts = {"gift_item": iid, "ctx": feel, "extra": {"item": season_mod.fruit_name(now_dt) if iid == "fruit" else it["name"]}}
        if bought:
            opts.update(money={"p": -int(bought["price"])}, bought=dict(bought, name=it["name"]))
        if asked:                      # 自分で欲しいと言った品: 喜んで受け取る
            opts["asked"] = True
            feel["gift_feel"] = max(60.0, float(feel.get("gift_feel") or 0))
            if feel.get("gift_outfit") in ("meh", "fussy", "bold_no"):
                feel["gift_outfit"] = "yes"
        r = self.act(aid, char["id"], opts=opts)
        if not (r.get("entry") or {}).get("override"):
            with self.lock:
                self.attach.give(char, self.state(char["id"]), "me", 2 + (1 if aid == "expensive_gift" else 0), "贈り物")
                self.regard.sign(char, self.state(char["id"]), "gift")
        if feel["liked"] or feel["disliked"]:           # 渡してみて分かった, 好きなもの・苦手なもの (関係性)
            lk, dk = self.items.likes(char)
            tags = [t for t in it["tags"] if t in (lk if feel["liked"] else dk)]
            with self.lock:
                st = self.state(char["id"])
                for t in tags:
                    self.bonds.learn(st, "like" if feel["liked"] else "dislike", items_mod.TAG_LABEL.get(t, t), time.time())
                self.save_state(char["id"])
        return r

    def _when(self, a, ctx):
        """コマンドの条件. 離れている相手には apart_when があればそれ (例: メッセージは相手が寝ていても送れる)."""
        if ctx.get("apart") and "apart_when" in a:
            return a.get("apart_when") or ""
        return a.get("when", "")

    def _phoned(self, st, now, char=None, kind=None, phone=False):
        """スマホで連絡した記録: 相手ごとの頻度 (種類ごとの重み. bonds.contact_weight) と, 仕事中の連絡 (多いと仕事に響く)."""
        w = self.bonds.contact_weight(char, st, kind, now, phone) if char else 1.0
        st["contacts"] = [x for x in st.get("contacts") or [] if now - self.bonds.contact_t(x) < 86400] + [{"t": now, "w": round(w, 2)}]
        if char and w > 0 and kind != "apology":        # あなたから話を始めた (相手の返事への返しは w = 0)
            self.regard.sign(char, st, "start", now)
            self.regard.note_start(char, st, now)       # いつ連絡してくる人か (あなたの癖)
        p = self.presence.rec()
        if p.get("mode") == "work":
            p["work_contacts"] = p.get("work_contacts", 0) + 1

    def _call_missed(self, char, st, a, now, dt, scene, ctx):
        """離れている相手への電話に出るか. 出なければ記録を返す (折り返しはメッセージで届くことも). 出るなら None."""
        p = st["params"]
        callback = None
        if scene["asleep"]:
            callback = (random.uniform(30, 90) * 60) if random.random() < 0.5 else None   # 起きてから気づくことも
        elif scene["busy"]:
            callback = (random.uniform(20, 90) * 60) if random.random() < 0.7 else None
        else:
            pr = 0.9 * (0.6 if p.get("mood", 50) < 30 else 1) * (0.5 if ctx.get("too_often") else 1) \
                * (0.7 if p.get("affection", 50) < 35 else 1) * (1.15 if st.get("call_ok_until", 0) > now else 1)
            if random.random() < min(0.95, pr):
                self.trace.add("msg", "電話に出た", char["id"], now, pr=pr, mood=p.get("mood"), affection=p.get("affection"),
                               too_often=ctx.get("too_often"))
                return None
            callback = (random.uniform(10, 60) * 60) if random.random() < 0.3 else None
        cid = char["id"]
        self.trace.add("msg", "電話に出なかった", cid, now, asleep=scene["asleep"], busy=scene["busy"], callback_min=(callback or 0) / 60.0,
                       mood=p.get("mood"), affection=p.get("affection"), too_often=ctx.get("too_often"))
        self.bonds.met(st, now, contact=True)
        if callback and not st.get("msg_pending"):
            st["msg_pending"] = {"aid": "message", "t": now, "due": now + callback, "reply": True, "count": 1, "callback": True}
        cd = float(a.get("cooldown", 0)) * 60
        if cd:
            st["cooldowns"][a["id"]] = [x for x in st["cooldowns"].get(a["id"], []) if now - x < cd] + [now]
        pos, neg, parts = self.build_prompt(char, st, dt, a)
        e = self._new_entry(cid, now, a, "（📞 %sに電話をかけたが、出なかった）" % char.get("name", ""), {}, scene, dt, pos, neg, parts)
        self.chat.add(cid, "sys", "📞 電話をかけたが、出なかった", kind="call", t=now)
        e["missed"] = True
        self.save_state(cid)
        self.save_log(cid)
        return {"entry": e, "job": None, "llm_error": None, "missed": True}

    REPLY_QUEUE_MAX = 2       # 重ねて届いた前のメッセージに返すのは, これだけまで (最新の 1 通とあわせて 3 通)
    LIGHT_KINDS = ("stamp", "greet_morning", "greet_night", "otsukare", "re_ok", "re_sokka", "smalltalk", "nudge")

    def _reply_queue(self, char, st, pend, now):
        """重ねて届いた前のメッセージのうち, 返すもの (古い順). 同じ種類は 1 つ (最新の 1 通と同じ種類なら返さない).
        多ければ, 軽いもの (あいさつ・スタンプ・相づち) から落とし, 3 通まで. 連絡が多すぎる・夜中に起こされた ときは
        前の分には返さない (いちばん新しい 1 通への返し方で, まとめて伝わる)."""
        q = [x for x in pend.get("queue") or [] if x.get("kind")]
        if not q:
            return [], False
        ctx = self.context(char, st, datetime.fromtimestamp(now))
        if ctx.get("too_often") or (ctx.get("phase") in ("midnight", "dawn") and not self.chat.talking(char["id"], pend.get("t", now))):
            return [], False
        seen, out = {pend.get("kind")}, []
        for x in reversed(q):                   # 新しいほうを残す
            if x["kind"] in seen:
                continue
            seen.add(x["kind"])
            out.append(x)
        out.reverse()
        while len(out) > self.REPLY_QUEUE_MAX:
            light = [x for x in out if x["kind"] in self.LIGHT_KINDS]
            out.remove(light[0] if light else out[0])
        # 全部に一つずつ返すか, 最後の 1 通にだけ返すか (マメさ・機嫌・ノリ). 最後が軽いもの (スタンプ・あいさつ・相づち) で,
        # その前に中身のあるメッセージがあれば, そちらにだけ返して最後には触れないことも (質問のあとの 👍 など. 自然)
        pa = react_mod.answer_all_chance(self, char, st, now)
        all_ = random.random() < pa
        heavy = [x for x in out if x["kind"] not in self.LIGHT_KINDS]
        skip_last = bool(heavy) and pend.get("kind") in self.LIGHT_KINDS and random.random() < 0.5
        if not all_:
            out = heavy[-1:] if skip_last else []
        self.trace.add("reply", "重ねて届いた前のメッセージ: " + ("一つずつ返す" if all_ else "最後の 1 通にだけ返す")
                       + (" (最後の軽いものには触れない)" if skip_last else ""), char["id"], now, kinds=[x["kind"] for x in out],
                       dropped=[x["kind"] for x in q if x not in out], p_all=round(pa, 2))
        return out, skip_last

    def _send_later(self, char, st, a, now, dt, scene, ctx, kind=None, extra=None):
        """離れている相手にメッセージを送る. 返信の予定 (いつ・来るか) を決めて, 送った記録だけを残す.
        kind: メッセージの種類 (chat.KINDS. 無ければ, ただの「メッセージを送る」)."""
        cid = char["id"]
        p = st["params"]
        pend = st.get("msg_pending")
        self.bonds.met(st, now, contact=True)
        to = react_mod.target(self, cid, st, now) if kind else None     # 何に返したか (相手の最後のメッセージ. 返していなければ)
        ap0 = st.get("approach")
        if ap0:
            if (self.presence.find(ap0.get("id")) or {}).get("apart") and ap0.get("t"):      # 返したことを, あなたの癖として覚える (core/regard.py)
                self.regard.note_reply(char, st, float(ap0["t"]), now, waited=max(0.0, now - float(ap0["t"])) / 60.0)
            self.presence.drop(st)              # 届いていたメッセージには, これが返事になる
        said = (extra or {}).get("said") or "（%sをした）" % extra["topic_text"] if (extra or {}).get("said") or (extra or {}).get("topic_text") else \
            chat_mod.KINDS[kind][2] if kind else "（メッセージを送った）"
        self.chat.add(cid, "me", said, kind=kind, t=now)
        meta = self.manners.on_send(char, st, kind, now, to) if kind else {}     # 送った時刻・続け方 (あいさつ・スタンプ など)
        if to:
            meta["to"], meta["sent"] = to, now
        meta.update(extra or {})                       # 振った話題 など
        if pend:
            pend["count"] = pend.get("count", 1) + 1
            if pend.get("forgot_read") and pend.get("due", now) > now + 1800:
                # 返し忘れていたところに, 次のメッセージが届いた: 通知で気づく (謝ってから返すのは同じ)
                pend["due"] = now + random.uniform(5, 30) * 60
            if kind == "nudge":                        # 返事を待っている間の催促: 返信はもとのメッセージに. 急ぎの話なら多少許される
                pend["nudge"] = "ok" if self.manners.nudge_urgent(char, st, pend, now) else "bad"
            elif kind:
                if pend.get("kind") == "apology" and kind != "apology" and not pend.get("apology_first"):
                    # 謝罪の返事を待っている間に別のメッセージ: 謝罪を上書きしない (返事は謝罪への分と, 新しい方への分の 2 つ)
                    pend["apology_first"] = {"t": pend.get("kind_t") or pend["t"], "meta": pend.get("meta") or {}}
                if pend.get("kind") in appoint_mod.APPT_KINDS and not pend.get("appoint_first"):
                    # 約束の話 (誘い・変更・取りやめ) の返事を待っている間に別のメッセージ: 約束の返事も消さない
                    pend["appoint_first"] = {"kind": pend["kind"], "appoint": pend.get("appoint"), "t": pend.get("kind_t") or pend["t"]}
                old = pend.get("kind")
                if old and old != "apology" and old not in appoint_mod.APPT_KINDS:
                    # 返事待ちの間に重ねて送った: 前のメッセージにも, 読んだときに順に返す (_reply_queue で選ぶ. 以前は最新の 1 通だけ)
                    pend.setdefault("queue", []).append({"kind": old, "meta": pend.get("meta") or {}, "t": pend.get("kind_t") or pend["t"]})
                pend["kind"] = kind                   # 返信は, いちばん新しいメッセージに対して (前の分は queue から先に)
                pend["meta"] = meta
                pend["kind_t"] = now
        else:
            pr = self._reply_chance(st, ctx, kind, now)
            if kind in react_mod.IDS:                  # 「了解」「そっか」で話が終わるのは自然: 返さないことも多い
                pr = react_mod.reply_chance(pr, kind, meta.get("to"))
            lv = nori_mod.level(st, now)
            delay, quick, hand = self.reply_delay(char, st, now, scene, ctx)
            reply = random.random() < pr
            forgot = reply and not quick and self._forgot(char, st, kind)     # 読んで, 返したつもりになる (読んだときに. 下の _deliver_due)
            aff = p.get("affection", 50)
            # 嫌われていて返さないときは, 読みもしない (未読スルー) こともある. 既読はずっとあとで付く (付かないまま流れることも)
            unread = not reply and not quick and aff < 35 and random.random() < min(0.7, 0.2 + (35 - aff) / 50.0)
            st["msg_pending"] = {"aid": a["id"], "t": now, "due": now + delay, "reply": reply, "count": 1,
                                 "kind": kind, "quick": quick, "meta": meta, "unread": unread, "forgot": forgot}
            self.trace.add("msg", "送った: 返信の予定を決めた", cid, now, kind=kind, due_min=delay / 60.0, pr=pr,
                           reply=st["msg_pending"]["reply"], forgot=forgot, quick=quick, hand=hand, unread=unread, nori=lv, too_often=ctx.get("too_often"),
                           contacts=ctx.get("contacts_24h"), mood=p.get("mood"), affection=p.get("affection"), stress=p.get("stress"),
                           scene=scene.get("label"), asleep=scene.get("asleep"), busy=scene.get("busy"), meta=meta)
        if pend:
            self.trace.add("msg", "送った: 返事待ちに重ねた", cid, now, kind=kind, count=pend.get("count"), due_in_min=(pend.get("due", now) - now) / 60.0,
                           reply=pend.get("reply"), nudge=pend.get("nudge"), apology_first=bool(pend.get("apology_first")),
                           too_often=ctx.get("too_often"), contacts=ctx.get("contacts_24h"))
        cd = float(a.get("cooldown", 0)) * 60
        if cd:
            st["cooldowns"][a["id"]] = [x for x in st["cooldowns"].get(a["id"], []) if now - x < cd] + [now]
        text = "（📱 %sに%s）" % (char.get("name", ""), chat_mod.KINDS[kind][2].strip("（）") if kind else "メッセージを送った")
        pos, neg, parts = self.build_prompt(char, st, dt, a)
        e = self._new_entry(cid, now, a, text, {}, scene, dt, pos, neg, parts)
        e["sent"] = True
        self.save_state(cid)
        self.save_log(cid)
        return {"entry": e, "job": None, "llm_error": None, "sent": True}

    def _reply_chance(self, st, ctx, kind, now):
        """離れている相手が, メッセージに返事をする見込み (機嫌・好感度・ストレス・連絡の多さ).
        返さない (既読だけ) のは, 相手が距離を置くとき (機嫌が悪い・好かれていない・余裕がない・送りすぎ) だけ.
        何もないのに返さないことは無い (以前は誰にでも 1 割あった). うっかり返し忘れるのは別 (_forgot. 遅れて謝って返す)."""
        p = st["params"]
        return 1.0 * (0.6 if p.get("mood", 50) < 30 else 1) * (0.7 if p.get("affection", 50) < 35 else 1) \
            * (0.7 if p.get("stress", 0) > 70 else 1) \
            * (0.6 if ctx.get("too_often") and not (kind == "thanks" and self.manners.thanks_grace(st, now)) else 1)

    FORGET_RATE = 0.08       # 返し忘れの見込み (マメさ 0 のとき. テストでは 0: tools/testclock.py. 確かめるのは tools/test_hima.py)
    FORGET_KINDS = ("stamp", "greet_morning", "greet_night", "otsukare", "smalltalk", "what_doing", "who_with", "ask_how", "photo", "tease", "flirt")

    def _forgot(self, char, st, kind):
        """うっかり返し忘れるか (読んだが, 返したつもりになっていた). 急ぎでない軽い話だけ. マメな人ほど少ない (2〜8%)."""
        if kind not in self.FORGET_KINDS or not self.FORGET_RATE:
            return False
        return random.random() < self.FORGET_RATE * (1 - 0.75 * react_mod.mame(self, char))

    def _forgot_sorry(self, char, st, pend, now):
        """返し忘れに気づいたとき, 謝ってから返すか. マメな人・まだ浅い仲・遅れが長いほど謝る. 近い仲で軽い話なら,
        何も言わずにふつうに返すこともある (気にしない間柄)."""
        late_h = max(0.0, (now - float(pend.get("t") or now)) / 3600.0)
        close = hima_mod.close(self, char, st)
        pr = 0.35 + 0.45 * react_mod.mame(self, char) + (-0.15 if close else 0.15) + min(0.2, 0.03 * late_h)
        pr = max(0.1, min(0.95, pr))
        ok = random.random() < pr
        self.trace.add("reply", "返し忘れに気づいた: " + ("謝ってから返す" if ok else "何も言わずに返す"), char["id"], now,
                       p=round(pr, 2), late_h=round(late_h, 1), close=close)
        return ok

    def picked_up_phone(self, char, st, now):
        """相手があなたにメッセージを送った・返した直後は, しばらくスマホを見ている (すぐの返信の手がかり).
        どれくらい見ているかは揺らぎと性格 (話しかけてくる多さ) しだい."""
        lv = nori_mod.level(st, now)                     # 会話に乗っているほど長く見ている
        st["phone_until"] = now + random.uniform(2, 10) * 60 * min(1.5, max(0.5, float(self.traits(char).get("approach", 1)))) \
            * (1.0 if lv is None else 0.5 + lv)

    def _still_on_phone(self, char, st, now, scene, ctx):
        """相手がまだスマホを見ている間に送ったら, すぐ返ってくることがある. 必ずではない (機嫌・好感度・続いた回数・
        手が離せない・送りすぎ・性格しだい). すぐ返すと決まれば True."""
        if now >= st.get("phone_until", 0) or scene["asleep"] or scene["busy"]:
            st["phone_turns"] = 0
            return False
        p = st["params"]
        lv = nori_mod.level(st, now)
        if lv is None:
            pq = 0.75 * (0.5 if p.get("mood", 50) < 35 else 1) * (0.6 if p.get("affection", 50) < 40 else 1) \
                * (0.8 ** st.get("phone_turns", 0))
        else:                                  # 会話の途中: ノリしだい (機嫌・好感度・続けた疲れはノリに入っている)
            pq = 0.15 + 0.8 * lv
        pq *= (0.5 if ctx.get("too_often") else 1) * min(1.3, max(0.5, float(self.traits(char).get("approach", 1))))
        if random.random() < pq:
            st["phone_turns"] = st.get("phone_turns", 0) + 1
            return True
        st["phone_until"] = 0                  # スマホを置いた: ここからは時間差
        st["phone_turns"] = 0
        return False

    def reply_delay(self, char, st, now, scene, ctx):
        """時間差の返信がいつ届くか (秒, まだスマホを見ていてすぐ, たまたま手にしていてすぐ). core/replyspeed.py."""
        ban = self.forfeit.phone_ban_until(st, now) or self.intimacy.shut_until(st, now)     # 迫られて連絡を絶っている (A90)
        if ban:                                # 罰ゲームでスマホ禁止: 見るのは明けてから
            return ban - now + random.uniform(300, 3600), False, False
        if self._still_on_phone(char, st, now, scene, ctx):
            return random.uniform(10, 90), True, False
        p = st["params"]
        delay, hand = replyspeed_mod.plan(
            self.traits(char), replyspeed_mod.where(scene), self.attach.factor(char, st, "devotion"),
            self.attach.factor(char, st, "dependence"), p.get("affection", 50), p.get("mood", 50),
            self.earn.closeness(char["id"], st), many=bool(ctx.get("contacts_many")),
            fight=self.quarrel.active(st, now), lv=nori_mod.level(st, now))
        # あなたのふだんの返す速さに, 性格しだいで少し寄せる (張り合う人はわざと待たせる. 覚えるまでは寄せない. core/regard.py)
        sh = self.regard.match_shift(char, st, delay, now)
        if sh:
            nd = max(replyspeed_mod.MIN_S, min(replyspeed_mod.MAX_S, delay + sh))
            self.trace.add("regard", "返信の速さを, あなたのふだんに寄せた", char.get("id"), now, base_min=round(delay / 60.0, 1),
                           shift_min=round((nd - delay) / 60.0, 1))
            delay = nd
            hand = hand and delay <= replyspeed_mod.QUICK[1]
        # 試す: 思われていないと感じていると, ときどき わざと待たせる (core/regard.py の test_delay. A15 段 5)
        add = self.regard.test_delay(char, st, now)
        if add:
            nd = min(replyspeed_mod.MAX_S, delay + add)
            self.trace.add("regard", "返事をわざと遅らせた (試す)", char.get("id"), now, base_min=round(delay / 60.0, 1),
                           add_min=round((nd - delay) / 60.0, 1))
            delay, hand = nd, False
        return delay, False, hand

    def _nudge_seen(self, char, st, pend, now):
        """返事を待っている間に届いた「返事まだ？」を読んだ (ほぼ逆効果. 急ぎの話なら多少許される)."""
        key, eff = self.manners.nudge_effect(char, st, pend, now)
        eff, _ = self.bonds.realize(char, st, eff, "_chat_nudge", now)
        self.apply_effects(st, self.trait_effects(char, eff))
        if pend.get("reply"):
            self.chat.add(char["id"], "her", self.chat.line(char, key, {}), kind=key, t=now - 0.001)

    def _chat_reply(self, char, st, pend, now):
        """メッセージの種類と状況で返信を決めて届ける (効果・既読・トーク・ログ)."""
        cid = char["id"]
        dt = datetime.fromtimestamp(now)
        kind = pend["kind"]
        with self.lock:
            rq = pend.get("_rq")                # 引用を付けるか (一度の読みで同じ. マメさしだい)
            if rq is None:
                rq = random.random() < react_mod.quote_chance(self, char, st)
            sorry = False
            if pend.get("forgot") and not pend.get("_no_close") \
                    and self.manners.greet_stale(char, kind, pend.get("meta"), pend.get("kind_t") or pend.get("t"), now) != "skip" \
                    and self._forgot_sorry(char, st, pend, now):
                # 返し忘れていた: 返事 (前の分への返事も) の前に, 一言謝る. 謝った返事には印 (あなたが「気にしないで」と返せる. core/react.py)
                sorry = True
                self.chat.add(cid, "her", self.chat.line(char, "forgot", {}), kind="forgot",
                              t=max(now - 2, float(pend.get("kind_t") or pend.get("t") or 0) + 0.0005))
            first = pend.get("apology_first")
            if first and kind != "apology":     # 先に送った謝罪に返してから, 新しい方に返す
                self._chat_reply(char, st, {"kind": "apology", "t": first["t"], "meta": first["meta"], "_rq": rq, "_no_close": True}, now - 1)
            af = pend.get("appoint_first")
            if af:              # 先に送った約束の話 (誘い・変更・取りやめ) に返してから, 新しい方に返す
                self._chat_reply(char, st, {"kind": af["kind"], "appoint": af.get("appoint"), "t": af["t"], "_rq": rq, "_no_close": True},
                                 now - 0.5)
            q, skip_last = self._reply_queue(char, st, pend, now)
            if skip_last and q:                 # 最後の軽いメッセージには触れず, その前の中身のあるメッセージで締める
                last = q.pop()
                pend = dict(pend, kind=last["kind"], meta=last["meta"], kind_t=last["t"])
                kind = pend["kind"]
            base = max(now - 0.4, float(pend.get("kind_t") or pend.get("t") or 0) + 0.001)    # あなたの最後のメッセージより後に並ぶ
            for i, x in enumerate(q):           # 重ねて届いた前のメッセージに, 順に返す (切り上げは最後の返事のあとだけ)
                self._chat_reply(char, st, {"kind": x["kind"], "meta": x["meta"], "t": x["t"], "kind_t": x["t"], "_no_close": True,
                                            "_rq": rq},
                                 min(now - 0.01, base + 0.01 * i))
            if kind == "ap_reply":              # 向こうからのメッセージへの, あなたの返事を読んだ (core/presence.py)
                m = pend.get("meta") or {}
                e = self.presence.reply_land(char, st, m.get("ap"), m.get("choice"), now, why=m.get("why"),
                                             re_t=pend.get("kind_t") or pend.get("t"), quote=rq, asks=bool(m.get("asks")))
                return {"cid": cid, "name": char.get("name", ""), "text": e["text"], "late": now - pend["t"] > 3600}
            # あいさつを, ずっとあとで読んだ (寝ていた・画面を閉じていた): 翌日の昼に「おやすみなさい。また明日」とは返さない.
            # 朝に読んだ「おやすみ」には「おはよう」で返し, それ以外は既読だけ (前の分への返事は, 上でもう届いている)
            stale = self.manners.greet_stale(char, kind, pend.get("meta"), pend.get("kind_t") or pend.get("t"), now)
            if stale:
                self.trace.add("reply", "あいさつを読むのが遅れた: " + ("「おはよう」で返す" if stale == "morning" else "返さない (既読だけ)"),
                               cid, now, kind=kind, sent=pend.get("kind_t") or pend.get("t"))
                if stale == "skip":
                    self.save_state(cid)
                    return None
                pend = dict(pend, meta={})
                kind = "greet_morning"
            ctx = self.context(char, st, dt)
            if kind == "appoint":               # 約束の誘いへの返事
                key, eff, extra = self.appoint.reply(char, st, pend, now, ctx)
            elif kind in ("appoint_change", "appoint_cancel_me"):     # 決まった約束を変えたい・取りやめたい への返事
                key, eff, extra = self.appoint.change_reply(char, st, pend, now)
            elif kind == "late":                # 約束に遅れると伝えた への返事 (待つのは, 伝えた時点で決まっている)
                key, eff, extra = self.appoint.late_reply(char, st, dict(pend.get("meta") or {}, sent=pend.get("kind_t") or pend.get("t")), now)
            elif kind == "where_appoint":       # 今どこ？ への返事 (読んだときの相手の様子)
                key, eff, extra = self.appoint.where_reply(char, st, pend.get("meta") or {}, now)
            else:
                ctx["_meta"] = pend.get("meta") or {}
                ctx["_sent"] = pend.get("kind_t") or pend.get("t")
                ctx["_after_apology"] = bool(first)       # 謝罪と同じ返事待ちのうちに送ったお礼
                key, eff, extra = self.chat.reply(char, st, kind, now, ctx)
            raw_eff = dict(eff)
            eff, _ = self.bonds.realize(char, st, eff, "_chat_" + kind, now)
            self.trace.add("reply", "返信の中身: %s" % key, cid, now, kind=kind, eff=raw_eff, realized=eff, too_often=ctx.get("too_often"),
                           contacts=ctx.get("contacts_24h"), tolerance=self.bonds.tolerance(char, cid, st, now),
                           mood=st["params"].get("mood"), affection=st["params"].get("affection"), trust=st["params"].get("trust"))
            self.bonds.touch(st, now)
            self.bonds.met(st, now, contact=True)
            st["last_interaction"] = now
            deltas = self.apply_effects(st, self.trait_effects(char, eff))
            if key in self.manners.BAD_REPLY_TELL:          # 嫌だったこと: 謝れば「何のこと？」ではなく, そのことへの謝罪になる
                self.life.add_reason(st, "player", "bad", self.manners.BAD_REPLY_TELL[key] % self.pronouns(char)[2], now, told=True,
                                     delta=deltas.get("mood") or deltas.get("affection") or -1.0, action="_chat_" + key)
            text = self.chat.line(char, key, extra)
            selfie = key == "selfie_yes" or (
                key not in ("too_often", "too_often_mild", "late_night", "tease_hurt", "flirt_cold", "apology_confused", "selfie_no", "selfie_pester",
                        "appoint_where_cant", "appoint_where_much", "appoint_her_late")
                and random.random() < self.bonds.selfie_chance(ctx) * self.bonds.selfie_damp(cid, now) * (1.5 if kind == "photo" else 1.0))
            self.chat.add(cid, "her", text + ("\n（📷 自撮りが添えられていた）" if selfie else ""), kind=key, t=now, selfie=selfie,
                          re=self.chat.ref(cid, pend.get("kind_t") or pend.get("t"), rq),       # どのメッセージへの返事か (トークで引用)
                          **({"sorry": True} if sorry else {}), **({"stance": extra["stance"]} if extra.get("stance") else {}))
            if selfie:
                self.manners.favor(st, "selfie", now)       # 自撮りを送ってくれた (お礼の心当たり)
            self.manners.saw_down(st, now)
            cold = key in ("too_often", "too_often_mild", "late_night", "tease_hurt", "flirt_cold", "selfie_no", "selfie_pester", "stamp_spam",
                           "apology_refuse", "apology_irritated", "too_often_again", "what_doing_much", "nudge_bad", "appoint_where_much")
            closing = nori_mod.after_reply(self, char, st, now, deltas.get("mood", 0), bad=cold, turn=not pend.get("_no_close"))
            # ノリが下がりきった: 相手から切り上げる. ただし「今いい？」への返事 (電話していい / あとで) のすぐあとには付けない
            # (「かけてきなさい」のあとに「用事があるので, またあとで」と続くと食い違う)
            if closing and not pend.get("_no_close") and key not in ("too_often", "too_often_mild", "late_night", "may_call_ok", "may_call_later"):
                ck, ctext = nori_mod.close(self, char, st, now)
                self.chat.add(cid, "her", ctext, kind=ck, t=now + 0.002)
            elif key not in ("too_often", "too_often_mild", "late_night"):
                self.picked_up_phone(char, st, now)
            if key == "invite_yes":
                self.chat.add(cid, "sys", "📅 会おうという話になった（半日のうちに約束すれば、応じてもらいやすい）", kind="promise", t=now + 0.001)
            if key == "favor_yes":
                self.chat.add(cid, "sys", "📅 約束した: %s %sの家で%s" % (extra["when"], char.get("name", ""), extra.get("what", "")),
                              kind="promise", t=now + 0.001)
            if key in ("appoint_change_fine", "appoint_change_glad", "appoint_change_sad") or key.startswith("appoint_change_sour"):
                self.chat.add(cid, "sys", "📅 約束を変えた: %s %s" % (extra["when"], extra["place"]), kind="promise", t=now + 0.001)
            if key in ("appoint_change_keep_busy", "appoint_change_keep_want"):
                self.chat.add(cid, "sys", "📅 約束はもとのまま: %s" % extra["was"], kind="promise", t=now + 0.001)
            if key in ("appoint_yes", "appoint_rearranged"):
                self.chat.add(cid, "sys", "📅 約束した: %s %s" % (extra["when"], extra["place"]), kind="promise", t=now + 0.001)
            if key == "visit_now_yes":
                self.chat.add(cid, "sys", "🚪 %sへ行くことになった（%sごろ着く見込み。「出かける」から向かう）" % (extra["place"], extra["when"]),
                              kind="promise", t=now + 0.001)
            if key == "come_now_yes":
                self.chat.add(cid, "sys", "🏠 %sが家に来ることになった（%sごろ着く見込み。家にいれば会える）" % (char.get("name", ""), extra["when"]),
                              kind="promise", t=now + 0.001)
            scene = self.scene_at(char, st, dt)
            act = {"id": "_chat", "name": "返信", "icon": "📱", "pkey": "chat_selfie"} if selfie else                 {"id": "_chat", "name": "返信", "icon": "📱", "pos": "", "neg": ""}
            pos, neg, parts = self.build_prompt(char, st, dt, act)
            e = self._new_entry(cid, now, act, text + ("\n（📷 自撮りが添えられていた）" if selfie else ""), deltas, scene, dt, pos, neg, parts)
            e["reply"] = True
            if selfie:
                e["selfie"] = True
                self.showoff.selfie_sent(char, st, now, e["id"], asked=key == "selfie_yes")     # 感想を返せる (A113. ねだった自撮りは asked)
                if self.settings.get("auto_generate"):
                    e["job"] = self._present_image(cid, e)
            self.save_state(cid)
            self.save_log(cid)
        return {"cid": cid, "name": char.get("name", ""), "text": text, "late": now - pend["t"] > 3600}

    def her_says(self, cid, text, name, icon, now=None):
        """そばにいる相手が話しかけてきた一言を記録に残す (頼まれごとを対面で頼まれた など)."""
        now = now or time.time()
        char = self.chars[cid]
        st = self.state(cid)
        dt = datetime.fromtimestamp(now)
        scene = self.scene_at(char, st, dt)
        act = {"id": "_say", "name": name, "icon": icon, "pkey": "say"}
        pos, neg, parts = self.build_prompt(char, st, dt, act)
        e = self._new_entry(cid, now, act, text, {}, scene, dt, pos, neg, parts)
        self.save_log(cid)
        return e

    def _contacts_view(self):
        """スマホの連絡先 (連絡先を知っていて, いまそばにいない人. 出かけている同居相手も)."""
        return [{"id": cid, "name": c.get("name", ""), "stage": self.bonds.stage(cid)} for cid, c in self.chars.items()
                if self.bonds.stage(cid) != "known" and not self.bonds.together(cid)]

    # ------------------------------------------------------------------ あなたの 1 本の時系列・関係性
    def timeline(self, who=None, offset=0, limit=60, images_only=False):
        """あなたの 1 本の時系列: 誰かとの記録 (各キャラのログ) と一人の時間の記録 (mylog) を時刻順に. 新しい順の
        (items, total). who: キャラの id ならその人との記録だけ, "me" なら一人の時間だけ, None なら全部."""
        items = []
        if who in (None, "", "me") and not images_only:
            items += [self._my_view(e) for e in self.solo.mylog()]
        if who != "me":
            for c in ([who] if who in self.chars else list(self.chars) if not who else []):
                name = self.chars[c].get("name", "")
                for e in self.log(c):
                    if images_only and not e.get("images"):
                        continue
                    x = dict(e, who=c, who_name=name)
                    x.pop("parts", None)
                    items.append(x)
        items.sort(key=lambda x: -x["t"])
        return items[offset:offset + limit], len(items)

    def log_entry(self, eid, cid=None):
        """記録を id で探す (誰との記録か分からなければ全員から). (cid, 記録) か (None, None)."""
        for c in ([cid] if cid in self.chars else []) + [c for c in self.chars if c != cid]:
            e = self.find_entry(c, eid)
            if e:
                return c, e
        return None, None

    def people_view(self, now=None):
        """関係性: このワールドで知っている人全員. 間柄・最後に会った日 / 連絡した日・あなたが知っていること
        (好きなもの・聞いた話)・貸し借り・罰ゲームの約束・取り決め. 様子 (params) は見た目の印象用 (そばにいない人は画面で「？」)."""
        now = now or time.time()
        ps = self.life.player_state()
        out = []
        for cid, c in self.chars.items():
            st = self.state(cid)
            b = self.bonds.view(cid)
            self.bonds.remember(c, st, now)
            out.append({"id": cid, "name": c.get("name", ""), "stage": b["stage"], "stage_label": b["stage_label"],
                        "mode": b["mode"], "label": b["label"], "face": self.chat.face(cid),
                        "last_met": st.get("last_met") or (st.get("last_touch") if b["stage"] == "live" else None),
                        "last_contact": st.get("last_contact"), "last_touch": st.get("last_touch"),
                        "known": list(reversed([k for k in st.get("known") or [] if k.get("kind") != "schedule"]))[:12],
                        "sched": list(reversed(self.knowsched.view(c, st, now))),
                        "circle": self.circle.known_view(c, st),
                        "peers": self.peers.view(c, st, now),            # 知っている, この人とほかのキャラの仲 (言葉だけ. core/peers.py. A76)          # あなたが知っている, 相手の知り合い (core/circle.py)
                        # 誕生日 (聞いた・教えてもらったときだけ)・あなたが伝えた誕生日・伝えた空いている時間 (core/anniv.py・core/regard.py)
                        "bday": anniv_mod.fmt_md(self.anniv.birthday(c)) if st.get("bday_known") else None,
                        "my_bday_told": st.get("my_bday_told") if st.get("knows_my_bday") else None,
                        "free_told": self.regard.told_view(c, st),
                        "owed": int((ps.get("loans") or {}).get(cid, 0)),
                        "lent": self.asktalk.lent(cid),                  # 相手があなたに借りている (S84)
                        "job": st.get("job_known"),                      # 聞いた仕事 (S84. core/asktalk.py)
                        "home": self.moving.view(cid, st, now),          # 引っ越し・家の場所を知らない (S47. core/moving.py)
                        "forfeit": self.forfeit.view(c, st, now) if st.get("forfeit") else None,   # 罰ゲームの約束・一日の禁止・券
                        "living_policy": c.get("living_policy") or "split" if b["stage"] == "live" else None,
                        "pay_policy": c.get("pay_policy") or "auto",
                        "params": {k: round(v, 1) for k, v in st["params"].items()},
                        "pending_msg": bool(st.get("msg_pending"))})
        rank = {"live": 0, "visit": 1, "contact": 2, "known": 3}
        out.sort(key=lambda x: (not x["mode"], rank.get(x["stage"], 9), -(x["last_touch"] or 0)))
        return out

    def deliver_due(self, now=None):
        """時間差の返信: 期限が来て, 相手が寝ていない・手が離せないなら返信が届く (来ないと決まっていれば読むだけ).
        届いた返信 [{cid, name, text}] を返す. 画面の更新とトーク画面の見直しが同時に来ても, 同じ返事待ちを二度届けない (ロック)."""
        with self.lock:
            return self._deliver_due(now)

    _due_rng = random.Random()
    LATE_DUE_SEC = 120       # 期限をこれより過ぎて見に来た (画面を閉じていた・PC のスリープ): 届く時刻をさかのぼって決める

    def _due_time(self, char, st, pend, now):
        """返事待ちを読む時刻. ふだん (開いている・1 分おきに進めている) は now. 期限を大きく過ぎてから見に来たときは,
        その間も相手は自分の時間を過ごしていたので, 期限の時刻から「寝ている・手が離せない」を 15〜40 分ずつ飛ばして,
        手が空いた最初の時刻 (now まで. 空かなければ now: いまの様子で決める). 乱数は自前 (全体の乱数の順をずらさない)."""
        t = max(float(pend.get("due") or 0), float(pend.get("kind_t") or pend.get("t") or 0) + 1.0)
        if now - t < self.LATE_DUE_SEC:
            return now
        while t < now:
            sc = self.scene_at(char, st, datetime.fromtimestamp(t))
            if not (sc["asleep"] or sc["busy"]):
                return t
            t += self._due_rng.uniform(15, 40) * 60
        return now

    def _deliver_due(self, now=None):
        real_now = now or time.time()
        out = []
        for cid in list(self.chars):
            now = real_now
            st = self.state(cid)
            if st.get("call_doze") and self.phonetalk.morning(self.chars[cid], st, now):     # 寝落ちした電話の翌朝 (core/phonetalk.py)
                self.save_state(cid)
            if st.get("face_doze") and self.facetalk.wake(self.chars[cid], st, now):         # うたた寝から起きた (core/facetalk.py)
                self.save_state(cid)
            pend = st.get("msg_pending")
            if not pend or now < pend.get("due", 0):
                continue
            char = self.chars[cid]
            now = self._due_time(char, st, pend, real_now)      # 閉じていた間に読めたはずの分は, その時刻で (以下の now はこの時刻)
            if now - pend["t"] > 24 * 3600:          # 一日たっても返ってこなければ, もう来ない
                st.pop("msg_pending", None)
                self.save_state(cid)
                self.trace.add("deliver", "一日たったので返事は来ないことに", cid, real_now, kind=pend.get("kind"), sent=pend["t"])
                continue
            if self.bonds.together(cid, real_now):
                # 目の前にいる (会っている・家に来ている・同居で家にいる): スマホで返事はしない. 読みもしない (既読も付かない).
                # 別れたあと, まだ返す意味があれば返す (一日たてば上で消える)
                pend["due"] = real_now + random.uniform(5, 15) * 60
                self.save_state(cid)
                if self.trace.every("defer_with:" + cid, 1800, real_now):
                    self.trace.add("deliver", "延期 (いま一緒にいる)", cid, real_now, new_due=pend["due"])
                continue
            if now < real_now:
                self.trace.add("deliver", "閉じていた間に読めた分: さかのぼった時刻で届ける", cid, real_now, at=now,
                               due=pend.get("due"), kind=pend.get("kind"))
            self.tick(cid, now)
            scene = self.scene_at(char, st, datetime.fromtimestamp(now))
            on_way = pend.get("kind") == "where_appoint" and self.appoint.heading(cid, now)     # 待ち合わせへ向かう途中の「今どこ？」は読める
            if (scene["asleep"] or scene["busy"]) and not on_way:       # 寝ている・入浴中・仕事中など: 落ち着いてから
                pend["due"] = now + random.uniform(15, 40) * 60
                self.save_state(cid)
                if self.trace.every("defer:" + cid, 1800, now):
                    self.trace.add("deliver", "延期 (寝ている・手が離せない)", cid, now, scene=scene.get("label"), new_due=pend["due"])
                continue
            if pend.get("forgot") and not pend.get("forgot_read"):
                # うっかり返し忘れ: 読んで (既読が付く), 返したつもりになる. 数時間後に気づいて, 謝ってから返す
                pend["forgot_read"] = True
                pend["due"] = now + random.uniform(3, 8) * 3600
                self.chat.mark_read_by_her(cid, now)
                self.save_state(cid)
                self.trace.add("deliver", "読んだが, 返したつもりになった (返し忘れ)", cid, now, kind=pend.get("kind"), reply_at=pend["due"])
                continue
            if pend.get("unread") and not pend.get("reply"):     # 未読スルー: いまは読まない. ずっとあとで既読だけ付く
                pend["unread"] = False
                pend["due"] = now + random.uniform(3, 12) * 3600
                self.save_state(cid)
                self.trace.add("deliver", "未読のまま (読まない)", cid, now, kind=pend.get("kind"), read_at=pend["due"])
                continue
            if not pend.get("reply") and pend.get("count", 1) > 1 and not pend.get("callback"):
                # 返事待ちのあいだに重ねて届いた: 最初の 1 通で決めたままにせず, 読んだいまの気持ちで一度だけ決め直す
                ctx = self.context(char, st, datetime.fromtimestamp(now), scene)
                pr = self._reply_chance(st, ctx, pend.get("kind"), now)
                pend["reply"] = random.random() < pr
                self.trace.add("deliver", "重ねて届いた分を読んで決め直した", cid, now, count=pend.get("count"), pr=pr,
                               reply=pend["reply"], too_often=ctx.get("too_often"), contacts=ctx.get("contacts_24h"))
            st.pop("msg_pending", None)
            self.trace.add("deliver", "読んだ" + ("・返信する" if pend.get("reply") else "・返事はしない (既読だけ)"), cid, now,
                           kind=pend.get("kind"), sent=pend["t"], late_min=(now - pend["t"]) / 60.0, nudge=pend.get("nudge"))
            self.chat.mark_read_by_her(cid, now)       # 既読
            for q in [pend] + list(pend.get("queue") or []):      # 空いている時間を伝えられた: 返事をするかによらず, 読んだら覚える (A60)
                if q.get("kind") == "tell_free" and (q.get("meta") or {}).get("free"):
                    self.regard.tell_free(char, st, q["meta"]["free"], q.get("kind_t") or q.get("t") or pend["t"], now)
                m = q.get("meta") or {}
                if q.get("kind") == "tell_plan" and m.get("who") in self.chars and "rv" not in m:     # お伺い (A75)
                    k, ex = self.rivalview.tell(char, st, m["who"], m.get("what", "errand"), now, sent=q.get("kind_t") or q.get("t") or pend["t"])
                    m["rv"] = dict(ex, key=k)
                if q.get("kind") == "confess_met" and m.get("who") in self.chars and "rv" not in m:     # あとから打ち明けた (A116)
                    k, ex = self.rivalview.confess(char, st, m["who"], m.get("what", "errand"), now, sent=q.get("kind_t") or q.get("t") or pend["t"])
                    m["rv"] = dict(ex, key=k)
                if q.get("kind") in ("vm_ask", "vm_joke", "vm_press") and "vm" not in m:     # 相手の家の来客のこと (A85)
                    m = q["meta"] = q.get("meta") or {}
                    k, ex = self.visitmark.answer(char, st, q["kind"][3:], now)
                    m["vm"] = dict(ex, key=k)
                if q.get("kind") in ("bind_stay", "bind_fun") and "bd" not in m:     # 行かないでほしい / 楽しんできて (A77)
                    m = q["meta"] = q.get("meta") or {}
                    k, ex = self.bind.answer(char, st, q["kind"][5:], now, self.bind.open(char, st, q.get("kind_t") or q.get("t") or pend["t"]))
                    m["bd"] = dict(ex, key=k)
            if pend.get("nudge"):
                self._nudge_seen(char, st, pend, now)
            if not pend.get("reply"):
                if pend.get("kind") in react_mod.IDS:     # 相手のメッセージへの返し: 返事はしなくても, 受け取り方は決まる
                    react_mod.land_silent(self, char, st, pend, now)
                    self.save_state(cid)
                    continue
                # 読んだが, 返事はしなかった (既読だけ). しばらくは, 自分から気軽な話を送ってこない (presence.fire)
                st["ap_ignored_until"] = now + random.uniform(1, 3) * 3600
                self.save_state(cid)
                continue
            if pend.get("kind"):
                r = self._chat_reply(char, st, pend, now)
                if r:                               # None: ずっとあとで読んだあいさつ (返さない)
                    out.append(r)
                continue
            now = real_now                          # 種類の無い返信 (折り返しなど) は, act がいまの時刻で動く: さかのぼらない
            try:
                r = self.act(pend["aid"], cid, opts={"deliver": True, "ctx": {"callback": bool(pend.get("callback"))}})
            except (ValueError, KeyError):
                self.save_state(cid)
                continue
            e = r["entry"]
            e["action_name"], e["icon"], e["reply"] = ("折り返し" if pend.get("callback") else "返信"), "📱", True
            self.save_log(cid)
            self.chat.add(cid, "her", e["text"], kind="callback" if pend.get("callback") else "reply", t=now)
            self.picked_up_phone(char, self.state(cid), now)
            self.save_state(cid)
            out.append({"cid": cid, "name": char.get("name", ""), "text": e["text"], "late": now - pend["t"] > 3600})
        return out

    @staticmethod
    def _pay_line(char, pl):
        """費用を誰がいくら払ったかの一行 (黙ってお金が減ったように見せない)."""
        p, h = -int(pl.get("p", 0)), -int(pl.get("a", 0))
        if p and h:
            return "\n（%s円を割り勘にした。あなたは%s円）" % (format(p + h, ","), format(p, ","))
        if p:
            return "\n（%s円はあなたが払った）" % format(p, ",")
        if h:
            return "\n（%s円は%sが払ってくれた）" % (format(h, ","), char.get("name", ""))
        return ""

    def _act_money(self, char, st, a, r, plan, req, extra):
        """行動に伴うお金の出入り. 断られた (override) ときは動かさない. 動いた額 {p, a} を返す."""
        money = {}

        def add(m):
            for k, v in m.items():
                money[k] = money.get(k, 0) + v

        if r.get("override"):
            if a.get("request_answer"):
                st["request"] = None
            return money
        L = self.life
        name = char.get("name", "")
        if plan:        # 費用 (お出かけ・料理の材料・プレゼントなど): 家計簿では, 誰かと使ったお金は交際費, 食べ物は食費
            cat = a.get("ledger") or ("food" if a.get("category") == "お世話" else "social")
            add(L.move(st, plan["p"], plan["a"], cat=cat, note="%s（%s）" % (a.get("name", ""), name)))
        if a.get("earn"):
            for who, rng in a["earn"].items():
                amt = life._amount(rng)
                add(L.move(st, dp=amt, cat="income", note=a.get("name", "")) if who == "p" else L.move(st, da=amt))
                extra["amount"] = format(amt, ",")
        tr = a.get("transfer")
        if tr:
            amt = int(tr.get("amount", 0))
            if tr.get("from") == "a":
                amt = min(amt, max(L.her_money(st)["a"], 0))
            if amt and tr.get("from") == "p":
                add(L.move(st, dp=-amt, da=amt, cat="social", note="%sに%s" % (name, a.get("name", ""))))
            elif amt:                       # 借りた: 返す対象として loans に残す (以前は残っていなかった. S84)
                L.lend_you(char, st, amt, time.time(), a.get("name", ""))
                add({"p": amt, "a": -amt})
            extra["amount"] = format(amt, ",")
        ans = a.get("request_answer")
        if ans and req:
            amt = int(req.get("amount", 0))
            if ans == "yes":
                self.attach.give(char, st, "her" if req["kind"] in ("treat", "present") else "me", 2, "おねがい: " + req["kind"])
                if req["kind"] == "money":
                    add(L.move(st, dp=-amt, da=amt, cat="social", note="%sに貸した" % name))
                    self.asktalk.add_lent(char, amt, time.time())     # 相手の借り (自分から返す・返してと言える. S84)
                    L.save_player()
                elif req["kind"] == "gift":
                    add(L.move(st, dp=-amt, cat="social", note="%sに買ってあげた" % name))
                elif req["kind"] == "treat":
                    add(L.move(st, da=-min(amt, max(L.her_money(st)["a"], 0))))
            st["request"] = None
        return money

    def _act_reasons(self, char, st, a, r, deltas, now):
        """機嫌の理由: 聞いた (ask) / 相談にのった (comfort) / 謝った (apologize) を反映し,
        それ以外の行動で機嫌が大きく動いたら, あなたの行動を理由として記録する."""
        L = self.life
        rr = r.get("reason")
        if rr and rr.get("tell"):          # 反応に理由が書いてあれば, それを記録する (例: 黙っていなくなった)
            L.add_reason(st, "player", rr.get("mood", "bad"), rr["tell"].replace("{call}", self.pronouns(char)[2]), now,
                         told=True, delta=deltas.get("mood", 0), action=a.get("id"))
            return
        ma = a.get("mood_action")
        if ma:
            if r.get("override"):           # はぐらかされた・逆効果: 理由は分からないまま
                return
            if ma == "ask":
                untold = [x for x in L.reasons(st, now) if not x["told"]]
                L.mark_told(untold[0] if untold else L.dominant(st, now))
                self.manners.favor(st, "told", now)
            elif ma == "comfort":
                self.attach.give(char, st, "me", 1, "相談にのった")
                bad = L.dominant(st, now, "bad")
                if bad and bad["kind"] == "event":
                    L.mark_told(bad)
                    L.resolve(st, "bad", now, kind="event")       # 相談で和らぐのは出来事の理由だけ (あなたのせいの分は残る)
            elif ma == "apologize":     # 許し方 (すぐ / 半分 / 態度で / 受け付けない / 今さら) は manners. 消えるのは あなたのせいの理由だけ
                v = getattr(self, "_apol", None) or self.manners.apology(char, st, now, face=True)
                self._apol = None
                self.manners.apply_apology(char, st, v, now)
                if v["out"] in regard_mod.APOLOGY_OUTS:
                    self.regard.sign(char, st, "apology", now)
                if v["out"] == "wrong":     # 他の人とのことを謝った: 嫉妬しやすい性格ほど, 反応の効き目より重い
                    ex = {k: x for k, x in self.manners.wrong_eff(char, {}).items() if x}
                    if ex:
                        self.apply_effects(st, self.trait_effects(char, ex))
            elif ma == "thank" and r.get("key") == "thanks_wrong":
                ex = {k: x for k, x in self.manners.wrong_eff(char, {}, 0.5).items() if x}
                if ex:
                    self.apply_effects(st, self.trait_effects(char, ex))
            return
        if a.get("request_answer") or a.get("category") == "system":
            return
        L.note_player_reason(char, st, a, deltas, now, self.pronouns(char)[2])

    # ------------------------------------------------------------------ image reuse
    @staticmethod
    def prompt_key(pos, neg):
        """同一プロンプト判定のキー (generatw と同じく pos+neg の MD5)."""
        return hashlib.md5((pos + neg).encode("utf-8")).hexdigest()

    def _load_index(self):
        """プロンプト → 生成済み画像の索引 (全ワールド共通). 無ければ全ワールドのログから作り直す."""
        idx = store.load(store.dpath("images", "index.json"))
        if idx is None:
            idx = {}
            for f in glob.glob(store.dpath("worlds", "*", "log", "*.json")):
                for e in store.load(f, []):
                    for im in e.get("images") or []:
                        idx.setdefault(self.prompt_key(im.get("pos", ""), im.get("neg", "")), []).append(
                            {"path": im["path"], "seed": im.get("seed"), "t": im.get("t")})
            store.save(store.dpath("images", "index.json"), idx)
        self.img_index = idx

    def existing_images(self, pos, neg):
        """同じプロンプトで生成済みの画像 (ファイルが残っているもの)."""
        items = self.img_index.get(self.prompt_key(pos, neg)) or []
        return [im for im in items if os.path.exists(store.dpath("images", *im["path"].split("/")))]

    def _present_image(self, cid, entry):
        """設定に従い, 既存画像をすぐ表示するか / 新規生成するかを決める. 生成したらジョブ id を返す."""
        self.make_icon(cid)      # まだ顔のアイコンがない人 (以前からいる人も) は, 画像を出すついでに一度だけ
        ic = self.settings.get("images") or {}
        mode = ic.get("mode", "reuse")
        # 生成中 (実行中 or 待ちあり) なら, 既存画像があればそれで済ませて待たせない
        busy = ic.get("busy_reuse", True) and self.generating()
        have = self.existing_images(entry["pos"], entry["neg"]) if (mode == "reuse" or busy) else []
        entry["same_prompt"] = len(have)
        if have:
            im = random.choice(have)
            entry["image"], entry["seed"], entry["reused"] = im["path"], im.get("seed"), True
            if busy:
                entry["busy_skip"] = True
                return None   # 生成中なので新規生成はしない
        limit = int(ic.get("max_per_prompt", 8))
        if mode == "reuse" and have and len(have) >= limit:
            return None   # 上限に達しているので生成しない
        job = self.enqueue(cid, entry["id"], entry["pos"], entry["neg"], bg=bool(have))     # 既存を出したうえで, 裏で描く
        entry["job"] = job
        return job

    # 顔だけのアイコン: トーク・関係性・そばにいる人の欄に出す顔. 一度だけ作って定義に固定する (char["icon"]).
    # キャラの外見 (定義の pos/neg) + 顔だけのタグ. 共通プロンプト・場面・服・表情は入れない (足すタグに画質のタグも含める).
    # 足すタグは組み込みの絵のプロンプト icon.face (A88 段 c)。設定の images.icon_pos / icon_neg があればそちらが勝つ
    def icon_prompt(self, char):
        ic = self.settings.get("images") or {}
        pr = self.prompts.get("icon.face")
        pos = join_tags([char.get("pos", ""), ic.get("icon_pos") or pr["pos"]])
        neg = join_tags([char.get("neg", ""), ic.get("icon_neg") or pr["neg"]])
        return pos, neg

    def icon_job(self, cid):
        """作っている途中のアイコンのジョブ (無ければ None)."""
        return next((j["id"] for j in self.jobs.values()
                     if j.get("kind") == "icon" and j["cid"] == cid and j["status"] in ("queued", "running")), None)

    def make_icon(self, cid, force=False):
        """顔だけのアイコンを作る. force でなければ, すでにある・作っている途中・画像の自動表示が切れているときは作らない.
        設定の「作り直す」(force) は自動表示の設定によらず作る. ジョブ id を返す."""
        c = self.chars.get(cid) or store.all_characters().get(cid)
        if not c:
            raise KeyError("キャラの定義が見つかりません: %s" % cid)
        cur = self.icon_job(cid)
        if cur:
            return cur
        if not force:
            if not self.settings.get("auto_generate") or self.has_icon(c) or cid in self._icon_tried:
                return None
        self._icon_tried.add(cid)       # 失敗しても, 一回の起動では作り直しを繰り返さない (作り直すは設定から)
        pos, neg = self.icon_prompt(c)
        return self.enqueue(cid, None, pos, neg, kind="icon")

    def make_person_icon(self, pid, force=False):
        """出先で会った, まだ登録していない人 (people.json) の顔のアイコンを一度だけ作る. できたらその人の記録に固定し,
        知り合いになって登録したら, キャラの定義に引き継ぐ (作り直さない). 登録済みならキャラのアイコン."""
        pr = self.street.people().get(pid)
        if not pr:
            raise KeyError("その人が見つかりません: %s" % pid)
        if pr.get("cid"):
            return self.make_icon(pr["cid"], force)
        cur = next((j["id"] for j in self.jobs.values() if j.get("kind") == "icon_person" and j["entry"] == pid
                    and j["status"] in ("queued", "running")), None)
        if cur:
            return cur
        if not force:
            if not self.settings.get("auto_generate") or self.has_icon(pr) or ("p:" + pid) in self._icon_tried:
                return None
        self._icon_tried.add("p:" + pid)
        pos, neg = self.icon_prompt(pr["char"])
        return self.enqueue("_people", pid, pos, neg, kind="icon_person")

    def _set_person_icon(self, j, rel):
        """できた, 登録していない人のアイコンを people.json (作ったときのワールド) に固定する."""
        with self.lock:
            f = store.dpath("worlds", j["wid"], "people.json")
            ppl = store.load(f, {}) or {}
            if j["entry"] in ppl:
                ppl[j["entry"]]["icon"] = rel
                store.save(f, ppl)

    @staticmethod
    def has_icon(c):
        p = c.get("icon")
        return bool(p) and os.path.exists(store.dpath("images", *p.split("/")))

    def _set_icon(self, j, rel):
        """できたアイコンを定義に固定する (全ワールド共通)."""
        with self.lock:
            c = store.all_characters().get(j["cid"])
            if not c:
                return
            c["icon"], c["icon_seed"] = rel, j["seed"]
            store.save_character(c)
            if j["cid"] in self.chars:
                self.chars[j["cid"]]["icon"], self.chars[j["cid"]]["icon_seed"] = rel, j["seed"]

    def make_sample(self, oid):
        """服の一覧の, 服装のサンプル画像を作る (サンプルのキャラに着せる. できたら一覧に保存). ジョブ id を返す."""
        o = self.wardrobe.get(oid)
        if not o:
            raise KeyError("服が見つかりません: %s" % oid)
        cur = next((j["id"] for j in self.jobs.values() if j.get("kind") == "sample" and j["entry"] == oid
                    and j["status"] in ("queued", "running")), None)
        if cur:
            return cur
        pos, neg = self.wardrobe.sample_prompt(o)
        return self.enqueue("_outfits", oid, pos, neg, kind="sample")

    def generating(self):
        """生成ジョブが実行中か待ち行列にあるか."""
        return any(j["status"] in ("queued", "running") for j in self.jobs.values())

    def reroll(self, entry_id, cid=None):
        """同じプロンプトの既存画像から別の 1 枚を選び直す."""
        with self.lock:
            cid, e = self.log_entry(entry_id, cid)
            if not e:
                raise KeyError("記録が見つかりません")
            char = self.chars[cid]
            have = self.existing_images(e["pos"], e["neg"])
            if not have:
                raise ValueError("このプロンプトの画像はまだありません")
            others = [im for im in have if im["path"] != e.get("image")] or have
            im = random.choice(others)
            e["image"], e["seed"], e["reused"] = im["path"], im.get("seed"), True
            e["same_prompt"] = len(have)
            self.save_log(char["id"])
            return {"entry": e}

    def drop_in(self, cid, now=None, sorry=False):
        """外出の行き先として, 約束なしに相手 (家に行ける仲) の家を訪ねる. 在宅か (本人の予定)・出てくるか・迎えてくれるか
        (仲・機嫌・性格・時間帯・手が離せないか) しだい. 迎えてくれたら相手の家で過ごす (visit). 留守・断られたら, そのまま外にいる.
        迎えてくれても, 急に来られたことを気にすることがある (謝る理由に残る. A119). sorry: 出てきた相手に「急にごめんね」と先に謝る
        (気にされにくい. 言うほど薄れる: _drop_sorry)."""
        now = now or time.time()
        with self.lock:
            char = self.char(cid)
            cid = char["id"]
            if self.bonds.stage(cid) != "visit":
                raise ValueError("%sの家は知りません（家に行ける仲になってから）" % char.get("name", ""))
            p = self.presence.rec()
            if p.get("mode") not in ("none",) and self.presence.at(now) not in ("here", "idle"):
                raise ValueError("いまは出かけられません（%s）" % self.presence.view(now)["label"])
            self.tick(cid, now)
            st = self.state(cid)
            dt = datetime.fromtimestamp(now)
            scene = self.scene_at(char, st, dt)
            ctx = self.context(char, st, dt, scene, view=False)        # 本人がいまどうしているか
            name = char.get("name", "")
            p = st["params"]
            key, eff, door = None, {}, None
            hx = self.circle.plan_at(char, st, now)          # 家に人を呼んでいる最中 (A85): 鉢合わせ (帰ってもらう / 門前払い)
            hv = None
            if hx and hx.get("home") and not hx.get("met") and not scene["asleep"]:
                hv = self.visitmark.meet_her(char, st, hx, now, shared=False)
            if hv and hv[0] == "away":
                text, door = hv[1], "refused"
            elif hv:
                key, eff, text = "drop.yes", {"loneliness": -8, "mood": 2, "affection": 1}, hv[1]
            elif scene["away"] or ctx["outing"]:
                text, door = "（%sの家を訪ねたが、留守のようだった）" % name, "absent"
            elif scene["asleep"]:
                text, door = "（%sの家のインターホンを鳴らしたが、出てこなかった。寝ているのかもしれない）" % name, "asleep"
            elif scene["busy"] and random.random() < 0.6:
                text, door = "（%sの家のインターホンを鳴らしたが、出てこなかった）" % name, "no_answer"
            else:
                ph = ctx.get("phase")
                sk = self._drop_sorry(char, st, now) if sorry else 0.0
                pw = 0.35 + 0.08 * sk + (p.get("affection", 50) - 50) / 100.0 + (p.get("trust", 50) - 50) / 150.0 \
                    + (p.get("mood", 50) - 50) / 150.0 + float(self.traits(char).get("caution", 0)) / 40.0 \
                    - (0.3 if ph in ("night", "midnight", "dawn") else 0.0) - (0.2 if scene["busy"] else 0.0) \
                    + self.athome.drop_bonus(cid, st, now)          # 家に上がる慣れ (一度も上がったことがなければ −)
                if random.random() < max(0.05, min(0.9, pw)):
                    key, eff = "drop.yes", {"loneliness": -8, "mood": 2, "affection": 1}
                else:
                    key, eff, door = "drop.no", {"mood": -2 * (1 - sk), "trust": -1}, "refused"
                    self.athome.refused(cid, ph in ("night", "midnight", "dawn"), now)
                text = self.persona_text(char, key) or places_mod.LINES[key]
                if sorry:
                    text = "（出てきた%sに、急に来てごめん、と先に謝った）\n" % name + text
            if key:
                eff, _ = self.bonds.realize(char, st, eff, "_drop_in", now)
                self.bonds.touch(st, now)
                st["last_interaction"] = now
            deltas = self.apply_effects(st, self.trait_effects(char, eff)) if eff else {}
            if key == "drop.no":
                self.life.add_reason(st, "player", "bad", "%sが約束もなしに家に来た" % self.pronouns(char)[2], now, told=True,
                                     delta=deltas.get("mood", 0), action="_drop_in")
            elif key == "drop.yes" and not hv:
                deltas.update(self._drop_mind(char, st, ctx, scene, now, sk))
            e = self.note_entry(char, st, now, "_drop_in", "家を訪ねた", "🚪", text, deltas)
            self.save_state(cid)
            if key == "drop.yes":               # 迎えてくれた: 相手の家で過ごす (暮らしぶりが見える)
                e["text"] += "\n" + places_mod.home_glimpse(self, char, st)
                self.save_log(cid)
                self.bonds.start(cid, "visit", now)
                self.presence.touch(now)
                self.solo.note("visit", "%sの家を訪ねた" % name, now)
                return {"started": "visit", "label": "%sの家" % name, "act": {"entry": e, "job": None, "llm_error": None}}
            # 留守・出てこない・断られた: 玄関先にいる (外出中). 結果は外出の画面に残す (閉じるまで. 残件 F17:
            # 以前はトーストだけで「街」に置かれ, 見逃すと着いても何も起こらなかったように見えた). 次は 帰る・ほかへ・メッセージ
            self.presence.declare("out", now)
            pr = self.presence.rec()
            pr["solo"] = {"kind": "out", "skill": None, "t": now,
                          "door": {"cid": cid, "name": name, "kind": door, "text": e["text"], "t": now, "seen": False}}
            pr["place"] = "home:" + cid
            self.presence.save()
            self.solo.note("out", text.strip("（）"), now)
            return {"started": "out", "label": "外出中", "act": {"entry": e, "job": None, "llm_error": None}, "text": text}

    def _drop_sorry(self, char, st, now):
        """「急にごめんね」の効き (0〜0.6): 言うほど薄れる (同じことの繰り返しの飽き bonds.tire と同じ形. 間を空ければ戻る)."""
        return 0.6 * 0.5 ** self.bonds.tire(char, st, "_drop_sorry", now, add=True)

    def drop_mind_odds(self, char, st, ctx, scene, now, sk=0.0):
        """急に訪ねたのを気にする見込み (0〜0.9) と, 夜か・上がる慣れ."""
        from . import traitvar
        p = st["params"]
        night = ctx.get("phase") in ("night", "midnight", "dawn")
        fam = self.athome.fam(char["id"], st, now)[0]
        m = 0.25 + (0.35 if night else 0.0) + (0.2 if scene.get("busy") else 0.0) \
            + float(self.traits(char).get("manners", 0) or 0) / 30.0 - 0.35 * fam - (p.get("affection", 50) - 50) / 150.0 \
            + 0.15 * traitvar.unit(char["id"], "drop_mind")
        return max(0.0, min(0.9, m)) * (1 - sk), night, fam

    def _drop_mind(self, char, st, ctx, scene, now, sk=0.0):
        """約束なしに訪ねて迎えてもらえた: 急に来られたことを気にしたか (A119). 遅い時間・手が離せない・マナー重視ほど,
        上がり慣れていない・仲が浅いほど気にする. 人によって散らす (traitvar の個人のくじ). 先に謝っていれば (sk) 気にされにくい.
        気にしたら機嫌が少し下がり, 謝る理由 (約束なしに家に行った) に軽く残る. 返すのは動いた値."""
        m, night, fam = self.drop_mind_odds(char, st, ctx, scene, now, sk)
        self.trace.add("visit", "急に訪ねたのを気にしたか", char["id"], now, odds=round(m, 3), night=night, fam=round(fam, 2), sorry=round(sk, 2))
        if random.random() >= m:
            return {}
        d = self.apply_effects(st, self.trait_effects(char, {"mood": -(1.0 + 3.0 * m)}))
        self.life.add_reason(st, "player", "bad", "%sが%s約束もなしに家に来た" % (self.pronouns(char)[2], "夜遅くに、" if night else ""),
                             now, told=False, delta=d.get("mood", 0), action="_drop_in")
        return d

    def _cook_for(self, cid, opts=None):
        """そばにいる相手に「ご飯を作る」: 行動の条件を確かめて, 料理を始める (相手は待つ・手伝いを申し出る. S74).
        opts.dish: 献立 (S55. 二人ぶんの食材が要る. 味付けは opts.koi / opts.kara). 無ければ献立なし (ありあわせ).
        相手の家では, 台所を借りられたら (taste.borrow), 持ってきた食材 (カバン) で作る."""
        opts = opts or {}
        with self.lock:
            char = self.char(cid)
            cid = char["id"]
            self.tick(cid)
            st, now = self.state(cid), time.time()
            if self.call_now(now):
                raise ValueError(self.call_block(now))
            ng = self.guest_ng(self.action("cook"), cid) or self.forfeit.allows(self.action("cook"), cid, now)
            if ng:                                  # 相手の家にいる (お客の立場 / 手伝いの最中. act と同じ)
                raise ValueError(ng)
            av = self.available(char, st, datetime.fromtimestamp(now)).get("cook") or {}
            if not av.get("ok"):
                raise ValueError(av.get("why") or "今は「ご飯を作る」できません")
            theirs = self.bonds.mode(cid) == "visit"
            if not theirs and not self.body.at_home(now):
                raise ValueError("ご飯を作るのは家でします")
            if opts.get("stock"):                    # 作り置きを温めて出す (S77): 作る時間はかからない. 受け止めは作ったご飯と同じ
                if theirs:
                    raise ValueError("作り置きは家にあります")
                if self.presence.rec().get("mode") != "none" and self.presence.at(now) not in ("here", "idle"):
                    raise ValueError("いまは出せません（%s）" % self.presence.view(now)["label"])
                meal = self.body.stock_serve(opts["stock"], now, share=cid)
                self.cookby.fed_her(cid, now)       # 夕飯があなたの担当の日は, これで済み (S72)
                return self.act("cook", cid, opts={"cooked": True, "meal": meal})
            if theirs and self.presence.rec().get("mode") != "none":
                raise ValueError("いまは始められません")
            did = opts.get("dish")
            if theirs and not did:
                raise ValueError("%sの家では、献立を選んで作ります" % char.get("name", ""))
            fridge = False
            if did:
                if not any(d[0] == did for d in body_mod.DISHES):
                    raise ValueError("その献立は作れません")
                have = self.cookby.her_have(char, st, now) if theirs else None    # 相手の家: カバン + 相手の冷蔵庫 (S99)
                can = self.body.can_make(did, have, n=2, kitchen=not theirs)     # 相手の家は相手の台所 (家電は確かめない)
                if not can["ok"]:
                    raise ValueError("二人ぶん作るには%s" % can["why"])
                fridge = theirs and self.cookby.uses_fridge(did)
            pr = self.presence.rec()
            if not self.from_phone():
                pr["beat"] = pr["input"] = now
            if theirs:                               # 相手の家: まず台所を貸してもらえるか
                ok, e = self.taste.borrow(cid, now)
                if not ok:
                    return {"entry": e, "job": None, "llm_error": None, "refused": True}
            clamp = lambda v: max(-1, min(1, int(v or 0)))
            r = self.solo.cook_start(did=did, cid=cid, now=now, koi=clamp(opts.get("koi")), kara=clamp(opts.get("kara")))
            if fridge:                               # 相手の冷蔵庫の物も使った: 相手の受け止め
                self.cookby.fridge_said(char, st, now)
                self.save_state(cid)
            return {"entry": r.get("entry"), "job": None, "llm_error": None, "solo": {"text": r["text"]}}

    def note_entry(self, char, st, now, aid, name, icon, text, deltas=None):
        """画像を作らない記録 (お金のこと・家のことなど, そばで言われたひとこと). 記録を返す."""
        dt = datetime.fromtimestamp(now)
        scene = self.scene_at(char, st, dt)
        act = {"id": aid, "name": name, "icon": icon, "pos": "", "neg": ""}
        pos, neg, parts = self.build_prompt(char, st, dt, act)
        e = self._new_entry(char["id"], now, act, self.format_text(text, char, scene, dt), deltas or {}, scene, dt, pos, neg, parts)
        self.save_log(char["id"])
        return e

    def _new_entry(self, cid, now, a, text, deltas, scene, dt, pos, neg, parts):
        e = {"id": uuid.uuid4().hex[:12], "t": now, "action": a.get("id"), "action_name": a.get("name", ""),
             "icon": a.get("icon", ""), "text": text, "deltas": deltas, "scene": scene["label"],
             "location": scene["location"], "phase": self.phase_at(dt).get("label", ""),
             "pos": pos, "neg": neg, "parts": parts, "images": [], "image": None, "seed": None}
        if not self.bonds.together(cid):
            e["apart"] = True           # 離れていたときの記録 (相手がそのとき何をしていたかは, ログにも出さない)
        self.log(cid).append(e)
        return e

    def visit(self, cid=None):
        """開いたときの「おかえり」. 告げて離れていたなら, その戻り (仕事なら稼ぎも). 黙って閉じていたら一定時間で."""
        with self.lock:
            p = self.presence.rec()
            if p["mode"] in ("out", "work"):
                # 外出・仕事は画面を開いているあいだ続く. 開き直しただけ (心拍が途絶えていない) なら続き.
                # 閉じていたなら, もう outdoor.check_gap で家に帰っている
                return None
            if p["mode"] in presence_mod.AWAY_MODES or (p["mode"] == "busy" and self.presence.at(time.time() - 1) == "gone"):
                declared = True
            else:
                declared = False
        if declared:
            return self.come_back()
        live = self.bonds.living()
        if not live or self.bonds.mode(live) != "home":     # 「おかえり」は家にいる同居相手だけ
            return None
        char = self.chars[live]
        with self.lock:
            self.tick(live)
            st = self.state(live)
            absent = (time.time() - st.get("last_interaction", time.time())) / 3600.0
        # 黙って画面を閉じた (gone) ことへの罰 (機嫌・信頼・好感度の目減り・「急にいなくなるから…」) は, 11/29 になくした.
        # 閉じている間はオフラインでふだんどおり暮らしている. 長く空けたときの「久しぶり」はそのまま (空けた時間しだい)
        if absent < float(self.world.get("absent_greet_hours", 3)):
            return None
        try:
            self.action("_return")
        except KeyError:
            return None
        return self.act("_return", char["id"])

    # ------------------------------------------------------------------ generation
    PART_KEYS = ("src", "pos", "neg", "key", "pose", "ov", "items")

    def snapshot(self, cid=None, pos=None, neg=None, seed=None, entry_id=None, parts=None):
        """手動生成. entry_id 指定ならその記録で描き直して置き換える (離れている相手の写メでも. 前の絵は記録に残る),
        無ければ現在の様子を新規記録. parts (🧩 で直した層): 記録の層も書き換える (開き直したとき, 描いた文の層が出るように)."""
        with self.lock:
            if entry_id:
                cid, e = self.log_entry(entry_id, cid)
                if not e:
                    raise KeyError("記録が見つかりません")
            else:
                cid = self.target(cid)
                if not cid:
                    raise ValueError("いまはそばに誰もいません（画像は、そばにいる人の様子だけを撮ります）")
                char = self.chars[cid]
                self.tick(cid)
                st = self.state(cid)
                now = time.time()
                dt = datetime.fromtimestamp(now)
                p2, n2, parts = self.build_prompt(char, st, dt)
                e = self._new_entry(cid, now, {"id": "_snapshot", "name": "スナップ", "icon": "📷"}, "",
                                    {}, self.scene_at(char, st, dt), dt, p2, n2, parts)
                if pos is None and neg is None and seed in (None, "", -1):
                    # 📷 スナップ (プロンプト・シードの指定なし): 行動の絵と同じく「画像の出し方」の設定に従う
                    # (既存があればすぐ出し, 裏で描いた分に切り替えるかは images.swap_after_gen. F23)
                    job = self._present_image(cid, e)
                    self.save_log(cid)
                    return {"entry": e, "job": job}
            if pos is not None:
                e["pos"] = pos
            if neg is not None:
                e["neg"] = neg
            if isinstance(parts, list):
                e["parts"] = [{k: p[k] for k in self.PART_KEYS if k in p} for p in parts if isinstance(p, dict) and p.get("src")]
            job = self.enqueue(cid, e["id"], e["pos"], e["neg"], seed)
            e["job"] = job
            self.save_log(cid)
            return {"entry": e, "job": job}

    STAGE_LABEL = {"queued": "前のジョブ待ち", "prepare": "準備中", "submit": "ComfyUI へ送信中",
                   "comfy_queued": "ComfyUI のキュー待ち", "comfy_running": "ComfyUI で生成中",
                   "download": "画像を取得中", "done": "完了", "error": "失敗", "cancelled": "取り消し"}

    def jlog(self, j, msg, level="info"):
        """ジョブの経過を記録 (ジョブ内 / コンソール / data/server.log)."""
        now = time.time()
        j.setdefault("events", []).append({"t": now, "msg": msg, "level": level})
        del j["events"][:-40]
        line = "%s [%s] job %s (%s): %s" % (datetime.fromtimestamp(now).strftime("%m-%d %H:%M:%S"),
                                            level.upper(), j["id"][:6], j.get("action", ""), msg)
        self.logq.put(line)

    def _log_writer(self):
        # コンソールへの出力は別スレッドで行う (Windows のコンソールで範囲選択中は
        # 書き込みがブロックされるため, 生成ワーカーが道連れで止まらないように)
        while True:
            line = self.logq.get()
            try:
                with open(store.dpath("server.log"), "a", encoding="utf-8") as f:
                    f.write(line + "\n")
            except OSError:
                pass
            try:
                print(line, flush=True)
            except Exception:  # noqa: BLE001
                pass

    def _set_stage(self, j, stage, msg=None, level="info", **extra):
        j["stage"], j["stage_at"] = stage, time.time()
        if stage in ("done", "error", "cancelled"):
            j["finished"] = j["stage_at"]
        j.update({k: v for k, v in extra.items() if k != "quiet"})
        if msg and not extra.get("quiet"):
            self.jlog(j, msg, level)

    def enqueue(self, cid, eid, pos, neg, seed=None, kind="entry", bg=False):
        """生成ジョブを積む. kind: entry = ログ項目の画像 / icon = 顔だけのアイコン (できたら定義に固定).
        bg: 既存の画像をすぐ出したうえで, 裏で描くもの. 描き終わっても, 設定 images.swap_after_gen が無ければ
        出している画像は切り替えない (描いた画像は保存され, ギャラリーと次からの「すぐ表示」の候補に入る)."""
        jid = uuid.uuid4().hex
        if seed in (None, "", -1):
            seed = random.randint(0, 2 ** 32 - 1)
        e = (self.find_entry(cid, eid) if eid and kind == "entry" else None) or {}
        j = {"id": jid, "kind": kind, "status": "queued", "stage": "queued", "cid": cid, "entry": eid, "wid": store.WORLD,
             "action": {"icon": "顔アイコン", "icon_person": "顔アイコン", "sample": "服のサンプル", "trial": "試し描き"}.get(kind) or e.get("action_name", ""), "pos": pos, "neg": neg, "seed": int(seed),
             "created": time.time(), "error": None, "image": None, "prompt_id": None, "queue_pos": None,
             "cancel": False, "events": [], "bg": bool(bg)}
        self.jobs[jid] = j
        self.jlog(j, "受付 (アプリ内の待ち %d 件)" % (self.jobq.qsize()))
        self._ensure_worker()
        self.jobq.put(jid)
        # 古い完了済みジョブを掃除
        done = [x for x in self.jobs.values() if x["status"] in ("done", "error", "cancelled")]
        for x in sorted(done, key=lambda x: x["created"])[:-100]:
            self.jobs.pop(x["id"], None)
        return jid

    def _ensure_worker(self):
        t = getattr(self, "_worker_thread", None)
        if t is None or not t.is_alive():
            if t is not None:
                self.logq.put("%s [ERROR] 生成ワーカーが停止していたため再起動" % datetime.now().strftime("%m-%d %H:%M:%S"))
            self.worker = {"current": None, "since": time.time(), "restarts": getattr(self, "worker", {}).get("restarts", -1) + 1}
            self._worker_thread = threading.Thread(target=self._worker, daemon=True, name="gen-worker")
            self._worker_thread.start()

    def job_view(self, jid, detail=False):
        j = self.jobs.get(jid)
        if not j:
            return {"id": jid, "status": "unknown", "error": "サーバにこのジョブがありません（サーバ再起動など）"}
        now = j.get("finished") or time.time()
        ahead = sum(1 for x in self.jobs.values() if x["status"] == "queued" and x["created"] < j["created"])
        keys = ("id", "kind", "status", "stage", "cid", "entry", "action", "seed", "error", "image", "created",
                "prompt_id", "queue_pos", "shown")
        out = {k: j.get(k) for k in keys}
        out["stage_label"] = self.STAGE_LABEL.get(j.get("stage"), j.get("stage"))
        out["ahead"] = ahead
        out["elapsed"] = round(now - j.get("started", j["created"]), 1)
        out["waited"] = round(now - j["created"], 1)
        out["stage_elapsed"] = round(now - j.get("stage_at", j["created"]), 1)
        ev = j.get("events") or []
        out["last_event"] = ev[-1]["msg"] if ev else ""
        if detail:
            out["events"] = ev
        return out

    def jobs_view(self):
        t = getattr(self, "_worker_thread", None)
        w = dict(getattr(self, "worker", {}))
        w["alive"] = bool(t and t.is_alive())
        cur = self.jobs.get(w.get("current") or "")
        w["current_action"] = cur.get("action") if cur else None
        w["busy_for"] = round(time.time() - w.get("since", time.time()), 1)
        jobs = sorted(self.jobs.values(), key=lambda x: x["created"], reverse=True)[:30]
        c = self.settings.get("comfy") or {}
        return {"worker": w, "comfy_url": comfy.base_url(c), "use_proxy": bool(c.get("use_proxy")),
                "queue_len": self.jobq.qsize(), "jobs": [self.job_view(x["id"], detail=True) for x in jobs]}

    def cancel_job(self, jid=None, all_pending=False):
        n = 0
        for j in list(self.jobs.values()):
            if (all_pending or j["id"] == jid) and j["status"] in ("queued", "running"):
                j["cancel"] = True
                if j["status"] == "queued":
                    j["status"] = "cancelled"
                    self._set_stage(j, "cancelled", "取り消し（実行前）")
                    self._clear_entry_job(j, None)
                else:
                    self.jlog(j, "取り消し要求")
                n += 1
        return {"cancelled": n}

    def _job_entry(self, j, fn):
        """ジョブの元になったログ項目を fn(e) で書き換えて保存する.
        生成中にワールドを切り替えていたら, 元のワールドのログファイルを直接直す."""
        with self.lock:
            if j.get("wid", store.WORLD) == store.WORLD:
                e = self.find_entry(j["cid"], j["entry"])
                if e and fn(e) is not False:
                    self.save_log(j["cid"])
                return
            f = store.dpath("worlds", j["wid"], "log", j["cid"] + ".json")
            log = store.load(f, [])
            e = next((x for x in reversed(log) if x.get("id") == j["entry"]), None)
            if e and fn(e) is not False:
                store.save(f, log)

    def _clear_entry_job(self, j, error):
        if j.get("kind") in ("icon", "sample", "icon_person", "trial"):
            return
        def fn(e):
            if e.get("job") != j["id"]:
                return False
            e.pop("job", None)
            if error:
                e["error"] = error
        self._job_entry(j, fn)

    def _worker(self):
        while True:
            jid = self.jobq.get()
            j = self.jobs.get(jid)
            if not j or j["status"] != "queued":
                continue
            self.worker.update(current=jid, since=time.time())
            j["status"], j["started"] = "running", time.time()
            self._set_stage(j, "prepare", "処理開始（待ち %.1f 秒）" % (j["started"] - j["created"]))
            try:
                c = dict(self.settings.get("comfy") or {})
                if j.get("kind") == "icon":
                    # 顔のアイコンは丸く切り抜いて出すので, 縦長だと頭や顎が見切れる. 同じくらいの画素数の正方形で作る
                    side = int(round((int(c.get("width", 832)) * int(c.get("height", 1216))) ** 0.5 / 64.0)) * 64
                    c["width"] = c["height"] = side
                custom = None
                if c.get("workflow_mode") == "custom":
                    custom = store.load(store.dpath("workflow.json"))
                    if not custom:
                        raise RuntimeError("カスタムワークフローが未登録です")
                data, ext = comfy.generate(
                    c, j["pos"], j["neg"], j["seed"], custom,
                    report=lambda stage, msg, **kw: self._set_stage(j, stage, msg, **kw),
                    cancelled=lambda: j["cancel"])
                if j.get("kind") == "trial":          # 試し描き: 残さない. 直近の数枚だけメモリに
                    tr = self.__dict__.setdefault("trials", {})
                    tr[jid] = (data, ext)
                    for old in list(tr)[:-self.TRIAL_KEEP]:
                        tr.pop(old, None)
                    j["image"], j["status"] = "trial:" + jid, "done"
                    self._set_stage(j, "done", "完了 試し描き（保存しない. %.1f 秒）" % (time.time() - j["started"]))
                    continue
                rel = "%s/%s_%s.%s" % (j["cid"], datetime.now().strftime("%Y%m%d_%H%M%S"), jid[:6], ext)
                full = store.dpath("images", *rel.split("/"))
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "wb") as f:
                    f.write(data)
                with self.lock:
                    self.img_index.setdefault(self.prompt_key(j["pos"], j["neg"]), []).append(
                        {"path": rel, "seed": j["seed"], "t": time.time()})
                    store.save(store.dpath("images", "index.json"), self.img_index)
                if j.get("kind") in ("icon", "sample", "icon_person"):
                    if j["kind"] == "icon":
                        self._set_icon(j, rel)
                    elif j["kind"] == "icon_person":
                        self._set_person_icon(j, rel)
                    else:
                        with self.lock:
                            self.wardrobe.set_sample(j["entry"], rel)
                    j["image"], j["status"] = rel, "done"
                    self._set_stage(j, "done", "完了 %s（%.1f 秒）" % (rel, time.time() - j["started"]))
                    continue

                swap = not j.get("bg") or bool((self.settings.get("images") or {}).get("swap_after_gen"))
                j["shown"] = True

                def put(e):
                    if swap or not e.get("image"):
                        e["image"], e["seed"], e["reused"] = rel, j["seed"], False
                    else:
                        j["shown"] = False          # 裏で描いた分: 出している画像はそのまま (設定で切り替えるようにできる)
                    e.pop("error", None)
                    e.setdefault("images", []).append({"path": rel, "seed": j["seed"], "pos": j["pos"],
                                                       "neg": j["neg"], "t": time.time()})
                    e.pop("job", None)
                self._job_entry(j, put)
                j["image"], j["status"] = rel, "done"
                self._set_stage(j, "done", "完了 %s（%.1f 秒）" % (rel, time.time() - j["started"]))
            except comfy.Cancelled:
                j["status"] = "cancelled"
                self._set_stage(j, "cancelled", "取り消し（ComfyUI 側も中断を要求）")
                self._clear_entry_job(j, None)
            except Exception as ex:  # noqa: BLE001 - どんな失敗でもワーカーは止めない
                j["error"], j["status"] = str(ex), "error"
                self._set_stage(j, "error", "失敗: %s" % ex, level="error")
                self.trace.error("生成ワーカー job %s" % j.get("id", "")[:8], "%s: %s" % (type(ex).__name__, ex),
                                 tb=traceback.format_exc().rstrip(), cid=None, stage=j.get("stage"))
                self._clear_entry_job(j, str(ex))
            finally:
                self.worker.update(current=None, since=time.time())

    # ------------------------------------------------------------------ views
    def state_view(self, cid=None, beat=False, idle=None):
        """画面の 1 回の更新. あなたが中心: あなたの在席・一人の時間・お金・持ち物・スマホ, いまそばにいる人たち (company),
        「誰かと」の相手 (target. cid がそばにいればその人) の様子 (with), あなたの 1 本の時系列のログ.
        誰もそばにいなければ target / with は None."""
        replies = self.deliver_due()
        # 画面を閉じていた (心拍が途絶えた) なら, 外出はその時点で終わっていた: 家で静かに過ごしていた
        # (約束の場所にいたかどうかは, 家に帰ったあとで見る)
        gap = self.outdoor.check_gap() if beat else None
        appoint_events = self.appoint.live()            # 約束 (着いた・会えた・遅刻・すっぽかし・キャンセル・相手からの誘い)
        if beat:
            appoint_events += self.planner.live()       # 予定の時刻になった (画面を開いている間は知らせるだけで, 何もしない)
        with self.lock:
            now = time.time()
            for oid in self.bonds.company() or ([self.settings.get("active_character")] if self.settings.get("active_character") in self.chars else []):
                self.tick(oid, now)         # 先に, 心拍が途絶えていた間を「いない」として進める
            if beat:
                self.presence.beat(time.time(), idle)
            arrival = self.geo.tick() if beat else None             # 移動していて着いた (行き先 / 家)
            closed = self.outdoor.closing() if beat else None       # いる行き先が閉まったら出される
            free_left = self.freetable.check(now)        # フリー卓に着いたまま店を離れた (話しかけられた・約束で動いた など): ラス扱いで抜けた
            street_auto = self.street.live()                 # 声をかけられたまま返事をしなかった: 無難な対応に
            street = self.outdoor.live() if beat else None     # 外出中の偶然の出会い (心拍のたびに)
            shop_done = self.solo.shop_tick() if beat else None  # 店にいて品を選び終えた: その場で買い物が済む
            cook_done = self.solo.cook_tick() if beat else None  # 料理が出来上がった・食べ終えた (S74)
            dine_done = self.dine.tick() if beat else []        # 店で: 席に着いた・料理が来た・食べ終えた・店を出た (S75)
            meal_done = self.body.meal_tick() if beat else None  # 食べ終えた (家・相手の家・出先のどこでも)
            if beat:
                self.body.gut_tick(now)                     # 傷んだものを食べて数時間: お腹を壊す
            workplace = self.knowsched.at_workplace() if beat else []   # 行き先で, 知り合いが店員として働いていた
            now = time.time()
            company = self.bonds.company(now)
            if beat:
                # そばにいる人は話しかけてくる. 離れている連絡先の人も, それぞれ自分の予定どおりに過ごしていて,
                # ときどきメッセージを送ってくる (「誰かと」で選んでいる相手に限らない)
                for oid in list(self.chars):
                    if oid not in company and self.bonds.stage(oid) == "known":
                        continue
                    self.tick(oid, now)
                    ost = self.state(oid)
                    if self.presence.live(self.chars[oid], ost, now):
                        self.save_state(oid)
                    nr = ost.pop("call_no_reply", None)         # 以前の版の「わかった」の待ち (いまは chat.later に置く)
                    if nr:
                        self.chat.later(oid, "her", self.phonetalk.line(self.chars[oid], "phone.ring_ask_no"), nr["at"], now, kind="call_ask_no")
                        self.save_state(oid)
                    self.chat.due(oid, now)                     # 先の時刻に届くメッセージ (不在着信のあと・水やりのお礼など. そばにいても届く)
                    if oid not in company and (ost.get("call_ask") or ost.get("call_back") or ost.get("call_promise")):     # 電話していい？のあと・またかけるね (core/ring.py)
                        self.ring.live(self.chars[oid], ost, now)
                        self.save_state(oid)
                    if oid in company and self.posing.live(self.chars[oid], ost, now):
                        self.save_state(oid)
                    elif oid not in company and self.showoff.photo_live(self.chars[oid], ost, now):     # 離れていて写メ (A44 段 2)
                        self.save_state(oid)
                    if oid in company:
                        self.parting.cut_live(self.chars[oid], ost, now)     # 相手から早めに帰ると言い出す (A41・S34)
                        self.parting.end_live(self.chars[oid], ost, now)     # お出かけの時間が近い: 「そろそろ帰る？」
                        self.aim.drift(self.chars[oid], ost, now)            # いられる時間のつもりが揺れる (A71)
            company = self.bonds.company(now)
            tid = self.target(cid)
            dt = datetime.fromtimestamp(now)
            phase = self.phase_at(dt)
            log, log_total = self.timeline(limit=LOG_KEEP_IN_VIEW)
            pending = [self.job_view(j["id"]) for j in self.jobs.values()
                       if j.get("wid") == store.WORLD and j["status"] in ("queued", "running")]
            autos = [self.state(c).get("last_auto") for c in company if self.state(c).get("last_auto")]
            out = {
                "now": now, "phase": {"id": phase.get("id"), "label": phase.get("label", "")},
                "company": [self._company_item(c) for c in company], "target": tid,
                "with": self.person_view(tid, dt) if tid else None,
                "you": dict(self.life.player_view(), care=round(self.life.skill_soft("care"), 2)), "earn": self.earn.view(now), "kakeibo": self.kakeibo.view(now), "meal": self.body.view(now),
                "log": log, "log_total": log_total, "jobs": pending,
                "solo": self.solo.view(), "free": self.freetable.view(now), "free_left": free_left, "home": self.home.view(), "replies": replies, "outdoor": self.outdoor.view(), "gap": gap,
                "street": street, "items": self.items.view(), "shop_done": shop_done, "cook_done": cook_done, "dine_done": dine_done, "dine": self.dine.view(now), "meal_done": meal_done, "meal_now": self.body.meal_view(now), "arrival": arrival, "workplace": workplace,
                "appoints": self.appoint.view(), "appoint_events": appoint_events, "closed": closed, "plan": self.planner.view(now),
                "side_job": self.task_ready(now), "task_active": self.task_active(),
                "task_paused": bool(self.task_active()) and not self.task_running(), "blocked": self.blocked_view(), "on_call": self.call_view(now), "on_face": self.face_view(now), "on_intim": self.intim_view(now), "intim_ended": self.intimscene.last_end(), "ring": self.ring.view(now),
                "street_pending": self.street.view(), "street_join": self.street.join_view(), "street_auto": street_auto,
                "offline_report": self.offline.report(),
                "chat_unread": self.chat.unread_total(), "contacts": self._contacts_view(), "topics": self.topics.view(cid),
                "picks": {"apology": "quiz", "thanks": "quiz",          # 謝る・お礼は記憶の問い (別の窓. core/memquiz.py)
                          "consult": [{"id": k, "label": w} for k, w, _ in msgpick_mod.CONSULT],
                          "movie_genre": [{"id": "", "label": "おまかせ"}] + [{"id": g[0], "label": g[1]} for g in topics_mod.MOVIE_GENRES],
                          "intim_tease": [{"id": k["id"], "label": k["label"]} for k in self.intimacy.tease_kinds().values()] if self.intimacy.on() else [],
                          "tell_plan": self.rivalview.options(tid, now) if tid else {"people": [], "whats": []},
                          "confess_met": self.rivalview.options(tid, now, past=True) if tid else {"people": [], "whats": []},
                          "peer": self.peers.options(tid) if tid else []},     # 〇〇のこと、どう思う？ (A76)     # 誰と・何をしに (A75)
                "memos_today": [m["text"] for m in self.anniv.memos_on(datetime.fromtimestamp(now).date())],
                "chores": self.chores.view(), "chores_slack": self.chores.pending(), "quarrel": self.quarrel.pending(), "money_talk": self.moneytalk.pending(), "ac_talk": self.aircon.pending(), "amb_talk": self.ambience.pending(), "tv": self.tv.view(now),
                "bonds": self.bonds.list_view(), "encounter": self.encounters.view(), "people": self.people_view(now),
                "presence": self.presence.view(now),
                "approaches": [x for x in (self._approach_item(c) for c in self.chars) if x],
                "auto": max(autos, key=lambda x: x["t"]) if autos else None,
            }
            return out

    def cut_label(self, st, now):
        """「切り上げる」で終えられる一時的な過ごし方の最中なら, その名前 (ゲーム中・映画鑑賞中 など). でなければ None.
        コマンドの override (お出かけでないもの) で始めたものだけ."""
        ov = st.get("override") or {}
        if ov.get("outing") or ov.get("until", 0) <= now or not ov.get("from_action"):
            return None
        try:
            ap = self.action(ov["from_action"]).get("override") or {}
        except KeyError:
            return None
        if not ap or ap.get("outing"):
            return None
        return ov.get("label") or ap.get("label") or None

    def _guest_override(self, aid, now):
        """あなたの家に遊びに来ている間の, 相手の一時シーン (帰るまで)."""
        return {"activity": "guest", "label": "あなたの家に遊びに来ている", "location": "あなたの家",
                "until": (self.bonds.with_rec() or {}).get("until", now + 3 * 3600), "from_action": aid,
                "outfit": "@outing",          # 出かけてきた服のまま (着替えは持ってきていない)
                "pos": "", "neg": "", "pkey": "scene.guest_home"}

    def _outing_travel(self, cid, ov, pl, now, how=None):
        """お出かけの移動: いまいる場所から行き先まで (同居相手となら, 帰りの移動も一緒). お出かけの時間はその分のびる.
        移動中は ov["arr"] まで / ov["leave"] から. 運賃はあなたの分 (相手の分は相手の財布から). ナレーションを返す."""
        frm = self.geo.where(now)
        if frm == pl or geo_mod.INSTANT:
            return None
        try:
            go = self.geo.leg(frm, pl, how, now, pair=True)        # 二人で: 自転車は使わない (F13. 自転車は置いた所に残る)
            self.geo.used(go, pl)
            # 帰りも一緒: 同居相手とはあなたの家へ. 泊まることになっている家から出たなら, その家へ (家へ寄る移動そのものは除く)
            home = places_mod.HOME_ME if self.bonds.mode(cid) == "home" else \
                None if pl == places_mod.HOME_ME or str(pl).startswith("home:") else self.bonds.stay_home(cid, now)
            back = self.geo.leg(pl, home, go["how"] if go["how"] == "car" else None, now, rand=False, pair=True) if home else None
            if back:
                self.geo.used(back, home)
        except ValueError:
            return None
        dur = max(0.0, ov["until"] - now)                  # 現地で過ごす長さ (デート)
        if back and back.get("legs"):                    # 帰りの電車・バスは, 帰る時刻の時刻表で
            try:
                back = self.geo.leg(pl, home, None, now + go["min"] * 60 + dur, rand=False, pair=True)
            except ValueError:
                pass
        ov["arr"] = now + go["min"] * 60
        ov["until"] += (go["min"] + (back["min"] if back else 0)) * 60
        ov["how"] = go["how"]
        # 一緒の移動 (行き・帰り) を, 一人の移動と同じ形で (経路の区間. 地図の現在地・区間の表示. core/geo.py)
        ov["trips"] = [self._trip(frm, pl, go, now, "go")]
        if back:
            ov["leave"] = ov["until"] - back["min"] * 60
            ov["trips"].append(self._trip(pl, home, back, ov["leave"], "home"))
        fare = go["fare"] + (back["fare"] if back else 0)
        if fare:
            self.life.move(None, dp=-fare, cat="transport", note="交通費（%s）" % self.places.label(pl))
            hm = self.life.her_money(self.state(cid))
            hm["a"] = max(0, hm["a"] - fare)
        # あなたの疲れ: 一人の移動と同じ (歩いた・こいだ区間の分. 帰りの移動の分も, ここで)
        for lg, a, b in ((go, frm, pl), (back, pl, home)):
            if lg:
                ex, tired = self.geo.body_cost(lg, a, b, now)
                self.body.add_exercise(ex)
                self.life.tire(tired)
        return "（%sまで%sで%d分ほど%s）" % (self.places.label(pl), geo_mod.HOW_LABEL.get(go["how"], ""), round(go["min"]),
                                     "・%s円" % format(fare, ",") if fare else "")

    def _trip(self, frm, to, lg, t0, direction):
        """一緒の移動 1 回の記録 (geo の travel と同じ形). 経路の区間は, 出る時刻にそろえる."""
        legs = [dict(x) for x in lg.get("legs") or []]
        if legs and legs[0]["t0"] != t0:
            d = t0 - legs[0]["t0"]
            for x in legs:
                x["t0"] += d
                x["t1"] += d
        tr = {"from": frm, "to": to, "how": lg["how"], "t0": t0, "arr": t0 + lg["min"] * 60, "fare": lg.get("fare", 0),
              "dir": direction, "note": lg.get("note", "")}
        if legs:
            tr["legs"] = legs
        tr["segs"] = self.geo.segs(lg, frm, to)
        return tr

    # 移動の区間の絵の文は組み込みの絵のプロンプト trip.<区間> (A88 段 c)。歩く・走るは同じ文
    TRIP_KEYS = {"walk": "trip.walk", "run": "trip.walk", "wait": "trip.wait", "ride": "trip.ride",
                 "stand": "trip.stand", "bike": "trip.bike", "car": "trip.car", "taxi": "trip.taxi"}

    # ------------------------------------------------------------------ 一緒に次の場所へ
    MOVE_ORDER = ("eat_out", "cafe", "aquarium", "amusement", "jansou", "beach", "hiking", "shopping", "walk", "date", "picnic", "stargazing")
    MOVE_NO = {"tired": "今日はもう疲れちゃった……。そろそろ帰らない？", "late": "もう遅いし、今日はここまでにしない？",
               "no": "今日はここでもう少しゆっくりしたいな",
               "keep": "せっかくもう向かってるんだし、このまま行こうよ",
               "fickle": "また変えるの？ 今日はさっき決めたところにしようよ"}

    # 一緒に出かけた先で過ごしている間の, あなたの疲れ (1 時間あたり). 一人で同じところにいるときと同じ (core/solo.py の行き先ですること):
    # 歩き回る (散歩・見て回る) は 2 × 場所の疲れやすさ, 買い物は 2, 食べる・そのほかは 1, カフェで座っているのは 0.5
    JOINT_TIRE = {"walk": 2.0, "see": 2.0, "shop": 2.0, "eat": 1.0, "tea": 0.5}
    JOINT_REST = 2.0          # 相手の家にいる / 相手を招いている間の回復 (1 時間あたり. 出歩きはしないが, 気を張っている)
    # 一緒に出かけた先で過ごしている間の, 相手の体力 (1 時間あたり. S41). あなたの疲れ (JOINT_TIRE) と同じ「そこですること」の表で向きをそろえる:
    # 座っている (カフェ・食事) は減らない・少し戻る. 歩き回る (散歩・見て回る) は場所の疲れやすさで速く減る.
    # ふだんの減り (params の rate) とお出かけの行動の効き目 (override.effects) の代わり. 移動の間は, ふだんどおり
    WITH_ENERGY = {"walk": -6.0, "see": -5.0, "shop": -5.0, "eat": 0.0, "tea": 2.0}
    REST_MIN = 30             # 出先で「ひと休みする」の長さ (分)
    REST_ENERGY = 8.0         # ひと休みの間の, 相手の体力の戻り (1 時間あたり. 30 分で 4)

    @staticmethod
    def resting(ov, t):
        """お出かけの記録 ov で, 時刻 t にその場でひと休みしているか."""
        r = (ov or {}).get("rest") or []
        return len(r) == 2 and r[0] <= t < r[1]

    def with_energy(self, cid, t):
        """時刻 t に一緒に出かけた先で過ごしている相手 cid の, 体力の 1 時間あたりの動き. 移動中・出かけていなければ None (ふだんどおり)."""
        ocid, ov = self.outing_now(t)
        if ocid != cid or not ov or ov.get("arr", 0) > t or t >= ov.get("leave", ov["until"]):
            return None
        if self.resting(ov, t):
            return self.REST_ENERGY
        pl = ov.get("place")
        kind = places_mod.main_do(pl) if pl in places_mod.PLACES else "walk"
        rate = self.WITH_ENERGY.get(kind, -3.0)
        if kind in ("walk", "see"):
            rate *= places_mod.effort(pl)
        return rate

    def with_load(self, t):
        """時刻 t に, 誰かと一緒にいることで, あなたの体力の動きが変わるか.
        ("tire", 1 時間に減る量): 一緒に出かけた先で過ごしている (回復しない). 一緒の移動の間は ("tire", 0) (疲れは出るときに済ませた)
        ("rest", 1 時間に戻る量): 相手の家にいる / 相手を招いている. どちらでもなければ None."""
        cid, ov = self.outing_now(t)
        if ov:
            if ov.get("arr", 0) > t or t >= ov.get("leave", ov["until"]) or self.resting(ov, t):
                return ("tire", 0.0)          # 移動の間 (出るときに済ませた) / その場でひと休みしている間は, 疲れない
            pl = ov.get("place")
            kind = places_mod.main_do(pl) if pl in places_mod.PLACES else "walk"
            rate = self.JOINT_TIRE.get(kind, 1.0)
            if kind in ("walk", "see"):
                rate *= places_mod.effort(pl)
            return ("tire", rate)
        if (self.bonds.with_rec() or {}).get("mode") in ("visit", "guest"):
            return ("rest", self.JOINT_REST)
        return None

    REST_AGAIN = 2 * 3600     # この間にもうひと休みしていれば, 元気なときは「さっきも休んだのに」

    def _rest_check(self, cid, st, now):
        """出先でひと休みできるか (できなければ ValueError)."""
        ocid, ov = self.outing_now(now)
        if ocid != cid:
            raise ValueError("一緒に出かけている先でだけです")
        if self.outing_moving(st, now):
            raise ValueError("移動中です（着いてから）")
        if self.resting(ov, now):
            raise ValueError("いまひと休みしているところです")

    def _rest_start(self, st, now):
        """その場で REST_MIN 分ひと休みする (お出かけの時間はのばさない. 帰りの移動が始まるまで)."""
        ov = st.get("override") or {}
        end = min(now + self.REST_MIN * 60, ov.get("leave", ov.get("until", now)))
        ov["rest"] = [now, end]
        ov["rests"] = [x for x in ov.get("rests") or [] if now - float(x) < self.REST_AGAIN] + [now]

    def noticed_tired(self, char, st):
        """疲れているときにあなたから帰ろうと言った: 気づいてもらえたと受け取るか (性格と仲しだい. 確実ではない)."""
        p = st["params"]
        if p.get("energy", 60) >= 35:
            return False
        pr = 0.25 + (p.get("affection", 50) - 50) / 100.0 + 0.2 * self.attach.factor(char, st, "devotion") \
            + 0.1 * (float(self.traits(char).get("approach", 1.0)) - 1.0)
        return random.random() < max(0.1, min(0.75, pr))

    def taxi_quote(self, cid, now):
        """出先から, 相手を家までタクシーで帰す (同居なら二人であなたの家へ). {to, fare, min}. 呼べなければ ValueError."""
        ocid, ov = self.outing_now(now)
        if ocid != cid:
            raise ValueError("一緒に出かけている先でだけです")
        if self.outing_moving(self.state(cid), now):
            raise ValueError("移動中です（着いてから）")
        # 同居 / 泊まる約束: 二人で, 帰る家へ. そうでなければ, 相手だけ相手の家へ (あなたはいつもどおり一人で帰る)
        both = places_mod.HOME_ME if self.bonds.stage(cid) == "live" else self.bonds.stay_home(cid, now)
        to = both or "home:" + cid
        frm = ov.get("place") or self.geo.where(now)
        if frm == to:
            raise ValueError("もう家にいます")
        lg = self.geo.leg(frm, to, "taxi", now, rand=False, pair=True)
        return {"to": to, "fare": int(lg.get("fare") or 0), "min": lg["min"], "both": bool(both)}

    def _taxi_pay(self, cid, st, q, now):
        """タクシー代を払う (あなた持ち). 同居相手と帰る予定だった帰りの運賃は, 二人に戻る. ナレーションを返す."""
        ov = st.get("override") or {}
        back = sum(int(t.get("fare") or 0) for t in ov.get("trips") or [] if t.get("dir") == "home" and t["t0"] > now)
        self.life.move(None, dp=-q["fare"] + back, cat="transport", note="タクシー代（%sまで）" % self.places.label(q["to"]))
        if back:
            hm = self.life.her_money(st)
            hm["a"] += back
        self.apply_effects(st, {"energy": 4})         # 歩いて・乗り継いで帰る分の疲れがない
        if q["both"]:
            return "（タクシーを呼んで、二人で%sまで%d分ほど。%s円はあなたが払った）" % (
                "家" if q["to"] == places_mod.HOME_ME else self.places.label(q["to"]), round(q["min"]), format(q["fare"], ","))
        return "（タクシーを呼んで、%sを家まで乗せていってもらうことにした。%d分ほど・%s円はあなたが払った）" % (
            self.char(cid).get("name", ""), round(q["min"]), format(q["fare"], ","))

    def outing_now(self, now=None):
        """いま一緒にお出かけしている相手 (cid) と, その上書き. 無ければ (None, None). (core/activity.py)"""
        return self.activity.outing(now)

    def _move_action(self, to, char, st):
        """行き先 to で一緒にすること (お出かけのコマンド). できるものが無ければ None."""
        ctx = self.context(char, st, datetime.now())
        for aid in self.MOVE_ORDER:
            try:
                a = self.action(aid)
            except KeyError:
                continue
            ov = a.get("override") or {}
            if to == ov.get("place") or to in (a.get("places") or []):
                if cond.check(self._when(a, ctx), ctx):
                    return aid
        return None

    def outing_move(self, to=None, how=None, aid=None):
        """一緒にお出かけしている先から, そのまま一緒に次の場所へ (帯同したまま場所を変える). 相手が応じるかは, 疲れ・時間・
        機嫌・仲しだい. 応じれば, いまいる場所から一緒に移動して, 着いたらそこで過ごす (その場所のコマンドの反応と費用)."""
        now = time.time()
        cid, ov = self.outing_now(now)
        if not cid:
            raise ValueError("いまは誰とも出かけていません")
        if how == "bike":
            raise ValueError("二人では自転車に乗れません")       # F13: 一緒の移動に自転車は使わない
        char, st = self.char(cid), self.state(cid)
        trip = self.outing_trip(st, now)          # 移動の途中なら, 行き先を変える (いまの地点から)
        if aid:                                  # コマンドから (移動の分類): 行き先はそのコマンドの場所か, 選んだ場所
            a = self.action(aid)
            ovp = a.get("override") or {}
            to = to if to in (a.get("places") or []) else ovp.get("place")
            if not ovp.get("outing") or not to:
                raise ValueError("一緒に行けるところではありません")
        if trip and trip["dir"] == "go" and to == trip["to"]:
            raise ValueError("いま%sへ向かっています" % self.places.label(to))
        if not trip and to == ov.get("place"):
            raise ValueError("いまここにいます")
        aid = aid or self._move_action(to, char, st)
        if not aid:
            raise ValueError("%sへは、いまは一緒に行けません" % self.places.label(to))
        # 誘う前に, そのコマンドの条件 (時間帯・お金など) と行き先が開いているかを見る (画面で押せないものは, 誘えない)
        a = self.action(aid)
        dt = datetime.fromtimestamp(now)
        ctx = self.context(char, st, dt)
        if not cond.check(self._when(a, ctx), ctx):
            raise ValueError(self.cond_why(self._when(a, ctx), ctx, char.get("name", "相手")) or "今は「%s」できません" % a.get("name", aid))
        o = places_mod.open_state(to, dt) if to in places_mod.PLACES else {"open": True}
        if not o["open"]:
            raise ValueError("%sは閉まっています（%s）" % (places_mod.PLACES[to]["label"], o["note"]))
        p = st["params"]
        h = datetime.fromtimestamp(now).hour
        # 何度も行き先を変える・次々に連れ回すと, うんざりされる (4 時間のうち. 移動の途中で変えるのは, 着いてから次へより重い).
        # 決めたとおりに動きたい性格 (punctual が高い) ほど嫌がる. 誘っただけでも (断られても) 数える
        log = [x for x in st.get("move_log") or [] if now - x[0] < 4 * 3600]
        n_move, n_change = len(log), sum(1 for x in log if x[1])
        fussy = 0.5 + float(self.traits(char).get("punctual", 0.7))
        fussed = (0.04 * n_move + 0.08 * n_change + (0.08 if trip else 0)) * fussy
        st["move_log"] = log + [[now, bool(trip)]]
        if a.get("intim"):
            why = None                         # ホテルに誘う (NSFW 段 4): 受けるかは誘いと同じ判定 (intimacy.pre → 反応)
        elif p.get("energy", 60) < 20:
            why = "tired"
        elif (h >= 21 or h < 5) and self.bonds.stage(cid) != "live":
            why = "late"
        else:
            # 関係 (間柄・好感度・依存度)・機嫌・性格 (話したがり・献身的) で決まる. 疲れていれば渋る
            close = {"live": 0.15, "visit": 0.1}.get(self.bonds.stage(cid), 0.0)
            pr = 0.5 + close + (p.get("mood", 50) - 50) / 100.0 + (p.get("affection", 50) - 50) / 150.0 \
                + 0.1 * self.attach.factor(char, st, "dependence") + 0.08 * self.attach.factor(char, st, "devotion") \
                + 0.15 * (float(self.traits(char).get("approach", 1.0)) - 1.0) - (0.2 if p.get("energy", 60) < 35 else 0)
            pr -= fussed
            why = None if random.random() < max(0.05, min(0.95, pr)) else \
                "fickle" if fussed >= 0.25 and random.random() < min(0.9, fussed * 2) else "keep" if trip else "no"
        self.trace.add("outing", "一緒に%s: %s" % ("行き先を変える" if trip else "次の場所へ", why or "ok"), cid, now, to=to, aid=aid,
                       energy=p.get("energy"), mood=p.get("mood"), affection=p.get("affection"), stage=self.bonds.stage(cid),
                       moves=n_move, changes=n_change, fussed=round(fussed, 2))
        name = char.get("name", "")
        sigh = n_change + (1 if trip else 0) >= 2 or n_move >= 3          # もう何度目か: 応じても少しあきれる / 断るなら機嫌も少し
        if sigh:
            self.apply_effects(st, self.trait_effects(char, {"mood": -round(1.5 * fussy * min(4, n_change + n_move / 2.0), 1)}))
            self.save_state(cid)
        if why:
            line = self.persona_text(char, "outing.move_no_" + why) or self.MOVE_NO[why]
            fp, _, call = self.pronouns(char)
            line = line.replace("{fp}", fp).replace("{call}", call)
            what = "%sへ行き先を変えようと言った" % self.places.label(to) if trip else "%sへ行こうと誘った" % self.places.label(to)
            r = self.my_entry("out", "行き先を変える" if trip else "次の場所へ", "🚶", "%s。%s「%s」%s" % (
                what, name, line, "（%sへの移動はそのまま）" % self.places.label(trip["to"]) if trip and trip["dir"] == "go" else ""))
            r["refused"] = True
            return r
        old = dict(ov)
        res = self.act(aid, cid, opts={"place": to, "move_on": True, "how": how})
        if trip and res.get("entry"):
            # 途中で行き先を変えた: 乗らなかった分の運賃 (行き) と, まだの帰りの運賃は, 二人に戻る (新しい移動の運賃は新しく払う)
            back = self.geo.unused_fare(trip, now) + sum(int(t.get("fare") or 0) for t in old.get("trips") or [] if t["t0"] > now)
            if back > 0:
                self.life.move(None, dp=back, cat="transport", note="交通費（途中で行き先を変えた分）")
                hm = self.life.her_money(st)
                hm["a"] += back
                self.save_state(cid)
            e = res["entry"]
            e["text"] = e["text"].replace("（%sと一緒に" % name, "（行き先を変えて、%sと一緒に" % name, 1)
            if sigh:
                e["text"] += "\n（%sは少しあきれた様子だった）" % name
            self.save_log(cid)
        elif sigh and res.get("entry"):
            res["entry"]["text"] += "\n（%sは少しあきれた様子だった）" % name
            self.save_log(cid)
        return res

    def _outing_arrived(self, char, st, ov, now):
        """一緒に移動して行き先に着いた: 出たときに決まっていた, そこでの反応 (文) を着いた時刻の記録にし, 絵もそこで出す."""
        x = ov.pop("arrive")
        try:
            a = self.action(x["aid"])
        except KeyError:
            return None
        rs = a.get("reactions") or []
        r = rs[x["ri"]] if x.get("ri") is not None and x["ri"] < len(rs) else None
        t = min(now, ov.get("arr", now))
        dt = datetime.fromtimestamp(t)
        if dt.timestamp() < t:         # datetime に直すと端数が切り捨てられ, 着く直前 (移動中: 道を歩いている絵) になっていた
            dt = datetime.fromtimestamp(math.ceil(t * 1e6) / 1e6)
            if dt.timestamp() < t:
                dt = datetime.fromtimestamp(t + 1e-5)
        cid = char["id"]
        scene = self.scene_at(char, st, dt)
        pos, neg, parts = self.build_prompt(char, st, dt, a, r)
        text = x["text"]
        pl = x.get("plan")
        late = "eff" in x          # そこでの効き目も, 着いてから (無ければ, 出たときに済んでいる: 以前の版で出た分)
        deltas, skill = {}, None
        if late:
            eff, real_note = x["eff"], None
            if x.get("social"):
                eff, real_note = self.bonds.realize(char, st, eff, x["aid"], t)
            deltas = self.apply_effects(st, self.trait_effects(char, eff), t)
            self._act_reasons(char, st, a, r or {}, deltas, t)
            if x.get("sk"):
                skill = {x["sk"][0]: self.life.train(x["sk"][0], x["sk"][1])}
            if (pl or {}).get("payer") == "her":
                self.manners.favor(st, "treat", t)           # おごってくれた (お礼の心当たり)
                self.attach.give(char, st, "her", 2, "払ってくれた", t)
            elif (pl or {}).get("payer") == "me":
                paid = self.askhelp.iou_paid(char, st, t)    # おごった: 手伝ってもらった貸しが返った
                if paid:
                    text += "\n" + paid
            if (pl or {}).get("payer") in ("me", "her"):
                paid = self.forfeit.treat_paid(char, st, pl["payer"], t)     # 罰ゲームのおごりを果たした
                if paid:
                    text += "\n" + paid
            if real_note:
                text += "\n" + self.format_text(real_note, char, scene, dt)
        if x.get("meal"):                                    # 食事は着いてから (出たときには, まだ食べていない)
            # 入るまで待つ → 注文 → 出てくる → 食べる (S75. core/dine.py). 払いは食べたあと
            text += "\n" + self.dine.start(x["meal"], cid, t, plan=pl, her_eff=x.get("her_eff") or {}, aname=a.get("name", ""),
                                           ledger=a.get("ledger") or "eatout")
            scene = self.scene_at(char, st, dt)              # 絵は段の語 (並ぶ・メニュー) で. まだ食べていない
            pos, neg, parts = self.build_prompt(char, st, dt, dict(a, pos=""), dict(r or {}, pos=""))
        if x.get("bond") in HOME_BONDS:                      # 一緒に家まで来た: ここで上がる (残件 F16)
            self.bonds.apply(a, cid, t)
            if x["bond"] == "visit_start":
                text += "\n" + places_mod.home_glimpse(self, char, st)
            else:
                note, heff = self.home.on_guest(char, st, t)
                vm = self.visitmark.look(char, st, t)            # ほかの人が来た跡に気づく (A68)
                if vm:
                    note = note + "\n" + vm if note else vm
                st["override"] = self._guest_override(x["aid"], t)
                if heff:
                    for k, v in self.apply_effects(st, self.trait_effects(char, heff), t).items():
                        deltas[k] = round(deltas.get(k, 0) + v, 2)
                if note:
                    text += "\n" + self.format_text(note, char, scene, dt)
            scene = self.scene_at(char, st, dt)              # 絵は上がったあとの場面で (上がる前は, 相手の予定の場面のまま)
            pos, neg, parts = self.build_prompt(char, st, dt, a, r)
        if pl and not x.get("meal"):                         # 外食の払いは食べたあと (core/dine.py)
            text += self._pay_line(char, pl)
        e = self._new_entry(cid, t, a, text, deltas, scene, dt, pos, neg, parts)
        e["arrived"] = True
        st["last_auto"] = {"id": e["id"], "t": now}          # 画面に新しい出来事として出す (出たときの「向かった」のままにしない)
        if skill and any(skill.values()):
            e["skill"] = skill
        if pl and (pl.get("p") or pl.get("a")) and not x.get("meal"):     # その場所の費用 (出たときに決めた分担で, 着いてから払う)
            cat = a.get("ledger") or "social"
            e["money"] = self.life.move(st, pl.get("p", 0), pl.get("a", 0), cat=cat, note="%s（%s）" % (a.get("name", ""), char.get("name", "")))
        if self.settings.get("auto_generate") and a.get("generate", True) and self.bonds.together(cid):
            self._present_image(cid, e)
        self.save_log(cid)
        if late:
            try:
                self.topics.from_act(char, a, r, {"place": ov.get("place")}, t)     # 一緒に出かけた: 思い出話になる
            except Exception:  # noqa: BLE001 - 話題が残せなくても, 着いたことは済んでいる
                pass
            if pl:                                           # どっちが出したか (性格しだいで, 言わないまま冷めることも)
                if pl.get("note") == "tight_split":
                    self.note_entry(char, st, t, "_money_tight", "お金のこと", "💴", self.moneytalk.line(char, "tight_split"), {})
                self.moneytalk.after_pay(char, st, pl.get("payer"), t)
            if st.get("celeb"):                              # 誕生日・記念日にしたこと
                self.anniv.mark(char, st, "met", t)
                if a.get("meal_out") or a.get("id") in ("date", "eat_out"):
                    self.anniv.mark(char, st, "meal", t)
        return e

    def outing_trip(self, st, now=None):
        """相手と一緒のお出かけで, いま移動中ならその移動 (行き / 帰り). 現地で過ごしている (デート) あいだと, お出かけでないときは None."""
        now = now or time.time()
        ov = st.get("override") or {}
        if not ov.get("outing") or ov.get("until", 0) <= now:
            return None
        for tr in ov.get("trips") or []:
            if tr["t0"] - 1 <= now < tr["arr"]:      # datetime に直した時刻は端数がずれる (出た瞬間も移動中)
                return tr
        return None

    def trip_view(self, st, now=None):
        """一緒の移動の様子 (画面の「誰かと」に出す). 無ければ None."""
        now = now or time.time()
        tr = self.outing_trip(st, now)
        if not tr:
            return None
        v = self.geo.view(now, tr)
        v["label"] = self.places.label(tr["to"]) if tr["dir"] == "go" else "家"
        return v

    def _company_item(self, cid):
        b = self.bonds.view(cid)
        return {"id": cid, "name": self.chars[cid].get("name", ""), "mode": b["mode"], "label": b["label"],
                "stage": b["stage"], "stage_label": b["stage_label"], "face": self.chat.face(cid)}

    def _approach_item(self, cid):
        """話しかけられている・メッセージが来て返事を待たれている (誰から)."""
        v = self.presence.pending_view(self.chars[cid], self.state(cid)) or self.posing.pending_view(self.chars[cid], self.state(cid))
        if v:
            v.update(cid=cid, name=self.chars[cid].get("name", ""))
        return v

    def person_view(self, cid=None, dt=None):
        """「誰かと」の相手の様子 (そばにいるので見える): 場面・状態・できること・着せ替え・ゲーム・お金のやりとり."""
        char = self.char(cid)
        cid = char["id"]
        st = self.state(cid)
        dt = dt or datetime.now()
        now = dt.timestamp()
        scene = self.scene_at(char, st, dt)
        ctx = self.context(char, st, dt, scene)
        return {"character": cid, "name": char.get("name", ""),
                "params": {k: round(v, 1) for k, v in st["params"].items()},
                "scene": {k: scene[k] for k in ("activity", "label", "location", "away", "asleep", "busy", "source")},
                # 過ごし方の残り (映画など) だけ. 来ている・お出かけ・お泊りの, いられる時間は見せない (A71)
                "override_until": None if (st.get("override") or {}).get("outing") or scene.get("activity") in ("guest", "host", "stay")
                or (st.get("override") or {}).get("activity") in ("guest", "host") else scene.get("until"),
                "aim": self.aim.view(cid, now),
                "tags": [{"param": t["param"], "label": t["label"]} for t in self.active_tags(ctx)],
                "available": self.available(char, st, dt), "absent": ctx["absent"], "trip": self.trip_view(st, dt.timestamp()),
                "dress": self._dress_view(char, st, scene, ctx), "wardrobe": self.wardrobe.owned(char),
                "posing": self.posing.view(char, st, now),
                "shopgift": self.shop_gift_view(char, st, now), "tryon": self.tryon_view(char, st, now),
                "dress_reset_on_sleep": char.get("dress_reset_on_sleep", True),
                "games": self.games.view(char, st, ctx), "life": self.life.partner_view(char, st),
                "pending_msg": bool(st.get("msg_pending")), "bond": self.bonds.view(cid), "face": self.chat.face(cid),
                "approach": self.presence.pending_view(char, st),
                "peek": st.get("peek_until", 0) > now, "visit": self.athome.view(cid, now), "stay": self.stay.view(cid, now),
                "askhelp": self.askhelp.view(cid, now)}

    def cheat_view(self, cid=None):
        """設定の「詳しい状態を見る (チート)」: ふだん画面に出さない値も, いまの判定に使う形のまま返す.
        離れている人でも見える (操作者が察するための画面には使わない. 確かめる・調べる用)."""
        with self.lock:
            char = self.char(cid)
            cid = char["id"]
            st = self.state(cid)
            dt = datetime.now()
            now = dt.timestamp()
            scene = self.scene_at(char, st, dt)
            ctx = self.context(char, st, dt, scene)
            B, c = self.bonds, self.bonds.cfg()
            tr = self.traits(char)
            params = []
            for p in self.params:
                v = float(st["params"].get(p["id"], p.get("init", 50)))
                dr, target = p.get("drift"), None
                if dr:
                    target = float(dr.get("target", v)) + float((tr.get("drift") or {}).get(
                        p["id"], self.lonely_base(tr) if p["id"] == "loneliness" else 0)) + sum(
                        float(m.get("add", 0)) for m in dr.get("mods") or [] if cond.check(m.get("when", ""), ctx))                         + (self.waves.mood_shift(char, st) if p["id"] == "mood" else 0)
                params.append({"id": p["id"], "name": p.get("name", p["id"]), "v": round(v, 1),
                               "target": None if target is None else round(target, 1)})
            p = st["params"]
            gd = st.get("gain_day") or {}
            today = gd.get("d") == B._day(now)
            gap = B.gap_days(st, now)
            tol = B.tolerance(char, cid, st, now)
            cds = []
            for aid, ts in (st.get("cooldowns") or {}).items():
                try:
                    a = self.action(aid)
                except KeyError:
                    continue
                left = float(a.get("cooldown", 0)) * 60 - (now - max(ts or [0]))
                if left > 0:
                    cds.append({"name": a.get("name", aid), "min": round(left / 60.0)})
            until = lambda k: max(0.0, st.get(k, 0) - now) / 60.0    # noqa: E731
            return {
                "name": char.get("name", ""), "persona": char.get("persona_id") or "",
                "scene": "%s（%s）%s" % (scene["label"], scene.get("location") or "—",
                                       "・".join(x for x, on in (("睡眠中", scene["asleep"]), ("手が離せない", scene["busy"]),
                                                                ("出かけている", scene["away"])) if on)),
                "params": params,
                "bond": {
                    "間柄": B.view(cid)["stage_label"] + " / " + B.view(cid)["label"],
                    "会ってもらえるか": "誘いに応じうる" if p.get("affection", 0) >= float(c["meet_min_affection"])
                    else "離れているときの誘いは断られる（好感度 %g 未満。待ち合わせの約束・会おうという話の後は別）" % float(c["meet_min_affection"]),
                    "深い仲": "はい" if B.deep(cid) else "いいえ（好感度 %g 以上で）" % float(c["deep_affection"]),
                    "最近14日で交流した日数": B.freq(st, now),
                    "最後の交流から": "%.1f 日" % gap,
                    "ご無沙汰で冷める": ("冷めている最中（いつもの間隔 %.1f 日より空いたぶんで。1日 最大 %g ずつ、%g まで）"
                                    % (self.familiar.usual(st), float(c["cool_per_day"]), float(c["cool_floor"]))
                                    if self.familiar.overdue(st, gap) > 0 else "いつもの間隔 %.1f 日を過ぎると冷め始める（あと %.1f 日）"
                                    % (self.familiar.usual(st), self.familiar.usual(st) - gap))
                    if B.stage(cid) != "live" else "同居中は冷めない",
                    "今日上がった好感度": "%.1f（上限の目安 %g。上がるほど次が上がりにくい: いまは ×%.2f）" % (
                        gd.get("affection", 0) if today else 0, float(c["gain_cap_affection"]),
                        1 / (1 + (gd.get("affection", 0) if today else 0) / float(c["gain_cap_affection"]))),
                    "今日上がった信頼": "%.1f（上限の目安 %g。いまは ×%.2f）" % (
                        gd.get("trust", 0) if today else 0, float(c["gain_cap_trust"]),
                        1 / (1 + (gd.get("trust", 0) if today else 0) / float(c["gain_cap_trust"]))),
                    "機嫌が低くて上がり方が半分": "はい" if p.get("mood", 50) < 35 else "いいえ",
                },
                "contact": {
                    "24時間の連絡（重み）": round(B._contacts(st, now), 1),
                    "返事が遅くなる線": round(tol, 1),
                    "「多い」と言われる線": round(B.TOO_OFTEN_RATIO * tol, 1),
                    "返事待ち": "あり" if st.get("msg_pending") else "なし",
                    "既読のままにした後、気軽な連絡を控える": "あと %d 分" % until("ap_ignored_until") if until("ap_ignored_until") else "なし",
                    "会おうという話（約束しやすい）": "あと %d 分" % until("date_promise") if until("date_promise") else "なし",
                    "電話に出る見込み": "%d%%" % round(100 * min(1.0, 0.9 * (0.6 if p.get("mood", 50) < 30 else 1)
                                                         * (0.5 if ctx.get("too_often") else 1) * (0.7 if p.get("affection", 50) < 35 else 1)
                                                         * (1.15 if st.get("call_ok_until", 0) > now else 1))) + "（寝ている・手が離せないときは別）",
                },
                "attach": dict({attach_mod.LABEL.get(k, k): round(v, 1) for k, v in self.attach.view(char, st).items()},
                               **dict(self.regard.debug(char, st), **dict(self.waves.debug(char, st, now), **self.circle.debug(char, st, now)))),
                "traits": {k: v for k, v in sorted(tr.items()) if isinstance(v, (int, float)) and not isinstance(v, bool)},
                "reasons": [{"mood": r["mood"], "tell": r.get("tell") or "", "delta": r.get("delta", 0), "t": r["t"],
                             "told": bool(r.get("told")), "resolved": bool(r.get("resolved")), "kind": r.get("kind"),
                             "live": now - r["t"] <= 12 * 3600 and not r.get("resolved")}
                            for r in sorted(st.get("reasons") or [], key=lambda r: -r["t"])],
                "cooldowns": sorted(cds, key=lambda x: -x["min"]),
            }

    def _dress_view(self, char, st, scene, ctx):
        try:
            da = self.action("_dress")
            can, why = cond.check(da.get("when", ""), ctx), da.get("when", "")
        except KeyError:
            can, why = False, "着せ替え用のコマンド (_dress) がありません"
        place_ok = self.bonds.together(char["id"]) and not self.outside_with(char["id"]) and not self.guest_here(char["id"])
        if not place_ok:                    # 着替えられるのは家の中だけ (act と同じ判定)
            can, why = False, ("%sは着替えを持ってきていません。帽子・アクセサリーの着脱だけ" % char.get("name", "相手")
                               if self.guest_here(char["id"]) else "外では着替えられません。家か、%sの家にいるときに" % char.get("name", "相手"))
        return {"current": (st.get("dress") or {}).get("id", "") or ("coord" if (st.get("dress") or {}).get("coord") else ""), "wearing": scene["dress"], "self": bool(scene.get("self_picked")),
                "off": list((st.get("dress") or {}).get("off") or []),
                "shoes_in": (st.get("dress") or {}).get("shoes_in") or "",       # 家の中でも靴を履いてもらっている (S68)
                "outer": scene.get("outer"), "outer_hand": scene.get("outer_hand"), "place_ok": place_ok,
                "wear": self.wear_view(char, st, scene) if self.bonds.together(char["id"]) else None,     # 外での着脱 (A59 段 2)
                "outfit": scene["outfit"], "fixed": scene["fixed_outfit"], "can": can, "why": why,
                "items": {o["key"]: cond.check(o.get("when", ""), ctx) for o in self.wardrobe.owned(char)
                          if o["kind"] != wardrobe_mod.OUTER},
                "coord": (st.get("dress") or {}).get("coord") or {},
                # 「部品で合わせる」の下書きの始まり (S62): いま着ている服を組み合わせの形で (頼んだ服か, 本人が選んだ服). 表せなければ {}
                "base": self._dress_base(char, st, scene),
                "presets": self.wardrobe.presets_view(char)}      # 組み合わせのプリセット (部品を全部持っているもの. S62 段 2)

    @staticmethod
    def _outfit_id(st):
        """反応の条件の outfit: 着せた一式の id. 組み合わせは coord (ドレス類・コスプレを重ねていればその服の id. S62)."""
        d = st.get("dress") or {}
        if d.get("id"):
            return d["id"]
        return (d["coord"].get("set") or "coord") if d.get("coord") else ""

    def _dress_base(self, char, st, scene):
        d = st.get("dress") or {}
        if d.get("coord"):
            return dict(d["coord"])
        if d.get("id"):
            return self.wardrobe.as_coord(self.wardrobe.item(char, d["id"]))
        return dict(scene.get("self_coord") or {})

    # ------------------------------------------------------------------ 在席・働きかけ・仕事・投資
    def come_back(self, cid=None, at=None, quiet=False, arrived=False, onward=False, how=None):
        """告げて離れていたところから戻る. 仕事なら, 働いた時間ぶんの稼ぎを受け取る.
        at: 戻った時刻 (心拍が途絶えていたときは最後の心拍). quiet: 誰の反応もなく, 結果だけ (画面を閉じていたとき).
        偶然の出会いは外出中に起きるので (outdoor.live), 戻ったときには判定しない.
        出先にいれば, まず家へ移動する (core/geo.py. 着いたら arrived=True でここに戻ってくる).
        onward: 家には帰らず, そのままほかの行き先へ (仕事を終えて寄り道. solo.move). 出迎えはなく, 文は「終えた」."""
        with self.lock:
            if self.freetable.busy():
                if not quiet:
                    raise ValueError("%sの途中です（終えるか、卓の「やめる」で抜けてから）" % self.freetable.busy())
                self.freetable.leave()                 # 画面を長く閉じていた: ラス扱いで抜けたことに
            if not quiet and not arrived and self.presence.rec().get("mode") in ("out", "work") and self.geo.away():
                r = self.geo.head_home(how=how)        # how: 帰る行き方 (無ければおまかせ)
                if r:
                    return r
            wc = self.presence.rec().pop("work_contacts", 0)
            ll = self.presence.back(at)
            if not ll:
                raise ValueError("いまは離れていません")
            # 家に招いた相手を残して出ていた (留守番. core/home.py): 待っていた相手の「おかえり」(待たせた長さで) か, 先に帰っていた.
            # 仕事から帰ったときは, 機嫌だけ動かして, 出迎えはいつもの「仕事から帰る」で
            waited, wcid = None, None
            w = self.bonds.with_rec()
            if not quiet and not onward and w and w.get("mode") in ("guest", "visit") and w.get("left_t"):
                wcid = w["cid"]
                waited = self.home.wait_check(wcid, self.state(wcid), at or time.time(), quiet=ll["mode"] == "work")
            near = None if quiet or onward else self.solo.near(cid)       # 戻った先にいる人 (家にいる同居相手・来ている人)
            if ll["mode"] != "work":
                solo = self.solo.finish(ll)          # 一人の時間 (休む・家事・研鑽・散歩・買い物) の結果
                if quiet:
                    return {"text": ((solo or {}).get("text") or "").strip("（）") or "出かけ先から帰った", "solo": solo}
                if isinstance(waited, dict) and near == wcid:
                    waited["solo"] = solo
                    return waited
                if not near or (solo or {}).get("kind") == "cook":     # 誰もいない / 料理をやめた: 出迎えはない. 一人の時間の結果だけ
                    r = self.my_entry("back", "戻る", "🏠", (solo or {}).get("text") or "（戻ってきた）")
                    r["solo"] = solo
                    return r
                r = self.act("_back", near)
                r["solo"] = solo
                return r
            if ll.get("job") == "parttime":
                return self._back_parttime(ll, near, quiet, wc, onward)
            if ll.get("job") == "gig":
                return self._back_task(ll, near, quiet)
            pay, h, raw = self.life.work_pay(ll.get("arr", ll["t"]), ll.get("left", ll["back"]), record=True)    # 職場にいた間 (通勤は入れない)
            work_note = ""
            if wc > 2:       # 仕事中にしょっちゅうスマホを見ていた: 効率が落ちて, 評価にも響く
                pay = int(pay * max(0.6, 1 - 0.05 * (wc - 2)) / 10) * 10
                work_note = "仕事中の連絡が多く、はかどらなかった" + ("（注意された）" if wc >= 5 else "")
            mv = self.life.move(None, dp=pay, cat="income", note="給料") if pay else {}
            self.topics.from_work(h, ll["back"])             # 仕事の話 (ときどき)
            gain = self.life.train("work", 0.5 * h) if h >= 0.25 else 0
            self.life.tire(float(self.world.get("economy", {}).get("stamina_per_work_hour", 9)) * h)
            if quiet or not near:
                text = "仕事を終えて帰った（%s円）%s" % (format(pay, ","), "。" + work_note if work_note else "")
                if onward:
                    text = "仕事に行くのをやめた" if not pay and float(ll.get("h_at", 0)) < 0.25 else text.replace("終えて帰った", "終えた")
                if quiet:
                    return {"text": text, "pay": pay}
                r = self.my_entry("work", "仕事を終えた" if onward else "仕事から帰った", "💼", text, money=mv, skill={"work": gain} if gain else None)
                if work_note:
                    r["work_note"] = work_note
                return r
        r = self.act("work", near, opts={"money": mv, "extra": {"amount": format(pay, ",")},
                                               "ctx": {"work_h": round(raw, 2), "paid_h": round(h, 2), "pay": pay},
                                               "skill": {"work": gain}})
        if work_note:
            r["work_note"] = work_note
        return r

    def _back_parttime(self, ll, near, quiet, wc, onward=False):
        """アルバイトから戻った: シフトと重なった分だけ. (誰かいれば「仕事から帰る」の反応)."""
        pt = self.earn.pt() or {}
        pay, h, gain = self.earn.pt_pay(ll.get("arr", ll["t"]), ll.get("left", ll["back"]))
        note = ""
        if wc > 2:
            pay = int(pay * max(0.6, 1 - 0.05 * (wc - 2)) / 10) * 10
            note = "。バイト中の連絡が多く、注意された"
        mv = self.life.move(None, dp=pay, cat="income", note="バイト代") if pay else {}
        label = self.earn.job(pt["job"])["label"] if pt.get("job") else "アルバイト"
        text = ("%sのバイトを終えた（%s円）%s" % (label, format(pay, ","), note)) if h \
            else ("バイトに行くのをやめた" if onward else "バイト先に着いてすぐ、引き返してきた") if float(ll.get("h_at", ll.get("h", 0))) < 0.25 \
            else "%sのバイトに行ったが、シフトの時間ではなかった" % self.places.label(ll.get("place") or "")
        if quiet:
            return {"text": text, "pay": pay}
        if not near:
            return self.my_entry("work", "バイトを終えた" if onward else "バイトから帰った", "🧑‍💼", text, money=mv, skill={k: v for k, v in gain.items() if v} or None)
        return self.act("work", near, opts={"money": mv, "extra": {"amount": format(pay, ",")},
                                             "ctx": {"work_h": round(ll.get("h", 0), 2), "paid_h": round(h, 2), "pay": pay},
                                             "skill": gain})

    def _back_task(self, ll, near, quiet):
        """副業から戻った (結果はあなたの記録. 誰かいれば「おかえり」). 頼まれごとは相手の家で (core/visit.py)."""
        h = float(ll.get("h", 0))
        pay, text, gain = self.earn.gig_done(ll.get("task") or {}, h, ll["back"])
        icon, name = "💡", "副業"
        self.life.save_player()
        if quiet:
            return {"text": text, "pay": pay}
        r = self.my_entry("work", name, icon, text, money={"p": pay} if pay else None, skill={k: v for k, v in gain.items() if v} or None)
        if near:
            r["back"] = self.act("_back", near)
        return r

    # 手伝いの場面の絵の文は組み込みの絵のプロンプト favor.<種類> (A88 段 c)。種類が無ければ scene.helping
    FAVOR_KEYS = {"move": "favor.move", "clean": "favor.clean", "furniture": "favor.furniture",
                  "pc": "favor.pc", "carry": "favor.carry"}

    def favor_key(self, kind):
        return self.FAVOR_KEYS.get(kind, "scene.helping")

    @staticmethod
    def favor_label(label):
        """手伝いの最中の相手の様子の名前 (「大掃除中」. ふだんの「くつろぎ中」と同じ形: 「〜の手を止め」「こちらに気づかず、〜。」に入る.
        以前は「大掃除を手伝ってもらっている」で, あなたの画面の文が相手の目線になっていた)."""
        return "%s中" % re.sub("の手伝い$", "", label or "手伝い")

    def favor_scene(self, f, text, now, start, deltas=None):
        """頼まれごとを相手の家で一緒にしている (start) / 終えた場面を, 相手の記録に残す (対面なので画像も. あなたの記録とは別).
        手伝っている間は, 相手もその手伝いをして家にいる (予定より優先)."""
        cid = f.get("cid")
        if cid not in self.chars or f.get("kind") == "plants":       # 水やりは相手の留守中 (会わない)
            return None
        char, st = self.chars[cid], self.state(cid)
        if start:
            st["override"] = {"activity": "favor", "label": self.favor_label(f.get("label", "")), "location": places_mod.home_label(self, char),
                              "until": now + float(f.get("h", 1)) * 3600, "pos": "", "neg": "", "pkey": self.favor_key(f.get("kind"))}
        elif (st.get("override") or {}).get("activity") == "favor":
            st["override"] = None
        dt = datetime.fromtimestamp(now)
        scene = self.scene_at(char, st, dt)
        act = {"id": "_favor", "name": f.get("label", "頼まれごと"), "icon": "🤝", "pos": "", "neg": ""}   # 手伝っている場面は上書きの pos で
        if not start:
            act["pkey"] = "favor_done"
        pos_, neg_, parts = self.build_prompt(char, st, dt, act)
        e = self._new_entry(cid, now, act, text, deltas or {}, scene, dt, pos_, neg_, parts)
        e.pop("apart", None)            # 離れているのではなく, 相手の家で一緒にいる
        if self.settings.get("auto_generate"):
            e["job"] = self._present_image(cid, e)
        self.save_state(cid)
        self.save_log(cid)
        return e

    def _go_task(self, job, task, text):
        now = time.time()
        if self.stay_home():
            raise ValueError(self.stay_home())
        if self.body.level() >= 3:
            raise ValueError("寝込むほどつらくて、出かけられそうにない（休むか、病院へ）")
        for oid in list(self.bonds.company()):        # そばにいる人には告げて (外で会っていたなら, そこで別れる)
            if self.bonds.mode(oid) not in ("home", "guest"):
                self.bonds.end()
                break
        self.presence.declare("work", now)
        p = self.presence.rec()
        p["job"], p["task"] = job, task
        self.presence.save()
        self.solo.note("work", text, now)
        self.life.save_player()
        return {"started": job, "label": text}

    def go_parttime(self, cid=None):
        """シフトの時間 (前後 30 分から) に, バイトに行く. 行き先はバイト先の店."""
        with self.lock:
            pt = self.earn.pt()
            if not pt:
                raise ValueError("アルバイトをしていません（求人から応募できます）")
            if not self.earn.shift_now():
                raise ValueError("いまはシフトの時間ではありません（%s）" % self.earn.shift_text(pt["shifts"]))
            dest = self.earn.job(pt["job"])["place"]
            if self.out_with():
                raise ValueError(self.out_with())
            if self.stay_home():
                raise ValueError(self.stay_home())
            if self.solo.near(cid):          # そばに誰かいれば「仕事に行ってくる」と告げて
                r = self.solo.start_plain("work", cid=cid, dest=dest)
            else:                            # 一人なら, シフトの時間に合わせて (夜のシフトも)
                if self.body.level() >= 3:
                    raise ValueError("寝込むほどつらくて、バイトに行けそうにない（休むか、病院へ）")
                if self.presence.rec().get("mode") != "none":
                    raise ValueError("いまは出かけられません（先に戻ってください）")
                now = time.time()
                frm = self.geo.where(now)
                self.presence.declare("work", now)
                tr = self.geo.depart(dest, None, now, frm=frm)
                self.solo.note("work", "バイトに出かけた", now)
                r = {"started": "work", "label": "バイトに行く", "act": None}
                if tr:
                    r["done"] = "（バイト先の%sへ向かった。%sで%d分ほど）" % (self.places.label(dest), geo_mod.HOW_LABEL[tr["how"]],
                                                                 max(1, round((tr["arr"] - now) / 60)))
            p = self.presence.rec()
            p["job"] = "parttime"
            p["place"] = dest
            self.presence.save()
            return r

    def earn_api(self, op, b):
        """稼ぎ方の操作 (アルバイトの応募・辞める)."""
        with self.lock:
            if op == "apply":
                r = self.earn.apply(b.get("job"), b.get("shifts"))
            elif op == "quit":
                r = self.earn.quit()
            elif op == "flea":
                x = self.earn.flea_list(b.get("item"), b.get("price") or 0)
                r = {"text": "%sを %s円で出品した" % (x["name"], format(x["price"], ","))}
            elif op == "flea_cancel":
                x = self.earn.flea_cancel(b.get("id"))
                r = {"text": "%sの出品を取り下げた" % x["name"]}
            elif op == "lotto":
                tk = self.earn.lotto_buy(b.get("n") or 1)
                r = {"text": "宝くじを%d枚買った" % tk["n"]}
            elif op == "gig":
                o = self.earn.gig_take(b.get("id"))
                r = self._go_task("gig", o, "%s（%s）に取りかかった" % (o["label"], o["client"]))
            else:
                raise KeyError(op)
            return dict(r, earn=self.earn.view())

    def answer_encounter(self, yes):
        r = self.encounters.answer(yes)
        return r

    def answer_approach(self, ans, cid=None, choice=None):
        """働きかけに答える. 相手から話しかけてきた (facetalk.TALK_START) のに応じたら, そのまま会話になる (S56)."""
        with self.lock:
            char = self.char(cid)
            ap = dict(self.state(char["id"]).get("approach") or {})
        r = self._answer_approach(ans, cid, choice)
        if ap.get("id") in facetalk_mod.TALK_START and ans in ("accept", "reply") and isinstance(r, dict) and r.get("entry"):
            with self.lock:
                e = r["entry"]
                ok = ans == "accept" or (e.get("reply") or {}).get("result") != "bad"
                if ok and not e.get("override"):
                    fv = self.facetalk.start_from_her(char, self.state(char["id"]), e, time.time(),
                                                      low={"src": "vent", "w": 1.0} if ap["id"] == "vent" else None)
                    if fv:
                        r = dict(r, face=fv)
        return r

    def _answer_approach(self, ans, cid=None, choice=None):
        with self.lock:
            char = self.char(cid)
            st = self.state(char["id"])
            if not st.get("approach") and st.get("pose_offer"):      # 相手から見せてくれた・持ちかけてきた
                e = self.posing.answer(char, st, choice or ans, time.time())
                self.save_state(char["id"])
                return {"entry": e, "job": (e or {}).get("job")}
            ap = st.get("approach") or {}
            spec = (self.presence.find(ap.get("id")) or {}).get(ans) or {}
            aid = (ap.get("act") if ans == "accept" else None) or spec.get("action")     # 「次, あそこ行かない？」は誘われた行き先へ
            if (self.presence.find(ap.get("id")) or {}).get("leave") and ans in ("accept", "later"):
                aid = self.parting.cut_action(char["id"])     # 相手からの切り上げ (A41): 外なら解散, 家に来ていれば送る, 相手の家なら帰る
            if aid:           # 応じたら, そのコマンドをする (できない状況なら, ふつうに応じたことにする)
                try:
                    a = self.action(aid)
                    now = time.time()
                    ctx = self.context(char, st, datetime.fromtimestamp(now))
                    move_on = ctx["outing"] and (a.get("override") or {}).get("outing")     # お出かけ中に, 次の場所へ (一緒に移る)
                    if not cond.check(a.get("when", ""), ctx) or (self.home_ng(a, ctx, char["id"]) and not move_on):
                        aid = None
                except KeyError:
                    aid = None
            p = self.presence.rec()
            if ans == "accept" and p.get("mode") == "busy" and (p.get("solo") or {}).get("kind") in solo_mod.KINDS \
                    and (p.get("solo") or {}).get("kind") != "cook"                    and not (self.presence.find(ap.get("id")) or {}).get("apart"):
                ll = self.presence.back()          # そばで話しかけられて応じた: 一人の時間はそこまで (結果は残す)
                if ll:
                    self.solo.finish(ll)
            leave = (self.presence.find(ap.get("id")) or {}).get("leave")
            e, run = self.presence.answer(char, st, ans, use_action=bool(aid), choice=choice)
            if ans == "accept" and ap.get("game") and not run:      # 「この前の〇〇、もう一回」(A44): 応じたら, そのゲームを始める
                try:
                    res = self.games.start(ap["game"], char["id"], learn=False)
                    self.save_state(char["id"])
                    return res
                except (ValueError, KeyError):
                    pass              # 遊べなくなっていた: ふつうに応じたことにする
            if run and leave:
                run = aid
        if run:
            opts = {"approach": True}
            if ap.get("genre"):       # 「映画観ない？」: 相手が言ったジャンルで (A44)
                opts["genre"] = ap["genre"]
            ovp = self.action(run).get("override") or {}
            if ovp.get("outing") and self.outing_now(time.time())[0] == char["id"]:     # 一緒にお出かけ中, 相手から誘った次の場所へ
                opts.update(move_on=True, place=ovp.get("place"))                   # (誘ったのは相手なので, 応じるかの判定はしない)
            return self.act(run, char["id"], opts=opts)
        return {"entry": e, "job": e.get("job") if e else None}

    def force_approach(self, aid, cid=None):
        with self.lock:
            char = self.char(cid)
            st = self.state(char["id"])
            if st.get("approach"):
                st["approach"] = None
            now = time.time()
            d = datetime.fromtimestamp(now)
            e = self.presence.fire(char, st, now, self.context(char, st, d), force=aid)
            if not e:
                raise KeyError("働きかけが見つかりません: %s" % aid)
            self.save_state(char["id"])
            return {"entry": e, "job": e.get("job")}

    def repay(self, to, amount, cid=None):
        """借金・借りたお金を返す."""
        with self.lock:
            r = self.life.repay(to, amount)
        return dict(r, ok=True)

    def trade(self, asset, qty, cid=None):
        with self.lock:
            mv, amt, profit, reserved = self.life.trade(asset, qty)
        name = next((a.get("name", asset) for a in self.life.assets() if a["id"] == asset), asset)
        near = self.target(cid)
        if reserved:            # 取引時間外: 次の取引開始に売買する注文 (予約) を出しただけ
            mk = self.market.view()
            text = "取引時間外なので、%sを%s株%s注文を出した。次の取引開始は %s" % (
                name, format(abs(int(qty)), ","), "買う" if int(qty) > 0 else "売る", mk["next"])
            return self.my_entry("invest", "株の注文", "📈", text)
        if not near:            # 一人で: あなたの記録だけ
            text = "%sを%s株、%s円で%s" % (name, format(abs(int(qty)), ","), format(amt, ","), "買った" if int(qty) > 0 else "売った")
            if int(qty) < 0 and profit:
                text += "（%s%s円）" % ("+" if profit > 0 else "−", format(abs(profit), ","))
            return self.my_entry("invest", "株を買う" if int(qty) > 0 else "株を売る", "📈", text, money=mv)
        return self.act("invest_buy" if int(qty) > 0 else "invest_sell", near, opts={
            "money": mv, "ctx": {"profit": profit},
            "extra": {"amount": format(amt, ","), "profit": format(abs(profit), ","), "asset": name, "qty": format(abs(int(qty)), ",")}})

    def market_order(self, asset, side, qty, limit=None, days=None):
        """指値の注文 (limit 円以下で買う / 以上で売る. days 日のあいだ)."""
        with self.lock:
            o = self.market.order(asset, side, qty, limit, days)
            return {"order": o, "market": self.market.view()}

    def market_cancel(self, oid):
        with self.lock:
            self.market.cancel(oid)
            return {"market": self.market.view()}

    def market_plan(self, asset, amount=None, day=None, drop=None):
        """積立 (毎月 day 日に amount 円分). drop: 積立の id をやめる."""
        with self.lock:
            if drop:
                self.market.drop_plan(drop)
            else:
                self.market.set_plan(asset, amount, day)
            return {"market": self.market.view()}

    def task_start(self, kind, level="easy", cid=None, tell=True):
        """内職 (パズル) を始める. 休憩の縛りはない (続けるほど疲れやすい. side_job_tire). 盤面はサーバで作る.
        tell: そばにいる同居相手・家に招いている相手に, 始める前にひと言 (core/home.py ask. 「今はしないで」なら始めない).
        声をかけずに始めたら, その間, 相手の寂しさが少しずつ募る."""
        with self.lock:
            now = time.time()
            why = self.task_ready(now)
            if why:
                raise ValueError(why["reason"])
            if self.task_active():
                raise ValueError("やりかけの内職があります（続きから）")
            told, silent = self.solo.tell("task", cid, tell)
            if told and told["ans"] == "no":
                return {"refused": True, "text": told["text"]}
            if told and told["live"] and told["ans"] == "ok":
                try:
                    self.act("go_busy", told["cid"])     # 同居相手の「どうぞ」: いつもの「作業するね」の反応で
                except ValueError:
                    pass
        pz = puzzles.new(kind, level, extra=self.world.get("typing_extra"))      # 盤面づくり (スリザーリンクの難は数秒) の間は, ほかの操作を止めない
        with self.lock:
            if self.task_active():
                raise ValueError("やりかけの内職があります（続きから）")
            now = time.time()
            token = uuid.uuid4().hex[:10]
            tasks = self._task_store()
            tasks[token] = {"t0": now, "kind": kind, "puzzle": pz}
            self._task_save()
            self.presence.declare("busy", now)
            self.solo.untold(silent)
            return self._task_info(token)

    def _task_store(self):
        """内職の作業 (このワールドの分). 再起動のあとは tasks.json から読む. 1 日たったものは捨てる."""
        if self._tasks_w != store.WORLD:
            now = time.time()
            self.tasks = {k: v for k, v in (store.load(store.wpath("tasks.json"), {}) or {}).items() if now - v.get("t0", 0) < 86400}
            self._tasks_w = store.WORLD
        return self.tasks

    def _task_save(self):
        store.save(store.wpath("tasks.json"), self._task_store())

    def task_active(self):
        """やりかけの内職 (いちばん新しいもの) の token. 無ければ None."""
        ts = self._task_store()
        return max(ts, key=lambda k: ts[k]["t0"]) if ts else None

    def _task_info(self, token):
        t = self._task_store()[token]
        pz = t["puzzle"]
        kind, level = pz["kind"], pz["level"]
        base = puzzles.base_pay(kind, level, self.world.get("economy", {}).get("side_job_rate_per_min"))
        mult = puzzles.skill_mult(kind, self.life.skill_mult)
        paused = puzzles.paused(t)       # 一時停止中は盤面を返さない (覗いて考えられないように)
        return {"token": token, "view": None if paused else puzzles.view(pz), "paused": paused, "skill": round(self.life.skill("work"), 1),
                "base": int(round(float(base) * mult / 10.0)) * 10, "par": puzzles.PAR[kind][level],
                "name": puzzles.KINDS[kind], "level_name": puzzles.LEVEL_LABEL[level], "desc": puzzles.DESC[kind],
                "elapsed": round(puzzles.elapsed(t), 1), "marks": t.get("marks")}

    def task_marks(self, token, marks):
        """画面の側の印 (ピクロスの×・？・マインスイーパの旗・数独のメモ) を, やりかけの内職と一緒に残す.
        答え合わせには使わない. 読み込み直す・閉じて開き直すと, _task_info の marks から戻る."""
        with self.lock:
            t = self._task_store().get(token)
            if not t:
                raise ValueError("作業が見つかりません（やり直してください）")
            m = marks if isinstance(marks, dict) else {}
            if len(json.dumps(m)) > 60000:
                raise ValueError("印が多すぎます")
            t["marks"] = {k: m[k] for k in ("xs", "qs", "flags", "memo") if k in m}
            self._task_save()
            return {"ok": True}

    def task_pause(self, token, on=True):
        """内職の一時停止 (離席用) / 再開. 止めている間は経過時間に数えず, 盤面も返さない."""
        with self.lock:
            t = self._task_store().get(token)
            if not t:
                raise ValueError("作業が見つかりません（やり直してください）")
            now = time.time()
            if on:
                puzzles.pause(t)
                p = self.presence.rec()
                if p.get("mode") == "busy" and not p.get("solo"):      # 一時停止のあいだは, 家で手が空いている (家事・研鑽などができる)
                    p["mode"] = "none"
                    self.presence.save()
            else:
                why = self._task_free(now)
                if why:
                    raise ValueError(why)
                puzzles.unpause(t)
                self.presence.declare("busy", now)
            self._task_save()
            return self._task_info(token)

    def _task_free(self, now):
        """内職を再開できない理由 (ほかのことの途中・家にいない). 再開できるなら None."""
        d = self.doing_now()
        if d:
            return "%sの途中です（終えてから再開）" % d["label"]
        if not self.body.at_home(now):
            return "家にいないので、内職は再開できません"
        return None

    def task_resume(self, token=None):
        """やりかけの内職の続き (盤面と経過時間)."""
        with self.lock:
            token = token or self.task_active()
            if not token or token not in self._task_store():
                raise ValueError("やりかけの内職はありません")
            if not puzzles.paused(self._task_store()[token]):      # 一時停止中なら, 開くだけ (再開は「再開」で)
                self.presence.declare("busy", time.time())
            return self._task_info(token)

    def side_job_tire(self, t, sec, now):
        """内職を終えたときの体力の減り. 手を動かした時間 (一時停止は数えない) ぶん, 続けているほど速く減る.
        続けている疲れ (player.json の side_job_streak = {min: 直近に内職した分, t}) は, 内職のほかで過ごすと SIDE_JOB_STREAK_HL 分ごとに半分抜ける.
        減りの速さは 1 時間あたり rate × (1 + 続けている分 / 60): 続けて 1 時間で 2 倍, 2 時間で 3 倍. (使った体力, 続けていて疲れが早かったか)."""
        e = self.world.get("economy", {})
        rate = float(e.get("side_job_stamina_per_hour", SIDE_JOB_STAMINA_H))
        ps = self.life.player_state()
        sk = ps.get("side_job_streak") or {}
        gap = max(0.0, min(float(t.get("t0", now)), now - sec) - float(sk.get("t", 0)))
        p0 = float(sk.get("min", 0)) * 0.5 ** (gap / 60.0 / SIDE_JOB_STREAK_HL)
        w = sec / 60.0
        used = round(rate / 60.0 * (w + ((p0 + w) ** 2 - p0 ** 2) / 120.0), 1)
        ps["side_job_streak"] = {"min": round(p0 + w, 1), "t": now}
        ps["side_job_t"] = now
        self.life.tire(used)
        return used, p0 + w / 2 >= SIDE_JOB_TIRED_MIN

    def task_ready(self, now=None):
        """内職を始められないなら理由 {reason, wait (休憩の残り秒)}. 始められるなら None. 画面にも先に出す.
        内職はあなたのこと (誰がそばにいるかは関係ない. 家にいるかどうかと, 休憩・体力)."""
        now = now or time.time()
        if self.task_active():
            return None                      # やりかけがあれば, 続きから
        why = self.blocked("side_job")
        if why:
            return {"reason": why, "wait": 0}
        a = self.action("side_job")
        if not self.activity.home_free(now):
            return {"reason": "いまは家にいないので内職できません", "wait": 0}
        if not cond.check(a.get("when", ""), self.you_context(datetime.fromtimestamp(now))):
            return {"reason": "今は内職できません", "wait": 0}
        need = float(self.world.get("economy", {}).get("side_job_min_stamina", SIDE_JOB_MIN_STAMINA))
        if self.life.stamina() < need:
            return {"reason": "疲れていて作業できません（体力 %d / %d 必要）" % (self.life.stamina(), need), "wait": 0}
        return None

    def task_move(self, token, mv):
        """内職の一手. 答え合わせはここでする (ミス・できあがり)."""
        with self.lock:
            t = self._task_store().get(token)
            if not t:
                raise ValueError("作業が見つかりません（やり直してください）")
            if puzzles.paused(t):
                raise ValueError("一時停止中です（再開してから）")
            r = puzzles.task_move(t, mv)
            self._task_save()
            return dict(r, view=puzzles.view(t["puzzle"]), sec=round(puzzles.elapsed(t), 1))

    def task_finish(self, token, cid=None):
        """内職を終える (できあがっていても, 途中でやめても). 稼ぎ・体力・仕事スキル・キャラの反応."""
        with self.lock:
            t = self._task_store().get(token)
            if not t:
                raise ValueError("作業が見つかりません（やり直してください）")
            self.tasks.pop(token, None)
            self._task_save()
            pz = t["puzzle"]
            sec = puzzles.elapsed(t)              # 一時停止していた間は数えない
            e = self.world.get("economy", {})
            pay = puzzles.pay(pz, sec, puzzles.skill_mult(pz["kind"], self.life.skill_mult), e.get("side_job_rate_per_min"))
            mv = self.life.move(None, dp=pay, cat="income", note="内職") if pay else {}
            used, tired = self.side_job_tire(t, sec, time.time())
            solved = puzzles.solved(pz)
            self.life.player_state()["side_job_last"] = {"t": time.time(), "kind": pz["kind"], "level": pz["level"],      # お詫びの見積もり用
                                                          "solved": solved, "pay": pay}
            gain = self.life.train("work", puzzles.TRAIN[pz["level"]] * (1.0 if solved else 0.3 * puzzles.progress(pz)))
            k2 = puzzles.SKILL_MIX.get(pz["kind"])          # タイピングは文章のスキルも少し伸びる
            gain2 = self.life.train(k2, 0.5 * puzzles.TRAIN[pz["level"]] * (1.0 if solved else 0.3 * puzzles.progress(pz))) if k2 else 0
            p = self.presence.rec()
            if p["mode"] == "busy":
                p["mode"] = "none"
        fast = puzzles.fast(pz, sec)
        near = self.target(cid)
        task = {"solved": solved, "fast": fast, "miss": pz["miss"], "sec": round(sec), "pay": pay, "kind": pz["kind"],
                "level": pz["level"], "view": puzzles.view(pz, reveal=not solved), "stamina": used, "tired": tired}
        if not near:                # 一人で: 黙々と. あなたの記録だけ
            r = self.my_entry("side_job", "内職", "🧵", "%sの内職を%s。%s円になった%s" % (
                puzzles.KINDS[pz["kind"]], "仕上げた" if solved else "途中でやめた", format(pay, ","), "（続けてやっているので、疲れが早い）" if tired else ""),
                money=mv, skill={k: v for k, v in (("work", gain), (k2, gain2)) if k and v} or None)
            r["task"] = task
            return r
        r = self.act("side_job", near, opts={
            "money": mv, "extra": {"amount": format(pay, ","), "ng": pz["miss"], "puzzle": puzzles.KINDS[pz["kind"]]},
            "ctx": {"task_solved": solved, "task_fast": fast, "task_miss": pz["miss"], "task_level": pz["level"], "pay": pay},
            "skill": {k: v for k, v in (("work", gain), (k2, gain2)) if k and v}})
        r["task"] = task
        return r

    def prompt_preview(self, cid=None):
        with self.lock:
            cid = self.target(cid)
            if not cid:
                raise ValueError("いまはそばに誰もいません")
            char = self.chars[cid]
            self.tick(char["id"])
            pos, neg, parts = self.build_prompt(char, self.state(char["id"]), datetime.now())
            return {"pos": pos, "neg": neg, "parts": promptedit_mod.blocks(self, parts, cid, None), "cid": cid}

    def prompt_blocks(self, entry_id, cid=None):
        """🧩 記録の層ごとのプロンプトと, それぞれの書き戻し先 (core/promptedit.py)."""
        with self.lock:
            cid, e = self.log_entry(entry_id, cid)
            if not e:
                raise KeyError("記録が見つかりません")
            return {"entry": e["id"], "cid": cid, "pos": e.get("pos", ""), "neg": e.get("neg", ""),
                    "parts": promptedit_mod.blocks(self, e.get("parts") or [], cid, e.get("action"), e.get("t"))}

    def save_prompt_blocks(self, cid, items):
        return promptedit_mod.save(self, cid, items)

    TRIAL_KEEP = 6

    def trial(self, cid=None, pos="", neg="", seed=None):
        """試し描き: ComfyUI で描くが, 画像はファイルにも索引にも記録にも残さない (メモリに直近の数枚だけ. 再起動で消える)."""
        if not (pos or "").strip():
            raise ValueError("Positive が空です")
        with self.lock:
            cid = cid if cid in self.chars else (self.target(cid) or "_trial")
            return {"job": self.enqueue(cid, None, pos, neg or "", seed, kind="trial")}

    def trial_image(self, jid):
        return (getattr(self, "trials", None) or {}).get(jid)

    def boot_view(self):
        applied, self.lab_applied = self.lab_applied, None
        return {"lab": bool(self.lab), "lab_applied": applied, "settings": self.settings, "params": self.params, "worlds": self.worlds_view(), "relations": self.relations,
                "others": self.others_list(), "defs": self.defs_list(), "people": self.street.unregistered(), "catalog": dict(items_mod.Items.catalog(adult=self.intimacy.on()), recipes=body_mod.recipes_catalog()), "outfits": self.wardrobe.catalog_view(), "poses": self.posing.catalog_view(), "prompts": [x for x in self.prompts.all() if self.intimacy.on() or not x["id"].startswith("intim.")], "newface": self.encounters.pools(), "puzzles": puzzles.catalog(), "persona_likes": items_mod.PERSONA_LIKES,
                "routine": {"days": self.offline.cfg()["days"], "labels": offline_mod.DO_LABEL, "meal_how": offline_mod.MEAL_HOW, "meal_places": offline_mod.MEAL_PLACES}, "actions": [a for a in self.actions if not a.get("intim") or self.intimacy.on()], "world": self.world,
                "characters": [{"id": c["id"], "name": c.get("name", ""), "persona_id": c.get("persona_id") or ""} for c in self.chars.values()],
                "character": self.char(), "placeholders": list(comfy.PLACEHOLDERS),
                "has_workflow": os.path.exists(store.dpath("workflow.json")), "minigames": self.minigames, "stage_slots": self.games.stage_slots(),
                "events": self.events, "approaches": [a for a in self.approaches if not a.get("intim") or self.intimacy.on()],
                "personas": [{k: p.get(k) for k in ("id", "name", "desc", "persona", "player_call", "first_person", "traits", "_custom")}
                             for p in sorted(self.personas.values(), key=lambda p: (
                                 PERSONA_ORDER.index(p["id"]) if p["id"] in PERSONA_ORDER else 99, p.get("name", "")))]}

    # ------------------------------------------------------------------ personas
    def persona_full(self, pid):
        p = self.personas.get(pid)
        if not p:
            raise KeyError("性格プリセットが見つかりません: %s" % pid)
        keys = keys_mod.all_keys(self.actions, self.minigames, self.approaches)
        if not self.intimacy.on():          # NSFW モードがオフ: 大人の場面のセリフのキーは出さない (A90)
            keys = {k: x for k, x in keys.items() if not keys_mod.is_intim(k)}
        return {"persona": p, "keys": keys}

    def save_persona(self, p):
        with self.lock:
            if not p.get("id") or not re.match(r"^[A-Za-z0-9_-]+$", p["id"]):
                raise ValueError("id は英数字・_・- で指定してください")
            lines = p.get("lines") or {}
            if not isinstance(lines, dict):
                raise ValueError("lines の形式が違います")
            p["lines"] = {k: [t for t in (v if isinstance(v, list) else [v]) if str(t).strip()]
                          for k, v in lines.items()}
            p["lines"] = {k: v for k, v in p["lines"].items() if v}
            store.save_persona(p)
            self.personas = store.load_personas()
            return self.personas[p["id"]]

    def reset_persona(self, pid):
        with self.lock:
            f = store.dpath("personas", pid + ".json")
            if os.path.exists(f):
                os.remove(f)
            self.personas = store.load_personas()
            return {"exists": pid in self.personas}

    # ------------------------------------------------------------------ editing
    def save_settings(self, obj):
        with self.lock:
            obj = dict(obj)
            if "active_character" in obj and obj["active_character"] not in self.chars:
                obj.pop("active_character")
            if "player_name" in obj:             # 以前の書き方: あなたの名前は player.name だけ
                name = obj.pop("player_name")
                if "player" not in obj:
                    obj["player"] = {"name": name}
            self.settings = store.deep_merge(self.settings, obj)
            store.save_settings(self.settings)
            if obj.get("nsfw") is False:         # NSFW モードを切った: 待っている大人の働きかけ・窓・場面をその場で片付ける (A90)
                self.intimacy.sweep(time.time())
            return self.settings

    def select_character(self, cid):
        """テストの道具: 「誰かと」の相手を, そばにいるかを問わずに選ぶ (画面からは set_target)."""
        self.char(cid)
        return self.save_settings({"active_character": cid})

    def save_character(self, c):
        with self.lock:
            if not c.get("id"):
                raise ValueError("id がありません")
            old = self.chars.get(c["id"]) or store.all_characters().get(c["id"])
            self._push_prompt_history(c, old)
            for k in ("icon", "icon_seed"):      # 設定を開いている間にできた顔のアイコンを, 古い画面の保存で消さない
                if k not in c and (old or {}).get(k):
                    c[k] = old[k]
            lifetype_mod.ensure(self, c, old)    # 生活の型: 無ければ付ける. 予定を手で書き換えたら, 作り直さない人 (custom) に
            if c["id"] in self.chars or c["id"] in store.load_cast():     # このワールドに現れている人だけ手元に
                self.chars[c["id"]] = c
            store.save_character(c)              # 定義は全体 (全ワールドに反映)
            self._sync_people_def(c)
            if c["id"] in self.chars and not self.intimacy.shown(c):
                self.intimacy.sweep(time.time(), [c["id"]])     # 年齢を 20 未満・空にした: 大人の働きかけ・窓・場面を片付ける (A90)
            return c

    @staticmethod
    def _push_prompt_history(c, old):
        """外見のプロンプトが変わったら履歴に残す (保存のたび. 履歴が無かった人は, 前の外見も先に残す)."""
        hist = list((old or {}).get("prompt_history") or [])
        if old and not hist:
            hist.insert(0, {"t": time.time() - 1, "pos": old.get("pos", ""), "neg": old.get("neg", "")})
        if not old or not hist or hist[0].get("pos") != c.get("pos") or hist[0].get("neg") != c.get("neg"):
            hist.insert(0, {"t": time.time(), "pos": c.get("pos", ""), "neg": c.get("neg", "")})
        c["prompt_history"] = hist[:200]

    NEW_STAGES = ("contact", "known", "absent", "random")

    def new_character(self, name, copy_from=None, stage="contact", pos=None, persona_id=None):
        """設定からキャラを追加する. stage: このワールドでのあなたとの間柄.
        contact = 連絡先を知っている / known = 知り合い / absent = このワールドには現れない (偶然の出会いを待つ) /
        random = くじ (新しいワールドを作るときと同じ割合). 同居はいきなりは選べない (仲を深めて提案する).
        どれを選んでも登録キャラになり, ほかのワールドでは出会いの候補・新しいワールドの顔ぶれの候補になる."""
        if stage not in self.NEW_STAGES:
            raise ValueError("間柄の指定が違います: %s" % stage)
        with self.lock:
            src = self.char(copy_from) if copy_from else self.char()
            cid = "c" + uuid.uuid4().hex[:8]
            p = self.personas.get(persona_id or "") or {}
            c = {"id": cid, "name": name or "新しいキャラ", "player_call": "", "first_person": "",
                 "persona_id": p.get("id", ""), "persona": p.get("persona", ""),
                 "pos": (pos or "").strip() or self.prompts.get("newface.base")["pos"], "neg": "", "outfit_default": src.get("outfit_default", ""),
                 # 予定: 写す元を選んだときだけ写す. 選ばなければ, 生活の型をくじで決めて作る (save_character → lifetype.ensure)
                 "schedule": copy.deepcopy(src.get("schedule", [])) if copy_from else [],
                 "default_activity": copy.deepcopy(src.get("default_activity", {})),
                 "clothes": wardrobe_mod.starter_entries(), "age": 20,
                 "prompt_history": [], "origin": {"type": "manual", "t": time.time(), "world": store.WORLD}}
            if stage == "random":
                ec = self.encounters.cfg()
                r = random.random()
                pc, pk = float(ec["start_contact"]), float(ec["start_known"])
                stage = "contact" if r < pc else "known" if r < pc + pk else "absent"
            self.save_character(c)                 # 定義は全体に (ほかのワールドでも出会い・顔ぶれの候補)
            if stage == "absent":
                return dict(c, _stage="absent")
            self.place_character(cid, stage)
            return dict(c, _stage=stage)

    # ---- キャラの定義は全体で 1 つ. ワールドには, そのうち現れている人 (顔ぶれ) の個体 (状態・ログ・間柄・関係) がある
    def defs_list(self):
        """キャラクターの定義全員 (全ワールド共通. どのワールドから見ても同じ). このワールドにいるか・どこに現れているか・どこから来たか."""
        worlds = store.load_worlds().get("worlds") or []
        wname = {w["id"]: w["name"] for w in worlds}
        casts = {w["id"]: store.load_cast(w["id"]) for w in worlds}
        defaults = set(store.default_character_ids()) if hasattr(store, "default_character_ids") else {"hina"}
        out = []
        for cid, c in store.all_characters().items():
            out.append({"id": cid, "name": c.get("name", ""), "persona_id": c.get("persona_id", ""), "pos": c.get("pos", ""),
                        "here": cid in self.chars, "stage": self.bonds.stage(cid) if cid in self.chars else None,
                        "worlds": [wname[w] for w, ids in casts.items() if cid in ids], "origin": self._origin(c, cid, wname, defaults)})
        out.sort(key=lambda x: (not x["here"], x["name"]))
        return out

    @staticmethod
    def _origin(c, cid, wname, defaults):
        """その定義がどこから来たか (なぞのキャラの出どころを確かめられるように)."""
        fmt = lambda t: datetime.fromtimestamp(t).strftime("%Y/%m/%d %H:%M") if t else "日時不明"  # noqa: E731
        met = c.get("met")
        if met:
            w = wname.get(met.get("world") or "", "")
            return "出会って登録（%s・%s%s）" % (fmt(met.get("t")), met.get("where") or "", "・" + w if w else "")
        org = c.get("origin") or {}
        if org.get("type") == "manual":
            w = wname.get(org.get("world") or "", "")
            return "設定で追加（%s%s）" % (fmt(org.get("t")), "・" + w if w else "")
        if cid in defaults:
            return "既定のキャラ"
        return "以前のデータから（いつ・どこで作ったかの記録なし）"

    def others_list(self):
        """このワールドにはまだ現れていない定義 (追加で「現れない」・くじで現れなかった人・ほかのワールドで作った人)."""
        here = set(self.chars)
        out = []
        for cid, c in store.all_characters().items():
            if cid not in here:
                out.append(dict(c, _worlds=[w["name"] for w in store.load_worlds().get("worlds") or []
                                            if cid in store.load_cast(w["id"])]))
        return out

    def place_character(self, cid, stage):
        """定義を, このワールドに出す (知り合い / 連絡先). 同居はいきなりは選べない."""
        if stage not in ("known", "contact"):
            raise ValueError("間柄の指定が違います: %s" % stage)
        with self.lock:
            c = store.all_characters().get(cid)
            if not c:
                raise KeyError("キャラの定義が見つかりません: %s" % cid)
            store.save_cast(store.load_cast() + [cid])
            self.chars[cid] = c
            self.bonds.set_stage(cid, stage)
            self.make_icon(cid)        # 顔のアイコン (まだ無ければ. 自動表示が切れていれば作らない)
            return dict(c, _stage=stage)

    # ------------------------------------------------------------------ 出会ったまだ登録していない人 (people.json) の編集
    def get_person(self, pid):
        """編集画面に出す, 未登録の人の定義. _pid で保存先 (people.json) を見分ける. アイコンは人の記録の側にある."""
        pr = self.street.people().get(pid)
        if not pr or pr.get("cid"):
            raise KeyError("その人が見つかりません（登録した人は、キャラの定義から編集します）")
        c = json.loads(json.dumps(pr["char"]))
        c["_pid"] = pid
        c["fashion"] = wardrobe_mod.fashion_of(c)       # 服の好み (無ければ初期値を見せる. 保存すれば書かれる)
        if pr.get("icon"):
            c["icon"] = pr["icon"]
        return c

    def save_person(self, pid, c):
        """未登録の人の定義を直す. 登録したら, 直した定義のまま入る (encounters.answer が写す).
        他ワールドの定義の人 (src def) は全体の定義そのものなので, ここでは直さない (定義の側を直すと写しも合う)."""
        with self.lock:
            ppl = self.street.people()
            pr = ppl.get(pid)
            if not pr or pr.get("cid"):
                raise KeyError("その人が見つかりません（登録した人は、キャラの定義から編集します）")
            src = pr.get("src") or {}
            if src.get("type") == "def" and src.get("id") in store.all_characters():
                raise ValueError("ほかのワールドで登録した人なので、キャラの定義の側で編集してください")
            old = pr["char"]
            c = {k: v for k, v in c.items() if not k.startswith("_") and k not in ("id", "met", "icon", "icon_seed")}
            self._push_prompt_history(c, old)
            lifetype_mod.ensure(self, c, old)
            if isinstance(c.get("fashion"), dict):
                c["fashion"] = wardrobe_mod.norm_fashion(c["fashion"])
            pr["char"] = c
            self.street.save_people(ppl)
            enc = self.encounters.pending()
            if enc and enc.get("pid") == pid:         # 登録を尋ねている最中なら, 尋ねている定義も直す
                enc["char"] = {k: v for k, v in json.loads(json.dumps(c)).items() if k not in ("prompt_history",)}
                p = self.personas.get(c.get("persona_id") or "") or {}
                enc["persona_name"] = p.get("name", "")
                self.life.save_player()
            return self.get_person(pid)

    def _sync_people_def(self, d):
        """全体の定義を直したら, まだ登録していない「他ワールドの定義の人」の写し (どのワールドの people.json も) を合わせる."""
        for f in glob.glob(store.dpath("worlds", "*", "people.json")):
            ppl = store.load(f, {}) or {}
            hit = False
            for pr in ppl.values():
                if not pr.get("cid") and (pr.get("src") or {}).get("type") == "def" and (pr.get("src") or {}).get("id") == d.get("id"):
                    pr["char"] = {k: v for k, v in json.loads(json.dumps(d)).items() if k not in ("prompt_history", "met", "id")}    # pick_new_face と同じ写し方
                    hit = True
            if hit:
                store.save(f, ppl)

    def delete_character(self, cid):
        """定義の抹消 (全ワールドに波及). どこかのワールドに現れている (知り合い・同居など) キャラは消せない. 変更はできる."""
        with self.lock:
            ws = store.worlds_with(cid)
            if ws:
                names = [w["name"] for w in store.load_worlds()["worlds"] if w["id"] in ws]
                raise ValueError("「%s」に現れているので削除できません（定義の変更はできます）" % "」「".join(names))
            if cid not in store.all_characters():
                raise KeyError("キャラの定義が見つかりません: %s" % cid)
            store.delete_character(cid)
            return {"ok": True}

    # ------------------------------------------------------------------ worlds
    def info_view(self):
        """情報タブ (12/05): ミニゲームの成績・雀荘のフリー卓の有無・暮らしの記録 (見えている数だけ. 家計簿の裏の記録は出さない)."""
        with self.lock:
            meta = store.load_worlds()
            w = next((x for x in meta.get("worlds") or [] if x.get("id") == store.WORLD), {})
            days = int((time.time() - float(w.get("created") or time.time())) // 86400) + 1
            stages = {}
            for cid in self.chars:
                lb = bonds_mod.STAGE_LABEL.get(self.bonds.stage(cid), "")
                stages[lb] = stages.get(lb, 0) + 1
            return {"games": self.games.stats(), "free": bool(self.freetable.data()["games"]),
                    "life": {"days": days, "world": w.get("name", ""), "diary": len(self.solo.diary_list()), "people": len(self.chars),
                             "stages": [{"label": k, "n": v} for k, v in stages.items() if k]}}

    def worlds_view(self):
        meta = store.load_worlds()
        return {"current": store.WORLD, "worlds": meta.get("worlds") or []}

    def create_world(self, name, copy_from=None, switch=True):
        """新しいワールド. copy_from を指定すればそのワールドの定義類とキャラ設定を複製 (状態・ログ・お金は引き継がない)."""
        with self.lock:
            meta = store.load_worlds()
            if copy_from and copy_from not in [w["id"] for w in meta["worlds"]]:
                raise KeyError("ワールドが見つかりません: %s" % copy_from)
            wid = "w" + uuid.uuid4().hex[:8]
            start = None
            if copy_from:
                store.init_world(wid, copy_from)
            else:
                # キャラの定義 (どのワールドで作ったかを問わない) から, くじで連絡先を知っている人・知り合いを決める
                cast, start = self.encounters.start_cast()
                store.init_world(wid, cast=cast)
            if copy_from:
                rel = store.load(store.dpath("worlds", copy_from, "relations.json"))
                if rel:
                    store.save(store.dpath("worlds", wid, "relations.json"), rel)
            # 新しいワールドでは, あなたは最初だれとも暮らしていない (登録したキャラとは連絡先を知っている仲)
            meta["worlds"].append({"id": wid, "name": (name or "").strip() or "新しいワールド", "created": time.time(), "alone": True})
            if start is not None:
                meta["worlds"][-1]["start_bonds"] = start
            store.save_worlds(meta)
            if switch:
                self.switch_world(wid)
            for cid in store.load_cast(wid):
                self.make_icon(cid)        # 最初から顔ぶれにいる人の顔のアイコン (まだ無ければ. 自動表示が切れていれば作らない)
            return {"id": wid, "worlds": self.worlds_view()}

    def export_world(self, wid=None, images=False, all_worlds=False):
        """セーブの書き出し (core/transfer.py). (ファイル名, zip) を返す. all_worlds なら丸ごと."""
        with self.lock:
            if all_worlds:
                fname, data, _ = transfer.export_all(images)
            else:
                fname, data, _ = transfer.export_world(wid or store.WORLD, images)
            return fname, data

    def import_world(self, data, name=None, apply_settings=False):
        """セーブの読み込み: 新しいワールドとして足す (切り替えはしない).
        丸ごとの zip は空の data のときだけ置き換える。設定・workflow は apply_settings のときだけ当てる."""
        with self.lock:
            r = transfer.import_world(data, name, apply_settings)
            lifetype_mod.migrate_defs()        # 以前の版のセーブ: 一緒に入ってきた定義に生活の型を付ける (ワールドの側は開いたときに)
            if r.get("replaced") and r.get("id"):
                store.WORLD = r["id"]          # 置き換えた先の開いていたワールドを開く
                self._open_world_fresh()       # 置き換える前のワールドの記憶 (状態・ログ) を捨てる. 残すと前の値で書き戻してしまう
            else:
                self.reload()                  # 一覧・性格・設定を読み直す (足した服・ポーズ・性格をすぐ使えるように)
            self.wardrobe.migrate_presets()    # 以前の版のセーブ: 上下の部品で表せる一式を, 組み合わせのプリセットの部品に (S62 段 2)
            self._load_index()                 # 足した画像を, 同じプロンプトの再利用に入れる
            r["worlds"] = self.worlds_view()
            return r

    def _shops_ready(self):
        """町のくじの店を引いて (一度だけ), 行き先の表に差し込む (core/geo.py の shops). ワールドが無ければ何もしない."""
        if not store.WORLD:
            return
        try:
            self.geo.shops()
        except Exception as e:  # noqa: BLE001 - 店が増えないだけで, ほかは動く
            print("[shops] %s" % e)

    def switch_world(self, wid):
        with self.lock:
            meta = store.load_worlds()
            if wid not in [w["id"] for w in meta["worlds"]]:
                raise KeyError("ワールドが見つかりません: %s" % wid)
            if wid == store.WORLD:
                return self.worlds_view()
            store.WORLD = wid
            store.init_world(wid)
            meta["current"] = wid
            store.save_worlds(meta)
            self._open_world_fresh()
            return self.worlds_view()

    def _open_world_fresh(self):
        """ワールドごとの記憶を捨てて読み直す (生成中のジョブは元のワールドのログへ書き戻す).
        ワールドを切り替えたとき・丸ごとのセーブで data を置き換えたとき."""
        self.states, self.logs, self.tasks = {}, {}, {}
        self._tasks_w = None
        self.life.player = None
        self.reload()
        lifetype_mod.world_step(self)
        self._shops_ready()

    def rename_world(self, wid, name):
        with self.lock:
            meta = store.load_worlds()
            for w in meta["worlds"]:
                if w["id"] == wid:
                    w["name"] = (name or "").strip() or w["name"]
                    store.save_worlds(meta)
                    return self.worlds_view()
            raise KeyError("ワールドが見つかりません: %s" % wid)

    def delete_world(self, wid):
        """ワールドを消す (キャラ設定・状態・ログ・お金). 画像は全体共通なので残す."""
        with self.lock:
            meta = store.load_worlds()
            ids = [w["id"] for w in meta["worlds"]]
            if wid not in ids:
                raise KeyError("ワールドが見つかりません: %s" % wid)
            if len(ids) <= 1:
                raise ValueError("最後のワールドは削除できません")
            if wid == store.WORLD:
                self.switch_world(next(i for i in ids if i != wid))
                meta = store.load_worlds()
            meta["worlds"] = [w for w in meta["worlds"] if w["id"] != wid]
            store.save_worlds(meta)
            shutil.rmtree(store.dpath("worlds", wid), ignore_errors=True)
            return self.worlds_view()

    # ------------------------------------------------------------------ relations (同じワールドのキャラ同士)
    def relation(self, a, b):
        """a から見た b. knows: 知っているか / kind: 関係 (自由記述) / affinity: 好感度 (0〜100)."""
        r = (self.relations.get(a) or {}).get(b) or {}
        return {"knows": bool(r.get("knows")), "kind": r.get("kind", ""), "affinity": float(r.get("affinity", 50))}

    def save_relations(self, cid, rels):
        """cid から見た他キャラとの関係をまとめて保存. rels: {b: {knows, kind, affinity}}."""
        with self.lock:
            self.char(cid)
            out = {}
            for b, r in (rels or {}).items():
                if b == cid or b not in self.chars:
                    continue
                out[b] = {"knows": bool(r.get("knows")), "kind": str(r.get("kind") or "").strip(),
                          "affinity": max(0.0, min(100.0, float(r.get("affinity", 50))))}
            self.relations[cid] = out
            store.save(store.wpath("relations.json"), self.relations)
            return self.relations

    def change_affinity(self, a, b, delta):
        """出来事などで a→b の好感度を動かす (知り合いになる)."""
        with self.lock:
            r = self.relation(a, b)
            r["knows"] = True
            r["affinity"] = max(0.0, min(100.0, r["affinity"] + delta))
            self.relations.setdefault(a, {})[b] = r
            store.save(store.wpath("relations.json"), self.relations)
            return r

    def relations_text(self, char):
        """LLM へ渡す「このキャラが知っている人」."""
        out = []
        for b, r in sorted((self.relations.get(char["id"]) or {}).items()):
            if not r.get("knows") or b not in self.chars:
                continue
            a = float(r.get("affinity", 50))
            feel = "大好き" if a >= 80 else "好意的" if a >= 60 else "普通" if a >= 40 else "苦手" if a >= 20 else "嫌い"
            out.append("%s（%s、%s）" % (self.chars[b].get("name", b), r.get("kind") or "知り合い", feel))
        return "、".join(out)

    def _check_conds(self, items, label):
        for it in items:
            try:
                cond.parse(it.get("when", ""))
            except ValueError as e:
                raise ValueError("%s: %s" % (label, e))

    def save_actions(self, actions):
        with self.lock:
            ids = [a.get("id") for a in actions]
            if any(not i for i in ids) or len(set(ids)) != len(ids):
                raise ValueError("行動 id が空か重複しています")
            for a in actions:
                self._check_conds([a] + list(a.get("reactions") or []), "行動「%s」" % a.get("name", a["id"]))
            self.actions = actions
            store.save(store.wpath("actions.json"), actions)
            return actions

    def save_params(self, params):
        with self.lock:
            ids = [p.get("id") for p in params]
            if any(not i for i in ids) or len(set(ids)) != len(ids):
                raise ValueError("パラメータ id が空か重複しています")
            for p in params:
                lab = "パラメータ「%s」" % p.get("name", p["id"])
                self._check_conds(p.get("rate_rules") or [], lab)
                self._check_conds(p.get("tags") or [], lab)
                self._check_conds((p.get("drift") or {}).get("mods") or [], lab)
            self.params = params
            store.save(store.wpath("params.json"), params)
            for cid in list(self.states):
                self.state(cid)
                self.save_state(cid)
            return params

    def save_world(self, world):
        with self.lock:
            self.world = world
            store.save(store.wpath("world.json"), world)
            return world

    def force_event(self, eid, cid=None):
        """テスト用: 出来事をいま起こす (条件・クールダウンは無視)."""
        with self.lock:
            char = self.char(cid)
            self.tick(char["id"])
            st = self.state(char["id"])
            rec = self.life.happen(char, st, time.time(), self.context(char, st, datetime.now()), force=eid)
            if not rec:
                raise KeyError("出来事が見つかりません: %s" % eid)
            self.save_state(char["id"])
            return rec

    def save_events(self, items):
        with self.lock:
            if not isinstance(items, list):
                raise ValueError("出来事は配列で指定してください")
            ids = [e.get("id") for e in items]
            if any(not i for i in ids) or len(set(ids)) != len(ids):
                raise ValueError("出来事の id が空か重複しています")
            self._check_conds(items, "出来事")
            self.events = items
            store.save(store.wpath("events.json"), items)
            return items

    def save_approaches(self, items):
        with self.lock:
            if not isinstance(items, list):
                raise ValueError("働きかけは配列で指定してください")
            ids = [e.get("id") for e in items]
            if any(not i for i in ids) or len(set(ids)) != len(ids):
                raise ValueError("働きかけの id が空か重複しています")
            self._check_conds(items, "働きかけ")
            self.approaches = items
            store.save(store.wpath("approaches.json"), items)
            return items

    def save_minigames(self, items):
        with self.lock:
            if not isinstance(items, list):
                raise ValueError("ミニゲーム定義は配列で指定してください")
            ids = [g.get("id") for g in items]
            if any(not i for i in ids) or len(set(ids)) != len(ids):
                raise ValueError("ミニゲームの id が空か重複しています")
            for g in items:
                if g.get("kind") not in games.KINDS:
                    raise ValueError("「%s」の kind は %s のどれかです" % (g.get("name", g["id"]), " / ".join(games.KINDS)))
                for k in ("require", "when"):
                    cond.parse(g.get(k, ""))
                if g.get("needs") not in (None, "", "none") and g["needs"] not in games.NEEDS:
                    raise ValueError("「%s」の needs は none / %s のどれかです" % (g.get("name", g["id"]), " / ".join(games.NEEDS)))
                if g.get("privacy") not in (None, "") and g["privacy"] not in games.PRIVACY:
                    raise ValueError("「%s」の privacy は public / private のどちらかです" % g.get("name", g["id"]))
                for ev, lines in (g.get("lines") or {}).items():
                    self._check_conds(lines, "「%s」の %s" % (g.get("name", g["id"]), ev))
                if g["kind"] in games.STRIP_KINDS and not g.get("stages"):
                    raise ValueError("「%s」の stages が空です" % g.get("name", g["id"]))
                if g["kind"] == "daifugo":                  # 大富豪: 席は 3 か 4・局数は 1 / 3 / 5
                    if int(g.get("seats") or 4) not in (3, 4):
                        raise ValueError("「%s」の seats は 3 か 4 です" % g.get("name", g["id"]))
                    if int(g.get("rounds") or 3) not in games.DF.ROUNDS:
                        raise ValueError("「%s」の rounds は 1 / 3 / 5 のどれかです" % g.get("name", g["id"]))
                elif g["kind"] in games.TABLE_KINDS:          # 4 人麻雀: 席は 4・長さは東風戦 / 半荘
                    if int(g.get("seats") or 4) != 4:
                        raise ValueError("「%s」の seats は 4 だけです" % g.get("name", g["id"]))
                    if (g.get("length") or "tonpu") not in games.MJ4.LENGTH:
                        raise ValueError("「%s」の length は tonpu / hanchan のどちらかです" % g.get("name", g["id"]))
            self.minigames = items
            store.save(store.wpath("minigames.json"), items)
            for st in self.states.values():   # 消えたゲームの進行中状態は破棄
                if st.get("game") and st["game"].get("id") not in ids:
                    st["game"] = None
            return items

    def save_workflow(self, wf):
        found = comfy.validate_workflow(wf)
        store.save(store.dpath("workflow.json"), wf)
        return found

    def set_params(self, values, cid=None):
        with self.lock:
            char = self.char(cid)
            st = self.state(char["id"])
            for k, v in values.items():
                p = self.param_def(k)
                if p:
                    st["params"][k] = self._clamp(p, float(v))
            self.save_state(char["id"])

    def reset_state(self, cid=None):
        with self.lock:
            char = self.char(cid)
            self.states.pop(char["id"], None)
            p = store.wpath("state", char["id"] + ".json")
            if os.path.exists(p):
                os.remove(p)
            self.state(char["id"])
            self.save_state(char["id"])

    def clear_override(self, cid=None):
        with self.lock:
            char = self.char(cid)
            self.state(char["id"])["override"] = None
            self.save_state(char["id"])

    def album(self, cid=None, key=None, path=None):
        """アルバム: シチュエーション (= 合成後のプロンプト) ごとのまとまり. key を指定すればその中の画像.
        path (表示中の画像): その画像と同じプロンプトのまとまり (誰の画像かは問わない. 見つからなければ空)."""
        if path and not key:
            im = next((im for c in self.chars for e in self.log(c) for im in e.get("images") or [] if im.get("path") == path), None)
            key = self.prompt_key(im.get("pos", ""), im.get("neg", "")) if im else "-"
        groups = {}
        for e in (e for c in ([cid] if cid in self.chars else list(self.chars)) for e in self.log(c)):   # 全員分 (cid で絞れる)
            for im in e.get("images") or []:
                if not os.path.exists(store.dpath("images", *im["path"].split("/"))):
                    continue
                k = self.prompt_key(im.get("pos", ""), im.get("neg", ""))
                if key and k != key:
                    continue
                g = groups.setdefault(k, {"key": k, "items": []})
                g["items"].append({"path": im["path"], "seed": im.get("seed"), "t": im.get("t") or e["t"], "pos": im.get("pos", ""),
                                   "neg": im.get("neg", ""), "entry": {k2: e.get(k2) for k2 in ("id", "t", "text", "action_name", "icon", "scene")}})
        if key:
            g = groups.get(key) or {"key": key, "items": []}
            g["items"].sort(key=lambda x: -x["t"])
            return g
        out = []
        for g in groups.values():
            last = max(g["items"], key=lambda x: x["t"])
            labels = {}
            for it in g["items"]:
                lb = "%s%s・%s" % (it["entry"].get("icon") or "", it["entry"].get("action_name") or "", it["entry"].get("scene") or "")
                labels[lb] = labels.get(lb, 0) + 1
            out.append({"key": g["key"], "count": len(g["items"]), "t": last["t"], "cover": last["path"],
                        "label": max(labels, key=labels.get), "pos": last["pos"]})
        out.sort(key=lambda x: -x["t"])
        return {"groups": out}

    def gallery_people(self):
        """ギャラリーで選べる人: 画像 (ファイルが残っているもの) が 1 枚以上ある人と, その枚数. 名前順ではなく枚数の多い順."""
        out = []
        for cid, c in self.chars.items():
            n = sum(1 for e in self.log(cid) for im in e.get("images") or []
                    if os.path.exists(store.dpath("images", *im["path"].split("/"))))
            if n:
                out.append({"id": cid, "name": c.get("name", cid), "count": n})
        out.sort(key=lambda x: -x["count"])
        return {"people": out}

    def delete_image(self, path):
        return self.delete_images([path])

    def delete_images(self, paths):
        """気に入らない画像を消す (まとめて): ファイル・索引・全キャラのログから取り除く. 一枚でも消せないものがあれば何も消さない."""
        with self.lock:
            paths = list(dict.fromkeys(p for p in paths or [] if p))
            if not paths:
                raise ValueError("消す画像が選ばれていません")
            fulls = []
            for path in paths:
                full = store.dpath("images", *[p for p in path.split("/") if p and p != ".."])
                if not full.startswith(store.dpath("images")) or not path.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                    raise ValueError("消せない画像です: %s" % path)
                fulls.append(full)
            for full in fulls:
                if os.path.exists(full):
                    os.remove(full)
            gone = set(paths)
            for k in list(self.img_index):
                self.img_index[k] = [im for im in self.img_index[k] if im["path"] not in gone]
                if not self.img_index[k]:
                    del self.img_index[k]
            store.save(store.dpath("images", "index.json"), self.img_index)
            # 画像は全ワールド共通なので, 他のワールドのログからも外す
            for f in glob.glob(store.dpath("worlds", "*", "log", "*.json")):
                cid = os.path.splitext(os.path.basename(f))[0]
                here = os.path.normcase(os.path.dirname(f)) == os.path.normcase(store.wpath("log"))
                log = self.log(cid) if here else store.load(f, [])
                changed = False
                for e in log:
                    if any(im["path"] in gone for im in e.get("images") or []):
                        e["images"] = [im for im in e["images"] if im["path"] not in gone]
                        changed = True
                    if e.get("image") in gone:
                        e["image"] = e["images"][-1]["path"] if e.get("images") else None
                        changed = True
                if changed:
                    self.save_log(cid) if here else store.save(f, log)
            return {"ok": True, "deleted": len(paths)}

    def log_page(self, who=None, offset=0, limit=60, images_only=False):
        """あなたの時系列のページ (who で人を絞る. "me" は一人の時間だけ)."""
        items, total = self.timeline(who, offset, limit, images_only)
        return {"total": total, "items": items}
