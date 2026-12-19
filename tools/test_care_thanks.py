"""離れて届く気づかい (寒さ・暑さ: msg_cold / msg_hot. favor のある apart の働きかけ) へのお礼 (12/19 ユーザー「寒さを労ってくれたことに関する感謝ができない」).
届いた時点でお礼の心当たり (manners.favor) に入り, 返事の前でもお礼が届く. 返事をしても心当たりは重ならない.
返事を待たせたまま「ありがとう」を送ると, それが返事になる (返事のないまま残らない). 別のことへのお礼では閉じない.
以前のセーブで届いていた分 (心当たりに入っていない) は, 返事・お礼のときに届いた時のこととして入る (一時データ, 画像生成なし).

    python tools/test_care_thanks.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, memquiz, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(3)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("気づかい")
        cid = app.settings["active_character"]
        char, st = app.char(cid), app.state(cid)
        P, M = app.presence, app.manners

        def arrive(aid, now):
            st["approach"] = None
            st["favors"] = []
            st.pop("ap_last", None)
            ctx = dict(app.context(char, st, datetime.fromtimestamp(now)), apart=True)
            e = P.fire(char, st, now, ctx, force=aid)
            assert e is not None and (st.get("approach") or {}).get("id") == aid, aid
            return e

        def worries():
            return [f for f in st.get("favors") or [] if f["what"] == "worry"]

        for aid in ("msg_cold", "msg_hot"):
            # 1. 届いた時点で心当たりに入る. お礼の判定は「届いた」(何のお礼？ にならない) で, 気づかいのまとまり
            now = time.time()
            arrive(aid, now)
            assert len(worries()) == 1 and st["approach"].get("fav"), (aid, st.get("favors"))
            q = memquiz.ask(app, cid, "thanks", now + 60)          # お礼の理由を選ぶ窓にも出る
            labels = [c["label"] for c in q["choices"]]
            assert any("気づかって" in x for x in labels), labels
            st.get("quiz", {}).pop("thanks", None)
            key, _ = M.thanks(st, now + 60, char)
            assert key == "thanks" and M.thanks_grp() == "care", (aid, key)

            # 2. 返事をしても心当たりは重ならない (お礼を言ったあとに返しても, 新しい心当たりは増えない)
            st["msg_pending"] = None
            app.answer_approach("reply", cid, choice="cheerful")
            assert not st.get("approach") and len(worries()) == 1, (aid, st.get("favors"))

            # 3. 返事を待たせたまま「ありがとう」を送る: それが返事になる. 返事の速さも覚える
            now = time.time()
            arrive(aid, now)
            n0 = len(app.chat.load(cid)["items"])
            app.chat.send(cid, "thanks")
            assert not st.get("approach"), "お礼で返事にならなかった: %s" % aid
            assert len(worries()) == 1
            assert len(app.chat.load(cid)["items"]) > n0, "お礼のメッセージが送られていない"

            # 4. 別のことへのお礼では閉じない
            now = time.time()
            arrive(aid, now)
            assert not P.thanked_by_msg(char, st, {"type": "favor", "what": "selfie"}, now)
            assert not P.thanked_by_msg(char, st, {"type": "forgave"}, now)
            assert (st.get("approach") or {}).get("id") == aid
            # 同じことを選んだお礼なら閉じる
            assert P.thanked_by_msg(char, st, {"type": "favor", "what": "worry", "t": now}, now + 30)
            assert not st.get("approach")

            # 5. 以前のセーブ: 届いたとき心当たりに入っていない (fav なし). お礼で返すと, 届いた時のこととして入る
            t0 = time.time()
            arrive(aid, t0)
            st["approach"].pop("fav")
            st["favors"] = []
            assert P.thanked_by_msg(char, st, None, t0 + 1800)
            assert len(worries()) == 1 and abs(worries()[0]["t"] - t0) < 1, st.get("favors")
            #    返事 (返す) のときも同じ
            arrive(aid, t0)
            st["approach"].pop("fav")
            st["favors"] = []
            st["msg_pending"] = None
            app.answer_approach("reply", cid, choice="worry")
            assert len(worries()) == 1 and abs(worries()[0]["t"] - t0) < 1, st.get("favors")
            print(aid, "OK")

        # 6. そばでの働きかけ (お茶を淹れてくれた) は今までどおり, 応じたときに心当たりに入る (届いた時点では入らない)
        tea = P.find("tea")
        assert tea and tea.get("favor") and not tea.get("apart")
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
