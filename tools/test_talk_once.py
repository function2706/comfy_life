"""会話の中で振ったとき, 相手の答えが画面に 1 回だけ, 考える間のあとに出ること (F29): ヘッドレスのブラウザで画面を動かす.

以前は, 振った記録に絵の生成が付くと, サーバーが会話の絵 (on_face.entry) をその記録に付け替え, 画面の定期の faceSync が
それを見つけて, 考える間を待たずに答えを出し (1 回目), 考える間のあとに facePitch がもう一度出していた (2 回目).
- 会話を始め, 褒める・からかう・様子を聞く・話題を振る を振る. 振るごとに, 答えの台詞 (setDialogue) が 1 回だけ・考える間のあと
- 会話の欄の過去の行にも, 答えは 1 行だけ
- 絵の記録が会話に付いた振り (以前に 2 回出ていた形) が 1 回以上あった (無ければ確かめになっていない)
一時データ・時刻は昼に固定 (相手が起きている). 画像生成は ComfyUI が無いので失敗するが, 記録とジョブは作られる.

重さ: サーバーを 1 つ立て, ブラウザで 30 秒ほど (振るごとに考える間を待つ).

    python tools/test_talk_once.py
"""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from test_slither_history import find_browsers, run_browser  # noqa: E402

# 時刻を昼に固定してサーバーを立てる (tools/testclock.py)
SERVE = ("import sys; sys.path.insert(0, %r); sys.path.insert(0, %r); import server; from testclock import fix_noon; "
         "fix_noon(server.engine); sys.argv = ['server.py', '--port', sys.argv[1], '--no-browser']; server.main()")

PAGE = r"""<!doctype html><meta charset="utf-8"><body>
<iframe id="f" src="/" style="width:1280px;height:800px"></iframe><pre id="out">NOT RUN</pre>
<script>
const f = document.getElementById('f');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
f.onload = () => setTimeout(async () => {
  const w = f.contentWindow, d = f.contentDocument, out = [], S = w.eval('S'), FACE = w.eval('FACE'), withT = w.eval('withT');
  if (S.inactive) { document.getElementById('out').textContent = 'LOST (another copy of this page is the active screen)'; return; }
  const said = [];
  const orig = w.setDialogue;
  w.setDialogue = function (t) { said.push({ t: Date.now(), text: String(t) }); return orig.apply(this, arguments); };
  const oapi = w.api;
  let last = null;
  w.api = async function (p, b) { const r = await oapi.apply(this, arguments); if (b && b.in_talk) last = r; return r; };
  const talk = async () => {
    const cid = ((S.view.people || [])[0] || {}).id;
    for (let k = 0; k < 12 && !S.view.on_face; k++) {
      await oapi('/api/save/set', { path: ['state', cid, 'hima'], value: {} });          // その日の話しかけた回数を消す (乗りやすく)
      await oapi('/api/save/set', { path: ['state', cid, 'params', 'mood'], value: 85 });
      try { const r = await oapi('/api/act', withT({ action: 'talk' })); talk.why = ((r.entry || {}).text || '').slice(0, 20); } catch (e) { talk.why = e.message.slice(0, 30); }
      await w.refresh(); await sleep(400);
    }
    await w.faceSync(true);
    return !!S.view.on_face;
  };
  try {
    let n = 0, pic = 0;
    for (const id of ['praise', 'tease', 'ask_mood', 'praise', 'tease', 'praise']) {
      if (!(await talk())) { out.push('talk-' + id + ':NONE(' + String(talk.why).replace(/\s/g, '_') + ')'); continue; }
      FACE.menu = null; last = null;
      const t0 = Date.now(), k0 = said.length;
      await w.facePitch(id);
      if (!last || !last.entry) { out.push('pitch-' + id + ':NONE'); continue; }
      const think = (last.think || 0) * 1000, reply = last.entry.text;
      await sleep(think + 3000);
      const shown = said.slice(k0).filter((x) => x.text === reply);
      const early = shown.filter((x) => x.t - t0 < think - 300);
      const lines = [...d.querySelectorAll('.face-panel .call-line')].filter((x) => x.textContent === reply).length;
      const newpic = !!(last.face && last.face.entry === last.entry.id);
      pic += newpic ? 1 : 0;
      n++;
      out.push('once-' + id + (shown.length === 1 && !early.length ? ':OK' : ':NG(' + shown.length + 'x,early' + early.length + ',pic' + newpic + ')'));
      if (S.view.on_face) out.push('line-' + id + (lines <= 1 ? ':OK' : ':NG(' + lines + ')'));
    }
    out.push('pitched' + (n >= 3 ? ':OK' : ':NG(' + n + ')'));
    out.push('with-pic' + (pic >= 1 ? ':OK' : ':NG(0)'));
  } catch (e) { out.push('ERR:' + e.message); }
  document.getElementById('out').textContent = 'RESULT: ' + out.join(' ');
}, 3000);
</script>"""


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def main():
    brs = find_browsers()
    if not brs:
        print("talk_once: SKIP (Edge / Chrome が見つからない)")
        return
    tmp = tempfile.mkdtemp(prefix="kurashi_talkonce_")
    page = os.path.join(ROOT, "static", "_talk_once_test.html")
    port = free_port()
    env = dict(os.environ, KURASHI_DATA=os.path.join(tmp, "data"), PYTHONIOENCODING="utf-8")
    srv = subprocess.Popen([sys.executable, "-c", SERVE % (ROOT, os.path.join(ROOT, "tools")), str(port)], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        with open(page, "w", encoding="utf-8") as f:
            f.write(PAGE)
        for _ in range(60):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=1).close()
                break
            except OSError:
                time.sleep(0.5)
        url = "http://127.0.0.1:%d/static/_talk_once_test.html" % port
        out = ""
        for k, br in enumerate(brs):
            for again in range(5):
                try:
                    out = run_browser([br, "--headless", "--disable-gpu", "--no-first-run",
                                       "--user-data-dir=" + os.path.join(tmp, "prof%d_%d" % (k, again)),
                                       "--virtual-time-budget=150000", "--dump-dom", url], timeout=300)
                except subprocess.TimeoutExpired:
                    out = ""
                if "LOST (" not in out:
                    break
            if "RESULT:" in out:
                break
    finally:
        srv.terminate()
        try:
            srv.wait(10)
        except subprocess.TimeoutExpired:
            srv.kill()
        if os.path.exists(page):
            os.remove(page)
        shutil.rmtree(tmp, ignore_errors=True)
    i = out.find("RESULT:")
    res = out[i + 7:out.find("</pre>", i)].strip() if i >= 0 else "(結果なし) " + out[:300]
    print("talk_once:", res)
    items = res.split()
    bad = [x for x in items if not (x.endswith(":OK") or ":NONE" in x)]
    assert items and not bad and {"pitched:OK", "with-pic:OK"} <= set(items), res
    print("ALL OK")


if __name__ == "__main__":
    main()
