"""スマホ幅 (375px) で, 家の画面の各画面が横にはみ出さず, 押すものが画面の外に出ないこと (A91 段 1・S103).

スマホからも家の画面 (/) をそのまま使う (A91). 一時データでサーバを立て, ヘッドレスのブラウザ (Edge か Chrome) で
幅 375px の枠に画面を開いて確かめる. はみ出しは「横にスクロールする欄の中」は数えない (欄の中で流せるので).
- タブ (一人で・お金・持ち物・関係性・ログ・情報) と, 家に来てもらった形での「誰かと」のサブタブすべて
- 主なダイアログ (食事・家の様子・日記・買うものリスト・スマホ・カレンダー・地図・予定・ギャラリー・説明書)
- 設定の全部の節. 節の一覧の検索欄が幅いっぱいにならない (以前はほかの節が見えなかった)
- 生成ジョブの欄の ✕ が画面の中 (以前は外に出て閉じられなかった)
- 天気の札を押すと中身が知らせに出る (title はスマホで出ないため)
- /phone (トークだけ) に「🏠 全部の画面」がある

    python tools/test_narrow.py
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

PAGE = r"""<!doctype html><meta charset="utf-8"><body>
<iframe id="f" src="/" style="width:375px;height:812px"></iframe><iframe id="p" src="/phone" style="width:375px;height:812px"></iframe><pre id="out">NOT RUN</pre>
<script>
const f = document.getElementById('f');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
f.onload = () => setTimeout(async () => {
  const w = f.contentWindow, d = f.contentDocument, out = [], S = w.eval('S');
  if (S.inactive) { document.getElementById('out').textContent = 'LOST (another copy of this page is the active screen)'; return; }
  const closeModal = () => d.querySelectorAll('dialog[open]').forEach((x) => x.close());
  // 画面の幅から出ている, 見えている要素 (横にスクロールする欄の中は数えない)
  const over = () => {
    const W = d.documentElement.clientWidth;
    return [...d.body.querySelectorAll('*')].filter((e) => {
      const r = e.getBoundingClientRect();
      if (!r.width || (!e.offsetParent && w.getComputedStyle(e).position !== 'fixed')) return false;
      for (let p = e.parentElement; p && p !== d.body; p = p.parentElement)
        if (/(auto|scroll|hidden)/.test(w.getComputedStyle(p).overflowX) && p.getBoundingClientRect().right <= W + 1) return false;
      return r.right > W + 1 || r.left < -1;
    }).map((e) => e.tagName + '.' + (typeof e.className === 'string' ? e.className : '') + '#' + e.id + '<' + (e.textContent || '').trim().slice(0, 10)).slice(0, 3).join('|');
  };
  const check = (name) => { const o = over(); out.push(name + (o ? ':NG(' + o + ')' : ':OK')); };
  try {
    for (const t of ['solo', 'money', 'items', 'people', 'log', 'info']) { w.showTab(t); await sleep(300); check('tab-' + t); }
    // 誰かと: 家に来てもらっている形にして, サブタブを順に
    const gcid = ((S.view.people || [])[0] || {}).id, now0 = Date.now() / 1000;
    await w.api('/api/save/set', { path: ['player', 'presence', 'with'], value: { cid: gcid, mode: 'guest', t: now0, until: now0 + 36000 } });
    await w.refresh(); w.showTab('with'); await sleep(400);
    const subs = [...d.querySelectorAll('#tab-with .subtabs button')];
    if (!subs.length) out.push('with-subs:NG(none)');
    for (const b of subs) { const n = b.textContent.trim(); b.click(); await sleep(400); check('with-' + n); }
    await w.api('/api/save/del', { path: ['player', 'presence', 'with'] }); await w.refresh();
    for (const [n, fn] of [['meal', 'openMeal'], ['home', 'openHome'], ['diary', 'openDiary'], ['shoplist', 'openShopList'], ['chat', 'openChat'],
                           ['cal', 'openCal'], ['map', 'openMap'], ['plan', 'openPlan'], ['gallery', 'openGallery'], ['manual', 'openManual']]) {
      closeModal();
      try { await w[fn](); } catch (e) { out.push('dlg-' + n + ':ERR(' + e.message + ')'); continue; }
      await sleep(600); check('dlg-' + n);
    }
    closeModal();
    await w.openSettings(); await sleep(400);
    for (const s of [...d.querySelectorAll('#snav button[data-sec]')].map((b) => b.dataset.sec)) { await w.openSettings(s); await sleep(300); check('set-' + s); }
    const qw = d.querySelector('#snav-q').getBoundingClientRect().width;
    out.push('snav-q' + (qw < 250 ? ':OK' : ':NG(' + Math.round(qw) + ')'));
    closeModal();
    d.querySelector('#jobs-panel').hidden = false; await sleep(200);
    const cr = d.querySelector('#jp-close').getBoundingClientRect();
    out.push('jobs-close' + (cr.right <= d.documentElement.clientWidth && cr.left >= 0 ? ':OK' : ':NG(' + Math.round(cr.left) + '-' + Math.round(cr.right) + ')'));
    d.querySelector('#jobs-panel').hidden = true;
    const wc = d.querySelector('#weather-chip');
    if (!wc.textContent) out.push('weather:NONE');
    else { wc.click(); await sleep(200); out.push('weather' + ([...d.querySelectorAll('.toast, #toasts *')].some((t) => t.textContent.includes(wc.textContent)) ? ':OK' : ':NG')); }
    const pd = document.getElementById('p').contentDocument;
    const findPb = () => [...pd.querySelectorAll('button')].find((b) => b.textContent.includes('全部の画面'));
    for (let i = 0; i < 30 && !findPb(); i++) await sleep(500);      // /phone の側の描き始め (init → openChat) を待つ
    const pb = findPb();
    out.push('phone-full' + (pb && pb.getBoundingClientRect().right <= 376 ? ':OK' : ':NG(' + (pb ? Math.round(pb.getBoundingClientRect().right) : 'none/' + [...pd.querySelectorAll('button')].filter((x) => /カレンダー|通知|買うもの/.test(x.textContent)).map((x) => x.textContent.trim().slice(0, 5)).join(',') + '/' + (pd.body ? pd.body.innerText : '').replace(/\s+/g, '_').slice(0, 80)) + ')'));
  } catch (e) { out.push('ERR:' + e.message); }
  document.getElementById('out').textContent = 'RESULT:' + out.join(' ');
}, 5000);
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
        print("narrow: SKIP (Edge / Chrome が見つからない)")
        return
    tmp = tempfile.mkdtemp(prefix="kurashi_narrow_")
    page = os.path.join(ROOT, "static", "_narrow_test.html")
    port = free_port()
    env = dict(os.environ, KURASHI_DATA=os.path.join(tmp, "data"), PYTHONIOENCODING="utf-8")
    srv = subprocess.Popen([sys.executable, os.path.join(ROOT, "server.py"), "--port", str(port), "--no-browser"], cwd=ROOT, env=env,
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
        url = "http://127.0.0.1:%d/static/_narrow_test.html" % port
        out = ""
        for k, br in enumerate(brs):
            for again in range(5):
                try:
                    out = run_browser([br, "--headless", "--disable-gpu", "--no-first-run",
                                       "--user-data-dir=" + os.path.join(tmp, "prof%d_%d" % (k, again)),
                                       "--virtual-time-budget=60000", "--dump-dom", url], timeout=300)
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
    print("narrow:", res)
    items = res.split()
    bad = [x for x in items if not (x.endswith(":OK") or x.endswith(":NONE"))]
    need = {"tab-solo:OK", "dlg-map:OK", "dlg-chat:OK", "set-data:OK", "snav-q:OK", "jobs-close:OK", "phone-full:OK"}
    assert items and not bad and need <= set(items) and sum(1 for x in items if x.startswith("with-")) >= 3, res
    print("ALL OK")


if __name__ == "__main__":
    main()
