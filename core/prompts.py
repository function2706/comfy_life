"""組み込みの絵のプロンプト (コードが組み立てる行動の絵: 写メ・返信の自撮り・対面の表情・電話のあと …).

一覧は data/prompts.json (既定は defaults/prompts.json. 全体で 1 つ. 服・ポーズと同じく既定に増えたものは一度だけ足す):
[{id, label, where, pos, neg}]. コードは id で引くだけ (App.prompt). 文はコードに書かない.
🧩 の層は id (key) を持ち, ここへ書き戻す. 設定 → 組み込みの絵のプロンプト でも直せる.
"""
from . import store

FILE = "prompts.json"
# 既定から外した項目. 既定のまま (直していない) なら一覧からも消す (直したものは残す. 使われない).
# intim.you.*: 大人の場面の絵にあなた (男) を描かないことにした (12/12 ユーザー「男は映さなくていい」)
RETIRED = ("intim.you.half", "intim.you.naked")


def retired(key):
    """既定から外した id か. intim.act.* と intim.fin.in / out: 大人の場面の行為を「〈媒体〉で〈部位〉を〈型〉」に作り直した
    (S123 = A103 段 1. 層は intim.n / intim.m / intim.t / intim.k / intim.gear / intim.fin.<部位>)."""
    return key in RETIRED or key.startswith("intim.act.") or key in ("intim.fin.in", "intim.fin.out") or key in RETIRED_POSE


# 体勢を「二人それぞれの姿勢の組」に作り直した (S124 = A103 段 2): 名前の無い体勢の層は intim.pose.her / you.<姿勢> へ.
# 名前の付く組 (正常位など) と場所 (鏡の前・窓際・浴室) の層は同じ id のまま
RETIRED_POSE = tuple("intim.posture." + x for x in ("sit", "lie", "her_back", "kneel", "you_back", "spoon", "all_fours"))


class Prompts:
    def __init__(self):
        self.items = None

    def load(self):
        items = store.sync_list_defaults(FILE)
        from . import defaults_sync
        keep = [o for o in items if not retired(o.get("id") or "") or not defaults_sync.in_history("prompts", o["id"], o)]
        if len(keep) != len(items):
            store.save(store.dpath(FILE), keep)
        self.items = [self._norm(o) for o in keep]
        return self.items

    def all(self):
        return self.items if self.items is not None else self.load()

    def get(self, key):
        """{pos, neg}. 無い id は KeyError (コードと定義の食い違いを黙って描かない)."""
        o = next((x for x in self.all() if x.get("id") == key), None)
        if o is None:
            raise KeyError("組み込みの絵のプロンプトが見つかりません: %s" % key)
        return {"pos": o["pos"], "neg": o["neg"]}

    def item(self, key):
        return next((x for x in self.all() if x.get("id") == key), None)

    _shipped = None

    def shipped_key(self, pos, neg, prefix):
        """出荷時の既定 (defaults/prompts.json) で文 (pos, neg) がちょうど一致する prefix の id. 一つに決まらなければ None.
        A88 段 b より前に作った予定の行は文を直書きで持つ (移すとき文は 1 字も変えていない). それを定義の場面として扱い,
        🧩 から書き戻せるようにする (12/19 ユーザー「入浴中が直せない」)."""
        pos, neg = (pos or "").strip(), (neg or "").strip()
        if not pos:
            return None
        if Prompts._shipped is None:
            import os
            Prompts._shipped = [self._norm(o) for o in store.load(os.path.join(store.DEFAULTS, FILE), [])]
        hit = [o["id"] for o in Prompts._shipped if o["id"].startswith(prefix) and o["pos"] == pos and o["neg"] == neg]
        return hit[0] if len(hit) == 1 else None

    def set(self, key, pos, neg):
        items = [dict(x) for x in self.all()]
        o = next((x for x in items if x.get("id") == key), None)
        if o is None:
            raise KeyError("組み込みの絵のプロンプトが見つかりません: %s" % key)
        o["pos"], o["neg"] = pos, neg
        return self.save_all(items)

    def save_all(self, items):
        out = [self._norm(o) for o in items]
        ids = [o["id"] for o in out]
        if not all(ids) or len(ids) != len(set(ids)):
            raise ValueError("組み込みの絵のプロンプトの id が空か、重なっています")
        store.save(store.dpath(FILE), out)
        self.items = out
        return out

    @staticmethod
    def _norm(o):
        o = dict(o)
        for k in ("id", "label", "where", "pos", "neg"):
            o[k] = (o.get(k) or "").strip() if k in ("pos", "neg") else (o.get(k) or "")
        return o
