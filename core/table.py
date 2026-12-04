"""卓と席: 3 人以上のゲームの土台 (残件 A27・A28 / S22).

卓はいまのゲームの状態 (相手キャラの st["game"]) の中の game["table"] に持つ. 席に着くキャラはいまは相手 1 人なので,
ゲームの途中で始められないこと (App.blocked)・場所が合わなくなれば打ち切り (games.place_why)・閉じる / 開き直す / 再起動で
続きから・二重に始めない, を 2 人用のゲームと同じ仕組みで受ける. 登録キャラが 2 人以上並ぶ (A31 / S26) ときに, ワールドの卓へ移す.

卓: {"seats": [席...], "mode": real (実物の牌・カードで. 店の常連が座る) / video (家のゲーム機で. 空いた席は CPU),
     "place": 卓のある店の id (real のとき), "cpu": weak / normal / strong (video のとき)}
席 (並びは手番の順. 0 = あなた (画面の下), 続けて右・上・左. 3 人なら右・左):
  {"who": "you"}                                    あなた
  {"who": "char", "cid": …}                          相手キャラ (強さ・誤りは games._skill. セリフ・記録・関係の変化はこの人に出る)
  {"who": "npc", "name", "skill", "err", "attack", "riichi"}   店の常連 / ゲーム機の CPU. 関係の値・状態・ログを持たない.
                                                    その卓のあいだだけの席で, 卓が終われば消える (セーブには卓の中にだけある)
空いた席の埋め方 (A28): 卓のある店 (places.TABLES) では常連の顔ぶれから空いた席の数だけ選ぶ. 家 (あなたの家・相手の家) では
ゲーム機で遊ぶ体にして, 空いた席は CPU (強さは始めるときに選ぶ). 家で知らない人が入るのは不自然なので, 家の実物の卓は作らない.
"""
import random

from . import places as places_mod

POS = {2: ("bottom", "top"), 3: ("bottom", "right", "left"), 4: ("bottom", "right", "top", "left")}
CPU = {"weak": {"label": "弱い", "skill": 0.35, "err": 0.22}, "normal": {"label": "ふつう", "skill": 0.6, "err": 0.08},
       "strong": {"label": "強い", "skill": 0.85, "err": 0.02}}
MODE_LABEL = {"real": "実物", "video": "ゲーム機"}


def char_seat(n):
    """相手キャラの席: 向かい (4 人) / 右 (3 人)."""
    return 2 if n == 4 else 1


def place_table(pid):
    """卓のある店の定義 (places.TABLES). 2 店目以降 (種類:番号) も種類の定義で. 無ければ None."""
    if not pid:
        return None
    return places_mod.TABLES.get(pid) or places_mod.TABLES.get(places_mod.kind_of(pid))


def npc_from(reg, rnd=random):
    """常連の定義 → 席. 強さから誤りの率を決める (強いほど少ない)."""
    sk = float(reg.get("skill", 0.6))
    return {"who": "npc", "name": reg["name"], "skill": sk, "err": round(max(0.01, 0.25 - 0.25 * sk), 3),
            "attack": float(reg.get("attack", 0.5)), "riichi": float(reg.get("riichi", 0.7))}


def cpu_seat(i, level):
    c = CPU.get(level) or CPU["normal"]
    return {"who": "npc", "name": "CPU %d" % i, "skill": c["skill"], "err": c["err"], "attack": 0.5, "riichi": 0.7, "cpu": True}


def new(cid, n, mode, place=None, cpu="normal", rnd=random):
    """n 人の卓を作る. mode real は place の常連から, video は CPU で空いた席を埋める."""
    if n not in POS or n < 3:
        raise ValueError("卓は 3〜4 人です")
    seats = [None] * n
    seats[0] = {"who": "you"}
    seats[char_seat(n)] = {"who": "char", "cid": cid}
    empty = [i for i in range(n) if seats[i] is None]
    if mode == "real":
        t = place_table(place)
        if not t:
            raise ValueError("ここには卓がありません")
        regs = rnd.sample(t["regulars"], len(empty))
        for i, r in zip(empty, regs):
            seats[i] = npc_from(r)
    else:
        if cpu not in CPU:
            raise ValueError("CPU の強さが違います")
        for k, i in enumerate(empty, 1):
            seats[i] = cpu_seat(k, cpu)
    return {"seats": seats, "mode": mode, "place": place if mode == "real" else None, "cpu": cpu if mode == "video" else None}


def seat_of(table, who):
    """あなた (you) / 相手キャラ (char) の席の番号."""
    for i, s in enumerate(table["seats"]):
        if s["who"] == who:
            return i
    return None


def name_of(table, i, char_name, you="あなた"):
    s = table["seats"][i]
    return you if s["who"] == "you" else char_name if s["who"] == "char" else s["name"]


def view(table, char_name):
    """画面に出す席の並び (自分が下, ほかは右・上・左)."""
    n = len(table["seats"])
    return [{"who": s["who"], "name": name_of(table, i, char_name), "pos": POS[n][i], "cpu": bool(s.get("cpu"))}
            for i, s in enumerate(table["seats"])]
