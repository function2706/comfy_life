"""場所の位置と移動 (マップの段階 1: 距離と移動時間. 地図の画面はまだ無い).

- 位置: ワールドごとに, 行き先 (core/places.py の表)・あなたの家・相手の家・職場の位置 (km) を決めておく (geo.json).
  ランダムだが現実的な決まりに沿う: 駅前を真ん中に, 商店街・カフェ・本屋・食べ物屋は駅のまわり. あなたの家は住宅地
  (駅まで歩いて 6〜20 分ほど), 公園・コンビニ・スーパー・河川敷は家の近く. モール・家電量販店・病院は少し離れていて,
  水族館・遊園地・海・山は電車で行く距離. 職場は電車で通う距離. 相手の家は, たいてい同じ町 (ときどき何駅か先).
  まだ位置の無い場所は, 初めて引いたときに決める (以前のワールドも, 次に開いたときにそろう. 過去の記録には触れない).
- 移動のしかた: 歩く (時間と体力. 雨・雪だと遅い) / 電車・バス (駅・停留所まで歩く + 次の便を待つ + 乗る + 運賃.
  便は朝夕に多く夜は少ない. 0:30〜5:00 は走っていない). 近い場所は歩くだけ.
- 移動は画面の時間どおりに進む (リアルタイム). 出かけると「〇〇へ移動中」になり, 着くまで買い物・約束・その場所でのことは
  できない (スマホは使える). 帰るときも「家へ移動中」になり, 着いてから家にいる. 記録は player.json の presence:
  pos (いまいる場所), travel ({from, to, how, t0, arr, fare, dir: go / home, then}), arrived (着いた時刻), left (出た時刻).
"""
import math
import os
import random
import time
from datetime import datetime, timedelta

from . import places as places_mod
from . import season as season_mod
from . import store
from . import roads as roads_mod
from . import transit as transit_mod

ROAD = 1.3                 # 道のり / 直線
WALK_KMH = 4.5
RUN_KMH = 8.0
WALK_MAX_MIN = 180         # これより長く歩く道は選べない (始発を待つ)
INSTANT = os.environ.get("KURASHI_LAB") == "nsfw"     # 移動に時間をかけない: NSFW の確かめ用の起動 (tools/nsfw_lab.py) と
                                                     # テスト (tools/testclock.py. 移動そのものは tools/test_geo.py で)
EV_DELAY, EV_DOZE, EV_JAM, EV_FLAT = 0.04, 0.15, 0.03, 0.015      # 途中の出来事の起きやすさ (1 回あたり. EV_DELAY は路線の遅れの倍率: transit.DELAY_DAY)
FLAT_FIX = 1000
HOW_LABEL = {"walk": "徒歩", "transit": "電車・バス", "run": "走って", "bike": "自転車", "car": "車", "taxi": "タクシー"}
BIKE_KMH, BIKE_MAX_MIN = 15.0, 90
CAR_ADD = 6.0              # 車: 乗り込む・停める分 (分)
JAM = 1.35                 # 朝夕の渋滞 (車・タクシー)
GAS_PER_KM = 12            # ガソリン代 (円/km)
TAXI_BASE, TAXI_KM = 500, 400
FARE_NOTE = {"transit": "交通費", "taxi": "タクシー代", "car": "ガソリン・駐車場", "walk": "交通費", "bike": "交通費", "run": "交通費"}
FREE_PARKING = ("park", "riverside", "convenience", "supermarket", "mall", "electronics", "car_dealer", "driving_school", "clinic", "sports_shop",
                "office", "hill")

# 位置の決まり: (基準, 最小 km, 最大 km). 基準は station (駅前) か home (あなたの家)
NEAR_STATION = ("shopping_street", "cafe", "drugstore", "bookstore", "teishoku", "ramen", "fastfood", "family", "restaurant", "bakery")
RULES = dict({k: ("station", 0.08, 0.6) for k in NEAR_STATION},
             town=("station", 0.2, 0.5), park=("home", 0.15, 0.6), convenience=("home", 0.1, 0.45),
             supermarket=("home", 0.25, 0.8), riverside=("home", 0.4, 1.2), clinic=("station", 0.5, 1.8),
             mall=("station", 2.0, 5.0), electronics=("station", 1.8, 4.5), hill=("station", 3.0, 7.0),
             aquarium=("station", 12.0, 35.0), amusement=("station", 12.0, 35.0), beach=("station", 25.0, 60.0),
             mountain=("station", 25.0, 60.0), office=("station", 3.0, 20.0), car_dealer=("station", 2.0, 6.0),
             driving_school=("station", 1.5, 5.0), boutique=("station", 0.1, 0.7), used_clothes=("station", 0.2, 1.0),
             costume_shop=("station", 0.2, 0.9), kimono_shop=("station", 0.1, 0.6), sports_shop=("station", 1.5, 4.5),
             soba=("station", 0.02, 0.15), gyudon=("station", 0.05, 0.35), greengrocer=("shopping_street", 0.0, 0.2),
             butcher=("shopping_street", 0.0, 0.2), fishmonger=("shopping_street", 0.0, 0.25),
             jansou=("station", 0.1, 0.8), adult_shop=("station", 0.2, 1.0), love_hotel=("station", 0.15, 0.9))
# あとから足した種類 (町のくじと同じとき. 12/02): 位置はワールドと場所ごとの乱数で決める (ほかのくじの並びを動かさない)
LATE_KINDS = ("soba", "gyudon", "greengrocer", "butcher", "fishmonger", "bakery", "jansou", "adult_shop", "love_hotel")
HOME_KM = (0.35, 1.15)     # あなたの家と駅の距離
CHAR_NEAR, CHAR_FAR = (0.3, 2.5), (4.0, 20.0)
CHAR_FAR_P = 0.2


def drive_min(km):
    """車で走る時間 (分): 10 km までは街なか, その先は幹線道路."""
    return min(km, 10.0) / 25.0 * 60 + max(0.0, km - 10.0) / 55.0 * 60


def _hour(t):
    d = datetime.fromtimestamp(t)
    return d.hour + d.minute / 60.0


class Geo:
    def __init__(self, app):
        self.app = app
        self._cache = None
        self.last_refund = 0         # 直前に移動を途中でやめたとき, 払わずに済んだ分 (画面の文に)
        self.transit = transit_mod.Transit(self)

    # ------------------------------------------------------------------ 位置
    def rec(self):
        if self._cache is None or self._cache[0] != store.WORLD:
            self._cache = (store.WORLD, store.load(store.wpath("geo.json"), {}) or {})
            places_mod.apply(self._cache[1].get("shops"))         # このワールドの店 (町のくじ. まだ引いていなければ, どの町にもある店だけ)
        r = self._cache[1]
        r.setdefault("pts", {})
        return r

    def save(self):
        store.save(store.wpath("geo.json"), self.rec())

    @staticmethod
    def _ring(base, lo, hi, rnd=None):
        rnd = rnd or random
        a = rnd.uniform(0, 2 * math.pi)
        d = rnd.uniform(lo, hi)
        return [round(base[0] + d * math.cos(a), 3), round(base[1] + d * math.sin(a), 3)]

    def _make(self, pid):
        if pid == "station":
            return {"xy": [0.0, 0.0], "acc": 0.0}
        if pid == places_mod.HOME_ME:
            xy = self._ring([0, 0], *HOME_KM)
            return {"xy": xy, "acc": round(math.hypot(*xy), 3)}         # 家から駅まで歩く
        if places_mod.is_home(pid):
            far = random.random() < CHAR_FAR_P
            xy = self._ring([0, 0], *(CHAR_FAR if far else CHAR_NEAR))
            return {"xy": xy, "acc": round(math.hypot(*xy), 3) if not far else round(random.uniform(0.2, 1.0), 3)}
        base, lo, hi = places_mod.rule_of(pid) or RULES.get(pid, ("station", 0.3, 1.5))     # 2 店目以降は店ごとの決まり (A10)
        if not places_mod.fixed(pid) or pid in LATE_KINDS:     # 町のくじの店・あとから足した種類: ワールドと店ごとの乱数で (ほかのくじの並びを動かさない)
            rnd = random.Random("shop-pt:%s:%s" % (store.WORLD, pid))
            b = self.pt(base) if base not in ("home", "station") else {"xy": [0.0, 0.0], "acc": 0.0}
            xy = self._ring(b["xy"], lo, hi, rnd)
            d0 = math.hypot(*xy)
            acc = d0 if d0 < 2.0 else math.hypot(xy[0] - b["xy"][0], xy[1] - b["xy"][1]) + float(b.get("acc", 0.3))
            return {"xy": xy, "acc": round(acc, 3)}
        bxy = self.pt(places_mod.HOME_ME)["xy"] if base == "home" else [0.0, 0.0]
        xy = self._ring(bxy, lo, hi)
        d0 = math.hypot(*xy)
        acc = d0 if d0 < 2.0 else random.uniform(0.15, 0.7)      # 駅の近くなら駅まで. 遠い場所は最寄りの駅・停留所まで
        return {"xy": xy, "acc": round(acc, 3)}

    def pt(self, pid):
        pid = pid or places_mod.HOME_ME
        if pid.startswith("pt:"):               # 移動の途中の地点 ("pt:x,y" / 駅で降りたところなら "pt:x,y,0.05". 覚えておかない)
            v = [float(x) for x in pid[3:].split(",")]
            return {"xy": v[:2], "acc": v[2] if len(v) > 2 else 0.3}
        if pid.startswith("st:") or pid == "st":
            st = self.transit.net()["stations"].get(pid)
            if st:
                return {"xy": st["xy"], "acc": 0.0}
        r = self.rec()
        if pid not in r["pts"]:
            r["pts"][pid] = self._make(pid)
            self.save()
        return r["pts"][pid]

    def ensure(self):
        """表の行き先と知っている相手の家に, 位置をそろえる (以前のワールドの遡及も, ここで一度だけ)."""
        r = self.rec()
        n = len(r["pts"])
        for pid in ["station", places_mod.HOME_ME] + list(places_mod.PLACES):
            if pid not in r["pts"]:
                r["pts"][pid] = self._make(pid)
        for cid in self.app.chars:
            if self.app.bonds.stage(cid) != "known" and "home:" + cid not in r["pts"]:
                r["pts"]["home:" + cid] = self._make("home:" + cid)
        if len(r["pts"]) != n:
            self.save()

    def shops(self):
        """町のくじの店を表に差し込む. くじは路線網ができたときに一度だけ引いて残す (draw_shops. 以前のワールドも, 次に路線網を
        使ったときに). 路線網はここでは作らない (作る時期が早まると, あとで決まる場所 (相手の家など) が網に入らなくなる)."""
        r = self.rec()
        if "shops" not in r:
            net = r.get("net") or {}
            if net.get("v") == transit_mod.NET_V:
                self.draw_shops(net)
            return r.get("shops") or {}
        if places_mod.WORLD_SHOPS != r["shops"]:
            places_mod.apply(r["shops"])
        self.ensure()
        return r["shops"]

    def draw_shops(self, net):
        """町のくじ (一度だけ): 駅は路線網の鉄道の駅 (中央駅と遠い施設の駅を除き, 中央駅から STATION_KM まで).
        施設は places.FACILITY_SPOTS. 引いたら残して, 表に差し込み, 位置を決める."""
        r = self.rec()
        if "shops" in r:
            return r["shops"]
        rail = {s for ln in net["lines"] if ln.get("kind") == "rail" and not ln.get("of") for s in ln.get("seq") or []}
        sts = []
        for sid, st in sorted(net["stations"].items()):
            km = math.hypot(*st["xy"])
            if sid in rail and sid != "station" and not st.get("for") and km < places_mod.STATION_KM:
                sts.append((sid, st["name"], round(km, 2)))
        rnd = random.Random("shops:%s" % store.WORLD)
        r["shops"] = places_mod.draw_shops(rnd, sts, list(places_mod.FACILITY_SPOTS), have=r["pts"])
        places_mod.apply(r["shops"])
        self.ensure()
        self.save()
        return r["shops"]

    def road(self, a, b):
        """a→b の道 (core/roads.py の path: km・踏切の数・渡る橋・大通りの割合)."""
        if a == b:
            return {"km": 0.0, "cross": 0, "bridge": None, "art": 0.0}
        return self.transit.roads.path(self.pt(a)["xy"], self.pt(b)["xy"])

    def km(self, a, b):
        """道のりの距離 (km. 川は橋を渡る)."""
        return self.road(a, b)["km"]

    @staticmethod
    def _hol(t):
        return datetime.fromtimestamp(t or time.time()).weekday() >= 5

    def cross_min(self, p, t):
        """道 p の踏切の待ち (分. 見込み)."""
        return p["cross"] * roads_mod.Roads.cross_wait(_hour(t or time.time()), self._hol(t)) if p["cross"] else 0.0

    def drive(self, p, t):
        """車で走る時間 (分. 乗り込む・停める分は別): 大通りの割合と時間帯の混み, 踏切."""
        t = t or time.time()
        return roads_mod.Roads.drive_min(p["km"], p["art"], _hour(t), self._hol(t)) + self.cross_min(p, t)

    def jam_note(self, p, t):
        t = t or time.time()
        return "渋滞" if roads_mod.Roads.jam(_hour(t), self._hol(t)) and p["art"] >= 0.3 else ""

    # ------------------------------------------------------------------ 経路
    def walk_min(self, a, b, t=None, run=False):
        p = self.road(a, b)
        m = p["km"] / (RUN_KMH if run else WALK_KMH) * 60
        w = self._weather(t)
        return m * season_mod.slow("walk", w) + self.cross_min(p, t)        # 雨 1.15 倍・雪 1.3 倍 (S39)

    def _weather(self, t):
        from .outdoor import weather
        return weather(datetime.fromtimestamp(t or time.time()))["id"]

    @staticmethod
    def fare(km):
        return int(min(1500, 150 + 20 * km) / 10) * 10

    def _vehicle_ok(self, vid, a, t=None):
        """その乗り物で a から出られるか: 持っていて, t に a に置いてある (車は免許も)."""
        app = self.app
        if app.items.count(vid) <= 0 or self.veh_at(vid, t) != a:
            return False
        return vid != "car" or app.quals.has("drive")

    def veh_at(self, vid, now=None):
        """乗り物の置いてある場所 (乗って出かければ, 行った先に置いてある).
        記録は出たときに行き先へ書くので, 乗っている途中は「いまの地点」(途中で行き先を変えるとき, その場から乗って行ける)."""
        at = self.rec().setdefault("veh", {}).get(vid, places_mod.HOME_ME)
        now = now or time.time()
        tr = self.travel()
        if not tr or now >= tr["arr"]:
            return at
        if tr.get("legs"):                       # 経路: 乗る前は出たところ, 乗っている途中ならいまの地点
            for x in tr["legs"]:
                if x.get("veh") == vid:
                    if now <= x["t0"]:
                        return x["from"]
                    if now < x["t1"]:
                        return self.midway(now) or x["to"]
            return at
        if tr["how"] == {"bicycle": "bike", "car": "car"}.get(vid) or tr.get("push") == vid:     # 乗っている / 押して歩いている
            return self.midway(now) or tr["to"]
        return at

    @staticmethod
    def parking(pid):
        """車を停めるお金 (行き先ごと. 家・郊外の店・職場はただ)."""
        rl = places_mod.rule_of(pid) or ("", 0, 0)
        if places_mod.is_home(pid or "") or pid in FREE_PARKING or rl[0] == "home" or rl[0] in FREE_PARKING or rl[1] >= 1.0:   # 住宅街・郊外の店も
            return 0
        if pid in ("aquarium", "amusement", "beach", "mountain", "hill"):
            return 1000
        return 400

    def options(self, a, b, t=None, pair=False, known=None):
        """a → b の行き方 (目安). {km, modes: {how: {min, fare, ok, note}}, walk, transit, best}.
        modes: walk (いつも) / transit (1.2 km より遠く, 歩くより早ければ) / bike・car (持っていて, a に置いてあれば) / taxi (いつでも. 高い).
        pair: 相手と一緒の移動 (F13). 自転車は二人で乗れないので出さない (駅まで自転車の経路も). 車・タクシーは二人で乗れる."""
        t = t or time.time()
        p = self.road(a, b)
        km = p["km"]
        h = _hour(t)
        wx = self._weather(t)
        wet = wx in ("rain", "snow")
        walk = self.walk_min(a, b, t)
        modes = {"walk": {"min": round(walk), "fare": 0, "ok": walk <= WALK_MAX_MIN,
                          "note": "" if walk <= WALK_MAX_MIN else "歩いて行くには遠すぎる（%d時間を超える）" % (WALK_MAX_MIN // 60)}}
        routes = self.routes(a, b, t, pair, known=known) if km > 1.2 else []
        if pair:
            pass                                               # 一緒の移動: 自転車は出さない (自転車は置いた所に残る. 取りに行くのは F14)
        elif km > 0 and self._vehicle_ok("bicycle", a, t):    # 自転車は近場でも乗れる
            m = km / BIKE_KMH * 60 * season_mod.slow("bike", wx) + self.cross_min(p, t)
            modes["bike"] = {"min": round(m), "fare": 0, "ok": m <= BIKE_MAX_MIN,
                             "note": ("自転車で行くには遠すぎる（%d分を超える）" % BIKE_MAX_MIN) if m > BIKE_MAX_MIN else "雪の中を走る" if wx == "snow" else "雨の中を走る" if wet else ""}
        elif km > 0 and self.app.items.count("bicycle") > 0:  # 持っているが, ここには無い: どこに置いてあるかを出す (行けば乗れる)
            m = km / BIKE_KMH * 60 * season_mod.slow("bike", wx) + self.cross_min(p, t)
            modes["bike"] = {"min": round(m), "fare": 0, "ok": False,
                             "note": "自転車は%sに置いてある" % self.app.places.label(self.veh_at("bicycle", t))}
        if km > 0.3 and self._vehicle_ok("car", a, t):
            m = CAR_ADD + self.drive(p, t)
            modes["car"] = {"min": round(m), "fare": self.gas(km) + self.parking(b), "ok": True, "note": self.jam_note(p, t)}
        elif km > 0.3 and self.app.items.count("car") > 0 and self.app.quals.has("drive"):   # 持っているが, ここには無い
            m = CAR_ADD + self.drive(p, t)
            modes["car"] = {"min": round(m), "fare": self.gas(km) + self.parking(b), "ok": False,
                            "note": "車は%sに置いてある" % self.app.places.label(self.veh_at("car", t))}
        # 電車・バスの道は, 歩き・使える自転車・車で着くより早いものだけ (F48: 夜中, 自転車 10 分の所へ始発を 5 時間待つ道が出ていた).
        # 歩いても行けない遠い所なら, 始発を待つ道も出る (注「始発を待つ」つき)
        direct = min([m["min"] for k, m in modes.items() if k in ("walk", "bike", "car") and m["ok"]] or [float("inf")])
        ran = bool(routes)
        routes = [r for r in routes if r["min"] < direct]
        if routes and routes[0]["min"] < walk * 0.9:
            r0 = routes[0]
            modes["transit"] = {"min": r0["min"], "fare": r0["fare"], "ok": True, "note": r0["note"]}
        elif km > 1.2 and not ran and walk > 30:
            modes["transit"] = {"min": 0, "fare": 0, "ok": False, "note": "いまは電車・バスで行けない（走っていない時間）"}
        if km > 0.5:
            night = h >= 22 or h < 5
            m = (15 if night else 7) + self.drive(p, t)
            fare = int((TAXI_BASE + TAXI_KM * max(0.0, km - 1.0)) * (1.2 if night else 1.0) / 10) * 10
            modes["taxi"] = {"min": round(m), "fare": fare, "ok": True, "note": "深夜料金" if night else ""}
        out = {"km": round(km, 2), "modes": modes, "walk": modes["walk"], "transit": modes.get("transit"),
               "routes": [self.route_view(r, t) for r in routes]}
        out["best"] = self._best(modes, carry=a != places_mod.HOME_ME)
        return out

    @staticmethod
    def _best(modes, carry=False):
        """おまかせ: 近ければ歩く (15 分まで). ほかは, 行ける中でいちばん早いもの (タクシーは, ほかに無いときだけ).
        carry: 出先 (家の外) に自分の車・自転車があれば, それに乗って行く (置いたままにしない)."""
        if carry:
            for k in ("car", "bike"):
                if k in modes and modes[k]["ok"]:
                    return k
        if modes["walk"]["ok"] and modes["walk"]["min"] <= 15:
            return "walk"
        ok = [(m["min"], k) for k, m in modes.items() if m["ok"] and k != "taxi"]
        if ok:
            return min(ok)[1]
        return "taxi" if "taxi" in modes else "walk"

    def leg(self, a, b, how, t, rand=True, pair=False):
        """実際の移動 1 回: {how, min, fare, wait (待った分), note}. 行けなければ ValueError.
        rand: 待ちの揺らぎと, 途中の出来事 (遅延・渋滞・パンク・乗り過ごし) を入れる. pair: 相手と一緒 (自転車は使わない)."""
        r = self._leg(a, b, how, t, rand, pair)
        return self._event(r, a, b, t) if rand else r

    def _event(self, r, a, b, t):
        """移動の途中の出来事 (まれ. 補正なし): 車・タクシーの事故渋滞 / 自転車のパンク (押して歩く. 修理代). 時間とお金が足され, note に残る.
        電車・バスの遅れと乗り過ごしは, 経路を進めるところ (ride_out. 遅れは路線ごとの出来事) で."""
        how = r["how"]
        notes = [r["note"]] if r["note"] else []
        if how in ("car", "taxi") and random.random() < EV_JAM:
            d = random.uniform(10, 30)
            r["min"] += d
            r["fare"] += int(d * 40 / 10) * 10 if how == "taxi" else 0
            notes.append("事故で道が混んでいた（%d分）" % round(d))
        elif how == "bike" and random.random() < EV_FLAT:
            part = random.uniform(0.2, 0.8)          # 途中でパンク: 残りは押して歩く
            r["flat"] = [r["min"] * part, self.walk_min(a, b, t) * (1 - part)]     # こいだ分 / 押して歩いた分 (区間の表示に)
            r["min"] = sum(r["flat"])
            r["fare"] += FLAT_FIX
            notes.append("自転車がパンクして、押して歩いた（修理代%d円）" % FLAT_FIX)
        r["note"] = "。".join(notes)
        return r

    def _leg(self, a, b, how, t, rand, pair=False):
        if pair and how == "bike":
            raise ValueError("二人では自転車に乗れません")
        o = self.options(a, b, t, pair, known=t if rand else None)
        if how in (None, "", "auto"):
            how = o["best"]
        if how == "run":
            return {"how": "run", "min": self.walk_min(a, b, t, run=True), "fare": 0, "wait": 0.0, "note": ""}
        modes = o["modes"]
        if how == "transit" and not modes.get("transit"):
            if not modes["walk"]["ok"]:           # 遠いのに電車・バスの候補が無い: 走っていない時間 (始発を待つより歩くほうが早い, と比べて落ちた)
                raise ValueError("いまは電車・バスで行けません（走っていない時間）")
            how = "walk"                          # 近い, または歩くほうが早い: 歩く
        if how not in modes and not str(how).startswith("route:"):       # route:<n> は経路の候補 (下の電車・バスで)
            raise ValueError({"bike": "自転車がここにありません", "car": "車がここにありません（免許も要ります）",
                              "taxi": "タクシーを使うほどの距離ではありません"}.get(how, "その行き方はできません"))
        if how == "walk":
            if not modes["walk"]["ok"]:
                raise ValueError("歩いて行くには遠すぎます（%d分ほど）" % modes["walk"]["min"])
            return {"how": "walk", "min": self.walk_min(a, b, t), "fare": 0, "wait": 0.0, "note": ""}
        if how == "bike":
            if not modes["bike"]["ok"]:
                raise ValueError("自転車で行くには遠すぎます（%d分ほど）" % modes["bike"]["min"])
            return {"how": "bike", "min": float(modes["bike"]["min"]), "fare": 0, "wait": 0.0, "note": modes["bike"]["note"]}
        if how in ("car", "taxi"):
            m = dict(modes[how])
            wait = 0.0
            if how == "taxi" and rand:            # 来るまでの待ち (呼んでから)
                wait = random.uniform(-3, 6)
            return {"how": how, "min": max(3.0, m["min"] + wait), "fare": m["fare"], "wait": max(0.0, wait), "note": m["note"]}
        rs = self.routes(a, b, t, pair, known=t if rand else None)       # 実際に出るときは, いま分かっている遅れを見込む
        if not rs:
            raise ValueError("電車・バスで行ける経路がありません（走っていない時間か、駅から遠すぎます）")
        r = rs[0]
        if str(how).startswith("route:"):
            r = next((x for x in rs if x["key"] == how), r)
        if not rand:
            return self.route_leg(r, t)
        r = self.ride_out(r, b, t, pair)
        lg = self.route_leg(r, t)
        lg["note"] = "。".join(x for x in [lg["note"]] + r["events"] if x)
        return lg

    def ride_out(self, r, b, t, pair=False):
        """経路 r を, 本当の遅れ (まだ分かっていなかった分も) で進める (A11 段 1). 出るときに先まで決める.
        - 乗る便が遅れれば, そのぶん遅く着く. 乗り継ぐ便に間に合わなければ, 乗り継ぐ駅から, その時点で分かっている遅れで探し直す
          (次の便を待つ / ほかの経路). 電車・バスが無くなっていれば, 歩くかタクシー.
        - 疲れていれば (体力 25 未満), うとうとして降りる駅を乗り過ごすことがある: 次の駅で降りて, そこから探し直す (反対方向の便で戻る).
        返す: r の写しに legs・t_arr・min・fare・transfers を直し, events (起きたことの文) を足したもの."""
        T = self.transit
        net = T.net()
        nm = lambda s: net["stations"][s]["name"] if s in net["stations"] else self.app.places.label(s)   # noqa: E731
        legs = [dict(x) for x in r["legs"] if x["kind"] != "wait"]
        events, out = [], []
        cur = t
        rides = [i for i, x in enumerate(legs) if x["kind"] == "ride"]
        doze = random.choice(rides) if rides and EV_DOZE > 0 and self.app.life.stamina() < 25 and random.random() < EV_DOZE else None
        late_said = set()
        i = guard = 0
        while i < len(legs) and guard < 30:
            guard += 1
            lg = legs[i]
            if lg["kind"] != "ride":
                dur = lg["t1"] - lg["t0"]
                out.append(dict(lg, t0=cur, t1=cur + dur))
                cur += dur
                i += 1
                continue
            stops = T.trip_stops(lg["trip"], "all")
            names = [s for s, _ in stops]
            k0 = names.index(lg["from"])
            k1 = names.index(lg["to"], k0 + 1)         # 環状線は始めと終わりが同じ駅: 出た駅より後ろを探す
            dep = stops[k0][1]
            buf = transit_mod.TRANSFER_BUF if out and out[-1]["kind"] == "ride" else transit_mod.BOARD_BUF
            if cur + buf * 60 > dep + 1:           # 前の便が遅れて, 乗り継ぐ便に間に合わない
                events.append("乗り継ぐ%sに間に合わず、%sで次を探した" % (T.line(lg["line"])["name"], nm(lg["from"])))
                legs, i, doze = self._reroute(lg["from"], b, cur, pair), 0, None
                continue
            plan = T.trip_stops(lg["trip"], None)
            if dep - cur >= 30:
                out.append({"kind": "wait", "from": lg["from"], "to": lg["from"], "t0": cur, "t1": dep})
            if i == doze and k1 + 1 < len(stops):  # 乗り過ごす: 次の駅で降りて, そこから探し直す
                nxt = stops[k1 + 1]
                out.append(dict(lg, to=nxt[0], t0=dep, t1=nxt[1]))
                cur = nxt[1]
                events.append("うとうとして%sを乗り過ごし、%sで降りた" % (nm(lg["to"]), nm(nxt[0])))
                legs, i, doze = self._reroute(nxt[0], b, cur, pair), 0, None
                continue
            arr = stops[k1][1]
            late = (arr - plan[k1][1]) / 60.0
            if late >= 3 and lg["line"] not in late_said:
                late_said.add(lg["line"])
                ln = T.line(lg["line"])
                events.append("%sが遅れた（%d分）" % (ln["name"] if ln["kind"] == "rail" else "バス", round(late)))
            out.append(dict(lg, t0=dep, t1=arr))
            cur = arr
            i += 1
        rides = [x for x in out if x["kind"] == "ride"]
        return dict(r, legs=out, t_arr=cur, min=max(1, round((cur - t) / 60)), fare=self._route_fare(out),
                    transfers=max(0, len(rides) - 1), events=events)

    def _reroute(self, sid, b, t, pair):
        """移動の途中, 駅 sid から b への残りの区間 (その時点で分かっている遅れで). 電車・バスが無ければ歩くかタクシー."""
        rs = self.routes(sid, b, t, pair, known=t)
        if rs:
            return [dict(x) for x in rs[0]["legs"] if x["kind"] != "wait"]
        wm = self.walk_min(sid, b, t)
        if wm <= 25:
            return [{"kind": "walk", "from": sid, "to": b, "t0": t, "t1": t + wm * 60, "fare": 0, "veh": None}]
        m, f = self._taxi(self.road(sid, b), t)
        return [{"kind": "taxi", "from": sid, "to": b, "t0": t, "t1": t + m * 60, "fare": f, "veh": None}]

    # ------------------------------------------------------------------ 経路 (A8. core/transit.py)
    def _taxi(self, p, t):
        """タクシー (呼んで来るまで + 走る): (分, 円). p: 道 (road)."""
        km = p["km"]
        h = _hour(t)
        night = h >= 22 or h < 5
        m = (15 if night else 7) + self.drive(p, t)
        return m, int((TAXI_BASE + TAXI_KM * max(0.0, km - 1.0)) * (1.2 if night else 1.0) / 10) * 10

    def _ends(self, pid, t, side, taxi, pair=False):
        """駅・停留所との行き来の候補: {駅: (分, 円, 区間の種類, 乗り物)} (side: access = 出るところから / egress = 行き先まで).
        pair: 相手と一緒 (自転車の区間は作らない)."""
        T = self.transit
        net = T.net()
        xy = self.pt(pid)["xy"]
        out = {}
        bike_here = side == "access" and not pair and self._vehicle_ok("bicycle", pid, t)
        car_here = side == "access" and self._vehicle_ok("car", pid, t)
        wx = self._weather(t)
        if side == "egress":         # 駅に置いてある自転車・車 (駅ごとには変わらないので, 先に一度だけ)
            bike_at = None if pair or self.app.items.count("bicycle") <= 0 else self.veh_at("bicycle", t)
            car_at = self.veh_at("car", t) if self.app.items.count("car") > 0 and self.app.quals.has("drive") else None
        for sid, stn in net["stations"].items():
            if sid == pid:
                out[sid] = (0.0, 0, "walk", None)
                continue
            if math.hypot(stn["xy"][0] - xy[0], stn["xy"][1] - xy[1]) * roads_mod.ROAD / WALK_KMH * 60 > 4 * transit_mod.ACCESS_WALK_MAX \
                    and not (taxi or car_here or bike_here or side == "egress"):
                continue                 # 遠すぎる駅は道を調べるまでもない
            p = T.roads.path(xy, stn["xy"])
            km = p["km"]
            cw = self.cross_min(p, t)
            c = []
            wm = km / WALK_KMH * 60 * season_mod.slow("walk", wx) + cw
            if wm <= transit_mod.ACCESS_WALK_MAX:
                c.append((wm, 0, "walk", None))
            if side == "access":
                if bike_here and km > 0.3:
                    c.append((km / BIKE_KMH * 60 * season_mod.slow("bike", wx) + cw, transit_mod.BIKE_PARK, "bike", "bicycle"))
                if car_here and km > 0.5:
                    c.append((CAR_ADD + self.drive(p, t), transit_mod.CAR_PARK, "car", "car"))
            else:                        # 駅に置いてある自転車・車で, 行き先まで
                if bike_at == sid and km > 0.3:
                    c.append((km / BIKE_KMH * 60 + cw, 0, "bike", "bicycle"))
                if car_at == sid and km > 0.5:
                    c.append((CAR_ADD + self.drive(p, t), self.parking(pid), "car", "car"))
            if taxi and km > 0.8:
                m, f = self._taxi(p, t)
                c.append((m, f, "taxi", None))
            if c:
                out[sid] = min(c, key=lambda x: (x[0], x[1]))
        return out

    VARIANTS = (("auto", "早く着く", False, transit_mod.TRANSFER_BUF), ("few", "乗り換え少なめ", False, 15.0),
                ("taxi", "タクシーも使う", True, transit_mod.TRANSFER_BUF))

    def routes(self, a, b, t, pair=False, known=None):
        """a → b の電車・バスを使う経路の候補 (速い順. 同じ乗り方は 1 つ). 各 {key, label, legs, t_arr, min, fare, transfers, note}.
        pair: 相手と一緒 (駅まで・駅から自転車の区間は使わない). known: 見込む遅れ (None = 時刻表どおり / 時刻 = それまでに分かった遅れ.
        transit.known)."""
        T = self.transit
        out = []
        seen = set()
        egress_cache = {}
        ksig = T.known_sig(t, known)
        # 歩いて行き先に着ける駅・停留所からは乗りに行かない (F21): そこまで行けば, あとは歩くだけ.
        # 以前は降りる駅を「電車・バスで着いた駅」に限るため, 自転車で行き先の停留所まで行き, バスで 1 つ離れて歩いて戻る経路ができ,
        # 自転車がモール前に置かれていた
        near = frozenset(s for s, e in self._ends(b, t, "egress", False, pair).items() if e[2] == "walk")
        for vi, (vk, label, taxi, tbuf) in enumerate(self.VARIANTS):
            ck = (store.WORLD, a, int(t // 60), vk, None if pair else self.veh_at("bicycle", t), self.veh_at("car", t), pair, ksig, near)
            sc = T._csa.get(ck)
            if sc is None:
                acc = {}
                for sid, (m, f, kind, veh) in self._ends(a, t, "access", taxi, pair).items():
                    if sid in near:
                        continue
                    acc[sid] = (t + m * 60, [{"kind": kind, "from": a, "to": sid, "t0": t, "t1": t + m * 60, "fare": f, "veh": veh}])
                sc = T.scan(self.pt(a)["xy"], t, acc, transfer=tbuf, known=known)
                if len(T._csa) > 300:
                    T._csa.clear()
                T._csa[ck] = sc
            arr, how, rarr, rhow = sc
            if taxi not in egress_cache:
                egress_cache[taxi] = self._ends(b, t, "egress", taxi, pair)
            eg = egress_cache[taxi]
            best = None
            for sid, at in rarr.items():          # 降りる駅: 電車・バスで着く時刻 (歩いて着くほうが早い駅でも)
                if sid not in eg:
                    continue
                m, f, kind, veh = eg[sid]
                if best is None or at + m * 60 < best[0]:
                    best = (at + m * 60, sid, (m, f, kind, veh))
            if not best:
                continue
            t_arr, sid, (m, f, kind, veh) = best
            legs = T.journey(dict(how, **{sid: rhow[sid]}), sid)
            legs.append({"kind": kind, "from": sid, "to": b, "t0": rarr[sid], "t1": t_arr, "fare": f, "veh": veh})
            sig = tuple((lg["kind"], lg.get("line"), lg["to"]) for lg in legs if lg["kind"] != "wait")
            if sig in seen:
                continue
            seen.add(sig)
            fare = self._route_fare(legs)
            rides = [lg for lg in legs if lg["kind"] == "ride"]
            out.append({"key": "route:%d" % vi, "label": label, "legs": legs, "t_arr": t_arr, "min": max(1, round((t_arr - t) / 60)),
                        "fare": fare, "transfers": max(0, len(rides) - 1), "note": self._route_note(legs, t)})
        auto =next((r for r in out if r["key"] == "route:0"), None)
        tx_m, tx_f = self._taxi(self.road(a, b), t)

        def keep(r):
            if r["key"] != "route:2":
                return True        # タクシーも使う: 早く着く (route:0) より 5 分以上早く, タクシーだけより安く・早くないと出さない
            return (auto is None or r["t_arr"] <= auto["t_arr"] - 300) and r["fare"] < tx_f and r["t_arr"] < t + tx_m * 60
        return [r for r in out if keep(r)]

    def _route_fare(self, legs):
        """経路の代金: 鉄道は続けて乗った距離で (乗り換えても一つの運賃), バスは 1 回ごと, ほかは区間の代金 (駐輪・駐車・タクシー)."""
        T = self.transit
        net = T.net()
        tot, rail_km = 0, 0.0
        for lg in legs:
            if lg["kind"] == "ride":
                ln = T.line(lg["line"])
                if ln["kind"] == "rail":
                    pa, pb = net["stations"][lg["from"]]["xy"], net["stations"][lg["to"]]["xy"]
                    rail_km += math.hypot(pb[0] - pa[0], pb[1] - pa[1]) * 1.1
                    continue
                tot += ln.get("fare", transit_mod.BUS_FARE)          # 深夜バスは 2 倍
            elif lg["kind"] != "wait":
                tot += int(lg.get("fare") or 0)
            if rail_km and lg["kind"] != "wait":
                tot += T.fare_rail(rail_km)
                rail_km = 0.0
        if rail_km:
            tot += T.fare_rail(rail_km)
        return tot

    def _route_note(self, legs, t):
        first = next((lg for lg in legs if lg["kind"] == "ride"), None)
        if not first:
            return ""
        w = (first["t0"] - t) / 60.0
        dep = datetime.fromtimestamp(first["t0"]).strftime("%H:%M")
        return "%s発%s" % (dep, "（始発を待つ）" if w > 90 else "")

    def leg_label(self, lg):
        T = self.transit
        net = T.net()
        nm = lambda pid: net["stations"][pid]["name"] if pid in net["stations"] else self.app.places.label(pid)   # noqa: E731
        k = lg["kind"]
        if k == "ride":
            ln = T.line(lg["line"])
            return "%s（%s→%s）" % (ln["name"], nm(lg["from"]), nm(lg["to"]))
        if k == "wait":
            return "%sで待つ" % nm(lg["from"])
        to = nm(lg["to"]) if lg["to"] in net["stations"] else None
        frm = nm(lg["from"]) if lg["from"] in net["stations"] else None
        word = {"walk": "歩く", "bike": "自転車", "car": "車", "taxi": "タクシー"}.get(k, k)
        if to and not frm:
            return "%sまで%s" % (to, word if k != "walk" else "歩く")
        if frm and not to:
            return "降りて%s" % ("歩く" if k == "walk" else word + "で")
        return "乗り換え（歩く）" if k == "walk" else word

    def route_view(self, r, t):
        """画面に出す経路: {key, label, min, fare, transfers, note, dep, arr, steps: [{kind, label, min, t0}]}."""
        steps = [{"kind": lg["kind"], "label": self.leg_label(lg), "min": max(1, round((lg["t1"] - lg["t0"]) / 60)),
                  "t0": lg["t0"], "line_kind": self.transit.line(lg["line"])["kind"] if lg["kind"] == "ride" else None,
                  "late": self._late(lg), "crowd": bool(lg.get("crowd"))}
                 for lg in r["legs"] if lg["t1"] - lg["t0"] >= 30 or lg["kind"] == "ride"]
        return {"key": r["key"], "label": r["label"], "min": r["min"], "fare": r["fare"], "transfers": r["transfers"],
                "note": r["note"], "dep": t, "arr": r["t_arr"], "steps": steps}

    def _late(self, lg):
        """乗る区間の, 時刻表より遅れて出る分 (分. 遅れを見込んだ経路で). 乗る区間でなければ 0."""
        if lg["kind"] != "ride" or not lg.get("trip"):
            return 0
        try:
            plan = next(m for s, m in self.transit.trip_stops(lg["trip"], None) if s == lg["from"])     # 乗る駅 (環状線でも最初の方)
            return max(0, round((lg["t0"] - plan) / 60))
        except (KeyError, ValueError, StopIteration):
            return 0

    def latest_departure(self, a, b, arrive, known=None):
        """arrive までに着く, いちばん遅い出発 (電車・バス. おまかせの経路で). (出発時刻, 経路) か None."""
        lo, hi = arrive - 8 * 3600, arrive
        best = None
        for _ in range(12):
            mid = (lo + hi) / 2.0
            rs = [r for r in self.routes(a, b, mid, known=known) if r["key"] == "route:0"]
            if rs and rs[0]["t_arr"] <= arrive:
                best, lo = (mid, rs[0]), mid
            else:
                hi = mid
            if hi - lo < 60:
                break
        return best

    def last_departure(self, a, b, t, known=None):
        """t から, その運行日 (翌 4 時まで) のうちに電車・バスで行ける, いちばん遅い出発 (終電・終バスに乗る). (出発時刻, 経路) か None."""
        day = transit_mod.service_day(t)
        end = datetime(day.year, day.month, day.day, transit_mod.DAY_START).timestamp() + 86400

        def ok(x):
            rs = [r for r in self.routes(a, b, x, known=known) if r["key"] == "route:0"]
            return rs[0] if rs and all(lg["t1"] <= end for lg in rs[0]["legs"] if lg["kind"] == "ride") else None
        best = None
        r0 = ok(t)
        if not r0:
            return None
        best, lo, hi = (t, r0), t, end
        for _ in range(14):
            mid = (lo + hi) / 2.0
            r = ok(mid)
            if r:
                best, lo = (mid, r), mid
            else:
                hi = mid
            if hi - lo < 60:
                break
        return best

    def route_search(self, to, at=None, by="depart", frm=None):
        """画面の経路検索: いまいる場所から to へ. by = now (いま出る) / depart (at に出る) / arrive (at までに着く) /
        first (始発で: 次の朝 4 時から) / last (終電で: いまから, その日のうちに行けるいちばん遅い出発).
        経路は, いまの時点で分かっている遅れを見込む (A11 段 1). delays: いま遅れている路線 [{name, kind, d, cause}]."""
        now = time.time()
        out = self._route_search(to, at, by, frm, now)
        out["delays"] = self.transit.delays_now(now)
        return out

    def _route_search(self, to, at, by, frm, now):
        frm = frm or self.where(now)
        at = float(at or now)
        to = places_mod.nearest(self.app, to, frm, at)          # 予定の「いちばん近い○○」の下見 (A10)
        if by == "now":
            at, by = now, "depart"
        if by == "first":
            d = datetime.fromtimestamp(now)
            d4 = d.replace(hour=transit_mod.DAY_START, minute=0, second=0, microsecond=0)
            at = (d4 if d.hour < transit_mod.DAY_START else d4 + timedelta(days=1)).timestamp()
            rs = self.routes(frm, to, at, known=now)
            return {"by": by, "at": at, "routes": [self.route_view(r, at) for r in rs if r["key"] == "route:0"],
                    "note": "始発で: %s" % datetime.fromtimestamp(at).strftime("%m/%d")}
        if by == "last":
            hit = self.last_departure(frm, to, now, known=now)
            if not hit:
                return {"by": by, "at": now, "routes": [], "note": "今日はもう電車・バスで行けません（始発を待つか、タクシー）"}
            t, r = hit
            return {"by": by, "at": t, "depart": t, "routes": [self.route_view(r, t)],
                    "note": "終電で行くなら、%sまでに出る" % datetime.fromtimestamp(t).strftime("%H:%M")}
        if by == "arrive":                       # at までに着く: 電車・バスは時刻表で, ほかの行き方は所要時間から, 出る時刻を逆算
            modes = {}
            try:
                o = self.options(frm, to, at - 3600)
                for k, m in o["modes"].items():
                    if k != "transit" and m["ok"]:
                        dep = int((at - m["min"] * 60) // 60 * 60)            # 分に切り捨て (予定は分で入れる)
                        modes[k] = {"min": m["min"], "fare": m["fare"], "ok": True, "note": m["note"], "dep": dep}
            except Exception:  # noqa: BLE001 - 目安なので
                pass
            hit = self.latest_departure(frm, to, at, known=now)
            if not hit:
                return {"by": by, "at": at, "routes": [], "note": "その時刻までに着く電車・バスの経路がありません", "modes": modes}
            t, r = hit
            t = t // 60 * 60
            r = next((x for x in self.routes(frm, to, t, known=now) if x["key"] == "route:0"), r)          # 切り捨てた分の出発で探し直す
            return {"by": by, "at": at, "depart": t, "routes": [self.route_view(r, t)], "modes": modes,
                    "note": "%sに出れば間に合う" % datetime.fromtimestamp(t).strftime("%H:%M")}
        try:
            o = self.options(frm, to, at)
            modes = {k: {"min": m["min"], "fare": m["fare"], "ok": m["ok"], "note": m["note"]} for k, m in o["modes"].items() if k != "transit"}
        except Exception:  # noqa: BLE001 - 目安なので
            modes = {}
        direct = min([m["min"] for k, m in modes.items() if k in ("walk", "bike", "car") and m["ok"]] or [float("inf")])
        return {"by": by, "at": at, "routes": [self.route_view(r, at) for r in self.routes(frm, to, at, known=now) if r["min"] < direct],     # options と同じ (F48)
                "note": "", "modes": modes}

    def route_leg(self, r, t):
        """経路を, 移動 1 回 (leg) の形に."""
        wait = sum((lg["t1"] - lg["t0"]) / 60.0 for lg in r["legs"] if lg["kind"] == "wait")
        legs = [dict(lg) for lg in r["legs"]]
        return {"how": "transit", "min": (r["t_arr"] - t) / 60.0, "fare": r["fare"], "wait": round(wait, 1),
                "note": "始発を待った" if wait > 90 else "", "legs": legs, "route": r["key"]}


    def leg_at(self, tr, now):
        """経路の移動で, いまいる区間 (無ければ None)."""
        legs = tr.get("legs")
        if not legs:
            return None
        for lg in legs:
            if now < lg["t1"]:
                return lg
        return legs[-1]

    def body_cost(self, lg, a, b, t=None):
        """移動 1 回の運動の量と疲れ (歩く・走る・自転車をこぐ分. 電車・バスは駅まで歩く分だけ, 車・タクシーは無し).
        歩く・こぐ・走る疲れは, 猛暑・極寒で増える (t: 移動の時刻. 区間があれば区間の時刻. S39)."""
        from .body import MOVE_PER_H
        how = lg["how"]
        if lg.get("legs"):                       # 経路: 歩いた・こいだ区間の分
            ex = tired = 0.0
            for x in lg["legs"]:
                h = (x["t1"] - x["t0"]) / 3600.0
                hv = self._heat(x["t0"]) if x["kind"] in ("walk", "bike") else 1.0
                if x["kind"] == "walk":
                    ex, tired = ex + MOVE_PER_H["walk"] * h, tired + 2.5 * h * hv
                elif x["kind"] == "bike":
                    ex, tired = ex + MOVE_PER_H["walk"] * 1.1 * h, tired + 3.0 * h * hv
                elif x["kind"] == "ride" and x.get("crowd"):
                    tired += 1.5 * h                         # 混んだ電車・バスで立っている
                elif x["kind"] in ("car", "taxi", "ride"):
                    tired += 0.3 * h
            return ex, tired
        if how in ("car", "taxi"):
            return 0.0, 0.3 * lg["min"] / 60.0
        if how == "transit":
            h = (self.pt(a)["acc"] + self.pt(b)["acc"]) * ROAD / WALK_KMH
        else:
            h = (lg["min"] - lg.get("wait", 0)) / 60.0
        per = {"run": (MOVE_PER_H["jog"], 6.0), "bike": (MOVE_PER_H["walk"] * 1.1, 3.0)}.get(how, (MOVE_PER_H["walk"], 2.5))
        return per[0] * h, per[1] * h * self._heat(t or lg.get("t0"))

    @staticmethod
    def _heat(t):
        """猛暑・極寒の歩き・こぎの疲れの倍率 (season.tire_mult)."""
        return season_mod.tire_mult(season_mod.temp(datetime.fromtimestamp(t or time.time())))

    def used(self, lg, to):
        """自転車・車で行った: 乗り物は行った先に置いてある."""
        if lg.get("legs"):                       # 経路: 自転車・車で駅まで行けば駅に, 駅から乗れば行き先に
            for x in lg["legs"]:
                if x.get("veh"):
                    self.rec().setdefault("veh", {})[x["veh"]] = x["to"]
            self.save()
            return
        if lg["how"] in ("bike", "car"):
            self.rec().setdefault("veh", {})["bicycle" if lg["how"] == "bike" else "car"] = to
            self.save()

    def vehicles_view(self, now=None):
        """持っている乗り物と, どこに置いてあるか (画面)."""
        app = self.app
        now = now or time.time()
        here = self.where(now)
        out = {}
        for vid, label in (("bicycle", "自転車"), ("car", "車")):
            if app.items.count(vid) > 0:
                at = self.veh_at(vid, now)
                out[vid] = {"label": label, "at": at, "at_label": app.places.label(at) if at != places_mod.HOME_ME else "家",
                            "here": at == here, "ok": self._vehicle_ok(vid, here, now),
                            "fetch": app.solo.fetch_why(vid, now) is None}       # 取りに行ける (F14. 店が閉まっていても)
        return {"own": out, "license": app.quals.has("drive")}

    @staticmethod
    def gas(km):
        return int(GAS_PER_KM * km / 10) * 10

    # ------------------------------------------------------------------ いまどこにいるか
    def rec_p(self):
        return self.app.presence.rec()

    def travel(self):
        return self.rec_p().get("travel")

    def moving(self, now=None):
        tr = self.travel()
        return bool(tr) and (now or time.time()) < tr["arr"]

    def midway(self, now=None, trip=None):
        """移動中の, いまの地点 ("pt:x,y". 進み具合で, 出たところと行き先の間). 移動していなければ None.
        trip: あなたの移動の記録の代わりに見る移動 (相手と一緒のお出かけの行き帰り. engine.outing_trip)."""
        now = now or time.time()
        tr = trip or self.travel()
        if not tr or now >= tr["arr"]:
            return None
        lg = self.leg_at(tr, now)
        if lg:                                   # 経路: いまいる区間の中で (待っていれば駅, 乗っていれば次の駅で降りる)
            if lg["kind"] == "wait" or now <= lg["t0"]:
                return lg["from"]
            k = max(0.0, min(1.0, (now - lg["t0"]) / max(1.0, lg["t1"] - lg["t0"])))
            if lg["kind"] == "ride":
                path = None
                if lg.get("trip"):               # 便の駅の並び (向きどおり. 環状線も)
                    try:
                        names = [s for s, _ in self.transit.trip_stops(lg["trip"], None)]
                        i0 = names.index(lg["from"])
                        path = names[i0:names.index(lg["to"], i0 + 1) + 1]
                    except (KeyError, ValueError):
                        path = None
                if not path:
                    seq = self.transit.line(lg["line"])["seq"]
                    i0, i1 = seq.index(lg["from"]), seq.index(lg["to"])
                    path = seq[i0:i1 + 1] if i0 <= i1 else seq[i1:i0 + 1][::-1]
                return path[min(len(path) - 1, max(1, int(math.ceil(k * (len(path) - 1)))))]     # 次の駅で降りる
            if k <= 0.02:
                return lg["from"]
            if k >= 0.98:
                return lg["to"]
            a, b = self.pt(lg["from"])["xy"], self.pt(lg["to"])["xy"]
            return "pt:%.3f,%.3f" % (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
        ph = self.phase(now) if not trip else None
        if ph:                                   # 電車・バス: 乗る前ならまだ出たところ, 乗っていれば次の駅で降りる, 降りたあとなら行き先のそば
            kind, k = ph
            if kind == "pre":
                return tr["from"]
            if kind == "post":
                return tr["to"]
            a, b = self.pt(tr["from"])["xy"], self.pt(tr["to"])["xy"]
            return "pt:%.3f,%.3f,0.05" % (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
        k = max(0.0, min(1.0, (now - tr["t0"]) / max(1.0, tr["arr"] - tr["t0"])))
        if k <= 0.02:
            return tr["from"]
        a, b = self.pt(tr["from"])["xy"], self.pt(tr["to"])["xy"]
        return "pt:%.3f,%.3f" % (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)

    def segs(self, lg, frm, to):
        """移動 1 回の区間 [[種類, 分, ことば]] (画面で, いまどの区間かを出す). 種類: walk / wait / ride / bike / run / car / taxi.
        電車・バス: 駅・停留所まで歩く → 待つ → 乗る → 降りて歩く. タクシー: 来るまで待つ → 乗る. ほかは 1 区間."""
        how, tot = lg["how"], float(lg["min"])
        if lg.get("legs"):
            return [["stand" if x.get("crowd") else x["kind"], round((x["t1"] - x["t0"]) / 60.0, 1),
                     self.leg_label(x) + ("（混んでいて立っている）" if x.get("crowd") else "")] for x in lg["legs"]
                    if x["t1"] - x["t0"] >= 30 or x["kind"] == "ride"] or [["walk", round(tot, 1), "移動している"]]
        if how == "transit":
            a = self.pt(frm)["acc"] * ROAD / WALK_KMH * 60
            b = self.pt(to)["acc"] * ROAD / WALK_KMH * 60
            w = float(lg.get("wait", 0))
            out = [["walk", a, "駅・停留所まで歩く"], ["wait", w, "始発を待つ" if "始発" in (lg.get("note") or "") else "駅で待つ"],
                   ["ride", max(1.0, tot - a - w - b), "電車・バスに乗っている"], ["walk", b, "降りて歩く"]]
        elif how == "bike" and lg.get("flat"):
            out = [["bike", lg["flat"][0], "自転車に乗っている"], ["walk", lg["flat"][1], "パンクした自転車を押して歩く"]]
        elif lg.get("push"):
            out = [["walk", tot, "自転車を押して歩く"]]
        elif how == "taxi":
            w = float(lg.get("wait", 0))
            out = [["wait", w, "タクシーを待つ"], ["taxi", tot - w, "タクシーに乗っている"]]
        else:
            out = [[how, tot, {"walk": "歩いている", "run": "走っている", "bike": "自転車に乗っている", "car": "車を運転している"}.get(how, "移動している")]]
        return [[k, round(m, 1), t] for k, m, t in out if m >= 0.5] or [[how, round(tot, 1), "移動している"]]

    SEATED = ("wait", "ride", "taxi")      # 移動中に読める・観られる区間 (駅で待つ・乗っている. 歩く・こぐ・運転中は無理)

    def can_read(self, tr=None):
        """いまの移動で, 読む・観ることができるか (電車・バス・タクシー)."""
        tr = tr or self.travel()
        return bool(tr) and tr.get("how") in ("transit", "taxi")

    def seated_h(self, tr, t0, t1):
        """t0〜t1 のうち, 座って (待って) いられた時間 (時間)."""
        segs = tr.get("segs") or []
        if not segs:
            return 0.0
        tot = sum(m for _, m, _ in segs) or 1e-6
        span = max(1.0, tr["arr"] - tr["t0"])
        acc, out = 0.0, 0.0
        for k, m, _ in segs:
            a = tr["t0"] + acc / tot * span
            b = tr["t0"] + (acc + m) / tot * span
            acc += m
            if k in self.SEATED:
                out += max(0.0, min(b, t1) - max(a, t0))
        return out / 3600.0

    def set_doing(self, what, now=None):
        """移動中にすること: read (小説の続き・ジャンル) / movie (映画の続き. スマホで) / book:<技能> (技能の本で研鑽) / None (やめる).
        着いたとき (やめたとき) に, 座っていられた時間ぶん進む."""
        now = now or time.time()
        tr = self.travel()
        if not tr or now >= tr["arr"]:
            raise ValueError("移動中ではありません")
        if not self.can_read(tr):
            raise ValueError("%sで移動しているので、読んだり観たりはできません" % HOW_LABEL.get(tr["how"], ""))
        note = self.finish_doing(tr, now)          # 前にしていたことは, ここまでの分
        if what:
            w = str(what)
            app = self.app
            if w.startswith("book:"):
                from .items import PRACTICE_BOOK
                if app.items.count(PRACTICE_BOOK.get(w[5:], "")) <= 0:
                    raise ValueError("その本を持っていません")
            elif w.startswith("read") and app.life.player_state().get("reading") and not app.items.reading_here():
                raise ValueError("読みかけの本は家に置いてある（カバンに入れておけば外でも読めます）")
            elif w.startswith("read") and app.items.count("novel") <= 0 and not app.life.player_state().get("reading"):
                raise ValueError("読む本がない（小説は本屋や駅前などで買えます）")
            elif not (w.startswith("read") or w.startswith("movie")):
                raise ValueError("移動中にできることではありません")
            tr["doing"] = {"what": w, "t": now}
        self.app.presence.save()
        return {"doing": tr.get("doing"), "done": note}

    def finish_doing(self, tr, t_end):
        """移動中にしていたことを, 座っていられた時間ぶん進める. 文を返す (何もしていなければ None)."""
        d = tr.pop("doing", None)
        if not d:
            return None
        h = self.seated_h(tr, d["t"], min(t_end, tr["arr"]))
        if h < 1 / 60.0:
            return None
        app = self.app
        w = d["what"]
        g = w.split(":", 1)[1] if ":" in w else None
        if w.startswith("book:"):
            from .solo import SKILL_LABEL
            gain = app.life.train(g, min(3.0, 1.2 * h) * 1.2) if h >= 0.25 else 0
            text = "移動中に%sの本を読んだ（%d分）%s" % (SKILL_LABEL.get(g, g), round(h * 60), "" if gain >= 0.1 else "。あまり頭に入らなかった")
        elif w.startswith("read"):
            text = "移動中に" + app.topics.read(h, t_end, 1.5, genre=g)
        else:
            text = "移動中にスマホで" + app.topics.watch(h, t_end, 2.0, genre=g).replace("家で", "")
        app.solo.note("read" if not w.startswith("movie") else "movie", text, t_end)
        return text

    def seg_now(self, tr, now):
        """いまの区間の番号と, その区間の残り (秒). 遅れなどで全体が延びた分は, 全体にならす."""
        segs = tr.get("segs") or []
        if not segs:
            return None, 0
        tot = sum(m for _, m, _ in segs) or 1e-6
        span = max(1.0, tr["arr"] - tr["t0"])
        e = (now - tr["t0"]) / span * tot
        acc = 0.0
        for i, (_, m, _) in enumerate(segs):
            if e < acc + m or i == len(segs) - 1:
                return i, max(0, int((acc + m - e) * span / tot))
            acc += m
        return len(segs) - 1, 0

    def phase(self, now=None):
        """電車・バスで移動中の段階: ("pre", 0) 駅へ歩く・待つ / ("ride", 進み具合) 乗っている / ("post", 1) 降りて歩く. 電車・バスでなければ None."""
        now = now or time.time()
        tr = self.travel()
        if not tr or tr.get("how") != "transit" or not tr.get("ph"):
            return None
        pre, ride, post = tr["ph"]
        tot = pre + ride + post
        e = (now - tr["t0"]) / 60.0 * tot / max(1e-6, (tr["arr"] - tr["t0"]) / 60.0)    # 遅れなどで延びた分は, 全体にならす
        if e < pre:
            return ("pre", 0.0)
        if e < pre + ride:
            return ("ride", (e - pre) / ride)
        return ("post", 1.0)

    def cut(self, now=None):
        """移動をそこでやめる (行き先を変える・引き返す). いまの地点を返す. 自転車・車なら, 乗り物もそこに."""
        now = now or time.time()
        tr = self.travel()
        if not tr:
            return self.where(now)
        here = self.midway(now) or tr["to"]
        self.finish_doing(tr, now)                    # 移動中に読んでいた・観ていた分は, ここまで
        back = self.last_refund = self.unused_fare(tr, now)
        if back > 0:                             # 乗らなかった分 (電車・バスは乗った区間だけ, タクシー・車は走った分だけ払う)
            self.app.life.move(None, dp=back, cat="transport", note="%s（途中でやめた分）" % FARE_NOTE[tr["how"]])
        if tr.get("legs"):                       # 経路: まだ乗っていない乗り物は出たところ, 乗っている途中ならここ
            for x in tr["legs"]:
                if x.get("veh"):
                    self.rec().setdefault("veh", {})[x["veh"]] = x["from"] if now <= x["t0"] else here if now < x["t1"] else x["to"]
            self.save()
        elif tr["how"] in ("bike", "car") or tr.get("push"):
            self.rec().setdefault("veh", {})[tr.get("push") or ("bicycle" if tr["how"] == "bike" else "car")] = here
            self.save()
        self.rec_p().pop("travel", None)
        self.rec_p()["pos"] = here
        return here

    def unused_fare(self, tr, now):
        """途中でやめたとき, 払わずに済む分 (円)."""
        fare = int(tr.get("fare") or 0)
        if fare <= 0 or now >= tr["arr"]:
            return 0
        if tr.get("legs"):                       # 経路: まだ乗っていない区間は払わない. 乗っている区間は乗った分だけ
            T = self.transit
            net = T.net()
            back = 0
            for x in tr["legs"]:
                if x["kind"] == "ride":
                    ln = T.line(x["line"])
                    pa, pb = net["stations"][x["from"]]["xy"], net["stations"][x["to"]]["xy"]
                    full = T.fare_rail(math.hypot(pb[0] - pa[0], pb[1] - pa[1]) * 1.1) if ln["kind"] == "rail" else transit_mod.BUS_FARE
                    if now <= x["t0"]:
                        back += full
                    elif now < x["t1"] and ln["kind"] == "rail":
                        k = (now - x["t0"]) / max(1.0, x["t1"] - x["t0"])
                        back += max(0, full - T.fare_rail(math.hypot(pb[0] - pa[0], pb[1] - pa[1]) * 1.1 * k))
                elif x["kind"] != "wait" and now <= x["t0"]:
                    back += int(x.get("fare") or 0)
            return min(fare, back)
        if tr["how"] == "transit":
            ph = self.phase(now)
            if not ph or ph[0] == "post":
                return 0
            if ph[0] == "pre":
                return fare                      # まだ乗っていない
            return max(0, fare - self.fare(self.km(tr["from"], tr["to"]) * ph[1]))
        if tr["how"] in ("taxi", "car"):
            k = max(0.0, min(1.0, (now - tr["t0"]) / max(1.0, tr["arr"] - tr["t0"])))
            park = self.parking(tr["to"]) if tr["how"] == "car" else 0
            return int((fare - park) * (1 - k) / 10) * 10 + park
        return 0

    def where(self, now=None):
        """いまいる場所 (移動中なら, 途中のいまの地点)."""
        app = self.app
        now = now or time.time()
        p = self.rec_p()
        tr = p.get("travel")
        if tr:
            return self.midway(now) or tr["to"]
        w = app.bonds.with_rec()
        if w and w.get("mode") == "visit" and not app.stay.stepped_out(w, now):     # 泊めてもらっている家から一人で出ていれば, その出先
            return "home:" + w["cid"]
        for cid in app.chars:
            if app.bonds.together(cid):
                st = app.state(cid)
                trip = app.outing_trip(st, now)
                if trip:                         # 相手と一緒に移動中: 途中のいまの地点
                    return self.midway(now, trip) or trip["to"]
                ov = st.get("override") or {}
                if ov.get("outing") and ov.get("until", 0) > now and ov.get("place"):
                    return ov["place"]
        if p.get("mode") in ("out", "work"):
            return p.get("pos") or p.get("place") or places_mod.HOME_ME
        return places_mod.HOME_ME

    def base(self):
        """戻る先: ふだんはあなたの家. 相手の家に泊めてもらっていて一人で出ているあいだは, その家 (core/stay.py)."""
        w = self.app.bonds.with_rec()
        return "home:" + w["cid"] if self.app.stay.host_stay(w) and w.get("left_t") else places_mod.HOME_ME

    def base_label(self, pid=None):
        pid = pid or self.base()
        return "家" if pid == places_mod.HOME_ME else self.app.places.label(pid)

    def away(self, now=None):
        """戻る先 (ふだんは家) から離れたところにいる (戻るのに移動がいる)."""
        return self.where(now) != self.base()

    # ------------------------------------------------------------------ 出かける・着く・帰る
    def depart(self, to, how=None, now=None, then=None, frm=None, direction="go"):
        """いまいる場所から to へ向かう (presence の mode・place は呼ぶ側で決めておく). 移動が要らなければ None."""
        app = self.app
        now = now or time.time()
        frm = frm or self.where(now)
        p = self.rec_p()
        if direction == "go":
            p.pop("arrived", None)
            p.pop("left", None)
        if frm == to or INSTANT:
            p["pos"] = to
            if direction == "go" and not INSTANT:
                p["arrived"] = now
            app.presence.save()
            return None
        lg = self.leg(frm, to, how, now)
        if lg["fare"]:
            app.life.move(None, dp=-lg["fare"], cat="transport", note="%s（%s）" % (FARE_NOTE[lg["how"]], app.places.label(to)))
        ex, tired = self.body_cost(lg, frm, to, now)
        app.body.add_exercise(ex)
        app.life.tire(tired)
        self.used(lg, to)
        push = self.pushing(lg, frm)
        if push:                                 # 道の途中で自転車を降りて歩く: 押して一緒に行き, 着いた先に置く
            self.rec().setdefault("veh", {})["bicycle"] = to
            self.save()
            lg["push"] = "bicycle"
        p["travel"] = {"from": frm, "to": to, "how": lg["how"], "t0": now, "arr": now + lg["min"] * 60, "fare": lg["fare"],
                       "dir": direction, "then": then, "note": lg["note"]}
        if push:
            p["travel"]["push"] = "bicycle"
        if lg.get("legs"):                       # 経路の区間 (途中で降りる・置いた乗り物・区間の表示に)
            p["travel"]["legs"] = lg["legs"]
            p["travel"]["arr"] = max(p["travel"]["arr"], lg["legs"][-1]["t1"])
        elif lg["how"] == "transit":               # 駅まで歩いて待つ / 乗っている / 降りて歩く (途中で行き先を変えるときの居場所)
            pre = self.pt(frm)["acc"] * ROAD / WALK_KMH * 60 + lg.get("wait", 0)
            post = self.pt(to)["acc"] * ROAD / WALK_KMH * 60
            p["travel"]["ph"] = [round(pre, 1), round(max(1.0, lg["min"] - pre - post), 1), round(post, 1)]
        p["travel"]["segs"] = self.segs(lg, frm, to)
        app.presence.save()
        return p["travel"]

    def pushing(self, lg, frm):
        """自転車を押して歩くか: 道の途中 (自転車で向かう途中で行き先・行き方を変えた地点) に自転車があり, そこから歩く.
        店・駅などに停めてある自転車は, 歩いて出ればそこに置いたまま (押さない)."""
        return (lg["how"] == "walk" and not lg.get("legs") and str(frm).startswith("pt:")
                and self.app.items.count("bicycle") > 0 and self.rec().get("veh", {}).get("bicycle") == frm)

    def stray_bike(self, now=None):
        """遡及 (一度だけ): 以前は, 自転車で向かう途中で歩きに変えると, 自転車が道の途中 (pt:) に残っていた.
        押して歩いたことにして, いまいる場所 (移動中なら行き先) に置く. 移った先を返す (無ければ None)."""
        v = self.rec().get("veh", {})
        if not str(v.get("bicycle") or "").startswith("pt:"):
            return None
        tr = self.travel()
        if tr and (tr.get("how") == "bike" or tr.get("push")):
            return None                          # いま乗っている・押している途中 (道の途中は正しい)
        at = tr["to"] if tr else self.where(now)
        if str(at).startswith("pt:"):
            return None
        v["bicycle"] = at
        self.save()
        return at

    def head_home(self, now=None, how=None):
        """出先から家へ向かう (戻るを押した). 着くまで「家へ移動中」."""
        now = now or time.time()
        p = self.rec_p()
        base = self.base()                       # ふだんは家. 泊めてもらっている家から出ていれば, その家へ戻る
        if p.get("travel") and p["travel"].get("dir") == "home":
            raise ValueError("%sへ向かっている途中です（あと%d分）" % (self.base_label(p["travel"].get("to")), max(1, round((p["travel"]["arr"] - now) / 60))))
        if INSTANT:
            return None
        frm = self.where(now)
        if p.get("travel"):                      # 行く途中で引き返す: いまの地点から
            frm = self.cut(now)
            p["arrived"] = now
        p["left"] = now
        p.setdefault("arrived", p.get("since", now))     # 移動の記録が無い外出 (以前のセーブ): 出かけたときから
        tr = self.depart(base, how, now, frm=frm, direction="home")
        if not tr:                               # 家を出たところで引き返した: すぐ家
            return None
        return {"traveling": True, "text": "（%sへ向かった。%sで%d分ほど）" % (self.base_label(base), HOW_LABEL[tr["how"]], max(1, round((tr["arr"] - now) / 60))),
                "travel": self.view(now)}

    def ride_home(self, frm, t):
        """画面を閉じていた間に, 出先 frm から戻る先へ帰り着いた (移動の記録は作らない. core/outdoor.py): 乗れる乗り物で帰った分,
        自転車・車も戻る先に (home_eta と同じ行き方). 以前は出先に残り, 着く前に引き返した店に自転車だけ置いてあった (12/18)."""
        base = self.base()
        if not frm or frm == base or INSTANT:
            return
        try:
            lg = self.leg(frm, base, None, t, rand=False)
        except ValueError:
            return
        self.used(lg, base)

    def home_eta(self, t):
        """t に出先を出たら, 戻る先 (ふだんは家) に着く時刻 (画面を閉じたとき. 揺らぎなし)."""
        p = self.rec_p()
        tr = p.get("travel")
        if tr and tr.get("dir") == "home":
            return max(t, tr["arr"])
        base = self.base()
        frm = (self.midway(t) or tr["to"]) if tr else self.where(t)
        if frm == base or INSTANT:
            return t
        try:
            return t + self.leg(frm, base, None, t, rand=False)["min"] * 60
        except ValueError:
            return t

    def tick(self, now=None):
        """着いたか (心拍のたび). 着いたら知らせを返す."""
        app = self.app
        now = now or time.time()
        p = self.rec_p()
        tr = p.get("travel")
        if tr and INSTANT and now < tr["arr"]:      # 確かめ用の起動: 写したセーブで移動の途中だった分も, すぐ着く
            tr["arr"] = now
        if not tr or now < tr["arr"]:
            return None
        p.pop("travel", None)
        did = self.finish_doing(tr, tr["arr"])        # 移動中に読んでいた・観ていた
        if did:
            tr["note"] = "。".join(x for x in (tr.get("note"), did) if x)
        if tr["dir"] == "home" and tr["to"] != places_mod.HOME_ME and tr["to"] != self.base():
            # 泊めてもらっている家へ戻る途中で, 泊まりが終わった (朝になった・出先で別の人と会った): 家の前に着いただけ
            p["arrived"] = tr["arr"]
            app.presence.save()
            r = app.solo._at_door(tr["to"], tr["arr"])
            return dict(r, text=r.get("done") or r.get("text"))
        if tr["dir"] == "home":
            p["pos"] = tr["to"]                  # ふだんは家. 泊めてもらっている家へ戻ったなら, その家
            app.presence.save()
            r = app.come_back(at=tr["arr"], arrived=True)
            return {"text": "（%sに%s%s）" % (self.base_label(tr["to"]), "着いた" if tr["to"] == places_mod.HOME_ME else "戻った",
                                           "。" + tr["note"] if tr.get("note") else ""), "act": r}
        p["pos"], p["arrived"] = tr["to"], tr["arr"]
        app.presence.save()
        label = app.places.label(tr["to"])
        then = tr.get("then")
        if then:
            r = app.solo.arrive_then(then, tr["to"], tr["arr"])
            if r:
                return dict(r, text=r.get("done") or r.get("text") or "（%sに着いた）" % label)
        text = "%sに着いた%s" % (label, "（%s）" % tr["note"] if tr.get("note") else "")
        app.solo.note("out", text, tr["arr"])
        return {"text": "（%s）" % text}

    # ------------------------------------------------------------------ 画面
    def view(self, now=None, trip=None):
        """移動の様子 (画面). trip: 相手と一緒のお出かけの行き帰り (engine.outing_trip)."""
        now = now or time.time()
        tr = trip or self.travel()
        if not tr:
            return None
        seg, seg_remain = self.seg_now(tr, now)
        return {"to": tr["to"], "from": tr["from"], "t0": tr["t0"], "label": self.app.places.label(tr["to"]) if tr["dir"] == "go" else self.base_label(tr["to"]),
                "from_label": self.app.places.label(tr["from"]) if tr["from"] != places_mod.HOME_ME else "家",
                "how": tr["how"], "how_label": HOW_LABEL.get(tr["how"], ""), "dir": tr["dir"],
                "remain": max(0, int(tr["arr"] - now)), "arr": tr["arr"], "fare": tr["fare"], "note": tr.get("note", ""),
                "segs": [{"kind": k, "min": max(1, round(m)), "label": t} for k, m, t in tr.get("segs") or []],
                "can_read": self.can_read(tr), "doing": (tr.get("doing") or {}).get("what"),
                "seg": seg, "seg_remain": seg_remain}

    def map_view(self, ids, now=None):
        """地図に出す点: 駅前・あなたの家・行き先・職場 (と, 表にある相手の家). {id: [x, y]} (km)."""
        out = {}
        for pid in ["station", places_mod.HOME_ME, "office"] + list(ids):
            try:
                out[pid] = self.pt(pid)["xy"]
            except Exception:  # noqa: BLE001
                continue
        return out

    def choices_view(self, ids, now=None, pair=False):
        """行き先ごとの行き方の目安 (画面の行き先の欄に出す): {id: {walk, transit, best}}. pair: 相手と一緒 (自転車を出さない)."""
        now = now or time.time()
        frm = self.where(now)
        out = {}
        for pid in ids:
            try:
                o = self.options(frm, pid, now, pair, known=now)     # いまから出る: いま分かっている遅れを見込む
            except Exception:  # noqa: BLE001 - 目安なので, 出せなければ出さない
                continue
            out[pid] = {"walk": o["walk"], "transit": o["transit"], "modes": o["modes"], "best": o["best"], "km": o["km"], "routes": o["routes"]}
        return out
