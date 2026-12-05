'use strict';
/* Comfy LIFE — ミニゲームの画面 (遊べる一覧・野球拳・あっち向いてホイ・麻雀・盤面ゲーム・ヨット・トランプ・花札).
   本体のゲームタブ (static/app.js) と単独版 (static/minigame_lab.html, tools/minigame_lab.py) の両方が使う. 同じ操作感を保つため, ここを一つだけにする.

   使う側が用意するもの (グローバル):
     h(tag, attrs, ...kids) / $(sel) / toast(msg, kind) と, 状態の入れ物 S.
       S.view.games = {list, current} (サーバの games.view), S.view.name (相手の名前), S.busy, S.gameHint / S.gameResult (出さないなら null).
     画面の要素 #tab-games.
     gameAct(path, body): 操作を送る (POST /api/game/start {game} / /api/game/move {...} / /api/game/quit) → 描き直す.
   renderGames() で描く. */

/* ---------------------------------------------------------------- games tab */
function renderGames() {
  if (S.freeOn && $('#free-box')) {        // 雀荘のフリー卓 (一人で. 本体の app.js が S.freeOn と #free-box を用意する)
    const fc = (S.view.free || {}).current;
    if (fc) { $('#free-box').replaceChildren(renderMahjong4(fc)); return; }
  }
  const gv = S.view.games;
  const box = $('#tab-games');
  const cur = gv.current;
  if (!cur) {
    if (S.frA && S.frA.timer) clearTimeout(S.frA.timer);
    S.frA = null;                                    // 一覧を見た: 次に始めたゲームの最初の並び (相手が先手) から見せる
    box.replaceChildren(
      S.gameResult ? h('div', { class: 'hint-bubble' }, S.gameResult) : '',
      forfeitPanel(gv),
      ...gv.list.map((g) => h('div', { class: 'game-card' },
        h('h4', {}, g.icon, g.name),
        h('p', {}, g.desc),
        g.why ? h('p', { class: 'muted' }, g.why) : '',
        g.table && g.base_ok ? tableOpts(g) : '',
        h('button', { class: 'btn primary', disabled: !g.ok || S.busy, title: g.ok ? '' : (g.why || '条件: ' + g.require),
          onclick: () => gameAct('/api/game/start', g.table ? { game: g.id, bout: { table: tblSel(g) } } : { game: g.id }) }, g.ok ? 'あそぶ' : '今は遊べません'),
        forfeitPicker(g, gv))),
      gv.list.length ? '' : h('p', { class: 'muted' }, 'ミニゲームがありません（設定 → ミニゲーム）'));
    return;
  }
  if (cur.kind === 'mahjong') { box.replaceChildren(boutBar(cur), renderMahjong(cur)); return; }
  if (cur.kind === 'mahjong4') { box.replaceChildren(boutBar(cur), renderMahjong4(cur)); return; }
  if (FRAME_KINDS.includes(cur.kind)) { box.replaceChildren(boutBar(cur), renderFramed(cur)); return; }
  if (cur.kind === 'numeron') { box.replaceChildren(boutBar(cur), renderNumeron(cur)); return; }
  if (cur.kind === 'speed') { box.replaceChildren(boutBar(cur), renderSpeed(cur)); spPoll(); return; }

  const name = S.view.name;
  let score;
  if (cur.kind === 'yakyuken' && cur.strip) {
    score = h('div', { class: 'score' },
      h('div', {}, h('div', { class: 'sc-who' }, 'あなたのライフ'),
        h('div', { class: 'val' }, '❤️'.repeat(Math.max(0, cur.lives)) + '🤍'.repeat(Math.max(0, cur.lives_max - cur.lives)))),
      h('div', { class: 'vs' }, `${cur.round}回戦`),
      h('div', {}, h('div', { class: 'sc-who' }, name), h('div', { style: 'font-size:13px' }, cur.stage_label || ''),
        h('div', { class: 'stage-dots' }, Array.from({ length: cur.stages }, (_, i) => h('i', { class: i <= cur.stage ? 'on' : '' })))));
  } else {
    score = h('div', { class: 'score' },
      h('div', {}, h('div', { class: 'sc-who' }, 'あなた'), h('div', { class: 'val' }, cur.me)),
      h('div', { class: 'vs' }, cur.kind === 'yakyuken' ? `${cur.round}回戦` : `先取 ${cur.target}`),
      h('div', {}, h('div', { class: 'sc-who' }, name), h('div', { class: 'val' }, cur.her)));
  }
  let q, btns;
  if (cur.phase === 'rps') {
    q = 'じゃん けん……';
    btns = h('div', { class: 'big-btns' }, Object.entries(cur.hands).map(([k, v]) =>
      h('button', { class: 'big-btn', disabled: S.busy, onclick: () => gameAct('/api/game/move', { hand: k }) }, v.icon, h('span', {}, v.name))));
  } else {
    q = cur.phase === 'me_point' ? 'あっち向いて……どこを指す？' : `${name}が指さしてくる！ どっちを向く？`;
    btns = h('div', { class: 'big-btns dirs' }, Object.entries(cur.dirs).map(([k, v]) =>
      h('button', { class: 'big-btn', disabled: S.busy, onclick: () => gameAct('/api/game/move', { dir: k }) }, v.icon, h('span', {}, v.name))));
  }
  box.replaceChildren(boutBar(cur), h('div', { class: 'board' },
    h('div', { class: 'board-head' }, h('b', {}, cur.name), h('div', { class: 'spacer' }),
      h('button', { class: 'btn ghost', disabled: S.busy, onclick: () => gameAct('/api/game/quit', {}) }, 'やめる')),
    score,
    S.gameHint ? h('div', { class: 'hint-bubble' }, '💭 ' + S.gameHint) : '',
    h('div', { class: 'prompt-q' }, q),
    btns));
}

/* ---- 相手の手を一手ずつ見せる (core/games.py の FRAME_KINDS・_snap).
   サーバは操作 1 回の間の途中の盤面 (frames: [{v, cap, w}]) を返す. 画面はそれを「相手の手の間隔」× w ずつ順に出し,
   出し終えてから今の盤面にする. 見せている間は操作できず, 相手の一言 (gameHint) も見せ終えてから.
   開き直した直後 (S.frA が undefined) の並びは見せ直さない. 一覧から始めたとき (null) と, 遊んでいる間の新しい並びは見せる */
const FRAME_KINDS = ['connect4', 'hex', 'reversi', 'yacht', 'koikoi', 'poker', 'blackjack', 'concentration', 'oldmaid', 'doubt', 'daifugo'];
function frameNow(cur) {
  const fr = cur.frames || [];
  const key = `${cur.id}|${cur.frame_id}`;
  let R = S.frA;
  if (!R || R.key !== key) {
    if (R && R.timer) clearTimeout(R.timer);
    S.frA = R = { key, i: R === undefined || mj4Speed() === 0 ? fr.length : 0, timer: null };
  }
  if (mj4Speed() === 0) R.i = fr.length;
  if (R.i >= fr.length) return null;
  if (!R.timer) {
    R.timer = setTimeout(() => { R.timer = null; if (S.frA === R) { R.i++; renderGames(); } }, Math.round(mj4Speed() * (fr[R.i].w || 1)));
  }
  return fr[R.i];
}
function renderFramed(cur) {
  const fr = frameNow(cur);
  const slot = cur.kind === 'yacht' ? 'yacht' : cur.kind === 'daifugo' ? 'dfg' : ['connect4', 'hex', 'reversi'].includes(cur.kind) ? 'board' : 'cards';
  const view = fr ? Object.assign({}, cur, { [slot]: fr.v }) : cur;
  const busy0 = S.busy, hint0 = S.gameHint;
  if (fr) { S.busy = true; S.gameHint = null; }         // 見せている間は押せない・一言はあとで
  let el;
  try {
    el = cur.kind === 'yacht' ? renderYacht(view) : slot === 'dfg' ? renderDaifugo(view) : slot === 'board' ? renderBoard(view) : renderCardGame(view);
  } finally { S.busy = busy0; S.gameHint = hint0; }
  if (fr) {
    const R = S.frA, left = (cur.frames || []).length - R.i;
    const cap = h('div', { class: 'rp-cap' }, h('span', {}, fr.cap || '…'),
      h('button', { class: 'btn small ghost', title: '相手の手を最後まで飛ばす', onclick: () => {
        if (R.timer) clearTimeout(R.timer);
        R.timer = null;
        R.i = (cur.frames || []).length;
        renderGames();
      } }, left > 1 ? `飛ばす（あと ${left}）` : '飛ばす'));
    const hd = el.querySelector('.board-head');
    if (hd) hd.after(cap); else el.prepend(cap);
  }
  el.append(h('div', { class: 'mj4-opts' }, speedPick('相手の手の間隔')));
  return el;
}
/* 相手の手の間隔 (4 人麻雀の捨てる間隔と同じ値. この端末に覚える) */
function speedPick(label) {
  const speed = mj4Speed();
  return h('span', { class: 'mj4-speed' }, h('span', { class: 'muted small' }, label),
    MJ4_SPEEDS.map(([v, l]) => h('button', { class: 'btn small' + (speed === v ? ' primary' : ''), onclick: () => {
      S.mj4Speed = v;
      try { localStorage.setItem('mj4Speed', String(v)); } catch (e) { /* 覚えられない端末 */ }
      renderGames();
    } }, l)));
}

/* ---- 卓のゲーム (3 人以上. S22 / S23 / S25): 長さ (東風戦 / 半荘・局数)・人数・CPU の強さ (家のゲーム機)・場代 (店) */
function tblSel(g) {
  S.tbl = S.tbl || {};
  if (!S.tbl[g.id]) {
    const last = g.table.last || {};                       // 前回始めたときの長さ・決まり・人数
    S.tbl[g.id] = { length: last.length || (g.table.lengths[0] || {}).id || 'tonpu', cpu: 'normal', seats: last.seats || g.table.seats,
      rules: Object.assign({}, last.rules || {}) };
  }
  return S.tbl[g.id];
}
function tableOpts(g) {
  const t = g.table, sel = tblSel(g);
  const fee = t.fee && t.fee[sel.length];
  const where = t.mode === 'video' ? '家のゲーム機で（空いた席は CPU）' : t.mode === 'real' ? `${t.place}の卓で（空いた席は常連）` : '';
  return h('div', { class: 'ff-opts tbl-opts' },
    h('label', { class: 'ff-opt' }, (t.length_label || '長さ') + ' ', h('select', { disabled: S.busy, onchange: (e) => { sel.length = e.target.value; renderGames(); } },
      t.lengths.map((x) => h('option', { value: x.id, selected: x.id === sel.length }, x.label)))),
    (t.seat_choices || []).length ? h('label', { class: 'ff-opt' }, '人数 ', h('select', { disabled: S.busy, onchange: (e) => { sel.seats = +e.target.value; } },
      t.seat_choices.map((x) => h('option', { value: x, selected: x === +sel.seats }, `${x} 人`)))) : '',
    t.cpu.length ? h('label', { class: 'ff-opt' }, 'CPU の強さ ', h('select', { disabled: S.busy, onchange: (e) => { sel.cpu = e.target.value; } },
      t.cpu.map((x) => h('option', { value: x.id, selected: x.id === sel.cpu }, x.label)))) : '',
    (t.rules || []).map((r) => h('label', { class: 'ff-opt' }, r.label + ' ', h('select', { disabled: S.busy,
      onchange: (e) => { sel.rules[r.id] = e.target.value; } },
      r.choices.map((c) => h('option', { value: String(c.id), selected: String(c.id) === String(sel.rules[r.id]) }, c.label))))),
    where ? h('span', { class: 'muted small' }, where + (fee ? `・場代 ${fee.toLocaleString()}円` : '')) : '');
}

/* ---- 罰ゲームと勝負の形 (core/forfeit.py): 始めるときに選ぶ・いまの勝負・約束になった罰と券 */
function ffSel(g) {
  S.ff = S.ff || {};
  if (!S.ff[g.id]) {
    const p = g.preset || {};
    S.ff[g.id] = { open: false, omakase: false, pens: [...(p.pens || [])], form: p.form || 'one', n: p.n || 3,
      opt: { money: '1000', date: '', call: '', ban: 'phone' } };
  }
  return S.ff[g.id];
}
function forfeitPicker(g, gv) {
  const o = gv.options;
  if (!o || !g.base_ok) return '';
  const sel = ffSel(g);
  const privOf = (id) => (o.pens.find((p) => p.id === id) || {}).privacy === 'private';
  const pens = g.table ? o.pens.filter((p) => p.privacy !== 'private') : o.pens;     // 卓のゲームは人前で遊ぶ: 人前でできる罰だけ
  sel.pens = sel.pens.filter((id) => pens.some((p) => p.id === id));
  const om = !!sel.omakase;            // 罰は相手が決める (forfeit.pick): 罰と中身は選ばず, 形だけ
  const hasPriv = !om && sel.pens.some(privOf);
  const forms = g.table ? o.forms.filter((f) => f.id === 'one') : o.forms;        // 卓のゲームは 1 試合の一発勝負だけ
  if (!forms.some((f) => f.id === sel.form)) sel.form = 'one';
  const rng = (o.forms.find((f) => f.id === sel.form) || {}).range || [0, 0];
  if (rng[1]) sel.n = Math.min(rng[1], Math.max(rng[0], Number(sel.n) || 3));
  const toggle = (id, on) => { sel.pens = on ? [...sel.pens, id] : sel.pens.filter((x) => x !== id); renderGames(); };
  const pick = (key, list, label) => h('label', { class: 'ff-opt' }, label + ' ',
    h('select', { disabled: S.busy, onchange: (e) => { sel.opt[key] = e.target.value; } },
      list.map(([v, t]) => h('option', { value: v, selected: String(sel.opt[key]) === String(v) }, t))));
  const opts = [];
  if (!om && sel.pens.includes('money')) opts.push(pick('money', [['treat', 'おごり（次の支払い）'], ...o.money.map((m) => [m, m.toLocaleString() + '円'])], '💴 お金'));
  if (!om && sel.pens.includes('date')) opts.push(pick('date', [['', 'おまかせ'], ...o.dates.map((d) => [d.id, d.name])], '🎡 勝ったら行く所'));
  if (!om && sel.pens.includes('callname')) {
    if (!sel.opt.call) sel.opt.call = o.calls[1] || o.calls[0];
    opts.push(pick('call', o.calls.map((c) => [c, c]), '🏷️ 負けたら呼ばせる名前'));
  }
  if (!om && sel.pens.includes('ban')) opts.push(pick('ban', Object.entries(o.bans), '🚫 禁止するもの'));
  // 脱ぐ段階 (S29): 既定の並び (設定 → なければゲームの定義) から, 足す・消す・並べ替える. 二人とも 段階の数 - 1 枚脱ぐ
  if (!sel.stages) sel.stages = JSON.parse(JSON.stringify(g.stages0 || []));
  const stg = !om && sel.pens.includes('strip') && sel.stages.length ? h('details', { class: 'ff-stages', open: !!sel.stagesOpen,
    ontoggle: (e) => { sel.stagesOpen = e.target.open; } },
    h('summary', {}, `👚 脱ぐ段階（${sel.stages.length - 1} 枚。あなたのライフも同じ数）`),
    stageEditor(sel.stages, o.stage_slots || {}, renderGames),
    h('div', { class: 'ff-opts' },
      h('label', { class: 'ff-pen' }, h('input', { type: 'checkbox', checked: !!sel.saveStages, disabled: S.busy,
        onchange: (e) => { sel.saveStages = e.target.checked; } }), '次からの既定にする'),
      h('button', { class: 'btn ghost', disabled: S.busy, onclick: () => { sel.stages = JSON.parse(JSON.stringify(g.stages0 || [])); renderGames(); } },
        'いまの既定に戻す'))) : '';
  const why = g.pub_why || (hasPriv && !o.private_ok ? '人前でできない罰（🔒）があるので、二人きりの家でだけ遊べます' : '');
  return h('details', { class: 'ff-pick', open: sel.open, ontoggle: (e) => { sel.open = e.target.open; } },
    h('summary', {}, '罰ゲーム・勝負の形を選んで遊ぶ'),
    h('label', { class: 'ff-pen' },
      h('input', { type: 'checkbox', checked: om, disabled: S.busy, onchange: (e) => { sel.omakase = e.target.checked; renderGames(); } }),
      `🎲罰ゲームは${S.view.name || '相手'}におまかせ`),
    om ? '' : h('div', { class: 'ff-pens' }, pens.map((p) => h('label', { class: 'ff-pen' },
      h('input', { type: 'checkbox', checked: sel.pens.includes(p.id), disabled: S.busy, onchange: (e) => toggle(p.id, e.target.checked) }),
      `${p.icon}${p.label}${p.privacy === 'private' ? '🔒' : ''}`))),
    opts.length ? h('div', { class: 'ff-opts' }, opts) : '',
    stg,
    h('div', { class: 'ff-opts' },
      h('label', { class: 'ff-opt' }, '勝負の形 ', h('select', { disabled: S.busy, onchange: (e) => { sel.form = e.target.value; renderGames(); } },
        forms.map((f) => h('option', { value: f.id, selected: f.id === sel.form }, f.label)))),
      rng[1] ? h('label', { class: 'ff-opt' }, 'n = ', h('input', { type: 'number', min: rng[0], max: rng[1], value: sel.n, disabled: S.busy,
        style: 'width:4em', onchange: (e) => { sel.n = Number(e.target.value); } })) : ''),
    why ? h('p', { class: 'muted' }, why) : '',
    h('p', { class: 'muted' }, om ? `何の罰にするかは${S.view.name || '相手'}が決める（決めた罰はお互いさま。乗り気でなければ罰なし）`
      : sel.pens.length ? (g.table ? `あなたと${S.view.name || '相手'}のどちらが上の順位で終わるかで決まる（罰はお互いさま）。受けるかは相手しだい`
        : '罰はお互いさま（あなたが負ければ、あなたが払う）。受けるかは相手しだい') : '罰なしで、勝負の形だけ変えて遊ぶ'),
    h('button', { class: 'btn', disabled: S.busy || !!why,
      onclick: () => gameAct('/api/game/start', { game: g.id, bout: Object.assign(om ? { omakase: true, form: sel.form, n: sel.n }
        : Object.assign({ pens: sel.pens, form: sel.form, n: sel.n, opt: sel.opt },
          sel.pens.includes('strip') && sel.stages && sel.stages.length ? { stages: sel.stages, save_stages: !!sel.saveStages } : {}),
        g.table ? { table: tblSel(g) } : {}) }) },
      'この組み合わせで遊ぶ'));
}
// 脱ぐ段階の並びを直す欄 (始める画面と, 設定 → ミニゲームの既定で共用). list をその場で書き換え, 形が変わったら rerender
function stageEditor(list, slots, rerender) {
  const MAX = 10;
  const move = (i, d) => { const [x] = list.splice(i, 1); list.splice(i + d, 0, x); rerender(); };
  return h('div', { class: 'stage-edit' },
    list.map((s, i) => h('div', { class: 'ff-opts stage-row' },
      h('span', { class: 'muted', style: 'min-width:2.5em' }, i ? `${i} 枚目` : 'はじめ'),
      h('input', { type: 'text', value: s.label || '', placeholder: i ? '名前（例: 上着を脱いだ）' : 'いつもの服', disabled: S.busy,
        style: 'width:11em', oninput: (e) => { s.label = e.target.value; } }),
      i ? h('input', { type: 'text', value: s.pos || '', placeholder: '画像に足すタグ', disabled: S.busy, style: 'width:14em',
        oninput: (e) => { s.pos = e.target.value; } }) : h('span', { class: 'muted' }, 'いまの服のまま'),
      i ? h('label', { class: 'ff-pen', title: '服のタグをこの段階のタグで置き換える' },
        h('input', { type: 'checkbox', checked: s.mode === 'replace', disabled: S.busy,
          onchange: (e) => { s.mode = e.target.checked ? 'replace' : 'add'; } }), '置き換え') : '',
      i ? h('details', { class: 'stage-off' }, h('summary', {}, '外す服' + ((s.off || []).length ? `（${s.off.map((k) => slots[k] || k).join('・')}）` : '')),
        Object.entries(slots).map(([k, v]) => h('label', { class: 'ff-pen' },
          h('input', { type: 'checkbox', checked: (s.off || []).includes(k), disabled: S.busy,
            onchange: (e) => { s.off = e.target.checked ? [...(s.off || []), k] : (s.off || []).filter((x) => x !== k); rerender(); } }), v))) : '',
      i > 1 ? h('button', { class: 'btn ghost', disabled: S.busy, title: '前へ', onclick: () => move(i, -1) }, '↑') : '',
      i && list.length > 2 ? h('button', { class: 'btn ghost', disabled: S.busy, title: '消す', onclick: () => { list.splice(i, 1); rerender(); } }, '✕') : '')),
    list.length < MAX ? h('button', { class: 'btn ghost', disabled: S.busy, onclick: () => { list.push({ label: '', mode: 'add', pos: '' }); rerender(); } },
      '＋ 段階を足す') : '',
    h('p', { class: 'muted' }, '段階は上から順に進みます。「外す服」は部品の組み合わせを着ているときだけ効きます（その区分の服を外して描く）。'));
}
function boutBar(cur) {
  const b = cur.bout;
  if (!b) return '';
  const name = S.view.name;
  const pens = (b.pens.map((p) => p.icon + p.label).join('・') || '罰なし') + (b.omakase ? '（おまかせ）' : '');
  let score = '';
  if (b.form === 'points' && b.hp) score = `持ち点 あなた ${Math.max(0, b.hp.me)} / ${name} ${Math.max(0, b.hp.her)}`;
  else if (b.form !== 'strip') score = `あなた ${b.score ? b.score.me : b.me} - ${b.score ? b.score.her : b.her} ${name}` + (b.form === 'n' ? `（${b.units}/${b.n} 回）` : '');
  return h('div', { class: 'bout-bar' }, h('span', {}, `${b.label}｜${pens}`), score ? h('span', { class: 'muted' }, score) : '',
    b.between ? h('button', { class: 'btn primary', disabled: S.busy, onclick: () => gameAct('/api/game/move', { act: 'next_unit' }) }, '次の勝負へ') : '');
}
/* 罰ゲームの約束・一日の禁止・券を文にする (ゲームタブ・関係性タブ・「一人で」のあなたの欄で共通).
   約束は勝ち負けで両方向に積もる (n 回勝負は負けるたび・前の勝負の分も期限まで残る) ので, 誰がするかときっかけを必ず添える.
   side: 'me' = あなたが受ける分だけ (あなたの欄) / 'her' = 相手が受ける分とあなたの券 (関係性) / 無し = 両方 (ゲームタブ).
   mine: あなたの持っている券も (ゲームタブは「券を使う」の欄で出すので false) */
function ffLines(f, name, side = null, mine = true) {
  const who = (x) => (x.who === 'me' ? 'あなた' : name);
  const on = (w) => !side || side === w;
  const owed = (x) => `${side ? '' : who(x) + 'がする: '}${x.label}（${side === 'me' ? name + 'と・' : ''}${x.from ? x.from + '・' : ''}あと ${x.days} 日）`;
  return [
    ...f.owed.filter((x) => on(x.who)).map(owed),
    ...f.day.filter((x) => on(x.who)).map((x) => `${side ? '' : who(x) + ': '}${x.label}（${side === 'me' ? name + 'と・' : ''}${x.until} まで）`),
    mine && on('her') && f.tickets ? `あなたが、${name}の「何でも言うことを聞く券」を ${f.tickets} 枚持っている` : '',
    on('me') && f.her_tickets ? `${name}が、あなたの「何でも言うことを聞く券」を ${f.her_tickets} 枚持っている` : ''].filter(Boolean);
}
function forfeitPanel(gv) {
  const f = gv.forfeit;
  if (!f) return '';
  const name = S.view.name;
  const rows = ffLines(f, name, null, false).map((t) => h('li', {}, t));
  let use = '';
  if (f.tickets) {
    S.ffReq = S.ffReq || f.requests[0].id;
    use = h('div', { class: 'ff-opts' }, `🎫 ${name}の券 ${f.tickets} 枚 `,
      h('select', { disabled: S.busy, onchange: (e) => { S.ffReq = e.target.value; } },
        f.requests.map((r) => h('option', { value: r.id, selected: r.id === S.ffReq }, r.name))),
      h('button', { class: 'btn', disabled: S.busy, onclick: () => gameAct('/api/forfeit/ticket', { req: S.ffReq }) }, '券を使う'));
  }
  if (!rows.length && !use) return '';
  return h('div', { class: 'game-card ff-panel' }, h('h4', {}, '🎯 罰ゲーム'), rows.length ? h('ul', {}, rows) : '', use);
}

/* ---- 脱ぐ罰の進み具合 (野球拳・麻雀共通) */
function stripScore(cur, mid) {
  return h('div', { class: 'score' },
    h('div', {}, h('div', { class: 'sc-who' }, 'あなたのライフ'),
      h('div', { class: 'val' }, '❤️'.repeat(Math.max(0, cur.lives)) + '🤍'.repeat(Math.max(0, cur.lives_max - cur.lives)))),
    h('div', { class: 'vs' }, mid),
    h('div', {}, h('div', { class: 'sc-who' }, S.view.name), h('div', { style: 'font-size:13px' }, cur.stage_label || ''),
      h('div', { class: 'stage-dots' }, Array.from({ length: cur.stages }, (_, i) => h('i', { class: i <= cur.stage ? 'on' : '' })))));
}

function boardHead(cur, extra) {
  const over = (cur.mj && cur.mj.over) || (cur.mj4 && cur.mj4.over) || (cur.dfg && cur.dfg.over) || (cur.board && cur.board.over);
  return h('div', { class: 'board-head' }, h('b', {}, cur.name), extra || '', h('div', { class: 'spacer' }),
    h('button', { class: 'btn ghost', disabled: S.busy, onclick: () => gameAct('/api/game/quit', {}) }, over ? '閉じる' : 'やめる'));
}

/* ---- 麻雀 */
const MJ_NUM = '一二三四五六七八九';
const MJ_HONOR = '東南西北白發中';
// 筒子・索子は柄で見分ける: 筒子は丸 (●) の並び, 索子は竹 (棒) の並び. 本物の牌と同じく, 数は並びの数そのもの.
// 3×3 のどこに置くか (0 が左上, 8 が右下). 角には小さく数字も添える (ひと目で数が読めるように)
const MJ_PIPS = { 1: [4], 2: [1, 7], 3: [0, 4, 8], 4: [0, 2, 6, 8], 5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8],
  7: [0, 1, 2, 3, 5, 6, 8], 8: [0, 1, 2, 3, 5, 6, 7, 8], 9: [0, 1, 2, 3, 4, 5, 6, 7, 8] };
const MJ_RED = { 1: [4], 5: [4], 7: [0, 1, 2], 9: [3, 4, 5] };          // 赤い粒 (本物の牌の配色にならう)
// 牌・札の絵 (static/img/. 麻雀牌は FluffyStuff/riichi-mahjong-tiles (CC0), 花札は Wikimedia Commons の一式 (CC BY-SA 4.0)).
// 絵が読み込めたら絵を出し (has-img), 読み込めなければ下の柄・文字の表示のまま
const MJ_IMG = ['Man', 'Pin', 'Sou'];
const MJ_HONOR_IMG = ['Ton', 'Nan', 'Shaa', 'Pei', 'Haku', 'Hatsu', 'Chun'];
// 一度読み込めた絵は, 描き直しのときすぐ has-img にする (読み込みを待つ一瞬, 文字の表示に戻ってちらつくため)
const IMG_OK = new Set();
function withImg(el, src) {
  const img = h('img', { class: 'face', alt: '', draggable: 'false', src });
  if (IMG_OK.has(src)) el.classList.add('has-img');
  img.addEventListener('load', () => { IMG_OK.add(src); el.classList.add('has-img'); });
  img.addEventListener('error', () => img.remove());
  el.append(img);
  return el;
}
function tileEl(t, o = {}) {
  const aka = t >= 34;                                     // 赤ドラ (34 赤五萬・35 赤五筒・36 赤五索. core/mahjong.py)
  if (aka) t = { 34: 4, 35: 13, 36: 22 }[t];
  const cls0 = `tile${o.small ? ' small' : ''}${o.hl ? ' hl' : ''}${o.dim ? ' dim' : ''}${o.drawn ? ' drawn' : ''}${aka ? ' aka' : ''}`;
  const attrs = (cls) => ({ class: `${cls0} ${cls}`, disabled: o.disabled, onclick: o.onclick, title: o.title || '' });
  const tag = o.onclick ? 'button' : 'div';
  if (t >= 27) return withImg(h(tag, attrs('z' + (t - 26)), h('span', { class: 't-top' }, MJ_HONOR[t - 27])), `/static/img/mahjong/${MJ_HONOR_IMG[t - 27]}.svg`);
  const n = t % 9 + 1, s = Math.floor(t / 9);
  const src = `/static/img/mahjong/${MJ_IMG[s]}${n}${aka ? '-Dora' : ''}.svg`;   // 赤ドラは字・筒・索を赤く塗った絵
  if (s === 0) return withImg(h(tag, attrs('m'), h('span', { class: 't-top' }, MJ_NUM[n - 1]), h('span', { class: 't-bot' }, '萬')), src);
  const kind = s === 1 ? 'p' : 's';
  const pos = MJ_PIPS[n], red = MJ_RED[n] || [];
  return withImg(h(tag, attrs(kind), h('span', { class: 't-num' }, String(n)),
    h('span', { class: `t-pips n${n}` }, Array.from({ length: 9 }, (_, i) => h('i', { class: pos.includes(i) ? (red.includes(i) ? 'on red' : 'on') : '' }))),
    h('span', { class: 'sr' }, `${n}${kind === 'p' ? '筒' : '索'}`)), src);
}
const tileBack = (small) => h('div', { class: 'tile back' + (small ? ' small' : '') });     // 裏は今の色のまま (絵の裏は赤が強いので)

/* 2 人麻雀: 相手の打牌は, あなたの打牌から「捨てる間隔」だけあけて出す (サーバは 1 回の操作で相手の打牌まで進める).
   出すまでは, 相手の新しい捨て牌・あなたのツモ牌・操作を出さない. 新しい局と開き直した直後はすぐ出す */
function mj2Anim(m) {
  const n = ((m.river || {}).a || []).length;
  let A = S.mj2A;
  if (!A || A.key !== m.hand_no) {
    if (A && A.timer) clearTimeout(A.timer);
    S.mj2A = { key: m.hand_no, seen: n, timer: null };
    return 0;
  }
  if (n < A.seen || mj4Speed() === 0) A.seen = n;
  if (n > A.seen) {
    if (!A.timer) A.timer = setTimeout(() => { A.timer = null; if (S.mj2A === A) { A.seen = n; renderGames(); } }, mj4Speed());
    return n - A.seen;
  }
  return 0;
}
function renderMahjong(cur) {
  const m0 = cur.mj, me = S.view.name;
  const hide = mj2Anim(m0);
  const m = hide ? Object.assign({}, m0, { river: Object.assign({}, m0.river, { a: m0.river.a.slice(0, m0.river.a.length - hide) }),
    drawn: null, can_tsumo: false, phase: 'a_turn', last: null,
    riichi: Object.assign({}, m0.riichi, { a: m0.riichi.a && (m0.riichi_at || {}).a != null && m0.riichi_at.a < m0.river.a.length - hide }) }) : m0;
  const turn = m.phase === 'p_turn' && !S.busy;
  const riichiMode = S.mjRiichi && turn && m.riichi_tiles.length;
  const discard = (t) => {
    const riichi = riichiMode;
    S.mjRiichi = false;
    gameAct('/api/game/move', { act: riichi ? 'riichi' : 'discard', tile: t });
  };
  const handTile = (t, drawn) => {
    const okRiichi = m.riichi_tiles.includes(t);
    const locked = m.riichi.p && !drawn;   // リーチ後はツモ切りのみ
    return tileEl(t, { drawn, onclick: () => discard(t), disabled: !turn || locked || (riichiMode && !okRiichi),
      hl: riichiMode && okRiichi, title: drawn ? 'ツモ牌' : '' });
  };
  const river = (who) => riverEl(m.river[who] || [], m.last && m.last.who === who ? (m.river[who] || []).length - 1 : -1, '',
    (m.riichi_at || {})[who]);
  let controls;
  if (m.phase === 'hand_end') {
    const r = m.result;
    const who = r.winner === 'p' ? 'あなた' : r.winner === 'a' ? me : null;
    controls = h('div', { class: 'mj-result' },
      h('div', { class: 'mj-res-head' }, who ? `${who}の${r.how}！` : '流局',
        r.han ? h('span', { class: 'han' }, r.yakuman ? '役満' : `${r.han}翻`) : ''),
      r.yaku && r.yaku.length ? h('div', { class: 'yaku' }, r.yaku.map(([n, v]) => h('span', {}, `${n} ${v >= 13 ? '' : v}`))) : '',
      h('div', { class: 'sc-who', style: 'margin:8px 0 4px' }, `${me}の手牌`),
      h('div', { class: 'hand small-hand' }, (m.her_hand || []).map((t) => tileEl(t, { small: true, hl: t === r.win_tile && r.winner === 'a' }))),
      h('div', { class: 'row', style: 'margin-top:10px;justify-content:center' },
        m.over ? h('button', { class: 'btn primary', disabled: S.busy, onclick: () => gameAct('/api/game/move', { act: 'next' }) },
          m.over === 'win' ? '🎉 勝利！ 閉じる' : '😵 敗北… 閉じる')
          : h('button', { class: 'btn primary', disabled: S.busy, onclick: () => gameAct('/api/game/move', { act: 'next' }) }, '次の局へ')));
  } else if (m.phase === 'p_ron') {
    controls = h('div', { class: 'row', style: 'justify-content:center' },
      h('span', { class: 'prompt-q' }, `${me}の捨て牌でロンできます`),
      h('button', { class: 'btn primary', disabled: S.busy, onclick: () => gameAct('/api/game/move', { act: 'ron' }) }, 'ロン！'),
      h('button', { class: 'btn', disabled: S.busy, onclick: () => gameAct('/api/game/move', { act: 'skip' }) }, '見送り'));
  } else {
    controls = h('div', { class: 'row', style: 'justify-content:center' },
      m.can_tsumo ? h('button', { class: 'btn primary', disabled: S.busy, onclick: () => gameAct('/api/game/move', { act: 'tsumo' }) }, 'ツモ！') : '',
      !m.riichi.p && m.riichi_tiles.length ? h('button', { class: 'btn' + (riichiMode ? ' primary' : ''), disabled: !turn,
        onclick: () => { S.mjRiichi = !S.mjRiichi; renderGames(); } }, riichiMode ? 'リーチ：切る牌を選ぶ（取消）' : 'リーチ') : '',
      h('span', { class: 'muted small' }, hide ? `${me}の番…` : m.riichi.p ? 'リーチ中（和了れる牌が来たらツモ）' : turn ? '切る牌を選んでください' : '…'));
  }
  return h('div', { class: 'board mj' },
    boardHead(cur, h('span', { class: 'muted small' }, `第${m.hand_no}局・親：${m.dealer === 'p' ? 'あなた' : me}`)),
    stripScore(cur, `残り${m.wall}枚`),
    h('div', { class: 'mj-row' }, h('span', { class: 'sc-who' }, me), m.riichi.a ? h('span', { class: 'riichi-badge' }, 'リーチ') : '',
      h('div', { class: 'hand backs' }, Array.from({ length: m.her_count }, () => tileBack(true)))),
    river('a'),
    h('div', { class: 'mj-center' }, h('span', { class: 'sc-who' }, 'ドラ表示'), (m.dora || []).map((t) => tileEl(t, { small: true }))),
    river('p'),
    h('div', { class: 'mj-row' }, h('span', { class: 'sc-who' }, 'あなた'), m.riichi.p ? h('span', { class: 'riichi-badge' }, 'リーチ') : ''),
    h('div', { class: 'hand' }, m.hand.map((t) => handTile(t, false)), m.drawn != null ? h('span', { class: 'gap' }) : '',
      m.drawn != null ? handTile(m.drawn, true) : ''),
    S.gameHint && !hide ? h('div', { class: 'hint-bubble', style: 'margin-top:10px' }, '💭 ' + S.gameHint) : '',
    h('div', { style: 'margin-top:10px' }, controls),
    h('div', { class: 'mj4-opts' }, speedPick('相手の手の間隔')));
}

/* 捨て牌: 1 行 6 枚で左詰め. 3 行目は最後まで続ける. hl: 光らせる牌の番号. yoko: リーチの宣言牌の番号 (横にする) */
function riverEl(tiles, hl, cls, yoko, giri) {
  const one = (t, k) => {
    const g = giri && giri.has(k);                  // ツモ切り (4 人麻雀): 暗く. 手出しは明るいまま
    const el = tileEl(t, { small: true, hl: k === hl, dim: g, title: (k === yoko ? 'リーチ宣言牌' : '') + (g ? (k === yoko ? '・' : '') + 'ツモ切り' : '') });
    return k === yoko ? h('span', { class: 'yoko' }, el) : el;
  };
  const rows = [tiles.slice(0, 6), tiles.slice(6, 12), tiles.slice(12)];
  return h('div', { class: 'river6 ' + (cls || '') }, rows.map((r, j) => r.length || j === 0
    ? h('div', { class: 'r6-row' }, r.map((t, k) => one(t, j * 6 + k))) : ''));
}

/* 4 人麻雀の捨て牌・鳴きを一人ずつ見せる. サーバは操作 1 回ぶんをまとめて進め, その順を steps で返す
   (打牌 {s, t, r: リーチ} / 鳴き {s, call, frm, ti: 鳴かれた牌の番号} / 槓 {s, call: ankan・kakan, k} / 和了 {s, win: ron・tsumo}).
   画面はそれを間隔をあけて 1 つずつ出す (自分のものはすぐ). 間隔はゲーム画面で選び, この端末に覚える */
const MJ4_SPEEDS = [[0, 'なし'], [300, '速い'], [700, 'ふつう'], [1200, 'ゆっくり']];
const MJ4_CALL = { pon: 'ポン', chi: 'チー', minkan: 'カン', ankan: 'カン', kakan: 'カン', ron: 'ロン', tsumo: 'ツモ' };
function mj4Speed() {
  if (S.mj4Speed == null) {
    let v = 700;
    try { const x = localStorage.getItem('mj4Speed'); if (x != null && x !== '' && !isNaN(+x)) v = +x; } catch (e) { /* 覚えられない端末 */ }
    S.mj4Speed = v;
  }
  return S.mj4Speed;
}
function mj4Anim(m) {
  const steps = m.steps || [];
  const key = `${m.step_id}|${m.round}|${m.wall}`;
  let A = S.mj4A;
  if (!A || A.key !== key) {
    if (A && A.timer) clearTimeout(A.timer);
    A = S.mj4A = { key, shown: 0, timer: null, born: Date.now(), first: true };
  }
  A.shown = Math.min(A.shown, steps.length);      // 間隔を「なし」にして出し切ったあとに, 前のタイマーが 1 つ進めても超えない
  while (A.shown < steps.length && (steps[A.shown].s === 0 || mj4Speed() === 0)) A.shown++;
  if (A.shown < steps.length && !A.timer) {
    const prev = A.shown > 0 ? steps[A.shown - 1] : null;
    let d = mj4Speed() * (prev && prev.r ? 2.2 : 1);              // リーチの宣言のあとは, 気づけるように間を長く
    if (A.first && S.mj4ClickAt && A.born - S.mj4ClickAt < 3000) d = Math.max(60, d - (A.born - S.mj4ClickAt));   // 返事を待った分は差し引く
    A.first = false;
    A.timer = setTimeout(() => { A.timer = null; if (S.mj4A === A) { A.shown++; renderGames(); } }, d);
  }
  const n = m.seats.length;
  const hide = Array(n).fill(0), riichiHide = Array(n).fill(false), meldHide = Array(n).fill(0), untake = new Set();
  for (let k = A.shown; k < steps.length; k++) {
    const st = steps[k];
    if (st.t != null) {
      hide[st.s]++;
      if (st.r) riichiHide[st.s] = true;
    } else if (st.call && st.call !== 'kakan') {
      meldHide[st.s]++;
      if (st.frm != null) untake.add(`${st.frm}:${st.ti}`);
    }
  }
  // 伏せた手の枚数 (サーバは操作を進め終えた枚数を返す) を, 見せた所まで戻す. 鳴き・槓 1 つで休んでいる時の手は 3 枚減る.
  // 見せた最後の手が鳴き・槓で, その人の打牌がまだ見えていなければ, 切る前の 1 枚も足す. 12/05 ユーザー「番が来るより早く手牌が短くなる」
  const handAdd = meldHide.map((x) => 3 * x);
  for (let i = 0; i < n; i++) {
    let last = null;
    for (let k = 0; k < A.shown; k++) if (steps[k].s === i) last = steps[k];
    if (last && last.call && steps.slice(A.shown).some((st) => st.s === i && st.t != null)) handAdd[i]++;
  }
  // 吹き出し: 見せた鳴き・リーチ・和了をその人の席に. 川を覆わないよう, 出てから少しのあいだだけ (リーチ 1.6 秒・鳴き 1.2 秒.
  // リーチ中は川の手前のリーチ棒で分かる. 12/05 ユーザー「リーチ出続けて川見えない」). 和了は結果の欄に書く
  const now = Date.now();
  A.at = A.at || {};
  const bubble = Array(n).fill(''), bubbleAge = Array(n).fill(0);
  let until = 0;
  for (let k = 0; k < A.shown; k++) {
    const st = steps[k];
    if (A.at[k] == null) A.at[k] = now;                           // その手を見せた時刻
    const life = st.r ? 1600 : 1200;
    const txt = st.t != null ? (st.r ? 'リーチ' : '') : (st.call || st.win) ? MJ4_CALL[st.call || st.win] : '';
    if (st.t != null) bubble[st.s] = '';
    if (txt && now - A.at[k] < life) { bubble[st.s] = txt; bubbleAge[st.s] = now - A.at[k]; until = Math.max(until, A.at[k] + life); }
  }
  if (until && !A.bubbleTimer) A.bubbleTimer = setTimeout(() => { A.bubbleTimer = null; if (S.mj4A === A) renderGames(); }, until - now + 30);
  let lastSeat = null, callout = '';
  for (let k = A.shown - 1; k >= 0; k--) {
    if (steps[k].t != null) { lastSeat = steps[k].s; break; }
  }
  if (!steps.length && m.last && m.last.t != null && !m.last.kan) lastSeat = m.last.who;
  const lastShown = A.shown > 0 ? steps[A.shown - 1] : null;
  if (lastShown && lastShown.call && lastShown.s !== 0) callout = `${m.seats[lastShown.s].name} ${MJ4_CALL[lastShown.call]}`;
  else if (lastShown && lastShown.r && lastShown.s !== 0) callout = `${m.seats[lastShown.s].name} リーチ`;
  // 点・供託・本場・局・残り・ドラは, まだ見せていない最初の手の直前の値 (サーバは精算まで済ませた値を返す)
  const before = A.shown < steps.length ? steps[A.shown].before || null : null;
  return { pending: A.shown < steps.length, hide, riichiHide, meldHide, untake, lastSeat, callout, bubble, bubbleAge, handAdd, before };
}
/* 自動和了・ツモ切り・鳴きなし (見せ終えてから. 同じ場面で二度は送らない) */
function mj4Auto(m) {
  const key = `${m.step_id}|${m.phase}|${m.wall}`;
  if (S.mj4AutoKey === key) return;
  const o = m.call_opts || {};
  let body = null;
  if (m.phase === 'p_call' && o.ron && S.mjAutoWin) body = { act: 'ron' };
  else if (m.phase === 'p_call' && !o.ron && S.mjNoCall) body = { act: 'pass' };
  else if (m.phase === 'p_turn' && m.can_tsumo && S.mjAutoWin) body = { act: 'tsumo' };
  else if (m.phase === 'p_turn' && !m.can_tsumo && S.mjTsumogiri && m.drawn != null && !m.seats[0].riichi) body = { act: 'discard', tile: m.drawn };
  if (!body) return;
  S.mj4AutoKey = key;
  setTimeout(() => { if (!S.busy) { S.mjRiichi = false; gameAct('/api/game/move', body); } else S.mj4AutoKey = null; }, 250);
}

/* 副露: 鳴いた牌は横に (上家から = 左端, 対面から = 2 枚目, 下家から = 右端). 加槓は横の牌に重ねる. 暗槓は両端を伏せる */
function meldEl(md) {
  const tiles = [...md.tiles];
  if (md.type === 'ankan') {
    return h('span', { class: 'meld' }, tileBack(true), tileEl(tiles[1], { small: true }), tileEl(tiles[2], { small: true }), tileBack(true));
  }
  const rest = [...tiles];
  rest.splice(rest.indexOf(md.called), 1);
  if (md.type === 'kakan') rest.splice(rest.indexOf(md.added), 1);
  const side = md.type === 'kakan'
    ? h('span', { class: 'yoko yoko2' }, tileEl(md.called, { small: true }), tileEl(md.added, { small: true }))
    : h('span', { class: 'yoko' }, tileEl(md.called, { small: true }));
  const at = md.rel === 3 ? 0 : md.rel === 2 ? 1 : rest.length;
  const els = rest.map((t) => tileEl(t, { small: true }));
  els.splice(at, 0, side);
  return h('span', { class: 'meld' }, els);
}

/* ---- 4 人麻雀 (S23・S24. core/mj4.py): 卓の形 (雀魂のように). 真ん中に局・残り・ドラの小さな欄, そのまわりに 4 人の川,
   その外に各自の手牌と副露. 席ごとの部品は「自分の席の向き」で組んで, 卓の真ん中を軸に 90 度ずつ回す (下家 -90・対面 180・上家 90).
   だから川も副露 (横にした牌) も, その人から見て正しい向き・同じ並びになる. 大きさはすべて 1 つの単位 --u (川の牌の幅) から:
   盤の幅と画面の高さの両方に収まる値. 名前・点は卓の四隅に回さずに出す. 和了・聴牌の手は, その人の席で実際に開く.
   家のゲーム機で遊ぶときはテレビの枠 */
function renderMahjong4(cur) {
  const m = cur.mj4;
  if (!m) return h('div', { class: 'board' }, boardHead(cur));
  const an = mj4Anim(m);
  if (!an.pending && !S.busy) mj4Auto(m);
  const pend = S.mj4Pend && S.mj4Pend.key === m.step_id ? S.mj4Pend : null;     // 押した牌: 返事を待たずに川へ
  const turn = m.phase === 'p_turn' && !S.busy && !an.pending && !pend;
  const bf = an.before;
  const pts = m.seats.map((s, i) => (bf ? bf.points[i] : s.points));
  const me = m.seats[0];
  const forbid = m.forbid || [];
  const riichiMode = S.mjRiichi && turn && m.riichi_tiles.length;
  const act = (body) => { S.mj4ClickAt = Date.now(); return gameAct('/api/game/move', body); };
  const discard = (t) => {
    const riichi = riichiMode;
    S.mjRiichi = false;
    S.mj4Pend = { key: m.step_id, t, giri: t === m.drawn };
    renderGames();
    act({ act: riichi ? 'riichi' : 'discard', tile: t });
  };
  const res = m.phase === 'hand_end' && !an.pending ? m.result : null;
  // 開いた手: 和了 (和了牌は離す) と流局の聴牌. 席の番号 → {tiles, win}
  const opened = {};
  for (const w of (res && res.wins) || []) {
    const hand = [...(w.hand || [])];
    const k = hand.indexOf(w.win_tile);
    if (k >= 0) hand.splice(k, 1);
    opened[w.winner] = { tiles: hand, win: w.win_tile };
  }
  for (const o of (res && res.open) || []) if (o.seat != null && !opened[o.seat]) opened[o.seat] = { tiles: o.hand, win: null };
  const handTile = (t, drawn) => {
    const okRiichi = m.riichi_tiles.includes(t);
    const k = MJ_AKA[t] != null ? MJ_AKA[t] : t;
    return tileEl(t, { drawn, onclick: () => discard(t), disabled: !turn || (me.riichi && !drawn) || (riichiMode && !okRiichi) || forbid.includes(k),
      hl: riichiMode && okRiichi, title: drawn ? 'ツモ牌' : forbid.includes(k) ? '喰い替えになるので切れません' : '' });
  };
  const melds = (i) => (m.seats[i].melds || []).slice(0, Math.max(0, (m.seats[i].melds || []).length - an.meldHide[i])).map(meldEl);
  const river = (i) => {
    const s = m.seats[i];
    const all = (s.river || []).slice(0, Math.max(0, (s.river || []).length - an.hide[i]));
    if (i === 0 && pend) all.push(pend.t);
    const taken = new Set((s.taken || []).filter((x) => !an.untake.has(`${i}:${x}`)));
    const giri0 = new Set(s.tsumogiri || []);
    if (i === 0 && pend && pend.giri) giri0.add(all.length - 1);
    const shown = [], giri = new Set();
    let yoko = -1;
    const wantYoko = s.riichi_at != null && !an.riichiHide[i];
    all.forEach((t, idx) => {
      if (taken.has(idx)) return;
      if (wantYoko && idx >= s.riichi_at && yoko < 0) yoko = shown.length;      // 宣言牌が鳴かれたら, 次の牌を横に
      if (giri0.has(idx)) giri.add(shown.length);
      shown.push(t);
    });
    const hl = (i === 0 && pend) ? shown.length - 1 : an.lastSeat === i && all.length && !taken.has(all.length - 1) ? shown.length - 1 : -1;
    return riverEl(shown, hl, '', yoko, giri);
  };
  // ほかの人の手: 伏せた牌 (和了・聴牌なら開く) と副露. 自分の席の向きで左から右へ (副露は右端)
  const oppHand = (i) => {
    const s = m.seats[i];
    const op = opened[i];
    const ms = melds(i);
    const body = op ? [op.tiles.map((t) => tileEl(t, { small: true })), op.win != null ? [h('span', { class: 'gap' }), tileEl(op.win, { small: true, hl: true })] : '']
      : Array.from({ length: s.count + an.handAdd[i] }, () => tileBack(true));
    return h('div', { class: 'mjt-hand' + (op ? ' open' : '') }, body, ms.length ? h('span', { class: 'gap' }) : '', ms);
  };
  const ROT = { bottom: 0, right: -90, top: 180, left: 90 };
  const sides = m.seats.map((s, i) => h('div', { class: 'mjt-side', style: `transform: rotate(${ROT[s.pos]}deg)` },
    s.riichi && !an.riichiHide[i] ? h('div', { class: 'mjt-stick', title: 'リーチ棒' }) : '',
    h('div', { class: 'mjt-river' }, river(i)),
    i === 0 ? '' : oppHand(i)));
  const label = (s, i) => h('div', { class: `mjt-lab ${s.pos}` + (s.dealer ? ' dealer' : '') + (m.phase === 'p_turn' && i === 0 ? ' turn' : '') },
    h('div', {}, h('b', { class: 'mjt-wind' }, s.wind), ' ', h('b', {}, s.name)),
    h('div', { class: 'mjt-pts' }, pts[i].toLocaleString(),
      i === 0 ? '' : h('span', { class: 'mjt-diff ' + (pts[i] > pts[0] ? 'up' : pts[i] < pts[0] ? 'down' : '') },
        `（${pts[i] === pts[0] ? '±0' : (pts[i] > pts[0] ? '+' : '−') + Math.abs(pts[i] - pts[0]).toLocaleString()}）`)));     // リーチは川の手前のリーチ棒と吹き出しで
  const bubbles = res ? [] : m.seats.map((s, i) => (an.bubble[i] ? h('div', { class: 'mjt-bubble ' + s.pos + (an.bubble[i] === 'リーチ' ? ' riichi' : ''),
      style: `animation-delay: -${an.bubbleAge[i]}ms` }, an.bubble[i]) : ''));     // 結果を出している間は欄に書いてある
  const center = h('div', { class: 'mjt-center' },
    h('div', { class: 'mjt-round' }, String(bf ? bf.round : m.round).replace(/・\d+本場$/, '')),
    h('div', { class: 'mjt-sticks' }, `${(bf ? bf.honba : m.honba) || 0}本場`,
      h('span', { class: 'mjt-kyo', title: '供託（リーチ棒）' }, `供託 ${(bf ? bf.sticks : m.sticks) || 0}`)),
    h('div', { class: 'mjt-info' }, `残り ${bf ? bf.wall : m.wall}`),
    h('div', { class: 'mjt-dora' }, (m.dora || []).slice(0, bf ? bf.dora : undefined).map((t) => tileEl(t, { small: true }))));
  // 局の結果は卓の真ん中に重ねる (開いた手は外側の席に見えたまま. 盤の下に足すと「次の局へ」が画面の外に出た)
  const table = h('div', { class: 'mjt' }, center, sides, m.seats.map(label), bubbles, res ? h('div', { class: 'mjt-result' }, mj4Result(m)) : '');

  const btn = (label2, body, primary) => h('button', { class: 'btn' + (primary ? ' primary' : ''), disabled: S.busy, onclick: () => act(body) }, label2);
  const tilesBtn = (label2, tiles, body) => h('button', { class: 'btn mj4-callbtn', disabled: S.busy, onclick: () => act(body) },
    label2, h('span', { class: 'mj4-calltiles' }, tiles.map((t) => tileEl(t, { small: true }))));
  let controls;
  if (an.pending) {
    controls = h('div', { class: 'row', style: 'justify-content:center' }, h('span', { class: 'muted small' }, an.callout || '…'));
  } else if (res) {
    controls = h('div', { class: 'row', style: 'justify-content:center' }, h('span', { class: 'muted small' }, '手は卓の上で開いています'));
  } else if (m.phase === 'p_call') {
    const o = m.call_opts || {};
    const who = m.last ? m.seats[m.last.who].name : '';
    const t = m.last ? m.last.t : null;
    controls = h('div', { class: 'row', style: 'justify-content:center;flex-wrap:wrap;gap:6px' },
      h('span', { class: 'prompt-q' }, o.chankan ? `${who}の槓で槍槓できます` : o.ron ? `${who}の捨て牌でロンできます` : `${who}の捨て牌を鳴けます`),
      o.ron ? btn(o.chankan ? '槍槓！' : 'ロン！', { act: 'ron' }, true) : '',
      (o.pon || []).map((u, k) => tilesBtn('ポン', [...u, t], { act: 'pon', idx: k })),
      (o.chi || []).map((u, k) => tilesBtn('チー', [...u, t].sort((a, b) => mjKind(a) - mjKind(b)), { act: 'chi', idx: k })),
      (o.kan || []).map((u, k) => tilesBtn('カン', [...u, t], { act: 'minkan', idx: k })),
      btn('見送り', { act: 'pass' }));
  } else {
    controls = h('div', { class: 'row', style: 'justify-content:center;flex-wrap:wrap;gap:6px' },
      m.can_tsumo && !pend ? btn('ツモ！', { act: 'tsumo' }, true) : '',
      turn && m.kyuushu ? btn('九種九牌（流す）', { act: 'kyuushu' }) : '',
      turn ? (m.ankan || []).map((k) => tilesBtn('暗槓', [k, k, k, k], { act: 'ankan', kind: k })) : '',
      turn ? (m.kakan || []).map((k) => tilesBtn('加槓', [k], { act: 'kakan', kind: k })) : '',
      !me.riichi && m.riichi_tiles.length ? h('button', { class: 'btn' + (riichiMode ? ' primary' : ''), disabled: !turn,
        onclick: () => { S.mjRiichi = !S.mjRiichi; renderGames(); } }, riichiMode ? 'リーチ：切る牌を選ぶ（取消）' : 'リーチ（1,000 点）') : '',
      h('span', { class: 'muted small' }, (m.furiten ? 'フリテン・' : '') + (me.riichi ? 'リーチ中（和了れる牌が来たらツモ）'
        : turn ? (forbid.length ? '切る牌を選んでください（喰い替えはできません）' : '切る牌を選んでください') : '…')));
  }
  // 自分の手: 和了ったら和了牌を離して開く. 押した牌は返事を待たずに抜く
  const myOpen = opened[0];
  let mine;
  if (myOpen) {
    mine = [myOpen.tiles.map((t) => tileEl(t, {})), myOpen.win != null ? [h('span', { class: 'gap' }), tileEl(myOpen.win, { hl: true })] : ''];
  } else {
    let hand = [...m.hand];
    let drawn = m.drawn != null && !an.pending ? m.drawn : null;
    if (pend) {
      if (drawn === pend.t) drawn = null;
      else {
        const k = hand.indexOf(pend.t);
        if (k >= 0) { hand.splice(k, 1); if (drawn != null) { hand.push(drawn); hand.sort((a, b) => mjSort(a) - mjSort(b)); drawn = null; } }
      }
    }
    mine = [hand.map((t) => handTile(t, false)), drawn != null ? [h('span', { class: 'gap' }), handTile(drawn, true)] : ''];
  }
  const myMelds = melds(0);
  const onRight = (ev) => {
    ev.preventDefault();
    if (S.busy || an.pending || pend) return;
    if (m.phase === 'p_call') {
      if ((m.call_opts || {}).ron) { toast('ロンできます（見送るときは「見送り」で）', 'err'); return; }
      act({ act: 'pass' });
    } else if (turn && m.drawn != null && !riichiMode) {
      if (m.can_tsumo) { toast('ツモ和了できます（切るときは牌を押して）', 'err'); return; }
      if (forbid.includes(mjKind(m.drawn))) return;
      discard(m.drawn);
    }
  };
  return h('div', { class: 'board mj mj4' + (m.mode === 'video' ? ' tv-frame' : ''), oncontextmenu: onRight },
    boardHead(cur, h('span', { class: 'muted small' }, `${m.length}・${m.mode === 'video' ? 'ゲーム機' : '卓'}` + (m.rules ? `・${m.rules}` : ''))),
    table,
    h('div', { class: 'hand mj4-myhand' }, mine, myMelds.length ? h('span', { class: 'mj4-mymelds' }, myMelds) : ''),
    h('div', { class: 'mj4-ctl' }, controls),
    mj4Opts());
}
const MJ_AKA = { 34: 4, 35: 13, 36: 22 };
const mjKind = (t) => (MJ_AKA[t] != null ? MJ_AKA[t] : t);
const mjSort = (t) => mjKind(t) * 2 + (t >= 34 ? 1 : 0);          // 並べる順 (赤ドラは同じ 5 の後ろ. core/mahjong.py の sort_key)

/* 局の結果: 和了 (ダブロンは並べる)・流局・途中流局. 手は卓の上 (その人の席) で開くので, ここは役と点の動きだけ.
   試合の終わりは順位・素点・ウマオカ込みの成績 */
function mj4Result(m) {
  const r = m.result;
  const winEl = (w) => h('div', { class: 'mj4-win' },
    h('div', { class: 'mj-res-head' }, `${w.winner_name}の${w.how}！` + (w.from_name ? `（${w.from_name}から）` : ''),
      h('span', { class: 'han' }, w.yakuman ? w.limit : `${w.fu}符 ${w.han}翻` + (w.limit ? `・${w.limit}` : ''))),
    h('div', { class: 'yaku' }, (w.yaku || []).map(([n, v]) => h('span', {}, `${n} ${v >= 13 ? '' : v}`))),
    w.pao_name ? h('div', { class: 'muted small' }, `包: ${w.pao_name}（${w.pao_yaku}）`) : '');
  const reason = r.how === '途中流局' ? `途中流局（${r.reason}）` : r.reason === '流し満貫'
    ? `流局・流し満貫（${(r.nagashi || []).map((i) => m.seats[i].name).join('・')}）` : '流局';
  return h('div', { class: 'mj-result' },
    (r.wins || []).length ? (r.wins || []).map(winEl) : h('div', { class: 'mj-res-head' }, reason),
    r.tenpai && !(r.wins || []).length ? h('div', { class: 'muted small' }, '聴牌: ' + (m.seats.filter((s, i) => r.tenpai[i]).map((s) => s.name).join('・') || 'なし') + '（手は卓の上で開いています）') : '',
    h('div', { class: 'mj4-moves' }, m.seats.map((s, i) => h('span', {}, `${s.name} ${r.moved[i] > 0 ? '+' : ''}${r.moved[i].toLocaleString()}`))),
    m.final ? h('div', { class: 'mj4-final' }, h('b', {}, `${m.length} 終わり`),
      m.seats.map((s, i) => ({ s, rank: m.final.ranks[i], pts: m.final.points[i], sc: (m.final.scores || [])[i] }))
        .sort((a, b) => a.rank - b.rank)
        .map((x) => h('div', {}, `${x.rank} 位　${x.s.name}　${x.pts.toLocaleString()}` + (x.sc != null ? `（${x.sc > 0 ? '+' : ''}${x.sc.toFixed(1)}）` : '')))) : '',
    m.final && m.settle ? freeSettleEl(m) : '',
    h('div', { class: 'row', style: 'margin-top:10px;justify-content:center' },
      m.over ? h('button', { class: 'btn primary', disabled: S.busy, onclick: () => gameAct('/api/game/move', { act: 'next' }) },
        m.free ? '閉じる' : m.over === 'win' ? `🎉 ${S.view.name}より上でした 閉じる` : `😵 ${S.view.name}より下でした 閉じる`)
        : h('button', { class: 'btn primary', disabled: S.busy, onclick: () => gameAct('/api/game/move', { act: 'next' }) }, '次の局へ')));
}
/* フリー卓の精算 (core/freetable.py): 席ごとの勝ち負け (レート × 成績 + 祝儀) と, あなたのゲーム代 */
function freeSettleEl(m) {
  const st = m.settle;
  const yen = (v) => `${v > 0 ? '+' : ''}${v.toLocaleString()}円`;
  return h('div', { class: 'mj4-final' }, h('b', {}, `精算（${st.rate}${st.chip ? `・祝儀 1 枚 ${st.chip.toLocaleString()}円` : ''}）`),
    st.abandoned ? h('div', { class: 'small down' }, '途中で抜けたので、あなたはラス扱い') : '',
    m.seats.map((s, i) => h('div', {}, `${s.name}　${yen(st.money[i])}` + (st.chip ? `（祝儀 ${st.chips[i] > 0 ? '+' : ''}${st.chips[i]} 枚）` : ''))),
    h('div', { class: 'muted small' }, `ゲーム代 ${st.fee.toLocaleString()}円` + (st.top_fee ? `・トップ賞 ${st.top_fee.toLocaleString()}円` : '')
      + `・あなたの収支 ${yen(st.money[0] - st.fee - st.top_fee)}` + (st.short ? `（持ち合わせが足りず ${st.short.toLocaleString()}円は払えなかった）` : '')));
}
/* 自動和了・ツモ切り・鳴きなしの切り替えと, 捨てる間隔 */
function mj4Opts() {
  const toggle = (on, label, title, set) => h('button', { class: 'btn small' + (on ? ' primary' : ''), title, 'aria-pressed': on ? 'true' : 'false',
    onclick: () => { set(!on); renderGames(); } }, label);
  return h('div', { class: 'mj4-opts' },
    toggle(!!S.mjAutoWin, '自動和了', '和了れるときは聞かずにツモ・ロンする', (v) => { S.mjAutoWin = v; }),
    toggle(!!S.mjNoCall, '鳴きなし', 'ポン・チー・カンを聞かずに見送る（ロンは聞く）', (v) => { S.mjNoCall = v; }),
    toggle(!!S.mjTsumogiri, 'ツモ切り', 'ツモった牌をそのまま切る（和了れるときは止まる）', (v) => { S.mjTsumogiri = v; S.mjRiichi = false; }),
    speedPick('捨てる間隔'),
    h('span', { class: 'muted small' }, '右クリック: ツモ切り・鳴きの見送り'));
}

/* ---- 盤面ゲーム */
function renderBoard(cur) {
  const b = cur.board, name = S.view.name;
  const can = !S.busy && !b.over;
  const move = (body) => gameAct('/api/game/move', body);
  let grid, legend;
  if (cur.kind === 'connect4') {
    legend = h('div', { class: 'legend' }, h('i', { class: 'disc me' }), 'あなた　', h('i', { class: 'disc her' }), name,
      h('span', { style: 'margin-left:auto' }, '▼ の列に上から落とす'));
    const full = (c) => b.cells[(b.h - 1) * b.w + c] !== 0;
    // 前に描いたときに無かったコマだけ落とす (描き直しでは落とさない. 新しい対局で数が減ったら前の盤は忘れる)
    let prev = S.c4Prev;
    if (prev && (prev.length !== b.cells.length || prev.filter(Boolean).length > b.cells.filter(Boolean).length)) prev = null;
    S.c4Prev = b.cells.slice();
    const newCells = b.cells.map((v, i) => (v && (!prev || !prev[i]) ? i : -1)).filter((i) => i >= 0)
      .sort((x, y) => b.last.indexOf(x) - b.last.indexOf(y));
    const fresh = !!prev;
    // 投入口: マウスを乗せた列の上に, これから落とすコマを浮かべる
    const slots = Array.from({ length: b.w }, (_, c) => h('button', {
      class: 'c4-slot', disabled: !can || full(c), title: `${c + 1}列目に落とす`, onclick: () => move({ col: c }),
    }, h('i', { class: 'disc me ghost' }), h('span', {}, '▼')));
    const cells = [];
    for (let r = b.h - 1; r >= 0; r--) {
      for (let c = 0; c < b.w; c++) {
        const i = r * b.w + c, v = b.cells[i];
        const order = b.last.indexOf(i);
        const drop = fresh && newCells.includes(i);
        cells.push(h('button', { class: 'c4-cell', disabled: !can || full(c), onclick: () => move({ col: c }),
          onmouseenter: () => slots[c].classList.add('hover'), onmouseleave: () => slots[c].classList.remove('hover') },
        v ? h('i', {
          class: `disc ${v === 1 ? 'me' : 'her'}${order >= 0 ? ' last' : ''}${(b.line || []).includes(i) ? ' win' : ''}${drop ? ' drop' : ''}`,
          style: drop ? `--fall:${b.h - r};animation-delay:${newCells.indexOf(i) * 0.45}s` : null,
        }) : ''));
      }
    }
    grid = h('div', { class: 'c4-wrap' }, h('div', { class: 'c4-slots', style: `grid-template-columns:repeat(${b.w},1fr)` }, slots),
      h('div', { class: 'c4', style: `grid-template-columns:repeat(${b.w},1fr)` }, cells));
  } else if (cur.kind === 'reversi') {
    legend = h('div', { class: 'legend' }, h('i', { class: 'disc black' }), `あなた ${b.me}　`, h('i', { class: 'disc white' }), `${name} ${b.her}`);
    grid = h('div', { class: 'rv' }, b.cells.map((v, i) => {
      const legal = b.legal.includes(i);
      return h('button', { class: 'rv-cell' + (legal && can ? ' legal' : ''), disabled: !can || !legal, onclick: () => move({ cell: i }) },
        v ? h('i', { class: `disc ${v === 1 ? 'black' : 'white'}${b.last.includes(i) ? ' last' : ''}` }) : '');
    }));
  } else {
    legend = h('div', { class: 'legend' }, h('i', { class: 'disc me' }), 'あなた（上下をつなぐ）　', h('i', { class: 'disc blue' }), `${name}（左右）`);
    grid = hexSvg(b, can, (i) => move({ cell: i }));
  }
  const res = b.over ? h('div', { class: 'hint-bubble', style: 'text-align:center' },
    { win: '🎉 あなたの勝ち！', lose: '😵 あなたの負け…', draw: '🤝 引き分け' }[b.over]) : '';
  const turn = !b.over && !S.busy ? h('div', { class: 'turn-line' }, 'あなたの番') : '';
  return h('div', { class: 'board' }, boardHead(cur), legend, res, turn,
    S.gameHint && !b.over ? h('div', { class: 'hint-bubble' }, '💭 ' + S.gameHint) : '', grid);
}

/* ---- 数当て (Hit & Blow): 数字ボタンで 3 つ選ぶ (同じ数字は使えない). 履歴はあなたの言った数と相手の言った数を並べる */
function renderNumeron(cur) {
  const m = cur.nm, name = S.view.name;
  S.nmPick = S.nmPick || '';
  const pick = S.nmPick, busy = S.busy || m.over;
  const send = (act) => { const value = S.nmPick; S.nmPick = ''; gameAct('/api/game/move', { act, value }); };
  const pad = h('div', { class: 'nm-pad' }, [1, 2, 3, 4, 5, 6, 7, 8, 9, 0].map((d) => h('button', { class: 'btn', disabled: busy || pick.includes(String(d)) || pick.length >= 3,
    onclick: () => { S.nmPick += String(d); renderGames(); } }, String(d))),
  h('button', { class: 'btn ghost', disabled: busy || !pick, onclick: () => { S.nmPick = S.nmPick.slice(0, -1); renderGames(); } }, '⌫'));
  const slots = h('div', { class: 'nm-slots' }, [0, 1, 2].map((i) => h('span', { class: 'nm-slot' }, pick[i] || '')));
  const hist = (rows, who) => h('table', { class: 'nm-hist' }, h('thead', {}, h('tr', {}, h('th', {}, who), h('th', {}, 'H'), h('th', {}, 'B'))),
    h('tbody', {}, rows.map(([g, hh, b]) => h('tr', { class: hh === 3 ? 'hit' : '' }, h('td', {}, g), h('td', {}, hh), h('td', {}, b)))));
  const res = m.over ? h('div', { class: 'hint-bubble', style: 'text-align:center' },
    { win: '🎉 あなたの勝ち！', lose: '😵 あなたの負け…', draw: '🤝 引き分け' }[m.over] + `（${name}の数は ${m.hers}）`) : '';
  const body = m.phase === 'secret'
    ? [h('p', { class: 'muted small' }, `まず、${name}に当ててもらうあなたの数（違う数字 3 つ）を決めます`), slots, pad,
      h('div', { class: 'row', style: 'justify-content:center' }, h('button', { class: 'btn primary', disabled: busy || pick.length !== 3, onclick: () => send('secret') }, 'この数にする'))]
    : [h('div', { class: 'muted small', style: 'text-align:center' }, `あなたの数：${m.mine}`),
      h('div', { class: 'nm-cols' }, hist(m.p, 'あなた'), hist(m.a, name)),
      m.over ? '' : [slots, pad, h('div', { class: 'row', style: 'justify-content:center' },
        h('button', { class: 'btn primary', disabled: busy || pick.length !== 3, onclick: () => send('guess') }, `${pick.length === 3 ? pick : '3 つ選んで'} と言う`))]];
  return h('div', { class: 'board' }, boardHead(Object.assign({}, cur, { board: { over: m.over } }), h('span', { class: 'muted small' }, `${m.p.length} 手目`)),
    res, S.gameHint && !m.over ? h('div', { class: 'hint-bubble' }, '💭 ' + S.gameHint) : '', body);
}

/* ---- スピード: 二人で同時に出す. キャラの動きはサーバの時刻で進むので, 0.3 秒ごとに様子を問い合わせる (spPoll).
   場札は押した瞬間に出す (pointerdown. 離すのを待たないので, 押している間に描き直されても手が消えない):
   出せる台札が 1 つならそこへ, 2 つなら札を選んだ状態にして, 出す台札を押す. キーボードは 1〜4 で場札, ← → で台札.
   (以前はドラッグで台札へ運んだが, 狙いが外れやすくまともに遊べなかった. 12/05 ユーザー「クリックで移すか、無理なら廃止」)
   出すのも問い合わせも, 盤だけを描き直す (gameAct は使わない). 描き直すのは見た目が変わったときだけ (spKey).
   問い合わせの返事を待っている間に出した手は, 捨てずに返事のあとで送る (spQueue) */
function spPoll() {
  if (S.spTimer) return;
  S.spTimer = setInterval(() => {
    const cur = S.view && S.view.games && S.view.games.current;
    if (!cur || cur.kind !== 'speed' || !cur.speed || cur.speed.over || !document.querySelector('.sp-board')) {
      clearInterval(S.spTimer); S.spTimer = null; return;
    }
    spSend({ act: 'tick' });
  }, 300);
}
// 見た目が変わったか (残り時間は秒の切り上げで. 山から出した直後の光りは, 出したかどうかだけ)
function spKey(v) {
  if (!v) return '';
  return JSON.stringify([v.center, v.mine, v.hers, v.my_stock, v.her_stock, v.left, v.speeds, v.over, v.stuck,
    Math.ceil(v.speed_in || 0), Math.ceil(v.start_in || 0), v.flip_ago != null && v.flip_ago < 1.6, S.gameHint || '']);
}
function spDraw() {
  renderGames();
}
const SP_RANKS = 'A23456789TJQK';
function spFits(c, top) {
  if (!c || !top) return false;
  const d = Math.abs(SP_RANKS.indexOf(c[0]) - SP_RANKS.indexOf(top[0]));
  return d === 1 || d === 12;
}
/* 場札 i を押した: 出せる台札が 1 つならそこへ, 2 つなら選んだ状態に (もう一度押すと左の台札へ) */
function spPress(i) {
  const cur = S.view.games.current, v = cur && cur.speed;
  if (!v || v.over || v.start_in > 0) return;
  const c = v.mine[i];
  if (!c) return;
  const piles = v.center.map((t, j) => (spFits(c, t) ? j : -1)).filter((j) => j >= 0);
  if (!piles.length) { S.spSel = null; S.spMiss = { i, t: Date.now() }; spDraw(); return; }
  if (piles.length === 1 || (S.spSel && S.spSel.i === i && S.spSel.c === c)) {
    S.spSel = null;
    spSend({ act: 'play', i, j: piles[0] });
    return;
  }
  S.spSel = { i, c };
  spDraw();
}
function spPile(j) {
  const cur = S.view.games.current, v = cur && cur.speed, sel = S.spSel;
  if (!v || !sel || v.mine[sel.i] !== sel.c) { S.spSel = null; spDraw(); return; }
  S.spSel = null;
  if (!spFits(sel.c, v.center[j])) { S.spMiss = { i: sel.i, t: Date.now() }; spDraw(); return; }
  spSend({ act: 'play', i: sel.i, j });
}
function spKeys(ev) {
  const cur = S.view && S.view.games && S.view.games.current;
  if (!cur || cur.kind !== 'speed' || !document.querySelector('.sp-board')) return;
  if (ev.target && /^(INPUT|TEXTAREA|SELECT)$/.test(ev.target.tagName)) return;
  if (/^[1-4]$/.test(ev.key)) { ev.preventDefault(); spPress(+ev.key - 1); } else if (S.spSel && (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight')) { ev.preventDefault(); spPile(ev.key === 'ArrowLeft' ? 0 : 1); } else if (ev.key === 'Escape' && S.spSel) { S.spSel = null; spDraw(); }
}
if (typeof document !== 'undefined' && !window.__spKeys) { window.__spKeys = true; document.addEventListener('keydown', spKeys); }
async function spSend(body) {
  if (S.spBusy) {                                   // 返事待ち: 出す手は覚えておいて, あとで送る (問い合わせは次の回で)
    if (body.act !== 'tick') S.spQueue = body;
    return;
  }
  S.spBusy = true;
  let next = null;
  try {
    const cur0 = S.view.games.current;
    const k0 = spKey(cur0 && cur0.speed);
    const r = await api('/api/game/move', typeof withT === 'function' ? withT(body) : body);
    const cur = S.view.games.current;
    if (cur && r.speed) cur.speed = r.speed;
    if (r.hint) S.gameHint = r.hint;
    if (r.error) toast(r.error, 'err');
    if (r.ended) {
      S.gameResult = r.ended === 'win' ? '🎉 あなたの勝ち！' : '😵 あなたの負け…';
      if (r.entry && typeof handleActResult === 'function') handleActResult(r);
      if (r.view) S.view = r.view;
      else if (typeof refresh === 'function') await refresh();
      S.spQueue = null;
      renderGames();
    } else if (body.act !== 'tick' || spKey(cur && cur.speed) !== k0) spDraw();
  } catch (e) { if (body.act !== 'tick') toast(e.message, 'err'); }
  finally {
    S.spBusy = false;
    next = S.spQueue;
    S.spQueue = null;
  }
  if (next) await spSend(next);
}
function renderSpeed(cur) {
  const v = cur.speed, name = S.view.name;
  const card = (c, attrs = {}) => c ? pcardEl(c) : h('div', Object.assign({ class: 'pcard sp-empty' }, attrs));
  const flipped = v.flip_ago != null && v.flip_ago < 1.6;          // 山から台札へ出した直後: 台札を光らせる
  const anim = flipped && S.spFlipAnim !== v.speeds;              // 札が降りてくる動きは, 出したときの 1 回だけ (描き直すたびに頭からやり直さない)
  if (anim) S.spFlipAnim = v.speeds;
  const live = !v.over && !(v.start_in > 0);
  let sel = S.spSel;
  if (sel && (v.mine[sel.i] !== sel.c || !live)) sel = S.spSel = null;      // 札が入れ替わった・終わった: 選び直し
  const miss = S.spMiss && Date.now() - S.spMiss.t < 500 ? S.spMiss.i : -1;
  const center = h('div', { class: 'sp-center' + (v.speed_in > 0 ? ' counting' : '') },
    v.center.map((c, j) => h('div', { class: 'sp-pile' + (flipped ? ' flipped' : '') + (anim ? ' flip' : '') + (sel && spFits(sel.c, c) ? ' target' : ''),
      'data-j': j, onpointerdown: sel ? (ev) => { ev.preventDefault(); spPile(j); } : null }, pcardEl(c),
      flipped ? h('div', { class: 'sp-from' }, j === 0 ? 'あなたの山から' : `${name}の山から`) : '')),
    v.speed_in > 0 ? h('div', { class: 'sp-speed-count' }, h('div', {}, 'どちらも出せません'), h('b', {}, `スピード！まで ${Math.ceil(v.speed_in)}`)) : '');
  const mine = h('div', { class: 'sp-field' }, v.mine.map((c, i) => {
    const el = card(c);
    if (c && live) {
      el.classList.add('sp-mine');
      if (v.center.some((t) => spFits(c, t))) el.classList.add('can');
      if (sel && sel.i === i) el.classList.add('picked');
      if (miss === i) el.classList.add('miss');
      el.addEventListener('pointerdown', (ev) => { ev.preventDefault(); spPress(i); });
      el.title = `${i + 1} キーでも出せる`;
    }
    return el;
  }));
  const res = v.over ? h('div', { class: 'hint-bubble', style: 'text-align:center' }, v.over === 'win' ? '🎉 あなたの勝ち！' : '😵 あなたの負け…') : '';
  return h('div', { class: 'board sp-board' },
    boardHead(Object.assign({}, cur, { board: { over: v.over } }), h('span', { class: 'muted small' }, `スピード！ ${v.speeds} 回`)),
    res, S.gameHint && !v.over ? h('div', { class: 'hint-bubble' }, '💭 ' + S.gameHint) : '',
    h('div', { class: 'sc-who' }, `${name}（残り ${v.left.a} 枚・山 ${v.her_stock}）`),
    h('div', { class: 'sp-field her' }, v.hers.map((c) => card(c))),
    v.start_in > 0 ? h('div', { class: 'sp-count' }, `せーの… ${Math.ceil(v.start_in)}`) : center,
    mine,
    h('div', { class: 'sc-who' }, `あなた（残り ${v.left.p} 枚・山 ${v.my_stock}）`,
      v.stuck && live ? h('span', { class: 'muted small' }, '　出せる札がありません（どちらも出せなくなったら「スピード！」）')
        : sel ? h('span', { class: 'muted small' }, '　どちらの台札に出す？（光っている台札を押す・← →）')
          : live ? h('span', { class: 'muted small' }, '　光っている札を押すと出す（1〜4 キーでも）') : ''));
}
/* ---- ヨット */
const PIPS = { 1: [4], 2: [0, 8], 3: [0, 4, 8], 4: [0, 2, 6, 8], 5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8] };
function dieEl(v, o = {}) {
  return h(o.onclick ? 'button' : 'div', {
    class: `die${o.small ? ' small' : ''}${o.held ? ' held' : ''}${v ? '' : ' blank'}${o.roll ? ' roll' : ''}`,
    onclick: o.onclick, disabled: o.disabled, title: o.title || '',
  }, v ? Array.from({ length: 9 }, (_, i) => h('i', { class: PIPS[v].includes(i) ? 'pip' : '' })) : h('span', {}, '?'));
}

function renderYacht(cur) {
  const y = cur.yacht, name = S.view.name;
  const herTurn = y.turn === 'her';
  const key = JSON.stringify([y.dice, y.rolls_left, y.round]);
  if (herTurn) {
    S.ytKey = null;                       // 相手の番を見せ終えたら, あなたの番は新しいターンとして始める
  } else if (S.ytKey !== key) {   // 出目が変わったらキープを引き継ぎ, 新しいターンなら解除
    S.ytHold = y.dice ? (y.hold || [false, false, false, false, false]).slice() : [false, false, false, false, false];
    S.ytAnimUntil = S.ytKey ? Date.now() + 400 : 0;   // 振った直後だけ転がす
    S.ytKey = key;
  }
  const rolling = Date.now() < (S.ytAnimUntil || 0);
  const myTurn = !S.busy && !y.over;
  const dice = herTurn ? (y.dice || [0, 0, 0, 0, 0]).map((v, i) => dieEl(v, { held: y.hold && y.hold[i], roll: y.rolled && !(y.hold && y.hold[i]) }))
    : (y.dice || [0, 0, 0, 0, 0]).map((v, i) => dieEl(v, {
    held: S.ytHold[i], roll: v && rolling && !S.ytHold[i],
    disabled: !myTurn || !y.dice || y.rolls_left === 0,
    title: y.dice ? (S.ytHold[i] ? 'キープ中（クリックで解除）' : 'クリックでキープ') : '',
    onclick: () => { S.ytHold[i] = !S.ytHold[i]; renderGames(); },
  }));
  // 直前の相手の番 (見せ終えたあと): 最後の出目と入れた役を 1 行で
  const last = y.her && y.her.steps.length ? y.her.steps[y.her.steps.length - 1].dice : null;
  const her = y.her && !herTurn ? h('div', { class: 'yt-her' },
    h('span', { class: 'muted small' }, `直前の${name}：`), last ? last.map((v) => dieEl(v, { small: true })) : '',
    h('span', {}, ` → ${y.her.name} に `, h('b', {}, `${y.her.score}点`))) : '';
  const t = y.totals;
  const row = (c) => {
    const mine = y.sheet.p[c], hers = y.sheet.a[c];
    const pv = y.preview[c];
    const cell = mine !== undefined ? h('td', { class: 'done' }, mine)
      : pv !== undefined ? h('td', {}, h('button', { class: 'yt-pick' + (pv ? ' good' : ''), disabled: !myTurn,
        onclick: () => gameAct('/api/game/move', { act: 'score', cat: c }) }, pv))
        : h('td', { class: 'muted' }, '');
    const fresh = (herTurn ? y.pick === c : y.her && y.her.cat === c && !y.over);
    return h('tr', {}, h('th', {}, y.names[c]), cell, h('td', { class: (hers !== undefined ? 'done' : '') + (fresh ? ' yt-new' : '') }, hers ?? ''));
  };
  const upper = y.cats.slice(0, 6), lower = y.cats.slice(6);
  const table = h('table', { class: 'yt-sheet' },
    h('thead', {}, h('tr', {}, h('th', {}, '役'), h('th', {}, 'あなた'), h('th', {}, name))),
    h('tbody', {}, upper.map(row),
      h('tr', { class: 'sub' }, h('th', {}, `小計（${y.bonus_line}で+${y.bonus}）`),
        h('td', {}, `${t.p.upper}${t.p.bonus ? ' +' + t.p.bonus : ''}`), h('td', {}, `${t.a.upper}${t.a.bonus ? ' +' + t.a.bonus : ''}`)),
      lower.map(row),
      h('tr', { class: 'total' }, h('th', {}, '合計'), h('td', {}, t.p.total), h('td', {}, t.a.total))));
  const res = y.over ? h('div', { class: 'hint-bubble', style: 'text-align:center' },
    { win: '🎉 あなたの勝ち！', lose: '😵 あなたの負け…', draw: '🤝 引き分け' }[y.over] + `（${t.p.total} 対 ${t.a.total}）`) : '';
  return h('div', { class: 'board' },
    boardHead(Object.assign({}, cur, { board: { over: y.over } }), h('span', { class: 'muted small' }, `${Math.min(y.round, 12)} / 12 ラウンド`)),
    res, her,
    S.gameHint && !y.over ? h('div', { class: 'hint-bubble' }, '💭 ' + S.gameHint) : '',
    y.over ? '' : h('div', { class: 'yt-tray' + (herTurn ? ' her' : '') },
      h('div', { class: 'sc-who' }, herTurn ? `${name}の番（${y.throw || 1}投目）` : 'あなたの番'),
      h('div', { class: 'yt-dice' }, dice)),
    y.over || herTurn ? '' : h('div', { class: 'row', style: 'justify-content:center;margin:8px 0 12px' },
      h('button', { class: 'btn primary', disabled: !myTurn || y.rolls_left === 0,
        onclick: () => gameAct('/api/game/move', { act: 'roll', hold: S.ytHold }) },
      y.dice ? `振り直す（あと${y.rolls_left}回）` : 'サイコロを振る'),
      h('span', { class: 'muted small' }, y.dice ? (y.rolls_left ? '残すサイコロをクリック → 振り直す、または役を選ぶ' : '役を選んでください') : '')),
    table);
}

/* ---- 大富豪 (S25. core/daifugo.py): 自分が下, ほかは右・上・左. 場の札・革命 / 11 バック / 縛り・手札から選んで出す / パス.
   2 局目からの交換で上の身分なら, 渡す札を選ぶ. 選んだ札は手札の並びの番号で持つ (ジョーカー 2 枚を区別するため) */
function renderDaifugo(cur) {
  const d = cur.dfg;
  const act = (body) => gameAct('/api/game/move', body);
  const busy = S.busy;
  if (!d) return h('div', { class: 'board' }, boardHead(cur), h('p', { class: 'muted' }, '配っています…'));
  const key = `${d.deal}|${d.phase}|${d.hand.join(',')}`;
  if (S.dfgKey !== key) { S.dfgKey = key; S.dfgSel = []; }
  const sel = S.dfgSel;
  const picked = () => sel.map((i) => d.hand[i]);
  const myTurn = d.phase === 'play' && d.turn === 0 && !d.over;
  const giving = d.phase === 'exchange' && d.exchange && d.exchange.wait;
  const canSet = new Set(d.can || []);
  const toggle = (i) => { S.dfgSel = sel.includes(i) ? sel.filter((j) => j !== i) : [...sel, i]; renderGames(); };
  const seatEl = (pos) => {
    const s = d.seats.find((x) => x.pos === pos);
    if (!s) return h('div', { class: 'mj4-seat ' + pos });
    const st = s.place != null ? (s.foul ? '反則' : s.miyako ? '都落ち' : `${s.place + 1} 抜け`) : `${s.count} 枚`;
    return h('div', { class: 'mj4-seat dfg-seat ' + pos + (s.turn ? ' turn' : '') },
      h('div', { class: 'mj4-tag' }, s.name, s.title ? h('span', { class: 'muted small' }, ` ${s.title}`) : '', h('span', { class: 'muted small' }, ` ${s.points}点`)),
      s.place == null && s.count ? h('div', { class: 'cardrow tight dfg-backs' }, Array.from({ length: Math.min(s.count, 12) }, () => pcardEl(null, { small: true }))) : '',
      h('div', { class: 'small' + (s.turn ? '' : ' muted') }, s.turn ? '▶ ' + st : st));
  };
  const badges = [d.rev ? '革命中' : '', d.jback ? '11 バック' : '', d.lock.length ? `縛り ${d.lock.join('')}` : ''].filter(Boolean);
  const center = h('div', { class: 'mj4-center dfg-center' },
    h('div', { class: 'muted small' }, `第${d.deal}局 / ${d.rounds}局`),
    badges.length ? h('div', { class: 'dfg-badges' }, badges.map((b) => h('span', { class: 'riichi-badge' }, b))) : '',
    d.field ? [h('div', { class: 'cardrow' }, d.field.cards.map((x) => pcardEl(x))), h('div', { class: 'muted small' }, `${d.field.by}が出した`)]
      : h('div', { class: 'muted small' }, d.phase === 'play' ? '場は空（親から好きに出せる）' : ''));
  const board = h('div', { class: 'mj4-grid' }, seatEl('top'), seatEl('left'), center, seatEl('right'));
  let controls = '';
  if (d.final) {
    controls = [h('div', { class: 'card-res' }, h('b', {}, '試合の結果'), d.final.rows.map((r) => h('div', {}, `${r.rank} 位　${r.name}　${r.points}点`))),
      h('div', { class: 'row', style: 'justify-content:center' }, h('button', { class: 'btn primary', disabled: busy, onclick: () => act({ act: 'next' }) },
        d.over === 'win' ? '🎉 勝利！ 閉じる' : d.over === 'lose' ? '😵 敗北… 閉じる' : '閉じる'))];
  } else if (d.phase === 'deal_end' && d.result) {
    controls = [h('div', { class: 'card-res' }, h('b', {}, `第${d.deal}局の結果`),
      d.result.rows.map((r) => h('div', {}, `${r.title}　${r.name}${r.foul ? '（反則上がり）' : r.miyako ? '（都落ち）' : ''}　計 ${r.points}点`))),
      h('div', { class: 'row', style: 'justify-content:center' }, h('button', { class: 'btn primary', disabled: busy, onclick: () => act({ act: 'next' }) }, '次の局へ'))];
  } else if (giving) {
    const ex = d.exchange;
    controls = [h('div', { class: 'card-res' }, `${ex.other}から一番強い札 ${ex.got.length} 枚をもらいました：`, h('span', { class: 'cardrow', style: 'display:inline-flex' }, ex.got.map((x) => pcardEl(x, { small: true }))),
      h('br'), `返す札を ${ex.k} 枚選んでください`),
      h('div', { class: 'row', style: 'justify-content:center' }, h('button', { class: 'btn primary', disabled: busy || sel.length !== ex.k,
        onclick: () => act({ act: 'give', cards: picked() }) }, `${sel.length}/${ex.k} 枚を渡す`))];
  } else if (myTurn) {
    controls = h('div', { class: 'row', style: 'justify-content:center' },
      h('button', { class: 'btn primary', disabled: busy || !sel.length, onclick: () => act({ act: 'play', cards: picked() }) }, sel.length ? `${sel.length} 枚を出す` : '札を選んで出す'),
      h('button', { class: 'btn', disabled: busy || !d.can_pass, onclick: () => act({ act: 'pass' }), title: d.can_pass ? '' : '場が空のときはパスできません' }, 'パス'),
      sel.length ? h('button', { class: 'btn ghost', disabled: busy, onclick: () => { S.dfgSel = []; renderGames(); } }, '選び直す') : '');
  } else if (d.phase === 'play') {
    controls = h('div', { class: 'muted small', style: 'text-align:center' }, (d.seats[0] || {}).place != null ? 'あなたは上がりました。ほかの人を待っています' : 'ほかの人の番です');
  }
  const exNote = d.exchange && !giving && d.deal > 1 && d.phase === 'play' && d.exchange.gave.length
    ? h('div', { class: 'muted small dfg-ex' }, `交換：${d.exchange.other}へ`, d.exchange.gave.map((x) => pcardEl(x, { small: true })),
      '渡し、', d.exchange.got.map((x) => pcardEl(x, { small: true })), 'をもらった') : '';
  const handRow = h('div', { class: 'cardrow fan room dfg-hand' }, d.hand.map((x, i) => pcardEl(x, {
    sel: sel.includes(i), dim: myTurn && !canSet.has(x),
    onclick: (myTurn || giving) && !busy ? () => toggle(i) : null,
    title: myTurn ? (canSet.has(x) ? 'クリックで選ぶ' : 'いまは出せない札（組み合わせなら出せることも）') : giving ? 'クリックで渡す札に選ぶ' : '' })));
  const me = d.seats[0] || {};
  return h('div', { class: 'board dfg' + (d.mode === 'video' ? ' tv-frame' : '') },
    boardHead(cur, h('span', { class: 'muted small' }, `第${d.deal}局`)),
    d.rules ? h('div', { class: 'muted small mj4-rules' }, d.rules) : '',
    board,
    S.gameHint ? h('div', { class: 'hint-bubble' }, '💭 ' + S.gameHint) : '',
    h('div', { class: 'sc-who', style: 'text-align:center;margin-top:6px' }, `あなた${me.title ? '（' + me.title + '）' : ''}　${me.points || 0}点${myTurn ? '　▶ あなたの番' : ''}`),
    handRow, exNote, controls,
    d.log && d.log.length ? h('div', { class: 'dfg-log muted small' }, d.log.map((e) => h('div', {}, `${e.name}：${e.text}`))) : '');
}

/* ---- トランプ・花札 */
const SUIT_SYM = { S: '♠', H: '♥', D: '♦', C: '♣' };
function pcardEl(c, o = {}) {
  if (!c || c === '??' || o.back) {
    return h(o.onclick ? 'button' : 'div', { class: 'pcard back' + (o.small ? ' small' : '') + (o.sel ? ' sel' : '') + (o.peek ? ' peek' : ''),
      onclick: o.onclick, disabled: o.disabled, title: o.title || '' });
  }
  const joker = c === 'XJ';
  const r = c[0] === 'T' ? '10' : c[0], s = c[1];
  return h(o.onclick ? 'button' : 'div', {
    class: `pcard${joker ? ' joker' : ''}${'HD'.includes(s) && !joker ? ' red' : ''}${o.small ? ' small' : ''}${o.sel ? ' sel' : ''}${o.hl ? ' hl' : ''}${o.dim ? ' dim' : ''}${o.lift ? ' lift' : ''}`,
    onclick: o.onclick, disabled: o.disabled, title: o.title || '',
  }, joker ? [h('span', { class: 'pc-r' }, '🃏'), h('span', { class: 'pc-s' }, 'JOKER')]
    : [h('span', { class: 'pc-r' }, r), h('span', { class: 'pc-s' }, SUIT_SYM[s])]);
}

const HF_MONTH = ['松', '梅', '桜', '藤', '菖蒲', '牡丹', '萩', '芒', '菊', '紅葉', '柳', '桐'];
const HF_EMOJI = ['🌲', '🌺', '🌸', '🍇', '💠', '🌹', '🌿', '🌾', '🌼', '🍁', '☔', '🍃'];
// [種類, 名前, 絵] (サーバ側 hanafuda.CARDS と同じ並び)
const HF_CARDS = [
  ['h', '鶴', '🦢'], ['t', '赤短', '📜'], ['k', ''], ['k', ''], ['n', '鶯', '🐦'], ['t', '赤短', '📜'], ['k', ''], ['k', ''],
  ['h', '幕', '🎪'], ['t', '赤短', '📜'], ['k', ''], ['k', ''], ['n', '不如帰', '🐦'], ['t', '短冊', '📜'], ['k', ''], ['k', ''],
  ['n', '八橋', '🌉'], ['t', '短冊', '📜'], ['k', ''], ['k', ''], ['n', '蝶', '🦋'], ['t', '青短', '📘'], ['k', ''], ['k', ''],
  ['n', '猪', '🐗'], ['t', '短冊', '📜'], ['k', ''], ['k', ''], ['h', '月', '🌕'], ['n', '雁', '🦆'], ['k', ''], ['k', ''],
  ['n', '盃', '🍶'], ['t', '青短', '📘'], ['k', ''], ['k', ''], ['n', '鹿', '🦌'], ['t', '青短', '📘'], ['k', ''], ['k', ''],
  ['h', '小野道風', '☂️'], ['n', '燕', '🐦'], ['t', '短冊', '📜'], ['k', ''], ['h', '鳳凰', '🦚'], ['k', ''], ['k', ''], ['k', ''],
];
const HF_KIND = { h: '光', n: 'タネ', t: '短冊', k: 'カス' };
function hfEl(id, o = {}) {
  if (o.back) return withImg(h('div', { class: 'hcard back' + (o.small ? ' small' : '') }), '/static/img/hanafuda/back.svg');
  const m = Math.floor(id / 4), [k, name, pic] = HF_CARDS[id];
  const red = name === '赤短', blue = name === '青短';
  return withImg(h(o.onclick ? 'button' : 'div', {
    class: `hcard k-${k}${red ? ' aka' : ''}${blue ? ' ao' : ''}${o.small ? ' small' : ''}${o.hl ? ' hl' : ''}${o.dim ? ' dim' : ''}${o.played ? ' played' : ''}`,
    onclick: o.onclick, disabled: o.disabled, title: `${HF_MONTH[m]}（${m + 1}月）${name ? 'に' + name : 'のカス'}・${HF_KIND[k]}`,
  }, h('span', { class: 'hc-m' }, HF_MONTH[m]), h('span', { class: 'hc-pic' }, pic || HF_EMOJI[m]),
  h('span', { class: 'hc-n' }, name || 'カス')), `/static/img/hanafuda/hf${String(id).padStart(2, '0')}.svg`);
}

function raceScore(cur, mid, unit) {
  return h('div', { class: 'score' },
    h('div', {}, h('div', { class: 'sc-who' }, 'あなた'), h('div', { class: 'val' }, `${cur.me}${unit || ''}`)),
    h('div', { class: 'vs' }, mid),
    h('div', {}, h('div', { class: 'sc-who' }, S.view.name), h('div', { class: 'val' }, `${cur.her}${unit || ''}`)));
}

function renderCardGame(cur) {
  const c = cur.cards, name = S.view.name;
  const act = (body) => gameAct('/api/game/move', body);
  const busy = S.busy;
  const nextBtn = () => h('div', { class: 'row', style: 'justify-content:center;margin-top:10px' },
    h('button', { class: 'btn primary', disabled: busy, onclick: () => act({ act: 'next' }) },
      c.over ? ({ win: '🎉 勝利！ 閉じる', lose: '😵 敗北… 閉じる', draw: '🤝 引き分け 閉じる' }[c.over] || '閉じる') : '次の勝負へ'));
  const head = boardHead(Object.assign({}, cur, { board: { over: c.over } }),
    h('span', { class: 'muted small' }, c.round ? `第${c.round}${cur.kind === 'koikoi' ? '局' : '回戦'}` : ''));
  const score = cur.strip ? stripScore(cur, '')
    : cur.kind === 'koikoi' ? raceScore(cur, `${c.round}/${c.rounds} 局`, '文')
      : cur.kind === 'blackjack' ? raceScore(cur, `先に${cur.target}勝`, '勝')
        : cur.kind === 'concentration' ? raceScore({ me: c.me, her: c.her }, '', '組') : '';
  const hint = S.gameHint ? h('div', { class: 'hint-bubble' }, '💭 ' + S.gameHint) : '';
  let body;

  if (cur.kind === 'poker') {
    S.pkSel = S.pkSel || [];
    if (c.phase !== 'exchange') S.pkSel = [];
    const r = c.result;
    body = [
      h('div', { class: 'sc-who' }, `${name}の手札${c.her_ex != null && !r ? `（${c.her_ex}枚交換）` : ''}`),
      h('div', { class: 'cardrow' }, c.her_hand ? c.her_hand.map((x) => pcardEl(x))
        : Array.from({ length: c.her_count }, (_, i) => pcardEl(null, { sel: (c.her_pick || []).includes(i) }))),
      r ? h('div', { class: 'card-res' }, r.fold ? `${name}が降りた！（${name}: ${r.her}）` :
        `あなた: ${r.my} ／ ${name}: ${r.her} → ${r.winner === 'p' ? 'あなたの勝ち' : r.winner === 'a' ? `${name}の勝ち` : '引き分け'}${r.steps === 2 ? '（倍）' : ''}`) : '',
      h('div', { class: 'sc-who', style: 'margin-top:8px' }, `あなたの手札：${c.my_name}`),
      h('div', { class: 'cardrow room' }, c.hand.map((x, i) => pcardEl(x, {
        sel: S.pkSel.includes(i),
        onclick: c.phase === 'exchange' && !busy ? () => { S.pkSel = S.pkSel.includes(i) ? S.pkSel.filter((j) => j !== i) : [...S.pkSel, i]; renderGames(); } : null,
        title: c.phase === 'exchange' ? 'クリックで交換する札に選ぶ' : '',
      }))),
      c.phase === 'exchange' ? h('div', { class: 'row', style: 'justify-content:center;margin-top:8px' },
        h('span', { class: 'muted small' }, '交換する札を選んで（選ばなければそのまま）'),
        h('button', { class: 'btn primary', disabled: busy, onclick: () => { const d = S.pkSel; S.pkSel = []; act({ act: 'exchange', discard: d }); } },
          S.pkSel.length ? `${S.pkSel.length}枚交換する` : 'このまま')) : '',
      c.phase === 'bet' ? h('div', { class: 'row', style: 'justify-content:center;margin-top:8px' },
        h('button', { class: 'btn primary', disabled: busy, onclick: () => act({ act: 'call' }) }, '勝負！'),
        h('button', { class: 'btn', disabled: busy, onclick: () => act({ act: 'raise' }), title: `受けて立たれたら2段階。${name}が降りることも` }, '倍プッシュ')) : '',
      c.phase === 'round_end' ? nextBtn() : '',
    ];
  } else if (cur.kind === 'blackjack') {
    const r = c.result;
    body = [
      h('div', { class: 'sc-who' }, `ディーラー（${name}）：${c.dealer_value}${c.phase === 'play' ? ' + ?' : ''}`),
      h('div', { class: 'cardrow' }, c.dealer.map((x) => pcardEl(x))),
      r ? h('div', { class: 'card-res' }, `${r.why} → ${r.winner === 'p' ? 'あなたの勝ち' : r.winner === 'a' ? 'ディーラーの勝ち' : '引き分け'}${r.steps === 2 ? '（倍）' : ''}`) : '',
      h('div', { class: 'sc-who', style: 'margin-top:8px' }, `あなた：${c.value}${c.value > 21 ? '（バースト）' : ''}`),
      h('div', { class: 'cardrow' }, c.hand.map((x) => pcardEl(x))),
      c.phase === 'play' ? h('div', { class: 'row', style: 'justify-content:center;margin-top:8px' },
        h('button', { class: 'btn primary', disabled: busy, onclick: () => act({ act: 'hit' }) }, 'ヒット'),
        h('button', { class: 'btn', disabled: busy, onclick: () => act({ act: 'stand' }) }, 'スタンド'),
        c.can_double ? h('button', { class: 'btn', disabled: busy, onclick: () => act({ act: 'double' }), title: '1枚だけ引いて勝負。勝ち負けが倍' }, 'ダブル') : '') : '',
      c.phase === 'round_end' ? nextBtn() : '',
    ];
  } else if (cur.kind === 'koikoi') {
    const choosing = c.choosing != null;
    const capRow = (who) => {
      const caps = c.caps[who], groups = { h: [], n: [], t: [], k: [] };
      caps.forEach((id) => groups[HF_CARDS[id][0]].push(id));
      return h('div', { class: 'caps' }, ['h', 'n', 't', 'k'].map((k) => groups[k].length ? h('div', { class: 'cap-g' },
        h('span', { class: 'cap-l' }, `${HF_KIND[k]}${groups[k].length}`), h('div', { class: 'cap-cards' }, groups[k].map((id) => hfEl(id, { small: true })))) : ''),
      c.yaku[who].length ? h('div', { class: 'yaku' }, c.yaku[who].map(([n, p]) => h('span', {}, `${n} ${p}文`))) : '');
    };
    const r = c.result;
    body = [
      h('div', { class: 'mj-row' }, h('span', { class: 'sc-who' }, `${name}${c.dealer === 'a' ? '（親）' : ''}`),
        c.koi.a ? h('span', { class: 'riichi-badge' }, `こいこい×${c.koi.a}`) : '',
        h('div', { class: 'cardrow tight' }, Array.from({ length: c.her_count }, () => hfEl(0, { back: true, small: true })))),
      capRow('a'),
      h('div', { class: 'field' }, h('div', { class: 'sc-who' }, '場'),
        h('div', { class: 'kk-fieldrow' },
          h('div', { class: 'kk-deck', title: `山 ${c.deck}枚` }, c.deck ? hfEl(0, { back: true, small: true }) : '', h('span', { class: 'muted small' }, `山 ${c.deck}`)),
          h('div', { class: 'cardrow wrap' }, c.field.map((id) => hfEl(id, choosing ? {
            hl: c.targets.includes(id), dim: !c.targets.includes(id),
            onclick: c.targets.includes(id) && !busy ? () => act({ act: 'target', target: id }) : null,
          } : c.phase === 'show' ? { played: id === c.play, hl: (c.hl || []).includes(id) } : {}))))),
      choosing ? h('div', { class: 'row', style: 'justify-content:center' },
        h('span', { class: 'prompt-q' }, c.phase === 'p_choose_draw' ? '山から引いた札：' : '出す札：'), hfEl(c.choosing, { small: true }),
        h('span', { class: 'prompt-q' }, 'どちらを取る？（光っている札をクリック）'),
        c.phase === 'p_choose_hand' ? h('button', { class: 'btn ghost', onclick: () => act({ act: 'cancel' }) }, 'やめる') : '') : '',
      capRow('p'),
      h('div', { class: 'mj-row' }, h('span', { class: 'sc-who' }, `あなた${c.dealer === 'p' ? '（親）' : ''}`),
        c.koi.p ? h('span', { class: 'riichi-badge' }, `こいこい×${c.koi.p}`) : ''),
      h('div', { class: 'cardrow wrap' }, c.hand.map((id) => {
        const m = c.field.some((f) => Math.floor(f / 4) === Math.floor(id / 4));
        return hfEl(id, { hl: c.phase === 'p_play' && m, onclick: c.phase === 'p_play' && !busy ? () => act({ act: 'play', card: id }) : null,
          disabled: c.phase !== 'p_play' || busy });
      })),
      c.phase === 'p_koi' ? h('div', { class: 'koi-box' },
        h('div', {}, `役ができました！ いま ${c.points.p}文`),
        h('div', { class: 'row', style: 'justify-content:center' },
          h('button', { class: 'btn primary', disabled: busy, onclick: () => act({ act: 'stop' }) }, 'あがり'),
          h('button', { class: 'btn', disabled: busy, onclick: () => act({ act: 'koi' }), title: '続けて点を伸ばす。ただし相手にあがられると倍取られる' }, 'こいこい'))) : '',
      r ? h('div', { class: 'card-res' }, r.winner ? `${r.winner === 'p' ? 'あなた' : name}のあがり：${r.yaku.map(([n, p]) => `${n}${p}`).join('・')} ＝ ${r.points}文${r.mult > 1 ? ` ×${r.mult} → ${r.total}文` : ''}` : '流れ（どちらも役なし）') : '',
      c.phase === 'round_end' ? nextBtn() : '',
      c.log.length ? h('details', { class: 'kk-log' }, h('summary', { class: 'muted small' }, `直前の流れ：${c.log[c.log.length - 1]}`),
        h('ul', {}, c.log.map((l) => h('li', {}, l)))) : '',
    ];
  } else if (cur.kind === 'concentration') {
    const can = c.phase === 'p_turn' && !busy;
    const turnText = c.phase === 'p_turn' ? (c.up.length ? 'あなたの番：もう 1 枚めくる' : 'あなたの番：1 枚めくる') : '';
    body = [
      turnText && !busy ? h('div', { class: 'turn-line' }, turnText) : '',
      h('div', { class: 'cc-grid', style: `grid-template-columns:repeat(${c.cols},1fr)` }, c.faces.map((f, i) => {
        const owner = c.taken[i];
        if (owner) return h('div', { class: 'cc-slot ' + (owner === 'p' ? 'mine' : 'hers') }, pcardEl(f, { small: true, dim: true }));
        if (f) return pcardEl(f, { hl: c.up.includes(i) });
        return pcardEl(null, { onclick: can ? () => act({ act: 'flip', idx: i }) : null, disabled: !can });
      })),
      c.phase === 'p_miss' ? h('div', { class: 'row', style: 'justify-content:center;margin-top:8px' },
        h('span', { class: 'muted small' }, 'はずれ…'), h('button', { class: 'btn primary', disabled: busy, onclick: () => act({ act: 'ok' }) }, `ふせて${name}の番へ`)) : '',
      c.phase === 'round_end' ? nextBtn() : '',
    ];
  } else if (cur.kind === 'doubt') {
    // ダウト: 出す札を選んで (1〜4 枚)「◯ として出す」. 相手が出したら「ダウト！」か「通す」
    const sel = S.dtSel || (S.dtSel = new Set());
    const canPlay = c.phase === 'p_play' && !busy, judge = c.phase === 'p_judge' && !busy;
    const L = c.last;
    const rankName = (r) => (r === 'T' ? '10' : r);
    body = [
      h('div', { class: 'sc-who' }, `${name}の手札（${c.her_count}枚）・場 ${c.pile}枚`),
      h('div', { class: 'cardrow fan room' }, c.her_hand ? c.her_hand.map((x) => pcardEl(x, { small: true }))
        : Array.from({ length: Math.min(c.her_count, 26) }, () => pcardEl(null, { small: true }))),
      L ? h('div', { class: 'card-res' }, `${L.who === 'p' ? 'あなた' : name}が「${rankName(L.rank)}」を ${L.n} 枚出した`,
        L.cards ? h('span', { class: 'cc-step' }, L.cards.map((x) => pcardEl(x, { small: true }))) : '') : '',
      judge ? h('div', { class: 'row', style: 'justify-content:center;gap:8px' },
        h('button', { class: 'btn primary', onclick: () => { S.dtSel = new Set(); act({ act: 'doubt' }); } }, 'ダウト！'),
        h('button', { class: 'btn', onclick: () => { S.dtSel = new Set(); act({ act: 'pass' }); } }, '通す')) : '',
      c.log.length ? h('details', { class: 'kk-log' }, h('summary', { class: 'muted small' }, `流れ：${c.log[c.log.length - 1]}`),
        h('ul', {}, c.log.map((l) => h('li', {}, l)))) : '',
      h('div', { class: 'sc-who', style: 'margin-top:8px' }, `あなたの手札（${c.hand.length}枚）`,
        c.phase === 'p_play' ? h('span', { class: 'muted small' }, `　次は「${rankName(c.rank)}」。1〜4 枚選んで出す（嘘でもいい）`) : ''),
      h('div', { class: 'cardrow wrap' }, c.hand.map((x, i) => pcardEl(x, { sel: sel.has(i), hl: x[0] === c.rank && c.phase === 'p_play',
        onclick: canPlay ? () => { if (sel.has(i)) sel.delete(i); else if (sel.size < 4) sel.add(i); renderGames(); } : null }))),
      c.phase === 'p_play' ? h('div', { class: 'row', style: 'justify-content:center' },
        h('button', { class: 'btn primary', disabled: !canPlay || !sel.size,
          onclick: () => { const idx = [...sel]; S.dtSel = new Set(); act({ act: 'play', idx }); } },
        `「${rankName(c.rank)}」として ${sel.size} 枚出す`)) : '',
      c.phase === 'round_end' ? nextBtn() : '',
    ];
  } else if (cur.kind === 'oldmaid') {
    const can = c.phase === 'p_draw' && !busy;
    const pile = c.pile || [];
    const lastPair = (who) => { for (let k = pile.length - 1; k >= 0; k--) if (pile[k].who === who) return k; return -1; };
    const fresh = new Set([lastPair('p'), lastPair('a')]);
    body = [
      h('div', { class: 'sc-who' }, `${name}の手札（${c.her_count}枚）`,
        can ? h('span', { class: 'muted small' }, c.peek == null ? '　引く札に指をかける' : '　もう一度押すと引く／ほかの札に変える') : ''),
      h('div', { class: 'cardrow fan room' }, c.her_hand ? c.her_hand.map((x) => pcardEl(x)) :
        Array.from({ length: c.her_count }, (_, i) => pcardEl(null, { peek: c.peek === i,
          onclick: can ? () => act({ act: c.peek === i ? 'draw' : 'peek', idx: i }) : null,
          title: can ? (c.peek === i ? 'この札を引く' : 'この札に指をかける（表情を見る）') : '' }))),
      h('div', { class: 'om-pile' }, h('span', { class: 'muted small' }, `捨て札 ${pile.length} 組`),
        pile.slice().reverse().slice(0, 8).map((x, k) => h('span', { class: 'om-pair ' + (x.who === 'p' ? 'mine' : 'hers') + (fresh.has(pile.length - 1 - k) && c.log.length ? ' fresh' : ''),
          title: x.who === 'p' ? 'あなたが捨てた' : `${name}が捨てた` }, x.cards.map((y) => pcardEl(y, { small: true })))),
        pile.length > 8 ? h('span', { class: 'muted small' }, '…') : ''),
      c.log.length && c.phase !== 'show' ? h('div', { class: 'card-res' }, c.log.slice(-2).map((l) => h('div', {}, l))) : '',
      h('div', { class: 'sc-who', style: 'margin-top:8px' }, `あなたの手札（${c.hand.length}枚）`),
      h('div', { class: 'cardrow wrap' }, c.hand.map((x) => pcardEl(x, {
        hl: c.phase === 'show' && (x === c.new || (c.pair || []).includes(x)), lift: c.phase === 'show' && x === c.taking }))),
      c.phase === 'round_end' ? nextBtn() : '',
    ];
  }
  return h('div', { class: 'board' }, head, score, hint, body);
}

function hexSvg(b, can, onclick) {
  const n = b.n, R = 13, W = Math.sqrt(3) * R;
  const cx = (r, c) => W * (c + r / 2) + W, cy = (r) => 1.5 * R * r + R * 1.6;
  const NS = 'http://www.w3.org/2000/svg';
  const el = (tag, attrs) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); return e; };
  const width = W * (n + (n - 1) / 2) + W * 2, height = 1.5 * R * (n - 1) + R * 3.2;
  const svg = el('svg', { viewBox: `0 0 ${width} ${height}`, class: 'hex' });
  const corner = (r, c, dx, dy) => [cx(r, c) + dx, cy(r) + dy];
  const edge = (p1, p2, color) => svg.append(el('line', { x1: p1[0], y1: p1[1], x2: p2[0], y2: p2[1], stroke: color, 'stroke-width': 4, 'stroke-linecap': 'round' }));
  edge(corner(0, 0, -W / 2, -R * 1.2), corner(0, n - 1, W / 2, -R * 1.2), 'var(--bad)');
  edge(corner(n - 1, 0, -W / 2, R * 1.2), corner(n - 1, n - 1, W / 2, R * 1.2), 'var(--bad)');
  edge(corner(0, 0, -W * 0.8, -R * 0.4), corner(n - 1, 0, -W * 0.8, R * 0.4), 'var(--sky)');
  edge(corner(0, n - 1, W * 0.8, -R * 0.4), corner(n - 1, n - 1, W * 0.8, R * 0.4), 'var(--sky)');
  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      const i = r * n + c, v = b.cells[i];
      const pts = Array.from({ length: 6 }, (_, k) => {
        const a = Math.PI / 180 * (60 * k - 90);
        return `${cx(r, c) + (R - 0.8) * Math.cos(a)},${cy(r) + (R - 0.8) * Math.sin(a)}`;
      }).join(' ');
      const poly = el('polygon', { points: pts, class: `hx ${v === 1 ? 'me' : v === 2 ? 'her' : ''}${b.last.includes(i) ? ' last' : ''}${!v && can ? ' open' : ''}` });
      if (!v && can) poly.addEventListener('click', () => onclick(i));
      svg.append(poly);
    }
  }
  return svg;
}
