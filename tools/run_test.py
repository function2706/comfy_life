"""テストを流しながら, 一定の間隔で「経過時間・いまいる所」を 1 行出す (止まっているか・遅いだけかを出力で見分けるため).

    python tools/run_test.py tools/test_food.py [--every 30] [--limit 900] [テストの引数 ...]

- テストの出力はそのまま出す. それに混ぜて, every 秒ごとに
    [hb 120s] core/items.py:494 home <- core/body.py:577 _skill_for (前回と違う所)
  のように, テストの本体 (メインのスレッド) がいま実行しているこのリポジトリの中の関数を 2 段まで出す.
  同じ所が続くと「(同じ所 N 回目)」. 動いていれば行が変わる.
- limit 秒を超えたら, その時のスタックを全部出して終わる (終了コード 124).
- 終わったら [done 123s exit=0] を出す.
WORKFLOW 4 章 2.6: テストは原則これを通して流し, 見張り (Monitor) は [hb / [done / Traceback を拾う.
"""
import os
import runpy
import sys
import threading
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _where(frame, test):
    """いまいる所 (内側から 2 段) と, テストの何行目か."""
    out, at = [], ""
    while frame is not None:
        f = os.path.abspath(frame.f_code.co_filename)
        if f == test and not at:
            at = "（テスト %d 行目）" % frame.f_lineno
        if f.startswith(ROOT) and "run_test.py" not in f and len(out) < 2:
            out.append("%s:%d %s" % (os.path.relpath(f, ROOT).replace("\\", "/"), frame.f_lineno, frame.f_code.co_name))
        frame = frame.f_back
    return (" <- ".join(out) or "(外のライブラリの中)") + at


def main():
    for s in (sys.stdout, sys.stderr):      # ログをファイルに流すと cp932 になり, 絵文字 (📱 など) を書けずに落ちていた
        s.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    every, limit = 30.0, 0.0
    while args and args[0].startswith("--"):
        k = args.pop(0)
        if k == "--every":
            every = float(args.pop(0))
        elif k == "--limit":
            limit = float(args.pop(0))
    if not args:
        print(__doc__)
        return 2
    path = os.path.abspath(args[0])
    sys.argv = [path] + args[1:]
    sys.path.insert(0, os.path.dirname(path))
    main_id = threading.get_ident()
    start = time.monotonic()     # テストが time.time を進める (時計を進めて確かめる) ので, 経過は monotonic で
    done = threading.Event()

    def beat():
        last, same = None, 0
        while not done.wait(every):
            el = time.monotonic() - start
            fr = sys._current_frames().get(main_id)
            w = _where(fr, path)
            same = same + 1 if w == last else 0
            last = w
            print("[hb %ds] %s%s" % (el, w, "（同じ所 %d 回目）" % (same + 1) if same else ""), flush=True)
            if limit and el >= limit:
                print("[limit %ds] 打ち切り. その時のスタック:" % el, flush=True)
                traceback.print_stack(fr, file=sys.stdout)
                sys.stdout.flush()
                os._exit(124)

    threading.Thread(target=beat, daemon=True).start()
    code = 0
    try:
        runpy.run_path(path, run_name="__main__")
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except BaseException:  # noqa: BLE001 - 落ちたらそのまま出して, 終了コード 1
        traceback.print_exc(file=sys.stdout)
        code = 1
    done.set()
    print("[done %ds exit=%d]" % (time.monotonic() - start, code), flush=True)
    sys.stdout.flush()
    os._exit(code)


if __name__ == "__main__":
    sys.exit(main())
