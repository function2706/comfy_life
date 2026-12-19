"""画面の描き直しで, 入力の途中の欄 (プルダウン・時刻・文字) のフォーカスが外れないこと (static/app.js の refresh / editingForm).

30 秒ごとの状態の取り直し (refresh) は画面を描き直す. 描き直すと欄が作り直されて, 開いていたプルダウンが閉じ, フォーカスが外れていた
(地図の「時刻を決めて調べる」のプルダウン. 前にも別の欄で起きた). 入力の途中は描き直しを待ち, 欄を離れたら描き直す.
一時データでサーバを立て, ヘッドレスのブラウザ (Edge か Chrome) で画面を開いて確かめる.
- 画面の上の「🗺 地図」で開いた地図が, 描き直しで閉じない (A40)
- 地図の時刻を決めて調べる: プルダウン・時刻の欄にフォーカスを置いたまま描き直しても, フォーカスが残る
- 予定の画面 (挿入する・置き換える・未指定時コマンド・自動の応答のタブの欄すべて. 左右の欄のスクロール位置も)・一人でタブのほかの欄・お金・ログのタブ・
  関係性と持ち物のポップ (S130. 左右の列のスクロール位置・人を選び直したあと・種類のチップのあと)・トークの約束の欄 (出ている欄はすべて)・
  買うものリストの「料理から」の献立の名前で探す欄とスクロール位置 (S131)
- 設定の「表示」の知らせの音の欄 (A33)
- 設定の「ランダムな人のくじ」: 1 行 1 つの欄のフォーカス・打ちかけの空行が描き直しで消えない・スクロール位置 (12/12)
- 設定の「データ」のセーブ読み込みのチェック (書き出し元の設定も使う) が描き直しで外れない (S46)
- 設定の検索バー・組み込みの絵のプロンプトの絞り込みと文の欄・長い一覧と検索結果のスクロール位置・節で保存しても位置が残る (12/07)
- トークの自撮りから開いた 🧩 の引き出しが, トークの描き直しで先頭へ戻らない (12/07)
- 誰かとタブ・ステージの 🧩 の引き出し (描き直し・開き直し・新しい記録で差し替わる)・買うものリスト (＋ / − で描き直す) のスクロール位置 (F30・12/12)
- 家の様子の音楽・香りのプルダウン (S61)
- ステージの ✏️ 表示中のセリフを直すダイアログの欄 (12/13)
- 誰かと → ゲームの「罰ゲーム・勝負の形を選んで遊ぶ」の欄 (A12. 家に来てもらっている形にして. 脱ぐ段階の名前・タグの欄も. S29)
- 誰かと → お願いの服の棚の名前で探す欄・系統のプルダウン (S37. 以前は「部品で合わせる」のプルダウン)
- 服の棚で選んだ服が描き直しで戻らない・コーデの下書きの色の見本 / 買うものリストの服の区分のタブと色の丸 / 服の一覧の売る色 (S35・S37)・一式の靴の欄 (S54)・コスプレの装飾の欄と分け方 (S62)・部位ごとの防寒の欄 (F37)・靴下の性質のチェック (タイツ. 12/13)
- 設定のキャラクター → 服の好みのプルダウンと色の丸 (S36)
- 誰かと → お願いのポーズ: 部位ごとに選んだものが描き直しで戻らない (S44)
- 誰かと → お願いのコーデの「家でも靴を履いてもらう」のチェックが描き直しで外れない (S68)
- 🧪 NSFW の確かめ用の欄 (サーバを確かめ用で起動): 数秒ごとの更新と描き直しでフォーカスが外れない・スクロール位置が戻らない
- 留守中の報告 (S132): 返事待ちが一番上・まとめのカード・日ごとに畳む (直近2日だけ開く)・開いたまま描き直しても閉じない・スクロール位置・境界 (日数・42字)・空/古い形・スマホ幅・Esc で既読
- 外出中・仕事中・就寝中・そばを離れている間の覆い (S138): 絵の側だけにかかり右の欄が押せる・通話と食事の欄が二重に出ない・家事などが押せて見えない・スマホ幅でも欄が下に出る・覆いのスクロールとフォーカスが描き直しで戻らない
- 欄を離れたら, 待っていた描き直しをする

    python tools/test_focus_keep.py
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
<iframe id="f" src="/" style="width:1280px;height:900px"></iframe><pre id="out">NOT RUN</pre>
<script>
const f = document.getElementById('f');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
f.onload = () => setTimeout(async () => {
  const w = f.contentWindow, d = f.contentDocument, out = [], S = w.eval('S');      // const の S は window に載らない
  const closeModal = (keep) => d.querySelectorAll('dialog[open]').forEach((x) => { if (x !== keep) x.close(); });
  // A headless browser sometimes loads this page twice at once (seen with Edge 157: two headless processes hit the server 0.1 s apart).
  // Only one screen can be active (server.py gate), so the copy that lost must not drive the app: it reports no RESULT,
  // and the runner below moves on to the next browser if the dumped copy was the one that lost.
  if (S.inactive) { document.getElementById('out').textContent = 'LOST (another copy of this page is the active screen)'; return; }
  // 欄にフォーカスを置いたまま, 周期の描き直し (refresh と, トークを開いていればトークの描き直し) を起こし, フォーカスが残るか
  const keep = async (el, name) => {
    el.focus();
    if (d.activeElement !== el) return;              // 隠れている・押せない欄は数えない
    await w.refresh(); await w.refresh();
    if (S.chatDlg && S.chatDlg.open) await w.drawChat(true);
    out.push(name + (d.activeElement === el && d.contains(el) ? ':OK'
      : ':NG(' + el.tagName + '.' + (el.className || el.type || '') + (el.title ? '/' + el.title : '') + (el.parentNode ? '<' + (el.parentNode.textContent || '').slice(0, 20) : '') + ')'));
  };
  // 場所 (root) にある欄をすべて (プルダウン・時刻・日付・数字・文字). 描き直しで作り直されるので, 毎回探し直す
  const FIELDS = 'select, input[type=time], input[type=date], input[type=number], input[type=text], input[type=search], input:not([type]), textarea';
  const keepAll = async (setup, rootSel, name) => {
    await setup();
    const n = d.querySelectorAll(rootSel + ' :is(' + FIELDS + ')').length;
    if (!n) out.push(name + ':NONE');
    for (let i = 0; i < n; i++) {
      await setup();
      const el = [...d.querySelectorAll(rootSel + ' :is(' + FIELDS + ')')][i];
      if (el && !el.disabled && el.offsetParent) await keep(el, name + i);
    }
  };
  try {
    await w.refresh(); closeModal();                 // 閉じていた間のまとめ (開いたときだけ) を先に閉じる
    // 1. 地図: 経路を調べる (時刻の欄も使える指定で)
    w.openMap();
    S.mapSel = 'park'; S.routeQ = { to: 'park', by: 'depart', at: '', res: null }; w.renderMap();
    await keep(d.querySelector('dialog[open] select'), 'map-select');
    await keep(d.querySelector('dialog[open] input[type=time]'), 'map-time');
    d.activeElement.blur(); await sleep(800);
    out.push(S.renderPending ? 'resume:NG' : 'resume:OK');
    S.mapDlg.close();
    // 1a. 画面の上の「🗺 地図」(A40): どの場面でも開け, 周期の描き直しで閉じない
    d.getElementById('btn-map').click(); await w.refresh(); await w.refresh();
    out.push('map-top' + (S.mapDlg.open && d.querySelector('dialog[open] svg') && d.querySelector('dialog[open]').textContent.includes('🗺 地図') ? ':OK' : ':NG'));
    S.mapDlg.close();
    // 1b. ギャラリーの「誰の画像か」のプルダウン (A19)
    await w.openGallery();
    await keep(d.querySelector('#gal-who'), 'gal-who');
    d.getElementById('gallery-dlg').close();
    // 1c. 留守中の報告 (S132): 返事待ちが一番上・まとめのカード・日ごとに畳む (直近2日だけ開く)。
    //     古い日と長い行を開いたまま描き直しても閉じず, スクロールが戻らない。境界 (1日/2日/3日・42字/43字・給料なしで使った分)・
    //     空の報告・古い形 (欄が欠けた報告)・スマホ幅・Esc で既読になることも確かめる
    {
      const day = 86400, noon = new Date(); noon.setHours(12, 0, 0, 0);
      const now = Math.floor(noon.getTime() / 1000);
      const item = (t, label, text, skipped, plan) => ({ t, end: t + 3600, do: 'work', label, text, skipped: !!skipped, plan: plan || null });
      const show = (rep, approaches) => {
        S.view.offline_report = rep; S.view.approaches = approaches || [];
        S.offlineShown = null; closeModal();
        d.querySelectorAll('dialog.off-dlg').forEach((x) => x.remove());
        w.renderOffline();
        return d.querySelector('dialog.off-dlg');
      };
      const base = { works: [], meets: [], calls: [], messages: [], timeline: [] };
      // 数日ぶん + 返事待ち: 順序は 返事待ち → まとめのカード → どう過ごしたか。返事待ちは下に重ねて出さない
      let dlg = show({ ...base, from: now - 4 * day, to: now, pay: 12000, wage: 20000, stamina: [40, 85],
        meets: ['公園で誰かと会った'], calls: [{ name: '誰か', t: now - 7200, label: '不在着信' }],
        messages: [{ cid: 'x', name: '誰か', t: now - 3600, text: '返事ちょうだい', mood: 0 },
                   { cid: 'y', name: '別の人', t: now - 3500, text: 'またね', mood: 0 }],
        timeline: [item(now - 4 * day, '仕事', '長い結果の文。'.repeat(12)), item(now - 3 * day, '外出', '買い物', true),
          item(now - 2 * day, '仕事', '仕事（20,000円）'), item(now - day, '食事', '家で食べた'), item(now - 3600, '休む', '家で休んでいた')] },
        [{ cid: 'x', choices: [{}] }]);
      let days = dlg ? [...dlg.querySelectorAll('.off-day')] : [];
      const folded = days.length === 5 && !days[0].open && !days[1].open && !days[2].open && days[3].open && days[4].open;
      const tx = dlg ? dlg.textContent : '';
      const waitFirst = tx.indexOf('返事を待たれている') >= 0
        && tx.indexOf('返事を待たれている') < tx.indexOf('お金')
        && tx.indexOf('お金') < tx.indexOf('どう過ごしたか')
        && !!dlg.querySelector('.off-wait button')
        && tx.split('返事ちょうだい').length === 2 && tx.includes('またね');
      const cards = dlg ? [...dlg.querySelectorAll('.off-card')].map((x) => x.textContent).join('|') : '';
      const cardOk = cards.includes('+12,000円') && cards.includes('給料 +20,000円') && cards.includes('使った分 -8,000円')
        && cards.includes('40 → 85') && cards.includes('返事待ち 1件');
      const skippedOk = tx.includes('⚠ 外出');
      days[0].open = true;
      const longRow = dlg.querySelector('details.off-row'); if (longRow) longRow.open = true;
      dlg.scrollTop = 60; const want = dlg.scrollTop;
      await w.refresh(); await w.refresh();
      out.push('offline-report' + (dlg.open && folded && waitFirst && cardOk && skippedOk && days[0].open && (!longRow || longRow.open)
        && Math.abs(dlg.scrollTop - want) <= 2 ? ':OK' : ':NG'));
      // 境界: 2日は両方開く / 3日は古い日だけ畳む / 1日は開く。42字は畳まない・43字は畳む。予定の注があれば短くても畳む
      const plan = { src: 'fallback', at: '9:00', orig: '外出', why: '雨だった', label: '家で休む' };
      dlg = show({ ...base, from: now - day, to: now + 1, pay: -3000, wage: 0, stamina: [80, 60],
        timeline: [item(now - day, '食事', 'あ'.repeat(42)), item(now - 3600, '食事', 'い'.repeat(43)),
          item(now - 1800, '休む', '短い', false, plan)] });
      days = [...dlg.querySelectorAll('.off-day')];
      const twoDays = days.length === 2 && days.every((x) => x.open);
      const rows = [...dlg.querySelectorAll('.off-row')];
      const lenOk = rows.length === 3 && rows[0].tagName !== 'DETAILS' && rows[1].tagName === 'DETAILS' && rows[2].tagName === 'DETAILS'
        && rows[2].textContent.includes('未指定時コマンド');
      const spentOk = dlg.textContent.includes('使った分 -3,000円') && !dlg.querySelector('.off-wait')
        && [...dlg.querySelectorAll('.off-card')].filter((x) => x.textContent.includes('なし')).length === 3;
      dlg = show({ ...base, from: now - 2 * day, to: now + 2, pay: 0, wage: 0, stamina: [50, 50],
        timeline: [item(now - 2 * day, '仕事', 'a'), item(now - day, '仕事', 'b'), item(now - 3600, '仕事', 'c')] });
      days = [...dlg.querySelectorAll('.off-day')];
      const threeDays = days.length === 3 && !days[0].open && days[1].open && days[2].open;
      // 空・古い形: timeline なし / stamina・meets・calls・messages・end・label・text が欠けても落ちない
      dlg = show({ from: now - 3600, to: now + 3, pay: 500, timeline: [{ t: now - 1800, do: 'sleep' }] });
      const oldOk = !!dlg && dlg.textContent.includes('—') && dlg.textContent.includes('sleep') && !dlg.textContent.includes('Invalid');
      dlg = show({ ...base, from: now - 3600, to: now + 4, pay: 0, wage: 0, stamina: [50, 50] });
      const emptyOk = !!dlg && dlg.textContent.includes('家で静かに過ごした') && !dlg.querySelector('.off-day');
      out.push('offline-edge' + (twoDays && lenOk && spentOk && threeDays && oldOk && emptyOk ? ':OK' : ':NG'));
      // スマホ幅: 横にはみ出さない
      f.style.width = '375px'; await sleep(100);
      dlg = show({ ...base, from: now - day, to: now + 5, pay: 12000, wage: 20000, stamina: [40, 85],
        messages: [{ cid: 'x', name: '誰か', t: now - 3600, text: '返事ちょうだい', mood: 0 }],
        timeline: [item(now - day, '仕事', '長い結果の文。'.repeat(12)), item(now - 3600, '休む', '家で休んでいた')] },
        [{ cid: 'x', choices: [{}] }]);
      await sleep(100);
      const narrowOk = !!dlg && dlg.scrollWidth - dlg.clientWidth <= 1 && dlg.clientWidth <= 375;
      out.push('offline-mobile' + (narrowOk ? ':OK' : ':NG(' + (dlg ? (dlg.scrollWidth - dlg.clientWidth) + '/' + dlg.clientWidth : 'gone') + ')'));
      f.style.width = '1280px'; await sleep(100);
      // Esc (cancel) でも閉じて既読になる (ダイアログが残らない)
      dlg.dispatchEvent(new w.Event('cancel', { cancelable: true }));
      await sleep(800);
      out.push('offline-esc' + (!d.contains(dlg) ? ':OK' : ':NG'));
      S.offlineShown = null;
    }
    // 1d. 外出中などの覆い (S138 = F38): 絵の側 (.stage) だけにかかり, 右の欄は見えて押せる.
    //     状態は画面側で作る (presence / on_call / meal_now を差し替えて renderAway + renderSoloTab)
    {
      const ov = d.getElementById('away-overlay'), stage = d.getElementById('stage'), side = d.querySelector('.side');
      const tabBtn = (tb) => d.querySelector('#tabs button[data-tab="' + tb + '"]');
      const hit = (el) => { const r = el.getBoundingClientRect();
        const t = d.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return !!t && (t === el || el.contains(t)); };
      const within = (a, b) => a.left >= b.left - 1 && a.right <= b.right + 1 && a.top >= b.top - 1 && a.bottom <= b.bottom + 1;
      // 前の節の取り直し (留守中の報告の既読など) が残っていると, 差し替えた状態をサーバーの状態で描き直してしまう: 済ませてから差し替える
      closeModal(); if (d.activeElement && d.activeElement.blur) d.activeElement.blur();
      await w.refresh(); await sleep(800); S.renderPending = false;
      for (const mode of ['out', 'work', 'sleep', 'left']) {
        closeModal();
        S.view.presence = { mode, label: mode, since: Date.now() / 1000 - 600 };
        S.view.on_call = { name: '相手', mins: 1, beat: null, returns: [] };
        S.view.meal_now = { label: '定食', remain: 10 };
        w.showTab('solo'); w.renderAway(); w.renderSoloTab();
        const okStage = !ov.hidden && within(ov.getBoundingClientRect(), stage.getBoundingClientRect());
        const okTabs = ['solo', 'money', 'log', 'info'].every((tb) => hit(tabBtn(tb)));
        tabBtn('money').click();
        const okClick = !d.getElementById('tab-money').hidden;
        tabBtn('solo').click();
        w.renderCommands(); w.renderMoney();   // 誰かとタブの食事中の欄・お金タブの内職も二重/押せる形になっていないか
        const calls = d.querySelectorAll('.call-panel').length;
        const meals = [...d.querySelectorAll('.solo-now')].filter((el) => el.textContent.includes('食事中（定食')).length;
        const soloCmds = [...d.querySelectorAll('#tab-solo .cat .cmd')];
        const phone = soloCmds.filter((el) => el.textContent.includes('スマホを見る'));
        const moneyTask = [...d.querySelectorAll('#tab-money .cmd')].filter((el) => el.textContent.includes('内職する'));
        // 押せない形: disabled か, 理由つき (h() の why: aria-disabled で押すと理由を出す). 休む・家事などはサーバーが決める (状態を画面側で
        // 差し替えても変わらない. サーバーで断るのは test_out_with_solo) ので, 画面側で覆いに合わせた 食べる・日記・内職 を見る (S138)
        const off = (el) => el.disabled || el.getAttribute('aria-disabled') === 'true';
        const gated = soloCmds.filter((el) => /食べる|日記|内職/.test(el.textContent));
        const okCmds = gated.length === 3 && gated.every(off) && phone.length > 0 && phone.every((el) => !off(el))
          && moneyTask.length > 0 && moneyTask.every(off);
        out.push('away-' + mode + (okStage && okTabs && okClick && calls === 1 && meals === 1 && okCmds ? ':OK'
          : ':NG(stage=' + okStage + ' tabs=' + okTabs + ' click=' + okClick + ' call=' + calls + ' meal=' + meals + ' cmds=' + okCmds
            + ' gated=' + JSON.stringify([...gated, ...moneyTask, ...phone].map((el) => el.textContent.trim().slice(0, 8) + (off(el) ? '×' : '○'))) + ')'));
      }
      // 覆いのスクロール位置と右の欄のフォーカスが, 描き直し (renderAway) で戻らない
      ov.scrollTop = 40;
      const wantTop = ov.scrollTop;
      tabBtn('money').focus();
      w.renderAway(); w.renderSoloTab();
      out.push('away-scroll-focus' + (Math.abs(ov.scrollTop - wantTop) <= 1 && d.activeElement === tabBtn('money') ? ':OK'
        : ':NG(' + ov.scrollTop + '/' + wantTop + ' focus=' + (d.activeElement && d.activeElement.dataset.tab) + ')'));
      // スマホ幅: 絵と欄が縦に並び, 覆いは絵の側だけ (欄は下に出て押せる)
      f.style.width = '375px'; await sleep(300);
      tabBtn('solo').scrollIntoView();
      const sr = stage.getBoundingClientRect(), dr = side.getBoundingClientRect();   // 覆いと同じく, 欄を見える所へ送ったあとで測る
      const card = ov.querySelector('.away-card');
      const okPhone = within(ov.getBoundingClientRect(), sr) && sr.height > 100 && card && card.getBoundingClientRect().height > 0
        && dr.top >= sr.bottom - 1 && hit(tabBtn('solo'));   // 一人でも覆いの置き場の高さが 0 にならない
      out.push('away-phone' + (okPhone ? ':OK' : ':NG(ov=' + JSON.stringify(ov.getBoundingClientRect()) + ' stage=' + JSON.stringify(sr) + ' sideTop=' + dr.top + ')'));
      f.style.width = '1280px'; await sleep(300);
      S.view.on_call = null; S.view.meal_now = null;
      await w.refresh(); closeModal();
      out.push('away-back' + (ov.hidden ? ':OK' : ':NG(戻っても覆いが出ている)'));
    }
    // 2. 予定の画面 (一人でタブの「予定を組む」で開く): 予定を入れる (すること・いる時間の始まりと終わり)・未指定時コマンド・自動の応答のタブごとに, 出ている欄すべて
    for (const md of ['add', 'fallback', 'auto']) {
      await keepAll(() => { closeModal(S.planDlg); w.showTab('solo'); S.planMode = md; S.planF = { from: '09:00', to: '11:00', do: 'out', place: 'mall' }; w.openPlan(); },
        'dialog.plan-dlg', 'plan-' + md);
    }
    S.planDlg.close();
    // 3. 一人で: 本を読む・映画のジャンルなど, 一人でタブのほかの欄
    await keepAll(() => { closeModal(); w.showTab('solo'); S.readOpen = 'movie'; w.renderSoloTab(); }, '#tab-solo', 'solo');
    // 4. お金・ログのタブ・関係性と持ち物のポップ (S130. 上の帯の 👥 / 🎒 で開く)
    for (const tb of ['money', 'log']) await keepAll(() => { closeModal(); w.showTab(tb); }, '#tab-' + tb, tb);
    await keepAll(() => { closeModal(); w.openPeople(); }, '#people-dlg', 'people');
    await keepAll(() => { closeModal(); S.invKind = 'all'; w.openItems(); }, '#items-dlg', 'items');
    // 買うものリストの「料理から」(S131): 献立の名前で探す欄 (打ちかけでも描き直しで消えない)
    await keepAll(() => { closeModal(); S.slDish = { q: 'チャ', genre: '', sel: 'chahan' }; w.openShopList('dish'); }, '#shoplist-dlg', 'shoplist-dish');
    // 4a. 家の様子: 音楽のジャンル・香り・焚き方のプルダウン (S61)
    await keepAll(() => { closeModal(); w.openHome(); }, 'dialog.home-dlg', 'home');
    // 4a2. ステージの ✏️ 表示中のセリフを直す: 当たったセリフの欄 (12/13). 性格の無いキャラなら付けてから
    {
      const cid = S.boot.characters[0].id, ch = (await w.api('/api/character?id=' + cid)).character;
      if (!ch.persona_id) { ch.persona_id = S.boot.personas[0].id; await w.api('/api/character/save', { data: ch }); await w.loadBoot(); }
      const pd = await w.api('/api/persona?id=' + encodeURIComponent(ch.persona_id));
      const k = Object.keys(pd.persona.lines).find((x) => String([].concat(pd.persona.lines[x])[0]).length > 8);
      const e = { who: cid, action_name: 'x', text: String([].concat(pd.persona.lines[k])[0]).replace(/\{[A-Za-z0-9_]+\}/g, '') };
      await keepAll(async () => { closeModal(S.lineDlg); await w.openLineEdit(e); }, 'dialog.line-dlg', 'line-edit');
      if (S.lineDlg) S.lineDlg.close();
    }
    // 4b. スクロール位置 (F9): 右の欄の各タブ・地図で, 欄の中をスクロールしたまま描き直しても, 先頭に戻らない (app.js の scrollMarks).
    //     欄を低くして必ずスクロールできるようにし, その中でスクロールできる入れ子の欄 (買うものリストなど) も, あれば全部確かめる
    const low = d.createElement('style');
    // (.plan は描き直しのたびに作り直される欄: 作り直される入れ子の欄でも位置が残ること. 外側の欄は作り直されないので元から残る)
    low.textContent = '.tab-body{max-height:140px!important;overflow:auto!important}.plan-left,.plan-right{max-height:90px!important;overflow:auto!important}';
    d.head.append(low);
    const scrollers = (root) => [root, ...root.querySelectorAll('*')].filter((el) => el.offsetParent && el.scrollHeight > el.clientHeight + 30
      && ['auto', 'scroll'].includes(w.getComputedStyle(el).overflowY));
    const keepScrollAll = async (setup, rootSel, name) => {
      await setup();
      const n = scrollers(d.querySelector(rootSel)).length;
      if (!n) out.push(name + ':NONE');
      for (let i = 0; i < n; i++) {
        await setup();
        const el = scrollers(d.querySelector(rootSel))[i];
        if (!el) continue;
        el.scrollTop = 24;
        const want = el.scrollTop;
        await w.refresh(); await w.refresh();
        const el2 = scrollers(d.querySelector(rootSel))[i];
        out.push(name + i + (el2 && want > 0 && Math.abs(el2.scrollTop - want) <= 1 ? ':OK' : ':NG(' + (el2 ? el2.scrollTop : 'gone') + '/' + want + ')'));
      }
    };
    for (const tb of ['solo', 'money', 'log']) await keepScrollAll(() => { closeModal(); w.showTab(tb); }, '#tab-' + tb, 'scroll-' + tb);
    // 関係性のポップ: 左の人の一覧・右のその人のこと (人を選び直したあとも). 持ち物のポップ: 家とカバンの列 (種類のチップを押したあとも)
    const ppl = (S.view.people || []).map((p) => p.id);
    await keepScrollAll(() => { closeModal(S.peopleDlg); S.peopleSel = ppl[0]; w.openPeople(); }, '#people-dlg', 'scroll-people');
    if (ppl.length > 1) await keepScrollAll(() => { closeModal(S.peopleDlg); w.openPeople(ppl[ppl.length - 1]); }, '#people-dlg', 'scroll-people-sel');
    if (S.peopleDlg) S.peopleDlg.close();
    await keepScrollAll(() => { closeModal(S.itemsDlg); S.invKind = 'all'; w.openItems(); }, '#items-dlg', 'scroll-items');
    await keepScrollAll(() => { closeModal(S.itemsDlg); S.invKind = 'food'; w.openItems(); }, '#items-dlg', 'scroll-items-food');
    if (S.itemsDlg) S.itemsDlg.close();
    S.invKind = 'all';
    // 買うものリストの中の欄 (リスト・料理から): 描き直しで先頭へ戻らない
    const low4 = d.createElement('style'); low4.textContent = '.sl-body{max-height:120px!important;flex:none!important}'; d.head.append(low4);
    await keepScrollAll(() => { closeModal(S.slDlg); S.slDish = { q: '', genre: '', sel: 'curry' }; w.openShopList('dish'); }, '#shoplist-dlg', 'scroll-shoplist-dish');
    if (S.slDlg) S.slDlg.close();
    low4.remove();
    // 予定の画面の左 (その日の流れ)・右 (組む欄)
    await keepScrollAll(() => { closeModal(S.planDlg); w.showTab('solo'); S.planMode = 'add'; w.openPlan(); }, 'dialog.plan-dlg', 'scroll-plan');
    if (S.planDlg) S.planDlg.close();
    await keepScrollAll(() => { closeModal(); w.openMap(); S.mapSel = 'park'; w.renderMap(); }, 'dialog[open]', 'scroll-map');
    closeModal(); low.remove();
    // 4d. 誰かと → ゲーム: 罰ゲーム・勝負の形の欄 (A12. お金・行き先・呼び方・禁止のプルダウン, 形, n).
    // 時刻しだいで同居相手がそばにいないので, セーブエディタで家に来てもらっている形にする (あとで消す)
    const gcid = ((S.view.people || [])[0] || {}).id;
    const now0 = Date.now() / 1000;
    try { await w.api('/api/save/set', { path: ['player', 'presence', 'with'], value: { cid: gcid, mode: 'guest', t: now0, until: now0 + 36000 } }); }
    catch (e) { out.push('gsetup:' + e.message); }
    await w.refresh();
    // 4c3. スクロール位置 (F30・12/12): 誰かとタブ・ステージの 🧩 の引き出し・買うものリスト (＋ / − のたびに窓を描き直す)
    {
      const low2 = d.createElement('style');
      low2.textContent = '.tab-body{max-height:140px!important;overflow:auto!important}';
      d.head.append(low2);
      await keepScrollAll(() => { closeModal(); w.showTab('with'); }, '#tab-with', 'scroll-with');
      low2.remove(); closeModal();
      // ステージの 🧩: 描き直し・同じ記録の開き直し・新しい記録が出て差し替わる のどれでも先頭へ戻らない
      const pd = d.getElementById('prompt-drawer');
      w.pdToBody(); pd.hidden = false;
      await w.fillPromptDrawer(S.current || null);
      const db = pd.querySelector('.drawer-body');
      const filler = d.createElement('div'); filler.style.height = '2000px'; db.append(filler);
      db.style.maxHeight = '200px'; db.style.overflowY = 'auto';
      db.scrollTop = 300;
      const want = db.scrollTop;
      await w.refresh(); await w.refresh();
      await w.fillPromptDrawer(S.current || null);
      const other = (S.view.log || []).find((x) => !S.current || x.id !== S.current.id);
      if (other) { S.pdEntry = null; await w.fillPromptDrawer(other); }
      await sleep(300);
      const now = db.scrollTop;
      out.push('scroll-pd-stage' + (want > 0 && Math.abs(now - want) <= 1 ? ':OK' : ':NG(' + now + '/' + want + ')'));
      filler.remove(); db.style.maxHeight = ''; db.style.overflowY = ''; pd.hidden = true;
      // 買うものリスト: ＋ / − で窓を描き直しても, 読んでいた位置のまま
      w.openShopList('kind');
      const sl = S.slDlg.querySelector('.sl-body');        // S131: 窓の中の欄がスクロールする (予定の画面と同じ形)
      sl.style.height = '200px'; sl.style.flex = 'none';
      sl.scrollTop = 150;
      const want2 = sl.scrollTop;
      const iid = (((S.boot.catalog || {}).items || [])[0] || {}).id;
      await w.shopListSet('/api/items/list', iid, 1); await w.refresh();
      await w.shopListSet('/api/items/list', iid, 0);
      const sl2 = S.slDlg.querySelector('.sl-body');
      const now2 = sl2.scrollTop;
      out.push('scroll-shoplist' + (want2 > 0 && Math.abs(now2 - want2) <= 1 ? ':OK' : ':NG(' + now2 + '/' + want2 + ')'));
      sl2.style.height = ''; sl2.style.flex = ''; S.slDlg.close();
    }
    // 4c4. 二人で過ごす場面の欄 (A90 段 2. S117): 欄は 1.5 秒ごとの問い合わせ・選んだあとに描き直す. 誰かとタブのスクロール位置が,
    // その描き直しと 30 秒ごとの描き直しで先頭に戻らない. NSFW モード・20 歳・開放度を一時に入れ, 誘って場面に入る (あとで戻す)
    {
      try {
        await w.api('/api/settings', { settings: { nsfw: true } });
        await w.api('/api/save/set', { path: ['char', gcid, 'age'], value: 24 });
        await w.api('/api/save/set', { path: ['char', gcid, 'intim'], value: { open: 9.5, cap: 3, casual: 1 } });
        for (const [k, v] of Object.entries({ affection: 95, trust: 90, mood: 80, energy: 90, sleepiness: 5, hygiene: 90, health: 100 })) {
          await w.api('/api/save/set', { path: ['state', gcid, 'params', k], value: v });
        }
        await w.refresh();
        await w.api('/api/act', { action: 'intim_invite', character: gcid });
        await w.refresh();
      } catch (e) { out.push('isetup:' + e.message); }
      if (!S.view.on_intim) out.push('scroll-intim:NONE');
      else {
        const low3 = d.createElement('style');
        low3.textContent = '.tab-body{max-height:140px!important;overflow:auto!important}';
        d.head.append(low3);
        closeModal(); w.showTab('with');
        const el = scrollers(d.querySelector('#tab-with'))[0];
        if (el) {
          el.scrollTop = 40;
          const want = el.scrollTop;
          w.redrawIntim(); await w.intimSync(true); await w.refresh(); w.redrawIntim();
          const el2 = scrollers(d.querySelector('#tab-with'))[0];
          out.push('scroll-intim' + (el2 && want > 0 && Math.abs(el2.scrollTop - want) <= 1 ? ':OK' : ':NG(' + (el2 ? el2.scrollTop : 'gone') + '/' + want + ')'));
        } else out.push('scroll-intim:NONE');
        low3.remove();
        try {
          await w.api('/api/intim/move', { kind: 'stop' });
          const c = (await w.api('/api/phone/live')).intim;
          if (c && c.beat) await w.api('/api/intim/move', { kind: 'answer', arg: 'no', beat: c.beat.id });
        } catch (e) { out.push('iend:' + e.message); }
      }
      await w.api('/api/settings', { settings: { nsfw: false } });
      await w.refresh();
    }
    await keepAll(() => {
      closeModal(); w.showTab('with'); w.showSub('games');
      S.ff = { connect4: { open: true, stagesOpen: true, pens: ['money', 'date', 'callname', 'ban', 'strip'], form: 'first', n: 3, opt: { money: '1000', date: '', call: '', ban: 'phone' } } };
      (S.view.games.list || []).forEach((g) => { g.base_ok = true; });      // 相手の手が空いていない時刻でも欄を出す (欄のフォーカスだけを見る)
      w.renderGames();
    }, '#tab-games .ff-pick', 'forfeit');
    // 4d2. 卓のゲーム (4 人麻雀. S22 / S23 / S24): 東風戦 / 半荘・CPU の強さ・決まり (赤ドラ・喰いタン・延長・ウマ・オカ・和了りやめ・トビ) のプルダウン (CPU は家のゲーム機のときだけ出る)
    await keepAll(() => {
      closeModal(); w.showTab('with'); w.showSub('games');
      (S.view.games.list || []).forEach((g) => { g.base_ok = true; if (g.table && !g.table.cpu.length) g.table.cpu = [{ id: 'weak', label: '弱い' }, { id: 'normal', label: 'ふつう' }]; });
      w.renderGames();
    }, '#tab-games .tbl-opts', 'table');
    // 4e0. 招いた相手は着替えを持ってこない (着替えの欄・組み合わせの欄が出ない. A59 段 2): 服の棚で服を選んでも,
    // 「コーデに入れる」は出さず, 理由を出す (以前は押せたが, 入れた先の欄が見えなかった)
    closeModal(); w.showTab('with'); w.showSub('dress'); S.cz = {}; S.coordDraft = {}; w.renderDress();
    {
      const tl = [...d.querySelectorAll('#tab-dress .cz-tile')];
      const pick = tl.find((x) => !/🧥/.test(x.textContent)) || tl[0];
      if (!pick) out.push('guest-coord:NONE');
      else {
        pick.click(); await w.refresh();
        const det = d.querySelector('#tab-dress .cz-det');
        const bad = det && [...det.querySelectorAll('button')].some((b) => !b.disabled && /コーデ/.test(b.textContent));
        out.push('guest-coord' + (det && !bad && !d.querySelector('#tab-dress .coord-slots') ? ':OK' : ':NG(' + (det ? det.textContent.slice(0, 60) : 'なし') + ')'));
      }
      S.cz = {};
    }
    // 4e. 誰かと → お願い: 服の棚 (S37) の名前で探す欄・系統のプルダウン. ここからは, 着替えを頼める相手の家にいる形にする
    try { await w.api('/api/save/set', { path: ['player', 'presence', 'with'], value: { cid: gcid, mode: 'visit', t: now0, until: now0 + 36000 } }); }
    catch (e) { out.push('vsetup:' + e.message); }
    await w.refresh();
    await keepAll(() => { closeModal(); w.showTab('with'); w.showSub('dress'); w.renderDress(); }, '#tab-dress .closet', 'closet');
    // 4f. 服の棚 (S37): 選んだ服とタブは描き直しても残る (タイルに色の見本). 部品を「コーデに入れる」と下書きに色の見本つきで出る
    closeModal(); w.showTab('with'); w.showSub('dress'); S.cz = {}; S.coordDraft = {}; w.renderDress();
    {
      const tiles = () => [...d.querySelectorAll('#tab-dress .cz-tile')];
      const t1 = tiles()[1];
      if (!t1) out.push('owned:NONE');
      else {
        const nm = t1.querySelector('.cz-name').textContent; t1.click();
        await w.refresh(); await w.refresh();
        const on = d.querySelector('#tab-dress .cz-tile.on');
        out.push('owned' + (on && on.querySelector('.cz-name').textContent === nm && d.querySelector('#tab-dress .cz-tile .swatch') ? ':OK' : ':NG'));
      }
      // 選んだ服が一式 (コーデに入れられない) だと「コーデに入れる」が無い: 部品の服が出るまでタブ・タイルを順に見る (並びは季節・持ち物しだい)
      const addBtn = () => [...d.querySelectorAll('#tab-dress .cz-det button')].find((b) => b.textContent.includes('コーデに'));
      for (let ti = 0; !addBtn() && ti < d.querySelectorAll('#tab-dress .slot-tabs button').length; ti++) {
        d.querySelectorAll('#tab-dress .slot-tabs button')[ti].click();
        for (let k = 0; !addBtn() && k < Math.min(4, tiles().length); k++) tiles()[k].click();
      }
      const add = addBtn();
      if (!add) out.push('coord-swatch:NONE');
      else {
        const what = (d.querySelector('#tab-dress .cz-det b') || {}).textContent || '', lab = add.textContent;
        add.click();
        const slots = d.querySelector('#tab-dress .coord-slots');
        out.push('coord-swatch' + (d.querySelector('#tab-dress .coord-slots .swatch') ? ':OK'
          : ':NG(' + (what + '/' + lab + '/' + (slots ? slots.textContent : 'なし')).replace(/\s+/g, '_').slice(0, 160) + ')'));
      }
    }
    // 4f2. ポーズ (S44): 部位ごとに選んだもの (立つ + ピース) が描き直しで戻らない. 合わないもの (頬杖) は押せない
    {
      const pb = (t) => [...d.querySelectorAll('#tab-dress button.outfit')].find((b) => b.textContent.includes(t));
      S.poseSel = null; w.renderDress();
      if (!pb('立つ')) out.push('pose-sel:NONE');
      else {
        pb('立つ').click(); pb('ピース').click();
        await w.refresh(); await w.refresh();
        const on = [...d.querySelectorAll('#tab-dress button.outfit.on')].map((b) => b.textContent);
        const ng = pb('頬杖');
        out.push('pose-sel' + (on.some((x) => x.includes('立つ')) && on.some((x) => x.includes('ピース')) && ng && ng.classList.contains('dis')
          && d.querySelector('#tab-dress').textContent.includes('これで頼む') ? ':OK' : ':NG(' + on.join(',') + ')'));
        S.poseSel = null;
      }
    }
    // 4f3. 家でも靴を履いてもらう (S68): 靴を下書きに入れるとチェックが出て, 付けたチェックが描き直しで外れない
    try {
      let t = w.eval('T()');
      if (t && !(t.wardrobe || []).some((o) => o.slot === 'shoes')) {        // 靴を持っていなければ持たせる
        const c = (await (await w.fetch('/api/character?id=' + encodeURIComponent(t.character))).json()).character;
        c.clothes = (c.clothes || []).concat([{ id: 'p_sneakers', from: 'player', t: Date.now() / 1000 }]);
        await w.api('/api/character/save', { data: c });
        await w.refresh(); t = w.eval('T()');
      }
      const own = (t && t.wardrobe) || [], sh = own.find((o) => o.slot === 'shoes');
      if (!sh) out.push('shoes-in:NONE(' + (t ? (t.wardrobe || []).map((o) => o.slot).join('_') : 'no-T') + ')');
      else {
        w.renderDress();
        const cd = S.coordDraft[t.character] || {};
        const slot = sh.slot === 'shoes' ? 'shoes' : 'set', prev = cd[slot];
        cd[slot] = sh.key; w.renderDress();
        const box = () => [...d.querySelectorAll('#tab-dress label')].find((l) => l.textContent.includes('家でも靴'));
        const b0 = box();
        if (!b0) out.push('shoes-in:NG(no box)');
        else {
          b0.querySelector('input').click();
          await w.refresh(); await w.refresh();
          const b1 = box();
          out.push('shoes-in' + (b1 && b1.querySelector('input').checked ? ':OK' : ':NG'));
        }
        if (prev) cd[slot] = prev; else delete cd[slot];
        S.shoesIn = {}; w.renderDress();
      }
    } catch (e) { out.push('shoes-in:ERR(' + e.message + ')'); }
    // スマホ幅 (375px) で, 着せ替えの部品の欄・色の見本・持っている服が, タブの欄から横にはみ出さない
    f.style.width = '375px'; await sleep(600); w.renderDress(); await sleep(100);
    const td = d.querySelector('#tab-dress'), tr = td.getBoundingClientRect().right;
    const over = [...td.querySelectorAll('*')].filter((e) => e.offsetParent && e.getBoundingClientRect().right > tr + 1)
      .map((e) => e.tagName + '.' + (e.className || '') + '<' + (e.textContent || '').slice(0, 12)).slice(0, 4).join('|');
    out.push('narrow-dress' + (tr > 200 && !over ? ':OK' : ':NG(' + Math.round(tr) + '/' + over + ')'));
    f.style.width = '1280px'; await sleep(400);
    S.coordDraft = {};
    try { await w.api('/api/save/del', { path: ['player', 'presence', 'with'] }); } catch (e) { out.push('gclean:' + e.message); }
    await w.refresh(); closeModal();
    // 4g. 買うものリスト (S35・S37): 種類ごとのサブタブ「服」は服の棚 (区分のタブ), 色は色の丸. 選んだ色とタブは描き直しても残る
    closeModal(); S.slKind = 'clothes'; w.openShopList('kind');
    const tabs = () => [...d.querySelectorAll('dialog[open] .slot-tabs button')];
    if (tabs().length < 3) out.push('shop-tabs:NG(' + tabs().length + ')');
    else {
      const t2 = tabs().find((b) => b.textContent.startsWith('ボトムス'));
      t2.click();
      const dots = () => [...d.querySelectorAll('dialog[open] .color-dots')][0];
      const pick = dots().querySelectorAll('button.swatch')[2];
      const name = pick.title; pick.click();
      await w.refresh(); await w.refresh(); w.drawShopList();
      const on = dots().querySelector('button.swatch.on');
      out.push('shop-tabs' + (tabs().find((b) => b.classList.contains('primary')).textContent.startsWith('ボトムス') && on && on.title === name
        && dots().querySelector('.color-name').textContent === name ? ':OK' : ':NG'));
    }
    // スマホ幅 (375px) で, 区分のタブ・色の丸が買うものリストの窓から横にはみ出さない
    f.style.width = '375px'; await sleep(600); w.drawShopList();
    const sd = d.querySelector('dialog[open]'), sb = sd.querySelector('.sl-body') || sd;
    const overS = Math.max(sd.scrollWidth - sd.clientWidth, sb.scrollWidth - sb.clientWidth);
    out.push('narrow-shop' + (overS <= 1 ? ':OK' : ':NG(' + overS + ')'));
    f.style.width = '1280px'; await sleep(400);
    S.slDlg.close();
    // 4h. 設定の服の一覧 (S35): 売る色を色の丸で切り替える (全部付いている = 空, 1 つ外すと 13 色)
    closeModal(); S.cz = Object.assign(S.cz || {}, { olist: { tab: 'bottom', sel: 'p_miniskirt', q: '', style: '', season: false } });
    await w.openSettings('outfits');
    const sc = [...d.querySelectorAll('#sbody .color-dots')].find((x) => x.closest('.card').textContent.includes('ミニスカート'));
    if (!sc) out.push('sell-colors:NONE');
    else {
      sc.querySelector('button.swatch').click();
      const sc2 = [...d.querySelectorAll('#sbody .color-dots')].find((x) => x.closest('.card').textContent.includes('ミニスカート'));
      out.push('sell-colors' + (sc2.querySelectorAll('button.swatch.off').length === 1 && sc2.textContent.includes('13 色') ? ':OK' : ':NG'));
    }
    closeModal();
    // 4h2. 設定の服の一覧 (S54): 一式の靴の欄 (外にいるときだけ描く). 既定のチャイナドレスは high heels が pos から分けてある
    S.cz = Object.assign(S.cz || {}, { olist: { tab: 'dress', sel: 'china', q: '', style: '', season: false } });
    await w.openSettings('outfits');
    {
      const se = d.querySelector('#sbody .card input[placeholder="sneakers"]');
      if (!se) out.push('outfit-shoes:NONE');
      else if (se.value !== 'high heels') out.push('outfit-shoes:NG(' + se.value + ')');
      else await keep(se, 'outfit-shoes');
    }
    closeModal();
    // 4h3. 設定の服の一覧 (S62): コスプレの装飾の欄 (1 行に「プロンプト = 名前」) と分け方のプルダウン. 既定のメイド服はヘッドドレス
    S.cz = Object.assign(S.cz || {}, { olist: { tab: 'costume', sel: 'maid', q: '', style: '', season: false } });
    await w.openSettings('outfits');
    {
      const de = d.querySelector('#sbody .card textarea[placeholder="maid headdress = ヘッドドレス"]');
      if (!de) out.push('outfit-deco:NONE');
      else if (!de.value.includes('maid headdress = ヘッドドレス')) out.push('outfit-deco:NG(' + de.value + ')');
      else await keep(de, 'outfit-deco');
      const gs = [...d.querySelectorAll('#sbody .card select')].find((x) => [...x.options].some((op) => op.textContent === '一式（組み合わせない）'));
      if (!gs) out.push('outfit-group:NONE');
      else await keep(gs, 'outfit-group');
    }
    closeModal();
    // 4h3b. 設定の服の一覧 (F37): 部位ごとの防寒の数字の欄. 既定のロングブーツは足元 1.2. 打ちかけで描き直してもフォーカスと値が残る
    S.cz = Object.assign(S.cz || {}, { olist: { tab: 'shoes', sel: 'p_knee_boots', q: '', style: '', season: false } });
    await w.openSettings('outfits');
    {
      const wi = () => [...d.querySelectorAll('#sbody .card .outfit-warm input[type=number]')];
      if (wi().length !== 4) out.push('outfit-warm:NONE');
      else if (wi()[3].value !== '1.2') out.push('outfit-warm:NG(' + wi()[3].value + ')');
      else {
        const el = wi()[3]; el.focus(); el.value = '1.4'; el.dispatchEvent(new Event('input', { bubbles: true }));
        await w.refresh(); await w.refresh();
        out.push('outfit-warm' + (d.activeElement === el && d.contains(el) && el.value === '1.4' ? ':OK' : ':NG'));
      }
    }
    closeModal();
    // 4h4. 設定の服の一覧 (12/13): 靴下の「性質」のチェック (タイツ). 既定のタイツは付いている. 外して描き直しても外れたまま
    S.cz = Object.assign(S.cz || {}, { olist: { tab: 'legwear', sel: 'p_pantyhose', q: '', style: '', season: false } });
    await w.openSettings('outfits');
    {
      const tc = () => { const r = [...d.querySelectorAll('#sbody .card .outfit-tags')].find((x) => x.textContent.startsWith('性質')); return r && r.querySelector('input[type=checkbox]'); };
      if (!tc()) out.push('outfit-traits:NONE');
      else if (!tc().checked) out.push('outfit-traits:NG(既定で付いていない)');
      else {
        tc().click();
        await w.refresh(); await w.refresh();
        out.push('outfit-traits' + (tc() && !tc().checked ? ':OK' : ':NG'));
      }
    }
    closeModal();
    // 4i. 設定のキャラクター → 服の好み (S36): 種類の好き嫌い・部位のこだわりのプルダウン. 色の丸と系統を押しても描き直しで戻らない
    await keepAll(async () => { closeModal(); await w.openSettings('char'); }, '#sbody .fashion-edit', 'fashion');
    {
      const fe = () => d.querySelector('#sbody .fashion-edit');
      const dot = fe() && [...fe().querySelectorAll('.color-dots')][0].querySelector('button.swatch.off');
      if (!dot) out.push('fashion-dot:NONE');
      else {
        const nm = dot.title; dot.click();
        await w.refresh(); await w.refresh();
        out.push('fashion-dot' + (fe() && fe().textContent.includes(nm) && [...fe().querySelectorAll('.color-dots')][0].querySelector('button.swatch.on[title="' + nm + '"]') ? ':OK' : ':NG'));
      }
    }
    closeModal();
    // 4c. 設定の「表示」: 知らせの音の欄 (A33. 種類ごとの音のプルダウン)
    await keepAll(async () => { closeModal(); await w.openSettings('display'); }, '#sbody .sound-table', 'sound');
    closeModal();
    // 4c2. 設定の検索バー・組み込みの絵のプロンプト (12/07): 欄のフォーカスと, 長い一覧・検索結果のスクロール位置
    closeModal(); await w.openSettings('builtin');
    await keep(d.getElementById('snav-q'), 'settings-find');
    await keep(d.getElementById('builtin-q'), 'builtin-q');
    {
      const ta = d.querySelector('#sbody .card textarea');
      if (!ta) out.push('builtin-text:NONE'); else await keep(ta, 'builtin-text');
      if (d.activeElement && d.activeElement.blur) d.activeElement.blur();
      const keepScroll = async (name) => {
        const sb = d.getElementById('sbody');
        sb.scrollTop = 200;
        const want = sb.scrollTop;
        await w.refresh(); await w.refresh();
        const now = d.getElementById('sbody').scrollTop;
        out.push(name + (want > 0 && Math.abs(now - want) <= 1 ? ':OK' : ':NG(' + now + '/' + want + ')'));
      };
      await keepScroll('scroll-builtin');
      const q = d.getElementById('snav-q');
      q.value = 'a'; q.dispatchEvent(new w.Event('input'));
      await keepScroll('scroll-find');
      out.push('find-kept' + (d.querySelectorAll('#sbody .sfind button').length > 10 ? ':OK' : ':NG'));
      q.value = ''; q.dispatchEvent(new w.Event('input'));
      // 節で「保存」を押しても, 読んでいた位置のまま (12/07: 保存のあとの読み直しで先頭へ戻っていた)
      {
        const sb = d.getElementById('sbody');
        sb.scrollTop = 300;
        const want = sb.scrollTop;
        d.querySelector('#sbody .sbar .btn.primary').click();
        await sleep(2000);
        const now = d.getElementById('sbody').scrollTop;
        out.push('scroll-save' + (want > 0 && Math.abs(now - want) <= 1 ? ':OK' : ':NG(' + now + '/' + want + ')'));
      }
    }
    closeModal();
    // 4c2b. 設定の「データ」: セーブ読み込みの「書き出し元の設定・workflow も使う」チェックが描き直しで外れない (S46)
    {
      await w.openSettings('data');
      const box = () => [...d.querySelectorAll('#sbody label.check')].find((x) => x.textContent.includes('書き出し元の設定'));
      const el = box() && box().querySelector('input[type=checkbox]');
      if (!el) out.push('import-settings:NONE');
      else {
        el.click();
        await w.refresh(); await w.refresh();
        const el2 = box() && box().querySelector('input[type=checkbox]');
        out.push('import-settings' + (el2 && el2.checked ? ':OK' : ':NG'));
        if (el2 && el2.checked) el2.click();
      }
    }
    closeModal();
    // 4c3. 設定の「ランダムな人のくじ」(12/12): 1 行 1 つの欄のフォーカス・打ちかけの空行・スクロール位置
    await keepAll(async () => { closeModal(); await w.openSettings('newface'); }, '#sbody .card', 'newface');
    {
      const ta = () => [...d.querySelectorAll('#sbody .card textarea')][1];
      const t0 = ta();
      if (!t0) out.push('newface-text:NONE');
      else {
        t0.focus(); t0.value = t0.value + '\n'; t0.dispatchEvent(new w.Event('input'));
        await w.refresh(); await w.refresh();
        out.push('newface-typing' + (ta() && ta().value.endsWith('\n') ? ':OK' : ':NG'));
        if (d.activeElement && d.activeElement.blur) d.activeElement.blur();
        const sb = d.getElementById('sbody');
        sb.scrollTop = 200;
        const want = sb.scrollTop;
        await w.refresh(); await w.refresh();
        const now = d.getElementById('sbody').scrollTop;
        out.push('scroll-newface' + (want > 0 && Math.abs(now - want) <= 1 ? ':OK' : ':NG(' + now + '/' + want + ')'));
      }
    }
    closeModal();
    // 5. トーク: 約束の欄 (日時・行き先)
    const cid = ((S.view.people || [])[0] || {}).id;
    if (cid) {
      // 約束の欄は, 離れている連絡先の相手だけ: 一時データの町では同居しているので, セーブエディタで連絡先の間柄にする
      try { await w.api('/api/save/set', { path: ['player', 'bonds', cid, 'stage'], value: 'contact' }); } catch (e) { out.push('setup:' + e.message); }
      try { await w.api('/api/save/del', { path: ['player', 'with'] }); } catch (e) { /* 一緒にいなければ無い */ }
      await w.refresh(); closeModal();
      w.openChat(cid); await sleep(1500);
      await keepAll(async () => { closeModal(S.chatDlg); S.apForm = S.apForm || {}; S.chatTab = 'invite'; await w.drawChat(); }, 'dialog[open]', 'chat');
      if (out[out.length - 1] === 'chat:NONE') out.push('chatdbg:' + (S.chatDlg.innerText || '').replace(/\s+/g, '_').slice(-120));
      // 5b. トークの自撮りから開いた 🧩 (引き出しはトークの画面の中へ移る): トークの描き直しで引き出しが先頭へ戻らない (12/07)
      {
        const pd = d.getElementById('prompt-drawer');
        S.pdInChat = true; S.chatDlg.append(pd); pd.hidden = false;
        const db = pd.querySelector('.drawer-body');
        const filler = d.createElement('div'); filler.style.height = '2000px'; db.append(filler);     // 必ずスクロールできるように
        db.style.maxHeight = '200px'; db.style.overflowY = 'auto';      // 画面なしのブラウザでは引き出しの高さが決まらず, スクロールしなかった
        db.scrollTop = 300;
        const want = db.scrollTop;
        await w.drawChat(true); await w.refresh(); await w.drawChat(true);
        const now = d.getElementById('prompt-drawer').querySelector('.drawer-body').scrollTop;
        out.push('scroll-pd-chat' + (want > 0 && Math.abs(now - want) <= 1 && S.chatDlg.contains(pd) ? ':OK' : ':NG(' + now + '/' + want + ')'));
        filler.remove(); db.style.maxHeight = ''; db.style.overflowY = ''; pd.hidden = true; w.pdToBody();
      }
      // 6. トーク: スタンプなどの選択欄のスクロール位置 (F9. 描き直しで先頭に戻らない). 欄を低くして, 必ずスクロールできるようにする
      const st = d.createElement('style');
      st.textContent = '.chat-pick-list{max-height:26px!important;overflow:auto!important}';
      d.head.append(st);
      S.apForm = null; S.chatPick = 'stamp'; await w.drawChat();
      let pl = d.querySelector('dialog[open] .chat-pick-list');
      if (!pl || pl.scrollHeight <= pl.clientHeight + 4) out.push('pickscroll:NONE');
      else {
        pl.scrollTop = 20;
        const want = pl.scrollTop;
        await w.refresh(); await w.drawChat(true);
        pl = d.querySelector('dialog[open] .chat-pick-list');
        out.push('pickscroll' + (pl && want > 0 && Math.abs(pl.scrollTop - want) <= 1 ? ':OK' : ':NG(' + (pl ? pl.scrollTop : 'gone') + '/' + want + ')'));
      }
      st.remove();
      // 7. 謝る・お礼の理由を記憶で選ぶ窓 (A20): 描き直しで閉じない・選択肢 (並びも) が変わらない
      for (const kind of ['apology', 'thanks']) {
        await w.quizDialog(cid, kind, 'test', () => {});
        const qd = d.querySelector('dialog.quiz-dlg[open]');
        const before = qd ? qd.innerText : '';
        await w.refresh(); await w.refresh(); await w.drawChat(true);
        const qd2 = d.querySelector('dialog.quiz-dlg[open]');
        out.push('quiz-' + kind + (qd && qd2 === qd && qd.innerText === before && qd.querySelectorAll('.quiz-choice').length >= 2 ? ':OK' : ':NG'));
        if (qd) { qd.close(); qd.remove(); }
      }
    }
    // 8. 🧪 NSFW の確かめ用 (サーバを KURASHI_LAB=nsfw で起動. core/nsfwlab.py): 入力欄が, 数秒ごとの更新 (labLoad) と画面の描き直しで
    //    フォーカスを保つ・欄のスクロール位置が戻らない
    if (S.boot.lab) {
      closeModal(); if (S.chatDlg && S.chatDlg.open) S.chatDlg.close();
      await w.api('/api/character/save', { data: Object.assign({}, S.boot.character, { age: 24 }) });
      await w.labOpen();
      const fs = [...d.querySelectorAll('#lab-form :is(' + FIELDS + ')')];
      if (!fs.length) out.push('lab:NONE');
      for (const [i, el] of fs.entries()) {
        el.focus();
        if (d.activeElement !== el) continue;
        await w.labLoad(false); await w.refresh(); await w.labLoad(false);
        out.push('lab' + i + (d.activeElement === el && d.contains(el) ? ':OK' : ':NG(' + el.tagName + ')'));
      }
      const db = d.querySelector('#lab-drawer .drawer-body');
      const filler = d.createElement('div'); filler.style.height = '2000px'; db.append(filler);
      db.style.maxHeight = '200px'; db.style.overflowY = 'auto';
      db.scrollTop = 300;
      const want = db.scrollTop;
      await w.labLoad(false); await w.refresh(); await w.labLoad(false);
      out.push('scroll-lab' + (want > 0 && Math.abs(db.scrollTop - want) <= 1 ? ':OK' : ':NG(' + db.scrollTop + '/' + want + ')'));
      filler.remove(); db.style.maxHeight = ''; db.style.overflowY = ''; w.labClose();
    } else out.push('lab:NG(no lab)');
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
        print("focus keep: SKIP (Edge / Chrome が見つからない)")
        return
    tmp = tempfile.mkdtemp(prefix="kurashi_focus_")
    page = os.path.join(ROOT, "static", "_focus_test.html")
    port = free_port()
    env = dict(os.environ, KURASHI_DATA=os.path.join(tmp, "data"), PYTHONIOENCODING="utf-8",
               KURASHI_LAB="nsfw", KURASHI_LAB_REAL=os.path.join(tmp, "real"))     # 🧪 の欄も確かめる (確かめ用の起動. 実際の data/ は使わない)
    srv = subprocess.Popen([sys.executable, os.path.join(ROOT, "server.py"), "--port", str(port), "--no-browser"], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        with open(page, "w", encoding="utf-8") as f:
            f.write(PAGE)
        for _ in range(60):                       # 立ち上がるまで
            try:
                socket.create_connection(("127.0.0.1", port), timeout=1).close()
                break
            except OSError:
                time.sleep(0.5)
        url = "http://127.0.0.1:%d/static/_focus_test.html" % port
        out = ""
        for k, br in enumerate(brs):
            for again in range(5):                # LOST: the dumped copy of the page was not the active screen (see PAGE). Try again
                try:                              # Edge の版によっては画面なしの起動が返らない: 次のブラウザへ
                    out = run_browser([br, "--headless", "--disable-gpu", "--no-first-run",
                                          "--user-data-dir=" + os.path.join(tmp, "prof%d_%d" % (k, again)),
                                          "--virtual-time-budget=60000", "--dump-dom", url], timeout=600)   # 画面の中の確かめは 12/07 で 300 秒を越えた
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
    print("focus keep:", res)
    items = res.split()
    bad = [x for x in items if not (x.endswith(":OK") or x.endswith(":NONE"))]
    assert items and not bad and {"map-select:OK", "map-time:OK", "map-top:OK", "resume:OK", "gal-who:OK", "offline-report:OK", "offline-edge:OK", "offline-mobile:OK", "offline-esc:OK"} <= set(items) and all(any(x.startswith("plan-" + m) and x.endswith(":OK") for x in items) for m in ("add", "fallback", "auto"))         and any(x.startswith("chat") and x.endswith(":OK") for x in items)         and sum(1 for x in items if x.startswith("scroll-") and x.endswith(":OK")) >= 5 and {"scroll-plan0:OK", "scroll-plan1:OK"} <= set(items) and all(any(x.startswith(k) and x.endswith(":OK") for x in items) for k in ("scroll-people", "scroll-items", "scroll-items-food", "scroll-shoplist-dish", "shoplist-dish"))         and {"quiz-apology:OK", "quiz-thanks:OK"} <= set(items) and "sound0:OK" in items         and {"owned:OK", "shop-tabs:OK", "sell-colors:OK", "outfit-shoes:OK", "outfit-deco:OK", "outfit-group:OK", "outfit-warm:OK", "coord-swatch:OK", "scroll-save:OK", "scroll-pd-chat:OK", "scroll-pd-stage:OK", "scroll-shoplist:OK", "shoes-in:OK", "guest-coord:OK", "narrow-shop:OK", "narrow-dress:OK"} <= set(items)         and sum(1 for x in items if x.startswith("forfeit") and x.endswith(":OK")) >= 5         and sum(1 for x in items if x.startswith("table") and x.endswith(":OK")) >= 2         and "scroll-lab:OK" in items and sum(1 for x in items if x.startswith("lab") and x.endswith(":OK")) >= 10 and {"away-out:OK", "away-work:OK", "away-sleep:OK", "away-left:OK", "away-scroll-focus:OK", "away-phone:OK", "away-back:OK"} <= set(items), res
    print("ALL OK")


if __name__ == "__main__":
    main()
