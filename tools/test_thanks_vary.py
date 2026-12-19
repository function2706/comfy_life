"""お礼と謝罪のバリエーション (A119).
- 働きかけでしてくれたこと (お茶 tea → 飲み物を淹れてくれた・気づかい msg_cold → 気づかってくれた) を受けると, お礼の心当たりになる.
  「あとで」なら心当たりにならない
- 家に上げてくれた (bonds.start の visit)・泊めてくれた (stay._begin の visit) も心当たり. 招いた (guest) は違う
- お礼の記憶の問い (core/memquiz.py) に「飲み物を淹れてくれた」が並び, 選ぶと効く. その場のお礼の反応は「手間」のまとまり (thank.thanks_effort)
- メッセージ・電話のお礼の返事は, 会ってのセリフを 📱 で (chat.grp_line). もう聞いた (thanks_again) は今までどおり
- 許した謝罪は, 何への謝罪かで返事が分かれる (約束なしに家に行った → 急に訪ねた apologize.apology_visit / 散らかっていた → 迷惑 / 言い争い → 言い方・態度)
- 約束なしに訪ねて迎えてもらえても, 気にする見込みがある: 夜・手が離せないと上がる / 上がり慣れると下がる / 先に謝ると下がる /
  続けて先に謝るほど, その効きが薄れる (bonds.tire と同じ形). 気にしたら謝る理由 (drop_in) に残る
くじは見込みの式で確かめる (乱数を回さない). 一時データ.

    python tools/test_thanks_vary.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from core import engine, store, memquiz, msgpick  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def texts(app, char, aid, rkey):
    """コマンドの反応 rkey の, ありうる文 (性格のセリフ + 既定). 記録は 1 行目で比べる (家の様子などの一言が続くことがある)."""
    p = app.personas.get(char.get("persona_id") or "") or {}
    got = p.get("lines", {}).get("%s.%s" % (aid, rkey)) or []
    got = [got] if isinstance(got, str) else list(got)
    got += [r["text"] for r in app.action(aid)["reactions"] if r.get("key") == rkey]
    return [app.format_text(t, char, app.scene_at(char, app.state(char["id"]), datetime.now()), datetime.now()) for t in got]


def main():
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    try:
        app = engine.App()
        app.save_settings({"auto_generate": False})
        app.create_world("お礼と謝罪")
        cid = app.settings["active_character"]
        char = app.char(cid)
        app.bonds.set_stage(cid, "visit")
        M = app.manners
        st = app.state(cid)
        now = time.time()

        # ---- 1. 働きかけでしてくれたこと → 心当たり
        for aid, what in (("tea", "drink"), ("coffee", "snack"), ("stay_bed", "bed")):
            st["favors"] = []
            app.force_approach(aid, cid)
            app.answer_approach("accept", cid)
            assert [f["what"] for f in st["favors"]] == [what], (aid, st["favors"])
        st["favors"] = []
        app.force_approach("tea", cid)
        app.answer_approach("later", cid)
        assert not st.get("favors"), st["favors"]
        st["favors"] = []
        app.force_approach("msg_cold", cid)          # メッセージ: どんな返し方でも, 気づかってくれたことは変わらない
        app.answer_approach("reply", cid, choice=None)
        assert [f["what"] for f in st["favors"]] == ["worry"], st["favors"]
        print("働きかけ → 心当たり: OK")

        # ---- 2. 家に上げてくれた・泊めてくれた
        st["favors"] = []
        app.bonds.start(cid, "visit", now)
        assert [f["what"] for f in st["favors"]] == ["host"], st["favors"]
        w = app.stay.rec(cid)
        app.stay._begin(w, char, now)
        assert [f["what"] for f in st["favors"]] == ["host", "stay"], st["favors"]
        app.bonds.end(go_home=False)
        st["favors"] = []
        app.bonds.start(cid, "guest", now)
        app.stay._begin(app.stay.rec(cid), char, now)
        assert not st["favors"], st["favors"]
        app.bonds.end(go_home=False)
        print("家に上げてくれた・泊めてくれた: OK (招いたときは心当たりにならない)")

        # ---- 3. その場のお礼: 問いに並び, 選ぶと「手間」の返事
        st["favors"] = []
        M.favor(st, "drink", now - 600)
        app.bonds.set_stage(cid, "live")             # 同居: いつもそばにいる (その場のコマンドができる)
        q = memquiz.ask(app, cid, "thanks", time.time())
        tok = next(c["id"] for c in q["choices"] if c["label"] == "飲み物を淹れてくれた")
        st["cooldowns"], st["override"] = {}, None
        e = app.act("thank", cid, opts={"pick": tok})["entry"]
        assert e["text"].split("\n")[0] in texts(app, char, "thank", "thanks_effort"), e["text"]
        print("その場のお礼 (飲み物):", e["text"])

        # ---- 4. メッセージのお礼: 会ってのセリフを 📱 で. 2 回目は今までどおり
        st["favors"] = []
        M.favor(st, "lent", time.time() - 600)
        k, eff, ex = M.reply(char, st, "thanks", time.time(), {}, {})
        assert k == "thanks" and ex.get("grp") == "money", (k, ex)
        line = app.chat.line(char, k, ex)
        assert line.startswith("📱『") and any(t.replace("（", "").split("）")[-1].strip()[:6] in line for t in texts(app, char, "thank", "thanks_money")), line
        k2, _, ex2 = M.reply(char, st, "thanks", time.time(), {}, {})
        assert k2 == "thanks_again" and not ex2, (k2, ex2)
        print("メッセージのお礼 (お金):", line)

        # ---- 5. 許した謝罪: 何への謝罪かで返事が分かれる
        for act, grp in (("_drop_in", "visit"), ("_home", "trouble"), ("_fight", "hurt"), ("_appoint", "promise"), ("_borrow", "money"), ("_offline", "contact")):
            st["reasons"], st["apologies"], st["apology_last"] = [], [], None
            app.life.add_reason(st, "player", "bad", "テストの理由", time.time() - 600, told=True, delta=-3, action=act)
            v = {"out": "quick", "r": st["reasons"][-1]}
            assert M.apology_grp(v) == grp, (act, M.apology_grp(v))
        # その場で謝る (許してもらえるように揺らぎを固定)
        st["reasons"], st["apologies"], st["apology_last"], st["apology_tries"] = [], [], None, []
        app.life.add_reason(st, "player", "bad", "約束もなしに家に来た", time.time() - 600, told=True, delta=-2, action="_drop_in")
        st["params"].update(mood=70, affection=70, trust=70)
        st["cooldowns"], st["override"] = {}, None
        g = random.gauss
        random.gauss = lambda m, s: 0.5
        try:
            e = app.act("apologize", cid)["entry"]
        finally:
            random.gauss = g
        assert e["text"].split("\n")[0] in texts(app, char, "apologize", "apology_visit"), e["text"]
        print("その場で謝る (急に訪ねた):", e["text"])
        # メッセージで謝る
        st["reasons"], st["apologies"], st["apology_last"], st["apology_tries"] = [], [], None, []
        app.life.add_reason(st, "player", "bad", "言い争いをした", time.time() - 600, told=True, delta=-2, action="_fight")
        random.gauss = lambda m, s: 0.5
        try:
            k, eff, ex = M.reply(char, st, "apology", time.time(), {}, {})
        finally:
            random.gauss = g
        assert k == "apology" and ex.get("grp") == "hurt", (k, ex)
        print("メッセージで謝る (言い争い):", app.chat.line(char, k, ex))

        # ---- 6. 急に訪ねたのを気にする見込み
        st["params"].update(affection=60)
        st.pop("home_fam", None)
        st.pop("tire", None)
        sc = {"busy": False}
        day, ngt = {"phase": "noon"}, {"phase": "night"}
        t = time.time()
        m_day = app.drop_mind_odds(char, st, day, sc, t)[0]
        m_night = app.drop_mind_odds(char, st, ngt, sc, t)[0]
        m_busy = app.drop_mind_odds(char, st, day, {"busy": True}, t)[0]
        app.athome.fam_add(cid, 0.9, t, st=st)
        m_fam = app.drop_mind_odds(char, st, day, sc, t)[0]
        st.pop("home_fam", None)
        s1 = app._drop_sorry(char, st, t)
        s2 = app._drop_sorry(char, st, t + 60)
        s3 = app._drop_sorry(char, st, t + 120)
        m_sorry = app.drop_mind_odds(char, st, day, sc, t, s1)[0]
        later = app._drop_sorry(char, st, t + 60 * 86400)          # 間を空ければ戻る
        assert m_night > m_day and m_busy > m_day and m_fam < m_day, (m_day, m_night, m_busy, m_fam)
        assert m_sorry < m_day and s1 > s2 > s3 and later > s3, (m_sorry, s1, s2, s3, later)
        # 人によって散る: 同じ性格・同じ場面でも, キャラ id で見込みが違う
        ms = {app.drop_mind_odds(dict(char, id="p%d" % i), st, day, sc, t)[0] for i in range(12)}
        assert max(ms) - min(ms) > 0.1, ms
        # 気にしたら, 謝る理由 (約束なしに家に行った) に残る
        st["reasons"] = []
        r0 = random.random
        random.random = lambda: 0.0
        try:
            d = app._drop_mind(char, st, ngt, sc, t)
        finally:
            random.random = r0
        r = st["reasons"][-1]
        assert d.get("mood", 0) < 0 and msgpick.reason_item(r) == "drop_in" and "夜遅く" in r["tell"], (d, r)
        print("急に訪ねたのを気にする見込み: OK | 昼 %.2f / 夜 %.2f / 手が離せない %.2f / 慣れた %.2f / 先に謝る %.2f (効き %.2f→%.2f→%.2f, 間を空けて %.2f) / 人による %.2f〜%.2f"
              % (m_day, m_night, m_busy, m_fam, m_sorry, s1, s2, s3, later, min(ms), max(ms)))
        print("ALL OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
