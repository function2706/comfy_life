"""あなたの予定 (日ごと): 画面を閉じている間 (オフライン) の過ごし方を, ふだんの画面 (「一人で」タブの「予定」) で組む.

保存 (player.json の plan):
  items:    [{id, date "YYYY-MM-DD", at "HH:MM", do, place?, how?, skill?, copy?}]  1 つの予定は, 次の予定の時刻 (同じ日のうち) まで続く.
            その日に初めて予定を入れると, まずその曜日の行動パターンを写し (copy), 入れた時刻を上書きする (_fill).
            予定の前後も行動パターンの続きになり, いる場所と予定の行き先・行き方が食い違わない.
  copied:   1 = 以前のセーブの, 予定を組んだ日にも行動パターンを写した (一度だけ).
            過ぎた日の分は消える. 組める先の日数は, 段取りのスキル (仕事・やりくりの平均) しだい (horizon_days).
  fallback: [{do, place?, how?, skill?}]  未指定時コマンド (優先度の高い順).
  auto:     {street: chat/nod/decline (声をかけられた) | None, reply: cheerful/curt/... | None}  自動の応答の方針 (無料).
決まる順番 (閉じていた間, 予定の時刻・予定と予定の空き時間ごと): 予定のコマンド → できなければ (閉まっている・お金/体力が足りない・
時間外など) 未指定時コマンドを優先度の高い順に → それも無い・どれもできなければ設定の行動パターン → それもできなければ何もしない.
予定を組んだ日は行動パターンを写すので, ふつう空き時間は無い (写す前の以前のセーブ・最初の行より前だけ: 未指定時コマンドから).
何も組んでいなければ, 今までどおり設定の行動パターンだけ. 相手との約束の時刻は約束が先.
挿入 (insert): 着く時刻と長さで入れ, 行き帰りの移動と「戻る」行は自動. 閉じていた間は, 実際にいる所から逆算して出る (offline.simulate).
画面を開いている間に予定の時刻が来たら, 知らせて記録するだけ (何もしない. 誘導もしない).
"""
import time
import uuid
from datetime import datetime, timedelta

from .places import HOME_ME, ROUTINE_OUT, is_near, nearest, open_state

PLAN_DO = ("sleep", "rest", "home", "work", "out", "chores", "kakeibo", "practice", "meal", "parttime", "jog", "read", "movie")
STREET_POLICY = ("chat", "nod", "decline")
NATURAL = {"chores": 3600, "practice": 3600, "kakeibo": 900}      # これより短ければ「切り上げた」
APPOINT_LEAD = 30 * 60                                                # 約束の何分前から, 予定を入れられないか (画面にも渡す: view の appoint_block)
APPOINT_SPAN = 2 * 3600                                              # 約束で会う時間の目安


def _hm(s):
    h, m = str(s).split(":")
    return int(h) * 60 + int(m)


class Planner:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ 保存
    def rec(self):
        ps = self.app.life.player_state()
        p = ps.setdefault("plan", {})
        p.setdefault("items", [])
        p.setdefault("fallback", [])
        p.setdefault("auto", {"street": None, "reply": None})
        if not p.get("copied"):                  # 以前のセーブ: 予定を組んだ日に, 行動パターンを写していない (一度だけ, 空いた時刻に写す)
            p["copied"] = 1
            for d in sorted({x["date"] for x in p["items"]}):
                self._fill(p, d)
        return p

    def _fill(self, p, date, now=None):
        """その日の行動パターンを予定に写す (同じ時刻に予定があれば, そちらのまま). 予定は時刻ごとに行動パターンを上書きする形になり,
        1 つの予定が日の終わりまで続いたり, 予定の前後でいる場所が食い違ったりしない. 写したあとは, ふつうの予定 (書き換え・消せる)."""
        from .offline import DAY_KEYS
        now = now or time.time()
        day = datetime.strptime(date, "%Y-%m-%d")
        have = {x["at"] for x in p["items"] if x["date"] == date}
        for b in self.app.offline.cfg()["days"][DAY_KEYS[day.weekday()]]:
            if b["at"] in have or b.get("do") not in PLAN_DO:
                continue
            x = dict({k: v for k, v in b.items() if k in ("do", "place", "how", "skill", "go")}, id=uuid.uuid4().hex[:8], date=date,
                     at=b["at"], copy=True)
            if self.item_t(x) <= now:
                x["noticed"] = True                # 過ぎた時刻の分は知らせない
            p["items"].append(x)
        p["items"].sort(key=lambda y: (y["date"], _hm(y["at"])))

    def save(self):
        self.app.life.save_player()

    def purge(self, now=None):
        """過ぎた日の予定を消す."""
        today = datetime.fromtimestamp(now or time.time()).strftime("%Y-%m-%d")
        p = self.rec()
        keep = [x for x in p["items"] if x["date"] >= today]
        if len(keep) != len(p["items"]):
            p["items"] = keep
            self.save()

    def active(self):
        p = self.rec()
        return bool(p["items"] or p["fallback"])

    # ------------------------------------------------------------------ 組める日
    def plan_skill(self):
        L = self.app.life
        return (L.skill("work") + L.skill("budget")) / 2.0

    def horizon_days(self):
        """今日から何日先まで組めるか: 段取りのスキル 25 ごとに 1 日 (低くても翌日まで. 最大 5 日先)."""
        return min(5, 1 + int(self.plan_skill() // 25))

    def dates(self, now=None):
        d0 = datetime.fromtimestamp(now or time.time()).date()
        return [(d0 + timedelta(days=i)).isoformat() for i in range(self.horizon_days() + 1)]

    # ------------------------------------------------------------------ 組む
    def _norm(self, b):
        from .offline import normalize
        b = dict(b)
        if b.get("do") not in PLAN_DO:
            raise ValueError("予定にできないコマンドです: %s" % b.get("do"))
        if b.get("do") == "out" and b.get("place") not in ROUTINE_OUT:
            raise ValueError("行き先を選んでください")
        out = normalize({k: v for k, v in b.items() if k in ("do", "place", "how", "skill", "at", "go")})
        if out["do"] == "practice" and b.get("skill"):
            sk = str(b["skill"])
            if sk.startswith("qual:"):                 # 資格の勉強
                from .quals import QUALS
                if sk[5:] not in QUALS or self.app.quals.has(sk[5:]) or QUALS[sk[5:]].get("place"):
                    raise ValueError("その資格の勉強はできません")
            out["skill"] = sk
        return out

    def appoint_at(self, t):
        """その時刻にかかっている約束 (約束の時刻の前後). 予定とぶつからないように見せる."""
        for x in self.app.appoint.all():
            if x["status"] in ("set", "waiting") and x["t"] - APPOINT_LEAD <= t < x["t"] + APPOINT_SPAN:
                return x
        return None

    def add(self, date, at, b, now=None, replace=None, dry=False):
        """予定を足す (終わりを決めない: 次の予定まで続く). replace に予定の id を渡せば, その予定を書き換える (確かめが通ってから入れ替える.
        挿入した予定なら, あとの「戻る」行も消す). dry: 入れずに, 入れたあとのその日の流れ (rows) と消える行 (removed) を返す."""
        now = now or time.time()
        self.purge(now)
        if date not in self.dates(now):
            raise ValueError("その日の予定はまだ組めません（%d日先まで。段取りのスキルが上がると、先まで組めます）" % self.horizon_days())
        try:
            _hm(at)
        except (ValueError, TypeError):
            raise ValueError("時刻が違います: %s" % at)
        t = datetime.strptime("%s %s" % (date, at), "%Y-%m-%d %H:%M").timestamp()
        if t < now:
            raise ValueError("もう過ぎた時刻です")
        x = self.appoint_at(t)
        if x:
            raise ValueError("その時刻は%sとの約束があります" % self.app.chars.get(x["cid"], {}).get("name", ""))
        item = dict(self._norm(b), id=uuid.uuid4().hex[:8], date=date, at=at)
        if dry:                                    # 下見: 写した形の写しで組んでみる (セーブは変えない)
            p = {"items": [dict(y) for y in self.rec()["items"]]}
            if isinstance(replace, str) and replace.startswith("r:"):
                rd, ra = replace.split(":", 2)[1:]
                if not any(y["date"] == rd for y in p["items"]):
                    self._fill(p, rd, now)
                replace = next((y["id"] for y in p["items"] if y["date"] == rd and y["at"] == ra), None)
        else:
            p = self.rec()
            replace = self._real(p, replace, now)
        if not any(y["date"] == date and y["id"] != replace for y in p["items"]):
            self._fill(p, date, now)               # その日の最初の予定: まず行動パターンを写して, その時刻を上書きする
        gone = [y for y in p["items"] if y["date"] == date and (y["at"] == at or y["id"] == replace or (replace and y.get("of") == replace))]
        p["items"] = sorted([y for y in p["items"] if y not in gone] + [item], key=lambda y: (y["date"], _hm(y["at"])))
        if dry:
            return {"rows": self.day_rows_of([y for y in p["items"] if y["date"] == date], date), "notes": [], "new": [item["id"]],
                    "removed": [{"at": y["at"], "label": self.label(y)} for y in gone if y["id"] != replace and not y.get("of")]}
        self.save()
        return self.view(now)

    def _real(self, p, iid, now=None):
        """画面の行の id: まだ写していない日の行動パターンの行 (r:日付:時刻) なら, その日を写して, 写した行の id に."""
        if not (isinstance(iid, str) and iid.startswith("r:")):
            return iid
        _, date, at = iid.split(":", 2)
        if not any(y["date"] == date for y in p["items"]):
            self._fill(p, date, now)
        return next((y["id"] for y in p["items"] if y["date"] == date and y["at"] == at), None)

    def remove(self, iid, now=None):
        p = self.rec()
        iid = self._real(p, iid, now)
        x = next((y for y in p["items"] if y["id"] == iid), None)
        # 挿入した予定を消すときは, あとの「戻る」行も (戻る行だけ消したら, 挿入した予定が次まで続く)
        p["items"] = [y for y in p["items"] if y["id"] != iid and not (x and x.get("arrive") and y.get("of") == iid)]
        self.save()
        return self.view(now)

    # ------------------------------------------------------------------ 挿入
    RESUME_MIN = 30          # 戻ってからの残りがこれより短ければ, 戻らずに次の予定へ (分)

    def _where(self, b):
        """その予定のあいだ, いる所 (家でのことなら家)."""
        return (self.app.offline._dest(b) if b else None) or HOME_ME

    def leg_min(self, a, b, how, t):
        """a → b の移動の見込み (分. 揺らぎなし). 決めた行き方ができなければおまかせ, それも無理ならタクシー (閉じていた間と同じ順)."""
        if a == b:
            return 0.0, None
        geo = self.app.geo
        for h in ([how] if how else []) + [None, "taxi"]:
            try:
                lg = geo.leg(a, b, h, t, rand=False)
                return float(lg["min"]), lg
            except ValueError:
                continue
        return 0.0, None

    def depart(self, frm, b, t_arr):
        """着く時刻 t_arr に間に合う出る時刻 (見込み): 出る時刻で引き直して, 一度詰める (電車・バスは時刻で変わる)."""
        to = self._where(b)
        m, _ = self.leg_min(frm, to, b.get("go"), t_arr - 1800)
        m2, lg = self.leg_min(frm, to, b.get("go"), t_arr - m * 60)
        return t_arr - max(m, m2) * 60, lg

    def insert(self, date, at, dur, b, now=None, dry=False, replace=None):
        """予定の挿入: date の at に (行き先に) 着いて, dur 分してから, その時刻にしていたことへ戻る.
        replace: 書き換える予定の id (画面で選んだ行. その行と, 挿入した行ならあとの「戻る」行を外してから入れる).
        行き帰りの移動は, 閉じていた間に実際にいる所から決める (着く時刻から逆算して出る). 入れる前の下見 (dry) では, その日の流れを
        移動つきで返す. 決め事: 戻ってからの残りが RESUME_MIN 分より短ければ戻らずに次の予定へ / 終わりまでにある予定は上書き /
        出る時刻がもう過ぎていれば入れられない / 約束・試験にかかれば入れられない / 日をまたいでは入れられない."""
        now = now or time.time()
        self.purge(now)
        if date not in self.dates(now):
            raise ValueError("その日の予定はまだ組めません（%d日先まで）" % self.horizon_days())
        try:
            t_arr = datetime.strptime("%s %s" % (date, at), "%Y-%m-%d %H:%M").timestamp()
            dur = int(dur)
        except (ValueError, TypeError):
            raise ValueError("時刻か長さが違います")
        if dur < 15:
            raise ValueError("長さは 15 分から入れられます")
        end_day = (datetime.strptime(date, "%Y-%m-%d") + timedelta(days=1)).timestamp()
        t_end = t_arr + dur * 60
        if t_end > end_day:
            raise ValueError("日をまたいでは入れられません（%s までに終わるように）" % "24:00")
        item = dict(self._norm(b), id=uuid.uuid4().hex[:8], date=date, at=at, arrive=True,
                    end=datetime.fromtimestamp(t_end).strftime("%H:%M") if t_end < end_day else "24:00")
        p = self.rec()
        items = [dict(y) for y in p["items"] if y["date"] == date]
        if not items:                              # まだ写していない日: 行動パターンを写したものから
            tmp = {"items": []}
            self._fill(tmp, date, now)
            items = tmp["items"]
        if replace:
            if isinstance(replace, str) and replace.startswith("r:"):
                ra = replace.split(":", 2)[2]
                replace = next((y["id"] for y in items if y["at"] == ra), None)
            items = [y for y in items if y["id"] != replace and y.get("of") != replace]
        items.sort(key=lambda y: _hm(y["at"]))
        before = [y for y in items if self.item_t(y) <= t_arr]
        cur = before[-1] if before else None       # 着く時刻にしていたこと (A)
        frm = self._where(cur)
        t_dep, lg_go = self.depart(frm, item, t_arr)
        if t_dep < now:
            raise ValueError("出る時刻（%s ごろ）がもう過ぎています" % datetime.fromtimestamp(t_dep).strftime("%H:%M"))
        for a in self.app.appoint.all():
            if a["status"] in ("set", "waiting") and a["t"] - APPOINT_LEAD < t_end and a["t"] + APPOINT_SPAN > t_dep:
                raise ValueError("%sとの約束（%s）にかかります。約束が先です" % (
                    self.app.chars.get(a["cid"], {}).get("name", ""), datetime.fromtimestamp(a["t"]).strftime("%H:%M")))
        from .quals import EXAM_H, QUALS
        for qid, ap in self.app.quals.rec()["apps"].items():
            if ap.get("status") not in ("applied", "taken") or qid not in QUALS:
                continue
            d = datetime.fromisoformat(ap["exam"])
            if d.replace(hour=EXAM_H[0]).timestamp() < t_end and d.replace(hour=EXAM_H[1]).timestamp() > t_dep:
                raise ValueError("%sの試験（%d〜%d時）にかかります" % (QUALS[qid]["label"], EXAM_H[0], EXAM_H[1]))
        notes = []
        inside = [y for y in items if t_arr <= self.item_t(y) < t_end]          # 上書きされて消える予定 (着く時刻ちょうども)
        after = [y for y in items if self.item_t(y) >= t_end]
        back_to = (inside[-1] if inside else cur)  # 終わる時刻にしていたはずのこと (A か, 上書きした最後の予定)
        resume = None
        if back_to and not (after and after[0]["at"] == item["end"]):
            nxt_t = self.item_t(after[0]) if after else end_day
            m, _ = self.leg_min(self._where(item), self._where(back_to), back_to.get("go"), t_end)
            left = (nxt_t - t_end) / 60.0 - m
            if left >= self.RESUME_MIN:
                resume = dict({k: v for k, v in back_to.items() if k in ("do", "place", "how", "skill", "go")},
                              id=uuid.uuid4().hex[:8], date=date, at=item["end"], of=item["id"], resume=True)
            else:
                notes.append("戻っても%sは%d分ほどしかないので、戻らずに%s" % (
                    self.label(back_to), max(0, round(left)), "次の予定へ向かいます" if after else "その日を終えます"))
        if cur and t_dep < self.item_t(cur):
            notes.append("出る時刻（%s ごろ）が%s（%s）より前なので、%sはせずに、その前から出ます" % (
                datetime.fromtimestamp(t_dep).strftime("%H:%M"), self.label(cur), cur["at"], self.label(cur)))
        new = [y for y in items if y not in inside] + [item] + ([resume] if resume else [])
        new.sort(key=lambda y: _hm(y["at"]))
        res = {"rows": self.day_rows_of(new, date), "removed": [dict(at=y["at"], label=self.label(y)) for y in inside],
               "new": [item["id"]] + ([resume["id"]] if resume else []),
               "depart": datetime.fromtimestamp(t_dep).strftime("%H:%M"), "notes": notes,
               "go": {"how": lg_go["how"], "min": round(lg_go["min"]), "fare": lg_go["fare"]} if lg_go else None}
        if dry:
            return res
        p["items"] = sorted([y for y in p["items"] if y["date"] != date] + new, key=lambda y: (y["date"], _hm(y["at"])))
        self.save()
        out = self.view(now)
        out["inserted"] = res
        return out

    def day_rows_of(self, items, date):
        """その日の流れ (画面の帯): 予定・約束・移動の見込みを, 始まりと終わりのある帯にして時刻の順に返す.
        決まり (閉じていた間の offline.simulate と同じ): 時刻は「そこにいる時刻」. 出先へは着く時刻から逆算して出て, 前の帯はそこで切り上げる
        (切り上げて 1 分も残らなければ, その帯はしない: skip). 家へは, 家での行動の時刻に出先を出て帰る (帯は家に着いてから).
        出先のすぐあとの外食・お弁当は近くで食べる. 約束の時間 (約束の時刻から APPOINT_SPAN) は約束で, 重なる予定は約束のあとに続く (cont).
        帯: {kind: item / appoint / move, s, e (その日の 0 時からの分), from_hm, to_hm, ...}. item は予定の中身 (at は入れた時刻) と dep (出る時刻)."""
        d0 = datetime.strptime(date, "%Y-%m-%d").timestamp()
        d1 = d0 + 86400
        its = sorted(items, key=lambda y: _hm(y["at"]))
        segs = []
        for i, x in enumerate(its):
            s, e = self.item_t(x), (self.item_t(its[i + 1]) if i + 1 < len(its) else d1)
            if e > s:
                segs.append([s, e, "item", x, False])
        for a in self.app.appoint.all():
            if a["status"] not in ("set", "waiting") or not d0 <= a["t"] < d1:
                continue
            a0, a1 = a["t"], min(d1, a["t"] + APPOINT_SPAN)
            nxt = []
            for sg in segs:
                if sg[1] <= a0 or sg[0] >= a1:
                    nxt.append(sg)
                    continue
                if sg[0] < a0:
                    nxt.append([sg[0], a0] + sg[2:])
                if a1 < sg[1] and sg[2] == "item":
                    nxt.append([a1, sg[1], "item", sg[3], True])
            segs = nxt + [[a0, a1, "appoint", a, False]]
        segs.sort(key=lambda y: y[0])
        hm = lambda v: "24:00" if v >= d1 else datetime.fromtimestamp(v).strftime("%H:%M")      # noqa: E731
        mins = lambda v: int(round((v - d0) / 60.0))                                             # noqa: E731
        rows, here = [], HOME_ME
        for s, e, kind, x, cont in segs:
            if kind == "appoint":
                b = {"do": "appoint", "appoint": x["id"]}
                row = {"kind": "appoint", "id": x["id"], "name": self.app.chars.get(x["cid"], {}).get("name", ""),
                       "place": self.app.places.label(x["place"])}
                row["label"] = "%sとの約束（%s）" % (row["name"], row["place"])
            else:
                b = x
                if is_near(x.get("place")):
                    b = dict(x, place=nearest(self.app, x["place"], here, s))
                row = dict(x, kind="item", label=self.label(x), cont=cont)
            to = self._where(b)
            if kind == "item" and here != HOME_ME and b["do"] == "meal" and b.get("how") in ("out", "buy", "bento"):
                to = here                         # 出先のすぐあとの外食・お弁当は, 近くで
            if to != here:
                if to != HOME_ME:                 # 出先へ: 着く時刻から逆算して出る. 前の帯はそこで切り上げる
                    t_dep, lg = self.depart(here, b, s)
                    if lg and lg["min"] >= 1:
                        for r in reversed(rows):
                            if r["_e"] <= t_dep:
                                break
                            r["_e"] = max(r["_s"], t_dep)
                            if r["kind"] != "move" and r["_e"] - r["_s"] < 60:
                                r["skip"] = True
                        rows.append({"kind": "move", "_s": t_dep, "_e": s, "how": lg["how"], "min": round(lg["min"]), "fare": lg["fare"],
                                     "from": here, "to": to})
                        row["dep"] = hm(t_dep)
                else:                             # 家へ: この時刻に出先を出て, 着いてから
                    m, lg = self.leg_min(here, to, None, s)
                    if lg and lg["min"] >= 1:
                        rows.append({"kind": "move", "_s": s, "_e": min(e, s + m * 60), "how": lg["how"], "min": round(lg["min"]),
                                     "fare": lg["fare"], "from": here, "to": to})
                        s = min(e, s + m * 60)
                here = to
            row.update(_s=s, _e=e)
            rows.append(row)
        out = []
        for r in rows:
            s, e = r.pop("_s"), r.pop("_e")
            r.update(s=mins(s), e=mins(e), from_hm=hm(s), to_hm=hm(e))
            if r["kind"] == "move":
                r.update(at=r["from_hm"], end=r["to_hm"])          # 以前の形 (移動の行の at / end)
            out.append(r)
        return out

    def day_rows(self, date, now=None):
        """画面に出すその日の流れ. まだ予定を入れていない日は, 行動パターンを写したときの形 (行の id は r:日付:時刻)."""
        p = self.rec()
        items = [y for y in p["items"] if y["date"] == date]
        if items:
            return self.day_rows_of(items, date), True
        tmp = {"items": []}
        self._fill(tmp, date, now)
        for y in tmp["items"]:
            y["id"] = "r:%s:%s" % (date, y["at"])
        return self.day_rows_of(tmp["items"], date), False

    def set_fallback(self, items, now=None):
        self.rec()["fallback"] = [self._norm(b) for b in items or []][:8]
        self.save()
        return self.view(now)

    def set_auto(self, street=None, reply=None, now=None):
        from .msgreply import KINDS
        if street not in (None, "") + STREET_POLICY:
            raise ValueError("ばったりの方針が違います")
        if reply not in (None, "") and reply not in KINDS:
            raise ValueError("返事の方針が違います")
        self.rec()["auto"] = {"street": street or None, "reply": reply or None}
        self.save()
        return self.view(now)

    GO_LABEL = {"walk": "歩いて", "bike": "自転車で", "car": "車で", "transit": "電車・バスで", "route:1": "電車・バス（乗り換え少なめ）で",
                "taxi": "タクシーで"}

    def label(self, b):
        """予定の 1 行の名前 (行き方を決めていれば, 後ろに)."""
        t = self._label(b)
        return "%s・%s" % (t, self.GO_LABEL[b["go"]]) if b.get("go") in self.GO_LABEL else t

    def _label(self, b):
        from .offline import DO_LABEL, MEAL_HOW
        app = self.app
        if b["do"] == "out":
            return "外出（%s）" % app.places.label(b.get("place"))
        if b["do"] == "meal":
            return "食事（%s%s）" % (MEAL_HOW.get(b.get("how") or "cook", ""), "・" + app.places.label(b["place"]) if b.get("place") else "")
        if b["do"] == "practice" and b.get("skill"):
            from .solo import SKILL_LABEL
            if str(b["skill"]).startswith("qual:"):
                from .quals import QUALS
                return "研鑽（%sの勉強）" % (QUALS.get(b["skill"][5:]) or {}).get("label", b["skill"])
            return "研鑽（%sの練習）" % SKILL_LABEL.get(b["skill"], b["skill"])
        if b["do"] == "chores":
            from .offline import CHORE_PARTS
            return "家事（%s）" % CHORE_PARTS.get(b.get("skill") or "", "全部")
        if b["do"] == "jog":
            return "ジョギング（%s）" % app.places.label(b.get("place") or "park")
        return DO_LABEL.get(b["do"], b["do"])

    def view(self, now=None):
        now = now or time.time()
        self.purge(now)
        p = self.rec()
        appts = [{"t": x["t"], "date": datetime.fromtimestamp(x["t"]).strftime("%Y-%m-%d"),
                  "at": datetime.fromtimestamp(x["t"]).strftime("%H:%M"), "name": self.app.chars.get(x["cid"], {}).get("name", ""),
                  "place": self.app.places.label(x["place"])}
                 for x in self.app.appoint.all() if x["status"] in ("set", "waiting") and x["t"] > now]
        days = {}
        for d in self.dates(now):
            rows, planned = self.day_rows(d, now)
            days[d] = {"rows": rows, "planned": planned}
        return {"items": [dict(x, label=self.label(x)) for x in p["items"]], "days": days,
                "fallback": [dict(x, label=self.label(x)) for x in p["fallback"]],
                "auto": p["auto"], "dates": self.dates(now), "horizon": self.horizon_days(),
                "skill": round(self.plan_skill(), 1), "appoints": appts,
                "appoint_block": [APPOINT_LEAD // 60, APPOINT_SPAN // 60]}

    # ------------------------------------------------------------------ 画面を開いている間
    def live(self, now=None):
        """画面を開いている間に予定の時刻が来た: 知らせて記録するだけ (何もしない). 知らせた文の一覧を返す."""
        now = now or time.time()
        out = []
        changed = False
        for x in self.rec()["items"]:
            t = self.item_t(x)
            if t <= now and not x.get("noticed"):
                x["noticed"] = True
                changed = True
                if now - t < 15 * 60 and not (x.get("copy") or x.get("resume")):    # 写した行動パターンの行は知らせない          # 閉じていた間に過ぎた分は, 戻ったときの報告に任せる
                    msg = "予定の時刻になった（%s %s）" % (x["at"], self.label(x))
                    self.app.solo.note("plan", msg, now)
                    out.append(msg)
        if changed:
            self.save()
        return out

    @staticmethod
    def item_t(x):
        return datetime.strptime("%s %s" % (x["date"], x["at"]), "%Y-%m-%d %H:%M").timestamp()

    # ------------------------------------------------------------------ 閉じていた間
    def cannot(self, b, s, stamina):
        """そのコマンドを s にできない理由 (できれば None)."""
        app = self.app
        do = b["do"]
        dt = datetime.fromtimestamp(s)
        if is_near(b.get("place")):              # 「いちばん近い○○」: 家から見て (出るときに, いまいる所から決め直す. A10)
            b = dict(b, place=nearest(app, b["place"], HOME_ME, s))
        if do == "out":
            o = open_state(b.get("place") or "", dt)
            if not o["open"]:
                return "%sが閉まっていた" % app.places.label(b.get("place"))
            if stamina < 15:
                return "疲れきっていた"
            from .places import PLACES
            fee = int((PLACES.get(b.get("place") or "") or {}).get("fee", 0))
            if fee and app.life.player_state()["money"] < fee:
                return "お金が足りなかった（入場料）"
        if do == "meal" and (b.get("how") or "cook") != "cook":
            o = open_state(b.get("place") or "", dt)
            if not o["open"]:
                return "%sが閉まっていた" % app.places.label(b.get("place"))
            if app.life.player_state()["money"] < 1000:
                return "お金が足りなかった"
        if do == "work":
            lo, hi = (app.life.econ().get("work_hours") or [6, 23])[:2]
            if not (lo <= dt.hour < hi):
                return "仕事の時間外だった"
            if app.body.level() >= 3:
                return "体調が悪かった"
        if do == "parttime" and not app.earn.pt():
            return "アルバイトをしていない"
        if do in ("chores", "practice", "jog") and stamina < 25:
            return "疲れていた"
        if do == "read" and app.items.count("novel") <= 0 and not app.life.player_state().get("reading"):
            return "読む本がなかった"
        return None

    def slots(self, t0, t1):
        """[t0, t1) を 約束 / 予定 / 空き に分ける [(開始, 終了, 種類, もの)]. 予定は次の予定 (同じ日のうち) まで."""
        app = self.app
        cuts = []
        for x in app.appoint.all():
            if x["status"] in ("set", "waiting") and t0 <= x["t"] < t1:
                cuts.append((x["t"], min(t1, x["t"] + APPOINT_SPAN), "appoint", x))
        from .quals import EXAM_H, QUALS
        for qid, a in app.quals.rec()["apps"].items():          # 資格の試験 (10〜13 時はふさがる)
            if a.get("status") not in ("applied", "taken") or qid not in QUALS:
                continue
            d = datetime.fromisoformat(a["exam"])
            es, ee = d.replace(hour=EXAM_H[0]).timestamp(), d.replace(hour=EXAM_H[1]).timestamp()
            if es < t1 and ee > t0:
                cuts.append((max(es, t0), min(ee, t1), "exam", QUALS[qid]["label"]))
        items = sorted(((self.item_t(x), x) for x in self.rec()["items"]), key=lambda y: y[0])
        plan = []
        for i, (t, x) in enumerate(items):
            end_of_day = (datetime.fromtimestamp(t).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).timestamp()
            nxt = items[i + 1][0] if i + 1 < len(items) else 9e18
            s, e = max(t, t0), min(nxt, end_of_day, t1)
            if e > s:
                plan.append((s, e, "plan", x))
        out = []
        t = t0
        segs = sorted(plan, key=lambda y: y[0])
        for s, e, kind, x in segs:
            if s > t:
                out.append((t, s, "gap", None))
            out.append((max(s, t), e, kind, x))
            t = max(t, e)
        if t < t1:
            out.append((t, t1, "gap", None))
        # 約束の時間は約束が先: 重なるところを削る
        res = []
        for s, e, kind, x in out:
            pieces = [(s, e)]
            for a0, a1, _, _ in cuts:
                nxt = []
                for p0, p1 in pieces:
                    if a1 <= p0 or a0 >= p1:
                        nxt.append((p0, p1))
                        continue
                    if p0 < a0:
                        nxt.append((p0, a0))
                    if a1 < p1:
                        nxt.append((a1, p1))
                pieces = nxt
            res += [(p0, p1, kind, x) for p0, p1 in pieces if p1 - p0 >= 60]
        res += cuts
        return sorted(res, key=lambda y: y[0])
