'use strict';
/* Comfy LIFE — フロントエンド (依存なし) */

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

// why: 押せない理由 (disabled のときだけ使う). 押せない作りにはせず, 押すと理由を出す (見れば分かる理由は渡さない)
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  let value;
  const A = attrs || {};
  const soft = !!(A.disabled && A.why);
  if (soft) {
    el.classList.add('dis');
    el.setAttribute('aria-disabled', 'true');
    el.addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); toast(A.why, 'err'); });
  }
  for (const [k, v] of Object.entries(A)) {
    if (v == null || v === false || k === 'why') continue;
    if (soft && (k === 'disabled' || k.startsWith('on'))) continue;
    if (k === 'class') el.className = v + (soft ? ' dis' : '');
    else if (k === 'style') el.style.cssText = v;
    else if (k === 'value') value = v;
    else if (k === 'html') el.innerHTML = v;
    else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
    else if (k === 'checked' || k === 'disabled') el[k] = !!v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const c of kids.flat(Infinity)) {
    if (c == null || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  if (value !== undefined) el.value = value;
  return el;
}

// 押せない理由つきで押せなくする (作ったあとのボタンに. 押すと理由を出す)
function softDisable(b, why) {
  if (!why) { b.disabled = true; return; }
  b.disabled = false;
  b.classList.add('dis');
  b.setAttribute('aria-disabled', 'true');
  b.title = why;
  b.addEventListener('click', (e) => { e.preventDefault(); e.stopImmediatePropagation(); toast(why, 'err'); }, true);
}
// いまの在席 (作業・外出・仕事など) で始められないときの理由. out: 外出中なら出かけられる
function presWhy(out) {
  const p = (S.view || {}).presence || {};
  if (p.mode === 'none' || (out && p.mode === 'out')) return '';
  return `いまは${p.label || '手が離せない'}です（終えてから）`;
}

// 画面側のエラー: 拾ってサーバへ (不具合の書き出しに入る. 中身は画面に出さない). 同じエラーの連発は件数にまとめて, 少し待ってから送る.
// 送れなくても遊ぶのは止めない
const CLIENT_ERR = { pend: new Map(), timer: null, sent: 0 };
function screenNow() {
  const d = [...document.querySelectorAll('dialog[open]')].map((x) => x.id || x.className.split(' ').filter((c) => c !== 'modal')[0] || 'dialog');
  const sec = typeof SE !== 'undefined' && SE && SE.sec && $('#settings-dlg[open]') ? 'settings:' + SE.sec : '';
  return [d.join('+'), sec, (typeof S !== 'undefined' && S && S.chatCid) ? 'chat:' + S.chatCid : ''].filter(Boolean).join(' ') || 'main';
}
function reportClientError(msg, src, line, col, stack) {
  try {
    const key = `${msg}|${src}|${line}`;
    const x = CLIENT_ERR.pend.get(key);
    if (x) { x.count += 1; return; }
    if (CLIENT_ERR.sent > 200) return;            // 止まらないエラーで送り続けない
    CLIENT_ERR.pend.set(key, { msg: String(msg || '').slice(0, 300), src: String(src || '').replace(location.origin, ''), line, col,
      stack: String(stack || '').split('\n').slice(0, 8).join('\n'), screen: screenNow(), count: 1, first: Date.now() / 1000 });
    if (!CLIENT_ERR.timer) CLIENT_ERR.timer = setTimeout(flushClientErrors, 3000);
  } catch (e) { /* 拾うほうで失敗しても, 何もしない */ }
}
function flushClientErrors() {
  CLIENT_ERR.timer = null;
  const xs = [...CLIENT_ERR.pend.values()];
  CLIENT_ERR.pend.clear();
  for (const x of xs) {
    CLIENT_ERR.sent += 1;
    fetch('/api/client_error', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(x) }).catch(() => {});
  }
}
window.addEventListener('error', (ev) => reportClientError(ev.message, ev.filename, ev.lineno, ev.colno, ev.error && ev.error.stack));
// 受け止めていない失敗も, 画面に出す (ログだけにしない). サーバのお断り (休憩中・お金が足りない など) はそのまま理由を,
// 画面の側の思わぬエラーは「エラー」として出し, 不具合の報告にも残す
window.addEventListener('unhandledrejection', (ev) => {
  const r = ev.reason || {};
  if (r.refusal) {
    ev.preventDefault();
    if (typeof toast === 'function' && !r.shown) toast(r.message, 'err');
    return;
  }
  reportClientError('(promise) ' + (r.message || String(r)), '', 0, 0, r.stack);
  if (typeof toast === 'function') toast('画面の処理でエラーが起きました: ' + (r.message || String(r)).slice(0, 120), 'err');
});

// この画面の目印 (一度に使える画面は 1 つ. server.py の gate)
// スマホ用の入り口 (/phone): 📱 スマホ (トーク・カレンダー・買うもの) だけを全画面で出す. 外から (Tailscale など) 開く用で,
// 在席の心拍を送らず (家にいることにならない), 家の画面と排他にもならない (目印が phone- で始まる. server.py の gate)
const PHONE = location.pathname.replace(/\/+$/, '') === '/phone';
const CLIENT_ID = (PHONE ? 'phone-' : '') + Math.random().toString(36).slice(2) + Date.now().toString(36);
async function api(path, body) {
  const opt = body === undefined ? { headers: { 'X-Client': CLIENT_ID } } :
    { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Client': CLIENT_ID }, body: JSON.stringify(body) };
  const r = await fetch(path, opt);
  const j = await r.json().catch(() => ({ error: 'HTTP ' + r.status }));
  if (j && j.inactive) {              // 別の画面で使われている: 止める表示が出るので, お知らせは重ねない
    setInactive(true);
    if (!r.ok) throw Object.assign(new Error(j.error), { refusal: true, shown: true });
    return j;
  }
  // 失敗判定は HTTP ステータスだけで行う. ジョブ情報などは正常応答でも error 項目を持つため,
  // j.error で判定すると「失敗したジョブ」が取得失敗扱いになり, 生成待ちのまま固まる.
  if (!r.ok) {
    const err = new Error(j.error || ('HTTP ' + r.status));
    err.refusal = true;              // サーバのお断り (受け止めていなければ, 画面に出す: unhandledrejection)
    err.status = r.status;
    throw err;
  }
  return j;
}

// 別の画面で使われている: この画面は止める (「こちらで使う」で切り替え). 同じブラウザのタブには, すぐ知らせる
const CLIENT_BC = typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel('comfy-life-client') : null;
// スマホ用の入り口 (/phone) は排他の外 (サーバと同じ. 以前は同じブラウザで家の画面を開くと, こちらまで止まっていた)
if (CLIENT_BC && !PHONE) CLIENT_BC.onmessage = (e) => { if (e.data && e.data.claim && e.data.claim !== CLIENT_ID) setInactive(true); };
function setInactive(on) {
  S.inactive = on;
  let box = document.getElementById('inactive-overlay');
  if (!on) { if (box) box.remove(); return; }
  // 止まった画面は問い合わせをしないので, 鳴り終わり (もう一方の画面で出た・出なかった) を知れない. 着信音・知らせ直しはここで止める (12/12)
  if (S.view) { S.view.ring = null; S.view.approaches = []; S.view.street_pending = null; }
  drawRing(); stopRing(); stopBlink();
  if (box) return;
  document.querySelectorAll('dialog[open]').forEach((d) => d.close());
  box = h('div', { id: 'inactive-overlay', style: 'position:fixed;inset:0;z-index:9999;background:rgba(0,0,0,.72);display:flex;align-items:center;justify-content:center;padding:16px' },
    h('div', { class: 'pgroup', style: 'max-width:420px;text-align:center;padding:20px;background:var(--panel,#222)' },
      h('div', { style: 'font-size:28px' }, '🪟'),
      h('p', {}, '別の画面（タブ・ブラウザ・PC）で開いています。'),
      h('p', { class: 'muted small' }, '一度に使える画面は1つです。この画面で続けるときは「こちらで使う」を押してください（もう一方の画面は止まります）。'),
      h('button', { class: 'btn primary', onclick: claimHere }, 'こちらで使う')));
  document.body.append(box);
}
async function claimHere() {
  await api('/api/claim', {});
  if (CLIENT_BC) CLIENT_BC.postMessage({ claim: CLIENT_ID });
  setInactive(false);
  await refresh();
}

function toast(msg, kind = '') {
  const t = h('div', { class: 'toast ' + kind }, msg);
  const box = $('#toasts');
  box.append(t);
  if (box.showPopover) {             // 開いている画面 (モーダル) より上へ: 出し直すと最前面に来る
    try { if (box.matches(':popover-open')) box.hidePopover(); box.showPopover(); } catch (e) { /* popover の無いブラウザは, ふつうに出す */ }
  }
  setTimeout(() => t.remove(), kind === 'err' ? 7000 : 3200);
}

const clone = (o) => JSON.parse(JSON.stringify(o));
const DOW = '日月火水木金土';
const pad = (n) => String(n).padStart(2, '0');
const imgUrl = (rel) => '/images/' + rel.split('/').map(encodeURIComponent).join('/');
function fmtTime(t) {
  const d = new Date(t * 1000), now = new Date();
  const hm = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  if (d.toDateString() === now.toDateString()) return hm;
  return `${d.getMonth() + 1}/${d.getDate()}(${DOW[d.getDay()]}) ${hm}`;
}

/* ---------------------------------------------------------------- state */
const S = {
  boot: null,       // settings, params, actions, world, characters, character
  view: null,       // /api/state (あなた中心: company = いまそばにいる人, target = 「誰かと」の相手, with = その人の様子)
  current: null,    // 表示中のログエントリ
  jobs: new Map(),  // jid -> job view
  busy: false,
  typing: null,
  lastDeltas: {},
  showHidden: false,
  tab: 'solo', sub: 'commands', logWho: '',
};
const pname = (id) => (S.boot.params.find((p) => p.id === id) || {}).name || id;
const T = () => (S.view && S.view.with) || null;          // 「誰かと」の相手の様子 (誰もそばにいなければ null)
const tid = () => (S.view && S.view.target) || null;
const cname = (id) => (S.boot.characters.find((x) => x.id === id) || {}).name || '';
// 「誰かと」の操作には相手を添える
const withT = (body) => Object.assign({}, body || {}, tid() ? { character: tid() } : {});

/* ---------------------------------------------------------------- boot */
async function loadBoot() {
  S.boot = await api('/api/boot');
  syncUiShared();
  const ws = $('#world-select');
  ws.replaceChildren(...S.boot.worlds.worlds.map((w) => h('option', { value: w.id }, '🌐 ' + w.name)));
  ws.value = S.boot.worlds.current;
  ws.hidden = S.boot.worlds.worlds.length < 2;
}

// ワールドを切り替えたら, キャラ・ログ・お金・在席がすべて別になるので画面ごと読み直す
async function switchWorld(id) {
  await api('/api/world/switch', { id });
  location.reload();
}

/* ---- Tailscale で外から開けるようにする (設定 → 表示. core/tailnet.py): スイッチ・状態・スマホで開くアドレス */
// QR コードを描く (rows: 行ごとの "0101…". 1 が黒. core/qr.py). まわりに白い余白を 4 マス (読み取りに要る)
function qrCanvas(rows, px = 4) {
  const n = rows.length, q = 4;
  const c = h('canvas', { width: (n + 2 * q) * px, height: (n + 2 * q) * px, style: 'border-radius:6px;flex:none', title: 'スマホで開くアドレスの QR コード' });
  const g = c.getContext('2d');
  g.fillStyle = '#fff';
  g.fillRect(0, 0, c.width, c.height);
  g.fillStyle = '#000';
  rows.forEach((r, y) => { for (let x = 0; x < n; x++) if (r[x] === '1') g.fillRect((x + q) * px, (y + q) * px, px, px); });
  return c;
}
function tailnetBox() {
  const box = h('div', { class: 'tailnet-box' }, h('p', { class: 'muted small' }, 'Tailscale の状態を確かめています…'));
  const draw = (v) => {
    const state = !v.installed ? '入っていません' : !v.running ? 'つながっていません' : v.serving ? '外から開けます' : '外には出していません';
    box.replaceChildren(
      h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: !!v.serving, disabled: !v.installed || !v.running, onchange: async (ev) => {
        const on = ev.target.checked;
        ev.target.disabled = true;
        try {
          const r = await api('/api/tailnet', { on });
          S.boot.settings.remote = Object.assign({}, S.boot.settings.remote, { tailscale: on });
          if (SE.settings) SE.settings.remote = Object.assign({}, SE.settings.remote, { tailscale: on });
          draw(r);
          if (on && !r.serving) toast('外向けのアドレスを出せませんでした', 'err');
        } catch (e) { toast(e.message, 'err'); load(); }
      } }), `Tailscale で、外のスマホから開けるようにする（いま: ${state}）`),
      v.serving && v.url ? h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap;align-items:center;margin:4px 0' },
        h('span', { class: 'small' }, 'スマホで開くアドレス: '), h('code', { style: 'user-select:all;word-break:break-all' }, v.url),
        h('button', { class: 'btn small ghost', onclick: async () => {
          try { await navigator.clipboard.writeText(v.url); toast('アドレスをコピーしました', 'ok'); } catch (e) { toast('コピーできませんでした（アドレスを選んでコピーしてください）', 'err'); }
        } }, 'コピー')) : '',
      v.serving && v.qr ? h('div', { class: 'row', style: 'gap:10px;align-items:center;margin:6px 0' }, qrCanvas(v.qr),
        h('span', { class: 'muted small' }, 'スマホのカメラで読むと、スマホ用の入り口が開きます（Tailscale につないだスマホで）。')) : '',
      v.why ? h('p', { class: 'hint down' }, v.why) : '',
      h('p', { class: 'hint' }, 'オンにすると、この PC に入っている Tailscale の serve で、同じ Tailscale につないだ自分の端末からだけ開けるアドレスを出します（インターネットには公開しません）。オンのあいだは、アプリを起動するたびに出し直します。Tailscale のインストール・サインイン・HTTPS の有効化と、スマホ側の設定は、📖 説明書の「外出先から使う」を見てください。'));
  };
  const load = async () => { try { draw(await api('/api/tailnet')); } catch (e) { box.replaceChildren(h('p', { class: 'hint down' }, 'Tailscale の状態を取れませんでした: ' + e.message)); } };
  load();
  return box;
}

/* ---- スマホ用の入り口: この端末の通知 (Web Push) と, 閉じている間の届き方 (core/push.py・core/remote.py) */
const b64uBytes = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/') + '='.repeat((4 - s.length % 4) % 4)), (c) => c.charCodeAt(0));
async function pushInfo() {
  const ios = /iPhone|iPad|iPod/.test(navigator.userAgent);
  const standalone = (window.matchMedia && matchMedia('(display-mode: standalone)').matches) || navigator.standalone === true;
  const out = { ios, standalone, secure: window.isSecureContext, ok: 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window,
    perm: 'Notification' in window ? Notification.permission : 'none', sub: null };
  if (out.ok && out.secure) {
    try { const reg = await navigator.serviceWorker.getRegistration('/'); out.sub = reg ? await reg.pushManager.getSubscription() : null; } catch (e) { /* なし */ }
  }
  return out;
}
async function pushOn() {
  const p = await Notification.requestPermission();
  if (p !== 'granted') throw new Error('通知が許可されませんでした（端末・ブラウザの設定で、このサイトの通知を許可してください）');
  const reg = await navigator.serviceWorker.register('/sw.js');
  await navigator.serviceWorker.ready;
  const { key } = await api('/api/push/key');
  const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64uBytes(key) });
  await api('/api/push/subscribe', { sub: sub.toJSON(), ua: navigator.userAgent });
}
async function pushOff(sub) {
  try { await api('/api/push/unsubscribe', { endpoint: sub.endpoint }); } finally { await sub.unsubscribe(); }
}
async function openPhoneSetup() {
  if (!S.pushDlg) { S.pushDlg = h('dialog', { class: 'modal', style: 'width:min(520px,96vw);height:auto;max-height:92dvh;overflow:auto' }); document.body.append(S.pushDlg); }
  const dlg = S.pushDlg;
  const draw = async () => {
    const I = await pushInfo();
    const live = !!(S.boot.settings.remote || {}).live;
    const run = (fn) => async () => { try { await fn(); } catch (e) { toast(e.message, 'err'); } await draw(); };
    const why = !I.secure ? 'このページは HTTPS で開いていないので、通知は使えません（Tailscale の serve で出した https:// のアドレスから開いてください）。'
      : I.ios && !I.standalone ? 'iPhone・iPad では、ホーム画面に追加したアイコンから開いたときだけ通知を使えます（Safari の共有ボタン →「ホーム画面に追加」→ そのアイコンから開く）。'
        : !I.ok ? 'このブラウザは通知に対応していません。' : I.perm === 'denied' ? '通知が拒否されています。端末・ブラウザの設定で、このサイトの通知を許可してください。' : '';
    dlg.replaceChildren(h('div', { style: 'padding:16px' },
      h('div', { class: 'row' }, h('h3', { style: 'margin:0' }, '🔔 通知'), helpBtn('push'), h('div', { class: 'spacer' }),
        h('button', { class: 'btn ghost small', onclick: () => dlg.close() }, '✕')),
      h('div', { class: 'pgroup' }, h('h4', {}, 'この端末'),
        h('p', {}, I.sub ? '通知: オン（この端末で受け取ります）' : '通知: オフ'),
        why ? h('p', { class: 'hint' }, why) : '',
        h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap' },
          I.sub ? h('button', { class: 'btn small', onclick: run(() => pushOff(I.sub)) }, '通知をやめる')
            : h('button', { class: 'btn small primary', disabled: !!why && I.perm !== 'default', onclick: run(pushOn) }, 'この端末で通知を受け取る'),
          I.sub ? h('button', { class: 'btn small ghost', onclick: run(async () => {
            const r = await api('/api/push/test', {});
            const bad = (r.sent || []).filter((x) => !(typeof x[1] === 'number' && x[1] < 300));
            toast(bad.length ? `送れなかった端末があります: ${bad.map((x) => x.join(' ')).join('・')}` : 'テストの合図を送りました（数秒で通知が出ます）', bad.length ? 'err' : 'ok');
          }) }, 'テスト通知を送る') : ''),
        h('p', { class: 'hint' }, '通知は合図だけを送り、本文はこの端末が家の PC から取りに行きます（本文は外のサーバを通りません）。取りに行けないとき（圏外・Tailscale が切れている）は「新しいメッセージ」とだけ出ます。家の画面の前にいる間は通知しません。')),
      h('div', { class: 'pgroup' }, h('h4', {}, '届き方'),
        h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: live, onchange: run(async (ev) => {
          S.boot.settings = (await api('/api/settings', { settings: { remote: { live: !live } } })).settings;
        }) }), '家の画面を閉じている間も、メッセージ・返信をその時刻に届かせる'),
        h('p', { class: 'hint' }, 'オンにすると、届いた時刻から返事の待ち時間が始まります（返さなければ「返事がなかった」）。オフだと、閉じている間は何も届かず、家の画面を開いたときにまとめて届きます（通知も来ません）。PC がスリープしている間は進みません。'))));
  };
  await draw();
  if (!dlg.open) dlg.showModal();
}

// 今日のメモ (カレンダーに自分で書いたもの): 一日に一度だけ知らせる
function noteMemos() {
  const ms = (S.view && S.view.memos_today) || [];
  const day = new Date().toDateString();
  if (!ms.length || S.memoShown === day) return;
  S.memoShown = day;
  toast(`📝 今日: ${ms.join('・')}`, 'ok');
}
async function refresh() {
  if (!S.boot) return;               // 起動の読み込みより先に呼ばれた (画面の表示切り替えなど)
  if (S.inactive) return;           // 別の画面で使われている: 状態も在席も送らない
  try {
    const q = S.view && S.view.target ? '&character=' + encodeURIComponent(S.view.target) : '';
    const t0 = Date.now();
    const v = await api(PHONE ? '/api/state?phone=1' : '/api/state?beat=1&idle=' + idleSec() + q);
    if (v.inactive) return;
    if (S.freeAt && S.freeAt > t0 && S.view && S.view.free) v.free = S.view.free;    // 取り直しの間に打った: 卓は打ったあとのほうが新しい
    S.view = v;
    if (PHONE) {                      // スマホ用の入り口: 家の画面は描かない. 届いたものを知らせて, トークを描き直すだけ
      for (const m of v.appoint_events || []) toast(`📅 ${m}`, 'ok');
      for (const m of v.replies || []) toast(`📱 ${m.name}から返信: ${m.text.replace(/\n.*/s, '').slice(0, 60)}`, 'ok');
      if ((v.replies || []).length) playSound('message'); else if ((v.appoint_events || []).length) playSound('appoint');
      if (S.chatDlg && S.chatDlg.open) drawChat(true);
      return;
    }
  } catch (e) {
    toast('状態の取得に失敗: ' + e.message, 'err');
    return;
  }
  const v = S.view;
  drawRing();                       // 着信 (入力の途中でも出す: 画面の上に重ねるだけ)
  // ミニゲームの画面 (minigames.js) は S.view.games / S.view.name を見る: 「誰かと」の相手のもの
  v.games = (T() || {}).games || { list: [], current: null };
  v.name = (T() || {}).name || '';
  for (const j of v.jobs) if (!S.jobs.has(j.id)) trackJob(j.id);
  if (v.gap) toast(v.gap.text, 'ok');
  if (v.street_auto) toast(v.street_auto.text.split('\n')[0], 'ok');
  for (const m of v.appoint_events || []) toast(`📅 ${m}`, 'ok');
  if (v.closed) toast(v.closed.text, 'ok');
  if (v.free_left) toast(v.free_left.replace(/^（|）$/g, ''), 'ok');
  if (v.arrival) { if (v.arrival.act) handleActResult(v.arrival.act); toast(`📍 ${v.arrival.text.replace(/^（|）$/g, '')}`, 'ok'); }
  if (v.cook_done) {     // 料理が出来上がった・食べ終えた・作ってあげた相手がのぞきに来た (S74)
    if (v.cook_done.act) handleActResult(v.cook_done.act);
    else if (v.cook_done.entry) handleActResult({ entry: v.cook_done.entry });
    if (v.cook_done.text) toast(v.cook_done.text, 'ok');
    else if (v.cook_done.ended) toast('🍽 食べ終えた', 'ok');
  }
  if (v.meal_done) toast('🍽 食べ終えた', 'ok');      // 食事中を終えた (家・相手の家・出先のどこでも)
  for (const d of v.dine_done || []) {    // 店で: 注文・料理が来た・食べ終えた・店を出た (S75)
    if (d.entry) handleActResult({ entry: d.entry });
    if (d.text) toast(d.text, 'ok');
  }
  for (const w of v.workplace || []) toast(`🏪 ${w}`, 'ok');
  noteMemos();
  if (v.shop_done) toast(v.shop_done.again ? `🛍 ${v.shop_done.label}で買い足しを終えた（${yen((v.shop_done.round || []).reduce((a, b) => a + b.price, 0))}）`
    : v.shop_done.nothing ? `🛍 ${v.shop_done.label}で買うものはなかった` : `🛍 ${v.shop_done.label}で買い物を終えた（${yen(v.shop_done.total)}）`, 'ok');
  for (const m of v.replies || []) toast(`📱 ${m.name}から返信: ${m.text.replace(/\n.*/s, '').slice(0, 60)}`, 'ok');
  // 音は一度の取り直しで 1 つだけ (重なると聞き分けられない): 返信 → 約束・予定 → 終わった の順. 話しかけ・声をかけられたは notifyCall で
  if ((v.replies || []).length) playSound('message');
  else if ((v.appoint_events || []).length) playSound('appoint');
  else if (v.shop_done || v.arrival || v.meal_done || (v.cook_done && v.cook_done.text) || (v.dine_done || []).some((d) => d.ended)) playSound('done');
  // 入力の途中 (プルダウン・時刻・文字の欄にフォーカスがある) なら, 描き直さない. 描き直すと欄が作り直されて, フォーカスが外れる
  // (プルダウンが勝手に閉じる). 欄を離れたら描き直す (tools/test_focus_keep.py)
  if (editingForm()) { S.renderPending = true; return; }
  renderState(v);
}
// 裏で (取り寄せが終わったときなど) 描き直す: 入力の途中なら, 欄を離れるまで待つ (tools/test_focus_keep.py)
function softRender(fn) {
  if (editingForm()) { S.renderPending = true; return; }
  const marks = scrollMarks();
  fn();
  scrollBack(marks);
}
// 描き直しでスクロール位置が先頭に戻らないように (F9. tools/test_focus_keep.py): 描き直す前に, スクロールしている欄の位置を
// 場所 (id のある親からの道筋) で覚え, 描き直したあと同じ場所の欄へ戻す. 欄ごとに書かなくてよいよう, 画面全体でまとめて扱う.
// トークは自前で扱う (新着なら末尾へ: drawChat). セリフの欄は, 中身が変われば先頭から読む
function scrollMarks() {
  const out = [{ win: true, top: window.scrollY, left: window.scrollX }];      // スマホ幅では, ページ全体がスクロールする
  const skip = [S.chatDlg, $('#dialogue'), $('#toasts')].filter(Boolean);
  for (const el of document.body.querySelectorAll('*')) {
    if (!el.scrollTop && !el.scrollLeft) continue;
    if (skip.some((x) => x.contains(el))) continue;
    const path = [];
    let n = el;
    while (n && n !== document.body && !n.id) { path.unshift([[...n.parentNode.children].indexOf(n), n.tagName, n.getAttribute('class') || '']); n = n.parentNode; }
    out.push({ id: n && n !== document.body ? n.id : '', path, top: el.scrollTop, left: el.scrollLeft });
  }
  return out;
}
function scrollBack(marks) {
  for (const m of marks) {
    if (m.win) { if (window.scrollY !== m.top || window.scrollX !== m.left) window.scrollTo(m.left, m.top); continue; }
    let n = m.id ? document.getElementById(m.id) : document.body;
    for (const [i, tag, cls] of m.path) {
      n = n && n.children[i];
      if (!n || n.tagName !== tag || (n.getAttribute('class') || '') !== cls) { n = null; break; }
    }
    if (!n) continue;
    if (n.scrollTop !== m.top) n.scrollTop = m.top;
    if (n.scrollLeft !== m.left) n.scrollLeft = m.left;
  }
}
// 入力の途中か (描き直しを待つ)
function editingForm() {
  const a = document.activeElement;
  if (!a || a === document.body) return false;
  const tag = a.tagName;
  return tag === 'SELECT' || tag === 'TEXTAREA' || a.isContentEditable
    || (tag === 'INPUT' && !['button', 'submit', 'checkbox', 'radio', 'range', 'file', 'color'].includes(a.type));
}
document.addEventListener('focusout', () => {
  // 欄を離れた: 少し待って (ボタンを押す途中なら, 押し終えてから) 描き直す
  setTimeout(() => { if (S.renderPending && !editingForm()) { S.renderPending = false; renderState(S.view); } }, 400);
});
function renderState(v) {
  const marks = scrollMarks();
  renderStateNow(v);
  scrollBack(marks);
}
function renderStateNow(v) {
  // そばにいる顔ぶれが変わったら, ステージは描き直す (一人なら何も出さない)
  const who = (v.company || []).map((c) => c.id).join(',');
  if (S.lastCompany !== undefined && S.lastCompany !== who) {
    // 別れぎわ (見送る・解散・帰る …) に出したセリフは, 一人になっても見届けるまで残す (holdFarewell). それ以外は描き直す
    if (!(who === '' && S.current && Date.now() - (S.currentAt || 0) < 15000 && holdFarewell())) { endFarewell(true); S.current = null; clearStage(); }
  }
  if (S.lastCompany !== who && S.tab !== 'with' && v.target && S.lastCompany !== undefined) showTab('with');
  S.lastCompany = who;
  renderTop();
  if (S.mapDlg && S.mapDlg.open) renderMap();
  if (v.task_active && !v.task_paused && !$('#task-dlg').open && !S.taskOpening && !S.inactive) {     // 内職の途中 (一時停止していない): 画面に戻ったら続きを開く
    S.taskOpening = true;
    openTask();
    setTimeout(() => { S.taskOpening = false; }, 3000);
  }
  renderStageMode();
  renderAway();
  renderApproach();
  renderRequest();
  renderEncounter();
  renderStreet();
  renderOffline();
  const cb = $('#chat-badge');
  cb.hidden = !v.chat_unread;
  cb.textContent = v.chat_unread > 99 ? '99+' : String(v.chat_unread || '');
  const tb = $('#task-chat-badge');      // 内職の画面の 📱 (内職中も届いたメッセージが分かるように)
  tb.hidden = cb.hidden;
  tb.textContent = cb.textContent;
  if (S.chatDlg && S.chatDlg.open) drawChat(true);
  renderTabs();
  renderSoloTab();
  renderWith();
  renderMoney();
  renderItems();
  renderPeople();
  renderLog();
  if (T()) {
    const last = v.log.find((e) => e.who === tid() && !e.mine);
    if (!S.current && last) showEntry(last, false);
    if (!S.current && !last) showGreeting();
    showAutoEntry();
  }
}

function showGreeting() {
  const t = T();
  if (!t) return;
  setDialogue(t.bond && t.bond.mode === 'home' ? `（${t.name}がいる。右の「誰かと」から話しかけてみよう）` : `（${t.name}と一緒にいる）`, false);
}

/* ---------------------------------------------------------------- clock */
function tickClock() {
  const d = new Date();
  $('#clock-hm').textContent = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  $('#clock-s').textContent = ':' + pad(d.getSeconds());
  $('#clock-date').textContent = `${d.getFullYear()}/${d.getMonth() + 1}/${d.getDate()} (${DOW[d.getDay()]})`;
  const tv = S.view && (((S.view.presence || {}).travel) || ((S.view.outdoor || {}).travel) || ((T() || {}).trip));      // 移動の区間を進める (一緒の移動も)
  if (tv) for (const el of document.querySelectorAll('.travel-steps')) el.replaceWith(travelSteps(tv));
  const t = T();
  if (t && t.override_until) {
    const rest = Math.max(0, Math.round(t.override_until - Date.now() / 1000));
    const el = $('#ov-rest');
    if (el) el.textContent = rest > 0 ? `あと${Math.ceil(rest / 60)}分` : '';
    if (rest === 0 && !S.ovRefresh) { S.ovRefresh = true; refresh().finally(() => { S.ovRefresh = false; }); }
  }
  updateGenBadge();
  const aps = (S.view && S.view.approaches) || [];
  if (aps.length) {
    for (const ap of aps) {
      const rest = Math.max(0, Math.round(ap.until - Date.now() / 1000));
      const el = document.getElementById('ap-rest-' + ap.cid);
      if (el) el.textContent = `（あと${Math.ceil(rest / 60)}分）`;
      if (rest === 0 && !S.apRefresh) { S.apRefresh = true; refresh().finally(() => { S.apRefresh = false; }); }
    }
  }
}

/* ---------------------------------------------------------------- top bar / stage */
function moodFace(p, sc) {
  if (sc && sc.asleep) return '😴';
  if (sc && sc.away) return '🚶';
  if ((p.health ?? 100) < 50) return '🤒';
  if ((p.shyness ?? 0) >= 60) return '😳';
  if ((p.heart ?? 0) >= 60 && seesExact()) return '🥰';     // ドキドキは見ただけではわからない (正確な数値の設定のときだけ)
  const m = p.mood ?? 50;
  if (m >= 75) return '😊';
  if (m >= 50) return '🙂';
  if (m >= 35) return '😐';
  if (m >= 15) return '😣';
  return '😢';
}

const BOND_IC = { known: '👤', contact: '📱', visit: '🔑', live: '🏠' };
function wxTemp(wx) { return wx && wx.temp != null ? ` ${wx.temp}℃` : ''; }     // 天気に添える気温 (S38)
function renderTop() {
  const v = S.view;
  $('#phase-chip').textContent = v.phase.label || '—';
  const wx = (v.outdoor || {}).weather;
  $('#weather-chip').textContent = wx ? `${wx.icon} ${wx.label}${wxTemp(wx)}` : '';
  $('#weather-chip').title = wx && wx.temp != null ? `今日の最高 ${wx.hi}℃・最低 ${wx.lo}℃` : '';
  // 誰と暮らしているか・家の様子
  const live = (v.people || []).find((p) => p.stage === 'live');
  const hm = v.home || {};
  const hc = $('#home-chip');
  hc.textContent = `🏠 ${live ? live.name + 'と同居' : '一人暮らし'}${hm.label ? '・' + hm.label : ''}`;
  hc.title = `${live ? live.name + 'と暮らしている' : '誰とも暮らしていない（一人暮らし）'}。家は「${hm.label || '—'}」（クリックで家の様子）`;
  hc.dataset.level = String(hm.level ?? '');
  if (S.homeDlg && S.homeDlg.open) drawHome();
  // いまそばにいる人 (いなければ, そうはっきり書く)
  const comp = v.company || [];
  const nc = $('#near-chip');
  nc.textContent = comp.length ? `👥 ${comp.map((c) => c.name).join('・')}` : '🧍 いまは一人';
  nc.title = comp.length ? 'いまそばにいる: ' + comp.map((c) => `${c.name}（${c.label}）`).join('、') : 'いまそばには誰もいない';
  nc.classList.toggle('alone', !comp.length);
}

// 一人のとき (誰もそばにいないとき), ステージ (画像と会話欄) には何も出さない. 画像は常にキャラクターのものだけ
function renderStageMode() {
  const alone = !T() && !S.farewell;
  $('#stage').classList.toggle('alone', alone);
  const t = T();
  const sc = t && t.scene;
  $('#scene-chip').textContent = t ? `${sc.location ? '📍' + sc.location + '　' : ''}${t.name}: ${sc.label || ''}` : '';
  renderGamingMode();
}
// ゲームの途中 (決着して「閉じる」を押すまで) は, 盤を真ん中に・相手の絵と会話欄を右の欄に入れ替える (.layout.gaming).
// 入れ替えは CSS の並びだけ (盤の要素は作り直さない. スピードの問い合わせが二重に動いたり止まったりしないように)
function renderGamingMode() {
  S.freeOn = !!((S.view.free || {}).current);           // 雀荘のフリー卓 (一人で. core/freetable.py): 盤は「一人で」のタブに
  const gaming = S.freeOn || !!(T() && ((T().games || {}).current));
  if (S.freeOn) S.tab = 'solo';
  else if (gaming) { S.tab = 'with'; S.sub = 'games'; }       // 盤が見える所に (このあとの renderTabs / renderWith が出し分ける)
  $('.layout').classList.toggle('free-table', S.freeOn);     // 一人の卓: 相手の絵も会話も無いので, 盤だけを広く
  if (gaming === !!S.gaming) return;
  S.gaming = gaming;
  $('.layout').classList.toggle('gaming', gaming);
  applyUi();
}
// 一人になる直前に出したセリフ: 一人のときはステージを使わない決まり (showEntry の冒頭・renderStageMode) の例外として,
// 名前・セリフ・絵を残す. 次にあなたが何かする (ステージの外を押す) か, 1 文字ずつ出し終えてから数秒で片付ける.
// そのあいだも行動の欄は一人のもの (相手への操作は出さない). 別の人が来たら (顔ぶれが変わったら) すぐ描き直す
function holdFarewell() {
  endFarewell(true);
  S.farewell = true;
  const wait = () => {
    if (!S.farewell) return;
    if (S.typing) { S.farewellTimer = setTimeout(wait, 300); return; }
    S.farewellTimer = setTimeout(() => endFarewell(), Math.max(6000, [...(S.typingText || '')].length * 80));
  };
  wait();
  S.farewellClick = (ev) => { if (!ev.target.closest('#stage')) endFarewell(); };
  setTimeout(() => { if (S.farewell) document.addEventListener('click', S.farewellClick, true); }, 0);
  return true;
}
function endFarewell(quiet) {
  if (S.farewellTimer) { clearTimeout(S.farewellTimer); S.farewellTimer = null; }
  if (S.farewellClick) { document.removeEventListener('click', S.farewellClick, true); S.farewellClick = null; }
  if (!S.farewell) return;
  S.farewell = false;
  if (quiet) return;
  if (!T()) { S.current = null; clearStage(); }
  renderStageMode();
}
function clearStage() {
  if (S.typing) { clearInterval(S.typing); S.typing = null; }
  const img = $('#stage-img'); img.removeAttribute('src'); delete img.dataset.rel; img.classList.remove('show');
  $('#stage-bg').style.backgroundImage = '';
  $('#dtext').textContent = ''; $('#nameplate').textContent = ''; $('#dtime').textContent = ''; $('#deltas').replaceChildren();
}

/* ---------------------------------------------------------------- tabs */
function showTab(tab) {
  if (tab === 'with' && !T()) tab = 'solo';
  S.tab = tab;
  $$('#tabs button[data-tab]').forEach((x) => x.classList.toggle('on', x.dataset.tab === tab));
  for (const t of ['solo', 'with', 'money', 'log', 'info']) $('#tab-' + t).hidden = t !== tab;
  if (tab === 'info') loadInfo();             // 開くたびに取り直す (成績は打ったあとに増える)
}
function showSub(sub) {
  S.sub = sub;
  $$('#subtabs button').forEach((x) => x.classList.toggle('on', x.dataset.sub === sub));
  for (const t of ['commands', 'dress', 'games', 'status', 'wmoney']) $('#tab-' + t).hidden = t !== sub;
}
function renderTabs() {
  const wb = $('#tabs button[data-tab="with"]');
  const comp = S.view.company || [];
  wb.hidden = !comp.length;           // そばに誰もいなければ「誰かと」は出さない
  wb.textContent = comp.length === 1 ? `${comp[0].name}と` : '誰かと';
  if (S.tab === 'with' && !comp.length) showTab('solo');
  else showTab(S.tab);
}

/* ---------------------------------------------------------------- commands */
// 「何を、誰と（あるいは一人で）するか」: 「一人で」タブと「誰かと」タブ（相手はそばにいる人から選ぶ）
const isSoloAction = (a) => a.category === 'あなたの予定' || a.id === 'side_job';
const isMoneyAction = (a) => a.category === 'お金' && a.id !== 'side_job';     // 相手とのお金のやりとり (「誰かと」の「お金のこと」)
function cmdButton(a) {
  const st = T().available[a.id];
  // 条件・効果は相手の値そのもの (affection>=50 など): 正確な数値の設定のときだけ
  const tip = [a.when && seesExact() ? '条件: ' + a.when : '', S.ui.deltas !== false && seesExact() && a.effects && Object.keys(a.effects).length ?
    '効果: ' + Object.entries(a.effects).map(([k, v]) => `${pname(k)}${v > 0 ? '+' : ''}${v}`).join(' ') : '',
    st.cooldown ? `連続実行で効果減 (あと${Math.ceil(st.cooldown / 60)}分)` : ''].filter(Boolean).join('\n');
  const od = (S.view.outdoor || {}).places || {};
  const pl = a.override && a.override.outing && a.override.place ? od[a.override.place] : null;    // お出かけの行き先 (表から)
  // 一人でしていることの途中で止まるかは, コマンドごとにサーバーが決める (available の ok / why. 料理中でも会話・見るはできる)
  const why = st.ok ? '' : st.why || '';
  return h('button', { class: 'cmd', disabled: !st.ok || S.busy, why, title: [why, tip, pl ? `行き先: ${(a.places || []).length > 1 ? '選べます' : pl.label}` : ''].filter(Boolean).join('\n'),
    onclick: () => (S.view.on_face && FACE_PITCH.has(a.id) ? facePick(a.id)       // 会って話している途中: 会話の中で振る (S56)
      : ['gift', 'expensive_gift'].includes(a.id) ? giftPicker(a.id) : a.id === 'talk_topic' ? topicPicker(tid(), false)
      : a.id === 'cook' ? cookPicker(a)
      : a.anniv ? sayAnniv(a.anniv, tid())
      : a.pick ? pickFace(a)
      : (a.places || []).length > 1 ? pickPlace(a) : (!(st.confirm || a.confirm) || confirm(st.confirm || a.confirm)) && doAct(a.id)) },     // st.confirm: 引き止められている (別れぎわ)
    h('span', { class: 'ic' }, a.icon || '•'), h('span', {}, a.name),
    pl && !((a.places || []).length > 1) ? h('small', { class: 'muted' }, pl.open === false ? `${pl.label}・${pl.note}` : pl.label) : null,
    st.what ? h('small', { class: 'muted' }, st.what) : null,     // 「切り上げる」: いましていること (ゲーム中・あと20分 など)
    st.cooldown ? h('span', { class: 'cd' }, '♻') : null);
}

// 「一人で」: 一人の行動 (休む・家事・研鑽・日記・外出・仕事・内職・寝る など) と スマホ. 下に, あなたの体力とスキル
function renderSoloTab() {
  const v = S.view, so = v.solo || {}, Y = v.you || {};
  if (S.freeOn) {                  // フリー卓で打っている: 盤だけ (static/minigames.js の renderGames が #free-box に描く)
    if (!$('#free-box')) $('#tab-solo').replaceChildren(h('div', { id: 'free-box' }));
    renderGames();
    return;
  }
  const free = (v.presence || {}).mode === 'none';
  const notFree = free ? '' : `いまは${(v.presence || {}).label || '手が離せない'}です（終えてから）`;
  // 誰かと出かけている・相手の家にいる途中は, 一人ですることはできない (寝る・席を外すは別: outOk)
  const blk = (outOk) => { const b = (v.blocked || {}).solo; return outOk && b && b === so.out_with ? '' : b; };
  const btn = (icon, label, onclick, tip, dis, dwhy, outOk) => h('button', { class: 'cmd', disabled: !free || S.busy || dis || !!blk(outOk),
    why: blk(outOk) || notFree || (dis && dwhy) || '', title: blk(outOk) || tip || '', onclick },
    h('span', { class: 'ic' }, icon), h('span', {}, label));
  const kinds = (so.kinds || []).map((k) => k.id === 'chores'
    ? btn(k.icon, k.label, () => { S.choresOpen = !S.choresOpen; renderSoloTab(); }, '片付け（戻るまで）か、家計簿をつける（15分ほど）を選ぶ')
    : k.id === 'practice'
    ? btn(k.icon, k.label, () => { S.practiceOpen = !S.practiceOpen; renderSoloTab(); }, '会話・スキンシップ・料理・仕事のどれかを練習する（戻るまで）')
    : k.id === 'read' || k.id === 'movie' ? btn(k.icon, k.label, () => { S.readOpen = S.readOpen === k.id ? null : k.id; renderSoloTab(); },
      k.id === 'read' ? '小説（ジャンルを選ぶ）か、持っている技能の本（その技能の研鑽）を読む' : 'ジャンルを選んで、家で映画を観る（配信）')
    : k.id === 'tv' ? btn(k.icon, k.label, () => soloStart(k.id), `いまは${(v.tv || {}).now || 'テレビ'}${(v.tv || {}).kind ? `（${v.tv.kind}）` : ''}。番組は時間帯で決まる（戻るまで観る）`)
    : k.id === 'out' ? btn(k.icon, k.label, openMap, '外出のウィンドウ（地図）で、行き先と行き方を選んで出かける。画面を開いているあいだだけ（閉じたら家に帰る）。偶然の出会いはその間に', false, '', k.out_ok)
    : OD_CHOICES()[k.id] ? btn(k.icon, k.label, () => { S.placeFor = S.placeFor === k.id ? null : k.id; renderSoloTab(); },
      '行き先を選んで出かける。画面を開いているあいだだけ（閉じたら家に帰る）。偶然の出会いはその間に', false, '', k.out_ok)
      : btn(k.icon, k.label, () => soloStart(k.id), '家で、戻るまで'));
  const pres = v.presence || {};
  // 一人でしていること (研鑽など). 内職を一時停止して始めたときも, こちらで終える (終えるまで内職は再開できない)
  const soloNow = pres.mode === 'busy' && (!v.task_active || pres.solo) ? h('div', { class: 'solo-now' },
    h('span', {}, pres.solo ? `${pres.solo.icon} ${pres.solo.label}…` : '🖥 作業中…'),
    h('span', { class: 'muted small' }, pres.solo && pres.solo.kind === 'cook'
      ? (pres.solo.keep ? '出来上がったら、食べずに全部を作り置きにします（途中でやめると、作りかけは残りません）'
        : pres.solo.stop === '料理をやめる' ? '出来上がったら食べます（途中でやめると、作りかけは食べられません）' : '食べ終えたら戻ります')
      : '終えると、過ごした時間で結果が出ます'),
    h('button', { class: 'btn primary small', disabled: S.busy, onclick: comeBack }, pres.solo ? pres.solo.stop || `${pres.solo.label.replace(/中$/, '')}を終える` : '作業を終える')) : null;
  const taskNow = v.task_active ? h('div', { class: 'solo-now' },
    h('span', {}, v.task_paused ? '🧵 内職（一時停止中）' : '🧵 内職中…'),
    h('span', { class: 'muted small' }, soloNow ? `内職の続きは、${pres.solo.stop ? pres.solo.stop.replace(/を(やめる|終える)$/, '') : pres.solo.label.replace(/中$/, '')}を終えてから`
      : v.task_paused ? '家事・研鑽・休むなどはできます。出かけるのは、内職を終えてから'
      : '終えるときは、内職の画面で「やめる」か、できあがりまで（✕で一時停止して閉じられます）'),
    h('button', { class: 'btn primary small', disabled: S.busy || !!soloNow, onclick: openTask }, '内職の続きを開く')) : null;
  const busyNow = soloNow || taskNow || v.on_call || (v.dine && !v.dine.with) || v.meal_now;
  const near = so.near;
  const sj = v.side_job;
  const bl = (v.blocked || {}).solo;
  const iv = v.items || {};
  const bagNow = (iv.items || []).filter((x) => x.bag);
  const bagLine = iv.at_home !== false ? h('div', { class: 'muted small', style: 'margin:4px 0' },
    '🎒 カバン: ' + ([...bagNow.map((x) => `${x.icon}${x.name}×${x.bag}`), ...(iv.reading && iv.reading.where === 'bag' ? [`📖${iv.reading.title}`] : [])].join('・') || '空')
    + '（入れ替えは「持ち物」で。外で使える・渡せるのはカバンの中と、外で買った物だけ）') : null;
  const awayNow = !!AWAY[pres.mode] && !S.freeOn;   // 覆い (絵の側) に出る欄は右の欄と二重に出さない (S138)
  $('#tab-solo').replaceChildren(...[
    awayNow ? null : callBar(),
    bagLine,
    !awayNow && v.dine && !v.dine.with ? dineCard(v.dine) : null,
    awayNow ? null : mealCard(v.meal_now),
    soloNow,
    taskNow,
    bl && !busyNow ?h('div', { class: 'blocked-note' }, `⏸ ${bl}`) : null,
    h('div', { class: 'cat solo' },
      h('div', { class: 'cat-title' }, '一人で'),
      // そばにいる同居相手・招いた相手に, 始める前に声をかけるか (かければ「今はしないで」と言われることも. かけなければ, その間寂しさが募る)
      near ? h('label', { class: 'small tell-near', title: '声をかけると、相手の気分しだいで「今はしないで」と言われることがあります。かけずに始めると、そのあいだ相手は少しずつ寂しくなります' },
        h('input', { type: 'checkbox', id: 'tell-near', checked: S.ui.tellNear !== false, onchange: (e) => { S.ui.tellNear = e.target.checked; saveUi(); } }),
        ` ${near.name}に声をかけてから始める`) : null,
      h('div', { class: 'cmds' }, ...kinds,
        h('button', { class: 'cmd', disabled: S.busy || awayNow, why: awayNow ? notFree : '', title: awayNow ? notFree : '自炊・外食・買って食べる・買ってきたものを食べる', onclick: openMeal },
          h('span', { class: 'ic' }, '🍚'), h('span', {}, '食べる'), (v.meal || {}).satiety_low ? h('small', { class: 'muted' }, (v.meal || {}).hunger) : null),
        h('button', { class: 'cmd', disabled: S.busy || awayNow, why: awayNow ? notFree : '', title: awayNow ? notFree : '今日の出来事から日記をつける（読み返しもここから）', onclick: openDiary },
          h('span', { class: 'ic' }, '📓'), h('span', {}, so.diary_today ? '日記（今日の分あり）' : '日記をつける')),

        // 作業する・仕事に行く・寝る・席を外す: そばに誰かいれば「〜してくるね」と告げる形、いなければ一人で
        ...(so.plain || []).map((p) => btn(p.icon, p.label, () => soloStart(p.id), near ? `${near.name}に告げてから` : '告げる相手はいない（一人で）', !p.ok, p.why, p.out_ok)),
        h('button', { class: 'cmd', disabled: S.busy || !!sj || awayNow, why: (sj ? sj.reason : '') || (awayNow ? notFree : ''), onclick: openTask,
          title: '家でパズル（マインスイーパ・数独・ピクロス・スリザーリンク・15パズル）を解いて稼ぎます' },
          h('span', { class: 'ic' }, '🧵'), h('span', {}, '内職する'), sj ? h('small', { class: 'muted' }, sj.reason.replace(/^.*（(.*)）$/, '$1')) : null))),
    S.placeFor && free ? h('div', { class: 'cmds', style: 'margin-bottom:10px' },
      h('div', { class: 'muted small', style: 'grid-column:1/-1' }, '行き先（行き先しだいで、することが決まります。人の多さは時間帯と天気しだい）'),
      S.placeFor === 'jog' ? h('div', { class: 'muted small', style: 'grid-column:1/-1' }, '家から走って向かいます') : howPicker(),
      ...placeGroups(OD_CHOICES()[S.placeFor], (pl) => { const P = (S.view.outdoor.places || {})[pl] || {};
        if (P.open === false) return h('button', { class: 'cmd', disabled: true, title: `${P.label}は閉まっています（${P.hours}）` },
          h('span', { class: 'ic' }, P.icon || '📍'), h('span', {}, P.label || pl), h('small', { class: 'muted' }, P.note));
        const rt = S.placeFor === 'jog' ? null : routeText(pl);
        const b = btn(P.icon || '📍', P.label || pl, () => { const k = S.placeFor; S.placeFor = null; soloStart(k, null, pl, S.how); },
          [placeTip(pl), routeTip(pl)].filter(Boolean).join('\n'), rt && rt.ng, rt && rt.why);
        if (rt) b.append(h('small', { class: 'muted' }, rt.text));
        return b; }, renderSoloTab)) : null,
    S.choresOpen && free ? h('div', { class: 'cmds', style: 'margin-bottom:10px' },
      btn('🧹', '全部', () => { S.choresOpen = false; soloStart('chores'); }, '散らかり・洗い物・洗濯物・ゴミをまとめて片付ける（戻るまで。洗剤があるとはかどる）'),
      ...[['mess', '🧺', '部屋の片付け', ''], ['dishes', '🍽', '洗い物', ''], ['laundry', '👕', '洗濯', (v.home || {}).wet ? '（雨なので部屋干し。乾きにくい）' : ''],
        ['trash', '🗑', 'ゴミ出し', (v.home || {}).trash_ok ? '（今ならゴミの日に出せる）' : `（ゴミの日は ${((v.home || {}).trash_days || []).join('・')}曜の朝8時半まで。ほかはまとめるだけ）`]]
        .map(([id, ic, label, note]) => btn(ic, label, () => { S.choresOpen = false; soloStart('chores', id); }, `${label}だけ片付ける（一つなら早く済む）${note}`)),
      btn('📒', '家計簿をつける', () => { S.choresOpen = false; soloStart('kakeibo'); }, '前につけたときから今までのお金の出入りを書き込む（15分ほど）。日を空けるほど、うろ覚えになる')) : null,
    S.readOpen && free ? (() => {          // 本を読む / 映画を観る: 続きか, ジャンル (本は技能の本も) を選ぶ
      const rd = (so.reading || [])[S.readOpen === 'read' ? 0 : 1];
      const go = (skill) => { const k = S.readOpen; S.readOpen = null; soloStart(k, skill); };
      const G = ((so.genres || {})[S.readOpen === 'read' ? 'books' : 'movies']) || [];
      return h('div', { class: 'cmds', style: 'margin-bottom:10px' },
        rd ? btn('▶', `${rd}の続き`, () => go(null), S.readOpen === 'read' ? '読みかけの本の続きを読む' : '観かけの映画の続きを観る（何日も空けると忘れる）') : '',
        ...(rd ? [] : G.map((g) => btn(S.readOpen === 'read' ? '📖' : '🎬', g.label, () => go(g.id),
          S.readOpen === 'read' ? '小説を 1 冊開いて読む（読み終えると話題に）' : '家で観る（観終えると話題に）', S.readOpen === 'read' && !so.novels,
          S.readOpen === 'read' && !so.novels ? '読む小説がない（本屋や駅前などで買えます）' : ''))),
        ...(S.readOpen === 'read' ? (so.skill_books || []).map((b) => btn('📘', b.label, () => go('book:' + b.skill), `${SKILL_NAME[b.skill] || ''}の研鑽（本があると伸びやすい）`)) : []));
    })() : null,
    S.practiceOpen && free ? h('div', { class: 'cmds', style: 'margin-bottom:10px' },
      Object.entries(so.skills || {}).map(([id, label]) => btn('📚', `${label}の練習`, () => { S.practiceOpen = false; soloStart('practice', id); })),
      ...(((v.earn || {}).quals) || []).filter((q) => !q.have && !q.place).map((q) => btn('🎓', `${q.label}の勉強`, () => { S.practiceOpen = false; soloStart('practice', 'qual:' + q.id); },
        `勉強時間 ${Math.round(q.study)}／目安 ${q.study_need}時間（${q.skills.map((s) => SKILL_NAME[s.id]).join('・')}も少し伸びる）`))) : null,
    (() => { const aps = (v.appoints || []).filter((x) => (x.status === 'set' || x.status === 'waiting')
        && !(awayNow && x.remain < 6 * 3600 && x.remain > -2700));   // 近い約束は覆いにも出るので二重にしない (S138)
      return aps.length ? h('div', { class: 'cat' },
        h('div', { class: 'cat-title' }, '約束（自分でその場所へ出向く）'),
        aps.map((x) => appointLine(x, true))) : null; })(),
    planSection(v),
    h('div', { class: 'cat' }, h('div', { class: 'cat-title' }, 'スマホ'),
      h('div', { class: 'cmds' }, h('button', { class: 'cmd', disabled: S.busy, onclick: () => openChat(), title: '連絡先の人を選んで、メッセージの種類か電話を選ぶ（誰かといるときも使えます）' },
        h('span', { class: 'ic' }, '📱'), h('span', {}, 'スマホを見る'), v.chat_unread ? h('small', { class: 'muted' }, `未読 ${v.chat_unread}`) : null))),
    h('div', { class: 'pgroup' }, h('h4', {}, 'あなた'),
      h('div', { class: 'muted small', style: 'margin-bottom:4px' }, `いま: ${(v.presence || {}).label || '—'}${near ? `（そばに${(v.company || []).map((c) => c.name).join('・')}）` : '（一人）'}`),
      v.meal && v.meal.health && v.meal.health.level ? h('div', { class: 'health-now lv' + v.meal.health.level },
        h('span', {}, `🤒 ${v.meal.health.word}`), v.meal.health.med ? h('span', { class: 'muted small' }, '（薬を飲んだ）') : '',
        h('div', { class: 'row', style: 'gap:6px;margin-top:4px' },
          h('button', { class: 'btn small', disabled: S.busy || !v.meal.health.medicine, title: v.meal.health.medicine ? `風邪薬 ${v.meal.health.medicine}日分` : '風邪薬を持っていない（ドラッグストア・コンビニで買える）',
            onclick: takeMedicine }, `💊 薬を飲む${v.meal.health.medicine ? '' : '（なし）'}`),
          h('span', { class: 'muted small' }, v.meal.health.level >= 3 ? '病院は「外出」の行き先から（営業時間あり・お金がかかる）' : '休めば治ることも。こじらせることも'))) : '',
      v.meal && v.meal.health && v.meal.health.exercise ? h('div', { class: 'small', style: 'margin-bottom:4px' }, `🏃 ${v.meal.health.exercise}`,
        v.meal.health.cap !== 100 ? h('span', { class: 'muted' }, `（体力の上限 ${v.meal.health.cap}）`) : '') : '',
      v.meal && v.meal.health && v.meal.health.clean ? h('div', { class: 'small', style: 'margin-bottom:4px' }, `🛁 ${v.meal.health.clean}`) : '',
      v.meal ? h('div', { class: 'small', style: 'margin-bottom:4px' }, `🍚 ${v.meal.hunger}`, ...(v.meal.nutri || []).map((x) => h('span', { class: 'muted' }, `・${x}`)),
        v.meal.last ? h('span', { class: 'muted' }, `（最後に食べたのは ${fmtTime(v.meal.last.t)} の${v.meal.last.label}）`) : '') : '',
      ...(v.people || []).flatMap((p) => (p.forfeit ? ffLines(p.forfeit, p.name, 'me') : [])).map((t) =>      // あなたが受ける罰ゲーム (相手の分は関係性)
        h('div', { class: 'small', style: 'margin-bottom:4px' }, `🎯 罰ゲーム: ${t}`)),
      h('div', { class: 'prow', title: '仕事・内職・外出・家事・デートで減り、家にいる間に時間で戻ります（寝ると早い。外出中・デート中は戻りません。カフェで座れば少し戻ります）。減っていると、構っても効きが悪くなります' },
        h('span', {}, '体力'),
        h('div', { class: 'bar' }, h('i', { style: `width:${Math.min(100, Y.stamina ?? 100)}%;background:${(Y.stamina ?? 100) >= 50 ? 'var(--good)' : (Y.stamina ?? 100) >= 20 ? 'var(--mid)' : 'var(--bad)'}` })),
        h('span', { class: 'pval' }, Math.floor(Y.stamina ?? 100))),
      Object.entries(Y.skills || {}).map(([k, val]) => h('div', { class: 'prow', title: SKILL_HINT[k] || '' },
        h('span', { title: (Y.rusty || []).includes(k) ? 'しばらく使っていないので、鈍ってきた（使えば元の高さまでは戻りやすい）' : '' }, `${SKILL_NAME[k] || k}${(Y.rusty || []).includes(k) ? '（鈍り）' : ''}`),
        h('div', { class: 'bar' }, h('i', { style: `width:${val}%;background:var(--sky)` })),
        h('span', { class: 'pval' }, Math.floor(val)))))].filter(Boolean));
}

const OD_CHOICES = () => (S.view && S.view.outdoor && S.view.outdoor.choices) || {};
// 行き方 (core/geo.py): おまかせ / 歩く / 電車・バス. 行き先ごとの目安は outdoor.routes (いまいる場所から)
S.how = 'auto';
const HOW_NAME = { auto: 'おまかせ', walk: '🚶 歩く', transit: '🚃 電車・バス', bike: '🚲 自転車', car: '🚗 車', taxi: '🚕 タクシー' };
const HOW_ICON = { walk: '🚶', run: '🏃', transit: '🚃', bike: '🚲', car: '🚗', taxi: '🚕' };
// 移動の区間 (core/geo.py の segs): 駅まで歩く → 待つ → 乗る → 降りて歩く など. いまの区間を目立たせ, 済んだ区間は薄く
const SEG_ICON = { walk: '🚶', wait: '⏳', ride: '🚃', stand: '🧍', bike: '🚲', run: '🏃', car: '🚗', taxi: '🚕' };
function segAt(tv) {          // いまの区間と, その残り (秒). 画面の時計で (サーバの値は開いたときのもの)
  const segs = tv.segs || [];
  const tot = segs.reduce((x, g) => x + g.min, 0) || 1, span = Math.max(1, tv.arr - tv.t0);
  const e = (Date.now() / 1000 - tv.t0) / span * tot;
  let acc = 0;
  for (let i = 0; i < segs.length; i++) {
    if (e < acc + segs[i].min || i === segs.length - 1) return [i, Math.max(0, (acc + segs[i].min - e) * span / tot)];
    acc += segs[i].min;
  }
  return [0, 0];
}
function travelNow(tv) {
  const [i, rem] = segAt(tv);
  const g = (tv.segs || [])[i];
  return g ? `いま: ${SEG_ICON[g.kind] || ''} ${g.label}${(tv.segs || []).length > 1 ? `（この区間あと${Math.max(1, Math.ceil(rem / 60))}分）` : ''}` : '';
}
// 移動中にすること (電車・バス・タクシーだけ): 小説の続き・映画の続き (スマホで)・技能の本. 着いたとき, 座っていられた時間ぶん進む
function travelDoing(tv) {
  if (!tv || !tv.can_read) return '';
  const so = (S.view || {}).solo || {};
  const [rd, wt] = so.reading || [];
  const set = async (what) => {
    try { const r = await api('/api/travel/doing', { what }); if (r.done) toast(r.done, 'ok'); } catch (e) { toast(e.message, 'err'); }
    await refresh(); if (S.mapDlg && S.mapDlg.open) renderMap();
  };
  const sel = (label, list, pre) => h('select', { class: 'small', onchange: (ev) => { if (ev.target.value) set(pre + ':' + ev.target.value); } },
    h('option', { value: '' }, label), ...list.map((g) => h('option', { value: g.id }, g.label)));
  const G = so.genres || {};
  const now = { read: '📖 読んでいる', movie: '🎬 観ている' }[(tv.doing || '').split(':')[0]] || (tv.doing ? '📘 本で研鑽している' : '');
  return h('div', { class: 'row small', style: 'gap:6px;flex-wrap:wrap;align-items:center;margin:4px 0' },
    h('span', { class: 'muted' }, '移動中に:'),
    tv.doing ? [h('b', {}, now), h('button', { class: 'btn small ghost', onclick: () => set(null) }, 'やめる')]
      : [rd ? h('button', { class: 'btn small', onclick: () => set('read') }, `📖 ${rd}の続き`) : so.novels ? sel('📖 小説を読む…', G.books || [], 'read') : '',
        wt ? h('button', { class: 'btn small', onclick: () => set('movie') }, `🎬 ${wt}の続き`) : sel('🎬 映画を観る…', G.movies || [], 'movie'),
        (so.skill_books || []).length ? sel('📘 技能の本…', so.skill_books.map((b) => ({ id: b.skill, label: b.label })), 'book') : '']);
}
function travelSteps(tv) {
  const segs = tv.segs || [];
  if (!segs.length) return '';
  tv = Object.assign({}, tv, { seg: segAt(tv)[0] });
  return h('div', { class: 'travel-steps' },
    h('span', { class: 'small' }, travelNow(tv)),
    segs.length > 1 ? h('div', { class: 'tsteps' }, ...segs.map((g, i) => [i ? h('span', { class: 'muted' }, '→') : '',
      h('span', { class: 'tstep' + (i === tv.seg ? ' now' : i < tv.seg ? ' done' : '') }, `${SEG_ICON[g.kind] || '•'} ${g.label} ${g.min}分`)])) : '');
}
function howPicker(onchange) {
  const V = (((S.view || {}).outdoor || {}).vehicles || {}).own || {};
  const pair = !!((S.view || {}).outdoor || {}).with_outing;          // 相手と一緒: 二人では自転車に乗れない (F13)
  const ids = ['auto', 'walk', 'transit', ...(V.bicycle && !pair ? ['bike'] : []), ...(V.car ? ['car'] : []), 'taxi'];
  if (!ids.includes(S.how)) S.how = 'auto';
  const where = Object.values(V).filter((v) => !v.here).map((v) => `${v.label}は${v.at_label}に置いてある`).join('・');
  // 出先に置いてきた乗り物: 取りに行く (いま選んでいる行き方で. 着いたらそれに乗って家へ. 店が閉まっていても行ける. F14)
  const fetch = pair ? [] : Object.entries(V).filter(([, v]) => v.fetch).map(([vid, v]) => h('button', { class: 'btn small', disabled: S.busy,
    title: `${v.at_label}まで${['bike', 'car'].includes(S.how) || S.how === 'auto' ? 'おまかせ' : HOW_NAME[S.how]}で行き、${v.label}に乗って家へ帰る（店が閉まっていても行けます）`,
    onclick: () => fetchVehicle(vid) }, `${vid === 'car' ? '🚗' : '🚲'} ${v.label}を取りに行く`));
  return h('div', { class: 'row', style: 'grid-column:1/-1;gap:4px;align-items:center;flex-wrap:wrap' }, h('span', { class: 'muted small' }, '行き方:'),
    ...ids.map((k) => h('button', { class: 'btn small' + (S.how === k ? ' primary' : ''),
      onclick: () => { S.how = k; (onchange || renderSoloTab)(); } }, HOW_NAME[k])),
    where ? h('span', { class: 'muted small' }, `（${where}）`) : '', ...fetch);
}
async function fetchVehicle(vid, how0) {
  if (S.busy) return;
  S.busy = true;
  try {
    const hw = how0 === undefined ? S.how : how0;
    const how = ['bike', 'car', 'auto'].includes(hw) ? null : hw;
    const r = await api('/api/vehicle/fetch', { vid, how });
    toast((r.done || '').replace(/^（|）$/g, '') || '取りに向かった', 'ok');
  } catch (e) { toast(e.message, 'err'); } finally { S.busy = false; await refresh(); }
}
function routeOf(id) { return (((S.view || {}).outdoor || {}).routes || {})[id]; }
// 選んでいる行き方での目安 (行けなければ ng)
function routeText(id) {
  const r = routeOf(id);
  if (!r) return null;
  if (r.km < 0.05) return { text: 'いまいる所', ng: false };
  const how = S.how === 'auto' ? r.best : S.how;
  const m = (r.modes || {})[how];
  if (!m) return { text: how === 'transit' ? '電車・バスは使えない距離' : `${HOW_NAME[how]}は使えない`, ng: S.how !== 'auto' && how !== 'transit',
    why: how === 'bike' ? (((S.view || {}).outdoor || {}).with_outing ? '二人では自転車に乗れません' : '自転車を持っていません') : how === 'car' ? '車（と免許）がありません' : `${HOW_NAME[how]}は使えない距離です` };
  return { text: `${HOW_ICON[how]}${m.min}分${m.fare ? `・${m.fare}円` : ''}${m.ok ? '' : '（行けない）'}`, ng: !m.ok, why: m.ok ? '' : (m.note || '行けません') };
}
function routeTip(id) {
  const r = routeOf(id);
  if (!r) return '';
  return `道のり ${r.km}km` + Object.entries(r.modes || {}).map(([k, m]) => `\n${HOW_NAME[k]} ${m.min}分${m.fare ? `・${m.fare}円` : ''}${m.ok ? '' : '（行けない）'}${m.note ? '・' + m.note : ''}`).join('');
}
// 行き先を分類 (近所・お店・遊びに・家) ごとに並べる. redraw があれば, 町のくじの店 (world) は, いまいる所から
// NEAR_SHOP_KM 以内のものだけ並べ, ほかは「遠くの店も見る」で開く (S.placeMore)
const NEAR_SHOP_KM = 2.5;
function placeGroups(ids, mk, redraw) {
  const od = (S.view || {}).outdoor || {};
  const P = od.places || {}, G = od.groups || {};
  const by = {};
  let hid = 0;
  for (const id of ids) {
    const r = routeOf(id);
    if (redraw && (P[id] || {}).world && !S.placeMore && !(r && r.km <= NEAR_SHOP_KM)) { hid++; continue; }
    (by[(P[id] || {}).group || 'near'] = by[(P[id] || {}).group || 'near'] || []).push(id);
  }
  const more = redraw && (hid || S.placeMore) ? [h('button', { class: 'btn small ghost', style: 'grid-column:1/-1;justify-self:start',
    onclick: () => { S.placeMore = !S.placeMore; redraw(); } }, S.placeMore ? '近くの店だけにする' : `遠くの店も見る（ほか ${hid} 店）`)] : [];
  return Object.keys(G).filter((g) => by[g]).flatMap((g) => [h('div', { class: 'muted small', style: 'grid-column:1/-1;margin-top:2px' }, G[g]), ...by[g].map(mk)]).concat(more);
}
function placeTip(id) {
  const od = (S.view || {}).outdoor || {};
  const p = (od.places || {})[id] || {};
  return [(p.does || []).map((d) => (od.does || {})[d] || d).join('・'), p.hours && p.hours !== '24時間' ? `営業 ${p.hours}` : ''].filter(Boolean).join('\n');
}
// 行き先を選べるお出かけ (散歩・買い物・デートなど): 表の行き先から選んで誘う
// 対面で, 何を謝る・何のお礼・何を相談するかを選ぶ (A5). 謝る・お礼は記憶の問い (A20. quizDialog)
function pickFace(a) {
  const key = a.pick || (a.mood_action === 'apologize' ? 'apology' : '');
  if (key === 'apology' || key === 'thanks') {
    const cid = tid();
    if (cid) quizDialog(cid, key, `${a.icon || ''} ${a.name}`, (tok) => doAct(a.id, undefined, undefined, tok));
    return;
  }
  if (key === 'tell_free') {          // 会って空いている時間を伝える (F44): メッセージと同じ格子を窓で
    const dlg = h('dialog', { class: 'modal', style: 'width:min(460px,94vw);height:auto;max-height:80vh;overflow:auto' });
    const close = () => { dlg.close(); dlg.remove(); };
    const box = h('div', {});
    const draw = () => box.replaceChildren(freePicker((sel) => { close(); return doAct(a.id, undefined, undefined, sel); }, draw));
    draw();
    dlg.append(h('div', { style: 'padding:16px' }, h('h3', {}, `${a.icon || ''} ${a.name}`), box,
      h('div', { class: 'row', style: 'justify-content:flex-end;margin-top:10px' }, h('button', { class: 'btn', onclick: close }, 'やめる'))));
    dlg.addEventListener('cancel', () => dlg.remove());
    document.body.append(dlg);
    dlg.showModal();
    return;
  }
  if (key === 'tell_plan' || key === 'confess_met') {
    planDialog(((S.view || {}).picks || {})[key], `${a.icon || ''} ${a.name}`, (x) => doAct(a.id, undefined, undefined, `${x.who}|${x.what}`), key === 'confess_met');
    return;
  }
  const list = ((S.view || {}).picks || {})[key] || [];
  const dlg = h('dialog', { class: 'modal', style: 'width:min(520px,94vw);height:auto;max-height:80vh;overflow:auto' });
  const close = () => { dlg.close(); dlg.remove(); };
  dlg.append(h('div', { style: 'padding:16px' },
    h('h3', {}, `${a.icon || ''} ${a.name}`), h('p', { class: 'muted small' }, PICK_TITLE[key] || ''),
    h('div', { class: 'chat-pick-list' }, ...list.map((o) => h('button', { class: 'chat-kind', onclick: () => { close(); doAct(a.id, undefined, undefined, o.id); } }, o.label))),
    h('div', { class: 'row', style: 'justify-content:flex-end;margin-top:10px' }, h('button', { class: 'btn', onclick: close }, 'やめる'))));
  document.body.append(dlg);
  dlg.showModal();
}
// 「X と〇〇してくるね」(A75): 誰と・何をしにを選んで伝える. 約束がある相手は, その中身を既定に (変えてもよい. 違う中身を伝えると嘘になる).
// 別の窓なので, 30 秒ごとの描き直しで選びかけが消えない
// past: あとから打ち明ける (A116. 誰と・何をしていたか). 欄はお伺いと同じ
function planDialog(opt, title, onSend, past) {
  const ppl = (opt || {}).people || [], whats = (opt || {}).whats || [];
  const dlg = h('dialog', { class: 'modal', style: 'width:min(460px,94vw);height:auto;max-height:80vh;overflow:auto' });
  const close = () => { dlg.close(); dlg.remove(); };
  const what = h('select', {}, ...whats.map((w) => h('option', { value: w.id }, w.label)));
  const who = h('select', { onchange: () => { const p = ppl.find((x) => x.id === who.value); if (p && p.pre) what.value = p.pre; } },
    ...ppl.map((p) => h('option', { value: p.id }, p.name + (p.pre && !past ? '（約束あり）' : ''))));
  if (ppl[0] && ppl[0].pre) what.value = ppl[0].pre;
  dlg.append(h('div', { style: 'padding:16px' }, h('h3', {}, title),
    ppl.length ? h('div', {}, h('p', { class: 'muted small' }, past ? '誰と・何をしていたのかを打ち明ける' : '誰と・何をしに会うのかを伝える'),
      h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' }, h('label', {}, '誰と ', who), h('label', {}, '何を ', what)))
      : h('p', { class: 'muted small' }, 'ほかに会う人がいない'),
    h('div', { class: 'row', style: 'justify-content:flex-end;gap:8px;margin-top:10px' },
      h('button', { class: 'btn', onclick: close }, 'やめる'),
      h('button', { class: 'btn primary', disabled: !ppl.length, onclick: () => { close(); onSend({ who: who.value, what: what.value }); } }, '伝える'))));
  dlg.addEventListener('cancel', () => dlg.remove());
  document.body.append(dlg);
  dlg.showModal();
}
// 謝る・お礼の理由を, 記憶で選ぶ (A20): 問いはサーバーで作る (選択肢の文と札だけが来る. どれが正解かは画面では分からない).
// 別の窓で開くので, 30 秒ごとの描き直しでは閉じない. 選ぶと onPick(札) で送る (メッセージ・電話・対面)
async function quizDialog(cid, kind, title, onPick) {
  let q;
  try { q = await api('/api/quiz', { id: cid, kind }); } catch (e) { toast(e.message, 'err'); return; }
  const dlg = h('dialog', { class: 'modal quiz-dlg', style: 'width:min(600px,94vw);height:auto;max-height:86vh;overflow:auto' });
  const close = () => { dlg.close(); dlg.remove(); };
  const list = q.choices || [];
  dlg.append(h('div', { style: 'padding:16px' },
    h('h3', {}, title || '', kind === 'apology' ? helpBtn('apology') : ''), h('p', { class: 'muted small' }, kind === 'apology' ? 'どのことを謝る？' : '何のお礼を言う？'),
    list.length ? h('div', { class: 'quiz-list' }, ...list.map((o) => h('button', { class: 'quiz-choice', onclick: () => { close(); onPick(o.id); } }, o.label)))
      : h('div', { class: 'muted small' }, kind === 'apology' ? '謝ることが思い浮かばない' : 'お礼を言うことが思い浮かばない'),
    h('div', { class: 'row', style: 'justify-content:flex-end;margin-top:10px' }, h('button', { class: 'btn', onclick: close }, 'やめる'))));
  dlg.addEventListener('cancel', () => dlg.remove());
  document.body.append(dlg);
  dlg.showModal();
}
function pickPlace(a) {
  const od = (S.view || {}).outdoor || {};
  const dlg = h('dialog', { class: 'modal', style: 'width:min(480px,94vw);height:auto' });
  const close = () => { dlg.close(); dlg.remove(); };
  dlg.append(h('div', { style: 'padding:14px' },
    h('div', { class: 'row' }, h('b', {}, `${a.icon || ''} ${a.name}: 行き先`), h('div', { class: 'spacer' }), h('button', { class: 'btn ghost small', onclick: close }, '✕')),
    h('div', { class: 'cmds', style: 'margin-top:8px' }, ...placeGroups(a.places, (id) => {
      const p = (od.places || {})[id] || {};
      return h('button', { class: 'cmd', disabled: p.open === false, title: placeTip(id), onclick: () => { close(); doAct(a.id, undefined, id); } },
        h('span', { class: 'ic' }, p.icon || '📍'), h('span', {}, p.label || id), p.open === false ? h('small', { class: 'muted' }, p.note) : null);
    }))));
  document.body.append(dlg);
  dlg.showModal();
}
async function soloStart(kind, skill, place, how) {
  if (S.busy) return;
  S.busy = true;
  try {
    const r = await api('/api/solo/start', withT({ kind, skill, place, how: how && how !== 'auto' ? how : undefined, tell: S.ui.tellNear !== false }));
    if (r.act) handleActResult(r.act); else toast(r.done || `${r.label}…`, r.refused ? 'err' : 'ok');
  } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}

async function takeMedicine() {
  if (S.busy) return;
  S.busy = true;
  try { toast((await api('/api/medicine', {})).text, 'ok'); } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}

// 食べる: 自炊 (持ち物の食材・料理スキルで作れる献立) / 買ってきたもの / いる行き先で外食・買って食べる
// 献立は系統といま作れるかで絞れる. 足りない食材は買うものリストに入れられる (S71)
// 店での飲食 (S75): 入るまで待つ → 注文 → 出てくるまで待つ → 食べる. 注文はここで (おまかせ・同じもの)
function dineCard(d, away) {
  const go = async (how, id) => {
    if (S.busy) return;
    S.busy = true;
    try { const r = await api('/api/dine/order', { how, id }); toast(`📋 ${r.text}`, 'ok'); } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  const leave = async () => {
    if (S.busy) return;
    S.busy = true;
    try { const r = await api('/api/dine/leave', {}); if (r.left && r.left.text) toast(r.left.text, 'ok'); } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  const who = d.with ? `${d.name}と` : '';
  const stage = { seat: `${who}店の前で待っている（入れるまであと${d.left}分ほど）`, order: `${who}席に着いた。注文を選ぶ`,
    food: `${d.me}${d.her && d.her !== d.me ? `と${d.her}` : d.her ? '（二人分）' : ''}を待っている（あと${d.left}分ほど）`, eat: `${who}食べている（${d.me}。あと${d.left}分ほど）` }[d.stage];
  return h('div', { class: away ? 'shop-card done dine-card' : 'cat dine-card' },
    h('div', { class: away ? 'shop-head' : 'cat-title' }, h('b', {}, `🍽 ${d.place_label}で`)),
    h('div', { class: 'small' }, stage),
    d.stage === 'order' ? h('div', {},
      d.her ? h('div', { class: 'muted small' }, `${d.name}は${d.her}にするらしい`) : '',
      ...(d.menu || []).map((m) => h('div', { class: 'row item-row' }, h('div', { style: 'flex:1' }, m.name, h('span', { class: 'muted small' }, `　${m.genre}・${yen(m.price)}前後`)),
        h('button', { class: 'btn small primary', disabled: S.busy || !m.ok, title: m.ok ? '' : 'お金が足りない', onclick: () => go('pick', m.id) }, 'これにする'))),
      h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap' },
        h('button', { class: 'btn small', disabled: S.busy, onclick: () => go('auto') }, 'おまかせ'),
        d.her ? h('button', { class: 'btn small', disabled: S.busy, onclick: () => go('same') }, `${d.name}と同じもの`) : ''),
      h('div', { class: 'hint' }, `選ばないままだと、${d.auto_in}分ほどでおまかせになります`)) : '',
    !d.with ? h('div', { class: 'row' }, h('button', { class: 'btn small ghost', disabled: S.busy, title: '食べ終える前に店を出ます（頼んだ分は払います）', onclick: leave }, '店を出る')) : '');
}

function openMeal() {
  const dlg = h('dialog', { class: 'modal', style: 'width:min(600px,94vw);height:auto;max-height:88vh;overflow:auto' });
  const close = () => { dlg.close(); dlg.remove(); };
  const F = S.mealF = S.mealF || { can: false, genre: '' };
  F.n = F.n || 1;
  const eat = async (how, id, n, keep) => {
    if (S.busy) return;
    S.busy = true;
    try { const r = await api('/api/meal', keep ? { how, id, n: n || 1, eat: false } : { how, id, n: n || 1 }); toast(r.meal.text, r.meal.refused ? 'err' : 'ok'); close(); } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  // 作り置き (S77): お弁当にしてカバンへ / カバンから出す / 捨てる. 画面は開いたまま
  const stockOp = async (op, id) => {
    if (S.busy) return;
    S.busy = true;
    try { const r = await api('/api/stock', { op, id }); toast(r.text, 'ok'); } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); draw(); }
  };
  const toList = async (d) => {
    if (S.busy) return;
    S.busy = true;
    try { await addToList(d.missing.map((m) => m.buy)); } catch (e) { toast(e.message, 'err'); }      // 料理から (drawShopList) と同じ
    finally { S.busy = false; await refresh(); draw(); }
  };
  const NU = { staple: '主食', protein: 'たんぱく質', veg: '野菜' };
  const row = (label, sub, btn) => h('div', { class: 'row item-row' }, h('div', { style: 'flex:1' }, label, sub ? h('div', { class: 'muted small' }, sub) : ''), btn);
  const chip = (on, label, fn) => h('button', { type: 'button', class: 'btn small' + (on ? ' primary' : ' ghost'), onclick: () => { fn(); draw(); } }, label);
  const want = () => Object.fromEntries(((S.view.items || {}).shop_list || []).map((x) => [x.id, x.want]));
  const dishRow = (d) => {
    const blocked = !!(S.view.blocked || {}).cook;
    const inList = d.missing.length && d.missing.every((m) => want()[m.buy]);
    const n = F.n || 1;
    const many = (n > 1 || F.keep) && d.ok;          // まとめて作る (S77) / 作るだけ (A87)
    const mins = d.stock_ok ? d.mins[n - 1] : d.min;
    return row(h('span', {}, d.name, h('span', { class: 'muted small' }, `　${d.genre_label}`)),
      h('span', {}, ...d.slots.map((x, i) => h('span', { class: x.use ? '' : 'down' }, (i ? '・' : '') + (x.use || `✗${x.label}`))),
        ...(d.tools || []).map((x) => h('span', { class: 'down' }, `・✗${x}`)),
        `（${d.hint || 'ふつう'}・目安 ${d.base}分）`,
        d.warn ? h('span', { class: 'down small' }, `　${d.warn}が傷んでいるかもしれない`) : ''),
      many && !d.stock_ok ? h('button', { class: 'btn small ghost', disabled: true }, '作り置きに向かない')
        : many && d.max_n < n ? h('button', { class: 'btn small ghost', disabled: true, title: '食材が足りません' }, `${d.max_n}回分まで`)
        : many && F.keep ? h('button', { class: 'btn small', disabled: S.busy || blocked, title: `${n}回分を作り、食べずに全部を作り置きにします`, onclick: () => eat('cook', d.id, n, true) }, `${n}回分を作り置き（${mins}分ほど）`)
        : many ? h('button', { class: 'btn small', disabled: S.busy || blocked, title: `${n}回分まとめて作り、1回分を食べて、残りは作り置きにします`, onclick: () => eat('cook', d.id, n) }, `${n}回分作る（${mins}分ほど）`)
        : d.ok ? h('button', { class: 'btn small', disabled: S.busy || blocked, title: `作り始めて、出来上がったら食べます（レシピの目安 ${d.base}分。腕前と作り慣れで前後します）`, onclick: () => eat('cook', d.id) }, `作る（${d.min}分ほど）`)
        : h('button', { class: 'btn small ghost', disabled: S.busy || inList, title: d.why, onclick: () => toList(d) }, inList ? 'リストに入っている' : '足りない物をリストへ'));
  };
  const draw = () => {
    const M = S.view.meal || {};
    const ds = M.dishes || [];
    const gl = [...new Map(ds.map((d) => [d.genre, d.genre_label])).entries()];
    const shown = ds.filter((d) => (!F.can || d.ok) && (!F.genre || d.genre === F.genre));
    dlg.replaceChildren(h('div', { style: 'padding:16px' },
      h('div', { class: 'row' }, h('h3', { style: 'margin:0' }, '🍚 食べる'), helpBtn('meal'), h('div', { class: 'spacer' }), h('button', { class: 'btn ghost small', onclick: close }, '✕')),
      h('p', { class: 'muted small' }, `${M.hunger || ''}${(M.nutri || []).length ? '。' + M.nutri.join('。') : ''}`),
      M.place && S.view.dine ? h('div', { class: 'pgroup' }, h('h4', {}, `${M.place_label}で`),
        h('p', { class: 'muted small' }, '店に入っています（注文・食べている様子は、画面の「店で」の欄に出ます）。'))
      : M.place && M.dine_ok ? h('div', { class: 'pgroup' }, h('h4', {}, `${M.place_label}で`),
        (M.menu || []).length ? [
          h('p', { class: 'small' }, `店の前から見ると、${M.crowd_word}。`),
          ...M.menu.map((m) => row(`${m.name}　${yen(m.price)}前後`, Object.entries(m.nutri).filter(([, v]) => v >= 6).map(([k]) => NU[k]).join('・') || '軽め', '')),
          h('div', { class: 'row' }, h('button', { class: 'btn small primary', disabled: S.busy || !!(S.view.blocked || {}).solo, title: (S.view.blocked || {}).solo || '', onclick: () => eat('out', '') }, '店に入る')),
          h('p', { class: 'hint' }, '混んでいれば入るまで待ち、席に着いたら注文を選びます。料理が出てくるまで待って、食べ終えたら会計です。途中で店を出ると、頼んだ分は払い、食べた分だけ食べたことになります。')]
          : h('p', { class: 'muted small' }, 'ここでは食べられません（閉まっているか、食べるところがない）'))
      : M.place ? h('div', { class: 'pgroup' }, h('h4', {}, `${M.place_label}で`),
        (M.menu || []).length ? M.menu.map((m) => row(`${m.name}　${yen(m.price)}前後`, Object.entries(m.nutri).filter(([, v]) => v >= 6).map(([k]) => NU[k]).join('・') || '軽め',
          h('button', { class: 'btn small primary', disabled: S.busy, onclick: () => eat('out', m.id) }, '食べる')))
          : h('p', { class: 'muted small' }, 'ここでは食べられません（閉まっているか、食べるところがない）')) : '',
      M.home ? h('div', { class: 'pgroup' }, h('h4', {}, `自炊（持ち物の食材を使う）　いま作れるもの ${ds.filter((d) => d.ok).length} / ${ds.length}`),
        (S.view.blocked || {}).cook ? h('div', { class: 'blocked-note' }, `⏸ ${S.view.blocked.cook}`) : '',
        h('div', { class: 'kind-tabs meal-filter' }, chip(F.can, 'いま作れるものだけ', () => { F.can = !F.can; }),
          chip(!F.genre, 'すべて', () => { F.genre = ''; }), ...gl.map(([g, l]) => chip(F.genre === g, l, () => { F.genre = F.genre === g ? '' : g; }))),
        h('div', { class: 'kind-tabs meal-filter', title: '1回分を食べて、残りは作り置きにします' }, h('span', { class: 'muted small' }, 'まとめて作る：'),
          ...Array.from({ length: M.stock_max || 6 }, (_, i) => chip(F.n === i + 1, `${i + 1}回分`, () => { F.n = i + 1; }))),
        h('div', { class: 'kind-tabs meal-filter', title: '作るだけにすると、その場では食べず、作った分を全部作り置きにします（のびる・その場のものは選べません）' },
          h('span', { class: 'muted small' }, '食べ方：'),
          chip(!F.keep, '作って食べる', () => { F.keep = false; }), chip(!!F.keep, '作るだけ（食べない）', () => { F.keep = true; })),
        shown.length ? shown.map(dishRow) : h('p', { class: 'muted small' }, F.can ? 'いまの食材で作れる献立はありません。' : '該当する献立はありません。'),
        h('p', { class: 'hint' }, '献立ごとに要る食材を 1 回分ずつ使います（「〜のどれか」は持っているものから）。✗ は足りない食材で、「足りない物をリストへ」で買うものリストに入れられます。作り始めると料理中になり、出来上がったら食べます（「作るだけ」なら食べずに全部を作り置きにします。「目安」はレシピの時間、「〇分ほど」はあなたの見込み。実際には前後し、腕前が低い・初めてのうちは手間取ってのびやすく、慣れるほどぶれが小さくなります）。始めてすぐにやめれば食材はしまえますが、途中でやめると作りかけは食べられません。献立によっては、ガスコンロ・炊飯器・オーブントースターが要ります（家電量販店で買えます。✗ で出ます）。')) : '',
      M.home && (M.stock || []).length ? h('div', { class: 'pgroup' }, h('h4', {}, '作り置き'),
        M.stock.map((x) => row(`${x.name}${x.n ? ` ×${x.n}` : ''}${x.bag ? `（カバンにお弁当 ×${x.bag}）` : ''}`, x.word,
          h('span', { class: 'row', style: 'gap:4px;flex-wrap:wrap' },
            h('button', { class: 'btn small', disabled: S.busy, title: '温めて食べます', onclick: () => eat('stock', x.sid) }, '食べる'),
            x.n ? h('button', { class: 'btn small ghost', disabled: S.busy, title: 'お弁当に詰めてカバンに入れます（出先で食べられます）', onclick: () => stockOp('bag', x.sid) }, 'お弁当に') : '',
            x.bag ? h('button', { class: 'btn small ghost', disabled: S.busy, onclick: () => stockOp('unbag', x.sid) }, 'カバンから出す') : '',
            h('button', { class: 'btn small ghost', disabled: S.busy, title: '1回分捨てます', onclick: () => stockOp('drop', x.sid) }, '捨てる')))),
        h('p', { class: 'hint' }, '作り置きは温め直すと、作りたてより少し落ちます。日がたつと傷み、傷んだものを食べると箸が進まなかったり、お腹を壊したりします（魚・肉・卵を使ったものほど早く傷み、壊しやすい）。')) : '',
      !M.home && (M.stock || []).some((x) => x.bag) ? h('div', { class: 'pgroup' }, h('h4', {}, 'カバンのお弁当'),
        M.stock.filter((x) => x.bag).map((x) => row(`${x.name} ×${x.bag}`, x.word,
          h('button', { class: 'btn small', disabled: S.busy, onclick: () => eat('stock', x.sid) }, '食べる')))) : '',
      (M.home || M.theirs) && (M.items || []).length ? h('div', { class: 'pgroup' }, h('h4', {}, '買ってきたもの'),
        M.items.map((x) => row(`${x.name} ×${x.count}`, '', h('button', { class: 'btn small', disabled: S.busy, onclick: () => eat('item', x.id) }, '食べる')))) : '',
      !M.home && !M.place && !(M.stock || []).some((x) => x.bag) && !(M.theirs && (M.items || []).length) ? h('p', { class: 'muted' }, 'いまは食べられるところにいません。') : ''));
  };
  draw();
  document.body.append(dlg);
  dlg.showModal();
}

// 作ってあげる (S55): 献立 (二人ぶんの食材) と味付け (濃さ・辛さ) を選ぶ. 知っている好物・苦手と好みだけを言葉で出す
async function cookPicker(a) {
  const cid = tid();
  if (!cid || S.busy) return;
  const name = (T() || {}).name || '';
  const dlg = h('dialog', { class: 'modal', style: 'width:min(600px,94vw);height:auto;max-height:88vh;overflow:auto' });
  const close = () => { dlg.close(); dlg.remove(); };
  const F = S.cookF = S.cookF || { can: true, genre: '', koi: '0', kara: '0' };
  let M = null;
  const load = async () => { M = (await api('/api/cook/menu', { character: cid })).menu; };
  try { await load(); } catch (e) { toast(e.message, 'err'); return; }
  const go = async (d) => {
    if (S.busy) return;
    S.busy = true;
    try {
      const r = await api('/api/act', { character: cid, action: 'cook', dish: d.id, koi: F.koi, kara: F.kara });
      handleActResult(r);
      if (r.refused) toast(`${name}に台所を借りられなかった`, 'err');
      close();
    } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  const serve = async (x) => {          // 作り置きを温めて出す (S77)
    if (S.busy) return;
    S.busy = true;
    try { const r = await api('/api/act', { character: cid, action: 'cook', stock: x.sid }); handleActResult(r); close(); } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  const ask = async () => {
    if (S.busy) return;
    S.busy = true;
    try { const r = await api('/api/cook/ask', { character: cid }); handleActResult(r); M = r.menu; } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; draw(); }
  };
  const chip = (on, label, fn) => h('button', { type: 'button', class: 'btn small' + (on ? ' primary' : ' ghost'), onclick: () => { fn(); draw(); } }, label);
  const draw = () => {
    const ds = M.dishes || [];
    const gl = [...new Map(ds.map((d) => [d.genre, d.genre_label])).entries()];
    const shown = ds.filter((d) => (!F.can || d.ok) && (!F.genre || d.genre === F.genre));
    const row = (d) => h('div', { class: 'row item-row' },
      h('div', { style: 'flex:1' }, h('span', {}, d.name, h('span', { class: 'muted small' }, `　${d.genre_label}`),
        d.fav ? h('span', { class: 'small' }, '　♡好物') : '', d.ng ? h('span', { class: 'small down' }, '　苦手そう') : ''),
        h('div', { class: 'muted small' }, d.ok ? `${d.hint || 'ふつう'}・目安 ${d.base}分${d.fridge ? `・${name}の冷蔵庫の物も使う` : ''}` : `✗ ${d.why}`)),
      h('button', { class: 'btn small', disabled: S.busy || !d.ok, title: d.ok ? `二人ぶん作って一緒に食べます（レシピの目安 ${d.base}分。腕前で前後します）` : d.why, onclick: () => go(d) },
        d.ok ? `作る（${d.min}分ほど）` : '作れない'));
    dlg.replaceChildren(h('div', { style: 'padding:16px' },
      h('div', { class: 'row' }, h('h3', { style: 'margin:0' }, `🍳 ${name}にご飯を作る`), helpBtn('cookfor'), h('div', { class: 'spacer' }), h('button', { class: 'btn ghost small', onclick: close }, '✕')),
      (M.hints || []).length ? h('p', { class: 'small' }, M.hints.join('。') + '。') : h('p', { class: 'muted small' }, `${name}の好みは、まだよく知らない。`),
      h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap' },
        h('button', { class: 'btn small', disabled: S.busy || !M.can_ask, title: M.can_ask ? '' : 'さっき聞いたばかり', onclick: ask }, '💬 何が好き？と聞く')),
      (M.stock || []).length ? h('div', { class: 'pgroup' }, h('h4', {}, '作り置きを出す'),
        M.stock.map((x) => h('div', { class: 'row item-row' },
          h('div', { style: 'flex:1' }, h('span', {}, `${x.name} ×${x.n}`, x.fav ? h('span', { class: 'small' }, '　♡好物') : ''),
            h('div', { class: 'muted small' }, [x.n >= 2 ? '二人で食べる' : '一つだけなので相手のぶん', x.word].filter(Boolean).join('・'))),
          h('button', { class: 'btn small', disabled: S.busy, title: '温めて出します（作る時間はかかりません。作りたてより少し落ちます）', onclick: () => serve(x) }, '出す')))) : '',
      h('div', { class: 'pgroup' }, h('h4', {}, '味付け'),
        h('div', { class: 'kind-tabs' }, ...(M.koi || []).map(([v, l]) => chip(F.koi === v, l, () => { F.koi = v; }))),
        h('div', { class: 'kind-tabs' }, ...(M.kara || []).map(([v, l]) => chip(F.kara === v, l, () => { F.kara = v; })))),
      h('div', { class: 'pgroup' }, h('h4', {}, `献立（二人ぶんの食材を使う）　いま作れるもの ${ds.filter((d) => d.ok).length} / ${ds.length}`),
        h('div', { class: 'kind-tabs meal-filter' }, chip(F.can, 'いま作れるものだけ', () => { F.can = !F.can; }),
          chip(!F.genre, 'すべて', () => { F.genre = ''; }), ...gl.map(([g, l]) => chip(F.genre === g, l, () => { F.genre = F.genre === g ? '' : g; }))),
        shown.length ? shown.map(row) : h('p', { class: 'muted small' }, F.can ? 'いまの食材で二人ぶん作れる献立はありません。' : '該当する献立はありません。'),
        h('p', { class: 'hint' }, `献立ごとの食材を二人ぶん（2 回分ずつ）使い、出来上がったら${name}と一緒に食べます。喜ぶかどうかは、好み・味付け・出来ばえと、${name}のその時の様子しだいです。${name}の家では、台所を貸してもらえたら、カバンに入れて持ってきた食材と${name}の冷蔵庫の物で作ります（カバンの物を先に使います。冷蔵庫の物を使うのを${name}がどう思うかは、その時しだいです）。`))));
  };
  draw();
  document.body.append(dlg);
  dlg.showModal();
}

// 自宅の様子: 散らかり・洗い物・洗濯物・ゴミ. 招く前に確かめて片付けられるように
function openHome() {
  if (!S.homeDlg) {
    S.homeDlg = h('dialog', { class: 'modal home-dlg' });
    document.body.append(S.homeDlg);
  }
  drawHome();
  if (!S.homeDlg.open) S.homeDlg.showModal();
}
function drawHome() {
  const v = S.view || {};
  const hm = v.home || { parts: [] };
  const free = (v.presence || {}).mode === 'none';
  const soap = ((v.items || {}).items || []).find((x) => x.id === 'detergent');
  const bar = (val) => h('div', { class: 'home-bar' }, h('div', { class: 'home-fill lv' + Math.min(4, Math.floor(val / 20)), style: `width:${Math.max(2, Math.min(100, val))}%` }));
  const guest = Object.entries(v.bonds || {}).find(([, b]) => b.mode === 'guest');
  S.homeDlg.replaceChildren(h('div', { style: 'padding:16px' },
    h('div', { class: 'row' }, h('h3', { style: 'margin:0' }, '🏠 家の様子'), helpBtn('home'), h('div', { class: 'spacer' }),
      h('button', { class: 'btn ghost small', onclick: () => S.homeDlg.close() }, '✕')),
    h('div', { class: 'home-sum lv' + (hm.level ?? 0) }, hm.label || '—',
      h('span', { class: 'muted small' }, `　散らかり具合 ${Math.round(hm.score || 0)} / 100（0 がいちばんきれい）`)),
    bar(hm.score || 0),
    h('div', { class: 'home-parts' }, hm.parts.map((p) => h('div', { class: 'home-part' },
      h('div', { class: 'row' }, h('b', {}, p.label), h('div', { class: 'spacer' }), h('span', { class: 'small' }, p.word)),
      bar(p.value)))),
    hm.hint ? h('p', { class: 'small', style: 'margin:8px 0 0' }, `⚠ ${hm.hint}`) : '',
    h('p', { class: 'hint' }, '暮らしているうちに少しずつ散らかり（料理のあとは洗い物、来客のあとは少し散らかる）、家事や「一緒に掃除」で片付きます。洗剤があるとはかどります。',
      h('br'), '家に招いた相手は、来たときの家の様子を見ます。片付いていれば好印象を持ってもらえることもありますが、気づかないことも。散らかっていると、気にするか、気にしないか、片付けを手伝い出すかは性格しだいです。同居している相手も、日々の家の様子に気づきます。'),
    guest ? h('p', { class: 'small' }, `いま${(S.boot.characters.find((x) => x.id === guest[0]) || {}).name || ''}が家に来ています。`) : '',
    hm.aircon ? h('div', { class: 'pgroup' }, h('h4', {}, '❄ 冷暖房'),
      h('div', { class: 'row small', style: 'gap:6px;align-items:center;flex-wrap:wrap' },
        ...hm.aircon.modes.map((m) => h('button', { class: 'btn small' + (hm.aircon.mode === m.id ? ' primary' : ' ghost'), disabled: S.busy || hm.aircon.mode === m.id,
          title: m.set ? `暖房 ${m.set[0]}℃・冷房 ${m.set[1]}℃` : '暑くても寒くても付けない',
          onclick: async () => { if (S.busy) return; S.busy = true; try { const r = await api('/api/home/aircon', { mode: m.id }); if (r.entry) handleActResult(r); } catch (e) { toast(e.message, 'err'); } finally { S.busy = false; await refresh(); drawHome(); } } },
          m.set ? `${m.label}（暖房${m.set[0]}℃・冷房${m.set[1]}℃）` : m.label))),
      h('p', { class: 'small', style: 'margin:6px 0 0' }, `いまの室温 ${hm.aircon.room}℃${hm.aircon.run === 'cool' ? '（冷房中）' : hm.aircon.run === 'heat' ? '（暖房中）' : ''}・今月の電気代 ${hm.aircon.bill.toLocaleString()}円（${hm.aircon.hours}時間）`),
      h('p', { class: 'hint' }, 'あなたが家にいる間、設定より暑い / 寒いときだけ動きます。電気代は動いた時間と外との差しだいで、翌月はじめに家賃と一緒に払います（同居なら生活費の分け方で）。',
        h('br'), '付けないと、暑すぎ・寒すぎの部屋では体力が戻りにくく、長くいると体調を崩しやすくなり、熱帯夜は寝苦しくなります。家に来ている相手や同居の相手も過ごしにくく、家に呼んだときの乗り気にも響きます。')) : '',
    hm.ambience ? drawAmbience(hm.ambience) : '',
    h('p', { class: 'small' }, `🗑 ゴミの日は ${(hm.trash_days || []).join('・')}曜の朝（8時半まで）${hm.trash_ok ? '・いま出せます' : ''}${hm.wet ? '・☔ 今日の洗濯は部屋干し' : ''}`),
    v.chores ? h('div', { class: 'pgroup' }, h('h4', {}, `家事の分担（${v.chores.name}と）`),
      h('p', { class: 'hint' }, '相手の担当にするときは、引き受けてくれるかは相手しだい（そばにいるときに話します）。相手の担当がたまっていると、さぼりの知らせが出ます。夕飯を相手の担当にすると、毎日夕方に作ってくれます（作らない日もあります）。あなたの担当にすると、夜までに作ってあげるのが約束になります。'),
      ...v.chores.share.map((x) => h('div', { class: 'row small', style: 'gap:6px;align-items:center' }, h('span', { style: 'min-width:6em' }, x.label),
        ...[['me', 'あなた'], ['her', v.chores.name], ['either', x.id === 'cook' ? '各自' : '気づいた方']].map(([w, l]) => h('button', { class: 'btn small' + (x.who === w ? ' primary' : ' ghost'), disabled: S.busy || x.who === w,
          onclick: async () => { if (S.busy) return; S.busy = true; try { const r = await api('/api/chores/share', { part: x.id, who: w }); if (r.entry) toast(r.entry.text.replace(/\n/g, ' '), r.ok ? 'ok' : 'err'); } catch (e) { toast(e.message, 'err'); } finally { S.busy = false; await refresh(); drawHome(); } } }, l))))) : '',
    h('div', { class: 'row' },
      h('button', { class: 'btn primary', disabled: !free || S.busy, why: free ? '' : presWhy(), title: free ? '家事をする（一人の時間）' : 'いまは始められません',
        onclick: () => { S.homeDlg.close(); soloStart('chores'); } }, '🧹 家事をする'),
      h('span', { class: 'muted small' }, soap ? `洗剤 ${soap.count}回分（家事 ${Math.round(soap.count / 4 * 10) / 10} 時間ほど）` : '洗剤なし（買い物で買えます）'))));
}

// 家の様子: 音楽 (かけている間もほかのことができる) と お香 / アロマ (S61). 選んだものは描き直しで戻らないよう S.ambPick に
function drawAmbience(am) {
  const pk = S.ambPick = S.ambPick || {};
  const mu = am.music, sc = am.scent;
  pk.genre = pk.genre || mu.on || (mu.genres[0] || {}).id;
  pk.scent = pk.scent || (sc.scents[0] || {}).id;
  pk.how = pk.how || ((sc.hows.find((x) => x.have > 0) || sc.hows[0] || {}).id);
  const send = async (path, body) => { if (S.busy) return; S.busy = true; try { const r = await api(path, body); if (r.entry) handleActResult(r); } catch (e) { toast(e.message, 'err'); } finally { S.busy = false; await refresh(); drawHome(); } };
  const sel = (id, list, key, label) => h('select', { id, style: 'width:auto;flex:0 0 auto', onchange: (ev) => { pk[key] = ev.target.value; } },
    ...list.map((x) => h('option', { value: x.id, selected: pk[key] === x.id }, label ? label(x) : x.label)));
  const howNow = sc.hows.find((x) => x.id === pk.how) || {};
  return h('div', { class: 'pgroup' }, h('h4', {}, '🎵 音楽・香り'),
    h('div', { class: 'row small', style: 'gap:6px;align-items:center;flex-wrap:wrap' },
      h('span', {}, '音楽'), sel('amb-genre', mu.genres, 'genre'),
      h('button', { class: 'btn small', disabled: S.busy || mu.away || mu.on === pk.genre, onclick: () => send('/api/ambience/music', { genre: pk.genre }) }, mu.on ? '変える' : 'かける'),
      mu.on ? h('button', { class: 'btn small ghost', disabled: S.busy, onclick: () => send('/api/ambience/music', { genre: '' }) }, '止める') : '',
      h('span', { class: 'muted' }, mu.on ? `いま ${mu.label}${mu.paused ? '（映画の間は止まっている）' : ''}` : mu.away ? '家にいるときだけかけられます' : '')),
    h('div', { class: 'row small', style: 'gap:6px;align-items:center;flex-wrap:wrap;margin-top:6px' },
      h('span', {}, '香り'), sel('amb-scent', sc.scents, 'scent'), sel('amb-how', sc.hows, 'how', (x) => `${x.label}（手元 ${x.have}）`),
      h('button', { class: 'btn small', disabled: S.busy || !!sc.on || !(howNow.have > 0), onclick: () => send('/api/ambience/scent', { scent: pk.scent, how: pk.how }) }, '焚く'),
      sc.on ? h('button', { class: 'btn small ghost', disabled: S.busy, onclick: () => send('/api/ambience/scent', { scent: '' }) }, '消す') : '',
      h('span', { class: 'muted' }, sc.on ? `いま ${sc.label}の${sc.how === 'aroma' ? 'アロマ' : 'お香'}（あと${sc.left}分ほど）` : '')),
    h('label', { class: 'small', style: 'display:block;margin-top:6px' },
      h('input', { type: 'checkbox', checked: am.prompt, disabled: S.busy, onchange: (ev) => send('/api/ambience/prompt', { on: ev.target.checked }) }), ' 絵に部屋の雰囲気（スピーカー・お香の煙など）を足す'),
    h('p', { class: 'hint' }, '音楽は止めるまで流れ、その間もほかのことがふつうにできます（お金はかかりません）。出かけると止まり、映画を観ている間は鳴りません。お香は30〜40分、アロマは3〜4時間で自然に終わります（ドラッグストア・モール・商店街で買えます）。',
      h('br'), 'そばにいる相手は好みしだいで、機嫌がよくなったり、少し下がったりします（その日によって揺れます）。苦手だと言ってくることも、黙って我慢することもあります。夜中に流したままだと、寝ている同居相手の眠りが浅くなります。'));
}

async function openDiary() {
  const dlg = h('dialog', { class: 'modal', style: 'width:min(640px,94vw);height:auto;max-height:86vh;overflow:auto' });
  const close = () => { dlg.close(); dlg.remove(); };
  const draw = async () => {
    const r = await api('/api/diary');
    dlg.replaceChildren(h('div', { style: 'padding:16px' },
      h('h3', {}, '📓 日記', helpBtn('diary')),
      h('div', { class: 'row', style: 'justify-content:flex-end' },
        h('button', { class: 'btn primary', onclick: async (ev) => {
          ev.target.disabled = true;
          try { await api('/api/diary/write', {}); await draw(); } catch (e) { toast(e.message, 'err'); ev.target.disabled = false; }
        } }, (S.view.solo || {}).diary_today ? '今日の日記を書き直す' : '今日の日記をつける'),
        h('button', { class: 'btn', onclick: close }, '閉じる')),
      r.diary.length ? [...r.diary].reverse().map((d) => h('div', { class: 'diary-day' },
        h('div', { class: 'muted small' }, `${d.day}${d.src === 'llm' ? '（LLM）' : ''}`),
        h('div', { style: 'white-space:pre-wrap' }, d.text))) : h('p', { class: 'muted' }, 'まだ日記はありません。')));
  };
  document.body.append(dlg);
  dlg.showModal();
  await draw();
  refresh();
}

/* ---------------------------------------------------------------- 誰かと */
// そばにいる人とすること. 複数人いれば, 相手をプルダウンで選ぶ (いまは一人に向けた行動だけ)
async function setTarget(id) {
  if (S.busy || id === tid()) return;
  try { await api('/api/target', { id }); } catch (e) { toast(e.message, 'err'); }
  S.view.target = id;
  S.current = null; clearStage();
  await refresh();
}
function renderWith() {
  const t = T();
  if (!t) {           // 誰もそばにいない: 中身も空に
    $('#with-card').replaceChildren();
    for (const id of ['commands', 'dress', 'games', 'status', 'wmoney']) $('#tab-' + id).replaceChildren();
    return;
  }
  const comp = S.view.company || [];
  const sc = t.scene;
  const face = h('div', { class: 'who-face' });
  if (t.face) { face.style.backgroundImage = `url("${imgUrl(t.face)}")`; face.title = moodFace(t.params, sc); } else face.textContent = moodFace(t.params, sc);
  const pick = comp.length > 1
    ? h('select', { class: 'char-select', title: '誰に向けてするか（そばにいる人から）', onchange: (ev) => setTarget(ev.target.value) },
      comp.map((c) => h('option', { value: c.id, selected: c.id === t.character }, `${BOND_IC[c.stage] || ''} ${c.name}`)))
    : h('b', { class: 'who-name' }, t.name);
  $('#with-card').replaceChildren(h('div', { class: 'who' }, face,
    h('div', { class: 'who-body' },
      h('div', { class: 'row', style: 'gap:6px' }, pick, comp.length > 1 ? h('span', { class: 'muted small' }, `と（ほかに ${comp.filter((c) => c.id !== t.character).map((c) => c.name).join('・')}）`) : h('span', { class: 'muted small' }, 'と')),
      h('div', { class: 'who-scene' }, `${sc.label}${sc.location ? '（' + sc.location + '）' : ''}`,
        sc.source === 'override' ? h('span', { class: 'muted', id: 'ov-rest', style: 'margin-left:6px' }) : null),
      h('div', { class: 'tags' },
        h('span', { class: 'tag', style: 'background:#2b2540;color:#d9d0ff' }, moodFace(t.params, sc)),
        t.bond ? h('span', { class: 'tag bond', title: 'あなたとの間柄・いまどこで会っているか' }, `${BOND_IC[t.bond.stage] || ''}${t.bond.stage_label}・${t.bond.label}`) : '',
        t.dress && t.dress.wearing ? h('span', { class: 'tag dress' }, '👗' + t.dress.wearing) : '',
        t.life && t.life.hint ? h('span', { class: 'tag hint', title: '「何かあった？」で聞いてみよう' },
          t.life.hint_mood === 'good' ? '✨うれしそう' : '💭何かあったみたい') : '',
        ...seenTags(t).map((x) => h('span', { class: 'tag' }, x.label))))));
  if (t.trip) {             // 一緒に移動中 (行き・帰り): 一人の移動と同じ区間の表示. 着いたら現地で過ごす (デート)
    const tv = t.trip;
    $('#with-card').append(h('div', { class: 'pgroup trip-box', style: 'margin-top:6px;padding:6px 8px' },
      h('b', { class: 'small' }, `${HOW_ICON[tv.how] || '🚶'} 一緒に${tv.label}へ移動中（${tv.how_label}・あと${Math.max(1, Math.round(tv.remain / 60))}分）`),
      travelSteps(tv), h('div', { class: 'muted small' }, '移動中は、話す・手をつなぐ・写真などができます。そこでのこと（見て回る・食べるなど）は着いてから。')));
  }
  showSub(S.sub);
  renderCommands();
  renderDress();
  renderGames();
  const gw = (S.view.blocked || {}).game;
  if (gw && !(t.games || {}).current) {
    $('#tab-games').prepend(h('div', { class: 'blocked-note' }, `⏸ ${gw}`));
    $$('#tab-games button').forEach((b) => softDisable(b, gw));
  }
  renderStatus();
  renderWMoney();
}

function renderCommands() {
  const t = T();
  const box = $('#tab-commands');
  if (!t) { box.replaceChildren(); return; }
  const av = t.available;
  const cats = new Map();
  let hidden = 0;
  for (const a of S.boot.actions) {
    if (a.category === 'system' || !av[a.id] || isSoloAction(a) || isMoneyAction(a) || a.category === '連絡') continue;
    if (!av[a.id].ok && !S.showHidden) { hidden++; continue; }
    if (!cats.has(a.category)) cats.set(a.category, []);
    cats.get(a.category).push(a);
  }
  const out = [];
  const why = (S.view.blocked || {}).social;
  if (why) out.push(h('div', { class: 'blocked-note' }, `⏸ ${why}`));
  const intim = intimPanel();
  if (intim) { box.replaceChildren(intim); return; }      // 二人で過ごしている途中 (A90 段 2): ほかのコマンドは出さない (選ぶのは欄の中だけ)
  const face = facePanel();
  if (face) out.push(face);
  const dn = S.view.dine;
  if (dn && dn.with === (t.character || t.id)) out.push(dineCard(dn));
  const awayNow = !!AWAY[(S.view.presence || {}).mode] && !S.freeOn;   // 覆いにも食事中の欄が出るので二重にしない (S138)
  const mc = awayNow ? null : mealCard(S.view.meal_now);
  if (mc) out.push(mc);
  if (t.visit) out.push(visitCard(t.visit));
  if (t.stay && (t.stay.staying || t.stay.offered || t.stay.can_ask || t.stay.bath_offered)) out.push(stayCard(t.stay));
  if (t.aim) out.push(aimCard(t.aim));
  if (t.askhelp) out.push(askHelpCard(t.askhelp));
  if (t.shopgift) out.push(h('div', { class: 'cat' }, h('div', { class: 'cat-title' }, `${t.shopgift.label}で`),
    h('div', { class: 'cmds' }, h('button', { class: 'cmd', disabled: S.busy, title: 'この店で売っているものを、その場で買って渡します（払うのはあなた。いらなければ買う前に断られます）',
      onclick: () => shopGiftPicker(t) }, h('span', { class: 'ic' }, '🛍'), h('span', {}, `${t.name}に買ってあげる`)),
      h('button', { class: 'cmd', disabled: S.busy, title: 'この店で欲しいものがあるか聞きます（何もいらないと言われることもあります）',
        onclick: () => shopWantAsk(t) }, h('span', { class: 'ic' }, '💭'), h('span', {}, '欲しいものを聞く')))));
  for (const [cat, list] of cats) {
    // 話しかける (S56): 話したい・褒める・お礼・話題を振る などは「話しかける ▾」1 つにまとめる (会話の途中なら, 会話の中で振る)
    const talks = list.filter((a) => a.id === 'talk' || FACE_PITCH.has(a.id));
    const rest = list.filter((a) => !talks.includes(a));
    // 言ったことが最初のひとことになり, 相手が乗ればそのまま会話になる. 会話の途中は, 会話の欄の「こちらから振る」だけ (入口を 1 か所に)
    const talkOn = talks.length && !S.view.on_face;
    const talkBtn = talkOn ? h('button', { class: 'cmd' + (S.talkOpen ? ' on' : ''), onclick: () => { S.talkOpen = !S.talkOpen; renderCommands(); } },
      h('span', { class: 'ic' }, '💬'), h('span', {}, '話しかける'), h('small', { class: 'muted' }, S.talkOpen ? '▴' : '▾')) : null;
    if (!talkBtn && !rest.length) continue;
    out.push(h('div', { class: 'cat' },
      h('div', { class: 'cat-title' }, cat || 'その他'),
      h('div', { class: 'cmds' }, ...(talkBtn ? [talkBtn] : []), ...rest.map(cmdButton)),
      talkOn && S.talkOpen ? h('div', { class: 'cmds talk-sub' }, talks.map(cmdButton)) : null));
  }
  if (!cats.size) out.push(h('p', { class: 'muted' }, '今できることはなさそうだ…'));
  out.push(h('button', { class: 'cmds-hidden-toggle', onclick: () => { S.showHidden = !S.showHidden; renderCommands(); } },
    S.showHidden ? '▲ 今できないコマンドを隠す' : `▼ 今できないコマンドも表示 (${hidden})`));
  box.replaceChildren(...out);
}

// あなたが頼んだ手伝い (あなたの家): 始める / ひと休み / 切り上げる, 終わったら求められたお金 (払う・断る) かお礼を渡す
function askHelpCard(v) {
  const go = async (op, body, ask) => {
    if (S.busy || (ask && !confirm(ask))) return;
    S.busy = true;
    try { handleActResult(await api('/api/askhelp/' + op, withT(body || {}))); } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  const btn = (ic, label, fn, dis) => h('button', { class: 'cmd', disabled: S.busy || !!dis, onclick: fn }, h('span', { class: 'ic' }, ic), h('span', {}, label));
  const rn = v.running;
  const btns = [];
  if (v.ready) btns.push(btn('🤝', `${v.label}を手伝ってもらう`, () => go('start')));
  if (rn) {
    btns.push(btn('☕', 'ひと休みする', () => go('rest'), !rn.rest_left));
    btns.push(btn('✋', '手伝いを切り上げる', () => go('stop', {}, '手伝ってもらうのを切り上げますか？')));
  }
  if (v.ask_money) {
    btns.push(btn('💴', `${yen(v.ask_money)}払う`, () => go('pay', { yes: true })));
    btns.push(btn('🙅', '払わない', () => go('pay', { yes: false }, 'お金は払わない、と言いますか？')));
  }
  if (v.can_offer) btns.push(btn('💴', `お礼に${yen(v.offer_amount)}渡す`, () => go('offer')));
  return h('div', { class: 'cat' },
    h('div', { class: 'cat-title' }, '🏠 あなたの家で'),
    h('div', { class: 'muted small' }, rn ? `🤝 ${v.label}を手伝ってもらっている（あと${rn.remain >= 5400 ? `${Math.round(rn.remain / 1800) / 2}時間` : `${Math.max(1, Math.round(rn.remain / 60))}分`}ほど）`
      : v.ready ? `${v.label}を手伝いに来てくれました（${v.h}時間ほど）` : v.ask_money ? 'お礼にお金を求められています' : '手伝いは終わりました'),
    btns.length ? h('div', { class: 'cmds' }, btns) : '');
}

// お泊り: 夜に「泊まっていい？」(相手の家) /「泊まっていく？」(あなたの家). 相手から聞かれたら答える
function stayCard(s) {
  const go = async (path, body) => {
    if (S.busy) return;
    S.busy = true;
    try { handleActResult(await api(path, withT(body || {}))); } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  const guest = s.mode === 'guest';
  const btn = (ic, label, fn) => h('button', { class: 'cmd', disabled: S.busy, onclick: fn }, h('span', { class: 'ic' }, ic), h('span', {}, label));
  return h('div', { class: 'cat' },
    h('div', { class: 'cat-title' }, '🌙 お泊り'),
    s.staying ? h('div', { class: 'muted small' }, `${guest ? '泊まっていきます' : '泊めてもらいます'}。寝ても別れたことにはなりません（朝、何時までいるかは聞けば分かります）`) : '',
    s.offered ? h('div', { class: 'cmds' }, btn('🌙', guest ? '泊めてあげる' : '泊まっていく', () => go('/api/stay/answer', { yes: true })),
      btn('🚪', guest ? '今日は送っていく' : '今日は帰る', () => go('/api/stay/answer', { yes: false })))
      : s.can_ask ? h('div', { class: 'cmds' }, btn('🌙', guest ? '泊まりに誘う' : '泊まりたいと頼む', () => go('/api/stay/ask'))) : '',
    // お風呂 (相手の家に泊まっているとき): 勧められたら答える / 頼む
    s.bath_offered ? h('div', { class: 'cmds' }, btn('🛁', 'お風呂を借りる', () => go('/api/stay/bath_answer', { yes: true })),
      btn('⏳', 'あとにする', () => go('/api/stay/bath_answer', { yes: false })))
      : s.bath_can_ask ? h('div', { class: 'cmds' }, btn('🛁', 'お風呂を借りたいと頼む', () => go('/api/stay/bath'))) : '');
}

// いられる時間 (A71): 時間は画面に出さない. 聞けば答える (時刻・ぼかす・決めてない). 引き止めるはいつでも (応じるかは相手しだい). ボタンの名前は場面ごと (core/aim.py LABEL)
function aimCard(m) {
  const go = async (path) => {
    if (S.busy) return;
    S.busy = true;
    try { handleActResult(await api(path, withT({}))); } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  const btn = (ic, label, fn) => h('button', { class: 'cmd', disabled: S.busy, onclick: fn }, h('span', { class: 'ic' }, ic), h('span', {}, label));
  return h('div', { class: 'cat' },
    h('div', { class: 'cat-title' }, '🕰 時間'),
    h('div', { class: 'cmds' }, btn('🕰', m.ask_label || 'いつまでいられるか聞く', () => go('/api/aim/ask')),
      m.can_more ? btn('🫶', m.more_label || '引き止める', () => go('/api/aim/more')) : ''));
}

// 相手の家にいるとき: 頼まれごとの手伝い (始める / ひと休み / 切り上げる). お客の立場でできないコマンドは, 下の一覧で選べない
function visitCard(v) {
  const go = async (op, ask) => {
    if (S.busy || (ask && !confirm(ask))) return;
    S.busy = true;
    try { handleActResult(await api('/api/visit/' + op, withT({}))); } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  const hp = v.helping;
  const btns = [];
  const cr = v.care;
  if (cr) for (const it of cr.have) btns.push(h('button', { class: 'cmd', disabled: S.busy, onclick: async () => {
    if (S.busy) return;
    S.busy = true;
    try { handleActResult(await api('/api/visit/give', withT({ item: it.id }))); } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  } }, h('span', { class: 'ic' }, '🛍'), h('span', {}, `${it.name}を渡す`), it.wanted ? h('small', { class: 'muted' }, '頼まれた品') : null));
  const th = v.thanks;
  const thank = async (yes) => {
    if (S.busy) return;
    S.busy = true;
    try { handleActResult(await api('/api/visit/thanks', withT({ yes }))); } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  if (th) {
    btns.push(h('button', { class: 'cmd', disabled: S.busy, onclick: () => thank(true) },
      h('span', { class: 'ic' }, '💴'), h('span', {}, `受け取る（${yen(th.amt)}）`)));
    btns.push(h('button', { class: 'cmd', disabled: S.busy, onclick: () => thank(false) },
      h('span', { class: 'ic' }, '🙅'), h('span', {}, th.n ? 'それでも断る' : '断る')));
  }
  if (v.favor) btns.push(h('button', { class: 'cmd', disabled: S.busy, onclick: () => go('start') },
    h('span', { class: 'ic' }, '🤝'), h('span', {}, `${v.favor.label}を始める`), h('small', { class: 'muted' }, `${v.favor.h}時間ほど`)));
  if (hp) {
    btns.push(h('button', { class: 'cmd', disabled: S.busy || !hp.rest_left, why: hp.rest_left ? '' : 'もう十分休みました', title: hp.rest_left ? '' : 'もう十分休んだ', onclick: () => go('rest') },
      h('span', { class: 'ic' }, '☕'), h('span', {}, 'ひと休みする')));
    btns.push(h('button', { class: 'cmd', disabled: S.busy, onclick: () => go('stop', '手伝いを切り上げますか？（早すぎると、途中でやめたことになります）') },
      h('span', { class: 'ic' }, '✋'), h('span', {}, '手伝いを切り上げる')));
  }
  return h('div', { class: 'cat' },
    h('div', { class: 'cat-title' }, `🏠 ${v.name}の家で`),
    th ? h('div', { class: 'muted small' }, `💴 お礼に${yen(th.amt)}を差し出されています（受け取らずに帰ると、帰りぎわに渡されます）`) : '',
    cr ? h('div', { class: 'muted small' }, `🤒 看病に来ています。${cr.want.length ? `頼まれた品: ${cr.want.join('・')}。` : ''}${cr.nursed ? '' : '「看病する」で、少しでも楽にしてあげられます'}`) : '',
    hp ? h('div', { class: 'muted small' }, `🤝 ${hp.label}の最中（あと${hp.remain >= 5400 ? `${Math.round(hp.remain / 1800) / 2}時間` : `${Math.max(1, Math.round(hp.remain / 60))}分`}ほど）。話しかけるくらいなら、手を動かしながらできます`)
      : h('div', { class: 'muted small' }, 'お客として来ています。台所やお風呂を使うことなどはしません'),
    btns.length ? h('div', { class: 'cmds' }, btns) : '');
}

// 相手とのお金のやりとり: お小遣い・お金を借りる・高価なプレゼント, お出かけ代と生活費の取り決め, 借りているお金を返す
function renderWMoney() {
  const t = T();
  const box = $('#tab-wmoney');
  if (!t) { box.replaceChildren(); return; }
  const L = t.life || {};
  const Y = S.view.you || {};
  const policy = (key, opts) => h('select', { onchange: async (ev) => {
    try {
      const c = clone((await api('/api/character?id=' + encodeURIComponent(t.character))).character);
      c[key] = ev.target.value;
      await api('/api/character/save', { data: c }); await loadBoot(); await refresh();
    } catch (e) { toast(e.message, 'err'); }
  } }, opts.map(([k, l]) => h('option', { value: k, selected: L[key] === k }, l)));
  const acts = S.boot.actions.filter((a) => isMoneyAction(a) && t.available[a.id]);
  box.replaceChildren(
    h('div', { class: 'pgroup money-box' }, h('h4', {}, `${t.name}とのお金`),
      h('div', { class: 'money-row' }, h('span', {}, 'あなたの手元'), h('b', {}, yen(Y.my_money || 0))),
      h('div', { class: 'money-row' }, h('span', {}, 'お出かけ代'),
        policy('pay_policy', [['auto', 'おまかせ'], ['me', 'あなたが払う'], ['split', '割り勘'], ['her', 'おごってもらう']])),
      L.living ? h('div', { class: 'money-row', title: 'あなたの家の毎日の生活費と、月はじめの家賃・光熱費・通信費の分け方' }, h('span', {}, '生活費・家賃'),
        policy('living_policy', [['split', '折半'], ['me', 'あなたが払う'], ['her', `${t.name}が払う`]])) : '',
      L.owed ? h('div', { class: 'money-row' }, h('span', {}, `${t.name}に借りている`), h('b', { class: 'down' }, yen(L.owed)),
        h('button', { class: 'btn small', disabled: S.busy || !(Y.my_money > 0), onclick: () => repay(t.character, L.owed, t.name) }, '返す')) : '',
      h('p', { class: 'hint' }, `${t.name}の所持金は分かりません。困っているかどうかは、おねだりや会話からにじみます。`)),
    acts.length ? h('div', { class: 'cat' }, h('div', { class: 'cat-title' }, 'やりとり'),
      h('div', { class: 'cmds' }, acts.filter((a) => t.available[a.id].ok || S.showHidden).map(cmdButton))) : '');
}

/* ---------------------------------------------------------------- お願い tab (着替えて・ポーズを取って・見せて) */
// 一緒にいる店で「何か欲しい？」と聞く (言ってくれた品は, 買ってあげるの一覧に印が付く)
async function shopWantAsk(t) {
  if (S.busy) return;
  S.busy = true;
  try {
    const r = await api('/api/shop/want', { character: t.character });
    handleActResult(r);
    if (r.want) toast(`「${t.name}に買ってあげる」の一覧で、${r.want.name}に印が付きます`, 'ok');
  } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}

// 一緒にいる店で, その場で買って渡す (払うのはあなた. いらなければ買う前に断られる)
function shopGiftPicker(t) {
  const sg = t.shopgift;
  if (!sg) return;
  const money = (S.view.you || {}).my_money || 0;
  const dlg = h('dialog', { class: 'modal', style: 'width:min(480px,94vw);max-height:86vh;height:auto;overflow:auto' });
  const close = () => { dlg.close(); dlg.remove(); };
  const buy = async (it) => {
    if (S.busy) return;
    close();
    S.busy = true;
    try {
      const r = await api('/api/shop/gift', { item: it.id, character: t.character });
      handleActResult(r);
      if ((r.bought || {}).declined) toast(`${r.bought.name}は買わずに済みました（お金は使っていません）`, 'ok');
      if (r.tryon) toast(`「お願い」から、${r.tryon.name}をいま着てみてもらえるか聞けます`, 'ok');
    } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  const row = (it) => {
    const sel = it.variants ? colorDots(it.variants, draw) : null;
    const wanted = sg.want && (it.id === sg.want || (it.variants || []).some((v) => v.id === sg.want));
    return h('div', { class: 'row item-row', style: 'flex-wrap:wrap' },
      h('span', { style: 'flex:1;min-width:9em' }, `${it.icon} ${it.name}${boldMark(it.bold)}`,
        wanted ? h('span', { class: 'small', style: 'margin-left:6px;color:var(--accent,#c58)' }, '💭 欲しいと言っていた') : ''),
      sel || '',
      h('span', { class: 'muted small', style: 'margin:0 8px' }, yen(it.price)),
      h('button', { class: 'btn small primary', disabled: money < it.price,
        onclick: () => buy(sel ? it.variants.find((v) => v.id === sel.value) : it) }, '買って渡す'));
  };
  const draw = () => dlg.replaceChildren(h('div', { style: 'padding:16px' }, h('h3', {}, `${sg.label}で、${t.name}に買ってあげる`),
    h('p', { class: 'muted small' }, `あなたの手元 ${yen(money)}。受け取ってくれるかは相手しだいで、いらなければ買う前に断られます（お金は使いません）。色違いの服は色の丸から選んでください（相手が持っている色は出ません）。`),
    ...clothesTabs(groupVariants(sg.items), row, draw, 'shop-gift'),
    h('div', { class: 'row', style: 'justify-content:flex-end;margin-top:10px' }, h('button', { class: 'btn', onclick: close }, 'やめる'))));
  draw();
  document.body.append(dlg);
  dlg.showModal();
}

// 色違いの服 (S30): 品の一覧の variant_of で 1 行にまとめる ({..., id: variant_of, name: 元の名前, variants: [色ごとの品]})
const colorName = (c) => ((((S.boot || {}).outfits || {}).colors || {})[c] || {}).name || c || '';
const slotName = (sl) => ((((S.boot || {}).outfits || {}).slots || {})[sl]) || '';
function groupVariants(list) {
  const out = [], base = {};
  for (const it of list) {
    if (!it.variant_of) { out.push(it); continue; }
    let b = base[it.variant_of];
    if (!b) { b = base[it.variant_of] = Object.assign({}, it, { id: it.variant_of, name: it.base_name || it.name, variants: [] }); out.push(b); }
    b.variants.push(it);
  }
  return out;
}
// 色の見本 (S35). 色の丸 1 つ
const colorHex = (c) => ((((S.boot || {}).outfits || {}).colors || {})[c] || {}).hex || 'transparent';
const swatch = (c) => (c ? h('span', { class: 'swatch', style: `background:${colorHex(c)}`, title: colorName(c) }) : '');
// 色の丸から選ぶ (選んだ色は S.vColor に覚え, 描き直しても戻らない). 返す要素の .value が選んだ品の id
function colorDots(variants, onchange) {
  S.vColor = S.vColor || {};
  const key = variants[0].variant_of;
  const cur = variants.find((v) => v.id === S.vColor[key]) || variants[0];
  const box = h('span', { class: 'color-dots' }, variants.map((v) => h('button', {
    type: 'button', class: 'swatch' + (v.id === cur.id ? ' on' : ''), style: `background:${colorHex(v.color)}`, title: colorName(v.color),
    'aria-label': colorName(v.color), onclick: () => { S.vColor[key] = v.id; if (onchange) onchange(); } })),
    h('span', { class: 'small color-name' }, colorName(cur.color)));
  box.value = cur.id;
  return box;
}
// 服の売り場の区分のタブ (S35): 服 (kind = outfit) は区分ごと (一式はドレス類・コスプレ・一式に. S62) に分け, 選んだタブの品だけ並べる. ほかの品はそのまま
const SHOP_TABS = ['hat', 'top', 'onepiece', 'bottom', 'legwear', 'shoes', 'acc', 'lingerie', 'outer', 'dress', 'set', 'costume'];
const GROUP_NAME = { dress: 'ドレス類', costume: 'コスプレ' };
const setTab = (slot, group) => (!slot || slot === 'set' ? (GROUP_NAME[group] ? group : 'set') : slot);
const shopTab = (it) => (it.outer ? 'outer' : setTab(it.slot, it.ogroup));
const tabName = (k) => GROUP_NAME[k] || (k === 'set' ? '一式' : slotName(k) || k);
// 店の品のうち服は服の棚に, ほかは 1 行ずつ (S37)
function clothesTabs(list, rowFn, redraw, key = 'shop') {
  const cl = list.filter((it) => it.kind === 'outfit'), rest = list.filter((it) => it.kind !== 'outfit');
  return [...itemGroups(rest, rowFn, key, redraw), cl.length ? closet(key, cl, { tab: shopTab, detail: rowFn, redraw }) : ''];
}

/* ---------------------------------------------------------------- 服の棚 (S37) */
// 服を区分のタブ・名前・いまの季節・系統で絞ってタイルで並べ, 選んだ 1 着の操作 (detail) を下に出す. お願い・店・設定で共通.
// key: 絞り込みと選んだ服を覚える名前 (S.cz[key]. 描き直しても戻らない). list: 服 (店の品・持っている服・服の一覧).
// opts: tab(it) 区分のタブ / owned(it) 持っているか (渡すと「持っている服だけ」が出る) / ownDefault / detail(it) 選んだ服の操作 /
//       redraw 全体の描き直し / sub(it) タイルの下の行 / note(tab) タブの説明
const clothTab = (it) => (it.outer || it.kind === 'outer' || it.slot === 'outer' ? 'outer' : setTab(it.slot, it.ogroup || it.group));
function closet(key, list, opts = {}) {
  S.cz = S.cz || {};
  const O = (S.boot || {}).outfits || {};
  const st = S.cz[key] = S.cz[key] || { q: '', own: !!opts.ownDefault, season: false, style: '' };
  const tabOf = opts.tab || clothTab;
  const season = ((S.view || {}).outdoor || {}).season;
  const words = (it) => [it.base_name, it.name, it.pos].join(' ').toLowerCase();
  const pass = (it) => (!st.q || words(it).includes(st.q.toLowerCase()))
    && (!st.own || !opts.owned || opts.owned(it))
    && (!st.season || !season || !(it.seasons || []).length || it.seasons.includes(season))
    && (!st.style || (it.otags || it.tags || []).includes(st.style));
  const root = h('div', { class: 'closet' });
  const tabsBox = h('div', { class: 'slot-tabs' }), body = h('div');
  const chip = (on, label, fn) => h('button', { type: 'button', class: 'btn small' + (on ? ' primary' : ' ghost'), onclick: fn }, label);
  const filters = h('div', { class: 'cz-filters' });
  const drawFilters = () => filters.replaceChildren(
    h('input', { type: 'search', class: 'cz-q search-box', value: st.q, placeholder: '🔍 名前で探す', oninput: (ev) => { st.q = ev.target.value; paint(); } }),
    opts.owned ? chip(st.own, '持っている服だけ', () => { st.own = !st.own; drawFilters(); paint(); }) : '',
    season ? chip(st.season, `いまの季節（${(O.seasons || {})[season] || season}）`, () => { st.season = !st.season; drawFilters(); paint(); }) : '',
    h('select', { class: 'cz-style', onchange: (ev) => { st.style = ev.target.value; paint(); } },
      h('option', { value: '' }, '系統: すべて'),
      Object.entries(O.styles || {}).map(([k, l]) => h('option', { value: k, selected: st.style === k }, l))));
  const tile = (it, on) => {
    const vs = it.variants || [];
    const dots = vs.length ? [...vs.slice(0, 7).map((v) => swatch(v.color)), vs.length > 7 ? h('span', { class: 'muted' }, `+${vs.length - 7}`) : '']
      : it.color ? [swatch(it.color)] : [];
    const own = opts.owned && opts.owned(it);
    return h('button', { type: 'button', class: 'cz-tile' + (on ? ' on' : '') + (opts.owned && !own ? ' off' : ''),
      onclick: () => { st.sel = it.id; st.selRef = it; paint(); } },
      h('span', { class: 'cz-name' }, `${it.icon || '👕'} ${it.base_name || it.name}${boldMark(it.bold)}`),
      h('span', { class: 'cz-sub small' }, ...dots, own ? h('span', { class: 'cz-own' }, '持っている') : '', opts.sub ? h('span', { class: 'muted' }, opts.sub(it)) : ''));
  };
  const paint = () => {
    const shown = list.filter(pass);
    const tabs = SHOP_TABS.filter((k) => list.some((it) => tabOf(it) === k));
    const cur = tabs.includes(st.tab) ? st.tab : (tabs.find((k) => shown.some((it) => tabOf(it) === k)) || tabs[0]);
    st.tab = cur;
    tabsBox.replaceChildren(...tabs.map((k) => h('button', { type: 'button', class: 'btn small' + (k === cur ? ' primary' : ' ghost'),
      onclick: () => { st.tab = k; paint(); } }, `${tabName(k)} ${shown.filter((it) => tabOf(it) === k).length}`)));
    const rows = shown.filter((it) => tabOf(it) === cur);
    const sel = rows.find((it) => it === st.selRef) || rows.find((it) => it.id === st.sel) || rows[0];
    if (sel) { st.sel = sel.id; st.selRef = sel; }
    body.replaceChildren(
      opts.note && opts.note(cur) ? h('p', { class: 'muted small', style: 'margin:2px 0 6px' }, opts.note(cur)) : '',
      rows.length ? h('div', { class: 'cz-grid' }, rows.map((it) => tile(it, it === sel))) : h('p', { class: 'muted small' }, '当てはまる服がありません'),
      sel && opts.detail ? h('div', { class: 'cz-det' }, opts.detail(sel)) : '');
  };
  drawFilters();
  paint();
  root.append(filters, tabsBox, body);
  return root;
}

function renderDress() {
  const t = T();
  if (!t) { $('#tab-dress').replaceChildren(); return; }
  const d = t.dress;
  const own = (t.wardrobe || []).map((o) => Object.assign({}, o, { id: o.key || o.id }));
  const parts = own.filter((o) => o.kind !== 'outer' && o.slot && (o.slot !== 'set' || GROUP_NAME[o.group]));   // ドレス類・コスプレも組み合わせに入る (S62)
  const ty = t.tryon;
  $('#tab-dress').replaceChildren(
    ty ? h('div', { class: 'cat' }, h('div', { class: 'cat-title' }, '買ってあげたアウター'),
      h('div', { class: 'cmds' }, h('button', { class: 'cmd', disabled: S.busy, title: '聞けるのは一度だけ。その場で着てくれるかは、季節・気分・仲しだい',
        onclick: () => doAct('_tryon') }, h('span', { class: 'ic' }, ty.icon || '🧥'), h('span', {}, `${ty.name}、いま着てみて`)))) : '',
    // 外・遊びに来ているとき: 着てきた物・外で手に入れた物の着脱だけ (A59 段 2)
    d.wear ? h('div', { class: 'cat' }, h('div', { class: 'cat-title' }, '脱いで・着て（着てきた物と、外で手に入れた物）'),
      h('div', { class: 'cmds' },
        ...d.wear.off.map((x) => h('button', { class: 'cmd', disabled: S.busy, title: '寒いと嫌がることも',
          onclick: () => doAct('_wear', undefined, undefined, `off:${x.slot}`) }, h('span', { class: 'ic' }, WEAR_ICON[x.slot]), h('span', {}, `${x.name}を脱いで`))),
        ...d.wear.on.map((x) => h('button', { class: 'cmd', disabled: S.busy, title: x.none ? '持ってきていなければ着られない' : '暑いと嫌がることも',
          onclick: () => doAct('_wear', undefined, undefined, `on:${x.slot}${x.key ? `:${x.key}` : ''}`) },
          h('span', { class: 'ic' }, WEAR_ICON[x.slot]), h('span', {}, x.none ? '上着を着て' : `${x.name}を着て`))))) : '',
    h('div', { class: 'sect', style: 'margin-top:0' }, '👗 着替えて'),
    h('div', { class: 'dress-now' },
      h('div', {}, h('b', {}, 'いまの服 '), d.wearing || 'おまかせ（スケジュール通り）', d.outer ? `＋${d.outer}` : '', d.outer_hand ? h('span', { class: 'muted small' }, `（${d.outer_hand}は脱いで手に持っている）`) : '', d.self ? h('span', { class: 'muted small' }, '（本人が選んだ服）') : ''),
      d.current === 'coord' ? coordNow(t, d.coord) : '',
      h('div', {}, h('code', {}, d.outfit || '—')),
      d.fixed ? h('div', { class: 'muted small' }, '※ 今の場面は服装固定（就寝中など）なので、着せ替えは場面が変わってから反映されます') : '',
      !d.can ? h('div', { class: 'muted small' }, d.place_ok === false ? d.why : `今は着替えられません（${d.why}）`) : ''),
    d.place_ok === false ? '' : h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px' },
      h('button', { class: 'btn small' + (d.current === '' ? ' primary' : ''), disabled: !d.can || S.busy, title: 'スケジュール通りの服に戻す',
        onclick: () => doAct('_dress', '') }, '🔄 おまかせ')),
    own.length || d.place_ok === false ? '' : h('p', { class: 'muted small' }, '持っている服がありません。店で服を買って贈るか、設定 → キャラクター → 着せ替え で持たせられます。'),
    d.place_ok === false || !parts.length ? '' : coordComposer(t, d, parts),
    own.length ? closet('dress', own, { redraw: renderDress, detail: (o) => dressDetail(t, d, o),
      note: (k) => (k === 'outer' ? '出かけるとき、季節が合えば本人が羽織ります（こちらからは着せられません）' : '') }) : '',
    d.place_ok === false ? '' : h('p', { class: 'hint', style: 'margin-top:12px' }, t.dress_reset_on_sleep !== false
      ? '着替えてもらった服は、寝るとスケジュール通りの服に戻ります。' : '着替えてもらった服は「おまかせ」を選ぶまで続きます。'),
    ...poseSections(t),
  );
}

// コーデを組む (S30 → S37 → S62): プリセット (ドレス類・コスプレ) と部品を, 区分ごとの枠に入れて組み合わせ, 「この組み合わせで頼む」.
// 枠は空でも並べる (棚で選んだ服がどこに入ったか見える). 空の枠の「＋」で, 下の服の棚をその区分のタブにする.
// プリセット: ドレス類にはハット・ソックス・靴・アクセサリー・ランジェリー, コスプレにはアクセサリーだけ重ねられる (core/wardrobe.layer_ok と同じ).
// 重ねられない枠は灰色で理由を出し, そこへ服を入れるとプリセットと入れ替わる. コスプレは「テーマ + 装飾」: 装飾 (deco) は 1 つずつ外せる.
// 下書きは S.coordDraft (相手ごと. コーデの鍵: アクセサリーは acc・acc2・acc3) と S.coordOff (外した装飾).
// 下書きは, いま着ている服 (d.base: 頼んだ服か本人が選んだ服. 組み合わせで表せるとき) から始める. 着ている服が変われば始め直す
const ACC_KEYS = ['acc', 'acc2', 'acc3'];
const COORD_SLOTS = ['set', 'hat', 'top', 'onepiece', 'bottom', 'legwear', 'shoes', ...ACC_KEYS, 'lingerie'];
const COMPOSE_ROWS = ['set', 'hat', 'top', 'onepiece', 'bottom', 'legwear', 'shoes', 'acc', 'lingerie'];
const keySlot = (k) => (ACC_KEYS.includes(k) ? 'acc' : k);
const layerOk = (group, slot) => (group === 'dress' ? ['hat', 'legwear', 'shoes', 'acc', 'lingerie'].includes(slot) : group === 'costume' && slot === 'acc');
const ownItem = (t, key) => (t.wardrobe || []).find((x) => x.key === key) || {};
const ownGroup = (t, key) => ownItem(t, key).group || '';
const coordDraft = (t, d) => {
  S.coordDraft = S.coordDraft || {};
  S.coordOff = S.coordOff || {};
  S.coordBase = S.coordBase || {};
  const base = JSON.stringify([d.base || d.coord || {}, d.off || []]);
  if (!S.coordDraft[t.character] || S.coordBase[t.character] !== base) coordReset(t, d);
  return S.coordDraft[t.character];
};
function coordReset(t, d, empty) {
  S.coordDraft[t.character] = empty ? {} : Object.assign({}, d.base || d.coord || {});
  S.coordOff[t.character] = empty ? [] : [...(d.off || [])];
  S.coordBase[t.character] = JSON.stringify([d.base || d.coord || {}, d.off || []]);
}
// o.slot には鍵 (acc2 など) も来る (枠の ✕). アクセサリーは空いている鍵に入れ, 外したら acc から詰め直す
function coordPut(t, d, o, on) {
  const cd = coordDraft(t, d);
  const k = o.key || o.id;
  if (keySlot(o.slot) === 'acc') {
    let accs = ACC_KEYS.map((x) => cd[x]).filter(Boolean);
    if (!on) accs = accs.filter((x, i) => (ACC_KEYS.includes(o.slot) && !k ? ACC_KEYS[i] !== o.slot : x !== k));
    else if (!accs.includes(k) && accs.length < ACC_KEYS.length) accs.push(k);
    ACC_KEYS.forEach((x, i) => { if (accs[i]) cd[x] = accs[i]; else delete cd[x]; });
  } else if (!on) delete cd[o.slot];
  else if (o.slot === 'set') {
    cd.set = k;
    Object.keys(cd).forEach((x) => { if (x !== 'set' && !layerOk(o.group, keySlot(x))) delete cd[x]; });
  } else {
    cd[o.slot] = k;
    if (o.slot === 'onepiece') { delete cd.top; delete cd.bottom; }
    if (o.slot === 'top' || o.slot === 'bottom') delete cd.onepiece;
    if (cd.set && !layerOk(ownGroup(t, cd.set), o.slot)) delete cd.set;
  }
  if (!cd.set) S.coordOff[t.character] = [];
  if (o.slot === 'set' && on) S.coordOff[t.character] = [];
  renderDress();
}
// 組み合わせのプリセット (S62 段 2): その部品を枠に入れる (ドレス類・コスプレは外れる. ほかの枠はそのまま. あとは部品ごとに差し替えられる)
function presetPut(t, d, pr) {
  const cd = coordDraft(t, d);
  delete cd.set;
  S.coordOff[t.character] = [];
  Object.entries(pr.coord).forEach(([sl, k]) => {
    if (sl === 'acc') {
      const accs = ACC_KEYS.map((x) => cd[x]).filter((x) => x && x !== k);
      accs.unshift(k);
      ACC_KEYS.forEach((x, i) => { if (accs[i]) cd[x] = accs[i]; else delete cd[x]; });
      return;
    }
    cd[sl] = k;
    if (sl === 'onepiece') { delete cd.top; delete cd.bottom; }
    if (sl === 'top' || sl === 'bottom') delete cd.onepiece;
  });
  S.presetOpen = false;
  renderDress();
}
// 下書きの上下が欠けているときの注意 (頼むことはできる)
function coordGap(cd) {
  const has = (...ks) => ks.some((k) => cd[k]);
  return [has('top', 'onepiece', 'set') ? '' : '上を着ていない', has('bottom', 'onepiece', 'set') ? '' : '下をはいていない'].filter(Boolean);
}
// 枠が重ねられない理由 (無ければ '')
function coordBlock(t, cd, row) {
  const g = cd.set ? ownGroup(t, cd.set) : '';
  if (row !== 'set' && g && !layerOk(g, row)) return g === 'dress' ? 'ドレスで覆う' : 'コスプレには重ねない';
  if ((row === 'top' || row === 'bottom') && cd.onepiece) return 'ワンピースで覆う';
  return '';
}
// 空の枠の「＋」: 下の服の棚をその区分のタブにする
function closetTo(tab) {
  S.cz = S.cz || {};
  S.cz.dress = Object.assign(S.cz.dress || { q: '', own: false, season: false, style: '' }, { tab, sel: null, selRef: null });
  renderDress();
  const el = document.querySelector('#tab-dress .closet');
  if (el && el.scrollIntoView) el.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
}
const coordPick = (t, d) => Object.fromEntries(Object.entries(coordDraft(t, d)).filter(([, k]) => k && ownItem(t, k).key));
// 家の中でも靴を履いてもらう頼み (S68): 家にいて, 靴の欄に靴があるか一式に自分の靴があるときだけ. 応じるかは本人しだい
const coordShoes = (t, d) => { const cd = coordPick(t, d); return !!(d.place_ok && (cd.shoes || (cd.set && ownItem(t, cd.set).shoes))); };
const coordAsk = (t, d) => h('button', { class: 'btn small primary', disabled: !d.can || S.busy || !Object.keys(coordPick(t, d)).length,
  onclick: () => doAct('_dress', { coord: coordPick(t, d), off: S.coordOff[t.character] || [],
    shoes_in: coordShoes(t, d) && !!(S.shoesIn || {})[t.character] }) }, 'この組み合わせで頼む');
function coordComposer(t, d, parts) {
  const cd = coordDraft(t, d);
  const off = S.coordOff[t.character];
  const has = (sl) => parts.some((o) => keySlot(o.slot) === sl);
  const chip = (key, label) => {
    const o = ownItem(t, cd[key]);
    return h('span', { class: 'coord-chip' }, label ? h('span', { class: 'muted' }, label) : '', swatch(o.color), ' ', o.base_name || o.name || cd[key],
      h('button', { class: 'btn ghost small', title: '外す', style: 'padding:0 5px', onclick: () => coordPut(t, d, { slot: key }, false) }, '✕'));
  };
  const plus = (tab, label) => h('button', { type: 'button', class: 'btn ghost small', onclick: () => closetTo(tab) }, label);
  const rows = COMPOSE_ROWS.map((row) => {
    const why = coordBlock(t, cd, row);
    let body;
    if (row === 'set') {
      const o = ownItem(t, cd.set);
      const pres = d.presets || [];
      const adds = [pres.length ? h('button', { type: 'button', class: 'btn ghost small' + (S.presetOpen ? ' on' : ''), title: '部品の組み合わせのひな形。選ぶと部品が枠に入ります',
        onclick: () => { S.presetOpen = !S.presetOpen; renderDress(); } }, '＋ 組み合わせ') : '',
        ...['dress', 'costume'].filter((g) => parts.some((p) => p.slot === 'set' && p.group === g)).map((g) => plus(g, `＋ ${GROUP_NAME[g]}`))];
      body = [cd.set ? chip('set', GROUP_NAME[o.group] + ' ') : '', ...adds,
        S.presetOpen && pres.length ? h('div', { class: 'coord-deco' }, h('span', { class: 'muted small' }, '組み合わせ'),
          pres.map((pr) => h('button', { type: 'button', class: 'btn small', title: '部品を枠に入れる', onclick: () => presetPut(t, d, pr) }, `${pr.icon} ${pr.name}`))) : '',
        cd.set && (o.deco || []).length ? h('div', { class: 'coord-deco' }, h('span', { class: 'muted small' }, '装飾'),
          o.deco.map((x) => h('button', { type: 'button', class: 'btn small ' + (off.includes(x.pos) ? 'ghost deco-off' : ''), title: off.includes(x.pos) ? '付ける' : '外す',
            onclick: () => { S.coordOff[t.character] = off.includes(x.pos) ? off.filter((y) => y !== x.pos) : [...off, x.pos]; renderDress(); } }, x.name))) : ''];
      if (!cd.set && !adds.some(Boolean)) body = [h('span', { class: 'muted small' }, '持っていない')];
    } else if (why) body = [h('span', { class: 'muted small' }, `（${why}）`)];
    else if (row === 'acc') {
      const n = ACC_KEYS.filter((k) => cd[k]).length;
      body = [...ACC_KEYS.filter((k) => cd[k]).map((k) => chip(k)), n < ACC_KEYS.length ? (has('acc') ? plus('acc', '＋') : h('span', { class: 'muted small' }, '持っていない')) : ''];
    } else if (row === 'legwear' && !cd[row]) body = [h('span', { class: 'muted small', title: '家で全身が写るときは裸足で描きます' }, '裸足'), has(row) ? plus(row, '＋') : ''];
    else body = [cd[row] ? chip(row) : has(row) ? plus(row, '＋') : h('span', { class: 'muted small' }, '持っていない')];
    return h('div', { class: 'coord-row' + (why ? ' off' : '') }, h('span', { class: 'coord-lab muted small' }, row === 'set' ? 'プリセット' : slotName(row)), h('span', { class: 'coord-val' }, ...body));
  });
  const gap = Object.keys(cd).length ? coordGap(cd) : [];
  return h('div', { class: 'coord-pick', style: 'margin-top:10px' },
    h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px;align-items:center' },
      h('div', { class: 'sect', style: 'margin:0' }, '🧩 コーデを組む'),
      d.current === 'coord' ? h('span', { class: 'muted small' }, '（いまは組み合わせを着ている）') : '',
      h('span', { style: 'flex:1' }),
      h('button', { type: 'button', class: 'btn ghost small', title: 'いま着ている服に戻す', onclick: () => { coordReset(t, d); renderDress(); } }, 'いまの服から'),
      h('button', { type: 'button', class: 'btn ghost small', onclick: () => { coordReset(t, d, true); renderDress(); } }, '空にする')),
    !Object.keys(d.base || {}).length && d.wearing ? h('div', { class: 'muted small' }, `いまの服（${d.wearing}）は組み合わせに入れられないので、空から組みます`) : '',
    h('div', { class: 'coord-slots' }, rows),
    gap.length ? h('div', { class: 'small coord-gap' }, `※ ${gap.join('・')}組み合わせです`) : '',
    h('div', { class: 'row', style: 'margin-top:4px;flex-wrap:wrap' },
      coordAsk(t, d),
      coordShoes(t, d) ? h('label', { class: 'small', style: 'margin-left:8px', title: '頼まなければ、家の中では靴を脱いでいます。履いてくれるかは本人しだい（寝る・お風呂・出かける・着替えで脱ぎます）' },
        h('input', { type: 'checkbox', checked: !!(S.shoesIn || {})[t.character],
          onchange: (e) => { S.shoesIn = Object.assign(S.shoesIn || {}, { [t.character]: e.target.checked }); } }), ' 家でも靴を履いてもらう') : '',
      h('span', { class: 'muted small', style: 'margin-left:8px' }, (d.shoes_in ? 'いまは家の中でも靴を履いている。' : '') + '靴は外にいるときだけ（家の中ではソックス・タイツか裸足。頼めば家でも）、ランジェリーは上に何も着ていないときだけ絵に出ます')));
}
// 服の棚で選んだ服の操作 (お願い): 部品・ドレス類・コスプレはコーデに入れる・外す. 一式 (組み合わせられない服) は着てもらう. アウターは見るだけ
function dressDetail(t, d, o) {
  const tip = (o.when ? '条件: ' + o.when + ' / ' : '') + (o.bold ? `大胆さ ${o.bold}（着てくれるかは仲・気分・性格しだい）` : '');
  const head = h('div', { class: 'row', style: 'flex-wrap:wrap;gap:4px 8px' }, h('b', {}, `${o.icon || '👕'} ${o.base_name || o.name}${boldMark(o.bold)}`),
    swatch(o.color), o.color ? h('span', { class: 'muted small' }, colorName(o.color)) : '',
    h('span', { class: 'muted small' }, (OWNED_FROM[o.owned_from] || '') + (o.owned_from === 'self' ? OWNED_WHY[o.owned_why] || '' : '')));
  if (o.kind === 'outer') return [head];
  const isSet = (o.slot || 'set') === 'set';
  const tipRow = tip ? h('span', { class: 'muted small' }, tip) : '';
  if (isSet && !GROUP_NAME[o.group]) {
    return [head, h('div', { class: 'row', style: 'margin-top:6px;flex-wrap:wrap;gap:6px' },
      h('button', { class: 'btn small primary', disabled: !d.can || !d.items[o.id] || S.busy, title: tip || o.pos || '', onclick: () => doAct('_dress', o.id) },
        d.current === o.id ? 'いま着ている' : 'これを着てもらう'), tipRow),
      h('div', { class: 'muted small' }, '一式はほかの服と組み合わせられません')];
  }
  if (d.place_ok === false) return [head, h('div', { class: 'muted small', style: 'margin-top:6px' }, d.why), tipRow];   // 組み合わせの欄が出ない場所: 入れるボタンも出さない
  const cd = coordDraft(t, d);
  const acc = o.slot === 'acc', accs = ACC_KEYS.map((x) => cd[x]).filter(Boolean);
  const inIt = acc ? accs.includes(o.key) : cd[o.slot] === o.key;
  const full = acc && !inIt && accs.length >= ACC_KEYS.length;
  const sg = cd.set && !isSet ? ownGroup(t, cd.set) : '';
  const swap = sg && !layerOk(sg, o.slot);                 // プリセットに重ねられない部品: 入れると入れ替わる
  const label = inIt ? 'コーデから外す' : full ? 'アクセサリーは 3 つまで' : swap ? `コーデの${GROUP_NAME[sg]}と入れ替える`
    : isSet && cd.set ? `コーデのプリセットをこれに替える`
    : (!acc && !isSet && cd[o.slot] ? `コーデの${slotName(o.slot)}をこれに替える` : 'コーデに入れる');
  return [head, h('div', { class: 'row', style: 'margin-top:6px;flex-wrap:wrap;gap:6px' },
    h('button', { class: 'btn small' + (inIt ? '' : ' primary'), disabled: S.busy || full, onclick: () => coordPut(t, d, o, !inIt) }, label),
    inIt ? coordAsk(t, d) : '', tipRow),
    inIt ? h('div', { class: 'muted small' }, '上の「🧩 コーデを組む」に入っています') : '',
    isSet && (o.deco || []).length ? h('div', { class: 'muted small' }, `装飾: ${o.deco.map((x) => x.name).join('・')}（コーデを組むで 1 つずつ外せます）`) : ''];
}

// いま着ている組み合わせを, 区分の順に色の見本つきで (S35)
function coordNow(t, coord) {
  const own = t.wardrobe || [];
  const rows = COORD_SLOTS.filter((sl) => coord[sl]).map((sl) => {
    const o = own.find((x) => x.key === coord[sl]) || {};
    return h('span', { class: 'coord-chip' }, h('span', { class: 'muted' }, sl === 'set' ? GROUP_NAME[o.group] || '一式' : slotName(keySlot(sl))), ' ', swatch(o.color), ' ', o.base_name || o.name || coord[sl]);
  });
  return rows.length ? h('div', { class: 'coord-now' }, rows) : '';
}
// ポーズを取って / 見せて (大人のキャラだけ. 断られることもある. 頼んだものは相手が好みとして覚える)
function poseSections(t) {
  const ps = t.posing;
  if (!ps) return [];
  if (!ps.can) return [h('div', { class: 'sect' }, '📸 ポーズ・見せて'), h('p', { class: 'muted small' }, ps.why)];
  // 部位ごとに 1 つずつ選んで (姿勢・手. 見せてはそれに見せるもの), 「これで頼む」. 合わないものは押せない (S44)
  if (!S.poseSel || S.poseSel.cid !== t.character) S.poseSel = { cid: t.character, pose: {}, show: {} };
  const byId = Object.fromEntries(ps.items.map((o) => [o.id, o]));
  const SLOT_ROWS = { pose: [['hand', '手'], ['body', '姿勢'], ['whole', 'そのほか（組み合わせない）']], show: [['show', '見せるもの'], ['body', '姿勢（添えなくてもよい）'], ['hand', '手（添えなくてもよい）']] };
  const fits = (sel, o) => {               // いまの選びに o を入れて合うか
    const next = { ...sel, [o.slot]: o.id };
    if (o.slot === 'whole') return true;
    if (next.whole) delete next.whole;
    const b = byId[next.body], hd = byId[next.hand], sh = byId[next.show];
    if (b && hd && !hd.with.includes(b.group)) return false;
    if (b && sh && !sh.with.includes(b.group)) return false;
    if (sh && hd && !sh.hand_ok) return false;
    return true;
  };
  return [['pose', '_pose', '📸 ポーズを取って'], ['show', '_show', '👀 見せて']].map(([typ, aid, title]) => {
    const sel = S.poseSel[typ];
    Object.keys(sel).forEach((k) => { if (!byId[sel[k]]) delete sel[k]; });
    const picked = ['show', 'body', 'hand', 'whole'].map((k) => byId[sel[k]]).filter(Boolean);
    const rows = SLOT_ROWS[typ].filter(([slot]) => typ === 'pose' || slot === 'show' || sel.show).map(([slot, label]) => {
      const items = ps.items.filter((o) => o.type === typ ? o.slot === slot : (typ === 'show' && o.type === 'pose' && o.slot === slot));
      if (!items.length) return '';
      return h('div', {}, h('div', { class: 'muted small' }, label), h('div', { class: 'outfits' }, items.map((o) => {
        const on = sel[slot] === o.id;
        const ok = o.here && (on || fits(sel, o)) && !(typ === 'show' && slot === 'hand' && !(byId[sel.show] || {}).hand_ok);
        const why = !o.here ? '外では頼めません' : ok ? '' : 'いま選んでいるものとは組み合わせられません';
        return h('button', {
          class: 'outfit' + (on ? ' on' : ''), disabled: S.busy || !ok, why, title: why || (o.bold ? `大胆さ ${o.bold}` : '') + (o.silly ? ` 照れくささ ${o.silly}` : '') || o.pos,
          onclick: () => {
            if (on) delete sel[slot];
            else {
              sel[slot] = o.id;
              if (slot === 'whole') { delete sel.body; delete sel.hand; } else delete sel.whole;
              if (slot === 'show') ['body', 'hand'].forEach((k) => { if (sel[k] && !fits({ show: o.id }, byId[sel[k]])) delete sel[k]; });
            }
            renderDress();
          } }, h('span', { class: 'ic' }, o.icon || '📸'), h('span', {}, o.name + boldMark(o.bold) + (o.silly ? ' 😳' : '')));
      })));
    });
    const ready = typ === 'show' ? !!sel.show : picked.length > 0;
    const ids = picked.map((o) => o.id);
    let foot = '';
    if (ready) {
      const vals = picked.map((o) => o.bold).filter((v) => v > 0);
      const pb = vals.length ? Math.max(...vals) + 0.5 * (vals.reduce((a, b) => a + b, 0) - Math.max(...vals)) : 0;
      const cb = ps.clothes_bold || 0;
      const tot = pb > 0 && cb > 0 ? Math.max(pb, cb) + 0.5 * Math.min(pb, cb) : pb;
      const name = picked.map((o) => o.name).join('・');
      foot = h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px 10px;margin-top:6px' },
        h('span', {}, `${name}${tot ? `（大胆さ ${Math.round(tot * 10) / 10}${pb > 0 && cb > 0 ? '・服も込み' : ''}）` : ''}`),
        h('button', { class: 'btn', disabled: S.busy, onclick: () => doPose(aid, ids) }, 'これで頼む'),
        h('button', { class: 'btn ghost', onclick: () => { S.poseSel[typ] = {}; renderDress(); } }, '選び直す'));
    }
    return h('div', {}, h('div', { class: 'sect' }, title), ...rows, foot);
  });
}
async function doPose(aid, ids) {
  if (S.busy) return;
  S.busy = true;
  try { handleActResult(await api('/api/act', withT({ action: aid, poses: ids }))); }
  catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}

/* ---------------------------------------------------------------- games tab */
// ミニゲームの画面 (renderGames など) は static/minigames.js (単独版 minigame_lab と同じもの)

async function gameAct(path, body) {
  if (S.busy) return;
  if (S.freeOn) {                  // フリー卓: 同じ操作を /api/free/ へ. 途中でやめるのはラス扱い
    const fc = (S.view.free || {}).current;
    if (path === '/api/game/quit' && fc && !(fc.mj4 || {}).over && !confirm('途中で抜けると、ラス（4 位）扱いで精算します。抜けますか？')) return;
    path = path.replace('/api/game/', '/api/free/');
    if (path === '/api/free/move') {          // 打つ・鳴く: 返事の卓をすぐ描く. 全体の取り直しは待たない (決着したときだけ)
      S.busy = true;
      renderGames();
      let r = null;
      try { r = await api(path, body); } catch (e) { toast(e.message, 'err'); S.mj4Pend = null; }
      S.busy = false;
      if (r && r.free) { S.view.free = r.free; S.freeAt = Date.now(); }
      if (!r || r.ended || !(S.view.free || {}).current) { await refresh(); return; }
      renderGames();
      return;
    }
  }
  S.busy = true;
  renderGames();
  try {
    const r = await api(path, withT(body));
    S.gameHint = r.hint || null;
    S.gameResult = r.ended === 'win' ? '🎉 あなたの勝ち！' : r.ended === 'lose' ? '😵 あなたの負け…' : r.ended === 'draw' ? '引き分け' :
      r.unit ? `この勝負は${r.unit.result === 'win' ? 'あなたの勝ち' : r.unit.result === 'lose' ? 'あなたの負け' : '引き分け'}（${r.unit.me} - ${r.unit.her}）` : r.accepted === false ? '断られてしまった…（券は手元に残る）' : r.refused ? '断られてしまった…' : null;
    if (r.entry) handleActResult(r);
  } catch (e) {
    S.mj4Pend = null;                 // 押した牌 (返事を待たずに川へ出した) を手に戻す
    toast(e.message, 'err');
  } finally {
    S.busy = false;
    await refresh();
  }
}

const WEAR_ICON = { outer: '🧥', hat: '👒', acc: '💍' };
async function doAct(aid, outfit, place, pick) {
  if (S.busy) return;
  S.busy = true;
  renderCommands();
  try {
    const mv = outfit === undefined && ((T() || {}).available || {})[aid];
    if (mv && mv.move_on) {             // 一緒にお出かけ中: 移動のコマンドで, 一緒に次の場所へ (応じるかは相手しだい)
      const r = await api('/api/outing/move', { aid, to: place || undefined });
      handleActResult(r);
      if (r.refused) toast(`${(T() || {}).name || ''}は乗り気でないようだ`, 'err');
      return;
    }
    const r = outfit === undefined ? await api('/api/act', withT(Object.assign({ action: aid }, place ? { place } : {}, pick ? { pick } : {}))) : await api('/api/dress', withT({ outfit }));
    handleActResult(r);
  } catch (e) {
    toast(e.message, 'err');
  } finally {
    S.busy = false;
    await refresh();
  }
}

// 舞台 (メインの画面) に出してよい記録か: 一人の記録・誰もそばにいないとき・そばにいない人の記録は出さない
function onStage(e) {
  if (e.mine || !e.who && !tid()) return false;
  return !e.who || e.who === tid() || (S.view.company || []).some((c) => c.id === e.who);
}

function handleActResult(r) {
  if (r.llm_error) toast('LLM 失敗のため定型文を使用: ' + r.llm_error, 'err');
  if (r.encounter) toast(r.encounter.text, 'ok');
  if (r.solo) toast(r.solo.text, 'ok');
  if (r.work_note) toast(r.work_note, 'err');
  if (!r.entry) return;
  S.lastDeltas = r.entry.deltas || {};
  if (r.job) trackJob(r.job);
  // 一人のとき (誰もそばにいない) はステージに何も出さない: 結果は知らせとログで
  if (!onStage(r.entry)) {
    if (r.entry.text && !r.solo) toast(r.entry.text.replace(/\n.*/s, ''), r.missed ? 'err' : 'ok');
    return;
  }
  showEntry(r.entry, true);
  if (r.face && S.view) { S.view.on_face = r.face; FACE.entry = r.face.entry; FACE.beat = r.face.beat && r.face.beat.id; redrawFace(); }   // 話が続く (A23 段 4)
}

/* ---------------------------------------------------------------- stage */
function setImage(rel) {
  const img = $('#stage-img');
  $('#stage-empty').hidden = !!rel || !!img.dataset.rel;
  if (!rel || img.dataset.rel === rel) return;
  const pre = new Image();
  pre.onload = () => {
    img.classList.remove('show');
    setTimeout(() => {
      img.src = pre.src;
      img.dataset.rel = rel;
      img.classList.add('show');
      $('#stage-bg').style.backgroundImage = `url("${pre.src}")`;
      $('#stage-empty').hidden = true;
    }, img.src ? 180 : 0);
  };
  pre.src = imgUrl(rel);
}

/* ---- 会話欄の表示設定 (ブラウザごとに保存) */
const UI_KEY = 'kurashi.ui';
const UI_DEFAULT = { pos: 'bottom', alpha: 0.82, font: 17, compact: false, autoHide: 0, deltas: true, stats: 'exact', showApart: false, callSound: true,
  callRemind: true, vibrate: true, browserNotify: false, tellNear: true };
S.ui = (() => {
  try { return Object.assign({}, UI_DEFAULT, JSON.parse(localStorage.getItem(UI_KEY) || '{}')); } catch (e) { return Object.assign({}, UI_DEFAULT); }
})();
// 見えないはずのものの見え方 (相手の値・タグ・値の増減・離れている相手の様子) は, 端末ごとでなくセーブに (settings.view).
// 以前はブラウザごとで, PC で隠していてもスマホは既定の「正確な数値」のまま「べた惚れ」や値の増減が出ていた (12/18)
const UI_SHARED = { stats: ['exact', 'look', 'hidden'], deltas: [true, false], showApart: [true, false] };     // 右ほど隠す
function syncUiShared() {
  const sv = (S.boot.settings || {}).view || {};
  if (sv.set) { for (const k of Object.keys(UI_SHARED)) if (k in sv) S.ui[k] = sv[k]; return; }
  // まだ設定の画面で選んでいない: この端末に残っている値とセーブの値のうち, 隠す側を取る (どの端末から先に開いても見えすぎない)
  let mine = {};
  try { mine = JSON.parse(localStorage.getItem(UI_KEY) || '{}'); } catch (e) { /* 読めなければセーブの値だけ */ }
  const out = {};
  for (const [k, r] of Object.entries(UI_SHARED)) {
    const c = [sv[k], mine[k]].filter((x) => r.includes(x));
    if (!c.length) continue;
    out[k] = S.ui[k] = c.reduce((a, b) => (r.indexOf(b) > r.indexOf(a) ? b : a));
  }
  if (Object.keys(out).some((k) => sv[k] !== out[k])) shareUi(out);
}
function shareUi(view) {
  if (!S.uiLive) { S.uiPending = view; return; }      // 画面を取る前の書き込みは断られる (409): 取ったあとで (init)
  S.uiPending = null;
  api('/api/settings', { settings: { view } }).then((r) => { S.boot.settings = r.settings; }).catch((e) => toast(e.message, 'err'));
}
function uiLive() { S.uiLive = true; if (S.uiPending) shareUi(S.uiPending); }
function saveUi() {
  try { localStorage.setItem(UI_KEY, JSON.stringify(S.ui)); } catch (e) { /* 保存できなくても表示はできる */ }
  applyUi();
  if (S.view) { renderStatus(); renderCommands(); }
}
function applyUi() {
  const st = $('#stage');
  st.classList.toggle('dlg-top', S.ui.pos === 'top' && !S.gaming);
  st.classList.toggle('dlg-below', S.ui.pos === 'below' || !!S.gaming);    // ゲーム中の右の欄は, 絵の下に会話欄
  st.classList.toggle('dlg-compact', !!S.ui.compact);
  st.style.setProperty('--dlg-alpha', S.ui.alpha);
  st.style.setProperty('--dlg-font', S.ui.font + 'px');
  fitDialogueSpace();
}
function fitDialogueSpace() {   // 「画像の下に分ける」とき, 会話欄の高さぶん画像を縮める
  $('#stage').style.setProperty('--dlg-space', ($('#dialogue').offsetHeight + 20) + 'px');
}
function setDlgHidden(v) {
  S.dlgHidden = v;
  $('#stage').classList.toggle('dlg-hidden', v);
  $('#btn-dlg').classList.toggle('off', v);
  clearTimeout(S.dlgTimer);
}
function scheduleAutoHide(ms) {
  clearTimeout(S.dlgTimer);
  if (S.ui.autoHide > 0) S.dlgTimer = setTimeout(() => setDlgHidden(true), ms + S.ui.autoHide * 1000);
}

function setDialogue(text, animate, name) {
  const dlg = $('#dialogue');
  setDlgHidden(false);                 // 新しいセリフが来たら出す
  scheduleAutoHide(animate ? [...text].length * 28 : 0);
  const narr = text.startsWith('（') || text.startsWith('(');
  dlg.classList.toggle('narr', narr);
  dlg.classList.toggle('phone', text.startsWith('📱'));
  $('#nameplate').textContent = narr ? 'ナレーション' : (name || (T() || {}).name || '');
  const el = $('#dtext');
  if (S.typing) { clearInterval(S.typing); S.typing = null; }
  if (!animate) { el.textContent = text; return; }
  let i = 0;
  const chars = [...text];
  el.replaceChildren('', h('span', { class: 'caret' }));
  S.typing = setInterval(() => {
    i++;
    if (!el.firstChild) { clearInterval(S.typing); S.typing = null; return; }     // 途中でステージを片付けた
    el.firstChild.textContent = chars.slice(0, i).join('');
    if (i >= chars.length) { clearInterval(S.typing); S.typing = null; el.textContent = text; }
  }, 28);
  S.typingText = text;
}

function showEntry(e, animate) {
  if (!T()) { if (e.image) openLightbox(e, { path: e.image, seed: e.seed, pos: e.pos, neg: e.neg, t: e.t }); return; }   // 一人のときはステージを使わない
  S.current = e; S.currentAt = Date.now();
  setDialogue(e.text || `（${e.action_name}）`, animate, e.who_name || cname(e.who));
  $('#dtime').textContent = `${fmtTime(e.t)}・${e.icon || ''}${e.action_name}${e.text_src === 'llm' ? '・LLM' : ''}`
    + (e.reused ? `・既存${e.same_prompt || ''}枚から表示${e.job ? '（新規生成中）' : e.busy_skip ? '（生成中のため新規生成なし）' : ''}` : '');
  // 相手の値の変化 (好感度 +3 など) は, 正確な数値の設定のときだけ. お金・スキルはあなたのものなので出す
  $('#deltas').replaceChildren(...Object.entries(S.ui.deltas === false || !seesExact() ? {} : (e.deltas || {})).map(([k, v]) => {
    const p = S.boot.params.find((x) => x.id === k) || {};
    const cls = p.neutral ? '' : ((v > 0) !== !!p.invert ? 'up' : 'down');
    return h('span', { class: 'delta ' + cls }, `${pname(k)} ${v > 0 ? '+' : ''}${v}`);
  }), ...Object.entries(e.money || {}).map(([k, v]) => h('span', { class: 'delta money ' + (v > 0 ? 'up' : 'down') },
    `${k === 'p' ? 'あなた' : e.who_name || cname(e.who)} ${v > 0 ? '+' : ''}${yen(v)}`)),
  ...Object.entries(e.skill || {}).map(([k, v]) => h('span', { class: 'delta skill up' }, `${SKILL_NAME[k] || k}スキル +${v}`)));
  if (e.image) setImage(e.image);
  else if (!$('#stage-img').dataset.rel) $('#stage-empty').hidden = false;
  $$('.log-item').forEach((x) => x.classList.toggle('cur', x.dataset.id === e.id));
  if (!$('#prompt-drawer').hidden) {
    // 層を直している途中なら, 新しい記録が出ても差し替えない (書き換えが消えないように)
    if (dirtyParts().length && S.pdEntry && S.pdEntry.id !== e.id) $('#pd-src').textContent = `${S.pdEntry ? fmtTime(S.pdEntry.t) + ' ' + S.pdEntry.action_name : ''}（新しい記録が出ました。直している途中なので切り替えていません）`;
    else if (!S.pdPin && (!S.pdEntry || S.pdEntry.id !== e.id)) fillPromptDrawer(e);      // ギャラリーから開いたものは差し替えない
  }
}

/* ---------------------------------------------------------------- jobs */
function trackJob(jid) {
  S.jobs.set(jid, { id: jid, status: 'queued' });
  updateGenBadge();
  if (!S.jobTimer) S.jobTimer = setInterval(pollJobs, 1000);
}

async function pollJobs() {
  if (S.polling) return;   // 応答が遅いときに問い合わせを重ねない
  S.polling = true;
  try { await pollJobsOnce(); } finally { S.polling = false; }
}

async function pollJobsOnce() {
  for (const [jid] of S.jobs) {
    let j;
    try {
      j = await api('/api/job?id=' + jid);
      S.pollError = null;
    } catch (e) {
      S.pollError = e.message;   // サーバ応答なしをバッジに出す
      continue;
    }
    S.jobs.set(jid, j);
    if (j.kind === 'trial') trialProgress(j);
    if (j.status === 'done') {
      S.jobs.delete(jid);
      if (j.kind && j.kind !== 'entry') { /* 顔のアイコン・人のアイコン・服のサンプル: ステージの画像は変えない */ }
      else if (j.shown === false) { /* 既存の画像を出したうえで裏で描いた分: 切り替えない (設定「裏で描いた画像に切り替える」) */ }
      else if (S.current && S.current.id === j.entry) { S.current.image = j.image; setImage(j.image); }
      else {
        // 新しい記録の絵だけ差し替える. ただし離れている人の記録 (デート中に別の人から届いた自撮り・写メ など) は舞台に出さない
        // いま出している記録に絵が無い (見せてくれたポーズへの感想の返事など) なら, あいだに絵のある記録が無いかぎり直前の絵の続きとして出す
        const le = S.view.log.find((x) => x.id === j.entry);
        const follows = (c) => !c.image && !c.job && c.t > le.t
          && !S.view.log.some((x) => x.id !== le.id && x.t > le.t && x.t <= c.t && onStage(x) && (x.image || x.job));
        if (le && onStage(le) && (!S.current || S.current.t <= le.t || follows(S.current))) setImage(j.image);
      }
      // 同じ記録の絵を描き直した: 開いている拡大表示とトークの写メも新しい絵に (12/07「メッセージ上の画像置き換わってない」)
      if (S.lb && S.lb.e.id === j.entry && $('#lightbox').open) {
        openLightbox(S.lb.e, { path: j.image, seed: j.seed, pos: j.pos, neg: j.neg, t: Date.now() / 1000 }, S.lb.opt);
      }
      if (S.chatDlg && S.chatDlg.open && j.entry) drawChat(true);
      refresh();
    } else if (['error', 'unknown', 'cancelled'].includes(j.status)) {
      S.jobs.delete(jid);
      if (j.status !== 'cancelled' && j.error) { S.lastError = j.error; toast('画像生成エラー: ' + j.error, 'err'); }
      refresh();
    }
  }
  if (!S.jobs.size) { clearInterval(S.jobTimer); S.jobTimer = null; }
  updateGenBadge();
}

const secs = (s) => (s >= 60 ? `${Math.floor(s / 60)}分${Math.round(s % 60)}秒` : `${Math.round(s)}秒`);

function jobText(j) {
  if (j.status === 'queued') return j.stage_label ? `${j.stage_label}（${j.ahead ? `先に${j.ahead}件・` : ''}${secs(j.waited || 0)}）` : '受付中…';
  const pos = j.stage === 'comfy_queued' && j.queue_pos ? ` ${j.queue_pos}番目` : '';
  return `${j.stage_label || '処理中'}${pos} ${secs(j.stage_elapsed || 0)}`;
}

function updateGenBadge() {
  const b = $('#gen-badge');
  b.onclick = () => openJobs();
  const jobs = [...S.jobs.values()];
  if (S.pollError && jobs.length) {
    b.className = 'gen-badge err';
    b.replaceChildren('⚠ サーバ応答なし');
    b.title = S.pollError;
    return;
  }
  if (!jobs.length) {
    b.className = S.lastError ? 'gen-badge err' : 'gen-badge idle';
    b.replaceChildren(S.lastError ? '⚠ 生成失敗（詳細）' : '🖼 生成ジョブ');
    b.title = S.lastError || 'クリックで生成ジョブの詳細';
    return;
  }
  b.className = 'gen-badge'; b.title = 'クリックで詳細';
  const run = jobs.find((j) => j.status === 'running') || jobs[0];
  b.replaceChildren(h('span', { class: 'spin' }), jobText(run) + (jobs.length > 1 ? `（全${jobs.length}件）` : ''));
}

/* ---------------------------------------------------------------- jobs panel */
const JOB_ST = { queued: '待ち', running: '処理中', done: '完了', error: '失敗', cancelled: '取消', unknown: '不明' };

async function openJobs() {
  S.lastError = null;
  $('#jobs-panel').hidden = false;
  $('#prompt-drawer').hidden = true;
  await renderJobs();
  clearInterval(S.jpTimer);
  S.jpTimer = setInterval(() => { if ($('#jobs-panel').hidden) clearInterval(S.jpTimer); else renderJobs(); }, 1500);
}

async function renderJobs() {
  let r;
  try { r = await api('/api/jobs'); } catch (e) {
    $('#jp-worker').textContent = 'サーバに接続できません: ' + e.message;
    return;
  }
  const w = r.worker;
  $('#jp-worker').textContent = `ワーカー: ${w.alive ? (w.current ? `処理中「${w.current_action || ''}」${secs(w.busy_for)}` : '待機中') : '停止'}`
    + `${w.restarts ? `（再起動${w.restarts}回）` : ''}・待ち ${r.queue_len}件・ComfyUI ${r.comfy_url}${r.use_proxy ? '（プロキシ経由）' : ''}`;
  const open = new Set($$('#jp-body details[open]').map((d) => d.dataset.id));
  const body = $('#jp-body');
  if (!r.jobs.length) { body.replaceChildren(h('p', { class: 'muted' }, 'まだジョブはありません')); return; }
  body.replaceChildren(...r.jobs.map((j) => {
    const active = j.status === 'queued' || j.status === 'running';
    return h('div', { class: 'job' },
      h('div', { class: 'job-head' },
        h('span', { class: 'job-st ' + j.status }, JOB_ST[j.status] || j.status),
        h('b', {}, j.action || '（手動）'),
        h('span', { class: 'muted' }, fmtTime(j.created)),
        active ? h('span', {}, jobText(j)) : h('span', { class: 'muted' }, `所要 ${secs(j.status === 'queued' ? j.waited : j.elapsed)}`),
        j.prompt_id ? h('code', { class: 'muted small', title: 'ComfyUI の prompt_id' }, j.prompt_id.slice(0, 8)) : null,
        h('div', { class: 'spacer' }),
        active ? h('button', { class: 'btn ghost danger', onclick: async () => {
          await api('/api/job/cancel', { id: j.id }); renderJobs();
        } }, '取消') : null),
      j.error ? h('div', { class: 'job-err' }, j.error) : null,
      h('details', { 'data-id': j.id, open: open.has(j.id) || (active && r.jobs[0].id === j.id) },
        h('summary', { class: 'muted small' }, `経過ログ（${(j.events || []).length}）${j.last_event ? '：' + j.last_event : ''}`),
        h('ul', { class: 'job-ev' }, (j.events || []).map((ev) => h('li', { class: ev.level },
          h('time', {}, new Date(ev.t * 1000).toLocaleTimeString()), ev.msg)))));
  }));
}

/* ---------------------------------------------------------------- status tab */
function level(p, v) {
  if (p.neutral) return 'var(--sky)';
  const n = (v - (p.min ?? 0)) / ((p.max ?? 100) - (p.min ?? 0));
  const g = p.invert ? 1 - n : n;
  return g >= 0.6 ? 'var(--good)' : g >= 0.3 ? 'var(--mid)' : 'var(--bad)';
}

const yen = (n) => `${Math.round(n).toLocaleString()}円`;

const SKILL_NAME = { talk: '会話', touch: 'スキンシップ', cook: '料理', work: '仕事', house: '家事', care: '気配り', groom: '身だしなみ', budget: 'やりくり', write: '文章' };
function sparkline(vals, title) {
  const w = 300, hgt = 36, mn = Math.min(...vals), mx = Math.max(...vals), span = mx - mn || 1;
  const pts = vals.map((v, i) => `${(i / (vals.length - 1)) * w},${hgt - ((v - mn) / span) * (hgt - 4) - 2}`).join(' ');
  const NS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', `0 0 ${w} ${hgt}`);
  svg.setAttribute('class', 'spark');
  const pl = document.createElementNS(NS, 'polyline');
  pl.setAttribute('points', pts);
  pl.setAttribute('fill', 'none');
  pl.setAttribute('stroke', vals[vals.length - 1] >= vals[0] ? 'var(--good)' : 'var(--bad)');
  pl.setAttribute('stroke-width', '2');
  svg.append(pl);
  return h('div', { class: 'spark-wrap', title: title || '' }, svg);
}

/* ---- キャラからのお願い */
function renderRequest() {
  const box = $('#request-box');
  const req = T() && T().life && T().life.request;      // おねがいは, そばにいるときに言われる
  const qv = S.view.quarrel;                            // 意見が割れた / 相手から謝ってきた: どう応じるか
  if (!req && qv) {
    box.hidden = false;
    box.replaceChildren(h('div', { class: 'req-text' }, h('b', {}, `${qv.icon || '💢'} ${qv.name}と`), h('div', { class: 'muted small' }, qv.text)),
      h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px' }, ...qv.choices.map((c) => h('button', { class: 'btn small', disabled: S.busy,
        onclick: async () => { if (S.busy) return; S.busy = true;
          try { const r = await api('/api/quarrel/respond', { choice: c.id }); handleActResult(r); if (r.act) handleActResult(r.act); }
          catch (e) { toast(e.message, 'err'); } finally { S.busy = false; await refresh(); } } }, c.label))));
    return;
  }
  const mt = S.view.money_talk;                         // あなたのお金の使い方に口を出された: どう応じるか
  if (!req && mt) {
    box.hidden = false;
    box.replaceChildren(h('div', { class: 'req-text' }, h('b', {}, `💴 ${mt.name}と`), h('div', { class: 'muted small' }, mt.text)),
      h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px' }, ...mt.choices.map((c) => h('button', { class: 'btn small', disabled: S.busy,
        onclick: async () => { if (S.busy) return; S.busy = true; try { handleActResult(await api('/api/money/talk', { choice: c.id })); } catch (e) { toast(e.message, 'err'); } finally { S.busy = false; await refresh(); } } }, c.label))));
    return;
  }
  const at = S.view.ac_talk;                            // 同居相手が部屋が暑い / 寒いと言ってきた: どう応じるか (S58)
  if (!req && at) {
    box.hidden = false;
    box.replaceChildren(h('div', { class: 'req-text' }, h('b', {}, `❄ ${at.name}と`), h('div', { class: 'muted small' }, at.text)),
      h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px' }, ...at.choices.map((c) => h('button', { class: 'btn small', disabled: S.busy,
        onclick: async () => { if (S.busy) return; S.busy = true; try { handleActResult(await api('/api/aircon/respond', { choice: c.id })); } catch (e) { toast(e.message, 'err'); } finally { S.busy = false; await refresh(); } } }, c.label))));
    return;
  }
  const amt = S.view.amb_talk;                          // 音楽・香りのことを言ってきた: どう応じるか (S61)
  if (!req && amt) {
    box.hidden = false;
    box.replaceChildren(h('div', { class: 'req-text' }, h('b', {}, `${amt.icon} ${amt.name}と`), h('div', { class: 'muted small' }, amt.text)),
      h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px' }, ...amt.choices.map((c) => h('button', { class: 'btn small', disabled: S.busy,
        onclick: async () => { if (S.busy) return; S.busy = true; try { handleActResult(await api('/api/ambience/respond', { kind: amt.kind, choice: c.id })); } catch (e) { toast(e.message, 'err'); } finally { S.busy = false; await refresh(); } } }, c.label))));
    return;
  }
  const cs = S.view.chores_slack;                       // 同居相手が家事をさぼっている: 出方を選ぶ
  if (!req && cs) {
    box.hidden = false;
    box.replaceChildren(h('div', { class: 'req-text' }, h('b', {}, `🧺 ${cs.name}の担当の${cs.part_label}`), h('div', { class: 'muted small' }, cs.text)),
      h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px' }, ...cs.choices.map((c) => h('button', { class: 'btn small', disabled: S.busy,
        onclick: async () => { if (S.busy) return; S.busy = true; try { handleActResult(await api('/api/chores/respond', { choice: c.id })); } catch (e) { toast(e.message, 'err'); } finally { S.busy = false; await refresh(); } } }, c.label))));
    return;
  }
  if (!req) { box.hidden = true; return; }
  const name = T().name;
  const label = { money: `お金を貸してほしいみたい（${yen(req.amount)}）`, gift: `買ってほしいものがあるみたい（${yen(req.amount)}）`,
    treat: 'ごちそうしたいみたい', present: 'プレゼントを用意してくれたみたい' }[req.kind] || req.label;
  box.hidden = false;
  box.replaceChildren(
    h('div', { class: 'req-text' }, h('b', {}, `💬 ${name}：`), label, req.text ? h('div', { class: 'muted small' }, `（${req.text}）`) : ''),
    h('div', { class: 'row' },
      h('button', { class: 'btn primary', disabled: S.busy, onclick: () => doAct('_req_yes') },
        req.kind === 'present' ? '受け取る' : req.kind === 'treat' ? 'ごちそうになる' : 'いいよ'),
      req.kind !== 'present' ? h('button', { class: 'btn', disabled: S.busy, onclick: () => doAct('_req_no') }, 'ごめんね') : ''));
}

/* ---- 偶然知り合った人: 登録する (連絡先を交換する) か */
function renderEncounter() {
  const box = $('#encounter-box');
  const en = S.view.encounter;
  if (!en) { box.hidden = true; return; }
  const answer = async (yes) => {
    try {
      const r = await api('/api/encounter', { yes });
      if (r.registered) { toast(`${r.registered.name}を登録しました（スマホから連絡できます）`, 'ok'); await loadBoot(); }
    } catch (e) { toast(e.message, 'err'); }
    await refresh();
  };
  box.hidden = false;
  box.replaceChildren(
    h('div', { class: 'req-text' }, h('b', {}, `🤝 ${en.where}で${en.name}と知り合った`),
      h('div', { class: 'muted small' }, [en.persona ? `${en.persona}な感じの人` : '', en.with ? `${en.with}と一緒のとき` : '',
        '連絡先を交換して、このワールドに登録しますか？'].filter(Boolean).join('。'))),
    h('div', { class: 'row' },
      h('button', { class: 'btn primary', onclick: () => answer(true) }, '登録する'),
      h('button', { class: 'btn', onclick: () => answer(false) }, 'やめておく')));
}

/* ---- スマホ: 外出中・仕事中・一人の時間・誰かといるときでも, そばにいない相手にメッセージ・電話できる (トーク一覧から).
   メッセージの返信は相手の状況しだいで遅れる/来ない. 電話は出ないことも (あとで折り返しが来ることも) */
// 離席の画面のスマホ: 連絡先がいなくても (カレンダー・買うものリストは使える)
function phonePanel() {
  const n = ((S.view.items || {}).shop_list || []).length;
  return h('div', { class: 'phone-panel' }, h('button', { class: 'btn small', onclick: () => openChat() },
    `📱 スマホを見る${S.view.chat_unread ? `（未読 ${S.view.chat_unread}）` : ''}`),
    h('button', { class: 'btn small', style: 'margin-left:6px', onclick: () => openShopList() }, `📝 買うものリスト${n ? `（${n}品）` : ''}`));
}

/* ---- 持ち物: 持っている品物・買うものリスト・品物の一覧 (どの店で売っているか) */
const PLACE_LABEL = (id) => ((S.view.outdoor || {}).places || {})[id] ? `${S.view.outdoor.places[id].icon}${S.view.outdoor.places[id].label}` : id;
// 買うものリスト: 品物の一行 (リストに入れる数 −/＋ と 常備 −/＋). リストのウィンドウで
const SL_GROUPS = [['food', '🥕 食材', ['food']], ['meal', '🍱 お弁当・飲み物', ['meal']], ['tea', '☕ お茶・おやつ', ['tea', 'sweets']], ['daily', '🧴 日用品・薬', ['detergent', 'medicine']],
  ['book', '📚 本・教材', null], ['clothes', '👗 服', ['outfit']], ['gift', '🎁 小物・プレゼント', null], ['appliance', '🔌 家電', ['appliance']]];
const slGroup = (it) => (SL_GROUPS.find(([, , ks]) => ks && ks.includes(it.kind)) || (String(it.kind).startsWith('book') ? SL_GROUPS[4] : SL_GROUPS[6]))[0];
// 品物を種類の見出しで分けて並べる (S71). 食材は主食・野菜・肉・魚・卵… に分ける. 見出しを押すと畳む
// (S.fold[key] に覚える. 描き直しても戻らない). 種類が 1 つだけなら見出しは出さない. it0: 行 → 品物 (リストの行など)
const FCAT_ORDER = ['staple', 'veg', 'meat', 'fish', 'egg'];
function itemGroups(list, rowFn, key, redraw, it0 = (x) => x) {
  S.fold = S.fold || {};
  const fold = S.fold[key] = S.fold[key] || {};
  const fc = (S.boot.catalog || {}).fcats || {};
  const head = (k, text, n, sub) => h('button', { type: 'button', class: 'fold-head' + (sub ? ' sub' : ''),
    onclick: () => { fold[k] = !fold[k]; if (redraw) redraw(); } }, `${fold[k] ? '▸' : '▾'} ${text}（${n}）`);
  const gs = SL_GROUPS.map(([g, label]) => [g, label, list.filter((x) => slGroup(it0(x)) === g)]).filter(([, , a]) => a.length);
  const food = (its) => FCAT_ORDER.map((c) => [c, its.filter((x) => it0(x).fcat === c)]).filter(([, a]) => a.length)
    .map(([c, a]) => [head(key + ':' + c, fc[c] || c, a.length, true), fold[key + ':' + c] ? '' : a.map(rowFn)]);
  if (gs.length === 1 && gs[0][0] !== 'food') return list.map(rowFn);
  return gs.map(([g, label, its]) => h('div', { class: 'fold-group' }, head(g, label, its.length),
    fold[g] ? '' : g === 'food' ? food(its) : its.map(rowFn)));
}
async function bagSet(id, n) {
  try { await api('/api/items/bag', { id, n }); await refresh(); } catch (e) { toast(e.message, 'err'); }
}
async function discardFood(it) {
  if (!confirm(`${it.name}を捨てますか？（いちばん古いまとまり）`)) return;
  try { const r = await api('/api/items/discard', { id: it.id }); toast(r.text); await refresh(); } catch (e) { toast(e.message, 'err'); }
}
async function readingBag(bag) {
  try { await api('/api/items/reading', { bag }); await refresh(); } catch (e) { toast(e.message, 'err'); }
}
// 買うものリスト・常備数を変える: 返ってくる持ち物の一覧 (items.view) で差し替えて, すぐ描き直す (画面全体の取り直しは待たない)
async function shopListSet(path, id, qty) {
  try {
    const iv = await api(path, { id, qty });
    if (iv && iv.shop_list && S.view) S.view.items = iv;
    renderItems();
  } catch (e) { toast(e.message, 'err'); }
  if (S.slDlg && S.slDlg.open) softRender(drawShopList);      // 読んでいた位置のまま (列の中のスクロール)
}
// 買うものリストの 1 行の持ち物の状況 (F33): 家とカバンの数 (0 も. 外にいても家の分) と, 食材なら置き場ごとの傷み具合. 値段とは別の行に
function slHave(it, iv) {
  const o = (iv.owned || {})[it.id] || {};
  const u = it.servings > 1 ? '回分' : '';
  if ((iv.free_kinds || []).includes(it.kind)) return h('div', { class: 'small sl-have' }, `持っている ${o.home || 0}`);
  const part = (icon, label, n, w) => h('span', {}, h('span', { style: 'white-space:nowrap' }, `${icon} ${label} ${n || 0}${n ? u : ''}`),
    w ? h('span', { class: 'down' }, `（${w}）`) : '');      // 数は途中で折らない (傷みの言葉だけ折れてよい)
  return h('div', { class: 'small sl-have' }, part('🏠', '家に', o.home, o.home_word), '・', part('🎒', 'カバンに', o.bag, o.bag_word));
}
// 買うものリストの 1 行 (A107・S131): 「品（値段・回分）」「持っている（家・カバン・傷み）」「リストに入れる数 −n＋」「いつ買う（いつでも / 安ければ）」
// 「常備 −n＋」を列で揃え, 売っている店は行の下に小さなチップで (いまいる・向かっている店は目立たせる). 列の見出しは slHead.
// opts.where === false: 店のチップを出さない (店ごとの表示). opts.deal: [state, off] 特売 / 見切りの印 (チラシ・店で見た棚で分かる分だけ)
function slHead() {
  return h('div', { class: 'sl-row sl-head muted small' }, h('span', {}, '品'), h('span', {}, '持っている'), h('span', {}, 'リストに'),
    h('span', { title: '安ければ: 特売・見切りのときだけ買う（無ければリストに残す）' }, 'いつ買う'), h('span', {}, '常備'));
}
function slRow(it, iv, opts = {}) {
  let sel = '';
  if (it.variants) {
    sel = colorDots(it.variants, () => { if (S.slDlg && S.slDlg.open) drawShopList(); });
    it = Object.assign({}, it.variants.find((v) => v.id === sel.value) || it.variants[0], { name: it.name });
  }
  const L = Object.fromEntries(iv.shop_list.map((x) => [x.id, x]));
  const want = (L[it.id] || {}).want || 0, when = (L[it.id] || {}).when || 'any';
  const stock = (iv.stock || {})[it.id] || 0;
  const here = (iv.shop_here || {}).place;
  const herek = here ? here.split(':')[0] : '';
  const deal = opts.deal || [];
  return h('div', { class: 'sl-item' + (want ? ' on' : '') },
    h('div', { class: 'sl-row' },
      h('span', { class: 'sl-name' }, h('span', {}, `${it.icon} ${it.name}`, dealTag(deal[0], deal[1])),
        h('span', { class: 'muted small' }, `${yen(it.price)}前後${it.servings > 1 ? `（${it.servings}回分）` : ''}`, sel),
        iv.in_debt && !it.essential ? h('span', { class: 'muted small down' }, '借金のあいだは買わない') : ''),
      slHave(it, iv),
      h('span', { class: 'sl-ctl', 'data-label': 'リストに' },
        h('button', { class: 'btn small', disabled: !want, onclick: () => shopListSet('/api/items/list', it.id, want - 1) }, '−'),
        h('span', { class: 'sl-n' }, String(want)),
        h('button', { class: 'btn small', onclick: () => shopListSet('/api/items/list', it.id, want + 1) }, '＋')),
      h('span', { class: 'sl-ctl', 'data-label': 'いつ買う' },
        h('button', { class: 'btn small' + (want && when === 'cheap' ? ' primary' : ' ghost'), disabled: !want,
          title: want ? (when === 'cheap' ? '安ければ: 特売・見切りのときだけ買う。押すと「いつでも」に戻す' : 'いつでも: 売っていれば買う。押すと「安ければ」に')
            : 'リストに入れると選べます',
          onclick: () => slWhen(it.id, when === 'cheap' ? 'any' : 'cheap') }, want ? (when === 'cheap' ? '💴 安ければ' : 'いつでも') : '—')),
      h('span', { class: 'sl-ctl', 'data-label': '常備' },
        h('button', { class: 'btn small ghost', disabled: !stock, title: '常備数を減らす', onclick: () => shopListSet('/api/items/stock', it.id, stock - 1) }, '−'),
        h('span', { class: 'sl-n' }, stock ? `${stock}${it.nut ? '回' : ''}` : '—'),
        h('button', { class: 'btn small ghost', title: '常備数を増やす', onclick: () => shopListSet('/api/items/stock', it.id, stock + 1) }, '＋'))),
    opts.where === false ? '' : h('div', { class: 'sl-stores' }, ...it.places.map((pl) =>
      h('span', { class: 'sl-store' + (pl === herek ? ' here' : '') }, PLACE_LABEL(pl)))));
}
// いつ買う (A112): いつでも / 安ければ
async function slWhen(id, when) {
  try {
    const iv = await api('/api/items/when', { id, when });
    if (iv && iv.shop_list && S.view) S.view.items = iv;
  } catch (e) { toast(e.message, 'err'); }
  if (S.slDlg && S.slDlg.open) softRender(drawShopList);
}
// 足りない物をまとめてリストへ (食べる画面の「足りない物をリストへ」と「料理から」で同じ): まだリストに無い品だけ 1 つずつ
async function addToList(ids) {
  const want = Object.fromEntries(((S.view.items || {}).shop_list || []).map((x) => [x.id, x.want]));
  const add = [...new Set(ids)].filter((id) => !want[id]);
  for (const id of add) await api('/api/items/list', { id, qty: 1 });
  const nm = (id) => ((((S.boot.catalog || {}).items || []).find((x) => x.id === id)) || {}).name || id;
  toast(add.length ? `${add.map(nm).join('・')}を買うものリストに入れた` : 'もう買うものリストに入っています', 'ok');
}
// 候補のうち, 1 回分あたりがいちばん安い品 (食べる画面の「足りない物」の選び方 core/body.py menu の buy と同じ)
function cheapestOf(ids) {
  const C = Object.fromEntries(((S.boot.catalog || {}).items || []).map((x) => [x.id, x]));
  return ids.filter((i) => C[i]).sort((a, b) => C[a].price / (C[a].servings || 1) - C[b].price / (C[b].servings || 1))[0];
}
// 買うものリストのまとめ: 何品・およそいくら・どの店でいくつ買えるか
function slSummary(iv, cat) {
  const byId = Object.fromEntries(cat.map((it) => [it.id, it]));
  const list = iv.shop_list.filter((x) => byId[x.id]);
  const total = list.reduce((a, x) => a + byId[x.id].price * x.want, 0);
  const stores = {};
  for (const x of list) for (const pl of byId[x.id].places) stores[pl] = (stores[pl] || 0) + 1;
  const best = Object.entries(stores).sort((a, b) => b[1] - a[1]);
  return { list, total, best, byId };
}
// 持ち物のポップ (A106・S130): 上に種類のチップ, 左に家・右にカバン (外では右が いま持っている物, 左が 家に置いてある物).
// 開いているときだけ描く (renderStateNow から毎回呼ばれる). 欄のスクロール位置は描き直しの scrollMarks で残る (ダイアログに id)
function openItems() {
  if (!S.itemsDlg) { S.itemsDlg = h('dialog', { class: 'modal plan-dlg inv-dlg', id: 'items-dlg' }); document.body.append(S.itemsDlg); }
  renderItems(true);
  if (!S.itemsDlg.open) S.itemsDlg.showModal();
}
// カバンの埋まり具合: 数字は出さない (items.BAG_CAP の注). 言葉と帯で
function bagWord(iv) {
  const r = iv.bag_cap ? (iv.bag_load || 0) / iv.bag_cap : 0;
  return { r: Math.min(1, r), word: r <= 0.001 ? '空っぽ' : r < 0.4 ? 'まだ入る' : r < 0.8 ? '半分くらい' : 'ほぼいっぱい' };
}
function renderItems(force) {
  const dlg = S.itemsDlg;
  if (!dlg || (!dlg.open && !force)) return;
  const iv = S.view.items || { items: [], shop_list: [] };
  const t = T();
  const canGive = !!(t && (t.available.gift || {}).ok);   // いま目の前にいて, 受け取れる状態か
  const home = iv.at_home !== false;
  const ow = iv.owned || {};
  const u = (it) => (it.servings > 1 ? '回分' : '');
  const all = [...iv.items, ...(home ? [] : iv.away_home || [])];
  const gsel = S.invKind = SL_GROUPS.some(([g]) => g === S.invKind) && all.some((it) => slGroup(it) === S.invKind) ? S.invKind : 'all';
  const pick = (list) => (gsel === 'all' ? list : list.filter((it) => slGroup(it) === gsel));
  const giveBtn = (it) => (it.giftable && canGive ? h('button', { class: 'btn small', disabled: S.busy, title: `${t.name}に渡す`,
    onclick: () => giveItem(it.id, t.character) }, '🎁 渡す') : '');
  // 1 行: 品 | 数 | 傷み具合などの言葉 | 操作 (列を揃える)
  const row = (it, n, word, ops, dim) => h('div', { class: 'inv-row' + (dim ? ' dim' : '') },
    h('span', { class: 'inv-name' }, `${it.icon} ${it.name}`), h('span', { class: 'inv-n' }, `×${n}${u(it)}`),
    h('span', { class: 'inv-word muted small' }, word || ''), h('span', { class: 'inv-ops' }, ...ops));
  let left, right, lh, rh;
  if (home) {
    lh = '🏠 家';
    rh = '🎒 カバン';
    left = pick(iv.items.filter((it) => (it.free ? it.count : it.home) > 0));
    right = pick(iv.items.filter((it) => !it.free && it.bag > 0));
  } else {
    lh = '🏠 家に置いてある物（いまは使えない）';
    rh = '🎒 いま持っている物（使える・渡せる）';
    left = pick([...iv.items.filter((it) => it.free), ...(iv.away_home || [])]);
    right = pick(iv.items.filter((it) => !it.free));
  }
  const leftRow = (it) => (home
    ? row(it, it.free ? it.count : it.home, (ow[it.id] || {}).home_word || it.word, [
      it.free ? '' : h('button', { class: 'btn small ghost', disabled: S.busy || !it.home || !it.fits, title: it.fits ? 'カバンに入れる' : 'カバンに入りません',
        onclick: () => bagSet(it.id, 1) }, 'カバンへ'),
      it.drop ? h('button', { class: 'btn small ghost', disabled: S.busy, title: 'いちばん古く見えるまとまりを捨てます', onclick: () => discardFood(it) }, '捨てる') : '',
      giveBtn(it)])
    : it.free ? row(it, it.count, it.word, [giveBtn(it)])          // 乗り物・服・家電はどこでも (外でも使える)
      : row(it, it.count, (ow[it.id] || {}).home_word, [], true));
  const rightRow = (it) => (home
    ? row(it, it.bag, (ow[it.id] || {}).bag_word, [h('button', { class: 'btn small ghost', disabled: S.busy, title: 'カバンから出す', onclick: () => bagSet(it.id, -1) }, '出す'), giveBtn(it)])
    : row(it, it.count, [(ow[it.id] || {}).bag_word, it.bought ? `外で買った物 ${it.bought}${u(it)}` : ''].filter(Boolean).join('・'), [giveBtn(it)]));
  const rd = iv.reading;
  const rdRow = (inBag) => (rd && (rd.where === 'bag') === inBag && (gsel === 'all' || gsel === 'book') ? h('div', { class: 'inv-row' },
    h('span', { class: 'inv-name' }, `📖 読みかけ「${rd.title}」`), h('span', { class: 'inv-n' }, ''), h('span', { class: 'inv-word' }, ''),
    h('span', { class: 'inv-ops' }, home ? h('button', { class: 'btn small ghost', disabled: S.busy || (!inBag && !rd.fits),
      onclick: () => readingBag(!inBag) }, inBag ? '出す' : 'カバンへ') : '')) : '');
  const bw = bagWord(iv);
  const chip = (g, label, n) => h('button', { class: 'btn small' + (gsel === g ? ' primary' : ' ghost'), onclick: () => { S.invKind = g; renderItems(); } }, `${label} ${n}`);
  const gs = SL_GROUPS.map(([g, label]) => [g, label, all.filter((it) => slGroup(it) === g).length]).filter(([, , n]) => n);
  const redraw = () => softRender(() => renderItems());
  dlg.replaceChildren(
    h('div', { class: 'modal-head' }, h('b', {}, '🎒 持ち物'), helpBtn('tab_items'),
      h('span', { class: 'muted small' }, home ? '家にいるので、カバンの中身を入れ替えられます。' : '外では、カバンの中と外で買った物だけ使えて渡せます。'),
      h('button', { class: 'btn small ghost', style: 'margin-left:auto', onclick: () => openShopList() }, '📝 買うもの'),
      h('button', { class: 'btn small ghost', onclick: () => dlg.close() }, '✕ 閉じる')),
    h('div', { class: 'kind-tabs inv-kinds' }, chip('all', 'すべて', all.length), ...gs.map(([g, label, n]) => chip(g, label, n))),
    h('div', { class: 'plan-body inv-body' },
      h('div', { class: 'plan-left inv-col' }, h('h4', { class: 'inv-h' }, lh),
        left.length ? itemGroups(left, leftRow, 'inv-home', redraw) : h('p', { class: 'muted small' }, home ? 'なにも持っていない。買うものリストに入れておくと、買い物のときに買ってくる。' : '家に置いてある物はない。'),
        rdRow(false)),
      h('div', { class: 'plan-right inv-col' }, h('h4', { class: 'inv-h' }, rh,
        h('span', { class: 'bag-meter', title: 'カバンの埋まり具合' }, h('span', { class: 'bag-bar' }, h('i', { style: `width:${Math.round(bw.r * 100)}%` })), h('span', { class: 'small muted' }, bw.word))),
        right.length ? itemGroups(right, rightRow, 'inv-bag', redraw) : rd && rd.where === 'bag' ? '' : h('p', { class: 'muted small' }, home ? 'カバンは空です。左の「カバンへ」で、出かけるときに持っていく物を入れておけます。' : 'カバンは空です。持っていきたい物は、家にいるときにカバンに入れておけます。'),
        rdRow(true))));
}
// 買うものリストのウィンドウ: リスト (いま入っているもの) / 店ごと (その店で買えるもの) / 種類ごと / 料理から (献立 → 要る食材. S131)
// いまいる店・向かっている店があれば「🏪 〇〇で買える物だけ」で絞れる (iv.shop_here. リスト・種類ごと・料理からに効く. 店ごとはその店を選んで開く)
function openShopList(view) {
  if (!S.slDlg) {
    S.slDlg = h('dialog', { class: 'modal plan-dlg sl-dlg', id: 'shoplist-dlg' });
    document.body.append(S.slDlg);
  }
  if (view) S.slView = view;
  if (!S.slDlg.open) {
    const here = ((S.view || {}).items || {}).shop_here;
    if (here) { S.slHere = true; S.slStore = here.place.split(':')[0]; }      // 店にいる・向かっている: その店で買える物から
  }
  drawShopList();
  if (!S.slDlg.open) S.slDlg.showModal();
}
function drawShopList() {
  const iv = (S.view || {}).items || { items: [], shop_list: [] };
  const cat0 = (S.boot.catalog || {}).items || [];
  const sm = slSummary(iv, cat0);
  const here = iv.shop_here;
  const hereOn = !!(here && S.slHere);
  const hereIds = new Set(here ? here.ids : []);
  const pass = (it) => !hereOn || hereIds.has(it.id) || (it.variants || []).some((v) => hereIds.has(v.id));
  const deal = (it) => (hereOn ? (here.deals || {})[it.id] : null);
  const cat = groupVariants(cat0);           // 色違いの服は 1 行に (S30)
  const view = ['list', 'store', 'kind', 'dish'].includes(S.slView) ? S.slView : 'list';
  const tab = (id, label) => h('button', { class: 'btn small' + (view === id ? ' primary' : ' ghost'), onclick: () => { S.slView = id; drawShopList(); } }, label);
  const hereChip = here && view !== 'store' ? h('button', { class: 'btn small' + (hereOn ? ' primary' : ' ghost'),
    title: here.moving ? '向かっている店で売っている物だけを出す（特売はチラシで分かる分）' : 'いまいる店で売っている物だけを出す（特売・見切りのシールも）',
    onclick: () => { S.slHere = !hereOn; drawShopList(); } }, `🏪 ${here.moving ? '向かっている' : ''}${here.label}で買える物だけ`) : '';
  let body;
  if (view === 'store') {
    const stores = {};
    for (const it of cat) for (const pl of it.places) (stores[pl] = stores[pl] || []).push(it);
    const ids = Object.keys(stores);
    const cur = ids.includes(S.slStore) ? S.slStore : (sm.best[0] || [ids[0]])[0];
    S.slStore = cur;
    const inList = (pl) => (stores[pl] || []).filter((it) => sm.list.some((x) => x.id === it.id || (it.variants || []).some((v) => v.id === x.id))).length;
    const od = ((S.view || {}).outdoor || {}).places || {};
    const P = od[cur] || {};
    const fl = ((iv.flyers || {})[cur] || []);
    const flDeal = Object.fromEntries(fl.map((x) => [x.id, ['sale', x.off]]));
    body = [h('div', { class: 'row', style: 'flex-wrap:wrap;gap:4px;margin-bottom:8px' }, ...ids.map((pl) =>
        h('button', { class: 'btn small' + (pl === cur ? ' primary' : ' ghost'), onclick: () => { S.slStore = pl; drawShopList(); } },
          `${PLACE_LABEL(pl)}${inList(pl) ? `（${inList(pl)}）` : ''}`))),
      h('div', { class: 'muted small', style: 'margin-bottom:6px' }, `${PLACE_LABEL(cur)}で売っているもの${P.hours ? `・${P.hours}` : ''}${P.open === false ? `・いまは${P.note || '閉まっている'}` : ''}。（ ）はリストの中でこの店で買えるもの`),
      flyerRow(cur), slHead(),
      ...clothesTabs(stores[cur], (it) => slRow(it, iv, { where: false, deal: flDeal[it.id] }), drawShopList, 'shop-store')];
  } else if (view === 'kind') {          // 種類ごとはサブタブ (S37. 服は服の棚)
    const shown = cat.filter(pass);
    const gs = SL_GROUPS.filter(([g]) => shown.some((it) => slGroup(it) === g));
    const g = gs.some(([x]) => x === S.slKind) ? S.slKind : (gs[0] || [])[0];
    S.slKind = g;
    const its = shown.filter((it) => slGroup(it) === g);
    body = [h('div', { class: 'kind-tabs' }, gs.map(([x, label]) => h('button', { class: 'btn small' + (x === g ? ' primary' : ' ghost'),
        onclick: () => { S.slKind = x; drawShopList(); } }, `${label} ${shown.filter((it) => slGroup(it) === x).length}`))),
      its.length ? slHead() : h('p', { class: 'muted' }, 'この店で買える物はありません。'),
      ...clothesTabs(its, (it) => slRow(it, iv, { deal: deal(it) }), drawShopList, 'shop-kind')];
  } else if (view === 'dish') {
    body = dishFinder(iv, pass, deal);
  } else {
    const list = sm.list.filter((x) => pass(sm.byId[x.id]));
    body = sm.list.length ? [
      h('div', { class: 'small', style: 'margin-bottom:6px' }, `${sm.list.length}品・およそ ${yen(sm.total)}`,
        hereOn ? h('span', { class: 'muted' }, `（${here.label}で買える物 ${list.length}品）`) : ''),
      h('div', { class: 'muted small', style: 'margin-bottom:8px' }, '回りやすい店: ' + sm.best.slice(0, 5).map(([pl, n]) => `${PLACE_LABEL(pl)} ${n}/${sm.list.length}品`).join('・')),
      list.length ? slHead() : h('p', { class: 'muted' }, `リストの品は、${here ? here.label : 'この店'}では売っていません。`),
      ...itemGroups(list, (x) => slRow(sm.byId[x.id], iv, { deal: deal(sm.byId[x.id]) }), 'sl-list', drawShopList, (x) => sm.byId[x.id])]
      : [h('p', { class: 'muted' }, 'リストは空です。「店ごと」「種類ごと」「料理から」から入れられます。')];
  }
  S.slDlg.replaceChildren(
    h('div', { class: 'modal-head' }, h('b', {}, '📝 買うものリスト'), helpBtn('shoplist'),
      h('span', { class: 'muted small' }, '買い物（とカフェ）に出たとき、その店で売っていれば買ってきます。「安ければ」の品は特売・見切りのときだけ。「常備」はいつも置いておきたい数で、下回ると足りない分がリストに戻ります。'),
      h('button', { class: 'btn small ghost', style: 'margin-left:auto', onclick: () => S.slDlg.close() }, '✕ 閉じる')),
    h('div', { class: 'sl-tabs' }, tab('list', `リスト（${sm.list.length}）`), tab('store', '店ごと'), tab('kind', '種類ごと'), tab('dish', '🍳 料理から'), hereChip),
    h('div', { class: 'sl-body' }, ...body));
}
// 料理から (A107・S131): 献立を選ぶ (系統のチップ + 名前で探す) → 枠ごとに要る食材 (候補のどれか)・家とカバンの数・✓ / ✗ と, 候補の行.
// 作れるかの印は家 + カバンの数で枠ごとの目安 (同じ品を 2 枠で使う重なりは「食べる」の画面で). 要る家電も同じ形で
function dishFinder(iv, pass, deal) {
  const R = (S.boot.catalog || {}).recipes || [];
  const C = Object.fromEntries(((S.boot.catalog || {}).items || []).map((x) => [x.id, x]));
  const ow = iv.owned || {};
  const have = (id) => ((ow[id] || {}).home || 0) + ((ow[id] || {}).bag || 0);
  const slotOk = (ids) => ids.some((i) => have(i) > 0);
  const st = S.slDish = S.slDish || { q: '', genre: '', sel: '' };
  const genres = [...new Map(R.map((d) => [d.genre, d.genre_label])).entries()];
  const filters = h('div', { class: 'sl-dish-filters' });
  const listBox = h('div', { class: 'sl-dish-list' });
  const detail = h('div', { class: 'sl-dish-detail' });
  const chip = (on, label, fn) => h('button', { type: 'button', class: 'btn small' + (on ? ' primary' : ' ghost'), onclick: fn }, label);
  const paint = () => {
    const q = st.q.trim().toLowerCase();
    const shown = R.filter((d) => (!st.genre || d.genre === st.genre) && (!q || d.name.toLowerCase().includes(q)));
    listBox.replaceChildren(...shown.map((d) => {
      const ok = d.slots.every(slotOk) && d.tools.every((t) => have(t) > 0);
      return h('button', { type: 'button', class: 'btn small dish-pick' + (st.sel === d.id ? ' primary' : ' ghost'), title: ok ? 'いまの持ち物で作れそう' : '足りない物がある',
        onclick: () => { st.sel = d.id; paint(); } }, `${ok ? '✓' : '✗'} ${d.name}`);
    }), shown.length ? '' : h('span', { class: 'muted small' }, '見つかりません。'));
    const d = R.find((x) => x.id === st.sel);
    if (!d) { detail.replaceChildren(h('p', { class: 'muted small' }, '献立を選ぶと、要る食材と、家・カバンにあるかが出ます。')); return; }
    const miss = d.slots.filter((ids) => !slotOk(ids)).map(cheapestOf).concat(d.tools.filter((t) => have(t) <= 0));
    const slotCard = (ids, i, tool) => {
      const ok = tool ? have(ids[0]) > 0 : slotOk(ids);
      const its = ids.map((x) => C[x]).filter(Boolean);
      const shownIts = its.filter(pass);
      return h('div', { class: 'ppl-card sl-slot' + (ok ? ' ok' : ' ng') },
        h('div', { class: 'sl-slot-head' }, h('b', {}, ok ? '✓ ' : '✗ '), tool ? `要る家電: ${its.map((x) => x.name).join('')}`
          : `${its.map((x) => x.name).join(' / ')}${its.length > 1 ? '（どれか）' : ''}`,
          h('span', { class: 'muted small' }, '　家とカバンに ' + its.map((x) => `${x.name} ${have(x.id)}`).join('・'))),
        shownIts.length ? [slHead(), ...shownIts.map((x) => slRow(x, iv, { deal: deal(x) }))] : h('p', { class: 'muted small' }, 'この店では売っていません。'));
    };
    detail.replaceChildren(
      h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;align-items:center;margin:4px 0 8px' },
        h('b', {}, `${d.name}`), h('span', { class: 'muted small' }, d.genre_label),
        h('span', { class: 'small' }, miss.length ? `足りない物 ${miss.length}` : 'いまの持ち物で作れそう（目安）'),
        h('div', { class: 'spacer' }),
        h('button', { class: 'btn small primary', disabled: S.busy || !miss.length, title: '枠ごとに、1 回分あたりがいちばん安い品を 1 つずつ',
          onclick: async () => { if (S.busy) return; S.busy = true; try { await addToList(miss); } catch (e) { toast(e.message, 'err'); } finally { S.busy = false; await refresh(); } } },
          '足りない物をまとめてリストへ')),
      h('p', { class: 'muted small' }, '作れるかは家とカバンの数での目安です（同じ品を 2 つの枠で使うときの数え方は「食べる」の画面で）。調味料は家にある扱い。'),
      ...d.slots.map((ids, i) => slotCard(ids, i, false)), ...d.tools.map((t, i) => slotCard([t], i, true)));
  };
  filters.replaceChildren(
    h('input', { type: 'search', class: 'search-box sl-dish-q', value: st.q, placeholder: '🔍 献立の名前で探す（例: チャーハン）', oninput: (ev) => { st.q = ev.target.value; paint(); } }),
    h('div', { class: 'kind-tabs', style: 'margin:6px 0 0' }, chip(!st.genre, 'すべて', () => { st.genre = ''; softRender(drawShopList); }),
      ...genres.map(([g, l]) => chip(st.genre === g, l, () => { st.genre = g; softRender(drawShopList); }))));
  paint();
  return [filters, listBox, detail];
}
async function giveItem(item, cid) {
  if (S.busy) return;
  S.busy = true;
  try { handleActResult(await api('/api/gift', { item, character: cid })); } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}
function giftPicker(aid) {
  const gifts = ((S.view.items || {}).items || []).filter((x) => x.giftable && (aid === 'expensive_gift' ? x.price >= 10000 : x.price < 10000));
  if (!gifts.length) { toast('持ち物に渡せるものがない（上の 📝 買うもの のリストに入れておくと、買い物のときに買ってくる）', 'err'); return; }
  const dlg = h('dialog', { class: 'modal', style: 'width:min(480px,94vw);height:auto;overflow:auto' });
  const close = () => { dlg.close(); dlg.remove(); };
  dlg.append(h('div', { style: 'padding:16px' }, h('h3', {}, `${T().name}に渡すもの`),
    gifts.map((it) => h('div', { class: 'row item-row' }, h('span', { style: 'flex:1' }, `${it.icon} ${it.name} ×${it.servings > 1 ? Math.floor(it.count / it.servings) : it.count}`),
      h('button', { class: 'btn small primary', onclick: () => { close(); giveItem(it.id, tid()); } }, '渡す'))),
    h('div', { class: 'row', style: 'justify-content:flex-end;margin-top:10px' }, h('button', { class: 'btn', onclick: close }, 'やめる'))));
  document.body.append(dlg);
  dlg.showModal();
}

// 誕生日を聞く・自分の誕生日を伝える・おめでとう (会って. メッセージではトークの種類から)
async function sayAnniv(kind, cid) {
  if (S.busy) return;
  S.busy = true;
  try { handleActResult(await api('/api/anniv/say', { kind, character: cid })); } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}
// 話題を振る: あなたの体験から (会って話す / メッセージで送る). 前に話した話題・一緒に行った話 (思い出話) は印つき
function topicPicker(cid, phone) {
  const tops = (S.view && S.view.topics) || [];
  if (!tops.length) { toast('話せる話題がまだない（出かける・本を読む・映画を観る・誰かと出かける、などで増えます）', 'err'); return; }
  const name = ((S.view.people || []).find((p) => p.id === cid) || {}).name || '';
  const dlg = h('dialog', { class: 'modal', style: 'width:min(480px,94vw);height:auto;max-height:80vh;overflow:auto' });
  const close = () => { dlg.close(); dlg.remove(); };
  const go = async (t) => {
    close();
    if (S.busy) return;
    S.busy = true;
    try {
      if (phone) { await api('/api/topic/send', { id: t.id, to: cid }); S.chatJump = true; }
      else handleActResult(await api('/api/topic/tell', { id: t.id, character: cid }));
    } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; if (phone) await drawChat(); refresh(); }
  };
  dlg.append(h('div', { style: 'padding:16px' }, h('h3', {}, `${name}にする話`),
    h('p', { class: 'hint' }, '相手が乗るかは、その人の好みと、そのときの様子しだい。同じ話を何度もすると飽きられます。'),
    tops.map((t) => h('div', { class: 'row item-row' },
      h('span', { style: 'flex:1' }, t.text, h('span', { class: 'muted small' }, ` ${dayLabel(t.t)}`,
        (t.with || []).includes(cid) ? '・一緒だった' : '', (t.told_to || []).includes(cid) ? '・前に話した' : '')),
      h('button', { class: 'btn small primary', onclick: () => go(t) }, phone ? '送る' : '話す'))),
    h('div', { class: 'row', style: 'justify-content:flex-end;margin-top:10px' }, h('button', { class: 'btn', onclick: close }, 'やめる'))));
  document.body.append(dlg);
  dlg.showModal();
}

/* ---- メッセージアプリ: トーク一覧 → トーク画面. 自分は右 (要約), 相手は左 (本文). 送受信の時刻・日付の区切り・既読・返信待ち */
function openChat(cid, cal) {
  if (!S.chatDlg) {
    S.chatDlg = h('dialog', { class: 'modal chat-dlg' });
    S.chatDlg.addEventListener('close', () => { S.chatCid = null; pdToBody(); if (PHONE) setTimeout(() => openChat(), 0); });   // スマホ用の入り口では閉じない
    if (PHONE) S.chatDlg.addEventListener('cancel', (ev) => ev.preventDefault());
    document.body.append(S.chatDlg);
  }
  S.chatCid = cid || null;
  S.calOn = !!cal;
  S.chatSeen = {};                    // 開いたときは一番下から
  if (!S.chatDlg.open) S.chatDlg.showModal();
  drawChat();
}
function quoteNeeded(items, it) {
  const i = items.indexOf(it);
  let a = i, b = i;                     // 同じ返事の並び (間にあなたの発言を挟まない相手の発言)
  while (a > 0 && items[a - 1].who !== 'me') a--;
  while (b < items.length - 1 && items[b + 1].who !== 'me') b++;
  const refs = new Set(items.slice(a, b + 1).filter((x) => x.who === 'her' && x.re).map((x) => x.re.t.toFixed(2)));
  if (refs.size >= 2) return true;
  const lastMe = a > 0 ? items[a - 1] : null;      // 並びの直前のあなたの発言 (いちばん新しいメッセージ)
  return !lastMe || Math.abs(lastMe.t - it.re.t) >= 0.01;
}
const chatText = (t) => String(t || '').replace(/^📱『/, '').replace(/』(\n|$)/, '$1');
const hhmm = (t) => new Date(t * 1000).toLocaleTimeString('ja-JP', { hour: '2-digit', minute: '2-digit' });
const dayLabel = (t) => new Date(t * 1000).toLocaleDateString('ja-JP', { month: 'long', day: 'numeric', weekday: 'short' });
function avatar(face, name, cls) {
  const a = h('div', { class: 'chat-ava ' + (cls || '') });
  if (face) a.style.backgroundImage = `url("${imgUrl(face)}")`; else a.textContent = (name || '?').slice(0, 1);
  return a;
}
async function drawChat(auto) {
  const dlg = S.chatDlg;
  if (!dlg) return;                 // スマホの窓をまだ開いていない (家の画面・外出の窓の通話の欄から電話を切った)
  // 裏での描き直し (届いた返信の確認など) は, プルダウンを選んでいる間は待つ (描き直すと開いたプルダウンが閉じる)
  const busyField = () => {
    if (!(auto && dlg && dlg.contains(document.activeElement) && editingForm())) return false;      // プルダウン・時刻・文字の欄 (tools/test_focus_keep.py)
    clearTimeout(S.chatPoll);
    S.chatPoll = setTimeout(() => { if (dlg.open) drawChat(true); }, 3000);
    return true;
  };
  if (busyField()) return;
  let list, th = null;
  try {
    list = (await api('/api/chats')).chats;
    if (S.chatCid) {
      th = await api('/api/chat?id=' + encodeURIComponent(S.chatCid));
      if (th.items.some((x) => x.who === 'her' && x.t > th.seen_t)) { await api('/api/chat/seen', { id: S.chatCid }); list = (await api('/api/chats')).chats; }
    }
    if (S.calOn && !S.chatCid) {
      const [y, m] = S.calMonth || [0, 0];
      S.cal = await api(`/api/calendar?y=${y}&m=${m}`);
      if (S.apForm && S.apForm.cal && S.apForm.cid && (!S.calTh || S.calTh.id !== S.apForm.cid)) S.calTh = await api('/api/chat?id=' + encodeURIComponent(S.apForm.cid));
    }
  } catch (e) { toast(e.message, 'err'); return; }
  if (busyField()) return;          // 読み込みを待つ間に欄を選び始めた (描き直すと選んでいる欄が外れる)
  const total = list.reduce((n, c) => n + (c.unread || 0), 0);        // 読んだら, すぐ未読の数に反映
  $('#chat-badge').hidden = !total;
  $('#chat-badge').textContent = String(total || '');
  const keepScroll = dlg.querySelector('.chat-body');
  const listTop = (dlg.querySelector('.chat-list') || {}).scrollTop || 0;
  // 謝る・お礼などの選択欄 (長いと欄の中でスクロールする) の位置も保つ: 以前は 8〜30 秒ごとの描き直しで先頭に戻っていた
  const pickEl = dlg.querySelector('.chat-pick-list');
  const pickTop = pickEl ? pickEl.scrollTop : 0;
  const pickLeft = pickEl ? pickEl.scrollLeft : 0;
  const sendTop = (dlg.querySelector('.chat-send') || {}).scrollTop || 0;      // 送る欄 (ボタンが多いと欄の中でスクロールする) も
  const prevTop = keepScroll ? keepScroll.scrollTop : 0;      // 描き直す前に (外した要素の位置は 0 になる)
  const atBottom = !keepScroll || keepScroll.scrollTop + keepScroll.clientHeight >= keepScroll.scrollHeight - 30;
  const listEl = h('div', { class: 'chat-list' },
    h('div', { class: 'chat-head' }, h('b', { title: '相手を選んで、メッセージか電話' }, '📱 スマホ'), helpBtn('chat'), h('div', { class: 'spacer' }),
      h('button', { class: 'btn ghost small chat-close', onclick: () => dlg.close() }, '✕'),
      h('div', { class: 'chat-tools' },
        h('button', { class: 'btn ghost small' + (S.calOn && !S.chatCid ? ' on' : ''), title: '約束・頼まれごと・予定・知っている相手の予定を月の表で',
          onclick: () => openCal() }, '🗓 カレンダー'),
        // 買うものリストもスマホで (外出中・仕事中も. 以前は持ち物タブからだけで, 外では離席の画面に隠れて触れなかった)
        h('button', { class: 'btn ghost small', title: '買うものリスト（店ごと・種類ごと）', onclick: () => openShopList() },
          `📝 買うもの${((S.view.items || {}).shop_list || []).length ? `（${S.view.items.shop_list.length}）` : ''}`),
        PHONE ? h('button', { class: 'btn ghost small', title: 'この端末の通知・閉じている間の届き方', onclick: () => openPhoneSetup() }, '🔔 通知') : '',
        // A91: スマホからも家の画面 (/) をそのまま使う. 開くと画面を取り (PC は「別の画面で開いています」), 画面の前にいる扱いになる
        PHONE ? h('button', { class: 'btn ghost small', title: '家の画面を全部この端末で使う（PC で開いている画面は使えなくなり、こちらが画面の前にいる扱いになります）',
          onclick: () => { if (confirm('全部の画面をこの端末で使いますか？\nPC で開いている画面は「別の画面で開いています」になり、こちらが画面の前にいる扱いになります。')) location.href = '/'; } }, '🏠 全部の画面') : '')),
    list.length ? list.map((c) => h('div', { class: 'chat-row' + (c.id === S.chatCid ? ' on' : ''), onclick: () => { S.chatCid = c.id; S.calOn = false; S.apForm = null; drawChat(); } },
      avatar(c.face, c.name),
      h('div', { class: 'chat-row-main' },
        h('div', { class: 'chat-row-top' }, h('b', {}, c.name), h('span', { class: 'muted small' }, c.last ? hhmm(c.last.t) : '')),
        h('div', { class: 'chat-row-last muted small' }, c.waiting ? '返信待ち…' : c.last ? chatText(c.last.text).split('\n')[0] : 'まだやりとりはありません')),
      c.unread ? h('span', { class: 'chat-unread' }, String(c.unread)) : ''))
      : h('p', { class: 'muted small', style: 'padding:12px' }, '連絡先を知っている人がいません。'));
  let threadEl = h('div', { class: 'chat-thread empty' }, h('p', { class: 'muted' }, '左のトークを選んでください'));
  if (!th && S.calOn && S.cal) threadEl = calendarView(S.cal, dlg);
  if (th) {
    let lastDay = '';
    const body = [];
    const lastMine = [...th.items].reverse().find((x) => x.who === 'me');
    for (const it of th.items) {
      const d = dayLabel(it.t);
      if (d !== lastDay) { body.push(h('div', { class: 'chat-day' }, d)); lastDay = d; }
      if (it.who === 'sys') { body.push(h('div', { class: 'chat-sys' }, `${it.text}　${hhmm(it.t)}`)); continue; }
      const mine = it.who === 'me';
      // 相手の返事: どのメッセージへの返事か (引用). 単一の返事には付けない. 重ねて送った分に続けて返したとき
      // (同じ返事の並びに別々のメッセージへの返事がある) か, いちばん新しいメッセージではなく前のものへの返事のときだけ.
      // 引用するかは相手しだい (マメな人ほど付ける. q が false なら, 何への返事かは読み取るしかない)
      const ref = !mine && it.re && it.re.q !== false && quoteNeeded(th.items, it) ? th.items.find((x) => x.who === 'me' && Math.abs(x.t - it.re.t) < 0.01) : null;
      const quote = ref ? h('div', { class: 'chat-quote' }, '＞' + (() => { const q = chatText(ref.text).split('\n')[0]; return q.length > 30 ? q.slice(0, 30) + '…' : q; })()) : '';
      body.push(h('div', { class: 'chat-msg ' + (mine ? 'me' : 'her') },
        mine ? '' : avatar(th.face, th.name, 'small'),
        h('div', { class: 'chat-bubble' + (mine ? ' summary' : '') }, quote, chatText(it.photo && it.photo.im ? String(it.text).replace(/\n?（📷 自撮りが添えられていた）/, '') : it.text),
          chatPhoto(it.photo)),
        h('div', { class: 'chat-meta' }, mine && it.read_t ? h('div', {}, '既読') : '', h('div', {}, hhmm(it.t)))));
    }
    if (th.waiting) body.push(h('div', { class: 'chat-sys muted' }, '返信待ち…（相手の状況しだい。来ないことも）'));
    for (const x of th.appoints || []) {
      if (x.favor) {              // 頼まれごと: 決め打ちの日 (受ける / 断る)・都合を聞かれている (日時を返す)・案 (受ける / 断る / 別の日時なら)
        body.push(h('div', { class: 'chat-sys' }, `🤝 ${x.do_label}${x.ask ? '' : `（${x.when_label}）`}・${x.status_label}`, calBtn(x.t),
          x.status === 'offered' ? h('span', {}, '　',
            x.ask ? '' : h('button', { class: 'btn small', disabled: S.busy, onclick: () => answerAppoint(x.id, true) }, '引き受ける'), ' ',
            x.fixed ? '' : h('button', { class: x.ask ? 'btn small' : 'btn small ghost', disabled: S.busy, title: '行ける日時を返す。相手の予定と重なれば、別の日時が返ってくるか断られる',
              onclick: () => { S.apForm = { counter: x.id, favor: true }; drawChat(); } }, x.ask ? '行ける日時を返す' : '別の日時なら'), ' ',
            h('button', { class: 'btn small ghost', disabled: S.busy, onclick: () => answerAppoint(x.id, false) }, '断る'))
            : (x.status === 'set' || x.status === 'waiting') && !x.here
              ? h('span', {}, '　', h('button', { class: 'btn small', disabled: S.busy, onclick: () => goAppoint(x.id) },
                x.plants ? `🚶 ${x.place_label}へ水やりに行く` : `🚶 ${x.place_label}へ出かける`), ' ', ...changeBtns(x)) : ''));
        continue;
      }
      body.push(h('div', { class: 'chat-sys' }, `📅 ${x.when}に${x.place_label}「${x.do_label}」（${x.status_label}）`, calBtn(x.t),
        x.status === 'offered' ? h('span', {}, '　',
          h('button', { class: 'btn small', disabled: S.busy, onclick: () => answerAppoint(x.id, true) }, '行く'), ' ',
          h('button', { class: 'btn small ghost', disabled: S.busy, onclick: () => answerAppoint(x.id, false) }, '断る'), ' ',
          h('button', { class: 'btn small ghost', disabled: S.busy, title: '別の日時（・行き先）を返す。相手の予定や気分しだいで、受けてくれる・断られる・また別の案が返ってくる',
            onclick: () => { S.apForm = { counter: x.id, place: x.place, do: x.do }; drawChat(); } }, '別の日時なら'))
          : (x.status === 'set' || x.status === 'waiting') && !x.here
            ? h('span', {}, '　', x.home_me ? '' : h('button', { class: 'btn small', disabled: S.busy, onclick: () => goAppoint(x.id) }, `🚶 ${x.place_label}へ出かける`),
              ' ', ...changeBtns(x)) : ''));
    }
    const can = !th.together;
    threadEl = h('div', { class: 'chat-thread' },
      h('div', { class: 'chat-head' },
        h('button', { class: 'btn ghost small chat-back', onclick: () => { S.chatCid = null; drawChat(); } }, '‹'),
        avatar(th.face, th.name, 'small'), h('b', {}, th.name),
        h('span', { class: 'muted small', style: 'margin-left:8px' }, th.together ? 'そばにいる' : th.promise ? `📅 会う約束（${hhmm(th.promise)}まで）` : ''),
        h('div', { class: 'spacer' }), h('button', { class: 'btn ghost small chat-close', onclick: () => dlg.close() }, '✕')),
      h('div', { class: 'chat-body' }, body.length ? body : h('p', { class: 'muted small', style: 'text-align:center' }, 'まだやりとりはありません')),
      (() => {          // 返事を待たれているメッセージ: 下の「↩ 返す」(ほかの種類でも) から返す. 「あとで」だけここに
        const ap = can && (S.view.approaches || []).find((x) => x.cid === th.id && x.choices);
        if (!ap) return '';
        if (ap.id === '_pose') {      // 写メ (A44 段 2): 感想をここで選ぶ (そばで見せてくれたときと同じ選び方)
          return h('div', { class: 'chat-reply row', style: 'gap:6px;align-items:center;flex-wrap:wrap' },
            h('span', { class: 'muted small' }, `${ap.icon} ${ap.label}`),
            ...ap.choices.map((c) => h('button', { class: 'chat-kind', disabled: S.busy, onclick: async () => { await answerApproach(th.id, 'reply', c.id); drawChat(); } }, c.label)),
            h('button', { class: 'chat-kind ghost', disabled: S.busy, onclick: async () => { await answerApproach(th.id, 'later'); drawChat(); } }, ap.later));
        }
        return h('div', { class: 'chat-reply row', style: 'gap:8px;align-items:center' },
          h('span', { class: 'muted small' }, `${ap.icon} 返事を待っています（あと${Math.max(1, Math.ceil((ap.until - Date.now() / 1000) / 60))}分）。「↩ 返す」から選ぶか、ほかのメッセージでも返せます`),
          h('button', { class: 'chat-kind ghost', disabled: S.busy, onclick: async () => { await answerApproach(th.id, 'later'); drawChat(); } }, ap.later));
      })(),
      h('div', { class: 'chat-send' },
        can ? [chatSendBox(th), S.apForm ? appointForm(th) : '']
          : [h('p', { class: 'muted small' }, 'いまはそばにいるので、直接話しましょう。'),
            S.apForm && S.apForm.favor ? appointForm(th) : '']));          // 頼まれごとの日時は, そばにいても返せる (対面で頼まれたとき)
    void lastMine;
  }
  dlg.classList.toggle('thread-open', !!th || !!(S.calOn && S.cal));
  // 🧩 をスマホの上に出している間は, 描き直しても残す. 一度外して付け直すとブラウザがスクロール位置を 0 に戻すので,
  // 引き出しは外さずに, それ以外だけを入れ替える (12/07「まだスクロール戻る」: トークの描き直しのたびに引き出しが先頭へ戻っていた)
  const pdEl = S.pdInChat && $('#prompt-drawer');
  const wrap = h('div', { class: 'chat-wrap' }, listEl, threadEl);
  if (pdEl && pdEl.parentNode === dlg) {
    [...dlg.childNodes].forEach((n) => { if (n !== pdEl) n.remove(); });
    dlg.insertBefore(wrap, pdEl);
  } else {
    dlg.replaceChildren(wrap);
    if (pdEl) dlg.append(pdEl);
  }
  // 開いたとき・新しく届いた/送ったときは一番下へ (読み返している途中で何も増えていなければ, その位置のまま)
  const lastT = th && th.items.length ? th.items[th.items.length - 1].t : 0;
  const fresh = th && (S.chatSeen || {})[th.id] !== lastT;
  if (th) (S.chatSeen = S.chatSeen || {})[th.id] = lastT;
  const nl = dlg.querySelector('.chat-list');
  if (nl) nl.scrollTop = listTop;                 // トーク一覧の位置も保つ
  const pickKey = [S.chatCid, S.chatTab, S.chatPick, S.callTalk].join('/');     // 同じ選択欄を描き直したときだけ (別の欄を開いたら先頭から)
  const np = dlg.querySelector('.chat-pick-list');
  if (np && S.pickDrawn === pickKey) { np.scrollTop = pickTop; np.scrollLeft = pickLeft; }
  const ns = dlg.querySelector('.chat-send');
  if (ns && S.pickDrawn === pickKey && sendTop) ns.scrollTop = sendTop;
  S.pickDrawn = np ? pickKey : null;
  const nb = dlg.querySelector('.chat-body');
  if (nb && (atBottom || S.chatJump || fresh)) nb.scrollTop = nb.scrollHeight;
  else if (nb && keepScroll && S.chatDrawn === (th && th.id)) nb.scrollTop = prevTop;    // 描き直しても, 読んでいた位置のまま
  S.chatDrawn = th ? th.id : null;
  S.chatJump = false;
  clearTimeout(S.chatPoll);       // 返信待ちの間は, 相手がまだスマホを見ていればすぐ返ってくるので, こまめに見る
  const making = th && th.items.some((x) => x.photo && x.photo.pending);      // 自撮りを作っている途中: できたら差し替える
  if (th && (th.waiting || making)) S.chatPoll = setTimeout(() => { if (dlg.open && S.chatCid === th.id) drawChat(true); }, making ? 4000 : 8000);
}
// 返事に添えられた自撮り (core/chat.py の with_photos): サムネイル. 押すとギャラリーと同じ拡大表示. 作っている途中は「生成中」
function chatPhoto(p) {
  if (!p) return '';
  const wait = p.pending ? h('div', { class: 'chat-photo-wait muted small' }, p.im ? '🖼 新しい画像を生成中…' : '🖼 自撮りを生成中…') : '';
  if (!p.im) return h('div', { class: 'chat-photo' }, wait);
  return h('div', { class: 'chat-photo' },
    h('img', { class: 'chat-photo-img', src: imgUrl(p.im.path), alt: '自撮り', loading: 'lazy', title: '押すと大きく表示',
      onclick: () => openLightbox(p.entry, p.im, { chat: true }) }), wait);
}
/* ---- スマホのカレンダー (アプリ内. core/calview.py): 月の表 + 選んだ日の一覧. 登録は既存の処理 (約束の誘い・日時の案・予定) を呼ぶだけ */
const isoDay = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
function openCal(t) {
  const d = t ? new Date(t * 1000) : new Date();
  S.calOn = true; S.chatCid = null; S.apForm = null;
  S.calSel = isoDay(d); S.calMonth = [d.getFullYear(), d.getMonth() + 1];
  openChat(null, true);
}
const calBtn = (t) => h('button', { class: 'btn ghost small', title: 'カレンダーでこの日を見る', onclick: () => openCal(t) }, '🗓');
const CAL_ICON = { appoint: '📅', favor: '🤝', plan: '📌', sched: '👤', memo: '📝', exam: '🎓', trash: '🗑' };
function dayOffset(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  const t = new Date(); t.setHours(0, 0, 0, 0);
  return Math.round((new Date(y, m - 1, d) - t) / 86400000);
}
function calEntry(e) {
  const x = e.appoint;
  if (e.kind === 'plan') {
    return h('div', { class: 'cal-ent' }, h('span', {}, `📌 ${e.at} ${e.text}`),
      h('button', { class: 'btn small ghost danger', disabled: S.busy, title: '予定から消す',
        onclick: async () => { try { await api('/api/plan/remove', { id: e.id }); } catch (er) { toast(er.message, 'err'); } await drawChat(); refresh(); } }, '×'));
  }
  if (e.kind === 'exam') return h('div', { class: 'cal-ent' }, `🎓 ${e.at ? e.at + ' ' : ''}${e.text}`);
  if (e.kind === 'trash') return h('div', { class: 'cal-ent muted' }, `🗑 ${e.text}`);
  if (e.kind === 'memo') {
    return h('div', { class: 'cal-ent' }, h('span', {}, `📝 ${e.text}${e.yearly ? '（毎年）' : ''}`),
      h('button', { class: 'btn small ghost danger', disabled: S.busy, title: 'メモを消す',
        onclick: async () => { try { await api('/api/memo/del', { id: e.id }); } catch (er) { toast(er.message, 'err'); } await drawChat(); refresh(); } }, '×'));
  }
  if (e.kind === 'sched') {
    return h('div', { class: 'cal-ent muted' }, `👤 ${e.name} ${e.at}${e.to ? '〜' + e.to : ''} ${e.text}${e.stale ? '（もう違うかも）' : e.old ? '（だいぶ前に聞いた）' : ''}`);
  }
  const open = x.status === 'offered', set = x.status === 'set' || x.status === 'waiting';
  const talk = h('button', { class: 'btn small ghost', onclick: () => { S.calOn = false; S.apForm = null; S.chatCid = x.cid; drawChat(); } }, '📱 トーク');
  if (x.favor) {
    return h('div', { class: 'cal-ent' },
      h('span', {}, `🤝 ${x.plants ? x.when_label : x.ask ? '日時未定' : e.at} ${x.name}の家で「${x.do_label}」・${x.status_label}`),
      h('span', { class: 'row', style: 'gap:4px;flex-wrap:wrap' },
        open && !x.ask ? h('button', { class: 'btn small', disabled: S.busy, onclick: () => answerAppoint(x.id, true) }, '引き受ける') : '',
        open && !x.fixed ? h('button', { class: 'btn small' + (x.ask ? '' : ' ghost'), disabled: S.busy,
          title: '選んでいる日で、行ける日時を返す（相手の予定と重なれば、別の日時が返ってくるか断られる）',
          onclick: () => { S.apForm = { counter: x.id, favor: true, cal: true, cid: x.cid, day: Math.max(0, Math.min(13, dayOffset(S.calSel))) }; drawChat(); } },
          x.ask ? '行ける日時を返す' : '別の日時なら') : '',
        open ? h('button', { class: 'btn small ghost', disabled: S.busy, onclick: () => answerAppoint(x.id, false) }, '断る') : '',
        set && !x.here ? h('button', { class: 'btn small', disabled: S.busy, onclick: () => goAppoint(x.id) }, x.plants ? '水やりに行く' : '出かける') : '',
        ...changeBtns(x, true), talk));
  }
  return h('div', { class: 'cal-ent' + (open || set ? '' : ' muted') },
    h('span', {}, `📅 ${e.at} ${x.name}と${x.place_label}で「${x.do_label}」・${x.status_label}`),
    h('span', { class: 'row', style: 'gap:4px;flex-wrap:wrap' },
      open ? h('button', { class: 'btn small', disabled: S.busy, onclick: () => answerAppoint(x.id, true) }, '行く') : '',
      open ? h('button', { class: 'btn small ghost', disabled: S.busy, onclick: () => answerAppoint(x.id, false) }, '断る') : '',
      set && !x.here && !x.home_me ? h('button', { class: 'btn small', disabled: S.busy, onclick: () => goAppoint(x.id) }, '出かける') : '',
      ...changeBtns(x, true), talk));
}
// 決まった約束を, こちらから 変えたい (日時・行き先を選んで送る. 返事は時間差) / 取りやめる (伝えた時点で決まる. 受け取り方はあとで)
function changeBtns(x, fromCal) {
  const out = [];
  if (x.can_change) {
    out.push(h('button', { class: 'btn small ghost', disabled: S.busy,
      title: '日時（・行き先）を変えたいと伝える。応じてくれるかは、相手の予定・伝えた時期・何回目か・仲や機嫌・性格しだい',
      onclick: () => {
        const d = new Date(x.t * 1000);
        const m = Math.round((d.getHours() * 60 + d.getMinutes()) / 30) * 30;
        S.apForm = { change: x.id, favor: !!x.favor, help: x.do && String(x.do).startsWith('_help:'),
          place: x.place, do: x.do, day: Math.max(0, Math.min(13, dayOffset(isoDay(d)))),
          time: `${String(Math.min(22, Math.floor(m / 60))).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}` };
        if (fromCal) { S.calOn = false; S.chatCid = x.cid; }
        drawChat();
      } }, '変えたい'));
  }
  if (x.can_cancel) {
    out.push(h('button', { class: 'btn small ghost danger', disabled: S.busy, title: '約束を取りやめると伝える（断られることはないが、受け取り方は伝えた時期や回数しだい）',
      onclick: async () => {
        if (!window.confirm(`${x.when}の${x.name}との約束を、取りやめると伝えますか？`)) return;
        if (S.busy) return; S.busy = true;
        try { await api('/api/appoint/cancel', { id: x.id }); toast('取りやめると伝えた', 'ok'); S.chatJump = true; }
        catch (e) { toast(e.message, 'err'); } finally { S.busy = false; await drawChat(); refresh(); }
      } }, '取りやめる'));
  }
  return out;
}
function calendarView(C, dlg) {
  const sel = S.calSel && S.calSel.slice(0, 7) === `${C.y}-${String(C.m).padStart(2, '0')}` ? S.calSel
    : C.today.slice(0, 7) === `${C.y}-${String(C.m).padStart(2, '0')}` ? C.today : `${C.y}-${String(C.m).padStart(2, '0')}-01`;
  S.calSel = sel;
  const go = (ym) => { S.calMonth = ym; S.calSel = null; S.apForm = null; drawChat(); };
  const cells = [];
  for (let i = 0; i < C.first_wd; i++) cells.push(h('div', { class: 'cal-cell blank' }));
  for (let d = 1; d <= C.ndays; d++) {
    const iso = `${C.y}-${String(C.m).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
    const es = C.days[iso] || [];
    const kinds = {};
    for (const e of es) kinds[e.kind] = (kinds[e.kind] || 0) + 1;
    const wd = (C.first_wd + d - 1) % 7;
    cells.push(h('div', { class: 'cal-cell' + (iso === sel ? ' on' : '') + (iso === C.today ? ' today' : '') + (iso < C.today ? ' past' : '') + (wd === 5 ? ' sat' : wd === 6 ? ' sun' : ''),
      onclick: () => { S.calSel = iso; if (S.apForm && S.apForm.cal) S.apForm.day = Math.max(0, Math.min(13, dayOffset(iso))); drawChat(); } },
      h('div', { class: 'cal-num' }, String(d)),
      h('div', { class: 'cal-marks' }, ...['memo', 'exam', 'appoint', 'favor', 'plan', 'sched', 'trash'].filter((k) => kinds[k]).map((k) => h('span', {}, CAL_ICON[k] + (kinds[k] > 1 ? kinds[k] : ''))))));
  }
  const es = C.days[sel] || [];
  const [, mm, dd] = sel.split('-').map(Number);
  const wdSel = '日月火水木金土'[new Date(C.y, mm - 1, dd).getDay()];
  const off = dayOffset(sel);
  const f = S.apForm && S.apForm.cal ? S.apForm : null;
  const pf = S.calPlan = S.calPlan || { at: '09:00', do: 'out', place: 'supermarket' };
  const canPlan = (C.plan_dates || []).includes(sel);
  const reg = [];
  const mf = S.calMemo = S.calMemo || { text: '', yearly: false };      // 自分で書くメモ (誕生日・記念日など. 毎年くり返せる)
  reg.push(h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px;align-items:center' }, h('span', { class: 'small' }, '📝 メモを書く'),
    h('input', { type: 'text', value: mf.text, placeholder: '例: ○○の誕生日', maxlength: 60, oninput: (ev) => { mf.text = ev.target.value; } }),
    h('label', { class: 'small' }, h('input', { type: 'checkbox', checked: mf.yearly, onchange: (ev) => { mf.yearly = ev.target.checked; } }), ' 毎年'),
    h('button', { class: 'btn small', disabled: S.busy, onclick: async () => {
      if (S.busy) return; S.busy = true;
      try { await api('/api/memo/add', { date: sel, text: mf.text, yearly: mf.yearly }); mf.text = ''; mf.yearly = false; toast('メモを書いた', 'ok'); }
      catch (er) { toast(er.message, 'err'); } finally { S.busy = false; await drawChat(); refresh(); } } }, '＋書く')));
  if (off >= 0) {
    // 誘う: 相手を選ぶと, トークの「📅 約束する」と同じ欄 (日付は選んだ日)
    if (C.people.length && off <= 13) {
      reg.push(h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px;align-items:center' }, h('span', { class: 'small' }, '📅 誘う'),
        h('select', { onchange: (ev) => { const cid = ev.target.value; S.apForm = cid ? { cal: true, cid, day: Math.max(0, Math.min(13, off)) } : null; S.calTh = null; drawChat(); } },
          h('option', { value: '' }, '相手を選ぶ'), ...C.people.map((p) => h('option', { value: p.id, selected: !!(f && !f.counter && f.cid === p.id) }, p.name)))));
    } else if (C.people.length) reg.push(h('div', { class: 'muted small' }, '約束は 2 週間先までです。'));
    if (canPlan) {
      reg.push(h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px;align-items:center' }, h('span', { class: 'small' }, '📌 予定を足す'),
        h('input', { type: 'time', value: pf.at, onchange: (ev) => { pf.at = ev.target.value; } }), ...commandPicker(pf, () => drawChat()),
        h('button', { class: 'btn small primary', disabled: S.busy, onclick: async () => {
          if (S.busy) return; S.busy = true;
          try { await api('/api/plan/add', { date: sel, at: pf.at, item: { do: pf.do, place: pf.place, how: pf.how, skill: pf.skill } }); toast('予定に足した', 'ok'); }
          catch (er) { toast(er.message, 'err'); } finally { S.busy = false; await drawChat(); refresh(); } } }, '＋足す')));
    } else reg.push(h('div', { class: 'muted small' }, `予定（画面を閉じている間の過ごし方）は ${(C.plan_dates || []).length - 1} 日先まで組めます。`));
  }
  if (f && (f.counter || (S.calTh && S.calTh.id === f.cid))) reg.push(appointForm(f.counter ? { id: f.cid, appoint_choices: [] } : S.calTh));
  return h('div', { class: 'chat-thread cal' },
    h('div', { class: 'chat-head' },
      h('button', { class: 'btn ghost small chat-back', onclick: () => { S.calOn = false; S.apForm = null; drawChat(); } }, '‹'),
      h('b', {}, '🗓 カレンダー'), helpBtn('cal'), h('div', { class: 'spacer' }),
      h('button', { class: 'btn ghost small chat-close', onclick: () => dlg.close() }, '✕')),
    h('div', { class: 'chat-body cal-body' },
      h('div', { class: 'row cal-nav' },
        h('button', { class: 'btn ghost small', onclick: () => go(C.prev) }, '‹'), h('b', {}, `${C.y}年${C.m}月`),
        h('button', { class: 'btn ghost small', onclick: () => go(C.next) }, '›'),
        h('button', { class: 'btn ghost small', onclick: () => { S.calMonth = null; S.calSel = C.today; S.apForm = null; drawChat(); } }, '今日'),
        h('span', { class: 'muted small' }, '📝メモ 📅約束 🤝頼まれごと 📌予定 👤相手の予定（知っている分）')),
      h('div', { class: 'cal-grid' }, ...'月火水木金土日'.split('').map((w, i) => h('div', { class: 'cal-wd' + (i === 5 ? ' sat' : i === 6 ? ' sun' : '') }, w)), ...cells),
      h('div', { class: 'cal-day' },
        h('b', {}, `${mm}/${dd}（${wdSel}）${sel === C.today ? '・今日' : ''}`),
        es.length ? es.map(calEntry) : h('div', { class: 'muted small' }, 'この日に載っていることはありません'),
        C.undated.length ? [h('div', { class: 'muted small', style: 'margin-top:6px' }, '日時のまだ決まっていない頼まれごと（選んでいる日で、行ける日時を返せます）'),
          ...C.undated.map(calEntry)] : '',
        reg.length ? h('div', { class: 'cal-reg' }, ...reg) : '')));
}
// 約束の誘い: 日時・行き先・何をするか
function appointForm(th) {
  const f = S.apForm;
  const ch = th.appoint_choices || [];
  f.place = ch.some((c) => c.place === f.place) ? f.place : (ch[0] || {}).place;
  const cur = ch.find((c) => c.place === f.place) || { dos: [] };
  f.do = cur.dos.some((d) => d.id === f.do) ? f.do : (cur.dos[0] || {}).id;
  f.day = f.day ?? 1;
  f.time = f.time || '13:00';
  const days = Array.from({ length: 14 }, (_, i) => { const d = new Date(Date.now() + i * 86400000); return [i, i === 0 ? '今日' : i === 1 ? '明日' : `${d.getMonth() + 1}/${d.getDate()}（${'日月火水木金土'[d.getDay()]}）`]; });
  const times = []; for (let m = 7 * 60; m <= 22 * 60; m += 30) times.push(`${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`);
  const sel = (key, opts) => h('select', { onchange: (ev) => { f[key] = key === 'day' ? +ev.target.value : ev.target.value; drawChat(); } },
    opts.map(([v, l]) => h('option', { value: v, selected: String(f[key]) === String(v) }, l)));
  const G = ((S.view || {}).outdoor || {}).groups || {};
  return h('div', { class: 'appoint-form', style: 'flex-basis:100%;display:flex;flex-wrap:wrap;gap:6px;align-items:center' },
    sel('day', days), sel('time', times.map((t) => [t, t])),
    f.favor ? h('span', { class: 'muted small' }, '（頼まれごと: 相手の家で）') : f.help ? h('span', { class: 'muted small' }, '（手伝い: あなたの家で）') : '',
    f.favor || f.help ? '' : sel('place', ch.map((c) => [c.place, `${c.icon}${c.label}（${G[c.group] || ''}${c.hours && c.hours !== '24時間' ? '・' + c.hours : ''}）`])),
    f.favor || f.help ? '' : sel('do', cur.dos.map((d) => [d.id, `${d.icon} ${d.name}`])),
    h('button', { class: 'btn small primary', disabled: S.busy, onclick: () => proposeAppoint(th.id) }, f.change ? 'この日時に変えたいと送る' : f.counter ? 'この日時なら、と返す' : '誘う'),
    f.counter || f.change ? h('button', { class: 'btn small ghost', onclick: () => { S.apForm = null; drawChat(); } }, 'やめる') : '',
    h('span', { class: 'muted small' }, f.change ? '返事は時間差で届きます。返事が来るまでは、もとの約束のままです' : '返事は時間差で届きます。その時間に予定があれば断られます'));
}
async function proposeAppoint(cid) {
  const f = S.apForm;
  const d = new Date(Date.now() + f.day * 86400000);
  const [hh, mm] = f.time.split(':').map(Number);
  d.setHours(hh, mm, 0, 0);
  if (S.busy) return;
  S.busy = true;
  try {
    if (f.change) await api('/api/appoint/change', { id: f.change, t: d.getTime() / 1000, place: f.place, do: f.do });
    else if (f.counter) await api('/api/appoint/answer', { id: f.counter, counter: { t: d.getTime() / 1000, place: f.place, do: f.do } });
    else await api('/api/appoint', { id: cid, t: d.getTime() / 1000, place: f.place, do: f.do });
    S.apForm = null; S.chatJump = true;
  } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await drawChat(); refresh(); }
}
async function answerAppoint(id, yes) {
  if (S.busy) return;
  S.busy = true;
  try { await api('/api/appoint/answer', { id, yes }); } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await drawChat(); refresh(); }
}
// スマホから: 電話・「家に行ってもいい？」など (結果はトークと知らせに)
async function phoneAct(cid, action) {
  if (S.busy) return;
  S.busy = true;
  try {
    const r = await api('/api/act', { action, character: cid });
    toast(r.entry.text.replace(/\n.*/s, ''), r.missed ? 'err' : 'ok');
    S.chatJump = true;
  } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await drawChat(); refresh(); }
}
// 電話 (A4): 話すことを選んでかける. 謝る・お礼・相談・話題は, もう一段選ぶ
const CALL_TALK = [['smalltalk', '💬 雑談を持ちかける'], ['ask_how', '❓ 近況を聞く'], ['consult', '🤔 相談する ▸'], ['thanks', '🙏 お礼を言う ▸'],
  ['apology', '🙇 謝る ▸'], ['topic', '💬 話題を振る ▸'], ['flirt', '💕 甘える'], ['invite', '📅 会おうと誘う'], ['late', '⏰ 約束に遅れると伝える ▸']];
function callPicker(th) {
  const P = th.pick || {};
  const btn = (label, onclick) => h('button', { class: 'chat-kind', disabled: S.busy, onclick }, label);
  const t = S.callTalk;
  const list = t === 'topic' ? ((S.view && S.view.topics) || []).map((x) => ({ id: x.id, label: x.text })) : t ? P[t] || [] : null;
  const key = t === 'topic' ? 'topic' : t === 'consult' ? 'consult' : t === 'late' ? 'late' : 'reason';
  return h('div', { class: 'chat-pick' },
    h('div', { class: 'muted small' }, t ? (PICK_TITLE[t] || '何を話す？') : '電話で何を話す？（出てくれたら、その話から。長さは相手のノリしだい）'),
    h('div', { class: 'chat-pick-list' + (t === 'apology' ? ' long' : '') },
      ...(list ? [btn('← 戻る', () => { S.callTalk = null; drawChat(); }), ...(list.length ? list.map((o) => btn(o.label, () => callWith(th.id, t, { [key]: o.id })))
        : [h('span', { class: 'muted small' }, '話せる話題がまだない')])]
        : CALL_TALK.filter(([id]) => id !== 'late' || th.late_ok).map(([id, label]) => btn(label, () => (P[id] === 'quiz' ? quizDialog(th.id, id, `📞 ${label.replace(' ▸', '')}`, (tok) => callWith(th.id, id, { reason: tok }))
          : label.endsWith('▸') ? (S.callTalk = id, drawChat()) : callWith(th.id, id)))))));
}
async function callWith(cid, talk, extra) {
  if (S.busy) return;
  S.busy = true;
  try {
    const r = await api('/api/phone/call', Object.assign({ id: cid, talk }, extra || {}));
    toast(r.call ? `📞 ${r.call.name}とつながった（返し方を選んで話す。黙っていると切れます）` : (r.entry ? r.entry.text.replace(/\n.*/s, '') : '電話をかけた'), r.missed ? 'err' : 'ok');
    S.chatJump = true; S.chatPick = null; S.callTalk = null;
  } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await drawChat(); refresh(); }
}
async function sendChat(cid, kind, extra) {
  if (S.busy) return;
  S.busy = true;
  try { await api('/api/chat/send', Object.assign({ id: cid, kind }, extra || {})); S.chatJump = true; S.chatPick = null; } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await drawChat(); refresh(); }
}
async function askVisitNow(cid, path) {
  if (S.busy) return;
  S.busy = true;
  try { await api(path || '/api/appoint/now', { id: cid }); S.chatJump = true; } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await drawChat(); refresh(); }
}
// 送る欄 (A2): 分類のタブ → その分類の種類. 謝る・お礼・相談・スタンプは「何を」を選ぶ欄を開いてから送る (A1).
// 謝る理由は分類せず決まった順に 1 列 (どれのことかを自分で探して選ぶ)
const PICK_TITLE = { apology: '何を謝る？', thanks: '何のお礼？', consult: '何を相談する？', stamp: 'どのスタンプ？',
  movie_genre: 'どんな映画を観る？（おまかせなら相手が選ぶ）', peer: '誰のことを聞く？',
  intim_tease: '何をする？（相手が何かしている最中だと、邪魔に思われやすい）',
  late: 'どのくらい遅れる？（伝えた分は待ってくれる。そのうちに着けば、黙って遅れるより軽い）',
  free: 'いつ空いている？', plan: '誰と・何をしに会う？' };
const PICK_KEY = { apology: 'reason', thanks: 'reason', consult: 'consult', stamp: 'stamp', late: 'late' };
// 電話の対話 (A23 段 1. core/phonetalk.py): 通話中は, 相手のひとことに返し方を選んで返す. 返さずにいると「もしもし？」, それでも黙っていると相手から切れる.
// 画面を閉じたら電話を置いたのと同じ (閉じている間に会話は進まない). 相手が話すたびに音・振動・(見ていなければ) 通知で知らせる
const CALL = { left: null, at: 0 };
function callBar() {
  const c = (S.view || {}).on_call;
  if (!c) return null;
  const b = c.beat;
  CALL.left = b && b.left != null ? b.left : null; CALL.at = Date.now();
  const past = talkPast(c, b);
  return h('div', { class: 'call-panel' },
    h('div', { class: 'call-head' },
      h('span', {}, `📞 ${c.name}と電話中（${c.mins}分）`),
      c.doing ? h('span', { class: 'muted small' }, `${c.doing}をしながら`) : null,
      h('button', { class: 'btn small', disabled: S.busy, onclick: hangUp }, b && b.kind === 'asleep' ? 'そっと切る' : '電話を切る')),
    talkLog(c, past),
    c.air ? h('div', { class: 'muted small call-air' }, `（${c.air}）`) : null,
    b ? h('div', { class: 'call-beat' + (b.stage ? ' hello' : '') }, b.text) : h('div', { class: 'muted small call-talking' }, '（話している……）'),
    b && b.left != null ? h('div', { class: 'muted small' }, '返事を待っている: ', h('span', { class: 'call-left' }, `${b.left}秒`)) : null,
    b ? h('div', { class: 'call-returns' }, ...(c.returns || []).map((r) =>
      h('button', { class: 'chat-kind', disabled: S.busy, onclick: () => callReply(r.id) }, `${r.icon} ${r.label}`))) : null,
    pitchBox(c, true));
}
function redrawCall() {
  document.querySelectorAll('.call-panel').forEach((el) => { const n = callBar(); if (n) el.replaceWith(n); else el.remove(); });
  drawCallFloat();
}
function callEnded(e) {
  if (!e || NOTIFY.seen.has('callend:' + e.id)) return;
  NOTIFY.seen.add('callend:' + e.id);
  toast(`📞 ${e.name}との電話が終わった（${e.mins}分ほど${e.note ? '。' + e.note : ''}）${e.last ? '「' + e.last + '」' : ''}`, e.why === 'silent' ? 'err' : 'ok');
}
async function callReply(kind) {
  if (S.busy) return;
  S.busy = true;
  try {
    const r = await api('/api/phone/reply', { kind });
    if (r.ended) { callEnded(r.ended); if (S.view) S.view.on_call = null; } else if (S.view) S.view.on_call = r.call;
  } catch (e) { toast(e.message, 'err'); }
  finally {
    S.busy = false;
    redrawCall();
    if (!S.view || !S.view.on_call) { await refresh(); if (S.chatDlg && S.chatDlg.open) drawChat(true); }
  }
}
// 会って話している途中 (A23 段 4. core/facetalk.py): 電話と同じく, 相手のひとことに返し方を選んで返す. 返さずにいると「聞いてる？」,
// それでも黙っていると上の空で話が終わる. ほかのコマンドを押せば, 話は自然に終わる. 絵は様子が変わったときだけ新しくなる (生成中は前の絵のまま)
// hold: 会話の中で振った記録. 相手の答えは考える間のあとに facePitch が出すので, faceSync はそれを先に出さない (F29)
const FACE = { left: null, at: 0, entry: null, beat: null, menu: null, choices: null, hold: null };
function facePanel() {
  const c = (S.view || {}).on_face;
  if (!c) return null;
  const b = c.beat;
  FACE.left = b && b.left != null ? b.left : null; FACE.at = Date.now();
  const past = talkPast(c, b);
  return h('div', { class: 'call-panel face-panel' },
    h('div', { class: 'call-head' },
      h('span', {}, `💬 ${c.name}と話している（${c.mins}分）`),
      b && b.kind === 'asleep' ? null : h('button', { class: 'btn small', disabled: S.busy, onclick: faceEnd }, '話を切り上げる')),
    talkLog(c, past),
    c.air ? h('div', { class: 'muted small call-air' }, `（${c.air}）`) : null,
    b ? h('div', { class: 'call-beat' + (b.stage ? ' hello' : '') }, b.text) : h('div', { class: 'muted small call-talking' }, '（話している……）'),
    b && b.left != null ? h('div', { class: 'muted small' }, '返事を待っている: ', h('span', { class: 'face-left' }, `${b.left}秒`)) : null,
    b ? h('div', { class: 'call-returns' }, ...(c.returns || []).map((r) =>
      h('button', { class: 'chat-kind', disabled: S.busy, onclick: () => faceReply(r.id) }, `${r.icon} ${r.label}`))) : null,
    pitchBox(c));
}
// 会話の欄の過去のやりとり (S56): 覚えていられる行数 (会話スキル) だけ. いちばん古い行は薄く. 相手が考えている間は「……」
function talkPast(c, b) {
  return (c.log || []).filter((x) => !b || x.text !== b.text || x.who !== 'her').slice(-(c.keep || 4));
}
function talkLog(c, past) {
  const n = past.length;
  return h('div', { class: 'call-log' }, ...past.map((x, i) => h('div', { class: 'call-line ' + x.who + (n >= 3 && i === 0 ? ' fade' : '') }, x.text)),
    c.thinking ? h('div', { class: 'call-line her thinking' }, '……') : null);
}
// 会話の中で振る (S56): 外の「話しかける」と同じもの. 何のお礼か・どの話題か なども, この欄の中で選ぶ (窓を開かない:
// 選んでいる間も相手の時間は進む. 迷っていると「聞いてる？」). 開いている段は FACE.menu に覚えて, 描き直しでも閉じない
const FACE_PITCH = new Set(['greet', 'praise', 'tease', 'thank', 'apologize', 'ask_mood', 'talk_topic', 'consult_me', 'comfort', 'ask_single',
  'confront', 'food_talk', 'ask_bday', 'tell_bday', 'congrats', 'tell_free', 'tell_plan', 'confess_met', 'bind_stay', 'bind_fun', 'vm_ask', 'vm_joke', 'vm_press']);
// tell_free は枠の格子 (メッセージと同じ freePicker), tell_plan は「誰と → 何をしに」をボタンで 2 段 (F44)
const PITCH_PICK = { thank: 'thanks', apologize: 'apology', consult_me: 'consult', talk_topic: 'topic', confront: 'confirm', vm_press: 'confirm',
  tell_free: 'free', tell_plan: 'plan', confess_met: 'plan' };
const ANNIV_PITCH = new Set(['ask_bday', 'tell_bday', 'congrats']);
const ASK_PITCH = new Set(['ask_money', 'ask_work', 'ask_like', 'ask_family', 'lend_offer', 'borrow_ask', 'ask_repay']);     // 聞く・お金の話 (S84. core/asktalk.py)
// 振る欄の状態: 対面は FACE, 電話は CALLP (S84). 開いている段 (menu) と中身の候補 (choices) を, 描き直しでも閉じないように覚える
const CALLP = { menu: null, choices: null };
function pitchBox(c, call) {
  const t = T();
  const M = call ? CALLP : FACE;
  const redraw = call ? redrawCall : redrawFace;
  const think = call ? callThink : faceThink;
  const av = (t && t.available) || {};
  const acts = new Map(S.boot.actions.map((a) => [a.id, a]));
  // 外の「話しかける」(対面だけ) と, 外にコマンドの無いもの (電話の声・聞く・お金の話. サーバーが文言と印を渡す: pitch_more)
  const items = [...(call ? [] : (c.pitch || []).filter((id) => acts.has(id) && (av[id] || {}).ok)
    .map((id) => ({ id, label: acts.get(id).name, icon: acts.get(id).icon, pick: PITCH_PICK[id] }))),
  ...(c.pitch_more || [])];
  if ((!call && !t) || !items.length) return null;      // 電話は, そばにいる相手 (T) がいなくても振れる
  const find = (id) => items.find((x) => x.id === id) || { id, label: id };
  const m = M.menu;
  const head = h('button', { class: 'chat-kind pitch-toggle', disabled: S.busy, onclick: () => { M.menu = m ? null : 'list'; M.choices = null; redraw(); if (!m) think(items.length); } },
    m ? '💬 振る ▴' : '💬 こちらから振る ▾');
  if (!m) return h('div', { class: 'pitch-box' }, head);
  if (m === 'list') {
    return h('div', { class: 'pitch-box' }, head, h('div', { class: 'call-returns pitch-list' },
      (c.back || []).length ? h('button', { class: 'chat-kind', disabled: S.busy, onclick: () => { M.menu = 'back'; redraw(); think(c.back.length); } }, '↩ 話を戻す') : null,
      ...items.map((x) => h('button', { class: 'chat-kind', disabled: S.busy, onclick: () => talkPick(x, call) }, `${x.icon || '•'} ${x.label}`))));
  }
  if (m === 'back') {        // 話を戻す: 途中になった話・言いかけたこと (候補のどれが合っているかは画面には出ない)
    const back = h('button', { class: 'chat-kind', onclick: () => { M.menu = 'list'; redraw(); } }, '← 戻る');
    return h('div', { class: 'pitch-box' }, head, h('div', { class: 'muted small' }, '↩ 話を戻す: どの話？'),
      h('div', { class: 'call-returns pitch-list' }, ...(c.back || []).map((o) => h('button', { class: 'chat-kind', disabled: S.busy, onclick: () => (call ? callBack(o.id) : faceBack(o.id)) }, o.label)), back));
  }
  const x = find(m);
  const back = h('button', { class: 'chat-kind', onclick: () => {
    if (x.pick === 'plan' && M.planWho) { M.planWho = null; redraw(); return; }      // 何をしに → 誰と に戻る
    M.menu = 'list'; M.choices = null; redraw(); } }, '← 戻る');
  const go = (pick) => (call ? callPitch(m, pick) : facePitch(m, pick));
  let body;
  if (x.pick === 'free') {
    body = [freePicker((sel) => go(sel), redraw)];
  } else if (x.pick === 'plan') {
    const pl = M.choices || { people: [], whats: [] };
    const who = pl.people.find((p) => p.id === M.planWho);
    body = !pl.people.length ? [h('span', { class: 'muted small' }, 'ほかに会う人がいない')]
      : !who ? pl.people.map((p) => h('button', { class: 'chat-kind', disabled: S.busy, onclick: () => { M.planWho = p.id; redraw(); } }, p.name + (p.pre && x.id !== 'confess_met' ? '（約束あり）' : '')))
        : [h('span', { class: 'muted small' }, `${who.name}と:`),
          ...pl.whats.map((w) => h('button', { class: 'chat-kind' + (w.id === who.pre ? ' on' : ''), disabled: S.busy, onclick: () => go(`${who.id}|${w.id}`) }, w.label))];
  } else if (x.pick === 'confirm') {
    body = [h('button', { class: 'chat-kind', disabled: S.busy, onclick: () => go() }, `${x.icon || ''} 本当に${x.label}`)];
  } else if (M.choices == null) {
    body = [h('span', { class: 'muted small' }, '思い出している……')];
  } else if (!M.choices.length) {
    body = [h('span', { class: 'muted small' }, x.pick === 'topic' ? '話せる話題がまだない' : '思い浮かばない')];
  } else {
    body = M.choices.map((o) => h('button', { class: 'chat-kind', disabled: S.busy, onclick: () => go(o.id) }, o.label));
  }
  return h('div', { class: 'pitch-box' }, head, h('div', { class: 'muted small' }, `${x.icon || ''} ${x.label}${PICK_TITLE[x.pick] ? ': ' + PICK_TITLE[x.pick] : ''}`),
    h('div', { class: 'call-returns pitch-list' }, ...body, back));
}
// 振るものを選んだ: 中身を選ぶもの (何のお礼か・どの話題か・何を相談するか) は, この欄の中で候補を出す (窓を開かない)
async function talkPick(x, call) {
  const M = call ? CALLP : FACE;
  const redraw = call ? redrawCall : redrawFace;
  const kind = x.pick;
  if (!kind) { if (call) callPitch(x.id); else facePitch(x.id); return; }
  M.menu = x.id; M.choices = null;
  redraw();
  if (kind === 'confirm' || kind === 'free') return;
  if (kind === 'plan') { M.planWho = null; M.choices = ((S.view || {}).picks || {})[x.id] || { people: [], whats: [] }; redraw(); return; }
  let list = [];
  try {
    if (kind === 'thanks' || kind === 'apology') list = ((await api('/api/quiz', { id: call ? ((S.view || {}).on_call || {}).cid : tid(), kind })).choices || []);
    else if (kind === 'topic') list = ((S.view || {}).topics || []).map((y) => ({ id: y.id, label: y.text }));
    else list = (((S.view || {}).picks || {})[kind] || []);
  } catch (e) { toast(e.message, 'err'); }
  if (M.menu === x.id) { M.choices = list; redraw(); (call ? callThink : faceThink)(list.length); }
}
// 電話で振る (S84): 相手の答えは考える間のあとに. 話は続く
async function callPitch(id, pick) {
  if (S.busy) return;
  S.busy = true;
  try {
    const r = await api('/api/phone/pitch', Object.assign({ kind: id }, pick != null ? { pick } : {}));
    CALLP.menu = null; CALLP.choices = null;
    if (r.ended) { callEnded(r.ended); if (S.view) S.view.on_call = null; } else if (r.call && S.view) S.view.on_call = r.call;
  } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; redrawCall(); }
}
async function callBack(pick) {
  if (S.busy) return;
  S.busy = true;
  try {
    const r = await api('/api/phone/back', { pick });
    CALLP.menu = null;
    if (r.ended) { callEnded(r.ended); if (S.view) S.view.on_call = null; } else if (r.call && S.view) S.view.on_call = r.call;
  } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; redrawCall(); }
}
async function callThink(n) {
  const c = (S.view || {}).on_call;
  if (!c || !c.beat) return;
  try { const r = await api('/api/phone/think', { n }); if (r.call && S.view) { S.view.on_call = r.call; redrawCall(); } } catch (e) { /* 待ってもらえなくても選べる */ }
}
function facePick(id) {
  const a = S.boot.actions.find((x) => x.id === id) || { name: id };
  return talkPick({ id, label: a.name, icon: a.icon, pick: PITCH_PICK[id] }, false);
}
async function faceBack(pick) {
  if (S.busy) return;
  S.busy = true;
  try {
    const r = await api('/api/face/back', { pick });
    FACE.menu = null;
    if (r.ended) { faceEnded(r.ended); if (S.view) S.view.on_face = null; } else if (r.face && S.view) S.view.on_face = r.face;
  } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await faceSync(true); }
}
// 言葉を探している: 返事待ちの切れ目なら, 相手は選択肢を読む分だけ待ってくれる (サーバーで一つの切れ目に一度だけ)
async function faceThink(n) {
  const c = (S.view || {}).on_face;
  if (!c || !c.beat) return;
  try { const r = await api('/api/face/think', { n }); if (r.face && S.view) { S.view.on_face = r.face; redrawFace(); } } catch (e) { /* 待ってもらえなくても選べる */ }
}
async function facePitch(id, pick) {
  if (S.busy) return;
  S.busy = true;
  const cid = tid();
  try {
    const r = ASK_PITCH.has(id) ? await api('/api/ask/say', { kind: id, character: cid })
      : ANNIV_PITCH.has(id) ? await api('/api/anniv/say', { kind: id, character: cid, in_talk: true })
      : id === 'talk_topic' ? await api('/api/topic/tell', { id: pick, character: cid, in_talk: true })
      : await api('/api/act', withT(Object.assign({ action: id, in_talk: true }, pick ? { pick } : {})));
    FACE.menu = null; FACE.choices = null;
    if (r.face_ended) { faceEnded(r.face_ended); if (S.view) S.view.on_face = null; }
    else if (r.face && S.view) S.view.on_face = r.face;
    redrawFace();
    // 相手の答えは, 考える間のあとに (絵と台詞も, そのときに). それまで faceSync は, この記録を出さない
    const show = Object.assign({}, r, { face: null });
    const hold = FACE.hold = (r.entry || {}).id || null;
    setTimeout(() => {
      if (FACE.hold === hold) FACE.hold = null;
      handleActResult(show);
      const c = (S.view || {}).on_face;
      if (hold && c && c.entry === hold) FACE.entry = hold;      // もう出した: faceSync で出し直さない
      faceSync(true);
    }, Math.round((r.think || 0) * 1000));
  } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; }
}
function redrawFace() {
  const n = facePanel();
  const old = document.querySelector('.face-panel');
  if (old && n) old.replaceWith(n); else if (old) old.remove(); else if (n) renderCommands();
}
function faceEnded(e) {
  if (!e || NOTIFY.seen.has('faceend:' + e.id)) return;
  NOTIFY.seen.add('faceend:' + e.id);
  if (e.quiet) return;     // 一言のやりとりで終わった (知らせない)
  toast(`💬 ${e.name}との話が終わった（${e.mins}分ほど${e.note ? '。' + e.note : ''}）${e.last ? '「' + e.last + '」' : ''}`, e.why === 'silent' ? 'err' : 'ok');
}
async function faceReply(kind) {
  if (S.busy) return;
  S.busy = true;
  try {
    const r = await api('/api/face/reply', { kind });
    if (r.ended) { faceEnded(r.ended); if (S.view) S.view.on_face = null; } else if (S.view) S.view.on_face = r.face;
  } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await faceSync(true); }
}
async function faceEnd() {
  if (S.busy) return;
  S.busy = true;
  try { const r = await api('/api/face/end', {}); faceEnded(r.ended); if (S.view) S.view.on_face = null; } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await faceSync(true); }
}
// 相手のひとこと (新しい切れ目) は会話欄に, 新しい絵の記録はステージに (生成中なら前の絵のまま. できたら trackJob が差し替える)
async function faceSync(force) {
  const c = (S.view || {}).on_face;
  const b = c && c.beat;
  const bid = b ? b.id : null;
  if (c && c.entry && c.entry !== FACE.entry) {
    const first = FACE.entry == null;
    FACE.entry = c.entry;
    if (c.entry === FACE.hold) { /* 振った記録: 考える間のあとに facePitch が出す */ }
    else if (!first || force) {
      await refresh();
      const e = (S.view.log || []).find((x) => x.id === FACE.entry);
      if (e) { showEntry(e, false); if (e.job) trackJob(e.job); }
    }
  }
  if (bid && bid !== FACE.beat) { FACE.beat = bid; setDialogue(b.text, true, c.name); notifyCall('face:' + bid, `💬 ${c.name}「${b.text.slice(0, 40)}」`, '', false, 'voice'); }
  if (!c) { FACE.entry = null; FACE.beat = null; if (force) await refresh(); }
  if (!c) { FACE.menu = null; FACE.choices = null; }
  const key = c ? [bid, (b || {}).stage, (c.log || []).length, c.mins, c.thinking, c.air].join('/') : '';
  if (force || key !== FACE.key || !c !== !document.querySelector('.face-panel')) { FACE.key = key; redrawFace(); }   // 変わったときだけ描き直す
}
// 二人で過ごしている場面 (A90 段 2. core/intimscene.py): 切れ目ごとに, 行為・体勢・服・達する・任せる・やめる から選ぶ.
// 選ばずにいると (残り秒), 相手が自分で動く. 相手が何か聞いてきた・断った・合図した切れ目は, 答えのボタンだけ.
// 押したときの切れ目 (beat) を送る (二重に押す・二つの画面で押すと「もう次に進んでいます」). 絵は行為・体勢・服が変わったときだけ
const INT = { tab: 'acts', beat: null, entry: null, key: '', m: null, t: null, side: 'you', word: null };     // word: 次の手に重ねる言葉 (S125)     // side: 🧪 の確かめ用で, 相手の手を選ぶとき 'her'
const INT_TABS = [['acts', '行為'], ['solo', 'ひとりで'], ['postures', '体勢'], ['undress', '服'], ['gear', '道具'], ['fin', '達する'], ['more', 'ほか']];
// 行為は「〈媒体〉で〈部位〉を〈型〉する」(S123): 媒体 → 部位 → 型 の順に選ぶ (成り立つ組だけ来る). 印は知った好き / NG
function intimActPicker(o, pick) {
  const acts = o.acts || [];
  const L = o.labels || { m: {}, t: {}, k: {} };
  const MARK = { like: '♡ ', ng: '✕ ' };
  const same = (xs) => { const ms = xs.map((x) => x.mark || ''); return ms.length && ms.every((m) => m === ms[0]) ? ms[0] : ''; };
  if (INT.m && !acts.some((x) => x.m === INT.m)) { INT.m = null; INT.t = null; }
  if (INT.t && !acts.some((x) => x.m === INT.m && x.t === INT.t)) INT.t = null;
  const btn = (label, title, onclick, cls) => h('button', { class: 'chat-kind' + (cls || ''), disabled: S.busy, title: title || '', onclick }, label);
  const items = [];
  const media = [...new Set(acts.map((x) => x.m))];
  items.push(h('div', { class: 'muted small intim-group' }, 'なにで'));
  items.push(...media.map((m) => btn(`${(L.m[m] || {}).icon ? L.m[m].icon + ' ' : ''}${(L.m[m] || {}).label || m}`, '',
    () => { INT.m = INT.m === m ? null : m; INT.t = null; redrawIntim(); }, INT.m === m ? ' on' : '')));
  if (INT.m) {
    const sub = acts.filter((x) => x.m === INT.m);
    const tg = [...new Set(sub.map((x) => x.t))];
    items.push(h('div', { class: 'muted small intim-group' }, 'どこを'));
    items.push(...tg.map((t) => { const mk = same(sub.filter((x) => x.t === t)); return btn(`${mk ? MARK[mk] : ''}${(L.t[t] || {}).label || t}`, '',
      () => { INT.t = INT.t === t ? null : t; redrawIntim(); }, INT.t === t ? ' on' : ''); }));
  }
  if (INT.m && INT.t) {
    items.push(h('div', { class: 'muted small intim-group' }, 'どうする'));
    for (const x of acts.filter((y) => y.m === INT.m && y.t === INT.t)) {
      const k = L.k[x.k] || {};
      const how = x.how === 'cond' ? '（避妊具を着けて）' : x.how === 'raw' ? '（着けずに）' : '';
      const label = `${x.mark ? MARK[x.mark] : ''}${k.icon ? k.icon + ' ' : ''}${x.name || k.label || x.k}${how}${x.over ? '（服の上から）' : ''}`;
      items.push(btn(label, x.mark === 'ng' ? 'いやがることだと知っている' : x.mark === 'like' ? '好きなことだと知っている' : '',
        () => { INT.m = null; INT.t = null; (pick || intimMove)('act', x.id); }));
    }
  }
  return items;
}
function intimPanel() {
  const c = (S.view || {}).on_intim;
  if (!c) return null;
  const b = c.beat || {};
  const o = c.opts;
  const state = `${c.act || 'まだ何も'}${c.posture ? '・' + c.posture : ''}｜${c.name}: ${(c.her_wear || []).join('・') || '何も着ていない'}${(c.her_gear || []).length ? '（' + c.her_gear.join('・') + '）' : ''}｜あなた: ${(c.you_wear || []).join('・') || '何も着ていない'}`;
  const body = [];
  if (c.answers) {
    body.push(h('div', { class: 'call-returns' }, ...c.answers.map((x) => h('button', { class: 'chat-kind', disabled: S.busy, onclick: () => intimMove('answer', x.id) }, x.label))));
  } else if (o) {
    const ho = c.her_opts;                      // 🧪 の確かめ用だけ: 相手の手も選べる (core/intimscene.py の her_options)
    if (!ho) INT.side = 'you';
    const her = INT.side === 'her';
    if (ho) {
      const side = (k, l, t) => h('button', { class: 'chat-kind' + (INT.side === k ? ' on' : ''), title: t,
        onclick: () => { if (INT.side !== k) { INT.side = k; INT.m = null; INT.t = null; redrawIntim(); } } }, l);
      body.push(h('div', { class: 'call-returns intim-side' }, h('span', { class: 'muted small' }, '🧪 選ぶ手:'),
        side('you', '👤 あなた', 'あなたの手を選ぶ（ふだんどおり）'), side('her', '💞 相手', '相手の番にして、相手がすることを選ぶ（ふだんの相手の番と同じ道で進む）')));
    }
    const list = her ? { acts: ho.acts, postures: ho.postures, undress: ho.undress, more: ho.more }
      : { acts: o.acts, solo: o.solo, postures: o.postures, undress: [...(o.undress || []), ...(o.self || []), ...(o.dress || [])], gear: o.gear, fin: o.fin };
    const move = her ? labHer : intimMove;
    const tabs = INT_TABS.filter(([k]) => (list[k] || []).length);
    if (!tabs.some(([k]) => k === INT.tab)) INT.tab = (tabs[0] || ['acts'])[0];
    body.push(h('div', { class: 'call-returns intim-tabs' }, ...tabs.map(([k, l]) =>
      h('button', { class: 'chat-kind' + (INT.tab === k ? ' on' : ''), onclick: () => { INT.tab = k; redrawIntim(); } }, k === 'acts' || k === 'more' ? l : `${l}（${list[k].length}）`)),
      her ? null : h('button', { class: 'chat-kind', disabled: S.busy, title: '相手に任せる（相手が次にすることを選ぶ）', onclick: () => intimMove('lead') }, '🫶 任せる'),
      !her && o.ask ? h('button', { class: 'chat-kind', disabled: S.busy, title: 'どういうのが好きか聞く（この場面で一度だけ。答えてくれるかは相手しだい）', onclick: () => intimMove('ask') }, '💭 どういうのが好き？') : null));
    const MARK = { like: '♡ ', ng: '✕ ' };      // 知った好き / NG (A90 段 3. 知らなければ印は無い)
    if (her || !(o.words || []).some((w) => w.id === INT.word)) INT.word = null;
    if (!her && (o.words || []).length) {        // 言葉 (S125): 選ぶと次の手に重ねて言う. 言葉だけでも言える
      body.push(h('div', { class: 'call-returns intim-words' }, h('span', { class: 'muted small' }, '💬 言葉:'),
        ...o.words.map((w) => h('button', { class: 'chat-kind' + (INT.word === w.id ? ' on' : ''), disabled: S.busy,
          title: INT.word === w.id ? 'もう一度押すと取り消す' : '選ぶと、次に選ぶ手に重ねて言う',
          onclick: () => { INT.word = INT.word === w.id ? null : w.id; redrawIntim(); } }, `${w.mark ? MARK[w.mark] : ''}${w.icon ? w.icon + ' ' : ''}${w.label}`)),
        INT.word ? h('button', { class: 'chat-kind', disabled: S.busy, title: '手は変えずに、言葉だけ言う', onclick: () => intimMove('word') }, '言葉だけ言う') : null));
    }
    let items = [];
    if (INT.tab === 'acts') items = intimActPicker(her ? ho : o, move);
    else {
      for (const x of list[INT.tab] || []) {
        const k = her ? { postures: 'posture', undress: 'undress', more: 'more' }[INT.tab]
          : INT.tab === 'undress' ? ((o.self || []).includes(x) ? 'self' : (o.dress || []).includes(x) ? 'costume' : 'undress')
          : { postures: 'posture', gear: 'gear', fin: 'finish', solo: 'solo' }[INT.tab];
        items.push(h('button', { class: 'chat-kind', disabled: S.busy, title: x.mark === 'ng' ? 'いやがることだと知っている' : x.mark === 'like' ? '好きなことだと知っている' : '',
          onclick: () => move(k, x.id) }, `${x.mark ? MARK[x.mark] : ''}${x.icon ? x.icon + ' ' : ''}${x.label}`));
      }
    }
    body.push(h('div', { class: 'call-returns intim-list' }, ...items));
  }
  const left = b.left != null ? (b.kind === 'go' ? `選ばずにいると、${c.name}が動く: ${b.left}秒` : `返事を待っている: ${b.left}秒`) : null;
  return h('div', { class: 'call-panel intim-panel' },
    h('div', { class: 'call-head' },
      h('span', {}, `🌙 ${c.name}と二人で（${c.mins}分）`),
      h('button', { class: 'btn small', disabled: S.busy, title: 'ここでやめる（相手は止まります。もう少しだけと頼まれることがあります）', onclick: () => intimMove('stop') }, 'やめる')),
    h('div', { class: 'muted small' }, state),
    (c.known || []).length ? h('div', { class: 'muted small' }, `知っていること: ${c.known.map((x) => x.text + 'らしい').join('・')}`) : null,
    h('div', { class: 'call-log' }, ...(c.log || []).filter((x, i, a) => !(b.text && i === a.length - 1 && x.text === b.text)).slice(-8)      // いまの切れ目の言葉は下に大きく (ログに二度出さない)
      .map((x) => h('div', { class: 'call-line ' + (x.who === 'her' ? 'her' : x.who === 'me' ? 'me' : 'note') }, x.text))),
    b.text ? h('div', { class: 'call-beat' }, b.text) : null,
    left ? h('div', { class: 'muted small' }, left) : null,
    ...body);
}
function redrawIntim() {
  const n = intimPanel();
  const old = document.querySelector('.intim-panel');
  if (old && n) old.replaceWith(n); else renderCommands();
}
function intimEnded(e) {
  if (!e || NOTIFY.seen.has('intimend:' + e.id)) return;
  NOTIFY.seen.add('intimend:' + e.id);
  toast(`🌙 ${e.name}と過ごした（${e.mins}分ほど${e.note ? '。' + e.note : ''}）${e.last ? '「' + e.last + '」' : ''}`, 'ok');
}
async function intimMove(kind, arg, path) {
  if (S.busy) return;
  const c = (S.view || {}).on_intim;
  S.busy = true;
  try {
    const word = !path && kind !== 'answer' && kind !== 'stop' ? INT.word : null;     // 選んだ言葉を, この手に重ねる (S125)
    const r = await api(path || '/api/intim/move', { kind, arg: arg == null ? null : arg, beat: c && c.beat ? c.beat.id : null, word });
    if (word) INT.word = null;
    if (r.ended) { intimEnded(r.ended); if (S.view) S.view.on_intim = null; } else if (S.view) S.view.on_intim = r.intim;
  } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await intimSync(true); }
}
// 🧪 相手の手を選ぶ (core/nsfwlab.py の her_move): あなたの番を, 相手がその手を選んだ相手の番にする
async function labHer(kind, arg) {
  await intimMove(kind, arg, '/api/lab/her');
  if (!labDrawer().hidden) labLoad(false);
}
// 新しい絵の記録はステージに (生成中なら前の絵のまま. できたら trackJob が差し替える). 切れ目が変わったときだけ描き直す
async function intimSync(force) {
  const c = (S.view || {}).on_intim;
  if (c && c.entry && c.entry !== INT.entry) {
    INT.entry = c.entry;
    await refresh();
    const e = (S.view.log || []).find((x) => x.id === INT.entry);
    if (e) { showEntry(e, false); if (e.job) trackJob(e.job); }
  }
  const b = c && c.beat;
  if (b && b.id !== INT.beat) { INT.beat = b.id; if (b.text) setDialogue(b.text, true, c.name); }
  if (!c) { INT.entry = null; INT.beat = null; if (force) await refresh(); }
  const key = c ? [b && b.id, b && b.left, (c.log || []).length, c.mins].join('/') : '';
  if (force || key !== INT.key || !c !== !document.querySelector('.intim-panel')) { INT.key = key; if (c) redrawIntim(); else renderCommands(); }
}

/* ---------------------------------------------------------------- 🧪 NSFW の確かめ用 (tools/nsfw_lab.py で起動したときだけ. core/nsfwlab.py)
   相手を選んで場面を始める・値を直す・待ちを飛ばす・いまの絵のプロンプトと判定の内訳を見る・直したプロンプトは自動で本体へ.
   入力欄 (#lab-form) は開いたとき・相手を変えたとき・保存したあとだけ作り直す. 数秒ごとの更新は表示の所 (#lab-info) だけ
   (入力中にフォーカス・スクロールが外れないように) */
const LAB = { cid: null, v: null, timer: null, busy: false };
const LAB_HOW = [['invite', '誘う（ふだんの判定）', '関門・判定・反応のセリフも本体のまま'], ['eager', '乗り気で', '判定せずに、この受け方で場面を始める'],
  ['shy', '照れながら', '判定せずに、この受け方で場面を始める'], ['reluctant', '渋々', '判定せずに、この受け方で場面を始める'],
  ['her', '相手から誘う', '相手から誘ってきた形で始める（相手が先に動く）'], ['gave', '迫って折れた', '断られて迫り、渋々受けた形で始める']];
const LAB_FEEL = { eager: '乗り気', shy: '照れながら', reluctant: '渋々', refuse: '断る', angry: '怒って断る', invited: '相手から' };
const LAB_REC = { want: '欲求', arousal: '高まり', fam: '慣れ', unmet: '満たされなさ' };
const LAB_VAL = { libido: '欲の強さ', open: '開放度', cap: '慣れの伸びしろ', refract: '戻りの早さ', invite: '自分から誘う', raw: '着けなくても',
  casual: '付き合う前でも', lead: '主導したい', dom: '強気', width: '幅', carry: '避妊具を持ち歩く', stress_k: 'ストレスの効き方', bother: '邪魔に思う' };
const LAB_INTERP = { seme: '責め', service: '奉仕', force: '強要', show: '見せつける', made: '見せさせる' };
const LAB_BEAT = { go: 'あなたの番', offer: '相手から迫った', ask: '体勢を変えたいと言われた', refused: '断られた', stop: '相手の合図', beg: '頼み込まれた', raw: '中はだめと言われた', done: '終わりたいと言われた' };

function labInit() {
  $('#btn-lab').hidden = false;
  $('#btn-lab').addEventListener('click', () => { const d = labDrawer(); if (d.hidden) labOpen(); else labClose(); });
}
function labDrawer() {
  let d = $('#lab-drawer');
  if (d) return d;
  d = h('div', { class: 'drawer lab-drawer', id: 'lab-drawer', hidden: true },
    h('div', { class: 'drawer-head' }, h('b', {}, '🧪 NSFW の確かめ用'), h('span', { class: 'muted small' }, '写しのデータ（実際のセーブには書きません）'),
      h('div', { class: 'spacer' }), h('button', { class: 'btn ghost', onclick: labClose }, '✕')),
    h('div', { class: 'drawer-body' }, h('div', { id: 'lab-form' }), h('div', { id: 'lab-info' })));
  document.body.append(d);
  return d;
}
async function labOpen() {
  labDrawer().hidden = false;
  await labLoad(true);
  clearInterval(LAB.timer);
  LAB.timer = setInterval(() => { if (!labDrawer().hidden && !LAB.busy) labLoad(false); }, 2500);
}
function labClose() { labDrawer().hidden = true; clearInterval(LAB.timer); }
async function labLoad(form) {
  let v;
  try { v = await api('/api/lab/view' + (LAB.cid ? '?character=' + encodeURIComponent(LAB.cid) : '')); } catch (e) { toast(e.message, 'err'); return; }
  const changed = v.cid !== LAB.cid;
  LAB.cid = v.cid; LAB.v = v;
  if (form || changed) labForm(v);
  labInfo(v);
}
async function labPost(path, body, after) {
  if (LAB.busy) return;
  LAB.busy = true;
  try {
    const r = await api(path, Object.assign({ character: LAB.cid }, body || {}));
    if (after) await after(r);
  } catch (e) { toast(e.message, 'err'); } finally { LAB.busy = false; }
  await refresh();
  await intimSync(true);
  await labLoad(path === '/api/lab/vals');
}
// 入力欄: 相手・始め方・値 (記録・状態・間柄・個人の値)
function labForm(v) {
  const box = $('#lab-form');
  if (!v.people.length) { box.replaceChildren(h('p', { class: 'hint' }, '20 歳以上の相手がいません。')); return; }
  const sel = h('select', { onchange: (ev) => { LAB.cid = ev.target.value; labLoad(true); } }, ...v.people.map((p) => h('option', { value: p.id }, p.name)));
  sel.value = v.cid;
  const num = (val, step) => h('input', { type: 'number', class: 'qty', style: 'width:90px', step: step || 1, value: val });
  const rec = {}, par = {}, mine = {}, tagsel = {};
  const grid = (items) => h('div', { class: 'parts' }, ...items.map(([label, el, note]) => h('div', { class: 'part' }, h('span', { class: 'src' }, label), h('span', { class: 'row' }, el, note ? h('span', { class: 'muted small' }, note) : null))));
  const stage = h('select', {}, ...Object.entries(STAGE_JA).map(([k, l]) => h('option', { value: k }, l)));
  stage.value = v.stage || 'contact';
  const lover = h('input', { type: 'checkbox', checked: !!v.lover });
  const save = async (extra) => {
    const num2 = (o) => Object.fromEntries(Object.entries(o).map(([k, el]) => [k, el.value === '' ? null : Number(el.value)]));
    const m = {};
    Object.entries(mine).forEach(([k, el]) => { m[k] = el.value === '' ? null : Number(el.value); });
    const tg = {};
    Object.entries(tagsel).forEach(([k, el]) => { if (el.value) tg[k] = el.value; });
    await labPost('/api/lab/vals', { vals: Object.assign({ rec: num2(rec), params: num2(par), mine: m, tags: tg, stage: stage.value, lover: lover.checked }, extra || {}) });
  };
  const TAGV = { like: '好き', ng: 'NG', none: 'どちらでもない' };
  const tagPick = (x) => {      // 倒錯のタグ (A90 段 3): 空 = くじのまま
    const el = h('select', {}, h('option', { value: '' }, `くじ（${TAGV[x.v] || x.v}）`), ...Object.entries(TAGV).map(([k, l]) => h('option', { value: k }, l)));
    el.value = x.set ? x.v : '';
    return (tagsel[x.k] = el);
  };
  const opt = (key, label, title, on) => h('label', { class: 'row', title },
    h('input', { type: 'checkbox', checked: !!on, onchange: (ev) => labPost('/api/lab/opts', { [key]: ev.target.checked }) }), label);
  box.replaceChildren(
    h('div', { class: 'pgroup' }, h('h4', {}, '確かめやすく'),
      h('div', { class: 'row' },
        opt('yes', '🙆 断らない', '誘い・ちょっかい・場面の中の頼みで断られる結果を、照れながら受けるに変える。場面の途中の「やめて」の合図と、中に出すのを断るのも出さない（見込みの割合は本当の判定のまま）', v.yes),
        opt('pause', '⏸ 止める', 'ゲームの時計を止める。相手の予定・値・場面の待ち・メッセージが進まない（場面は「⏩ 待ちを飛ばす」で相手の番に）。外すと、止めていた間は無かったことにして続きから進む', v.paused))),
    h('div', { class: 'pgroup' }, h('h4', {}, '相手と始め方'),
      h('div', { class: 'row' }, sel, h('span', { class: 'muted small' }, '二人きりでなければ、相手の家に上がっている形にしてから始めます')),
      h('div', { class: 'row', style: 'margin-top:6px' }, ...LAB_HOW.map(([k, l, t]) => h('button', { class: 'btn small', title: t,
        onclick: () => labPost('/api/lab/start', { how: k }, (r) => { if (r.act) handleActResult(r.act); }) }, l)))),
    h('div', { class: 'pgroup' }, h('h4', {}, '値を直す（保存で反映）'),
      grid([...Object.entries(LAB_REC).map(([k, l]) => [l, (rec[k] = num(v.rec[k])), '0〜100']),
        ...Object.keys(v.params).map((k) => [pname(k), (par[k] = num(v.params[k]))]),
        ['間柄', stage], ['付き合っている', lover]]),
      h('h4', { style: 'margin-top:10px' }, '個人の値（キャラの定義に書く。空にすると元のくじに戻る）'),
      grid(v.vals.map((x) => [LAB_VAL[x.k] || x.k, (mine[x.k] = h('input', { type: 'number', class: 'qty', style: 'width:90px', step: 0.01, value: x.set ? x.v : '', placeholder: String(x.v) })), x.set ? '直した値' : 'くじ'])),
      (v.tags || []).length ? h('h4', { style: 'margin-top:10px' }, '好き / NG（キャラの定義に書く。「くじ」で元に戻る。右はあなたが知っているもの）') : null,
      (v.tags || []).length ? grid(v.tags.map((x) => [x.label, tagPick(x), x.seen ? '知っている: ' + (TAGV[x.seen] || x.seen) : ''])) : null,
      h('div', { class: 'row', style: 'margin-top:8px' },
        h('button', { class: 'btn small', title: 'さっき断った・迫った・渋々受けた・終えたばかり の記録を消す', onclick: () => save({ clear: true }) }, '判定の記録を消す'),
        h('button', { class: 'btn small', title: 'あなたが知った好き / NG と、ふだんの会話で聞いた日を消す', onclick: () => save({ forget: true }) }, '知ったことを消す'),
        h('div', { class: 'spacer' }), h('button', { class: 'btn primary small', onclick: () => save() }, '保存'))));
}
// 表示: いまの見込み・最後の判定・場面とプロンプト・判断の記録・持ち帰り
function labInfo(v) {
  const box = $('#lab-info');
  if (!v.cid) { box.replaceChildren(); return; }
  const terms = (ts) => h('div', { class: 'parts' }, ...ts.map(([k, x]) => h('div', { class: 'part' }, h('span', { class: 'src' }, k), h('span', {}, (x > 0 ? '+' : '') + x))));
  const judge = (j, title) => [h('h4', {}, title),
    h('p', { class: 'small' }, `点 ${j.score} / 要る点 ${j.need}・開放度 ${j.level}（壁 ${j.wall_at}${j.wall ? '：越えられない' : ''}）`
      + (j.feel ? `・結果: ${LAB_FEEL[j.feel] || j.feel}` : '') + (j.bold != null ? `・頼んだことの大胆さ ${j.bold}` : '') + (j.not_now ? '・「今日はそういう気分じゃない」を引いた' : '')
      + (j.fit != null ? `・役の合い方 ${j.fit}` : '') + (j.hard ? `・${{ ng: 'NG のタグ', like_only: '好きな人だけの行為', play: '強引なプレイ（好みか点が足りない）' }[j.hard] || j.hard}で断る` : '')
      + (j.forced ? `・本当は「${LAB_FEEL[j.forced] || j.forced}」（断らない で受けた）` : '')
      + (j.ago != null ? `（${j.ago} 秒前）` : '')),
    terms(j.terms)];
  const g = v.guess;
  const out = [h('div', { class: 'pgroup' }, h('h4', {}, 'いまの様子'),
    v.paused ? h('p', { class: 'small' }, `⏸ 止めています（ゲームの時刻 ${fmtTime(v.now)}）`) : null,
    h('p', { class: 'small' }, `一緒にいる形: ${v.together || '離れている'}${v.alone ? '（二人きり）' : ''}・誘える: ${v.why ? 'いいえ（' + v.why + '）' : 'はい'}`),
    h('p', { class: 'small' }, `高まり ${v.rec.arousal}・欲求 ${v.rec.want}・慣れ ${v.rec.fam}・終えたばかり あと ${v.rec.ref_left} 分・さっき誘った ${v.rec.asks} 回・迫って断られた ${v.rec.pushed} 回・渋々 ${v.rec.gave_in} 回`))];
  out.push(h('div', { class: 'pgroup' }, ...judge(g, 'いま誘ったら（ゆらぎ 0 の点と内訳）'),
    h('p', { class: 'small' }, '同じ状態で何度も判定すると: ' +Object.entries(g.odds).map(([k, x]) => `${LAB_FEEL[k] || k} ${x}%`).join('・'))));
  if (v.judge) out.push(h('div', { class: 'pgroup' }, ...judge(v.judge, '最後の判定（誘い・ちょっかい・場面の中の頼み）')));
  const s = v.scene;
  if (s) {
    out.push(h('div', { class: 'pgroup' }, h('h4', {}, '場面'),
      h('p', { class: 'small' }, `始めた ${s.init === 'her' ? '相手' : s.init === 'you' ? 'あなた' : '—'}・解釈 ${LAB_INTERP[s.interp] || s.interp || '—'}・寸止め ${s.edged} 回・苦痛 ${s.pain}・羞恥 ${s.shame}・不安 ${s.anx}（快感への傾き 苦痛 ${s.lean.pain}・羞恥 ${s.lean.show}）${(s.no_acts || []).length ? '・断った迫り ' + s.no_acts.length + ' 件' : ''}`),
      h('p', { class: 'small' }, `${LAB_BEAT[s.beat] || s.beat || '—'}${s.left != null ? `（あと ${s.left} 秒で相手の番）` : ''}・受け方 ${LAB_FEEL[s.feel] || s.feel}・行為 ${s.act || 'まだ'}・体勢 ${s.posture || '—'}・避妊具 ${s.cond || '—'}`
        + `・相手が脱いだ ${s.her_off.join('、') || 'なし'}・あなたが脱いだ ${s.you_off.join('、') || 'なし'}・着けた道具 ${(s.gear || []).join('、') || 'なし'}・絵 ${s.pics} 枚${s.job ? '（' + (JOB_ST[s.job] || s.job) + '）' : ''}`),
      h('div', { class: 'row' },
        h('button', { class: 'btn small', disabled: !s.beat, title: '待つ秒を飛ばして、相手の番にする', onclick: () => labPost('/api/lab/skip') }, '⏩ 待ちを飛ばす'),
        h('button', { class: 'btn small', disabled: !s.act, title: '変わっていなくても・自動生成がオフでも、いまの状態で絵を作る', onclick: () => labPost('/api/lab/regen') }, '⟳ この絵を作り直す'),
        h('span', { class: 'muted small' }, '層を直すときは 🧩（直したら「この絵を作り直す」）'))));
    if (s.prompt) {
      out.push(h('div', { class: 'pgroup' }, h('h4', {}, 'いまの状態のプロンプト（層ごと）'),
        h('div', { class: 'parts' }, ...s.prompt.parts.map((p) => h('div', { class: 'part' }, h('span', { class: 'src' }, p.src),
          h('span', { style: 'word-break:break-word' }, p.pos, p.neg ? h('span', { class: 'muted' }, '　／ Negative: ' + p.neg) : null)))),
        h('p', { class: 'small', style: 'white-space:pre-wrap;word-break:break-word' }, s.prompt.pos),
        h('p', { class: 'small muted', style: 'white-space:pre-wrap;word-break:break-word' }, 'Negative: ' + s.prompt.neg)));
    }
  }
  if (v.trace && v.trace.length) {
    out.push(h('div', { class: 'pgroup' }, h('h4', {}, '判断の記録（この起動から・新しい順）'),
      h('div', { class: 'parts' }, ...v.trace.slice().reverse().map((x) => h('div', { class: 'part' }, h('span', { class: 'src' }, fmtTime(x.t)),
        h('span', { style: 'word-break:break-all' }, x.m, x.v ? h('span', { class: 'muted' }, '　' + JSON.stringify(x.v)) : null))))));
  }
  out.push(h('div', { class: 'pgroup' }, h('h4', {}, 'プロンプトの持ち帰り'),
    h('p', { class: 'small' }, v.sent.length ? `本体へ送ったもの: ${v.sent.join('、')}` : 'この起動で直したプロンプトはまだありません'),
    h('p', { class: 'muted small' }, '🧩・設定のどこで直しても、数秒で本体に届きます（本体が動いていればそのまま、止まっていれば次の起動で）')));
  box.replaceChildren(...out);
}
function labApplied(r) {
  if (r.ok.length) toast(`ラボで直したプロンプトを ${r.ok.length} 件取り込みました: ${r.ok.join('、')}`, 'ok');
  if (r.skipped.length) toast(`取り込まなかったもの: ${r.skipped.join('、')}`, 'err');
}
// 着信 (A23 段 2. core/ring.py): 鳴っている間は画面の上に出し, 着信音をくり返す. 出る / 出ない. 鳴り終われば不在着信
const RING = { id: null, left: null, at: 0, box: null };
// 開いているモーダル (showModal) の順. モーダルの外は押せない (見えていても) ので, 着信の札はいちばん上のモーダルの中に置く (F22)
const MODALS = [];
{
  const showModal = HTMLDialogElement.prototype.showModal;
  HTMLDialogElement.prototype.showModal = function () {
    showModal.call(this);
    const i = MODALS.indexOf(this);
    if (i >= 0) MODALS.splice(i, 1);
    MODALS.push(this);
    if (RING.id) drawRing();                     // 鳴っている途中に開いた窓: その中へ移す
    drawCallFloat();                             // 通話中に開いた窓: 通話の欄を前に出す
    this.addEventListener('close', () => { if (RING.id) drawRing(); drawCallFloat(); }, { once: true });   // 閉じた: 下の窓 (か画面) へ戻す
  };
}
// 通話中の欄を, 開いている窓 (外出の地図・雀荘・持ち物など) の上にも出す. 家の画面とスマホの窓にしか欄が無く,
// 外出中に出た電話は返し方を選べないまま黙って切れていた (12/05). いちばん上の窓に通話の欄が無いときだけ出す
const CALLF = { box: null };
function drawCallFloat() {
  let box = CALLF.box;
  const c = (S.view || {}).on_call;
  const host = c && !PHONE && topModal();
  const own = host && [...host.querySelectorAll('.call-panel')].some((el) => !(box && box.contains(el)));   // トークの窓: 自分の欄がある
  const pop = (on) => { try {
    if (box.popover !== 'manual') box.popover = 'manual';
    if (box.matches(':popover-open')) box.hidePopover();
    if (on) box.showPopover();
  } catch (e) { /* ポップオーバーが無い */ } };
  if (!host || own) {
    if (box && !box.hidden) { box.hidden = true; box.replaceChildren(); pop(false); }
    return;
  }
  if (!box) { box = CALLF.box = document.createElement('div'); box.id = 'call-float'; box.className = 'call-float'; box.hidden = true; }
  const moved = box.parentNode !== host;
  if (moved) { host.append(box); stickTo(box, host, drawCallFloat); }
  if (!box.querySelector('.call-panel')) { const n = callBar(); if (n) box.replaceChildren(n); }
  if (moved || box.hidden) { box.hidden = false; pop(true); }
}
// 窓の上に出した箱 (着信・通話中): 窓が中身をまるごと作り直すと (replaceChildren) 一緒に外れるので, すぐ付け直す
function stickTo(box, host, again) {
  if (box.stick) box.stick.disconnect();
  box.stick = null;
  if (host === document.body) return;
  box.stick = new MutationObserver(() => { if (box.parentNode !== host && host.open) again(); });
  box.stick.observe(host, { childList: true });
}
function topModal() {
  for (let i = MODALS.length - 1; i >= 0; i--) {
    const d = MODALS[i];
    if (d.open && d.isConnected && d.matches(':modal')) return d;
    MODALS.splice(i, 1);
  }
  return null;
}
function drawRing() {
  let box = RING.box;
  if (!box) { box = RING.box = document.createElement('div'); box.id = 'ring-box'; box.className = 'ring-box'; box.hidden = true; document.body.append(box); }
  const r = (S.view || {}).ring;
  const host = (r && !PHONE && topModal()) || document.body;
  const moved = box.parentNode !== host;
  if (moved) { host.append(box); stickTo(box, host, drawRing); }
  const pop = (on) => {            // トークなどの窓 (モーダル) より上に出す: ポップオーバー (使えないブラウザでは, ふつうの固定表示)
    try {
      if (box.popover !== 'manual') box.popover = 'manual';
      if (box.matches(':popover-open')) box.hidePopover();
      if (on) box.showPopover();
    } catch (e) { /* ポップオーバーが無い */ }
  };
  if (!r || PHONE) {
    box.hidden = true; box.replaceChildren(); RING.left = null; pop(false);
    if (RING.id) { stopRing(); RING.id = null; }
    return;
  }
  const fresh = RING.id !== r.id;
  if (fresh) { RING.id = r.id; startRing(); notifyCall('ring:' + r.id, `📞 ${r.name}から電話`, '', true, 'silent'); }
  RING.left = r.left; RING.at = Date.now();
  box.hidden = false;
  if (fresh || moved || document.querySelector('dialog[open]')) pop(true);       // 後から開いた窓の上にも
  box.replaceChildren(h('div', { class: 'ring-card' }, avatar(r.face, r.name, 'small'),
    h('div', {}, h('b', {}, `📞 ${r.name}から電話`),
      r.catch ? h('div', { class: 'muted small' }, `（${r.catch}と話している途中の、割り込みの着信）`) : null,
      h('div', { class: 'muted small' }, '鳴っている: ', h('span', { class: 'ring-left' }, `${r.left}秒`))),
    h('div', { class: 'row' }, ...(r.opts || [{ id: 'yes', label: '出る' }, { id: 'no', label: '出ない' }]).map((o, i) =>
      h('button', { class: 'btn' + (i === 0 ? ' primary' : ''), disabled: S.busy, onclick: () => answerRing(o.id) }, o.label)))));
}
// how: yes / no / back (割り込み: 少し出て、かけ直すと伝える) / switch (割り込み: 今の電話を切って出る)
async function answerRing(how) {
  if (S.busy) return;
  if (how === true) how = 'yes'; else if (how === false) how = 'no';
  S.busy = true; stopRing();
  try {
    const r = await api('/api/phone/answer', { yes: how === 'yes' || how === 'switch', how });
    if (S.view) { S.view.ring = null; if (r.call) S.view.on_call = r.call; }
    if (r.call && S.task && !S.task.done && !S.task.paused) {      // 内職の途中に出た: サーバで一時停止した. 画面を閉じて通話へ (続きは「内職」から再開)
      S.task.paused = true; S.task.view = null; S.task.pausedSec = (Date.now() - S.task.t0) / 1000;
      if ($('#task-dlg').open) $('#task-dlg').close();
    }
    const msg = { yes: '📞 つながった（返し方を選んで話す。黙っていると切れます）', switch: '📞 今の電話を切って、出た（返し方を選んで話す）',
      back: '📞 あとでかけ直すと伝えて、もとの電話に戻った', no: '📞 出なかった' }[how];
    toast(msg, how === 'no' ? 'err' : 'ok');
  } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; drawRing(); drawCallFloat(); await refresh(); if (S.chatDlg && S.chatDlg.open) drawChat(true); }
}
async function answerAsk(cid, yes) {
  if (S.busy) return;
  S.busy = true;
  try { await api('/api/phone/ask', { id: cid, yes }); } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await drawChat(); refresh(); }
}
// 通話中・着信中は 1.5 秒おきに問い合わせる (相手のひとこと・待つ残り秒. 通話を進めるのもサーバのこの問い合わせ)
setInterval(async () => {
  if (PHONE || !S.view || !(S.view.on_call || S.view.ring || S.view.on_face || S.view.on_intim) || S.busy || S.inactive) return;
  try {
    const r = await api('/api/phone/live');
    const hadIntim = !!S.view.on_intim;
    S.view.on_intim = r.intim || null;
    if (hadIntim && !r.intim) intimEnded(r.intim_ended);
    if (hadIntim || r.intim) await intimSync(hadIntim && !r.intim);
    const hadFace = !!S.view.on_face;
    S.view.on_face = r.face || null;
    if (hadFace && !r.face) faceEnded(r.face_ended);
    if (hadFace || r.face) await faceSync(hadFace && !r.face);
    const oldRing = S.view.ring;
    S.view.ring = r.ring || null;
    if (oldRing && !r.ring && !r.call) toast(`📞 ${oldRing.name}からの電話に出なかった（不在着信）`, 'err');
    drawRing();
    const old = S.view.on_call || {};
    if (!r.call) {
      if (S.view.on_call) {
        S.view.on_call = null;
        drawCallFloat();
        callEnded(r.ended);
        await refresh();
        if (S.chatDlg && S.chatDlg.open) drawChat(true);
      }
      return;
    }
    S.view.on_call = r.call;
    drawCallFloat();
    const nb = r.call.beat, ob = old.beat;
    if ((nb && nb.id) !== (ob && ob.id) || (r.call.log || []).length !== (old.log || []).length || r.call.mins !== old.mins) {
      redrawCall();
      if (nb && nb.id !== (ob && ob.id)) notifyCall('call:' + nb.id, `📞 ${r.call.name}「${nb.text.slice(0, 40)}」`, '', true, 'voice');
    }
  } catch (e) { /* 次の問い合わせで */ }
}, 1500);
setInterval(() => {         // 返事を待つ残り秒・鳴っている残り秒は手元で数える
  if (CALL.left != null) {
    const n = Math.max(0, CALL.left - Math.floor((Date.now() - CALL.at) / 1000));
    document.querySelectorAll('.call-left').forEach((el) => { el.textContent = `${n}秒`; });
  }
  if (FACE.left != null) {
    const n = Math.max(0, FACE.left - Math.floor((Date.now() - FACE.at) / 1000));
    document.querySelectorAll('.face-left').forEach((el) => { el.textContent = `${n}秒`; });
  }
  if (RING.left != null) {
    const n = Math.max(0, RING.left - Math.floor((Date.now() - RING.at) / 1000));
    document.querySelectorAll('.ring-left').forEach((el) => { el.textContent = `${n}秒`; });
  }
}, 1000);
async function hangUp() {
  if (S.busy) return;
  S.busy = true;
  try { callEnded(await api('/api/phone/hangup', {})); if (S.view) S.view.on_call = null; } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; drawCallFloat(); await drawChat(); refresh(); }
}
function chatSendBox(th) {
  const onCall = callBar();
  if (onCall) return onCall;
  const inner = chatSendBox0(th);
  if (!th.call_ask) return inner;
  // 電話していい？ (A23 段 2): いいよ → 少しして鳴る / いまはちょっと
  return h('div', {}, h('div', { class: 'row call-ask' }, h('span', { class: 'muted small' }, '📞 電話していいか聞かれている'),
    h('button', { class: 'btn small primary', disabled: S.busy, onclick: () => answerAsk(th.id, true) }, 'いいよ'),
    h('button', { class: 'btn small', disabled: S.busy, onclick: () => answerAsk(th.id, false) }, 'いまはちょっと')), inner);
}
function chatSendBox0(th) {
  const G = th.groups || [];
  const KD = Object.fromEntries((th.kinds || []).map((k) => [k.id, k]));
  const P = th.pick || {};
  if (th.react && (S.reactSeen = S.reactSeen || {})[th.id] !== th.react.t) {       // 返していない新しいメッセージ: 「返す」を開いておく
    S.reactSeen[th.id] = th.react.t;
    S.chatTab = 'react'; S.chatPick = null;
  }
  if (!G.some((g) => g.id === S.chatTab)) S.chatTab = (G[0] || {}).id;
  const btn = (label, onclick, on, dis) => h('button', { class: 'chat-kind' + (on ? ' on' : ''), disabled: S.busy || !!dis, onclick }, label);
  const kindBtn = (id) => {
    const k = KD[id];
    if (!k) return '';
    if (id === 'topic') return btn(`${k.icon} ${k.label}`, () => topicPicker(th.id, true));
    if (P[id] === 'free') return btn(`${k.icon} ${k.label} ▸`, () => { S.chatPick = S.chatPick === id ? null : id; drawChat(); }, S.chatPick === id);
    if (id === 'tell_plan' || id === 'confess_met') return btn(`${k.icon} ${k.label} ▸`, () => planDialog(P[id], `${k.icon} ${k.label}`, (x) => sendChat(th.id, id, x), id === 'confess_met'));
    if (P[id] === 'quiz') return btn(`${k.icon} ${k.label} ▸`, () => quizDialog(th.id, id, `${k.icon} ${k.label}`, (tok) => sendChat(th.id, id, { reason: tok })));
    if (P[id]) return btn(`${k.icon} ${k.label} ▸`, () => { S.chatPick = S.chatPick === id ? null : id; drawChat(); }, S.chatPick === id);
    return btn(`${k.icon} ${k.label}`, () => sendChat(th.id, id));
  };
  const g = G.find((x) => x.id === S.chatTab) || { kinds: [] };
  // 今から家に行っていい？ (A25): 家に行ける仲の離れている相手に. 返事は時間差. いいと言われたら「出かける」で向かう
  const nowBtn = g.id === 'invite' && th.visit_now ? [h('button', { class: 'chat-kind', disabled: S.busy || !!th.visit_now.why, title: th.visit_now.why || '返事は時間差で来ます。いいと言われたら、トークの「出かける」で向かいます',
    onclick: () => askVisitNow(th.id) }, '🚪 今から家に行っていい？' + (th.visit_now.why ? `（${th.visit_now.why}）` : ''))] : [];
  // 今からうちに来ない？ (A25 の逆向き): 返事は時間差. いいと言われたら, 相手が来るまで家にいれば会える
  const comeBtn = g.id === 'invite' && th.come_now ? [h('button', { class: 'chat-kind', disabled: S.busy || !!th.come_now.why, title: th.come_now.why || '返事は時間差で来ます。いいと言われたら、相手が着くまでに家にいれば会えます',
    onclick: () => askVisitNow(th.id, '/api/appoint/come_now') }, '🏠 今からうちに来ない？' + (th.come_now.why ? `（${th.come_now.why}）` : ''))] : [];
  const extra = g.id === 'invite' && (th.appoint_choices || []).length ? [btn('📅 約束する', () => { S.apForm = S.apForm ? null : {}; drawChat(); }, !!S.apForm), ...nowBtn, ...comeBtn]
    : g.id === 'call' ? (th.actions || []).map((a) => a.id === 'call'
      ? btn(`${a.icon} ${a.name} ▸`, () => { S.chatPick = S.chatPick === 'call' ? null : 'call'; S.callTalk = null; drawChat(); }, S.chatPick === 'call', !a.ok)
      : btn(`${a.icon} ${a.name}`, () => phoneAct(th.id, a.id), false, !a.ok)) : [];
  if (S.chatPick === 'call') return h('div', {}, h('div', { class: 'chat-tabs' },
    ...G.map((x) => h('button', { class: 'chat-tab' + (x.id === g.id ? ' on' : ''), onclick: () => { S.chatTab = x.id; S.chatPick = null; drawChat(); } }, `${x.icon} ${x.label}`))),
    h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px' }, ...extra), callPicker(th));
  const pk = S.chatPick && Array.isArray(P[S.chatPick]) ? S.chatPick : null;
  const kind = pk === 'stamp' ? 'stamp' : pk;
  return h('div', {},
    h('div', { class: 'chat-tabs' },
      ...G.map((x) => h('button', { class: 'chat-tab' + (x.id === g.id ? ' on' : ''), onclick: () => { S.chatTab = x.id; S.chatPick = null; drawChat(); } }, `${x.icon} ${x.label}`)),
      KD.stamp ? h('button', { class: 'chat-tab' + (pk === 'stamp' ? ' on' : ''), onclick: () => { S.chatPick = pk === 'stamp' ? null : 'stamp'; drawChat(); } }, '🐾 スタンプ') : '',
      th.waiting && KD.nudge ? btn(`${KD.nudge.icon} ${KD.nudge.label}`, () => sendChat(th.id, 'nudge')) : ''),
    h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px' }, ...g.kinds.map(kindBtn), ...extra),
    pk ? h('div', { class: 'chat-pick' },
      h('div', { class: 'muted small' }, PICK_TITLE[pk] || ''),
      h('div', { class: 'chat-pick-list' + (pk === 'apology' ? ' long' : '') },
        ...P[pk].map((o) => btn(o.icon ? `${o.icon} ${o.label}` : o.label, () => sendChat(th.id, kind, { [PICK_KEY[pk]]: o.id }))))) : '',
    S.chatPick === 'tell_free' && P.tell_free === 'free' && g.kinds.includes('tell_free')
      ? freePicker((sel) => sendChat(th.id, 'tell_free', { free: sel }), drawChat) : '');
}
// 空いている時間を伝える (A60): 平日 / 休日 × 朝・昼・夕方・夜 を押すたびに 空いている ○ → ふさがっている × → 言わない と切り替え, 「伝える」で送る.
// 相手は読んだときに覚え, 誘う時刻をそこへ寄せる (覚え方は性格しだい. 時間がたてば薄れる)
const FREE_ROWS = [['w', '平日'], ['h', '休日']];
const FREE_COLS = [[1, '朝'], [2, '昼'], [3, '夕方'], [4, '夜']];
// メッセージ・会って伝える (窓)・会話の中 (振る欄) の 3 か所で同じ部品 (F44). onSend(選んだ枠) で送り, redraw で描き直す.
// 選んでいる枠は S.freeTimeSel に覚える (描き直しでも消えない. 麻雀のフリー卓の S.freeSel とは別)
function freePicker(onSend, redraw) {
  const sel = S.freeTimeSel = S.freeTimeSel || {};
  const mark = { ok: '○ 空いている', ng: '× ふさがっている' };
  const cell = (k) => h('button', { class: 'chat-kind free-cell' + (sel[k] ? ' on ' + sel[k] : ''), disabled: S.busy,
    onclick: () => { sel[k] = sel[k] === 'ok' ? 'ng' : sel[k] === 'ng' ? undefined : 'ok'; if (!sel[k]) delete sel[k]; redraw(); } },
  sel[k] ? mark[sel[k]] : '—');
  return h('div', { class: 'chat-pick' },
    h('div', { class: 'muted small' }, 'ふだん空いている時間・ふさがっている時間を伝える（押すたびに ○ → × → 言わない）'),
    h('div', { class: 'free-grid' }, h('span', {}), ...FREE_COLS.map(([, w]) => h('span', { class: 'muted small' }, w)),
      ...FREE_ROWS.flatMap(([d, w]) => [h('span', { class: 'muted small' }, w), ...FREE_COLS.map(([i]) => cell(d + i))])),
    h('div', { class: 'row', style: 'justify-content:flex-end' },
      h('button', { class: 'btn small primary', disabled: S.busy || !Object.keys(sel).length,
        onclick: async () => { const x = { ...sel }; S.freeTimeSel = {}; await onSend(x); } }, '伝える')));
}

/* ---- オフラインの間のまとめ (S132): 開いたときに一度だけ. 読んだら普段に戻る.
   上にまとめのカードと返事待ちのメッセージ, 過ごし方は日ごとに畳んで列に揃える (長い結果は押して開く) */
const OFF_ICON = { sleep: '😴', work: '💼', parttime: '💼', meal: '🍚', move: '🚶', out: '🧭', jog: '🏃', chores: '🧹',
  practice: '📖', rest: '🛋', home: '🏠', appoint: '📅', exam: '📝', with: '🤝', kakeibo: '🧾', diary: '📓',
  read: '📚', movie: '🎬' };
function renderOffline() {
  const rep = S.view.offline_report;
  if (!rep || S.offlineShown === rep.to) return;
  S.offlineShown = rep.to;
  const t = (x, f) => new Date(x * 1000).toLocaleString('ja-JP', f || { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  const hm = (x) => t(x, { hour: '2-digit', minute: '2-digit' });
  const dlg = h('dialog', { class: 'modal off-dlg', style: 'width:min(640px,94vw);height:auto;max-height:86vh;overflow:auto' });
  const close = async () => { if (dlg.open) dlg.close(); dlg.remove(); try { await api('/api/offline/ack', {}); } catch (e) { /* noop */ } await refresh(); };
  dlg.addEventListener('cancel', (e) => { e.preventDefault(); close(); });   // Esc でも「閉じる」と同じく既読にする
  const msgs = rep.messages || [], calls = rep.calls || [], meets = rep.meets || [];
  const waiting = msgs.filter((m) => (S.view.approaches || []).some((x) => x.cid === m.cid && x.choices));
  const rest = msgs.filter((m) => !waiting.includes(m));
  const wage = rep.wage != null ? rep.wage : (rep.works || []).reduce((x, w) => x + (w.pay || 0), 0);
  const pay = rep.pay || 0;
  const spent = wage - pay;
  const card = (icon, label, main, sub) => h('div', { class: 'off-card' },
    h('div', { class: 'muted small' }, `${icon} ${label}`), h('div', { class: 'off-card-main' }, main),
    sub ? h('div', { class: 'muted small' }, sub) : '');
  const msgRow = (m, wait) => h('div', { class: 'row', style: 'align-items:flex-start' },
    h('div', { style: 'flex:1' }, h('b', {}, m.name), h('span', { class: 'muted small' }, ` ${t(m.t)}`), h('div', {}, m.text),
      m.auto_reply ? h('div', { class: 'muted small' }, `↳ 自動で返事（${(REPLY_POLICY.find((p) => p[0] === m.auto_reply.choice) || [])[1] || m.auto_reply.choice}）: ${m.auto_reply.text}`) : '',
      m.mood < 0 ? h('div', { class: 'muted small' }, '（返事がなくて、少し気にしているかも）') : ''),
    wait ? h('button', { class: 'btn small primary', onclick: async () => { await close(); openChat(m.cid); } }, '📱 トークで返す') : '');
  // 過ごし方を日ごとに (古い日は畳む). 1 行は 時刻・アイコン・行動・結果の要約 の列で, 長い結果と予定の注は押して開く
  const days = [], byDay = new Map();
  for (const x of rep.timeline || []) {
    const d = new Date(x.t * 1000), key = `${d.getFullYear()}/${d.getMonth() + 1}/${d.getDate()}`;
    if (!byDay.has(key)) { const day = { key, label: t(x.t, { month: 'numeric', day: 'numeric', weekday: 'short' }), items: [] }; byDay.set(key, day); days.push(day); }
    byDay.get(key).items.push(x);
  }
  const row = (x) => {
    const text = x.text || '';
    const sum = text.length > 42 ? text.slice(0, 42) + '…' : text;
    const head = h('span', { class: 'off-row-head' },
      h('span', { class: 'off-time' }, `${hm(x.t)}〜${hm(x.end != null ? x.end : x.t)}`),
      h('span', { class: 'off-icon' }, OFF_ICON[x.do] || '・'),
      h('span', { class: 'off-label' }, (x.skipped ? '⚠ ' : '') + (x.label || x.do || '')),
      h('span', { class: 'off-sum' }, sum));
    const note = planNote(x);
    if (text.length <= 42 && !note && !(x.meets || []).length)
      return h('div', { class: 'off-row small' + (x.skipped ? ' muted' : '') }, head);
    return h('details', { class: 'off-row small' + (x.skipped ? ' muted' : '') },
      h('summary', {}, head),
      h('div', { class: 'off-detail' }, text, note, (x.meets || []).length ? h('div', { class: 'muted' }, x.meets.join(' / ')) : ''));
  };
  dlg.append(h('div', { style: 'padding:16px' },
    h('h3', {}, '🌙 画面を閉じていたあいだ', helpBtn('offline')),
    h('p', { class: 'muted small' }, `${t(rep.from)} 〜 ${t(rep.to)}`),
    waiting.length ? h('div', { class: 'pgroup off-wait' }, h('h4', {}, '返事を待たれているメッセージ'),
      waiting.map((m) => msgRow(m, true))) : '',
    h('div', { class: 'off-cards' },
      card('💰', 'お金', `${pay >= 0 ? '+' : ''}${yen(pay)}`,
        [wage ? `給料 +${yen(wage)}` : '', spent > 0 ? `使った分 -${yen(spent)}` : spent < 0 ? `ほかに +${yen(-spent)}` : ''].filter(Boolean).join('・')),
      card('💪', '体力', (rep.stamina && rep.stamina[1] != null) ? `${Math.round(rep.stamina[0])} → ${Math.round(rep.stamina[1])}` : '—'),
      card('🤝', '会った人', meets.length ? `${meets.length}件` : 'なし'),
      card('📱', 'メッセージ', msgs.length ? `${msgs.length}件` : 'なし', waiting.length ? `返事待ち ${waiting.length}件` : ''),
      card('📞', '電話', calls.length ? `${calls.length}件` : 'なし')),
    h('div', { class: 'pgroup' }, h('h4', {}, 'どう過ごしたか'),
      days.length ? days.map((d, i) => h('details', { class: 'off-day', open: i >= days.length - 2 },
        h('summary', { class: 'small' }, `${d.label}（${d.items.length}件）`),
        d.items.map(row)))
        : h('div', { class: 'muted small' }, '家で静かに過ごした')),
    meets.length ? h('div', { class: 'pgroup' }, h('h4', {}, '出会い'), meets.map((m) => h('div', { class: 'small' }, m))) : '',
    rest.length ? h('div', { class: 'pgroup' }, h('h4', {}, '届いたメッセージ'), rest.map((m) => msgRow(m, false))) : '',
    calls.length ? h('div', { class: 'pgroup' }, h('h4', {}, 'かかってきた電話'),
      calls.map((c) => h('div', { class: 'small' }, h('b', {}, c.name), h('span', { class: 'muted' }, ` ${t(c.t)}`), `　${c.label}`))) : '',
    h('div', { class: 'row', style: 'justify-content:flex-end;margin-top:12px' }, h('button', { class: 'btn primary', onclick: close }, '閉じる'))));
  document.body.append(dlg);
  dlg.showModal();
}

/* ---- 出先でのばったり: 声をかけられた / 見かけた. 選ばないまま時間が過ぎたら, 無難な対応に落ち着く.
   声をかけられたときは知らせる (画面の知らせ・控えめな音・タブの題名). 見かけただけなら控えめ (タブの題名に小さな印) */
function streetCard() {
  const sp = S.view.street_pending;
  if (!sp) return null;
  return h('div', { class: 'street-card' + (sp.type === 'call' ? ' calling' : '') },
    h('div', { class: 'row', style: 'align-items:center;gap:8px;flex-wrap:nowrap' }, avatar(sp.face, sp.name, 'small'),
      h('div', {}, sp.type === 'call' ? `💬 ${sp.where}で、${sp.name}に声をかけられた`
        : sp.type === 'spot' ? `👀 ${sp.where}で、${sp.name}が誰かと一緒にいるのを見かけた` : `👀 ${sp.where}で、${sp.name}を見かけた`)),
    sp.text ? h('div', { class: 'muted' }, `「${sp.text}」`) : '',
    h('div', { class: 'row' }, sp.options.map((o) => h('button', { class: 'btn small', disabled: S.busy, onclick: () => answerStreet(o.id) }, o.label))));
}
function renderStreet() {
  const box = $('#street-box');
  const away = !$('#away-overlay').hidden;
  const card = away ? null : (streetCard() || appointCard());
  box.hidden = !card;
  if (card) box.replaceChildren(card);
  const sp = S.view.street_pending;
  if (sp && sp.type === 'call') {
    // 声をかけられた: 名前を呼ばれれば気づくのと同じく, はっきり知らせる (見かけただけのときは控えめのまま)
    notifyCall(`st:${sp.t}`, `💬 ${sp.where}で、${sp.name}に声をかけられた`, sp.text ? `「${sp.text}」` : '', true, 'street');
  } else if (sp && document.hidden && !NOTIFY.blink) {
    document.title = '・Comfy LIFE';
  }
}
/* ---- 知らせ: 話しかけられた・メッセージが来て返事を待たれている・出先で声をかけられた. 見落とさないように,
   画面の知らせ・音・タブの題名の点滅・画面を見ていないときはブラウザの通知 (許可したときだけ)・スマホは振動で知らせる.
   返事をするまで, 2 分ごとに一度だけ音で知らせ直す (設定で切れる) */
const NOTIFY = { seen: new Set(), blink: null, lastRemind: 0, ring: null };
function notifyCall(key, title, body, strong, kind) {
  if (NOTIFY.seen.has(key)) return;
  NOTIFY.seen.add(key);
  NOTIFY.lastRemind = Date.now();
  toast(title, 'ok');
  if (kind !== 'silent') playSound(kind || (strong ? 'talk' : 'message'));     // silent: 音は呼び出し側で (着信のくり返しなど)
  if (S.ui.vibrate !== false && navigator.vibrate) { try { navigator.vibrate(strong ? [120, 80, 120] : 90); } catch (e) { /* 振動できない端末 */ } }
  if (document.hidden || !document.hasFocus()) {
    blinkTitle(title);
    if (S.ui.browserNotify && 'Notification' in window && Notification.permission === 'granted') {
      try {
        const n = new Notification('Comfy LIFE', { body: title + (body ? '\n' + body : ''), tag: 'comfy-life-call', renotify: true });
        n.onclick = () => { window.focus(); n.close(); };
      } catch (e) { /* 通知が出せない環境でも, 題名の点滅と音はある */ }
    }
  }
}
function blinkTitle(text) {
  clearInterval(NOTIFY.blink);
  let on = false;
  NOTIFY.blink = setInterval(() => { on = !on; document.title = on ? text : 'Comfy LIFE'; }, 1000);
}
function stopBlink() {
  if (NOTIFY.blink) { clearInterval(NOTIFY.blink); NOTIFY.blink = null; }
  document.title = 'Comfy LIFE';
}
function callPending() {
  const v = S.view || {};
  return (v.approaches || []).length > 0 || (v.street_pending && v.street_pending.type === 'call');
}
// 返事をするまで, 2 分ごとに一度だけ音 (と振動) で知らせ直す
setInterval(() => {
  if (!S.view || S.inactive || S.ui.callRemind === false || !callPending()) return;
  if (Date.now() - NOTIFY.lastRemind < 120000) return;
  NOTIFY.lastRemind = Date.now();
  playSound('remind');
  if (S.ui.vibrate !== false && navigator.vibrate) { try { navigator.vibrate(60); } catch (e) { /* 振動できない端末 */ } }
}, 15000);
document.addEventListener('visibilitychange', () => { if (!document.hidden) stopBlink(); });
window.addEventListener('focus', () => stopBlink());
/* ---- 知らせの音 (A33): 種類ごとに, 音・音量・鳴らさない を選べる (S.ui.sounds). 音はすべて WebAudio で作る (音声ファイルは使わない).
   「音でも知らせる」(callSound) を切ると全部の種類が鳴らない (旧設定の callSound: false もそのまま「全部鳴らさない」).
   着信 (ring) と通話中 (voice) は電話の対話 (A23) で使う: 鳴っている間は startRing / stopRing でくり返す */
// 音: notes は [高さ Hz, 始まり 秒, 長さ 秒]. 波形が角ばるもの (square) は耳に強いので小さめに (gain)
const SOUND_TONES = {
  chime3: { label: 'チャイム 3 音（上がる）', wave: 'sine', notes: [[660, 0, 0.35], [880, 0.16, 0.35], [1046, 0.32, 0.35]] },
  chime3d: { label: 'チャイム 3 音（下がる）', wave: 'sine', notes: [[1046, 0, 0.35], [880, 0.16, 0.35], [660, 0.32, 0.45]] },
  chime2: { label: 'チャイム 2 音', wave: 'sine', notes: [[660, 0, 0.35], [880, 0.16, 0.35]] },
  low2: { label: '低めの 2 音', wave: 'triangle', notes: [[523, 0, 0.4], [659, 0.18, 0.5]] },
  ding: { label: 'ひと鳴り', wave: 'sine', notes: [[988, 0, 0.7]] },
  bell: { label: 'ベル（余韻が長い）', wave: 'sine', notes: [[784, 0, 1.4], [1568, 0, 0.9], [2352, 0, 0.5]] },
  pop: { label: '短い合図', wave: 'triangle', notes: [[1200, 0, 0.08], [1500, 0.1, 0.1]] },
  knock: { label: 'コンコン（低い）', wave: 'sine', notes: [[260, 0, 0.12], [260, 0.2, 0.12]] },
  ring: { label: '電話のベル', wave: 'square', gain: 0.35,
    notes: [0, 1].flatMap((b) => Array.from({ length: 12 }, (_, i) => [i % 2 ? 1250 : 1000, b * 0.9 + i * 0.05, 0.05])) },
};
// 種類: [id, 設定に出す名前, 既定の音, 既定の音量 (0〜100)]. 既定は A33 より前の音に近いもの (強い 3 音 = 67, 控えめ 2 音 = 40)
const SOUND_KINDS = [
  ['talk', 'そばで話しかけられた', 'chime3', 67],
  ['message', 'メッセージが来た・返信が来た', 'chime2', 40],
  ['street', '出先でばったり・声をかけられた', 'chime3d', 67],
  ['ring', '電話の着信（鳴っている間くり返す）', 'ring', 50],
  ['voice', '通話中に相手が話した', 'pop', 40],
  ['appoint', '約束・予定の時刻（着いた・会えた・誘いなど）', 'bell', 50],
  ['done', '終わった（買い物・移動）', 'low2', 40],
  ['remind', '返事をするまでの知らせ直し', 'chime2', 30],
];
function soundPick(kind) {
  const def = SOUND_KINDS.find((k) => k[0] === kind) || SOUND_KINDS[0];
  const x = (S.ui.sounds || {})[kind] || {};
  const tone = x.tone === 'off' || SOUND_TONES[x.tone] ? x.tone : def[2];
  const vol = Number.isFinite(x.vol) ? Math.max(0, Math.min(100, x.vol)) : def[3];
  return { tone, vol };
}
// その種類の知らせの音を鳴らす. 「音でも知らせる」が切ってある・その種類が「鳴らさない」なら鳴らさない. 鳴らしたら true
function playSound(kind) {
  if (S.ui.callSound === false) return false;
  const { tone, vol } = soundPick(kind);
  if (tone === 'off' || vol <= 0) return false;
  return playTone(tone, vol);
}
// 音を 1 つ鳴らす (試し聞きはこちらを直に: 「音でも知らせる」を切っていても聞ける)
function playTone(tone, vol) {
  const t = SOUND_TONES[tone];
  if (!t) return false;
  try {
    const ac = S.audio || (S.audio = new (window.AudioContext || window.webkitAudioContext)());
    if (ac.state === 'suspended') ac.resume();
    const peak = Math.max(0.0002, 0.3 * (vol / 100) * (t.gain || 1));
    const t0 = ac.currentTime + 0.01;
    for (const [f, d, len] of t.notes) {
      const o = ac.createOscillator(), g = ac.createGain();
      o.type = t.wave; o.frequency.value = f;
      g.gain.setValueAtTime(0.0001, t0 + d);
      g.gain.exponentialRampToValueAtTime(peak, t0 + d + Math.min(0.02, len / 3));
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + d + len);
      o.connect(g).connect(ac.destination);
      o.start(t0 + d); o.stop(t0 + d + len + 0.05);
    }
    return true;
  } catch (e) { return false; /* 音が出せない環境でも, 画面の知らせはある */ }
}
// 着信: 鳴っている間, 3 秒ごとにくり返す (止めるまで. 同時に鳴るのは 1 つだけ)
function startRing() {
  stopRing();
  playSound('ring');
  NOTIFY.ring = setInterval(() => playSound('ring'), 3000);
}
function stopRing() {
  if (NOTIFY.ring) { clearInterval(NOTIFY.ring); NOTIFY.ring = null; }
}
// 約束: 自分でその場所へ出向く (行き先を約束の場所にした外出). 約束の場所にいる状態で時刻を迎えると会える
const remainText = (sec) => (sec > 0 ? `あと${fmtDur(sec)}` : `${fmtDur(-sec)}過ぎ`);
function appointLine(x, withBtn) {
  const set = x.status === 'set' || x.status === 'waiting';
  return h('div', { class: 'appoint-line' },
    h('div', {}, x.status === 'waiting' ? `📍 ${x.place_label}で待っている（${x.name}はまだ来ていない）`
      : x.plants ? `🪴 ${x.when_label}のうちに${x.place_label}へ「${x.do_label}」（会わない。鍵を預かっている）`
        : `📅 ${x.when}に${x.place_label}で${x.name}と「${x.do_label}」`, set && !x.plants ? h('span', { class: 'muted small' }, `（${remainText(x.remain)}）`) : '',
      set && x.leave && !x.here ? h('span', { class: 'muted small' }, `　${x.leave.label}に出れば間に合う（${x.leave.how === 'transit' ? '電車・バス' : '徒歩'}${x.leave.min}分）`) : ''),
    withBtn && set ? h('div', { class: 'row' },
      x.here ? h('span', { class: 'muted small' }, x.home_me ? '家にいれば、時間に来てくれます' : 'もう着いている。時間まで、ここで待つ')
        : x.home_me ? h('span', { class: 'muted small' }, 'あなたの家に来てもらう約束（その時間に家にいる）')
          : h('button', { class: 'btn small', disabled: S.busy || ((S.view.presence || {}).mode !== 'none' && (S.view.presence || {}).mode !== 'out'), why: presWhy(true),
            title: '行き先を約束の場所にして出かけます（移動に時間がかかります）。画面を閉じると家に帰るので、約束の場所にいないことになります',
            onclick: () => goAppoint(x.id) }, x.plants ? `🚶 ${x.place_label}へ水やりに行く` : `🚶 ${x.place_label}へ出かける`)) : '');
}
// 約束の時刻が近い: 出かける (着いていれば, 時間まで待つ)
function appointCard() {
  const due = (S.view.appoints || []).filter((x) => x.due || x.status === 'waiting');
  if (!due.length) return null;
  return h('div', { class: 'street-card calling' }, due.map((x) => appointLine(x, true)));
}
async function goAppoint(id) {
  if (PHONE) { toast('出かけるのは、家の画面（PC）を開いてからです', 'err'); return; }
  if (S.busy) return;
  S.busy = true;
  try { const r = await api('/api/appoint/go', { id }); if (r.text) toast(r.text, 'ok'); else handleActResult(r); } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}
// 立ち話のあと: そのまま一緒に過ごすか (相手から誘われた / こちらから誘える)
function joinCard() {
  const j = S.view.street_join;
  if (!j) return null;
  const go = async (yes) => {
    if (S.busy) return;
    S.busy = true;
    try { const r = await api('/api/street/join', { yes }); toast(r.text.replace(/\n/, ' '), 'ok'); } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  return h('div', { class: 'street-card' + (j.offer ? ' calling' : '') },
    h('div', { class: 'row', style: 'align-items:center;gap:8px;flex-wrap:nowrap' }, avatar(j.face, j.name, 'small'),
      h('div', {}, j.offer ? `🚶 ${j.name}に、このまま一緒にいないかと誘われた` : `🚶 ${j.name}と、${j.where}で立ち話をした`)),
    j.line ? h('div', { class: 'muted' }, `「${j.line}」`) : '',
    h('div', { class: 'row' },
      h('button', { class: 'btn small', disabled: S.busy, onclick: () => go(true) }, j.offer ? '一緒に過ごす' : '一緒に過ごさない？と誘う'),
      h('button', { class: 'btn small', disabled: S.busy, onclick: () => go(false) }, j.offer ? '今日はやめておく' : 'ここで別れる')));
}
async function answerStreet(choice) {
  if (S.busy) return;
  S.busy = true;
  try { const r = await api('/api/street', { choice }); if (r) toast(r.text.replace(/\n/, ' '), 'ok'); } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}

/* ---- あなたの在席 (心拍で伝える) */
S.lastInput = Date.now();
const idleSec = () => Math.round((Date.now() - S.lastInput) / 1000);
const fmtDur = (sec) => { const m = Math.floor(sec / 60); return m >= 60 ? `${Math.floor(m / 60)}時間${m % 60}分` : `${m}分`; };
const AWAY = { out: ['🚪', '外出中', '帰る'], work: ['💼', '仕事中', '仕事から帰る'], sleep: ['🌙', '就寝中', 'おはよう'],
  left: ['👋', 'そばを離れています', '戻る'] };

// 食事中 (家・相手の家・出先のどこでも同じ 1 つの記録. core/body.py の meal_begin): 食べ終えるまで. 「食事を終える」で切り上げる
function mealCard(m) {
  if (!m) return null;
  const end = async () => {
    if (S.busy) return;
    S.busy = true;
    try { const r = await api('/api/meal', { how: 'end', id: '' }); toast(`🍽 ${r.meal.text}`, 'ok'); } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  return h('div', { class: 'solo-now' },
    h('span', {}, `🍽 食事中（${m.label}・あと${m.remain}分ほど）…`),
    h('span', { class: 'muted small' }, '食べ終えたら戻ります（話しかけるのは、食べながらできます）'),
    h('button', { class: 'btn primary small', disabled: S.busy, onclick: end }, '食事を終える'));
}

function renderAway() {
  const box = $('#away-overlay');
  const p = S.view.presence || {};
  const a = AWAY[p.mode];
  if (!a || S.freeOn) { box.hidden = true; return; }      // フリー卓で打っている間は盤を出す (覆わない)
  const comp = (S.view.company || []).map((c) => c.name).join('・');
  const since = p.since ? Math.max(0, Date.now() / 1000 - p.since) : 0;
  box.hidden = false;
  box.replaceChildren(h('div', { class: 'away-card' },
    h('div', { class: 'away-ic' }, a[0]),
    h('div', { class: 'away-title' }, p.travel ? `${HOW_ICON[p.travel.how] || '🚶'} ${p.label}` : p.solo ? `${p.solo.icon} ${p.solo.label}` : a[1]),
    // 通話中の欄: 覆いが出ている間は一人でタブ側には出さない (二重にしない. S138). 仕事中・外出中に出た電話も, ここで返し方を選ぶ (12/12)
    callBar(),
    // 離れる直前の, 相手との最後のやりとり (解散して家へ など): この画面が会話を覆うので, ここに出す
    p.last_words ? h('div', { class: 'away-words' }, h('div', { class: 'muted small' }, `${fmtTime(p.last_words.t)} ${p.last_words.name}と別れぎわ`),
      h('div', {}, p.last_words.text)) : '',
    p.travel ? h('div', { class: 'muted small' }, p.travel.dir === 'home' ? `${p.base_label || '家'}に着くまでは、まだ外です（スマホは使えます）`
      : `着くまでは、${p.travel.label}でのことはできません（スマホは使えます）${p.travel.note ? '。' + p.travel.note : ''}`) : '',
    p.travel ? travelSteps(p.travel) : '',
    p.travel ? travelDoing(p.travel) : '',
    (() => { const c = (S.view.outdoor || {}).current; const wx = (S.view.outdoor || {}).weather || {};
      return c ? h('div', { class: 'muted' }, `${c.icon} ${c.label}・${wx.icon || ''}${wx.label || ''}${wxTemp(wx)}`) : ''; })(),
    shopCard(p),
    doorCard(p),
    mealCard(S.view.meal_now),
    freeCard(),
    dineAway(p),
    streetCard() || '',
    joinCard() || '',
    ...(S.view.appoints || []).filter((x) => (x.status === 'set' || x.status === 'waiting') && x.remain < 6 * 3600 && x.remain > -2700)
      .map((x) => h('div', { class: 'away-appoint' + (x.here ? ' here' : '') },
        `📅 約束: ${hhmm(x.t)} ${x.name}（${x.place_label}・${remainText(x.remain)}）${x.here ? '　📍ここ' : ''}`,
        x.here || x.home_me ? '' : h('button', { class: 'btn small', disabled: S.busy, style: 'margin-left:6px', onclick: () => goAppoint(x.id) }, `${x.place_label}へ向かう`))),
    h('button', { class: 'btn small', onclick: openMap, style: 'margin:4px 0' }, ['out', 'work'].includes(p.mode) ? '🗺 地図（行き先を変える）' : '🗺 地図'),
    phonePanel(),
    (() => { const c = (S.view.outdoor || {}).current; return c && c.log && c.log.length ? h('div', { class: 'street-log' },
      c.log.map((x) => h('div', { class: 'small' }, `${fmtTime(x.t)} ${x.text}`))) : ''; })(),
    h('div', { class: 'muted' }, `${fmtDur(since)}経過`),
    p.work ? h('div', { class: 'away-pay' }, p.work.raw < 0.25 ? 'まだ働き始めたばかり（15分未満は稼ぎなし）'
      : `ここで帰ると ${yen(p.work.pay)}（給料の出る ${p.work.hours.toFixed(1)}時間分）`) : '',
    p.work ? h('div', { class: 'muted small' }, '給料が出るのは 6〜23時、1日合計9時間まで。働いた時間ぶん体力が減ります') : '',
    // 外出・仕事は画面を開いているあいだだけ (閉じたら家に帰る). 就寝・またね は閉じてかまわない
    ['out', 'work'].includes(p.mode) ? h('p', { class: 'muted small' },
      p.mode === 'work' ? '働いているあいだに、同僚と顔を合わせることがあります。' : '出かけているあいだに、偶然だれかに会うことがあります（会わないことも）。',
      h('br'), p.travel ? `移動中は画面を閉じても、移動は続きます（着いてから10分以内に開けば、そのまま${p.travel.dir === 'home' ? `${p.base_label || '家'}に着いています` : '行き先にいます'}。それより遅ければ、着いてすぐ${p.base_label || '家'}へ引き返したことになります）。`
        : `画面を閉じると、そこで${p.mode === 'work' ? '仕事' : '外出'}を切り上げて${p.base_label ? p.base_label + 'に戻ります' : '家に帰ります'}。誰かに会えるのは、画面を開いて出かけているあいだだけです${p.mode === 'work' ? '（給料も閉じた時点まで）' : ''}。`,
      p.base_label ? h('span', {}, h('br'), `閉じたあとは、${p.base_label}に戻って、朝まで一緒に過ごしたことになります。`)
        : (S.boot.settings.offline || {}).enabled !== false ? h('span', {}, h('br'), '閉じたあとは「オフライン時の過ごし方」どおりに過ごします（勤務時間なら仕事、それ以外は家で静かに）。') : '',
      h('br'), p.mode === 'work' ? '戻ったときに、働いた時間ぶんのお給料が入ります（上限あり）。' : '「' + (p.base_label ? p.base_label + 'に戻る' : a[2]) + '」で戻ります。')
      : h('p', { class: 'muted small' }, comp ? `${comp}のそばを離れています。このまま画面を閉じてもかまいません。`
        : '一人で過ごしています。このまま画面を閉じてもかまいません。', h('br'), '「' + a[2] + '」で戻ります。'),
    h('button', { class: 'btn primary', disabled: S.busy || (p.travel && p.travel.dir === 'home'), onclick: comeBack },
      p.travel && p.travel.dir === 'home' ? `${p.base_label || '家'}へ向かっている` : p.travel ? '引き返す' : p.base_label && p.mode === 'out' ? `${p.base_label}に戻る` : a[2])));
}

// 一人で食べに行く店にいる (S75): 店の前の混み具合と「店に入る」. 入ったら「店で」の欄 (注文・店を出る)
function dineAway(p) {
  const d = S.view.dine;
  if (d && !d.with) return dineCard(d, true);
  const M = S.view.meal || {};
  if (p.mode !== 'out' || p.travel || !M.dine_ok || !(M.menu || []).length) return '';
  const enter = async () => {
    if (S.busy) return;
    S.busy = true;
    try { const r = await api('/api/meal', { how: 'out', id: '' }); toast(`🍽 ${r.meal.text}`, 'ok'); } catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  return h('div', { class: 'shop-card done' },
    h('div', { class: 'shop-head' }, h('b', {}, `🍽 ${M.place_label}で食べる`), h('span', { class: 'muted small' }, `店の前から見ると、${M.crowd_word}`)),
    h('div', { class: 'muted small' }, M.menu.map((m) => `${m.name} ${yen(m.price)}前後`).join('・')),
    h('div', { class: 'row', style: 'gap:6px;justify-content:center;margin-top:6px' },
      h('button', { class: 'btn small primary', disabled: S.busy, title: '混んでいれば入るまで待ち、席に着いたら注文を選びます', onclick: enter }, '店に入る')));
}

// 相手の家を訪ねて, 留守・出てこない・断られた (F17): 玄関先にいることと, 相手のひとことを残す (閉じるまで). 次は 帰る・ほかへ・メッセージ
const DOOR_LABEL = { front: '着いた', absent: '留守だった', asleep: '出てこなかった', no_answer: '出てこなかった', refused: '今日は上がれなかった' };
function doorCard(p) {
  const d = p.door;
  if (!d || p.mode !== 'out' || p.travel) return '';
  if (d.kind === 'front') return h('div', { class: 'shop-card done' },     // 着いただけ: 鳴らすまでは相手は知らない
    h('div', { class: 'shop-head' }, h('b', {}, `🚪 ${d.name}の家の前`), h('span', { class: 'muted small' }, fmtTime(d.t))),
    h('div', { class: 'row', style: 'gap:6px;justify-content:center;margin-top:6px;flex-wrap:wrap' },
      h('button', { class: 'btn small primary', disabled: S.busy, onclick: () => ringDoor() }, '🔔 インターホンを鳴らす'),
      h('button', { class: 'btn small', disabled: S.busy, onclick: () => ringDoor(true), title: '出てきたら、約束なしに来たことを先に謝る（気にされにくい。毎回だと効きが薄れる）' }, '🙇 鳴らして、急な訪問を先に謝る'),
      h('button', { class: 'btn small', disabled: S.busy, onclick: comeBack }, '帰る'),
      h('button', { class: 'btn small', disabled: S.busy, onclick: openMap }, 'ほかへ行く'),
      h('button', { class: 'btn small', disabled: S.busy, onclick: () => openChat(d.cid) }, `📱 ${d.name}にメッセージ`)));
  if (d.seen) return h('div', { class: 'shop-card done small' }, `🚪 ${d.name}の家の前（${DOOR_LABEL[d.kind] || ''}）`);
  return h('div', { class: 'shop-card done' },
    h('div', { class: 'shop-head' }, h('b', {}, `🚪 ${d.name}の家の前（${DOOR_LABEL[d.kind] || ''}）`), h('span', { class: 'muted small' }, fmtTime(d.t))),
    h('div', { class: 'small', style: 'white-space:pre-line' }, d.text),
    h('div', { class: 'row', style: 'gap:6px;justify-content:center;margin-top:6px;flex-wrap:wrap' },
      h('button', { class: 'btn small primary', disabled: S.busy, onclick: comeBack }, '帰る'),
      h('button', { class: 'btn small', disabled: S.busy, onclick: openMap }, 'ほかへ行く'),
      h('button', { class: 'btn small', disabled: S.busy, onclick: () => openChat(d.cid) }, `📱 ${d.name}にメッセージ`),
      h('button', { class: 'btn small ghost', disabled: S.busy, onclick: async () => { await api('/api/door/ack', {}); await refresh(); } }, '閉じる（ここにいる）')));
}

async function shopMore() {
  if (S.busy) return;
  S.busy = true;
  try { await api('/api/shop/more', {}); } catch (e) { toast(e.message || String(e), 'err'); }
  S.busy = false;
  await refresh();
  if (S.mapDlg && S.mapDlg.open) renderMap();
}

// 店での買い物: 品を選んでいる間は「買い物中」, 済んだら目立つ知らせ (読んだら閉じる. 帰る・ほかの店へ)
function shopCard(p, inMap) {
  if (p.mode !== 'out') return '';
  const homing = p.travel && p.travel.dir === 'home';
  const sh = p.shop;
  if (!sh) {
    return p.shop_wait != null ? h('div', { class: 'shop-card wait' }, `🛒 買い物中…（品を選んでいる。${p.shop_wait > 60 ? `あと${Math.ceil(p.shop_wait / 60)}分くらい` : 'もうすぐ'}）`) : '';
  }
  // 買い足す: 済んだあとに, この店で売っている品をリストに足したとき (core/solo.py shop_more)
  const more = sh.addable && !p.travel ? h('button', { class: 'btn small', disabled: S.busy, onclick: shopMore }, `🛒 買い足す（リストの${sh.addable}品）`) : '';
  if (sh.seen) return h('div', { class: 'shop-card done small' }, `🛍 ${sh.label}での買い物は済んだ（${yen(sh.total)}）`, more ? h('div', { style: 'margin-top:4px' }, more) : '');
  const bought = sh.round || sh.bought || [];
  return h('div', { class: 'shop-card done' },
    h('div', { class: 'shop-head' }, h('b', {}, sh.again ? (sh.round && sh.round.length ? `🛍 ${sh.label}で買い足した` : `🛍 ${sh.label}で買い足せるものはなかった`)
      : sh.nothing ? `🛍 ${sh.label}で買うものはなかった` : `🛍 ${sh.label}で買い物を終えた`),
      h('span', { class: 'shop-total' }, `合計 ${yen(sh.total)}`)),
    sh.nothing ? h('div', { class: 'small' }, sh.nothing) : '',
    sh.again ? h('div', { class: 'small muted' }, `今回 ${yen((sh.round || []).reduce((a, b) => a + b.price, 0))}（この店での合計に、前の買い物も入っている）`) : '',
    bought.filter((b) => !b.impulse).length ? h('div', { class: 'small' }, '買えた: ', boughtList(bought.filter((b) => !b.impulse))) : '',
    bought.filter((b) => b.impulse).length ? h('div', { class: 'small' }, 'ついでに買った: ', boughtList(bought.filter((b) => b.impulse))) : '',
    (sh.missed || []).length ? h('div', { class: 'small down' }, '買えなかった: ' + sh.missed.join('。')) : '',
    (sh.elsewhere || []).length ? h('div', { class: 'small muted' }, `この店には売っていない: ${sh.elsewhere.join('、')}（ほかの店で）`) : '',
    h('div', { class: 'row', style: 'gap:6px;justify-content:center;margin-top:6px;flex-wrap:wrap' },
      homing || inMap ? '' : h('button', { class: 'btn small primary', disabled: S.busy, onclick: comeBack }, '帰る'),
      more,
      inMap ? '' : h('button', { class: 'btn small', disabled: S.busy, onclick: openMap }, homing ? 'ほかの店へ（行き先を変える）' : 'ほかの店へ'),
      h('button', { class: 'btn small ghost', disabled: S.busy, onclick: async () => { await api('/api/shop/ack', {}); await refresh(); if (inMap) renderMap(); } },
        homing || inMap ? '閉じる' : '閉じる（ここにいる）')));
}

// 町の地図 (core/geo.py の位置). 拡大・縮小 (ホイール・＋－・近所/駅まわり/町/全体) とドラッグで動かせる.
// 拡大しているときは名前を全部出す. 下の一覧は, いまいる場所から近い順 (押すとそこへ寄せて, 行き方の目安).
const MAP_W = 640, MAP_H = 440;
const MAP_NS = 'http://www.w3.org/2000/svg';
const mapEl = (tag, at, txt) => { const e = document.createElementNS(MAP_NS, tag); for (const [k, v] of Object.entries(at)) e.setAttribute(k, v); if (txt != null) e.textContent = txt; return e; };
const mapName = (id) => id === 'home:me' ? 'あなたの家' : id === 'office' ? '職場'
  : String(id).startsWith('st:') ? ((((S.view || {}).outdoor || {}).net || {}).stations || {})[id]?.name || id
    : ((((S.view || {}).outdoor || {}).places || {})[id] || (((S.view || {}).outdoor || {}).near || {})[id] || {}).label || id;
const mapIcon = (id) => id === 'home:me' ? '🏠' : id === 'office' ? '💼' : ((((S.view || {}).outdoor || {}).places || {})[id] || {}).icon || '📍';
function mapPreset(k) {
  const M = ((S.view || {}).outdoor || {}).map || {};
  const home = M['home:me'] || [0, 0];
  S.mapView = k === 'near' ? { r: 1.2, c: home.slice() } : k === 'station' ? { r: 0.9, c: [0, 0] } : k === 'town' ? { r: 4, c: [0, 0] }
    : { all: true, r: 7.5, c: [0, 0] };
  S.mapView.preset = k;
}
function mapProj() {
  const v = S.mapView;
  if (v.all) {                              // 全体: 駅前を真ん中に, 4km より遠い場所は縮める
    const U = (MAP_H / 2 - 24) / 7.2;
    const sq = (r) => (r <= 4 ? r : 4 + 3.2 * Math.log(r / 4) / Math.log(16));
    return (p) => { const r = Math.hypot(p[0], p[1]); const k = r ? sq(r) / r : 0; return [MAP_W / 2 + p[0] * k * U, MAP_H / 2 - p[1] * k * U]; };
  }
  const u = MAP_H / (2 * v.r);              // 1km あたりの長さ
  return (p) => [MAP_W / 2 + (p[0] - v.c[0]) * u, MAP_H / 2 - (p[1] - v.c[1]) * u];
}
// 場所の位置 (km). 移動の途中の地点 ("pt:x,y") も
function mapXY(id) {
  const M = ((S.view || {}).outdoor || {}).map || {};
  if (M[id]) return M[id];
  const NS = (((S.view || {}).outdoor || {}).net || {}).stations || {};
  if (NS[id]) return NS[id].xy;
  if (typeof id === 'string' && id.startsWith('pt:')) return id.slice(3).split(',').slice(0, 2).map(Number);
  return null;
}
function mapMe() {
  const od = (S.view || {}).outdoor || {};
  const tv = od.travel;
  // 行き先へ (帰りも, 戻る先そのもの. 以前は帰りを一律に自分の家へ描き, 泊めてもらっている家へ戻る印が遠くの家へ突っ走っていた. 12/18)
  const a = tv && mapXY(tv.from), b = tv && (mapXY(tv.to) || mapXY('home:me'));
  if (tv && a && b) {
    const k = Math.min(1, Math.max(0, (Date.now() / 1000 - tv.t0) / Math.max(1, tv.arr - tv.t0)));
    return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k];
  }
  return mapXY(od.here) || mapXY('home:me');
}
function openMap() {
  if (!S.mapDlg) {
    S.mapDlg = h('dialog', { class: 'modal', style: 'width:min(760px,98vw);height:auto;max-height:96vh;overflow:auto' });
    document.body.append(S.mapDlg);
    const svg = mapEl('svg', { viewBox: `0 0 ${MAP_W} ${MAP_H}`, width: '100%',
      style: 'display:block;background:var(--panel2,#f4f1ea);border-radius:10px;touch-action:none;user-select:none;cursor:grab' });
    S.mapSvg = svg;
    const zoom = (f, at) => {                // at: 寄せる点 (画面上. 無ければ真ん中)
      const v = S.mapView;
      if (v.all) { const me = mapMe() || [0, 0]; S.mapView = { r: 7.5, c: me.slice() }; }
      const w = S.mapView;
      const u = MAP_H / (2 * w.r);
      const km = at ? [w.c[0] + (at[0] - MAP_W / 2) / u, w.c[1] - (at[1] - MAP_H / 2) / u] : w.c;
      const r2 = Math.min(80, Math.max(0.25, w.r * f));
      w.c = [km[0] - (km[0] - w.c[0]) * r2 / w.r, km[1] - (km[1] - w.c[1]) * r2 / w.r];
      w.r = r2;
      w.preset = null;
      drawMap();
    };
    S.mapZoom = zoom;
    const pt = (e) => { const b = svg.getBoundingClientRect(); return [(e.clientX - b.left) * MAP_W / b.width, (e.clientY - b.top) * MAP_H / b.height]; };
    svg.addEventListener('wheel', (e) => { e.preventDefault(); zoom(e.deltaY > 0 ? 1.25 : 0.8, pt(e)); }, { passive: false });
    // 1 本 (マウス・指) で動かす / 押して選ぶ. 2 本の指ではつまんで拡大・縮小 (A91 段 2)
    let drag = null, pinch = null;
    const fingers = new Map();               // pointerId → 画面上の点
    const two = () => { const [a, b] = [...fingers.values()]; return { d: Math.hypot(a[0] - b[0], a[1] - b[1]), m: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2] }; };
    svg.addEventListener('pointerdown', (e) => {
      const hit = e.target.closest && e.target.closest('[data-id]');           // 押した行き先 (離したときは, ポインタを捕まえているので分からない)
      fingers.set(e.pointerId, pt(e));
      try { svg.setPointerCapture(e.pointerId); } catch (_) { /* 作った押し (テスト) は捕まえられない */ }
      if (fingers.size >= 2) { pinch = two(); drag = null; return; }
      drag = { p: pt(e), c: [e.clientX, e.clientY], moved: false, id: hit ? hit.getAttribute('data-id') : null, slop: e.pointerType === 'touch' ? 10 : 4 };
      svg.style.cursor = 'grabbing';
    });
    svg.addEventListener('pointermove', (e) => {
      if (fingers.has(e.pointerId)) fingers.set(e.pointerId, pt(e));
      if (pinch && fingers.size >= 2) {
        const now = two();
        if (now.d > 0 && pinch.d > 0) {
          S.mapZoom(pinch.d / now.d, now.m);
          const u = MAP_H / (2 * S.mapView.r);
          S.mapView.c = [S.mapView.c[0] - (now.m[0] - pinch.m[0]) / u, S.mapView.c[1] + (now.m[1] - pinch.m[1]) / u];
          drawMap();
        }
        pinch = now;
        return;
      }
      if (!drag) return;
      const q = pt(e), dx = q[0] - drag.p[0], dy = q[1] - drag.p[1];
      if (!drag.moved && Math.hypot(e.clientX - drag.c[0], e.clientY - drag.c[1]) < drag.slop) return;     // 画面の px で (指は少しずれる)
      drag.moved = true;
      if (S.mapView.all) S.mapView = { r: 7.5, c: [0, 0] };
      const u = MAP_H / (2 * S.mapView.r);
      S.mapView.c = [S.mapView.c[0] - dx / u, S.mapView.c[1] + dy / u];
      S.mapView.preset = null;
      drag.p = q;
      drawMap();
    });
    const up = (e) => {
      fingers.delete(e.pointerId);
      if (pinch) {                           // つまみ終わり: 残った指は, 選ばずに動かすだけ
        if (fingers.size < 2) pinch = null;
        if (fingers.size === 1) { const p = [...fingers.values()][0]; drag = { p, c: [e.clientX, e.clientY], moved: true, id: null, slop: 0 }; }
        return;
      }
      if (!drag) return;
      const was = drag;
      drag = null;
      svg.style.cursor = 'grab';
      if (was.moved || !was.id) return;
      S.mapSel = was.id;                     // 押した (動かしていない): 行き先を選ぶ
      renderMap();
    };
    svg.addEventListener('pointerup', up);
    svg.addEventListener('pointercancel', (e) => { fingers.delete(e.pointerId); if (fingers.size < 2) pinch = null; drag = null; svg.style.cursor = 'grab'; });
  }
  S.mapSel = null;
  clearInterval(S.mapTimer);
  S.mapTimer = setInterval(() => {
    if (!S.mapDlg.open) { clearInterval(S.mapTimer); return; }
    if (((S.view || {}).outdoor || {}).travel) drawMap();
  }, 1000);
  const od = (S.view || {}).outdoor || {};
  mapPreset('near');
  const me0 = mapMe();                     // 出先・相手の家・移動の途中: いまいる所を真ん中に
  if ((od.here || 'home:me') !== 'home:me' && me0) S.mapView = { r: 1.5, c: me0.slice() };
  renderMap();
  S.mapDlg.showModal();
}
function drawMap() {
  const od = (S.view || {}).outdoor || {};
  const M = od.map || {};
  const svg = S.mapSvg, v = S.mapView, xy = mapProj();
  const halo = { stroke: 'var(--bg,#fff)', 'stroke-width': 3, 'paint-order': 'stroke', 'stroke-linejoin': 'round' };
  const kids = [];
  // 縮尺 (左下) と, 駅前からの距離の輪 (全体のとき)
  if (v.all) {
    const U = (MAP_H / 2 - 24) / 7.2, sq = (r) => (r <= 4 ? r : 4 + 3.2 * Math.log(r / 4) / Math.log(16));
    for (const r of [1, 2, 4, 10, 30]) kids.push(mapEl('circle', { cx: MAP_W / 2, cy: MAP_H / 2, r: sq(r) * U, fill: 'none', stroke: 'currentColor', 'stroke-opacity': 0.12 }),
      mapEl('text', { x: MAP_W / 2 + sq(r) * U * 0.71 + 2, y: MAP_H / 2 - sq(r) * U * 0.71 - 2, 'font-size': 11, fill: 'currentColor', 'fill-opacity': 0.45 }, `${r}km`));
  } else {
    const u = MAP_H / (2 * v.r);
    const nice = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50].find((k) => k * u >= 60) || 50;
    kids.push(mapEl('line', { x1: 14, y1: MAP_H - 16, x2: 14 + nice * u, y2: MAP_H - 16, stroke: 'currentColor', 'stroke-width': 2, 'stroke-opacity': 0.6 }),
      mapEl('text', Object.assign({ x: 14, y: MAP_H - 22, 'font-size': 12, fill: 'currentColor' }, halo), nice < 1 ? `${nice * 1000}m` : `${nice}km`));
  }
  const tv = od.travel;
  if (tv && mapXY(tv.from) && mapXY(tv.to)) {
    const a = xy(mapXY(tv.from)), b = xy(mapXY(tv.to));
    kids.push(mapEl('line', { x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: '#d55', 'stroke-dasharray': '6 4', 'stroke-width': 3 }));
    kids.push(mapEl('circle', { cx: b[0], cy: b[1], r: 19, fill: 'none', stroke: '#d55', 'stroke-width': 2.5, 'stroke-dasharray': '4 3' },
      mapEl('title', {}, `向かう先: ${tv.label}`)));       // 向かう先 (A40)
  }
  // 路線 (鉄道は太い線, バスは点線) と駅・停留所 (押すと時刻表)
  const NET = od.net || { stations: {}, lines: [] };
  // 道 (A11): 川と橋, 大通り (放射と環状). 路線の下に薄く
  const RD = NET.roads;
  if (RD) {
    const O = xy([0, 0]), far = 60;
    for (const a of RD.radials || []) {
      const e = xy([far * Math.cos(a * Math.PI / 180), far * Math.sin(a * Math.PI / 180)]);
      kids.push(mapEl('line', { x1: O[0], y1: O[1], x2: e[0], y2: e[1], stroke: '#b9a27a', 'stroke-width': 3, 'stroke-opacity': 0.35 }, mapEl('title', {}, '大通り')));
    }
    if (RD.ring) {
      const ps = Array.from({ length: 73 }, (_, i) => xy([RD.ring * Math.cos(i * Math.PI / 36), RD.ring * Math.sin(i * Math.PI / 36)]));
      kids.push(mapEl('polyline', { points: ps.map((q) => q.join(',')).join(' '), fill: 'none', stroke: '#b9a27a', 'stroke-width': 3, 'stroke-opacity': 0.35 }, mapEl('title', {}, '環状の大通り')));
    }
    if (RD.river) {
      const [a, b] = RD.river;             // 全体の地図は遠くを縮めて描くので, 細かく区切って曲げる
      const ps = Array.from({ length: 181 }, (_, i) => xy([a[0] + (b[0] - a[0]) * i / 180, a[1] + (b[1] - a[1]) * i / 180]));
      kids.push(mapEl('polyline', { points: ps.map((q) => q.join(',')).join(' '), fill: 'none', stroke: '#7fb3e0', 'stroke-width': 8, 'stroke-opacity': 0.45 }, mapEl('title', {}, '川')));
      for (const q0 of RD.bridges || []) {
        const q = xy(q0);
        if (q[0] < -20 || q[0] > MAP_W + 20 || q[1] < -20 || q[1] > MAP_H + 20) continue;
        kids.push(mapEl('rect', { x: q[0] - 4, y: q[1] - 4, width: 8, height: 8, fill: '#fff', stroke: '#8a7a5a', 'stroke-width': 1.5 }, mapEl('title', {}, '橋')));
      }
    }
  }
  for (const ln of NET.lines || []) {
    if (ln.over) continue;                 // 快速・深夜バスは元の路線と同じ線路・道
    const ps = ln.seq.map((sid) => (NET.stations[sid] || {}).xy).filter(Boolean).map(xy);
    if (ps.length < 2) continue;
    kids.push(mapEl('polyline', { points: ps.map((q) => q.join(',')).join(' '), fill: 'none', stroke: ln.kind === 'rail' ? '#6b8fd6' : '#5aa874',
      'stroke-width': ln.kind === 'rail' ? 4 : 2, 'stroke-dasharray': ln.kind === 'rail' ? '' : '5 4', 'stroke-opacity': 0.75 }, mapEl('title', {}, ln.name)));
  }
  for (const [sid, st] of Object.entries(NET.stations || {})) {
    if (sid === 'station') continue;
    const q = xy(st.xy);
    if (q[0] < -20 || q[0] > MAP_W + 20 || q[1] < -20 || q[1] > MAP_H + 20) continue;
    const rail = st.name.endsWith('駅');
    const g = mapEl('g', { 'data-id': sid, style: 'cursor:pointer' },
      mapEl('circle', { cx: q[0], cy: q[1], r: S.mapSel === sid ? 7 : rail ? 5 : 3.5, fill: '#fff', stroke: rail ? '#6b8fd6' : '#5aa874', 'stroke-width': 2 }),
      mapEl('title', {}, st.name));
    if (!v.all && v.r <= 2.5 || S.mapSel === sid) g.append(mapEl('text', { x: q[0] + 7, y: q[1] - 6, 'font-size': 10, fill: 'currentColor', 'fill-opacity': 0.7 }, st.name));
    kids.push(g);
  }
  const close = !v.all && v.r <= 4.5;      // 寄っているときは名前を全部出す
  const pts = Object.entries(M).map(([id, p]) => [id, xy(p)])
    .filter(([, q]) => q[0] > -30 && q[0] < MAP_W + 30 && q[1] > -30 && q[1] < MAP_H + 30);
  // 名前は重ならない位置 (下・上・右・左) に置く. 置けなければ出さない (押せば出る). 選んだ所・家・駅前を先に
  const boxes = pts.map(([, [x, y]]) => [x - 12, y - 14, x + 12, y + 10]);         // アイコンの場所
  const hits = (b) => boxes.some((c) => b[0] < c[2] && b[2] > c[0] && b[1] < c[3] && b[3] > c[1]);
  const order = [...pts].sort(([a], [b]) => (b === S.mapSel) - (a === S.mapSel) || (b === 'home:me' || b === 'station') - (a === 'home:me' || a === 'station'));
  const labels = {};
  for (const [id, [x, y]] of order) {
    const big = id === 'home:me' || id === 'station';
    if (!(close || big || S.mapSel === id)) continue;
    const w = mapName(id).length * 12 + 4;
    const spots = [[x, y + 26, 'middle', [x - w / 2, y + 14, x + w / 2, y + 30]], [x, y - 16, 'middle', [x - w / 2, y - 28, x + w / 2, y - 12]],
      [x + 15, y + 5, 'start', [x + 13, y - 7, x + 15 + w, y + 9]], [x - 15, y + 5, 'end', [x - 15 - w, y - 7, x - 13, y + 9]]];
    const ok = spots.find((sp) => !hits(sp[3])) || (S.mapSel === id ? spots[0] : null);
    if (!ok) continue;
    boxes.push(ok[3]);
    labels[id] = ok;
  }
  for (const [id, [x, y]] of pts) {
    const big = id === 'home:me' || id === 'station';
    const g = mapEl('g', { 'data-id': id, style: 'cursor:pointer' });
    if (S.mapSel === id) g.append(mapEl('circle', { cx: x, cy: y, r: 17, fill: '#fc6', 'fill-opacity': 0.45 }));
    g.append(mapEl('text', { x, y: y + 8, 'font-size': big ? 26 : 22, 'text-anchor': 'middle' }, mapIcon(id)), mapEl('title', {}, mapName(id)));
    const lb = labels[id];
    if (lb) g.append(mapEl('text', Object.assign({ x: lb[0], y: lb[1], 'font-size': 12, 'text-anchor': lb[2], fill: 'currentColor',
      'font-weight': S.mapSel === id ? 700 : 400 }, halo), mapName(id)));
    kids.push(g);
  }
  for (const [vid, w] of Object.entries((od.vehicles || {}).own || {})) {
    if (!M[w.at]) continue;
    const [x, y] = xy(M[w.at]);
    kids.push(mapEl('text', { x: x + 14, y: y - 8, 'font-size': 16 }, vid === 'car' ? '🚗' : '🚲'));
  }
  const me = mapMe();
  if (me) { const [x, y] = xy(me); kids.push(mapEl('circle', { cx: x, cy: y, r: 10, fill: 'none', stroke: '#d33', 'stroke-width': 4 }),
    mapEl('circle', { cx: x, cy: y, r: 3, fill: '#d33' })); }
  svg.replaceChildren(...kids);
}
// 外出のウィンドウ (地図と一体): いまの様子 (家・出先・移動中) / 帰る・引き返す / 地図 / 選んだ行き先と行き方ごとの「行く」/ 行き先の一覧.
// 地図か一覧で行き先を押すと, 行き方ごとのボタンが出る (押せば出かける. 移動中・出先なら, いまの地点からそちらへ向かう)
const MAP_GO_NOTE = { walk: '歩いて', transit: '電車・バスで', bike: '自転車で', car: '車で', taxi: 'タクシーで' };
async function mapGo(id, how) {
  const pres = (S.view || {}).presence || {};
  if (S.busy) return;
  const wo = ((S.view || {}).outdoor || {}).with_outing;
  if (wo && id !== 'home:me') {                 // 相手と一緒に出かけている: 一緒に次の場所へ (応じるかは相手しだい)
    S.busy = true;
    try { const r = await api('/api/outing/move', { to: id, how }); handleActResult(r); if (r.refused) toast(`${wo.name}は乗り気でないようだ`, 'err'); }
    catch (e) { toast(e.message, 'err'); } finally { S.busy = false; await refresh(); }
  } else if (id === 'home:me' && (pres.mode === 'out' || pres.mode === 'work')) {      // 家へ: 帰る (行き方を選んで)
    await comeBack(how);
  } else if (pres.mode === 'out' || pres.mode === 'work') {
    S.busy = true;
    try { const r = await api('/api/solo/move', { place: id, how }); if (r.solo && r.solo.text) toast(r.solo.text, 'ok'); toast((r.done || `${mapName(id)}へ向かった`).replace(/^（|）$/g, ''), 'ok'); }
    catch (e) { toast(e.message, 'err'); } finally { S.busy = false; await refresh(); }
  } else await soloStart('out', null, id, how);
  S.mapSel = null;
  if (S.mapDlg && S.mapDlg.open) renderMap();
}
// 電車・バスの経路 (A8): 候補ごとに, 乗り継ぎの並びと「この経路で行く」
const SEG_ICON2 = { walk: '🚶', wait: '⏳', bike: '🚲', car: '🚗', taxi: '🚕' };
function routeList(routes, go) {
  const hm = (t) => new Date(t * 1000).toLocaleTimeString('ja-JP', { hour: '2-digit', minute: '2-digit' });
  return h('div', { style: 'margin-top:6px' }, h('div', { class: 'muted small' }, '電車・バスの経路（時刻表と、いま分かっている遅れから）'),
    ...routes.map((r) => h('div', { class: 'route-card' },
      h('div', { class: 'row', style: 'gap:6px;align-items:center;flex-wrap:wrap' },
        h('b', { class: 'small' }, r.label), h('span', { class: 'small' }, `${hm(r.dep)}→${hm(r.arr)}着（${r.min}分・${r.fare}円${r.transfers ? `・乗り換え${r.transfers}回` : ''}）`),
        r.note ? h('span', { class: 'muted small' }, r.note) : '', h('div', { class: 'spacer' }),
        go ? h('button', { class: 'btn small primary', disabled: S.busy, onclick: () => go(r.key) }, 'この経路で行く') : ''),
      h('div', { class: 'tsteps' }, ...r.steps.map((x, i) => [i ? h('span', { class: 'muted' }, '→') : '',
        h('span', { class: 'tstep' }, `${x.kind === 'ride' ? (x.line_kind === 'bus' ? '🚌' : '🚃') : SEG_ICON2[x.kind] || ''} ${x.kind === 'ride' ? hm(x.t0) + ' ' : ''}${x.label} ${x.min}分${x.late ? `（${x.late}分遅れ）` : ''}${x.crowd ? '（混雑・立つ）' : ''}`)])))));
}
// 時刻を決めて調べる (出発 / 到着. 約束に間に合うかなど). 調べるだけ (出かけるのは上のボタンで, いまから)
function routeSearchBox(to) {
  const f = S.routeQ = S.routeQ && S.routeQ.to === to ? S.routeQ : { to, by: 'now', at: '', res: null };
  const tm = h('input', { type: 'time', value: f.at, style: 'width:7em', onchange: (ev) => { f.at = ev.target.value; } });
  const BY = [['now', 'いま出発'], ['depart', 'に出発'], ['arrive', 'までに到着'], ['first', '始発で'], ['last', '終電で']];
  const timed = (b) => b === 'depart' || b === 'arrive';
  const by = h('select', { class: 'small', onchange: (ev) => { f.by = ev.target.value; tm.disabled = !timed(f.by); } },
    ...BY.map(([k, l]) => h('option', { value: k, selected: f.by === k }, l)));
  tm.disabled = !timed(f.by);
  const run = async () => {
    let at = null;
    if (timed(f.by)) {
      if (!f.at) { toast('時刻を入れてください', 'err'); return; }
      const [hh, mm] = f.at.split(':').map(Number);
      const d = new Date(); d.setHours(hh, mm, 0, 0);
      if (d.getTime() < Date.now() - 3600e3) d.setDate(d.getDate() + 1);       // 過ぎた時刻なら明日
      at = d.getTime() / 1000;
    }
    try { f.res = await api('/api/route', { to, at, by: f.by }); } catch (e) { toast(e.message, 'err'); }
    renderMap();
  };
  return h('div', { style: 'margin-top:6px' },
    h('div', { class: 'row small', style: 'gap:6px;align-items:center;flex-wrap:wrap' }, h('span', { class: 'muted' }, '経路を調べる:'), tm, by,
      h('button', { class: 'btn small', onclick: run }, '🔍 調べる')),
    f.res ? [(f.res.delays || []).length ? h('div', { class: 'small', style: 'color:var(--warn, #c60)' },
      '⚠ ' + f.res.delays.map((x) => `${x.name} ${x.d}分遅れ（${x.cause}）`).join('・')) : '',
    f.res.note ? h('div', { class: 'small' }, f.res.note) : '', f.res.routes.length ? routeList(f.res.routes, null) : h('div', { class: 'muted small' }, '経路が見つかりません')] : '');
}
// 駅・停留所: その日の時刻表 (路線・方面ごと. 時: 分 分 分). 始発と終電がわかる
function stationBox(sid) {
  const T = S.ttCache && S.ttCache.id === sid ? S.ttCache : null;
  if (!T) { api('/api/timetable', { id: sid }).then((r) => { S.ttCache = r; softRender(renderMap); }).catch((e) => toast(e.message, 'err')); }
  return h('div', { class: 'pgroup', style: 'margin-top:6px' },
    h('div', { class: 'row', style: 'gap:6px;align-items:center' }, h('h4', { style: 'margin:0' }, `🚉 ${mapName(sid)}`),
      T ? h('span', { class: 'muted small' }, `${T.holiday ? '土休日' : '平日'}ダイヤ`) : '', h('div', { class: 'spacer' }),
      h('button', { class: 'btn ghost small', onclick: () => { S.mapSel = null; renderMap(); } }, '✕')),
    !T ? h('div', { class: 'muted small' }, '時刻表を読み込んでいます…')
      : T.lines.map((ln) => h('details', { class: 'tt' }, h('summary', { class: 'small' }, `${ln.kind === 'bus' ? '🚌' : '🚃'} ${ln.name}・${ln.dir_label}（始発 ${ln.first}・終${ln.kind === 'bus' ? 'バス' : '電'} ${ln.last}）`),
        h('div', { class: 'tt-body' }, ...Object.keys(ln.hours).sort((a, b) => a - b).map((hh) => h('div', { class: 'small' },
          h('b', { style: 'display:inline-block;width:2.2em' }, String(hh % 24)), ln.hours[hh].map((m) => String(m).padStart(2, '0')).join(' ')))))));
}
// いまの様子 (一人で外にいる・移動中のほか): 相手と一緒に出かけている・相手の家・家 (相手が来ている) など. 地図はどの場面でも開ける (A40)
function mapWhere(od, pres) {
  const wo = od.with_outing;
  const comp = ((S.view || {}).company || []).map((c) => c.name).join('・');
  if (wo) return wo.moving && wo.to ? `🚶 ${wo.name}と${mapName(wo.to)}へ移動中` : wo.moving ? `🚶 ${wo.name}と移動中`
    : `📍 ${wo.name}と${mapName(od.here)}にいる`;
  if (String(od.here || '').startsWith('home:') && od.here !== 'home:me') return `🏠 ${mapName(od.here)}にいる`;
  if (pres.mode === 'none') return `🏠 家にいる${comp ? `（${comp}と）` : ''}`;
  return `いま: ${pres.label || ''}（🏠 家）`;
}
// 店の棚の印 (A112・S136): 特売 / 見切りのシール. 買い物の知らせ・地図のチラシ・買うものリストで同じ部品 (同じ役目は同じ見た目)
const offWord = (off) => (off >= 0.5 - 1e-9 ? '半額' : `${Math.round(off * 10)}割引`);
function dealTag(state, off) {
  if (!state) return '';
  return h('span', { class: 'deal-tag ' + state, title: state === 'sale' ? '今日の特売（チラシに載っている）' : '見切り（お勤め品）のシール' },
    state === 'sale' ? `特売${off ? ' ' + offWord(off) : ''}` : `${offWord(off || 0.2)}のシール`);
}
// 買った品の並び: 品（値段）と印を、読点で
function boughtList(arr) {
  return arr.flatMap((b, i) => [i ? '、' : '', `${b.icon || ''}${b.name}`, dealTag(b.shelf, b.off), `（${yen(b.price)}）`]);
}
// 地図で選んだ店の今日のチラシ (特売は前もって分かってよい. 見切り・品切れは店で見てから)
function flyerRow(pid) {
  const fl = (((S.view || {}).items || {}).flyers || {})[pid];
  if (!fl || !fl.length) return '';
  return h('div', { class: 'small flyer' }, h('b', {}, '📰 今日のチラシ '),
    ...fl.flatMap((x, i) => [i ? '・' : '', `${x.icon}${x.name}`, dealTag('sale', x.off)]));
}
function renderMap() {
  const od = (S.view || {}).outdoor || {};
  const M = od.map || {}, P = od.places || {}, G = od.groups || {};
  const close = () => S.mapDlg.close();
  if (!S.mapView) mapPreset('near');
  drawMap();
  const tv = od.travel;
  const sel = S.mapSel;
  const pres = (S.view || {}).presence || {};
  // 仕事 (職場・バイト先・頼まれごとの家・その行き帰り) からも: 仕事を終えて (働いた時間ぶん), そのまま行き先へ
  const workAway = pres.mode === 'work' && (!!tv || (od.here && od.here !== 'home:me'));
  const free = pres.mode === 'none' || pres.mode === 'out' || workAway;
  const out = pres.mode === 'out' || workAway;
  const goable = (id) => id !== 'office' && id !== 'station' || (OD_CHOICES().out || []).includes(id);
  // いまの様子
  const now = Date.now() / 1000;
  const prog = tv ? Math.min(1, Math.max(0, (now - tv.t0) / Math.max(1, tv.arr - tv.t0))) : 0;
  const status = h('div', { class: 'pgroup', style: 'margin:6px 0;padding:8px' },
    h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;align-items:center' },
      h('b', {}, tv ? `${HOW_ICON[tv.how] || '🚶'} ${tv.label}へ移動中（${tv.how_label}・あと${Math.max(1, Math.round(tv.remain / 60))}分）`
        : out ? `📍 ${mapName(od.here)}にいる${workAway ? '（仕事中）' : ''}` : mapWhere(od, pres)),
      h('div', { class: 'spacer' }),
      out ? h('button', { class: 'btn small primary', disabled: S.busy || (tv && tv.dir === 'home'), onclick: async () => { await comeBack(); renderMap(); } },
        tv && tv.dir === 'home' ? `${tv.label || '家'}へ向かっている` : tv ? '↩ 引き返す' : '🏠 帰る') : ''),
    tv ? h('div', { style: 'height:6px;background:var(--line,#8884);border-radius:3px;margin-top:6px;overflow:hidden' },
      h('i', { style: `display:block;height:100%;width:${Math.round(prog * 100)}%;background:var(--accent,#d77)` })) : '',
    tv ? travelSteps(tv) : '',
    tv ? travelDoing(tv) : '',
    tv && tv.note ? h('div', { class: 'small muted' }, tv.note) : '',
    tv ? h('div', { class: 'small muted' }, tv.dir === 'home' ? `${tv.label || '家'}に着くまでは、まだ外です。行き先を押せば、いまの地点からそちらへ向かえます。`
      : `着くまでは、${tv.label}でのことはできません。行き先を押せば、いまの地点から向かう先を変えられます。`,
      tv.how === 'transit' ? '（電車・バスに乗っていれば、次の駅で降りてそこから）' : '') : '',
    workAway ? h('div', { class: 'small muted' }, tv && tv.dir !== 'home' ? '行き先を押すと、仕事には行かずにそちらへ向かいます。'
      : '行き先を押すと、仕事を終えて（働いた時間ぶんのお給料が入ります）、家に寄らずにそちらへ向かいます。') : '',
    !free ? h('div', { class: 'small muted' }, '出かけられるのは、家にいるか外出中のときです（作業・仕事などを終えてから）。') : '',
    out ? shopCard(pres, true) : '',
    // 出先に置いてきた乗り物: 家から取りに行く (おまかせで向かい, 着いたら乗って家へ. 店が閉まっていても行ける. F14)
    ...Object.entries((od.vehicles || {}).own || {}).filter(([, w]) => w.fetch).map(([vid, w]) => h('div', { class: 'row', style: 'gap:6px;align-items:center;margin-top:6px' },
      h('span', { class: 'small muted' }, `${w.label}は${w.at_label}に置いてある`),
      h('button', { class: 'btn small', disabled: S.busy, title: `${w.at_label}までおまかせで行き、${w.label}に乗って家へ帰る（店が閉まっていても行けます）`,
        onclick: async () => { await fetchVehicle(vid, null); renderMap(); } }, `${vid === 'car' ? '🚗' : '🚲'} ${w.label}を取りに行く`))));
  // 選んだ行き先: 行き方ごとの「行く」
  let detail = '';
  if (sel && String(sel).startsWith('st:')) detail = stationBox(sel);
  else if (sel) {
    const pl = P[sel] || {};
    const r = routeOf(sel);
    const here = sel === od.here && !tv && !(od.with_outing && od.with_outing.moving);     // 一緒に移動中なら, 出たところへ戻るのもあり
    const heading = od.with_outing && od.with_outing.to === sel;        // 一緒に向かっているところ
    const noWith = od.with_outing && sel !== 'home:me' && !(od.with_outing.spots || []).includes(sel);     // 一緒には行けないところ
    const withHome = (od.with_home || {})[sel];          // いま一緒にいる人の家 (F18)
    const can = free && goable(sel) && !here && !heading && !noWith && !od.out_with && pl.open !== false && !(od.with_outing && sel === 'home:me') && !withHome;
    const modes = r ? Object.entries(r.modes || {}).sort(([a], [b]) => (b === r.best) - (a === r.best)) : [];
    detail = h('div', { class: 'pgroup', style: 'margin-top:6px' },
      h('div', { class: 'row', style: 'gap:6px;align-items:center' }, h('h4', { style: 'margin:0' }, `${mapIcon(sel)} ${mapName(sel)}`),
        h('span', { class: 'muted small' }, [placeTip(sel).replace(/\n/g, '・'), r ? `道のり ${r.km}km` : ''].filter(Boolean).join('・')),
        h('div', { class: 'spacer' }), h('button', { class: 'btn ghost small', onclick: () => { S.mapSel = null; renderMap(); } }, '✕')),
      pl.open === false ? h('div', { class: 'small down' }, `閉まっています（${pl.note}）`) : '',
      flyerRow(sel),
      withHome ? h('div', { class: 'small muted' }, withHome) : '',
      od.out_with && !here ? h('div', { class: 'small muted' }, od.out_with) : '',
      od.with_outing && !here ? h('div', { class: 'small' }, sel === 'home:me' ? `${od.with_outing.name}と一緒に帰るときは、「誰かと」の「家に帰る」から`
        : heading ? `いま${od.with_outing.name}と一緒に向かっています`
        : noWith ? `${od.with_outing.name}と一緒に行くところではありません（いまの時間帯にできることがない）`
        : od.with_outing.moving ? `行き先を変えて、${od.with_outing.name}と一緒に行く（応じてくれるかは、その時の気分しだい。何度も変えると嫌がられる）`
        : `${od.with_outing.name}と一緒に行く（応じてくれるかは、その時の気分しだい）`) : '',
      here ? h('div', { class: 'small muted' }, 'いまここにいます') : !goable(sel) ? h('div', { class: 'small muted' }, sel === 'office' ? '職場へは「仕事に行く」から' : '') : '',
      can && modes.length ? h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap;margin-top:6px' },
        ...modes.map(([k, m]) => h('button', { class: 'btn small' + (k === r.best ? ' primary' : ''), disabled: S.busy || !m.ok, why: m.ok ? '' : (m.note || '行けません'),
          title: m.note || '', onclick: () => mapGo(sel, k) },
          `${HOW_ICON[k]} ${od.with_outing && sel !== 'home:me' ? '一緒に' : ''}${MAP_GO_NOTE[k]}${sel === 'home:me' ? '帰る' : '行く'}（${m.min}分${m.fare ? `・${m.fare}円` : ''}）${m.ok ? '' : '×'}`))) : '',
      can && r && (r.routes || []).length ? routeList(r.routes, (key) => mapGo(sel, key)) : '',
      !here ? routeSearchBox(sel) : '');
  }
  // 一覧: 分類ごと, いまいる場所から近い順
  const me = mapMe() || [0, 0];
  const dist = (id) => Math.hypot(M[id][0] - me[0], M[id][1] - me[1]);
  const by = {};
  let hid = 0;           // 町のくじの店は, いまいる場所から NEAR_SHOP_KM 以内だけ一覧に (ほかは「遠くの店も見る」で. 地図には全部)
  for (const id of Object.keys(M)) {
    if (!goable(id) && id !== 'home:me') continue;
    if ((P[id] || {}).world && !S.placeMore && id !== sel && dist(id) > NEAR_SHOP_KM) { hid++; continue; }
    const g = id === 'home:me' ? 'home' : (P[id] || {}).group || 'near'; (by[g] = by[g] || []).push(id);
  }
  const listItem = (id) => { const r = routeText(id); const pl = P[id] || {};
    return h('button', { class: 'btn ghost small', style: 'justify-content:flex-start;text-align:left' + (id === sel ? ';font-weight:700' : '') + (pl.open === false ? ';opacity:.5' : ''),
      title: pl.open === false ? `閉まっています（${pl.note}）` : '', onclick: () => { S.mapSel = id; if (M[id]) S.mapView = S.mapView.all ? { r: 1.5, c: M[id].slice() } : Object.assign(S.mapView, { c: M[id].slice() }); renderMap(); } },
      `${mapIcon(id)} ${mapName(id)}`, r ? h('span', { class: 'muted', style: 'margin-left:4px' }, pl.open === false ? '閉' : r.text) : ''); };
  const pv = (S.mapView || {}).preset;
  const pbtn = (k, label) => h('button', { class: 'btn small' + (pv === k ? ' primary' : ''), onclick: () => { mapPreset(k); renderMap(); } }, label);
  S.mapDlg.replaceChildren(h('div', { style: 'padding:12px' },
    h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px' }, h('b', {}, '🗺 地図'), helpBtn('map'),
      h('span', { class: 'muted small' }, `${(od.weather || {}).icon || ''}${(od.weather || {}).label || ''}${wxTemp(od.weather)}`),
      h('div', { class: 'spacer' }), h('button', { class: 'btn ghost small', onclick: close }, '✕')),
    status,
    detail,
    h('div', { class: 'row', style: 'gap:4px;flex-wrap:wrap;margin:6px 0' },
      pbtn('near', '🏠 家の近所'), pbtn('station', '🚉 駅まわり'), pbtn('town', '🏙 町'), pbtn('all', '🌐 全体'),
      h('button', { class: 'btn small', title: '拡大', onclick: () => S.mapZoom(0.7) }, '＋'),
      h('button', { class: 'btn small', title: '縮小', onclick: () => S.mapZoom(1.4) }, '－'),
      h('button', { class: 'btn small', title: 'いまいる場所を真ん中に', onclick: () => { const m = mapMe(); if (m) { S.mapView = { r: S.mapView.all ? 1.5 : S.mapView.r, c: m.slice() }; renderMap(); } } }, '📍 いま')),
    S.mapSvg,
    h('div', { class: 'muted small' }, 'ホイール・＋－・2 本の指でつまんで拡大と縮小、ドラッグで動かせます。行き先を押すと、行き方ごとの「行く」ボタンが上に出ます。赤い丸がいまいる場所です。'),
    h('div', { style: 'margin-top:8px' }, h('div', { class: 'small', style: 'margin-bottom:2px' }, '行き先（いまいる場所から近い順。目安はおまかせの行き方）'),
      ...Object.keys(G).filter((g) => by[g]).map((g) => h('div', { style: 'margin-bottom:4px' }, h('div', { class: 'muted small' }, G[g]),
        h('div', { style: 'display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:2px 8px' },
          ...by[g].sort((a, b) => dist(a) - dist(b)).map(listItem)))),
      hid || S.placeMore ? h('button', { class: 'btn small ghost', onclick: () => { S.placeMore = !S.placeMore; renderMap(); } },
        S.placeMore ? '近くの店だけにする' : `遠くの店も見る（ほか ${hid} 店。地図には出ています）`) : '')));
}

async function ringDoor(sorry) {     // 相手の家の前でインターホンを鳴らす (core/solo.py door_ring. 迎えてくれれば相手の家で過ごす). sorry: 先に謝る (A119)
  if (S.busy) return;
  S.busy = true;
  try { const r = await api('/api/door/ring', sorry ? { sorry: true } : {}); handleActResult(r.act || r); }
  catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}

async function comeBack(how) {
  const p = (S.view || {}).presence || {};
  if (p.mode === 'out' && p.shop_wait != null && !p.shop && !confirm('まだ買い物の途中です（品を選んでいる）。何も買わずに帰りますか？')) return;
  if (S.busy) return;
  S.busy = true;
  try { const r = await api('/api/presence/back', withT(typeof how === 'string' ? { how } : {})); if (r.traveling) toast(r.text.replace(/^（|）$/g, ''), 'ok'); else handleActResult(r); }
  catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}

/* ---- キャラからの働きかけ: そばにいる人が話しかけてくる / 離れている人からメッセージが来て返事を待たれている */
function renderApproach() {
  const box = $('#approach-box');
  const aps = S.view.approaches || [];
  if (!aps.length) { box.hidden = true; return; }
  box.hidden = false;
  box.classList.toggle('calling', true);
  for (const ap of aps) {          // 新しく話しかけられた・メッセージが来た: 知らせる (同じ働きかけは一度だけ)
    notifyCall(`ap:${ap.cid}:${ap.id}:${Math.round(ap.until)}`, `${ap.icon} ${ap.name}${ap.apart ? 'から' : 'が'}${ap.label}`,
      ap.apart ? '' : 'そばで話しかけられています', !ap.apart, ap.apart ? 'message' : 'talk');
  }
  box.replaceChildren(...aps.map((ap) => {
    const rest = Math.max(0, Math.round(ap.until - Date.now() / 1000));
    return h('div', { class: 'ap-item' },
      h('div', { class: 'req-text' }, h('b', {}, `${ap.icon} ${ap.name}${ap.apart ? 'から' : 'が'}${ap.label}`),
        h('span', { class: 'muted small', id: 'ap-rest-' + ap.cid }, `（あと${Math.ceil(rest / 60)}分）`)),
      ap.choices && !ap.apart     // そばで話しかけられた: 返し方を選ぶ (メッセージの「返す」と同じ. どれが効くかは話の中身と相手しだい)
        ? h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px' },
          ...ap.choices.map((c) => h('button', { class: 'btn small', disabled: S.busy, onclick: () => answerApproach(ap.cid, 'reply', c.id) }, c.label)),
          h('button', { class: 'btn small ghost', disabled: S.busy, onclick: () => answerApproach(ap.cid, 'later') }, ap.later))
      : ap.choices        // メッセージ: トークを開いて「↩ 返す」から返す (写メの感想はトークの帯から) (どれが良く効くかは, 話の中身と相手しだい)
        ? h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px' },
          h('button', { class: 'btn small primary', disabled: S.busy, onclick: () => openChat(ap.cid) }, '📱 トークを開いて返す'),
          h('button', { class: 'btn small ghost', disabled: S.busy, onclick: () => answerApproach(ap.cid, 'later') }, ap.later))
        : h('div', { class: 'row' },
          h('button', { class: 'btn primary', disabled: S.busy, onclick: () => answerApproach(ap.cid, 'accept') }, ap.accept),
          h('button', { class: 'btn', disabled: S.busy, onclick: () => answerApproach(ap.cid, 'later') }, ap.later),
          ap.decline ? h('button', { class: 'btn ghost', disabled: S.busy, onclick: () => answerApproach(ap.cid, 'decline') }, ap.decline) : null));     // 断る (告白・一緒に住もう. A82)
  }));
}

async function answerApproach(cid, ans, choice) {
  if (S.busy) return;
  S.busy = true;
  try {
    const r = await api('/api/approach', { answer: ans, character: cid, choice });
    if (r.entry) handleActResult(Object.assign(r, { entry: Object.assign({ who: cid }, r.entry) }));
  } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}

// キャラのほうから起きた記録 (働きかけ・返事がなかった) を会話欄に出す
function showAutoEntry() {
  const au = S.view.auto;
  if (!au) return;
  if (S.autoSeen === undefined) { S.autoSeen = au.id; return; }   // 開いた直後は出し直さない
  if (au.id === S.autoSeen) return;
  S.autoSeen = au.id;
  const e = S.view.log.find((x) => x.id === au.id);
  if (!e) return;
  showEntry(e, true);
  if (e.job) trackJob(e.job);
}

/* ---- お金タブ: 財布・支払い・銘柄・ニュース・稼ぐ */
// お金タブ: あなたのお金 (財布・借金と借りているお金・仕事・内職・株). 相手とのお金のやりとりは「誰かと」の「お金のこと」
function renderMoney() {
  const v = S.view;
  const L = v.you || {};
  const M = L.market || { assets: [], news: [] };
  const inv = L.invest || {};
  const asset = (a) => {
    const qty = h('input', { type: 'number', min: 1, step: 1, value: S.tradeQty?.[a.id] || 1, class: 'qty',
      oninput: (ev) => { (S.tradeQty = S.tradeQty || {})[a.id] = ev.target.value; } });
    const pl = a.qty ? a.value - a.cost : 0;
    const open = (S.assetOpen || {})[a.id];
    const lim = h('input', { type: 'number', min: 1, step: 1, value: Math.round(a.price), class: 'qty', title: '指値（円）' });
    const days = h('input', { type: 'number', min: 1, max: 30, step: 1, value: 5, class: 'qty', title: '期限（日）' });
    const plan = (M.plans || []).find((p) => p.asset === a.id);
    const amt = h('input', { type: 'number', min: 1000, step: 1000, value: plan ? plan.amount : 10000, class: 'qty', title: '毎月の積立額（円）' });
    const pday = h('input', { type: 'number', min: 1, max: 28, step: 1, value: plan ? plan.day : 10, class: 'qty', title: '毎月の積立日' });
    const pre = M.open ? '' : '予約で';
    return h('div', { class: 'asset' },
      h('div', { class: 'asset-head', title: a.desc, style: 'cursor:pointer', onclick: () => { S.assetOpen = Object.assign({}, S.assetOpen, { [a.id]: !open }); renderMoney(); } },
        h('span', { class: 'ic' }, a.icon), h('b', {}, a.name), a.sector_label ? h('span', { class: 'tag', style: 'margin-left:4px;white-space:nowrap;font-size:11px' }, a.sector_label) : '',
        plan ? h('span', { class: 'tag', style: 'margin-left:4px', title: `毎月${plan.day}日に${yen(plan.amount)}分` }, '積立') : '',
        h('div', { class: 'spacer' }), h('b', { style: 'white-space:nowrap' }, yen(a.price)),
        h('span', { class: 'chg ' + (a.day >= 0 ? 'up' : 'down'), title: '前の取引日の終わりから' }, `${a.day >= 0 ? '+' : ''}${a.day}%`)),
      a.qty ? h('div', { class: 'muted small' }, `保有 ${a.qty}株・評価 ${yen(a.value)}（`,
        h('span', { class: pl >= 0 ? 'up' : 'down' }, `${pl >= 0 ? '+' : ''}${yen(pl)}`), '）') : '',
      open ? [
        h('div', { class: 'muted small' }, a.desc),
        a.history.length > 1 ? sparkline(a.history, `${a.name}の値動き（取引時間の 1 時間ごと）`) : '',
        h('div', { class: 'row trade' }, qty, h('span', { class: 'muted small' }, '株'),
          h('button', { class: 'btn', disabled: S.busy, title: M.open ? 'いまの値段で買う' : '次の取引開始に、そのときの値段で買う', onclick: () => trade(a.id, +qty.value) }, pre + '買う'),
          h('button', { class: 'btn', disabled: S.busy || !a.qty, onclick: () => trade(a.id, -qty.value) }, pre + '売る'),
          a.qty ? h('button', { class: 'btn ghost small', disabled: S.busy, onclick: () => trade(a.id, -a.qty) }, '全部' + (pre || '') + '売る') : ''),
        h('div', { class: 'row trade' }, h('span', { class: 'muted small' }, '指値'), lim, h('span', { class: 'muted small' }, '円・'), days, h('span', { class: 'muted small' }, '日'),
          h('button', { class: 'btn small', disabled: S.busy, title: 'この値段以下になったら買う', onclick: () => marketOrder(a.id, 'buy', +qty.value, +lim.value, +days.value) }, '以下で買う'),
          h('button', { class: 'btn small', disabled: S.busy || !a.qty, title: 'この値段以上になったら売る', onclick: () => marketOrder(a.id, 'sell', +qty.value, +lim.value, +days.value) }, '以上で売る')),
        h('div', { class: 'row trade' }, h('span', { class: 'muted small' }, '積立 毎月'), pday, h('span', { class: 'muted small' }, '日に'), amt, h('span', { class: 'muted small' }, '円'),
          h('button', { class: 'btn small', disabled: S.busy, onclick: () => marketApi('/api/market/plan', { asset: a.id, amount: +amt.value, day: +pday.value }, '積立を設定しました') }, plan ? '変える' : '始める'),
          plan ? h('button', { class: 'btn ghost small', disabled: S.busy, onclick: () => marketApi('/api/market/plan', { drop: plan.id }, '積立をやめました') }, 'やめる') : '')] : '');
  };
  const ok = (k) => ((v.solo || {}).plain || []).some((p) => p.id === k && p.ok) && (v.presence || {}).mode === 'none';
  const EA = v.earn || {};
  $('#tab-money').replaceChildren(
    h('div', { class: 'pgroup money-box' }, h('h4', {}, 'あなたの財布'),
      h('div', { class: 'money-row' }, h('span', {}, '手元'), h('b', {}, yen(L.my_money || 0))),
      inv.value ? h('div', { class: 'money-row' }, h('span', {}, '株（評価額）'),
        h('b', { class: inv.value >= inv.invested ? 'up' : 'down' }, `${yen(inv.value)}（${inv.value >= inv.invested ? '+' : ''}${yen(inv.value - inv.invested)}）`)) : '',
      L.debt ? h('div', { class: 'money-row', title: '払えなかった生活費・家賃。月はじめに少し利息がつきます' }, h('span', {}, '借金'), h('b', { class: 'down' }, yen(L.debt)),
        h('button', { class: 'btn small', disabled: S.busy || !(L.my_money > 0), onclick: () => repay('debt', L.debt, '借金') }, '返す')) : '',
      ...(L.loans || []).map((x) => h('div', { class: 'money-row' }, h('span', {}, `${x.name}に借りている`), h('b', { class: 'down' }, yen(x.amount)),
        h('button', { class: 'btn small', disabled: S.busy || !(L.my_money > 0), title: 'そばにいなければ振り込み（返事はメッセージで）', onclick: () => repay(x.id, x.amount, x.name) }, '返す'))),
      L.in_debt ? h('div', { class: 'muted small' }, '借金のあいだは、食材・洗剤などの必需品しか買えません。') : '',
      (L.money_notes || []).length ? h('div', { class: 'muted small' }, ...L.money_notes.slice(-3).map((x) => h('div', {}, `${fmtTime(x.t)} ${x.text}`))) : ''),
    kakeiboPanel(),
    h('div', { class: 'pgroup' }, h('h4', {}, '稼ぐ'),
      h('div', { class: 'earn' },
        h('button', { class: 'cmd', disabled: S.busy || !ok('work'), why: (v.presence || {}).mode !== 'none' ? presWhy() : (((v.solo || {}).plain || []).find((p) => p.id === 'work') || {}).why || '', onclick: () => soloStart('work'),
          title: '仕事に行きます（そばに誰かいれば告げてから）。戻ったときに働いた時間ぶん稼げます（画面を開いているあいだだけ。閉じたらそこまで）' },
          h('span', { class: 'ic' }, '💼'), h('span', {}, '仕事に行く'), h('small', { class: 'muted' }, '離れた時間ぶん')),
        h('button', { class: 'cmd', disabled: S.busy || !!v.side_job || !!AWAY[(v.presence || {}).mode],
          why: v.side_job ? v.side_job.reason : (AWAY[(v.presence || {}).mode] ? presWhy() : ''), onclick: openTask,
          title: '家でパズルを解いて稼ぎます。難しさ・速さ・ミスで稼ぎが決まります' },
          h('span', { class: 'ic' }, '🧵'), h('span', {}, '内職する'),
          h('small', { class: 'muted' }, v.side_job ? v.side_job.reason.replace(/^.*（(.*)）$/, '$1') : 'パズルを解く'))),
      h('div', { class: 'muted small' }, `体力 ${Math.floor(L.stamina ?? 100)}・今日の勤務 ${(L.work_today || 0).toFixed(1)} / 9時間・仕事スキル ${Math.round((L.skills || {}).work || 0)}`),
      h('div', { class: 'muted small' }, `本業の時給 ${yen(EA.wage || 0)}${EA.wage !== EA.base_wage ? `（始め ${yen(EA.base_wage || 0)}）` : ''}・今月の本業 ${EA.month_h || 0}時間。月ごとの勤務で時給が見直され、6月・12月の10日に賞与が出ます（休みが多いと下がる・出ない）`),
      h('div', { class: 'muted small' }, '仕事に出られるのは 6〜21時（体力20以上）。給料は 6〜23時の分だけ、1日9時間まで。内職は体力10を使います'),
      partTimePanel(EA, v), sideWorkPanel(EA, v), qualsPanel(EA), fleaPanel(EA), lottoPanel(EA)),
    h('div', { class: 'pgroup' }, h('h4', {}, '株', helpBtn('stock')),
      h('div', { class: 'row', style: 'margin-bottom:4px' }, h('span', { class: 'tag' + (M.open ? ' bond' : '') }, M.open ? `📈 取引中（${M.until}まで）` : `🌙 取引時間外（次は ${M.next}）`),
        h('span', { class: 'muted small' }, `買付余力 ${yen(M.buy_power ?? L.my_money ?? 0)}`)),
      h('div', { class: 'muted small', style: 'margin-bottom:6px' }, '取引時間は平日の 9:00〜11:30 と 12:30〜15:00（土日・祝日・年末年始は休み）。値段はそのあいだだけ動き、時間外のニュースは次の取引開始の値段に効きます。時間外の売買は予約になります。ニュースは当たるとは限りません。銘柄を押すと、売買・指値・積立。'),
      ...M.assets.map(asset),
      (M.orders || []).length ? h('div', { class: 'kb-cats' }, h('div', { class: 'muted small' }, '注文中'),
        M.orders.map((o) => h('div', { class: 'money-row small' },
          h('span', {}, `${o.name} ${o.qty}株 ${o.limit ? `${yen(o.limit)}${o.side === 'buy' ? '以下で買う' : '以上で売る'}（${fmtTime(o.until)}まで）` : (o.side === 'buy' ? '予約で買う' : '予約で売る')}`),
          h('button', { class: 'btn ghost small', disabled: S.busy, onclick: () => marketApi('/api/market/cancel', { id: o.id }, '注文を取り消しました') }, '取消')))) : '',
      (M.fills || []).length ? h('div', { class: 'kb-cats' }, h('div', { class: 'muted small' }, '注文・積立の結果'),
        M.fills.map((x) => h('div', { class: 'muted small' }, `${fmtTime(x.t)} ${x.text}`))) : ''),
    (M.rumors || []).length ? h('div', { class: 'pgroup' }, h('h4', {}, '聞いた噂'),
      h('div', { class: 'muted small' }, '知り合いから聞いた話です。当たるとは限りません（会話と気配りのスキルが高いほど、よく聞けて、確かな話が多くなります）。'),
      M.rumors.map((r) => h('div', { class: 'news' },
        h('span', { class: r.dir > 0 ? 'up' : 'down' }, r.dir > 0 ? '△' : '▽'), h('span', {}, `${r.text}`),
        h('span', { class: 'muted small' }, `${fmtTime(r.t)}・${r.via === 'secondhand' ? `${r.src_name}のことを人づてに` : `${r.src_name}から`}`)))) : '',
    h('div', { class: 'pgroup' }, h('h4', {}, 'ニュース'),
      M.news.length ? M.news.map((n) => h('div', { class: 'news' },
        h('span', { class: n.dir > 0 ? 'up' : 'down' }, n.dir > 0 ? '▲' : '▼'), h('span', {}, n.text),
        h('span', { class: 'muted small' }, fmtTime(n.t) + (n.after ? '（時間外）' : '')))) : h('div', { class: 'muted small' }, 'まだニュースはありません')));
}

// アルバイト: いまのバイト (シフト・バイトに行く・辞める) と求人 (応募: 曜日と時間を決める)
function partTimePanel(EA, v) {
  const P = EA.parttime;
  const hm = (t) => new Date(t * 1000).toLocaleString('ja-JP', { month: 'numeric', day: 'numeric', weekday: 'short', hour: '2-digit', minute: '2-digit' });
  if (P) {
    const free = (v.presence || {}).mode === 'none';
    return h('div', { class: 'kb-cats' },
      h('div', { class: 'money-row' }, h('span', {}, `🧑‍💼 ${P.label}（${P.place_label}・時給 ${yen(P.wage)}）`),
        h('button', { class: 'btn small ghost', disabled: S.busy, onclick: () => confirm(`${P.label}を辞めますか？`) && earnApi('/api/earn/parttime/quit', {}) }, '辞める')),
      h('div', { class: 'muted small' }, `シフト: ${P.shift_text}${P.absent ? `・この30日で${P.absent}回休んだ（3回で辞めさせられる）` : ''}`),
      h('div', { class: 'row' },
        h('button', { class: 'cmd', disabled: S.busy || !P.now || !free, why: !free ? presWhy() : !P.now ? `いまはシフトの時間ではありません（${P.shift_text}。前後30分から行けます）` : '', title: 'シフトの時間（前後30分から）に行けます。戻ったとき、シフトと重なった時間ぶんのバイト代が出ます',
          onclick: () => earnApi('/api/earn/parttime/go', withT({}), 'バイトに出かけた') },
          h('span', { class: 'ic' }, '🧑‍💼'), h('span', {}, 'バイトに行く'), h('small', { class: 'muted' }, P.now ? 'いまシフトの時間' : P.next ? `次は ${hm(P.next)}` : ''))));
  }
  const open = S.jobsOpen;
  return h('div', { class: 'kb-cats' },
    h('button', { class: 'btn small', onclick: () => { S.jobsOpen = !open; renderMoney(); } }, open ? '▾ 求人を閉じる' : '▸ アルバイトの求人を見る'),
    open ? (EA.jobs || []).map((j) => {
      const f = (S.jobForm = S.jobForm || {})[j.id] = (S.jobForm || {})[j.id] || { days: [], from: `${String(Math.max(j.hours[0], 17)).padStart(2, '0')}:00`, to: `${String(Math.min(j.hours[1], 21)).padStart(2, '0')}:00` };
      const ng = (EA.rejected || {})[j.id];
      return h('div', { class: 'asset' },
        h('div', { class: 'asset-head' }, h('b', {}, j.label), h('span', { class: 'tag', style: 'margin-left:4px' }, j.place_label), h('div', { class: 'spacer' }), h('b', {}, `時給 ${yen(j.wage)}`)),
        h('div', { class: 'muted small' }, `${j.hours[0]}:00〜${j.hours[1]}:00 のあいだで 1 回 2〜8 時間。${SKILL_NAME[j.skill] || ''}のスキルで少し上下`),
        h('div', { class: 'row trade' }, ...'mon,tue,wed,thu,fri,sat,sun'.split(',').map((d, i) => h('label', { class: 'check' },
          h('input', { type: 'checkbox', checked: f.days.includes(d), onchange: (ev) => { f.days = ev.target.checked ? [...f.days, d] : f.days.filter((x) => x !== d); } }), '月火水木金土日'[i]))),
        h('div', { class: 'row trade' },
          h('input', { type: 'time', value: f.from, step: 1800, style: 'width:7.5em;flex:none', onchange: (ev) => { f.from = ev.target.value; } }), h('span', { class: 'muted small' }, '〜'),
          h('input', { type: 'time', value: f.to, step: 1800, style: 'width:7.5em;flex:none', onchange: (ev) => { f.to = ev.target.value; } }),
          h('button', { class: 'btn small', disabled: S.busy || !!ng, why: ng ? `面接に落ちたばかりです（${fmtTime(ng)}から、また応募できます）` : '', title: '面接があります（身だしなみ・会話で受かりやすく）',
            onclick: () => earnApi('/api/earn/parttime/apply', { job: j.id, shifts: [{ days: f.days.join(','), from: f.from, to: f.to }] }) }, ng ? '少し待つ' : '応募する')));
    }) : '');
}
// 資格: 申し込み (試験の 1 か月前まで・受験料)・勉強 (研鑽の「資格の勉強」)・試験・合否
function qualsPanel(EA) {
  const Q = EA.quals || [];
  if (!Q.length) return '';
  const md = (iso) => { const d = new Date(iso + 'T00:00'); return `${d.getMonth() + 1}/${d.getDate()}（${'日月火水木金土'[d.getDay()]}）`; };
  const st = { applied: '申し込み済み', taken: '結果待ち', pass: '合格', fail: '不合格', absent: '欠席' };
  return h('div', { class: 'kb-cats' },
    h('div', { class: 'muted small' }, '🎓 資格（試験の1か月前までに申し込み、研鑽の「資格の勉強」で勉強時間をためる。合否は試験の2週間後）'),
    ...Q.map((q) => h('div', { class: 'money-row small' },
      h('span', {}, `${q.icon} ${q.label}・${yen(q.fee)}・${q.skills.map((s) => `${SKILL_NAME[s.id]} ${Math.round(s.now)}`).join('／')}（目安 ${q.need}）・勉強 ${Math.round(q.study)}／${q.study_need}時間`,
        h('span', { class: 'muted' }, q.have ? '・✅ 合格（' + q.desc + '）'
          : q.status === 'applied' ? `・申し込み済み（試験 ${md(q.exam)}）`
          : q.status === 'taken' ? '・結果待ち'
          : `${q.status ? '・前回' + st[q.status] : ''}・次の試験 ${q.next_exam ? md(q.next_exam) + `（締め切り ${md(q.deadline)}）` : 'なし'}・${q.desc}`)),
      q.have || q.status === 'applied' || q.status === 'taken' ? ''
        : h('button', { class: 'btn small', disabled: S.busy, title: `受験料 ${yen(q.fee)} を払って申し込みます`,
          onclick: () => earnApi('/api/quals/apply', { id: q.id }, '申し込んだ') }, '申し込む'))));
}
// 副業 (スキルを生かす依頼) と, 知り合いからの頼まれごと
function sideWorkPanel(EA, v) {
  const G = EA.gigs || { offers: [], kinds: [], rep: {} };
  const free = (v.presence || {}).mode === 'none';
  const until = (t) => `${fmtTime(t)}まで`;
  return h('div', { class: 'kb-cats' },
    h('div', { class: 'muted small' }, '💡 副業の依頼（スキルと評判しだいで、ときどき来ます）: ' + G.kinds.map((k) => `${k.label}${k.open ? `（評判 ${G.rep[k.id] ?? 30}）` : `（${SKILL_NAME[k.skill]} ${k.min} から）`}`).join('・')),
    ...G.offers.map((o) => h('div', { class: 'money-row small' },
      h('span', {}, `${o.icon} ${o.label}・${o.client}（${o.h}時間ほど・${yen(o.pay)}くらい・${until(o.until)}）`),
      h('button', { class: 'btn small', disabled: S.busy || !free, why: free ? '' : presWhy(), title: '取りかかります（終わったら戻る）。時間と出来ばえで報酬と評判が決まります',
        onclick: () => earnApi('/api/earn/gig', withT({ id: o.id }), '取りかかった') }, '取りかかる'))),
    (EA.favors || []).length ? h('div', { class: 'muted small', style: 'margin-top:4px' }, '🤝 頼まれごと（日時はトークの約束の欄で決めます。当日は相手の家へ。お礼をもらえるかは仲しだい）') : '',
    ...(EA.favors || []).map((f) => h('div', { class: 'money-row small' },
      h('span', {}, `${f.name}から: ${f.label}（${f.h}時間ほど）・${f.status_label || until(f.until)}`),
      h('div', { class: 'row' },
        f.appoint && (f.status === 'set' || f.status === 'waiting')
          ? h('button', { class: 'btn small', disabled: S.busy || !free, why: free ? '' : presWhy(), onclick: () => goAppoint(f.appoint) }, f.kind === 'plants' ? '水やりに行く' : '相手の家へ')
          : '',
        h('button', { class: 'btn small', disabled: S.busy, title: 'トークの約束の欄で、引き受ける・日時を返す・断る', onclick: () => openChat(f.cid) }, '📱 トークで答える'),
        h('button', { class: 'btn small ghost', title: 'カレンダーで見る（予定と見比べて、日時を返せます）', onclick: () => openCal(f.at || null) }, '🗓')))));
}
// フリマ: 使わない持ち物を出品 (売れるかと値段は, 品物と時期しだい)
function fleaPanel(EA) {
  const fl = EA.flea || [], its = EA.flea_items || [];
  const open = S.fleaOpen;
  return h('div', { class: 'kb-cats' },
    h('button', { class: 'btn small', onclick: () => { S.fleaOpen = !open; renderMoney(); } }, `${open ? '▾' : '▸'} 📦 フリマ${fl.length ? `（出品中 ${fl.length}）` : ''}`),
    open ? [
      h('div', { class: 'muted small' }, '使わない持ち物を出品します（食べ物・消耗品は出せません）。相場（定価の半分くらい）より安いほど早く売れ、季節でも売れ行きが変わります（服は衣替えの時期、マフラーは秋冬）。売れると手数料 10% と送料が引かれます。30日で売れなければ手元に戻ります。'),
      ...fl.map((x) => h('div', { class: 'money-row small' }, h('span', {}, `${x.icon} ${x.name} ${yen(x.price)}（手取り ${yen(x.net)}・相場 ${yen(x.fair)}・${fmtTime(x.until)}まで）`),
        h('button', { class: 'btn ghost small', disabled: S.busy, onclick: () => earnApi('/api/earn/flea_cancel', { id: x.id }) }, '取り下げる'))),
      its.length ? its.map((it) => {
        const pr = h('input', { type: 'number', min: 100, step: 100, value: it.fair, class: 'qty', title: '値段（円）' });
        return h('div', { class: 'money-row small' }, h('span', {}, `${it.icon} ${it.name}（${it.n}個・定価 ${yen(it.price)}・送料 ${yen(it.ship)}）`),
          h('div', { class: 'row' }, pr, h('span', { class: 'muted small' }, '円'),
            h('button', { class: 'btn small', disabled: S.busy, onclick: () => earnApi('/api/earn/flea', { item: it.id, price: +pr.value }) }, '出品')));
      }) : h('div', { class: 'muted small' }, '出品できる持ち物がありません')] : '');
}
// 宝くじ: 売り場のある行き先で買い, 金曜の 18 時に抽せん (ほぼ当たらない)
function lottoPanel(EA) {
  const L = EA.lotto || { tickets: [], results: [] };
  const n = h('input', { type: 'number', min: 1, max: 100, step: 1, value: 10, class: 'qty' });
  return h('div', { class: 'kb-cats' },
    h('div', { class: 'row' }, h('span', { class: 'small' }, `🎫 宝くじ（1枚${yen(L.price || 300)}・金曜18時に抽せん）`),
      L.can ? [n, h('span', { class: 'muted small' }, '枚'), h('button', { class: 'btn small', disabled: S.busy, onclick: () => earnApi('/api/earn/lotto', { n: +n.value }) }, '買う')]
        : h('span', { class: 'muted small' }, '駅前・商店街・モールの売り場で買えます')),
    L.tickets.length ? h('div', { class: 'muted small' }, '抽せん待ち: ' + L.tickets.map((t) => `${t.n}枚（${fmtTime(t.draw)}）`).join('・')) : '',
    L.results.length ? h('div', { class: 'muted small' }, '結果: ' + L.results.map((r) => `${fmtTime(r.t)} ${r.n}枚 ${r.won ? yen(r.won) : 'はずれ'}`).join('・')) : '');
}
async function earnApi(path, body, okMsg) {
  if (S.busy) return;
  S.busy = true;
  try {
    const r = await api(path, body);
    if (r.entry || r.act) handleActResult(r.act || r); else if (r.text) toast(r.text, r.ok === false ? 'err' : 'ok'); else if (okMsg) toast(okMsg, 'ok');
  } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}

// 家計簿: 見えるのは, つけた分だけ (記録した日ごとの出入り・分類ごとの合計) と, 1日にどれくらい稼げばいいかの見積もり
function kakeiboPanel() {
  const K = S.view.kakeibo;
  if (!K) return '';
  const E = K.estimate || {};
  const F = E.fixed || {};
  const sign = (n) => `${n > 0 ? '+' : ''}${yen(n)}`;
  const open = S.kbOpen || {};
  return h('div', { class: 'pgroup kakeibo' }, h('h4', {}, '📒 家計簿', helpBtn('kakeibo')),
    h('div', { class: 'muted small' }, K.last_written ? `最後につけたのは ${K.since_days === 0 ? '今日' : K.since_days + '日前'}（${fmtTime(K.last_written)}）`
      : 'まだつけていません（家事 → 家計簿をつける）'),
    h('div', { class: 'kb-est' },
      h('div', {}, h('b', {}, '1日あたり稼げばいい額: '), E.need ? `${yen(E.need[0])}〜${yen(E.need[1])}くらい` : `固定費だけで ${yen(Math.max(0, (F.total || 0) - (E.passive || 0)))} ほど`,
        h('span', { class: 'muted small' }, `（${E.note || ''}）`)),
      h('div', { class: 'muted small' }, `決まっている出費（1日あたり）: 家賃・光熱費・通信費 ${yen(F.rent || 0)}・生活費 ${yen(F.living || 0)}${F.interest ? `・借金の利息 ${yen(F.interest)}` : ''}`
        + (E.variable ? `／記録からの食費・買い物など ${yen(E.variable[0])}〜${yen(E.variable[1])}` : '') + `／毎日のわずかな収入 ${yen(E.passive || 0)}`)),
    (K.cats || []).length ? h('div', { class: 'kb-cats' }, h('div', { class: 'muted small' }, 'この30日の記録（分類ごと）'),
      K.cats.map((c) => h('div', { class: 'money-row small' }, h('span', {}, c.label), h('b', { class: c.total >= 0 ? 'up' : 'down' }, sign(c.total))))) : '',
    (K.days || []).map((d) => h('div', { class: 'kb-day' },
      h('div', { class: 'row', style: 'cursor:pointer', onclick: () => { S.kbOpen = Object.assign({}, open, { [d.day]: !open[d.day] }); renderMoney(); } },
        h('span', {}, `${open[d.day] ? '▾' : '▸'} ${d.day.slice(5).replace('-', '/')}`), d.fuzzy ? h('span', { class: 'muted small' }, 'うろ覚え') : '',
        h('div', { class: 'spacer' }), d.in ? h('span', { class: 'up small' }, sign(d.in)) : '', h('span', { class: 'down small' }, sign(d.out))),
      open[d.day] ? d.items.map((x) => h('div', { class: 'money-row small muted' }, h('span', {}, `${x.label}${x.n ? '・' + x.n : ''}${x.approx ? '（約）' : ''}`), h('span', {}, sign(x.a)))) : '')));
}

async function repay(to, owed, name) {
  if (S.busy) return;
  const v = prompt(`${name}に返す額（円）`, String(Math.min(owed, (S.view.you || {}).my_money || 0)));
  if (v === null) return;
  const amount = Math.trunc(+v);
  if (!(amount > 0)) return toast('返す額を入れてください', 'err');
  S.busy = true;
  try { const r = await api('/api/money/repay', { to, amount }); toast(`${yen(r.amount)}返しました${r.left ? `（残り ${yen(r.left)}）` : '（完済）'}`); }
  catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}
async function marketApi(path, body, ok) {
  if (S.busy) return;
  S.busy = true;
  try { await api(path, body); if (ok) toast(ok, 'ok'); } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}
function marketOrder(asset, side, qty, limit, days) {
  qty = Math.trunc(qty);
  if (!(qty > 0)) return toast('株数を入れてください', 'err');
  if (!(limit > 0)) return toast('値段を入れてください', 'err');
  return marketApi('/api/market/order', { asset, side, qty, limit, days }, `指値の注文を出しました（${yen(limit)}${side === 'buy' ? '以下で買う' : '以上で売る'}）`);
}
async function trade(asset, qty) {
  qty = Math.trunc(qty);
  if (!qty) return toast('株数を入れてください', 'err');
  if (S.busy) return;
  S.busy = true;
  try { handleActResult(await api('/api/market/trade', withT({ asset, qty }))); } catch (e) { toast(e.message, 'err'); }
  finally { S.busy = false; await refresh(); }
}

/* ---- 内職 (パズル: マインスイーパ・数独・ピクロス・15パズル). 盤面と答え合わせはサーバ */
function openTask() {
  const dlg = $('#task-dlg');
  const act = S.view && S.view.task_active;
  if (S.task && (!act || S.task.tk.token !== act || S.task.done)) S.task = null;     // 画面に残っていた古い作業 (サーバに無い) は捨てる
  if (act) {                                            // やりかけの内職: いつも続きから (再起動・別の画面から戻ったあとも)
    if (S.task) { if (!dlg.open) dlg.showModal(); renderTask(); return; }
    $('#task-body').replaceChildren(h('p', { class: 'muted' }, 'やりかけの内職を読み込んでいます…'));
    if (!dlg.open) dlg.showModal();                     // 先に開く (盤の大きさは作業画面の幅で決める)
    resumeTask();
    return;
  }
  const why = S.view && S.view.side_job;          // 休憩中・体力不足などで始められない: 先に理由を出す
  if (why) {
    $('#task-sub').textContent = '';
    $('#task-body').replaceChildren(h('p', {}, `🧵 ${why.reason}`),
      h('p', { class: 'muted small' }, '内職は手を動かした時間ぶん体力を使います（1時間でおよそ12）。続けてやるほど疲れが早く、間に休むと戻ります。'),
      h('button', { class: 'btn', onclick: () => dlg.close() }, '閉じる'));
    if (!dlg.open) dlg.showModal();
    return;
  }
  const cat = (S.boot && S.boot.puzzles) || { kinds: [], levels: [] };
  S.taskLevel = S.taskLevel || 'easy';
  const draw = () => {
    $('#task-sub').textContent = '';
    $('#task-body').replaceChildren(
      h('p', { class: 'muted' }, '知られたパズルを解いて稼ぎます。解けたら難しさに応じた額（仕事スキルで上がる）、速いほど・ミスが少ないほど多め。途中でやめると少しだけ。体力はかかった時間ぶん使い、続けてやるほど疲れが早くなります。'),
      h('div', { class: 'row pz-levels' }, h('span', { class: 'muted small' }, '難しさ'),
        cat.levels.map((l) => h('button', { class: 'btn small' + (S.taskLevel === l.id ? ' primary' : ''), onclick: () => { S.taskLevel = l.id; draw(); } }, l.name))),
      h('div', { class: 'task-pick' }, cat.kinds.map((k) => h('button', { class: 'cmd', onclick: () => startTask(k.id, S.taskLevel) },
        h('b', {}, k.name), h('small', { class: 'muted' }, k.desc)))));
  };
  draw();
  dlg.showModal();
}

async function resumeTask() {
  let tk;
  try { tk = await api('/api/task/resume', {}); } catch (e) { toast(e.message, 'err'); await refresh(); return; }
  beginTask(tk);
  toast('やりかけの内職の続きから', 'ok');
}
async function startTask(kind, level) {
  let tk;
  $('#task-body').replaceChildren(h('p', { class: 'muted' }, '盤面を作っています…'));      // スリザーリンクの難などは数秒かかる
  try { tk = await api('/api/task/start', { kind, level, tell: S.ui.tellNear !== false }); } catch (e) {
    toast(e.message, 'err');
    await refresh();
    if ((S.view || {}).task_active) { S.task = null; openTask(); }      // やりかけがあった: その続きを開く
    return;
  }
  if (tk.refused) {                // そばにいる相手に「今はしないで」と言われた (core/home.py ask)
    toast(tk.text, 'err');
    const d = $('#task-body').closest('dialog');
    if (d) d.close();
    await refresh();
    return;
  }
  beginTask(tk);
}
// 盤の描画と操作 (beginTask / renderTask など) は static/puzzles.js (単独版 puzzle_lab と同じもの)

async function finishTask(gaveUp) {
  const T = S.task;
  if (!T || T.done) return;
  T.done = true;
  clearInterval(T.timer);
  document.removeEventListener('keydown', T.key);
  try {
    const r = await api('/api/task/finish', withT({ token: T.tk.token }));
    const k = r.task;
    T.view = k.view;
    renderTask(h('div', { class: 'task-result' },
      h('div', {}, k.solved ? `✨ できあがり（${fmtSec(k.sec)}${k.fast ? '・速い！' : ''}・ミス ${k.miss}）` : `${k.view && k.view.stuck ? '動かせなくなった' : '途中でやめた'}（${fmtSec(k.sec)}・ミス ${k.miss}）`),
      h('div', { class: 'big' }, yen(k.pay)),
      h('div', { class: 'muted' }, `体力 −${k.stamina}${k.tired ? '（続けてやっているので、疲れが早い）' : ''}`),
      r.entry && r.entry.skill && r.entry.skill.work ? h('div', { class: 'muted' }, `仕事スキル +${r.entry.skill.work}`) : '',
      r.entry && r.entry.skill && r.entry.skill.write ? h('div', { class: 'muted' }, `文章スキル +${r.entry.skill.write}`) : '',
      h('button', { class: 'btn primary', onclick: () => $('#task-dlg').close() }, '閉じる')));
    handleActResult(r);
  } catch (e) { toast(e.message, 'err'); $('#task-dlg').close(); }
  S.task = null;
  await refresh();
  void gaveUp;
}

function closeTask() {                // 「やめる」(途中でやめて, 進んだぶんだけ稼ぐ)
  const T = S.task;
  if (T && !T.done) {
    if (!confirm('途中でやめますか？（進んだぶんの少しだけ稼げます）')) return;
    finishTask(true);
    return;
  }
  $('#task-dlg').close();
}
// ✕・Esc: やめずに, 一時停止して閉じる (家事・研鑽・設定などができる. 続きは「内職」か「内職の続きを開く」から)
async function hideTask() {
  const T = S.task;
  if (T && !T.done && !T.paused && T.view) {
    await taskPause(true);
    if (!T.paused) return;              // 止められなかった (理由はお知らせに出ている)
  }
  $('#task-dlg').close();
  await refresh();
}

const SKILL_HINT = {
  talk: '会話のコマンドの効き目。上がると話が弾みやすく、低いと沈黙することも',
  touch: 'ふれあいのコマンドの効き目。低いうちは、急にするとびっくりされることも',
  cook: '料理・おやつ・お茶の効き目。低いと失敗することも、高いと絶品に',
  work: '仕事のお給料と、内職の単価',
  house: '片付けのはかどり。家事・一緒に掃除・研鑽で伸びる',
  care: '相手の様子の見え方（見た目の印象のずれが小さい・何かあったことに気づきやすい）。様子を見る・何かあった？・相談にのる・研鑽で伸びる',
  groom: '出先で会った人との知り合いやすさ（少しだけ）。出かける・服を買う・研鑽で伸びる',
  budget: '家計簿の覚えのよさ（丸め・書き漏らしが減り、見積もりの幅が狭い）、買い物で少し安く買え衝動買いが減り、品切れのとき代わりの品を選べる。家計簿・買い物・研鑽で伸びる',
  write: '文章の仕事（副業）の依頼の来やすさと出来ばえ。研鑽（文章の書き方の本があると伸びやすい）と文章の仕事で伸びる',
};
/* ---- 見た目でわかること: 数値は出さず, 様子から受ける印象だけ (少しずれることもある) */
const LOOK = {
  satiety: ['ぺこぺこそう', 'お腹すいてそう', 'ふつう', '満たされてそう', 'お腹いっぱいそう'],
  hydration: ['からからそう', '喉が渇いてそう', 'ふつう', '潤ってそう', '十分そう'],
  energy: ['ぐったりしている', '疲れてそう', 'ふつう', '元気そう', 'とても元気そう'],
  sleepiness: ['ぱっちり', '目は冴えてそう', 'ふつう', '眠そう', 'とても眠そう'],
  hygiene: ['くたびれてる', 'ちょっと気になる', 'ふつう', 'さっぱりしてる', 'すっきり清潔'],
  health: ['具合が悪そう', '顔色がいまいち', 'ふつう', '調子よさそう', 'はつらつ'],
  mood: ['沈んでいる', '浮かない顔', 'ふつう', '機嫌よさそう', 'ご機嫌'],
  stress: ['のびのびしてる', '落ち着いてる', 'ふつう', 'ぴりぴりしてそう', '張りつめてる'],
  boredom: ['夢中そう', '楽しそう', 'ふつう', '退屈そう', 'とても退屈そう'],
  loneliness: ['満たされてそう', '落ち着いてる', 'ふつう', '寂しそう', 'とても寂しそう'],
  shyness: ['平然としてる', 'いつもどおり', 'ほんのり赤い', '照れてる', '真っ赤'],
};
const LOOK_FUZZ = { stress: 18, loneliness: 18 };       // 外からは読みにくいものは, ずれが大きい
// 見た感じの値: 同じ時間帯のうちは同じ印象になるよう, ずれは param と時刻 (1時間単位) で決める
function lookVal(p, val) {
  const seed = [...(p.id + Math.floor(Date.now() / 3600000))].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7);
  const care = ((S.view || {}).you || {}).care || 0;      // 気配りがあるほど, 印象のずれが小さい
  return val + ((seed % 1000) / 1000 - 0.5) * 2 * (LOOK_FUZZ[p.id] || 10) * (1 - 0.5 * care);
}
function lookWord(p, val) {
  const words = LOOK[p.id];
  if (!words) return null;                                // 好感度・信頼など, 見ただけではわからない
  const n = Math.max(0, Math.min(99.9, (lookVal(p, val) - (p.min ?? 0)) / ((p.max ?? 100) - (p.min ?? 0)) * 100));
  return words[Math.floor(n / 20)];
}
function statMode() { return S.peek ? 'exact' : (S.ui.stats || 'exact'); }
const seesExact = () => statMode() === 'exact';
// 相手の様子のタグ: 正確な数値の設定のとき以外は, 見えない値 (好感度・信頼・ドキドキ) のタグを出さず,
// 見える値のタグも, ステータスタブの「見た感じ」と同じずれを通した値でその値の条件を満たすときだけ出す
function seenTags(t) {
  if (seesExact()) return t.tags;
  return t.tags.filter((x) => {
    const p = S.boot.params.find((q) => q.id === x.param);
    if (!p || !LOOK[p.id]) return false;
    const tag = (p.tags || []).find((g) => g.label === x.label);
    const v = lookVal(p, t.params[p.id] ?? 0);
    return !tag || String(tag.when || '').split(',').every((c) => {
      const m = c.trim().match(/^(\w+)\s*(>=|<=|>|<)\s*(-?[\d.]+)$/);
      if (!m || m[1] !== p.id) return true;
      const n = +m[3];
      return m[2] === '>=' ? v >= n : m[2] === '<=' ? v <= n : m[2] === '>' ? v > n : v < n;
    });
  });
}

// 「誰かと」の「ようす」: 相手のからだ・こころ (表示設定に従う: 数値 / 見た感じ / 隠す) と, いまの気分の理由
function paramRows(params, mode, flash) {
  return (list) => list.map((p) => {
    const val = params[p.id] ?? 0;
    if (mode === 'look') {
      const w = lookWord(p, val);
      return h('div', { class: 'prow look' }, h('span', {}, p.name), h('span', { class: w ? '' : 'muted' }, w || '？（見ただけではわからない）'));
    }
    const pct = ((val - (p.min ?? 0)) / ((p.max ?? 100) - (p.min ?? 0))) * 100;
    const d = flash ? S.lastDeltas[p.id] : null;
    return h('div', { class: 'prow' + (d ? ' flash' : ''), title: p.id },
      h('span', {}, p.name),
      h('div', { class: 'bar' }, h('i', { style: `width:${pct}%;background:${level(p, val)}` })),
      h('span', { class: 'pval' }, d ? `${d > 0 ? '+' : ''}${d}` : Math.round(val)));
  });
}
function renderStatus() {
  const t = T();
  const box = $('#tab-status');
  if (!t) { box.replaceChildren(); return; }
  const groups = [['physical', 'からだ'], ['mental', 'こころ']];
  const others = S.boot.params.filter((p) => !['physical', 'mental'].includes(p.group));
  const mode = statMode();
  const rows = paramRows(t.params, mode, true);
  const sc = t.scene;
  const flags = [sc.asleep && '睡眠中', sc.busy && '手が離せない'].filter(Boolean).join('・');
  const L = t.life || {};
  const reasons = (L.reasons || []).map((r) => h('div', { class: 'reason ' + r.mood },
    h('span', {}, r.mood === 'good' ? '😊' : '😣'),
    h('span', {}, r.tell),
    h('span', { class: 'muted small' }, fmtTime(r.t))));
  box.replaceChildren(
    h('div', { class: 'scene-box' },
      h('div', {}, h('b', {}, '時間帯 '), S.view.phase.label),
      h('div', {}, h('b', {}, 'いま '), `${sc.label}（${sc.location || '—'}）`, flags ? `　${flags}` : ''),
      h('div', {}, h('b', {}, '最後のふれあい '), t.absent < 1 ? `${Math.round(t.absent * 60)}分前` : `${t.absent.toFixed(1)}時間前`)),
    h('div', { class: 'pgroup' }, h('h4', {}, 'いまの気分の理由'),
      reasons.length ? reasons : h('div', { class: 'muted small' }, '特になし')),
    (S.ui.stats || 'exact') !== 'exact' ? h('div', { class: 'peek row' },
      h('span', { class: 'muted small' }, S.peek ? '一時的に正確な数値を表示中' : mode === 'look' ? `${t.name}の様子（見た感じ。正確とは限りません）` : `${t.name}のステータスは隠しています`),
      h('div', { class: 'spacer' }),
      h('button', { class: 'btn ghost small', onclick: () => {
        S.peek = !S.peek;
        clearTimeout(S.peekTimer);
        if (S.peek) S.peekTimer = setTimeout(() => { S.peek = false; renderStatus(); }, 60000);
        renderStatus();
      } }, S.peek ? '戻す' : '数値を見る（1分）')) : '',
    ...(mode === 'hidden' ? [] : [
      ...groups.map(([g, label]) => h('div', { class: 'pgroup' }, h('h4', {}, `${t.name}の${label}`), rows(S.boot.params.filter((p) => p.group === g)))),
      others.length ? h('div', { class: 'pgroup' }, h('h4', {}, `${t.name}のその他`), rows(others)) : '']),
  );
  setTimeout(() => { S.lastDeltas = {}; }, 4000);
}

/* ---------------------------------------------------------------- 関係性 tab */
// 知っている人全員: 間柄の段階・最後に会った/連絡した日・あなたが知っていること (好きなもの・聞いた話)・貸し借り・見た目の印象
const KNOWN_LABEL = { like: '好き', dislike: '苦手', heard: '聞いた話' };
function ago(t) {
  if (!t) return '—';
  const d = Math.floor((Date.now() / 1000 - t) / 86400);
  const dt = new Date(t * 1000);
  return d <= 0 ? `今日 ${hhmm(t)}` : d === 1 ? '昨日' : `${d}日前（${dt.getMonth() + 1}/${dt.getDate()}）`;
}
const SCHED_VIA = { talk: '本人から', secondhand: '人づてに', workplace: '職場で見かけた', message: 'メッセージで' };
// 相手の知り合い (core/circle.py): どうやって知ったか・話しぶりから分かった向き
const CIRCLE_VIA = { phone: '電話で', message: 'メッセージで', talk: '話で', decline: '誘いを断られたときに', spot: '出先で紹介された', grumble: '愚痴で' };
const CIRCLE_FEEL = { warm: '仲がよさそう', uneasy: '苦手そう' };
// 関係性のポップ (A108・S130): 左に人の一覧 (そばにいる → 最近会った順. 間柄で絞る), 右に選んだ人のことをカードで.
// 選んだ人は S.peopleSel に覚える (描き直しで戻らない). 中身の値 (view.people) は変えない. 見えないはずのものは出さない (showApart)
function openPeople(cid) {
  if (!S.peopleDlg) { S.peopleDlg = h('dialog', { class: 'modal plan-dlg ppl-dlg', id: 'people-dlg' }); document.body.append(S.peopleDlg); }
  if (cid) S.peopleSel = cid;
  renderPeople(true);
  if (!S.peopleDlg.open) S.peopleDlg.showModal();
}
function renderPeople(force) {
  const aps = S.view.approaches || [];
  $('#btn-people').classList.toggle('dot', aps.some((a) => a.apart));      // 離れている人からの働きかけ
  const dlg = S.peopleDlg;
  if (!dlg || (!dlg.open && !force)) return;
  const all = (S.view.people || []).slice().sort((a, b) => (!!b.mode - !!a.mode) || ((b.last_met || 0) - (a.last_met || 0)));
  const stages = [...new Map(all.map((p) => [p.stage, p.stage_label])).entries()];
  const st = S.peopleStage = stages.some(([k]) => k === S.peopleStage) ? S.peopleStage : 'all';
  const ps = st === 'all' ? all : all.filter((p) => p.stage === st);
  const p = ps.find((x) => x.id === S.peopleSel) || ps[0];
  if (p) S.peopleSel = p.id;
  const mode = statMode();
  const faceOf = (x, cls) => { const f = h('div', { class: 'who-face ' + cls }); if (x.face) f.style.backgroundImage = `url("${imgUrl(x.face)}")`; else f.textContent = x.name.slice(0, 1); return f; };
  const chip = (k, label, n) => h('button', { class: 'btn small' + (st === k ? ' primary' : ' ghost'), onclick: () => { S.peopleStage = k; renderPeople(); } }, `${label} ${n}`);
  const list = h('div', { class: 'plan-left ppl-list' },
    stages.length > 1 ? h('div', { class: 'kind-tabs' }, chip('all', 'みんな', all.length),
      ...stages.map(([k, label]) => chip(k, `${BOND_IC[k] || ''}${label}`, all.filter((x) => x.stage === k).length))) : '',
    ...ps.map((x) => h('button', { type: 'button', class: 'ppl-item' + (p && x.id === p.id ? ' on' : ''), onclick: () => { S.peopleSel = x.id; renderPeople(); } },
      faceOf(x, 'small'),
      h('span', { class: 'ppl-item-main' }, h('b', {}, x.name), h('span', { class: 'muted small' }, `${BOND_IC[x.stage] || ''}${x.stage_label}`),
        x.mode || x.pending_msg ? h('span', { class: 'small' }, [x.mode ? '👥 そばにいる' : '', x.pending_msg ? '📱 返信待ち' : ''].filter(Boolean).join('・')) : ''))),
    all.length ? '' : h('p', { class: 'muted' }, 'まだ知っている人がいません。出かけると、偶然だれかに会うことがあります。'));
  const card = (title, ...kids) => { const k = kids.flat().filter(Boolean); return k.length ? h('div', { class: 'ppl-card' }, h('h4', {}, title), ...k) : ''; };
  const grid = (...rows) => { const r = rows.filter(Boolean); return r.length ? h('div', { class: 'person-grid' }, ...r.flat()) : ''; };
  const row = (label, val) => [h('span', { class: 'muted' }, label), h('span', {}, val)];
  // 時系列: 日付を左に揃える. 古い・もう違うかもは薄く
  const tl = (items) => (items.length ? h('div', { class: 'ppl-tl' }, ...items.map(([t, text, dim, tag]) => [h('span', { class: 'muted small' }, ago(t)),
    h('span', { class: dim ? 'muted' : '' }, text, tag ? h('span', { class: 'tag', style: 'margin-left:4px' }, tag) : '')]).flat()) : '');
  const feel = (k) => (k.feel ? `（${CIRCLE_FEEL[k.feel] || ''}）` : '');
  const stockVia = (k) => (k.about ? `${k.about}のことを人づてに` : k.via === 'message' ? 'メッセージで' : '本人から');
  let main;
  if (!p) main = h('div', { class: 'plan-right ppl-main' }, h('p', { class: 'muted' }, all.length ? 'この間柄の人はいません。' : ''));
  else {
    const near = !!p.mode;
    const see = near || S.ui.showApart;
    const look = see && mode !== 'hidden'
      ? ['mood', 'energy', 'health', 'loneliness'].map((id) => S.boot.params.find((x) => x.id === id)).filter(Boolean)
        .map((x) => (mode === 'look' || !near ? `${x.name}: ${lookWord(x, p.params[x.id] ?? 0) || '？'}` : `${x.name} ${Math.round(p.params[x.id] ?? 0)}`)).join('・')
      : '？（いまは見えない）';
    const likes = p.known.filter((k) => k.kind === 'like'), dislikes = p.known.filter((k) => k.kind === 'dislike');
    const heard = p.known.filter((k) => k.kind === 'heard'), stock = p.known.filter((k) => k.kind === 'stock');
    const job = p.job;
    const ff = p.forfeit ? ffLines(p.forfeit, p.name, 'her') : [];    // あなたの受ける分は「一人で」のあなたの欄
    main = h('div', { class: 'plan-right ppl-main' },
      h('div', { class: 'ppl-card ppl-head' }, faceOf(p, 'big'),
        h('div', { style: 'flex:1;min-width:0' },
          h('div', {}, h('b', { class: 'ppl-name' }, p.name), h('span', { class: 'tag bond' + (near ? '' : ' apart'), style: 'margin-left:6px' }, `${BOND_IC[p.stage] || ''}${p.stage_label}`),
            near ? h('span', { class: 'tag', style: 'margin-left:4px' }, '👥 そばにいる') : '', p.pending_msg ? h('span', { class: 'tag', style: 'margin-left:4px' }, '📱 返信待ち') : ''),
          h('div', { class: 'muted small' }, p.label)),
        p.stage !== 'known' && !near ? h('button', { class: 'btn small', title: 'スマホで連絡する', onclick: () => openChat(p.id) }, '📱 連絡') : '',
        h('button', { class: 'btn small ghost', title: 'この人との記録をログで見る', onclick: () => { dlg.close(); S.logWho = p.id; showTab('log'); renderLog(); } }, '📜 ログ')),
      card('いま', grid(row('最後に会った', near ? 'いま一緒' : ago(p.last_met)), row('最後に連絡した', ago(p.last_contact)), row('見た目の印象', look))),
      card('プロフィール', grid(row('誕生日', p.bday || '？（まだ知らない）'),
        job ? row('仕事', `${job.text}（${ago(job.t)}に聞いた）`) : '',
        p.home ? row('家', p.home) : '',                          // 引っ越し・家の場所を知らない (S47)
        p.my_bday_told ? row('あなたの誕生日', `伝えてある（${p.my_bday_told}）`) : '',
        p.free_told ? row('伝えた空き時間', `${p.free_told.text}（${ago(p.free_told.t)}）`) : '',
        p.living_policy ? row('生活費', { split: '折半', me: 'あなたが払う', her: `${p.name}が払う` }[p.living_policy] || '') : '')),
      card('好き・苦手', likes.length || dislikes.length ? h('div', { class: 'ppl-chips' },
        ...likes.map((k) => h('span', { class: 'chip like' }, '♡ ' + k.text)), ...dislikes.map((k) => h('span', { class: 'chip dislike' }, '✕ ' + k.text)))
        : h('p', { class: 'muted small' }, '？（まだ知らない。渡してみた・部屋で見た・本人や人づてに聞いたものだけ分かります）')),
      card('予定について', tl((p.sched || []).slice(0, 6).map((k) => [k.t, k.text + '（' + (SCHED_VIA[k.via] || '聞いた') + '）', k.stale || k.old, k.stale ? 'もう違うかも' : k.old ? '前に聞いた話' : '']))),
      card('聞いた話', tl(heard.slice(0, 6).map((k) => [k.t, k.text]))),
      card('知っている知り合い', tl((p.circle || []).slice(0, 7).map((k) => [k.t, k.label + feel(k) + '　' + (CIRCLE_VIA[k.via] || '聞いた')]))),
      // ほかのキャラとの仲 (A76): 話・聞いた・三人でいたときに知ったことだけ, 言葉で (数値は出さない. 古いものは「前は」)
      card('ほかの人との仲', tl((p.peers || []).slice(0, 6).map((k) => [k.t, (k.old ? '前は、' : '') + k.name + 'とは' + k.text + (k.via ? '　' + k.via + '知った' : ''), k.old]))),
      card('株の噂', tl(stock.slice(0, 3).map((k) => [k.t, k.text + '（' + stockVia(k) + '）']))),
      card('貸し借り・罰ゲーム', p.owed || p.lent ? h('div', {}, ...[p.owed ? h('span', { class: 'down' }, `あなたが ${yen(p.owed)} 借りている`) : null,
        p.owed && p.lent ? '・' : null, p.lent ? h('span', {}, `${p.name}に ${yen(p.lent)} 貸している`) : null].filter(Boolean)) : '',
        ff.map((x) => h('div', {}, '罰ゲーム: ' + x))));
  }
  dlg.replaceChildren(
    h('div', { class: 'modal-head' }, h('b', {}, '👥 関係性'), helpBtn('tab_people'),
      h('span', { class: 'muted small' }, '見た目の印象は、そばにいる人だけ分かります。好きなもの・聞いた話・予定は、知り得たものだけです（予定は変わることもあります）。'),
      h('button', { class: 'btn small ghost', style: 'margin-left:auto', onclick: () => dlg.close() }, '✕ 閉じる')),
    h('div', { class: 'plan-body ppl-body' }, list, main));
}

/* ---------------------------------------------------------------- log tab */
// あなたの 1 本の時系列 (一人の時間・外出・連絡も同じ流れで). 人で絞り込める
function logItem(e) {
  const th = h('div', { class: 'log-thumb' });
  if (e.image) th.style.backgroundImage = `url("${imgUrl(e.image)}")`;
  else th.textContent = e.job ? '⏳' : e.error ? '⚠' : (e.icon || '•');
  return h('div', { class: 'log-item' + (S.current && S.current.id === e.id ? ' cur' : '') + (e.mine ? ' mine' : ''), 'data-id': e.id,
    onclick: () => (e.who && (S.view.company || []).some((c) => c.id === e.who) ? showEntry(e, false)
      : e.image ? openLightbox(e, { path: e.image, seed: e.seed, pos: e.pos, neg: e.neg, t: e.t }) : null) },
    th,
    h('div', { class: 'log-main' },
      h('div', { class: 'log-head' }, h('span', {}, fmtTime(e.t)), h('span', { class: 'log-who' }, e.mine ? 'あなた' : e.who_name || ''),
        h('span', {}, `${e.icon || ''}${e.action_name}`), h('span', {}, e.apart && e.action !== 'call' && !S.ui.showApart ? '' : e.scene || '')),
      h('div', { class: 'log-text' }, e.text || '—')));
}

async function renderLog() {
  const v = S.view;
  const box = $('#tab-log');
  const who = S.logWho || '';
  const sel = h('select', { class: 'char-select', onchange: (ev) => { S.logWho = ev.target.value; renderLog(); } },
    h('option', { value: '' }, 'みんな（あなたの記録すべて）'), h('option', { value: 'me', selected: who === 'me' }, '🧍 一人の時間だけ'),
    (v.people || []).map((p) => h('option', { value: p.id, selected: who === p.id }, `${BOND_IC[p.stage] || ''} ${p.name}`)));
  let items = v.log, total = v.log_total;
  if (who) {
    try { const r = await api(`/api/log?who=${encodeURIComponent(who)}&offset=0&limit=60`); items = r.items; total = r.total; } catch (e) { toast(e.message, 'err'); }
  }
  box.replaceChildren(h('div', { class: 'row log-filter' }, h('span', { class: 'muted small' }, '絞り込み'), sel), ...items.map(logItem));
  if (total > items.length) {
    let offset = items.length;
    const more = h('div', { class: 'center' }, h('button', { class: 'btn ghost', onclick: async () => {
      const r = await api(`/api/log?offset=${offset}&limit=60${who ? '&who=' + encodeURIComponent(who) : ''}`);
      offset += r.items.length;
      more.before(...r.items.map(logItem));
      if (offset >= r.total) more.remove();
    } }, 'さらに古い記録'));
    box.append(more);
  }
}

/* ---------------------------------------------------------------- prompt drawer */
// 層 (ブロック) ごとに直す. 書き戻せる層 (ref あり) は保存で元の定義へ. 合成後のプロンプトは, 記録の合成結果に
// 層の差分 (消したタグ・足したタグ) を当てて組み直す (照れ・足元・除外などの後処理を保ったまま)
// opt.pin: ギャラリーから開いた (新しい記録が出ても差し替えない). opt.im: その画像 (seed とプロンプトを元にする)
function pdToBody() {
  if (!S.pdInChat) return;
  S.pdInChat = false;
  document.body.append($('#prompt-drawer'));
  if (PHONE) $('#prompt-drawer').hidden = true;       // スマホ用の入り口には家の画面が無い
}
async function fillPromptDrawer(e, opt) {
  opt = opt || {};
  S.pdEntry = e;
  S.pdPin = !!opt.pin;
  const im = opt.im;
  const my = (S.pdSeq = (S.pdSeq || 0) + 1);
  $('#pd-src').textContent = e ? `${fmtTime(im && im.t || e.t)} ${e.action_name}${opt.pin ? '（ギャラリーから）' : ''}` : '今の状態';
  // Seed は空 (毎回ランダム) が既定. 元の画像の Seed を入れると, 文が同じなら ComfyUI は描かずに同じ画像を返す (12/07「got prompt としか出ない」)
  $('#pd-seed').value = '';
  const sameSeed = im && im.seed != null ? im.seed : (e && e.seed != null ? e.seed : null);
  $('#pd-seed-same').hidden = sameSeed == null;
  $('#pd-seed-same').textContent = `元の画像の Seed（${sameSeed}）`;
  $('#pd-seed-same').onclick = () => { $('#pd-seed').value = sameSeed; };
  let r = { pos: e ? e.pos : '', neg: e ? e.neg : '', parts: e ? e.parts : [], cid: null };
  if (e && e.id) { try { r = await api('/api/prompt/blocks?entry=' + encodeURIComponent(e.id)); } catch (err) { toast(err.message, 'err'); } }
  // 同じ記録でも描き直しで画像ごとにプロンプトが違うことがある: 合成後はその画像のものを元にする (層の差分はそこへ当てる)
  if (im && im.pos) r = Object.assign({}, r, { pos: im.pos, neg: im.neg || '' });
  if (my === S.pdSeq) setBlocks(r);          // 開き直しが重なったら, あとのものだけ
}
function setBlocks(r) {
  // 記録のあとで定義を直した層 (rec = 記録の文) は, いまの文を出し, 合成結果にもその違いを当てておく (試し描き・生成し直しがいまの文で描く)
  const parts = (r.parts || []).map((p) => Object.assign({}, p, { pos: p.pos || '', neg: p.neg || '',
    pos0: p.rec ? p.rec.pos : (p.pos || ''), neg0: p.rec ? p.rec.neg : (p.neg || '') }));
  S.pd = { cid: r.cid || null, basePos: remerge(r.pos || '', parts, 'pos'), baseNeg: remerge(r.neg || '', parts, 'neg'), parts };
  parts.forEach((p) => { p.pos0 = p.pos; p.neg0 = p.neg; });
  $('#pd-pos').value = S.pd.basePos; $('#pd-neg').value = S.pd.baseNeg;
  renderParts();
}
const NOTE_SRC = /^(照れ|除外)/;
// 見えないはずの内側 (状態タグの名前・好感度などの条件・照れの値) は, 押すまで隠す. 服装・場面・ポーズは絵で分かるので出す
const SPOIL_NAME = /^(状態|照れ)/, SPOIL_COND = /^(状態|行動|反応)/;
const spoilShown = () => !!S.pdSpoil;
function partSrc(p) { return !spoilShown() && SPOIL_NAME.test(p.src) ? p.src.split(':')[0] + ': ？？？' : p.src; }
function partNote(p) { return !spoilShown() && SPOIL_NAME.test(p.src) ? (p.note || '').replace(/「[^」]*」/g, '「？？？」') : (p.note || ''); }
function partCond(p) { return !spoilShown() && SPOIL_COND.test(p.src) ? '？？？' : p.cond; }
function spoilBtn() {
  const b = $('#pd-spoil'); if (!b) return;
  const any = ((S.pd || {}).parts || []).some((p) => SPOIL_NAME.test(p.src) || (SPOIL_COND.test(p.src) && p.cond));
  b.hidden = !any;
  b.textContent = spoilShown() ? '🙈 状態を隠す' : '👁 状態を見る';
}
function renderParts() {
  const pd = S.pd || { parts: [] };
  $('#pd-parts').replaceChildren(...pd.parts.map((p) => {
    if (NOTE_SRC.test(p.src)) {          // 後処理の印 (照れの値・外したもの): 直すものではない
      return h('div', { class: 'part' }, h('span', { class: 'src' }, p.src),
        h('span', { class: 'muted' }, !spoilShown() && SPOIL_NAME.test(p.src) ? '（？？？）' : (p.neg || p.pos)));
    }
    const row = h('div', { class: 'part edit' });
    const ta = (k) => {
      const t = h('textarea', { class: k === 'neg' ? 'n' : '', rows: 1, placeholder: k === 'neg' ? 'Negative' : 'Positive',
        oninput: (ev) => { p[k] = ev.target.value; partsChanged(); } });
      t.value = p[k] || '';
      t.disabled = k === 'neg' && !!p.ref && p.ref.t === 'looks';
      return t;
    };
    row.append(h('span', { class: 'src', title: partNote(p) }, (p.ref ? '✎ ' : '🧪 ') + partSrc(p), p.cond ? h('small', { class: 'cond' }, (/^服装/.test(p.src) ? '内訳: ' : '条件: ') + partCond(p)) : null, h('small', {}, partNote(p))),
      h('div', {}, ta('pos'), ta('neg')));
    p.el = row;
    return row;
  }));
  partsChanged(true);
  spoilBtn();
}
function splitTagsJs(s) {               // core/engine.py の split_tags と同じ (括弧の中では分けない)
  const out = []; let buf = '', depth = 0;
  for (const ch of (s || '').replace(/\n/g, ',')) {
    if ('([{'.includes(ch)) depth++;
    else if (')]}'.includes(ch)) depth = Math.max(0, depth - 1);
    if (ch === ',' && depth === 0) { out.push(buf); buf = ''; } else buf += ch;
  }
  out.push(buf);
  return out.map((t) => t.trim()).filter(Boolean);
}
// 記録の合成結果 base に, 層の書き換えの差分を当てる: どの層からも消えたタグを除き, 新しく足したタグを後ろに
function remerge(base, parts, k) {
  const live = parts.filter((p) => !NOTE_SRC.test(p.src));
  const tags = (key) => new Set(live.flatMap((p) => splitTagsJs(p[key]).map((t) => t.toLowerCase())));
  const before = tags(k + '0'), after = tags(k);
  const out = splitTagsJs(base).filter((t) => !(before.has(t.toLowerCase()) && !after.has(t.toLowerCase())));
  const seen = new Set(out.map((t) => t.toLowerCase()));
  for (const p of live) {
    for (const t of splitTagsJs(p[k])) {
      const l = t.toLowerCase();
      if (!seen.has(l) && !before.has(l)) { seen.add(l); out.push(t); }
    }
  }
  return out.join(', ');
}
function dirtyParts() {
  return ((S.pd || {}).parts || []).filter((p) => !NOTE_SRC.test(p.src) && (p.pos !== p.pos0 || p.neg !== p.neg0));
}
function partsChanged(first) {
  const pd = S.pd; if (!pd) return;
  const dirty = dirtyParts();
  pd.parts.forEach((p) => p.el && p.el.classList.toggle('dirty', dirty.includes(p)));
  const saveable = dirty.filter((p) => p.ref);
  $('#pd-save').disabled = !saveable.length;
  $('#pd-save').classList.toggle('primary', !!saveable.length);
  $('#pd-dirty').textContent = !dirty.length ? ''
    : `直した層 ${dirty.length}（保存できるもの ${saveable.length}）` + (saveable.length < dirty.length ? '　🧪 の層は保存できず、描く 1 枚にだけ効きます' : '');
  if (!first) { $('#pd-pos').value = remerge(pd.basePos, pd.parts, 'pos'); $('#pd-neg').value = remerge(pd.baseNeg, pd.parts, 'neg'); }
}
async function saveBlocks(quiet) {
  const pd = S.pd; if (!pd) return false;
  const dirty = dirtyParts(), items = dirty.filter((p) => p.ref);
  if (!items.length) return false;
  const skip = dirty.length - items.length;
  if (quiet !== true && !confirm('次の設定に書き戻します。この先の絵すべてに効きます。\n\n' + items.map((p) => '・' + partNote(p)).join('\n')
    + (skip ? `\n\n（🧪 の層 ${skip} つは書き戻しません）` : ''))) return false;
  try {
    await api('/api/prompt/blocks/save', { items: items.map((p) => ({ ref: p.ref, was: { pos: p.pos0, neg: p.neg0 }, pos: p.pos, neg: p.neg })) });
    items.forEach((p) => { p.pos = p.pos.trim(); p.neg = p.neg.trim(); });
    pd.basePos = remerge(pd.basePos, items.concat(pd.parts.filter((p) => !items.includes(p)).map((p) => Object.assign({}, p, { pos: p.pos0, neg: p.neg0 }))), 'pos');
    pd.baseNeg = remerge(pd.baseNeg, items.concat(pd.parts.filter((p) => !items.includes(p)).map((p) => Object.assign({}, p, { pos: p.pos0, neg: p.neg0 }))), 'neg');
    items.forEach((p) => { p.pos0 = p.pos; p.neg0 = p.neg; });       // 書き戻した分を新しい元にする (🧪 の層の書き換えは残す)
    renderParts();
    partsChanged();
    toast(`${items.length} つの層を書き戻しました`, 'ok');
    await loadBoot();
    return true;
  } catch (err) { toast(err.message, 'err'); return false; }
}
async function trialFromDrawer() {
  const seed = $('#pd-seed').value;
  try {
    const r = await api('/api/prompt/trial', { cid: (S.pd && S.pd.cid) || null, pos: $('#pd-pos').value, neg: $('#pd-neg').value,
      seed: seed === '' ? null : Number(seed) });
    S.pdTrial = r.job;
    $('#pd-trial-box').hidden = false;
    $('#pd-trial-img').removeAttribute('src');
    $('#pd-trial-st').textContent = '🧪 試し描き: 受付（画像も記録も残しません）';
    trackJob(r.job);
  } catch (err) { toast(err.message, 'err'); }
}
function trialProgress(j) {
  if (j.id !== S.pdTrial) return;
  if (j.status === 'done') {
    $('#pd-trial-img').src = '/api/trial/image?id=' + encodeURIComponent(j.id);
    $('#pd-trial-st').textContent = `🧪 試し描き（保存していません）seed ${j.seed}`;
  } else if (['error', 'unknown', 'cancelled'].includes(j.status)) {
    $('#pd-trial-st').textContent = '🧪 試し描き: ' + (j.status === 'cancelled' ? '取り消しました' : '失敗 ' + (j.error || ''));
  } else $('#pd-trial-st').textContent = '🧪 試し描き: ' + jobText(j);
}
// 生成は 1 つ (12/07 ユーザー「片方で良くない？つまり既存の表示を置き換えよね？」): 記録から開いていれば, その記録の絵を描き直して置き換える
// (舞台・トークの写メ・拡大表示も). 「今の状態から組み立て」なら新しい記録 (そばにいる人の今の様子)
async function genFromDrawer() {
  const seed = $('#pd-seed').value;
  // 保存できる層を直したまま描くと, この 1 枚にしか効かず次の絵で元に戻る: 先に保存するかを聞く
  const keep = dirtyParts().filter((p) => p.ref);
  if (keep.length && confirm('直した層を保存してから描きますか？\n\nOK: 保存して描く（この先の絵にも効きます）\nキャンセル: 保存せず、この 1 枚だけ\n\n'
    + keep.map((p) => '・' + partNote(p)).join('\n')) && !(await saveBlocks(true))) return;
  try {
    const src = S.pdEntry && S.pdEntry.id;
    const r = await api('/api/generate', {
      entry: src || null,
      pos: $('#pd-pos').value, neg: $('#pd-neg').value, seed: seed === '' ? null : Number(seed),
      parts: ((S.pd || {}).parts || []).map((p) => ({ src: p.src, pos: p.pos, neg: p.neg, key: p.key, pose: p.pose, ov: p.ov, items: p.items })),
    });
    trackJob(r.job);
    if (!src) { showEntry(r.entry, false); }
    await refresh();
  } catch (e) { toast(e.message, 'err'); }
}

/* ---------------------------------------------------------------- gallery */
/* ---- ギャラリー: 時系列 / シチュエーション (= プロンプト) 別 */
async function openGallery() {
  S.galMode = S.galMode || 'time';
  $$('#gal-mode button').forEach((x) => { x.onclick = () => { S.galMode = x.dataset.mode; S.galKey = null; drawGallery(); }; });
  $('#gal-who').onchange = () => { S.galWho = $('#gal-who').value; S.galKey = null; drawGallery(); };
  $('#gal-selall').onclick = () => { if (!S.galSel) return; $$('#gallery .gal-item:not(.group)').forEach((el) => { S.galSel.add(el.dataset.path); el.classList.add('sel'); }); galSelCount(); };
  $('#gal-seldel').onclick = galSelDelete;
  $('#gal-selend').onclick = () => { galSelMode(false); drawGallery(); };
  if (!$('#gallery-dlg').dataset.selBound) { $('#gallery-dlg').dataset.selBound = '1'; $('#gallery-dlg').addEventListener('close', () => { if (S.galSel) galSelMode(false); }); }
  $('#gallery-dlg').showModal();
  await galPeople();
  await drawGallery();
}

// 誰の画像か (全員 / キャラクターごと. 時系列・シチュエーション別のどちらとも組み合わせる). 画像のある人だけ並べる
async function galPeople() {
  let ps = [];
  try { ps = (await api('/api/gallery/people')).people; } catch (e) { toast(e.message, 'err'); }
  if (S.galWho && !ps.some((p) => p.id === S.galWho)) S.galWho = '';        // 選んでいた人の画像が無くなった
  $('#gal-who').replaceChildren(h('option', { value: '' }, '全員'),
    ...ps.map((p) => h('option', { value: p.id }, `${p.name}（${p.count}）`)));
  $('#gal-who').value = S.galWho || '';
}

function galItem(e, im) {
  const el = h('div', { class: 'gal-item', style: `background-image:url("${imgUrl(im.path)}")`, 'data-path': im.path,
    onclick: () => { if (S.galSel) galToggle(el, im.path); else openLightbox(e, im); } },
  h('span', {}, `${fmtTime(im.t || e.t)} ${e.icon || ''}${e.action_name || ''}${!S.galWho && e.who_name ? '・' + e.who_name : ''}`));
  if (S.galSel) { el.append(h('i', { class: 'chk' }, '✓')); el.classList.toggle('sel', S.galSel.has(im.path)); }
  return el;
}

// シチュエーション (同じプロンプト) の中で, 写真アプリのようにまとめて選んで消す
function galSelMode(on) {
  S.galSel = on ? new Set() : null;
  $('#gal-selbar').hidden = !on;
  $$('#gallery .gal-item:not(.group)').forEach((el) => {
    el.classList.toggle('sel', false);
    const c = el.querySelector('.chk');
    if (on && !c) el.append(h('i', { class: 'chk' }, '✓'));
    if (!on && c) c.replaceWith();
  });
  galSelCount();
}
function galToggle(el, path) {
  if (S.galSel.has(path)) S.galSel.delete(path); else S.galSel.add(path);
  el.classList.toggle('sel', S.galSel.has(path));
  galSelCount();
}
function galSelCount() {
  const n = S.galSel ? S.galSel.size : 0;
  $('#gal-selcount').textContent = `${n} 枚を選んでいます`;
  $('#gal-seldel').disabled = !n;
  $('#gal-seldel').textContent = n ? `選んだ ${n} 枚を消す` : '選んだ画像を消す';
}
async function galSelDelete() {
  const paths = [...(S.galSel || [])];
  if (!paths.length) return;
  if (!confirm(`${paths.length} 枚の画像を消しますか？（ファイルも削除され、元に戻せません）`)) return;
  try {
    const r = await api('/api/image/delete', { paths });
    if (paths.includes($('#stage-img').dataset.rel)) { $('#stage-img').classList.toggle('show', false); delete $('#stage-img').dataset.rel; }
    toast(`${r.deleted || paths.length} 枚を消しました`, 'ok');
    galSelMode(false);
    await galPeople();
    await drawGallery();
    await refresh();
  } catch (err) { toast(err.message, 'err'); }
}

async function drawGallery() {
  const box = $('#gallery');
  box.replaceChildren();
  const inGroup = S.galMode === 'prompt' && S.galKey;
  if (!inGroup && S.galSel) galSelMode(false);
  $$('#gal-mode button').forEach((x) => x.classList.toggle('on', x.dataset.mode === S.galMode));
  $('#gal-more').hidden = true;
  const who = S.galWho ? '&character=' + encodeURIComponent(S.galWho) : '';
  if (S.galMode === 'prompt' && S.galKey) {
    const g = await api('/api/album?key=' + S.galKey + who);
    $('#gal-count').textContent = `${g.items.length} 枚`;
    if (!g.items.length) { S.galKey = null; return drawGallery(); }        // 消して空になった: 一覧へ戻る
    box.append(h('div', { class: 'gal-back' }, h('button', { class: 'btn ghost', onclick: () => { S.galKey = null; drawGallery(); } }, '← シチュエーション一覧'),
      S.galSel ? null : h('button', { class: 'btn ghost', onclick: (ev) => { ev.currentTarget.hidden = true; galSelMode(true); } }, '☑ 選んで消す'),
      g.items[0] ? h('code', { class: 'muted small' }, g.items[0].pos) : ''));
    for (const it of g.items) box.append(galItem(it.entry, it));
    return;
  }
  if (S.galMode === 'prompt') {
    const r = await api('/api/album?' + who.slice(1));
    $('#gal-count').textContent = `${r.groups.length} シチュエーション`;
    for (const g of r.groups) {
      box.append(h('div', { class: 'gal-item group', style: `background-image:url("${imgUrl(g.cover)}")`, title: g.pos,
        onclick: () => { S.galKey = g.key; drawGallery(); } },
      h('b', { class: 'gal-n' }, `${g.count}枚`), h('span', {}, g.label)));
    }
    if (!r.groups.length) box.append(h('p', { class: 'muted' }, 'まだ画像がありません'));
    return;
  }
  let offset = 0;
  const load = async () => {
    const r = await api(`/api/log?images=1&offset=${offset}&limit=40${S.galWho ? '&who=' + encodeURIComponent(S.galWho) : ''}`);
    offset += r.items.length;
    $('#gal-count').textContent = `${r.total} 件の記録`;
    for (const e of r.items) for (const im of [...(e.images || [])].reverse()) box.append(galItem(e, im));
    $('#gal-more').hidden = offset >= r.total;
  };
  $('#gal-more').onclick = load;
  await load();
}

function openLightbox(e, im, opt) {
  S.lb = { e, opt };
  const fromChat = !!(opt && opt.chat);         // トークの自撮りから: 舞台に出すとスマホの画面に隠れるので, 出さない
  $('#lb-stage').hidden = fromChat;
  $('#lb-prompt-edit').hidden = !e.id;     // どの画像にも出す (トークの自撮りは, スマホを閉じてから開く)
  $('#lb-delete').hidden = false;
  $('#lb-img').src = imgUrl(im.path);
  $('#lb-open').href = imgUrl(im.path);
  $('#lb-text').textContent = e.text || e.action_name;
  $('#lb-meta').textContent = `${fmtTime(im.t || e.t)}・${e.action_name}・${e.scene || ''}・seed ${im.seed}`;
  $('#lb-prompt').textContent = `${im.pos}

Negative: ${im.neg}`;
  $('#lb-stage').onclick = () => {
    showEntry(Object.assign({}, e, { image: im.path }), false);
    setImage(im.path);
    $('#lightbox').close(); $('#gallery-dlg').close();
  };
  // 🧩 と同じ層ごとの編集を, この画像の記録で開く (ダイアログの上には出せないので, ギャラリーは閉じる)
  $('#lb-prompt-edit').onclick = () => {
    $('#lightbox').close(); $('#gallery-dlg').close();
    // スマホの画面 (モーダル) の上には body のドロワーは出ないので, スマホの中へ移す (閉じるとき body に戻す)
    if (S.chatDlg && S.chatDlg.open) { S.pdInChat = true; S.chatDlg.append($('#prompt-drawer')); }
    $('#jobs-panel').hidden = true;
    $('#prompt-drawer').hidden = false;
    S.pdSpoil = false;
    fillPromptDrawer(e, { pin: true, im });
  };
  $('#lb-album').hidden = !im.path;
  $('#lb-album').onclick = () => openAlbumOf(im.path);
  $('#lb-delete').onclick = async () => {
    if (!confirm('この画像を消しますか？（ファイルも削除され、元に戻せません）')) return;
    try {
      await api('/api/image/delete', { path: im.path });
      $$(`.gal-item[data-path="${CSS.escape(im.path)}"]`).forEach((x) => x.remove());
      if ($('#stage-img').dataset.rel === im.path) { $('#stage-img').classList.remove('show'); delete $('#stage-img').dataset.rel; }
      $('#lightbox').close();
      toast('消しました', 'ok');
      await refresh();
      if (fromChat && S.chatDlg && S.chatDlg.open) drawChat(true);
    } catch (err) { toast(err.message, 'err'); }
  };
  $('#lightbox').showModal();
}

// 表示中の画像と同じプロンプトの画像 (ギャラリーのシチュエーション別の, そのまとまり) へ. 誰の画像かは問わない (全員)
async function openAlbumOf(path) {
  if (!path) return toast('表示中の画像がありません');
  let g;
  try { g = await api('/api/album?path=' + encodeURIComponent(path)); } catch (err) { return toast(err.message, 'err'); }
  if (!g.items.length) return toast('この画像はギャラリーにありません（消えたか、記録に残っていない画像です）');
  if ($('#lightbox').open) $('#lightbox').close();
  S.galMode = 'prompt'; S.galWho = ''; S.galKey = g.key;
  if ($('#gallery-dlg').open) { $('#gal-who').value = ''; await drawGallery(); } else await openGallery();
}

// 表示中のセリフを直す: 性格のセリフ集 (未記入の場面は共通のセリフ) から, この文に出ている行を探す.
// 置換文字 ({call} など) の外の文字が, 順に文の中にあれば当たり. 直すと, その性格のセリフ集に書く (共通のセリフは書き換えない)
const LINE_PH = /\{[A-Za-z0-9_]+\}/g;
function lineHit(tpl, text) {
  const parts = String(tpl || '').split(LINE_PH).map((x) => x.trim()).filter((x) => x.length >= 2);
  const len = parts.reduce((n, x) => n + x.length, 0);
  if (len < 4) return 0;
  let at = 0;
  for (const x of parts) { const i = text.indexOf(x, at); if (i < 0) return 0; at = i + x.length; }
  return len;
}
async function openLineEdit(e) {
  if (!e || !e.text) return toast('表示中のセリフがありません');
  const c = S.boot.characters.find((x) => x.id === (e.who || tid())) || {};      // ステージの記録には who が無い (いまの相手)
  if (!c.persona_id) return toast(`${c.name || 'この人'}には性格プリセットがありません（設定 → キャラクターで選ぶと、セリフを直せます）`);
  let d;
  try { d = await api('/api/persona?id=' + encodeURIComponent(c.persona_id)); } catch (err) { return toast(err.message, 'err'); }
  const p = d.persona;
  p.lines = p.lines || {};
  const hits = [];
  for (const [k, v] of Object.entries(d.keys || {})) {
    const ls = [].concat(p.lines[k] || []).map(String);
    ls.forEach((t, i) => { const n = lineHit(t, e.text); if (n) hits.push({ k, i, t, n, v }); });
    if (!ls.length && v.text) { const n = lineHit(v.text, e.text); if (n) hits.push({ k, i: -1, t: String(v.text), n, v }); }
  }
  hits.sort((a, b) => b.n - a.n);
  const shown = hits.slice(0, 6);
  if (!S.lineDlg) { S.lineDlg = h('dialog', { class: 'modal home-dlg line-dlg' }); document.body.append(S.lineDlg); }
  const dlg = S.lineDlg;
  const save = async () => {
    const changed = shown.filter((x) => x.ta.value.trim() && x.ta.value.trim() !== x.t);
    if (!changed.length) return toast('直したところがありません');
    for (const x of changed) {
      const ls = [].concat(p.lines[x.k] || []).map(String);
      if (x.i >= 0) ls[x.i] = x.ta.value.trim(); else ls.push(x.ta.value.trim());
      p.lines[x.k] = ls;
    }
    try {
      await api('/api/persona/save', { persona: p });
      SE.personaData = null;
      await loadBoot();
      dlg.close();
      toast(`「${p.name}」のセリフ集を直しました（次にこの場面で出るときから使われます）`, 'ok');
    } catch (err) { toast(err.message, 'err'); }
  };
  dlg.replaceChildren(h('div', { style: 'padding:16px' },
    h('div', { class: 'row' }, h('h3', { style: 'margin:0' }, '✏️ セリフを直す'), h('div', { class: 'spacer' }),
      h('button', { class: 'btn ghost small', onclick: () => dlg.close() }, '✕')),
    h('div', { class: 'hint' }, `表示中: ${e.text}`),
    h('p', { class: 'muted small' }, `${c.name}の性格「${p.name}」のセリフ集を直します。置換文字（{call} {fp} など）はそのまま残してください。表示中の文は変わらず、次からこの場面で使われます。`),
    shown.length ? shown.map((x) => {
      x.ta = h('textarea', { rows: 2, value: x.t });
      return h('div', { class: 'card pl-row' },
        h('div', { class: 'card-head' }, h('b', {}, x.v.scene || x.k), h('code', { class: 'muted small' }, x.k)),
        h('div', { class: 'hint' }, x.i >= 0 ? `この性格のセリフ（${[].concat(p.lines[x.k]).length} 通りのうちの 1 つ）`
          : 'いまは共通のセリフ（この性格では未記入）。直すと、この性格のセリフとして足されます'),
        x.ta);
    }) : h('p', {}, e.text_src === 'llm' ? 'このセリフは LLM で作ったものなので、セリフ集にはありません。'
      : 'この文に合うセリフが、セリフ集・共通のセリフに見つかりませんでした（決まった文で組み立てる場面は、ここからは直せません）。'),
    hits.length > shown.length ? h('p', { class: 'muted small' }, `ほかにも ${hits.length - shown.length} 件が当たりました。合うものが無ければ、設定 → 性格プリセットで探してください。`) : '',
    h('div', { class: 'row', style: 'margin-top:10px' },
      h('button', { class: 'btn ghost', onclick: () => { dlg.close(); SE.personaSel = p.id; SE.personaData = null; openSettings('personas'); } }, 'セリフ集を開く'),
      h('div', { class: 'spacer' }),
      shown.length ? h('button', { class: 'btn', onclick: save }, '保存') : '')));
  if (!dlg.open) dlg.showModal();
}

// 服の一覧のサンプル画像を大きく見る (ギャラリーと同じ拡大表示)
function openSampleLightbox(o) {
  $('#lb-img').src = imgUrl(o.sample);
  $('#lb-open').href = imgUrl(o.sample);
  $('#lb-text').textContent = `${o.icon || '👕'} ${o.name}（サンプル）`;
  $('#lb-meta').textContent = `${((S.boot.outfits || {}).kinds || {})[o.kind] || ''}・大胆さ ${o.bold || 0}`;
  $('#lb-prompt').textContent = `服装: ${o.pos}${o.neg ? '\n\nNegative: ' + o.neg : ''}`;
  $('#lb-stage').hidden = $('#lb-delete').hidden = $('#lb-prompt-edit').hidden = $('#lb-album').hidden = true;
  $('#lightbox').showModal();
}

/* ================================================================= settings */
const SEC = {};
let SE = {}; // 編集中のワーキングコピー

// 設定で編集するキャラ: 前に選んだ人 → 「誰かと」の相手 → 最後に選んだ相手
async function editChar() {
  const id = S.editCid || tid() || S.boot.character.id;
  if (id === S.boot.character.id) return clone(S.boot.character);
  try { return clone((await api(charUrl(id))).character); } catch (e) { return clone(S.boot.character); }
}
async function openSettings(sec) {
  SE = {
    settings: clone(S.boot.settings), char: await editChar(), actions: clone(S.boot.actions),
    params: clone(S.boot.params), world: clone(S.boot.world), selAction: SE.selAction || 0,
  };
  $('#settings-dlg').showModal();
  $('#snav-q').value = '';
  $('#sbody').replaceChildren();            // 開き直したときは先頭から (同じ節でも)
  showSection(sec || SE.sec || 'char');
}
// 編集するキャラの id. 「p:」で始まるのは出会ったまだ登録していない人 (people.json). 保存先もそちら
const charUrl = (id) => id.startsWith('p:') ? '/api/person?id=' + encodeURIComponent(id.slice(2)) : '/api/character?id=' + encodeURIComponent(id);
const saveCharData = (c) => c._pid ? api('/api/person/save', { id: c._pid, data: c }) : api('/api/character/save', { data: c });
// キャラごとの設定: 「キャラクター」の中のタブ (上に編集するキャラの選択). ほかは全体の設定
const CHAR_SECS = [['char', '基本・外見'], ['schedule', '生活スケジュール'], ['wardrobe', '着せ替え']];
function charHead(cur) {
  const c = SE.char;
  return h('div', { class: 'char-head' },
    h('div', { class: 'row' }, h('span', { class: 'muted small' }, '編集するキャラ'),
      h('select', { onchange: (ev) => editDefinition(ev.target.value) },
        [['このワールドにいる', true], ['このワールドにはいない（定義だけ）', false]].map(([label, here]) => {
          const xs = allDefs().filter((x) => x.here === here);
          return xs.length ? h('optgroup', { label }, xs.map((x) => h('option', { value: x.id, selected: !c._pid && x.id === c.id }, x.name))) : '';
        }),
        (() => { const xs = (S.boot.people || []).filter((x) => !x.def);
          return xs.length ? h('optgroup', { label: '出会った人（未登録）' }, xs.map((x) => h('option', { value: 'p:' + x.pid, selected: c._pid === x.pid }, x.name))) : ''; })())),
    h('div', { class: 'seg char-tabs' }, CHAR_SECS.map(([id, label]) => h('button', { class: id === cur ? 'on' : '', onclick: () => showSection(id) }, label))));
}
function showSection(sec) {
  // 同じ節の描き直し (保存のあとの読み直し・節の中の操作) は, 読んでいた位置のまま. 別の節へ移ったときだけ先頭から (12/07「スクロール戻るのも鬱陶しい」)
  const body0 = $('#sbody'), same = SE.sec === sec && body0.childElementCount > 0 && !body0.dataset.find, top0 = body0.scrollTop;
  delete body0.dataset.find;
  SE.sec = sec;
  hideTip();
  const navSec = CHAR_SECS.some(([id]) => id === sec) ? 'char' : sec;
  $$('#snav button').forEach((b) => b.classList.toggle('on', b.dataset.sec === navSec));
  const body = $('#sbody');
  body.replaceChildren(...[SEC[sec]()].flat().filter((x) => x != null && x !== false));
  const head = $('.sbar h3', body);
  if (head) head.after(helpBtn('sec-' + sec));
  body.scrollTop = same ? top0 : 0;
}
async function reloadAll(sec) {
  await loadBoot();
  SE.settings = clone(S.boot.settings); SE.char = await editChar();
  SE.actions = clone(S.boot.actions); SE.params = clone(S.boot.params); SE.world = clone(S.boot.world);
  if (sec) showSection(sec);
  await refresh();
}

/* ---- form helpers */
function inp(obj, key, o = {}) {
  const type = o.type || 'text';
  let el;
  if (type === 'textarea') el = h('textarea', { rows: o.rows || 2, placeholder: o.ph || '' });
  else if (type === 'checkbox') el = h('input', { type: 'checkbox' });
  else if (type === 'select') el = h('select', {}, o.options.map((x) => Array.isArray(x) ? h('option', { value: x[0] }, x[1]) : h('option', { value: x }, x)));
  else el = h('input', { type, placeholder: o.ph || '', step: o.step || null, list: o.list || null });
  const v = obj[key];
  if (type === 'checkbox') el.checked = !!v;
  else el.value = o.fmt ? o.fmt(v) : (v ?? '');
  el.addEventListener(type === 'checkbox' || type === 'select' ? 'change' : 'input', () => {
    let x = type === 'checkbox' ? el.checked : el.value;
    if (type === 'number') x = x === '' ? null : Number(x);
    if (o.parse) {
      try { x = o.parse(x); el.classList.remove('bad'); el.title = ''; }
      catch (err) { el.classList.add('bad'); el.title = '書式エラー: ' + (err.message || ''); return; }
    }
    obj[key] = x;
    if (o.onchange) o.onchange(x);
  });
  return el;
}
// 項目名の横の ⓘ に出す説明. 画面にヒントが出ている項目と, 名前で分かる項目には付けない
const TIPS = {
  'あなたの名前': 'セリフの {player} に入ります。呼び方を固定していなければ、性格プリセットの呼び方（「{player}さん」など）の中で使われます',
  'Positive（外見・固有の特徴）': '髪・目・体型など、服以外のいつも変わらない特徴を書きます。服は「普段の服装」や着せ替えに書きます',
  '普段の服装（スケジュールで未指定のとき）': '生活スケジュールの予定で服装が空欄のときに着る服です',
  'プリセット': 'セリフの口調が変わります。条件・効果・画像は変わりません',
  '一人称': 'セリフの {fp} に入ります',
  '一人称（言いよどみ）': 'セリフの {fp_st} に入ります。照れたときなど',
  '終了': '開始より前の時刻にすると、日をまたぐ予定になります（22:00〜02:00 など）',
  '表示名': '画面の「いまの場面」と、セリフの {activity_label} に出ます',
  'activity id': '条件 activity=… で使う英数字の id です。反応やコマンドの条件で場面を見分けるのに使います',
  '場所': '画面の場面表示と、セリフの {location} に出ます',
  '服装（空欄=継続）': '空欄なら、そのときの服のまま。一時シーンでは @outing と書くとお出かけ着になります',
  '毎時の効果': 'この場面にいる1時間あたりのパラメータ変化です（例: energy:+8, sleepiness:-10）',
  'Positive（場面）': '背景・ポーズ・小物など、この場面の画像に足すタグです',
  '継続（分）': '一時シーンが続く時間です。過ぎると予定どおりの場面に戻ります',
  '着られる条件': '満たさないと、「お願い」タブの着替えで選べません。空欄ならいつでも',
  'Positive（服装）': '服のタグです。外見とは別の層に入り、着替えるとここが差し替わります',
  '実行できる条件': '満たさないとボタンが押せません。例: free=true（手が空いている）',
  '連続時の効果倍率': 'クールダウン中にくり返したときに効果へ掛ける倍率です（0.5 = くり返すたびに半分）',
  '効果': '1回あたりのパラメータ変化です（例: mood:+5, loneliness:-10）',
  'Positive（行動）': 'この行動の画像に足すタグです（ポーズ・構図など）',
  '条件': '空欄ならいつでも。例: mood>=50, affection<30',
  '追加の効果': '行動の効果に足されます。「置き換える」がオンなら、これだけになります',
  'Positive（反応）': 'この反応のときの表情・しぐさなどです',
  '分類': 'ステータスタブでの並び（からだ／こころ）です',
  '基本変化（/時）': '何もしなくても1時間に変わる量です（満腹度なら負）',
  '目標値': '自然回帰で戻っていく先の値です',
  'ホスト / アドレス': '同じ PC なら 127.0.0.1。別の PC なら、その PC の IP アドレス（ComfyUI は --listen 付きで起動）',
  'ポート': 'ComfyUI の既定は 8188 です',
  '同じプロンプトの画像があるとき': 'すぐ表示: 既存の画像を即座に出し、上限枚数までは裏で追加生成します\n毎回生成: 必ず ComfyUI で描きます',
  '幅': '8 の倍数。モデルに合わせます（SD1.5 なら 512 前後、SDXL なら 1024 前後）',
  '高さ': '8 の倍数。モデルに合わせます（SD1.5 なら 768 前後、SDXL なら 1216 前後）',
  'Steps': 'サンプリングの回数です。多いほど丁寧で遅くなります（20〜30 が目安）',
  'CFG': 'プロンプトへの忠実さです（5〜8 が目安）',
  '共通 Positive（先頭）': 'すべての画像の先頭に付く品質タグです（masterpiece など）',
  '共通 Negative': 'すべての画像に付くネガティブです',
  '「おかえり」を出す不在時間（時間）': 'これより長く空けてから開くと、「おかえり」（コマンド _return）の反応が出ます',
  '種類': 'Ollama か、LM Studio・llama.cpp などの OpenAI 互換 API',
  'モデル名': 'Ollama なら ollama list で出る名前です',
  'temperature': '高いほど自由な言い回しになります（0.7〜1.0 が目安）',
  'あなたのスキル': 'このコマンドの効き目が、あなたのスキルで 0.6〜1.4 倍になり、使うたびにスキルが伸びます。反応の条件では sk_talk などで参照できます',
  // チェックボックス
  '行動の効果・シーン切替を置き換える': '断る反応などに使います。オンだと、行動の効果・一時シーン・お金のやりとりを行わず、この反応の効果だけになります',
  '場面プロンプトを使わない（服装は残す）': '行動のプロンプトだけで場面を描くときに使います（出かけた先など）',
  'あなたも写る': '画像に、設定「あなた」の外見（Positive）を加えます',
  '家でだけできる': 'お出かけ中（一緒に出かけている場面）は出しません',
  'LLM を使わない': 'セリフ生成 (LLM) が有効でも、定型のセリフのままにします',
  '外出': '家にいない状態です。条件では away=true になります',
  '睡眠': '寝ている状態です。条件では asleep=true になります',
  '手が離せない': '用事の最中です。条件では busy=true になり、free=true ではなくなります',
  '外に着ていける': 'オフの服（部屋着・パジャマなど）は、お出かけのときにお出かけ着へ替わります',
  '寝たらスケジュール通りの服に戻す': '着せ替えた服は、寝るときに解除されます',
  '高いほど悪い': 'ステータスのバーの色が逆になります（ストレス・眠気など）',
  '中立': '良し悪しの色を付けません',
  'HTTPS': 'リバースプロキシなどで https で公開しているとき',
  'システムのプロキシを使う': '社内ネットワークなど、プロキシを通さないと届かないとき。既定では直接つなぎます',
};
const tipMark = (label) => TIPS[label] ? h('i', { class: 'tip', tabindex: 0, 'data-tip': TIPS[label] }, 'i') : null;
const fld = (label, el, hint, cls) => h('label', { class: 'fld ' + (cls || '') }, h('span', { class: 'fl' }, label, hint ? null : tipMark(label)), el, hint ? h('small', { class: 'hint' }, hint) : null);
const chk = (obj, key, label, onchange) => h('label', { class: 'check' }, inp(obj, key, { type: 'checkbox', onchange }), label, tipMark(label));

// ⓘ の説明: ダイアログの中でも切れないよう, 画面に固定した吹き出しで出す
function showTip(el) {
  hideTip();
  const box = h('div', { class: 'tipbox' }, el.dataset.tip);
  (el.closest('dialog') || document.body).append(box);
  const r = el.getBoundingClientRect(), b = box.getBoundingClientRect();
  box.style.left = Math.max(8, Math.min(r.left - 8, innerWidth - b.width - 8)) + 'px';
  box.style.top = (r.bottom + 7 + b.height > innerHeight ? r.top - b.height - 7 : r.bottom + 7) + 'px';
  S.tipBox = box;
}
function hideTip() { if (S.tipBox) { S.tipBox.remove(); S.tipBox = null; } }

// 指 (タッチ) では title が出ない: title のある物を長押しすると, その中身を知らせに出す (A91 段 2. 技能の札・株の説明・
// 押せないボタンの理由など). 短く押せば今までどおり. 出したあとの「押した」と長押しのメニュー (麻雀の右クリック) は捨てる
function titleAt(t) {
  for (let e = t; e && e.getAttribute; e = e.parentElement) { const s = (e.getAttribute('title') || '').trim(); if (s) return s; }
  return '';
}
function touchTitles() {
  let lp = null;
  const end = () => { if (lp) { clearTimeout(lp.t); lp = null; } };
  const show = (s) => { end(); S.lpShown = Date.now(); toast(s); };
  document.addEventListener('pointerdown', (ev) => {
    end();
    const s = ev.pointerType === 'touch' && titleAt(ev.target);
    if (s) lp = { x: ev.clientX, y: ev.clientY, s, t: setTimeout(() => show(s), 500) };
  }, { passive: true, capture: true });
  document.addEventListener('pointermove', (ev) => { if (lp && Math.hypot(ev.clientX - lp.x, ev.clientY - lp.y) > 10) end(); }, { passive: true, capture: true });
  for (const t of ['pointerup', 'pointercancel']) document.addEventListener(t, end, { passive: true, capture: true });
  document.addEventListener('contextmenu', (ev) => {        // 長押しのメニューが先に来たときも, 中身を出してメニューは出さない
    if (lp) show(lp.s);
    if (S.lpShown && Date.now() - S.lpShown < 1500) { ev.preventDefault(); ev.stopPropagation(); }
  }, true);
  document.addEventListener('click', (ev) => {
    if (S.lpShown && Date.now() - S.lpShown < 1500) { S.lpShown = 0; ev.preventDefault(); ev.stopPropagation(); }
  }, true);
}

// 画面・ダイアログ・まとまった欄 → 説明書の節 (A86). 表はここ 1 か所. 飛び先の id は test_help_anchors が manual.html で確かめる
const HELP = {
  tab_solo: 'solo', tab_commands: 'command', tab_dress: 'dress', tab_games: 'games', tab_status: 'params', tab_wmoney: 'bondmoney',
  tab_money: 'money', tab_items: 'items', tab_people: 'people', tab_log: 'people', tab_info: 'info',
  meal: 'food', cookfor: 'cookfor', home: 'home', diary: 'diary', shoplist: 'items', chat: 'chat', cal: 'calendar', map: 'places',
  jobs: 'jobstage', task: 'naishoku', gallery: 'gallery', plan: 'plan', offline: 'offline', push: 'remote', apology: 'apology',
  stock: 'stock', kakeibo: 'kakeibo',
};
// 📖 ボタン (設定の画面と同じ見た目). key は HELP の欄, または説明書の id をそのまま (設定の sec-…)
function helpBtn(key) {
  const anchor = HELP[key] || key;
  return h('button', { class: 'btn ghost small help-btn', title: 'この画面の説明（説明書）', 'data-help': anchor, onclick: () => openManual(anchor) }, '📖');
}
function openManual(anchor) {
  const url = '/static/manual.html' + (anchor ? '#' + anchor : '');
  $('#manual-frame').src = url;
  $('#manual-tab').href = url;
  if (!$('#manual-dlg').open) $('#manual-dlg').showModal();
}

const fmtEff = (o) => Object.entries(o || {}).map(([k, v]) => `${k}:${v > 0 ? '+' : ''}${v}`).join(', ');
function parseEff(s) {
  const o = {};
  for (const part of String(s).split(/[,、\n]/)) {
    const t = part.trim();
    if (!t) continue;
    const m = t.match(/^([A-Za-z_]\w*)\s*[:=]\s*([+-]?\d+(?:\.\d+)?)$/);
    if (!m) throw new Error(t);
    o[m[1]] = Number(m[2]);
  }
  return o;
}
const fmtRules = (arr, key) => (arr || []).map((r) => `${r.when} => ${r[key]}`).join('\n');
function parseRules(s, key) {
  return String(s).split('\n').map((l) => l.trim()).filter(Boolean).map((l) => {
    const i = l.lastIndexOf('=>');
    if (i < 0) throw new Error(l);
    const n = Number(l.slice(i + 2));
    if (Number.isNaN(n)) throw new Error(l);
    return { when: l.slice(0, i).trim(), [key]: n };
  });
}
function paramKeysHint() {
  return h('div', { class: 'keys' },
    h('div', {}, 'パラメータ id: ', SE.params.map((p, i) => [i ? '、' : '', h('code', {}, p.id), `(${p.name})`])),
    h('div', {}, '条件キー: ', ['activity', 'location', 'phase', 'free', 'away', 'asleep', 'busy', 'hour', 'time', 'weekday', 'day', 'weekend', 'absent', 'repeat', 'outfit', 'outing', 'overriding', 'cuttable', 'month', 'season', 'stage', 'apart', 'met_14d', 'gap_d', 'ready', 'gift_feel', 'money_feel']
      .map((k, i) => [i ? ' ' : '', h('code', {}, k)])),
    h('div', {}, '条件の書き方: ', h('code', {}, 'free=true, mood>=50, phase=night|midnight'), '（カンマで AND、| で OR、time は 07:30 形式）'),
    h('div', {}, '効果の書き方: ', h('code', {}, 'mood:+5, stress:-10'), '（1時間あたりの値はスケジュール・一時シーン）'));
}
function saveBar(title, onsave, extra) {
  return h('div', { class: 'sbar' }, h('h3', {}, title), h('div', { class: 'spacer' }), extra || null,
    h('button', { class: 'btn primary', onclick: async (ev) => {
      ev.target.disabled = true;
      try { await onsave(); toast('保存しました', 'ok'); } catch (e) { toast(e.message, 'err'); }
      ev.target.disabled = false;
    } }, '保存'));
}
// アプリの更新 (core/update.py): 確認 → 更新して起動し直す → 戻ったら画面を開き直す
function updateBox() {
  const U = SE.upd = SE.upd || { res: null, busy: false };
  const draw = () => showSection('data');
  const check = async () => {
    U.busy = true; draw();
    try { U.res = await api('/api/update/check'); } catch (e) { U.res = { ok: false, error: e.message }; }
    U.busy = false; draw();
  };
  const go = async (path, body, msg) => {
    const jobs = (S.view && S.view.jobs || []).length;
    if (!confirm(`${msg}${jobs ? `\n生成中・待ちの画像 ${jobs} 件は中断されます。` : ''}\nよろしいですか？`)) return;
    U.busy = true; draw();
    let r;
    try { r = await api(path, body); } catch (e) { U.busy = false; U.res = { ok: false, error: e.message }; draw(); return; }
    if (!r.restarting) { U.busy = false; U.res = Object.assign({}, U.res, { ok: r.ok, error: r.ok ? '' : r.text, note: r.ok ? '新しい版はありませんでした' : '' }); draw(); return; }
    waitRestart(r.version);
  };
  const R = U.res;
  const v = (R && R.version) || null;
  return h('div', { class: 'pgroup' },
    h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap;align-items:center' },
      h('span', { class: 'small' }, v ? `いまの版: ${v.number ? v.number + ' ' : ''}${v.commit}（${v.date}${v.branch ? '・' + v.branch : ''}）` : 'いまの版: （確認すると出ます）'),
      h('div', { class: 'spacer' }),
      h('button', { class: 'btn small', disabled: U.busy, onclick: check }, U.busy ? '確かめています…' : '🔄 更新を確認'),
      h('button', { class: 'btn small ghost', disabled: U.busy, title: 'サーバを起動し直す（画面は自動で開き直します）', onclick: () => go('/api/update/restart', {}, 'サーバを起動し直します。') }, '再起動')),
    R && R.error ? h('div', { class: 'small down', style: 'margin-top:4px;white-space:pre-wrap' }, R.error) : '',
    R && R.note ? h('div', { class: 'small muted', style: 'margin-top:4px' }, R.note) : '',
    R && R.ok && R.behind === 0 ? h('div', { class: 'small', style: 'margin-top:4px' }, '✅ 最新です') : '',
    R && R.ok && R.behind > 0 ? h('div', { style: 'margin-top:6px' },
      h('div', { class: 'small' }, `🆕 新しい版があります（${R.behind}件）`),
      h('ul', { class: 'small', style: 'margin:4px 0 6px 18px;max-height:160px;overflow:auto' },
        ...R.commits.map((c) => h('li', {}, `${c.subject} `, h('span', { class: 'muted' }, `${c.hash}・${c.when}`)))),
      (R.dirty || []).length ? h('div', { class: 'small down' }, `手元で書き換えたファイルがあるので、更新できません: ${R.dirty.join('、')}`) : '',
      h('button', { class: 'btn primary small', disabled: U.busy || (R.dirty || []).length, onclick: () => go('/api/update/apply', {}, '更新して、サーバを起動し直します（データはそのままです）。') },
        '⬇ 更新して再起動')) : '',
    h('div', { class: 'muted small', style: 'margin-top:4px' }, '更新は git で取ってきます（データの data/ は変わりません）。起動し直すあいだ数秒止まり、終わると画面が開き直します。'));
}
// 起動し直すのを待って, 画面を開き直す (サーバが戻ったら)
function waitRestart() {
  document.querySelectorAll('dialog[open]').forEach((d) => d.close());
  const box = h('div', { style: 'position:fixed;inset:0;z-index:9999;background:rgba(0,0,0,.75);display:flex;align-items:center;justify-content:center;padding:16px' },
    h('div', { class: 'pgroup', style: 'max-width:420px;text-align:center;padding:20px;background:var(--panel,#222)' },
      h('div', { style: 'font-size:28px' }, '🔄'), h('p', {}, '起動し直しています…'), h('p', { class: 'muted small', id: 'restart-note' }, 'サーバが戻ったら、画面を開き直します')));
  document.body.append(box);
  S.inactive = true;                       // その間は状態を取りに行かない
  const t0 = Date.now();
  let down = false;
  const poll = async () => {
    try {
      const r = await fetch('/api/version', { cache: 'no-store' });
      if (r.ok && (down || Date.now() - t0 > 6000)) { location.reload(); return; }
      if (!r.ok) down = true;
    } catch (e) { down = true; }
    if (Date.now() - t0 > 90000) { const n = document.getElementById('restart-note'); if (n) n.textContent = 'サーバが戻りません。黒い画面（start.bat）を確かめて、手で開き直してください'; return; }
    setTimeout(poll, 1000);
  };
  setTimeout(poll, 1500);
}

// 不具合の報告: 書き出しは符号化した 1 つのブロック (中身は表示しない. 開発側で読む). コピーかファイルに保存して, そのまま貼る
function bugReportBox() {
  const B = SE.bug = SE.bug || { hours: '24', day: '', cid: '', brief: false, res: null };
  const ppl = (S.view && S.view.people) || [];
  const draw = () => showSection('data');
  const copy = async () => {
    try { await navigator.clipboard.writeText(B.res.block); toast('コピーしました。そのまま貼ってください', 'ok'); }
    catch (e) {         // クリップボードが使えない: 選んでおく (Ctrl+C)
      const ta = h('textarea', { style: 'position:fixed;left:-9999px' }, B.res.block); document.body.append(ta); ta.select();
      // execCommand は失敗しても例外を出さず false を返す (以前は false でも「コピーしました」と出て, 古いクリップボードが貼られた)
      let ok = false;
      try { ok = document.execCommand('copy'); } catch (e2) { ok = false; }
      toast(ok ? 'コピーしました' : 'コピーできませんでした。ファイルに保存してください', ok ? 'ok' : 'err');
      ta.remove();
    }
  };
  const save = () => {
    const a = h('a', { href: URL.createObjectURL(new Blob([B.res.block], { type: 'text/plain' })), download: B.res.name });
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  return h('div', {},
    h('p', { class: 'hint' }, 'おかしなことが起きたら、ここで書き出して、コピーかファイルを開発側に貼ってください（中身は開発側で読みます。画面には出ません）。起きた時間を含む範囲を選んでください。'),
    h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px;align-items:center' },
      h('select', { onchange: (ev) => { B.hours = ev.target.value; B.res = null; draw(); } },
        [['3', '直近 3 時間'], ['24', '直近 24 時間'], ['72', '直近 3 日'], ['168', '直近 7 日'], ['day', '日付を選ぶ']]
          .map(([v, l]) => h('option', { value: v, selected: B.hours === v }, l))),
      B.hours === 'day' ? h('input', { type: 'date', value: B.day, onchange: (ev) => { B.day = ev.target.value; B.res = null; } }) : '',
      h('select', { onchange: (ev) => { B.cid = ev.target.value; B.res = null; } },
        h('option', { value: '' }, '全員'), ...ppl.map((p) => h('option', { value: p.id, selected: B.cid === p.id }, p.name))),
      h('label', { class: 'small' }, h('input', { type: 'checkbox', checked: B.brief, onchange: (ev) => { B.brief = ev.target.checked; B.res = null; } }), ' 要点だけ（短く）'),
      h('button', { class: 'btn primary', disabled: S.busy, onclick: async () => {
        if (B.hours === 'day' && !B.day) { toast('日付を選んでください', 'err'); return; }
        try {
          B.res = await api('/api/debug/dump', { hours: B.hours === 'day' ? null : +B.hours, day: B.hours === 'day' ? B.day : null, cid: B.cid || null, brief: B.brief });
          draw();
        } catch (e) { toast(e.message, 'err'); }
      } }, '書き出す')),
    B.res ? h('div', { class: 'row', style: 'gap:6px;align-items:center;margin-top:6px' },
      h('span', { class: 'small' }, `書き出しました（${B.res.at || ''}・${B.res.lines.toLocaleString()} 行分・貼る文字数 ${B.res.block.length.toLocaleString()}）`,
        B.res.crc ? h('span', { class: 'muted' }, ` 先頭の行の crc=${B.res.crc}（貼ったものと同じか見比べられます）`) : ''),
      h('button', { class: 'btn small', onclick: copy }, '📋 コピー'),
      h('button', { class: 'btn small', onclick: save }, '💾 ファイルに保存')) : '');
}
function moveIn(arr, i, d) { const j = i + d; if (j < 0 || j >= arr.length) return; [arr[i], arr[j]] = [arr[j], arr[i]]; }
function downloadJson(name, obj) {
  const a = h('a', { href: URL.createObjectURL(new Blob([JSON.stringify(obj, null, 1)], { type: 'application/json' })), download: name });
  a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function pickJson() {
  return new Promise((res, rej) => {
    const f = h('input', { type: 'file', accept: '.json,application/json' });
    f.onchange = async () => { try { res(JSON.parse(await f.files[0].text())); } catch (e) { rej(e); } };
    f.click();
  });
}

/* ---- あなた (プレイヤー) */
// 行動パターン: 曜日を選んで, その日の流れ (時刻・行動・行き先・研鑽の分野) を編集. ほかの曜日へコピーもできる
// 閉じていた間のまとめ: 予定ごとに, 予定どおり / 代わりに何をしたか (理由つき) / 何もしなかった, 切り上げた
function planNote(x) {
  const p = x.plan;
  if (!p) return '';
  const at = p.at ? `${p.at}の予定「${p.orig}」` : '予定なし';
  const s = p.src === 'plan' ? `📌 予定どおり${p.cut ? '（次の予定の時刻で切り上げた）' : ''}`
    : p.src === 'appoint' ? '📅 約束（約束が先）'
    : p.src === 'fallback' ? `↪ ${p.at ? `${at}は${p.why}ので、` : '空き時間なので、'}未指定時コマンドの「${p.label}」に`
    : p.src === 'routine' ? `↪ ${at}は${p.why}ので、設定の行動パターンに`
    : `✕ ${at}は${p.why}ので、何もしなかった`;
  return h('div', { class: 'muted' }, '　' + s);
}
// 予定 (画面を閉じている間の過ごし方を日ごとに. core/planner.py): 予定 → 未指定時コマンド (優先度順) → 設定の行動パターン → 何もしない
function commandPicker(b, redraw) {
  const L = (S.boot.routine || {}).labels || {};
  const od0 = (S.view || {}).outdoor || {};
  const ch = Object.assign({}, od0.choices || {}, { out: od0.routine_choices || (od0.choices || {}).out || [] });
  const pl = Object.assign({}, od0.near || {}, od0.places || {});   // 「いちばん近い○○」も (A10)
  const skills = ((S.view || {}).solo || {}).skills || {};
  const MH = (S.boot.routine || {}).meal_how || {}, MP = (S.boot.routine || {}).meal_places || {};
  const sel = (key, opts, after) => h('select', { onchange: (ev) => { b[key] = ev.target.value; if (after) after(); redraw(); } },
    opts.map(([v, l]) => h('option', { value: v, selected: b[key] === v }, l)));
  const placeOpt = (x) => [x, `${(pl[x] || {}).icon || ''}${(pl[x] || {}).label || x}${(pl[x] || {}).hours && pl[x].hours !== '24時間' ? '（' + pl[x].hours + '）' : ''}`];
  return [
    sel('do', Object.entries(L), () => {
      if (ch[b.do]) b.place = b.place && ch[b.do].includes(b.place) ? b.place : ch[b.do][0]; else delete b.place;
      if (b.do === 'practice') b.skill = b.skill || 'talk';
      else if (b.do === 'chores') b.skill = CHORE_PARTS.some(([k]) => k === b.skill) ? b.skill : '';
      else delete b.skill;
      if (b.do === 'meal') { b.how = b.how || 'cook'; } else delete b.how;
    }),
    b.do === 'meal' ? sel('how', Object.entries(MH), () => { const ps = MP[b.how]; if (ps) b.place = ps.includes(b.place) ? b.place : ps[0]; else delete b.place; }) : '',
    b.do === 'meal' && MP[b.how] ? sel('place', MP[b.how].map(placeOpt)) : '',
    ch[b.do] ? sel('place', ch[b.do].map(placeOpt)) : '',
    b.do === 'practice' ? sel('skill', [...Object.entries(skills),
      ...((((S.view || {}).earn || {}).quals) || []).filter((q) => !q.have && !q.place).map((q) => ['qual:' + q.id, `🎓 ${q.label}の勉強`])]) : '',
    b.do === 'chores' ? sel('skill', CHORE_PARTS) : '',
    planDest(b) ? sel('go', PLAN_GO) : ''];
}
// 予定の行き方 (出かける予定だけ. 無ければおまかせ). 決めた行き方ができないとき (自転車が無い・電車が無い) は, おまかせで
const PLAN_GO = [['', '🧭 行き方おまかせ'], ['walk', '🚶 歩く'], ['bike', '🚲 自転車'], ['car', '🚗 車'], ['transit', '🚃 電車・バス'],
  ['route:1', '🚃 電車・バス（乗り換え少なめ）'], ['taxi', '🚕 タクシー']];
function planDest(b) {
  if (b.do === 'out' || b.do === 'jog') return b.place || null;
  if (b.do === 'work') return 'office';
  if (b.do === 'meal' && b.how && b.how !== 'cook') return b.place || null;
  return null;
}
const md2 = (d) => { const [, m, dd] = d.split('-'); return `${+m}/${+dd}`; };
const CHORE_PARTS = [['', '全部'], ['mess', '部屋の片付け'], ['dishes', '洗い物'], ['laundry', '洗濯'], ['trash', 'ゴミ出し']];
const STREET_POLICY = [['', '無難に（会釈・通り過ぎる）'], ['chat', '応じて立ち話する'], ['nod', '軽く会釈する'], ['decline', '急いでいると断る']];
const REPLY_POLICY = [['', '返さない（あとで手で返す）'], ['cheerful', '明るく乗る'], ['expand', '話を広げる'], ['worry', '心配する'], ['tease', 'からかう'], ['curt', '素っ気なく']];
// 予定の欄 (「一人で」タブ): 件数と開くボタンだけ. 組むのは専用の画面 (openPlan) で
function planSection(v) {
  const P = v.plan;
  if (!P) return null;
  if (S.planDlg && S.planDlg.open) drawPlan();
  const n = P.items.filter((x) => !x.copy && !x.resume).length;
  return h('div', { class: 'cat' }, h('div', { class: 'cat-title' }, '🗓 予定（画面を閉じている間）'),
    h('div', { class: 'cmds' }, h('button', { class: 'cmd', onclick: () => openPlan(), title: `${P.horizon}日先まで、その日の流れを見ながら組めます` },
      h('span', { class: 'ic' }, '🗓'), h('span', {}, '予定を組む'), n ? h('small', { class: 'muted' }, `${n}件`) : null)));
}
function openPlan() {
  if (!S.planDlg) { S.planDlg = h('dialog', { class: 'modal plan-dlg' }); document.body.append(S.planDlg); }
  if (!S.planDlg.open) S.planScrollTo = true;
  drawPlan();
  if (!S.planDlg.open) S.planDlg.showModal();
}
const PLAN_HOW = { walk: '🚶 歩いて', run: '🏃 走って', bike: '🚲 自転車で', car: '🚗 車で', transit: '🚃 電車・バスで', taxi: '🚕 タクシーで' };
const PLAN_PX = 1.1;                     // その日の流れの帯: 1 分の高さ (px)
const hmMin = (s) => { const [a, b] = String(s || '').split(':').map(Number); return a * 60 + b; };
// 予定の画面: 左にその日の流れを時間の帯で (予定・行動パターン・約束・移動. 時刻は「そこにいる時間」), 右に入れる欄 (すること・いる時間).
// 入れる欄を変えるたびに下見 (dry) を取り, 左の帯を入れたあとの形に替えて見せる. 帯を押すと右に読み込んで書き換え・消す
function drawPlan(partial) {
  const dlg = S.planDlg;
  const P = (S.view || {}).plan;
  if (!dlg || !P) return;
  const redraw = () => softRender(drawPlan);
  const md = (d) => { const [, m, dd] = d.split('-'); return `${+m}/${+dd}`; };
  const wd = (d) => '日月火水木金土'[new Date(d + 'T00:00').getDay()];
  const day = S.planDay = P.dates.includes(S.planDay) ? S.planDay : (P.dates[1] || P.dates[0]);
  const D = (P.days || {})[day] || { rows: [], planned: false };
  const mode = S.planMode = ['add', 'fallback', 'auto'].includes(S.planMode) ? S.planMode : 'add';
  const f = S.planF = S.planF || { from: '10:00', to: '', do: 'rest' };
  if (S.planEdit && !D.rows.some((y) => y.id === S.planEdit)) S.planEdit = null;      // 書き換え中の帯が消えた (過ぎた・消した・日を替えた)
  const fb = S.fbForm = S.fbForm || { do: 'rest' };
  const call = async (path, body) => { if (S.busy) return false; S.busy = true; let ok = false; try { await api(path, body); ok = true; } catch (e) { toast(e.message, 'err'); } finally { S.busy = false; await refresh(); } return ok; };
  const order = (i, dir) => { const xs = P.fallback.map((x) => ({ do: x.do, place: x.place, how: x.how, skill: x.skill, go: x.go })); const j = i + dir; if (j < 0 || j >= xs.length) return; [xs[i], xs[j]] = [xs[j], xs[i]]; call('/api/plan/fallback', { items: xs }); };
  const item = () => ({ do: f.do, place: f.place, how: f.how, skill: f.skill, go: f.go });
  const dur = f.to ? hmMin(f.to) - hmMin(f.from) : 0;
  const req = () => (f.to ? ['/api/plan/insert', { date: day, at: f.from, dur, item: item(), replace: S.planEdit || undefined }]
    : ['/api/plan/add', { date: day, at: f.from, item: item(), replace: S.planEdit || undefined }]);
  // 下見: 欄が変わったら少し待って取り直す (描き直しのたびには取らない)
  const pvKey = JSON.stringify([day, f, S.planEdit || null, D.rows.length, P.items.length]);
  let pv = S.planPv && S.planPv.key === pvKey ? S.planPv : null;
  if (mode === 'add' && !pv && S.planTouched) {
    pv = S.planPv = { key: pvKey, loading: true };
    clearTimeout(S.planPvT);
    if (!f.from) pv.err = '始まりの時刻を入れてください';
    else if (f.to && dur < 15) pv.err = f.to <= f.from ? '終わりは始まりより後にしてください' : '15 分より短い予定は入れられません';
    else {
      S.planPvT = setTimeout(async () => {
        const [path, body] = req();
        let res = null, err = null;
        try { res = await api(path, Object.assign(body, { dry: true })); } catch (e) { err = e.message; }
        if (S.planPv && S.planPv.key === pvKey) { S.planPv = { key: pvKey, res, err }; inForm() ? drawPlan(true) : redraw(); }
      }, 250);
    }
    if (pv.err) pv.loading = false;
  }
  // 欄を変えた: 時刻の欄は打っている途中なので, 欄は作り直さずに左の帯と下見だけ差し替える. プルダウンは作り直して同じ欄にフォーカスを戻す
  const inForm = () => { const a = document.activeElement; return !!a && dlg.contains(a) && editingForm(); };
  const touch = () => {
    S.planTouched = true; S.planPv = null;
    const a = document.activeElement;
    if (a && a.tagName === 'INPUT' && dlg.contains(a)) { drawPlan(true); return; }
    const sels = [...dlg.querySelectorAll('.plan-right select')], i = sels.indexOf(a);
    drawPlan();
    if (i >= 0) { const b = dlg.querySelectorAll('.plan-right select')[i]; if (b) b.focus(); }
  };
  const reset = () => { S.planEdit = null; S.planTouched = false; S.planPv = null; redraw(); };
  const pick = (x) => {
    S.planEdit = x.id; S.planMode = 'add'; S.planTouched = false; S.planPv = null;
    S.planF = { from: x.at, to: x.arrive && x.end ? x.end : '', do: x.do, place: x.place, how: x.how, skill: x.skill, go: x.go };
    redraw();
  };
  // ---- 左: その日の流れ (時間の帯)
  const showing = pv && pv.res ? pv.res.rows : D.rows;
  const isNew = (r) => !!(pv && pv.res) && r.kind === 'item' && (pv.res.new || []).includes(r.id);      // 入れる帯 (と, 終わったあとの「戻る」)
  const H = 24 * 60 * PLAN_PX;
  const today = P.dates[0] === day;
  const nowM = (() => { const d = new Date(); return d.getHours() * 60 + d.getMinutes(); })();
  const tag = (r) => (r.resume ? '戻る' : r.copy ? '' : isNew(r) ? '新しく' : '');
  const band = (r) => {
    const top = r.s * PLAN_PX, ht = Math.max((r.e - r.s) * PLAN_PX, 0);
    if (r.kind === 'move') {
      return h('div', { class: 'tl-b tl-mv', style: `top:${top}px;height:${ht}px`, title: `${r.from_hm}〜${r.to_hm} ${PLAN_HOW[r.how] || r.how} ${r.min}分（${mapName(r.from)} → ${mapName(r.to)}）` },
        ht >= 13 ? `${PLAN_HOW[r.how] || r.how} ${r.min}分${r.fare ? `・${r.fare}円` : ''}` : '');
    }
    if (r.skip) {
      return h('div', { class: 'tl-skip', style: `top:${Math.max(0, top - 8)}px`, title: '次の予定に間に合うように出るので、この予定はしません' }, `× ${r.label}（出かけるのでしない）`);
    }
    const cls = r.kind === 'appoint' ? 'tl-ap' : isNew(r) ? 'tl-new' : r.copy || r.resume ? 'tl-pat' : 'tl-me';
    const small = ht < 30;
    const t = tag(r);
    const head = h('div', { class: 'tl-h' }, h('b', {}, `${r.from_hm}–${r.to_hm}`), ' ', r.kind === 'appoint' ? `🔒 ${r.label}` : r.label,
      r.cont ? '（続き）' : '', t ? h('span', { class: 'plan-tag' }, t) : '');
    const sub = r.dep ? h('div', { class: 'tl-sub' }, `${r.dep} に出る`) : null;
    const past = today && r.e <= nowM;                 // 今日の過ぎた帯: 薄く, 押せない (過ぎた時刻は組めない)
    const live = r.kind === 'item' && !(pv && pv.res) && !past;
    return h('div', { class: `tl-b ${cls}` + (small ? ' small' : '') + (live && S.planEdit === r.id ? ' sel' : '') + (live ? ' pick' : '') + (past ? ' past' : ''),
      style: `top:${top}px;height:${Math.max(ht, 15)}px`, title: (r.kind === 'appoint' ? '約束はトーク・カレンダーで変えます' : live ? '押すと右の欄に読み込んで、書き換え・消す' : ''),
      onclick: live ? () => pick(r) : null }, head, small ? null : sub);
  };
  const tl = h('div', { class: 'tl', style: `height:${H}px` },
    ...Array.from({ length: 24 }, (_, i) => h('div', { class: 'tl-hr', style: `top:${i * 60 * PLAN_PX}px` }, h('span', {}, `${i}:00`))),
    today ? h('div', { class: 'tl-now', style: `top:${nowM * PLAN_PX}px` }, h('span', {}, 'いま')) : '',
    ...showing.filter((r) => r.kind === 'move').map(band), ...showing.filter((r) => r.kind !== 'move' && !r.skip).map(band),
    ...showing.filter((r) => r.skip).map(band));
  const left = h('div', { class: 'plan-left' }, h('div', { class: 'plan-lhead' },
    h('div', { class: 'plan-days' }, P.dates.map((d, i) => h('button', { class: 'btn' + (d === day ? ' primary' : ' ghost'),
      onclick: () => { S.planDay = d; S.planEdit = null; S.planPv = null; S.planScrollTo = true; redraw(); } },
      `${md(d)}（${wd(d)}）${i === 0 ? '今日' : i === 1 ? '明日' : ''}`))),
    h('div', { class: 'tl-legend' }, h('span', { class: 'sw tl-me' }), '予定', h('span', { class: 'sw tl-pat' }), '行動パターン', h('span', { class: 'sw tl-ap' }), '約束',
      h('span', { class: 'sw tl-mv' }), '移動', pv && pv.res ? [h('span', { class: 'sw tl-new' }), h('b', {}, '下見中（まだ入っていません）')] : '')),
    tl);
  // ---- 右: 入れる欄
  const tab = (id, label) => h('button', { class: 'btn' + (mode === id ? ' primary' : ' ghost'), onclick: () => { S.planMode = id; redraw(); } }, label);
  let body;
  if (mode === 'add') {
    const editing = !!S.planEdit;
    const nr = pv && pv.res ? pv.res.rows.find((r) => isNew(r) && !r.resume) : null;
    const mv = nr ? pv.res.rows[pv.res.rows.indexOf(nr) - 1] : null;
    const back = pv && pv.res ? pv.res.rows.find((r) => r.kind === 'item' && r.resume && isNew(r)) : null;
    const skips = pv && pv.res ? pv.res.rows.filter((r) => r.skip && !D.rows.some((y) => y.skip && y.at === r.at && y.label === r.label)) : [];
    const lines = [];
    if (nr) {
      lines.push(h('div', {}, h('b', {}, `${nr.from_hm}–${nr.to_hm}`), ` ${nr.label}`));
      if (mv && mv.kind === 'move') lines.push(h('div', {}, `${mv.from_hm} に${mv.from === 'home:me' ? '家' : mapName(mv.from)}を出る（${PLAN_HOW[mv.how] || mv.how} ${mv.min}分${mv.fare ? `・${mv.fare}円` : ''}）`));
      if (back) lines.push(h('div', {}, `終わったら ${back.from_hm} から元の流れ（${back.label}）に戻る`));
      else if (f.to) lines.push(h('div', {}, '終わったら、そのまま次の予定へ'));
      else lines.push(h('div', {}, `次の予定まで続く（${nr.to_hm} まで）`));
    }
    const warn = [...((pv && pv.res && pv.res.notes) || []),
      ...((pv && pv.res && pv.res.removed && pv.res.removed.length) ? [`消える予定: ${pv.res.removed.map((r) => `${r.at} ${r.label}`).join('、')}`] : []),
      ...(skips.length ? [`しなくなる予定: ${skips.map((r) => r.label).join('、')}`] : [])];
    body = [
      h('div', { class: 'plan-form-title' }, editing ? '✎ 選んだ予定を書き換える' : '＋ 予定を入れる'),
      h('div', { class: 'plan-f' }, h('span', { class: 'plan-fl' }, 'すること'), h('div', { class: 'plan-fields' }, ...commandPicker(f, touch))),
      h('div', { class: 'plan-f' }, h('span', { class: 'plan-fl' }, 'いる時間'),
        h('div', { class: 'plan-fields' },
          h('input', { type: 'time', class: 'plan-from', value: f.from, onchange: (ev) => { f.from = ev.target.value; touch(); } }), '〜',
          h('input', { type: 'time', class: 'plan-to', value: f.to, onchange: (ev) => { f.to = ev.target.value; touch(); } }),
          f.to ? h('button', { class: 'btn small ghost', title: '終わりを決めない（次の予定まで続く）', onclick: () => { f.to = ''; touch(); } }, '終わりを消す') : '')),
      h('div', { class: 'hint' }, f.to ? '終わりまでいて、そのあとは元の流れに戻ります。' : '終わりを空けると、次の予定まで続きます。',
        ' 出かける予定は、始まりに着くように出ます。'),
      h('div', { class: 'plan-preview' },
        !S.planTouched && !editing ? h('div', { class: 'muted small' }, 'すること・時間を選ぶと、ここと左の帯に入れたあとの形が出ます。')
          : !S.planTouched ? h('div', { class: 'muted small' }, '欄を変えると、ここと左の帯に書き換えたあとの形が出ます。')
            : pv && pv.loading ? h('div', { class: 'muted small' }, '下見しています…')
              : pv && pv.err ? h('div', { class: 'plan-warn' }, `⚠ ${pv.err}`) : lines,
        ...warn.map((n) => h('div', { class: 'plan-warn' }, `⚠ ${n}`))),
      h('div', { class: 'row plan-act', style: 'gap:8px;margin-top:10px;flex-wrap:wrap' },
        h('button', { class: 'btn primary', disabled: S.busy || !(pv && pv.res), title: pv && pv.res ? '' : 'すること・時間を選んでください',
          onclick: async () => { const [path, b] = req(); if (await call(path, b)) { toast(editing ? '書き換えました' : `${f.from} からの予定を入れました`, 'ok'); reset(); } } },
        editing ? '✔ 書き換える' : '✔ 入れる'),
        editing ? h('button', { class: 'btn ghost danger', disabled: S.busy, onclick: async () => { const id = S.planEdit; if (await call('/api/plan/remove', { id })) { toast('消しました（前の予定がそのぶん続きます）', 'ok'); reset(); } } }, '🗑 消す') : '',
        editing || S.planTouched ? h('button', { class: 'btn ghost', onclick: reset }, 'やめる') : ''),
      h('div', { class: 'muted small', style: 'margin-top:12px' }, '左の帯を押すと、ここに読み込んで書き換え・消すができます。')];
  } else if (mode === 'fallback') {
    body = [h('p', { class: 'hint' }, '予定のコマンドができなかったとき（閉まっていた・お金や体力が足りない・時間外など）に、上から順に試します。どれもできなければ設定の行動パターン、それもできなければ家で過ごします。'),
      ...P.fallback.map((x, i) => h('div', { class: 'plan-row' }, h('span', { class: 'plan-what' }, `${i + 1}. ${x.label}`),
        h('span', { class: 'plan-btns' }, h('button', { class: 'btn small ghost', onclick: () => order(i, -1) }, '↑'), h('button', { class: 'btn small ghost', onclick: () => order(i, 1) }, '↓'),
          h('button', { class: 'btn small ghost danger', onclick: () => call('/api/plan/fallback', { items: P.fallback.filter((_, j) => j !== i).map((y) => ({ do: y.do, place: y.place, how: y.how, skill: y.skill, go: y.go })) }) }, '×')))),
      h('div', { class: 'plan-fields' }, ...commandPicker(fb, redraw),
        h('button', { class: 'btn small', disabled: S.busy, onclick: () => call('/api/plan/fallback', { items: P.fallback.map((y) => ({ do: y.do, place: y.place, how: y.how, skill: y.skill, go: y.go })).concat([{ do: fb.do, place: fb.place, how: fb.how, skill: fb.skill, go: fb.go }]) }) }, '＋足す'))];
  } else {
    body = [h('p', { class: 'hint' }, 'その場にいないので、手で選ぶより効き目は弱く、相手の様子を読み違えることもあります。'),
      h('div', { class: 'plan-fields' },
        h('label', {}, '出先でばったり ', h('select', { onchange: (ev) => call('/api/plan/auto', { street: ev.target.value, reply: P.auto.reply || '' }) },
          STREET_POLICY.map(([k, l]) => h('option', { value: k, selected: (P.auto.street || '') === k }, l))))),
      h('div', { class: 'plan-fields' },
        h('label', {}, '届いたメッセージ ', h('select', { onchange: (ev) => call('/api/plan/auto', { street: P.auto.street || '', reply: ev.target.value }) },
          REPLY_POLICY.map(([k, l]) => h('option', { value: k, selected: (P.auto.reply || '') === k }, l)))))];
  }
  const right = h('div', { class: 'plan-right' }, h('div', { class: 'plan-tabs' },
    tab('add', '🗓 予定を入れる'), tab('fallback', '未指定時コマンド'), tab('auto', '自動の応答')), ...body);
  if (partial && dlg.querySelector('.plan-left')) {     // 左の帯と, 右の下見・ボタンだけ差し替える (入力中の欄はそのまま)
    const old = dlg.querySelector('.plan-left'), st = old.scrollTop;
    old.replaceWith(left);
    left.scrollTop = st;
    for (const sel of ['.plan-preview', '.plan-act']) { const o = dlg.querySelector(sel), n = right.querySelector(sel); if (o && n) o.replaceWith(n); }
    return;
  }
  const marks = scrollMarks();            // 30 秒ごとの描き直しでも, 左右の欄のスクロール位置を残す (tools/test_focus_keep.py)
  dlg.replaceChildren(
    h('div', { class: 'modal-head' }, h('b', {}, '🗓 予定（画面を閉じている間）'), helpBtn('plan'),
      h('span', { class: 'muted small' }, `${P.horizon}日先まで（段取りのスキル ${P.skill}）。時刻は、そこにいる時間です。約束が先。画面を開いている間は、時刻になっても知らせるだけです。`),
      h('button', { class: 'btn small ghost', style: 'margin-left:auto', onclick: () => dlg.close() }, '✕ 閉じる')),
    h('div', { class: 'plan-body' }, left, right));
  scrollBack(marks);
  if (S.planScrollTo) {                   // 開いたとき・日を替えたとき: 今日はいまの少し前から, ほかの日は 6 時から (ダイアログが出てから)
    S.planScrollTo = false;
    requestAnimationFrame(() => { left.scrollTop = Math.max(0, ((today ? nowM - 90 : 6 * 60) * PLAN_PX) + tl.offsetTop - left.querySelector('.plan-lhead').offsetHeight - 8); });
  }
}

function routineEditor(days) {
  const L = (S.boot.routine || {}).labels || {};
  const od0 = (S.view || {}).outdoor || {};
  const ch = Object.assign({}, od0.choices || {}, { out: od0.routine_choices || (od0.choices || {}).out || [] });   // 人の家は行動パターンには入れない
  const pl = Object.assign({}, od0.near || {}, od0.places || {});   // 「いちばん近い○○」も (A10)
  const skills = ((S.view || {}).solo || {}).skills || {};
  const MH = (S.boot.routine || {}).meal_how || {}, MP = (S.boot.routine || {}).meal_places || {};
  const cur = S.routineDay || 'mon';
  const list = days[cur] = days[cur] || [];
  const redraw = () => showSection('player');
  const sel = (b, key, opts, after) => h('select', { onchange: (ev) => { b[key] = ev.target.value; if (after) after(); redraw(); } },
    opts.map(([v, l]) => h('option', { value: v, selected: b[key] === v }, l)));
  const copyTo = (keys) => { keys.forEach((k) => { if (k !== cur) days[k] = clone(list); }); toast('コピーしました（保存で確定）', 'ok'); };
  return h('div', { class: 'routine' },
    h('div', { class: 'row', style: 'gap:4px;flex-wrap:wrap' }, DAYS.map(([d, label]) => h('button', { class: 'btn small' + (d === cur ? ' primary' : ''),
      onclick: () => { S.routineDay = d; redraw(); } }, label))),
    list.sort((a, b) => a.at.localeCompare(b.at)).map((b, i) => h('div', { class: 'row routine-row' },
      inp(b, 'at', { type: 'time' }),
      sel(b, 'do', Object.entries(L), () => {
        if (ch[b.do]) b.place = b.place && ch[b.do].includes(b.place) ? b.place : ch[b.do][0]; else delete b.place;
        if (b.do === 'practice') b.skill = b.skill || 'talk';
        else if (b.do === 'chores') b.skill = CHORE_PARTS.some(([k]) => k === b.skill) ? b.skill : '';
        else delete b.skill;
        if (b.do === 'meal') b.how = b.how || 'cook'; else delete b.how;
      }),
      // 食事: 自炊 (食材があれば) / 外食 (行き先. 営業時間に従う) / 買って食べる
      b.do === 'meal' ? sel(b, 'how', Object.entries(MH), () => { const ps = MP[b.how]; if (ps) b.place = ps.includes(b.place) ? b.place : ps[0]; else delete b.place; }) : '',
      b.do === 'meal' && MP[b.how] ? sel(b, 'place', MP[b.how].map((x) => [x, `${(pl[x] || {}).icon || ''}${(pl[x] || {}).label || x}${(pl[x] || {}).hours && pl[x].hours !== '24時間' ? '（' + pl[x].hours + '）' : ''}`])) : '',
      ch[b.do] ? sel(b, 'place', ch[b.do].map((x) => [x, `${(pl[x] || {}).icon || ''}${(pl[x] || {}).label || x}${(pl[x] || {}).hours && pl[x].hours !== '24時間' ? '（' + pl[x].hours + '）' : ''}`])) : '',
      b.do === 'practice' ? sel(b, 'skill', [...Object.entries(skills),
        ...((((S.view || {}).earn || {}).quals) || []).filter((q) => !q.have && !q.place).map((q) => ['qual:' + q.id, `🎓 ${q.label}の勉強`])]) : '',
      b.do === 'chores' ? sel(b, 'skill', CHORE_PARTS) : '',
      h('button', { class: 'btn small danger', onclick: () => { list.splice(i, 1); redraw(); } }, '×'))),
    h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap;margin-top:6px' },
      h('button', { class: 'btn small', onclick: () => { list.push({ at: '12:00', do: 'rest' }); redraw(); } }, '＋行動を足す'),
      h('button', { class: 'btn small', onclick: () => copyTo(['mon', 'tue', 'wed', 'thu', 'fri']) }, '平日（月〜金）にコピー'),
      h('button', { class: 'btn small', onclick: () => copyTo(['sat', 'sun']) }, '休日（土日）にコピー'),
      h('button', { class: 'btn small', onclick: () => copyTo(DAYS.map(([d]) => d)) }, '全曜日にコピー')));
}

const DAYS = [['mon', '月'], ['tue', '火'], ['wed', '水'], ['thu', '木'], ['fri', '金'], ['sat', '土'], ['sun', '日']];
SEC.player = () => {
  const p = SE.settings.player = SE.settings.player || {};
  // オフライン時の過ごし方 (画面を閉じている間): 曜日ごとの勤務時間. それ以外は家で静かに過ごす
  const off = SE.settings.offline = SE.settings.offline || {};
  if (off.enabled === undefined) off.enabled = true;
  if (!off.days) off.days = clone((S.boot.routine || {}).days || {});   // 以前の勤務時間の設定は, 読み替えた流れから始める
  return [
    saveBar('あなた', async () => { await api('/api/settings', { settings: { player: p, offline: { enabled: off.enabled, days: off.days } } }); await reloadAll('player'); }),
    h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: !!S.boot.settings.nsfw, onchange: async (ev) => {
      try { await api('/api/settings', { settings: { nsfw: ev.target.checked } }); S.boot.settings.nsfw = ev.target.checked; if (SE.settings) SE.settings.nsfw = ev.target.checked; await reloadAll('player'); toast('保存しました', 'ok'); }
      catch (e) { ev.target.checked = !ev.target.checked; toast(e.message, 'err'); }
    } }), ' NSFW モード（大人どうしの関係を描く）'),
    h('p', { class: 'hint' }, '20 歳以上と年齢が入っているキャラクターだけが対象です（年齢が空なら対象外）。オフにすると、誘う・誘われる・避妊具の品・関わるセリフは、どこにも出ません。同意の決まり: 断られたら進まず、頼み込んでも折れるかは相手しだいです。'),
    h('div', { class: 'sect' }, '📝 キャラメイキング'),
    charMakeBox(),
    h('p', { class: 'lead' }, 'あなた自身の情報です（全ワールド共通）。キャラクターはこれを踏まえて反応します：セリフの {player} {player_job} {player_like} などに入り、反応の条件（player_gender・player_age・player_has_job・player_likes）で使え、LLM でセリフを作るときにも伝わります。呼ばれ方はキャラクターごと（性格プリセット）です。'),
    h('div', { class: 'grid4' },
      fld('名前', inp(p, 'name', { ph: 'ユウ' })),
      fld('性別', inp(p, 'gender', { type: 'select', options: [['', '設定しない'], ['male', '男性'], ['female', '女性'], ['other', 'その他']] })),
      fld('年齢', inp(p, 'age', { type: 'number' })),
      fld('誕生日', inp(p, 'birthday', { ph: '例: 03-14（月-日）' }), '伝えた相手だけが知っています（トーク・会話の「自分の誕生日を伝える」）'),
      fld('職業', inp(p, 'job', { ph: '会社員' })),
      fld('人柄', inp(p, 'personality', { ph: '穏やかで少し不器用' }), null, 'span2'),
      fld('好きなもの', inp(p, 'likes', { ph: 'コーヒー, 映画, 猫' }), 'カンマ区切り', 'span2'),
      fld('苦手なもの', inp(p, 'dislikes', { ph: 'ピーマン, 早起き' }), 'カンマ区切り', 'span2'),
      fld('その他（キャラクターに伝わること）', inp(p, 'note', { type: 'textarea', rows: 2 }), null, 'span2')),
    h('div', { class: 'sect' }, '画像'),
    fld('あなたの外見（Positive）', inp(p, 'looks', { type: 'textarea', rows: 2, ph: '1boy, short black hair, hoodie' }),
      '「あなたも写る」コマンド（抱きしめる・手をつなぐ・お出かけ など）の画像に加えます。空欄なら加えません'),
    h('div', { class: 'sect' }, 'あなたの行動パターン（画面を閉じているあいだ）'),
    h('label', { class: 'check' }, inp(off, 'enabled', { type: 'checkbox' }), ' 画面を閉じているあいだも、下の流れのとおりに過ごす（オフラインモード）'),
    h('p', { class: 'hint' }, '曜日ごとの1日の流れです。各行動はその時刻から次の行動の時刻まで続きます。時刻は、そこにいる時間です（出かける行動はその時刻に着くように出て、家での行動はその時刻に出先を出て帰ります）。仕事（給料・体力・仕事スキル。うまくいかない・早退・残業も）、買い物（買うものリストの品を買う）、散歩・カフェ（出先での出会いは、気づけないので無難な対応）、家事・研鑽（洗剤・本があるとはかどる）、休む・家で静かに・寝る（体力が戻る）。雨で散歩をやめる、疲れて家事を飛ばす、など予定どおりにいかないこともあります。離れているキャラからメッセージが届くことも。30分未満の離席は対象外。結果は次に開いたとき、時系列でまとめて見られます。'),
    routineEditor(off.days),
  ];
};

/* ---- キャラクター */
// 年齢のくじ: 生活の型 (core/lifetype.py の life.type) が学生なら 18〜24 (19〜21 が多い), ほかは社会人として 22〜34 (20 代半ばが多い).
// 型がまだ無い (保存前の新規) なら, 型のくじの重み (学生 14 / 100) で学生か社会人かを先に引く
const AGE_DICE = { student: [[18, 3], [19, 5], [20, 5], [21, 5], [22, 3], [23, 1], [24, 1]],
  worker: [[22, 3], [23, 4], [24, 5], [25, 5], [26, 5], [27, 5], [28, 4], [29, 4], [30, 3], [31, 2], [32, 2], [33, 1], [34, 1]] };
function ageDice(c) {
  const tid = (c.life || {}).type;
  const kind = tid ? (tid === 'student' ? 'student' : 'worker') : (Math.random() < 0.14 ? 'student' : 'worker');
  const t = AGE_DICE[kind];
  let r = Math.random() * t.reduce((s, x) => s + x[1], 0);
  for (const [a, w] of t) { if ((r -= w) < 0) return a; }
  return t[t.length - 1][0];
}
function ageWithDice(c) {
  const el = inp(c, 'age', { type: 'number' });
  const tid = (c.life || {}).type;
  return h('div', { class: 'row', style: 'flex-wrap:nowrap' }, el,
    h('button', { class: 'btn small ghost', type: 'button', title: tid ? `${tid === 'student' ? '学生' : '社会人'}らしい年齢をくじで入れる（保存で確定）` : '学生か社会人らしい年齢をくじで入れる（保存で確定）',
      onclick: () => { c.age = ageDice(c); el.value = String(c.age); } }, '🎲'));
}
SEC.char = () => {
  const c = SE.char, st = SE.settings;
  // 同じワールドのほかのキャラとの関係 (c から見た向き). 再描画しても編集中の値を保つ
  const hereNow = !c._pid && S.boot.characters.some((x) => x.id === c.id);     // 定義だけ (このワールドにいない人) を編集中なら, 関係は扱わない
  const others = hereNow ? S.boot.characters.filter((x) => x.id !== c.id) : [];
  if (!SE.rels || SE.rels.cid !== c.id || SE.rels.boot !== S.boot) {
    const mine = (S.boot.relations || {})[c.id] || {};
    SE.rels = { cid: c.id, boot: S.boot, map: Object.fromEntries(others.map((o) => [o.id, {
      knows: !!(mine[o.id] || {}).knows, kind: (mine[o.id] || {}).kind || '', affinity: (mine[o.id] || {}).affinity ?? 50 }])) };
  }
  const rels = SE.rels.map;
  const hist = h('div', { class: 'hist' });
  const posEl = inp(c, 'pos', { type: 'textarea', rows: 5, ph: '1girl, solo, long hair, ...' });
  const negEl = inp(c, 'neg', { type: 'textarea', rows: 3 });
  for (const it of c.prompt_history || []) {
    hist.append(h('div', { class: 'hist-item' },
      h('div', {}, h('div', { class: 'muted' }, new Date(it.t * 1000).toLocaleString()),
        h('code', {}, it.pos), it.neg ? h('code', { class: 'neg' }, '\n− ' + it.neg) : null),
      h('div', {}, h('button', { class: 'btn', onclick: () => {
        c.pos = it.pos; c.neg = it.neg; posEl.value = it.pos; negEl.value = it.neg;
        toast('入力欄に復元しました（保存で確定）');
      } }, '復元'))));
  }
  return [
    saveBar('キャラクター', async () => {
      await saveCharData(c);
      if (others.length && hereNow) await api('/api/relations', { id: c.id, relations: rels });
      await reloadAll('char');
    }, h('div', { class: 'row' },
      c._pid ? '' : h('button', { class: 'btn ghost', title: 'このキャラの定義を JSON で保存（データ → キャラクターを読込 で戻せる）', onclick: () => downloadJson(`character_${c.id}.json`, c) }, '書き出す'),
      h('button', { class: 'btn', onclick: newCharacterDialog }, '＋新規'))),
    charHead('char'),
    c._pid ? h('p', { class: 'lead' }, `${c.name}は出先で出会った、まだ登録していない人です（このワールドだけ）。ここで直したものは、出先で会ったときの名前・外見・性格になり、連絡先を交換して登録すると、直した定義のままキャラクターになります。よく会う場所と時間帯は変わりません。`) :
    h('p', { class: 'lead' }, 'キャラクターの定義（名前・外見・性格・服・スケジュールなど）は全ワールド共通で、ここでの変更は全ワールドに反映されます。状態・ログ・あなたとの間柄・キャラ同士の関係はワールドごとです。どこかのワールドに現れている（知り合っている）キャラは削除できません。外見の SD プロンプトは保存のたびに履歴へ残り、いつでも復元できます。あなた自身の情報は「あなた」で設定します。'),
    h('div', { class: 'grid4' },
      fld('名前', inp(c, 'name')),
      fld('年齢（任意）', ageWithDice(c), '🎲 は生活の型（学生 / 社会人）に合う年齢をくじで入れます。18 歳未満を入れると「ポーズを取って」「見せて」と相手からの持ちかけは出ません（空欄は大人として扱う）'),
      fld('誕生日（任意）', inp(c, 'birthday', { ph: '例: 03-14（月-日）' }), '空欄ならキャラごとに決まった日。あなたが知るのは、聞いたとき・相手が話したときだけです'),
      fld('一人称（固定）', inp(c, 'first_person', { ph: `空欄＝プリセット（${(curPersona(c) || {}).first_person || '私'}）` }),
        '空欄なら性格プリセットに従う'),
      fld('あなたの呼び方（固定）', inp(c, 'player_call', { ph: `空欄＝プリセット（${(curPersona(c) || {}).player_call || '{player}'}）` }),
        '{player} = あなたの名前。空欄なら性格プリセットに従う')),
    likesEditor(c),
    fashionEditor(c),
    h('div', { class: 'sect' }, '外見プロンプト'),
    iconRow(c),
    fld('Positive（外見・固有の特徴）', posEl),
    fld('Negative', negEl),
    fld('普段の服装（スケジュールで未指定のとき）', outfitInput(c, 'outfit_default')),
    fld('お出かけ着（散歩などで外に出るとき）', outfitInput(c, 'outfit_outing'), '部屋着やパジャマのまま出かけないよう、外出時はこの服になります（着せ替えで「外に着ていける」服を選んでいればそちら）'),
    h('div', { class: 'sect' }, '性格プリセット（セリフの口調）'),
    personaPicker(c),
    h('div', { class: 'sect' }, '性格・口調の説明（LLM 使用時に参照）'),
    inp(c, 'persona', { type: 'textarea', rows: 3 }),
    h('div', { class: 'sect' }, `${c.name}から見たほかのキャラ（同じワールド内）`),
    others.length ? h('div', {},
      h('p', { class: 'hint' }, '互いに知っている人どうしは、仲しだいで二人で会うことがあり（会ったあと好感度が揺れ、まれに喧嘩も）、好感度（0〜100）は焼きもちなどにも効きます。LLM を使うときは、関係と好感度もセリフ作りに渡ります。向きごとに別なので、相手から見た関係は相手を選んで設定します。'),
      others.map((o) => {
        const r = rels[o.id];
        return h('div', { class: 'grid4 rel-row' },
          h('label', { class: 'fld' }, h('span', { class: 'fl' }, o.name),
            h('span', {}, h('input', { type: 'checkbox', checked: r.knows, onchange: (ev) => { r.knows = ev.target.checked; } }), ' 知っている')),
          fld('関係', inp(r, 'kind', { ph: '友人・姉妹・同僚など' })),
          fld('好感度', inp(r, 'affinity', { type: 'number' })));
      })) : h('p', { class: 'hint' }, hereNow ? 'このワールドにはほかのキャラがいません（＋新規で増やせます）。' : 'このキャラはこのワールドにはいないので、関係はこのワールドに出てから設定できます。'),
    othersSection(),
    h('div', { class: 'sect' }, `プロンプト履歴（${(c.prompt_history || []).length}）`),
    hist,
  ];
};

// 顔だけのアイコン (トーク・関係性の顔). 一度だけ作って定義に固定. 作り直しは外見を変えたあとなどに
function iconRow(c) {
  const face = h('div', { class: 'who-face' });
  const hint = h('span', { class: 'hint' });
  const btn = h('button', { class: 'btn' });
  const show = () => {
    if (c.icon) { face.style.backgroundImage = `url("${imgUrl(c.icon)}")`; face.textContent = ''; } else face.textContent = (c.name || '?').slice(0, 1);
    hint.textContent = c.icon ? '顔のアイコン（トーク・関係性に出ます）' : 'まだ顔のアイコンがありません（それまではいちばん新しい画像を使います）';
    btn.textContent = c.icon ? '作り直す' : '作る';
  };
  // できたらこの欄の顔を入れ替え, 画面の顔 (トーク・関係性) も読み直す
  const watch = (jid) => {
    const tick = async () => {
      const j = await api('/api/job?id=' + jid).catch(() => null);
      if (j && j.status === 'done') { c.icon = j.image; show(); toast(`${c.name || ''}の顔のアイコンができました`, 'ok'); refresh(); return; }
      if (j && ['error', 'cancelled', 'unknown'].includes(j.status)) { if (j.error) toast('顔のアイコン: ' + j.error, 'err'); return; }
      setTimeout(tick, 1500);
    };
    setTimeout(tick, 1500);
  };
  btn.onclick = async () => {
    try {
      const r = c._pid ? await api('/api/person/icon', { id: c._pid }) : await api('/api/character/icon', { id: c.id });
      toast('顔のアイコンを作っています（保存済みの外見で。できたら入れ替わります）', 'ok');
      if (r && r.job) watch(r.job);
    } catch (e) { toast(e.message, 'err'); }
  };
  show();
  return h('div', { class: 'row', style: 'align-items:center;gap:10px;margin:6px 0' }, face, hint, btn);
}

// キャラの追加: このワールドに現れるか・あなたとの間柄を確かめる (同居はいきなりは選べない)
function newCharacterDialog() {
  const v = { name: '', pos: '1girl, solo', persona_id: '', stage: 'contact' };
  const dlg = h('dialog', { class: 'modal', style: 'width:min(600px,94vw);height:auto;overflow:auto' });
  const close = () => { dlg.close(); dlg.remove(); };
  dlg.append(h('div', { class: 'modal-body', style: 'padding:16px;max-width:560px' },
    h('h3', {}, 'キャラクターを追加'),
    fld('名前', inp(v, 'name', { ph: '例: みお' })),
    fld('性格プリセット', inp(v, 'persona_id', { type: 'select', options: [['', 'なし（共通のセリフ）'], ...(S.boot.personas || []).map((p) => [p.id, p.name])] })),
    fld('外見プロンプト', inp(v, 'pos', { type: 'textarea', rows: 3 }), '「現れない」を選ぶと、出会うまでこのワールドでは編集できないので、ここで決めておきます'),
    fld('このワールドでの、あなたとの間柄', inp(v, 'stage', { type: 'select', options: [
      ['contact', '📱 連絡先を知っている'], ['known', '👤 知り合い（顔は知っているが、連絡先は知らない）'],
      ['absent', '— このワールドには現れない（偶然の出会いを待つ）'], ['random', '🎲 くじで決める']] }),
      'どれを選んでも登録キャラになり、ほかのワールドでは出会いや新しいワールドの顔ぶれの候補になります。同居はいきなりは選べません（仲を深めて「一緒に住まない？」を）。スケジュールは今のキャラから複製します'),
    h('div', { class: 'row', style: 'justify-content:flex-end;margin-top:12px' },
      h('button', { class: 'btn', onclick: close }, 'やめる'),
      h('button', { class: 'btn primary', onclick: async () => {
        if (!v.name.trim()) { toast('名前を入れてください', 'err'); return; }
        try {
          const r = await api('/api/character/new', v);
          const st = r.character._stage;
          const label = { absent: 'このワールドには現れない（偶然の出会いを待つ）', known: '👤 知り合い', contact: '📱 連絡先を知っている' }[st];
          S.current = null; await reloadAll('char');
          dlg.replaceChildren(h('div', { class: 'modal-body', style: 'padding:16px;max-width:560px' },
            h('h3', {}, `${r.character.name}を${st === 'absent' ? '登録しました' : '追加しました'}`),
            h('p', {}, `${v.stage === 'random' ? '🎲 くじの結果: ' : '間柄: '}${label}`),
            st === 'absent' ? h('p', { class: 'hint' }, 'このワールドのキャラ一覧には出ません。出先で偶然会えば、段階的に知り合えます（会えないことも）。この画面の下の「キャラクターの定義（全ワールド共通）」で、確認・編集・このワールドに出すことができます。') : '',
            h('div', { class: 'row', style: 'justify-content:flex-end;margin-top:12px' }, h('button', { class: 'btn primary', onclick: close }, '閉じる'))));
        } catch (e) { toast(e.message, 'err'); }
      } }, '追加'))));
  document.body.append(dlg);
  dlg.showModal();
}

// まだこのワールドに現れていない登録キャラ: 確認・編集・このワールドに出す・削除
// このワールドにはまだ現れていないキャラの定義: 確認・編集・このワールドに出す・削除 (どこにも現れていない定義だけ)
// 全員の定義. サーバーが古く defs が無いときは, このワールドの人とそれ以外から組み立てる
function allDefs() {
  if (S.boot.defs) return S.boot.defs;
  return [...(S.boot.characters || []).map((x) => ({ ...x, here: true, worlds: [], origin: '' })),
    ...(S.boot.others || []).map((x) => ({ ...x, here: false, worlds: x._worlds || [], origin: '' }))];
}
// キャラクターの定義 (全ワールド共通. どのワールドから見ても同じ一覧): このワールドにいるか・どこに現れているか・どこから来たか
const STAGE_JA = { known: '知り合い', contact: '連絡先', visit: '家に行ける仲', live: '同居' };
function othersSection() {
  const list = allDefs();
  const pname2 = (id) => ((S.boot.personas || []).find((p) => p.id === id) || {}).name || '性格なし';
  return h('div', {},
    h('div', { class: 'sect' }, `キャラクターの定義（全ワールド共通・${list.length}人）`),
    h('p', { class: 'hint' }, 'どのワールドから見ても同じ一覧です。「どこから来たか」で、いつ・どこで作った（出会って登録した）人かが分かります。このワールドにいない人は、出先で偶然会えば段階的に知り合えるほか、ここから知り合い・連絡先として出すこともできます。削除は、どのワールドにも現れていない定義だけです。'),
    list.map((c) => h('div', { class: 'row reg-row' + (c.id === (SE.char || {}).id ? ' on' : '') },
      h('div', { style: 'flex:1;min-width:12em' },
        h('b', {}, c.name), h('span', { class: 'muted small' }, `　${pname2(c.persona_id)}`),
        h('div', { class: 'small' }, c.here ? `このワールド: ${STAGE_JA[c.stage] || ''}` : 'このワールドにはいない',
          h('span', { class: 'muted' }, c.worlds.length ? `　（現れているワールド: ${c.worlds.join('、')}）` : '　（どのワールドにもまだ現れていない）')),
        h('div', { class: 'muted small' }, `どこから来たか: ${c.origin}`)),
      h('button', { class: 'btn small', onclick: () => editDefinition(c.id) }, '編集'),
      c.here ? '' : h('button', { class: 'btn small', title: 'このワールドに知り合い（連絡先は知らない）として出す', onclick: () => placeOther(c, 'known') }, '👤 知り合いとして出す'),
      c.here ? '' : h('button', { class: 'btn small', title: 'このワールドに連絡先を知っている人として出す', onclick: () => placeOther(c, 'contact') }, '📱 連絡先として出す'),
      h('button', { class: 'btn small danger', disabled: c.worlds.length > 0, why: c.worlds.length ? 'どこかのワールドに現れている（知り合っている）ので削除できません。編集はできます' : '',
        title: c.worlds.length ? 'どこかのワールドに現れている（知り合っている）ので削除できません。編集はできます' : '定義を消す（全ワールドに波及）',
        onclick: async () => {
          if (!confirm(`「${c.name}」の定義を消しますか？（どのワールドの出会いの候補からも外れます）`)) return;
          try { await api('/api/character/delete', { id: c.id }); await reloadAll('char'); } catch (e) { toast(e.message, 'err'); }
        } }, '削除'))),
    peopleSection());
}
// 出先で出会った, まだ登録していない人 (このワールドの people.json). 定義と同じ画面で直せる. 他ワールドの定義の人は定義の側を開く
function peopleSection() {
  const ppl = S.boot.people || [];
  const pname2 = (id) => ((S.boot.personas || []).find((p) => p.id === id) || {}).name || '性格なし';
  const st = S.boot.settings || {};
  const fmt = (t) => t ? new Date(t * 1000).toLocaleDateString() : '';
  return h('div', {},
    h('div', { class: 'sect' }, `出会った人（未登録・このワールド・${ppl.length}人）`),
    h('p', { class: 'hint' }, '出先で出会って、まだ連絡先を交換していない人です。名前・外見・性格・服・暮らし方を、上のキャラクターと同じ画面で直せます（よく会う場所と時間帯は変わりません）。ほかのワールドで登録した人は、キャラクターの定義の側を直します。'),
    ppl.length ? ppl.map((x) => h('div', { class: 'row reg-row' + ((SE.char || {})._pid === x.pid ? ' on' : '') },
      h('div', { style: 'flex:1;min-width:12em' },
        h('b', {}, x.name), h('span', { class: 'muted small' }, `　${pname2(x.persona_id)}`),
        h('div', { class: 'small' }, `${x.stage}（会った回数 ${x.meets}）`, h('span', { class: 'muted' }, x.first ? `　初めて会った日: ${fmt(x.first)}` : '')),
        h('div', { class: 'muted small' }, x.def ? 'ほかのワールドで登録した人（定義の側を直します）' : `よく会う所: ${x.haunts.join('、') || '—'}`)),
      h('button', { class: 'btn small', onclick: () => editDefinition(x.def || 'p:' + x.pid) }, '編集')))
      : h('p', { class: 'hint' }, 'まだいません。'),
    h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: st.unique_random_persona !== false, onchange: async (ev) => {
      try { await api('/api/settings', { settings: { unique_random_persona: ev.target.checked } }); S.boot.settings.unique_random_persona = ev.target.checked; if (SE.settings) SE.settings.unique_random_persona = ev.target.checked; toast('保存しました', 'ok'); }
      catch (e) { ev.target.checked = !ev.target.checked; toast(e.message, 'err'); }
    } }), ' 出会いで新しく作る人には、すでにいる性格を使わない'),
    h('p', { class: 'hint' }, 'キャラクターの定義と、このワールドで出会ったまだ登録していない人の性格を避けて、新しい人の性格をくじで選びます。全部の性格がすでにいるときだけ、重なります。すでにいる人は変わりません。'));
}
// 定義を編集する (このワールドにいない人も). いる人ならそのキャラを選ぶ
async function editDefinition(id) {
  S.editCid = id;
  try {
    SE.char = clone((await api(charUrl(id))).character); SE.rels = null;
    showSection(CHAR_SECS.some(([x]) => x === SE.sec) ? SE.sec : 'char');
  }
  catch (e) { toast(e.message, 'err'); }
}
async function placeOther(c, stage) {
  try { await api('/api/character/place', { id: c.id, stage }); toast(`${c.name}をこのワールドに出しました`, 'ok'); await reloadAll('char'); }
  catch (e) { toast(e.message, 'err'); }
}

// 好き・苦手 (プレゼントの反応に効く). 触らなければ性格プリセットの既定に従う
function likesEditor(c) {
  const tags = (S.boot.catalog || {}).tags || {};
  const def = (S.boot.persona_likes || {})[c.persona_id] || [[], []];
  const cur = (k, i) => (c[k] !== undefined && c[k] !== null ? c[k] : def[i]);
  const row = (k, i, label) => h('div', { class: 'fld' }, h('span', { class: 'fl' }, label),
    h('div', { class: 'row', style: 'flex-wrap:wrap;gap:4px 10px' }, Object.entries(tags).map(([t, l]) => h('label', { class: 'check' },
      h('input', { type: 'checkbox', checked: cur(k, i).includes(t), onchange: (ev) => {
        const v = new Set(cur(k, i)); if (ev.target.checked) v.add(t); else v.delete(t); c[k] = [...v];
      } }), l))));
  return h('div', {},
    h('div', { class: 'sect' }, '好き・苦手（プレゼントの反応）'),
    row('likes', 0, '好きなもの'), row('dislikes', 1, '苦手なもの'),
    h('div', { class: 'row' }, h('span', { class: 'hint' }, c.likes == null && c.dislikes == null ? '性格プリセットの既定に従っています' : '自分で決めた好み'),
      h('button', { class: 'btn small', onclick: () => { c.likes = null; c.dislikes = null; showSection('char'); } }, '性格プリセットの既定に戻す')));
}

// 服の好み (S36): 系統・好きな色・苦手な色・種類の好き嫌い・部位のこだわり. 遊ぶ画面には出さない (ここで作る・直すだけ)
function fashionEditor(c) {
  const O = S.boot.outfits || {};
  const box = h('div', { class: 'fashion-edit' });
  const draw = () => {
    const f = c.fashion;
    if (!f) { box.replaceChildren(h('p', { class: 'hint' }, '保存すると、性格・年齢・暮らしから決まります（そのあとここで直せます）')); return; }
    f.styles = f.styles || []; f.colors = f.colors || []; f.bad_colors = f.bad_colors || []; f.types = f.types || {}; f.fuss = f.fuss || {};
    const dots = (k, max, other) => h('span', { class: 'color-dots' }, Object.keys(O.colors || {}).map((col) => h('button', {
      type: 'button', class: 'swatch' + (f[k].includes(col) ? ' on' : ' off'), style: `background:${colorHex(col)}`, title: colorName(col), 'aria-label': colorName(col),
      onclick: () => {
        if (f[k].includes(col)) f[k] = f[k].filter((x) => x !== col);
        else { f[k] = f[k].concat([col]).slice(-max); f[other] = f[other].filter((x) => x !== col); }
        draw();
      } })), h('span', { class: 'small color-name' }, f[k].map(colorName).join('・') || 'なし'));
    const sel = (obj, key, opts, def) => h('select', { onchange: (ev) => {
      const v = Number(ev.target.value);
      if (v === def) delete obj[key]; else obj[key] = v;
    } }, opts.map(([v, l]) => h('option', { value: String(v), selected: (obj[key] === undefined ? def : obj[key]) === v }, l)));
    box.replaceChildren(
      h('div', { class: 'fld' }, h('span', { class: 'fl' }, '系統（2 つまで）'),
        h('div', { class: 'row', style: 'flex-wrap:wrap;gap:4px 10px' }, Object.entries(O.styles || {}).map(([k, l]) => h('label', { class: 'check' },
          h('input', { type: 'checkbox', checked: f.styles.includes(k), onchange: (ev) => {
            f.styles = ev.target.checked ? f.styles.concat([k]).slice(-2) : f.styles.filter((x) => x !== k); draw();
          } }), l)))),
      h('div', { class: 'fld' }, h('span', { class: 'fl' }, '好きな色（3 つまで）'), dots('colors', 3, 'bad_colors')),
      h('div', { class: 'fld' }, h('span', { class: 'fl' }, '苦手な色（2 つまで）'), dots('bad_colors', 2, 'colors')),
      h('div', { class: 'grid4 fashion-types' }, Object.entries(O.types || {}).map(([k, l]) => fld(l, sel(f.types, k, [[1, '好き'], [0, 'ふつう'], [-1, '苦手']], 0)))),
      h('div', { class: 'grid4 fashion-fuss' }, Object.entries(O.fuss || {}).map(([k, l]) => fld(l + 'へのこだわり', sel(f.fuss, k, [[2, 'こだわる'], [1, 'ふつう'], [0, 'どうでもいい']], 1)))));
  };
  draw();
  return h('div', {},
    h('div', { class: 'sect' }, '服の好み（自分で買う・選ぶ服と、贈られた服の受け取り方）'),
    h('p', { class: 'hint' }, '好みは確率で効くだけで、合う服を贈っても必ず喜ぶわけではありません。こだわる部位は好みで反応がぶれやすく、どうでもいい部位は何でも受け取りますが喜びも小さめです。遊ぶ画面には出ません'),
    box);
}

const curPersona = (c) => (S.boot.personas || []).find((p) => p.id === c.persona_id);

function personaPicker(c) {
  const ps = S.boot.personas || [];
  const cur = ps.find((p) => p.id === c.persona_id);
  return h('div', { class: 'grid2' },
    fld('プリセット', h('select', {
      value: c.persona_id || '',
      onchange: (ev) => {
        const p = ps.find((x) => x.id === ev.target.value);
        c.persona_id = ev.target.value || '';
        // 一人称・呼び方は固定していなければ自動でプリセットに従うので, ここでは性格の説明だけ合わせる
        if (p && (!c.persona || confirm(`「${p.name}」の性格の説明（LLM 用）もプリセットに合わせますか？`))) {
          c.persona = p.persona;
        }
        showSection('char');
      },
    }, h('option', { value: '' }, 'なし（共通のセリフ）'), ps.map((p) => h('option', { value: p.id }, p.name)))),
    h('div', { class: 'fld' }, h('span', { class: 'fl' }, '説明'),
      h('div', { class: 'hint', style: 'font-size:12.5px' }, cur ? cur.desc : 'コマンドやミニゲームに書かれた共通のセリフをそのまま使います'),
      cur && cur.traits && cur.traits.desc ? h('div', { class: 'hint', style: 'font-size:12.5px' }, '傾向: ' + cur.traits.desc) : '',
      cur ? h('button', { class: 'btn ghost', style: 'align-self:flex-start', onclick: () => { SE.personaSel = cur.id; showSection('personas'); } }, 'セリフ集を見る・編集') : ''));
}

/* ---- 性格プリセット (セリフ集) */
SEC.personas = () => {
  const ps = S.boot.personas || [];
  const box = h('div');
  if (!ps.some((p) => p.id === SE.personaSel)) SE.personaSel = (ps[0] || {}).id;      // キャラの選択とは別. 前に開いた性格のまま
  const pick = h('select', { onchange: (ev) => { SE.personaSel = ev.target.value; SE.personaData = null; showSection('personas'); } },
    ps.map((p) => h('option', { value: p.id }, p.name + (p._custom ? '（編集済み）' : ''))));
  pick.value = SE.personaSel || '';
  const load = async () => {
    const id = pick.value;
    if (!id) { box.replaceChildren(h('p', { class: 'muted' }, '性格プリセットがありません')); return; }
    if (!SE.personaData || SE.personaData.persona.id !== id) SE.personaData = await api('/api/persona?id=' + encodeURIComponent(id));
    const { persona: p, keys } = SE.personaData;
    p.lines = p.lines || {};
    const list = h('div');
    const search = h('input', { type: 'search', class: 'search-box sec-q', placeholder: '🔍 キー・場面・セリフで探す（例: hug, 野球拳, 断る）' });
    const draw = () => {
      const q = search.value.trim().toLowerCase();
      const rows = Object.entries(keys).filter(([k, v]) => !q || (k + v.scene + v.text + (p.lines[k] || []).join('')).toLowerCase().includes(q));
      list.replaceChildren(h('div', { class: 'muted small', style: 'margin:6px 0' }, `${rows.length} / ${Object.keys(keys).length} 場面（未記入 ${Object.keys(keys).filter((k) => !(p.lines[k] || []).length).length}）`),
        ...rows.slice(0, 150).map(([k, v]) => h('div', { class: 'card pl-row' },
          h('div', { class: 'card-head' }, h('b', {}, v.scene), h('code', { class: 'muted small' }, k), v.when ? h('span', { class: 'muted small' }, '条件: ' + v.when) : ''),
          h('div', { class: 'hint' }, '共通: ' + v.text),
          h('textarea', { rows: Math.max(1, (p.lines[k] || []).length), placeholder: '（空欄なら共通のセリフ）1行に1通り',
            value: (p.lines[k] || []).join('\n'),
            oninput: (ev) => { p.lines[k] = ev.target.value.split('\n').map((s) => s.trim()).filter(Boolean); } }))),
        rows.length > 150 ? h('p', { class: 'muted small' }, '多いので先頭150件だけ表示しています。絞り込んでください。') : '');
    };
    search.addEventListener('input', draw);
    draw();
    box.replaceChildren(
      h('div', { class: 'grid2' },
        fld('名前', inp(p, 'name')), fld('あなたの呼び方', inp(p, 'player_call'), '{player} = あなたの名前'),
        fld('一人称', inp(p, 'first_person')), fld('一人称（言いよどみ）', inp(p, 'first_person_stutter', { ph: '例: わ、私（無ければ空欄）' })),
        fld('説明（一覧に出る一行）', inp(p, 'desc'), null, 'spanall'),
        fld('性格・口調の説明（LLM 用）', inp(p, 'persona', { type: 'textarea', rows: 3 }), null, 'spanall'),
        fld('傾向（パラメータの動き方）', inp(p, 'traits', { type: 'textarea', rows: 4, fmt: (v) => JSON.stringify(v || {}, null, 0),
          parse: (x) => (x.trim() ? JSON.parse(x) : {}) }),
          'rate 基本変化の倍率 / drift 自然回帰の目標の加算 / drift_speed 戻る速さの倍率 / gain うれしい方向・hurt つらい方向の変化の倍率（パラメータ id ごと）/ approach 話しかけてくる多さ / absence 黙って離れられたときの堪え方 / jealousy ほかの人との仲に気づいたときの嫉妬の強さ / caution 段階の提案への慎重さ（ready に加算）/ gift 贈り物の効き目の倍率 / money お金・高価な物の受け止め方（money_feel に加算）/ neat きれい好き（-10〜10。家の散らかりを気にする・片付いていると好印象を持ちやすい）/ manners マナー重視（-10〜10。家の中で靴を頼まれたときに嫌がる・気兼ねする）/ carer 世話焼き（0〜1。散らかっていると片付けを手伝い出す） / punctual 時間を守る（0〜1。低いほど約束に遅れたり来なかったりする）/ repay お礼の律儀さ（0.3〜1.6。手伝ってもらったお礼をお金で返そうとする傾向。近い仲では 1 以下ならまずお金にしない）/ greed 強欲度（0〜1。手伝ってあげたときに見返りを求める傾向。懐が寂しいと強まり、近い仲・献身的なら弱まる）/ savings 最初の貯金の傾向（倍率。10 万円に掛けて、人それぞれ大きく揺らす）/ reply 返信の早さ（0.4〜1.6。話しかけてくる多さとは別。早いほど、たまたまスマホを手にしていてすぐ返すことが多く、待ちも短い）/ reply_spread 返す間隔のばらつき（既定 0.9。大きいほど、たまに何時間も空く）',
          'spanall')),
      h('div', { class: 'sect' }, 'セリフ'),
      h('p', { class: 'hint' }, '各場面のセリフを1行に1通り書くと、その中からランダムに選ばれます。空欄の場面は共通のセリフになります。一人称は {fp}（言いよどみは {fp_st}）、あなたを呼ぶところは {call} と書くと、キャラクターの設定で固定した一人称・呼び方にも対応します。その他の置換文字は共通のセリフと同じものが使えます。'),
      search, list);
  };
  load().catch((e) => box.replaceChildren(h('p', { class: 'result err' }, e.message)));
  const cur = ps.find((p) => p.id === pick.value) || {};
  return [
    saveBar('性格・セリフ集', async () => {
      if (!SE.personaData) return;
      const r = await api('/api/persona/save', { persona: SE.personaData.persona });
      SE.personaData.persona = r.persona;
      await reloadAll('personas');
    }, h('div', { class: 'row' }, pick,
      h('button', { class: 'btn', onclick: async () => {
        if (!SE.personaData) return;
        const id = prompt('新しい性格の id（英数字）', SE.personaData.persona.id + '_custom');
        if (!id) return;
        const np = clone(SE.personaData.persona);
        np.id = id; np.name = np.name + '（コピー）';
        try { await api('/api/persona/save', { persona: np }); SE.personaSel = id; SE.personaData = null; await reloadAll('personas'); } catch (e) { toast(e.message, 'err'); }
      } }, '複製'),
      cur._custom ? h('button', { class: 'btn danger', onclick: async () => {
        if (!confirm('編集内容を捨てて、既定の内容に戻しますか？（既定の無い自作の性格は削除されます）')) return;
        await api('/api/persona/reset', { id: cur.id }); SE.personaData = null; await reloadAll('personas');
      } }, '既定に戻す') : '')),
    h('p', { class: 'lead' }, '性格ごとのセリフ集です。キャラクターの設定で選んだ性格のセリフが、コマンドの反応やミニゲームで使われます。条件・効果・画像プロンプトはコマンドやミニゲームの設定のままなので、口調だけが変わります。'),
    box,
  ];
};

/* ---- スケジュール */
function sceneFields(e, opts = {}) {
  return h('div', { class: 'grid4' },
    opts.days ? fld('曜日', inp(e, 'days', { type: 'select', options: [['all', '毎日'], ['weekday', '平日'], ['weekend', '土日'], ['mon', '月'], ['tue', '火'], ['wed', '水'], ['thu', '木'], ['fri', '金'], ['sat', '土'], ['sun', '日']] })) : null,
    opts.days ? fld('開始', inp(e, 'from', { ph: '07:00' })) : null,
    opts.days ? fld('終了', inp(e, 'to', { ph: '08:00' })) : null,
    opts.minutes ? fld('継続（分）', inp(e, 'minutes', { type: 'number' })) : null,
    fld('表示名', inp(e, 'label', { ph: '朝ごはん' })),
    fld('activity id', inp(e, 'activity', { ph: 'breakfast' }), null),
    fld('場所', inp(e, 'location', { ph: 'ダイニング' })),
    opts.days ? fld('勤め先（行き先）', inp(e, 'workplace', { type: 'select', options: [['', 'なし'],
      ...Object.entries((S.view && S.view.outdoor && S.view.outdoor.places) || {}).map(([id, p]) => [id, p.label || id])] }),
      'この時間にあなたがこの行き先へ行くと、店員として働いているのに出会います（予定を知るきっかけになります）') : null,
    h('div', { class: 'fld' }, h('span', { class: 'fl' }, '状態'),
      h('div', { class: 'row' }, chk(e, 'away', '外出'), chk(e, 'asleep', '睡眠'), chk(e, 'busy', '手が離せない'),
        h('label', { class: 'check', title: 'あなたと一緒のお出かけ。お出かけ着になり、「家に帰る」が出る' },
          h('input', { type: 'checkbox', checked: !!e.outing, onchange: (ev) => { e.outing = ev.target.checked; } }), '一緒にお出かけ'),
        h('label', { class: 'check', title: '着せ替えより、この場面の服装を優先する（未指定なら睡眠中のみ固定）' },
          h('input', { type: 'checkbox', checked: e.fixed_outfit ?? !!e.asleep, onchange: (ev) => { e.fixed_outfit = ev.target.checked; } }), '服装固定'))),
    fld('服装（空欄=継続）', inp(e, 'outfit'), null, 'span2'),
    fld('毎時の効果', inp(e, 'effects', { fmt: fmtEff, parse: parseEff, ph: 'satiety:+60' }), null, 'span2'),
    fld('Positive（場面）', inp(e, 'pos', { type: 'textarea', rows: 2 }), null, 'span2'),
    fld('Negative', inp(e, 'neg', { type: 'textarea', rows: 2 }), null, 'span2'),
  );
}
SEC.schedule = () => {
  const c = SE.char;
  if (!SE.schedOk) {      // 遊んでいる画面では相手の予定は分からないもの. 作る人の画面なので, 開く前に一言
    return [h('div', { class: 'sbar' }, h('h3', {}, `${c.name}の生活スケジュール`)), charHead('schedule'), h('div', { class: 'card' },
      h('p', {}, '⚠ ここは作る人のための画面です。遊ぶときに見ると、相手の予定が分かってしまいます。'),
      h('p', { class: 'muted small' }, '遊んでいるあいだの相手の予定は、話のついで・人づて・職場で見かける・メッセージなどで、少しずつ関係性の画面（上の 👥）に分かっていきます。'),
      h('button', { class: 'btn', onclick: () => { SE.schedOk = true; showSection('schedule'); } }, '分かったうえで開く'))];
  }
  c.schedule = c.schedule || [];
  c.default_activity = c.default_activity || {};
  const list = h('div');
  const draw = () => {
    list.replaceChildren(...c.schedule.map((e, i) => h('div', { class: 'card' },
      h('div', { class: 'card-head' }, h('b', {}, `${i + 1}. ${e.from || '?'}〜${e.to || '?'}  ${e.label || ''}`),
        h('span', { class: 'muted small' }, { all: '毎日', weekday: '平日', weekend: '土日' }[e.days] || e.days),
        h('div', { class: 'spacer' }),
        h('button', { class: 'btn ghost', title: '上へ', onclick: () => { moveIn(c.schedule, i, -1); draw(); } }, '↑'),
        h('button', { class: 'btn ghost', title: '下へ', onclick: () => { moveIn(c.schedule, i, 1); draw(); } }, '↓'),
        h('button', { class: 'btn ghost danger', onclick: () => { c.schedule.splice(i, 1); draw(); } }, '削除')),
      sceneFields(e, { days: true }))));
  };
  draw();
  return [
    saveBar(`${c.name}の生活スケジュール`, async () => { await saveCharData(c); await reloadAll(); }),
    charHead('schedule'),
    c.schedule.some((e) => e.asleep) ? '' : h('p', { class: 'hint' }, '⚠ 睡眠（状態の「睡眠」）の予定がありません。このままだと 1:00〜7:00 は寝ていることにします（予定が一致しない時間だけ）。'),
    h('p', { class: 'lead' }, '実際の時刻に合わせて、上から順に最初に一致した予定が「いまの場面」になります。どれにも一致しなければ「普段」が使われます。日をまたぐ予定（22:00〜02:00 など）も書けます。毎時の効果は滞在 1 時間あたりのパラメータ変化です。'),
    paramKeysHint(),
    h('div', { class: 'sect' }, '普段（予定のない時間）'),
    h('div', { class: 'card' }, sceneFields(c.default_activity)),
    h('div', { class: 'sect' }, '予定'),
    list,
    h('button', { class: 'btn', onclick: () => { c.schedule.push({ days: 'all', from: '10:00', to: '11:00', activity: 'new', label: '新しい予定', location: '', pos: '', neg: '', effects: {} }); draw(); } }, '＋予定を追加'),
  ];
};

/* ---- 着せ替え (その人の持っている服) */
const boldMark = (b) => (b ? ' ' + '🔥'.repeat(b) : '');
const OWNED_FROM = { default: '最初から', player: 'あなたが贈った', self: '自分で買った' };
const OWNED_WHY = { need: '（寒さ・暑さに合わせて）', want: '（欲しくて）' };      // 本人が買った理由 (F37)
SEC.wardrobe = () => {
  const c = SE.char;
  const all = ((S.boot.outfits || {}).items) || [];
  c.clothes = c.clothes || [];
  c.dress_reset_on_sleep = c.dress_reset_on_sleep !== false;
  const list = h('div');
  const owns = (o) => c.clothes.some((x) => x.id === o.id);
  const draw = () => {               // 服の棚で選んだ 1 着のカードだけ出す (S37)
    list.replaceChildren(closet('cw:' + c.id, all, { owned: owns, redraw: draw, detail: (o) => cardOf(o),
      sub: (o) => (owns(o) && (o.pos || '').includes('{color}') ? `${c.clothes.filter((x) => x.id === o.id).length}色` : '') }));
  };
  const cardOf = (o) => {
      if ((o.pos || '').includes('{color}')) {        // 色違いの部品 (S30): 持っている色を選ぶ (同じ部品の別の色も持てる)
        const cs = (o.colors && o.colors.length) ? o.colors : Object.keys((S.boot.outfits || {}).colors || {});
        const owns = c.clothes.filter((x) => x.id === o.id);
        return h('div', { class: 'card' + (owns.length ? '' : ' off') },
          h('div', { class: 'card-head', style: 'flex-wrap:wrap' }, h('b', {}, `${o.icon || '👕'} ${o.name}${boldMark(o.bold)}`),
            h('span', { class: 'muted small' }, slotName(o.slot))),
          h('div', { class: 'row', style: 'flex-wrap:wrap;gap:2px 10px' }, cs.map((k) => {
            const x = owns.find((y) => y.color === k);
            return h('label', { class: 'check small' }, h('input', { type: 'checkbox', checked: !!x, onchange: (ev) => {
              if (ev.target.checked) c.clothes.push({ id: o.id, color: k, from: 'default', t: Date.now() / 1000 });
              else c.clothes = c.clothes.filter((y) => !(y.id === o.id && y.color === k));
              draw();
            } }), swatch(k), ' ' + colorName(k) + (x && x.from !== 'default' ? `（${OWNED_FROM[x.from] || ''}）` : ''));
          })));
      }
      const own = c.clothes.find((x) => x.id === o.id);
      return h('div', { class: 'card' + (own ? '' : ' off') },
        h('div', { class: 'card-head', style: 'flex-wrap:wrap' },
          h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: !!own, onchange: (ev) => {
            if (ev.target.checked) c.clothes.push({ id: o.id, from: 'default', t: Date.now() / 1000 });
            else c.clothes = c.clothes.filter((x) => x.id !== o.id);
            draw();
          } }), ` ${o.icon || '👕'} ${o.name}${boldMark(o.bold)}`),
          h('span', { class: 'muted small' }, o.slot && o.slot !== 'set' ? slotName(o.slot) : (S.boot.outfits.kinds || {})[o.kind] || ''),
          own ? h('span', { class: 'muted small' }, OWNED_FROM[own.from] || '') : ''),
        own ? h('details', {}, h('summary', { class: 'muted small' }, `${c.name}用にプロンプトを上書き（体型などで見え方を変えたいときだけ）`),
          h('div', { class: 'grid4' },
            fld('Positive（空欄なら一覧のまま）', inp(own, 'pos', { type: 'textarea', rows: 2, ph: o.pos }), null, 'span2'),
            fld('Negative', inp(own, 'neg', { type: 'textarea', rows: 2, ph: o.neg }), null, 'span2'))) : '');
  };
  draw();
  return [
    saveBar(`${c.name}の着せ替え`, async () => { await saveCharData(c); await reloadAll('wardrobe'); }),
    charHead('wardrobe'),
    h('p', { class: 'lead' }, `${c.name}が持っている服です。「お願い」タブの着替えには、持っている服だけが並びます（アウターは並ばず、出かけるときに本人が羽織ります）。服そのもの（名前・プロンプト・大胆さ・季節など）は「服の一覧」で全員共通に編集します。持っている服は、あなたが店で買って贈る（受け取るかは大胆さ・仲・好みしだい）か、本人が自分で買うことでも増えます。頼まれていないときは、本人が気分・季節・天気で普段着や外出の服を選ぶこともあります。`),
    h('div', { class: 'row', style: 'margin-bottom:10px' }, chk(c, 'dress_reset_on_sleep', '寝たらスケジュール通りの服に戻す')),
    list,
  ];
};

/* ---- 服の一覧 (全体で 1 つ) */
// 売る色を色の丸で切り替える (S35). colors が空 = 全色
function sellColors(o) {
  const all = Object.keys((S.boot.outfits || {}).colors || {});
  const box = h('span', { class: 'color-dots' });
  const draw = () => {
    const on = (o.colors && o.colors.length) ? o.colors : all;
    box.replaceChildren(...all.map((k) => h('button', { type: 'button', class: 'swatch' + (on.includes(k) ? ' on' : ' off'), style: `background:${colorHex(k)}`,
      title: colorName(k), 'aria-label': colorName(k), onclick: () => {
        const nx = on.includes(k) ? on.filter((x) => x !== k) : all.filter((x) => x === k || on.includes(x));
        o.colors = nx.length === all.length ? [] : nx;
        draw();
      } })), h('span', { class: 'small color-name' }, (o.colors && o.colors.length) ? `${o.colors.length} 色` : '全色'));
  };
  draw();
  return box;
}
SEC.outfits = () => {
  const O = S.boot.outfits || { items: [], kinds: {}, seasons: {}, bold: [] };
  const items = SE.outfits = SE.outfits || clone(O.items);
  const st = SE.settings;
  st.images = st.images || {};
  const list = h('div');
  const sampleBox = (o) => {
    const im = h('div', { class: 'who-face', style: 'width:96px;height:128px;border-radius:8px' + (o.sample ? ';cursor:zoom-in' : ''),
      title: o.sample ? '押すと大きく表示' : '', onclick: () => { if (o.sample) openSampleLightbox(o); } });
    if (o.sample) im.style.backgroundImage = `url("${imgUrl(o.sample)}")`; else im.textContent = o.icon || '👕';
    return h('div', { class: 'row', style: 'align-items:center;gap:10px;flex-wrap:wrap' }, im,
      h('button', { class: 'btn', onclick: async () => {
        try {
          const r = await api('/api/outfit/sample', { id: o.id });
          toast('サンプル画像を作っています（保存済みの服装で）', 'ok');
          watchSample(r.job, o);
        } catch (e) { toast(e.message, 'err'); }
      } }, o.sample ? 'サンプル画像を作り直す' : 'サンプル画像を作る'));
  };
  // 系統・種類のタグ (S36. 本人の好みと照らす)
  const tagRow = (o, dict) => h('div', { class: 'row', style: 'flex-wrap:wrap;gap:4px 10px' }, Object.entries(dict || {}).map(([k, l]) => h('label', { class: 'check' },
    h('input', { type: 'checkbox', checked: (o.tags || []).includes(k), onchange: (ev) => {
      o.tags = (o.tags || []).filter((x) => x !== k).concat(ev.target.checked ? [k] : []);
    } }), l)));
  const watchSample = (jid, o) => {
    const tick = async () => {
      const j = await api('/api/job?id=' + jid).catch(() => null);
      if (j && j.status === 'done') { o.sample = j.image; toast(`「${o.name}」のサンプル画像ができました`, 'ok'); draw(); return; }
      if (j && ['error', 'cancelled', 'unknown'].includes(j.status)) { if (j.error) toast('サンプル画像: ' + j.error, 'err'); return; }
      setTimeout(tick, 1500);
    };
    setTimeout(tick, 1500);
  };
  const seasons = (o) => h('div', { class: 'row' }, Object.entries(O.seasons).map(([k, label]) => h('label', { class: 'check' },
    h('input', { type: 'checkbox', checked: (o.seasons || []).includes(k), onchange: (ev) => {
      o.seasons = (o.seasons || []).filter((x) => x !== k).concat(ev.target.checked ? [k] : []);
    } }), label)), h('span', { class: 'muted small' }, '（どれも付けなければ通年）'));
  // 部位ごとの防寒 (F37): 首・上半身・下半身・足元. 書いていない服 (自作) は推測を薄い字で出し, どれかに入れると 4 つとも書く
  const warmRow = (o) => h('div', { class: 'row outfit-warm', style: 'flex-wrap:wrap;gap:4px 10px' }, Object.entries(O.parts || {}).map(([p, l]) => h('label', { class: 'check' }, l + ' ',
    h('input', { type: 'number', step: '0.1', min: '0', max: '5', style: 'width:5em', value: o.warm ? String(o.warm[p] ?? 0) : '',
      placeholder: o.warm ? '' : String((o.warm_est || {})[p] ?? 0), oninput: (ev) => {
        if (!o.warm) o.warm = Object.assign({}, o.warm_est || {});
        o.warm[p] = ev.target.value === '' ? 0 : Number(ev.target.value);
      } }))));
  const draw = () => {               // 服の棚で選んだ 1 着の編集カードだけ出す (S37)
    list.replaceChildren(closet('olist', items, { redraw: draw, detail: (o) => cardOf(o, items.indexOf(o)),
      sub: (o) => (o.price ? yen(o.price) : '店に並べない') }));
  };
  const cardOf = (o, i) => (h('div', { class: 'card' },
      h('div', { class: 'card-head', style: 'flex-wrap:wrap' }, h('b', { style: 'white-space:nowrap' }, `${o.icon || '👕'} ${o.name || o.id}${boldMark(o.bold)}`), h('code', { class: 'muted small' }, o.id),
        h('div', { class: 'spacer' }),
        h('button', { class: 'btn ghost', onclick: () => { moveIn(items, i, -1); draw(); } }, '↑'),
        h('button', { class: 'btn ghost', onclick: () => { moveIn(items, i, 1); draw(); } }, '↓'),
        h('button', { class: 'btn ghost', onclick: () => { const n = clone(o); n.id += '_copy'; n.name += '（複製）'; delete n.sample; items.splice(i + 1, 0, n); draw(); } }, '複製'),
        h('button', { class: 'btn ghost danger', onclick: () => { if (confirm(`「${o.name}」を一覧から消しますか？（持っている人の着せ替えからも外れます）`)) { items.splice(i, 1); draw(); } } }, '削除')),
      sampleBox(o),
      h('div', { class: 'grid4' },
        fld('id', inp(o, 'id'), '反応の条件 outfit=… で使う'), fld('名前', inp(o, 'name')), fld('アイコン', inp(o, 'icon')),
        fld('区分', inp(o, 'slot', { type: 'select', options: Object.entries(O.slots || { set: '一式' }) }), '一式は着るとアウター以外を覆う。ほかは部品（着せ替えの「部品で合わせる」）'),
        fld('種類（一式のとき）', inp(o, 'kind', { type: 'select', options: Object.entries(O.kinds) })),
        o.slot === 'set' ? fld('分け方（一式のとき）', inp(o, 'group', { type: 'select', options: [['', '一式（組み合わせない）'], ...Object.entries(O.groups || GROUP_NAME)] }),
          'ドレス類（上下一体の服）にはハット・ソックス・靴・アクセサリー・ランジェリーを、コスプレ（テーマ・役の服）にはアクセサリーだけ重ねられます') : null,
        fld('大胆さ', inp(o, 'bold', { type: 'select', options: O.bold.map((l, b) => [String(b), `${b} ${l}`]), parse: Number })),
        h('div', { class: 'fld' }, h('span', { class: 'fl' }, '外出'), chk(o, 'outing_ok', '外に着ていける')),
        fld('値段（0 で店に並べない）', inp(o, 'price', { type: 'number' })),
        fld('売っている店', inp(o, 'places', { fmt: (v) => (v || []).join(', '), parse: (v) => v.split(/[,、\s]+/).filter(Boolean) }), 'mall, shopping_street, boutique, used_clothes, sports_shop, costume_shop, kimono_shop'),
        h('div', { class: 'fld spanall' }, h('span', { class: 'fl' }, '季節'), seasons(o)),
        h('div', { class: 'fld spanall' }, h('span', { class: 'fl' }, '防寒（部位ごと）'), warmRow(o),
          h('span', { class: 'muted small' }, '0 で覆わない。目安: Tシャツ 上半身 0.6・ニット 1.6・コート 上半身 1.7 下半身 0.5・マフラー 首 1.2・ブーツ 足元 1.0。薄い数字は書いていない服の推測（季節の札などから）')),
        fld('着られる条件', inp(o, 'when', { ph: 'affection>=40' })),
        fld('Positive（服装）', inp(o, 'pos', { type: 'textarea', rows: 2 }), '部品は {color} を入れると色違いで売ります（例: {color} pleated skirt）', 'span2'),
        fld('Negative', inp(o, 'neg', { type: 'textarea', rows: 2 }), null, 'span2'),
        o.slot === 'set' ? fld('靴（一式のとき）', inp(o, 'shoes', { ph: 'sneakers' }), '外にいるときだけ足して描きます（家の中では脱いでいる）', 'span2') : null,
        o.slot === 'set' && o.group === 'costume' ? fld('装飾（コスプレのとき）', inp(o, 'deco', { type: 'textarea', rows: 2, ph: 'maid headdress = ヘッドドレス',
          fmt: (v) => (v || []).map((x) => (x.name && x.name !== x.pos ? `${x.pos} = ${x.name}` : x.pos)).join('\n'),
          parse: (v) => v.split('\n').map((l) => l.split('=')).filter(([p]) => p && p.trim()).map(([p, n]) => ({ pos: p.trim(), name: (n || p).trim() })) }),
          '1 行に 1 つ「プロンプト = 名前」。最初から付いていて、着せ替えで 1 つずつ外せます', 'span2') : null,
        h('div', { class: 'fld span2' }, h('span', { class: 'fl' }, '売る色'), sellColors(o),
          h('span', { class: 'muted small' }, (o.pos || '').includes('{color}') ? '押して切り替え（全部消すと全色）' : 'Positive に {color} を入れた部品だけ色違いで売ります')),
        h('div', { class: 'fld span2 outfit-tags' }, h('span', { class: 'fl' }, '系統'), tagRow(o, O.styles)),
        h('div', { class: 'fld span2 outfit-tags' }, h('span', { class: 'fl' }, '種類'), tagRow(o, O.types)),
        o.slot === 'legwear' ? h('div', { class: 'fld span2 outfit-tags', title: '大人の場面で、脚と下半身も覆う（スカートの下はタイツが見える・ショーツはタイツを脱いでから）' },
          h('span', { class: 'fl' }, '性質'), tagRow(o, O.traits)) : null,
        fld('文の中で同じ部品とみなす語', inp(o, 'match', { fmt: (v) => (v || []).join(', '), parse: (v) => v.split(/\s*[,、]\s*/).filter(Boolean) }),
          'いつもの服・予定の服装の文にこの語があれば、その人の色を付けて描きます（例: mini skirt）', 'span2'))));
  draw();
  return [
    saveBar('服の一覧', async () => {
      await api('/api/outfits', { items });
      await api('/api/settings', { settings: { images: st.images } });
      SE.outfits = null; await reloadAll('outfits');
    }),
    h('p', { class: 'lead' }, '服の一覧は全員共通です（コマンドや性格プリセットと同じ考え方）。キャラクターは、この中から「持っている服」を持ちます（設定 → キャラクター → 着せ替え）。大胆さは 0 ふつう〜3 かなり大胆で、大胆な服を着てくれるかは、好感度・信頼・間柄・性格の恥じらい・その日の機嫌・場所しだいです（仲が深くても断られることはあり、しつこく頼むと怒ります）。値段を付けた服は店（売っている店）で買え、持ち物からプレゼントにできます。'),
    fld('サンプル画像のプロンプト', inp(st.images, 'sample_prompt', { type: 'textarea', rows: 3, ph: O.sample_prompt }),
      '{outfit} がその服の服装（Positive）に置き換わります。空欄なら既定。共通プロンプトの前置きも付きます'),
    list,
    h('button', { class: 'btn', onclick: () => {
      const n = { id: 'outfit' + Date.now().toString(36), name: '新しい服', icon: '👕', kind: 'casual', slot: 'set', bold: 0, outing_ok: false, seasons: [], price: 0, places: ['mall'], when: '', pos: '', shoes: '', neg: '' };
      items.push(n);
      Object.assign((S.cz || (S.cz = {})).olist || (S.cz.olist = {}), { tab: 'set', sel: n.id, selRef: n, q: '', style: '', season: false });
      draw();
    } }, '＋服を追加'),
  ];
};

/* ---- ポーズ・見せての一覧 (全体で 1 つ) */
SEC.poses = () => {
  const P = S.boot.poses || { items: [], types: {} };
  const items = SE.poses = SE.poses || clone(P.items);
  const list = h('div');
  const draw = () => {
    list.replaceChildren(...items.map((o, i) => h('div', { class: 'card' },
      h('div', { class: 'card-head', style: 'flex-wrap:wrap' }, h('b', { style: 'white-space:nowrap' }, `${o.icon || '📸'} ${o.name || o.id}${boldMark(o.bold)}`),
        h('span', { class: 'muted small' }, P.types[o.type] || ''), h('code', { class: 'muted small' }, o.id), h('div', { class: 'spacer' }),
        h('button', { class: 'btn ghost', onclick: () => { moveIn(items, i, -1); draw(); } }, '↑'),
        h('button', { class: 'btn ghost', onclick: () => { moveIn(items, i, 1); draw(); } }, '↓'),
        h('button', { class: 'btn ghost danger', onclick: () => { items.splice(i, 1); draw(); } }, '削除')),
      h('div', { class: 'grid4' },
        fld('id', inp(o, 'id')), fld('名前', inp(o, 'name')), fld('アイコン', inp(o, 'icon')),
        fld('種類', inp(o, 'type', { type: 'select', options: Object.entries(P.types) })),
        fld('大胆さ', inp(o, 'bold', { type: 'select', options: ((S.boot.outfits || {}).bold || []).map((l, b) => [String(b), `${b} ${l}`]), parse: Number })),
        h('div', { class: 'fld' }, h('span', { class: 'fl' }, '場所'), chk(o, 'outside_ok', '外でも頼める')),
        o.type === 'show' ? '' : fld('部位', inp(o, 'slot', { type: 'select', options: Object.entries(P.slots || {}).filter(([k]) => k !== 'show'), onchange: draw })),
        ['body', 'whole'].includes(o.slot) && o.type !== 'show' ? fld('姿勢の型', inp(o, 'group', { type: 'select', options: [['', '—'], ...Object.entries(P.groups || {})] })) : '',
        fld('照れくささ', inp(o, 'silly', { type: 'select', options: (P.silly || []).map((l, b) => [String(b), `${b} ${l}`]), parse: Number })),
        o.type === 'show' ? h('div', { class: 'fld' }, h('span', { class: 'fl' }, '手'), chk(o, 'hand_ok', '手のポーズを添えられる')) : '',
        o.type === 'show' || o.slot === 'hand' ? h('div', { class: 'fld span2' }, h('span', { class: 'fl' }, '組める姿勢の型'),
          h('div', { class: 'row', style: 'flex-wrap:wrap;gap:4px 10px' }, Object.entries(P.groups || {}).map(([g, l]) => h('label', {},
            h('input', { type: 'checkbox', checked: (o.with || []).includes(g), onchange: (e) => {
              o.with = (o.with || []).filter((x) => x !== g).concat(e.target.checked ? [g] : []); } }), ' ', l)))) : '',
        fld('Positive（ポーズ・「〜 focus」）', inp(o, 'pos', { type: 'textarea', rows: 2 }), null, 'span2'),
        fld('Negative', inp(o, 'neg', { type: 'textarea', rows: 2 }), null, 'span2')))));
  };
  draw();
  return [
    saveBar('ポーズ・見せて', async () => { await api('/api/poses', { items }); SE.poses = null; await reloadAll('poses'); }),
    h('p', { class: 'lead' }, '「ポーズを取って」「見せて」で頼めるものの一覧です（全員共通）。18 歳未満と設定したキャラは対象外です（判定は年齢の欄だけ。空欄なら大人として扱います）。受けてくれるかは、着せ替えの大胆さと同じく、好感度・信頼・間柄・恥じらい・機嫌・場所しだいで、しつこく頼むと怒らせます。見せては「eye focus」のように「〜 focus」の形で書きます。頼むときは、姿勢・手（見せてはそれに見せるもの）から 1 つずつ選んで組み合わせます。手と見せるものは「組める姿勢の型」の姿勢とだけ組めます。「単独」はほかと組み合わせません。組み合わせの大胆さは「いちばん大胆なもの + 残りの半分」で、ポーズが大胆なときは着ている服の大胆さも同じ式に入ります。照れくささ（猫のポーズなど）は肌の大胆さとは別で、おどけが平気な性格ほど気にしません。キャラは頼まれたもの・感想の選び方から、あなたの好みを覚えます。'),
    list,
    h('button', { class: 'btn', onclick: () => { items.push({ id: 'pose' + Date.now().toString(36), type: 'pose', name: '新しいポーズ', icon: '📸', bold: 0, outside_ok: false, pos: '', neg: '', slot: 'whole', group: '', with: [], silly: 0, hand_ok: false }); draw(); } }, '＋追加'),
  ];
};

// 服装の入力欄: 自由入力と, 服の一覧から選ぶプルダウン (選ぶとその服の服装が入る)
function outfitInput(obj, key) {
  const el = inp(obj, key);
  const items = ((S.boot.outfits || {}).items) || [];
  const sel = h('select', { style: 'max-width:12em', onchange: (ev) => {
    const o = items.find((x) => x.id === ev.target.value);
    if (o) { obj[key] = o.pos; el.value = o.pos; }
    ev.target.value = '';
  } }, h('option', { value: '' }, '服の一覧から…'), items.map((o) => h('option', { value: o.id }, `${o.icon || ''} ${o.name}`)));
  return h('div', { class: 'row', style: 'gap:6px;flex-wrap:nowrap' }, el, sel);
}

/* ---- ミニゲーム */
// 脱ぐ段階の既定 (S29. 全ゲーム共通 1 つ). 始める画面の初期値になる. 無ければ各ゲームの定義の stages
function stageDefaultsCard() {
  const yk = (S.boot.minigames || []).find((g) => g.kind === 'yakyuken' && (g.stages || []).length) || {};
  const set = (S.boot.settings || {}).strip_stages;
  if (!S.stageDef) S.stageDef = JSON.parse(JSON.stringify(set || yk.stages || [{ label: 'いつもの服' }, { label: '上着を脱いだ' }, { label: '下着姿' }]));
  const box = h('div', { class: 'card' });
  const slots = S.boot.stage_slots || {};
  const draw = () => box.replaceChildren(
    h('h4', {}, '👚 脱ぐ段階の既定'),
    h('p', { class: 'muted' }, set ? '罰ゲーム「脱ぐ」を選んだときの段階の初期値です（全ゲーム共通）。始める画面で、その回だけ直せます。'
      : 'いまは既定が無いので、各ゲームの定義の stages（無ければ野球拳の段階）を初期値にしています。保存すると、全ゲーム共通の既定になります。'),
    stageEditor(S.stageDef, slots, draw),
    h('div', { class: 'row', style: 'gap:6px' },
      h('button', { class: 'btn primary', onclick: async () => {
        try { const r = await api('/api/game/stages', { stages: S.stageDef }); S.boot.settings = r.settings; S.stageDef = null; toast('保存しました', 'ok'); showSection('minigames'); }
        catch (e) { toast(e.message, 'err'); } } }, '既定を保存'),
      set ? h('button', { class: 'btn ghost', onclick: async () => {
        try { const r = await api('/api/game/stages', { stages: null }); S.boot.settings = r.settings; S.stageDef = null; toast('ゲームの定義に戻しました', 'ok'); showSection('minigames'); }
        catch (e) { toast(e.message, 'err'); } } }, 'ゲームの定義に戻す') : ''));
  draw();
  return box;
}
SEC.minigames = () => {
  const ta = h('textarea', { rows: 30, style: 'min-height:55vh', value: JSON.stringify(S.boot.minigames || [], null, 1) });
  const res = h('div', { class: 'result', hidden: true });
  ta.addEventListener('input', () => {
    try { JSON.parse(ta.value); ta.classList.remove('bad'); res.hidden = true; }
    catch (e) { ta.classList.add('bad'); res.hidden = false; res.className = 'result err'; res.textContent = 'JSON の書式エラー: ' + e.message; }
  });
  return [
    stageDefaultsCard(),
    saveBar('ミニゲーム', async () => {
      await api('/api/minigames', { minigames: JSON.parse(ta.value) });
      await reloadAll();
    }, h('button', { class: 'btn', onclick: () => downloadJson('minigames.json', JSON.parse(ta.value)) }, 'ファイルに保存')),
    h('p', { class: 'lead' }, '遊べるミニゲームの定義です（JSON で直接編集）。kind は yakyuken（野球拳）/ acchimuite（あっち向いてホイ）/ mahjong（二人打ち麻雀）/ connect4 / hex / reversi / yacht / koikoi / poker / blackjack / concentration / oldmaid で、同じ kind で中身の違うゲームをいくつでも作れます。'),
    h('div', { class: 'keys' },
      h('div', {}, h('code', {}, 'require'), ' 遊べる条件（満たさないとボタンが押せない） / ', h('code', {}, 'when'), ' 誘いに乗る条件（満たさないと lines.refuse で断られる） / ',
        h('code', {}, 'hidden'), ' true ならゲームの一覧に出さない（ダウトは二人ではゲーム性が薄いので既定で true。消すか false にすると遊べる）'),
      h('div', {}, h('code', {}, 'stages'), ' 脱ぐ段階の元の値（上の既定が無いときに使う）。mode: add = 今の服に追記 / replace = 置き換え、remove = 外見プロンプトから外すタグ、off = 外す服の区分（top / bottom / legwear など）。', h('code', {}, 'giveup'), ' は降参時の服装'),
      h('div', {}, h('code', {}, 'lines'), ' 場面ごとのセリフ（反応と同じ書式: text / when / priority / pos / neg）。',
        '野球拳: refuse start hint draw round_win round_lose win lose quit interrupted、あっち向いてホイ: start hint draw rps_me rps_her point_me dodge_me point_her dodge_her win lose quit interrupted'),
      h('div', {}, h('code', {}, 'effects'), ' 場面ごとのパラメータ変化。セリフの置換: ', ['{her_hand}', '{my_hand}', '{hint_hand}', '{stage}', '{dir}', '{her_dir}'].map((k) => [h('code', {}, k), ' '])),
      h('div', {}, '条件で使える追加キー: ', ['game_stage', 'game_round', 'lives', 'my_point', 'her_point'].map((k) => [h('code', {}, k), ' '])),
      h('div', {}, '麻雀: ', h('code', {}, 'live_wall'), ' ツモ山の枚数 / ', h('code', {}, 'han_steps'), ' [最低翻, 脱ぐ段階数] の表 / ',
        h('code', {}, 'riichi_rate'), '、セリフ: refuse start hint(tenpai) her_riichi my_riichi hand_win hand_lose(tsumo) ryuukyoku win lose quit interrupted、置換 ',
        h('code', {}, '{yaku}'), ' ', h('code', {}, '{han}')),
      h('div', {}, '盤面ゲーム: ', h('code', {}, 'first'), ' me / her / random、', h('code', {}, 'size'), ' ヘックスの盤の大きさ、',
        h('code', {}, 'comment_every'), ' 途中のひとことの間隔、セリフ: start mid(advantage: 正 = あなた有利) pass win lose draw quit interrupted'),
      h('div', {}, 'ヨット: ', h('code', {}, 'first'), '、', h('code', {}, 'comment_every'), ' ラウンド間隔、セリフ: start mid my_yacht her_yacht win lose draw quit interrupted、置換 ',
        h('code', {}, '{me}'), ' ', h('code', {}, '{her}'), ' 合計点'),
      h('div', {}, '勝負の形（こいこい・ポーカー・ブラックジャック）: ', h('code', {}, 'stages'), ' を書くと「あそぶ」が罰「脱ぐ」+ 先に ', h('code', {}, 'lives'),
        ' 勝、無ければ ', h('code', {}, 'match'), ': wins（', h('code', {}, 'target'), ' 勝先取）/ points（', h('code', {}, 'rounds'),
        ' 局の合計点）。セリフ: round_win round_lose round_draw win lose draw、こいこい: her_koi my_koi、ポーカー: her_strong her_weak her_fold、',
        '神経衰弱: my_pair her_combo、ババ抜き: peek_joker peek_safe my_joker her_joker'),
      h('div', {}, '強さ（麻雀・盤面）: ', h('code', {}, 'skill'), ' 0〜1 / ', h('code', {}, 'err'), ' 凡ミス率（眠気・不機嫌で上がる）')),
    h('div', { style: 'margin-top:10px' }, ta),
    res,
  ];
};

// 知らせの音の表 (設定の「表示」): 種類ごとに 音・音量・▶ 試し聞き. 変えるとすぐ保存し, 選んだ音をその場で鳴らす.
// 描き直さない (欄を作り直すとプルダウンが閉じる): 音量の数字だけ書き換える
function soundTable() {
  const u = S.ui;
  const setKind = (kind, patch) => {
    u.sounds = Object.assign({}, u.sounds);
    u.sounds[kind] = Object.assign(soundPick(kind), u.sounds[kind], patch);
    saveUi();
  };
  const rows = SOUND_KINDS.map(([kind, label]) => {
    const cur = soundPick(kind);
    const out = h('span', { class: 'pval' }, cur.vol + '%');
    const sel = h('select', { 'data-sound': kind, onchange: (ev) => {
      setKind(kind, { tone: ev.target.value });
      if (ev.target.value !== 'off') playTone(ev.target.value, soundPick(kind).vol);
    } },
      h('option', { value: 'off', selected: cur.tone === 'off' }, '鳴らさない'),
      Object.entries(SOUND_TONES).map(([id, t]) => h('option', { value: id, selected: cur.tone === id }, t.label)));
    const vol = h('input', { type: 'range', min: 0, max: 100, step: 5, value: cur.vol, style: 'width:110px',
      oninput: (ev) => { out.textContent = ev.target.value + '%'; setKind(kind, { vol: +ev.target.value }); },
      onchange: () => { const p = soundPick(kind); if (p.tone !== 'off') playTone(p.tone, p.vol); } });
    const play = h('button', { class: 'btn small', title: 'この種類の音を試しに鳴らします',
      onclick: () => { const p = soundPick(kind); if (p.tone === 'off' || !playTone(p.tone, p.vol)) toast(p.tone === 'off' ? '「鳴らさない」になっています' : '音を出せませんでした（ブラウザの音の設定を確かめてください）', 'err'); } }, '▶');
    return h('div', { class: 'row sound-row', style: 'flex-wrap:wrap;gap:6px;align-items:center' },
      h('span', { style: 'min-width:16em' }, label), sel, vol, out, play);
  });
  let demo = null;
  const all = h('button', { class: 'btn small sound-demo', onclick: () => {    // 全部を順に: 聞き分けられるかを確かめる
    if (demo) { clearTimeout(demo); demo = null; return; }
    const seq = SOUND_KINDS.filter(([k]) => soundPick(k).tone !== 'off');
    const next = (i) => {
      if (i >= seq.length) { demo = null; return; }
      const [k, label] = seq[i]; const p = soundPick(k);
      playTone(p.tone, p.vol); toast(`🔔 ${label}`, 'ok');
      demo = setTimeout(() => next(i + 1), 2200);
    };
    next(0);
  } }, '🔔 全部を順に試す');
  const reset = h('button', { class: 'btn small ghost', onclick: () => { u.sounds = {}; saveUi(); showSection('display'); } }, '音を既定に戻す');
  return h('div', { class: 'sound-table' }, ...rows, h('div', { class: 'row', style: 'gap:6px;margin-top:4px' }, all, reset),
    h('p', { class: 'hint' }, '音はこのブラウザで作る合成音です（音声ファイルは使いません）。着信と通話中の音は、電話で話せるようになったときに使います。ブラウザによっては、画面を一度クリックするまで音が出ません。'));
}

/* ---- 表示 (このブラウザだけの設定) */
SEC.display = () => {
  const u = S.ui;
  const set = (k, v) => {
    u[k] = v; saveUi();
    if (k in UI_SHARED) shareUi(Object.assign(Object.fromEntries(Object.keys(UI_SHARED).map((x) => [x, u[x]])), { set: true }));    // どの端末にも
  };
  const radio = (k, v, label) => h('label', { class: 'check' },
    h('input', { type: 'radio', name: 'ui-' + k, checked: u[k] === v, onchange: () => set(k, v) }), label);
  const range = (k, min, max, step, fmt) => {
    const out = h('span', { class: 'pval' }, fmt(u[k]));
    return h('div', { class: 'slider-row', style: 'grid-template-columns: 1fr 50px' }, h('input', { type: 'range', min, max, step, value: u[k],
      oninput: (ev) => { out.textContent = fmt(+ev.target.value); set(k, +ev.target.value); } }), out);
  };
  return [
    h('div', { class: 'sbar' }, h('h3', {}, '表示'), h('div', { class: 'spacer' }),
      h('button', { class: 'btn', title: 'この端末の見せ方だけを戻します（ステータスの見え方はそのまま）', onclick: () => {
        S.ui = Object.assign({}, UI_DEFAULT, Object.fromEntries(Object.keys(UI_SHARED).map((x) => [x, S.ui[x]]))); saveUi(); showSection('display'); } }, '元に戻す')),
    h('p', { class: 'lead' }, '会話欄（セリフの窓）の見せ方です。変更はすぐ反映されます。「キャラクターのステータス」から「離れている相手の様子」まではどの端末（スマホも）でも同じで、ほかはこのブラウザにだけ保存されます。会話欄は 💬 ボタン・H キー・画像のクリックでいつでも隠せます。'),
    h('div', { class: 'sect' }, '会話欄の位置'),
    h('div', { class: 'row' }, radio('pos', 'bottom', '画像に重ねる（下）'), radio('pos', 'top', '画像に重ねる（上）'),
      radio('pos', 'below', '画像の下に分ける（重ならない）')),
    h('div', { class: 'sect' }, 'キャラクターのステータス'),
    h('div', { class: 'row' }, radio('stats', 'exact', '正確な数値'), radio('stats', 'look', '見た目でわかることだけ'), radio('stats', 'hidden', '隠す')),
    h('p', { class: 'hint' }, '「見た目でわかることだけ」は、眠そう・お腹すいてそう のような様子だけを出します（数値は出さず、少しずれることもあります。好感度や信頼など見えないものは「？」）。相手の名前の下のタグ・表情の絵文字も見た感じだけになり、パラメータの変化とコマンドの条件・効果は出しません。どちらの場合も、ステータスタブの「数値を見る」で1分だけ正確な数値を見られます。'),
    h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: u.deltas !== false, onchange: (ev) => set('deltas', ev.target.checked) }),
      'パラメータの変化（機嫌 +3 など）を会話欄とコマンドの説明に出す（ステータスが「正確な数値」のときだけ）'),
    h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: !!u.showApart, onchange: (ev) => set('showApart', ev.target.checked) }),
      '離れている相手の様子も見る（いまの場面・ステータス・表情・機嫌の理由）'),
    h('p', { class: 'hint' }, '既定では、一緒に暮らしていない・会っていない相手の様子は見えません（本人から聞いた機嫌の理由だけ）。'),
    h('div', { class: 'sect' }, '知らせ（話しかけられた・メッセージが来た・出先で声をかけられた・約束の時刻など）'),
    h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: u.callSound !== false, onchange: (ev) => set('callSound', ev.target.checked) }),
      '音でも知らせる（切ると、下の音は全部鳴りません。試し聞きはできます）'),
    soundTable(),
    h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: u.callRemind !== false, onchange: (ev) => set('callRemind', ev.target.checked) }),
      '返事をするまで、2 分ごとに一度知らせ直す'),
    h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: u.vibrate !== false, onchange: (ev) => set('vibrate', ev.target.checked) }),
      'スマホでは振動でも知らせる（対応している端末だけ）'),
    h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: !!u.browserNotify, onchange: async (ev) => {
      const on = ev.target.checked;
      if (on && 'Notification' in window && Notification.permission !== 'granted') {
        let p = 'denied';
        try { p = await Notification.requestPermission(); } catch (e) { /* 許可を聞けない環境 */ }
        if (p !== 'granted') { ev.target.checked = false; toast('ブラウザの通知が許可されませんでした（ブラウザのサイトの設定で許可できます）', 'err'); return; }
      }
      if (on && !('Notification' in window)) { ev.target.checked = false; toast('このブラウザは通知に対応していません', 'err'); return; }
      set('browserNotify', on);
    } }), '画面を見ていないときは、ブラウザの通知でも知らせる（初めてオンにすると、ブラウザが許可を聞きます）'),
    h('p', { class: 'hint' }, '画面を見ていないときは、タブの題名も点滅します。ブラウザの通知は、この画面を開いたまま別のタブやアプリを見ているときに出ます（画面を閉じているあいだは出ません）。'),
    h('div', { class: 'sect' }, 'スマホから（外出先で）'),
    h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: !!(S.boot.settings.remote || {}).live, onchange: async (ev) => {
      const on = ev.target.checked;      // サーバの設定 (全ワールド共通). 編集中の写しにも入れて, 設定を保存しても戻らないように
      try {
        S.boot.settings = (await api('/api/settings', { settings: { remote: { live: on } } })).settings;
        if (SE.settings) SE.settings.remote = Object.assign({}, SE.settings.remote, { live: on });
      } catch (e) { ev.target.checked = !on; toast(e.message, 'err'); }
    } }), 'この画面を閉じている間も、離れている相手からのメッセージ・返信を、その時刻に届かせる'),
    tailnetBox(),
    h('p', { class: 'hint' }, `スマホ用の入り口は ${location.origin}/phone（📱 スマホだけの画面。開いていても家にいることにはなりません）。オンにすると、この画面を閉じている間も相手の時間が進み、メッセージが届いた時刻から返事の待ち時間が始まります（返さなければ「返事がなかった」。予定の「自動の応答」を組んでいれば、待ち時間が切れたときに自動の返事）。あなた自身の過ごし方（仕事・買い物など）は、今までどおりこの画面を開いたときにまとめて決まります。オフなら今までどおり（閉じていた間に届くのは、開いたときにまとめて 1 通まで）。PC がスリープしている間は進みません。`),
    h('div', { class: 'sect' }, '見た目'),
    h('div', { class: 'grid2' },
      h('div', { class: 'fld' }, h('span', { class: 'fl' }, '背景の濃さ'), range('alpha', 0.2, 0.95, 0.05, (v) => Math.round(v * 100) + '%')),
      h('div', { class: 'fld' }, h('span', { class: 'fl' }, '文字の大きさ'), range('font', 13, 24, 1, (v) => v + 'px')),
      h('div', { class: 'fld' }, h('span', { class: 'fl' }, '大きさ'),
        h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: !!u.compact, onchange: (ev) => set('compact', ev.target.checked) }),
          'コンパクト（高さを抑え、時刻と変化の表示を省く）')),
      h('div', { class: 'fld' }, h('span', { class: 'fl' }, '自動で隠す'),
        h('select', { value: String(u.autoHide), onchange: (ev) => set('autoHide', +ev.target.value) },
          [[0, '隠さない'], [3, '読み終えて3秒後'], [5, '読み終えて5秒後'], [10, '読み終えて10秒後']].map(([v, l]) => h('option', { value: String(v) }, l))),
        h('small', { class: 'hint' }, '新しいセリフが来たら、また表示されます'))),
  ];
};

/* ---- キャラの出来事 */
SEC.events = () => {
  const ta = h('textarea', { rows: 30, style: 'min-height:55vh', value: JSON.stringify(S.boot.events || [], null, 1) });
  const res = h('div', { class: 'result', hidden: true });
  ta.addEventListener('input', () => {
    try { JSON.parse(ta.value); ta.classList.remove('bad'); res.hidden = true; }
    catch (e) { ta.classList.add('bad'); res.hidden = false; res.className = 'result err'; res.textContent = 'JSON の書式エラー: ' + e.message; }
  });
  return [
    saveBar('キャラの出来事', async () => { await api('/api/events', { events: JSON.parse(ta.value) }); await reloadAll(); }),
    h('p', { class: 'lead' }, '時間の経過でキャラ側に起きる出来事です。機嫌などが動き、「機嫌の理由」として記録されます。「何かあった？」で聞くと、tell の内容を話します（「〜んです」とつながる常体で書く）。'),
    h('div', { class: 'keys' },
      h('div', {}, h('code', {}, 'mood'), ' good / bad / neutral（理由として記録されるのは good と bad）　', h('code', {}, 'when'), ' 起きる条件（her_money・my_money・absent なども使える）'),
      h('div', {}, h('code', {}, 'weight'), ' 起きやすさ　', h('code', {}, 'cooldown_h'), ' 同じ出来事が再び起きるまでの時間　', h('code', {}, 'effects'), ' パラメータ変化'),
      h('div', {}, h('code', {}, 'money'), ' {"a": 金額 or [最小, 最大]}（キャラのお金。負なら支出）　',
        h('code', {}, 'request'), ' {"kind": money | gift | treat | present, "amount": [最小, 最大]}（画面に「お願い」が出る）')),
    h('div', { style: 'margin-top:10px' }, ta), res,
  ];
};

/* ---- キャラからの働きかけ */
SEC.approaches = () => {
  const ta = h('textarea', { rows: 30, style: 'min-height:55vh', value: JSON.stringify(S.boot.approaches || [], null, 1) });
  const res = h('div', { class: 'result', hidden: true });
  ta.addEventListener('input', () => {
    try { JSON.parse(ta.value); ta.classList.remove('bad'); res.hidden = true; }
    catch (e) { ta.classList.add('bad'); res.hidden = false; res.className = 'result err'; res.textContent = 'JSON の書式エラー: ' + e.message; }
  });
  return [
    saveBar('キャラからの働きかけ', async () => { await api('/api/approaches', { approaches: JSON.parse(ta.value) }); await reloadAll(); }),
    h('p', { class: 'lead' }, 'あなたが画面を開いてそばにいるとき（構っている・放置している・作業中）に、キャラのほうから話しかけてくる内容です。寂しさ・退屈・好感度が高いほど来やすく、「作業するね」と告げていれば遠慮します（とても寂しければ来ます）。答えずに放っておくと、待ち時間のあとで「返事がなかった」になり、寂しいときほど機嫌が下がります。'),
    h('div', { class: 'keys' },
      h('div', {}, h('code', {}, 'when'), ' 来る条件（presence=busy なら作業中だけ）　', h('code', {}, 'weight'), ' 来やすさ　', h('code', {}, 'cooldown_h'), ' 同じ働きかけの間隔　', h('code', {}, 'text'), ' 話しかけるセリフ'),
      h('div', {}, h('code', {}, 'accept'), ' / ', h('code', {}, 'later'), ' / ', h('code', {}, 'decline'), '（あれば 3 つ目の「断る」ボタン）答えたとき（label ボタン名・text・effects・skill・reason_good）。accept に ', h('code', {}, 'action'), ' を書くと、そのコマンドを実行（例: walk, game）'),
      h('div', {}, h('code', {}, 'ignore'), ' 放っておいたとき（text・busy_text 作業中だったとき・effects）。効き目は寂しさで増え、作業中・不在なら減る')),
    h('div', { style: 'margin-top:10px' }, ta), res,
  ];
};

/* ---- コマンド */
SEC.actions = () => {
  const acts = SE.actions;
  const listBox = h('div', { class: 'ed-list' });
  const edBox = h('div');
  const drawList = () => {
    let cat = null;
    const els = [];
    acts.forEach((a, i) => {
      if (a.category !== cat) { cat = a.category; els.push(h('div', { class: 'catlbl' }, cat || 'その他')); }
      els.push(h('button', { class: i === SE.selAction ? 'on' : '', onclick: () => { SE.selAction = i; drawList(); drawEd(); } },
        h('span', {}, a.icon || '•'), h('span', {}, a.name || a.id), h('small', {}, (a.reactions || []).length + '反応')));
    });
    listBox.replaceChildren(...els);
  };
  const drawEd = () => {
    const a = acts[SE.selAction];
    if (!a) { edBox.replaceChildren(h('p', { class: 'muted' }, 'コマンドを選択してください')); return; }
    a.reactions = a.reactions || [];
    const reBox = h('div');
    const drawRe = () => {
      reBox.replaceChildren(...a.reactions.map((r, i) => h('div', { class: 'card' },
        h('div', { class: 'card-head' }, h('b', {}, `反応 ${i + 1}`),
          h('span', { class: 'muted small' }, r.when ? '条件: ' + r.when : '（いつでも）'),
          h('div', { class: 'spacer' }),
          h('button', { class: 'btn ghost', onclick: () => { moveIn(a.reactions, i, -1); drawRe(); } }, '↑'),
          h('button', { class: 'btn ghost', onclick: () => { moveIn(a.reactions, i, 1); drawRe(); } }, '↓'),
          h('button', { class: 'btn ghost', onclick: () => { a.reactions.splice(i + 1, 0, clone(r)); drawRe(); } }, '複製'),
          h('button', { class: 'btn ghost danger', onclick: () => { a.reactions.splice(i, 1); drawRe(); } }, '削除')),
        h('div', { class: 'grid4' },
          fld('セリフ / ナレーション', inp(r, 'text', { type: 'textarea', rows: 2 }), '（…）で始めるとナレーション。{call} {name} {player} {location} {activity_label} {time} が使えます', 'spanall'),
          fld('条件', inp(r, 'when', { ph: 'mood>=50' }), null, 'span2'),
          fld('優先度', inp(r, 'priority', { type: 'number' }), '一致した中で最大のものだけ候補'),
          h('div', { class: 'fld' }, h('span', { class: 'fl' }, '効果の扱い'), chk(r, 'override', '行動の効果・シーン切替を置き換える')),
          fld('追加の効果', inp(r, 'effects', { fmt: fmtEff, parse: parseEff, ph: 'affection:-2' }), null, 'span2'),
          fld('Positive（反応）', inp(r, 'pos', { type: 'textarea', rows: 2 }), null, 'span2'),
          fld('Negative（反応）', inp(r, 'neg', { type: 'textarea', rows: 2 }), null, 'spanall')))));
    };
    drawRe();
    const ovBox = h('div');
    const drawOv = () => {
      ovBox.replaceChildren(a.override ? h('div', { class: 'card' }, sceneFields(a.override, { minutes: true })) : '');
    };
    drawOv();
    const hasOv = { v: !!a.override };
    edBox.replaceChildren(
      h('div', { class: 'grid4' },
        fld('id', inp(a, 'id', { onchange: drawList })),
        fld('名前', inp(a, 'name', { onchange: drawList })),
        fld('アイコン', inp(a, 'icon', { onchange: drawList })),
        fld('カテゴリ', inp(a, 'category', { list: 'cat-list', onchange: drawList }), 'system = 非表示（_return は「おかえり」用）'),
        fld('実行できる条件', inp(a, 'when', { ph: 'free=true' }), null, 'span2'),
        fld('クールダウン（分）', inp(a, 'cooldown', { type: 'number' }), 'この間の連続実行は repeat が増え効果減'),
        fld('連続時の効果倍率', inp(a, 'repeat_scale', { type: 'number', step: '0.1', ph: '0.5' })),
        fld('あなたのスキル', inp(a, 'skill', { type: 'select', options: [['', 'なし'], ['talk', '会話'], ['touch', 'スキンシップ'], ['cook', '料理'], ['work', '仕事'], ['house', '家事'], ['care', '気配り'], ['groom', '身だしなみ'], ['budget', 'やりくり'], ['write', '文章']] })),
        fld('効果', inp(a, 'effects', { fmt: fmtEff, parse: parseEff, ph: 'mood:+5, loneliness:-10' }), null, 'spanall'),
        fld('Positive（行動）', inp(a, 'pos', { type: 'textarea', rows: 2 }), null, 'span2'),
        fld('Negative（行動）', inp(a, 'neg', { type: 'textarea', rows: 2 }), null, 'span2'),
        h('div', { class: 'row spanall' },
          chk(a, 'replace_scene', '場面プロンプトを使わない（服装は残す）'),
          chk(a, 'no_llm', 'LLM を使わない'),
          chk(a, 'home_only', '家でだけできる'),
          chk(a, 'with_player', 'あなたも写る'),
          h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: a.generate !== false, onchange: (ev) => { a.generate = ev.target.checked; } }), '自動で画像生成'),
          h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: hasOv.v, onchange: (ev) => {
            if (ev.target.checked) a.override = a.override || { activity: a.id, label: a.name + '中', location: '', minutes: 30, pos: '', neg: '', outfit: '', effects: {} };
            else delete a.override;
            drawOv();
          } }), '実行後、一時シーンに切り替える'))),
      ovBox,
      h('div', { class: 'sect' }, `反応（${a.reactions.length}）`),
      h('p', { class: 'hint' }, '条件に合う反応のうち優先度が最大のものから、条件の細かいものほど選ばれやすい重みでランダムに 1 つ選ばれます。'),
      reBox,
      h('button', { class: 'btn', onclick: () => { a.reactions.push({ text: '', when: '', pos: '', neg: '' }); drawRe(); } }, '＋反応を追加'),
    );
  };
  drawList();
  drawEd();
  const cats = [...new Set(acts.map((a) => a.category).filter(Boolean))];
  return [
    saveBar('コマンド', async () => { await api('/api/actions', { actions: acts }); await reloadAll(); }, h('div', { class: 'row' },
      h('button', { class: 'btn', onclick: () => { const a = acts[SE.selAction]; const n = { id: 'cmd' + Date.now().toString(36), name: '新しいコマンド', icon: '✦', category: a ? a.category : 'その他', when: 'free=true', cooldown: 10, effects: {}, pos: '', neg: '', reactions: [{ text: '', when: '', pos: '', neg: '' }] }; acts.splice(SE.selAction + 1, 0, n); SE.selAction++; drawList(); drawEd(); } }, '＋追加'),
      h('button', { class: 'btn', onclick: () => { const a = acts[SE.selAction]; if (!a) return; const n = clone(a); n.id += '_copy'; n.name += '（複製）'; acts.splice(SE.selAction + 1, 0, n); SE.selAction++; drawList(); drawEd(); } }, '複製'),
      h('button', { class: 'btn', onclick: () => { moveIn(acts, SE.selAction, -1); SE.selAction = Math.max(0, SE.selAction - 1); drawList(); } }, '↑'),
      h('button', { class: 'btn', onclick: () => { moveIn(acts, SE.selAction, 1); SE.selAction = Math.min(acts.length - 1, SE.selAction + 1); drawList(); } }, '↓'),
      h('button', { class: 'btn danger', onclick: () => { const a = acts[SE.selAction]; if (!a || !confirm(`「${a.name}」を削除しますか？`)) return; acts.splice(SE.selAction, 1); SE.selAction = Math.max(0, SE.selAction - 1); drawList(); drawEd(); } }, '削除'))),
    h('p', { class: 'lead' }, 'キャラへの行動と、その反応を編集します。行動・反応のどちらにも Positive / Negative プロンプトを指定でき、画像生成時に共通 → キャラクター →（あなた）→ 服装 → 場面 → 時間帯 → 状態 → 行動 → 反応 の順で合成されます。'),
    paramKeysHint(),
    h('datalist', { id: 'cat-list' }, [...cats, 'system'].map((c) => h('option', { value: c }))),
    h('div', { class: 'ed', style: 'margin-top:14px' }, listBox, edBox),
  ];
};

/* ---- パラメータ */
SEC.params = () => {
  const ps = SE.params;
  const box = h('div');
  const draw = () => {
    box.replaceChildren(...ps.map((p, i) => {
      p.tags = p.tags || [];
      const tagBox = h('div', { class: 'mini-table' });
      const drawTags = () => tagBox.replaceChildren(
        h('div', { class: 'mini-row muted small' }, h('span', {}, '条件'), h('span', {}, '表示名'), h('span', {}, 'Positive'), h('span', {}, 'Negative'), h('span', {})),
        ...p.tags.map((t, j) => h('div', { class: 'mini-row' },
          inp(t, 'when'), inp(t, 'label'), inp(t, 'pos'), inp(t, 'neg'),
          h('button', { class: 'btn ghost danger', onclick: () => { p.tags.splice(j, 1); drawTags(); } }, '✕'))),
        h('div', {}, h('button', { class: 'btn ghost', onclick: () => { p.tags.push({ when: `${p.id}>=70`, label: '', pos: '', neg: '' }); drawTags(); } }, '＋状態タグ')));
      drawTags();
      const driftBox = h('div');
      const drawDrift = () => driftBox.replaceChildren(p.drift ? h('div', { class: 'grid3' },
        fld('目標値', inp(p.drift, 'target', { type: 'number' })),
        fld('戻る速さ（/時）', inp(p.drift, 'rate', { type: 'number', step: '0.01' }), '0.1 = 1時間で差の1割'),
        fld('目標の補正（条件 => 加算）', inp(p.drift, 'mods', { type: 'textarea', rows: 3, fmt: (v) => fmtRules(v, 'add'), parse: (s) => parseRules(s, 'add') }), 'satiety<25 => -15')) : '');
      drawDrift();
      return h('div', { class: 'card' },
        h('div', { class: 'card-head' }, h('b', {}, `${p.name}`), h('code', { class: 'muted small' }, p.id), h('div', { class: 'spacer' }),
          h('button', { class: 'btn ghost', onclick: () => { moveIn(ps, i, -1); draw(); } }, '↑'),
          h('button', { class: 'btn ghost', onclick: () => { moveIn(ps, i, 1); draw(); } }, '↓'),
          h('button', { class: 'btn ghost danger', onclick: () => { if (confirm(`「${p.name}」を削除しますか？`)) { ps.splice(i, 1); draw(); } } }, '削除')),
        h('div', { class: 'grid4' },
          fld('id', inp(p, 'id')), fld('名前', inp(p, 'name')),
          fld('分類', inp(p, 'group', { type: 'select', options: [['physical', 'からだ'], ['mental', 'こころ'], ['other', 'その他']] })),
          h('div', { class: 'fld' }, h('span', { class: 'fl' }, '表示'), h('div', { class: 'row' }, chk(p, 'invert', '高いほど悪い'), chk(p, 'neutral', '中立'))),
          fld('最小', inp(p, 'min', { type: 'number' })), fld('最大', inp(p, 'max', { type: 'number' })),
          fld('初期値', inp(p, 'init', { type: 'number' })), fld('基本変化（/時）', inp(p, 'rate', { type: 'number', step: '0.1' })),
          fld('変化の上書き（条件 => /時、最初に一致）', inp(p, 'rate_rules', { type: 'textarea', rows: 2, fmt: (v) => fmtRules(v, 'rate'), parse: (s) => parseRules(s, 'rate') }), 'asleep=true => 0', 'span2'),
          h('div', { class: 'fld span2' }, h('span', { class: 'fl' }, '自然回帰'),
            h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: !!p.drift, onchange: (ev) => {
              if (ev.target.checked) p.drift = p.drift || { target: p.init ?? 50, rate: 0.1, mods: [] }; else delete p.drift;
              drawDrift();
            } }), '目標値へ徐々に戻る（機嫌・照れなど）'))),
        driftBox,
        h('div', { class: 'sect' }, '状態タグ（条件を満たすとプロンプトに追加）'),
        tagBox);
    }));
  };
  draw();
  return [
    saveBar('パラメータ', async () => { await api('/api/params', { params: ps }); await reloadAll(); }, h('button', { class: 'btn', onclick: () => {
      ps.push({ id: 'p' + Date.now().toString(36), name: '新しいパラメータ', group: 'mental', min: 0, max: 100, init: 50, rate: 0, tags: [] });
      draw();
    } }, '＋追加')),
    h('p', { class: 'lead' }, 'リアル時間 5 分ごとに「基本変化 + 場面の毎時効果 + 自然回帰」で変化します。アプリを閉じている間も、次に開いたときにまとめて追いつき計算されます（最大 14 日）。'),
    paramKeysHint(),
    box,
  ];
};

/* ---- ComfyUI */
SEC.comfy = () => {
  const st = SE.settings, c = st.comfy;
  const res = h('div', { class: 'result', hidden: true });
  const dl = (id, items) => h('datalist', { id }, (items || []).map((x) => h('option', { value: x })));
  const lists = h('div', {}, dl('ck-list', SE.comfyInfo && SE.comfyInfo.checkpoints), dl('sm-list', SE.comfyInfo && SE.comfyInfo.samplers), dl('sc-list', SE.comfyInfo && SE.comfyInfo.schedulers));
  const wfRes = h('div', { class: 'result', hidden: !S.boot.has_workflow }, S.boot.has_workflow ? 'カスタムワークフロー登録済み' : '');
  const customBox = h('div');
  const drawMode = () => {
    customBox.hidden = c.workflow_mode !== 'custom';
  };
  customBox.append(
    h('p', { class: 'hint' }, 'ComfyUI で「Export (API)」した JSON を登録します。入力値に次のプレースホルダを書いておくと置換されます（文字列の一部でも可）: ',
      S.boot.placeholders.map((p, i) => [i ? ' ' : '', h('code', {}, p)])),
    h('div', { class: 'row' },
      h('button', { class: 'btn', onclick: async () => {
        try {
          const wf = await pickJson();
          const r = await api('/api/workflow', { workflow: wf });
          S.boot.has_workflow = true;
          wfRes.hidden = false; wfRes.className = 'result ' + (r.placeholders.includes('%POSITIVE%') ? 'ok' : 'err');
          wfRes.textContent = '登録しました。検出: ' + (r.placeholders.join(' ') || 'なし') + (r.placeholders.includes('%POSITIVE%') ? '' : '\n⚠ %POSITIVE% がありません。プロンプトが反映されません');
        } catch (e) { wfRes.hidden = false; wfRes.className = 'result err'; wfRes.textContent = e.message; }
      } }, 'JSON を読み込む'),
      h('button', { class: 'btn ghost', onclick: async () => { const r = await api('/api/workflow'); if (r.workflow) downloadJson('workflow_api.json', r.workflow); else toast('未登録です'); } }, '登録中の JSON を保存')),
    wfRes);
  drawMode();
  st.images = st.images || { mode: 'reuse', max_per_prompt: 8 };
  if (st.images.busy_reuse === undefined) st.images.busy_reuse = true;
  return [
    saveBar('画像生成 (ComfyUI)', async () => { await api('/api/settings', { settings: { comfy: c, auto_generate: st.auto_generate, images: st.images } }); await reloadAll(); }),
    h('p', { class: 'lead' }, 'ComfyUI の HTTP API に接続します。リモートの PC で動かす場合は ComfyUI を --listen 付きで起動してください。'),
    h('div', { class: 'grid4' },
      fld('ホスト / アドレス', inp(c, 'host', { ph: '127.0.0.1' }), null, 'span2'),
      fld('ポート', inp(c, 'port', { type: 'number' })),
      h('div', { class: 'fld' }, h('span', { class: 'fl' }, '　'), chk(c, 'use_https', 'HTTPS'))),
    h('div', { class: 'row', style: 'margin:10px 0' },
      h('button', { class: 'btn', onclick: async () => {
        res.hidden = false; res.className = 'result'; res.textContent = '接続中…';
        try {
          const r = await api('/api/comfy/info', { comfy: c });
          SE.comfyInfo = r;
          res.className = 'result ok';
          res.textContent = `接続OK: ${r.url}  ${(r.devices || []).join(', ')}\nチェックポイント ${(r.checkpoints || []).length} 件 / サンプラー ${(r.samplers || []).length} 件` + (r.warning ? '\n⚠ ' + r.warning : '');
          lists.replaceChildren(dl('ck-list', r.checkpoints), dl('sm-list', r.samplers), dl('sc-list', r.schedulers));
          if (!c.ckpt && r.checkpoints && r.checkpoints.length) { c.ckpt = r.checkpoints[0]; $('#ck-input').value = c.ckpt; }
        } catch (e) { res.className = 'result err'; res.textContent = e.message; }
      } }, '接続テスト'),
      chk(st, 'auto_generate', 'コマンド実行時に画像を表示する')),
    res, lists,
    h('div', { class: 'sect' }, '画像の出し方'),
    h('div', { class: 'grid3' },
      fld('同じプロンプトの画像があるとき', inp(st.images, 'mode', { type: 'select', options: [
        ['reuse', '既存の画像からランダムにすぐ表示'], ['always', '毎回新しく生成する']] }), null, 'span2'),
      fld('1プロンプトあたりの上限枚数', inp(st.images, 'max_per_prompt', { type: 'number' }),
        '「すぐ表示」のとき、この枚数に達するまでは裏で新規生成も行う（1 = 1枚あれば以降は生成しない）'),
      fld('顔アイコンに足すタグ（Positive）', inp(st.images, 'icon_pos', { ph: (S.boot.prompts.find((x) => x.id === 'icon.face') || {}).pos || '' }), '空欄なら既定（組み込みの絵のプロンプト「顔アイコン」）。キャラの外見のプロンプトのあとに足して、顔だけの画像を一度だけ作ります（共通プロンプトは入れないので、画質のタグもここに）', 'span2'),
      fld('顔アイコンの Negative', inp(st.images, 'icon_neg', { ph: (S.boot.prompts.find((x) => x.id === 'icon.face') || {}).neg || '' })),
      h('div', { class: 'fld spanall' }, chk(st.images, 'swap_after_gen', '「すぐ表示」で既存の画像を出したあと、裏で描き終えた新しい画像に切り替える（切り替えなくても、描いた画像は保存されギャラリーと次からの候補に入る）')),
      h('div', { class: 'fld spanall' }, chk(st.images, 'busy_reuse', '生成中にコマンドを実行したら、既存の画像があればそれを表示して新規生成しない（なければ待ち行列に追加）'))),
    h('p', { class: 'hint' }, '同じプロンプト = 合成後の Positive と Negative が完全に一致するもの（キャラをまたいでも共有）。表示中の画像は 🎲 で同じプロンプトの別の画像に、⟳ で新規生成に切り替えられます。'),
    h('div', { class: 'sect' }, 'ワークフロー'),
    h('div', { class: 'row' },
      ...[['builtin', '内蔵 txt2img'], ['custom', 'カスタム (API 形式 JSON)']].map(([v, l]) => h('label', { class: 'check' },
        h('input', { type: 'radio', name: 'wfmode', checked: c.workflow_mode === v, onchange: () => { c.workflow_mode = v; drawMode(); } }), l))),
    h('div', { class: 'grid4', style: 'margin-top:10px' },
      fld('チェックポイント', Object.assign(inp(c, 'ckpt', { list: 'ck-list', ph: '接続テストで候補が出ます' }), { id: 'ck-input' }), null, 'span2'),
      fld('幅', inp(c, 'width', { type: 'number', step: '8' })), fld('高さ', inp(c, 'height', { type: 'number', step: '8' })),
      fld('Steps', inp(c, 'steps', { type: 'number' })), fld('CFG', inp(c, 'cfg', { type: 'number', step: '0.5' })),
      fld('Sampler', inp(c, 'sampler', { list: 'sm-list' })), fld('Scheduler', inp(c, 'scheduler', { list: 'sc-list' })),
      fld('CLIP skip', inp(c, 'clip_skip', { type: 'number' }), '1 = なし（内蔵のみ）'),
      fld('生成のタイムアウト（秒）', inp(c, 'timeout_sec', { type: 'number' }), 'ComfyUI で実行が始まってから'),
      fld('キュー待ちの上限（秒）', inp(c, 'queue_timeout_sec', { type: 'number' }), 'ComfyUI が他の生成で混んでいるとき'),
      h('div', { class: 'fld' }, h('span', { class: 'fl' }, '通信'), chk(c, 'use_proxy', 'システムのプロキシを使う')),
      h('div', { class: 'fld span2' }, h('span', { class: 'fl' }, 'ComfyUI 側の保存'),
        chk(c, 'keep_on_server', 'ComfyUI の output フォルダにも保存する'),
        h('small', { class: 'hint' }, 'オフ（既定）: ComfyUI の一時フォルダ（再起動で消える）経由で受け取り、このアプリの data/images にだけ保存します。カスタムワークフローの SaveImage も自動で一時保存に置き換えます。')),
      fld('保存先（オンのとき）', inp(c, 'output_prefix', { ph: 'kurashi/kurashi' }), 'output からの相対パス + ファイル名の頭。「kurashi/kurashi」なら output/kurashi/ に入る（内蔵ワークフローのみ）', 'span2')),
    h('p', { class: 'hint' }, 'カスタム時も 幅/高さ/Steps/CFG/チェックポイント などはプレースホルダ経由で使われます。'),
    customBox,
  ];
};

/* ---- 共通プロンプト (全ワールド共通) */
SEC.prompt = () => {
  const pr = SE.settings.prompt;
  return [
    saveBar('共通プロンプト', async () => {
      await api('/api/settings', { settings: { prompt: pr } });
      await reloadAll();
    }),
    h('p', { class: 'lead' }, 'すべての画像に付く品質タグです（全ワールド共通）。時刻による光の演出は「時間帯・数値」（このワールドの決まり）にあります。'),
    fld('共通 Positive（先頭）', inp(pr, 'prefix_pos', { type: 'textarea', rows: 2 })),
    fld('共通 Negative', inp(pr, 'prefix_neg', { type: 'textarea', rows: 3 })),
  ];
};

/* ---- 組み込みの絵のプロンプト (core/prompts.py. 全体で 1 つ): 写メ・返信の自撮り・会話の表情 … */
SEC.builtin = () => {
  const items = SE.builtin = SE.builtin || clone(S.boot.prompts || []);
  const st = SE.builtinQ = SE.builtinQ || { q: '' };
  const list = h('div');
  const hit = (o) => { const q = st.q.trim().toLowerCase();
    return !q || [o.label, o.where, o.id, o.pos, o.neg].some((x) => (x || '').toLowerCase().includes(q)); };
  const draw = () => {
    const xs = items.filter(hit);
    list.replaceChildren(...(xs.length ? xs.map((o) => h('div', { class: 'card' },
      h('div', { class: 'card-head', style: 'flex-wrap:wrap' }, h('b', {}, o.label || o.id), h('code', { class: 'muted small' }, o.id)),
      o.where ? h('p', { class: 'muted small', style: 'margin:2px 0 6px' }, o.where) : '',
      h('div', { class: 'grid4' },
        fld('Positive', inp(o, 'pos', { type: 'textarea', rows: 2 }), null, 'span2'),
        fld('Negative', inp(o, 'neg', { type: 'textarea', rows: 2 }), null, 'span2'))))
      : [h('p', { class: 'muted' }, '当てはまるものがありません')]));
  };
  draw();
  return [
    saveBar('組み込みの絵のプロンプト', async () => { await api('/api/prompts', { items }); SE.builtin = null; await reloadAll('builtin'); }),
    h('p', { class: 'lead' }, 'コマンドの一覧に無い、アプリが組み立てる行動の絵（写メ・返信の自撮り・会って話している間の表情・電話のあと など）の文です（全ワールド共通）。🧩 で直した層もここに書き戻されます。写メは「写メ（自撮り）」の文のあとに、ポーズの一覧のポーズ（無ければ「写メ（ポーズなし）」）が付きます。ポーズそのものは 設定 → ポーズ・見せて で直します。'),
    h('input', { type: 'search', class: 'search-box sec-q', id: 'builtin-q', placeholder: '🔍 名前・使う場所・文で探す（例: 写メ）', value: st.q, oninput: (ev) => { st.q = ev.target.value; draw(); } }),
    list,
  ];
};

/* ---- ランダムな人のくじ (core/encounters.py の pools. 全体で 1 つ): 出会いで新しく作る人の名前・外見・服 */
const NEWFACE_NONE = '（なし）';
SEC.newface = () => {
  const items = SE.newface = SE.newface || clone(S.boot.newface || []);
  const texts = SE.newfaceText = (SE.newface === SE.newfaceOf && SE.newfaceText) || {};     // 打ちかけの文 (空行など) を描き直しで消さない
  SE.newfaceOf = items;
  const show = (xs) => (xs || []).map((x) => x || NEWFACE_NONE).join('\n');
  const parse = (s) => s.split('\n').map((x) => x.trim()).filter(Boolean).map((x) => (x === NEWFACE_NONE || x === '(なし)' ? '' : x));
  return [
    saveBar('ランダムな人のくじ', async () => { await api('/api/newface', { items }); SE.newface = null; await reloadAll('newface'); }),
    h('p', { class: 'lead' }, '出会いで新しく知り合う人を作るときの、名前・外見・服のくじの元です（全ワールド共通）。1 行に 1 つ書き、作るときに各欄から 1 つずつ選ばれます。1 行の中にカンマで複数のタグを書けます。「' + NEWFACE_NONE + '」の行は何も付けない当たりで、その行の数で割合が決まります。すでにいる人の外見は変わりません（キャラクターの設定で直します）。'),
    ...items.map((o) => {
      if (texts[o.id] == null) texts[o.id] = show(o.items);
      return h('div', { class: 'card' },
        h('div', { class: 'card-head', style: 'flex-wrap:wrap' }, h('b', {}, o.label || o.id), h('code', { class: 'muted small' }, o.id),
          h('span', { class: 'muted small' }, (o.items || []).length + ' 件')),
        o.where ? h('p', { class: 'muted small', style: 'margin:2px 0 6px' }, o.where) : '',
        inp(texts, o.id, { type: 'textarea', rows: Math.min(12, Math.max(3, (o.items || []).length)), onchange: (s) => { o.items = parse(s); } }));
    }),
  ];
};

/* ---- 設定を探す (左の一覧の上の検索バー): 節の名前と, 一覧の項目の名前・文から. 押すとその節を開き, その項目まで動かす */
function secNameOf(sec) { const b = $(`#snav button[data-sec="${sec}"]`); return b ? b.textContent.trim() : sec; }
function settingsIndex() {
  const B = S.boot || {}, out = [];
  const add = (sec, name, ...texts) => { const x = { sec, name: name || '', text: texts.filter(Boolean).join(' / ') }; out.push(x); return x; };
  $$('#snav button').forEach((b) => add(b.dataset.sec, b.textContent.trim(), b.title));
  (B.prompts || []).forEach((o) => add('builtin', o.label, o.where, o.pos, o.neg));
  (B.newface || []).forEach((o) => add('newface', 'ランダムな人: ' + (o.label || o.id), (o.items || []).join(' / ')));
  ((B.poses || {}).items || []).forEach((o) => add('poses', o.name, o.pos, o.neg));
  ((B.outfits || {}).items || []).forEach((o) => { add('outfits', o.name, o.pos).id = o.id; });
  (B.actions || []).forEach((o) => { add('actions', o.name, o.pos, o.selfie_pos, ...(o.reactions || []).map((r) => r.pos)).id = o.id; });
  (B.minigames || []).forEach((o) => add('minigames', o.name, o.pos));
  (B.events || []).forEach((o) => add('events', o.name || o.label || o.id));
  (B.approaches || []).forEach((o) => add('approaches', o.name || o.label || o.id));
  (B.params || []).forEach((p) => { add('params', p.name, p.id); (p.tags || []).forEach((t) => add('params', (p.name || p.id) + ': ' + (t.label || ''), t.pos, t.neg)); });
  ((B.world || {}).phases || []).forEach((o) => add('worldnums', '時間帯: ' + (o.label || ''), o.pos, o.neg));
  const pr = (B.settings || {}).prompt || {};
  add('prompt', '共通 Positive / Negative', pr.prefix_pos, pr.prefix_neg);
  (B.personas || []).forEach((o) => add('personas', o.name, o.desc));
  return out;
}
function settingsFind(q) {
  q = (q || '').trim();
  if (!q) { showSection(SE.sec || 'char'); return; }
  const l = q.toLowerCase();
  const xs = settingsIndex().filter((x) => (x.name + ' ' + x.text).toLowerCase().includes(l));
  xs.sort((a, b) => (b.name.toLowerCase().includes(l) - a.name.toLowerCase().includes(l)));
  $$('#snav button').forEach((b) => b.classList.remove('on'));
  $('#sbody').dataset.find = '1';                 // 検索結果を出している (節へ戻るときは先頭から)
  $('#sbody').replaceChildren(h('div', { class: 'sbar' }, h('h3', {}, `「${q}」の検索結果（${xs.length}）`)),
    xs.length ? h('div', { class: 'sfind' }, xs.slice(0, 80).map((x) => h('button', { onclick: () => settingsJump(x, q) },
      h('span', { class: 'sec' }, secNameOf(x.sec)), h('b', {}, x.name), h('small', {}, x.text))))
      : h('p', { class: 'muted' }, '見つかりませんでした'));
  $('#sbody').scrollTop = 0;
}
function settingsJump(x, q) {
  if (x.sec === 'builtin') SE.builtinQ = { q: x.name === secNameOf('builtin') ? '' : x.name };
  if (x.sec === 'actions' && x.id) SE.selAction = Math.max(0, SE.actions.findIndex((a) => a.id === x.id));      // 選んだ 1 件だけ編集欄が出る
  if (x.sec === 'outfits' && x.id) {             // 服の棚で選んだ 1 着だけ編集欄が出る: その服の区分のタブで選んでおく
    const o = ((S.boot.outfits || {}).items || []).find((it) => it.id === x.id);
    S.cz = S.cz || {};
    S.cz.olist = Object.assign(S.cz.olist || { own: false, season: false }, { q: '', style: '', tab: o ? clothTab(o) : undefined, sel: x.id, selRef: null });
  }
  showSection(x.sec);
  const l = (x.name || q).toLowerCase(), lq = q.toLowerCase();
  const els = $$('#sbody .card-head b, #sbody h4, #sbody input, #sbody textarea');
  const val = (el) => (['INPUT', 'TEXTAREA'].includes(el.tagName) ? el.value : el.textContent || '').toLowerCase();
  const el = els.find((e) => e.id !== 'builtin-q' && l && val(e).includes(l)) || els.find((e) => e.id !== 'builtin-q' && val(e).includes(lq));
  if (!el) return;
  const box = el.closest('.card') || el;
  box.scrollIntoView({ block: box.offsetHeight > $('#sbody').clientHeight * 0.8 ? 'start' : 'center' });     // 高いカード (服) は頭を見せる
  box.classList.add('find-hit');
  setTimeout(() => box.classList.remove('find-hit'), 2500);
}

/* ---- 時間帯・数値 (このワールドの決まり) */
SEC.worldnums = () => {
  const w = SE.world;
  w.phases = w.phases || [];
  const box = h('div', { class: 'mini-table' });
  const draw = () => box.replaceChildren(
    h('div', { class: 'mini-row muted small', style: 'grid-template-columns:.7fr .7fr .6fr .6fr 2fr 1.2fr auto' }, h('span', {}, 'id'), h('span', {}, '表示名'), h('span', {}, '開始'), h('span', {}, '終了'), h('span', {}, 'Positive'), h('span', {}, 'Negative'), h('span', {})),
    ...w.phases.map((p, i) => h('div', { class: 'mini-row', style: 'grid-template-columns:.7fr .7fr .6fr .6fr 2fr 1.2fr auto' },
      inp(p, 'id'), inp(p, 'label'), inp(p, 'from'), inp(p, 'to'), inp(p, 'pos'), inp(p, 'neg'),
      h('button', { class: 'btn ghost danger', onclick: () => { w.phases.splice(i, 1); draw(); } }, '✕'))),
    h('div', {}, h('button', { class: 'btn ghost', onclick: () => { w.phases.push({ id: 'new', label: '', from: '00:00', to: '01:00', pos: '', neg: '' }); draw(); } }, '＋時間帯')));
  draw();
  return [
    saveBar('時間帯・数値', async () => {
      await api('/api/world', { world: w });
      await reloadAll();
    }),
    h('p', { class: 'lead' }, 'このワールドの時間帯（時刻による光の演出）と、お金・出来事・在席・働きかけの数値です（ワールドごと）。'),
    h('div', { class: 'sect' }, '時間帯（条件キー phase の値）'),
    box,
    h('div', { class: 'sect' }, 'その他'),
    h('div', { class: 'grid3' }, fld('「おかえり」を出す不在時間（時間）', inp(w, 'absent_greet_hours', { type: 'number', step: '0.5' }))),
    h('div', { class: 'sect' }, 'お金・出来事'),
    (() => {
      const e = w.economy = w.economy || {};
      const n = (k, label, hint, step) => fld(label, inp(e, k, { type: 'number', step: step || '100' }), hint);
      return h('div', { class: 'grid3' },
        n('player_daily_income', 'あなたの日給（放置でたまる）', '日付が変わるたびに入る'),
        n('her_daily_income', 'キャラの日給', 'バイト代・仕送りなど'),
        n('living_cost_per_day', 'あなたの家の生活費（1日・二人暮らしの額）', '一人なら半分。同居相手との分け方は「お金」タブで選ぶ'),
        n('home_cost_per_month', 'あなたの家の家賃・光熱費・通信費（1か月）', '月はじめに引かれる。足りなければ知り合いに借りるか借金', '1000'),
        n('her_living_cost_per_day', 'キャラが自分で払う生活費（1日）', '一緒に暮らしていないキャラの分'),
        n('work_wage_per_hour', '仕事の時給', '仕事スキルで 0.6〜1.4 倍', '10'),
        n('work_max_hours', '仕事の上限（時間）', '1回の仕事で稼げる時間の上限', '1'),
        n('side_job_rate_per_min', '内職の額（目安の時間1分あたり）', '解けたとき。目安の時間 × この額（難しいほど少し上乗せ）。仕事スキルで 0.6〜1.4 倍、速さとミスで上下', '5'),
        n('news_rate_per_hour', '株のニュースの出やすさ（1時間あたり）', '0.25 ≒ 1日に6回ほど（全銘柄で）', '0.01'),
        n('news_accuracy', 'ニュースの当たりやすさ', '0.7 = 7割はニュースどおりに動く', '0.05'),
        n('event_rate_per_hour', '出来事の起きやすさ（1時間あたり）', '0.08 ≒ 起きている間に1日1〜2回', '0.01'));
    })(),
    h('div', { class: 'sect' }, '内職のタイピング（データ入力）に足す語・文'),
    (() => {
      const t = w.typing_extra = w.typing_extra || {};
      const hint = '1 行に「表記|よみ」。よみはひらがな（カタカナ・数字・記号もそのまま打てます）。打てない字のある行は使いません';
      return h('div', { class: 'grid3' },
        fld('単語（易）', inp(t, 'words', { type: 'textarea', rows: 4, ph: '買い物袋|かいものぶくろ' }), hint),
        fld('短い文（中）', inp(t, 'short', { type: 'textarea', rows: 4, ph: '洗濯物を取り込む。|せんたくものをとりこむ。' })),
        fld('長めの文（難）', inp(t, 'long', { type: 'textarea', rows: 4, ph: '伝票番号 1234-5678、3個口。|でんぴょうばんごう1234-5678、3こぐち。' })));
    })(),
    h('div', { class: 'sect' }, '在席・働きかけ'),
    (() => {
      const e = w.presence = w.presence || {};
      const n = (k, label, hint, step) => fld(label, inp(e, k, { type: 'number', step: step || '1' }), hint);
      return h('div', { class: 'grid3' },
        n('idle_minutes', '「のんびり」になるまで（分）', 'この間なにも操作しないと、そばで放置している扱い'),
        n('gone_minutes', '「いない」になるまで（分）', '画面を閉じてから、この時間で不在とみなす'),
        n('approach_rate_per_hour', '働きかけの来やすさ（1時間あたり）', 'キャラの寂しさ・退屈・好感度でさらに増減', '0.1'),
        n('approach_apart_rate_per_hour', '離れている相手からのメッセージの来やすさ（1時間あたり）', '寂しさ・好感度・機嫌でさらに増減', '0.05'),
        n('approach_wait_minutes', '返事を待ってくれる時間（分）'),
        n('approach_quiet_minutes', '次の働きかけまでの間隔（分）'));
    })(),
  ];
};

/* ---- LLM */
SEC.llm = () => {
  const l = SE.settings.llm;
  const res = h('div', { class: 'result', hidden: true });
  return [
    saveBar('セリフ生成 (LLM)', async () => { await api('/api/settings', { settings: { llm: l } }); await reloadAll(); }),
    h('p', { class: 'lead' }, '有効にすると、選ばれた定型セリフを「方向性の参考」としてローカル LLM にセリフを作らせます。失敗した場合は定型セリフのまま進みます。ナレーション（（…））の反応と「LLM を使わない」コマンドは定型のままです。'),
    h('div', { class: 'grid4' },
      h('div', { class: 'fld' }, h('span', { class: 'fl' }, '　'), chk(l, 'enabled', 'LLM を使う')),
      fld('種類', inp(l, 'kind', { type: 'select', options: [['ollama', 'Ollama'], ['openai', 'OpenAI 互換 (LM Studio / llama.cpp 等)']] })),
      fld('URL', inp(l, 'url', { ph: 'http://127.0.0.1:11434' }), 'OpenAI 互換は /v1 の手前まで', 'span2'),
      fld('モデル名', inp(l, 'model')), fld('API キー（必要な場合）', inp(l, 'api_key', { type: 'password' })),
      fld('temperature', inp(l, 'temperature', { type: 'number', step: '0.1' })), fld('タイムアウト（秒）', inp(l, 'timeout_sec', { type: 'number' })),
      h('div', { class: 'fld' }, h('span', { class: 'fl' }, '通信'), chk(l, 'use_proxy', 'システムのプロキシを使う'))),
    fld('システムプロンプト', inp(l, 'system', { type: 'textarea', rows: 5 }), '{name} {player} {call} {persona} が置換されます'),
    h('div', { class: 'row', style: 'margin-top:10px' }, h('button', { class: 'btn', onclick: async () => {
      res.hidden = false; res.className = 'result'; res.textContent = '問い合わせ中…';
      try { const r = await api('/api/llm/test', { llm: l }); res.className = 'result ok'; res.textContent = '応答: ' + r.text; }
      catch (e) { res.className = 'result err'; res.textContent = e.message; }
    } }, '接続テスト')),
    res,
  ];
};

// 詳しい状態 (チート): ふだん見えない値も, 判定に使う形のまま. 上の「対象」の人について. 離れている人でも見える
function charMakeBox() {
  // キャラメイキング (core/charmake.py): 質問に答えて, このワールドのあなたの値 (スキル・貯金・運動・免許) を現実のあなたに近づける
  const CM = S.charMake || (S.charMake = { qs: null, ans: {}, done: null });
  const box = h('div', {});
  const draw = () => {
    if (CM.done) {
      box.replaceChildren(h('p', { class: 'hint' }, '反映しました: ' + CM.done.map((c) => `${c.label} ${c.target === 'money' ? yen(c.old) + '→' + yen(c.new) : c.target === 'drive' ? (c.new ? 'あり' : 'なし') : Math.round(c.old) + '→' + c.new}`).join('、')),
        h('button', { class: 'btn small', onclick: () => { CM.done = null; CM.qs = null; draw(); } }, 'もう一度答える'));
      return;
    }
    if (!CM.qs) {
      box.replaceChildren(h('button', { class: 'btn', onclick: async () => {
        const r = await api('/api/charmake/questions', {}); CM.qs = r.questions; CM.ans = {}; draw();
      } }, '📝 質問に答えて決める'));
      return;
    }
    const n = CM.qs.filter((q) => CM.ans[q.id] !== undefined).length;
    box.replaceChildren(
      ...CM.qs.map((q, qi) => h('div', { class: 'card', style: 'margin:6px 0;padding:8px 10px' },
        h('div', {}, h('b', {}, `${qi + 1}. ${q.q}`), h('span', { class: 'muted small' }, `（${q.label}）`)),
        h('div', { class: 'row', style: 'flex-wrap:wrap;gap:4px;margin-top:4px' },
          q.options.map((o, i) => h('button', { class: 'btn small' + (CM.ans[q.id] === i ? ' primary' : ' ghost'), onclick: () => { CM.ans[q.id] = i; draw(); } }, o))))),
      h('div', { class: 'row', style: 'gap:6px;margin-top:6px' },
        h('button', { class: 'btn primary', disabled: !n, onclick: async () => {
          if (!confirm(`答えた ${n} 問の分を、このワールドのあなたに反映しますか？（答えていない項目はそのまま。所持金は貯金の額になります）`)) return;
          const r = await api('/api/charmake/apply', { answers: CM.ans }); CM.done = r.changes; draw(); await refresh();
        } }, `反映（${n}/${CM.qs.length}問）`),
        h('button', { class: 'btn ghost', onclick: () => { CM.qs = null; draw(); } }, 'やめる')));
  };
  draw();
  return h('div', {}, h('p', { class: 'hint' }, 'いくつかの質問に答えると、このワールドのあなたのスキル・貯金・運動の習慣・車の免許を、現実のあなたに近づけます。質問は毎回リストから選ばれます。答えなかった項目は変わりません。'), box);
}

function saveEditor() {
  // セーブエディタ (core/saveedit.py): 入れ物を選ぶと中身を木で出す. 値はその場で書き換えて保存, × で消す
  const SV = S.saveEdit || (S.saveEdit = { root: null, open: {} });
  const box = h('div', { class: 'save-edit' });
  const sel = h('select', {});
  const key = (p) => p.join('\u0001');
  const leaf = (path, v) => {
    const save = async (val) => {
      try { await api('/api/save/set', { path, value: val }); toast('保存しました', 'ok'); } catch (e) { toast(String(e.message || e), 'err'); }
    };
    if (typeof v === 'boolean') {
      return h('input', { type: 'checkbox', checked: v, onchange: (ev) => save(ev.target.checked) });
    }
    const isNum = typeof v === 'number';
    const inp = h('input', { type: isNum ? 'number' : 'text', value: v === null ? '' : String(v), step: 'any',
      placeholder: v === null ? '（空 null）' : '', style: 'width:' + (isNum ? '9em' : '100%') });
    inp.onchange = () => {
      const t = inp.value;
      if (isNum) { if (t.trim() === '' || isNaN(Number(t))) { toast('数を入れてください', 'err'); return; } save(Number(t)); }
      else save(v === null && t === '' ? null : t);
    };
    return inp;
  };
  const node = (path, label, v) => {
    const del = path.length > 1 ? h('button', { class: 'btn small ghost', title: '消す', onclick: async (ev) => {
      ev.preventDefault();
      if (!confirm(`「${path.slice(1).join('.')}」を消しますか？`)) return;
      try { await api('/api/save/del', { path }); toast('消しました', 'ok'); load(); } catch (e) { toast(String(e.message || e), 'err'); }
    } }, '×') : null;
    if (v && typeof v === 'object') {
      const ents = Array.isArray(v) ? v.map((x, i) => [i, x]) : Object.entries(v);
      const d = h('details', { open: !!SV.open[key(path)] || path.length <= 1 });
      d.ontoggle = () => { SV.open[key(path)] = d.open; };
      d.append(h('summary', {}, h('b', {}, String(label)), h('span', { class: 'muted' }, Array.isArray(v) ? ` [${v.length}]` : ` {${ents.length}}`), del));
      const body = h('div', { style: 'margin-left:14px' });
      ents.forEach(([k, x]) => body.append(node(path.concat([String(k)]), k, x)));
      d.append(body);
      return d;
    }
    return h('div', { class: 'row', style: 'gap:6px;align-items:center;margin:2px 0' },
      h('span', { style: 'min-width:9em' }, String(label)), leaf(path, v), del);
  };
  const load = async () => {
    if (!SV.root) return;
    try {
      const r = await api('/api/save/get', { path: SV.root });
      box.replaceChildren(node(SV.root, sel.options[sel.selectedIndex]?.textContent || SV.root.join('.'), r.value));
    } catch (e) { box.replaceChildren(h('p', { class: 'muted' }, String(e.message || e))); }
  };
  api('/api/save/roots', {}).then((r) => {
    const roots = r.roots || [];
    if (!SV.root || !roots.some((x) => key(x.path) === key(SV.root))) SV.root = (roots[0] || {}).path;
    sel.replaceChildren(...roots.map((x) => h('option', { value: key(x.path), selected: key(x.path) === key(SV.root || []) }, x.label)));
    sel.onchange = () => { SV.root = sel.value.split('\u0001'); load(); };
    load();
  });
  return h('div', {},
    h('p', { class: 'lead' }, 'セーブの中身を見て、その場で書き換えられます（数・文字・オン/オフ。入力して欄を離れると保存）。× で消せます。書き換えはすぐ反映され、元に戻せないので注意してください。'),
    h('div', { class: 'row' }, h('span', {}, '入れ物'), sel, h('button', { class: 'btn', onclick: load }, '読み直す')),
    box);
}

function cheatBox(cid) {
  const out = h('div', { class: 'cheat' });
  const kv = (title, obj) => h('div', { class: 'pgroup' }, h('h4', {}, title),
    ...Object.entries(obj).map(([k, v]) => h('div', { class: 'prow look' }, h('span', {}, k), h('span', {}, String(v)))));
  const show = async () => {
    out.replaceChildren(h('div', { class: 'muted small' }, '読み込み中…'));
    try {
      const r = await api('/api/cheat/status', { character: cid });
      out.replaceChildren(
        h('div', { class: 'muted small' }, `${r.name}　いま: ${r.scene}`),
        h('div', { class: 'pgroup' }, h('h4', {}, 'パラメータ（→ は時間とともに向かう先）'),
          ...r.params.map((p) => h('div', { class: 'prow look' }, h('span', {}, p.name),
            h('span', {}, p.target == null ? `${p.v}` : `${p.v} → ${p.target}`)))),
        kv('関係', r.bond), kv('連絡', r.contact), kv('関わり方の傾き', r.attach),
        h('div', { class: 'pgroup' }, h('h4', {}, '気分の理由（効くのは 12 時間・解決するまで）'),
          r.reasons.length ? r.reasons.map((x) => h('div', { class: 'reason ' + x.mood },
            h('span', {}, x.mood === 'good' ? '😊' : '😣'),
            h('span', {}, `${x.tell || '（中身なし）'}　${x.delta > 0 ? '+' : ''}${x.delta}${x.kind === 'player' ? '・あなたのせい' : ''}${x.resolved ? '・解決済み' : x.live ? '' : '・もう効いていない'}${x.told ? '' : '・まだ聞いていない'}`),
            h('span', { class: 'muted small' }, fmtTime(x.t)))) : h('div', { class: 'muted small' }, 'なし')),
        h('div', { class: 'pgroup' }, h('h4', {}, '続けてできないコマンド（あと何分）'),
          r.cooldowns.length ? h('div', { class: 'small' }, r.cooldowns.map((x) => `${x.name} ${x.min}分`).join('、')) : h('div', { class: 'muted small' }, 'なし')),
        kv(`性格の傾向（${r.persona || '—'}）`, r.traits));
    } catch (e) { out.replaceChildren(h('div', { class: 'result err' }, e.message)); }
  };
  return h('div', {},
    h('p', { class: 'lead' }, 'ふだん画面に出さない値（好感度・信頼の正確な値、今日の上がり幅、連絡の許容、依存度など）を見ます。遊びの手がかりではなく、確かめる・調べるためのものです。'),
    h('div', { class: 'row' }, h('button', { class: 'btn', onclick: show }, '表示・更新')), out);
}

/* ---- データ */
SEC.data = () => {
  const people = S.view.people || [];
  SE.dbg = people.some((p) => p.id === SE.dbg) ? SE.dbg : (tid() || (people[0] || {}).id);
  const dbgP = people.find((p) => p.id === SE.dbg) || { params: {}, name: '' };
  const v = { params: dbgP.params, name: dbgP.name };
  const C = { character: SE.dbg };
  const vals = {};
  const sliders = S.boot.params.map((p) => {
    const out = h('span', { class: 'pval' }, Math.round(v.params[p.id] ?? 0));
    const r = h('input', { type: 'range', min: p.min ?? 0, max: p.max ?? 100, step: 1, value: v.params[p.id] ?? 0,
      oninput: (ev) => { vals[p.id] = Number(ev.target.value); out.textContent = ev.target.value; } });
    return h('div', { class: 'slider-row' }, h('span', {}, p.name), r, out);
  });
  return [
    h('div', { class: 'sbar' }, h('h3', {}, 'データ')),
    h('p', { class: 'lead' }, 'デバッグや調整用です。データは kurashi/data/ に JSON と画像で保存されています（ワールドごとの分は data/worlds/ の下）。'),
    h('div', { class: 'sect' }, '🔄 アプリの更新'),
    updateBox(),
    h('div', { class: 'sect' }, '🐞 不具合を報告するとき'),
    bugReportBox(),
    h('div', { class: 'sect' }, '📤 直した既定を書き出す'),
    h('p', { class: 'hint' }, 'アプリで直したプロンプト・コマンド・服・ポーズ・時間帯・性格などのうち、既定と違うものだけを 1 つのファイル（JSON）にします。'
      + '開発側の Claude Code に添付すると、選んだものを既定に取り込みます（ほかのワールド・新しいワールドにも届きます）。キャラの外見・お金などの遊んでいる途中の値・消した項目は入りません。'),
    h('div', { class: 'row' }, h('a', { class: 'btn', href: '/api/defaults/export' }, '書き出す')),
    h('div', { class: 'sect' }, 'ワールド'),
    worldManager(),
    h('div', { class: 'sect' }, '現在値を直接変更・出来事や働きかけを起こす（テスト用）'),
    h('div', { class: 'row' }, h('span', {}, '対象'), h('select', { onchange: (ev) => { SE.dbg = ev.target.value; showSection('data'); } },
      people.map((p) => h('option', { value: p.id, selected: p.id === SE.dbg }, p.name)))),
    ...sliders,
    h('div', { class: 'row', style: 'margin-top:10px' },
      h('button', { class: 'btn primary', onclick: async () => { await api('/api/state/set', Object.assign({ values: vals }, C)); toast('反映しました', 'ok'); await refresh(); } }, '反映'),
      h('button', { class: 'btn', onclick: async () => { await api('/api/state/clear_override', C); toast('一時シーンを解除しました', 'ok'); await refresh(); } }, '一時シーンを解除（予定に戻す）'),
      h('button', { class: 'btn danger', onclick: async () => {
        if (!confirm('パラメータを初期値に戻しますか？（ログと画像は残ります）')) return;
        await api('/api/state/reset', C); toast('初期化しました', 'ok'); await refresh(); showSection('data');
      } }, 'パラメータ初期化')),
    h('div', { class: 'sect' }, '✏ セーブエディタ'),
    saveEditor(),
    h('div', { class: 'sect' }, '🔍 詳しい状態を見る（チート）'),
    cheatBox(SE.dbg),
    h('div', { class: 'sect' }, '出来事を起こす（テスト用）'),
    (() => {
      const sel = h('select', {}, (S.boot.events || []).map((e) => h('option', { value: e.id }, `${e.label}（${e.mood}）`)));
      return h('div', { class: 'row' }, sel, h('button', { class: 'btn', onclick: async () => {
        try { const r = await api('/api/events/force', Object.assign({ id: sel.value }, C)); toast(`起こしました: ${r.event.label}`, 'ok'); await refresh(); } catch (e) { toast(e.message, 'err'); }
      } }, '起こす'));
    })(),
    h('div', { class: 'sect' }, '働きかけを起こす（テスト用）'),
    (() => {
      const sel = h('select', {}, (S.boot.approaches || []).map((e) => h('option', { value: e.id }, `${e.icon || ''} ${e.label || e.id}`)));
      return h('div', { class: 'row' }, sel, h('button', { class: 'btn', onclick: async () => {
        try { const r = await api('/api/approach/force', Object.assign({ id: sel.value }, C)); $('#settings-dlg').close(); handleActResult(r); await refresh(); } catch (e) { toast(e.message, 'err'); }
      } }, '起こす'));
    })(),
    h('div', { class: 'sect' }, '偶然の出会いを起こす（テスト用）'),
    h('div', { class: 'row' },
      [['知らない人と知り合う', true], ['登録済みの人に偶然会う', false]].map(([label, stranger]) => h('button', { class: 'btn', onclick: async () => {
        const r = await api('/api/encounter/force', { stranger });
        toast(r.encounter ? r.encounter.text : '起きませんでした（返事待ちの人がいる・会える人がいない など）', r.encounter ? 'ok' : 'err');
        await refresh();
      } }, label))),
    h('div', { class: 'sect' }, 'エクスポート / インポート'),
    h('div', { class: 'row' },
      h('button', { class: 'btn', onclick: () => downloadJson('actions.json', S.boot.actions) }, 'コマンドを保存'),
      h('button', { class: 'btn', onclick: () => downloadJson('params.json', S.boot.params) }, 'パラメータを保存')),
    h('p', { class: 'hint' }, 'キャラクターの書き出しは キャラクター → 基本・外見 の「書き出す」から（編集しているキャラ）。'),
    h('div', { class: 'row', style: 'margin-top:8px' },
      h('button', { class: 'btn', onclick: async () => { try { const j = await pickJson(); if (!Array.isArray(j)) throw new Error('配列ではありません'); await api('/api/actions', { actions: j }); await reloadAll(); toast('コマンドを読み込みました', 'ok'); } catch (e) { toast(e.message, 'err'); } } }, 'コマンドを読込'),
      h('button', { class: 'btn', onclick: async () => { try { const j = await pickJson(); if (!Array.isArray(j)) throw new Error('配列ではありません'); await api('/api/params', { params: j }); await reloadAll(); toast('パラメータを読み込みました', 'ok'); } catch (e) { toast(e.message, 'err'); } } }, 'パラメータを読込'),
      h('button', { class: 'btn', onclick: async () => { try { const j = await pickJson(); if (!j.id) throw new Error('id がありません'); await api('/api/character/save', { data: j }); if (!S.boot.characters.some((x) => x.id === j.id)) await api('/api/character/place', { id: j.id, stage: 'contact' }); S.editCid = j.id; await reloadAll(); toast('キャラクターを読み込みました', 'ok'); } catch (e) { toast(e.message, 'err'); } } }, 'キャラクターを読込')),
  ];
};

// セーブの読み込み: zip を新しいワールドとして足す (いまのワールド・定義・一覧・画像は上書きしない)。
// 丸ごとの zip は空のデータのときだけ置き換える。設定・workflow はチェックを入れたときだけ当てる
function importWorld(applySettings) {
  const f = h('input', { type: 'file', accept: '.zip,application/zip' });
  f.onchange = () => {
    const file = f.files[0];
    if (!file) return;
    const rd = new FileReader();
    rd.onload = async () => {
      toast('読み込んでいます…');
      try {
        const r = await api('/api/world/import', { data: rd.result, apply_settings: !!applySettings });
        const bits = [`キャラ ${r.characters} 人`];
        if (Object.keys(r.renamed || {}).length) bits.push(`うち ${Object.keys(r.renamed).length} 人はこちらの定義と中身が違うので別の人として足した`);
        bits.push(r.with_images ? `画像 ${r.images} 枚を足した` : '画像なし（記録の画像は表示されません）');
        if (r.settings_applied && r.settings_applied.length) bits.push('書き出し元の設定も当てた（当てる前は data_backup に写しあり）');
        toast(r.replaced ? `丸ごと置き換えました（${bits.join('・')}）`
          : `ワールド「${r.name}」を足しました（${bits.join('・')}）。開くと続きから遊べます`, 'ok');
        if (r.replaced) { location.reload(); return; }
        await reloadAll('data');
      } catch (e) { toast(e.message, 'err'); }
    };
    rd.readAsDataURL(file);
  };
  f.click();
}

function worldManager() {
  const W = S.boot.worlds;
  const ex = SE.exportOpt = SE.exportOpt || { images: false, applySettings: false };
  const nameEl = h('input', { placeholder: '新しいワールドの名前' });
  const fromEl = h('select', {}, h('option', { value: '' }, '登録済みのキャラから始める（間柄はくじ）'),
    W.worlds.map((w) => h('option', { value: w.id }, `「${w.name}」のキャラ・コマンドなどを複製`)));
  return h('div', {},
    h('p', { class: 'hint' }, 'ワールドごとにキャラ・状態・ログ・お金・スキル・在席・コマンドなどの定義が別になります（同じキャラでもワールドが違えば無関係）。'
      + 'ComfyUI・LLM・表示の設定、性格プリセット、画像ファイルは全ワールド共通です（同じプロンプトの画像はワールドをまたいで使い回します）。'),
    W.worlds.map((w) => h('div', { class: 'row world-row' },
      h('span', { style: 'min-width:10em' }, (w.id === W.current ? '▶ ' : '') + w.name),
      w.id === W.current ? h('span', { class: 'muted' }, '開いています')
        : h('button', { class: 'btn', onclick: () => switchWorld(w.id) }, '開く'),
      h('button', { class: 'btn', onclick: async () => {
        const name = prompt('ワールドの名前', w.name);
        if (!name) return;
        await api('/api/world/rename', { id: w.id, name }); await reloadAll('data');
      } }, '名前変更'),
      h('a', { class: 'btn', href: `/api/world/export?id=${encodeURIComponent(w.id)}`, title: 'このワールドと、そこにいるキャラの定義を 1 つのファイル（zip）に',
        onclick: (ev) => { ev.currentTarget.href = `/api/world/export?id=${encodeURIComponent(w.id)}${ex.images ? '&images=1' : ''}`; } }, '書き出す'),
      h('button', { class: 'btn danger', onclick: async () => {
        if (!confirm(`ワールド「${w.name}」を削除しますか？（キャラ・状態・ログ・お金が消えます。画像ファイルは残ります）`)) return;
        try {
          const r = await api('/api/world/delete', { id: w.id });
          if (w.id === W.current || r.current !== W.current) location.reload(); else await reloadAll('data');
        } catch (e) { toast(e.message, 'err'); }
      } }, '削除'))),
    h('div', { class: 'row', style: 'margin-top:8px' }, nameEl, fromEl,
      h('button', { class: 'btn primary', onclick: async () => {
        const r = await api('/api/world/create', { name: nameEl.value, copy_from: fromEl.value });
        try { sessionStorage.setItem('kurashi_new_world', '1'); } catch (e) { /* 使えなければ促さない */ }
        toast('ワールドを作りました', 'ok');
        location.reload();
        return r;
      } }, '＋作成して開く')),
    h('div', { class: 'sect' }, 'セーブの書き出し・読み込み'),
    h('p', { class: 'hint' }, '「書き出す」で、そのワールド（状態・ログ・あなた・トーク・コマンドなどの定義）と、そこにいるキャラの定義、'
      + '服・ポーズの一覧、自作・編集した性格プリセット、設定（API キーなどの秘密は除く）と workflow を 1 つの zip にします。'
      + '「丸ごと書き出す」は全ワールド・全キャラをまとめたもので、別の PC へ引っ越すときや、まるごと控えを取るとき用です。'
      + '読み込みは、新しいワールドとして足します（いまのワールド・定義・一覧・画像は上書きしません。同じ id で中身の違うキャラ・服・ポーズ・性格は、別のものとして足して参照を付け替えます）。'
      + '丸ごとの zip は、空のデータへ戻すときだけ丸ごと置き換え、そうでなければワールドごとに足します。'
      + '設定と workflow は、チェックを入れたときだけ当てます（既定では当てません。当てる前の設定は自動で控えます）。'),
    h('div', { class: 'row' },
      chk(ex, 'images', '書き出しに画像も含める（記録・顔のアイコンの画像。ファイルが大きくなります）')),
    h('div', { class: 'row' },
      chk(ex, 'applySettings', '読み込むときに、書き出し元の設定・workflow も使う（ComfyUI の宛先など PC ごとのものも含みます）')),
    h('div', { class: 'row' },
      h('a', { class: 'btn', href: '/api/world/export?all=1', title: '全ワールド・全キャラ・全体の一覧と設定を 1 つのファイル（zip）に',
        onclick: (ev) => { ev.currentTarget.href = `/api/world/export?all=1${ex.images ? '&images=1' : ''}`; } }, '丸ごと書き出す'),
      h('button', { class: 'btn', id: 'import-world', onclick: () => importWorld(ex.applySettings) }, 'セーブを読み込む')));
}

/* ================================================================= events */
function bind() {
  $$('#tabs button[data-tab]').forEach((b) => b.addEventListener('click', () => showTab(b.dataset.tab)));
  // 📖: タブの並びの右端は, 押した時点のタブ (「誰かと」はサブタブ) の節. 画面に書いてある 📖 は HELP の欄 (A86)
  $('#tab-help').addEventListener('click', () => openManual(HELP['tab_' + (S.tab === 'with' ? S.sub || 'commands' : S.tab || 'solo')]));
  $$('[data-help-key]').forEach((b) => { b.dataset.help = HELP[b.dataset.helpKey]; b.addEventListener('click', () => openManual(b.dataset.help)); });
  $$('#subtabs button').forEach((b) => b.addEventListener('click', () => showSub(b.dataset.sub)));
  $('#near-chip').addEventListener('click', () => showTab(T() ? 'with' : 'solo'));
  $('#weather-chip').addEventListener('click', (ev) => { const c = ev.currentTarget; if (c.textContent) toast(c.textContent + (c.title ? '（' + c.title + '）' : '')); });   // スマホ幅では札が切れ, title も出ないので押して見る
  $('#dialogue').addEventListener('click', () => {
    if (S.typing) { clearInterval(S.typing); S.typing = null; $('#dtext').textContent = S.typingText; }
  });
  $('#world-select').addEventListener('change', (ev) => switchWorld(ev.target.value));
  $('#btn-settings').addEventListener('click', () => openSettings());
  $('#btn-gallery').addEventListener('click', openGallery);
  $('#btn-chat').addEventListener('click', () => openChat());
  $('#btn-map').addEventListener('click', () => openMap());
  $('#btn-items').addEventListener('click', () => openItems());
  $('#btn-shoplist').addEventListener('click', () => openShopList());
  $('#btn-people').addEventListener('click', () => openPeople());
  $('#home-chip').addEventListener('click', () => openHome());
  $('#btn-manual').addEventListener('click', () => openManual());
  const seen = () => { S.lastInput = Date.now(); };
  for (const t of ['keydown', 'pointerdown', 'wheel', 'touchstart']) document.addEventListener(t, seen, { passive: true, capture: true });
  document.addEventListener('pointermove', () => { if (Date.now() - S.lastInput > 5000) seen(); }, { passive: true });
  touchTitles();
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) refresh();
  });
  $('#task-close').addEventListener('click', hideTask);
  $('#task-dlg').addEventListener('cancel', (ev) => { ev.preventDefault(); hideTask(); });
  $('#task-chat').addEventListener('click', () => openChat());     // 内職の画面の上にスマホを開く (閉じれば内職に戻る)
  for (const t of ['mouseover', 'focusin']) document.addEventListener(t, (ev) => { const el = ev.target.closest?.('.tip'); if (el) showTip(el); });
  for (const t of ['mouseout', 'focusout']) document.addEventListener(t, (ev) => { if (ev.target.closest?.('.tip')) hideTip(); });
  // ⓘ は label の中にあるので, 押してもチェックや入力欄が反応しないようにする
  document.addEventListener('click', (ev) => { if (ev.target.closest?.('.tip')) ev.preventDefault(); }, true);
  $$('#snav button').forEach((b) => b.addEventListener('click', () => { $('#snav-q').value = ''; showSection(b.dataset.sec); }));
  $('#snav-q').addEventListener('input', (ev) => settingsFind(ev.target.value));
  $$('[data-close]').forEach((b) => b.addEventListener('click', () => b.closest('dialog').close()));
  $('#settings-dlg').addEventListener('close', () => refresh());
  $('#btn-dlg').addEventListener('click', () => setDlgHidden(!S.dlgHidden));
  // 画像そのもの (会話欄・ボタン以外) のクリックでも出し入れ
  $('#stage').addEventListener('click', (ev) => {
    if (ev.target.closest('.dialogue, .stage-tools, .stage-top, button')) return;
    setDlgHidden(!S.dlgHidden);
  });
  document.addEventListener('keydown', (ev) => {
    if (ev.key !== 'h' && ev.key !== 'H') return;
    if (ev.ctrlKey || ev.metaKey || ev.altKey || ev.target.closest?.('input, textarea, select, dialog[open]')) return;
    setDlgHidden(!S.dlgHidden);
  });
  if (window.ResizeObserver) new ResizeObserver(fitDialogueSpace).observe($('#dialogue'));
  applyUi();
  $('#btn-prompt').addEventListener('click', () => {
    const d = $('#prompt-drawer');
    d.hidden = !d.hidden;
    if (!d.hidden) { S.pdSpoil = false; fillPromptDrawer(S.current); }
    else S.pdPin = false;
  });
  $('#pd-close').addEventListener('click', () => { $('#prompt-drawer').hidden = true; S.pdPin = false; pdToBody(); });
  $('#jp-close').addEventListener('click', () => { $('#jobs-panel').hidden = true; });
  $('#jp-cancel-all').addEventListener('click', async () => {
    const r = await api('/api/job/cancel', { all: true });
    toast(`${r.cancelled}件を取り消しました`);
    renderJobs();
  });
  $('#jp-test').addEventListener('click', async () => {
    try {
      const r = await api('/api/comfy/info', {});
      toast(`接続OK: ${r.url}（チェックポイント ${(r.checkpoints || []).length}件）${r.warning ? ' ⚠ ' + r.warning : ''}`, 'ok');
    } catch (e) { toast(e.message, 'err'); }
  });
  $('#pd-load').addEventListener('click', async () => {
    try {
      const r = await api('/api/prompt' + (tid() ? '?character=' + encodeURIComponent(tid()) : ''));
      setBlocks(r);
      $('#pd-src').textContent = '今の状態から組み立て';
    } catch (err) { toast(err.message, 'err'); }
  });
  $('#pd-save').addEventListener('click', saveBlocks);
  $('#pd-spoil').addEventListener('click', () => { S.pdSpoil = !S.pdSpoil; renderParts(); });
  $('#pd-reset').addEventListener('click', () => {
    if (!S.pd) return;
    S.pd.parts.forEach((p) => { p.pos = p.pos0; p.neg = p.neg0; });
    renderParts();
    $('#pd-pos').value = S.pd.basePos; $('#pd-neg').value = S.pd.baseNeg;
  });
  $('#pd-trial').addEventListener('click', trialFromDrawer);
  $('#pd-regen').addEventListener('click', () => genFromDrawer());
  $('#btn-regen').addEventListener('click', async () => {
    if (!S.current || !S.current.pos) return toast('再生成できる記録がありません');
    try { const r = await api('/api/generate', { entry: S.current.id }); trackJob(r.job); } catch (e) { toast(e.message, 'err'); }
  });
  $('#btn-reroll').addEventListener('click', async () => {
    if (!S.current || !S.current.pos) return toast('表示中の記録がありません');
    try {
      const r = await api('/api/reroll', { entry: S.current.id });
      showEntry(r.entry, false);
      setImage(r.entry.image);
      await refresh();
    } catch (e) { toast(e.message, 'err'); }
  });
  $('#btn-album').addEventListener('click', () => openAlbumOf($('#stage-img').dataset.rel));
  $('#btn-line-edit').addEventListener('click', () => openLineEdit(S.current));
  $('#btn-snap').addEventListener('click', async () => {
    try { const r = await api('/api/generate', withT({})); showEntry(r.entry, false); if (r.job) trackJob(r.job); await refresh(); } catch (e) { toast(e.message, 'err'); }
  });
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
}

async function init() {
  bind();
  try { await loadBoot(); } catch (e) { toast('サーバに接続できません: ' + e.message, 'err'); return; }
  if (S.boot.lab_applied) labApplied(S.boot.lab_applied);     // NSFW の確かめ用の起動で直して持ち帰ったプロンプトを取り込んだ
  if (PHONE) {                        // スマホ用の入り口: 家の画面を取らない・在席にしない. スマホだけを出す
    document.body.classList.add('phone-only');
    if ('serviceWorker' in navigator && window.isSecureContext) navigator.serviceWorker.register('/sw.js').catch(() => { /* 通知なしで使う */ });
    document.title = 'Comfy LIFE スマホ';
    uiLive();                         // 排他の外なので, 見え方の設定もそのまま書ける
    await refresh();
    openChat();
    setInterval(refresh, 30000);
    return;
  }
  try { await api('/api/claim', {}); if (CLIENT_BC) CLIENT_BC.postMessage({ claim: CLIENT_ID }); } catch (e) { /* 古いサーバ */ }
  uiLive();
  if (S.boot.lab) labInit();          // 🧪 NSFW の確かめ用 (tools/nsfw_lab.py で起動したときだけ)
  await refresh();
  if (T()) showTab('with');
  try { const r = await api('/api/visit', {}); if (r.result) handleActResult(r.result); } catch (e) { toast(e.message, 'err'); }
  tickClock();
  setInterval(tickClock, 1000);
  setInterval(refresh, 30000);
  let fresh = false;
  try { fresh = sessionStorage.getItem('kurashi_new_world') === '1'; sessionStorage.removeItem('kurashi_new_world'); } catch (e) { /* なし */ }
  if (fresh && confirm('新しいワールドです。キャラメイキング（いくつかの質問に答えて、あなたのスキル・所持金などを決める）をしますか？\n（あとからでも、設定 → あなた でできます）')) await openSettings('player');
}
init();

/* ---------------------------------------------------------------- 雀荘のフリー卓 (一人で. core/freetable.py)
   店に着いていれば, 外出中の覆いに「卓に着く」の欄 (長さ・レート・祝儀・決まり). 打っている間は「一人で」のタブに盤.
   成績 (牌譜屋のような順位率・和了率など) は欄の「📊 成績」から */
function freeSel(o) {
  if (!S.freeSel) {
    const last = o.last || {};
    S.freeSel = { length: last.length || 'hanchan', rate: last.rate || o.rates[0].id, chip: last.chip == null ? '' : String(last.chip),
      rules: Object.assign({}, last.rules || {}) };
  }
  return S.freeSel;
}
function freeCard() {
  const o = (S.view.free || {}).offer;
  if (!o) return '';
  const hasStats = (S.view.free || {}).has_stats;
  const sel = freeSel(o);
  const rate = o.rates.find((r) => r.id === sel.rate) || o.rates[0];
  const fee = (o.fee || {})[sel.length] || 0;
  const chipNow = sel.chip === '' ? rate.chip : +sel.chip;
  const pick = (label, val, opts, set) => h('label', { class: 'ff-opt' }, label + ' ', h('select', { disabled: S.busy, onchange: (e) => { set(e.target.value); renderAway(); } },
    opts.map(([v, l]) => h('option', { value: String(v), selected: String(v) === String(val) }, l))));
  const start = async () => {
    if (S.busy) return;
    S.busy = true;
    try { await api('/api/free/start', { length: sel.length, rate: sel.rate, chip: sel.chip === '' ? null : +sel.chip, rules: sel.rules }); S.gameResult = null; }
    catch (e) { toast(e.message, 'err'); }
    finally { S.busy = false; await refresh(); }
  };
  return h('div', { class: 'shop-card free-card' },
    h('div', { class: 'shop-head' }, h('b', {}, `🀄 ${o.label}のフリー卓`), h('span', { class: 'muted small' }, '店の客 3 人と同じ卓で（顔ぶれは毎回替わる）')),
    h('div', { class: 'ff-opts tbl-opts' },
      pick('長さ', sel.length, o.lengths.map((x) => [x.id, x.label]), (v) => { sel.length = v; }),
      pick('レート', sel.rate, o.rates.map((r) => [r.id, r.yen ? `${r.label}（1,000 点 ${r.yen.toLocaleString()}円）` : r.label]), (v) => { sel.rate = v; }),
      rate.yen ? pick('祝儀', sel.chip, [['', `レートの標準（1 枚 ${rate.chip.toLocaleString()}円）`], ...o.chips.map((c) => [c, c ? `1 枚 ${c.toLocaleString()}円` : 'なし'])], (v) => { sel.chip = v; }) : ''),
    h('details', { open: !!S.freeRulesOpen, ontoggle: (e) => { S.freeRulesOpen = e.target.open; } },
      h('summary', { class: 'small' }, '決まり（' + (o.rules || []).map((r) => { const c = r.choices.find((x) => String(x.id) === String(sel.rules[r.id])); return `${r.label.replace(/（.*）/, '')} ${c ? c.label : ''}`; }).join('・') + '）'),
      h('div', { class: 'ff-opts tbl-opts' }, (o.rules || []).map((r) => pick(r.label, sel.rules[r.id], r.choices.map((c) => [c.id, c.label]), (v) => { sel.rules[r.id] = v; })))),
    h('div', { class: 'muted small' }, `ゲーム代 ${fee.toLocaleString()}円` + (o.top_prize ? '（トップはもう 1 回分）' : '')
      + (rate.yen ? (chipNow ? '・祝儀は赤・裏・一発 1 枚（役満はツモ 5 枚オール・ロン 10 枚）・トビ賞 1 枚' : '・祝儀なし') : '・賭けなし')),
    o.why ? h('div', { class: 'small down' }, o.why) : '',
    h('div', { class: 'row', style: 'gap:6px;justify-content:center;margin-top:6px;flex-wrap:wrap' },
      h('button', { class: 'btn small primary', disabled: S.busy || !!o.why, onclick: start }, '卓に着く'),
      hasStats ? h('button', { class: 'btn small', onclick: () => { S.freeStats = !S.freeStats; renderAway(); } }, S.freeStats ? '成績を閉じる' : '📊 成績') : ''),
    S.freeStats ? freeStatsEl() : '');
}
/* 成績 (牌譜屋のような): 長さ・レートで絞る. 開いたとき・対局が増えたときにサーバから取る */
function freeStatsEl(inInfo) {           // inInfo: 情報タブの中 (見出しは外側にあるので省く)
  const F = S.freeStatsQ = S.freeStatsQ || { length: '', rate: '', data: null, key: null };
  const key = `${F.length}|${F.rate}|${(S.view.free || {}).n_games}`;
  if (F.key !== key) {
    F.key = key;
    api('/api/free/stats', { length: F.length || null, rate: F.rate || null }).then((r) => { F.data = r; renderAway(); renderInfo(); }).catch((e) => toast(e.message, 'err'));
  }
  const d = F.data;
  if (!d) return h('div', { class: 'muted small' }, '成績を読み込み中…');
  const s = d.stats;
  const pc = (v) => (v == null ? '—' : `${v}%`);
  const yen2 = (v) => `${v > 0 ? '+' : ''}${(v || 0).toLocaleString()}円`;
  const sel = (val, opts, set) => h('select', { onchange: (e) => { set(e.target.value); renderAway(); renderInfo(); } },
    opts.map(([v, l]) => h('option', { value: v, selected: v === val }, l)));
  const row = (pairs) => h('div', { class: 'free-stats-row' }, pairs.map(([k, v]) => h('div', { class: 'fs-cell' }, h('div', { class: 'muted small' }, k), h('b', {}, v))));
  return h('div', { class: 'free-stats' },
    h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap;align-items:center' }, inInfo ? '' : h('b', {}, '📊 麻雀の成績（フリー卓）'),
      sel(F.length, [['', '東風・半荘'], ...d.lengths.map((x) => [x.id, x.label])], (v) => { F.length = v; }),
      sel(F.rate, [['', 'すべてのレート'], ['bet', 'レートありだけ'], ...d.rates.map((x) => [x.id, x.label])], (v) => { F.rate = v; })),
    s.games || s.abandoned ? [
      row([['対局数', `${s.games}`], ['平均順位', s.avg_rank == null ? '—' : s.avg_rank.toFixed(2)], ['1 位率', pc(s.rank_rate[0])], ['2 位率', pc(s.rank_rate[1])],
        ['3 位率', pc(s.rank_rate[2])], ['4 位率', pc(s.rank_rate[3])], ['トビ率', pc(s.tobi)], ['途中で抜けた', `${s.abandoned}`]]),
      row([['局数', `${s.hands}`], ['和了率', pc(s.win)], ['放銃率', pc(s.deal_in)], ['ツモ率', pc(s.tsumo)], ['ダマ率', pc(s.dama)],
        ['立直率', pc(s.riichi)], ['副露率', pc(s.call)], ['流局率', pc(s.draw)], ['流局時聴牌率', pc(s.draw_tenpai)]]),
      row([['平均打点', s.avg_win == null ? '—' : s.avg_win.toLocaleString()], ['平均放銃', s.avg_deal == null ? '—' : s.avg_deal.toLocaleString()],
        ['役満', `${s.yakuman}`], ['最高得点', s.best == null ? '—' : s.best.toLocaleString()], ['成績の合計', `${s.score > 0 ? '+' : ''}${s.score.toFixed(1)}`],
        ['勝ち負け', yen2(s.money)], ['祝儀', `${s.chips > 0 ? '+' : ''}${s.chips} 枚`], ['ゲーム代', `${(s.fee || 0).toLocaleString()}円`], ['収支（ゲーム代こみ）', yen2(s.net)]]),
      h('div', { class: 'free-recent' }, h('span', { class: 'muted small' }, '最近の順位 '),
        s.recent.map((r) => h('span', { class: 'fr-rank r' + (r.abandoned ? 'x' : r.rank), title: fmtTime(r.t) }, r.abandoned ? '抜' : String(r.rank)))),
      h('details', {}, h('summary', { class: 'small' }, '最近の対局'),
        d.games.map((g) => h('div', { class: 'small' }, `${fmtTime(g.t)} ${g.place_label} ${g.length_label}・${g.rate_label}　`
          + (g.abandoned ? '途中で抜けた' : `${g.rank} 位 ${g.points.toLocaleString()}`) + (g.rate !== 'none' ? `　${yen2(g.money)}` : '')
          + `　（${(g.opps || []).join('・')}）`)))]
      : h('div', { class: 'muted small' }, 'この条件の対局はまだありません'));
}

/* ---------------------------------------------------------------- 情報タブ (12/05): 成績と記録をまとめる
   麻雀 (雀荘のフリー卓. freeStatsEl)・ミニゲーム (相手との勝ち負け. core/games.py の stats)・暮らし (見えている数だけ). 開くたびに取り直す */
async function loadInfo() {
  try { S.info = await api('/api/info', {}); } catch (e) { toast(e.message, 'err'); }
  renderInfo();
}
function renderInfo() {
  const box = $('#tab-info');
  if (!box || box.hidden) return;
  const d = S.info;
  if (!d) { box.replaceChildren(h('p', { class: 'muted' }, '読み込み中…')); return; }
  const RES = (x) => `${x.n} 回（勝ち ${x.win}・負け ${x.lose}` + (x.draw ? `・引き分け ${x.draw}` : '') + (x.quit ? `・やめた ${x.quit}` : '') + '）'
    + (x.rate != null ? `　勝率 ${x.rate}%` : '') + (x.avg_rank != null ? `　平均順位 ${x.avg_rank.toFixed(2)}` : '');
  const games = (d.games || []).length ? d.games.map((g) => h('details', { class: 'info-game' },
    h('summary', {}, h('b', {}, g.name), h('span', { class: 'muted small' }, '　' + RES(g))),
    g.by.map((b) => h('div', { class: 'small info-by' }, `${b.name}と　${RES(b)}　（最後 ${fmtTime(b.last)}）`))))
    : h('p', { class: 'muted small' }, 'まだ記録がありません（12/05 から、相手と遊んだミニゲームの勝ち負けを残しています）');
  const L = d.life || {};
  box.replaceChildren(
    h('div', { class: 'cat' }, h('div', { class: 'cat-title' }, '🀄 麻雀（雀荘のフリー卓）'),
      d.free ? freeStatsEl(true) : h('p', { class: 'muted small' }, 'まだ打っていません（一人で雀荘へ行くと、フリー卓で打てます）')),
    h('div', { class: 'cat' }, h('div', { class: 'cat-title' }, '🎲 ミニゲーム（相手と）'), games),
    h('div', { class: 'cat' }, h('div', { class: 'cat-title' }, '🏠 暮らし'),
      h('div', { class: 'free-stats-row' },
        [['始めてから', `${L.days} 日目`], ['日記', `${L.diary} 日分`], ['知っている人', `${L.people} 人`],
          ...(L.stages || []).map((x) => [x.label, `${x.n} 人`])].map(([k, v]) => h('div', { class: 'fs-cell' }, h('div', { class: 'muted small' }, k), h('b', {}, v))))));
}
