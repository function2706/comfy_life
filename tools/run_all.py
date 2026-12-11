"""全テスト (WORKFLOW 9 章) を組に分けて並列で流す.

    python -u tools/run_all.py [--jobs 3] [--only A,C] [--log DIR] [--resume FILE] > ログ

- --resume FILE: FILE に並んだ「通った件」(1 行 1 件. test_chat や test_state_keep#2) を飛ばして残りだけ流し,
  通った件を FILE に書き足す (電源を落とすなどで途中で止まっても, 同じ FILE で続きから). FILE は消えない所に置く.

- tools/test_*.py を全部. 組:
    A / B   ふつうのテストを半分ずつ (重いものを先に)
    C       test_state_keep を 6 状態ずつ (=名前,… で選ぶ)
    D       test_state_matrix を 6 状態ずつ
  test_comfy_output / test_reuse_dress / test_swap_after_gen / test_promptedit は tools/mock_comfy.py を立てて --comfy-port を付ける.
  test_focus_keep (ブラウザ) は B の先頭に 1 本.
- 終わったら 1 本ごとの時間を tools/test_times.json に書き足す (python tools/make_test_index.py で docs/TESTS.md の重さに).
- どれも tools/run_test.py を通す (打ち切り: ふつう 1500 秒・状態の組 2400 秒). 1 本ごとのログは --log のフォルダへ.
- 出力 (見張りはこの行だけ拾えばよい):
    [ok 12s] A test_chat           1 本終わるごと (落ちたら [NG …] と, ログの末尾)
    ~~ 経過 300s 済 40/265 落ち 1 実行中: …    5 分ごと
    == 組 A 終わり 131/131 本 落ち 0 812s ==     組が全部終わったとき
    == 全部終わり 265 本 落ち 0 2900s ==
"""
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
COMFY = ("test_comfy_output", "test_reuse_dress", "test_swap_after_gen", "test_promptedit")
# 先に流す重いもの (WORKFLOW 4 章の測った重さ)
HEAVY = ("test_focus_keep", "test_cookby", "test_food", "test_taste", "test_forfeit", "test_presence", "test_showoff",
         "test_mahjong_board", "test_cook_time", "test_posing", "test_pairs", "test_mealstock", "test_hunger", "test_frames",
         "test_minigames", "test_daifugo", "test_doubt", "test_table", "test_moneytalk", "test_circle_trouble")


def _states():
    sys.path.insert(0, ROOT)
    sys.path.insert(0, HERE)
    import ast
    names = {}
    for f, var in (("test_state_matrix.py", "STATES"), ("test_state_keep.py", "EXTRA")):
        tree = ast.parse(open(os.path.join(HERE, f), encoding="utf-8").read())
        for node in tree.body:
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == var:
                names[var] = [e.elts[0].value if hasattr(e.elts[0], "value") else e.elts[0].s for e in node.value.elts]
    return names["STATES"], names["STATES"] + names["EXTRA"]


def _chunks(xs, n):
    return [xs[i:i + n] for i in range(0, len(xs), n)]


def jobs(port):
    tests = sorted(f[:-3] for f in os.listdir(HERE) if f.startswith("test_") and f.endswith(".py"))
    plain = [t for t in tests if t not in ("test_state_keep", "test_state_matrix")]
    plain.sort(key=lambda t: (t not in HEAVY, HEAVY.index(t) if t in HEAVY else 0, t))
    a, b = plain[0::2], plain[1::2]          # 重いものが両方に散るように交互に
    if "test_focus_keep" in a:
        a.remove("test_focus_keep")
        b.insert(0, "test_focus_keep")
    out = []
    for g, ts in (("A", a), ("B", b)):
        for t in ts:
            extra = ["--comfy-port", str(port)] if t in COMFY else []
            out.append((g, t, t, extra, 1500))
    mat, keep = _states()
    for i, c in enumerate(_chunks(keep, 6)):
        out.append(("C", "test_state_keep", "test_state_keep#%d" % (i + 1), ["=" + ",".join(c)], 2400))
    for i, c in enumerate(_chunks(mat, 6)):
        out.append(("D", "test_state_matrix", "test_state_matrix#%d" % (i + 1), ["=" + ",".join(c)], 2400))
    return out


def _free(port):
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def main():
    args = sys.argv[1:]
    n_jobs, only, logdir, resume = 3, None, None, None
    while args:
        k = args.pop(0)
        if k == "--jobs":
            n_jobs = int(args.pop(0))
        elif k == "--only":
            only = set(args.pop(0).split(","))
        elif k == "--log":
            logdir = args.pop(0)
        elif k == "--resume":
            resume = args.pop(0)
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    logdir = logdir or tempfile.mkdtemp(prefix="kurashi_all_")
    os.makedirs(logdir, exist_ok=True)
    port = next(p for p in range(8189, 8300) if _free(p))
    passed = set()
    if resume and os.path.exists(resume):
        passed = {x.strip() for x in open(resume, encoding="utf-8") if x.strip()}
    todo = [j for j in jobs(port) if (not only or j[0] in only) and j[2] not in passed]
    if passed:
        print("--resume: 通った %d 件を飛ばす" % len(passed), flush=True)
    print("ログ: %s  ComfyUI の代役: %d  %d 本  並列 %d" % (logdir, port, len(todo), n_jobs), flush=True)
    mock = None
    if any(j[1] in COMFY for j in todo):
        mock = subprocess.Popen([sys.executable, os.path.join(HERE, "mock_comfy.py"), "--port", str(port), "--delay", "0.2"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=ROOT)
        time.sleep(2)
    lock = threading.Lock()
    queue = list(todo)
    running, failed = {}, []
    per_group = {}
    for j in todo:
        per_group.setdefault(j[0], [0, 0, 0, None])     # 本数, 済, 落ち, 始め
        per_group[j[0]][0] += 1
    t0 = time.time()
    done_n = [0]
    secs = {}
    env = dict(os.environ, PYTHONIOENCODING="utf-8")

    def worker():
        while True:
            with lock:
                if not queue:
                    return
                g, t, label, extra, limit = queue.pop(0)
                running[label] = time.time()
                if per_group[g][3] is None:
                    per_group[g][3] = time.time()
            log = os.path.join(logdir, label.replace("#", "_") + ".log")
            st = time.time()
            with open(log, "w", encoding="utf-8") as fh:
                code = subprocess.call([sys.executable, "-u", os.path.join(HERE, "run_test.py"), "--limit", str(limit),
                                        os.path.join(HERE, t + ".py")] + extra, stdout=fh, stderr=subprocess.STDOUT, cwd=ROOT, env=env)
            sec = time.time() - st
            with lock:
                running.pop(label, None)
                if code in (0, 1):      # 打ち切り (124) は時間に数えない
                    secs[label] = sec
                done_n[0] += 1
                pg = per_group[g]
                pg[1] += 1
                if code:
                    pg[2] += 1
                    failed.append(label)
                    tail = open(log, encoding="utf-8", errors="replace").read().splitlines()
                    tail = [x for x in tail if not x.startswith("[hb ")][-8:]
                    print("[NG %ds exit=%s] %s %s  (%s)" % (sec, code, g, label, log), flush=True)
                    for x in tail:
                        print("    | " + x[:300], flush=True)
                else:
                    print("[ok %ds] %s %s" % (sec, g, label), flush=True)
                    if resume:
                        with open(resume, "a", encoding="utf-8") as fh:
                            fh.write(label + "\n")
                if pg[1] == pg[0]:
                    names = [x for x in failed if any(x == j[2] and j[0] == g for j in todo)]
                    print("== 組 %s 終わり %d/%d 本 落ち %d%s %ds ==" % (g, pg[1] - pg[2], pg[0], pg[2],
                          " (" + ", ".join(names) + ")" if names else "", time.time() - pg[3]), flush=True)

    def ticker():
        while not stop.wait(300):
            with lock:
                now = time.time()
                print("~~ 経過 %ds 済 %d/%d 落ち %d 実行中: %s" % (now - t0, done_n[0], len(todo), len(failed),
                      ", ".join("%s(%ds)" % (k, now - v) for k, v in running.items())), flush=True)

    stop = threading.Event()
    threading.Thread(target=ticker, daemon=True).start()
    ths = [threading.Thread(target=worker) for _ in range(n_jobs)]
    for th in ths:
        th.start()
    for th in ths:
        th.join()
    stop.set()
    if mock:
        mock.terminate()
    import make_test_index      # かかった時間を tools/test_times.json へ (docs/TESTS.md の重さ)
    make_test_index.save_times(secs)
    print("== 全部終わり %d 本 落ち %d %ds%s ==" % (len(todo), len(failed), time.time() - t0,
          " (" + ", ".join(failed) + ")" if failed else ""), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
