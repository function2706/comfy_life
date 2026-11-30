"""セリフ生成 (LLM. 任意・既定はオフ) の確認 (一時データ, 画像生成なし. LLM の呼び出しは差し替え, 外には繋がない).
- オフなら呼ばない (定型のセリフ). オンなら定型のセリフを参考に書き直す (text_src = llm)
- 呼び出しに失敗したら定型のセリフのまま続け, 失敗の理由を返す (llm_error)
- ナレーション (（…）) と「LLM を使わない」コマンドは定型のまま
- プロンプトには間柄 (いまの段階) とあなたの紹介が入る. 「一緒に暮らしています」とは決めつけない
- 以前の既定のプロンプトのままの設定は, 読み込むとき今の既定に (自分で書いたものはそのまま)
- 日記: オンなら LLM が書く (src = llm). 失敗したら定型

    python tools/test_llm.py
"""
import json
import os
import random
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import engine, llm, store  # noqa: E402
from testclock import fix_noon  # noqa: E402

fix_noon(engine)


def main():
    random.seed(7)
    tmp = tempfile.mkdtemp(prefix="kurashi_test_")
    store.DATA = tmp
    real_chat = llm.chat
    calls = []

    def fake(cfg, system, user):
        calls.append((system, user))
        return "LLM のセリフ"

    def boom(cfg, system, user):
        raise RuntimeError("LLM に接続できません (テスト)")

    try:
        app = engine.App()
        app.save_settings({"auto_generate": False, "player": {"name": "ユウ", "job": "エンジニア"}})
        cid = app.settings["active_character"]
        st = app.state(cid)

        def talk():
            st["cooldowns"] = {}
            return app.act("talk", cid)

        # ---- 1. 既定はオフ: 呼ばない
        assert not app.settings["llm"]["enabled"]
        llm.chat = fake
        r = talk()
        assert not calls and r["entry"]["text_src"] == "template" and r["llm_error"] is None, r["entry"].get("text_src")
        print("オフ: OK |", r["entry"]["text"][:40])

        # ---- 2. オン: 定型のセリフを参考に書き直す. プロンプトに間柄とあなたの紹介. 「一緒に暮らしています」と決めつけない
        app.save_settings({"llm": {"enabled": True}})
        r = talk()
        system, user = calls[-1]
        assert r["entry"]["text"] == "LLM のセリフ" and r["entry"]["text_src"] == "llm" and r["llm_error"] is None, r["entry"]
        assert "との間柄" in system and "エンジニア" in system and "一緒に暮らしています" not in system, system
        assert "参考セリフ" in user
        print("オン: OK | 間柄:", system[system.index("との間柄"):][:30])

        # ---- 3. 失敗したら定型のまま続ける (理由を返す)
        llm.chat = boom
        r = talk()
        assert r["entry"]["text_src"] == "template" and r["entry"]["text"] and "接続できません" in (r["llm_error"] or ""), r
        print("失敗: OK |", r["llm_error"])

        # ---- 4. 「LLM を使わない」コマンドは呼ばない
        llm.chat = fake
        n = len(calls)
        skip = next(a for a in app.actions if a.get("no_llm"))
        assert skip["id"] in ("look", "watch_quietly", "sleeping_face", "leave_alone", "side_job", "invest_buy", "invest_sell"), skip["id"]
        st["cooldowns"] = {}
        try:
            app.act(skip["id"], cid)
        except ValueError:
            pass                                   # いまはできないコマンドでも, 呼ばれていないことだけ見る
        assert len(calls) == n, "LLM を使わないコマンドで呼んだ"
        print("LLM を使わないコマンド: OK |", skip["name"])

        # ---- 5. 日記: オンなら LLM が書く. 失敗したら定型
        d = app.solo.write_diary()
        assert d["src"] == "llm" and d["text"] == "LLM のセリフ", d
        llm.chat = boom
        d = app.solo.write_diary()
        assert d["src"] == "template" and d["text"], d
        print("日記: OK")

        # ---- 6. 以前の既定のプロンプトは今の既定に. 自分で書いたものはそのまま
        p = store.dpath("settings.json")
        g = store.load(p)
        g["llm"]["system"] = store.OLD_LLM_SYSTEM
        store.save(p, g)
        assert "一緒に暮らしています" not in store.load_settings()["llm"]["system"]
        g["llm"]["system"] = "自分で書いたプロンプト"
        store.save(p, g)
        assert store.load_settings()["llm"]["system"] == "自分で書いたプロンプト"
        assert json.dumps(store.load(os.path.join(store.DEFAULTS, "settings.json"))["llm"]).count("一緒に暮らしています") == 0
        print("以前の既定のプロンプト: OK")
        print("ALL OK")
    finally:
        llm.chat = real_chat
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
