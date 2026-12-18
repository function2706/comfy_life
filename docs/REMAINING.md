# 残件

保留・未着手の作業だけを置く（実機での確認待ちは入れない）。
**版の候補ごとのまとまり**で並べる: 一緒に直す / 作るのがよいものを 1 つにまとめ、1 つのまとまりが 1 つの版の候補（いくつかまとめて 1 つの版にしてもよい）。
まとまりは「修正」か「機能追加」のどちらかだけ（混ぜないのは努力目標）。片付いたら、ここから消して [CHANGES.md](CHANGES.md) の「次の版」に移す。

- 追加: 残件に入れた日（「〜11/02」はそれ以前から残っていたもの）
- 重さ: 軽（数時間・1〜2 ファイル）/ 中（半日〜1 日・いくつかのモジュール）/ 重（数日・画面と判定の作り直し）

作業の進め方は [WORKFLOW.md](WORKFLOW.md)。項目を足す・片付けるたびに、下の表も吟味して直す（WORKFLOW 7 章）。

## まとまりの表（1 行 = 1 セッション）

同じファイル・画面・判定を触るものを 1 つのセッションにまとめたもの。さらに、互いに干渉しない**群**に分けてある: 群が違えば、触るファイル・判定・順の前提が重ならない（どこでも触る `core/engine.py`・`static/app.js`・`core/places.py`・性格プリセットは除く）。
群はどれから始めてもよい（片付いた群 1・4・7・9 は消した。番号はそのまま）。下の「修正」「機能追加」の項目も、この群の順に並べてある。群の中は上から順に進めるのが基本（順の列に前提が無いものは、どれから始めてもよい）。
設計: 「要」は実装の前に、設計を項目に書く（A17 の「設計」の形）。「済」は書いてある。「不要」は項目の内容だけで実装できる。
順・前提の読み方（12/15 に決めた）: 「〜のあと」は本物の前提（相手のコードが無いと作れない）で、相手が済むか、出ているプルリクに積めるまで待つ。「同時に進めない」は同じ所を触るだけで、相手が出ていればそのプルリクに積み、出ていなければ並べて進めてよい（[MUSE.md](MUSE.md) 2 章）。「〜のあとが望ましい」「前提ではない」は待たない。先にできた方に、あとから合わせる。

群のあいだの弱いつながり（順しだいで少し得をするだけで、前提ではない）:
- 相手から「この前の〇〇、もう一回」と誘うゲーム（S43 で済。`presence._pick_game`）は、覚えたゲームのうち、いま遊べるものから選ぶ。群 2 でゲームが増えれば、そのまま候補に入る（足す作業は要らない）。
- S26（群 2）・S60（群 3）は `core/appoint.py` を触る。同時に進めない。
- NSFW モード（群 10・A90）は段 1〜4 とも済（S101・S117〜S119 12/12。`core/intimacy.py`・`core/intimscene.py`。中身は README の「NSFW モード」の節と DESIGN）。お酒（S86・群 8）で酔いの値を作るときに、出す条件 `intimacy.offer_why` に「ひどく酔っていれば出さない」、受ける点 `intimacy.score` の雰囲気に「ほろ酔いは足し」を足す（A80 にも書いた）。寝具（S90）を作るときは、二人で過ごす場面（override の activity `intim`・location「寝室」）と寝る場所の判定を合わせる（A83 にも書いた）。
- 群 8 の A83（家電・家具を買う。S89〜S91）は冷暖房（S39 の `season`・`home`）と、お泊り・同居（`bonds`・`moving`）にも触れる。所は品の有無と効き目だけで、判定そのものは作り直さない。
- 群 8（料理と食材）が触る `core/body.py` の体調の `risk` には、S38 で気温（寒い日・暑い外・寒い外）が入った。所は別（群 8 は自炊と食事）。
- S26（群 2。A31 キャラ同士が同じ席に着く）は、片付いた群 9（嫉妬と交友）の上に乗る: 三人以上で会う・遊ぶは S26 に寄せ、キャラどうしの仲の動き（S82 で済: `core/pairs.py`。二人で会う予定・仲の揺れ・喧嘩と和解）と嫉妬（S78 で済: `bonds.rival_w`・`seen_msg`。と S79）をその場で使う。相手の家に人が来る（S93 で済: `visitmark` の逆向き）は、三人が同じ場に残らない形にしてある（鉢合わせたら、帰ってもらう / 連れ出す / 門前払い）。S26 で三人の場を作るなら、ここに「その場に残る」を足せる。

- 群 11 の A107（買うものリストの「料理から」）は、群 8 の A102（献立を「核 + 役割」に）と同じ `body.DISHES` を読む。A102 が先に済めば、逆引きは核・主役・脇の形で出す（核と主役の足りない物を先に、脇は「あれば良い」）。A107 が先なら、いまの枠（候補のタプル）で作り、A102 のときに合わせて直す（A102 にも書いた）。

### muse に任せられるもの（12/16 に仕分け直し）

決まりは [MUSE.md](MUSE.md)。**muse に頼むのはこの表にあるものだけ**。ほかの項目（この表に無いもの）はこちらでやる。

線引き（12/16）: こちらが**読んで正誤をすぐ判断できるもの**だけを任せる。中身が変わらない移しかえ、既知の答えに合わせられるもの、往復で一致を確かめられるもの、読むだけの洗い出し、テストだけの追加。暮らしや料理の常識・公理の判断が入るもの、性格とセリフ、大きい機能、設計が「要」の項目は任せない（読む側が設計をやり直すのと同じ手間になり、二度手間になる。12/14〜12/16 の取り込みで、決め台詞に頼った性格・親子丼の卵を省ける脇にした献立・自分で直し続けて 21 コミットに積み上がったお酒が出た）。muse のクレジットは気にしない（12/16 ユーザー: 使い切れないほどある）。

| 任せ方 | まとまり・段 | 中身と、こちらが確かめる形 |
|---|---|---|
| プルリク #1 を続ける | S98（A88）段 a 罰ゲームの絵の文 | 出ている分（14 キーを `defaults/prompts.json` へ）。main が 31 コミット進んでいるので取り込み直す。中身の文は 1 字も変えない |
| main から | S98（A88）段 b 場面の文 | `lifetype` の暮らしの型・お風呂・寝込み・相手の家・お泊りの直書きを `defaults/prompts.json` へ。キーを足し、層に `key` を持たせるだけ（A88 の節の「残り」）。移す前と後で、組み立てた絵の文が全部の場面で 1 字も変わらないことを比べるテストを付ける |
| 段 b のあと | S98（A88）段 c 部屋・足元・出会い・顔アイコン・罰のポーズ | 段 b と同じ形。最後に再発を防ぐテスト（`core/` にタグらしい英語の文字列が無い）まで広げる。A88 の節の 5% の縛りはこちらで進めるときのもので、muse には当てない |
| プルリク #4 を続ける | S138（F38 覆いで右の欄が隠れる） | 画面だけ・83 行。こちらで内蔵ブラウザで、外出中・移動中・仕事中・就寝中に右の欄が押せることを見る |
| プルリク #8 を続ける | S132（A109 留守中の報告） | 画面だけ・109 行。同上 |
| プルリク #5 を続ける | S46（A50 書き出し・読み込み） | 書き出す → 空のデータに読み込む → もう一度書き出す、で中身が一致する往復のテストを全部の種類で付けること（無ければ足してもらう）。秘密を書き出さないことも、書き出したファイルを読んで確かめるテストで |
| プルリク #22（バックギャモン） | 盤のゲームの決まりの芯: A97 チェス・A96 将棋・A38 バックギャモン | バックギャモンはプルリク #22（`core/backgammon.py`・`tools/test_backgammon.py`。チェス #20・将棋 #21 とはコードの重なりなし、docs のみ重なる）。合法手の生成・王手 / 詰み / 千日手などの終局・得点だけを、新しいモジュール（`core/chess.py` など）に。画面・相手の打ち方（AI）・`games.py` への組み込み・セリフ・持ち時間や駒落ちは**作らない**（設計が要るのでこちら）。チェス・将棋は既知の局面の perft（深さごとの手の数）を公表された値に合わせるテスト、バックギャモンは出目ごとの動かせる手を数えるテストで確かめる。囲碁（A98）は数え方の決めが要るので頼まない |
| プルリク #23（洗い出しだけ） | S113（F32）・S116（F34）・S120（F35）の段 1 | 読むだけで、一覧を項目に書いた（コードは触らない。判断はこちら）。F32 は20種類・139道、F34 は105件（分類案つき）、F35 は traits を読む式255件。網羅性は保証できず、「見つからなかった」は「無い」ではない（各一覧の冒頭に明記） |
| プルリク #24（テストだけ） | 既存の機能の総当たり・境界値 | 状態 × 行動の総当たり、値のしきいの前後、開き直し・重複起動。**コードは直さない**。落ちたテストは直さずに、どの状態で何が起きたかをプルリクに書く（直すのはこちら）。どこから足すかは自由 |

出ているプルリクのうち、上の表に無いものは**閉じる**（12/16。取り込まない。ブランチの中身は、こちらで進めるときの参考に読むことがある）:

| プルリク / ブランチ | まとまり | 閉じる理由 |
|---|---|---|
| #6 `muse/s13-wagamama` | S13（A14 性格「自分本位なわがまま」） | 性格とセリフはこちらでやる。約 2 割の行に一人称の「私」を入れて自分本位を出しており、地の口調になっていない |
| #7 `muse/s114-dish-roles` | S114（A102 献立を核 + 役割に） | 料理の常識の判断が入る（親子丼の卵・肉じゃがの肉が省ける脇になっていた）。こちらでやる |
| #9 `muse/mahjong-stats` | （表に無い） | 頼んでいない作業 |
| #10 `muse/s31-backgammon-design` | S31（A38 設計） | 設計はこちら。決まりの芯は上の表で別に頼む |
| `muse/s86-alcohol`・`muse/s94-alcohol-stage2`・`muse/s95-alcohol-stage3` | S86・S94・S95（A80 お酒） | 大きい機能（段 1 だけで 57 ファイル・+4316 行）で、自分で直すコミットが積み重なっている。こちらでやる |
| `muse/s130-popups`・`muse/s131-shop-list` | S130（A106・A108）・S131（A107） | 画面の作り直しで、見た目の決まりと料理の逆引き（#7 の上）の判断が入る。こちらでやる |
| `muse/s136-shelf-design` | S136（A112 設計） | 設計はこちら |

取り込み済みの muse の作業の作り直し・点検は、修正の F40・F41（群 5 の S140・S141）。

### 群 2 卓・ゲーム・賭け事

`core/games.py`・`static/minigames.js`・卓・雀荘を共有。

| まとまり | 項目 | 重さ | 設計 | 順・前提 | 触る所の目安 |
|---|---|---|---|---|---|
| S25 3 人以上のカードゲーム | A30 | 軽〜中（1 種ずつ） | 要（ハーツ・セブンブリッジ・ラミーの決まり、ホールデムの賭けの形、UNO 風を独自カードにするかページワンにするか） | 前提なし（卓は S22、大富豪は S25 で済）。ハーツ・ホールデムは 1 種 1 セッション（ホールデムは賭けがあるので一番重い。店で一人で遊ぶ卓は `core/freetable.py` のフリー卓に乗せる: レート・精算・途中抜け・成績の形は雀荘と共通） | `core/cards.py`・卓 |
| S26 キャラ同士が同じ席に着く | A31 | 重 | 要（範囲をユーザーに聞く） | 前提なし（卓は S22 で済。前提だった A24「外にいる」の一本化は済。「誰と」は `presence.with`） | `core/bonds.py`・`core/appoint.py`・卓 |
| S31 バックギャモン | A38 | 中 | 要（ダブリングキューブを入れるか） | 前提なし（2 人用。卓は要らない） | `core/games.py`・`core/boardgames.py`・`static/minigames.js`・`tools/minigame_lab.py` |
| S32 すごろく | A39 | 中 | 要（盤とマスの出来事・決着） | 前提なし（3 人以上は S22 で済んだ卓で） | `core/games.py`・`static/minigames.js`・マスの定義・セリフ |
| S104 罰ゲームの券を断る・代わりを出す | A92 | 中 | 済（項目に書いた） | 前提なし。`core/forfeit.py` を触るので、罰の決着を足すまとまり（S25 のハーツなど）と同時に進めない | `core/forfeit.py`・`server.py`・`static/app.js`・性格プリセット（セリフ） |
| S106 二人麻雀の色の数と字牌（6 通り） | A94 | 中 | 要（牌が足りない組の山の作り・一色 / 二色で当たり前になる役の扱い） | 前提なし。S107 と同じ始める画面・`_mj2_*` を触るので続けて進める（同時に進めない）。4 人麻雀は今のまま | `core/mj4.py`（`make_wall`・`deal`・`RULE_CHOICES`）・`core/mahjong.py`（`dora_of`・役）・`core/games.py` の `_mj2_*`・`static/minigames.js`（始める画面） |
| S107 二人麻雀のライフポイント | A95 | 中 | 要（ライフの量・脱衣との合わせ方・脱がない勝負の形でも選べるか） | 前提なし。S106 と同じ所を触るので続けて進める | `core/games.py` の `_mj2_events`・`core/forfeit.py` の `unit`・`core/mj4.py` の `win_points`・`static/minigames.js` |
| S108 将棋 | A96 | 重 | 要（AI の作り方・駒落ち・持ち時間） | 前提なし（2 人用。卓は要らない）。S109・S110 と同じ盤の画面の土台を使うので、最初に作るものが土台を作る | `core/games.py`・新しい `core/shogi.py`・`static/minigames.js`・`tools/minigame_lab.py` |
| S109 チェス | A97 | 中〜重 | 要（AI の作り方・持ち時間） | S108 と同じ（どれから始めてもよい） | `core/games.py`・新しい `core/chess.py`・`static/minigames.js`・`tools/minigame_lab.py` |
| S110 囲碁 | A98 | 重 | 要（盤の大きさ・数え方・終局の死に石の決め方・AI の作り方） | S108 と同じ（どれから始めてもよい） | `core/games.py`・新しい `core/go.py`・`static/minigames.js`・`tools/minigame_lab.py` |
| S105 十七歩（二人の麻雀） | A93 | 中〜重 | 要（決まりの細部と、始める画面で切り替える違い） | 前提なし（二人打ち麻雀・4 人麻雀の牌・役・符は済: `core/mahjong.py`・`core/mj4.py`） | `core/games.py`・`core/mahjong.py`・新しい進行のモジュール・`static/minigames.js`・`tools/minigame_lab.py` |
| S48 賭け事の店（土台・パチンコ / スロット） | A52 段 1 | 中〜重 | 要（賭けの扱い・入れる店・相手の暮らしと借金をユーザーに聞く） | 前提なし。年齢で入れない店は、行き先の定義の `min_age` で決める（S86 で作る。S48 が先なら、ここで作って S86 が使う）。雀荘のフリー卓（一人で・レートあり・成績・賭け事を嫌う傾き `moneytalk.gamble_aversion`）は 12/05 に済（`core/freetable.py`）。S48 はパチンコ / スロットの賭けをそれに合わせ（家計簿の `fun`・`player.gamble_log` に足す）、相手の好みは `gamble_aversion` を使う。新しいセリフは実装と同じ作業で全性格ぶん（別コミット） | `core/places.py`・`core/geo.py`・`core/moneytalk.py`・`core/life.py` の `ledger`・`core/engine.py` の `blocked`・`static/minigames.js`・性格プリセット（好み） |
| S49 場外馬券場とその他の賭け事の店 | A52 段 2 | 中 | 要（S48 の設計に含めて書く） | S48 のあと | `core/places.py`・`core/earn.py`（宝くじの後で知らせる作り）・`static/app.js` |

### 群 3 服・季節・ポーズ・書き出し

`core/wardrobe.py`（服の部品・暖かさ・大胆さ）と、その移行を共有。

| まとまり | 項目 | 重さ | 設計 | 順・前提 | 触る所の目安 |
|---|---|---|---|---|---|
| S60 季節の行事 | A42 段 2 の 6) | 重 | 要（行事の一覧・誘いと出来事の形・本人の服選び） | 前提なし。S37 の衣装（浴衣・振袖・サンタなど）が受け皿。見せたくなる場面（S43 で済。`core/showoff.py` の `scene` と `posing.dress_show` / `showoff.send_photo`）に、行事の衣装を着て見せる・写メを足す。新しいセリフが多いので別のコミット | `defaults/events.json`・記念日の仕組み・`core/appoint.py` の `_maybe_invite`・`core/wardrobe.py` の `self_pick`・`core/keys.py` |
| S137 服装を季節・気温に合わせ、服を買い揃える | F37 | 中〜重 | 要（部位ごとの防寒の値と要る暖かさ・いつもの服を気温で外す形・買う 2 つの理由の頻度の式） | 前提なし。S60 と同じ `self_pick` を触るので同時に進めない（先に済めば、行事の衣装もこの選び方に乗る） | `core/wardrobe.py`（`self_pick`・`_pick_coord`・`step`）・`core/season.py`・`defaults/outfits.json`・服の編集画面・`core/engine.py` の服を決める所 |
| S153 最初の服を持っていない人がいる（埋め草のセーターとスカート） | F47 | 軽〜中 | 不要（項目に書いた） | 前提なし。S137（F37 服を買い揃える）と同じ持ち服・いつもの服を触るので、同時に進めない（S153 を先に。持ち服がそろってから季節で選ぶ） | `core/engine.py`（起動時の持ち服・`_base_scene`）・`core/wardrobe.py`（`starter_entries`・`seed_usual`・`DEFAULT_OUTFIT`） |
| S46 書き出し・読み込みで全部を復元できる | A50 | 中 | 不要（設定は 12/14 に決めた: 秘密以外は全部書き出し、PC ごとのものは読み込みの既定で当てない。丸ごと書き出しは入れる） | 前提なし（服の部品・一式の分け方・ポーズの部位は済。書き出す形と古い zip の移行の要否は A50 の注） | `core/transfer.py`・`core/wardrobe.py`・`core/posing.py`・`core/store.py`・`static/app.js` の「設定 → データ」・`tools/test_transfer.py` |

### 群 5 単独（ほかのどれとも干渉しない）

行どうしも互いに独立。いつ挟んでもよい。

| まとまり | 項目 | 重さ | 設計 | 順・前提 | 触る所の目安 |
|---|---|---|---|---|---|
| S13 性格を足す | A14 | 中〜重 | 済（12/14 に決めた: 気分屋・見栄っ張り / 打算的・タメ口の年下。1 性格 = 1 セッション） | こちらでやる（12/16。muse に頼まない）。性格の `traits` に `chrono`（−1 朝型〜+1 夜型）も書く。見立ての読み方（`regard.READING` に 1 行）も。わざと返事を遅らせる係数は `regard.TEST`（無ければ 0.25）。1 性格ずつ。セリフ 900 行超 / 性格 | 性格プリセット |
| S87 あなた（プレイヤー）の引っ越し | A81 | 中〜重 | 要（物件の選び方・家賃と費用・同居相手の扱い・家の基準の場所の扱い） | 店を町の駅ごと・施設ごとのくじにする作業（12/02 に決めた店の拡充）のあとが望ましい（新しい家の近くに店がそろう）。前提ではない。新しいセリフは全性格ぶん（別コミット） | `core/geo.py`（`home:me` の点・`RULES` の家の基準）・`core/places.py`・`core/moving.py`（同居・家を知っているか）・`core/life.py`（家賃）・`core/transit.py`・`core/presence.py`・`core/keys.py`・性格プリセット |
| S113 同じ種類の処理が場面ごとに別の道になっている所を洗い出して統一する | F32 | 重（段に分ける） | 要（洗い出しの一覧を項目に書くのが段 1） | 前提なし。ただし統一する道しだいでほかの群と干渉しうる（S98 と同じく単独で進める）。統一は見つかった種類ごとに 1 セッション | 段 1 は読むだけ（`core/` 全体・`static/app.js`）。段 2 以降は種類ごとに決まる |
| S116 日数・回数で区切るメタ判定をなくす | F34 | 中〜重 | 要（候補ごとに「キャラの気持ちの線か / 作りの都合の線か」を分け、置き換え方を項目に書く） | 前提なし。`core/regard.py`・`core/appoint.py` を触るので、S26・S60 と同時に進めない | `core/love.py`・`core/regard.py`・`core/appoint.py`・`core/moving.py`・`core/manners.py`・`core/parting.py`・`core/peers.py`・`core/shoesin.py`・`core/rivalview.py`・`core/stance.py`・`core/asktalk.py`・`core/cookby.py`・`defaults/actions.json` / `approaches.json`（`cooldown`） |
| S120 振る舞いの出やすさを性格で決め打ちしない（既存の行動の見直し） | F35 | 重（段に分ける） | 要（段 1 が洗い出し。性格の違いと個人の違いを数で比べる道具を作り、振る舞いごとの一覧を項目に書く） | 前提なし。S116 と同じファイルを触るので同時に進めない。個人の値の作りは A90 と共通にする（S101 で済: `core/intimacy.py` の `vals` を共通の関数へ移す） | 段 1 は読むだけ（`core/` の traits を読む所・`core/traitvar.py`・`core/taste.py`）と `tools/check_persona_spread.py`（新規）。段 2 以降は種類ごとに決まる |
| S140 性格「狂気を孕む無邪気」のセリフの作り直し | F40 | 中〜重 | 不要（項目に書いた） | 前提なし。こちらでやる（muse に頼まない） | `defaults/personas/mujaki.json` |
| S141 muse の S100 取り込み分の点検とリファクタリング | F41 | 軽〜中 | 不要 | 前提なし | `core/parting.py`・`core/engine.py`・`core/bonds.py`・`tools/test_meal_parting.py` |
| S142 どの自撮りにも感想を返せる | A113 | 軽〜中 | 不要（項目に書いた） | 前提なし。新しいセリフは全性格ぶん（別コミット） | `core/showoff.py`・`core/posing.py`（`pose_offer` の感想）・`core/engine.py`（返事に添える自撮り）・`core/chat.py`（`selfie_yes`）・`static/app.js`（トークの「↩ 返す」）・性格プリセット |
| S145 会い直しでも前の「うんざり」の数が残る | F42 | 軽 | 不要（項目に書いた） | 前提なし。`bonds.realize` だけを触る（S143・S144 とは別の所） | `core/bonds.py`（`realize`）・`tools/test_bonds.py` |
| S146 付き合っている相手に「恋人がいるか聞く」が出る | F43 | 軽 | 不要（項目に書いた） | 前提なし | `defaults/actions.json`・`core/chat.py`・`core/phonetalk.py`・`core/facetalk.py`・`core/manners.py` |
| S147 スマホだけで伝えられることを、会って・会話の中でも | F44 | 軽〜中 | 要（段 1 の洗い出しを項目に書く） | 前提なし。`core/facetalk.py` の `PITCH` を触るので S146 と同時に進めない（続けて進めるのがよい） | `core/facetalk.py`・`defaults/actions.json`・`core/engine.py`・`core/regard.py`・`static/app.js`・性格プリセット |
| S148 言わずに会ったことを、あとから打ち明ける | A116 | 軽〜中 | 不要（項目に書いた） | S144 のあとが望ましい（重さの式に掛け目を掛けるだけで乗る）。前提ではない。`core/rivalview.py` を触るので S143・S144 と同時に進めない | `core/rivalview.py`（`_told`・`judge`・`tell`）・`core/chat.py`・`core/facetalk.py`・`defaults/actions.json`・性格プリセット |
| S151 付き合いが長くなると慣れる | A118 | 重 | 要（なじみの増え方・掛け目の形・いつもの会い方の覚え方を、数える道具で決めて項目に書く） | 前提なし。`bonds.realize` を触るので S145 と、`cool_down` の日数を触るので S116 と同時に進めない（S145 のあとが望ましい: 短い飽きの形を先に決める） | `core/bonds.py`（`realize`・`cool_down`・`log_with`）・`core/engine.py`（`HABITUATE`・`SATURATE`）・`core/waves.py`・`core/regard.py`・`core/manners.py`・`tools/check_familiar.py`（新規） |
| S152 好感度が高いと表情が笑顔に固まる | F46 | 軽〜中 | 不要（項目に書いた） | 前提なし。絵の文の定義を `defaults/prompts.json` へ移す S98（A88。muse のプルリク #1 と段 b・c）と所が重なるので、同時に進めない（出ていればそのプルリクに合わせて足す） | `defaults/params.json`（`tags`）・`core/engine.py`（`build_prompt`・`active_tags`）・`defaults/prompts.json` |
| S154 お礼と謝罪のバリエーションを充実させる | A119 | 中〜重 | 要（お礼の心当たり・謝る理由の一覧と、返事のまとまりを項目に書く） | 前提なし。`core/manners.py` を触るので S116・S143 と同時に進めない。新しいセリフは全性格ぶん（別コミット） | `core/manners.py`・`core/msgpick.py`・`core/memquiz.py`・`defaults/approaches.json`・`defaults/actions.json`・`core/appoint.py`・`core/visit.py`・`core/chat.py`・`static/app.js`・性格プリセット |
| S155 夜中の「おまかせ」の電車の道が始発待ちになる | F48 | 軽〜中 | 不要（項目に書いた） | 前提なし。`core/geo.py` の経路を触るので、引っ越し（S87）と同時に進めない | `core/geo.py`（`VARIANTS`・`routes`）・`static/app.js`（`routeList`・`segAt`） |
| S150 料理待ちの「料理の話」が食べている場面になる | F45 | 軽 | 不要（項目に書いた） | 前提なし。S141（F41。S100 の点検）と同じ食事の途中の判定（`body.meal_state`）のまわりなので、続けて進めるのがよい（同時に進めない） | `core/engine.py`（`meal_with`）・`tools/test_dine_talk.py`（新規） |
| S149 「今何してるの？」に正直に / 嘘で答える | A117 | 中 | 要（嘘の釣り合いの数を、数える道具で決めて項目に書く） | S148 のあとが望ましい（同じ `told_plan`・`judge` を使う）。前提ではない。`core/rivalview.py` を触るので S143・S144・S148 と同時に進めない。新しいセリフは全性格ぶん（別コミット） | `core/phonetalk.py`（`_who_answer`）・`core/react.py`（`re_answer`）・`core/rivalview.py`・`core/bonds.py`・`tools/check_jealousy.py`・性格プリセット |
| S144 伝えずに会ったときの重さを、会った長さと中身で変える | A115 | 軽〜中 | 不要（項目に書いた） | 前提なし。S143 と同じ `bonds.notice` のまわりを触るので同時に進めない（続けて進めるのがよい） | `core/rivalview.py`（`judge`・`met_what`）・`core/bonds.py`（`notice`・`met_mins`）・`tools/check_jealousy.py` |
| S143 一緒にいる最中に、よその人へ連絡する | A114 | 中 | 要（重さの式と、気づかれ方を項目に書く） | 前提なし。`core/bonds.py` の `seen_msg`（S78）を広げる。`core/manners.py` を触るので S116 と同時に進めない。新しいセリフは全性格ぶん（別コミット） | `core/bonds.py`・`core/engine.py`（連絡の入口 `_phoned` のあたり）・`core/manners.py`・`core/react.py`・性格プリセット |

### 群 6 画像の生成と表示

`core/engine.py` の生成の列（`_present_image`・`enqueue`・`_worker`）と、`static/app.js` の画像の表示（`pollJobsOnce`・`setImage`）を共有。S53（F23）は済: スナップ（`snapshot` の指定なし）も `_present_image` を通るようになった。

| まとまり | 項目 | 重さ | 設計 | 順・前提 | 触る所の目安 |
|---|---|---|---|---|---|
| S50 画像の表示を速くする（優先度かなり低い） | A53 | 中〜重（段に分ける） | 要（段の切り方・鍵の作り方・先回りの量） | 優先度かなり低い。ほかのまとまりが片付いてから、またはユーザーに言われてから。まず段 0（測る）だけで 1 セッション | `core/comfy.py`・`core/engine.py` の生成の列（`_worker`・`cancel_job`）と `_base_scene`・`static/app.js` の画像の表示・`tools/mock_comfy.py` |

### 群 8 料理と食材

自炊の献立（`core/body.py` の `DISHES`・`cook` / `cook_at`）・食材の品（`core/items.py`）・「ご飯を作る」（`defaults/actions.json` の `cook`）・食事の記録を共有。済んだ土台（README の各節）: 食材の日持ちと家電の故障（S83）・食材 26 品 `items.FOODS`・献立 32 品 `body.DISHES`・選ぶ画面 `openMeal`・料理の時間（`solo` の `cook`）・作ってあげる `core/taste.py`・店での飲食 `core/dine.py`・作ってもらう `core/cookby.py`・作り置き（`body` の `stock`）・台所の家電（`items.KITCHEN`・`body.kitchen_need`）。

| まとまり | 項目 | 重さ | 設計 | 順・前提 | 触る所の目安 |
|---|---|---|---|---|---|
| S86 お酒と居酒屋（段 1） | A80 段 1 | 重 | 済（12/04） | 前提なし。店の数を町ごとのくじにする作業が先なら、居酒屋・バーはその候補の表に足す。行き先の `min_age` は S48（賭け事の店）が使う（S48 が先なら、そちらで作った年齢の決まりに合わせる）。新しいセリフは全性格ぶん（別コミット） | `core/items.py`・`core/body.py`（`MENUS`・倍率・二日酔い）・`core/places.py`・`core/geo.py`・`core/dine.py`・`core/aim.py`・`core/games.py`（`_skill`・`nm_strength`）・`core/stay.py`・`core/keys.py`・`static/app.js`（画面効果・設定）・性格プリセット |
| S94 お酒（段 2: 自分で飲む・約束を忘れる・深酒・終電） | A80 段 2 | 中〜重 | 済（12/04） | S86 のあと | `core/circle.py`（`drink` の行き先）・`core/appoint.py`・`core/presence.py`（`approaches`）・`core/moneytalk.py`・`core/care.py`・`core/geo.py`（終電）・`core/stay.py`・`core/items.py`（在庫） |
| S95 お酒（段 3: 話題とペアリング）と料理の作り慣れ | A80 段 3 | 中〜重 | 済（12/04） | S86 のあと（S94 とは順不同）。料理の作り慣れの置き換えも、同じ見立ての仕組み・状態の関数を使うのでここで | `core/topics.py`（`TAGS`）・`core/taste.py`（手ごたえ）・`core/cookby.py`・`core/dine.py`・`core/body.py`（`GENRE_LABEL`・`_cooked`・`_skill_for`・`COOK_FIRST`・状態の関数）・`core/life.py`（料理スキル） |
| S89 家電・家具を買う 段 1（仕組みと、コマンドがもうある品） | A83 | 重 | 要（品の一覧・無いときの扱い・遡及の配り方） | 前提なし（S83 の故障の仕組み `items.APPL_LIFE` は済）。段 2・3 はこのあと | `core/items.py`（`CATALOG`・`APPL_LIFE`・`OMEN_WORD`・`ps` の遡及 `appl_v` 3）・`core/home.py`（`ac_add`・洗濯物・掃除）・`core/season.py`（`AC_MODES`）・`defaults/actions.json`（`tv`・`movie`・`game`・`clean`）・`core/engine.py`（`available`）・`static/app.js` |
| S90 家電・家具を買う 段 2（寝る・座る・机） | A83 | 中〜重 | 要（ベッドと布団・来客用・椅子の数と同居） | S89 のあと | `core/life.py`（`tick_world` の寝ている間の戻り）・`core/offline.py`（`stamina_recover_sleep`）・お泊り・添い寝・同居（`core/bonds.py`・`core/moving.py`）・`core/items.py` |
| S91 家電・家具を買う 段 3（スマホ・PC） | A83 | 重 | 要（壊れたときに連絡・仕事・内職をどこまで止めるか） | S89 のあと | `core/phonetalk.py`・メッセージ / 電話・`core/earn.py`（内職）・研鑽・`core/items.py` |
| S99 相手の家の冷蔵庫 | A89 | 中 | 要（量の出し方・減り方・買い足しの間隔） | 前提なし。S95 の料理の作り慣れ（`cookby`・`taste`）と同じ所を触るので、同時に進めない | `core/cookby.py`（`pick` の `hers`）・`core/taste.py`（`menu`・`borrow`）・`core/engine.py`（`_cook_for`）・`core/body.py`（`can_make`・`take`）・`core/solo.py`（`cook_start`）・`static/app.js`（`cookPicker` の説明） |
| S111 料理の 9 通り（誰が作るか × 誰の分か）と、相手の台所で自分の分を作る・つまみ食い | A99 | 中〜重 | 要（9 通りのうちどれを足すか・一緒に作る形・つまみ食いの見込み） | S99（相手の家の冷蔵庫）のあとが望ましい（相手の台所で作るときの食材がそこで決まる）。S99・S112 と同じ所を触るので、同時に進めない | `core/engine.py`（`_cook_for`）・`core/cookby.py`・`core/taste.py`（`borrow`・`menu`）・`core/solo.py`（`cook`）・`core/body.py`・`defaults/actions.json`（`cook`）・性格プリセット（セリフ） |
| S112 デザート（別腹） | A100 | 中 | 要（品の一覧・別腹の量の出し方・出す場面） | 前提なし。S111 と同じ所（`body`・`taste`）を触るので、同時に進めない | `core/body.py`（`DISHES`・満腹）・`core/items.py`（`FOODS`）・`core/taste.py`（好み）・`core/cookby.py`・店（コンビニ・カフェ）・性格プリセット（セリフ） |
| S114 献立を「核 + 役割」にして代用・省略できるように（と、献立の画面の作り直し） | A102 | 中〜重 | 済（項目に書いた。主役を代えたときの名前は 12/14 に「書き添える」と決めた） | 前提なし。S99・S111・S112 と同じ所（`body.DISHES`・`can_make`・`take`・`cookby`）を触るので、同時に進めない。S112（デザート）より先が望ましい（デザートの献立を新しい形で足せる） | `core/body.py`（`DISHES`・`_opts`・`_slot_label`・`_assign`・`dishes`・`_servings`・`can_make`・`take`・`kitchen_need`・`quality`）・`core/items.py`（`FOODS` に役割）・`core/cookby.py`（`pick`）・`core/taste.py`（`menu`）・`core/solo.py`・`static/app.js`（`openMeal` の献立の一覧） |
| S98 プロンプトの直書きをなくす（クレジット 5% まで。土台と組み込みの行動は 12/07 済・残りは場面など） | A88 | 中 | 済（項目に書いた） | ほかの群と干渉しうる（`core/` の 21 ファイルの文を触る）。続きは #1 に積む | `defaults/prompts.json`（新規）・`core/promptedit.py`・`core/engine.py`・`core/lifetype.py`・`core/encounters.py`・`core/forfeit.py`・`core/posing.py`・`core/facetalk.py` ほか・設定画面 |

### 群 10 NSFW モード

大人の行為の判定・同意・誘い・絵を、ほかの群から切り離して詰める（12/05 ユーザー「かなり詰めて設計することになるので、新しく群にしておくべき」）。設計を詰めて段に分けたら、段ごとにこの表へ行を足す。

| まとまり | 項目 | 重さ | 設計 | 順・前提 | 触る所の目安 |
|---|---|---|---|---|---|
| S122 お泊りの夜に一緒に入浴・一緒に就寝 | A101 | 中 | 要（誘う / 誘われる・受ける見込み・絵の範囲・あなたも寝た扱いにする所） | S101 は済（12/12。同意の考え方と出す条件は `core/intimacy.py` の `offer_why`・`score` を使う。絵の範囲・NSFW モードがオフでも出せる範囲はここで決める）。寝具（S90）に弱いつながり。新しいセリフは全性格ぶん（別コミット） | `core/stay.py`（`bath_ask`・`_bath_offer`・`allows` の添い寝）・`core/solo.py`（`bath_at_host`・あなたの寝る）・`core/clean.py`・`defaults/actions.json`（`sleep_together`・`bath`）・`core/presence.py`（相手から誘う）・`core/visit.py`（`GUEST_NG`） |
| S126 あなたの高まり 段 1: 値と表示・達するは高まりで・決壊 | A104 | 中 | 要（決壊のあとの扱いだけ。ほかは済） | 前提なし（S125 は済。`_turn` には言葉・解釈のタグ・不安の感じやすさが入っている） | `core/intimscene.py`（`_turn`・`fin_opts`・`options`・`view`）・`defaults/intimacy.json`（`scene` の上がり方）・`static/app.js`（`intimPanel` の状態の行）・`core/nsfwlab.py`（ラボの欄） |
| S127 あなたの高まり 段 2: 高まり方の傾き（D/S・性癖・相手の好み × 技量） | A104 | 中〜重 | 要（傾きの軸・動き方・一定時間見える口） | S126 のあと。段 3 の技量を使う所は、段 3 より前なら技量を 1 として置いておく | `core/intimscene.py`（`_turn`）・`core/intimacy.py`（`tagset` と同じ並びのタグ）・`core/life.py` か新しい置き場（あなたの傾き）・`static/app.js` |
| S128 性技のスキル（あなたとキャラ）: 得意な技を多用・使うほど伸び、使わなければ鈍る・耐える・イカせた技を自信に | A104 | 重 | 要（技の単位・伸び方 / 鈍り方・相手の選び方への入れ方・自信の動き方） | S126 のあと（S127 と順は問わないが、S127 の「相手の技量」はここで作る値を使う）。`_her_pick` には S125 で 断った迫り `no_acts`・ひとりでの重み `her_solo_k`・自分から体勢を動かす `her_pose_move` が入った | `core/intimscene.py`（`_her_pick`・`_turn`）・`core/intimacy.py`（個人のくじ `vals`）・あなたのスキル（`core/skills` の置き場と同じ形か確かめる）・`static/app.js`（自分のスキルの表示） |
| S129 陰毛（自分で剃る / 整える / 生やしっぱなし・あなたからのお願い） | A105 | 中 | 要（状態の段階と伸び方・本人の決め方・お願いの判定と意思の通し方・絵のタグ・遡及） | 前提なし（S125 は済）。`core/intimscene.py` の呼び名（`her_word`）と絵の層（`pic_act`）を触るので、S126〜S128 と同時に進めない | `core/intimacy.py`（個人のくじ `vals`・タグ `groom`）・相手の状態（`st["intim"]` か身なりの置き場）・`core/intimscene.py`（`her_word`・`pic_act`・場面で頼む）・新しい行動 / 働きかけ（お願いする・相手から話す）・`defaults/prompts.json`（毛の状態の絵のタグ）・性格プリセット（セリフ） |

### 群 11 画面の見やすさ（右の欄からポップへ・一覧の作り直し）

`static/app.js` の右の欄のタブ（`showTab`・`renderTabs`・`renderItems`・`renderPeople`）・ポップの作り（予定の画面 `openPlan` / `drawPlan` が手本）・`static/index.html` の上の帯と右の欄・`static/style.css`・`tools/test_focus_keep.py` を共有。方針（12/13 ユーザー）: **右の細い欄に情報を詰めず、「予定を組む」のように大きなポップで見せる**。

| まとまり | 項目 | 重さ | 設計 | 順・前提 | 触る所の目安 |
|---|---|---|---|---|---|
| S130 持ち物と関係性をポップに | A106・A108 | 中 | 不要（項目に書いた形で。ボタンの置き場だけ着手時に画面で確かめる） | 前提なし。群の最初に（タブを外す・ポップの共通の作りをここで決め、S131〜S135 が乗る） | `static/index.html`（上の帯・`#tabs`）・`static/app.js`（`showTab`・`renderTabs`・`renderItems`・`renderPeople`・`HELP`）・`static/style.css`・`static/manual.html` の `#items`・`#people`・`tools/test_focus_keep.py` |
| S136 店の棚: 特売・お勤め品（見切り）・チラシ | A112 | 中 | 要（店の値の幅・特売の選び方と曜日の癖・見切りの時刻と値引きの段・チラシの見せ方。項目の案を着手時に確かめて書く） | 前提なし（品切れの「店・品・その日」の記録 `ps["sold_out"]` と店の欠品しやすさ `places.short_rate` は 12/13 に済。これを棚の記録に広げる）。S131 より先に（S131 の買うものリストの行が、特売・見切り・「安ければ」を出す）。S134（株）の案「店の様子が銘柄に効く」が乗る | `core/items.py`（`shop`・`sold_out`・`_substitute`・`view`）・`core/places.py`（店の値 `VARIANTS`・`FIXED_BRANCHES`・`short_rate`）・`core/solo.py`（`_shop_now` の結果の文）・`static/app.js`（地図 `openMap` の店・買い物の知らせ）・README / manual の買い物の節 |
| S131 買うものリストの作り直し（店の絞り込み・料理から逆引き） | A107 | 中 | 不要（項目に書いた） | S130 のあと（買うものリストを持ち物から切り離すのは S130）。S136（店の棚）のあとが望ましい: 行に特売・見切りの印と「安ければ」の列を出す（A112 に書いた）。料理から引く献立の形は A102（S114）と同じ `body.DISHES` を読むので、S114 と同時に進めない | `core/items.py`（`view` に `shop_here`）・`core/body.py`（献立の表を渡す関数）・`core/engine.py`（boot の `catalog`）・`static/app.js`（`slRow`・`drawShopList`・`openShopList`） |
| S132 留守中の報告を見やすく | A109 | 軽〜中 | 不要（項目に書いた形で） | 前提なし（S130 のあとなら同じポップの見た目に合わせやすい） | `static/app.js`（`renderOffline`・`planNote`）・`core/offline.py`（報告の形を足すなら）・`static/style.css` |
| S133 日記に意味を持たせるか、なくす | A110 | 中 | 要（残すか廃止かを着手前にユーザーに聞く。残すなら何に効かせるか） | 前提なし | `core/solo.py`（`write_diary`・`diary_list`・`day_mine`）・`core/debugdump.py`・`core/engine.py`（情報タブの暮らし）・`static/app.js`（日記の画面・情報タブ）・README の日記の節 |
| S134 株を意味のあるものに | A111 | 中〜重 | 要（何と結び付けるかを着手前にユーザーに聞く） | 前提なし。`core/market.py` は単独。お金のタブをポップに移すかは F36（S135）で決めるので、S135 の前でも後でもよい | `core/market.py`・`core/engine.py`（株の噂 `known` の `stock`）・`static/app.js`（`renderMoney` の株・`HELP.stock`） |
| S135 画面の精査（ほかの見づらい所の洗い出しと直し） | F36 | 重（段に分ける） | 要（段 1 = 洗い出しの一覧を項目に書く） | S130 のあとが望ましい（ポップの共通の作りができてから、残りのタブ・画面をそれに合わせるかを決める） | 段 1 は画面を開いて一巡するだけ（実機のセーブの写しで。`--no-browser`）。段 2 以降は見つかった画面ごと |
| S138 外出中などの覆いで右の欄が隠れる | F38 | 軽〜中 | 不要（項目に書いた形で。窓（モーダル）は今のまま、12/14 に決めた） | 前提なし。S130 と同じく右の欄・上の帯を触るので同時に進めない（どちらが先でもよい） | `static/style.css`（`.away-overlay`・`@media (max-width: 980px)`）・`static/app.js`（`renderAway`・`AWAY`・覆いの下で欄が押せない前提の所）・`tools/test_focus_keep.py`・README / manual の外出中の節 |
| S139 窓を開いていても後ろを使えるように | F39 | 中 | 要（窓ごとに非モーダルにするかの仕分け） | S138 のあと（覆いを直してから、同じ右の欄・着信の札の置き場を触る） | `static/app.js`・`static/index.html`・`tools/test_focus_keep.py` |

## 修正

### A88 プロンプトの直書きをなくす（すべて定義ファイルへ）— 中〜重

**使ってよいクレジットは 5% まで**（12/05 ユーザー）。着手する前に、5% で全部を仕上げられる道を考えて決める（途中で止めない）。たとえば: 直書きの洗い出しと定義ファイルへの書き出しは手で 1 か所ずつ直さず、文字列を拾って置き換える道具で一度に行う／読むのは直書きの箇所の前後だけ／テストは触ったモジュールの分に絞り、決まりの 4 本は最後に一度だけ。

**12/07 に済んだこと**（写メの不具合の直しで、土台を先に作った）: 全体の一覧 `defaults/prompts.json`（組み込みの絵のプロンプト。`core/prompts.py`・`App.prompts`。`data/prompts.json` で上書き・既定の増分は一度だけ・書き出しの種類 `prompts`）、設定 → 組み込みの絵のプロンプト（絞り込みつき）と設定全体の 🔍、`build_prompt` の行動の `pkey`（行動の層）・`more`（添える層: `key` / `pose`）、🧩 の書き戻し先 `prompt` / `pose` と「いまの文を出す」（`rec`）、`act_prompts` の撤去と一度だけの移し替え、再発防止のテスト（`test_promptedit` の末尾: 組み込みの行動の dict に文が無い・キーが全部定義にある）。組み込みの行動 13 種の文はもう移した。**残り**は下の「いまも」の場面・部屋・足元・出会いの見た目・罰ゲームのポーズ・顔アイコンなど: 同じ `prompts.json` にキーを足し、層に `key` を持たせる（`more` か、場面の層なら `parts` を作る所で `key` を付ける）だけでよい。再発防止のテストは「`core/` にタグらしい英語の文字列が無い」まで広げる。

12/05 ユーザー「そもそもプロンプトなんかは直書きすべきではない。すべてソフトコーディングにしておけば、こんなチグハグなことは起こらなかった」。返信の自撮りの文がコードに直書きで 🧩 から保存できず、設定の上書きの表 `act_prompts`（元の文 → 直した文。差分ダンプの種類にも足した）で覆ったのは誤り。いまも、コードが組み立てる場面（`lifetype` の暮らしの型・お風呂・寝込み・相手の家・お泊りなど）・部屋・足元（`FEET_NEG`）・出会いの見た目・罰ゲームの決め打ちのポーズ・顔アイコン（`ICON_POS`）は 🧩 で直せない（🧪）。直書きは 21 ファイル・約 120 か所（多い順に lifetype 25・engine 20・encounters 15・forfeit 11・posing 10・facetalk 7）＋ 1 語だけの文。

設計:
- `defaults/prompts.json`（全体の一覧。服・ポーズと同じく `data/prompts.json` で上書き、既定に増えた項目は一度だけ足す）: `[{id, label, where, pos, neg}]`。コードはキーで引くだけ（`app.prompt(key)`）。名前・大胆さ・場所を持つ表は形を残して文だけキーに。同じ概念のデータファイルが既にあるもの（ポーズの種類と `poses.json` など）はそちらへまとめる。
- 🧩: 合成の層にキーを持たせ、その定義へ書き戻す（場面・部屋・足元も、定義 1 つから来る層は ✎ に）。設定画面に「組み込みの絵のプロンプト」（使う場所ごと・名前で探す）。
- 差分ダンプ・既定への追従・`act_prompts` の撤去と移し替えは 12/07 に済んだ。
- 再発を防ぐ: `core/` にタグらしい英語の文字列があれば落ちるテスト。
- テスト: `test_promptedit`・`test_pull_edits`、触ったモジュールのテスト（posing・forfeit・encounters・lifetype・games など）、engine を触る決まりの 4 本。

### F35 振る舞いの出やすさを性格で決め打ちせず、個体差・状態・関係で散らす（既存の行動の見直し）— 重（段に分ける）

- 状態: 段1（洗い出し）済み（12/18 muse。下の一覧）。段2以降は未着手・追加 12/08（ユーザー「性格決め打ちだと面白くないので、特に個体差、状態、関係依存で」「他の既存の行動も性格決め打ちは面白くないので同様の傾向が望ましい」→ 残件に足す「はい」）。まとまり S120（群 5）。設計が要る（段 1 が洗い出し）。
- 決まり（WORKFLOW 3 章に書いた）: 振る舞いの出やすさは、性格で平均を少し寄せるだけにし、個体差・状態・関係で大きく散らす。同じ性格でも正反対の人が出てよい。A90（NSFW）の個人の値（id から決まる個人のくじが主・traits は平均を寄せるだけ）が新しい判定の手本。
- いま（12/08 に分かっていること。着手前にコードで確かめる）: 個体差は `core/traitvar.py` の小さな揺れだけで、幅は「性格どうしの幅の 1/3 未満」（DESIGN 4 章「性格の traits」）。好物・苦手（`core/taste.py`）は id からのくじで、すでに個人寄り。生活の波（`waves`）・新鮮さ・見立て（`regard`）・献身 / 依存（`attach`）は状態・関係の値。traits の値はプリセットごとに大きく違い（例: `caution` 8、`modesty` −3、`approach` 1.5）、それがそのまま確率に効く所が多い見込み。
- 段 1（洗い出し。コードは書かない）: 振る舞いごとに、出やすさがどこから来ているかを一覧にしてこの項目に書く（振る舞い・関数と行・効いている traits と重み・個体差 / 状態 / 関係の効き・性格の違いが個人の違いより大きいか）。数で確かめる道具を作る（`tools/check_persona_spread.py`: 同じ性格のキャラを多数作り、振る舞いの頻度・受けやすさを、性格の違い（性格のあいだのばらつき）と個人の違い（同じ性格の中のばらつき）に分けて出す。くじは式で。セーブを書くループで回さない）。手がかり: 話しかけ・連絡の多さ（`approach`）、誘い・告白・同居を言い出す（`love`）、段階の提案（`caution`・`readiness`）、贈り物・お金（`gift` / `money`）、嫉妬、謝罪の許し方（`grudge`）、大胆な服・ふれあい（`modesty`）、家事・きれい好き（`neat`・`carer`）、返信の速さ（`reply`）、時間を守る（`punctual`）。
- 段 2 以降: 振る舞いの種類ごとに 1 セッション。個人のくじの値（id から。キャラの定義に書けばそちらを優先）を主にし、traits は平均を寄せる重みに下げる。偏りを作らない（全体の平均は変えず、散らばりだけ広げる。`check_waves` と同じく数えて確かめる）。どの種類から進めるかは、段 1 の一覧を見てユーザーと決める。
- 遡及: する見込み（個人のくじは id から決まるので、セーブの形を変えずに今のキャラにも効く）。ただし今のキャラの振る舞いが変わる（よく話しかけてきた人が控えめになる など）ので、種類ごとに報告に書き、CHANGES にも書く。値をセーブに持つなら、初めて使うときに作る（一度だけ）。
- 関わるテスト: 種類ごとに決まる。traits の値を前提にしたテスト（性格ごとに結果を決め打ちで確かめているもの）は、分布で確かめる形に直す。決まりの 4 本は engine / chat / presence を触ったとき。
- セリフ: 無し（振る舞いの出やすさだけ。性格の口調は変えない）。
- つながり: S116（F34 日数・回数で区切るメタ判定をなくす）と同じファイル（`love`・`regard`・`appoint`・`manners` ほか）を触るので、同時に進めない。A90 の個人の値の作り（S101 で済: `core/intimacy.py` の `vals`。キャラ id と性格の md5 のくじが主・traits は平均を寄せるだけ・キャラの定義の `intim` で上書き）を、ここでもそのまま使う（共通の関数に移し、`intimacy.vals` もそれを呼ぶ形にする）。


#### 段1の洗い出し一覧（12/18 muse・読むだけ。判断は開発側）

#### F35（S120）段1 洗い出し: 振る舞いの出やすさを性格で決め打ちしない

対象: `backgammon-core/`（main `d874f82` 相当。`core/backgammon.py` は未マージPR #22 の追加なので除外）。読むだけの洗い出しで、コードは触っていない・実行していない。`tools/check_persona_spread.py` は今回は作らず、代わりに数で比べる方法と静的に読める範囲の比較を書く（§7）。

##### 0. 網羅性について（冒頭の断り）

- **網羅性は保証できない。「見つからなかった」は「無い」ではない。** 特に、trait 由来の値を補助関数が返して別の場所で使う形（例: `attach.factor` は呼び出しが74か所ある）、値を受け取った先でさらに式に入る形、定義ファイル（`defaults/*.json`）の条件式や重みを通る形は、機械的抽出だけでは追い切れない。
- 走査方法: (1) `core/` の121ファイル（backgammon 除く）をテキスト検索（`traits`/`traitvar` を含む行256行・64ファイル）。(2) AST解析で `app.traits(...)` / `tr = app.traits(...)` の後の `tr.get("キー")` / `tr["キー"]` / `(tr.get("rate") or {}).get("loneliness")` のような親子読み、変数に移した traits dict の読みを拾った。(3) 補助経路を手で足した: `bonds.trait(char, "gift")` 型（4件）、`season.sense` のループ読み（`heat`/`cold`/`outdoorsy`）、プリセットに無い上書きキー（`romance_speed`・`cheer`・`candor`・`mame`・`regard_bias`・`regard_sure`・`habit_learn`・`reply_match`・`regard_test` の9件）、プリセット直接読み（`street.py` 2件）。(4) 性格ID直書きの表（`persona_id` で引く表）を別枠で拾った（§5）。(5) `defaults/personas/` 28性格の traits の値の分布を数えた（§2）。
- 結果の件数: **traits を読む式 255件・182関数・60ファイル**（親 dict と子の両方を読む式は2件と数えている。例: `(tr.get("hurt") or {}).get("mood")`。表示だけの `engine.cheat_view` 1件を含む）。全件は付録Aに、関数ごとに式の形つきで載せた。
- 行番号は対象コピーのもの。

##### 1. 結論の要約

決まり（REMAINING F35）: 振る舞いの出やすさは性格で平均を少し寄せるだけにし、個体差・状態・関係で大きく散らす。同じ性格でも正反対の人が出てよい。手本は A90 の個人の値（`intimacy.vals`: idのくじが主・traitsは平均を寄せるだけ）。

いまの作りは、その逆に近い所が多い:

1. **個体差 `traitvar` は設計からして性格より小さい。** 揺れの片側幅は符号のある値で性格間幅の7%、倍率の値で値の±8%（かつ性格間幅の1/4以下）。揺れは0寄り（標準偏差は片側幅の約半分）なので、**個人の標準偏差は性格間の標準偏差のおよそ0.06〜0.30倍**しかない（§2の表。`carer` 0.07、`approach` 0.11、`caution` 0.13、`modesty` 0.13、`savings` 0.06）。つまり trait が式に入る所では、ほぼ例外なく「性格の違い ＞ 個人の違い」であり、同じ性格の二人が正反対になることは trait 経由では起きない。隣り合う性格の順序が入れ替わる程度が上限で、それは `traitvar.py` の冒頭コメント自体が狙いとして書いている（「大きな個性は性格で、揺れは少し違う程度」「隣り合う性格の並びはほとんど入れ替わらない」）。
2. **状態・関係・その場のくじは多くの式に入っている**（好感度・信頼・機嫌・間柄・依存度/献身度 `attach.factor`・見立て `regard`・生活の波 `waves`・新鮮さ・一様乱数など）。なので「性格だけで決まる」振る舞いは少なく、性格は確率や点数を大きく寄せる要因として効いている。問題は決め打ちの有無というより、**寄せ幅が状態・関係の寄せ幅と同等かそれ以上ある所**と、**個人のくじが無い所**である。
3. 特に性格の寄せが強いのは次の形:
   - **倍率そのまま**: `approach`（0.5〜1.8、3.6倍）が連絡・誘い・電話・声かけの発生率に直接掛かる所が49式ある。
   - **点数への素の足し算**: `caution`（−12〜+8、幅20点）が段階の提案・告白の点にそのまま足される。`modesty`（−8〜+10）が大胆な服・誘いの点からそのまま引かれる。`money`（−20〜+5、幅25点）がお金の贈り物の点にそのまま足される。いずれも、その場のくじ（±15〜±20）や好感度10点分の効き（5点前後）と同等以上。
   - **閾値で切る**: `wardrobe.comfort`（自分から着る服の大胆さの上限が `modesty <= 2` で1、`<= -4` かつ機嫌60以上で2。それ以外0）。`facetalk._nap` / `phonetalk._doze_after`（`modesty > 3` なら喜びが照れに変わる）。`clean.say_smell`（`approach >= 0.6` で率直）。`chat.consult_reply`（`jealousy >= 1.2`）。`waves.weights`（`chrono > 0.3` で重み1.3倍）。`circle._make_people`（`approach >= 1.2` / `< 0.8` で友達の人数）。traitvar の揺れで跨げるのは閾値のすぐ近くの性格だけ。
   - **性格ID直書きの表**（§5）: traits を経由しないので traitvar の揺れすら掛からない。`anniv.CARE`、`items.PERSONA_LIKES`、`moneytalk.MANAGE`/`PAY_PREF`、`msgreply.TASTE`、`phonetalk.CHEER`、`regard.READING`/`TEST`/`MATCH`、`stance.CANDOR`、`wardrobe.PERSONA_STYLE`、`ambience.SMOKE_PERSONA`。一部は traits に上書きキーがあればそちらを読む形になっているが、プリセットには書かれていない。
   - **プリセット直接読み**: `street._meet`（声をかけてくる確率に `approach`）と `street._resolve_person`（仲の進みやすさに `caution`）は `app.traits` を通さずプリセットを直接読むので、個体差が一切ない。DESIGN 4章の「プリセットの値を直接読まない（`lifetype` の `chrono` だけは別）」にも反する形。
4. 既に個人寄りになっているものもある（§6）: `intimacy.vals`/`tagset`/`zones`/`toys`、`taste.prefs`/`appetite`、話題・テレビ・音楽の好み、服の好み（`wardrobe` の fashion のくじ）、`attach`/`regard`/`waves` の初期値のくじ、`cookby.base_skill` の大きな個体差、`life.her_start_money` の対数正規の揺れ、`lifetype.decide` の chrono のずれ。これらは手本の形に近い。ただし `attach` の初期値は性格の寄せ（approach 25点・absence 20点・carer 30点の幅）に対して個人のくじが ±6 しかなく、性格寄りである。
5. `caution` の符号の向きが式によって逆に見える所がある（§4）。値の並び（genki +8、rakuten +6、tenshin +5 に対して hikutsu −12、uchiki −10、kedakai −8）からは「+ が心を開きやすい」だが、誘いへの返事・罰の乗り気・お金を貸す・写メ・麻雀AIの攻め・引っ越しのしやすさでは −caution の向きに効いており、コメントも「慎重さ（caution）が高いほど」と書いている所がある。意図して面を分けているのか、符号の取り違えなのかはこの洗い出しでは決められない。段2で触る前に確認が要る。

##### 2. traits の一覧と値の分布

性格プリセットは28件。`traits` の中身は、数値でない `desc` を除くと、スカラー25種と、辞書の親5種（`rate`・`gain`・`hurt`・`drift`・`drift_speed`）の下に子23種、合わせて**葉の値48種**。ほかに、プリセットには書かれていないがコードが traits から読む上書きキー9種（§0）がある。

分布と traitvar の揺れ幅の比較は次の表。性格間SDは28性格の値の標準偏差（書かれていない性格は既定値で数えた。`pride` は0、`reply_spread` は0.9、子の値は `drift` が0、ほかは1）。traitvar片側幅は平均の値で計算したもの（倍率の値は値に比例するので、値が小さい性格ほど揺れも小さい。例: `carer` 0.05 の性格では片側 ±0.004、`approach` 0.5 では ±0.04、1.8 では ±0.144）。個人SDは片側幅×0.5の近似（`traitvar.unit` は標準偏差0.5の正規分布を ±1 で切ったもの）。

| trait | 書いてある性格 | 範囲（既定込み） | 平均 | 性格間SD | traitvar片側幅（平均値で） | 個人SD÷性格間SD | 直接読む式の数 |
|---|---:|---|---:|---:|---:|---:|---:|
| `absence` | 28/28 | 0.6〜1.8 | 1.06 | 0.264 | 0.0851 | 0.16 | 18 |
| `approach` | 28/28 | 0.5〜1.8 | 1.02 | 0.364 | 0.0817 | 0.11 | 49 |
| `carer` | 28/28 | 0.05〜0.9 | 0.352 | 0.213 | 0.0281 | 0.07 | 24 |
| `caution` | 28/28 | -12〜8 | -2.11 | 5.24 | 1.4 | 0.13 | 30 |
| `chrono` | 28/28 | -0.6〜0.6 | 0.0357 | 0.375 | 0 | 0.00 | 3 |
| `cold` | 28/28 | 0.7〜1.4 | 1.03 | 0.147 | 0.0826 | 0.28 | 1 |
| `drift.health` | 1/28 | -15〜0 | -0.536 | 2.78 | 1.05 | 0.19 | 0 |
| `drift.mood` | 10/28 | -6〜5 | 0.893 | 2.14 | 0.77 | 0.18 | 0 |
| `drift.stress` | 2/28 | -8〜0 | -0.464 | 1.72 | 0.56 | 0.16 | 0 |
| `drift_speed.health` | 1/28 | 0.6〜1 | 0.986 | 0.0742 | 0.0789 | 0.53 | 1 |
| `drift_speed.mood` | 4/28 | 0.8〜1.6 | 1.03 | 0.134 | 0.0826 | 0.31 | 0 |
| `gain.affection` | 9/28 | 0.75〜1.2 | 0.98 | 0.088 | 0.0784 | 0.45 | 0 |
| `gain.energy` | 1/28 | 1〜1.2 | 1.01 | 0.0371 | 0.05 | 0.67 | 0 |
| `gain.loneliness` | 1/28 | 1〜1.3 | 1.01 | 0.0557 | 0.075 | 0.67 | 0 |
| `gain.mood` | 11/28 | 0.8〜1.2 | 1 | 0.0812 | 0.0803 | 0.49 | 0 |
| `gain.shyness` | 12/28 | 0.5〜1.5 | 1.03 | 0.194 | 0.0826 | 0.21 | 0 |
| `gain.trust` | 12/28 | 0.8〜1.3 | 1.05 | 0.121 | 0.0837 | 0.35 | 0 |
| `gift` | 28/28 | 0.6〜1.3 | 0.943 | 0.152 | 0.0754 | 0.25 | 1 |
| `greed` | 28/28 | 0.05〜0.6 | 0.25 | 0.141 | 0.02 | 0.07 | 6 |
| `grudge` | 28/28 | 0.8〜1.25 | 0.973 | 0.133 | 0.0779 | 0.29 | 8 |
| `heat` | 28/28 | 0.8〜1.4 | 1.03 | 0.136 | 0.0826 | 0.30 | 1 |
| `hurt.affection` | 1/28 | 1〜1.2 | 1.01 | 0.0371 | 0.05 | 0.67 | 0 |
| `hurt.energy` | 1/28 | 1〜1.3 | 1.01 | 0.0557 | 0.075 | 0.67 | 0 |
| `hurt.health` | 1/28 | 1〜1.5 | 1.02 | 0.0928 | 0.0814 | 0.44 | 1 |
| `hurt.mood` | 23/28 | 0.7〜1.4 | 0.938 | 0.19 | 0.075 | 0.20 | 3 |
| `hurt.stress` | 10/28 | 0.7〜1.3 | 0.955 | 0.133 | 0.0764 | 0.29 | 1 |
| `hurt.trust` | 2/28 | 1〜1.3 | 1.02 | 0.0658 | 0.075 | 0.57 | 0 |
| `jealousy` | 28/28 | 0.6〜1.7 | 0.989 | 0.285 | 0.0791 | 0.14 | 5 |
| `manners` | 28/28 | -9〜9 | 1 | 4.89 | 1.26 | 0.13 | 3 |
| `modesty` | 28/28 | -8〜10 | 1.18 | 4.74 | 1.26 | 0.13 | 19 |
| `money` | 28/28 | -20〜5 | -7.14 | 6.19 | 1.75 | 0.14 | 4 |
| `neat` | 28/28 | -7〜8 | 0.357 | 4.42 | 1.05 | 0.12 | 12 |
| `outdoorsy` | 28/28 | 0.6〜1.4 | 0.986 | 0.204 | 0.0789 | 0.19 | 1 |
| `play` | 28/28 | -1〜1 | 0.0393 | 0.594 | 0.14 | 0.12 | 7 |
| `poker` | 28/28 | 0.6〜1.4 | 0.957 | 0.243 | 0.0766 | 0.16 | 3 |
| `pride` | 5/28 | 0〜0.8 | 0.0821 | 0.193 | 0.00657 | 0.02 | 5 |
| `punctual` | 28/28 | 0.5〜0.95 | 0.762 | 0.128 | 0.061 | 0.24 | 11 |
| `rate.boredom` | 14/28 | 0.7〜1.5 | 1.09 | 0.187 | 0.0869 | 0.23 | 0 |
| `rate.energy` | 1/28 | 1〜1.4 | 1.01 | 0.0742 | 0.0811 | 0.55 | 0 |
| `rate.hydration` | 1/28 | 1〜1.1 | 1 | 0.0186 | 0.025 | 0.67 | 0 |
| `rate.loneliness` | 12/28 | 0.7〜1.6 | 1.01 | 0.167 | 0.0807 | 0.24 | 2 |
| `rate.sleepiness` | 3/28 | 1〜1.2 | 1.02 | 0.0483 | 0.05 | 0.52 | 0 |
| `rate.stress` | 1/28 | 0.8〜1 | 0.993 | 0.0371 | 0.05 | 0.67 | 1 |
| `reason` | 28/28 | 0.8〜1.3 | 1.02 | 0.133 | 0.0813 | 0.31 | 1 |
| `repay` | 28/28 | 0.4〜1.5 | 0.943 | 0.346 | 0.0754 | 0.11 | 4 |
| `reply` | 28/28 | 0.5〜1.5 | 1 | 0.262 | 0.08 | 0.15 | 1 |
| `reply_spread` | 10/28 | 0.6〜1.3 | 0.961 | 0.157 | 0.0769 | 0.25 | 1 |
| `savings` | 28/28 | 0.5〜4 | 1.16 | 0.72 | 0.0929 | 0.06 | 4 |

読み方と注意:

- 「直接読む式の数」が0の子の値（`drift.*`、`gain.*` の大半、`rate.boredom` など）は使われていないのではなく、`engine._step`（core/engine.py:1304）の汎用ループ（パラメータごとに `rate`/`drift`/`drift_speed` を引く）と `engine.trait_effects`（同1687、`gain`/`hurt` を効き目の向きで引く）でまとめて読まれている。つまり全ての葉の値はどこかで使われている。使われていない traits は見つからなかった（ただし §0 のとおり保証はできない）。
- `pride` は5性格にだけ書かれ、ほかは0。倍率型の揺れは値に比例するので、書かれていない性格では個体差が0のまま（0×8%）であり、書かれた性格でも小さい。事実上「高慢な性格かどうか」の二値に近い。
- `savings` は ojousama の4.0が外れ値で、ほかは0.5〜1.6程度。性格間SDが大きく見えるのはこのため。
- `chrono` は traitvar では揺らさない（`SKIP`）。代わりに `lifetype.decide` が `chrono×60分 ±30分` の個人のずれを付ける（core/lifetype.py:220）。性格の寄せは ±36分、個人のずれは ±30分（標準偏差約17分）で、これは性格と個人が同程度の珍しい例。
- 上書きキー9種（`romance_speed` 等）はプリセットに無いので、いまは性格IDの表か、ほかの traits からの計算に落ちている。キャラ定義に書けば効く形ではあるが、個人のくじではない。

##### 3. 振る舞いごとの一覧

付録Aの182関数を、振る舞いの種類で束ねたもの。各行で、効いている traits と式の形、個体差／状態／関係の効き、性格の違いが個人の違いより大きいかを書く。個人の違いは、特記がなければ traitvar の揺れだけを指し、その場合は §1 のとおり常に性格の方が大きい（個人SD÷性格間SDが0.06〜0.30）。なので「性格＞個人か」の列は、個人のくじが別にある所だけを特記し、ほかは状態・関係・その場のくじと比べて性格の寄せがどれくらい強いか（強／中／弱）で書く。

| # | 振る舞い | 主な場所（関数） | traits と重み（式の形） | 個体差／状態／関係 | 性格の寄せ |
|---|---|---|---|---|---|
| 1 | 相手から連絡・話しかけ・誘いが来る多さ | `presence.live`、`appoint._maybe_invite`/`_maybe_now`、`offline._messages`、`ring.want_call`/`offer`/`offline`、`ambience.tick`、`street._meet`/`_join_chance`、`pairs.week`、`circle.rate`/`in_share`、`engine.picked_up_phone`/`_still_on_phone`、`hima.judge`/`settle`、`nori.base`、`topics.reveal`、`regard.free_ask_due`、`manners.reply`/`settle` ほか approach の49式の大半 | `approach` 0.5〜1.8 が発生率・重みに直接掛かる形が多い（3.6倍の開き）。点数形では `14×(approach−1)`（hima）、`20×(approach−1)`（nori）。`street._meet` はプリセット直接読みで個体差なし | 状態・関係も掛かる: 好感度・寂しさ・機嫌・見立て `regard.invite_factor`・交友 `circle.invite_f`・生活の波 `waves.invite_factor`・懐具合。個人のくじは無し | **強**。倍率がそのまま頻度比になる。状態側の倍率と同等以上 |
| 2 | 連絡の許容（うんざりするまでの回数）・返事の遅れの受け止め | `bonds.tolerance`、`presence._expire`、`react.ignore_tick`、`ring._missed`/`promise_check`、`phonetalk._silent`/`_req_answer`/`_near_react`、`facetalk._silent`、`home._wait_mood`/`out_odds`/`untold_lonely`、`offline._messages`、`regard.learn`（癖の覚えやすさ） | `tolerance` は `2+2×approach`（3.0〜5.6回分）。受け止めの重さは `absence` 0.6〜1.8 が直接掛かる（3倍） | 間柄・好感度・信頼・機嫌・寂しさ・依存度・その日の揺らぎ（tolerance は日ごとの ±0.75） | **強**（absence の倍率）〜中（tolerance は関係の足し算も大きい） |
| 3 | 段階の提案・連絡先の交換・家に上がる・泊まる・引っ越し先を教える等の「心を開く」判定 | `bonds.readiness`/`exchange_chance`、`engine.drop_in`、`appoint._now_reply`/`reply`/`counter_chance`、`stay.chance`、`moving.daily`/`asked`/`start`/`chance`、`street._resolve_person`/`join`、`askhelp.accept_chance`、`bind.comply`、`asktalk.daily`（借金の返済） | `caution` −12〜+8。readiness と love.score には素で足される（幅20点）。確率形では `caution/40`（幅0.5）、`caution/50`、`1.5×caution/100`（交換、幅0.30）。符号の向きは §4 | 好感度・信頼・機嫌・間柄・交流頻度・ご無沙汰・見立て・交友・家に上がる慣れ・その場のくじ（readiness は ±20） | **強**。素の足し算はくじの幅と同等。確率形でも幅0.3〜0.5は大きい |
| 4 | 告白・同居を言い出す／受ける、恋心の動き | `love.score`/`ask_w`/`live_tau`/`speed` | score に `+caution`（幅20点、受ける線62・保留45に対して大きい）。ask_w は `approach×(1+caution/40)`（0.35〜2.2倍程度）。live_tau は `exp(−caution/15)`（τが約2.7倍開く）。speed は `0.75+0.25×approach−caution/80` | 恋心そのもの・好感度・信頼・見立て・依存度・断られた記録・付き合いの長さ | **強**（score と live_tau）。恋心の育ち方は関係で決まるが、最後の線の寄せは性格が大きい |
| 5 | 大胆な服・ポーズ・見せて・写メ・ふれあいの受け | `wardrobe.accept`/`comfort`/`modesty`、`showoff.base`/`photo_live`、`posing.play`/`price`、`facetalk._nap`、`phonetalk._doze_after`/`answer_mode`、`manners.single_odds`、`stay.bath_chance`、`cookby.nibble`、`care.call_chance`、`parting.voice`、`circle.confront` | `modesty` −8〜+10。accept の点から `modesty×(1+0.3×bold)` を引く（bold 2で幅約29点）。comfort は閾値（§1）。eager の見込み `0.6−modesty/25`。`play` −1〜+1 はおどけの要る点 `×(1−play)` で0〜2倍 | 好感度・信頼・機嫌・間柄・断った回数・付き合っているか・その場のくじ ±15・「今日はそういう気分じゃない」4%×bold | **強**。特に comfort の閾値と accept の素の引き算 |
| 6 | NSFW の誘いの受け・自分から誘う（手本の側） | `intimacy.vals`/`score`/`feel`/`ask_pref`/`press`/`push_no`/`you_declined`/`spread`/`tagset` | vals は idのくじが主で traits は平均の寄せだけ（例: open は `gauss(4.6,1.4)−0.08×modesty+0.3×play`、invite は `gauss(0.45,0.28)+0.08×(approach−1)−0.01×modesty`）。ただし score には `−modesty×1.0` が素で入る（幅18点） | 欲求・高まり・慣れ fam・好感度・信頼・機嫌・間柄・断った記録・個人の値 vals | 中。vals 自体は個人寄り（手本）。score の modesty の素の引き算だけ性格寄り |
| 7 | 贈り物・お金の受け止め、貸す・返す、払い方、賭け事への口出し | `bonds.realize`（gift）/`gift_feel`、`life.lend_chance`/`money_concern`/`her_start_money`、`askhelp.greed`/`offer_chance`/`outcome_chances`、`purse.open_score`/`spender`、`moneytalk.gamble_aversion`/`manage`（表）/`after_pay`（表）、`posing.price`、`shopwant.pick`/`chance`/`give_me`、`earn.favor_done`、`visit.insist_chance`、`forfeit._renege_chance` | `gift` 0.6〜1.3 が効き目に掛かる。`money` −20〜+5 が gift_feel に素で足される（お金のときだけ、幅25点）。`greed` 0.05〜0.6、`repay` 0.4〜1.5、`savings` 0.5〜4.0。gamble_aversion は5つの traits のロジスティックで0.11〜0.94。her_start_money は中央値 ×savings（8倍） | 間柄・好感度・信頼・機嫌・懐具合・最近の贈り物・借金の記録。her_start_money は対数正規（σ0.6）の個人の揺れが大きい | **強**（money の素の足し算、gamble_aversion、savings）。her_start_money は個人の揺れも大きいので中 |
| 8 | 家事・片付け・きれい好き、世話焼き（料理・看病・手伝い） | `home._attitude`/`on_guest`/`live_check`/`notice_chores`、`chores._fd`（分担・家事の反応）、`clean.fussy`、`places.home_glimpse`、`visitmark._neat01`、`cookby.offer_weight`/`p_accept`/`_p_duty`/`base_skill`、`care.call_chance`、`askhelp.accept_chance`/`reply`/`start`、`visit.start`、`solo._cook_line`、`stay._bath_offer`、`prefs.receptive`、`chat.consult_reply`、`react.mame` | `neat` −7〜+8、`carer` 0.05〜0.9。fussy は `(neat+8)/16` の決定的な写し（0.06〜1.0）。_attitude の重みは `1+max(0,neat)/3` 対 `1+max(0,−neat)/3` 対 `3×carer`。offer_weight は `0.3+1.2×carer`（0.36〜1.38）。分担の受けは `neat/40+0.2×carer`（幅0.55） | 献身度・好感度・機嫌・疲れ・分担の決め・家の散らかり具合。base_skill は `18+28×carer+1.2×neat+年齢+gauss(0,14)` で個人のくじが性格の寄せと同程度 | **強**（fussy の写し、_attitude、offer_weight）。base_skill は中（個人のくじが大きい） |
| 9 | 嫉妬・気づく・問い詰める | `bonds.jealousy`/`seen_msg`、`phonetalk._nosy`、`visitmark.eye`、`chat.consult_reply` | `jealousy` 0.6〜1.7 が強さに直接掛かる（`×(1+0.5×依存度)`）。気づく見込みは `0.8+0.8×(jealousy−1)` を0.3〜1.5で切る | 依存度・間柄・自覚（付き合っている自覚）・その場のくじ。相手ごとのくじ（`bonds` の rival の組ごとの ±1）もある | **強**（倍率そのまま）。ただし依存度が関係で育つ分、長期では関係も効く |
| 10 | 謝罪の許し方・根に持つ・言い争い | `manners.grudge`（apology の中で使う）、`ambience.fight`、`quarrel.start`、`chores.respond`、`forfeit.tick`、`intimacy.push_no`/`you_declined`、`taste.reception` | `grudge` 0.8〜1.25。謝罪では `−(grudge−1)×0.8`（幅0.36の確率）。言い争いの発生は `base×grudge` | 好感度・信頼・機嫌・謝り方・心当たりの重さ・繰り返し | 中。幅自体は小さいが個人のくじは無い |
| 11 | 返信の速さ・間・電話の長さ | `replyspeed.plan`、`regard.match_coef`/`test_coef`（表＋上書き）、`phonetalk.think_secs`/`wait_secs`/`span_min`/`pitch_end`、`engine.picked_up_phone` | `reply` 0.5〜1.5 が速さに、`reply_spread` 0.6〜1.3（無い性格は0.9）が対数正規の散らばりに。approach は間を `1−0.3×(approach−1)` で縮める | 場所・依存度・好感度・機嫌・ノリ・近い仲の「後回し」・その場のくじ（対数正規の散らばり自体は大きい） | 中。その場のくじの散らばりが大きいので、1回ごとは性格で決まらないが、平均の速さは性格で決まる |
| 12 | 時間を守る・遅れる・帰る時刻を言う | `appoint._plan`/`_her_late_tell`/`_her_notes`/`change_score`/`late_reply`、`aim.ask`/`drift`、`rhythm.irregular`、`phonetalk._finish`、`engine.outing_move`、`react.mame` | `punctual` 0.5〜0.95。遅れの連絡は punctual がそのまま確率の主項。ずれ幅は punctual から1.7〜0.35倍。aim.drift は `random < punctual` | 体調・仲・献身度・約束の重さ・その場のくじ | **強**〜中。確率の主項が性格の値そのもの |
| 13 | 寝起きの型（朝型・夜型）・生活の波の時期 | `lifetype.decide`、`appoint._plan`（chrono）、`waves.weights` | `chrono` −0.6〜+0.6。decide は `chrono×60分±30分`。waves は `chrono>0.3` で hooked の重み1.3倍、`approach<1` でも重みが変わる | 個人のずれ ±30分（decide）。波の時期そのものは id のくじと時間で移る | 中。decide は個人と同程度。waves の閾値は性格寄り |
| 14 | 罰ゲームの受け・中身・渋り | `forfeit.readiness`/`weight`/`pick`/`_renege_chance`/`tick` | `caution/50`（符号は §4）、`modesty/40` が重さに、`greed`・`neat`・`carer` が中身の傾きに、`repay`・`greed` が渋りに | 好感度・信頼・機嫌・間柄・その日に持ちかけられた回数・お金の額 | 中 |
| 15 | ゲームの打ち方・推理・顔に出るか | `games.ai`（麻雀の attack/call）、`games.nm_strength`（reason）、`games.poker_face`、`peers.dodge_p`、`taste.reception`（poker） | attack は `0.5−caution/20`（0.1〜1.0に切れる、幅0.9）。reason 0.8〜1.3 が推理の冴えに0.75倍で。poker 0.6〜1.4 がそのまま | 体力・眠気・機嫌（nm_strength）。麻雀AIは状態がほぼ入らない | **強**（麻雀AI。状態・関係が入らず性格だけで打ち方が決まる）。ほかは中 |
| 16 | 暑がり・寒がり・外好き | `season.sense` を通して `season` 各所、`engine.out_stress`/`_step` 周辺、`care`、`manners`、`rhythm`、`topics.judge`（天気の話） | `heat`/`cold`/`outdoorsy` 各0.6〜1.4前後が体感・外出の負担・ストレスの効きに掛かる | 気温・天気・室温・行き先の人の多さ・服装 | 中。倍率の幅は2倍程度で、環境側の幅の方が大きいことが多い |
| 17 | パラメータの動き方（寂しさ・機嫌・ストレス等の増減と落ち着く先） | `engine._step`/`lonely_base`/`stress_k`/`trait_effects`、`attach.baseline`/`speed`、`season.winter_blue`、`stance.soft`、`dine._seated`、`care.frail` | `rate.*`・`drift.*`・`drift_speed.*`・`gain.*`・`hurt.*` が汎用ループで掛かる。lonely_base は `(rate.loneliness−1)×25`（−7.5〜+15）。attach の初期値は approach/absence/carer で最大25〜30点の幅、個人のくじは ±6 | 場面・在席・関係（lonely_bond）・生活の波・体調。attach はその後、履歴で動く（factor の呼び出し74か所） | **強**（初期値と落ち着く先）。ただし attach/regard は履歴で育つので、長期では関係の履歴が上書きしていく |
| 18 | 依存度・献身度の初期値と動きやすさ | `attach.baseline`/`speed` | baseline: 依存 `40+25×(approach−1)+20×(absence−1)+12×(rate.loneliness−1)`、献身 `45+30×(carer−0.3)`。speed は approach/absence の平均、carer から | 好感度・信頼・間柄・個人のくじ ±6。その後の動きは履歴 | **強**（初期値）。個人のくじ ±6 に対して性格の幅は数十点 |
| 19 | 見立ての読み違え・確かさ・試す（返事をわざと遅らせる）・速さ合わせ | `regard.reading`/`baseline`/`match_coef`/`test_coef`/`habit_learn`（learn） | READING/TEST/MATCH の性格ID表（§5）。traits 上書きキーはあるがプリセットに無い。baseline は `8×bias`＋個人のくじ ±5 | 交流頻度・ご無沙汰・間柄・印の履歴・依存度 | **強**（表そのもの。個体差なし） |
| 20 | 記念日・誕生日を気にする度合い | `anniv`（CARE 表・MONTHLY 表） | CARE 0.5〜1.3 がそのまま掛かる。MONTHLY は3性格だけ月ごとの記念日も気にする（ほかは依存度0.4以上で） | 間柄・好感度・依存度・したこと（お祝い・会った・贈り物） | **強**（表）。MONTHLY の線は性格で切れている |
| 21 | 好きな物・話題・服の系統 | `items.likes`（PERSONA_LIKES 表）、`topics.tastes`、`wardrobe` の PERSONA_STYLE と fashion のくじ、`ambience`/`tv` の好み | 表の好き・苦手がそのまま。topics は表由来 ±0.6 に個人のくじ（好き2系統 +0.4〜0.8、苦手1〜2系統 −0.4〜0.8）を足す | 個人のくじ（topics/tv/ambience/wardrobe fashion） | 中〜弱。個人のくじが表と同程度に効く所が多い。items.likes 自体は表そのまま |
| 22 | 率直さ・励ましと共感の好み・返事の型の好み | `stance.candor`（CANDOR 表）、`phonetalk.cheer_pref`（CHEER 表）/`low_fit`、`msgreply.TASTE`（表） | CANDOR −0.7〜+0.8、CHEER −0.6〜+0.6、TASTE は型ごとに −16〜+10 の点 | 機嫌・話の重さ・ノリ・関係 | **強**（表。個体差なし） |
| 23 | その他、単発の性格寄せ | `ambience` の SMOKE_PERSONA（byoujaku だけ −0.6）、`chat.consult_reply` の相談の頼りがい（carer/neat/savings）、`circle._make_people`/`_extra_people`（交友の人数・言い寄る人の有無に approach）、`shoesin.dislike`/`fun`（manners/play/neat）、`home._attitude` ほか | 各所の式は付録A | 交友の人数は id のくじが主で approach は人数の増減だけ。shoesin は好感度・信頼・機嫌・靴の種類も入る | 中。shoesin.dislike は `2.5×manners`（幅45点）＋ neat 由来で強め |

##### 4. `caution` の符号の向き

値の並びは、genki +8、rakuten +6、amaenbo/osananajimi/tenshin +5 に対して、hikutsu −12、hitonatsukko/uchiki −10、kedakai/mujaki −8。名前は caution だが、並びからは「+ が心を開きやすい・大胆」で、コメントにもそう書いてある所がある（`stay.chance` core/stay.py:114、`street.join` core/street.py:488、`engine.drop_in` の README の説明）。一方で逆向きに効いている所がある:

- + で開きやすい向き: `bonds.readiness`（+caution）、`bonds.exchange_chance`（+1.5×caution）、`love.score`（+caution）、`love.ask_w`（1+caution/40）、`love.live_tau`（exp(−caution/15) で大胆ほど早く）、`stay.chance`（+caution/40）、`engine.drop_in`（+caution/40）、`appoint._now_reply`（+caution/40）、`askhelp.accept_chance`（+caution/50）、`bind.comply`（+0.01×caution）、`moving.daily`/`asked`（+caution/300、/100）、`street._resolve_person`/`join`（+caution/40）、`circle._lean_out`（1+caution/30）、`moneytalk.gamble_aversion`（−caution/10 が嫌う向きで、コメントも「慎重（caution が負）」と一致）。
- − で開きやすい／+ で慎重な向き: `appoint.reply`（誘いへの返事、−caution/50）、`appoint.counter_chance`（−caution/60）、`forfeit.readiness`（−caution/50）、`life.lend_chance`（−caution/50）、`life.money_concern`（+caution/30 で心配する側）、`showoff.photo_live`（1−caution/15、コメント「慎重（traits の caution）が高いほど控える」core/showoff.py:9）、`games.ai`（attack 0.5−caution/20、call 0.55−caution/25。genki は攻め0.1、hikutsu は1.0に切れる）、`moving.chance`（1−caution/25 で引っ越しにくい）、`moving.start`（+caution/3 日で先延ばし）、`love.speed`（−caution/80 で恋心が動きにくい）、`asktalk.daily`（+caution/40 で借金を返す。律儀さとして読める）。

面によって向きが違うこと自体はありうる（例: 心を開きやすい人がお金は貸しにくい、など）が、コメントの書き方（「慎重さ（caution）」とだけ書く所が多い）からは、符号の取り違えが混ざっている可能性を排除できない。段2で caution を個人の値に移す前に、どちらの向きが正かを確認するのが先だと思う。これは F35 の範囲の判断ではなく、洗い出しで見つけた食い違いとして挙げる。

##### 5. 性格ID直書きの表（traits を経由しない性格決め打ち）

traits ではないが、同じ「性格で決め打ち」の形。traitvar の揺れも掛からない。一部は traits に上書きキーがあればそちらを読む（プリセットには書かれていない）。

| 表 | 場所 | 中身 | 上書きキー | 効き先 |
|---|---|---|---|---|
| `CARE` / `MONTHLY` | core/anniv.py:27-31 | 記念日を気にする度合い0.5〜1.3（28性格）。月ごとの記念日も気にするのは amaenbo/hitonatsukko/ojousama の3性格 | 無し | 記念日の重み E。intimacy.score の記念日の夜にも入る |
| `PERSONA_LIKES` | core/items.py:153-164 | 好き・苦手の品の系統（28性格） | 無し | 贈り物の反応、topics.tastes の土台 |
| `MANAGE` / `PAY_PREF` | core/moneytalk.py:20-26 | 管理傾向0.1〜0.9（28性格）、払い方の好み treat/split（13性格、ほかは無し） | 無し | お金の使い方への口出し、払い方のずれ |
| `TASTE` | core/msgreply.py:131-142 | 返事の型（cheerful/worry/tease/curt/expand）への好み −16〜+10（28性格） | 無し | メッセージ・電話・対面の返事の型選び（phonetalk.py:666、react.py:374 でも使う） |
| `CHEER` | core/phonetalk.py:72-75 | 励ましと共感の好み −0.6〜+0.6（28性格） | `cheer` | 沈んだ話への励まし・共感の合い方 |
| `READING` | core/regard.py:149-154 | 見立ての読み違えの向きと確かさの上がりやすさ（28性格） | `regard_bias` / `regard_sure` | 見立ての初期値・印の効き・確かさの上限 |
| `TEST` / `MATCH` | core/regard.py:106-114 | わざと返事を遅らせる係数（11性格、ほかは既定）、返信の速さを寄せる係数（4性格、ほかは既定） | `regard_test` / `reply_match` | 返事の遅れの作り方 |
| `CANDOR` | core/stance.py:24-27 | 率直さ −0.7〜+0.8（28性格） | `candor` | 否定・言い分の出し方 |
| `PERSONA_STYLE` | core/wardrobe.py:177-185 | 服の系統の好み2つ（28性格） | 無し（ただし fashion の個人のくじが別にある） | 本人の服選び |
| `SMOKE_PERSONA` | core/ambience.py:39 | byoujaku だけ −0.6 | 無し | 煙への反応 |

ほかに、セリフ（`lines`）と口調の文（engine の性格ごとの文）は性格で決まるが、これは振る舞いの出やすさではないので対象外。`PERSONA_ORDER` は並び順だけ。

##### 6. 既に個人寄りになっているもの

手本の形（idのくじが主・性格は平均を寄せるだけ）に近いもの、または個人のくじが性格の寄せと同程度以上あるもの:

- `intimacy.vals`（core/intimacy.py:285）: libido/open/cap/refract/invite/raw/casual/lead/dom/width/carry/stress_k/bother。id＋性格IDの md5 のくじが主で、traits の寄せは小さい（§3-6）。キャラ定義の `intim` で上書きもできる。`tagset`（好き/NG。個人の散らばり kink が主）、`zones`（感じやすい所）、`toys`、`lean` も同じ形。
- `taste.prefs`（core/taste.py:82）: 系統の好き嫌い・好物2つ・苦手0〜2つ・濃さ・辛さ。idのくじが主で、年齢の寄せが少しあるだけ。性格は入らない。`taste.appetite`（お腹の減りやすさ0.75〜1.3倍）も id のくじだけ。
- 話題・テレビ・音楽の好み: `topics.tastes`（core/topics.py:267。表由来 ±0.6 に個人のくじ ±0.4〜0.8）、`tv` の好み（core/tv.py:116）、`ambience` の好み（core/ambience.py:617）。
- 服の好み: `wardrobe` の fashion のくじ（core/wardrobe.py:205。id＋性格ID）。PERSONA_STYLE の系統に個人の散らばりが乗る。
- `cookby.base_skill`（core/cookby.py:67）: `18+28×carer+1.2×neat+年齢+gauss(0,14)`。個人の標準偏差14に対して carer の幅は約24、neat の幅は約18で、同程度。
- `life.her_start_money`（core/life.py:324）: 中央値が savings 倍（0.5〜4.0）だが、対数正規 σ0.6 の個人の揺れが大きく、同じ性格でも数倍開く。
- `lifetype.decide` の chrono（core/lifetype.py:220）: 性格の寄せ ±36分に対して個人のずれ ±30分。
- `attach` / `regard` / `waves` の初期値のくじ（core/attach.py:45、core/regard.py:185、core/waves.py:108）: 形は個人のくじだが、attach は性格の寄せ（数十点）に対して ±6、regard は bias の8点に対して ±5 で、まだ性格寄り。ただしその後は履歴で動くので、長期では関係の履歴が支配的になる。
- 交友関係の人（`circle._make_people` core/circle.py:271）: 人数・種類・親しさは id のくじが主で、approach は友達の人数の増減と、言い寄る人の有無（`SUITOR_P×approach`）だけ。
- 組ごとのくじ: `pairs` の相性（core/pairs.py:94、±TILT）、`bonds` の rival の組ごとの ±1（core/bonds.py:871）。相手との組み合わせで決まる個人差。
- その場のくじが大きいもの: 返信の速さ（対数正規）、段階の提案・告白・大胆な服の点の ±15〜±20 の一様乱数。これらは「同じ性格でも毎回違う」には効くが、「同じ性格でも正反対の人」にはならない（人の性質として残らない）。

##### 7. 数で比べる方法（`check_persona_spread.py` の代わりとして）

今回は道具を作らない。段2で作るなら、静的に読める範囲では次の形が考えられる。式でくじを引く（セーブを書くループで回さない）という REMAINING の指定に沿う。

1. **trait の水準で比べる（いちばん安い）**: 28性格の値の分布（性格間SD）と、traitvar の揺れ（個人SD＝片側幅×0.5）を trait ごとに比べる。本書 §2 の表がそれで、比は0.06〜0.30。個人の値に移す場合は、この比が1前後〜それ以上になるように、個人のくじの標準偏差を性格間SDと同程度に置き、traits の寄せ係数を下げる、という設計の目安になる。
2. **振る舞いの水準で比べる**: 振る舞いごとに、状態・関係を固定した条件（例: 好感度60・信頼55・機嫌60・間柄 visit・依存度0）で、(a) 28性格×各1人、(b) 同じ性格×多数の id、の2通りで確率や点数を式から直接計算し、性格間のばらつきと個人間のばらつきに分ける（分散の分解）。対象の関数は付録Aのうち、確率や点数を返すもの（`bonds.readiness`、`love.score`/`ask_w`、`wardrobe.accept`、`appoint._maybe_invite` の rate、`presence.live` の rate、`moneytalk.gamble_aversion`、`clean.fussy`、`cookby.offer_weight` など）が候補。状態を固定する条件の選び方で結果が変わるので、条件は道具の出力に明記する。
3. **全体の平均を変えない確認**: 個人のくじを足すときは、28性格×多数 id の平均が、移す前の平均とほぼ同じであることを同じ道具で確かめる（REMAINING 段2の「偏りを作らない」）。
4. 静的に読めないもの: 履歴で育つ値（attach/regard/waves/恋心）が長期でどれだけ性格の初期値を上書きするか、発生率の違いが実際の頻度にどう出るか（相手の予定・在席などの条件が重なるため）は、式だけでは分からない。そこは数える道具（`check_waves` のような時間平均）か、実機の記録で見るしかない。

##### 付録A. traits を読む箇所の全件（関数ごと）

255式・182関数・60ファイル。式の形は、その行を含む文の抜粋（長いものは切り詰めた）。関数の説明は docstring の1行目。親 dict と子の両方を読む式は traits の欄に両方書いた。

| ファイル:行 | 関数 | traits | 式の形（その行を含む文の抜粋） |
|---|---|---|---|
| core/aim.py:281 | `ask`（「何時までいられる？」: 時刻で言う / ぼかす / 決めてない (性格の punctual しだい).） | punctual | `pun = float(app.traits(char).get("punctual", 0.75))` |
| core/aim.py:250 | `drift`（会っている間 (tick): 30 分ごとに, 楽しければ少し延び, 疲れ・眠い・機嫌が悪ければ早まる. 言い直したら記録を返す.） | punctual | `if told and abs(new - float(told)) >= 30 * 60 and random.random() < float(app.traits(char).get("punctual", 0.75)): key = self.key(r, kind, "aim.later" if new > float(told) else "aim.earlier") a["told"] = new e = app.note_entry(char, st, now, "_aim_change", "帰る時刻", "🕰", self.line(char, key, clock(round_to(new, 900))))` |
| core/ambience.py:221 | `fight`（言い返されて言い争いになるか (なれば言い争いを始める).） | grudge | `if random.random() < min(0.8, base * float(self.app.traits(char).get("grudge", 1))): self.app.quarrel.start(char, st, now, self.TOPIC, her_fault=False) return True` |
| core/ambience.py:170 | `tick` | approach | `ws = {"say": 1.0 * float(app.traits(char).get("approach", 1)) if d.get("say") else 0.0, "self": 0.0 if guest or not d.get("self") else 1.2 * app.moneytalk.manage(char, st), "endure": 0.8 if d.get("endure") else 0.0}` |
| core/appoint.py:1614 | `_her_late_tell`（相手が遅れる (10 分以上) とき, 連絡してくるか (一度だけ決める). 時間にきっちりな性格ほど・献身的なほど・仲がいいほど連絡してくる.） | punctual | `punct = float(self.app.traits(char).get("punctual", 0.75))` |
| core/appoint.py:1637 | `_her_notes`（相手の側の短い知らせ (A41): 早く着いて「着いちゃった」/ 遅れていて, 着く直前に「もうすぐ着く」. どちらも一度だけ, ときどき.） | punctual | `punct = float(app.traits(char).get("punctual", 0.75))` |
| core/appoint.py:901 | `_maybe_invite`（離れている連絡先の相手が, ときどき誘ってくる (仲・寂しさ・性格しだい. 仲が浅いうちは誘わない).） | approach | `rate = 0.02 * max(0.1, (p.get("affection", 50) - 35) / 30.0 + (p.get("loneliness", 30) - 40) / 80.0) \ * float(app.traits(char).get("approach", 1)) * self.mood_factor(p) \ * app.regard.invite_factor(char, st) * app.circle.invite_f(char, st) * (TIGHT_INVITE if app.purse.tight(char, st) else 1.0) \ * app.waves.invite_fac` |
| core/appoint.py:1057 | `_maybe_now`（いまから会わない？ (急な誘い): 相手がいま手すきで, 退屈・寂しい・機嫌がいいと. 待ち合わせは少し先 (NOW_LEAD 分).） | approach | `rate = NOW_RATE * want * float(app.traits(char).get("approach", 1)) * self.mood_factor(p) * app.regard.invite_factor(char, st) * app.circle.invite_f(char, st) * (TIGHT_INVITE if app.purse.tight(char, st) else 1.0) * app.waves.invite_factor(char, st)` |
| core/appoint.py:404 | `_now_reply`（「今から家に行っていい？」への返事. 読んだときの相手の都合 (留守・寝ていた・手が離せない・体調)・時間帯・機嫌・仲・） | caution | `pa = 0.45 + (p.get("affection", 50) - 50) / 100.0 + (p.get("trust", 50) - 50) / 150.0 \ + (p.get("mood", 50) - 50) / 120.0 + float(app.traits(char).get("caution", 0)) / 40.0 \ + app.athome.drop_bonus(cid, st, now) - (0.25 if ph == "night" else 0.0) - (0.2 if scene["busy"] else 0.0) \ - 0.15 * len(asks)` |
| core/appoint.py:985 | `_pick_home`（相手の家に呼ぶか, あなたの家に行きたいか: 慣れているほど自分の家に呼びやすい. あとは性格 (人懐っこい人ほど行きたがる).） | approach | `go = float(self.app.traits(self.app.chars[cid]).get("approach", 1))` |
| core/appoint.py:567, 574 | `_plan`（相手の側の, 当日のこと (約束したときに決まる. 画面には出さない). 体調不良のキャンセルは当日の健康で決める.） | chrono, punctual | `punctual = float(self.app.traits(char).get("punctual", 0.75)) - 0.15 * low ／ night = float(self.app.traits(char).get("chrono", 0))` |
| core/appoint.py:620 | `_tell`（相手からの連絡 (遅れる・取りやめ・変えたい・着いた): 電話にすることもある (出なければメッセージで届く. core/ring.py).） | approach | `p = TELL_PHONE * float(app.traits(char).get("approach", 1.0)) * (1.3 if app.phonetalk.close_rel(char, st) else 1.0)` |
| core/appoint.py:1283 | `change_score`（変更・取りやめの受け取りにくさ (0 前後ならすんなり. 大きいほど悪く取られる) と, いちばん効いた理由 (late / again / "").） | punctual | `punct = (float(app.traits(char).get("punctual", 0.75)) - 0.75) * 0.8` |
| core/appoint.py:543, 544 | `counter_chance`（断るときに, 別の日時 (・行き先) を返してくれるか. 予定が合わないだけなら返しやすく, 気が乗らないだけなら返しにくい.） | approach, caution | `f = (0.3 if busy else 0.12) + (p.get("affection", 50) - 50) / (100.0 if busy else 150.0) \ + 0.1 * self.app.attach.factor(char, self.app.state(char["id"]), "devotion") \ + (p.get("mood", 50) - 50) / (200.0 if busy else 250.0) + 0.15 * (float(tr.get("approach", 1)) - 1) \ - float(tr.get("caution", 0)) / 60.0` |
| core/appoint.py:1551 | `late_reply`（遅れると伝えたことへの返事 (メッセージは読んだとき・電話はその場). (セリフの場面, 効果, 置き換え) を返す.） | punctual | `punct = (float(app.traits(char).get("punctual", 0.75)) - 0.75) * 0.8` |
| core/appoint.py:499 | `reply`（誘いへの返事 (時間差で届いたとき). (セリフの場面, 効果, 置き換え) を返す.） | caution | `pa = 0.35 + (p.get("affection", 50) - 50) / 80.0 + (p.get("mood", 50) - 50) / 150.0 \ - float(app.traits(char).get("caution", 0)) / 50.0 + (0.1 if app.bonds.stage(char["id"]) == "visit" else 0.0) \ + (0.3 if promised else 0.0) - (0.3 if ctx.get("too_often") else 0.0) \ + 0.2 * app.attach.factor(char, st, "devotion") + ` |
| core/askhelp.py:70, 71 | `accept_chance`（頼まれて受ける見込み.） | carer, caution | `c = 0.15 + (p.get("affection", 50) - 50) / 100.0 + (p.get("trust", 50) - 50) / 160.0 + 0.3 * float(tr.get("carer", 0.3)) \ + 0.15 * max(0.0, app.attach.factor(char, st, "devotion")) + float(tr.get("caution", 0)) / 50.0 \ + (0.1 if app.bonds.stage(char["id"]) == "visit" else 0.0) - 0.25 * self.greed(char, st) * (1 - clo` |
| core/askhelp.py:57 | `greed`（その場の強欲度 (0〜1): 性格 + 懐具合 − 近さ − 献身度.） | greed | `g = float(app.traits(char).get("greed", 0.2))` |
| core/askhelp.py:351 | `offer_chance`（あなたからお礼のお金を渡したとき, 受け取る見込み.） | money | `c = 0.25 + 0.8 * self.greed(char, st) - 0.6 * close + float(self.app.traits(char).get("money", 0)) / 40.0` |
| core/askhelp.py:81 | `outcome_chances`（終わったあとの出方の見込み: (お金を求める, 今度おごって). 残りは何も求めない.） | greed | `g0 = float(self.app.traits(char).get("greed", 0.2))` |
| core/askhelp.py:127 | `reply`（頼みへの返事 (時間差). (セリフの場面, 効果, 置き換え).） | carer | `if alt and random.random() < 0.5 + 0.3 * float(app.traits(char).get("carer", 0.3)): x.update(t=alt, status="offered", made=now, by="her", rounds=int(x.get("rounds", 0)) + 1) app.appoint.save() return "help_counter", {}, dict(extra, when=fmt_when(alt, now))` |
| core/askhelp.py:202 | `start` | carer | `if hp["h"] >= 1.5 and random.random() < visit_mod.ASK_P[0] + visit_mod.ASK_P[1] * float(app.traits(char).get("carer", 0.3)): hp["run"]["ask_at"] = now + random.uniform(50, 100) * 60 # 相手から休憩しようと言う時刻` |
| core/asktalk.py:177 | `daily`（日締め: 苦しくなくなった相手は, 律儀さしだいで自分から返す (貸して 3 日あとから. 全部 / 半分).） | caution | `f = 0.25 + float(app.traits(char).get("caution", 0)) / 40.0 + (p.get("trust", 50) - 50) / 200.0` |
| core/attach.py:47, 47, 48, 48, 50 | `baseline`（初めの値: 性格の傾向と今の関係から. 揺らぎはキャラごとに決まった分だけ (起動し直しても同じ).） | absence, approach, carer, rate, rate.loneliness | `dep = 40 + 25 * (float(tr.get("approach", 1)) - 1) + 20 * (float(tr.get("absence", 1)) - 1) \ + 12 * (float((tr.get("rate") or {}).get("loneliness", 1)) - 1) + 0.2 * (aff - 50) \ + {"visit": 3, "live": 8}.get(stage, 0) + rnd.uniform(-6, 6) ／ dev = 45 + 30 * (float(tr.get("carer", 0.3)) - 0.3) + 0.25 * (trust - 50) + 0.15 * (aff - 50) + rnd.uniform(-6, 6)` |
| core/attach.py:57, 57, 58 | `speed`（動きやすさ (性格しだい): 依存度は寂しがり・話しかけてくる人ほど, 献身度は世話焼きほど動きやすい.） | absence, approach, carer | `return max(0.6, min(1.6, (float(tr.get("approach", 1)) + float(tr.get("absence", 1))) / 2.0)) ／ return max(0.7, min(1.4, 0.8 + float(tr.get("carer", 0.3))))` |
| core/bind.py:172 | `comply`（「行かないでほしい」に応じる見込み (0.02〜0.9).） | caution | `c = 0.35 + 0.2 * dev + 0.12 * dep + 0.01 * float(app.traits(char).get("caution", 0)) + 0.004 * (aff - 50)` |
| core/bind.py:134 | `step`（circle.step から: 言うかどうかを決める時が来た予定に, 一度だけくじ.） | approach | `pr = (SAY_P + 0.2 * a.factor(char, st, "dependence") + 0.12 * a.factor(char, st, "devotion") + 0.1 * (float(app.traits(char).get("approach", 1)) - 1)) * SAY_KIND.get(p["kind"], 1.0)` |
| core/bonds.py:714 | `exchange_chance`（知り合いと偶然会って話したとき, 連絡先を交換する確率 (0.05〜0.85).） | caution | `score = 0.6 * (p.get("mood", 50) - 50) + 0.3 * (p.get("affection", 40) - 40) \ + 0.4 * (self.app.life.skill("talk") - 30) + 1.5 * self.trait(char, "caution")` |
| core/bonds.py:724 | `gift_feel`（贈り物・お金を素直に喜べるか (目安 0〜100). 仲の浅さ・最近の贈り物の多さ・機嫌・性格しだい.） | money | `f += self.trait(char, "money") - (15 if self.stage(char["id"]) in ("known", "contact") else 0)` |
| core/bonds.py:487 | `jealousy`（嫉妬の強さ: 性格 × 依存度 (依存しているほど強い).） | jealousy | `return float(self.app.traits(char).get("jealousy", 1)) * (1 + 0.5 * self.app.attach.factor(char, st, "dependence"))` |
| core/bonds.py:705 | `readiness`（段階の提案を受ける気持ち (目安 0〜100). 数値だけでなく, 最近の交流・ご無沙汰・性格・その日の気分で揺れる.） | caution | `return round(50 + (p.get("affection", 40) - 60) + 0.8 * (p.get("trust", 40) - 50) + 4 * (self.freq(st, now) - 4) - 5 * max(0.0, self.gap_days(st, now) - 3) + self.trait(char, "caution") + self.app.regard.ready_shift(char, st) + self.app.circle.ready_shift(char, st) + random.uniform(-20, 20), 1) # 思われていると感じるほど (core/reg` |
| core/bonds.py:615 | `realize`（交流で動く好感度・信頼を, 現実的にする. (直した効果, 添えるナレーション or None) を返す.） | gift | `gift_f = self.trait(char, "gift", 1.0) if gift else 1.0` |
| core/bonds.py:922 | `seen_msg`（あなたが other にメッセージを送った・電話をかけた: そばにいる人 (自覚あり) に見られるくじ. 見られたら気づく.） | jealousy | `nosy = max(0.3, min(1.5, 0.8 + 0.8 * (float(self.app.traits(ch).get("jealousy", 1.0)) - 1.0)))` |
| core/bonds.py:683 | `tolerance`（我慢できる連絡の多さ: 性格 (甘えたがりほど平気)・間柄・好感度と信頼 (好かれていれば多くても平気. 嫌われていると敏感)） | approach | `base = 2 + 2 * float(self.app.traits(char).get("approach", 1)) \ + {"known": 0, "contact": 0, "visit": 2, "live": 4}.get(self.stage(cid), 0) \ + (self.app.love.add(cid, love_mod.TOL_BONUS) if getattr(self.app, "love", None) else 0.0) # 付き合っている (A82)` |
| core/care.py:106, 106 | `call_chance` | approach, modesty | `who = min(2.0, float(tr.get("approach", 1)) ** (2.5 if lv == 1 else 1.0)) * max(0.3, 1 - 0.05 * max(0, float(tr.get("modesty", 0))))` |
| core/care.py:93, 93, 93, 93 | `frail`（体の弱さ: 崩しやすさ (性格の hurt.health) と治りの速さ (drift_speed.health).） | drift_speed, drift_speed.health, hurt, hurt.health | `return float((tr.get("hurt") or {}).get("health", 1)), float((tr.get("drift_speed") or {}).get("health", 1))` |
| core/chat.py:711, 711, 712, 714 | `consult_reply`（相談の中身しだいの返事: 性格に合う中身ほど頼りになる返事 (世話焼きなら体調・暮らし, 貯める人ならお金 など).） | carer, jealousy, neat, savings | `carer, neat = float(tr.get("carer", 0.3)), (float(tr.get("neat", 0)) + 10) / 20.0 ／ fit = {"health": carer, "house": max(carer, neat), "money": min(1.0, float(tr.get("savings", 1.0)) / 1.6), "people": 0.5, "future": 0.45 + (p.get("trust", 50) - 50) / 200.0}.get(tp, 0.45) ／ if tp == "people" and float(tr.get("jealousy", 1.0)) >= 1.2 and p.get("affection", 0) >= 50 and random.random() < 0.5: return "consult_jealous", {…` |
| core/chores.py:71, 71 | `_fd` | carer, neat | `return self.app.attach.factor(char, st, "devotion"), float(tr.get("neat", 0)), float(tr.get("carer", 0.3))` |
| core/chores.py:256 | `respond` | grudge | `back = random.random() < max(0.05, min(0.85, 0.35 - 0.35 * fv + (50 - p.get("mood", 50)) / 100.0 + 0.2 * float(app.traits(char).get("grudge", 1)) - 0.2))` |
| core/circle.py:846 | `_daily3`（日締め: 会わない人の親しさ・和解・疎遠で抜ける・新しい人・言い寄る人が諦める / 現れる・今日の出来事の時刻.） | approach | `approach = max(0.5, min(1.5, float(self.app.traits(char).get("approach", 1))))` |
| core/circle.py:1101 | `_daily4`（日締め (段 4): 好意の芽生え・付き合っている人との仲 (別れる / 打ち明ける)・冷え切った同居.） | approach | `approach = max(0.5, min(1.5, float(self.app.traits(char).get("approach", 1))))` |
| core/circle.py:242 | `_extra_people`（元恋人・言い寄る人 (いたりいなかったり. 決まった形のくじ circle3:<cid>).） | approach | `approach = float(self.app.traits(char).get("approach", 1))` |
| core/circle.py:1027 | `_lean_out`（ほかの人に気持ちが向きうる度合い (0〜1.4). あなたが好きなほど下がり, 自覚ありなら条件がそろわないとほぼ 0.） | caution | `caution = float(self.app.traits(char).get("caution", 0))` |
| core/circle.py:273 | `_make_people` | approach | `approach = float(self.app.traits(char).get("approach", 1))` |
| core/circle.py:1238 | `confront`（会って問い詰めた: sorry (謝って, その人と別れる) / defiant (開き直る. 隠さなくなる) / leave (あなたと終わりにする).） | modesty | `defiant = max(0.05, min(0.4, 0.15 + 0.2 * q - 0.1 * s - float(self.app.traits(char).get("modesty", 0)) / 40.0))` |
| core/circle.py:590 | `in_share`（予定にいる見込みの, 起きている時間に対する割合 (連絡の正規化に使う).） | approach | `per_day = WEEK_RATE / 7.0 * max(0.5, min(1.6, float(self.app.traits(char).get("approach", 1))))` |
| core/circle.py:414 | `rate`（その日に予定ができる見込み. 週の見込み (WEEK_RATE × 性格 × 時期) を, その週の休み / 仕事の日の重みで割り振る） | approach | `approach = max(0.5, min(1.6, float(tr.get("approach", 1))))` |
| core/clean.py:46 | `fussy`（不潔耐性の裏返し (0〜1. 高いほど汚れが気になる).） | neat | `return max(0.0, min(1.0, (float(app.traits(char).get("neat", 0)) + 8.0) / 16.0))` |
| core/clean.py:160 | `say_smell` | approach | `blunt = close or float(app.traits(char).get("approach", 0.5)) >= 0.6` |
| core/cookby.py:252 | `_cooked`（作った: 出来ばえ (相手の腕で) と, 相手が食べたときの値の動き. (q, fail, level, 相手の効き目).） | pride | `mood = {"good": 3.0, "ok": 1.0, "bad": -2.0 - 3.0 * float(app.traits(char).get("pride", 0.0))}[level]` |
| core/cookby.py:350 | `_p_duty` | carer | `return max(0.05, min(0.95, 0.5 + 0.3 * fv + 0.15 * float(app.traits(char).get("carer", 0.4)) + (float(pm.get("mood", 60)) - 50) / 150.0 - (0.25 if float(pm.get("energy", 60)) < 25 else 0.0) - 0.6 * float(st.get("slack", 0))))` |
| core/cookby.py:67, 67 | `base_skill`（相手の料理の腕の初期値 (0〜100. 毎回同じ): 世話焼き・きれい好き・年齢 + 大きな個体差.） | carer, neat | `x = 18 + 28 * float(tr.get("carer", 0.4)) + 1.2 * float(tr.get("neat", 0)) + max(-4.0, min(18.0, (age - 20) * 0.7)) \ + r.gauss(0.0, 14.0)` |
| core/cookby.py:284 | `nibble`（同居相手が, あなたの留守の食事どき (家での朝・昼・夕ごはん) に, 家の作り置きを食べることがある (S77).） | modesty | `modest = max(0.3, 1.0 - 0.05 * max(0.0, float(app.traits(char).get("modesty", 0))))` |
| core/cookby.py:119 | `offer_weight`（申し出の重み: 世話焼き・献身的なほど. 分担で相手が夕飯の担当なら, よく気にかける.） | carer | `return max(0.1, 0.3 + 1.2 * float(self.app.traits(char).get("carer", 0.4)) + 0.6 * max(0.0, fv) + (0.8 if self.share(st) == "her" else 0.0))` |
| core/cookby.py:159 | `p_accept` | carer | `carer = float(app.traits(char).get("carer", 0.4))` |
| core/dine.py:260, 260 | `_seated`（席に着いた: 待たされた相手の機嫌・相手の注文. 注文の段へ.） | hurt, hurt.mood | `hurt = float((app.traits(char).get("hurt") or {}).get("mood", 1.0))` |
| core/earn.py:482 | `favor_done`（手伝いを終えた (stay: 相手の家にまだいる. 戻ったのではない): 終わっていれば, お礼 (お金をもらえることも, もらえないことも. 仲しだい). (お礼の額, 文).） | repay | `repay = float(app.traits(char).get("repay", 1.0))` |
| core/engine.py:1304, 1304, 1304 | `_step` | drift, drift_speed, rate | `t_rate, t_drift, t_speed = tr.get("rate") or {}, tr.get("drift") or {}, tr.get("drift_speed") or {}` |
| core/engine.py:3353 | `_still_on_phone`（相手がまだスマホを見ている間に送ったら, すぐ返ってくることがある. 必ずではない (機嫌・好感度・続いた回数・） | approach | `pq *= (0.5 if ctx.get("too_often") else 1) * min(1.3, max(0.5, float(self.traits(char).get("approach", 1))))` |
| core/engine.py:5015 | `cheat_view`（設定の「詳しい状態を見る (チート)」: ふだん画面に出さない値も, いまの判定に使う形のまま返す.） | drift | `target = float(dr.get("target", v)) + float((tr.get("drift") or {}).get( p["id"], self.lonely_base(tr) if p["id"] == "loneliness" else 0)) + sum( float(m.get("add", 0)) for m in dr.get("mods") or [] if cond.check(m.get("when", ""), ctx)) + (self.waves.mood_shift(char, st) if p["id"] == "mood" else 0)` |
| core/engine.py:4033 | `drop_in`（外出の行き先として, 約束なしに相手 (家に行ける仲) の家を訪ねる. 在宅か (本人の予定)・出てくるか・迎えてくれるか） | caution | `pw = 0.35 + (p.get("affection", 50) - 50) / 100.0 + (p.get("trust", 50) - 50) / 150.0 \ + (p.get("mood", 50) - 50) / 150.0 + float(self.traits(char).get("caution", 0)) / 40.0 \ - (0.3 if ph in ("night", "midnight", "dawn") else 0.0) - (0.2 if scene["busy"] else 0.0) \ + self.athome.drop_bonus(cid, st, now) # 家に上がる慣れ (一` |
| core/engine.py:1277, 1277 | `lonely_base`（性格による, 一人でいて落ち着く寂しさの上下 (寂しがり +・一人が平気 −). 性格の寂しくなりやすさ (rate.loneliness) から.） | rate, rate.loneliness | `return (float((tr.get("rate") or {}).get("loneliness", 1)) - 1) * cls.LONELY_BASE_K` |
| core/engine.py:4696 | `noticed_tired`（疲れているときにあなたから帰ろうと言った: 気づいてもらえたと受け取るか (性格と仲しだい. 確実ではない).） | approach | `pr = 0.25 + (p.get("affection", 50) - 50) / 100.0 + 0.2 * self.attach.factor(char, st, "devotion") \ + 0.1 * (float(self.traits(char).get("approach", 1.0)) - 1.0)` |
| core/engine.py:4787, 4801 | `outing_move`（一緒にお出かけしている先から, そのまま一緒に次の場所へ (帯同したまま場所を変える). 相手が応じるかは, 疲れ・時間・） | approach, punctual | `fussy = 0.5 + float(self.traits(char).get("punctual", 0.7)) ／ pr = 0.5 + close + (p.get("mood", 50) - 50) / 100.0 + (p.get("affection", 50) - 50) / 150.0 \ + 0.1 * self.attach.factor(char, st, "dependence") + 0.08 * self.attach.factor(char, st, "devotion") \ + 0.15 * (float(self.traits(char).get("approach", 1.0)) - 1.0) - (0.2 if p.get("energy", 60) < 35 else 0)` |
| core/engine.py:3337 | `picked_up_phone`（相手があなたにメッセージを送った・返した直後は, しばらくスマホを見ている (すぐの返信の手がかり).） | approach | `st["phone_until"] = now + random.uniform(2, 10) * 60 * min(1.5, max(0.5, float(self.traits(char).get("approach", 1)))) \ * (1.0 if lv is None else 0.5 + lv)` |
| core/engine.py:1701, 1701, 1701, 1701 | `stress_k`（ストレスのたまりやすさ (1 がふつう. 大きいほど速くたまり, 遅く抜ける. A61).） | hurt, hurt.stress, rate, rate.stress | `k = float((tr.get("hurt") or {}).get("stress", 1)) * float((tr.get("rate") or {}).get("stress", 1))` |
| core/engine.py:1687, 1687 | `trait_effects`（性格による効き目の違い: うれしい方向は gain, つらい方向は hurt の倍率をかける.） | gain, hurt | `gain, hurt = tr.get("gain") or {}, tr.get("hurt") or {}` |
| core/facetalk.py:430 | `_nap`（うたた寝: 少しあとに起きて一言 (うれしい・照れる・気まずい. 性格と仲で. 掛けてあげたら, うれしい寄り).） | modesty | `if float(self.app.traits(char).get("modesty", 0)) > 3 and mood == "glad": mood = "shy"` |
| core/facetalk.py:409 | `_silent`（上の空: 機嫌が下がり, 謝れる心当たりになる. 相手が自分の話をしている最中ほど重い (目の前なので, 電話より少し重め).） | absence | `w *= max(0.5, float(app.traits(char).get("absence", 1.0))) * (1 + 0.3 * max(0.0, app.attach.factor(char, st, "dependence")))` |
| core/forfeit.py:489, 491 | `_renege_chance` | greed, repay | `c = 0.04 + 0.3 * (1 - float(tr.get("repay", 0.6))) - (st["params"].get("trust", 50) - 50) / 400.0 ／ c += 0.15 * float(tr.get("greed", 0.2))` |
| core/forfeit.py:339, 340, 369, 369 | `pick`（おまかせ: 相手が罰と中身を決めて b に入れる. 決めたときのセリフを返す (罰なしにしたときも).） | carer, greed, modesty, neat | `greed = float(tr.get("greed", 0.2)) ／ modesty = float(tr.get("modesty", 0)) ／ tilt += max(0.0, float(tr.get("neat", 0))) / 5.0 + float(tr.get("carer", 0))` |
| core/forfeit.py:308 | `readiness`（乗り気の度合い (0〜1.2): 好感度・信頼・機嫌・間柄・慎重さ・その日に何度持ちかけられたか.） | caution | `r = 0.5 + (p.get("affection", 50) - 50) / 100.0 + (p.get("trust", 50) - 50) / 200.0 + (p.get("mood", 50) - 50) / 200.0 \ + {"visit": 0.1, "live": 0.2}.get(app.bonds.stage(char["id"]), 0.0) - float(app.traits(char).get("caution", 0)) / 50.0` |
| core/forfeit.py:824 | `tick`（約束になった罰の行方 (果たした・催促・期限) と, 相手の券. 何か変わったら True.） | grudge | `gr = float(app.traits(char).get("grudge", 1.0))` |
| core/forfeit.py:292 | `weight`（組み合わせの重さ (0〜1.6). 罰の重さの合計 (重いもの 1 つ + 残りの半分)・お金の額・一発勝負.） | modesty | `w += float(self.app.traits(char).get("modesty", 0)) / 40.0 # 恥ずかしがるほど重い` |
| core/games.py:896, 1113, 1296 | `ai` | caution | `caution = float(self.app.traits(char).get("caution", 0))` |
| core/games.py:1658 | `nm_strength`（推理の冴え (0〜1): 性格の traits.reason (控えめ) × 体力・眠気・機嫌.） | reason | `s = 0.75 * float(self.app.traits(char).get("reason", 1.0)) - max(0.0, p.get("sleepiness", 0) - 40) / 150.0 \ - max(0.0, 40 - p.get("energy", 70)) / 150.0 - (0.1 if p.get("mood", 50) < 30 else 0.0)` |
| core/games.py:2451 | `poker_face`（顔に出る (<1) ↔ ポーカーフェイス (>1). 性格の traits.poker (控えめ. 無ければ 1).） | poker | `return float(self.app.traits(char).get("poker", 1.0))` |
| core/hima.py:48 | `judge`（(結果, 判定の値). その日の回数を数える (結果を出したら 1 回).） | approach | `score = 0.25 * (p.get("mood", 50) - 50) + 14 * (float(tr.get("approach", 1.0)) - 1.0) \ + (15 * (lv - 0.5) if lv is not None else 0) + 0.15 * (sk - 30) \ + 0.1 * max(0.0, p.get("boredom", 0) - 40) + 0.08 * max(0.0, p.get("loneliness", 0) - 40) \ - (10 if p.get("energy", 60) < 25 else 0) - (8 if p.get("sleepiness", 0) >` |
| core/hima.py:91 | `settle`（結果のあとの始末: ノリ・好みが口に出るか. 口にした一言 (文. {fp} は置き換え済み) を返す. 言わなければ None.） | approach | `pr = 0.25 + (p.get("trust", 50) - 50) / 200.0 + (p.get("mood", 50) - 50) / 250.0 \ + 0.15 * (float(app.traits(char).get("approach", 1.0)) - 1.0)` |
| core/home.py:277, 277 | `_attitude`（散らかっているのを見たときの受け止め方: mind (気にする) / ok (気にしない) / help (片付けを手伝い出す).） | carer, neat | `neat, carer = float(tr.get("neat", 0)), float(tr.get("carer", 0.2))` |
| core/home.py:457 | `_wait_mood`（待たせた分の機嫌. 黙って出ていた (untold) なら, 待たせた時間が最初から響く.） | absence | `k = float(self.app.traits(char).get("absence", 1.0))` |
| core/home.py:535 | `live_check`（同居相手が, 日々の家の様子に反応する (一日に一度ほど, 気づいたときだけ). (セリフ or None, 効果) を返す.） | neat | `neat = float(app.traits(char).get("neat", 0))` |
| core/home.py:561 | `notice_chores`（一人で家事をした: 同居相手が気づけば機嫌が上がる (気づくかどうかは偶然). 添える説明 or "".） | neat | `neat = float(app.traits(char).get("neat", 0))` |
| core/home.py:289 | `on_guest`（家に招いた相手が, 家の様子に反応する. (セリフ or None, 効果) を返す.） | neat | `neat = float(app.traits(char).get("neat", 0))` |
| core/home.py:338 | `out_odds`（ひと言に対する答えの見込み {ok, no, leave} (足して 1). w: 招いている相手の with (同居相手なら None).） | absence | `k = float(self.app.traits(char).get("absence", 1.0))` |
| core/home.py:440 | `untold_lonely`（声をかけずに一人のことを始めた相手の, いま (t) の寂しさの増え (1 時間あたり). 無ければ 0.） | absence | `k = float(app.traits(char).get("absence", 1.0))` |
| core/intimacy.py:435 | `ask_pref`（「どういうのが好き？」: 答えるか (気分・性格・状態・関係. 場面の中のほうが答えやすい) と, 答えたなら知ったタグ 1 つ.） | modesty | `m = float(self.app.traits(char).get("modesty", 0) or 0)` |
| core/intimacy.py:699 | `feel` | modesty | `m = float(self.app.traits(char).get("modesty", 0) or 0)` |
| core/intimacy.py:1036 | `press`（断られた直後の「それでも頼む」: 相手がもう一度決める. gave_in (渋々受ける) / no.） | carer | `pr = float(P.get("base", 0.15)) + float(P.get("per_point", 0.02)) * near \ + float(P.get("carer", 0.15)) * float(self.app.traits(char).get("carer", 0.3) or 0) \ + float(P.get("want", 0.1)) * (r["want"] - 50) / 50.0 + (float(P.get("lover", 0.1)) if self.app.love.lover(char["id"]) else 0.0) \ - float(P.get("pushed", 0.1)` |
| core/intimacy.py:1054 | `push_no`（迫って折れなかった: 行為は進まない. 相手の値が大きく動く (重さは連続値, どうなるかは確率).） | grudge | `s = 1.0 + (N.get("angry", 0.8) if rf.get("kind") == "angry" else 0) + (N.get("wall", 1.0) if rf.get("wall") else 0) \ + N.get("per_pushed", 0.6) * len(pushed) + N.get("grudge", 1.0) * (float(tr.get("grudge", 1) or 1) - 1) \ + (N.get("not_close", 0.5) if app.bonds.stage(cid) in ("known", "contact") else 0) \ + (N.get("l` |
| core/intimacy.py:619 | `score`（誘いを受ける気持ちの点と要る点・壁. wardrobe.accept と同じ形の点に, 欲求・高まり・戻り・体・雰囲気・付き合う前 などを足し引き.） | modesty | `m = float(app.traits(char).get("modesty", 0) or 0)` |
| core/intimacy.py:1099 | `spread`（迫った噂 (段 4): 相手が, 知っている人 (登録しているキャラ) に話すことがある. 話すかは仲のよさ・人付き合い (approach)・） | approach | `talk = max(0.3, float(app.traits(char).get("approach", 1) or 1))` |
| core/intimacy.py:332, 333, 334 | `tagset`（その人の倒錯のタグの好き / NG (毎回同じ. セーブに持たない). {tag: "like" \| "ng" \| "none"}.） | carer, modesty, play | `m = float(tr.get("modesty", 0) or 0) ／ play = float(tr.get("play", 0) or 0) ／ carer = float(tr.get("carer", 0.3) or 0)` |
| core/intimacy.py:287, 288, 289, 290, 291, 292 | `vals` | approach, carer, caution, modesty, play, pride | `m = float(tr.get("modesty", 0) or 0) ／ cau = float(tr.get("caution", 0) or 0) ／ play = float(tr.get("play", 0) or 0) ／ pride = float(tr.get("pride", 0) or 0) ／ carer = float(tr.get("carer", 0.3) or 0) ／ appr = float(tr.get("approach", 1) or 1)` |
| core/intimacy.py:1235, 1235 | `you_declined`（相手の誘いをあなたが断った: 相手の値が動き, 頼み込むことがある. (記録, None) を返す (presence.answer の形).） | grudge, pride | `angry = final and (float(tr.get("pride", 0) or 0) + float(tr.get("grudge", 1) or 1) - 1) * bother > 0.5` |
| core/life.py:324 | `her_start_money`（相手の最初の所持金: 10 万円 × 性格の貯金の傾向 (traits.savings. お嬢様は多め, 楽天家・甘えん坊は少なめ) を） | savings | `mult = float(self.app.traits(char).get("savings", 1.0))` |
| core/life.py:537 | `lend_chance`（お金を貸してくれる確率 (0〜0.9). 間柄・好感度・信頼・性格 (慎重さ)・最近も貸したか・相手の懐具合しだい.） | caution | `f = 0.2 + (p.get("affection", 40) - 50) / 100.0 + (p.get("trust", 40) - 50) / 120.0 \ + {"contact": 0.0, "visit": 0.15, "live": 0.25}.get(self.app.bonds.stage(char["id"]), -1) - 0.15 * recent \ - float(self.app.traits(char).get("caution", 0)) / 50.0 - (0.2 if hm < amount * 2 else 0.0) - (0.2 if owed else 0.0)` |
| core/life.py:626 | `money_concern`（日付が変わったとき: 事情を知っている相手は, 返済が遅いと気にする (猶予 loan_grace_days を過ぎてから, ときどき).） | caution | `pd = 0.3 + float(app.traits(char).get("caution", 0)) / 30.0 - (p.get("affection", 50) - 50) / 100.0 \ - (p.get("trust", 50) - 50) / 120.0 + over / 60.0` |
| core/lifetype.py:220 | `decide`（その人の life を決める (同じ seed・同じ人なら同じ結果). traits: 性格の傾向 (chrono を見る).） | chrono | `chrono = _r5(float((traits or {}).get("chrono", 0)) * 60 + rnd.uniform(-30, 30))` |
| core/love.py:368, 369 | `ask_w`（言い出しやすさ (働きかけの重みの倍率. 0.15〜2.5): 性格の approach・caution・依存度・見立ての確かさ.） | approach, caution | `f = float(tr.get("approach", 1.0)) * (1 + 0.5 * self.app.attach.factor(char, st, "dependence")) \ * (0.6 + 0.8 * sure) * (1 + float(tr.get("caution", 0)) / 40.0)` |
| core/love.py:351 | `live_tau`（付き合いの短さが薄れていく速さ (日). 大胆な性格 (caution +)・依存度が高いほど短い (おおよそ 50〜330 日).） | caution | `cau = float(self.app.traits(char).get("caution", 0))` |
| core/love.py:283 | `score` | caution | `s = 50 + 1.1 * (self.r(char, st) - 48) + 0.35 * (p.get("affection", 40) - 65) + 0.4 * (p.get("trust", 40) - 50) \ + self.app.regard.ready_shift(char, st) + self.app.circle.ready_shift(char, st) \ + float(self.app.traits(char).get("caution", 0)) + STAGE_SHIFT.get(self.app.bonds.stage(cid), 0.0) \ - NO_STEP * len(self._r` |
| core/love.py:161, 163, 163 | `speed`（恋心の動きやすさ (性格): traits の romance_speed. 無ければ approach (話しかけてくる人ほど) と caution (慎重さ) から.） | approach, caution, romance_speed | `if "romance_speed" in tr: return max(0.4, min(1.8, float(tr["romance_speed"]))) ／ return max(0.5, min(1.5, 0.75 + 0.25 * float(tr.get("approach", 1.0)) - float(tr.get("caution", 0)) / 80.0))` |
| core/manners.py:59 | `grudge`（根に持つ (>1) ↔ さっぱり (<1). 控えめに効かせる.） | grudge | `return float(self.app.traits(char).get("grudge", 1.0))` |
| core/manners.py:398 | `reply`（chat.reply から: この種類の返信 (場面, 効き目, 置き換え). 扱わない種類なら None.） | approach | `want = float(app.traits(char).get("approach", 1)) # 話したがりほど「スタンプだけ？」と思う` |
| core/manners.py:575, 575 | `settle`（「態度で」の理由が, 連絡を控えたことで消える. あいさつの習慣が途切れたのを気にする.） | absence, approach | `chance = 0.2 + 0.25 * (float(tr.get("approach", 1)) - 1) + 0.3 * (float(tr.get("absence", 1)) - 1) \ + (p.get("affection", 50) - 50) / 150.0` |
| core/manners.py:481 | `single_odds`（「付き合ってる人いるの？」の答え方の割合 (bad 気分を害する, vague はぐらかす. 残りが正直).） | modesty | `vague = 0.25 + 0.05 * max(0.0, float(app.traits(char).get("modesty", 0)) - 2) \ - (0.12 if app.phonetalk.close_rel(char, st) else 0.0)` |
| core/moneytalk.py:100, 100, 100, 100, 100 | `gamble_aversion`（賭け事を嫌う傾き (0〜1): 慎重 (caution が負)・貯める (savings)・きちんと (manners) ほど強く, 強欲 (greed)・遊び好き (play) ほど弱い.） | caution, greed, manners, play, savings | `z = -float(t.get("caution", 0)) / 10.0 + (float(t.get("savings", 1.0)) - 1.0) * 0.4 + float(t.get("manners", 0)) / 12.0 - (float(t.get("greed", 0.25)) - 0.25) * 3.0 - float(t.get("play", 0)) * 0.4` |
| core/moving.py:329 | `asked`（新しい家どこ？ (メッセージ・会話). (鍵, 効き目, 置き換え).） | caution | `p = 0.3 + (pr.get("trust", 50) - 50) / 150.0 + (pr.get("affection", 50) - 50) / 200.0 \ + float(app.traits(char).get("caution", 0)) / 100.0 + 0.2` |
| core/moving.py:148 | `chance`（自分の都合で引っ越す, 1 日あたりの見込み.） | caution | `k *= max(0.6, min(1.5, 1.0 - float(self.app.traits(char).get("caution", 0)) / 25.0))` |
| core/moving.py:224 | `daily`（相手の日締め (life.step): 当日を迎えた予定を進める・準備中の揺らぎ・まれに引っ越しを決める・ときどき教えてくれる.） | caution | `pp = 0.04 + (pr.get("trust", 50) - 50) / 600.0 + (pr.get("affection", 50) - 50) / 600.0 \ + float(app.traits(char).get("caution", 0)) / 300.0` |
| core/moving.py:166 | `start`（引っ越しの予定を作る. 作った予定を返す.） | caution | `days = max(lo, min(hi, days + int(float(app.traits(char).get("caution", 0)) / 3)))` |
| core/nori.py:51 | `base`（会話の始まりのノリ.） | approach | `v = 40 + 0.35 * (p.get("boredom", 30) - 30) + 0.3 * (p.get("loneliness", 30) - 30) + 0.3 * (p.get("mood", 50) - 50) \ + 0.35 * (p.get("affection", 50) - 50) + 20 * (float(app.traits(char).get("approach", 1)) - 1) \ + 8 * app.attach.factor(char, st, "dependence") - (25 if app.quarrel.active(st, now) else 0) - (12 if h >` |
| core/offline.py:776, 801 | `_messages`（離れているキャラから届いたメッセージ. 返事が遅れた受け止め方は, 性格 (absence) と信頼しだい.） | absence, approach | `rate = float(app.presence.cfg().get("approach_apart_rate_per_hour", 0.25)) * app.presence.eagerness_apart(ctx) \ * float(app.traits(char).get("approach", 1)) * avail ／ k = float(app.traits(char).get("absence", 1)) * max(0.2, 1.3 - st["params"].get("trust", 40) / 100.0)` |
| core/pairs.py:107, 108 | `week`（組で会う見込み (週あたり. 作る側の割り振りの前).） | approach | `ap = math.sqrt(max(0.5, min(1.6, float(app.traits(ca).get("approach", 1)))) * max(0.5, min(1.6, float(app.traits(cb).get("approach", 1)))))` |
| core/parting.py:138, 138 | `voice`（いたくても口に出す見込み (0〜1). 献身的なほど飲み込む.） | approach, modesty | `v = 0.35 + 0.3 * (float(tr.get("approach", 1.0)) - 1.0) - 0.02 * float(tr.get("modesty", 0)) + close \ + 0.15 * app.attach.factor(char, st, "dependence") - 0.2 * app.attach.factor(char, st, "devotion") \ + (st["params"].get("affection", 50) - 60) / 200.0` |
| core/peers.py:131 | `dodge_p` | poker | `poker = float(self.app.traits(char).get("poker", 1.0))` |
| core/phonetalk.py:1380 | `_doze_after`（寝落ちのあと: つないだままなら, 翌朝に反応 (うれしい・照れる・気まずい. 性格と仲で).） | modesty | `if float(self.app.traits(char).get("modesty", 0)) > 3 and mood == "glad": mood = "shy"` |
| core/phonetalk.py:1248 | `_finish`（通話を終える: トークの要約・相手の最後のひとこと・機嫌・見立て・お礼の心当たり・寝落ちの翌朝・またかけるね.） | punctual | `pun = float(app.traits(char).get("punctual", 0.6))` |
| core/phonetalk.py:1476, 1485 | `_near_react`（通話が終わったとき, そばにいた人のひとこと (その場の記録に). ごまかされた・恋敵・長かった・言ってくれた・ふつう.） | absence | `k = random.uniform(0.7, 1.3) * (1.4 if app.bonds.deep(oid) else 1.0) * max(0.5, float(app.traits(och).get("absence", 1.0))) ／ d = round(min(5.0, 0.25 * (mins - NEAR_LONG + 4)) * random.uniform(0.7, 1.3) * float(app.traits(och).get("absence", 1.0)), 1)` |
| core/phonetalk.py:519 | `_nosy`（生活音を気にする性格か (0.3〜1.5).） | jealousy | `return max(0.3, min(1.5, 0.8 + 0.4 * (float(self.app.traits(char).get("jealousy", 1.0)) - 1.0) * 2))` |
| core/phonetalk.py:456 | `_req_answer`（電話での頼みごとに, その場で答える. 約束の記録はいまのもの (appoint.answer). 断る・保留は, 直接言うぶん少し響く.） | absence | `w = (1.5 if kind == "no" else 0.6) * random.uniform(0.7, 1.3) * (1.3 if rq.get("kind") == "care" else 1.0) \ * max(0.5, float(app.traits(char).get("absence", 1.0)))` |
| core/phonetalk.py:1351 | `_silent`（話の途中で黙った: 機嫌が下がり, 謝れる心当たりになる. 自分の話の最中・あなたからかけたときほど重い.） | absence | `w *= max(0.5, float(app.traits(char).get("absence", 1.0))) * (1 + 0.3 * max(0.0, app.attach.factor(char, st, "dependence")))` |
| core/phonetalk.py:1593 | `answer_mode`（「誰といるの / 誰といたの」に正直に言うか (honest / vague). 同じ場面について一度決めたら変えない.） | modesty | `p = 0.7 + (0.15 if self.close_rel(char, st) else 0) - 0.08 * max(0.0, float(app.traits(char).get("modesty", 0)) - 2)` |
| core/phonetalk.py:798 | `cheer_pref` | cheer | `if "cheer" in tr: return max(-1.0, min(1.0, float(tr["cheer"])))` |
| core/phonetalk.py:1044 | `pitch_end`（振ったあと: 判定と効き目は外のコマンドのもの (r). 会話の中ならではの合う・外す (かぶり方・流れ・ノリ・繰り返し) を） | approach | `ap = float(app.traits(char).get("approach", 1.0))` |
| core/phonetalk.py:345 | `span_min`（相手が話していたい分 (これを過ぎると切り上げに入りやすい). 決め打ちにしない.） | approach | `m = (8 + 25 * lv + 12 * (float(tr.get("approach", 1.0)) - 1.0) + 8 * self.app.attach.factor(char, st, "dependence")) \ * (1.3 if self.close_rel(char, st) else 1.0) * random.uniform(0.6, 1.5)` |
| core/phonetalk.py:788 | `think_secs`（相手が答えるまでの間 (秒): 話したがりほど早く, ノリが高いほど早く, 機嫌が悪いと間があく. 中身で変わる (THINK_K).） | approach | `w *= max(0.6, 1.0 - 0.3 * (float(tr.get("approach", 1.0)) - 1.0))` |
| core/phonetalk.py:335 | `wait_secs`（返事を待つ秒: 読む時間 (8 字/秒) + 数秒. 待たない性格・相手が話に熱を入れているほど縮む.） | approach | `w *= 1.0 - 0.25 * (float(tr.get("approach", 1.0)) - 1.0) # 話したがりほど, 間を待てない` |
| core/places.py:558 | `home_glimpse`（相手の家の暮らしぶり (きれい好きか・好きなもの・懐具合が, 部屋ににじむ). ナレーションを返す. 毎回少し違う.） | neat | `neat = float(app.traits(char).get("neat", 0))` |
| core/posing.py:256 | `play`（おどけへの平気さ (−1 嫌がる〜+1 平気. 性格の traits の play. 無ければ 0).） | play | `return max(-1.0, min(1.0, float(self.app.traits(char).get("play", 0) or 0)))` |
| core/posing.py:318 | `price`（持ちかけるときの対価 (無いことが多い). お金に困っているほど・仲が浅いほど・お金をあまり気にしない性格ほど求めやすい.） | money | `tr = float(self.app.traits(char).get("money", 0))` |
| core/prefs.py:72 | `receptive`（覚えた好みをどれだけ汲むか (0 = 汲まない〜1.1). 世話焼きほど汲み, 機嫌が悪いと汲まない.） | carer | `return 0.6 + 0.5 * max(0.0, min(1.0, float(app.traits(char).get("carer", 0.3) or 0)))` |
| core/presence.py:570 | `_expire`（返事がないまま時間切れ. 作業中・不在なら軽く, 寂しいときほど重く受け止める.） | absence | `mult = 0.6 * float(self.app.traits(char).get("absence", 1)) * (1.4 if read else 0.7) * float(a.get("urgency", 1.0)) \ * (1 + 0.5 * self.app.attach.factor(char, st, "dependence")) * ease` |
| core/presence.py:289 | `live`（画面を開いている間 (state_view のたび) に呼ぶ. 期限切れの処理と, 新しい働きかけ. 作った記録を返す.） | approach | `rate *= float(self.app.traits(char).get("approach", 1))` |
| core/purse.py:128 | `open_score`（苦しいことを打ち明ける気 (目安 0〜1): 誇り (traits.money. 低いほど隠す)・好感度・信頼・同居 (隠しにくい).） | money | `s = 0.15 + float(self.app.traits(char).get("money", 0)) / 50.0 \ + (p.get("affection", 40) - 50) / 200.0 + (p.get("trust", 40) - 50) / 200.0` |
| core/purse.py:93 | `spender`（使い方の荒さ (性格の traits.savings 0.5〜4.0 → 1.27〜0.62).） | savings | `s = max(0.3, float(self.app.traits(char).get("savings", 1.0)))` |
| core/quarrel.py:195 | `start` | grudge | `grudge = float(app.traits(char).get("grudge", 1))` |
| core/react.py:510, 535 | `ignore_tick`（画面を開いている間 (働きかけの抽せんのたび) に呼ぶ. 返さないまま既読で放っておくほど, 少しずつ重くなる. 変えたら True.） | absence | `k = float(tr.get("absence", 1)) * float(rec.get("urgency", 1)) * (1 + 0.5 * app.attach.factor(char, st, "dependence")) \ * float(rec.get("ease", 1.0)) # あなたの癖: ふだんどおりなら軽く (時間切れのときに決めた倍率. presence._expire) ／ k = float(tr.get("absence", 1)) * float(aw.get("ease", 1.0)) # あなたの癖: 気にしはじめたときに決めた倍率` |
| core/react.py:201, 203, 204, 205 | `mame`（メッセージのマメさ (0〜1): 片付け好き・世話好き・時間に正確 から (性格の数値 mame があればそれ).） | carer, mame, neat, punctual | `if "mame" in tr: return max(0.0, min(1.0, float(tr["mame"]))) ／ neat = max(0.0, min(1.0, (float(tr.get("neat", 0)) + 8) / 16.0)) ／ punct = max(0.0, min(1.0, (float(tr.get("punctual", 0.75)) - 0.5) / 0.45)) ／ return max(0.0, min(1.0, 0.35 * neat + 0.35 * min(1.0, float(tr.get("carer", 0.3)) / 0.9) + 0.3 * punct))` |
| core/regard.py:490 | `free_ask_due`（いま「いつなら空いてる？」と聞くか: 誘いが合わないことが続いていて, しばらく聞いておらず, 伝えてもらってもいないとき.） | approach | `return random.random() < 0.5 * max(0.3, min(1.5, float(self.app.traits(char).get("approach", 1))))` |
| core/regard.py:268 | `habit_learn`（癖の覚えやすさ (小さいほど早く覚える. 0.6〜1.5): マメな人は早く, 返事の遅れを気にしない人 (traits.absence が低い) は遅い.） | habit_learn | `if "habit_learn" in tr: return max(0.4, min(2.0, float(tr["habit_learn"])))` |
| core/regard.py:271 | `learn`（癖の覚えやすさ (小さいほど早く覚える. 0.6〜1.5): マメな人は早く, 返事の遅れを気にしない人 (traits.absence が低い) は遅い.） | absence | `a = _clamp((1.0 - float(tr.get("absence", 1))) / 0.4, 0.0, 1.0)` |
| core/regard.py:332 | `match_coef`（返信の速さを寄せる係数 (0〜1). 性格の traits に reply_match があればそちら. 依存度が高いほど 0 に近づく.） | reply_match | `c = float(tr.get("reply_match", MATCH.get(char.get("persona_id") or "", MATCH_BASE)))` |
| core/regard.py:172, 172 | `reading`（(読み違えの向き, 確かさの上がりやすさ). 性格の traits に書いてあればそちら.） | regard_bias, regard_sure | `return max(-1.0, min(1.0, float(tr.get("regard_bias", b)))), max(0.3, min(1.3, float(tr.get("regard_sure", s))))` |
| core/regard.py:598 | `test_coef`（わざと返事を遅らせる (試す) なりやすさの性格の係数. 依存度が高いと待っていられない. traits の regard_test があればそちら.） | regard_test | `c = float(self.app.traits(char).get("regard_test", TEST.get(char.get("persona_id") or "", TEST_BASE)))` |
| core/replyspeed.py:73, 77 | `plan`（返信までの秒数と, すぐ返したか (手にしていた) を決める.） | reply, reply_spread | `speed = float(traits.get("reply", 1.0)) ／ sd = float(traits.get("reply_spread", 0.9))` |
| core/rhythm.py:31 | `irregular`（ずれ幅の倍率 (性格の時間の正確さ punctual 0.5〜0.95 → 1.7〜0.35).） | punctual | `p = float(app.traits(char).get("punctual", 0.8))` |
| core/ring.py:210 | `_missed`（出なかった: 不在着信 (トークに残る). 重さは出なかった形と, あなたの出る時間帯の癖で揺れる. 頼みごとはメッセージで届く.） | absence | `w = MISS_W[how] * ease * max(0.4, float(app.traits(char).get("absence", 1.0))) \ * (1 + 0.4 * max(0.0, app.attach.factor(char, st, "dependence"))) * random.uniform(0.7, 1.3)` |
| core/ring.py:368 | `offer`（頼みごと (約束の誘い・看病・頼まれごと) を電話で切り出すか. 鳴らしたら True (メッセージは出さない).） | approach | `p = REQ_P.get(kind, 0.2) * (1.3 if app.phonetalk.close_rel(char, st) else 1.0) * float(app.traits(char).get("approach", 1.0))` |
| core/ring.py:411 | `offline`（閉じていた間 (offline.simulate): かけ直しと, まれな急な着信. あなたのしていたこと (timeline) で, 出ない / 短く出る.） | approach | `rate = OFFLINE_RATE * app.presence.eagerness_apart(ctx) * float(app.traits(char).get("approach", 1.0)) \ * (1.5 if app.phonetalk.close_rel(char, st) else 0.6)` |
| core/ring.py:260 | `promise_check`（「あとでかけ直す」と伝えたのに, かけないまま猶予を過ぎた: 軽く機嫌を下げ, 心当たりに.） | absence | `w = random.uniform(0.7, 1.3) * max(0.5, float(app.traits(char).get("absence", 1.0))) \ * (1 + 0.3 * max(0.0, app.attach.factor(char, st, "dependence")))` |
| core/ring.py:90 | `want_call`（「話そう」をメッセージでなく電話にするか (急に / 電話していい？ / しない).） | approach | `p = WANT_BASE * WHY_W.get(why, 1.0) * (1.6 if close else 0.8) * float(app.traits(char).get("approach", 1.0)) \ * app.waves.mult(char, st, "call") # 忙しい時期は, 電話より短いメッセージ (core/waves.py)` |
| core/season.py:263, 263, 263 | `sense`（{heat 暑がり, cold 寒がり, outdoorsy 外好き}. 性格の値 (1 がふつう). キャラごとの揺れは app.traits が掛けたもの） | cold, heat, outdoorsy | `return {k: round(float(tr.get(k, 1.0)), 3) for k in ("heat", "cold", "outdoorsy")}` |
| core/season.py:379, 379 | `winter_blue`（冬の日の短さで, 気分の沈みやすい性格の機嫌の落ち着く先が下がる分 (0 以下. 沈みやすくない人は 0).） | hurt, hurt.mood | `hm = float(((app.traits(char) if app is not None else {}).get("hurt") or {}).get("mood", 1.0))` |
| core/shoesin.py:39 | `dislike`（家の中で靴を履くのを嫌がる強さ (点. 負なら平気).） | manners | `m = float(app.traits(char).get("manners", 0) or 0)` |
| core/shoesin.py:47, 48 | `fun`（面白がる強さ (点. 0 以上): 遊び好きで, マナーにこだわらない人ほど. 自分だけの床でないほうが大きい.） | manners, play | `play = max(0.0, float(tr.get("play", 0) or 0)) ／ loose = max(0.0, min(1.0, (4 - float(tr.get("manners", 0) or 0)) / 8.0))` |
| core/shopwant.py:163, 164 | `chance` | carer, repay | `pr = 0.6 * (0.03 + max(0.0, p.get("affection", 40) - 50) / 250.0 + max(0.0, p.get("trust", 40) - 50) / 400.0 + 0.08 * float(tr.get("carer", 0.3)) + (p.get("mood", 50) - 50) / 500.0) \ + 0.05 * min(2, recent) * float(tr.get("repay", 1.0))` |
| core/shopwant.py:195 | `give_me` | carer | `cap = min(purse["a"] * 0.05, (1500 + 60 * max(0.0, p.get("affection", 40) - 50)) * (1 + float(tr.get("carer", 0.3))))` |
| core/shopwant.py:85, 85 | `pick`（(key, 品 or None). key: item / none / nofit / mood.） | greed, modesty | `greed, modesty = float(tr.get("greed", 0.3)), float(tr.get("modesty", 0))` |
| core/showoff.py:127, 127 | `base`（好みが無くても, 人懐っこい・おどけが平気な人は, 仲が深ければ自分から見せることがある (その気 eagerness の下限).） | approach, play | `return k * (0.05 * float(tr.get("approach", 1) or 1) + 0.08 * max(0.0, float(tr.get("play", 0) or 0)))` |
| core/showoff.py:164 | `photo_live`（離れている相手が, 見せたい気持ちになって写メを送ってくる. 返事待ちが切れたら, 返事がなかったことに.） | caution | `caution = float(app.traits(char).get("caution", 0) or 0)` |
| core/solo.py:338 | `_cook_line`（作ってあげている間の相手のひと言 (wait: 始めたとき. 献身度・好意が高ければ手伝いを申し出る / peek: のぞきに来る).） | carer | `if what == "wait" and random.random() < min(0.6, max(0.0, 0.15 + 0.15 * app.attach.factor(char, st, "devotion") + 0.2 * (float(app.traits(char).get("carer", 0.5)) - 0.5) + (float(pm.get("affection", 50)) - 50) / 150.0)): what = "help" # 献身度・世話焼き (carer)・好意が高いほど, 手伝いを申し出る (申し出るだけ)` |
| core/stance.py:43 | `candor` | candor | `if "candor" in tr: return max(-1.0, min(1.0, float(tr["candor"])))` |
| core/stance.py:50, 50 | `soft`（否定に弱いか (0 = ふつう〜). つらい方向の効き目 (traits.hurt の mood) から.） | hurt, hurt.mood | `h = (app.traits(char).get("hurt") or {}).get("mood", 1.0)` |
| core/stay.py:301 | `_bath_offer`（泊まると決まって少ししてから, 相手から一度だけ「お風呂, 先にどうぞ」(tick).） | carer | `carer = max(0.0, float(app.traits(char).get("carer", 0)))` |
| core/stay.py:255 | `bath_chance`（お風呂を貸してくれる見込み (泊めるほどの仲なので, たいていは貸す).） | modesty | `c = 0.78 + 0.15 * app.athome.fam(char["id"], st, now)[0] + (p.get("trust", 50) - 60) / 400.0 \ - max(0.0, float(tr.get("modesty", 0))) / 80.0` |
| core/stay.py:114, 114 | `chance`（受ける見込み (0〜0.9).） | caution, modesty | `c = 0.1 + (p.get("affection", 50) - 60) / 40.0 + (p.get("trust", 50) - 55) / 60.0 + (p.get("mood", 50) - 50) / 120.0 \ + float(tr.get("caution", 0)) / 40.0 - max(0.0, float(tr.get("modesty", 0))) / 60.0 # (caution: + ほど心を開きやすい)` |
| core/street.py:444 | `_join_chance`（立ち話をした連絡先の相手とは, そのまま一緒に過ごす話になることがある. 相手から誘われる (仲・寂しさ・性格しだい)） | approach | `po = (0.15 + (pr.get("affection", 50) - 50) / 100.0 + (pr.get("loneliness", 50) - 50) / 200.0) \ * float(app.traits(char).get("approach", 1))` |
| core/street.py:197 | `_meet` | approach | `p_call *= float((self.app.personas.get(c.get("persona_id") or "") or {}).get("traits", {}).get("approach", 1))` |
| core/street.py:337 | `_resolve_person` | caution | `caution = float(((app.personas.get(c.get("persona_id") or "") or {}).get("traits") or {}).get("caution", 0))` |
| core/street.py:488 | `join`（一緒に過ごすか決める. 相手から誘われていれば yes で合流 (no なら別れる).） | caution | `pj = 0.3 + (pr.get("affection", 50) - 50) / 80.0 + (pr.get("mood", 50) - 50) / 120.0 \ + (0.15 if app.bonds.stage(cid) == "visit" else 0.0) + float(app.traits(char).get("caution", 0)) / 40.0 # (caution: + ほど心を開きやすい)` |
| core/taste.py:371 | `borrow`（相手の家で台所を貸してもらえるか (慣れ・好意・機嫌・世話焼きで. 必ずではない). (貸す, ひと言の記録).） | pride | `p = 0.25 + 0.55 * fam + (float(pm.get("affection", 50)) - 50) / 120.0 + (0.1 if float(pm.get("mood", 60)) >= 50 else -0.15) \ - 0.25 * float(app.traits(char).get("pride", 0.0))` |
| core/taste.py:213, 214, 215, 216 | `reception`（手ごたえ (good / ok / bad) の受け止め. 性格・関係・状態・個体差でぶれる.） | carer, grudge, poker, pride | `carer = float(tr.get("carer", 0.4)) ／ pride = float(tr.get("pride", 0.0)) ／ grudge = float(tr.get("grudge", 1.0)) ／ poker = float(tr.get("poker", 1.0))` |
| core/topics.py:335 | `reveal`（読んだ本・観た映画の話から, そのジャンルが好き・苦手かを相手が口にすることがある (仲・機嫌・性格しだい).） | approach | `open_ = float(self.app.traits(char).get("approach", 1.0)) # 話したがりほど, 自分のことを言う` |
| core/visit.py:294 | `insist_chance`（お礼のお金を断られて, もう一度渡そうとする見込み (1 回目): 律儀な人・仲が浅いほど, 尽くしたい人も.） | repay | `repay = float(app.traits(char).get("repay", 1.0))` |
| core/visit.py:182 | `start`（「○○を始める」: 手伝いに取りかかる.） | carer | `if h >= 1.5 and random.random() < ASK_P[0] + ASK_P[1] * float(app.traits(char).get("carer", 0.3)): w["helping"]["ask_at"] = now + random.uniform(50, 100) * 60 # 相手から休憩に誘う時刻` |
| core/visitmark.py:171 | `_neat01` | neat | `return max(0.0, min(1.0, (float(self.app.traits(char).get("neat", 0)) + 8.0) / 16.0))` |
| core/visitmark.py:245 | `eye` | jealousy | `j = float(self.app.traits(char).get("jealousy", 1.0))` |
| core/wardrobe.py:1058 | `accept`（大胆な服 (やポーズ・見せて) を頼まれたときの気持ち: ok (ふつう) / eager (ノリノリ) / shy (照れながら) / reluctant (渋々) /） | play | `play = max(-1.0, min(1.0, float(self.app.traits(char).get("play", 0) or 0)))` |
| core/wardrobe.py:1048 | `modesty` | modesty | `return float(self.app.traits(char).get("modesty", 0))` |
| core/waves.py:186, 192 | `weights`（次の時期のくじの重み.） | approach, chrono | `approach = float(tr.get("approach", 1)) ／ if float(tr.get("chrono", 0)) > 0.3: w["hooked"] *= 1.3` |

### F32 同じ種類の処理が場面ごとに別の道になっている所を洗い出して統一する — 重

- 状態: 段1（洗い出し）済み（12/18 muse。下の一覧）。段2以降は未着手・追加 12/06（ユーザー「いかなる処理も複数作るのは駄目な設計。普通は統一したうえで例外を作るべき」。食事の道が 6 本に分かれ、食べ終えるまでの時間が家の分にしか無かった件（12/06 に統一済み）を受けて）。まとまり S113（群 5）。
- 考え方: 同じ種類の処理（例: 移動する・離れる / 戻る・払う・相手が反応する・時間を進める・閉じていた間をまとめる・場所や相手を判定する）は 1 本の道にし、場面ごとの違いはその中の例外（引数・分岐）として足す。食事の統一（`body._eat` → `body.meal_begin`。例外は店の外食だけ）が手本。
- 段 1（洗い出し。コードは書かない）: `core/` と `static/app.js` を読み、同じことを別々に書いている所を種類ごとに一覧にして、この項目に書く（種類・道ごとの関数と行・道ごとの違い・違いがわざとか作りの偶然か・統一したときの例外・影響する画面とテスト・重さ）。手がかり: 似た名前の関数（`*_at` / `*_live` / `*_quiet`）、同じ値（在席の `mode`・`bonds.with_rec` の `mode`・居場所）をあちこちで読み比べている所、画面で「ここではできません」と出るのにほかの場面ではできるもの、閉じていた間（`offline` / `outdoor.check_gap`）と開いている間で同じことを別に書いている所。
- 段 2 以降: 種類ごとに 1 セッションで統一する（統一してから例外を足す。既存の決まりは例外として残し、テストで確かめる）。どの種類から進めるかは、段 1 の一覧を見てユーザーと決める。
- 遡及: 種類ごとに判断する（セーブの形が変わるなら一度だけ移す）。
- テスト: 種類ごとに「場面 × 道」の総当たり（どの場面でも同じ結果になる・例外の場面だけ違う）と、「画面で押せる = 本当にできる」の突き合わせ。
- セリフ: 統一で新しい場面が生まれたときだけ、全性格ぶん（別コミット）。


#### 段1の洗い出し一覧（12/18 muse・読むだけ。判断は開発側）

#### F32（S113）段1 洗い出し: 同じ種類の処理が場面ごとに別の道になっている所

対象: `backgammon-core/`（main `d874f82` 相当）。`core/backgammon.py`（未マージ PR #22）は対象外。読むだけ（コード実行・git なし。テキスト検索と AST 解析のみ）。

##### 前提・網羅性

- **網羅性は保証できない。「見つからなかった」は「無い」ではない。** 特に、名前が似ていない別道（言い換え・定数表の中の分岐・`defaults/*.json` の条件式・server.py 側の分岐）は機械走査で拾い切れない。本書は「見つかったもの」の一覧であり、段2で種類ごとに着手する際はその種類を改めて全走査すること。
- 走査方法:
  - AST で `core/` 121ファイル（backgammon 除く）・63,413行・関数/メソッド 3,758個を列挙し、同名定義（328種が複数ファイルに存在。`view` 54、`rec` 38、`line` 29、`tick` 22、`daily` 16、`answer` 13、`save` 13、`live` 10、`judge` 10、`pending`/`respond`/`_entry` 各10前後）と接尾辞（`*_at` 21、`*_live`、`*_quiet` は0件、`*_now` 18、`*_view` 78、`*_chance` 22、`*_why` 20）を数えた。
  - 状態キーの読み書き: `.get("mode")` 113箇所/28ファイル、`with_rec()` 67箇所/25ファイル、`presence.at/rec` 165箇所/31ファイル、`geo.where/moving/away/base` 26箇所/8ファイル、`["money"] ±=` 50箇所/14ファイル、`["mood"]` 直接代入 21箇所/11ファイル、`random.random() <` 312箇所/63ファイル、その他 random 365箇所/66ファイル、md5 くじ 36箇所/12ファイル、clamp 系 99箇所/19ファイル、時刻取得 879箇所/92ファイル、時刻整形 122箇所/35ファイル、`.save()` 系呼出 585箇所/64ファイル。
  - `static/app.js`（8,310行）: `disabled:` 197箇所、`.ok` 45、`blocked` 17、`.why` 29、`mode === 'none'` 8、`presWhy` 7、`can_*` 10。
  - 上記の当たりを種類ごとに目視で読み、道（実際に別々に書かれている処理単位）へ束ねた。道の総数は下記20種類・139道（数え方は「統一の単位になりうる入口」の数であり、厳密な不変量ではない）。
- 「わざとか偶然か」は、コメント・例外の明示・テストの存在を根拠に判定し、根拠が無いものは「断定できない」と書いた。
- 重さの目安: 軽=1ファイル内の寄せ集め／中=数ファイル・画面1つ／重=状態の持ち方や時間の進め方に触る・全画面に効く。

##### 一覧（種類と道の数）

| # | 種類 | 道 | 重さ |
|---|---|---|---|
| 1 | 場所・相手・在席の判定 | 8 | 重 |
| 2 | 移動（出かける・着く・帰る） | 8 | 重 |
| 3 | 離れる／戻る・一緒にいる状態の開始と終了 | 8 | 重 |
| 4 | 払う／お金（あなたの財布） | 9 | 重 |
| 5 | 相手の反応・受け入れのくじ | 9 | 重 |
| 6 | 時間経過（tick / step / daily） | 7 | 重 |
| 7 | 閉じていた間のまとめ vs 開いている間 | 6 | 重 |
| 8 | 食事・料理（統一済みの残り） | 6 | 中 |
| 9 | 睡眠・起床・眠気 | 6 | 中 |
| 10 | メッセージ返信・通話・対面の返し | 8 | 重 |
| 11 | 贈り物・渡す | 6 | 中 |
| 12 | 好感度等の値の増減 | 7 | 重 |
| 13 | セリフ選択・文の組み立て | 6 | 中 |
| 14 | 画像プロンプト組み立て・生成の入口 | 6 | 中 |
| 15 | 保存／読み込み・記録（rec/save） | 7 | 重 |
| 16 | 画面の可否判定とサーバー判定の二重化 | 7 | 重 |
| 17 | 相手からの働きかけの pending/respond 型 | 7 | 中 |
| 18 | 買い物・店での売買 | 6 | 中 |
| 19 | 仕事・稼ぎ | 6 | 中 |
| 20 | ゲーム／パズルの手・終局・報酬 | 6 | 中 |
| — | 統一済みで1本（再調査不要） | 9種 | — |

---

##### 1. 場所・相手・在席の判定（8道・重）

同じ「いま誰がどこにいて、そばにいるか」を、少なくとも4つの状態（在席 `presence` の mode、一緒にいる記録 `bonds.with_rec` の mode、移動 `geo`、場面 `scene_at/activity`）から各所で読み比べている。`.get("mode")` 113箇所/28ファイル、`with_rec()` 67箇所/25ファイルが根拠。

| 道 | 関数 | 何をしているか・違い |
|---|---|---|
| 在席の正 | `presence.at:107` / `declare:128` / `back:149` / `view:183`（core/presence.py） | あなたの状態（none/busy/out/work/sleep/left/gone 等）。`at(t)` は時刻から、rec の mode は現在値。両方を読む所が混在 |
| 一緒にいる記録の正 | `bonds.with_rec:138` / `mode:144` / `together:178` / `company:181` / `alone_with:190` / `home_together:161`（core/bonds.py） | 相手との mode（meet/visit/guest）。`mode(cid,now)` があるのに生の `with_rec().get("mode")` 比較が25ファイルに散る |
| 移動・居場所 | `geo.where:1062` / `moving:826` / `away:1095` / `base:1086`（core/geo.py） | 場所 id と移動中か。`presence mode==out` と `geo.where` と `geo.moving` の3点セット判定が solo/engine/appoint/dine に各々書かれる（例 dine.py:245、solo.py:498、solo.py:598） |
| 行動・場面からの判定 | `activity.outdoor:57` / `outing:89` / `player:99` / `at_home:127` / `out_with:136` / `char:188`（core/activity.py）、`engine.scene_at:1131` / `scene_flags:1122` / `phase_at:1181` | 予定・場面から「家にいるか／出かけているか」を再導出。presence/bonds と食い違いうる第二の真実 |
| 家にいる相手の判定 | `engine.guest_here:877`、`home.ask:372` 付近の here 判定（home.py:437）、`body.at_home:959` / `at_theirs:964` / `here:970`、`ambience.at_theirs:754`、`activity.at_home:127` | 「相手があなたの家／相手の家にいるか」が最低5か所で別式。stay の `host_stay:90`/`stepped_out:95` の扱いが所により入る/入らない |
| 泊まり・滞在の判定 | `stay.staying:86` / `host_stay:90` / `stepped_out:95` / `can_step_out:99`（core/stay.py）、`visit.allows:126`、`aim.py:130,142` | visit+stay の組を各所で再判定 |
| 画面側の在席判定 | app.js `AWAY:4161` / `renderAway:4179` / `presWhy:47`、`mode==='none'` 8箇所（655, 1212, 4115, 4651, 4878, 4916, 4965 等） | サーバーの blocked/available と別に、画面が mode 文字列を直接見て可否を決める（→16） |
| 相手の居場所・予定の判定 | `knowsched.at_work:56` / `at_workplace:122`、`appoint.here:1720`、`geo.where` の相手版に当たる scene 系 | 「相手が仕事中／家にいるか」が knowsched・scene・activity に分散 |

- わざとか偶然か: 状態が4つあること自体は設計（在席≠一緒にいる≠移動≠場面）でわざと。ただし「そばにいるか」「家にいるか」という**派生判定を各所で再導出しているのは偶然**の色が濃い。根拠: `bonds.together/company/alone_with` や `activity.at_home/out_with` という正の関数があるのに生比較が残り、stay の例外の入り方が所により違う。
- 統一したときの例外: 判定を1本（例 `whereabouts(cid,now)` が場所・そば・移動中・泊まりを返す）にし、場面側（scene/activity）は表示用の例外として分ける。時刻引数（過去時刻の判定）と現在値の区別は引数で。
- 影響する画面・テスト: 全画面（覆い・タブ・コマンド）。test_presence.py、test_bonds.py、test_activity.py、test_state_matrix.py、test_out_with_solo.py、test_stay_out.py、test_home_outing.py。
- 重さ: 重。ただし「生比較を正の関数へ寄せる」だけなら中から始められる。

##### 2. 移動（8道・重）

経路計算 `geo.leg:325` は1本だが、「出る→移動中→着く→帰る」の状態遷移と運賃・体力の処理が場面ごとに別。

| 道 | 関数 | 違い |
|---|---|---|
| 一人で出かける | `solo.move:813` / `_move:818` / `start:195`（core/solo.py） | presence out + solo 記録。帰りは `engine.come_back:5120` |
| 一緒に出かける | `engine.outing_move:4748` / `_move_action:4734` / `_outing_arrived:4842` / `outing_trip:4936` | override 方式。着いたときの反応・絵まで含む |
| 約束へ向かう | `appoint.go:1730` / `arrive_home_of:1756` / `leave_by:2127` | 出先から直接向かう分岐（appoint.py:1745）を持つ |
| 閉じていた間の移動 | `offline._move:632` / `_pay_leg:621` / `go_home`（offline.py:262）/ `_dest:601` | 運賃・体力をその場で精算し timeline に書く。開いている間の移動中状態を作らない |
| 仕事・バイトへ／から | `engine.go_parttime:5282` / `_back_parttime:5191` / `_go_task:5264`、solo.py:844 の work 帰り | presence work への遷移が engine と solo の両方 |
| タクシー | `engine.taxi_quote:4699` / `_taxi_pay:4715`、offline の leg 失敗時 taxi 代替（offline.py:253付近） | 払う道が別（→4） |
| 相手が帰る／あなたが帰る | `bonds.go_out:302` / `_head_home:330` / `end:272`、`home.leave_guest:444` / `wait_back:478` / `wait_gone:506` | 留守番・待つ相手の処理が home 側にも |
| 移動の可否・経路表示 | `geo.depart:1100` / `travel:823` / `tick:1200`、`planner.depart:200`、`transit` 系、`roads` 系 | planner の depart は「着く時刻から出る時刻を逆算」で geo.depart と同名・別物 |

- わざとか偶然か: 一緒／一人／約束で反応が違うのはわざと。運賃・体力・到着処理の**精算の書き方が4通りあるのは偶然**寄り（offline は即時精算、solo/outing は状態遷移、taxi は別払い）。断定はできないが、食事統一前と同型の症状（片方にだけある処理）が出やすい形。
- 統一したときの例外: 「移動する」を1本（出発・到着・精算）にし、例外は同行者あり／約束の時刻固定／閉じていた間（即時精算）／タクシー。
- 影響: 地図・覆い・外出タブ。test_geo.py、test_outing_move.py、test_outing_moving.py、test_home_trip.py、test_transit.py、test_offline.py、test_appoint.py。
- 重さ: 重。

##### 3. 離れる／戻る・一緒にいる状態の開始と終了（8道・重）

| 道 | 関数 | 違い |
|---|---|---|
| 一緒にいる開始/終了の正 | `bonds.start:237` / `end:272` / `sync:357` | meet/visit/guest の切替、前の相手の後始末 |
| 別れぎわ | `parting.cut_live:248` / `end_live:387` / `timeup:412` / `decide:143` / `settle:161` | 時間切れ・引き止め・食事中の引き延ばし。engine.tick 内にも override 終了処理（engine.py:1426付近）があり二重 |
| 訪問（相手が来る） | `visit.start:167` / `stop:218` / `_finish:228` / `on_leave:255` / `live:341` | help/stay と絡む |
| 泊まり | `stay.ask:143` / `live:176` / `answer:197` / `_begin:129` | 夜の提案→開始。visit の上に乗る |
| 手伝い | `askhelp.start:191` / `stop:241` / `_finish:275` / `on_leave:267` / `live:251` | guest+help。終了時の払い（→4） |
| あなたが離れる宣言 | `presence.declare:128` / `back:149`、solo PLAIN（solo.py:96付近、start_plain:863） | 寝る・仕事・席を外す。相手がいる場合の告げ方が solo 側 |
| 留守番・待つ | `home.wait_check:460` / `wait_back:478` / `wait_gone:506` / `live_check:526`、`ambience.on_leave:599` | 残された相手の機嫌・帰宅時の反応 |
| 閉じていた間の開始/終了 | `outdoor.check_gap:209` / `_with_leave:193` / `live:134` | 閉じている間に別れた／泊まった扱いの精算 |

- わざとか偶然か: 場面ごとのセリフ・条件はわざと。ただし「終了処理」が bonds.end・parting・visit._finish・askhelp._finish・engine.tick の override 処理・outdoor.check_gap に分散し、後始末（override を消す、left_t を立てる、絵を出す）の漏れが起きやすい形なのは偶然寄り。`on_leave` が ambience/askhelp/visit の3か所にあるのはフックの分散。
- 統一したときの例外: 開始/終了を bonds の1本に寄せ、場面は「終了理由」と「終了時フック（払う・泊まり・留守番）」を例外として登録する形。
- 影響: 「誰かと」タブ・覆い・別れぎわカード。test_parting.py、test_visit.py、test_stay.py、test_askhelp.py、test_home_timeup.py、test_outing_timeup.py、test_offline_with.py。
- 重さ: 重。

##### 4. 払う／お金（あなたの財布）（9道・重）

あなたの財布への直接代入 `["money"] ±=` が50箇所/14ファイル。`life.move:364`（家計簿つき）と `life.pay:493`（借金・分割つき）という正があるのに、多くが素通りしている。

| 道 | 関数 | 違い |
|---|---|---|
| 正の払い | `life.pay:493` / `pay_home:475` / `plan_payment:381` / `move:364` / `ledger:357`（core/life.py） | 払えないとき借金、家計簿、相手が苦しいときの割り勘提案 |
| 食事の払い | `body.eat_at:987`（body.py:1000）、`dine.order:171` / `_done:308` | おごり／割り勘の分担が dine と life.plan_payment の両方 |
| 買い物の払い | `items.shop:804`（items.py:836,851,871）、`engine.buy_for:3042`（3069、返金3077,3083） | 代替品・返金の扱いが別々 |
| 移動の払い | `engine._taxi_pay:4715`、`offline._pay_leg:621`、geo の fare 精算 | 運賃が3か所 |
| 稼ぎの入金 | `earn` 系（earn.py:117,153,356,431,588,646）、`life.tick_world:186`（229 日次収入）、`offline`（413,713） | 入金は家計簿を通らないものが多い |
| 相手との貸し借り | `asktalk.add_lent:133`（155,283）、`life.borrow:540` / `lend_you:567` / `repay:646`、`askhelp.pay:319` / `_give_money:382`（384） | 貸す・借りる・お礼が3系統 |
| 罰・約束の払い | `forfeit.pay:496` / `_pay_money:560`（587）ほか `_pay_*` 8種 | お金以外（家事・デート・写真等）への換算を持つ |
| 投資・資格・その他 | `market.trade:268`（249,264）、`quals.apply:76`（92）、`solo` の fee/spend（1044,1053）、`body.clinic:580`（588）、`games` の卓代（589） | 各所で直接減算、残高不足の扱いが所により違う可能性（未確認） |
| 相手の財布 | `purse.close:204` / `skip:269` / `tight:121`、`life.her_money:313` / `init_her_money:328` | 相手側は日締め方式で統一寄り。あなたの側と対称でない |

- わざとか偶然か: 借金・割り勘・おごりの判断が life にあるのはわざと。直接代入50箇所は、家計簿・借金・残高不足の例外を通らない点で**偶然（漏れ）**の疑いが強い。ただし入金側は「家計簿は支出中心」という設計かもしれないため断定できない。
- 統一したときの例外: 増減を `life.move` 1本にし、例外は「払えない→借金」「相手と分担」「家計簿に書かない（内部精算）」を引数で。
- 影響: お金タブ・家計簿・全購入画面。test_kakeibo.py、test_purse.py、test_money_reserve.py、test_debt.py、test_pay_line.py、test_earn*.py、test_market.py。
- 重さ: 重（箇所数は多いが機械的に寄せられる部分も多い）。

##### 5. 相手の反応・受け入れのくじ（9道・重）

`random.random() <` 312箇所/63ファイル。受け入れ確率の組み立て（性格・仲・機嫌・疲れ・波）が場面ごとに別式。

| 道 | 関数 | 違い |
|---|---|---|
| 行動への反応選択 | `engine.pick_reaction:1732` + `cond.check` | 条件式と priority で選ぶ。確率ではなく重み付き選択 |
| 返しの受け取り | `react.judge:368` / `land:434` / `reply_chance:408` | 点数式（fit+性格+機嫌+ノリ+乱数） |
| 誘い・約束の受け入れ | `appoint.reply:438` / `counter_chance:537` / `drop_chance:627` / `mood_factor:1097` | 反対提案・ドタキャンまで含む |
| 手伝い・罰の受け入れ | `askhelp.accept_chance:64` / `outcome_chances:76`、`forfeit.accept_chance:312` / `judge:318` / `readiness:302` | 同名 accept_chance が2つ、式は別 |
| 泊まり・風呂・滞在 | `stay.chance:108` / `bath_chance:249`、`visit.insist_chance:290` | 場面ごとの確率 |
| 告白・同居・別れ | `love.score:276` / `want:326` / `ask_w:364`、`moving.chance:144` / `can_ask:313`、`parting.cut_chance:178` | 連続値の寄せ方（tau 等）が love 独自 |
| 働きかけ（相手から） | `presence.eagerness:310` / `fire:337` / `like_weight:456`、`waves.invite_factor:149` / `accept_shift:152` | 出やすさと受けやすさが presence/waves に分散 |
| 贈り物・お金の受け取り | `bonds.gift_feel:717` / `exchange_chance:709`、`wardrobe.gift_feel:1084`（→11） | 同名 gift_feel が2つ |
| その他の judge | `msgreply.judge:205`、`phonetalk.judge:663`、`posing.judge:454`、`rivalview.judge:228`、`hima.judge:41`、`games.judge:76` | judge が10ファイル。入力（tone/kind/場面）と出力（good/bad、点、確率）が不揃い |

- わざとか偶然か: 場面ごとに効く要素が違うのはわざと。ただし「性格・仲・機嫌・疲れ・波」の**共通項の重みが場面ごとに別々に書かれている**のは偶然寄りで、F35（性格決め打ちを散らす）とも干渉する。共通項を1本にして場面の例外を足す形が考え方に合う。
- 統一したときの例外: 共通の「受けやすさ」1本＋場面ごとの追加項（疲れ、場所、金額、恥ずかしさ等）。反応の選択（pick_reaction）と受け入れ確率（accept_chance 系）は別種類として分けるか要判断。
- 影響: 全コマンド。test_react.py、test_approach_accept.py、test_appoint_sway.py、test_love.py、test_forfeit.py、test_askhelp.py。
- 重さ: 重。F35・F34 と同じファイルを触るため単独で進める前提（REMAINING の注意どおり）。

##### 6. 時間経過（tick / step / daily）（7道・重）

| 道 | 関数 | 違い |
|---|---|---|
| 全体の時計 | `engine.tick:1369`（STEP 刻みで `_step:1284` + life/bonds/love/intimacy/wardrobe.step を回し、その後 tick 群を条件付きで呼ぶ） | 呼ぶ条件（同居か、guest か、fight があるか）が engine.tick 内に列挙され、各 tick 側でも再判定する所がある |
| キャラの生活 | `engine._step:1284`、`life.step:421`、`body.step:319` | 体力・空腹・機嫌の時間変化が3か所に分割。body.step と life.step で睡眠判定の書き方が違う（body.py:326 は gone+7時前、life.py:210 は mode==sleep） |
| 日替わり | `daily` が16ファイル（body:527、love:437、earn:667、wardrobe 系、chores:154、cookby:335、attach:120、bind:236、circle:378、intimacy:1272、moving:203、pairs:270、quals:128、regard:238、waves:226、anniv:159、asktalk:165） | 誰がいつ呼ぶか（日付が変わった検知）が life.step / purse.close / 各 daily 内に分散 |
| 場面の tick | `tick` が22ファイル（ambience 2つ、anniv、askhelp、care、chores、clean、cookby、dine、facetalk、forfeit、geo、home、intimacy、intimscene、moneytalk、phonetalk、quarrel、ring、shopwant、visitmark） | 引数形が不揃い（now のみ／char,st,now／経過時間つき）。戻り値（changed か）も不揃い |
| 遅延実行 | `chat.later:455` / `due:467`、`engine.deliver_due:3603` / `_reply_queue:3197`、`push` 系 | 「時刻が来たら届ける」が chat と engine の両方 |
| 期限・約束の到来 | `appoint._tick:1770` / `live:1941`、`planner.live:442`、`ring.tick:129`、`presence.live:233` | live が10ファイル。「時間が来たので起こす」判定が各所 |
| 追いつき上限 | `engine.tick` の MAX_CATCHUP_SEC + `purse.skip:269`、`outdoor.check_gap:209` | 長く開かなかった分の切り捨て方が2系統 |

- わざとか偶然か: 刻み（STEP）と即時 tick の二段は性能上のわざとと読める。引数形・戻り値・日替わり検知の不揃いは偶然寄り。
- 統一したときの例外: tick の登録表（条件・引数・changed の返し方を1形式）にし、例外は刻みが要るもの／日替わり／期限到来の3種。
- 影響: 全画面（時間で変わる表示）。test_presence.py、test_offline*.py、test_routine.py、test_state_keep.py、test_deliver_once.py。
- 重さ: 重。

##### 7. 閉じていた間のまとめ vs 開いている間（6道・重）

| 道 | 関数 | 違い |
|---|---|---|
| 閉じていた間の精算 | `offline.simulate:216`（839行。移動・食事・仕事・買い物・体力・お金を自前で再計算） | 開いている間の solo/body/life の処理を呼ばず、並行実装になっている部分が多い |
| 閉じた瞬間の後始末 | `outdoor.check_gap:209` / `live:134` / `_with_leave:193` | busy 中に閉じた・一緒にいた・泊まった等の分岐がここに集中 |
| 開いている間の同じこと | `solo.start/finish:195,899`、`body.routine_meal:1260`、`life.step:421` | offline 側と結果が一致するかはテスト頼み |
| 予定からの生成 | `offline.blocks:177` / `_plan_blocks:502` / `_gap_blocks:542`、`planner` 系、`activity.planned:146` | 「その時刻に何をしているはずか」が activity/planner/offline の3か所 |
| まとめの文 | `offline._summary:815` / `report:830` / `parse_summary:124`、app.js の留守中報告表示 | 文の組み立てと表示の二重（→13） |
| メッセージの追いつき | `offline._messages:750`、`engine._reply_queue:3197` / `deliver_due:3603`、`presence.live:233` | 閉じていた間に来た連絡の生成が複数 |

- わざとか偶然か: 閉じていた間は「結果だけまとめる」必要があり、即時精算自体はわざと。ただし食事・移動・体力・お金の**計算式が開いている間と別に書かれている**のは、食事統一前と同型で偶然寄り。offline.simulate が body.meal_begin や life.move を経由しているかは部分的にしか確認できていない（断定できない）。
- 統一したときの例外: 計算は開いている間の道を「まとめて・絵なしで」呼ぶ形にし、例外は timeline の文と、途中で止められないこと。
- 影響: 起動時の留守中報告。test_offline.py、test_offline_reopen.py、test_offline_with.py、test_offline_fallback.py、test_closed_away.py、test_reply_catchup.py。
- 重さ: 重（最大級。ただし種類として独立に切り出せる）。

##### 8. 食事・料理（統一済みの残り）（6道・中）

食事そのものは `body.meal_begin:642` / `meal_tick:705` / `meal_end:724` に統一済み（手本）。残りは入口と料理側。

| 道 | 関数 | 違い |
|---|---|---|
| 食べる入口 | `body.eat:1041` / `eat_at:987` / `eat_item:1026` / `eat_item_at:1363` / `eat_stock:1169` / `_eat_stock_at:1138` / `eat_made:1353` | 場所（家／相手の家／出先）×対象（作る／品物／作り置き）の組合せが入口の数になっている。`_at` 系がここに集中 |
| 外食 | `dine.start:117` / `order:171` / `tick:201` / `_done:308` / `leave:312` / `finish_now:323` | 席・注文・提供の段階を持つ。meal_begin の例外（店）として明示済みか要確認 |
| 自炊（あなた） | `solo.cook_start:257` / `cook_tick:364` / `_cook_for_done:424`、`body.cook:935` / `cook_at:1313` | 料理の進行が solo（時間）と body（出来上がり）に分割 |
| 相手が作る | `cookby.ask:166` / `_start:220` / `tick:293` / `_done:310` / `routine:391`、`engine._cook_for:4070` | 分担・作り置きを食べる（nibble:267）まで含む |
| 相手が食べる分 | `engine.her_fill:1748` / `_eat_in:1759`、`body.fill_add:252` / `digest:634` | あなたの食事と同じ形に寄せた旨のコメントあり（統一寄り） |
| 閉じていた間の食事 | `offline._meal_name:647` と simulate 内の meal 分岐、`body.routine_meal:1260` | →7 |

- わざとか偶然か: 外食の段階はわざと（例外）。入口7つの組合せ爆発は、統一の途中で残った偶然寄り。
- 統一したときの例外: 入口を「場所×対象」の引数1本に。例外は店（dine）と相手が作る場合。
- 影響: 食べる画面・料理画面。test_mealstock.py、test_meal_talk.py、test_dine.py、test_cookby.py、test_cook_time.py、test_cook_guest.py、test_food.py、test_hunger.py。
- 重さ: 中。

##### 9. 睡眠・起床・眠気（6道・中）

| 道 | 関数 | 違い |
|---|---|---|
| あなたが寝る | solo PLAIN sleep（solo.py:96）→ presence sleep、`engine.come_back:5120` で起きる | 泊まっているときだけ一緒の途中でも可（OUT_WITH_OK）という例外が solo 側 |
| 相手の睡眠予定 | `rhythm.sleep_times:40` / `decide:100` / `plan:137` / `adjust:163`、`engine.DEFAULT_SLEEP_SCENE:162` / `scene_at:1131` | 予定に睡眠が無い場合の既定が engine 側 |
| 眠気・体力の回復 | `life.step`（life.py:210,214,217）、`body.step`（body.py:326）、`offline` の recover（offline.py:245付近） | 睡眠判定の式が3通り（→6） |
| うたた寝・寝落ち | `facetalk._nap:425` / `wake:434` / `asleep_returns:288`、`phonetalk._doze_after:1373` / `_sleepy:583` | 対面と電話で別実装（→10） |
| 夜更かし・早寝の反応 | `rhythm._awake:239`、`stay.live:176`（泊まり提案）、`presence.hour_factor:48` | 夜の振る舞いが3か所 |
| 閉じていた間の睡眠 | `offline._night:199` / blocks の sleep、`outdoor.check_gap` の泊まり分岐 | →7 |

- わざとか偶然か: 相手の生活リズム（rhythm）とあなたの宣言（presence）が別なのはわざと。回復計算と寝落ちの重複は偶然寄り。
- 統一したときの例外: 「寝ているか」の判定1本＋回復率の表。例外はうたた寝（短い）と夜勤型。
- 影響: 覆い（就寝中）・朝の表示。test_rhythm.py、test_rest_out.py、test_stay.py、test_presence.py。
- 重さ: 中。

##### 10. メッセージ返信・通話・対面の返し（8道・重）

| 道 | 関数 | 違い |
|---|---|---|
| メッセージ送信・返信生成 | `chat.send:517` / `reply:566` / `consult_reply:706`、`engine._chat_reply:3399` / `reply_delay:3361` / `_reply_chance:3303` | 返信の遅延・確率が chat と engine の両方 |
| 返信の速さ | `replyspeed.plan:71` / `where:24` / `hand_chance:40`、`regard.note_reply:351` / `ease:297` | 速さの決定と「遅れの響き」が別モジュール |
| 返しの受け取り | `react.land:434` / `land_silent:464`、`manners.reply:354` / `on_send:306` | 挨拶・催促の判定が manners 側にも |
| 電話 | `phonetalk.begin:350` / `tick:589` / `reply:687` / `judge:663` / `_finish:1228`（1,749行） | beat 方式の会話進行 |
| 対面 | `facetalk.begin:150` / `tick:234` / `reply:256` / `_finish:327` | phonetalk と同名メソッドが多数（doing_now、_spent、_late_guess、_doze_ok、_company、_hush_bg、_can_ask_bg、_silent、gen_busy、pitch_ids、_pitch_pic、air_text、returns_for）。中身がほぼ同型の疑いが強い |
| 着信・呼び出し | `ring.tick:129` / `answer:154` / `live:332`、`engine.phone_call:2745` / `call_reply:2849` / `face_reply:2874` | 入口が ring と engine の両方 |
| 相手から来る連絡 | `presence.fire:337` / `answer:608` / `_reply:667` / `reply_land:748`、`topics` 系、`msgpick.check_extra:145` | 働きかけ→返信→着地が presence 内に一式、chat とは別 |
| 既読・未読 | `chat.mark_read_by_her:498` / `mark_seen:506` / `unread:512`、`bonds.seen_msg:911`、`regard` 系 | 既読の記録が chat と bonds の両方 |

- わざとか偶然か: 電話と対面で絵の有無・背景の扱いが違うのはわざと。ただし同名メソッド13組は**写して直した偶然**の色が濃い（根拠: 名前と役割の一致。ただし中身の差分は未精査のため断定はしない）。
- 統一したときの例外: 会話進行（beat・返し・寝落ち・切り上げ）を1本にし、例外は媒体（文字／電話／対面）で絵・既読・遅延を切り替える。
- 影響: スマホ・通話欄・対面画面。test_chat.py、test_phone_talk.py、test_face_talk.py、test_facetalk.py、test_msgreply.py、test_reply_speed.py、test_react.py、test_ring.py。
- 重さ: 重。

##### 11. 贈り物・渡す（6道・中）

| 道 | 関数 | 違い |
|---|---|---|
| 持ち物を渡す | `engine.give_item:3101` | 受け取り判定は bonds.gift_feel + wardrobe.gift_feel の合成（engine.py:3118,3126） |
| 店で買って渡す | `engine.buy_for:3042` / `shop_gift_view:3009`、app.js:1386 の店での贈り物ボタン | 買う前に断られる。give_item と入口が別 |
| 相手が欲しがる／買ってくれる | `shopwant.ask:114` / `pick:78` / `give_me:186` / `tick:167` | 逆向き（相手→あなた）も同じ gift_feel を使う |
| 服を渡す | `wardrobe.give_to:645` / `gift_feel:1084` | 服専用の困り判定（meh/fussy/bold_no） |
| お金・記念日 | `bonds.gift_feel:717`（money=True）、`anniv.care:148` / `reply:268`、`season.gift_season:424` | 季節・記念日の加点が別所 |
| お礼の心当たり | `manners.favor:183` / `thanks:238`、`shopwant.give_me` 内の favor 記録 | 贈った後のお礼判定が manners 側 |

- わざとか偶然か: 服の困り判定が別なのはわざと（例外として妥当）。入口が give_item / buy_for / shopwant の3つで、受け取り判定の合成式が engine 側にだけあるのは偶然寄り。
- 統一したときの例外: 「渡す」を1本（対象・払う人・場所を引数）にし、例外は服と店（買う前に断る）。
- 影響: 持ち物・店・「誰かと」タブ。test_gift_wear.py、test_shopwant.py、test_items.py、test_anniv.py。
- 重さ: 中。

##### 12. 好感度等の値の増減（7道・重）

| 道 | 関数 | 違い |
|---|---|---|
| 効果の適用の正 | `engine.apply_effects:1765`（飽和・慣れ・clamp・食事の遅延投入） | 多くの道がここを通る（統一寄り） |
| 性格による増減 | `engine.trait_effects:1684`、`bonds.realize:593`（気づくかどうか） | realize を通すかは呼び出し側任せ（ambience._apply、chores._apply 等に同型の包みが複数） |
| 関係の値 | `bonds.apply:387` / `step:887` / `cool_down:729` | apply の呼出は11箇所/5ファイルのみ |
| 直接代入 | `["mood"]` 21箇所/11ファイル、`["affection"]` 4、`["trust"]` 2、`["stress"]` 3 | apply_effects の飽和・慣れを通らない |
| 恋心・依存・波 | `love.add:510` / `step:197`、`attach.move:83` / `give:109`、`waves` 系、`regard.learn:263` | 値ごとに寄せ方（tau・減衰）が別実装 |
| 理由の記録 | `life.add_reason:766` / `reasons:779` / `resolve:799`、`manners` の grudge 系 | 機嫌の理由が life と manners の両方 |
| clamp の重複 | `_clamp` 5ファイル、`_clip` 5ファイル、clamp 系99箇所/19ファイル | 上限・下限の扱いが値ごとに分散 |

- わざとか偶然か: apply_effects への集約はわざと（統一の途中）。直接代入と realize の通し忘れ可能性は偶然寄り。値ごとの減衰式の違いは、意図した性格差かは断定できない。
- 統一したときの例外: 増減は apply_effects 1本＋「気づくか（realize）」「理由を残すか」を引数に。恋心・依存のような遅い値は例外として残す。
- 影響: 全画面の反応・関係性タブ。test_mood_saturate.py、test_bonds.py、test_attach.py、test_love_value.py、test_manners.py。
- 重さ: 重。

##### 13. セリフ選択・文の組み立て（6道・中）

| 道 | 関数 | 違い |
|---|---|---|
| 性格別セリフ表 | 各モジュールの `line`（29ファイル）、`_say` 6、`say` 3 | 表の持ち方（辞書・キー命名）がモジュールごとに別。keys.py の line_keys:20 が索引 |
| 反応文 | `engine.pick_reaction:1732`（reactions 表）、`react.face_line:226` / `said:234` | 条件式で選ぶ道と性格表で選ぶ道が並存 |
| 文の差し込み | `engine.format_text:1611` / `player_text:1599` / `persona_text:1658`、`chat.line:741` | 置換記法が複数 |
| 時刻・数の整形 | `engine.hm:143`、`_hm` 7ファイル（calview、knowsched、lifetype、offline、places、planner、transit）、strftime 系122箇所/35ファイル | 同じ「○時○分」が最低8通り |
| ラベル | `label` 9ファイル、`view` 54ファイル | 表示用文字列の組み立てが各 view に分散（それ自体は責務分担とも読める） |
| LLM 文 | `engine._llm_text:1628` / `build_prompt` とは別、`llm.py`、`chat.consult_reply:706` | 生成文と定型文の境界が複数 |

- わざとか偶然か: セリフ表がモジュールごとにあるのは責務分担でわざと。時刻整形の重複は偶然。line の表形式の不揃いは断定できない。
- 統一したときの例外: 整形（時刻・金額・名前の差し込み）を1本に。セリフ表そのものは統一対象にしない（性格・セリフは委任範囲外でもある）。
- 影響: 全画面の文。test_personas.py、test_persona_text.py、test_definitions.py。
- 重さ: 中（整形だけなら軽）。

##### 14. 画像プロンプト組み立て・生成の入口（6道・中）

| 道 | 関数 | 違い |
|---|---|---|
| 本体の組み立て | `engine.build_prompt:1457` / `active_tags:1448` | 呼び出しは20ファイル以上から（統一寄り） |
| 雰囲気の部品 | `ambience.prompt_part:770` / `set_prompt:594` | build_prompt 内から呼ばれる例外 |
| アイコン・サンプル | `engine.icon_prompt:3892`、`wardrobe.sample_prompt:565`、`posing` 系の combo:203 | 本体と別組み立て |
| 生成の投入 | `engine._present_image:3864` / `enqueue:4249` / `_worker:4352`、`comfy.generate:215` | 入口は _present_image に寄っている（統一寄り） |
| プロンプト編集 | `promptedit` 系、`prompts` 系（load/all/get/set/save_all）、`engine.prompt_blocks:5683` / `save_prompt_blocks:5692` | 編集の保存先が prompts と engine の両方 |
| 服の文 | `wardrobe.resolve:734` / `coord_view:808`、`engine._dress_view:5080` / `_apply_dress:828` | 服装の組み立てが wardrobe と engine に分散 |

- わざとか偶然か: build_prompt と _present_image への集約はわざと。アイコン／サンプル／服の別組み立ては用途が違うためわざとの可能性が高い。promptedit と prompts の二重は断定できない。
- 統一したときの例外: 組み立ては build_prompt 1本＋用途別テンプレート（アイコン・サンプル）を例外に。
- 影響: 絵の表示全般・設定画面。test_promptedit.py、test_icon.py、test_reuse_dress.py、test_refuse_image.py。
- 重さ: 中。

##### 15. 保存／読み込み・記録（rec/save）（7道・重）

| 道 | 関数 | 違い |
|---|---|---|
| ファイル入出力の正 | `store.load:66` / `save:83` / `backup:124` | 原子性・バックアップはここ |
| モジュールごとの rec/save | `rec` 38ファイル、`save` 13ファイル（ambience、appoint、bonds、chat、freetable、geo、home、items、planner、presence、promptedit、store、visitmark） | 「状態の置き場の取り方・初期値・保存の呼び方」が各モジュールで再実装。`.save()` 系呼出585箇所/64ファイル |
| キャラ状態 | `engine.state:780` / `save_state:795` / `save_log:803` | ログと状態が別保存 |
| 定義の保存 | `engine.save_persona:5731` / `save_character:5774` / `save_settings:5754` / `save_relations:6086` / `save_actions:6128` / `save_world:6156` ほか、`store.save_persona:573` / `save_character:578` / `save_settings:459` | engine と store の両方に同名。どちらが正かは呼び出し次第 |
| 移行（マイグレーション） | `engine._migrate:355` ほか `_migrate_*` 6つ、`store.migrate_*`、`bonds.migrate_with:52`、`wardrobe.migrate:922`、`games._mj2_migrate:902` | 遡及の置き場が分散。一度だけ移す保証の書き方が所により違う可能性（未確認） |
| 書き出し／読み込み | `transfer.export_world:184` / `import_world:611`、`engine.export_world:6001` / `import_world:6010` | 秘密の除外は transfer 側（統一寄り） |
| 画面側の保存 | app.js の saveUi 等、localStorage 系 | サーバー保存と画面保存の二重（UI 状態のみか要確認） |

- わざとか偶然か: store への集約と transfer の秘密除外はわざと。rec/save の38通りの再実装と engine/store の同名は偶然寄り（ただし各モジュールの初期値が違うのは必然）。
- 統一したときの例外: 「置き場＋初期値＋保存」を1形式の登録にし、例外はログ（追記）と定義（編集画面から）。
- 影響: 全画面・起動。test_store_locked.py、test_backup.py、test_transfer.py、test_state_keep.py、test_migrate_locked.py、test_worlds.py。
- 重さ: 重（セーブ互換に触るため、種類の中でも慎重に）。

##### 16. 画面の可否判定とサーバー判定の二重化（7道・重）

| 道 | 関数 | 違い |
|---|---|---|
| コマンド可否の正 | `engine.available:1796` / `why_not:1884` / `cond_why:1901` | ok/why を返す。app.js cmdButton:625 はこれに従う（統一寄り） |
| 場面の塞ぎ | `engine.blocked:674` / `blocked_view:722`（solo/cook/game/social の4種） | available とは別の粒度。app.js は blocked を17箇所で参照 |
| 画面側の mode 直判定 | app.js `mode==='none'` 8箇所、`presWhy:47`、`AWAY:4161`/`renderAway:4179` | サーバーの why と別に画面が理由文を持つ |
| 個別の can/ok | サーバー側 `can_*`・`ok`・`why` を返す view が多数（posing.can:281、stay.can_step_out:99、cookby.can_offer:109、games.can_play:505 等）、app.js `can_*` 10箇所、`.ok` 45箇所 | 判定の返し方（bool／why 文字列／ok+why）が不揃い |
| 店の開閉 | app.js:726,971 の `open===false` 直判定、`outdoor.view:88` の places | 開閉の正はサーバーだが画面も分岐を持つ |
| お金不足 | app.js:1019,1591 の `money < price` 直判定 | サーバー側の残高判定と二重 |
| 「ここではできません」型 | available の why、blocked の文、app.js の title/why、サーバー例外（ValueError の文） | 同じ不可が4通りの出方をする |

- わざとか偶然か: available/blocked をサーバーに置く方針はわざと（app.js:632 のコメントに明示）。画面側の mode・残高・開閉の直判定は、その方針から漏れた偶然寄り。F38（覆い）の「右の欄のボタンが押せる＝できる」の突き合わせと直結する。
- 統一したときの例外: 可否はサーバーの ok/why 1本にし、画面は表示のみ。例外は通信中（S.busy）と入力途中の無効化。
- 影響: 全ボタン。test_focus_keep.py、test_busy.py、test_api_errors.py。段2では「画面で押せる＝本当にできる」の総当たりが要る（REMAINING のテスト方針どおり）。
- 重さ: 重（箇所は多いが、判定を寄せる作業自体は機械的）。

##### 17. 相手からの働きかけの pending/respond 型（7道・中）

「相手が言ってくる→選択肢→答える→効果と絵」の型が、モジュールごとに再実装されている。`pending`/`respond`/`_entry`/`answer`/`judge` の同名が各10前後。

| 道 | 関数 | 違い |
|---|---|---|
| 環境系（音楽・香り・冷暖房） | `ambience.Reactor:49` / `Music:268` / `Scent:375`、`aircon.Aircon:56` | current/put/decide/ask_text/choices/answer/granted/react の同型クラスが4つ。ambience 内でも3つ |
| 家事・喧嘩・お金の口出し | `chores.pending:213`/`respond:223`、`quarrel.pending:115`/`respond:138`、`moneytalk.pending:164`/`respond:174` | _entry/_apply の中身がほぼ同型（ambience.py:103 と chores.py:81 は act と印のキーだけ違う） |
| 働きかけ本体 | `presence.pending_view:825` / `answer:608` / `_entry:533` | 選択肢の型が他と違う |
| 街・出会い | `street.pending:93` / `answer:301`、`encounters.pending:74` / `answer:247` | 返答の型が別 |
| 約束・着信・泊まり | `appoint.answer:814`、`ring.answer:154`、`stay.answer:197`、`visitmark.answer:642`、`bind.answer:183`、`posing.answer:466` | answer が13ファイル。引数形が不揃い |
| 画面側の選択肢表示 | app.js:2344,2354,2362,2370,2378 の choices 描画が5つ並ぶ | 同じ描画の繰り返し |
| 効果の適用 | 各 `_apply`（ambience:114、chores:92、intimscene:884） | realize→trait_effects→apply_effects の包みが複数（→12） |

- わざとか偶然か: 場面ごとの文と条件はわざと。型（pending→選択肢→respond→_entry→_apply）の再実装は偶然寄りで、共通の土台に寄せられる典型。
- 統一したときの例外: 土台1本＋場面ごとの「言う条件・選択肢・効果」を表で。例外は絵を出すかどうかと、答えなかった場合の扱い。
- 影響: 相手からの札・選択肢カード。test_ambience.py、test_aircon.py、test_chores.py、test_quarrel.py、test_moneytalk.py、test_pending_vs_approach.py。
- 重さ: 中。

##### 18. 買い物・店での売買（6道・中）

| 道 | 関数 | 違い |
|---|---|---|
| 品物の購入 | `items.shop:804` / `sold_out:882` / `_substitute:898` | 品切れ・代替品を持つ |
| 一人で買い物 | `solo.shop_tick:708` / `_shop_now:773` / `shop_more:757` / `kakeibo:674` | 時間経過で買う。items.shop との関係は要確認 |
| 相手と店で | `engine.buy_for:3042` / `shop_gift_view:3009`、`shopwant` 系 | →11 |
| 服の購入 | `wardrobe.step:1296`（相手が自分で買う）、`items` の服、`engine.tryon_view:3031` | 服だけ別系統 |
| 閉じていた間の買い物 | offline.simulate 内の買い物分岐 | →7 |
| 売る・フリマ | `earn.flea_step:582` / `flea_list:532`、`market.trade:268` | 売る側が2系統（品物と株） |

- わざとか偶然か: 品切れ・代替・試着はわざと。購入の精算（払う・持ち物に入れる・家計簿）が入口ごとに別なのは偶然寄り（→4）。
- 統一したときの例外: 「買う」を1本（払う人・受け取る人・場所）にし、例外は品切れ代替と試着。
- 影響: 店画面・持ち物。test_shop.py、test_items.py、test_soldout.py、test_clothes_shops.py、test_world_shops.py。
- 重さ: 中。

##### 19. 仕事・稼ぎ（6道・中）

| 道 | 関数 | 違い |
|---|---|---|
| あなたの本業・バイト | `earn` 系（career:80、pt:169、shift_now:243、pt_pay:249）、`engine.go_parttime:5282` | シフト判定が earn と app.js:4922 の両方（→16） |
| 内職（パズル） | `engine.task_start:5470` / `task_finish:5633`、`puzzles.pay:1120` | →20 |
| 頼まれごと・単発 | `earn.gig_done:335` / `favor_done:452`、`askhelp.pay:319` | 報酬の決め方が別 |
| 相手の収入 | `purse.close:204` / `income:177`、`life.work_pay:284` / `work_hours:261` | 相手側は日締め、あなた側は都度 |
| 閉じていた間の仕事 | `offline._work:683` / `_coworkers:719` | →7 |
| 株 | `market.step:162` / `trade:268`、`life.tick_world:186` | 市場の時計が life と market の両方 |

- わざとか偶然か: 相手の日締めとあなたの都度は、見える範囲の違いとしてわざとの可能性。報酬精算の分散は偶然寄り。
- 統一したときの例外: 入金を life.move 1本に（→4 と同時）。例外は日締め（相手）とシフト（時刻固定）。
- 影響: お金タブ・仕事画面。test_earn.py、test_earn2.py、test_earn3.py、test_purse.py、test_market.py、test_side_job_tire.py。
- 重さ: 中。

##### 20. ゲーム／パズルの手・終局・報酬（6道・中）

| 道 | 関数 | 違い |
|---|---|---|
| 対戦ゲームの入口 | `games.start:513` / `move:636` / `quit:763` / `can_play:505` | 種類ごとの `_move_*` が約15（yakyuken、acchimuite、mahjong、mj4、dfg、board、yacht、numeron、speed、cards、poker、blackjack、koikoi、concentration、doubt、oldmaid） |
| 盤ゲームの芯 | `boardgames` 系、`games._board_*`（1437-1511） | チェス・将棋は芯を分離済み（#20・#21）。バックギャモンは対象外 |
| パズルの入口 | `puzzles.move:1095` / `solved:1101` / `progress:1105` / `view:1109` / `pay:1120` | 種類ごとに new/move/solved/progress/view の5点セットが11種。入口は統一寄り |
| フリー卓 | `freetable.move:357` / `start:196` / `_finish:308` / `check:399` | games とは別の卓管理 |
| 終局・報酬 | `games._round_end:1772` / `_mj4_finish:1178` / `_dfg_finish:1349`、`puzzles.pay:1120` / `base_pay:1115` | 勝敗の効き（機嫌・罰・お金）が種類ごとに別 |
| 記録・成績 | `games._record:201` / `stats:252` / `_save:284`、app.js の成績表示 | 保存先が games 内 |

- わざとか偶然か: ゲームごとのルールが別なのは必然。入口・終局・報酬・記録の型が games/freetable/puzzles で3通りなのは偶然寄り。ただし盤ゲームの芯分離（#20-#22）の方向と合わせる必要がある。
- 統一したときの例外: 「始める・手・終局・報酬・記録」の型1本＋ルールは種類ごと。例外は脱衣等の演出と卓代。
- 影響: ゲームタブ・内職。test_minigames.py、test_puzzles.py、test_freetable.py、test_table.py、test_game_place.py。
- 重さ: 中。

---

##### 統一済みで1本になっているもの（再調査不要）

短く挙げる。段2で触る場合は例外の確認だけでよい。

1. **食事の本体**: `body.meal_begin:642`→`meal_tick:705`→`meal_end:724`。例外は店の外食（dine）。入口の残りは第8種。
2. **経路計算**: `geo.leg:325`。移動の状態遷移は別（第2種）。
3. **画像プロンプトの本体と生成投入**: `engine.build_prompt:1457`、`engine._present_image:3864`。用途別テンプレートは第14種。
4. **効果の適用**: `engine.apply_effects:1765`（飽和・慣れ・clamp）。直接代入の漏れは第12種。
5. **条件式の判定**: `cond.check:63` / `cond.count:36`。反応選択・タグ・可否で共通。
6. **ファイル入出力**: `store.load:66` / `save:83`。rec/save の型は第15種。
7. **書き出しの秘密除外**: `transfer.strip_secrets:71`。#5 で往復テスト済み。
8. **コマンド可否の正**: `engine.available:1796` の ok/why。画面側の漏れは第16種。
9. **パズルの入口**: `puzzles.move/solved/progress/view/pay` の振り分け。種類ごとの5点セットは第20種。

##### 段2の進め方への申し送り（判断はユーザー）

- 大きい順: 第7種（閉じていた間）・第1種（判定）・第10種（電話/対面）・第6種（時間）・第4種（払う）・第16種（画面可否）。
- 機械的に寄せやすく効果が見えやすい順: 第16種（画面の直判定をサーバーへ）、第4種の直接代入、第13種の時刻整形、第17種の pending/respond の土台。
- 干渉注意: 第5種は F35・F34 と同じファイル。第20種は盤ゲーム芯（#20-#22）の取り込み後。第15種はセーブ互換。第1・3・6種は互いに干渉しやすいため同時進行しない。
- どの種類から進めるかは、この一覧を見てユーザーと決める（REMAINING F32 の段2の定めどおり）。

### F34 キャラの行動を日数・回数の一律の線で決めているメタ判定をなくす — 中〜重

- 状態: 未着手・追加 12/07（ユーザー「こういうメタ的な判定は厳禁」「この話に限らず」。同居の持ちかけの「付き合って 30 日から」（`love.LIVE_AFTER`）を受けて。そこは 12/07 に外し済み）。まとまり S116（群 5）。
- 考え方: 言い出す・受ける・やめるかどうかは、そのときの値（恋心・好感度・信頼・機嫌など）と性格の連続値で決める。経った時間を考えに入れるなら、薄れていく記憶のような連続値の一項（性格で重みが変わる）にし、「○日たつまで言わない」のような一律のしきい値にしない。
- 候補（12/07 に定数を拾っただけ。中身は未確認。データの保存期間などメタでないものも混じる）:
  - `core/love.py`: `YOU_NO_SPAN`（断られたら 30 日は言わない）・`HELD_SPAN`（保留 14 日で「もういい」）・`NO_SPAN`・`FB_SPAN`（30 日で忘れる窓）・`FW_WAIT`（5 日でメッセージで伝える）・`COLD_DAYS`（冷えた日 5 日で別れのくじ）
  - `core/regard.py`: `PROBE_GAP`・`ASK_GAP`・`TEST_GAP`・`FREE_ASK_GAP`・`FREE_ASK_TOLD`・`ODD_KEEP`
  - `core/moving.py`: `GAP`（越してから 365 日は越さない）・`TELL_SPAN`・`ASK_SPAN`
  - 回数を数える窓: `core/appoint.py`（`MOVE_SPAN`・`LATE_SPAN`・`HER_SPAN`）・`core/manners.py`（`SINGLE_SPAN`）・`core/parting.py`（`CUT_SPAN`）・`core/peers.py`（`JEALOUS_SPAN`）・`core/rivalview.py`（`ASK_SPAN`）・`core/stance.py`（`RUN_SPAN`）・`core/shoesin.py`（`ASK_WIN`）
  - `core/asktalk.py`（`REPAY_ASK_SPAN`・`SELF_REPAY_AFTER`）・`core/cookby.py`（`NIBBLE_FORGET`）
  - 働きかけの `cooldown_h`（`defaults/approaches.json`）。キャラから言い出す間隔なので同じ問題になりうる。
- 段 1: 済み（12/18 muse。下の一覧。分類は分類案で、判断は開発側）。段 2: 置き換える（連続値・性格の重み）。
- 遡及: 候補ごとに判断（記録の形を変えるなら一度だけ移す）。
- テスト: 置き換えた判定ごとに、性格・値で時期がばらつく（一律の日に固まらない）ことを確かめる。


#### 段1の洗い出し一覧（12/18 muse・読むだけ。判断は開発側）

#### F34（S116 日数・回数で区切るメタ判定）洗い出し段1

対象: `~/workspace/comfy_life_review/backgammon-core/`（main `d874f82` 相当と指示されたコピー）。`core/backgammon.py` は未マージPR #22の追加なので対象外。その他 `core/` と `defaults/*.json` が対象。原文は同フォルダ `docs/REMAINING.md` のF34節と表の行。

##### 注意（網羅性について）

- **網羅性は保証できない。「見つからなかった」は「無い」ではない。** 本書は機械的抽出と候補定数の使用箇所の読解による洗い出しであり、比較行すべてを同じ深さで意味確認したわけではない。特に、条件式の奥に埋まった数値、JSON側の条件文字列（`when` 等）の中の回数・時間条件、セリフ選択だけに効く段は取りこぼしがありうる。
- 分類はすべて**分類案**である。気持ちの線か、作りの都合の線か、保存・表示などメタでないものかの最終判断は開発側に残す。同じ定数でも両面を持つものは、その旨を根拠に書いたうえで主たる寄りで数えた。
- 置き換え案は案に留める。共通の型は「経過時間で薄れる記憶量（半減期は性格で変える）×恋心・好感度・信頼・機嫌・依存度・慎重さ・根に持つ度合い等の重み」を、言い出す見込み・受ける気持ちの点・やめる見込みへ連続量として入れる形であり、各項目では何の記憶量・何の重みかを具体化した。日数を長く／短くするだけの案は置き換えにならないので書いていない。
- 件数の数え方: 見出し1つを1件とする。同じ定数の複数使用箇所は1件にまとめ、似た仕組みを束ねた見出しでは束ねた範囲を明記した。したがって件数は「仕組みの数」の目安であり、定数・比較行の総数ではない。
- コードは変更していない。対象コード・テストは実行していない。gitコマンドも使っていない。

##### 走査方法

- 対象 `core/*.py` は `backgammon.py` を除いて121ファイル、合計63,413行。
- 数値を含む大文字定数の定義をテキスト抽出した（約759件）。時間・日数・回数らしい識別子や `86400`、`3600`、`DAY`、`_SPAN`、`_GAP`、`_WAIT`、`_KEEP`、`cooldown` を含む比較行は1,015件、`len(...)` と数値の比較は252件、`now - ... < ...` 型の窓・保持期間らしい行は215件あった。日付文字列の一致による「1日に1回」型も別途検索した。
- `defaults/*.json` は時間・間隔・回数らしいキー名を再帰的に数えた。`actions.json`: `cooldown` 116件・`minutes` 23件。`approaches.json`: `cooldown_h` 78件・`min_pref` 11件・`wait_minutes` 11件。`events.json`: `cooldown_h` 21件。`world.json`、`intimacy.json` にも時間パラメータがある。
- F34節の候補定数は定義だけでなく全使用箇所を検索して効き先を読んだ。候補外も、定数名・比較・窓・回数条件から拾い、気持ちに直結するものを優先して使用箇所を読んだ。
- テストは `tools/test_*.py` 281件から、定数名の直接参照とモジュール名対応で挙げた。本文を読んでいないものは「関わる見込み」として扱い、断定していない。定数名を直接参照していたのは `FW_WAIT`（`test_love_value.py`）、`COLD_DAYS`（`test_circle_romance.py`）、`TEST_GAP`（`test_regard_test.py`）、`REPAY_ASK_SPAN`（`test_asktalk.py`）、`renotice`（`test_call_company.py`）など少数だった。

##### 件数と分類案の内訳

全105件（見出し001〜105）。分類案の内訳は、気持ち寄り74件、作り寄り27件、保存・表示等（メタでない）4件。F34節の候補は001〜006、008〜012、018〜020、022〜024、030、036、039、041、043〜046、048、050〜052に含まれ、候補外で拾ったものが残りである。似た仕組みを束ねた見出し（特に088以降と103〜105）では、1件の中に複数の定数・条件が入っている。

##### F34の考え方（原文の要約）

言い出す・受ける・やめるかどうかは、そのときの値（恋心・好感度・信頼・機嫌など）と性格の連続値で決める。経った時間を考えに入れるなら、薄れていく記憶のような連続値の一項にし、性格で重みが変わる形にする。「○日たつまで言わない」のような一律のしきい値にしない。同居の持ちかけの「付き合って30日から」（`love.LIVE_AFTER`）は12/07に外し済みで、本項目はそこから広げた洗い出しである。段1は候補を読み、メタの線かを分けて一覧を書く段階。段2で連続値・性格の重みへ置き換える。テスト方針は、置き換えた判定ごとに、性格・値で時期がばらつき、一律の日に固まらないことを確かめること。

---

#### 一覧

##### core/love.py（F34節の候補）

###### 001. `YOU_NO_SPAN` — 断られてから30日は告白も同居も言い出さない
- 場所・条件: `core/love.py:49` `YOU_NO_SPAN = 30 * DAY`。`love.py:333` 相手から告白したいかを見る `want()`、`love.py:344` 一緒に住みたいかを見る `live_want()` で、あなたに断られてから30日未満なら候補にならない。`love.py:419` 同居を保留された場合は `you_no_live = now - YOU_NO_SPAN + 7 * DAY` と置くため実質「1週間は言わない」になる。
- 区切るもの／ほかの道との違い: 言い出すかどうかそのもの。恋心・好感度・信頼・見立て・性格の言い出しやすさは別にあるが、この期間中は値によらず完全に止まる。対照的に同居の線 `live_line()`（後述）は付き合いの短さを指数で薄れる量として恋心の線へ足しており、硬い解禁日を持たない。
- 分類案: 気持ち寄り。根拠は、断られた直後に言い出さないのは相手の気持ちの話であり、期間中は値がどれだけ高くてもゼロになる点が「○日たつまで言わない」の典型だからである。
- 置き換え案: 「断られた記憶量」を半減期つきで薄れさせ、言い出す見込み・恋心の線へ引く。半減期と重みは慎重さ・依存度・恋心の強さで変える。保留の1週間も同じ記憶量の小さい初期値で表す。
- 関わるテスト: `tools/test_love.py`、`tools/test_love_value.py`（見込み）。

###### 002. `HELD_SPAN` — 告白の保留は14日で期待から諦めへ切り替わる
- 場所・条件: `core/love.py:48` `HELD_SPAN = 14 * DAY`。`love.py:285` 相手が告白しあなたが保留して14日以内なら、あなたからの告白を受ける気持ち `score()` に `HELD_BONUS = 15.0` が付く。`love.py:451` 日締めで保留から14日以上たてば「もういい」と言い `you_no` を現在時刻に置くため、その後さらに `YOU_NO_SPAN` の30日止まる。機嫌・好感度も少し下がる。
- 区切るもの／ほかの道との違い: 保留への期待の有無と、諦める言い出し。14日目までは加点が満額、過ぎた途端に消えて諦め側へ跳ぶ。恋心自体は時間で滑らかに寄る作り（`love.py:58-65`）なのに、保留だけ段になっている。
- 分類案: 気持ち寄り。根拠は、待つ気持ち・諦める気持ちの切り替えを暦日で一律に決めているからである。
- 置き換え案: 保留の新しさを薄れる期待量にし、`score()` への加点をその量に比例させる。諦めの言い出しは、期待量が下がり恋心・機嫌・依存度で重み付けした見込みが上がる形にする。
- 関わるテスト: `tools/test_love.py`、`tools/test_love_value.py`（見込み）。

###### 003. `NO_SPAN` — 告白を断った回数は30日で急に忘れる
- 場所・条件: `core/love.py:45` `NO_SPAN = 30 * DAY`。`love.py:274` `_recent_no()` が30日以内の「あなたの告白を断った時刻」だけを残し、`love.py:284` `score()` で件数×`NO_STEP = 12.0` を引く。`love.py:432`、449行付近で記録は直近5件までにも切られる。
- 区切るもの／ほかの道との違い: 受ける気持ちへの減点。件数自体は連続的な減点に使われているが、30日を境に1件分の12点が急に消える。回数の上限5件も同様に硬い。
- 分類案: 気持ち寄り。根拠は、断った記憶が受ける気持ちに効く部分であり、消え方が段だからである。記録の件数上限だけは保存寄り。
- 置き換え案: 断った出来事ごとに増えて半減期で薄れる「断り記憶量」にし、減点をその量に比例させる。半減期は根に持つ度合い・慎重さで変える。
- 関わるテスト: `tools/test_love.py`、`tools/test_love_value.py`（見込み）。

###### 004. `FB_SPAN` — 友達⇔恋愛の往復は30日で忘れる／付き合って30日未満の別れは追加で信頼が削れる
- 場所・条件: `core/love.py:76` `FB_SPAN, FB_STEP = 30 * DAY, 10.0`。`love.py:219` 30日以内の往復だけを数え、`love.py:284` `score()` で件数×10点を引く。`love.py:335` 相手から告白する恋心の線にも件数×10点を足す。`love.py:259` 付き合ってから30日未満で友達に戻ると信頼が削れ、30日を過ぎるとこの追加分はない。`love.py:234-236` 友達に戻って間もなく再び付き合う場合も30日以内の往復件数で信頼が削れる。
- 区切るもの／ほかの道との違い: 受ける気持ち・言い出す線・信頼の削れ。往復の記憶が30日で急に消え、「付き合いの短さ」も30日で段になる。`live_line()` が付き合いの短さを連続量で扱っているのと対照的である。
- 分類案: 気持ち寄り。根拠は、不安定さの記憶と短い付き合いへの受け取りを日数で区切っているからである。
- 置き換え案: 往復ごとに増えて薄れる不安定さの記憶量にし、減点・線への上乗せを比例させる。短い付き合いでの別れの追加分は、付き合い期間の短さを指数で薄れる量にする（`live_line()` と同じ型）。
- 関わるテスト: `tools/test_love.py`、`tools/test_love_value.py`（見込み）。

###### 005. `FW_WAIT` — 「友達に戻りたい」は言えないまま5日でメッセージ送信へ切り替わる
- 場所・条件: `core/love.py:78` `FW_WAIT = 5 * DAY`。`love.py:481-486` 友達に戻りたいと思っているが会って言えないまま5日たつと、メッセージで伝えて関係を終わらせる。
- 区切るもの／ほかの道との違い: 伝える手段と時期。会えるかどうかや気持ちの強さで時期は変わらず、5日で送信へ切り替わる。
- 分類案: 気持ち寄り。根拠は、言い出せずにいる気持ちが行動へ移る時期を一律の日数で決めているからである。会えない事情の扱いは作り側の面もある。
- 置き換え案: 言えないまま抱えた量を日ごとに積み、恋心の低さ・慎重さ・依存度で重み付けした見込みでメッセージ送信へ移る形にする。
- 関わるテスト: `tools/test_love_value.py`（定数名の直接参照あり）。

###### 006. `COLD_DAYS` — 冷えた日が連続5日で切り出しのくじが始まる
- 場所・条件: `core/love.py:50` `COLD_DAYS, SPLIT_P = 5, 0.06`。`love.py:458-461` 冷えた日かどうかは恋心・好感度・見立ての値で決まる。`love.py:490-492` 冷えた日が連続5日以上になると、1日あたり `0.06 × max(0.3, 1 - 0.6 × 依存度)` のくじで相手から切り出す。冷えた日でなくなると回数は消える。
- 区切るもの／ほかの道との違い: 切り出すかどうか。値で冷たさを見る部分と、5日という一律の開始線が組み合わさっている。開始後は依存度で見込みが変わるが、開始日自体は性格・値で変わらない。
- 分類案: 気持ち寄り。根拠は、冷え切って切り出す気持ちの開始を連続日数で区切っているからである。
- 置き換え案: 冷たさの深さ×日数で積もる量にし、切り出し見込みをその量と依存度・恋心で連続に上げる。冷えた日でない日に量が少しずつ戻る形にすると、回数の全消去も避けられる。
- 関わるテスト: `tools/test_circle_romance.py`（定数名の直接参照あり）、`tools/test_love.py`（見込み）。

###### 007. 告白保留への返事は1〜4日後の日締め（乱数のみ）
- 場所・条件: `core/love.py:430` あなたの告白を保留した場合、返事は1〜4日後の日締め。
- 区切るもの／ほかの道との違い: 返事の時期。乱数で散らしてはいるが、性格・値では変わらない。F34節の候補外だが、同じ「時期を日数で決める」型である。
- 分類案: 気持ち寄り。根拠は、考える時間の長さが気持ちの話でありながら一律の分布だからである。日締め処理に寄せる都合は作り側の面。
- 置き換え案: 迷いの量（恋心と線の近さ）・慎重さで返事までの見込みの速さを変える。
- 関わるテスト: `tools/test_love.py`（見込み）。

##### core/regard.py（F34節の候補ほか）

###### 008. `PROBE_GAP` — 思われていないと感じても探りは3日に1回まで
- 場所・条件: `core/regard.py:39` `PROBE_GAP = 3 * 86400`。`regard.py:634-640` 思われていないと感じる度合い `hold` が0.3以上でも、前回の探りから3日未満なら探りを入れない。3日後は `0.7 × hold` のくじ。
- 区切るもの／ほかの道との違い: 探りを入れるかどうか。不安の強さはくじに入るが、間隔そのものは一律。
- 分類案: 気持ち寄り。根拠は、不安から探る行動の間隔を気持ちの強さによらず区切っているからである。
- 置き換え案: 前回の探りからの経過で戻る「探りたさ」を、`hold` と依存度・慎重さで重み付けして見込みに入れる。
- 関わるテスト: `tools/test_regard.py`（見込み）。

###### 009. `ODD_KEEP` — 「いつもと違う」に気づいて3日を過ぎると聞かなくなる
- 場所・条件: `core/regard.py:102` `ODD_KEEP = 3 * 86400`。`regard.py:544-558` 気づいてから3日を過ぎると「何かあった？」と聞かなくなる。好感度40未満でも聞かない条件がある。
- 区切るもの／ほかの道との違い: 聞くかどうかの鮮度。気づいたことの記憶が3日で急に切れる。
- 分類案: 気持ち寄り。根拠は、気にかけ続ける期間を一律に区切っているからである。
- 置き換え案: 気づきの鮮度を薄れる量にし、聞く見込みへ好感度・心配しやすさの重みで入れる。
- 関わるテスト: `tools/test_regard.py`、`tools/test_habit.py`（見込み）。

###### 010. `ASK_GAP` — 「何かあった？」は3日に1回まで
- 場所・条件: `core/regard.py:103` `ASK_GAP = 3 * 86400`。`regard.py:544-558` 前に聞いてから3日未満なら聞かない。
- 区切るもの／ほかの道との違い: 聞く間隔。009の鮮度と合わせて、聞ける窓が二重に硬い。
- 分類案: 気持ち寄り。根拠は、遠慮・しつこさの感覚を間隔で一律に表しているからである。
- 置き換え案: 聞いた記憶量が薄れるにつれて聞く見込みが戻る形にし、遠慮の強さで半減期を変える。
- 関わるテスト: `tools/test_regard.py`（見込み）。

###### 011. `TEST_GAP` — わざと返事を遅らせる試しは2日に1回まで
- 場所・条件: `core/regard.py:117` `TEST_GAP = 2 * 86400`。`regard.py:602-608` 試しは `hold` と性格係数で見込みが決まるが、前回から2日未満なら見込み0。
- 区切るもの／ほかの道との違い: 試すかどうか。性格差は見込み側にあり、間隔は一律。
- 分類案: 気持ち寄り。根拠は、試したい気持ちの再発間隔を区切っているからである。
- 置き換え案: 試した記憶量の薄れで見込みが戻る形にし、性格係数を半減期側にも効かせる。
- 関わるテスト: `tools/test_regard_test.py`（定数名の直接参照あり）。

###### 012. `FREE_ASK_GAP` / `FREE_ASK_TOLD` — 「いつなら空いてる？」は21日／伝えてもらって30日は聞かない
- 場所・条件: `core/regard.py:128` `FREE_ASK_GAP = 21 * 86400`、`regard.py:129` `FREE_ASK_TOLD = 30 * 86400`。`regard.py:483-490` 前回聞いてから21日未満、または伝えてもらってから30日未満なら聞かない。誘いが合わなかった記録の重さが1.5未満でも聞かず、最後は性格の `approach` でくじを引く。
- 区切るもの／ほかの道との違い: 再質問の解禁日。必要性の値はあるが、解禁日は一律。
- 分類案: 気持ち寄り。根拠は、聞き直す遠慮の期間を日数で区切っているからである。予定情報の鮮度という作り側の面もある。
- 置き換え案: 聞いた・伝えてもらった記憶量の薄れと、誘いが合わない重さ・`approach` で見込みを決める。
- 関わるテスト: `tools/test_free_learn.py`、`tools/test_regard.py`（見込み）。

###### 013. `DAY_CAP` — 見立てが1日に動く幅の上限（暦日で枠が戻る）
- 場所・条件: `core/regard.py:37` `DAY_CAP = {"+": 6.0, "-": 10.0}`。見立てが1日に動く幅の上限で、日付が変わると枠が戻る。
- 区切るもの／ほかの道との違い: 気持ちの変化速度。値の動き自体は連続だが、枠の回復が暦日の境目で段になる。
- 分類案: 作り寄り。根拠は、変化速度を抑えるための上限であり、暦日で戻るのは処理の区切りだからである。ただし「1日で考えはそこまで変わらない」という気持ちの表現とも読める。
- 置き換え案: 枠を時間で少しずつ戻る量にし、戻る速さを性格で変える。
- 関わるテスト: `tools/test_regard.py`（見込み）。

###### 014. `HABIT_MIN` / `ODD_MIN` / `FREE_MIN` — 記録・待ち・空き時間の「使う／使わない」の線
- 場所・条件: `core/regard.py:93` `HABIT_MIN = 4.0`（あなたの返信の癖の記録が4未満ならその時間帯では判断しない）、`regard.py:101` `ODD_MIN = 20.0`（20分未満の待ちは「いつもと違う」と言わない）、`regard.py:123` `FREE_MIN = 1.5`（空いている時間の記録が1.5未満なら寄せない）。
- 区切るもの／ほかの道との違い: 判断材料として使うかどうか。記録自体は薄れる連続値（`HABIT_DECAY = 0.97`、`HABIT_HALF = 30 * 86400`）だが、使う・使わないの線がある。
- 分類案: 作り寄り。根拠は、材料不足で誤判定しないための下限であり、気持ちそのものの線ではないからである。ただし20分の待ちを気にしないかどうかは気持ちにも触れる。
- 置き換え案: 線で切らず、記録量・待ち時間に比例する重みで判断へ入れる。
- 関わるテスト: `tools/test_habit.py`、`tools/test_free_learn.py`（見込み）。

###### 015. 会わない間隔3日から `no_contact`（重さは連続、開始は段）
- 場所・条件: `core/regard.py:245-249` 日締めで、24時間以内に会っていれば `met_day`、会わない間隔 `gap >= 3` 日なら `no_contact`。後者の重さは `min(2.0, gap / 5.0)` と連続だが開始は3日。
- 区切るもの／ほかの道との違い: 連絡のなさへの受け取り。重さは日数に比例するのに、3日未満は0である。
- 分類案: 気持ち寄り。根拠は、寂しさ・不安の立ち上がりを日数で区切っているからである。
- 置き換え案: 間隔に比例する量を0日から滑らかに立ち上げ、依存度・寂しさで重みを変える。
- 関わるテスト: `tools/test_regard.py`（見込み）。

###### 016. 返信の遅さの倍率の段（1.5倍まで通常、3倍超かつ20分以上で異常）
- 場所・条件: `core/regard.py:308-312` 返信の遅さがふだんの1.5倍までなら通常、3倍超かつ20分以上なら異常。
- 区切るもの／ほかの道との違い: 遅さの受け取り。倍率の段で受け取りが切り替わる。ふだんの癖自体は薄れる記録で連続的に持っている。
- 分類案: 気持ち寄り。根拠は、遅いと感じるかどうかを倍率の段で決めているからである。
- 置き換え案: 倍率と絶対時間から連続の「いつもと違う度合い」を作り、性格の心配しやすさで重みを変える。
- 関わるテスト: `tools/test_habit.py`、`tools/test_regard.py`（見込み）。

###### 017. 誘いを引っ込める時刻は3〜10時間の乱数
- 場所・条件: `core/regard.py:622-627` 誘いを引っ込める時刻は3〜10時間の乱数。`hold` と性格で引っ込める見込みは変わるが、時刻の分布は一律。
- 区切るもの／ほかの道との違い: 引っ込める時期。見込み側に性格差があり、時期側にない。
- 分類案: 気持ち寄り。根拠は、待ちきれなさの時期を一律の分布で決めているからである。
- 置き換え案: 待つ間の不安の積もりを `hold`・依存度で速くし、見込みが時間で上がる形にする。
- 関わるテスト: `tools/test_regard.py`（見込み）。

##### core/moving.py（F34節の候補ほか）

###### 018. `GAP` — 自分の都合の引っ越しは前回から365日たたないと始まらない
- 場所・条件: `core/moving.py:20` `GAP = 365 * DAY`。`moving.py:218` 前回越してから365日以上たたないと判定が始まらない。その後の1日あたりの見込み `chance()` は暮らし方と性格の慎重さで変わる。
- 区切るもの／ほかの道との違い: 引っ越しを考えるかどうか。理由や家賃の苦しさは解禁日に効かない。
- 分類案: 気持ち寄り。根拠は、腰の重さ・落ち着きを一律の年数で表しているからである。生活イベントの頻度抑制という作り側の面もある。
- 置き換え案: 越してからの経過で薄れる「越したばかり」量と、家賃の苦しさ・慎重さで見込みを決める。
- 関わるテスト: `tools/test_moving.py`（見込み）。

###### 019. `TELL_SPAN` — 新しい家を教えてくれるのは最後の接触から7日未満だけ
- 場所・条件: `core/moving.py:23` `TELL_SPAN = 7 * DAY`。`moving.py:221-227` 家に行ける仲で新しい家を知らない場合、最後の接触から7日未満の間だけ、相手から場所を教えてくれるくじがある。確率は信頼・好感度・慎重さで変わるが、7日を過ぎるとその道自体が消える。
- 区切るもの／ほかの道との違い: 教えてくれる機会の有無。確率側に値の差があり、窓側にない。
- 分類案: 気持ち寄り。根拠は、言い出す機会の鮮度を日数で区切っているからである。
- 置き換え案: 接触からの経過で薄れる鮮度量を見込みへ比例させる。
- 関わるテスト: `tools/test_moving.py`（見込み）。

###### 020. `ASK_SPAN` — 家の場所を7日以内に2回聞くと必ず苛立ち側
- 場所・条件: `core/moving.py:24` `ASK_SPAN = 7 * DAY`。`moving.py:323-326` 7日以内に前回があれば必ず「この前も聞かれましたよね」という苛立ち側になる。前回がなければ信頼・好感度・慎重さで教えてくれる確率が決まる。
- 区切るもの／ほかの道との違い: 聞かれたことへの受け取り。7日以内の2回目かどうかで結果が硬く切り替わる。
- 分類案: 気持ち寄り。根拠は、しつこさへの苛立ちを窓と回数で決めているからである。
- 置き換え案: 聞かれた記憶量の薄れと、信頼・慎重さで苛立ち見込みを連続に変える。
- 関わるテスト: `tools/test_moving.py`（見込み）。

###### 021. 引っ越しまでの日数と同居準備の延期上限（乱数・回数上限）
- 場所・条件: `core/moving.py:21` 引っ越し決定から当日までの日数は種類ごとに14〜40日、3〜21日、2〜5日の乱数（同居の場合は慎重さで少しずれる）。`moving.py:236-239` 同居準備の延期は延期回数が2回未満のときだけ1日あたり3%で起き、3〜7日延びる。
- 区切るもの／ほかの道との違い: 準備期間と延期の可否。日数はほぼ乱数、延期は回数上限がある。
- 分類案: 作り寄り。根拠は、段取りの期間と無限延期の防止であり、気持ちの線ではないからである。ただし同居準備の腰の重さは気持ちにも触れる。
- 置き換え案: 延期見込みを延期した記憶量と慎重さ・好感度で連続に下げる。準備日数は慎重さで分布をずらす。
- 関わるテスト: `tools/test_moving.py`（見込み）。

##### core/appoint.py（F34節の候補ほか）

###### 022. `MOVE_SPAN` — 約束の変更・取りやめは21日で忘れる
- 場所・条件: `core/appoint.py:65` `MOVE_SPAN = 21 * 86400`。`appoint.py:1267` あなたが約束を動かした・取りやめた時刻を21日だけ残す。`appoint.py:1280-1281` 変更・取りやめの受け取りにくさに、21日以内の回数×0.12を足す。
- 区切るもの／ほかの道との違い: 受け取りにくさ。回数分は線形だが、21日で急に消える。
- 分類案: 気持ち寄り。根拠は、約束を軽く扱われた記憶の消え方だからである。
- 置き換え案: 変更・取りやめごとに増えて薄れる記憶量にし、根に持つ度合い・信頼で重みを変える。
- 関わるテスト: `tools/test_appoint_change.py`、`tools/test_appoint.py`（見込み）。

###### 023. `LATE_SPAN` — 遅れると伝えた回数は30日で忘れる
- 場所・条件: `core/appoint.py:82` `LATE_SPAN = 30 * 86400`。`appoint.py:1531` 遅れると伝えた時刻を30日残す。`appoint.py:1552` 受け取りにくさに30日以内の過去回数×0.2を足す。同じ約束での伝え直しも別に0.25ずつ足す。
- 区切るもの／ほかの道との違い: 遅れ連絡への受け取り。30日で1回分が急に消える。
- 分類案: 気持ち寄り。根拠は022と同じく、繰り返しへの苛立ちの記憶だからである。
- 置き換え案: 遅れ連絡の記憶量を薄れさせ、時間に几帳面な性格ほど重くする。
- 関わるテスト: `tools/test_appoint_late.py`（見込み）。

###### 024. `HER_SPAN` — 相手が遅れた・取りやめた等の回数を30日数えて直前取りやめを抑える
- 場所・条件: `core/appoint.py:84` `HER_SPAN = 30 * 86400`。`appoint.py:607-614` 相手が遅れた・取りやめた・変えた・切り上げた回数を30日数える。`appoint.py:641-642` 直前の取りやめ見込みに `0.5 ** 回数` を掛ける。`parting.py` の `CUT_SPAN`（038）も同じ記録へ加わる場合がある。
- 区切るもの／ほかの道との違い: 相手側の出来事の連続発生。回数で見込みが半分ずつ下がる形は連続的だが、30日で急に戻る。
- 分類案: 作り寄り。根拠は、相手の気持ちというより同じ出来事が続かないようにする抑制に読めるからである。ただし「最近よく取りやめているから今回は行く」という自制とも読め、判断は残す。
- 置き換え案: 取りやめた記憶量の薄れで抑制を連続に戻し、慎重さ・好感度で重みを変える。
- 関わるテスト: `tools/test_appoint.py`（見込み）。

###### 025. `COUNTER_MAX` — 誘いへの代替案のやりとりは合計3回まで
- 場所・条件: `core/appoint.py:52` `COUNTER_MAX = 3`。誘いへの「別の日時なら」のやりとりは合計3回までで、4回目以降は代替案を出さない。
- 区切るもの／ほかの道との違い: 粘るかどうか。相手の粘り・機嫌・仲では変わらない。
- 分類案: 作り寄り。根拠は、会話の打ち切りとして読めるからである。ただし諦めの早さは気持ちにも触れる。
- 置き換え案: やりとりの回数と機嫌・好感度・性格の粘りで、代替案を出す見込みを連続に下げる。
- 関わるテスト: `tools/test_appoint.py`（見込み）。

###### 026. `NOW_STALE` / `NOW_ASK_SPAN` — 「今から家に行っていい？」の90分と、断られた回数の6時間窓
- 場所・条件: `core/appoint.py:74-75` `NOW_STALE = 90 * 60`、`NOW_ASK_SPAN = 6 * 3600`。「今から」を90分より遅れて読むと、もう「今から」ではないとして断る。6時間以内に断られた回数×0.15だけ受ける見込みが下がり、断る場合の機嫌低下も付く。
- 区切るもの／ほかの道との違い: 受けるかどうかと機嫌。90分は言葉の意味の鮮度、6時間窓はしつこさの記憶で、どちらも段で消える。
- 分類案: 気持ち寄り。根拠は、断り続けられることへの受け取りが窓で区切られているからである。90分の方は場面の意味の区切りで作り寄りの面もある。
- 置き換え案: 断られた記憶量を薄れさせ、機嫌・好感度で重みを変える。鮮度は経過時間で受ける見込みを滑らかに下げる。
- 関わるテスト: `tools/test_visit_now.py`（見込み）。

###### 027. 約束まわりの時刻の段（通知15分前・すっぽかし45分・遅刻10分・待ち30分・訪問扱い3時間前ほか）
- 場所・条件: `core/appoint.py:47-51` 約束前15分の通知、45分過ぎたらすっぽかし、10分超の遅刻で機嫌、相手が来ないとき30分待って諦める、3時間前から訪問扱い。`appoint.py:80-81` 遅れると伝えた見込みから20分待つ、10分以内なら伝えたとおり。
- 区切るもの／ほかの道との違い: 場面の進行と機嫌の動き。時刻の段で扱いが切り替わる。
- 分類案: 作り寄り。根拠は、約束という制度・場面管理の区切りが中心だからである。ただし遅刻への機嫌・待ちきれなさは気持ちに触れる。
- 置き換え案: 遅刻・待ちの長さに比例する機嫌の動きにし、時間に几帳面な性格ほど重くする。通知・訪問扱いのような操作上の区切りは残す判断もありうる。
- 関わるテスト: `tools/test_appoint.py`、`tools/test_appoint_late.py`（見込み）。

###### 028. 変更・遅れ連絡を伝えた時期の悪さの段と「お互いさま」の30日
- 場所・条件: `core/appoint.py:1279` 変更を伝えた時期の悪さは、72時間以上前0、24時間以上0.1、6時間以上0.3、それ未満0.55という段。`appoint.py:1549` 遅れ連絡の時期も、60分以上前0、15分以上0.1、時刻前0.25、過ぎてから0.4以上という段。`appoint.py:1285` 相手が約束を動かしてから30日以内なら「お互いさま」として一律0.25軽くなり、30日で消える。
- 区切るもの／ほかの道との違い: 受け取りにくさの大きさ。残り時間に対して段で跳び、お互いさまも窓で消える。
- 分類案: 気持ち寄り。根拠は、直前ほど悪いという受け取りを段で表しているからである。
- 置き換え案: 残り時間の短さに比例する（あるいは指数で増える）悪さにし、お互いさまは相手の変更の記憶量の薄れで表す。
- 関わるテスト: `tools/test_appoint_change.py`、`tools/test_appoint_late.py`（見込み）。

###### 029. 返事待ちの誘いの期限と、頼まれごと・変更・直前取りやめの決める時刻
- 場所・条件: `core/appoint.py:1993-2008` 返事待ちの誘いは24時間、または約束時刻を過ぎると流れ、「今から」は `NOW_STALE + 3600`。相手の気持ちが下がる場合もある。`appoint.py:2014-2033` 頼まれごとは約束3時間前に4%で日がずれる・取りやめになる。`appoint.py:2034-2049` 自分優先な相手の変更は約束20時間前ごろに来る。`appoint.py:2055-2058` 直前の取りやめ判定は約束3時間前に一度決める。`appoint.py:303`、1164、1173、1206行付近で約束時刻は30分後から14日後まで。
- 区切るもの／ほかの道との違い: 誘いの有効期限と、相手側の出来事が起きる時刻。期限切れで気持ちが下がる部分は段である。
- 分類案: 作り寄り。根拠は、操作可能範囲と出来事の発生時刻の管理が中心だからである。流れたことへの気持ちの低下は気持ち寄りの面。
- 置き換え案: 返事待ちの重さを経過時間で連続に増やし（`react.py` の返事待ちと同型）、取りやめ・変更の見込みは約束までの残り時間で滑らかに変える。
- 関わるテスト: `tools/test_appoint.py`、`tools/test_favor_appoint.py`（見込み）。

##### core/manners.py（F34節の候補ほか）

###### 030. `SINGLE_SPAN` — 「付き合ってる人いるの？」は14日以内2回目で必ず苛立ち側
- 場所・条件: `core/manners.py:35` `SINGLE_SPAN = 14 * 86400`。`manners.py:340-343` 聞いた時刻を14日数える。`manners.py:490-493` 14日以内に前回があれば、2回目で必ず `ask_single_much` になり、機嫌・信頼が下がる。
- 区切るもの／ほかの道との違い: 聞かれたことへの受け取り。仲や性格で2回目の受け取りは変わらない。
- 分類案: 気持ち寄り。根拠は、詮索への苛立ちを窓と回数で決めているからである。
- 置き換え案: 聞かれた記憶量の薄れと、仲・慎重さで苛立ち見込みを連続に変える。
- 関わるテスト: `tools/test_manners.py`（見込み）。

###### 031. `APOLOGY_SPAN` — 謝罪・理由当ては4時間窓の回数で必ず苛立ち側になる
- 場所・条件: `core/manners.py:29` `APOLOGY_SPAN = 4 * 3600`。`manners.py:93`、123-124行で、4時間以内に受け入れられた謝罪が1回あれば次は `enough`、2回あれば `irritated`。`manners.py:100-103` 理由を選んで外した試行も4時間で数え、過去2回あれば次は必ず苛立たれる。`manners.py:149` 謝罪記録は24時間残るが判定窓は4時間で、保存と判定がずれている。
- 区切るもの／ほかの道との違い: 謝罪の受け取り。回数の段で必ず側が決まり、4時間で急に戻る。
- 分類案: 気持ち寄り。根拠は、謝りすぎへの苛立ちを回数と窓で決めているからである。
- 置き換え案: 謝罪・外しの記憶量を薄れさせ、機嫌・根に持つ度合いで苛立ち見込みを連続に変える。
- 関わるテスト: `tools/test_manners.py`、`tools/test_apology_scope.py`（見込み）。

###### 032. `LATE_AFTER` / `FAULT_DAYS` / `REPEAT_DAYS` — 謝罪対象の古さと、同じ失敗の14日窓
- 場所・条件: `core/manners.py:30` `LATE_AFTER = 12 * 3600`（謝る対象の出来事が12時間より前だと「今さら？」側。効き目は謝罪スコアでも分かれる）、`manners.py:31` `FAULT_DAYS = 4`（あなたのせいの理由は4日まで謝罪対象として見る）、`manners.py:32` `REPEAT_DAYS = 14`（同じ失敗の回数を14日数え、2回目以降は謝罪スコアから0.15ずつ引く。14日で消える）。`manners.py:171-174` 謝って受け入れられてから1日以内に同じことをすると「また」になる。
- 区切るもの／ほかの道との違い: 謝罪が届くかどうかとスコア。古さ・繰り返しの記憶が窓で切れる。
- 分類案: 気持ち寄り。根拠は、今さら感と「またやった」感の記憶だからである。対象の探索範囲は作り寄りの面。
- 置き換え案: 出来事の古さで薄れる謝罪の届きやすさと、失敗の記憶量で表す。
- 関わるテスト: `tools/test_apology_scope.py`、`tools/test_manners.py`（見込み）。

###### 033. `FAVOR_SPAN` / `THANKS_GRACE` / `DEEDS_QUIET` — お礼の心当たり24時間と、連絡を控える8時間
- 場所・条件: `core/manners.py:33` `FAVOR_SPAN = 24 * 3600`。お礼の心当たりは24時間以内なら新鮮（記録自体は48時間残る場合がある）。許してくれたことへのお礼も24時間で切り替わる。`THANKS_GRACE` も同じ24時間で、謝罪後の「ありがとう」1通目だけ連絡しすぎに数えない。`manners.py:34` `DEEDS_QUIET = 8 * 3600`。「態度で」許す場合、連絡しすぎなら8時間連絡を控えると理由が消える。`manners.py:187-193` 同じお礼の心当たりは6時間以内なら一つにまとめ、記録は最大12件。
- 区切るもの／ほかの道との違い: お礼の受け取りと、許しの条件。鮮度と静けさが窓で段になる。
- 分類案: 気持ち寄り。根拠は、お礼の新鮮さと「態度で示す」期間の感覚だからである。心当たりのまとめ・件数上限は保存寄り。
- 置き換え案: 心当たりの鮮度を薄れる量にし、静けさは連絡の記憶量が下がる速さで表す。
- 関わるテスト: `tools/test_told_thanks.py`、`tools/test_manners.py`（見込み）。

###### 034. スタンプ1時間・「今何してる？」12時間の回数で必ず「しすぎ」側
- 場所・条件: `core/manners.py:330-343` スタンプは1時間で数え過去2回以上なら `stamp_spam`、「今何してる？」は12時間で数え過去2回以上なら `what_doing_much`。誰といたかは電話側の数え方を使う（075）。
- 区切るもの／ほかの道との違い: 連絡の受け取り。回数の段で必ず側が決まり、窓で急に戻る。
- 分類案: 気持ち寄り。根拠は、しつこさへの苛立ちを回数と窓で決めているからである。
- 置き換え案: 連絡の記憶量を薄れさせ、我慢量（`bonds.tolerance()` のような連続値）と比べて見込みを決める。
- 関わるテスト: `tools/test_manners.py`、`tools/test_chat.py`（見込み）。

###### 035. あいさつの遅れ2時間と「大丈夫？」系の1日1回
- 場所・条件: `core/manners.py:38`、296-301行付近であいさつを読むのが2時間より遅れたら、同じ朝・夜かを見る。`manners.py:430-436` 「大丈夫？」系の `take_care_day` は1日に1回だけ効く型。
- 区切るもの／ほかの道との違い: 返事の種類と気遣いの効き目。暦日・時間の段で切り替わる。
- 分類案: 作り寄り。根拠は、文脈判定と効き目の重複防止が中心だからである。ただし気遣いが効くかどうかは気持ちに触れる。
- 置き換え案: あいさつの鮮度を薄れる量にし、気遣いの効き目は気遣われた記憶量で連続に鈍らせる。
- 関わるテスト: `tools/test_manners.py`（見込み）。

##### core/parting.py（F34節の候補ほか）

###### 036. `CUT_SPAN` — 相手から切り上げた回数を30日数えて切り上げを抑える
- 場所・条件: `core/parting.py:46` `CUT_SPAN = 30 * 86400`。`parting.py:169-170` 相手から切り上げた回数を30日数える。`parting.py:187` 切り上げ見込みに `0.5 ** 回数` を掛ける。`parting.py:298` 言い出したときに記録する。
- 区切るもの／ほかの道との違い: 切り上げるかどうか。024の `HER_SPAN` と同型で、30日で急に戻る。
- 分類案: 作り寄り。根拠は024と同じく、出来事の連続発生を抑える抑制に読めるからである。自制とも読め、判断は残す。
- 置き換え案: 切り上げた記憶量の薄れで抑制を連続に戻す。
- 関わるテスト: `tools/test_parting.py`（見込み）。

###### 037. `HOLD_SEC` — 引き止められたあと30分以内にもう一度帰ると言えば通る
- 場所・条件: `core/parting.py:41` `HOLD_SEC = 1800`。`parting.py:92-93` 引き止めの記録が同じ行動・同じ滞在で30分以内なら「引き止められている間」とみなす。`parting.py:163-166` 引き止めたときに記録し、そうでなければ消す。
- 区切るもの／ほかの道との違い: 帰る言い出しの通り方。30分を過ぎると引き止めの効力が急に切れる。
- 分類案: 気持ち寄り。根拠は、引き止めの余韻を時間で区切っているからである。確認操作の二度手間防止という作り寄りの面もある。
- 置き換え案: 引き止めの強さを薄れる量にし、仲・機嫌で半減期を変える。
- 関わるテスト: `tools/test_parting.py`（見込み）。

###### 038. 切り上げを考え直す時刻の格子（45分後から30分ごと4回）と会ってからの長さの段
- 場所・条件: `core/parting.py:49-51` `CUT_FIRST = 45 * 60`、`CUT_EVERY = 30 * 60`、`CUT_ROLLS = 4`。会って45分後から30分ごとに切り上げを考え直し、1回の見込みは45〜150分の4回で全体の見込みになるよう割る。`parting.py:121` 会ってからの長さによる別れたくなさは、40分未満、90分未満、4時間超などの段。`parting.py:147-148` 相手から帰ると言い出してから1時間以内は、あなたが帰ると言っても引き止めない。`parting.py:285-289` ひと休みから1時間以内なら切り上げを30分延ばす。`parting.py:304-308` 切り上げに返事がなければ10分ほどして一度だけ言い直し、2回目以降はない。`parting.py:53-54` 終了15分前に知らせ、引き止めに応じれば45分延びる。
- 区切るもの／ほかの道との違い: 切り上げ・引き止め・言い直しの時期と見込み。状態で見込みは変わるが、考え直す時刻の格子と段は一律。
- 分類案: 作り寄り。根拠は、場面の時間管理と判定回数の設計が中心だからである。別れたくなさの段は気持ち寄りの面。
- 置き換え案: 会ってからの長さと疲れ・機嫌で切り上げ見込みを連続に変え、考え直しの格子は見込みの時間変化に置き換える。
- 関わるテスト: `tools/test_parting.py`、`tools/test_meal_parting.py`（見込み）。

##### core/peers.py / rivalview.py / stance.py / shoesin.py / asktalk.py / cookby.py（F34節の候補ほか）

###### 039. `JEALOUS_SPAN` — 嫉妬して気づいてから2日以内はその相手の話が出やすい
- 場所・条件: `core/peers.py:25` `JEALOUS_SPAN = 2 * 86400`。`peers.py:111-115` 気づいてから2日以内なら、その相手の話が出る確率が3倍、その相手を選ぶ重みが4倍。2日を過ぎると急に通常へ戻る。嫉妬の強さや性格では窓が変わらない。
- 区切るもの／ほかの道との違い: 話題の出やすさ。倍率が窓の境目で段になる。
- 分類案: 気持ち寄り。根拠は、嫉妬の鮮度を日数で区切っているからである。
- 置き換え案: 嫉妬の新しさを薄れる量にし（`love.py:58-65` の嫉妬の新しさと同型）、嫉妬しやすさで半減期と重みを変える。
- 関わるテスト: `tools/test_peers.py`（見込み）。

###### 040. 知っているキャラ同士の話・三人の様子の記録は1日1回まで／関係性タブの「前は〜」は30日
- 場所・条件: `core/peers.py:101-106` 知っているキャラ同士の仲を話すのは1日に1回まで。`peers.py:162-171` 付近で三人でいたときの様子も日に1回まで記録する型。`peers.py:27` `OLD_DAYS = 30`、知ったことが30日より前なら関係性タブで「前は〜」と表示する。
- 区切るもの／ほかの道との違い: 話題の頻度と表示。暦日・日数の段である。
- 分類案: 作り寄り。根拠は、話題の重複防止と表示の区切りが中心だからである。
- 置き換え案: 話した記憶量で出やすさを連続に鈍らせる。表示の「前は〜」は鮮度の量で言い方を変える。
- 関わるテスト: `tools/test_peers.py`（見込み）。

###### 041. `ASK_SPAN`（rivalview） — 「Xと〇〇してくるね」のお伺いは3日以内3回目から腹が立つ
- 場所・条件: `core/rivalview.py:31` `ASK_SPAN = 3 * 86400`。`rivalview.py:171-172` お伺いを3日数え、記録は最大10件。`rivalview.py:196-200` `many = len(asks) - 2` とし、3日以内に3回目以降になると、伺いそのものに腹を立てる確率が回数ごとに0.2ずつ増える。恋愛と見ている相手なら追加分もある。
- 区切るもの／ほかの道との違い: お伺いへの受け取り。回数で確率が増える形だが、3日で急に消え、最初の2回は頻度分が0。
- 分類案: 気持ち寄り。根拠は、伺いすぎへの苛立ちを窓と回数で決めているからである。記録上限は保存寄り。
- 置き換え案: お伺いの記憶量を薄れさせ、嫉妬しやすさ・仲で重みを変える。最初の2回が0の段も量に比例させる。
- 関わるテスト: `tools/test_rivalview.py`、`tools/check_jealousy.py`（見込み）。

###### 042. `TOLD_WIN` ほか — 「伝えてあった」になる24時間／会い始めて18時間／照らすのは直近14日
- 場所・条件: `core/rivalview.py:30` `TOLD_WIN = 24 * 3600`。伝えてから24時間以内に会えば「伝えてあった」になる（会う1時間前に伝えたものも含む）。`rivalview.py:128` 会っている最中に正直に答えた場合は、会い始めてから18時間以内なら伝えた扱い。`rivalview.py:33` `DAYS = 14`、会った中身を照らすのは直近14日。`rivalview.py:113` 会った中身の記録は `bonds.WITH_KEEP` 件まで、`rivalview.py:170` 伝えた計画は相手ごとに直近6件まで。`rivalview.py:279-287` 出先で見かけた場合、前回気づいてから `renotice_days / 2`、既定では3.5日未満なら再び気づかない。
- 区切るもの／ほかの道との違い: 正直さの受け取りと、気づきの再発。窓の境目で扱いが段になる。
- 分類案: 気持ち寄り。根拠は、伝えてあったかどうかへの受け取りと、気づきの鮮度だからである。記録件数は保存寄り。
- 置き換え案: 伝えた時刻と会う時刻の近さで「伝えてあった度合い」を連続にし、気づきは薄れる記憶量で抑える。
- 関わるテスト: `tools/test_rivalview.py`（見込み）。

###### 043. `RUN_SPAN` / `RUN_FREE` — 続けて肯定した数は3日空くと0に戻り、2回までは気にされない
- 場所・条件: `core/stance.py:21` `RUN_SPAN = 3 * 86400`。`stance.py:54-58` 最後に返してから3日より間が空くと、続けて肯定した数を0に戻す。`stance.py:22` `RUN_FREE = 2`、肯定が2回までは気にされず、3回目以降は回数と正直さの好みで合い方が下がる。
- 区切るもの／ほかの道との違い: 合い方への減点。減点自体は回数と性格で連続的だが、3日で全て消え、最初の2回は減点0。
- 分類案: 気持ち寄り。根拠は、迎合への違和感の記憶を日数と回数で区切っているからである。
- 置き換え案: 肯定の記憶量を薄れさせ、正直さの好みで重みを変える。最初の2回の段も量に比例させる。
- 関わるテスト: `tools/test_stance.py`（見込み）。

###### 044. `ASK_WIN`（shoesin） — 家の中で靴を履く頼みは7日窓・断りは2時間窓で数える
- 場所・条件: `core/shoesin.py:25` `ASK_WIN = 7 * 86400`。`shoesin.py:74` 頼みを7日数え、記録は最大10件。`shoesin.py:79` 嫌がる強さが正なら、7日以内の頼み回数×3点だけ受ける気持ちが下がる。`shoesin.py:75` 断られた回数は別に2時間で数え、1回ごとに12点下がる。`shoesin.py:89` 2時間以内に2回以上断っていてさらに頼むと怒る側になる。
- 区切るもの／ほかの道との違い: 受ける気持ちと怒り。7日・2時間で急に消える。`wardrobe.py` の大胆な服・ポーズの頼み（074）も同型である。
- 分類案: 気持ち寄り。根拠は、頼みすぎ・断り続けへの苛立ちの記憶だからである。記録上限は保存寄り。
- 置き換え案: 頼み・断りの記憶量を薄れさせ、嫌がる強さ・機嫌で重みを変える。
- 関わるテスト: `tools/test_shoesin.py`（見込み）。

###### 045. `REPAY_ASK_SPAN` — 返済を3日以内に2回言うと必ず「何度も言わなくても」
- 場所・条件: `core/asktalk.py:35` `REPAY_ASK_SPAN = 3 * 86400`。`asktalk.py:313-317` 貸したお金の返済を言った記録を3日数え、前回があれば必ず「何度も言わなくても」になる。金額、遅れ具合、相手の懐具合、性格では2回目の受け取りが変わらない。
- 区切るもの／ほかの道との違い: 催促への受け取り。窓内の2回目かどうかで硬く切り替わる。
- 分類案: 気持ち寄り。根拠は、催促への苛立ちを窓と回数で決めているからである。
- 置き換え案: 催促の記憶量の薄れと、金額・遅れ・懐具合・性格で苛立ち見込みを連続に変える。
- 関わるテスト: `tools/test_asktalk.py`（定数名の直接参照あり）。

###### 046. `SELF_REPAY_AFTER` — 自分から返すのは貸してから3日後以降だけ
- 場所・条件: `core/asktalk.py:36` `SELF_REPAY_AFTER = 3 * 86400`。`asktalk.py:165-180` 相手が自分から返すのは貸してから3日後以降だけ。その後は懐の余裕、慎重さ、信頼で確率が決まる。余裕があっても3日未満は返さない。
- 区切るもの／ほかの道との違い: 返す行動の解禁日。確率側に値の差があり、解禁日側にない。
- 分類案: 気持ち寄り。根拠は、返す気になる時期を一律の日数で区切っているからである。お金の巡りの作り寄りの面もある。
- 置き換え案: 貸してからの経過で上がる「返さなきゃ」量と、余裕・慎重さ・信頼で見込みを決める。
- 関わるテスト: `tools/test_asktalk.py`（見込み）。

###### 047. `NOSY_SPAN` ほか — 私事を聞く回数は12時間窓、借りた回数は30日窓
- 場所・条件: `core/asktalk.py:31` `NOSY_SPAN = 12 * 3600`。暮らし向き・仕事・好きなもの・家族を聞く回数を12時間数え、記録は最大8件。過去2回以上なら次は必ず「取り調べみたい」になる。`asktalk.py:305-308` あなたが相手から借りた回数を30日数え、信頼・機嫌の低下が回数で増える。30日で消える。
- 区切るもの／ほかの道との違い: 詮索への受け取りと、借りすぎへの信頼低下。窓と回数の段である。
- 分類案: 気持ち寄り。根拠は、聞きすぎ・借りすぎへの苛立ちの記憶だからである。記録上限は保存寄り。
- 置き換え案: 聞かれた・貸した記憶量を薄れさせ、仲・慎重さで重みを変える。
- 関わるテスト: `tools/test_asktalk.py`（見込み）。

###### 048. `NIBBLE_FORGET` — 作り置きを食べたことは3日以内に一緒になれば60%で言い、過ぎると忘れる
- 場所・条件: `core/cookby.py:30` `NIBBLE_FORGET = 3 * 86400`。`cookby.py:293-301` 同居相手が留守中に作り置きを食べたことは、3日以内に一緒になれば60%で言う。3日を過ぎると記録自体を消し、もう言わない。遠慮、仲、機嫌などでは窓も言う確率も変わらない。
- 区切るもの／ほかの道との違い: 言い出すかどうかと記憶の保持。窓の境目で記録ごと消える。
- 分類案: 気持ち寄り。根拠は、言い出す気持ちと忘れ方を日数で区切っているからである。記録の消去は保存寄りの面。
- 置き換え案: 食べたことの鮮度を薄れる量にし、遠慮・仲・機嫌で言う見込みを変える。
- 関わるテスト: `tools/test_cookby.py`、`tools/test_mealstock.py`（見込み）。

###### 049. `ASK_AGAIN` ほか — ご飯作りを断られて3時間以内の再頼み／夕飯分担の日単位の確認
- 場所・条件: `core/cookby.py:35` `ASK_AGAIN = 3 * 3600`。ご飯作りを断られてから3時間以内に再び頼むと、受ける見込みが0.25下がる。3時間で急に戻る。`cookby.py:31` 分担の夕飯時刻から3時間より遅れて気づいたら、その日は何もしない。`cookby.py:360-403` 付近で同居の夕飯分担や「作ってもらえていない」確認は日単位で一度だけ。
- 区切るもの／ほかの道との違い: 受ける見込みと分担の処理。窓・暦日の段である。
- 分類案: 気持ち寄り。根拠は、断った直後の再頼みへの受け取りだからである。分担確認の日単位は作り寄り。
- 置き換え案: 断りの記憶量の薄れで見込みを戻す。分担確認は鮮度の量で出やすさを変える。
- 関わるテスト: `tools/test_cookby.py`（見込み）。

##### defaults の cooldown（F34節の候補ほか）

###### 050. `approaches.json` の `cooldown_h` — 働きかけは間隔を置かないと候補から完全に外れる
- 場所・条件: `defaults/approaches.json` の78件すべてに `cooldown_h` がある。分布は0時間7件、1時間1件、2時間6件、3時間17件、4時間6件、5時間2件、6時間15件、8時間5件、10時間2件、12時間6件、20時間5件、24時間2件、48時間2件、72時間1件、168時間1件。長い例は `love_confess` 72時間、`love_live` 168時間、`love_friend_cool`・`love_friend_shy` 48時間、`intim_msg`・`intim_heard` 24時間、寒さ・暑さ・テレビ等のメッセージ20時間。`core/presence.py:349` 前回その働きかけを出してから `cooldown_h` 未満なら候補から完全に外れる。`presence.py:363-369` 候補に残った後は好み、恋心の言い出しやすさ、依存、欲求などで重みが変わるが、解禁時刻自体は性格・値で変わらない。`presence.py:452-460` 別に24時間以内に出した働きかけは重みが0.5倍になる（硬い禁止ではなく段のある重み）。`presence.py:627-630` 「あとで」と答えた場合は次回可能時刻が通常より30分前になるようずらす。`presence.py:591`、632、682、717、823行付近で、働きかけへ答えた後や流した後は `approach_quiet_minutes`（既定20分、 `defaults/world.json` の `presence.approach_quiet_minutes = 20`）相手から来なくなる。`presence.approach_wait_minutes = 15`、個別の働きかけに `wait_minutes` があればそちらを使う。
- 区切るもの／ほかの道との違い: 相手から言い出すかどうか全般。重み側は値で連続的に変わるのに、候補入りは間隔で硬く切れる。001の `YOU_NO_SPAN` と重なる働きかけ（告白・同居）では、二重の硬い間隔が掛かる。
- 分類案: 気持ち寄り。根拠は、同じことを言い出す間隔は相手の気持ちの話だからである。ただし候補抽選の反復抑制という作り寄りの面も大きく、判断は残す。
- 置き換え案: 前回出してからの経過で戻る「言いたさ」を働きかけごとに持ち、重みへ比例させる。戻る速さは依存度・言い出しやすさ・欲求で変える。24時間0.5倍の段も同じ量に吸収できる。
- 関わるテスト: `tools/test_presence.py`、`tools/test_definitions.py`、`tools/test_approach_accept.py`、`tools/test_date_approach.py`（見込み）。

###### 051. `actions.json` の `cooldown` — 押せなくする禁止ではなく、窓内の繰り返し回数と残り時間表示
- 場所・条件: `defaults/actions.json` の116件すべてに `cooldown` がある。単位は分として `core/engine.py` で60倍される。分布は0分41件、5分2件、10分7件、15分9件、20分6件、30分13件、45分1件、60分14件、90分1件、120分2件、180分3件、240分3件、360分1件、480分3件、720分5件、1440分5件。1440分の例は `gift`、`ask_live`、`confess`、`borrow`、`expensive_gift`。720分の例は `date`、`hiking`、`beach`、`amusement`、`ask_visit`。使用箇所は `engine.py:1812-1821` 残りクールダウン秒を表示用に返す（`ok` の判定には入っていない）、`engine.py:2190-2192` 実行時に履歴をクールダウン窓で絞って `ctx["repeat"]` に窓内の回数を入れる、`engine.py:2576` 実行時刻を記録する、`engine.py:3183-3185`、3292-3294行でメッセージ・電話等の経路でも記録する、`engine.py:5026-5031` 開発用表示で残り時間を出す。`actions.json` 側では5件の反応条件が `repeat>=1` / `repeat>=2` を使っている。
- 区切るもの／ほかの道との違い: 同じ行動の繰り返しへの反応。**ボタンを押せなくする硬い禁止ではない**ことをコードで確認した。ただし窓を過ぎた繰り返しは回数から急に消えるため、反応側では段になる。
- 分類案: 気持ち寄り。根拠は、繰り返しへの受け取りを窓内の回数で表しているからである。残り時間表示は表示寄り。
- 置き換え案: 行動ごとの繰り返し記憶量を薄れさせ、反応条件の `repeat` の段を量の大小に置き換える。表示は量の目安として残す判断もありうる。
- 関わるテスト: `tools/test_definitions.py`、`tools/test_presence.py`（見込み）。

###### 052. `events.json` の `cooldown_h` — 生活イベントは間隔を置かないと起きない
- 場所・条件: `defaults/events.json` の21件すべてに `cooldown_h` がある。分布は24時間2件、48時間4件、72時間8件、96時間4件、168時間3件。`core/life.py:721` 前回同じ出来事から `cooldown_h` 未満なら起きない。
- 区切るもの／ほかの道との違い: 生活イベントの発生。キャラの気持ちではなく出来事の反復抑制である。
- 分類案: 作り寄り。根拠は、出来事の頻度管理であり、言い出す・受ける・やめるの判定ではないからである。
- 置き換え案: 経過時間で戻る発生しやすさにすると、間隔の境目で急に起き始める感じは避けられる。作りの都合として残す判断もありうる。
- 関わるテスト: `tools/test_definitions.py`（見込み）。

##### core/bonds.py（候補外）

###### 053. 同じコマンドは暦日3回目以降うんざりされ、日が変わると回数が0に戻る
- 場所・条件: `core/bonds.py:593-621` `realize()`。同じコマンドの回数を暦日ごとに数え、その日3回目以降は `min(0.5, 0.12 × (n - 1))` の確率でうんざりされ、好感度・信頼の伸びが逆向きになる。日が変わると回数は即座に0へ戻る。好感度・信頼の伸び自体は、その日に既に伸びた量で割る滑らかな鈍りがある（`bonds.py:47-49` の既定値 `gain_cap_affection = 6`、`gain_cap_trust = 5` など）。F42でも別途問題化されているが、F34の回数・日付の線としても該当する。
- 区切るもの／ほかの道との違い: 繰り返しへのうんざりと、値の伸び。伸びの鈍りは連続なのに、うんざりの開始と回数の回復は暦日の段である。
- 分類案: 気持ち寄り。根拠は、うんざりという気持ちの開始を回数と暦日で区切っているからである。
- 置き換え案: コマンドごとの繰り返し記憶量を時間で薄れさせ、うんざり見込みを量と機嫌・好感度で連続に上げる。
- 関わるテスト: `tools/test_bonds.py`、`tools/test_realism.py`（見込み）。

###### 054. 連絡しすぎ — 我慢量は連続値だが、数える窓は24時間で急に切れる
- 場所・条件: `core/bonds.py:637-654` 直近24時間の連絡を重み付きで数える。我慢できる量 `tolerance()` は性格、間柄、好感度、信頼、機嫌、寂しさ、依存度、その日の揺らぎで連続的に変わる。しかし24時間を過ぎた連絡は急に数えなくなる。相手から返事がないまま6時間以内に2通以上重ねると、次の連絡の重みが1.5倍になる。相手からの連絡は24時間で数え、我慢量への加算は最大4まで。`core/engine.py:3153` 連絡記録は24時間で切る。
- 区切るもの／ほかの道との違い: 連絡しすぎへの受け取り。我慢量側が連続値化されている好例だが、窓側に段が残る。
- 分類案: 気持ち寄り。根拠は、しつこさの記憶の消え方だからである。
- 置き換え案: 連絡ごとに増えて薄れる量にし、我慢量との比較はそのまま使う。重ね送りの倍率も、返事待ちの長さで連続に変える。
- 関わるテスト: `tools/test_contacts.py`、`tools/test_bonds.py`（見込み）。

###### 055. 段階提案を受ける気持ち — 直近14日の交流日数と、接触から3日を超えた分
- 場所・条件: `core/bonds.py:701-707` 段階提案を受ける気持ちは、直近14日の交流日数と、最後の接触からの日数が3日を超えた分で線形に変わる。14日の窓と3日の折れ点がある。
- 区切るもの／ほかの道との違い: 受ける気持ち。線形な部分と、窓・折れ点の段が混ざる。
- 分類案: 気持ち寄り。根拠は、仲の進展への気持ちを交流の新しさで区切っているからである。
- 置き換え案: 交流ごとに増えて薄れる量と、接触からの経過で滑らかに下がる量で表す。
- 関わるテスト: `tools/test_bonds.py`（見込み）。

###### 056. 贈り物を受ける気持ち — 7日以内の贈り物1回ごとに15点下がる
- 場所・条件: `core/bonds.py:717-727` 贈り物を受ける気持ちは、7日以内の贈り物1回ごとに15点下がる。7日で急に戻る。`core/engine.py:2421` 贈り物記録を30日残すが、ここで見るのは7日である。`core/shopwant.py` の贈り物回数も7日で数える（098）。
- 区切るもの／ほかの道との違い: 受ける気持ち。回数分は線形だが窓で消える。
- 分類案: 気持ち寄り。根拠は、贈られすぎへの遠慮の記憶だからである。
- 置き換え案: 贈り物の記憶量を薄れさせ、遠慮の強さ・好感度で重みを変える。
- 関わるテスト: `tools/test_bonds.py`（見込み）。

###### 057. `cool_down()` — 交流がない期間が3日未満なら好感度・信頼は冷めない
- 場所・条件: `core/bonds.py:729-749` 交流がない期間が3日未満なら冷めず、3日以降は依存度で速さが変わる。既定値は `bonds.py:47-49` の `cool_after_days = 3`、`cool_per_day = 0.5`、`cool_floor = 25`。REMAININGの別節でもF34候補になりうると指摘されている。
- 区切るもの／ほかの道との違い: 値の冷め方。開始後は依存度で速さが変わるが、開始日は一律。
- 分類案: 気持ち寄り。根拠は、離れている間の気持ちの冷め始めを日数で区切っているからである。
- 置き換え案: 経過時間で滑らかに冷め始め、依存度で時定数を変える（`love.py` の恋心の寄り方と同型）。
- 関わるテスト: `tools/test_bonds.py`（見込み）。

###### 058. 家に行ける仲を保つ気持ちが線を下回る日が3日続くと連絡先へ戻る
- 場所・条件: `core/bonds.py:751-775` 家に行ける仲を保つ気持ちが線を下回る日が3日続くと連絡先へ戻る。
- 区切るもの／ほかの道との違い: 間柄の後退。値は連続だが、3日という開始線がある。006・068と同型である。
- 分類案: 気持ち寄り。根拠は、仲が冷めて後退する時期を連続日数で区切っているからである。
- 置き換え案: 線を下回る深さ×日数で積もる量と、依存度・好感度で後退見込みを決める。
- 関わるテスト: `tools/test_bonds.py`（見込み）。

###### 059. 嫉妬の気づきやすさ — 直近14日に会った量・連絡量で決まり、窓で落ちる
- 場所・条件: `core/bonds.py:780-850` 嫉妬の気づきやすさは直近14日に会った量・連絡量で決まる。泊まりは120分以上で600分換算。14日の窓で急に落ちる。
- 区切るもの／ほかの道との違い: 気づくかどうか。量自体は連続だが窓と換算の段がある。
- 分類案: 気持ち寄り。根拠は、相手への注意の向きを最近の交流量で表しているからである。
- 置き換え案: 会った・連絡した量を薄れる記憶量にし、嫉妬しやすさで重みを変える。
- 関わるテスト: `tools/test_bonds.py`、`tools/check_jealousy.py`（見込み）。

###### 060. ほかの人との仲への気づきは7日未満なら完全に止まる（`renotice_days`）
- 場所・条件: `core/bonds.py:887-909` ほかの人との仲に気づく判定は、前回気づいてから7日未満なら完全に止まる。`bonds.py:911-927` そばでメッセージを見られる場合も7日未満なら再び気づかない。既定値は `bonds.py:47-49` の `renotice_days = 7`。`core/phonetalk.py:1464` 電話でほかの人との仲に気づく場合も同じで、既定7日未満は再び気づかない。`core/rivalview.py:279-287` の出先での気づきはその半分（042）。
- 区切るもの／ほかの道との違い: 気づくかどうか。嫉妬の強さや状況によらず期間中はゼロになる。
- 分類案: 気持ち寄り。根拠は、気づき続け・気にし続ける気持ちの再発間隔だからである。同じ話題の繰り返し防止という作り寄りの面もある。
- 置き換え案: 気づいた記憶量の薄れで気づき見込みを戻し、嫉妬しやすさで半減期を変える。
- 関わるテスト: `tools/test_call_company.py`（`renotice` の直接参照あり）、`tools/test_bonds.py`（見込み）。

###### 061. 自撮りの抑制 — 24時間窓は残るが、戻り方は滑らか
- 場所・条件: `core/bonds.py:966-984` 24時間以内の写真を数える。最後の写真からの時間で0から1へ戻り、2枚目以降は1枚ごとに半分になる。ただし24時間の窓自体は残る。
- 区切るもの／ほかの道との違い: 自撮りを送るかどうか。抑制の戻り方は連続値化されている好例で、窓だけが段として残る。
- 分類案: 気持ち寄り。根拠は、送りすぎへの遠慮の記憶だからである。
- 置き換え案: 写真の記憶量を薄れさせる形に寄せると窓を外せる。
- 関わるテスト: `tools/test_chat_photo.py`、`tools/test_bonds.py`（見込み）。

##### core/bind.py / attach.py（候補外）

###### 062. 縛りの距離置きは3〜7日の乱数期間、言う時刻は予定の20時間前〜1.5時間前
- 場所・条件: `core/bind.py:31` 予定を縛る言葉を言うのは、予定開始の20時間前から1.5時間前まで。`bind.py:43-46`、241-266行付近で、縛りが我慢を超えると3〜7日の乱数期間、距離を置く。連絡・誘いの重みが0.6倍、段階提案が10点下がる。期間は性格・値で変わらない。縛りの記録自体は `bind.py:36-37` 半減期14日で薄れるが保持は60日。
- 区切るもの／ほかの道との違い: 距離を置く期間と、縛る言葉の時期。記録の薄れ方は連続値化済みだが、距離置きの期間は乱数の段である。
- 分類案: 気持ち寄り。根拠は、窮屈さから距離を置く期間を一律の分布で決めているからである。保持60日は保存寄り。
- 置き換え案: 縛りの記憶量が我慢を下回るまで距離置きの強さを連続に下げ、我慢量は性格・好感度で変える。
- 関わるテスト: `tools/test_bind.py`（見込み）。

###### 063. 献身度・依存度が1日に動く幅は各4まで（暦日で枠が戻る）
- 場所・条件: `core/attach.py:27` 献身度・依存度が1日に動く幅は各4まで。暦日で枠が戻る。尽くした帳簿は `attach.py:28` 1日ごとに0.85倍へ薄れる。
- 区切るもの／ほかの道との違い: 値の変化速度。013の `DAY_CAP` と同型で、帳簿の薄れ方は連続値化済み。
- 分類案: 作り寄り。根拠は013と同じく、変化速度の上限と暦日の区切りだからである。
- 置き換え案: 枠を時間で少しずつ戻る量にする。
- 関わるテスト: `tools/test_attach.py`、`tools/test_attach2.py`（見込み）。

##### core/anniv.py / circle.py（候補外）

###### 064. `LATE_DAYS` ほか — 記念日を祝うのが3日遅れまで／準備の重みの段／24時間で扱いが変わる
- 場所・条件: `core/anniv.py:33` `LATE_DAYS = 3`。誕生日・記念日を祝うのが3日遅れまでなら遅れて祝った扱いになる。`anniv.py:95` 記念日までの日数で準備の重みが段になる（当日以前1.5、1日1.1、3日以内0.8、6日以内0.5、それ以外0.3）。`anniv.py:205` 記念日メッセージは24時間過ぎると扱いが変わる。
- 区切るもの／ほかの道との違い: 祝う気持ちの受け取りと準備の出やすさ。日数の段である。
- 分類案: 気持ち寄り。根拠は、遅れて祝うことへの受け取りと、準備に気持ちが向く時期だからである。記念日という制度の区切りは作り寄りの面。
- 置き換え案: 遅れの長さで受け取りを滑らかに変え、準備の重みは記念日までの近さに比例させる。
- 関わるテスト: `tools/test_anniv.py`（見込み）。

###### 065. 知り合いと会った話は30時間以内、苦手な人との愚痴は4時間以内、打ち明け話は24時間
- 場所・条件: `core/circle.py:127-130`、674-702行で知り合いと会ってから30時間以内なら話に出ることがある。`circle.py:704-721` 苦手な人との愚痴は4時間以内だけ。`circle.py:158`、946-970行で打ち明け話は24時間で古くなる。`circle.py:93` 終わった予定は3日残し、気配や「誰といたの？」の材料になる。
- 区切るもの／ほかの道との違い: 話題に出すかどうか。鮮度が窓で段になる。予定の保持は単なる保存ではなく判定材料である。
- 分類案: 気持ち寄り。根拠は、話したい気持ちの鮮度だからである。予定の保持期間は保存寄りの面。
- 置き換え案: 出来事の鮮度を薄れる量にし、話したがり・仲で重みを変える。
- 関わるテスト: `tools/test_circle.py`、`tools/test_circle_known.py`（見込み）。

###### 066. 友達・学校の友達は親しさ25未満かつ60日より長く会っていないと抜ける／言い寄る人は30日会っていないと冷め始める
- 場所・条件: `core/circle.py:145`、820-842行で、友達・学校の友達は親しさ25未満かつ60日より長く会っていないと抜ける。会わない期間が一定を超えると親しさが日ごとに下がる。言い寄る人は30日より長く会っていないと好意が1日0.4ずつ冷め、25を切ると諦める。こじれた関係の和解は日締めのくじで起きる。
- 区切るもの／ほかの道との違い: 人間関係の存続と諦め。冷め方は連続だが、開始日と抜ける条件に段がある。
- 分類案: 気持ち寄り。根拠は、疎遠さと諦めの気持ちだからである。登場人物の管理という作り寄りの面もある。
- 置き換え案: 会っていない期間で滑らかに冷め始め、親しさ・執着の強さで時定数を変える。
- 関わるテスト: `tools/test_circle.py`（見込み）。

###### 067. 最近60日以内に体の関係があれば恋愛寄りに見られる判定へ入る
- 場所・条件: `core/circle.py:995-1007` `INTIM_DAYS = 60`。最近60日以内に体の関係があれば、付き合っていなくても恋愛寄りに見られる判定へ入る。割り切っている人（個人の値 `casual` が0.6以上）は入らない。`circle.py:1009-1015` ほかに気持ちが向きうる条件の数には、会っていない間隔14日以上という段も入る。`circle.py:1093` 付き合っていた期間が7日より長い場合だけ別れたことの効き目が付く。`circle.py:1120-1123` 付き合っている人と10日より長く会っていないと傾きが日ごとに下がる。
- 区切るもの／ほかの道との違い: 関係の自覚・気持ちの向き・別れの重さ。日数の段で扱いが切り替わる。
- 分類案: 気持ち寄り。根拠は、関係の受け取りと気持ちの向きだからである。
- 置き換え案: 最後からの経過で薄れる量にし、`casual` や恋心で重みを変える。別れの重さは付き合い期間の長さに比例させる。
- 関わるテスト: `tools/test_circle_romance.py`（見込み）。

###### 068. 同居で好感度20未満の日が30日続くと出ていくくじが始まる
- 場所・条件: `core/circle.py:171`、1130-1148行で、同居で好感度20未満の日が30日続くと、1日あたり1/30の確率で出ていく。好感度が戻ると回数は消える。
- 区切るもの／ほかの道との違い: 同居をやめるかどうか。006の `COLD_DAYS` と同型だが期間が長い。
- 分類案: 気持ち寄り。根拠は、冷え切って出ていく気持ちの開始を連続日数で区切っているからである。
- 置き換え案: 冷たさの深さ×日数で積もる量と、依存度・好感度で見込みを決める。
- 関わるテスト: `tools/test_circle_romance.py`（見込み）。

##### core/chat.py / presence.py / quarrel.py / react.py / ring.py（候補外）

###### 069. 自撮りを頼む回数は3時間窓で、過去2回以上なら必ず嫌がられる
- 場所・条件: `core/chat.py:632-642` 自撮りを頼む回数を3時間数え、過去2回以上なら必ず嫌がられる。記録は最大6件。`chat.py:689-699` 「会おう」に応じた約束は12時間残り、その間は再度聞かれても続き扱い。`chat.py:724-739` 連絡が続いたとき距離を置く反応は1日に1回までで、依存度と連絡量の条件はあるが暦日で戻る。
- 区切るもの／ほかの道との違い: 頼みへの受け取りと、距離置きの頻度。窓・回数・暦日の段である。
- 分類案: 気持ち寄り。根拠は、頼みすぎへの苛立ちと距離を置く気持ちだからである。記録上限・続き扱いは保存・作り寄りの面。
- 置き換え案: 頼みの記憶量を薄れさせ、機嫌・好感度で重みを変える。距離置きは連絡量の記憶で出やすさを連続に変える。
- 関わるテスト: `tools/test_chat.py`、`tools/test_chat_photo.py`（見込み）。

###### 070. 既読のまま返さなかった後は1〜3時間、気軽な働きかけが来ない
- 場所・条件: `core/engine.py:3714` 既読のまま返さなかった後は、1〜3時間の乱数期間、気軽な働きかけが来ない。寂しさ75以上なら例外。
- 区切るもの／ほかの道との違い: 言い出すかどうか。期間は乱数で、寂しさの線で例外になる段がある。050の `cooldown_h` とは別の抑制である。
- 分類案: 気持ち寄り。根拠は、返事がないことへの遠慮・拗ねの期間だからである。
- 置き換え案: 返事待ちの重さ（077）と寂しさで、言い出す見込みを連続に下げる。
- 関わるテスト: `tools/test_presence.py`、`tools/test_pending_vs_approach.py`（見込み）。

###### 071. 言い争いの持続・謝る時刻・謝罪に答えられる期限
- 場所・条件: `core/quarrel.py:47-49`、128-135行で、すっぽかしの謝罪に答えられるのは24時間、遅刻の謝罪は会っている間の3時間。`quarrel.py:91` 行き先への意見の食い違いは3時間に1回まで。`quarrel.py:196-201` 言い争いの持続は6〜30時間×根に持つ度合いの乱数、自分から謝る時刻は1〜6時間の乱数。`quarrel.py:247` 許さないと答えると言い争いが6時間延びる。
- 区切るもの／ほかの道との違い: 怒りの持続と謝罪の受け付け。持続に根に持つ度合いが効くのは連続値化の例だが、期限と延長は段である。
- 分類案: 気持ち寄り。根拠は、怒りが収まる時期と謝罪を受け付ける気持ちだからである。食い違いの頻度制限は作り寄りの面。
- 置き換え案: 怒りの量を時間で薄れさせ、謝罪の届きやすさを鮮度と機嫌で連続に変える。
- 関わるテスト: `tools/test_manners.py`（見込み。専用テスト名は未確認）。

###### 072. 返事待ちの重さは2時間後から比例して増え、48時間で数えなくなる
- 場所・条件: `core/react.py:192-194`、505-536行付近で、返事待ちは2時間までは何も起きず、2〜48時間で重くなり、48時間を過ぎると数えない。途中は起きている時間に比例する連続型。`react.py:45`、287行付近で24時間より前のメッセージには「返す」を出さない。
- 区切るもの／ほかの道との違い: 返事待ちへの受け取り。途中が連続な好例だが、開始と打ち切りに段がある。「返す」を出さない方は表示・操作寄り。
- 分類案: 気持ち寄り。根拠は、待たされることへの重さだからである。
- 置き換え案: 開始の2時間を滑らかな立ち上がりにし、48時間の打ち切りは薄れで表す。
- 関わるテスト: `tools/test_react.py`（見込み）。

###### 073. 電話の間隔・回数上限・かけ直しの期限
- 場所・条件: `core/ring.py:29-33`、77-80行で、相手からの着信は2時間あけ、24時間で最大2回。かけ直しは12時間過ぎるとしない。電話していいかの返事待ちは20分。`ring.py:46`、241行付近で「あとでかけ直す」から3時間以内にかけなければ心当たりになる。
- 区切るもの／ほかの道との違い: 電話をかけるかどうかと、心当たりの判定。間隔・回数・期限の段である。
- 分類案: 作り寄り。根拠は、着信の頻度管理が中心だからである。ただし、かけ直さないことへの受け取りは気持ちに触れる。
- 置き換え案: かけた記憶量で出やすさを連続に鈍らせ、寂しさ・依存度で戻る速さを変える。
- 関わるテスト: `tools/test_ring.py`（見込み）。

##### core/forfeit.py / moneytalk.py（候補外）

###### 074. 罰ゲームを持ちかけられた回数は24時間窓／履行期限は7日・14日で3日前から催促
- 場所・条件: `core/forfeit.py:302-310` 罰ゲームを持ちかけられた回数を24時間数え、乗り気が1回ごとに0.15下がる。24時間で消える。`forfeit.py:94-95`、525-532、834-838行付近で、罰の履行期限は種類ごとに7日または14日、期限3日前から催促する。
- 区切るもの／ほかの道との違い: 乗り気と催促の時期。窓と期限の段である。
- 分類案: 気持ち寄り。根拠は、持ちかけられすぎへの乗り気の低下と、催促する気持ちだからである。期限自体は約束の制度寄り。
- 置き換え案: 持ちかけの記憶量を薄れさせ、催促見込みは期限までの近さに比例させる。
- 関わるテスト: `tools/test_moneytalk.py`（見込み。専用テスト名は未確認）。

###### 075. お金の話は1日1回まで／新しい支出・賭けは3日以内／割り勘の話は直近4回全部あなたなら25%
- 場所・条件: `core/moneytalk.py:93-95` 支出記録を14日、最大40件残す。`moneytalk.py:106-156` ギャンブル記録は7日、相手が見てから3日以内の新しい支出・賭けが話題になる。お金の話は1日に1回まで。`moneytalk.py:219` 支払い履歴の直近4回が全部あなたなら、25%で割り勘の話になる。
- 区切るもの／ほかの道との違い: 話題に出すかどうか。暦日・窓・回数の段である。記録の保持は保存寄りだが、話題の鮮度に直結する。
- 分類案: 気持ち寄り。根拠は、お金の話を持ち出す遠慮と、割り勘を言い出す気持ちだからである。
- 置き換え案: 話した記憶量で出やすさを鈍らせ、支出の鮮度を薄れる量にし、支払いの偏りを連続量にする。
- 関わるテスト: `tools/test_moneytalk.py`、`tools/test_money_reserve.py`（見込み）。

##### core/engine.py（候補外）

###### 076. ひと休みは2時間以内にもう一度すると「さっきも休んだのに」側／移動の繰り返しは4時間窓
- 場所・条件: `core/engine.py:2263`、4671、4688行付近で、ひと休みは2時間以内にもう一度すると「さっきも休んだのに」側になる。`engine.py:4783-4810` 行き先を変える・次々に連れ回す繰り返しを4時間窓で数え、回数と性格の `punctual` でうんざりが増え、変更回数2回以上または移動3回以上で「もう何度目か」の側になる。
- 区切るもの／ほかの道との違い: 繰り返しへのうんざり。移動の方は性格が効くが、窓と回数の段が残る。
- 分類案: 気持ち寄り。根拠は、繰り返しへの苛立ちの記憶だからである。
- 置き換え案: 休み・移動の記憶量を薄れさせ、`punctual` や機嫌で重みを変える。
- 関わるテスト: `tools/test_outing_moving.py`（見込み）。

###### 077. 返信期限まわりの乱数と、返事待ち24時間で「もう来ない」扱い
- 場所・条件: `core/engine.py:3610-3641` 返信期限を120秒より過ぎて見に来たら時刻をさかのぼる。返事待ちが24時間を超えるともう来ない扱いになる。`engine.py:3669-3676` 一部の返信期限は3〜8時間、3〜12時間の乱数。`engine.py:4165` 離れていた時間が `absent_greet_hours = 3` 未満かどうかで挨拶が変わる。
- 区切るもの／ほかの道との違い: 返事の時期と挨拶の種類。乱数の分布と時間の段である。
- 分類案: 作り寄り。根拠は、返信の発生時刻の管理が中心だからである。ただし返事の速さは気持ちの表れでもある。
- 置き換え案: 返事までの見込みの速さを機嫌・好感度・忙しさで変え、挨拶は離れていた長さで滑らかに変える。
- 関わるテスト: `tools/test_chat.py`、`tools/test_pending_vs_approach.py`（見込み）。

###### 078. 追いつき計算は最大14日、それより前は平均でまとめる
- 場所・条件: `core/engine.py:118` 追いつき計算は最大14日。それより前は平均でまとめる。
- 区切るもの／ほかの道との違い: 閉じていた間の処理。気持ちの判定ではなく計算の都合である。
- 分類案: 作り寄り。根拠は、処理量と近似の都合だからである。
- 置き換え案: 置き換え対象ではない。近似の境目で値が跳ばないかだけ確認する。
- 関わるテスト: 未確認（専用テスト名は拾えなかった）。

##### core/intimacy.py と defaults/intimacy.json（候補外）

###### 079. 迫って断られた回数は90日、渋々受けた回数は30日数えて受ける気持ちから引く
- 場所・条件: `defaults/intimacy.json` の `push_no.pushed_days = 90`、`push_no.gave_in_days = 30`。`core/intimacy.py:654-655` 迫って断られた回数を90日、渋々受けた回数を30日数え、受ける気持ちから引く。窓で急に消える。`intimacy.py:1038`、1051行付近で欲求側でも90日の回数を使う。`intimacy.py:1183-1186` あなたに断られた回数を14日数え、言い出しやすさに0.7の累乗で掛ける（`declined.you_no_days = 14`）。
- 区切るもの／ほかの道との違い: 受ける気持ちと言い出しやすさ。001・003と同型の窓と回数である。
- 分類案: 気持ち寄り。根拠は、迫られた記憶と断られた記憶の消え方だからである。
- 置き換え案: 出来事ごとに増えて薄れる記憶量にし、慎重さ・好感度で重みと半減期を変える。
- 関わるテスト: `tools/test_intimacy.py`、`tools/test_intim_stage4.py`（見込み）。

###### 080. 人づてに聞いた回数は90日で数え最大2回まで効く／好みを聞く間隔は20時間
- 場所・条件: `defaults/intimacy.json` の `rumor.days = 90`、`pref.ask_cool_h = 20`。`core/intimacy.py:1121-1142` 人づてに聞いた回数は90日で数え、最大2回まで効く。`intimacy.py:463-464` 好みを聞く間隔は20時間。`intimacy.py:583` 迫られた直後として扱う窓は10分（`press.window_min = 10`）。`intimacy.py:614`、719-720行で誘いの記録を2時間数え、最大10件残す。`intimacy.py:1146` 翌朝の様子は16時間より前の記録を古い扱いにして消す。
- 区切るもの／ほかの道との違い: 言い出しやすさ・聞く間隔・直後の扱い。窓と回数上限の段である。
- 分類案: 気持ち寄り。根拠は、噂の記憶と聞き直す遠慮だからである。記録上限と翌朝の鮮度は保存・作り寄りの面。
- 置き換え案: 聞いた記憶量を薄れさせ、上限の段を量の飽和で表す。聞く間隔は聞いた記憶量の薄れで戻す。
- 関わるテスト: `tools/test_intim_pref.py`、`tools/test_intim_stage4.py`（見込み）。

###### 081. 会っていない日数で欲求の落ち着く先が上がるが上限15／慣れは10日より空くと下がり始める
- 場所・条件: `defaults/intimacy.json` の `drift.want_tau_h = 48`、`drift.want_days_k = 2.0`、`drift.want_days_cap = 15`、`drift.fam_idle_days = 10`。`core/intimacy.py:1257-1265` 会っていない日数で欲求の落ち着く先が上がるが上限15。日数自体は連続量である。`intimacy.py:1277-1280` 最後から10日より空くと慣れが少しずつ下がり始める。開始線はあるが、その後は日ごとに薄れる。
- 区切るもの／ほかの道との違い: 欲求と慣れの動き。連続量が中心で、開始線と上限だけが段である。
- 分類案: 気持ち寄り。根拠は、欲求と慣れの変化だからである。ただし連続値化が進んでいる例でもある。
- 置き換え案: 開始線を滑らかな立ち上がりにし、上限は飽和する形にする。
- 関わるテスト: `tools/test_intimacy.py`（見込み）。

##### core/topics.py / visitmark.py / wardrobe.py / facetalk.py / phonetalk.py / showoff.py / taste.py（候補外）

###### 082. 話題の鮮度は14日で落ちきり21日で消える／同じ系統の話題は3日窓で回数ごとに9点下がる
- 場所・条件: `core/topics.py:71-72` 話題は21日残り、鮮度は14日で落ちきる。鮮度は年齢に比例して下がる連続型だが、21日で消える。`topics.py:232-236` 読んでいる本などを忘れるのは3日後（引数で変えられる）。`topics.py:289-312` 同じ系統の話題を3日数え、1回ごとに9点下がる。話題タグ履歴は7日、最大30件。
- 区切るもの／ほかの道との違い: 話題の出やすさ。鮮度の落ち方は連続な好例だが、消去と回数窓に段が残る。
- 分類案: 作り寄り。根拠は、話題の鮮度管理が中心だからである。ただし同じ話への飽きは気持ちに触れる。
- 置き換え案: 話題ごとの記憶量を薄れさせ、飽きは量に比例させる。消去は量が十分小さいときの掃除に寄せる。
- 関わるテスト: `tools/test_topics.py`（見込み）。

###### 083. 来客の痕跡の窓（気づいたことを言える5日・受け取り30日・質問3日・同じ来訪の続き12時間）
- 場所・条件: `core/visitmark.py:55-83` 来客の痕跡は半減期1.5日で薄れる連続型。ただし保持は7日、濃さ0.04未満で消える。12時間以内に戻れば同じ来訪の続き。気づいたことを言える窓は5日、受け取りの窓は30日、質問の窓は3日。
- 区切るもの／ほかの道との違い: 言い出すかどうかと受け取り。痕跡の薄れ方は連続値化済みだが、言える・聞ける窓は段である。
- 分類案: 気持ち寄り。根拠は、気づいたことを言い出す時期の区切りだからである。保持と消去は保存寄り。
- 置き換え案: 痕跡の濃さと嫉妬しやすさ・仲で、言う・聞く見込みを連続に変える。
- 関わるテスト: `tools/test_visitmark.py`（見込み）。

###### 084. 大胆な服・ポーズを頼んだ記録は2時間窓、断り2回以上でさらに頼むと怒る
- 場所・条件: `core/wardrobe.py:1063-1081` 大胆な服・ポーズを頼んだ記録を2時間数える。断られた回数×12点下がり、2回以上断った状態でさらに頼むと怒る。044の `shoesin.py` と同型である。
- 区切るもの／ほかの道との違い: 受ける気持ちと怒り。窓と回数の段である。
- 分類案: 気持ち寄り。根拠は044と同じく、頼みすぎへの苛立ちの記憶だからである。
- 置き換え案: 頼み・断りの記憶量を薄れさせ、機嫌・好感度で重みを変える。
- 関わるテスト: `tools/test_wardrobe.py`（見込み）。

###### 085. 話が弾んだ回数は14日窓で話しかける重みが上がる／「誰といるの？」は12時間窓で過去2回以上なら苛立ち
- 場所・条件: `core/facetalk.py:385` 良い会話の記録を14日、最大5件残す。`facetalk.py:472-476` この2週間で話が弾んだ回数が多いほど話しかける働きかけの重みが1.0〜1.6倍になる。14日の窓で急に落ちる。`core/phonetalk.py:117-118` 一緒にいた記録は3日残し、「誰といるの／誰といたの」の聞きすぎは12時間で数える。`phonetalk.py:1601-1644` 12時間以内に過去2回以上聞いていれば、次は必ず苛立ち側になり機嫌・信頼・好感度が下がる。`phonetalk.py:1249-1252` 電話で謝った記録を7日、最大5件残し、毎回謝ると決まり文句になる判定に使う。`phonetalk.py:1513`、1568行付近で背景ログは3日保持し、会話では24時間以内のものを拾う。
- 区切るもの／ほかの道との違い: 話しかける出やすさと、聞きすぎへの苛立ち。窓と回数の段である。記録の保持は保存寄りだが判定に直結する。
- 分類案: 気持ち寄り。根拠は、話したい気持ちと詮索への苛立ちだからである。
- 置き換え案: 良い会話・聞かれた記憶量を薄れさせ、話したがり・嫉妬しやすさで重みを変える。
- 関わるテスト: `tools/test_facetalk.py`、`tools/test_call_company.py`（見込み）。

###### 086. 見せたい気持ちの戻りは連続だが、反応が悪かった3日・無視された2日は戻りが遅く、新しい服は7日以内だけ倍率が上がる
- 場所・条件: `core/showoff.py:21-36` 見せたい気持ちは半減期12時間で戻る連続型。反応が悪かった場合は3日、無視された場合は2日、戻り速度が0.4倍になる。期間の終わりで急に戻る。褒められてから4時間以内は倍率が上がる。新しい服は手に入れて7日以内だけ「まだ見せていない服」として倍率2.5倍。写メへの返事待ちは3時間。会う約束の3時間前から見せやすくなる。
- 区切るもの／ほかの道との違い: 見せたい気持ちの出やすさ。戻り方自体は連続値化済みだが、速度の切り替えと新しさの窓に段が残る。
- 分類案: 気持ち寄り。根拠は、見せたい気持ちと、反応の悪さへの拗ねだからである。
- 置き換え案: 反応の悪さ・無視の記憶量で戻り速度を連続に変え、服の新しさは薄れる量にする。
- 関わるテスト: 未確認（専用テスト名は拾えなかった）。

###### 087. 同じ献立を出した回数は4日窓で飽きに使う／「何が好き？」を聞く間隔は20時間
- 場所・条件: `core/taste.py:24-25`、200、306、322行付近で、同じ献立を出した回数を4日数えて飽きに使う。記録自体は14日、最大20件。「何が好き？」を聞く間隔は20時間。
- 区切るもの／ほかの道との違い: 献立の出やすさと、聞く間隔。窓と間隔の段である。
- 分類案: 気持ち寄り。根拠は、飽きと聞き直す遠慮だからである。記録の保持は保存寄り。
- 置き換え案: 献立の記憶量を薄れさせ、飽きやすさで重みを変える。聞く間隔は聞いた記憶量の薄れで戻す。
- 関わるテスト: `tools/test_taste.py`（見込み）。

##### その他のモジュール（候補外、似たものを束ねた）

###### 088. 帰る時刻を聞き直す間隔20分・玄関で返事を待つ6分／言ってきたまま6時間でうやむや・反応は30分に1回まで
- 場所・条件: `core/aim.py:30-32`、284、364-379行で、帰る時刻を聞き直す間隔20分、玄関で返事を待つ6分。`core/ambience.py:43-46`、151、242行で、言ってきたまま6時間答えなければうやむやになる。あなたが変えたときの反応は30分に1回まで。効きの上限は2時間分。
- 区切るもの／ほかの道との違い: 聞き直し・待ち・反応の頻度。間隔と期限の段である。
- 分類案: 作り寄り。根拠は、場面の進行と反応の重複防止が中心だからである。待ちきれなさは気持ちに触れる。
- 置き換え案: 聞いた・反応した記憶量で出やすさを連続に鈍らせる。
- 関わるテスト: 未確認（専用テスト名は拾えなかった）。

###### 089. 手伝いの約束時刻は30分後から14日後まで／近い約束は3時間以内で重なる扱い
- 場所・条件: `core/askhelp.py:104-107` 手伝いの約束時刻は30分後から14日後まで。近い約束は3時間以内で重なる扱い。
- 区切るもの／ほかの道との違い: 操作可能範囲と重なりの判定。029の約束時刻の範囲と同型である。
- 分類案: 作り寄り。根拠は、操作と予定管理の区切りだからである。
- 置き換え案: 置き換え対象ではない。重なりは近さに比例する忙しさとして扱う判断もありうる。
- 関わるテスト: `tools/test_favor_appoint.py`（見込み）。

###### 090. 作り慣れるまでに作る回数は3回／風邪の期間は重さで1〜4日の乱数
- 場所・条件: `core/body.py:168-176` 作り慣れるまでに作る回数は3回で、回数で腕前が段になる。食材の日持ち、食中毒までの時間などは身体・物の性質寄り。`core/care.py:66-67` 風邪の期間は重さで1〜2.5日、2〜4日の乱数。
- 区切るもの／ほかの道との違い: 腕前と体調の回復。回数と乱数の段である。
- 分類案: 作り寄り。根拠は、身体・物の性質と技能の段であり、相手への気持ちの判定ではないからである。
- 置き換え案: 腕前は作った量で滑らかに上がる形にできる。風邪は看病・体力で回復の速さを変える。
- 関わるテスト: 未確認（専用テスト名は拾えなかった）。

###### 091. お風呂の間隔3時間・清潔確認は1時間に1回・掃除の反応は1日に1回
- 場所・条件: `core/clean.py:26`、104-153行で、お風呂の間隔3時間、清潔確認は1時間に1回、掃除の反応は1日に1回。
- 区切るもの／ほかの道との違い: 生活行動と反応の頻度。間隔・暦日の段である。
- 分類案: 作り寄り。根拠は、生活リズムと反応の重複防止が中心だからである。
- 置き換え案: した記憶量で出やすさを連続に鈍らせる。生活リズムとして残す判断もありうる。
- 関わるテスト: 未確認（専用テスト名は拾えなかった）。

###### 092. 仕事まわり — 落ちた仕事は3日再提示なし／欠勤は30日で3回で辞めさせられる／依頼の期限2日・頼まれごと3日
- 場所・条件: `core/earn.py:199` 面接に落ちた仕事は3日再提示されない。`earn.py:272-289` 欠勤を30日数え、3回以上で辞めさせられる。`earn.py:299-319` 副業の依頼の期限は2日、依頼は3件まで。`earn.py:384-396` 頼まれごとの期限は3日、流れたら信頼が少し下がる。`earn.py:511`、548、721行付近でデートの約束は7日残る。
- 区切るもの／ほかの道との違い: 仕事の可否と依頼の有効期限。窓と回数の段である。欠勤の数え方は制度寄りだが、流れた頼まれごとへの信頼低下は気持ちに触れる。
- 分類案: 作り寄り。根拠は、雇用・依頼という制度と期限の管理が中心だからである。
- 置き換え案: 欠勤の重さを薄れる量にし、頼まれごとのがっかりは鮮度と仲で連続に変える。再提示の間隔は作りとして残す判断もありうる。
- 関わるテスト: 未確認（専用テスト名は拾えなかった）。

###### 093. 家のことを聞いて断られたら30分は再び聞けない／長くいるほど帰るきっかけが増えるが2時間で段／様子を見るのは20時間に1回程度
- 場所・条件: `core/home.py:331-352` 家のことを聞いて断られたら30分は再び聞けない。`home.py:344` 長くいるほど帰るきっかけが増えるが、2時間で段になる。`home.py:531` 同居相手の様子を見るのは20時間に1回程度のくじ。`core/stay.py:68`、245行付近で、お風呂を借りるのを渋られてから1時間は再び頼めない。`core/encounters.py:77` 出会いの保留は設定時間で消える。
- 区切るもの／ほかの道との違い: 聞く・頼む間隔と、帰るきっかけ。間隔と段である。
- 分類案: 気持ち寄り。根拠は、断られた直後の遠慮と、長居への落ち着かなさだからである。様子を見る頻度は作り寄りの面。
- 置き換え案: 断りの記憶量の薄れで聞く見込みを戻し、滞在時間に比例する帰るきっかけにする。
- 関わるテスト: 未確認（専用テスト名は拾えなかった）。

###### 094. 知っている予定は60日で古い扱い／予定を伝えるのは1日に1回／生活費10日分を切ると「苦しい」
- 場所・条件: `core/knowsched.py:17`、180-198行で、知っている予定は60日で古い扱いになり、予定を伝えるのは1日に1回。`core/purse.py:34`、123行で、生活費10日分を切ると「苦しい」になる。`core/quals.py:33-34` 資格の申込期限30日前、結果14日後。
- 区切るもの／ほかの道との違い: 情報の鮮度、話題の頻度、懐の苦しさ。日数の段である。資格の期限は制度寄り。
- 分類案: 作り寄り。根拠は、情報管理と制度の区切りが中心だからである。懐の苦しさは気持ちに触れるが、日数換算の値の線である。
- 置き換え案: 予定の鮮度を薄れる量にし、苦しさは残り日数に比例する量にする。資格の期限は残す。
- 関わるテスト: `tools/test_money_reserve.py`（見込み）。

###### 095. スキルは10日使わないと鈍り始め、その後は連続的に下がる／借りた回数は30日窓／借金の猶予14日
- 場所・条件: `core/life.py:29-33`、150-161行で、スキルは10日使わないと鈍り始め、その後は連続的に下がる。`life.py:533`、551行で借りた回数を30日数える（047と重なる）。`life.py:621`、684行付近で借金の猶予は既定14日を過ぎた分で効く。`life.py:755` 同じ出来事が14日以内にあったかで文面・効きが変わる。`life.py:779-824` 機嫌の理由は12時間以内だけ効き、頼みごとは12時間で古くなる。`life.py:754-756` お金の頼みが14日以内にもあった場合は頼み方の文面が変わる。
- 区切るもの／ほかの道との違い: 技能の鈍り、借りの記憶、機嫌の理由の鮮度。開始線と窓の段があるが、鈍り方自体は連続である。
- 分類案: 気持ち寄り。根拠は、機嫌の理由と借りの記憶の消え方だからである。スキルの鈍りと借金の猶予は作り・制度寄りの面。
- 置き換え案: 理由の効き目を薄れる量にし（今は12時間で切れる）、借りの記憶量を薄れさせる。スキルの開始線は滑らかな立ち上がりにする。
- 関わるテスト: `tools/test_moneytalk.py`（見込み）。

###### 096. 記憶の問いを作るための窓（直近3日・前後1日・再利用3時間・まとめる10分）
- 場所・条件: `core/memquiz.py:23-27`、279-373行で、記憶の問いを作るための窓。直近3日、相手の出来事は前後1日、同じ問いの再利用3時間、連続メッセージをまとめる10分。
- 区切るもの／ほかの道との違い: 問いの材料の範囲。謝罪・お礼の判定材料にもなるため、単なる保存ではない。
- 分類案: 作り寄り。根拠は、問い生成の材料範囲の設計だからである。
- 置き換え案: 材料の鮮度を薄れる量で重み付けする。
- 関わるテスト: `tools/test_apology_scope.py`（見込み）。

###### 097. キャラ同士の喧嘩後2日たつと和解のくじ／30日会っていない組は仲が50へ寄る
- 場所・条件: `core/pairs.py:46`、284-293行で、キャラ同士の喧嘩後2日たつと和解のくじが始まる。30日会っていない組は仲が50へ寄る。
- 区切るもの／ほかの道との違い: 和解の時期と仲の戻り方。開始日の段がある。
- 分類案: 気持ち寄り。根拠は、喧嘩の怒りが収まる時期だからである。登場人物同士の管理という作り寄りの面もある。
- 置き換え案: 怒りの量を時間で薄れさせ、和解見込みを量と仲で連続に変える。
- 関わるテスト: 未確認（専用テスト名は拾えなかった）。

###### 098. 欲しい品を覚えているのは60分／同じ店へ3時間以内に戻ってもくじを引き直さない／贈り物回数は7日窓
- 場所・条件: `core/shopwant.py:24-25`、75、136、161、174、208-209行で、欲しい品を覚えているのは60分、同じ店へ3時間以内に戻ってもくじを引き直さない、贈り物回数は7日で数える（056と重なる）。`core/tv.py:44`、184行付近で、観た番組を話題にするのは終了後20時間まで。
- 区切るもの／ほかの道との違い: 欲しい気持ちと話題の鮮度。窓の段である。くじの引き直し防止は作り寄り。
- 分類案: 気持ち寄り。根拠は、欲しい気持ちと話題にしたい鮮度だからである。
- 置き換え案: 欲しさ・鮮度を薄れる量にする。
- 関わるテスト: 未確認（専用テスト名は拾えなかった）。

###### 099. 料理を始めて5分以内にやめれば食材が戻る／手伝いの休憩は最大2回・終わってから1時間いられる・飲む間隔30分
- 場所・条件: `core/solo.py:64-65` 料理を始めて5分以内にやめれば食材が戻る。`core/visit.py:25-38`、100、329、362行で、家に上がる慣れは半減期30日で薄れる連続型。手伝いの休憩は最大2回、終わってから1時間いられる、飲む間隔30分。デートの約束は7日残る。
- 区切るもの／ほかの道との違い: 操作の取り消し可否と場面の進行。慣れの薄れ方は連続値化済みだが、回数・間隔の段が残る。
- 分類案: 作り寄り。根拠は、操作と場面管理の区切りが中心だからである。
- 置き換え案: 置き換え対象ではない。休憩・滞在は疲れ・仲で見込みを変える判断もありうる。
- 関わるテスト: 未確認（専用テスト名は拾えなかった）。

###### 100. 立ち話の返事待ち10分・声をかけて断られた相手は3日クールダウン／ポーズ提案の返事待ち15分
- 場所・条件: `core/street.py:48`、351、447行で、立ち話の返事待ち10分、声をかけて断られた相手は3日クールダウン。`core/posing.py:50-51` ポーズ提案の返事待ち15分、二人きりのときの提案頻度は1時間あたりの率。`core/planner.py:27-28` 約束の30分前から2時間は予定を入れられない。
- 区切るもの／ほかの道との違い: 場面の進行と、断られた相手への再接近。提案頻度が率で表されているのは連続的な例だが、クールダウンは硬い。
- 分類案: 作り寄り。根拠は、場面管理と再接近の抑制が中心だからである。断られた記憶は気持ちに触れる。
- 置き換え案: 断りの記憶量の薄れで再接近の見込みを戻す。
- 関わるテスト: 未確認（専用テスト名は拾えなかった）。

###### 101. 生活の波の時期は4〜16日・4〜18日の三角分布
- 場所・条件: `core/waves.py:47-49`、110、215-219行で、生活の波は通常4〜16日、波4〜18日の三角分布。時期の長さ自体は乱数で、性格・値ではあまり変わらない。
- 区切るもの／ほかの道との違い: 気分の波の周期。分布は滑らかだが、性格・値で変わらない。
- 分類案: 作り寄り。根拠は、生活の変化を作る仕組みであり、相手への判定ではないからである。
- 置き換え案: 波の長さ・振幅を性格で変える判断もありうる。F34の主対象ではない。
- 関わるテスト: 未確認（専用テスト名は拾えなかった）。

###### 102. 食材・冷凍品の日持ち、家電の寿命と故障の兆し2〜14日
- 場所・条件: `core/items.py` 食材・冷凍品の日持ち、家電の寿命と故障兆し2〜14日など。
- 区切るもの／ほかの道との違い: 物の性質。気持ちの判定ではない。
- 分類案: 保存・表示等（メタでない）。根拠は、物の劣化・寿命の表現だからである。
- 置き換え案: 置き換え対象ではない。
- 関わるテスト: 未確認（専用テスト名は拾えなかった）。

##### 保存・表示・操作寄りのもの（主一覧と分けて短く）

###### 103. 記録の保持期間・件数上限（判定材料になるものは各項目に併記済み）
- 場所・条件: `core/chat.py:437`、805行でトーク500件・表示200件。`core/appoint.py:135` 終わった約束は30日・最大60件。`core/circle.py:879` 抜けた人は120日後に記録から消える場合がある。`core/kakeibo.py:22-23`、57-107行で生記録120日・家計簿400日。`core/rhythm.py:20`、158行付近で生活リズムの状態は4日。`core/engine.py:5506` 作業記録は1日。`core/regard.py:127` `FREE_RETRO = 90 * 86400`、以前のセーブの下地作りで90日より前の約束を使わない。`core/regard.py:130` `FREE_ASK_REPLY = 3 * 86400`、聞いてから3日以内に伝えると「聞いた甲斐があった」返事になる（こちらは判定に効く）。
- 区切るもの／ほかの道との違い: データの保持と表示範囲。判定材料になる保持（065の予定3日、085の背景ログなど）は各項目に書いた。ここに挙げたものは主として保存・表示である。
- 分類案: 保存・表示等（メタでない）。根拠は、セーブの肥大化防止と表示範囲だからである。ただし保持を切ることで判定材料が消える場合は気持ちの段になりうるので、段2では切り分けが要る。
- 置き換え案: 置き換え対象ではない。判定に使う記録は、薄れる量として持つ形に寄せると保持期間と判定窓のずれ（031など）を避けられる。
- 関わるテスト: `tools/test_manners_oldsave.py`（見込み）。

###### 104. 統計・通知・バックアップ・追跡記録の上限
- 場所・条件: `core/freetable.py:33` 試合記録500件。`core/games.py:234-250` 統計3000件。`core/remote.py:27` 通知の控え40件。`core/store.py:114` バックアップ5世代。`core/trace.py:19-21` 追跡記録14日・20000行。`core/debugdump.py` 文字数・エラー件数・行数の上限。
- 区切るもの／ほかの道との違い: データの保持。キャラの気持ちの判定ではない。
- 分類案: 保存・表示等（メタでない）。根拠は、記録の上限だからである。
- 置き換え案: 置き換え対象ではない。
- 関わるテスト: 未確認（専用テスト名は拾えなかった）。

###### 105. ミニゲーム内部の回数・手数・盤面条件
- 場所・条件: ミニゲーム内部の回数・手数・盤面条件全般。`core/backgammon.py` は対象外として読んでいない。
- 区切るもの／ほかの道との違い: ゲームのルール。キャラの気持ちの判定ではないため、主一覧には入れていない。
- 分類案: 保存・表示等（メタでない）。根拠は、ゲームの決まりだからである。対戦相手としての粘り・降参などを日数・回数で決めている箇所があれば別途拾う必要があるが、本書では確認していない。
- 置き換え案: 置き換え対象ではない。
- 関わるテスト: 未確認。

---

#### 既に外し済み・連続値化済みのもの

段2の置き換えの型として既にあるもの。短く挙げる。

- `love.LIVE_AFTER`（付き合って30日から同居を持ちかける線）は12/07に外し済み。現在は `core/love.py:349-362` の `live_line()` が、付き合いの短さを `LIVE_K × exp(-d / τ)` で恋心の線へ足す。`τ` は慎重さと依存度で連続的に変わり、おおよそ50〜330日。付き合う前に知っていた期間も0.25倍で数える。F34の考え方の実装例である。
- `core/love.py:58-65` 恋心は落ち着く先へ時間で寄る。ドキドキのならしは時定数7日。嫉妬に気づいた新しさは10日で1/eになる形。
- `core/regard.py:95-96` あなたの癖の記録は1件ごとに0.97倍、日数では半減期30日で薄れる。ただし014の使う／使わないの線が残る。
- `core/bind.py:36`、98行で縛りの記録は半減期14日で薄れる。ただし062の距離置き期間は乱数の段。
- `core/attach.py:28` 尽くした帳簿は1日ごとに0.85倍になる。ただし063の1日の幅の上限が残る。
- `core/prefs.py:13-23` 覚えた好みは半減期30日で薄れる。機嫌40未満では働きかけに効かない線がある。
- `core/visit.py:25`、100行で家に上がる慣れは半減期30日で薄れる。
- `core/visitmark.py:56`、162、555-569行で来客の痕跡は半減期1.5日で薄れ、きれい好きさや隠すかどうかで半減期が変わる。ただし083の言える窓が残る。
- `core/showoff.py:21`、50-56行で見せたい気持ちは半減期12時間で戻る。ただし086の速度切り替えが残る。
- `core/bonds.py:973-984` 自撮りの抑制は、最後の写真からの時間で滑らかに戻る。ただし061の24時間窓が残る。
- `core/bonds.py:637-654` 連絡しすぎの我慢量 `tolerance()` は性格・間柄・好感度・信頼・機嫌・寂しさ・依存度で連続的に変わる。ただし054の24時間窓が残る。
- `core/react.py:192-194`、531-536行付近で返事待ちの重さは、2時間後から起きている時間に比例して増える。ただし072の開始と48時間の打ち切りが残る。
- `core/topics.py:289-290` 話題の鮮度は14日かけて線形に落ちる。ただし082の21日消去が残る。
- `core/life.py:29-33` スキルの鈍りは10日後から連続的に進む。開始線は残る（095）。
- `core/quarrel.py:196-201` 言い争いの持続に根に持つ度合いが効く。ただし071の期限が残る。
- `core/posing.py:50-51` 二人きりのときの提案頻度は1時間あたりの率で表されている（100）。

#### 段2へ渡すときの注意

- 同じ型が多数ある。特に「窓内の回数×点数／確率、窓で急に消える」型（003、004、022、023、030、031、034、041、043、044、047、051、056、074、079、084、085、087）と、「解禁日までゼロ」型（001、005、008、010、011、012、018、046、050、060）、「連続日数で開始」型（006、058、068）、「暦日で枠・回数が戻る」型（013、035、040、053、063、069、075、091、094）が繰り返し現れる。型ごとに置き換えの部品（薄れる記憶量＋性格の重み）を決めると、個別の調整が減る見込みである。
- 記録の保持期間と判定窓がずれている箇所がある（031の謝罪記録24時間・判定4時間、033のお礼の記録48時間・鮮度24時間、056の贈り物記録30日・判定7日）。薄れる量として持つ形に寄せると、このずれ自体が消える。
- 分類案で「作り寄り」としたものにも気持ちの面があるものが多い（024、036の抑制、050の働きかけ間隔、025の代替案上限など）。段2でどこまで連続値化するかは開発側の判断である。
- 制度・物理・場面管理として硬い線が自然なもの（027の約束時刻、089の操作範囲、092の雇用、094の資格期限、102の物の日持ち、103〜105の保存・表示・ゲームの決まり）は、無理に気持ちの連続値へ置き換える対象とは限らない。
- テストは、置き換えた判定ごとに、性格・値で時期がばらつき一律の日に固まらないことを確かめる方針（原文）。本書の「関わるテスト」は見込みを含むため、段2では実際に読んで確かめる必要がある。

### F36 画面の精査: ほかの見づらい所を洗い出して直す — 重（段に分ける）

- 状態: 未着手・追加 12/13（ユーザー「ここに書いてないものもまずいところはあると思うので要精査」「効くことあれば何でも」）。まとまり S135（群 11）。
- 段 1（洗い出し）: 実機のセーブの写し（`data/` を画像以外一時フォルダへ写し、`settings.json` の `comfy.port` を使っていない番号にして ComfyUI に投げないようにする）を別ポート・`--no-browser` で開き、右の欄の各タブ・各ポップ・スマホ幅を一巡して、見づらい所を一覧にしてこの項目に書く。見る観点:
  - 右の細い欄に詰め込んでいて、ポップにしたほうが読みやすいもの（A106・A108 の方針。**お金・ログ・情報のタブ**も対象。お金は株 A111 と一緒に考える）。
  - 文の羅列（「ラベル: 値」の長い並びや、1 行の文が何十行も続く所。関係性・留守中の報告と同じ症状）。
  - 同じ役目なのに見た目が違う部品（検索欄は `search-box`・チップ・−/＋ の並び。画面部品の決まり）。
  - 長い説明文（`hint`）が常に出ていて、本体が下に押されている所（📖 の説明書へ寄せられないか）。
  - スマホ幅（375px）で横にはみ出す・重なる所。
- 段 2 以降: 一覧の種類ごとに 1 セッション。画面だけの変更なら設計は不要。スクロールする欄・ポップを足したら `test_focus_keep` の「スクロール位置」の節に足す。
- 遡及: しない（画面だけ）。

### F38 外出中・移動中・仕事中・就寝中などの覆いで、右の欄が隠れて使えない — 軽〜中

- 状態: 未着手・追加 12/14（ユーザー「移動中のウィンドウとか出てると右のフレーム隠れるの不便すぎる」「移動中だけじゃないよ」→ 今はしない → 残件に）。まとまり S138（群 11）。
- 原因（12/14 にコードで見た）: 在席が外出中（移動中を含む）・仕事中・就寝中・そばを離れている（`static/app.js` の `AWAY`）の間に出る覆い `#away-overlay`（`renderAway`）が、ヘッダーより下の全体にかかる（`static/style.css` の `.away-overlay`: `position: fixed; inset: 58px 0 0 0`・背景 82%・ぼかし）。右の欄（一人で・お金・持ち物・関係性・ログ・情報のタブ）もまとめて覆われ、見ることも押すこともできない。最初の版（10/18 `38a27d4`）で「家にいないので家の画面は使えない」を画面全体の幕で表したのが元で、その後、通話の欄・移動の経路・別れぎわの言葉などを覆いのカードに足し続けた。
- やること: 覆いを左の絵の側（`.stage`）だけにかけ、右の欄はいつもどおり見えて押せるようにする。覆いのカード（帰る・経路・移動中にすること・通話の欄・別れぎわ）は絵の側にそのまま出す。できないことはサーバーがコマンドごとに断っている（`blocked` / `available`）ので、右の欄の「一人で」のボタンが押せる = できる、を突き合わせて確かめる（外出中に家事などが押せて見えないか）。通話の欄（`callBar`）が覆いと「一人で」タブに二重に出ないか。スマホ幅（980px 以下は `inset: 0`）では、絵と欄が縦に並ぶので、覆いを絵の側だけにして欄を下に出すかを画面で見て決める。
- 窓（地図・スマホ・設定など 28 か所の `showModal`）は今のまま（12/14 ユーザーが決めた）。F38 は覆いだけを直す。窓を非モーダルにする話は F39 に分けた。
- 遡及: しない（画面だけ）。
- テスト: 画面だけなので内蔵ブラウザで、外出中・移動中・仕事中・就寝中それぞれで右の欄のタブが開けて押せることを確かめる。欄の描き直しでスクロール位置・フォーカスが戻らないこと（`test_focus_keep`）。
- セリフ: 無し。

### F39 地図・スマホ・設定などの窓を開くと、後ろ全体が押せない — 中
- 状態: 未着手・追加 12/14（F38 の着手前の問いで、窓は今のまま F38 を覆いだけにすると決めた。窓の側は別に残す）。まとまりは F38 のあと、群 11 で。
- いま: 28 か所の `showModal`。開いている間は後ろ全体が暗くなり、右の欄も押せない。F22 の着信の札の置き場もこの前提。
- やること（案）: 窓を開いたままでも右の欄が使えるように、非モーダルにするかを窓ごとに仕分ける（入力の途中で後ろが動くと困る窓は今のまま）。着信の札の置き場を合わせて直す。
- 設計: 要（窓ごとの仕分け）。

### F37 服装が季節・気温に無頓着で、服もほとんど買わない — 中〜重

- 状態: 未着手・追加 12/14（ユーザー「11℃ でサンダルはありえない」「暑さ寒さの得意不得意は個体差・性格差であっていい」「服買わなさすぎ。ずっと同じ服を中でも外でも着てる」「ファッションに興味がない性格でもいいが、それにしても非現実的な域で一辺倒」）。まとまり S137（群 3）。
- いま（12/14 に読んだ）:
  - **いつもの服が気温を見ない**: `wardrobe.self_pick` は日ごとのくじで 45% が「今日はいつもの服」（`None` を返す）になり、キャラの文の服装 `outfit_default` / `outfit_outing` をそのまま着る。この文は出会いのときのくじ（`defaults/newface.json` の「普段の服装」「お出かけ着」: `dress, cardigan, sandals`・`t-shirt, denim shorts`・`coat, scarf, …`）で一年中同じ。11℃ のサンダルも真夏のコートもここから出る。気温の重み（`season.fit_weight`）は残りの 55% の候補にしか効かず、それも下限 0.08 の柔らかい重み。
  - **靴は気温を見ない**: `_pick_coord` の靴は好みと色だけで選ぶ。靴の暖かさは 0〜0.5 と小さく、全体のずれ（`temp_gap`）ではほとんど効かない。
  - **持っている服が少ない**: 本人が買うのは `wardrobe.step` の一日 3%（服好き 6%）・所持金の 3 割以下の品だけで、季節や手持ちの足りなさを見ない。実機（12/14）では 11 人中 4 人が持っている服 0 着（= 一年中いつもの服）、自分で買った服は多い人で 5 着。候補が無いと、家でも外でも同じ文の服になる。
- 案（着手時に確かめて「設計」に書く。最小の形: 防寒を部位ごとの値にし、いつもの服も含めて全部の服をその判断 1 本に乗せる + 買う理由を「足りない」「欲しい」の 2 つに）:
  - いつもの服の文も、部品（`find_parts`・`text_warmth`）から暖かさを出して他の候補と同じ重みで選ぶ（「今日はいつもの服」の 45% の一律のくじはやめ、いつもの服は好みの重みが高い候補の 1 つにする）。気温のずれが大きい服は、重みの下限ではなく外す（寒がり・暑がり `traits` の heat / cold で、外す線そのものがずれる。暑さに強い人は真夏も平気・寒さに強い人は薄着でも出る）。
  - **防寒は部位ごとに見る**（12/14 ユーザー「服には防寒のパラメータがいるかも」「足し算で判断するのが間違いで、各部位（首・上半身・下半身・足元）で見るべき」）: いまは `season.total` で全身の暖かさを足し、気温と 1 つの数で比べている。これだとコートを着ればサンダル・素足でも寒くない扱いになる。→ 部位を **首・上半身・下半身・足元** の 4 つにし、服ごとに「どの部位をどれだけ覆うか」の防寒の値を持つ（例: マフラー = 首、ニット = 上半身、ワンピース = 上半身 + 下半身、ロングコート = 上半身 + 下半身、タイツ = 下半身 + 足元、ブーツ = 足元）。部位ごとに重ね着を足して、その部位の要る暖かさと比べる。**どれか 1 つの部位でも**寒すぎ / 暑すぎなら外す（線は寒がり・暑がりでずれる）。いまの `warmth` 1 つの値は、部位ごとの値に置き換える（同じ概念を 2 つ持たない）。
    - いま（12/14）: 値の入れ物 `season.warmth`（服の `warmth`）はあるが、既定の服 192 着のうち書いてあるのは 0 着で、全部が季節の札・種類・大胆さからの推測。靴はサンダル 0.0・スニーカー / パンプス / 厚底ブーツ / レインブーツ 0.2・季節の札のあるブーツ 0.5 と差がほぼ無く、服の編集画面にも出ていない。
    - 既定の全部の服に部位ごとの防寒の値を書き、服の編集画面で見て直せるようにする。推測は、値の無い自作の服のためだけに残す（区分 slot から覆う部位を決め、季節の札から値を出す）。
    - 要る暖かさも部位ごとに変える（首と足元は寒さが出やすい、など）。寒がり・暑がりはまず全部の部位にかかる 1 つの値のままでよい（足すのは「足元だけ冷える人」が要る理由を示せたとき）。
    - 部位ごとの判断は、外に羽織るもの（`outer_pick`）・家で着替えを頼まれたとき（`temp_feel`）・着てみて（`tryon_feel`）・体調の `risk`（寒い外）の判断にも同じ道で使う（別の道を作らない）。
  - 靴: 季節の札（サンダル = 夏・ブーツ = 冬）と気温で選ぶ。文の服装の靴の語（`SHOE_RE`）が気温に合わなければ、持っている靴か季節の既定の靴に差し替える。
  - 服を買う: 理由を 2 つ持つ（12/14 ユーザー「ファッション好きは防寒性のあるアイテムを持っていても買うとかにしないと、また一辺倒になる」）。
    - **足りないから買う**: いまの気温でどこかの部位を覆える服が手持ちに無い（家用・外用それぞれ）。服に興味の無い人も、これは最低限買う（寒いのにサンダルしか無い、を続けない）。
    - **欲しいから買う**: 足りていても、服への興味（`fashion` の好み・`likes` の fashion）が高いほど季節ごとに新しい服を買う。季節の変わり目・街に出たとき・お金に余裕があるときに起きやすい。持っている服と系統や色がかぶるものは避けやすい（同じ物ばかりにならない）。
    - 頻度は興味とお金からの連続値で散らす（性格の一覧で決め打ちしない）。興味の無い人は「足りないから」だけ、好きな人は「欲しいから」が主になる。どちらの理由で買ったかは服の記録に残す（セリフ・画面に使える）。
  - 家と外: 家の中の服（`HOME_KINDS`）と外の服を分けて持つ前提を確かめる（いつもの服は家用の文 / 外用の文が別。持っている服 0 着の人も、家用の最低限を持つ）。
- 当たる所: `core/wardrobe.py`（`self_pick`・`_pick_coord`・`step`・`outer_pick`・`temp_feel`・`tryon_feel`）・`core/season.py`（`warmth`・`total`・`gap`・`fit_weight`）・`core/body.py` の `risk`・`core/engine.py` の服を決める所（`plain_outfit`）・`defaults/outfits.json`（全部の服に部位ごとの値）・`static/app.js` の服の編集画面。セリフを足すなら（「寒いからブーツにした」など）全性格ぶん別コミット。
- テスト: `test_wardrobe` 系・`test_season`。部位ごとの判断（コート + サンダルは 11℃ で外れる・コート + ブーツは通る・マフラーの有無で首だけ変わる）／11℃ の日にサンダル・半袖短パンの外出が出ない（寒さに強い人の割合は式で確かめる）／真夏にコートが出ない／服 0 着の人でも季節の服を買い揃えていく／興味のない人は買う数が少ない・服好きは足りていても季節ごとに買う（ループで回さず式で）。
- 遡及: 部位ごとの値は既定の服の定義に書くので、`data/outfits.json` で上書きしている服にも既定の増分の仕組みで一度だけ足す（ユーザーが直した値は上書きしない）。持っている服 0 着・季節の服が無い人に、その季節に着られる最低限を一度だけ買った扱いで足すかを着手時に判断する（不具合で付いた不利益に当たるなら足す）。

### F40 性格「狂気を孕む無邪気」（mujaki）のセリフが決め台詞に頼っている — 中〜重

- 状態: 未着手・追加 12/16（ユーザー「前にプルリクをマージしてもらった新性格も、台詞回しがかなり怪しい」）。まとまり S140（群 5）。muse の S13（12/14 取り込み）の作り直し。
- 見立て（12/16 に数えた）: 2418 行のうち「困った顔 / 困る顔」39 行・「試し / 試す」34 行・「どうなるか」27 行で、約 100 行が同じ言い回しで性格を言わせている（例「雀荘だ！ みんな真剣な顔してる。困った顔もいっぱい見られそう」）。WORKFLOW・MUSE.md の「口癖・決め台詞で性格を出さない」に反する。残りの多くは天真（`tenshin`）と見分けがつかない（「えへへ」31 行。天真は 28 行）。見たがるのは本人なのに相手に問い返す取り違えもある（「📱『……ねえ、困った顔、見たいの？』」）。
- やること: 「狂気」を説明させず、中身で出す。相手が困る場面で、気づかずに一歩踏み込む・平然と続ける・謝っても理由が分かっていない、を地の口調で。決め台詞の行は全部書き直し、天真と同じ温度の行は、この性格ならどう受け取るかで書き直す。書く前に主な場面の 30 行ほどをユーザーに見せて芯を合わせる（MUSE.md 4 章と同じ）。直したあと、上の言い回しの出現数と、天真・いたずら・サディストと同じ行の数を数えて本文に出す。
- 遡及: セリフだけなので、いまのキャラにもそのまま効く（セーブは触らない）。
- テスト: `check_persona`・`check_tone`・`test_personas`。
- セリフ: この項目そのもの。

### F41 muse の S100（料理待ち・食事中の別れ）を取り込んだ分の点検とリファクタリング — 軽〜中

- 状態: 未着手・追加 12/16（ユーザー「すでにマージしたものについてはリファクタリングが必要」）。まとまり S141（群 5）。12/14 取り込み（`2613ccb`・直し `2dee81a`・セリフ `4996f7e`）。
- やること: 取り込みのときは不具合（条件の括弧）と抜け（食事の途中のセリフ）を埋めただけで、作りそのものは見直していない。`core/parting.py` の足した 53 行・`core/engine.py`・`core/bonds.py` の分を読み、食事の判定がほかの所（`core/body.py` の食事中・同居の食事）と別の道になっていないか（統一して例外を足す）、値のしきいの段の足し算になっていないか（値に比例する形）、`tools/test_meal_parting.py` に「効いてはいけない所」があるかを確かめ、要るものを直す。
- 遡及: 直す中身しだい（セーブの形を変えなければしない）。
- テスト: `test_meal_parting` と、`parting`・`engine` を触るなら決まりの 4 本。
- セリフ: 無し（場面を変えたら全性格ぶん）。

### F42 同じ日に時間を空けて会い直しても、前に多くしたコマンドが「うんざり」の数に残る — 軽

- 状態: 未着手・追加 12/16（ユーザー「一日に複数回時間を空けて会った場合、前回多用したコマンドが今回もうんざりの判定にかかってるっぽい」）。まとまり S145（群 5）。
- 原因（12/16 に確かめた）: `bonds.realize`（`core/bonds.py` 593 行あたり）は、コマンドごとの回数を日ごとの記録 `st["gain_day"]["acts"]` に数え、日が変わるまで消さない。朝に会って 3 回したことは、夕方に会い直しても 4 回目と数えられ、うんざりのくじ（`n >= 2` で `0.12 × (n − 1)`、上限 0.5）に入る。しかも「3 回目から」は回数の区切りで、メタ判定の禁止（一律の回数ゲート）にも触れている。
- 直し方（最小の形: 日ごとの回数を、時間で薄れる値 1 つに置き換える）:
  - コマンドごとに「飽き」の値 `{v, t}` を持ち、するたびに 1 足し、時間とともに指数で減る（半分になるまでの時間は性格の値と個人の揺らぎで。目安 1〜2 時間）。うんざりの見込みはこの値の連続の式にする（区切りの回数を置かない）。続けて何度もすると上がり、時間を空けて会い直せば薄れている。
  - 日ごとの伸びの上限（`gain_cap_affection` / `gain_cap_trust` で鈍る分）は「その日に仲が深まりすぎない」線で、繰り返しとは別。今回は触らない（触るなら別の項目に）。
- テスト: 同じコマンドを続けてするとうんざりの見込みが上がる / 数時間空けると下がっている / 日をまたいでも同じ式で薄れる（日の境で急に消えない）。くじは式で確かめる。`test_bonds`・`test_realism`。
- 遡及: 前の形の `acts`（日ごとの回数）は読み捨てる（その日の残りだけの値なので移さない）。

### F43 あなたと付き合っている相手にも「恋人がいるか聞く」が出る — 軽

- 状態: 未着手・追加 12/16（ユーザー「付き合ってても恋人がいるか聞けるの変」）。まとまり S146（群 5）。
- いま（12/16）: `ask_single` は、会って（`defaults/actions.json` の `when` は `free=true` だけ）も、スマホ（`chat.KINDS`・`GROUPS` の「話す」）も、電話（`phonetalk`）も、会話の中（`facetalk.PITCH`）も、あなたとの仲を見ずに出る。
- 直し方: あなたと付き合っている相手（`bonds` の恋人の段。同居・婚約も含む）には、4 つの入口のどれにも出さない。出す / 出さないの判定は 1 つの関数にまとめ、4 つの入口はそれを引く（統一して例外を足す）。ほかに付き合っている人がいないかの疑いは、今の「問い詰める」（`confront`）と来客を聞く（`vm_*`）が受け持つので、代わりの行動は足さない。
- テスト: 付き合っている相手には 4 つの入口とも出ない / 付き合う前は出る / 別れたらまた出る。`test_manners`・`test_phone_talk`・facetalk のテスト。
- 遡及: 無し。

### F44 スマホで伝えられることが、会って・会話の中では伝えられない — 軽〜中

- 状態: 未着手・追加 12/16（ユーザー「こちらの忙しい時間帯とかのスマホで伝えられるのに会話で伝えられない項目が変」）。まとまり S147（群 5）。
- いま（12/16）: 空いている時間を伝える（`tell_free`。`regard.tell_free`。A60）はスマホだけで、会って伝える行動にも会話の中（`facetalk.PITCH`）にも無い。ほかの人と会うと伝える（`tell_plan`）は会って言える（`actions.json`）が、会話の中には無い。
- 直し方:
  - 段 1（洗い出し）: スマホの `chat.KINDS` と会って伝える行動（`actions.json`）・会話の中（`facetalk.PITCH`）を並べ、「会っていても言えて自然なのに、スマホにしか無いもの」を一覧にして、ここに書く（遅れると伝える・居場所を聞くのように、離れているときだけ意味のあるものは除く）。
  - 段 2: 一覧の項目を会って・会話の中でも言えるようにする。判定はスマホと同じ関数を通す（`tell_free` なら `regard.tell_free`。新しい道を作らない）。枠を選ぶ欄はスマホと同じ部品を使う。会話の中で言ったら、話を終わらせずに続ける（`tell_bday` と同じ扱い）。
  - 選択肢の名前は意図の形で、スマホと同じ名前にする（同じ意味は同じボタン）。
- セリフ: 会って言われたときの受け答えが今のスマホの文（📱『』）しか無ければ、会っての文を全性格ぶん（別コミット）。
- テスト: 会って・会話の中で伝えても、スマホと同じ記録（`regard` の空いている時間・`told_plan`）が残る。新しい欄があれば `test_focus_keep` に足す。
- 遡及: 無し。

### F45 外食で料理を待っているあいだに「料理の話をする」と、食べている絵とセリフになる — 軽

- 状態: 未着手・追加 12/16（ユーザー「料理待ちに料理の話をすると食事シーンの画像になる。セリフも多分食事」）。まとまり S150（群 5）。
- 原因（12/16 に確かめた）: `engine.meal_with`（`core/engine.py` 1246 行あたり）は、店で過ごしているあいだ（`ctx["spot"] == "eat"`）なら外食の段（`core/dine.py` の stage: seat 入るまで待つ / order 注文 / food 料理を待つ / eat 食べている）を見ずに `out` を返す。`food_talk` の条件は `meal!=none` で、`meal=out` の反応は絵の文が `eating`、セリフも「これ、おいしいですね」など食べながらのものなので、料理が来る前でも食事の場面になる。食べ終えて店に残っているあいだも同じ。
- 直し方（統一して例外を足す: 新しい判定を作らず、S100 で作った食事の途中の判定 `body.meal_state` を使う）: 店では `meal_state` が「店で食べている」（`kind == "eat"`・`src == "dine"`）と言うあいだだけ `out`、それ以外（入るまで待つ・注文・料理を待つ・食べ終えた）は `none`。`dine` の記録を `meal_with` から直に読まない（判定が 2 本になるため）。
  - 料理を待つあいだの料理の話（「何にした？」「楽しみですね」）を出すなら、セリフが全性格ぶん要る（28 性格が `food_talk` の食べながらのセリフを持っている）。上の直しでは出さない（待ちのあいだは今の「話す」）。待ちの料理の話を足すかは、着手のときにユーザーに聞く。
- テスト: 新しく `tools/test_dine_talk.py`（seat / order / food の段では `meal=none`・eat の段で食べ終える時刻の前は `out`・食べ終えた / 外食の記録が無い / 別の人との外食は `none`・店にいなければ `out` にしない）。`test_meal_talk`・`test_dine`・`test_meal_parting`。`test_dine` は表示に絵文字があるので `PYTHONIOENCODING=utf-8`（`run_test.py` から流せば要らない）。
- 遡及: 無し（場面とセリフの選び方だけ）。

### F46 好感度が高いと、表情が笑顔に固まる — 軽〜中

- 状態: 未着手・追加 12/16（ユーザー「いま好感度高いと表情が笑顔に固定化される」。A118 の慣れの話に関連して）。まとまり S152（群 5）。
- 原因（12/16 に確かめた）: 値ごとの状態の層（`defaults/params.json` の `tags`。`engine.active_tags` → `build_prompt` の「状態: …」）に笑顔の語が 2 つある。
  - 好感度 `affection>=80, asleep=false` → `loving gaze, gentle smile`。好感度はその場の感情ではなく積み上がった気持ちで、一度 80 を超えるとほぼ下がらないので、どの絵にも `gentle smile` が付き続ける。
  - 機嫌 `mood>=75, asleep=false` → `smile, happy, cheerful`。
  - 状態の層は、行動・反応の層の表情（`looking down`・`pout`・`teary eyes` など）と**並べて足されるだけ**で、どちらを優先するかの決まりが無い。拗ねている・落ち込んでいる反応の絵にも笑顔の語が混ざる。
- 直し方（着手時に確かめる。最小の形）:
  - 好感度の状態タグから表情の語（`gentle smile`）を外す。好感度は「その場の顔」ではないので、出すなら目線・距離のような、表情とぶつからない語だけ（`loving gaze` を残すかは、絵で確かめて決める）。
  - 表情の優先: 反応 > 行動 > 状態。反応か行動の層に表情の語があれば、状態の層の表情の語（機嫌の `smile` など）は外す。表情の語の一覧は `defaults/prompts.json` の定義に置き、コードはキーで引く（プロンプトは直書きしない決まり）。外したことは層の一覧に「除外」として見せる（今の `remove_tags` と同じ見せ方）。照れの赤み（`_blush_by_shyness`）は表情ではなく顔色なので、外さない。
  - 機嫌の笑顔も、機嫌が高い間ずっと付くので、反応・行動に表情が無いとき（ふだんの場面）だけ付く形で足りるかを確かめる。
- テスト: 好感度 90・機嫌ふつうで、反応に表情が無い場面の絵の文に `smile` が無い / 機嫌 80 で反応が `pout` のとき `smile` が入らない / 反応に表情が無ければ機嫌の `smile` は残る / 照れの `blush` は反応の表情があっても残る。`test_promptedit`・絵の文を組むテスト。
- 遡及: 無し（これから作る絵だけ。作った絵は作り直さない）。

### F47 最初の服を持っていない人がいて、持ち服に無いセーターとロングスカートで描かれる（お願いの一覧に出ない）— 軽〜中

- 状態: 未着手・追加 12/16（ユーザー「お願いで着てもらえる服に自分で買ったもの入ってない？いつも着てるセーターがトップスにないけど、ボトムスのスカートも」）。まとまり S153（群 3）。
- 確かめたこと（12/16。実機のデータ `data/` を読んだ）:
  - 自分で買った服（`clothes` の `from: self`）は、お願いの一覧（`wardrobe.owned` → 服の棚・コーデを組む）に**入っている**（ナズーリンの自分で買ったニット・ロングスカートは出る）。
  - 抜けているのは**最初の服**（`STARTER` = casual・lounge・pajamas の部品: ニット・ロングスカート・パーカー・ショートパンツ・パジャマ上下）。最初の服を持たせる所（`engine` 起動時 386 行あたり）は `"clothes" not in c` のときだけで、`clothes` が空の並び `[]` の人には持たせない。服の持ち方の作り直し（`wardrobe.migrate`。キャラごとの `wardrobe` を服の一覧へ）で、個別の服を持っていなかった人は `clothes = []` になった（`origin` の無い、以前からの人）。
  - 選べる服が無いときの服装は埋め草 `wardrobe.DEFAULT_OUTFIT`（`casual clothes, knit sweater, long skirt`。`engine._base_scene` 1119 行あたり）で、持ち服に無いセーターとロングスカートで描かれる。持ち服には無いので、お願いの一覧に出ず、コーデを組むでも外せない。
  - いまのワールド（vLIFE）で当たっている人: ヒフミ・ヒナ（0 着）、レミリア（贈った服と自分で買った 1 着だけ）、ナズーリン（自分で買った 5 着だけ。パーカー・パジャマが無い）。
- 直し方:
  - 最初の服を持たせる条件を「`clothes` が無い」から「最初の服の部品を持っていない」に直す（空の並びでも、贈り物だけでも）。持っていない部品だけを足し（`from: default`）、持っているものは動かさない。
  - 遡及（不具合で付いた不利益なので必ず遡る）: 起動時に一度だけ、全キャラ（全ワールドで共通の定義）に上の足しを当てる（当てたら印。二重にしない）。足したあとは、いつもの服（`seed_usual`）も持ち服から選び直す。いまの見た目（セーターとロングスカート）は、足したニット・ロングスカートと同じなので、見た目は変わらない。
  - 埋め草 `DEFAULT_OUTFIT` は、持ち服の部品で組める人には使わない（持ち服から組む）。どうしても組めないとき（持ち服を全部手放したなど）の最後の手としてだけ残す。そのときも、描いている服がお願いの一覧に無いことにならないか確かめる。
- テスト: `clothes: []` の人・贈り物だけの人・自分で買った服だけの人に最初の服が足され、持っていた服と記録（贈った・時刻）は残る / 二度目の起動で増えない / 足したあとは服の棚のトップス・ボトムスにニット・ロングスカートが出る / いつもの服の絵の文が持ち服の部品から組まれる。`test_wardrobe`・`test_clothes_shops`・`test_fashion`。
- 遡及: 上のとおり（最初の服の部品を足す・いつもの服を選び直す。服の記録・贈った記録は動かさない）。

### F48 夜中に電車の道の「おまかせ」を選ぶと、始発を何時間も待つ道になる（引き返すと遠い駅にいる）— 軽〜中

- 状態: 未着手・追加 12/17（ユーザー「コンビニ行こうと電車経由の道のりの途中で終電迎えたみたいで、仕方なくキャラクターの家に引き返そうとしたら自宅周辺の駅にワープしてるっぽい」）。まとまり S155（群 5）。
- 確かめたこと（12/17。実機のセーブを一時フォルダに写し、当時の時刻で道を引き直した）:
  - 12/16 23:55、レミリアの家（泊まり中）から一人でコンビニ（中島駅前店 `convenience:6`。東へ約 1.5 km）へ、電車の道 `route:0` で出かけた。その道は「中央駅（自宅最寄り `station`）まで**西へ**自転車 11 分 → 中央駅で**始発を 291 分待つ** → 04:58 の電車 → 05:08 着」（313 分）。
  - 同じときの候補: 歩き 29 分・**自転車 10 分**・タクシー 20 分。行き方の判定の一番（`best`）は自転車。
  - 00:21 に「引き返す」を押したとき、道のとおり中央駅で始発を待っていたので、そこから戻る形になった（引き返す処理 `geo.head_home` → `cut` は正しく、ワープではない）。そのあと自転車で駅前店へ（1 分）→ レミリアの家へ（17 分）。
- 原因:
  - **「おまかせ」が 2 つある**: 行き方全体の「おまかせ」（`how: auto`。`geo.py` 312 行あたり。いちばん早いもの = このときは自転車）と、電車・バスの道の種類の「おまかせ」（`geo.VARIANTS` の `auto`。`route:0`。「乗り換え少なめ」などと並ぶ、電車の道の中での既定）。経路のカード（`static/app.js` の `routeList`）は後者を「おまかせ」と出すので、いちばんよい行き方に見える。
  - **歩くより遅い電車の道も出す**: 始発待ちで 313 分の道が、歩き 29 分・自転車 10 分のときにも「この経路で行く」として出る。カードに「04:58発（始発を待つ）」の注はあるが、選ぶ理由のない道。
- 直し方:
  - 電車の道の種類の名前を「おまかせ」から変える（例「早い順」。行き方全体の「おまかせ」と同じ名前にしない。同じ意味は同じ名前・違う意味は違う名前）。
  - 歩き（と、使える自転車・車）で着くより遅く着く電車・バスの道は、候補に出さない（`geo.routes` の `keep`）。終電のあと・始発の前に、電車でしか行けない遠い所なら、始発待ちの道は今のまま出る（注「始発を待つ」つき）。
  - 移動中の表示で「中央駅で始発を待っている（あと○分）」が目に入るか確かめる（今の区間の表示 `segAt`）。引き返す前に、いまどこにいるかが分かるように。
- テスト: 夜中、歩いて 30 分の行き先に、始発待ちの電車の道が出ない / 電車でしか行けない遠い行き先なら始発待ちの道が出る / 経路のカードに「おまかせ」の名前が出ない / 引き返すと、いまいる区間の地点（待っていた駅）から戻る。`test_geo`・`test_transit` などの関連テスト。
- 遡及: 無し（移動の選び方と表示だけ。今回の移動の運賃は、乗らなかった分を引き返したときに戻している: `cut` の `unused_fare`）。

## 機能追加

方針（メッセージまわり）: メッセージは同居前に相手と触れ合う強い手段なので充実させる。ここで作る判定は対面の会話にも使い回す。以降は基本 LLM を使わない（使うとしても、フリー会話モードなどのベータ機能まで）。

### A89 相手の家の冷蔵庫（中身を持ち、一緒に料理するときも使う）— 中

- 状態: 未着手・追加 12/05（ユーザー「相手の家で料理するなら、相手の家の冷蔵庫にアクセスすべきでは？」「冷蔵庫インベントリの管理おかしくない？」）。まとまり S99（群 8）。
- いま: 相手の家の冷蔵庫には中身の記録が無い。
  - あなたが相手の家で「ご飯を作る」: 台所を借りられたら（`taste.borrow`）、カバンに入れて持ってきた食材だけで作る（`taste.menu` の `have = items.visible()` は家の外ではカバンだけ・`body.can_make(kitchen=False)`）。相手の冷蔵庫の物は使えない。
  - 相手が自分の家で作ってくれる（`cookby.pick(src="hers")`）: 献立ごとに 55% のくじで「材料がある」とするだけ。開き直すたびに有ったり無かったりし、何度作っても減らない。
  - （相手の家の欄にあなたの家の作り置きが並んでいた不具合は 12/05 に済。`1c4eb77`）
- やること（案。設計で詰める）:
  - 相手の冷蔵庫の中身を相手の状態に持つ（例 `st["fridge"] = {"day", "items": {食材 id: 数}}`）。その日に初めて使うときに作り、日が替わったら買い足した形で作り直す（間隔は設計で。毎日でなく数日ごとでもよい）。量と品は traits（自炊する人・世話焼き・料理の腕）から連続値で（性格の一覧で決めない）。
  - あなたが作るとき: 台所を借りられたら、カバンの食材 + 相手の冷蔵庫で献立を選べる。カバンを先に使い、足りない分を相手の冷蔵庫から減らす。相手の物を使ったことを、相手がどう受け止めるかは `bonds.realize` を通して（必ず喜ぶ / 必ず嫌がる、にしない）。
  - 相手が作るとき: 55% のくじをやめ、同じ中身から選んで減らす。
  - 中身そのものは画面に出さない（見えないものは見せない）。作れる献立が増えるだけ。「いま作れるもの」の欄で、相手の冷蔵庫の物を使う献立に小さく印を付けるかは設計で。
  - 傷み: 相手の冷蔵庫の物は傷まない扱いでよいか（相手が管理している）を設計で決める。
- 遡及: しない予定（中身は初めて使うときに作るので、いまのセーブにもそのまま効く）。
- テスト: `test_taste`（相手の家で作る節: 相手の冷蔵庫の物で作れる・減る・その日のうちは増えない・日が替わると戻る・カバンを先に使う）・`test_cookby`（相手の家で作ってもらう: 中身から選ぶ・減る。重い 22 分なので相手の家の節だけを切り出して確かめる）・`test_herhome`・閉じて開き直しても中身が変わらない。
- セリフ: 相手の冷蔵庫の物を使ってよいか / 使ったあとのひと言が要るなら、実装と同じ作業で全性格ぶん（別コミット）。

### A99 料理の 9 通り（誰が作るか × 誰の分か）と、相手の台所で自分の分を作る・つまみ食い — 中〜重

- 状態: 未着手・追加 12/06（ユーザー「キッチンを借りて自分の分だけ料理できるようにもしたい。このとき気分でつまみ食いするキャラも居るのが自然。つまり料理は、相手と一緒に / 相手が / 自分が、相手の分だけ / 自分の分だけ / 二人の分作るの 9 パターン」）。まとまり S111（群 8）。
- いま（12/06 に読んだ範囲。着手時に確かめる）: あなたが作る = お世話「ご飯を作る」（`defaults/actions.json` の `cook`・`engine._cook_for`。相手の家では台所を借りられたら `taste.borrow`。泊まっていれば必ず貸す）と、一人の「料理する」（`solo` の `cook`。自分の家）。相手が作る = `core/cookby.py`（頼む / 相手から申し出る / 同居の分担。二人とも食べる）。**一緒に作る形は無い**。相手の家で自分の分だけを作る道も無い。
- やること:
  - 9 通り（作り手: 一緒に / 相手 / あなた × 分: 相手の分 / あなたの分 / 二人の分）を、いまの道に割り当て、足りないものを足す。どの組が今どれに当たるかを、着手時に表にして報告する。
  - **一緒に作るのは二人分を基本にする**（12/06 の答え: 一緒に作って一緒に食べるのが自然）。片方の分だけを一緒に作る（相手の弁当を手伝う・作り方を教わってあなたの作り置きを作る）は、場面として要るかを着手前にユーザーに聞く。一緒に作るときの出来ばえは二人の腕から（教える / 教わるで腕が少し伸びるかは設計で）、相手の受け止めは `bonds.realize` を通す。
  - 相手の台所で自分の分だけ作る: 台所を借りる（`taste.borrow`）のはいまと同じ。食材はカバンと相手の冷蔵庫（A89 / S99 で作る中身）。自分の分だけ作ってそばで食べることを相手がどう受け止めるか（気にしない / 少し寂しい / 自分の分も頼んでくる）は性格と状態から連続値で。
  - 相手が自分の分だけ作る: 相手のふだんの自炊（生活の型）がそばで起きたとき。分けてくれるか・「一口ちょうだい」に応じるかは性格と状態から。
  - **つまみ食い**: あなたが作っている（自分の分・二人分）とき、そばにいる相手が気分でつまむ。見込みはお腹の空き具合・機嫌・甘え・遠慮がち（`cookby.NIBBLE` と同じく遠慮がちなほど下がる）などの traits から連続値で（性格の一覧で決めない）。つままれた分あなたの量が少し減る。言ってからつまむ / 黙ってつまむ / 見つかると照れる・開き直る、を性格で。あなたの返し（意図の形のボタン: 「とがめる」「笑って許す」など）があってもよい（設計で）。
- 遡及: しない（新しい場面の追加だけ）。
- テスト: `test_cookby`（重い。触った節だけ切り出す）・`test_taste`・新しい組ごとに「作れる所 × 誰の分 × 食材の減り方 × お腹の入り方」の総当たり・つまみ食いの見込み（200 回）・相手の家で自分の分を作る・途中で離れたとき。
- セリフ: 一緒に作る・自分の分だけ作るのを見た・つまみ食い（する / 見つかる）・一口ちょうだい、を全性格ぶん（実装と同じ作業で、別コミット）。

### A100 デザート（性格と個体差で別腹）— 中

- 状態: 未着手・追加 12/06（ユーザー「デザートの実装。デザートは性格や個体差により別腹」）。まとまり S112（群 8）。
- やること:
  - デザートの品（プリン・ケーキ・アイス・果物など。作れるもの / 買うもの）を、献立（`body.DISHES`）・食材（`items.FOODS`）に足す。店で買える所（コンビニ・スーパー・カフェ・ケーキ屋を足すか）は設計で。
  - **別腹**: お腹がいっぱいでも、デザートなら入る余地がある。余地の大きさはキャラごとに、甘いもの好き（好みの `sweets`）・traits・個体差（キャラ id からいつも同じに決まる。`taste.prefs` と同じ考え方）から連続値で（性格の一覧で決めない）。別腹が無い人もいる。あなた（プレイヤー）の側はお腹の数値だけ（心理の値は作らない）。
  - 出す場面: 食後に「デザートあるよ」（あなたから出す・相手から出してくる）・お土産・カフェ・作ってあげる / 作ってもらう（A99 の 9 通りに乗る）。受け止めは `taste` の手ごたえと `bonds.realize` を通す（甘いもの好きでも、そのときの気分・体型を気にする時期で断ることもある）。
- 遡及: しない（品と判定の追加だけ）。
- テスト: 別腹の余地（満腹でもデザートは入る / 別腹の無い人は入らない / 個体差がいつも同じ）・買える所・食後の流れ・受け止めの散らばり（200 回）。
- セリフ: デザートを出された・別腹・満腹で断る、を全性格ぶん（実装と同じ作業で、別コミット）。

### A102 献立を「核 + 役割」にして代用・省略できるように（と、献立の画面の作り直し）— 中〜重

- 状態: 未着手・追加 12/07（ユーザー「食材全て揃ってないと作れない仕様は無駄を生みすぎる。代替できるべき」「核以外は基本的に自由。料理と核が紐づくことで、何を作るかが決まる」「今はすべて詰め込まれてて読み解くのが苦痛」）。まとまり S114（群 8）。
- いま（12/07 に読んだ）: `body.DISHES` の枠は食材 id か、代えのきく候補のタプル（献立ごとに手書き。「玉ねぎ・ねぎ」「キャベツ・もやし」のような同じ組が何十回も重なる）。**枠はすべて必須**で、`_assign` が 1 つでも `None` を返すと作れない（`dishes`・`_servings`・`can_make`・`take` の 4 か所とも）。人参が無いだけでカレー・肉じゃが・豚汁・ポトフが全部作れない。出来ばえ `quality` は腕前と難しさだけで、使った食材は効かない（栄養・お腹は `_nut_of`・`fill` で使った食材から）。
- やること（12/07 にユーザーと合意した方向）:
  - **食材の側に役割のタグを持たせる**（料理名ではなく役割。献立を足すたびに食材を書き直さないため）。`items.FOODS` に `{役割: 合い具合 0〜1}`。例: 豚肉 `{肉: 1.0, 豚: 1.0}`・鶏肉 `{肉: 1.0, 鶏: 1.0}`・玉ねぎ `{甘い野菜: 1.0, 香味: 0.6}`・ねぎ `{香味: 1.0, 汁の具: 1.0}`。役割の一覧は着手時に 32 献立から洗い出して決める。
  - **献立の枠を 3 種に分ける**:
    - **核**: 献立と結びついて「何を作るか」を決めるもの（ご飯・麺・パンなど。牛丼のご飯、うどんのうどん）。代わりはきかない。無ければその献立は作れない。
    - **主役**: 代えはきく（役割の合い具合が低いほど出来ばえが落ちる）。無しにはできない。
    - **脇**: 省ける。省いた / 代えたぶん出来ばえ・栄養・お腹の入り方が少し下がる。
    - 核以外は基本的に自由（ユーザー 12/07）。手持ちで一番合う組み合わせを自動で選ぶ（いまの `_assign` と同じく残りの多いもの・合い具合の高いものから）。
  - 出来ばえ: `quality` に「合い具合の平均」と「省いた脇の数」を掛ける（公理: 省くほど確かに落ちる。必ず作れる = 必ず同じ味、にしない）。相手の手ごたえ（`taste.serve`）にはその出来ばえがそのまま届く。
  - 主役を代えたときの名前: **「牛丼（豚肉で）」と書き添える**（12/14 ユーザーが決めた。名前ごと変える表は作らない）。
  - 相手が献立を選ぶ所（`cookby.pick`・行動パターンの自炊 `solo`・`taste.menu`）も同じ判定に。代えた・省いた献立をどれくらい選ぶかは、腕前と性格（traits から連続値）で。
  - 台所の家電（`kitchen_need`）は核から決める（いまはお米が枠にあるかで炊飯器）。
  - 買うものリストに入れる「足りない物」は、核と主役の足りない物を先に、脇は「あれば良い」として別に。
  - 買うものリストの「料理から」（A107・S131）が先に済んでいれば、逆引きも核・主役・脇の形に直す（同じ `body.DISHES` を読む）。
  - **食べ合わせ**は入れない。役割・性質のタグ同士の組の表で、あとから足せる形にしておくだけ。
- **画面（`openMeal` の献立の一覧）を作り直す**（ユーザー 12/07: いまは全部が詰め込まれていて読み解くのが苦痛）。献立ごとに、次を分けて見せる。どれも**持ち物の状況（数・回分・傷み具合の言葉）を必ず添える**:
  - 核: 何か・手元にいくつあるか。
  - 主役: 本来の食材と、使える代役（持ち物にあるものだけを明示。どれを使うか・合い具合の目安を言葉で）。手元の数。
  - 脇: 入れるもの・省くもの。手元の数。
  - 一覧の行は短く（名前・作れるか・代えた / 省いた所の要約・時間）、詳しい内訳は押して開く形にするなど、詰め込まない作りを設計で決める。スクロールする欄・開閉は `test_focus_keep` に項目を足す。
- 遡及: しない（献立の id は変えないので、作った回数 `_cooked`・作り置きはそのまま。セーブの変換は要らない）。
- テスト: `test_food`・`test_cookby`・`test_taste`・`test_mealstock`（今日は重いので 1〜2 本ずつ）。新しく: 献立 × 「核が無い / 主役を代える / 脇を省く」の総当たり（作れる・出来ばえが落ちる向き・栄養とお腹が減る・取り出す食材が表示と一致する）、「画面で作れると出る = 本当に作れる」の突き合わせ、相手が作るときも同じ判定、`test_focus_keep`。

### A30 3 人以上のカードゲーム（ハーツ・テキサスホールデム・ババ抜き / ダウトの n 人化ほか。大富豪は S25 で済）— 軽〜中（1 種ずつ）
| 状態 | 追加 | 重さ | 内容 |
|---|---|---|---|
| 未着手 | 11/21 | 中 | **ハーツ**（4 人。11/21 ユーザー）: 13 枚ずつ配り、3 枚を渡す（左・右・向かい・渡さないの順に回る）、マストフォロー、♥ 1 点・♠Q 13 点、シュート・ザ・ムーン（全部取ったらほかの 3 人に 26 点）、誰かが 100 点に届いたら終わり（決まりの細部は着手時にユーザーに聞く）。AI は席ごとの強さで「♠Q を押し付ける・♥ を避ける・ムーンを狙う / 止める」。トリックテイクの勝ち負けは席ごとの点なので、`forfeit` の決着は「最下位が罰」「点の差」などから選べるように（4 人麻雀の決着（`games._mj4_finish`）の形と合わせる）。遡及: しない |
| 未着手 | 11/21 | 中 | **テキサスホールデム**（2〜4 人。11/21 ユーザー）: いまの「ポーカー」（`games._poker_*`・`cards.poker_exchange`）は 5 枚の交換のみで賭けが無い。ホールデムは手札 2 枚 + 場の 5 枚（フロップ・ターン・リバー）、ブラインドと賭けの回（チェック・コール・レイズ・フォールド・オールイン）、サイドポット。役の判定は今の `poker_eval` を 7 枚から最良の 5 枚を選ぶ形に広げる。AI の賭け方は手の強さ（`poker_strength` を 7 枚版に）× 性格（強気・慎重）× はったり。はったりと見抜きは今の `poker_face` / `honesty` を使う（席ごと、NPC は定義の値）。チップは卓のあいだだけの点で、決着は `forfeit`（チップが尽きた順・最後の 1 人など）。店で遊ぶ場所は A52（S48）のポーカールーム（参加費で遊ぶ体か、お金を賭けるかは A52 で決める）。2 人のときも卓で遊べる（いまのポーカーは残す）。セリフ: 賭けの場面（レイズされた・降りた・オールイン・はったりが通った / ばれた）× 27 性格。行数は着手時に数えて報告。遡及: しない |
| 未着手 | 11/21 | 軽〜中 | **七並べ・セブンブリッジ・ラミー・色と数字で手札を出し切るゲーム**（11/21 ユーザー）: 七並べ（3〜4 人。パスの回数・止めの意地悪を AI の性格で）。セブンブリッジ（3〜4 人。7 の扱い・上がりの点は着手時にユーザーに聞く）。ラミー（2〜4 人。2 人ならジン・ラミーの形にするかも着手時に聞く。2 人だけなら卓なしで今の作りにも乗る）。「UNO」は市販の商品名なので、**同じ遊び方で名前・カードの見た目は独自に**する（トランプで遊ぶ昔ながらの近い形は「ページワン」。独自の色と数字のカード 4 色 + 記号札（飛ばす・逆回り・2 枚引かせる・色替え）にするか、トランプのページワンにするかを着手時にユーザーに聞く。「ウノ」と言い忘れたら 2 枚の決まりは、セリフの場面として面白い）。セリフ: 上がった・止められた・引かされた などを、ほかのカードゲームの場面と使い回せる範囲で。遡及: しない |
| 未着手 | 11/19 | 軽〜中 | 卓（S22 で済: `core/table.py` の席の並び・空いた席の常連 / CPU、`games.TABLE_KINDS`・`table_where`（遊べる所）・`_table_check`（罰は public だけ・形は一発）・`_table_opts`（始める画面の欄）。卓は相手の `st["game"]["table"]` にある）の上に作る。**大富豪（S25 で済）を手本に**: 卓の欄は種類ごと（`games._table_spec` に長さの見出し・選べる値・決まり・人数を足す。前回の選択は `settings[<kind>_table]`）、進行は別のモジュール（`core/daifugo.py` の形: `new_match` / `start_deal` / `play` / `pass_turn` / `run(m, ai, on_step)` / `ranks`）、`games` 側は `_dfg_*`（AI の値・一手ごとの `_snap`・記録・`_dfg_finish` で `forfeit.unit`）、画面は `renderDaifugo`（`FRAME_KINDS` で一手ずつ）。`table.new(cid, n, mode, place, cpu)` が 3〜4 人の席を作り、席ごとの AI の値は `games._mj4_ai` と同じ形で引く。**決着と罰**: 4 人麻雀は「あなたと相手のどちらが上の順位か」で `forfeit.unit` を 1 回（`games._mj4_finish`）。カードゲームも同じ形にするなら、それを使う。**遊べる所**: いまは雀荘（`places.TABLES` の `needs` が tiles）と家のゲーム機だけ。トランプのゲームを店で遊ぶなら、ボードゲームカフェなど `TABLES` に `cards` を持つ店を足す（S22 では作っていない）。ババ抜き・ダウトは今の 2 人用（`games._oldmaid_*` / `_doubt_*`、`core/cards.py`）の考え方を n 人に広げる（2 人用はいまのまま残す）。ダウトの「嘘を見抜く」は、今の `poker_face` / `honesty` を席ごとに（NPC は定義の値）。セリフは A29 の 3 人以上の場面を使い回せる範囲で、足りない場面だけ全性格ぶん書く。遡及: しない |

### A31 登録キャラ同士が同じ席に着く（3 人以上で会う）— 重（数日）
| 状態 | 追加 | 重さ | 内容 |
|---|---|---|---|
| 未着手 | 11/19 | 重 | 卓（S22 で済）の席の「キャラ」を 2 人以上にする。**卓の置き場**: いまの卓は相手キャラの `st["game"]["table"]` にある（キャラの席が 1 つなので、同時にできないこと・打ち切り・開き直しを 2 人のゲームの仕組みで受けるため）。キャラが 2 人以上座るなら、ワールドの卓（例 `rec["table"]`）へ移し、`App.blocked` の「ミニゲームの途中」・`games.place_why` の打ち切り・席ごとのセリフと記録をそれに合わせる。ゲームより先に、**3 人以上で会うこと自体が無い**のが重い所: `bonds.company()`（`core/bonds.py` 140 行あたり）は「会っている 1 人（`with_rec` の `cid` が 1 つ）+ 同居相手」の最大 2 人。要るもの: 複数人と会う（`with` を複数に。約束 `core/appoint.py` に複数の相手）、相手どうしの関係（a→b の認知・種類・好感度）がその場とゲーム中に効く、嫉妬・本命の心象（あなたと深い仲のキャラが 2 人そろう場面）、`alone_with` を前提にした判定（寂しさ・スキンシップ・脱衣など）の見直し、ステージに 2 人を並べるか。DESIGN 6 章「いつ・どこで・何を・誰と」の「誰と」に関わる（A24 で済: あなたの「誰と」は `player.json` の `presence.with`（1 枠 `{cid, mode, t, until}`。`bonds.with_rec` / `wrec`）、読み出しは `core/activity.py` の `player()["with"]`（すでに並び）・`out_with`・`outing`。複数人と会うなら `presence.with` を並びにし、`activity.player` / `bonds.mode` / `company` をそれに合わせる。`with` の形を変えるなら `bonds.migrate_with` と同じく起動時の移行を足す）。**着手前にユーザーに聞くこと**: 以前「二人同時に向けた行動・ほかの人が見ている反応」はやらないと決めた（2026-10-22）。ここはそれに踏み込むので、範囲（ゲームの席だけか、会うこと全般か）を決めてから設計する。セリフ: 多い（相手どうしの掛け合いは作らず、あなたへの反応だけにするかも含めて設計で決める）。遡及: 設計で決める **あとの項目への注**: A29（4 人麻雀）の、登録キャラが 3 人以上そろう形はここのあと。A34（相手の交友関係）は段 4 まで済（`core/circle.py`）。ここで登録キャラ同士の関係を作るなら、登録キャラも相手の `circle.people` の 1 人として、同じ予定（`plans`）・恋愛の道（`_invite` / `_romance_after` / `partner`）に乗せる（`pid` に `cid:` を付けるなど。名前は `who_label`、見かけるのは `street._spot`）。それまでは、いまの「同じ所にいる登録キャラ」の決め方のまま。**群 9 との関わり（12/01。12/03 更新）**: 登録キャラどうしの予定・仲の動き・喧嘩は A78（S82）で済（`core/pairs.py`。二人の予定は `circle` の予定に `pid` = `c:<相手>`・組の印 `pair` の写しで二人の両方に入る。三人以上にするなら、この写しを席の全員に配る形に広げる）。ここでは、その仲を**同じ席・同じ場**で使う: 勝ち負け・罰ゲーム・からかいで、席のキャラどうしの好意が揺れる（A78 と同じく、仲がいいほど和やか・険悪にならない、とはしない。WORKFLOW 3 章）。あなたと深い仲のキャラが 2 人そろう場面の嫉妬は、S78（済）の自覚・A75（S79）・間柄の見立て・その場で見られるくじを使う（目の前であなたが X と親しくする = その場で見た事実）。キャラどうしの仲を知る道（A76 で済。`core/peers.py` の `together`: そばにいる二人の様子を日に一度）の「三人でいるとき」もここで広がる（三人以上の席でも `together` を呼べば乗る）。順: S78・S82 は済。仲の揺れは `pairs.after` の考え（揺らぎ + 組の相性 + 機嫌・ストレス。端で張り付かない）に合わせる。。**S93 との関わり（12/04）**: 相手の家に人が来る（`circle` の予定の `home`・登録キャラの写しの `at`。`core/visitmark.py` の `meet_her`）は、あなたが来た / 帰ったとき三人が同じ場に残らない（帰ってもらう / 同居なら連れ出す / 別居なら門前払い）。ここで三人の場を作るなら、`meet_her` の分かれに「その場に残る」を足し、来ていた人（登録キャラ）を席に着ける。 |

### A38 バックギャモン（2 人）— 中
| 状態 | 追加 | 重さ | 内容 |
|---|---|---|---|
| 未着手 | 11/21 | 中 | いまの 2 人用の 15 種と同じ作り（`core/games.py` の `KINDS` に `backgammon`、盤は `core/boardgames.py` の並び）。卓（S22 で済）は要らない。決まり: 24 のポイント・各 15 個、サイコロ 2 つ（ゾロ目は 4 回）、ヒット（バー）と戻し、ベアオフ、ギャモン / バックギャモン（2 倍・3 倍）。ダブリングキューブは入れる（12/18 ユーザー「おまかせ」。決まりの芯は済み: `core/backgammon.py` に合法手・ヒットとバー・ベアオフ・ギャモン / バックギャモン・キューブの所有と受ける / 降りる・クロフォード・ルール。テストは `test_backgammon`。残りは画面・AI・`games.py` への組み込み・セリフで、「倍にしよう」を受ける / 降りるの判断は性格で）。AI: 動かせる手を全部並べ、ブロット（1 個の駒）の危うさ・ポイントの作りやすさ・進み具合で点を付けて選ぶ（強さは `_skill`、誤りは今のゲームと同じ扱い）。道具は `NEEDS` に盤（`board`）とサイコロ（`dice`）の両方。決着は 1 ゲーム = 1 勝負（`forfeit`）、ギャモンは重み 2・バックギャモンは 3 として `forfeit.unit` に渡せる。画面: `static/minigames.js` に盤（三角のポイント 24・バー・ベアオフ置き場）と、出目・動かせる先の表示。`tools/minigame_lab.py` でも遊べるように。セリフ: いまのボードゲームの場面を使い回し、足りない場面（ヒットされた・ギャモンで勝った / 負けた）だけ全性格ぶん。遡及: しない（新しい種類の追加だけ。いまのセーブの `data/minigames.json` に定義を足すのは `.seen` の仕組みで確かめる） |

### A39 すごろく（2〜4 人）— 中
| 状態 | 追加 | 重さ | 内容 |
|---|---|---|---|
| 未着手 | 11/21 | 中 | 11/21 ユーザー「二人でもできる」。2 人なら今の作り（`core/games.py`）で、3 人以上は卓（S22 で済: `core/table.py`）で。人生ゲーム風に、止まったマスで出来事（お金が増える・減る・一回休み・進む / 戻る・相手に何かする）があり、その場面ごとにセリフを出せる（マスの出来事が二人の会話の種になる）。盤は固定の 1 枚から始め、マスの出来事を定義（JSON）に書いて設定で足せるようにするかは設計で決める。サイコロは `NEEDS` の `dice`（家で 3 人以上ならゲーム機 `console`。`games.table_where`）。決着は先にゴール・ゴール時の持ち金など、`forfeit` で選べるように。罰ゲームのマス（止まったら罰）を `forfeit.PENALTIES` から入れるかも設計で。市販の人生ゲームの盤・名前・見た目は使わず、独自のマスにする。セリフ: マスの出来事 × 27 性格（数を絞る。着手時に行数を報告）。遡及: しない |

### A92 罰ゲームの「何でも言うことを一つ聞く券」を、断る・代わりを出す — 中

- 状態: 未着手・追加 12/06（ユーザー「断れるが代わりを提示されるか、とても重いペナルティが課されるべきでは」）。まとまり S104（群 2）。
- いま（`core/forfeit.py`）:
  - あなたが使う（`use_ticket`）: 頼める中身は `TICKET_REQ` の 6 つ（肩もみ 0.2・手料理 0.25・デート 0.35・本音 0.45・膝枕 0.45・好きな服で一日 0.5。膝枕と服は二人きりの家だけ）。受ける見込みは `readiness + 0.55 − 0.6 × 重さ`（0.05〜0.97）。断られると券が手元に残るだけで、相手には何も起きない（賭けを反故にしても損が無い）。
  - 相手が使う（`_her_ticket`。`tick` から、そばにいてゲーム中でなければ 1 時間あたり `TICKET_HER_P` = 12%）: 中身は `HER_TICKET` からくじ（肩もみ・膝枕・買い物に付き合う = あなたの疲れ / 今度おごって = 払う約束）。あなたは断れず、その場で実行される。
- 設計（12/06 に会話で決めた形）:
  1. **相手があなたの券を断るときは、必ず代わりを出す**: 頼んだものより軽い `TICKET_REQ` のうち、その場で頼めるもの（家だけの制限を見る）から、受けやすいものを 1 つ選んで出す。あなたは「代わりで手を打つ」（券を使い、代わりを実行）/「代わりは断る」（券は残る）を選ぶ。軽いものが無い（肩もみを断られた）ときは、代わりを出さずに受ける扱いにする（何も出さずに断るだけの道は作らない）。代わりの提示は保留の状態（例 `st["forfeit"]["offer"] = {"req", "alt", "t"}`）に置き、離れたら消す（券は残る）。
  2. **相手が券を出してきたら、あなたが選ぶ**: `_her_ticket` はその場で実行せず、保留（例 `st["forfeit"]["asked"] = {"k", "t"}`）を作って止まる。ボタンは「受ける」（いまと同じ）/「代わりを出す」（頼まれたものより軽い `HER_TICKET` を 1 つ。相手が受けるかは traits から連続値で。断られたら受ける / 断るに戻る）/「断る」。
     - **断る代償は重い**: 約束の期限切れ（`tick` の `ff.lapse`: 機嫌 −4・信頼 −3 に `grudge` を掛ける）の約 2 倍を目安に、機嫌 −8・信頼 −6 × `grudge`。`life.add_reason` に「罰ゲームの券を断られた」を残す（あとまで効く不満）。券は相手の手元に残る（また使ってくる）。数値は着手時に確かめて報告。
     - 保留のまま答えずに離れた（`together` でなくなった）ときは「うやむやにした」として、断ると同じ扱い。
     - 代償はキャラクターの値だけ。あなた（プレイヤー）の心理の値は作らない。
  - ボタン名は意図の形（「代わりで手を打つ」などは仮。WORKFLOW 3 章）。
- 基本の堅さ: 保留は複数の画面・開き直しで二重に答えられないように（答えたら消す。古い保留への答えは弾く）。保留中は相手の券の自動の使用（`TICKET_HER_P`）を止める。
- 遡及: しない（いま持っている券はそのまま新しい決まりで使える。使いかけの券はまだ無い）。
- テスト: `test_forfeit`（券の節: 断られると代わりが出る・代わりで手を打つと券が減る / 断ると残る・肩もみは代わりなしで受ける・家だけの頼みは外では代わりに出ない・相手の券で保留が作られる・受ける / 代わり（受けられる / 断られる）/ 断る（代償・不満・券が残る）・離れたらうやむや・二重に答えられない・閉じて開き直しても保留が残る）。新しいボタンの欄があれば `test_focus_keep` に項目を足す。
- セリフ: 代わりを出す・代わりで手を打たれた / 断られた・券を断られた（重い）・代わりを受ける / 断る・うやむやにされた、を全性格ぶん（実装と同じ作業で、別コミット）。

### A93 十七歩（二人の麻雀）— 中〜重

- 状態: 未着手・追加 12/06（ユーザー「二人ゲームに 17 歩を追加」）。まとまり S105（群 2）。
- 決まり（よく知られた形。細部は着手時にユーザーに聞き、違いは始める画面で切り替える）: 二人で、それぞれ 34 枚を取る。制限時間のうちに、その中の 13 枚で手を作る（聴牌でなくてもよいか・聴牌が要るかは決まりの違い）。残りの 21 枚から 1 枚ずつ交互に 17 枚捨てる（十七巡）。**ロンのみ**（ツモは無い）、**満貫縛り**（満貫に届かない手では和了れない）。フリテン（自分の当たり牌を捨てたら和了れない）。ドラ表示牌・裏ドラ・赤ドラ・リーチの扱い（全員リーチ扱いで一発・裏ドラあり、か任意）・親の点（1.5 倍）・17 巡で誰も和了らなければ流局、の違いを欄にする。
- 作り: 牌・シャンテン・待ち・役と符は `core/mahjong.py`（`waits`・`evaluate`・`limit_name`・`dora_of`）を使い、進行は新しいモジュール（`core/mj4.py` の `new_match` / `deal` / `ranks` の形に合わせる）。`games.KINDS` に足し、道具は `KIND_NEEDS` の `tiles`。1 局 = 1 勝負（`UNIT_ROUND_KINDS`）で `forfeit.unit`。脱衣の形（`STRIP_KINDS`）に入れるかは着手時に聞く。
- 相手の AI: 34 枚から、満貫に届き待ちの広い 13 枚を選ぶ（`_skill` で読みの深さと誤り）。捨てる番は、あなたの捨て牌（現物）と、手作りから外した牌の偏りを読んで、当たりにくい牌から（`choose_discard` の安全度の考えを広げる）。ぎりぎりで満貫に届かない手を作ってしまう・押し引きの度胸は性格（慎重さ `caution` など traits）から。
- 画面: `static/minigames.js` に、34 枚から 13 枚を選ぶ段（選んだ手の待ちと、満貫に届くかの目安）と、捨てる段（両方の河・残りの牌・巡目）。`tools/minigame_lab.py` でも遊べるように。
- テスト: 新しいゲームのテスト（配牌が 34 枚ずつ・手の 13 枚の選び方・ロンのみ・満貫縛り・フリテン・流局・決着が `forfeit` に渡る・AI が満貫の手を作れる割合）。始める画面の欄があれば `test_focus_keep` に。
- セリフ: いまの麻雀の場面を使い回し、足りない場面（手を決めた・満貫に届かず見逃した・振り込んだ / 振り込ませた・流局）だけ全性格ぶん（実装と同じ作業で、別コミット）。
- 遡及: しない（新しい種類の追加だけ。`data/minigames.json` に定義を足すのは `.seen` の仕組みで確かめる）。
- 牌の色の数・字牌の有無（A94）は、34 枚ずつ取るので 3 色・字牌ありだけで遊ぶ（A94 の欄はここには出さない）。

### A94 二人麻雀の色の数と字牌（3 色 / 2 色 / 1 色 × 字牌あり / なし の 6 通り）— 中

- 状態: 未着手・追加 12/06（ユーザー「二人麻雀に 2 色モード（ピンズ、ソーズ）、1 色モード（ソーズのみ）、字牌有り無し（1,2,3 色モードと直積）、計 6 パターンを追加」）。まとまり S106（群 2）。
- いま: 二人麻雀（`kind` = `mahjong`）は 4 人麻雀の進行（`core/mj4.py`）を 2 席で動かし、山は `mj4.make_wall` の 136 枚（萬子・筒子・索子・字牌）。決まりの欄は `mj4.RULE_CHOICES` / `norm_rules`（赤・喰いタンなど）。
- やること: 二人麻雀の始める画面に「色」（3 色 / 2 色 = 筒子・索子 / 1 色 = 索子）と「字牌」（あり / なし）の欄を足し、組み合わせで山を作る。4 人麻雀は今のまま（欄も出さない）。
  - 枚数: 3 色字あり 136・3 色字なし 108・2 色字あり 100・2 色字なし 72・1 色字あり 64・1 色字なし 36。**1 色字なし（36 枚）は配牌 26 枚 + 王牌 14 枚で足りない**: 王牌を縮める（ドラ表示牌だけ・嶺上を減らす）か、同じ牌を 8 枚ずつにするかを設計で決める。ほかの組も、ツモ山の枚数（いまは `live_wall` = 70）を山の大きさに合わせる（流局までの巡目が短くなりすぎないか確かめる）。
  - 赤ドラ: 無い色の赤は入れない（`make_wall` の `reds`）。
  - ドラ: 表示牌の次（`mahjong.dora_of`）は、いまの並び（9 の次は 1・北の次は東・中の次は白）のままでよい（ある色の中で回る）。
  - 役: 1 色では全部の手が清一色（6 翻）、2 色・字ありでは混一色が当たり前になり、打点がふくらむ。三色同順・三色同刻・国士無双は 1 色 / 2 色ではできない（勝手に出ないだけで害はない）。清一色・混一色をそのまま数えるか、色を減らした組では外すか（三人麻雀の決まりのような扱い）を設計で決める。脱ぐ段（`han_steps`）・ライフ（A95）の重みとの釣り合いも見る。
  - 相手の AI（`mj4.run`・`mahjong.choose_discard`）は牌の数え方が同じなのでそのまま動くはず。字牌なしで `_yaochu_kinds`・九種九牌・国士の判定が壊れないか確かめる。
- 遡及: しない（いまのセーブと途中のゲームは既定 = 3 色・字牌あり。決まりは局の `m["rules"]` に入るので、途中で変わらない）。
- テスト: 6 通りの山の枚数と中身・配って流局まで / 和了まで通る（AI どうし 200 局ずつ）・赤の入り方・ドラの回り方・1 色字なしの王牌・役の扱い・始める画面の値が `settings` に残る。始める画面の欄は `test_focus_keep` に。
- セリフ: 要らない見込み（決まりの違いだけ）。

### A95 二人麻雀のライフポイント（打点で削り合う）— 中

- 状態: 未着手・追加 12/06（ユーザー「ライフポイントモードも。これは手作りの価値が上がる（打点で殴り合う）」）。まとまり S107（群 2）。
- いま: 二人麻雀の和了は 1 局 = 1 勝負で、脱ぐ段の数を翻数で 3 つに分けるだけ（`games._mj2_events` の `MJ.stage_steps(res, han_steps)`。既定 1 翻〜 = 1 段・5 翻〜 = 2 段・8 翻〜 = 3 段・役満で一気に決着）。点（`m["points"]`）は毎局戻していて使っていない（`_mj2_deal`）。安い手を早く和了るのが一番強い。
- やること: 始める画面で「ライフポイント」を選べるようにする。二人とも同じライフ（例 25,000。量は設計で）から始め、和了った点（`mj4.win_points` の符・翻どおり。本場・供託を入れるかは設計で）を相手のライフから引く。0 になったら決着。高い手ほど大きく削れるので、手作りの価値が上がる。
  - 脱衣と合わせる形（案）: ライフを脱ぐ段の数で区切り、区切りをまたぐたびに 1 段脱ぐ（大きな手は一度に何段も。役満は残り全部）。あなたの側も同じ区切りで「ライフ」が減る（いまの `lives` をこれに置き換える）。これで `han_steps` の段の分け方は要らなくなる。
  - 脱がない勝負の形（`forfeit` の「先に n 勝」など）でも選べるようにするか、ライフが尽きたら 1 勝負とするかを設計で決める。
  - 画面: 二人のライフのバーと、和了ったときに減った量。
  - 相手の AI: ライフの差で押し引きを変える（削り切れる手なら安くても和了る / 負けているなら高い手を狙う）を入れるかは設計で（`_mj2_ai` の `attack` を局ごとに変える程度から）。
- 遡及: しない（いまの勝負の形は既定のまま。途中のゲームは始めたときの形で続く）。
- テスト: 点どおりにライフが減る・区切りをまたぐ数だけ脱ぐ・役満で決着・0 で決着が `forfeit.unit` に渡る・流局でライフが動かない（ノーテン罰符を入れるなら、その分）・開き直してもライフが残る・以前の版の途中のゲーム。
- セリフ: いまの「和了った / 和了られた」を使い回し、足りない場面（大きく削った / 削られた・ライフが残りわずか）だけ全性格ぶん（実装と同じ作業で、別コミット）。

### 盤のゲーム 3 つ（A96 将棋・A97 チェス・A98 囲碁）の共通の注

- 状態: 未着手・追加 12/06（ユーザー「将棋、チェス、囲碁も追加」）。
- いまの 2 人用の盤のゲーム（`games.BOARD_KINDS` = コネクトフォー・ヘックス・リバーシ。規則と AI は `core/boardgames.py`、画面は `static/minigames.js`）と同じ作り。ただし規則が大きいので、それぞれ別のモジュール（`core/shogi.py`・`core/chess.py`・`core/go.py`）にする。道具は `NEEDS` に将棋盤と駒・チェス盤と駒・碁盤と碁石を足すか、`board` でまとめるかを最初の 1 つで決める（家に無ければ買う所も）。決着は 1 局 = 1 勝負（`forfeit`）。
- 規則は**標準を網羅**する（最小の段で止めない。違いは始める画面で切り替える）。
- **AI**: いまの盤のゲームは短い先読み（negamax / minimax）。将棋・囲碁は、それでは弱すぎるか遅すぎる。純 Python で作る（αβ + 簡単な評価関数・囲碁はモンテカルロ木探索。強さは `_skill` で探索の深さ・回数を変え、誤りは今のゲームと同じ扱い）か、外部のエンジン（将棋は USI、チェスは UCI、囲碁は GTP で話すもの）を使うかを**着手前にユーザーに聞く**（外部のものは入れる手間と、ダウンロードの許しが要る）。相手が考えている間に画面が止まらないように（重い探索は別スレッド・時間の上限）。
- 画面: 盤・持ち駒（将棋）・取った駒・最後の一手の印・合法手の表示・待った（相手が許すかは性格で）・投了。
- セリフ: いまのボードゲームの場面を使い回し、足りない場面（王手 / チェックをかけられた・詰み・投了・大石が取られた など）だけ全性格ぶん（実装と同じ作業で、別コミット）。
- 遡及: しない（新しい種類の追加だけ。`data/minigames.json` に定義を足すのは `.seen` の仕組みで確かめる）。

### A96 将棋 — 重

- まとまり S108（群 2）。共通の注は上。
- 決まりの芯は済み: `core/shogi.py`（合法手・持ち駒を打つ・二歩・打ち歩詰め・成り（任意と強制）・行き所の無い駒・王手放置の禁止・詰みと合法手なし・千日手と連続王手の千日手・入玉の点と宣言（27 点法。24 点法は 31 点以上で勝ち・24〜30 点で引き分けの宣言）・持将棋（24 点法）・駒の損得・SFEN / USI の読み書き）。テストは `test_shogi`（初期局面の perft を公表値に合わせた）。残りは画面・AI・`games.py` への組み込み・セリフ・投了。駒落ち（香落ち・角落ち・飛車落ち・二枚落ち・四枚落ち・六枚落ち）を始める画面で選べるように（相手の強さとの釣り合いに使える）。持ち時間（なし / 切れ負け / 秒読み）を入れるかは着手時に聞く。
- テスト（残り）: AI が反則をしない（AI どうし 100 局）・開き直しても局面が残る。

### A97 チェス — 中〜重

- まとまり S109（群 2）。共通の注は上。
- 決まりの芯は済み: `core/chess.py`（合法手・キャスリング・アンパッサン・プロモーション・チェックメイト・ステイルメイト・同一局面の繰り返し（3 回は申告・5 回は自動）・50 手（申告）/ 75 手（自動）・駒不足・駒の損得・FEN / UCI の読み書き）。テストは `test_chess`（perft の公表値に合わせた）。残りは画面・AI・`games.py` への組み込み・セリフ・引き分けの提案（相手が受けるかは性格と形勢で）・投了。持ち時間を入れるかは着手時に聞く。
- テスト（残り）: AI が反則をしない・開き直しても局面が残る。

### A98 囲碁 — 重

- まとまり S110（群 2）。共通の注は上。
- 規則: 盤の大きさ（9 路 / 13 路 / 19 路）・コウ（同じ形に戻す手の禁止。スーパーコウを入れるかは着手時に）・自殺手の禁止・パス 2 回で終局・置き碁（置き石の数）とコミ（6 目半など）・数え方（日本ルールの地 / 中国ルールの面積を切り替え）。**終局の死に石**: 二人で合意する形（あなたが死に石を指定し、相手が認めるか。相手の判定は AI の見立て）か、自動で判定するかを設計で決める。投了。
- AI: 9 路ならモンテカルロ木探索で遊べる強さが出る。13 路・19 路は純 Python では弱い（外部のエンジンを使うかの判断は共通の注）。
- テスト: 取り・コウ・自殺手・パスで終局・地 / 面積の数え方（既知の局面）・置き石とコミ・死に石の扱い・AI が反則をしない・開き直しても局面が残る。

### A52 賭け事の店（雀荘・ポーカールーム・パチンコ / スロット・場外馬券場など）— 重（段に分ける）
| 状態 | 追加 | 重さ | 内容 |
|---|---|---|---|
| 未着手 | 11/24 | — | **いま（11/24 にコードで確かめた）**: 行き先の表（`core/places.py` の `PLACES`・`HOURS`・人出 `CROWD`）に賭け事の店は無い。賭け事に近いものは宝くじ（`core/earn.py`。駅前・商店街・モールの売り場で買う）と株（`core/market.py`）だけ。相手が口を出すのは `core/moneytalk.py`（宝くじ・株・高い買い物を家計簿の裏の記録から拾う）。雀荘は S22 で足した（12/04。行き先 `jansou`・営業 11〜24 時・`places.TABLES` に常連の顔ぶれと場代。一緒に行くコマンド `jansou`・一人なら常連の卓に入れてもらう）。ポーカーは 2 人用の 5 枚交換だけで、賭けのあるホールデムは A30。 |
| 未着手 | 11/24 | 重 | **足すもの**（11/24 ユーザー「雀荘、ポーカールーム、スロット、その他賭場系店舗の追加」）: 1) **店**（行き先の表と地図に）: 雀荘・ポーカールーム（アミューズメントの体: 参加費で遊び、チップは換金しない）・パチンコ / スロット店・場外馬券場（土日の昼だけ。その他の候補として、ゲームセンターのメダルゲーム・競艇 / 競輪の場外。どれを入れるかは設計で決める）。開店時刻・人出・場所（駅前・繁華街寄り）・年齢（あなたと相手の年齢で入れない店がある。キャラの年齢の持ち方を着手時に確かめる）。人目のある所（`privacy` は public。脱衣などの罰は今の `games.place_why` で外れる）。一人でも、誰かとでも行ける（今の外出・合流と同じ）。2) **遊び**: パチンコ / スロットは一人で打つ台（卓は要らない）。台・機種は独自の名前と決まりで、還元率は現実なみに胴元が勝つ（長く打つほど負ける。たまに大きく勝つ）。玉 / メダルの貸し出し・交換・景品の換金（三店方式の体）、あなたのお金と家計簿（`ledger` の `fun`）に実際に出入りする。馬券は出走表とオッズ、買う → 結果の知らせ（宝くじの抽せんと同じく後で知らせる）。雀荘の卓は S22 で足したもの（`places.TABLES`）、ポーカールームの卓は A30 のものを使う（下の注）。3) **相手との関わり**: 賭け事への好み（好き・付き合いなら行く・嫌い）を相手ごとに持つ。連れて行ったとき・一緒に打ったときの反応、負け続けるあなたへの口出し（`moneytalk` の拾う物に賭け事を足す）、相手が自分で打ちに行く暮らし（好きな人だけ。勝ち負けが相手の所持金に出る）。どれも `bonds.realize` を通し、確定的に上がる / 下がる道を作らない。 |
| 未着手 | 11/24 | — | **決まっていること**: あなたの「のめり込み」「負けた悔しさ」のような値は作らない（WORKFLOW 3 章。あなたが払うのは実際のお金と時間だけ）。相手側の、賭け事にのめり込む・借金する（`core/earn.py` の借金の作りと合わせる）は相手の値として作ってよい（入れるかは設計で聞く）。市販の機種・店名・競走の名前は使わない（独自の名前）。**着手前にユーザーに聞くこと**: 雀荘・ポーカールームで実際のお金を賭けるか（現実の日本では賭けは違法なので、店は場代 / 参加費だけで点数・チップは持ち帰らない体にするか、ゲームの中ではレートありにするか）・入れる店の一覧（上のその他の候補）・相手が自分で打ちに行く暮らしと借金まで入れるか。**段の切り方（案）**: 段 1（中〜重）: 店の土台（行き先・時刻・年齢・人目）と、パチンコ / スロット・相手の好みと反応・`moneytalk`。段 2（中）: 場外馬券場（出走表・オッズ・後で知らせる）と、その他の店。雀荘・ポーカールームの遊びは、店の定義を段 1 で足しておき、卓は S22・S23・S25 で作る。**関わる所**: `core/places.py`（`PLACES`・`HOURS`・`CROWD`。定義を変えたら `python tools/build_default_history.py`）・`core/geo.py`（地図の点）・`core/earn.py`（宝くじの買う → 後で知らせるの作りを馬券に）・`core/moneytalk.py`・`core/life.py` の `ledger`・相手の外出の予定（`core/lifetype.py` / `core/circle.py`）・`static/minigames.js`（台の画面）・`core/engine.py` の `blocked`（打っている途中は同時にできないこと）。**テスト**: 還元率が長く回すと目安に収まる・お金と家計簿の出入りが合う・閉店 / 年齢で入れない・打っている途中で閉じる / 開き直す / 再起動で玉やお金が消えない・増えない・二重に開いて二重に払わない。**遡及**: しない（新しい店と遊びの追加）。ただし相手の賭け事の好みは、いまのキャラで初めて使うときに性格（traits）と暮らし方から一度だけ決める。**セリフ**: 店に誘う / 誘われる・一緒に打って勝った / 負けた・大当たり・あなたの負けに口を出す・賭け事を嫌がる × 27 性格（段ごとに、実装と同じ作業で別コミット。着手時に行数を数えて報告）。 |
| 注 | 12/05 | — | **済んだ分（12/05）**: 雀荘のフリー卓（`core/freetable.py`）。一人で雀荘に着いて、店の客 3 人と打つ。レート（ノーレート〜デカピン）・祝儀・トップ賞・ラス扱いの途中抜け・成績（牌譜屋のような）。賭けの扱いは「ゲームの中ではレートあり」に決まった（12/05 ユーザー）。相手の賭け事の好みは `moneytalk.gamble_aversion`（traits から計算。性格の一覧では決めない）で、行き過ぎに気づくと機嫌が下がり口に出す。**残り**: ポーカールーム（A30 のテキサスホールデム。`places.TABLES` に `{"free": {"game": "holdem", ...}}` を持たせ、`freetable.KINDS` と進行を足す。精算・途中抜け・記録の形は麻雀と共通にする）・パチンコ / スロット・場外馬券場・相手と一緒に行く / 相手が自分で打ちに行く暮らし・借金。相手キャラと打つ卓（`games` の卓）は点数をお金に換えないまま（12/05 ユーザー「キャラクターと 4 人で打つ機能はだいぶ優先度下げていい」）。 |

### A42 季節の行事（季節システムと気温の段 2 の残り）— 中〜重（ほかは済。`core/season.py`・README の「季節と気温」「季節と気温のつながり」）
| 状態 | 追加 | 重さ | 内容 |
|---|---|---|---|
| 未着手 | 11/21 | 中〜重 | **段 2 の残り**（1・2・4・8 は 11/28、3・5・7・9・10・11 は 11/27 に済。番号はそのまま）: 6) **季節の行事**: 花見・夏祭り / 花火・紅葉・クリスマス・初詣（いまの `defaults/events.json` と記念日の仕組みに、季節に結び付いた誘いと出来事を足す）。（S60）**服の好み（S36 で済）**: キャラの服の好み `fashion` に、季節の服の好き嫌い（夏服が好き・冬の重ね着が好き）を足せる（任意。入れるなら S60 で） |
| 注 | 11/26 | — | **服と場面の参考**（A42 の 6) 季節の行事 S60 と、本人の服選び `self_pick` の行き先）: `C:\Users\iwasaki\Desktop\書庫\ドキュメント\misc\loose_coupling_wc` の `sfw/behavior.yaml` は場面ごとに着る服を決めている（夏祭り = 浴衣・振袖、初詣 = 着物、ハロウィン = 悪魔・ヴァンパイア・魔女・魔法少女の仮装、クリスマス = サンタ・ドレス・冬の部屋着、こたつ・暖炉 = 冬の部屋着、暑い日の部屋 = 夏の部屋着、寝る = パジャマ）。`sfw/boots_setup.yaml` は行き先ごとの色つきコーデ（cafe・bookstore・museum・picnic・date_night・winter_market・cherry_blossom など）。季節の行事で本人が選ぶ服や、行き先に合わせた服選びを足すときに、この対応をそのまま使える（S37 で足す衣装・部屋着・振袖が受け皿）。 |
| 注 | 11/29 | — | **S62 で変わったこと**（S60 の着手前に読む）: 冬の部屋着（もこもこ部屋着）・夏の部屋着・パジャマ・普段着などは服ではなく、組み合わせのプリセット（`defaults/coord_presets.json`。部品のひな形。`wardrobe.presets()`・`preset_coord`）になった。行事の服に部屋着・パジャマを使うときは、プリセットの部品を組み合わせ（`st.dress = {coord}`）で着せる。浴衣・振袖・サンタなどはドレス類 / コスプレ（`group`）のまま 1 着で着せられ、コスプレの装飾 `deco` は `st.dress.off` で外せる。行事の衣装を新しく足すときは、`slot`・色違いなら `pos` に `{color}`・別名 `match`・系統と種類のタグ `tags`（`wardrobe.STYLES` / `TYPES`。キャラの好み `fashion` と照らされる）・季節の札と丈のタグ（暖かさ `season.warmth` が決まる）を書く（形は README の服の節） |

### A50 書き出し・読み込みで、できるだけ全部を復元できるようにする — 中
| 状態 | 追加 | 重さ | 内容 |
|---|---|---|---|
| 未着手 | 11/23 | — | **いま（11/23 にコードで確かめた。`core/transfer.py` の `export_world` / `import_world`、テスト `tools/test_transfer.py`）**: 書き出しはワールド 1 つ分。含むもの: ワールドのフォルダまるごと（`data/worlds/<id>/`。コマンド `actions.json`（プロンプト・反応・効果）・パラメータ・世界設定・出来事・働きかけ・ミニゲーム・状態・ログ・あなた・関係・トーク・未登録の人 `people.json`・家・家計簿・地図など）、顔ぶれのキャラの定義（`characters/<id>.json`）、顔ぶれが使う性格プリセットのうち編集・自作したもの、画像（選んだときだけ。参照している画像と索引）。**含まないもの**（全体で 1 つのため）: 服の一覧 `data/outfits.json`（服ごとのプロンプト・大胆さ。キャラの「持っている服」は id で指すだけなので、読み込み先に無いと行方不明）・ポーズと見せての一覧 `data/poses.json`・設定 `data/settings.json`（ComfyUI・LLM・表示）・`data/workflow.json`。**読み込みの穴**: 性格プリセットは「こちらに無い id だけ足す」ので、同じ id があると書き出し元で編集した中身が使われない（キャラの定義は、中身が違えば新しい id で足して参照を付け替える `same_person` / `_rename_deep`）。 |
| 未着手 | 11/23 | 中 | **足すもの**（11/23 ユーザー「できるだけ復元できるように。服とポーズだけでなく」）: 1) **書き出しに足す**: 服の一覧・ポーズと見せての一覧（使っているものだけでなく全部。既定から変えていないものも含めてよい）・性格プリセット（編集・自作したものは顔ぶれが使っていなくても全部）・設定（秘密と端末ごとのものを除く。下）・`workflow.json`。2) **読み込みの合わせ方**: 服・ポーズ・性格は、キャラの定義と同じ扱いにそろえる（同じ id で同じ中身ならそれを使う / 中身が違えば新しい id で足し、読み込んだワールドとキャラの定義の中の参照を付け替える）。付け替える参照: キャラの「持っている服」・既定の服（`outfit_default` / `outfit_outing`）・状態のいまの服・持ち物の `outfit:<id>`・好みの学習 `prefs` の `outfit:<id>` / `pose:<id>` / `show:<id>`・`persona_id`。3) **設定と workflow**: 読み込みで勝手に上書きしない。読み込む画面に「書き出し元の設定・workflow も使う」のチェックを置き、入れたときだけ当てる（入れる前の設定は自動でバックアップ `store.backup`）。4) **丸ごと書き出し**（11/24 ユーザー「丸ごと書き出しも入れて」。入れることは決まり）: ワールド 1 つではなく、全ワールド・全キャラの定義・全体の一覧と設定をまとめて 1 つの zip に（別の PC へ引っ越す・まるごと控えを取る用）。読み込みは、空の data へ戻すときだけ丸ごと置き換え、そうでなければワールドごとに今の読み込みと同じく足す。**含めないもの**（決まっていること）: LLM の API キーなど秘密の値（設定の `api_key` など。着手時に設定の項目を洗って一覧にする）・通知の受け取り端末と鍵 `data/push.json`・`server.log`・`server.lock` / `server.url`・移行前のバックアップ `data_backup/`・使わなくなった `registry/`。 |
| 未着手 | 11/23 | — | **着手メモ**: 書き出しの形式 `VERSION` を 2 に上げる。1 の zip（服・ポーズ無し）もいままでどおり読めること。書き出す設定（12/14 ユーザーが決めた）: 秘密（API キーなど）以外は全部書き出す。ComfyUI の宛先のような PC ごとのものも含めるが、読み込みの既定では当てない（読み込むときに選べば当てる）。触る所: `core/transfer.py`・`core/wardrobe.py`（服の一覧の読み書き）・`core/posing.py`（`load` / `save_all`）・`core/store.py`（`backup`・全体のファイル）・サーバの書き出し・読み込みの API・`static/app.js` の「設定 → データ」の書き出し・読み込みの欄・README と `static/manual.html` の書き出しの節。テスト: `tools/test_transfer.py` に、服・ポーズ・性格が同じ id で中身が違うとき新しい id で足して参照が付け替わる、同じ中身なら重ならない、秘密の値が zip に入らない、設定はチェックを入れたときだけ当たる、1 の zip も読める、を足す。遡及: 不要（これから書き出すものから。いまある zip は 1 として読む）。セリフ: 要らない。 |
| 注 | 11/23 | — | **服・ポーズの形の変化（済んだもの）と書き出し**: S30（服の部品）: 服の一覧の `slot`・`colors`・`match`、持っている服の `color` をそのまま書き出す。`slot` は読むときに補うので古い zip の移行は不要。S62（一式の分け方・組み合わせのプリセット）: 服の一覧の `group`・`deco` はそのまま書き出す。`group` は読むときに既定の同じ id から補う。着せ替えの記録の外した装飾 `st.dress.off` も状態ごと。組み合わせのプリセットは既定のファイル `defaults/coord_presets.json` だけで、書き出す中身は無い。上下の部品で表せる一式 14 着を持っている古い zip も、読み込んだときに部品に移る（`import_world` のあとに `migrate_presets`。一覧に無いプリセットの id を持つ人がいれば毎回移す）。S44（ポーズの部位）: ポーズの一覧の `slot`・`group`・`with`・`silly`・`hand_ok` は読むときに既定の同じ id から補うので、古い zip の移行は不要。好みの鍵 `pose:<id>` / `show:<id>` は変えていない。 |
| 注 | 12/02 | — | **引っ越し（A51・S47 で済）との関係**: 家の場所を知っているか・引っ越しの予定は相手の状態 `home`（`state/<cid>.json`）にあるので状態ごと入る。家の位置（地図の点 `home:<cid>`）は `geo.json` にある。`geo.json` を書き出さないと、読み込んだワールドでは家の位置が作り直される（知っている値はそのまま）。書き出すなら `geo.json` も入れる。 |

### A81 あなた（プレイヤー）の引っ越し — 中〜重
| 状態 | 追加 | 重さ | 内容 |
|---|---|---|---|
| 未着手 | 12/02 | 中〜重 | **ユーザーの言葉（12/02）**: 「将来的にはプレイヤーも引っ越しできるようにしたい」→「残件に足す」。**いまの前提（12/02 にコードで確かめた）**: あなたの家は地図の点 `home:me`（`core/geo.py` の `_make`。駅から `HOME_KM` 0.35〜1.15 km。`geo.json` に固定）。家を基準に置く場所がある（`geo.RULES` の `("home", …)`: 公園・コンビニ・スーパー・河川敷、`places.BRANCHES` の住宅街の 2 店目以降）。相手の引っ越しは済（`core/moving.py`。S47・A51: 自分の都合 / あなたの家へ越してくる / 同居をやめて出ていく。地図の点は id のまま作り直す。家を知っているかは `st["home"]` の版）。家賃は `core/life.py` の固定費（`reserve`・家計簿）。**店との関係（12/02 に決めた）**: 店のくじは家ではなく町の駅ごと・施設ごとに引く。だから越した先の駅のまわりには店がもうある（店の側に足すものは無い）。家の基準の場所（公園・河川敷・住宅街の 1 店目と 2 店目）を、前の家のそばに残すか・新しい家のそばに作り直すかは設計で決める（予定・行動パターン・約束がその id を指しているので、id を残して位置だけ動かすか、残して「前の家の近く」にするか）。行動パターンの「いちばん近い○○」（`places.nearest`）は新しい家から選び直すのでそのまま効く。**作るもの（案。設計で決める）**: 1) 物件を探す（駅・駅からの距離・広さ・家賃。町の駅ごとに家賃の相場を変える。内見は時間を使う）。2) 費用（敷金・礼金・引っ越し代）と家賃の切り替え。所持金が足りなければできない。3) 当日（荷物・家具と家電はそのまま持っていく（A83 で買える家具・家電が増えたら、それも。年数 `ps["appl"]` もそのまま）。日をまたぐ作業で時間と体力を使う）。地図の点 `home:me` を作り直し、通勤・相手の家との距離が変わる。4) 同居している相手: 一緒に越すか（相手の意向と、職場・相手の暮らしへの影響で決まる。必ず付いてくる道にしない）・残る / 別れて出ていくことも（`moving.py` の out と逆向き）。5) 相手が新しい家を知るか: 相手の引っ越しと同じく、教える・招く・手伝いに来てもらう で知る（`st` の「あなたの家を知っているか」を足す。今は家に行ける仲なら知っている扱い）。6) 相手の反応（近くなった / 遠くなった・手伝いを頼む）。**着手前にユーザーに聞くこと**: 同居相手と越す / 置いていく形をどこまで作るか・家の基準の場所を残すか動かすか・物件の選び方の細かさ。**関わる所**: 上の表の行。`tools/test_geo.py`・`tools/test_moving.py`。**テスト**: 越したあと距離と移動時間が新しい家から計られる・予定 / 約束 / 行動パターンの行き先が壊れない・同居の有無で家が二重にならない・閉じる / 開き直す / 途中でやめるでお金と家が二重にならない・相手が知らない家に勝手に来ない。**遡及**: しない（新しい行動。いまの家はそのまま）。**セリフ**: 引っ越しを伝える / 手伝う / 一緒に越すか話す / 新しい家に初めて来る × 27 性格（実装のあと別コミット） |

### A101 お泊りの夜に一緒に入浴・一緒に就寝 — 中

- 状態: 未着手・追加 12/06（ユーザー「一緒に入浴・一緒に就寝」→「残件に足すだけ」）。まとまり S122（群 10）。設計が要る。
- いま（12/06 にコードで見た）: お泊りのお風呂は別々に入るだけ（`core/stay.py` の `bath_ask`・`_bath_offer`・`_her_bath`。あなたは `solo.bath_at_host`、相手はいつもの入浴の時間に一人で）。「お風呂を勧める」（`defaults/actions.json` の `bath`）の反応に「一緒に、入ります？ な、なんて、冗談です！」があるだけ。添い寝（`sleep_together`）は泊まっている夜に相手の家・あなたの家とも使える（`stay.allows`。好感度 `SLEEP_AFF` 80・信頼 `SLEEP_TRUST` 70、付き合っていれば `love.SLEEP_EASE` だけ下がる）が、寝る場面になるのは相手だけで、あなたは寝た扱いにならない（寝床の声かけ `stay_bed` に応じると、あなたが一人で寝る）。
- 作るもの（案。設計で決める）:
  - 一緒に入浴: 泊まっている夜（`BATH_FROM`〜`BATH_TO`）に、あなたから誘う / 相手から誘う（働きかけ）。受けるかは間柄（付き合っているか）・好感度・信頼・機嫌と traits（照れ `modesty`・慎重さ `caution` など）から連続値で。親しくても断られる。断られたときの気まずさは相手の値だけ。入ると二人とも入浴中 → 清潔に（`clean`）。相手のいつもの入浴の時間と重なったときの扱い。
  - 一緒に就寝: 添い寝をしたら、あなたも同じ時刻から朝まで寝た扱いにする（体力・眠気の戻り。`stay_bed` とどちらが先でも同じ形に）。寝具（S90）が入ったら、一つの布団で寝る扱いとつなげる。
- 決めること: 恋人になる前でも起こりうるか（公理からは起こりうるが、とても低く）／絵の範囲（NSFW モードがオフなら肌を見せず湯気・入浴着くらいまで。オンのときは NSFW の場面に任せる。同意の考え方・出す条件・絵は済んだ A90 のもの = `intimacy.offer_why`・場面の体勢 `bathroom`。README の「NSFW モード」）／あなたの家・同居でも同じにするか。
- 遡及: しない予定（新しい行動と働きかけ。いま泊まっている途中のセーブは、次の心拍から使える）。
- テスト: 誘える = 画面に出る の突き合わせ（泊まっている / いない × 相手の家 / あなたの家 × 起きている / 寝ている / 入浴中）・断られる・相手から一度だけ・入浴中に閉じて開き直す・添い寝で朝まであなたも寝ている・朝に起きる。engine を触るなら決まりの 4 本。`test_stay_bath`・`test_stay` も。
- セリフ: 誘う / 誘われる / 受ける / 断る / 一緒に寝るときのひと言を、全性格ぶん（実装と同じ作業で、別コミット）。

### A104 あなたの高まり（快感度）と、高まり方の傾き・性技のスキル — 重（段に分ける: S126・S127・S128）

- 状態: 未着手・追加 12/13。まとまり S126（段 1）・S127（段 2）・S128（段 3）（群 10）。段 1 の設計は決壊のあとの扱いを除いて済（12/13 ユーザーに出した案のまま）。段 2・3 は設計が要る（決まっていることは下）。
- いま（12/13 にコードで見た）: 二人で過ごす場面に、あなたの側の値は体力と清潔だけ（`intimscene._turn` の `life.tire`・`body.rec()["clean"]`）。あなたが達するのは、局部が関わる行為を `fin_turns`（2）手続けたら「達する」が出る作り（`fin_opts`）。相手の高まりは `intimacy.rec()["arousal"]`（好みの役 `role_fit`・好きなタグ・感じやすい所 `zones` で上がり方が変わる）。相手が次にする行為は `_her_pick`（壁の内側・大胆さの近さ・主導の好み・好きなタグ・名前の付く組の重みのくじ）。
- **決まりの例外（12/13 ユーザー）**: 「あなた（プレイヤー）の値は作らない・表示もしない」の例外として、あなたの体の高まりと、高まり方の傾きは持つ（快感は体の値。不満・我慢のような心の値は今までどおり作らない）。実装のときに DESIGN の 3 章（設計の決まり）と WORKFLOW 3 章の一文に例外を書き足す。
- **段 1（S126。設計は済）あなたの高まりと表示**:
  - 場面の中だけの値 `c["you_arousal"]` 0〜100（場面が終われば消える。セーブの外には持たない）。
  - 一手ごとに、あなたが受けている分だけ上がる: 相手がしてくる行為（相手が媒体であなたの部位が対象）は大きく、あなたがしている行為（入れている・こすっている）は中くらい、見る・見せるは小さく。量は `defaults/intimacy.json` の `scene` に置く（型ごとの係数。直書きしない）。
  - 場面の状態の行に「あなたの高まり 63」と出す。🧪 のラボの場面の欄にも。
  - 「達する」は `fin_turns` をやめ、高まりが一定（例 70。定義に置く）を越えたら出る。100 になったら、あなたの番の選択肢は「達する（出す所を選ぶ）」だけ（勝手に中で出さない。避妊具・聞く / 聞かずに はあなたが選ぶ）。待つ秒が過ぎたときも同じ（相手の番にせず、達するを選ぶ切れ目にする）。
  - **決壊（12/13 ユーザー「達するの前に決壊することもあってほしい」）**: 達するを選ぶ前に、こらえきれずに達してしまうことがある。高まりが高いほど・一手の上がり方が大きいほど起きやすい（100 を待たずに起こりうる。くじの割合は式で決め、定義に置く）。耐える力（段 3 の「耐える」スキル。段 3 より前は 1）で下がる。決壊は一手の中で起き、出る所は「いまの所」（入っていれば中、そうでなければ当たっている所の近く）。
    - **設計で決めること（着手前にユーザーに聞く）**: 決壊で避妊具なしの膣の中だったときの重さ（いまの「聞かずに中で」と同じにするか、事故として軽くするか。相手の受け止め方は性格・関係・その場で散らす）と、決壊したあと場面が続くか（相手が満たされていなければ続けたがることがある、など）。
  - 遡及: しない（いま途中の場面は 0 から）。
  - テスト: `test_intim_scene`（決壊が高まりと上がり方で起きやすくなる（割合は式で確かめる）・耐える力で下がる・決壊の出る所・一手の中で一度だけ。一手ごとに上がる・型ごとの差・70 未満は達するが出ない・100 で達するだけ・押せる = できる の総当たりに入れる・場面の外に値が残らない）・`test_nsfw_lab`。画面は内蔵ブラウザで状態の行を確かめる。
- **段 2（S127。設計が要る）高まり方の傾き（12/13 ユーザー）**:
  - あなたの傾きを連続値で持つ: D/S の向き（相手に迫られる・主導される側で上がりやすい ↔ 自分が主導する側で上がりやすい）と、性癖（相手の好みのタグ `intimacy.tagset` と同じ並び: 足・後ろ・言葉・痛み・見せる など）。受けた行為の役（`role_of` の lead / dom）とタグで、一手ごとの上がり方に掛ける。例: 足の行為ばかりで達していると足の行為で上がりやすくなる / 相手から迫られたときに上がりやすくなる。
  - 傾きは、あなたが何で達したか（決め手になった行為・体勢・役）・選ぶコマンドの偏り・達する頻度で、少しずつ動く（現実的な範囲で。一度で大きく振れない・使わない傾きはゆっくり戻る）。最初は中立（あなたが選ぶ場は作らない）。
  - 相手の側も入れる: あなたの上がり方に、相手の技量（段 3 の値。段 3 より前なら 1）と、相手がその行為を好きか（好きなことは熱が入る）を掛ける。
  - 表示（12/13 ユーザー）: 傾きはふだん出さない。「相手の様子」と同じように、一定時間だけ見える口を用意する。**着手前に確かめる**: ユーザーの言う「相手の様子と同じ」がどの見え方か（いまは「👁 状態を見る」が押している間だけ見える作りで、時間で消えるものではない。電話のあいだの `peek_until` は相手の居場所だけ）。合わなければユーザーに聞く。🧪 のラボの欄にはいつも出す。
  - 遡及: しない（傾きは中立から始める。過去の場面の記録 `intim.log` から作れるなら、作るかをユーザーに聞く）。
  - テスト: 同じ行為で達し続けると、その行為の上がり方が増える（上限あり）・使わない傾きは戻る・迫られる側 / 主導する側の差・相手の好きな行為と技量の掛け算・見える口が時間で閉じる。
  - S125（相手から迫る自律行動）は済: 相手から迫って応じた行為は `c["init"] == "her"`（解釈 `c["interp"]` も）。「相手から迫られたとき」の傾きは、この `init` と媒体の持ち主の向き `who` で見分けられる。
- **段 3（S128。設計が要る）性技のスキル（12/13 ユーザー「性技スキルも新装してほしい。プレイヤーもキャラクターも。相手も自信のある技や興味のある行為を多用するように。現実的な範囲で動的に」）**:
  - 技ごとの上手さを、あなたとキャラの両方に持つ。技の単位は媒体 × 型（口で舐める・手で触れる・局部で入れる（腰つき）・胸で挟む など）を案とし、設計で詰める（細かすぎれば部位の領域でまとめる）。
  - 上手さは、相手の高まりの上がり方（あなたの技量）と、あなたの高まりの上がり方（相手の技量。段 2）に効く。
  - 使えば伸び、使わなければゆっくり鈍る（伸びは慣れるほど小さく。一度で大きく伸びない）。
  - キャラの最初の上手さは個人のくじだけ（12/13 ユーザー。年齢・性格は見ない）。得意な技もくじ。
  - 相手は、得意な技と興味のある行為（好きなタグ・好みの役）を多く選ぶ（`_her_pick` の重みに入れる。決め打ちにせず、くじの重みを寄せるだけ）。得意なことばかりにならないよう、その場の高まり・壁・前の行為との近さは今のまま効く。
  - **耐える（12/13 ユーザー「耐えるスキルも性技に追加すればいい」）**: 技と並ぶスキルとして持つ（あなたもキャラも）。段 1 の決壊の起きやすさを下げ、高まりの上がり方は変えない。長く続けて決壊せずに済むほど伸び、決壊が続けば伸びない。キャラの耐える力は、相手の「達する」（いまは高まり 100 で達する）にも同じ形で効かせるかを設計で決める。
  - **イカせた技を自信に（12/13 ユーザー「イカせられた技は、それが主体的であったなら自信にする」）**: 相手を達させた技が、した側の主体的な行為だったとき（自分から選んだ・頼まれずにした。頼まれてした・導かれてした は入れない。主導は媒体の持ち主の向き `who` と、誰が始めたか）、その技に自信が付く。
    - キャラ: 自信は、その技を選ぶ重み（`_her_pick`）に入る（得意な技を多用する、の一部）。上手さ（技量）とは別の値にするか、上手さの伸びに足すだけにするかを設計で決める。自信は使わなければゆっくり戻る。
    - あなた: 心の値（自信）は作らない決まり（例外は体の高まりと傾きだけ）。あなたがイカせた技は、上手さの伸びに足すだけにする案。**着手前にユーザーに聞く**（自信として持つなら決まりの例外が増える）。
  - 表示（12/13 ユーザー）: あなたの上手さだけ出す（大まかな段階。たとえば 不慣れ / ふつう / 得意）。相手の技量は出さない（反応・地の文で分かるだけ）。🧪 のラボの欄には相手の分も出す。
  - **着手前に確かめる**: あなたのほかのスキル（料理・会話・気配りなど）の置き場と伸び方（`app.life.skill_mult` まわり）と同じ形にできるか。
  - 遡及: しない（あなたは不慣れ、相手はくじから）。過去の場面の記録から付けるかはユーザーに聞く。
  - テスト: 使った技だけ伸びる・伸びは慣れるほど小さい・使わなければ鈍る（下限あり）・耐える力で決壊が減る・主体的にイカせた技だけ自信が付く（頼まれて / 導かれてした は付かない）・自信のある技が選ばれやすい・相手の得意な技が選ばれやすい（割合を式で確かめる。何百回もセーブを書かない）・あなたの表示は段階だけ・相手の技量は画面に出ない。
  - セリフ: 上手い / 不慣れへの反応を足すなら全性格ぶん（別コミット）。

### A105 陰毛（自分で剃る / 整える / 生やしっぱなし・あなたからのお願い）— 中

- 状態: 未着手・追加 12/13。まとまり S129（群 10）。設計は要（下の「決まっていること」以外）。
- ユーザーの言葉（12/13）: 「陰毛システムは残件で（跡・おならはいらない）。陰毛は自分で剃るか整えるか生やしっぱなしか決められる。あるいはこっちからお願いもできるが、性格や関係、パラメータによっては意思を貫くように。マメさとかいい感じに既存のパラメータと絡ませて」。
- いま（12/13 にコードで見た）: 毛の状態は無い。段 1（S123）で行為「毛を整える」を外したあと、タグ `groom`（毛の手入れ。`say_like`「毛を整えてもらうのは好き」）だけが使われずに残っている（好き / NG のくじと「どういうのが好き？」の答えには出る）。跡 `mark`・おなら `fart` は S125 のあとで外した（定義に `retired` を付けて残し、くじは引くだけ。ほかのタグの好き / NG がずれないように）。
- **決まっていること**:
  - 相手ごとに毛の状態を持つ（例: 生えっぱなし / 整えている / 剃っている）。日がたてば伸びる（剃った・整えたままにはならない）。
  - 本人が自分で決める: 剃る / 整える / 生やしっぱなし。マメさ（性格の値 `neat`）を軸に、ほかの既存の値（恥じらい `modesty`・世話焼き `carer`・忙しさや疲れ・付き合っているか・二人で過ごす頻度 など）と個人のくじで連続値にする（性格で決め打ちしない。公理: 同じ性格でも正反対の人がいてよい）。
  - あなたからお願いできる（剃って / 整えて / そのままでいて）。受けるかは性格・関係・その時の値で決め、こだわりの強い人は自分の意思を通す（お願いを何度しても、回数で必ず折れる道は作らない。公理）。受けたら、そのあと本人が手入れする（すぐ変わる / 次の機会に）。
- **設計で決めること**: 状態の段階と伸びる速さ・本人がいつ手入れするか（日課・会う前・二人で過ごす前）・こだわりの強さの値の作り方（`neat` とくじ・`groom` のタグとの関係。タグを使うか、この値に置き換えて `groom` も外すか）・お願いの判定（`intimacy.score` の形に乗せるか、軽い頼みとして別にするか）と断られたあと・どこでお願いできるか（場面の中 / ふだんの会話 / メッセージ）・あなたが剃ってあげる行為を足すか（文法の外。足すなら道具 カミソリ を手で持つ道具に）・見えるのはいつか（脱いだときの地の文・絵。服の上からは分からない）・相手から話題にすること。
- 関わる所: `core/intimacy.py`（`vals`・`tagset`・`score`）・相手の状態の置き場（`st["intim"]` か身なり）・`core/intimscene.py`（`her_word` の局部の呼び名・`pic_act` の絵の層・場面のコマンド）・`defaults/actions.json` / `approaches.json`（お願いする・相手から話す）・`defaults/prompts.json`（毛の状態の絵のタグ。NSFW のときだけ）・`core/keys.py`・性格プリセット。
- 遡及: いまのキャラは、初めて使うときに個人の値から一度だけ決める（こだわりのある人は自分の好みの状態から始まる）。
- テスト: 本人の決め方が `neat` などで連続的に変わる（割合は式で）・伸びる・お願いが性格と関係で通る / 通らない・何度頼んでも回数で必ず折れない・モードがオフなら何も出ない・閉じる / 開き直すで二重に手入れしない。
- セリフ: お願いを受ける / 断る（意思を通す）・自分から話す・場面で気づかれたとき など × 27 性格（実装のあと別コミット）。

### A14 性格を足す（いまの 28 性格に足りない属性）— 中〜重（1 性格ずつ）
| 状態 | 追加 | 重さ | 内容 |
|---|---|---|---|
| 未着手 | 11/09 | 中〜重 | **見立て**: ほぼ全員が「根はいい人」で、扱いにくさが本物の性格（自分の都合が先に立つ・見栄・打算）がいない（清濁の濁が薄い）。機嫌が揺れにくい・すぐ戻る側に寄っていて、ムラのある人がいない。年下は敬語の 2 人（誠実・やれやれ）だけ。全員が標準語。1 性格あたり性格別のセリフが 910 キーあり、全部書くと 900 行を超える（性格の数値 traits だけなら軽い）。足すなら 1〜3 人に絞る |
| 未着手 | 11/09 | 中〜重 | **候補（優先順）**: 1) 気分屋（ムラがある）: 同じことでも日によって受け取り方が大きく違う。揺らぎ・機嫌の戻りの速さを強く振る（返し方の合う・外すが読みにくくなる）。2) 忙しい仕事人間: 予定が埋まりがちで返信が遅く、約束を仕事で動かすことも（悪気はない）。返信の速さ・約束の変更とお互いさま・既読スルーの重さが効き、こちらが待つ側に回る。3) 見栄っ張り・打算的: 店の格・贈り物の値段・人からどう見えるかを気にする。安く済ませると不満、気前のよさに弱い（お金・贈り物・行き先の好み）。4) タメ口の生意気な年下（上からではなく、年上扱いしない距離感）。5) 方言（関西弁など。口癖にせず地の話し方として）。6) 関係を急ぐ人（距離を詰めるのが早いぶん、冷めるのも早い） |
| 一部済 | 12/14 | 中〜重 | 「狂気を孕む無邪気」（`mujaki`）を足した。天真爛漫で素直ないい子だが、共感の回路が一本抜けていて相手の限界を試す加害性が遊びとして出る性格。セリフ1875キー・2405行。残りの候補（気分屋・忙しい仕事人間・見栄っ張り等）は未着手のまま |
| 決定 | 12/14 | — | **次に足す 3 人（ユーザーが決めた）**: 気分屋・見栄っ張り / 打算的・タメ口の生意気な年下（上の候補 1・3・4）。1 性格 = 1 セッション。忙しい仕事人間・方言・関係を急ぐ人は候補のまま |
| 提案 | 11/09 | — | 入れなくてよいもの: 依存がとても強い人（甘えたがりが近い）・嘘や隠し事が多い人（見抜く仕組みがないと、ただ理不尽になる）。作るときは、口癖や決め台詞に頼らず地の口調で。セリフは別のコミットで、書く前に行数を報告。遡及: いまのキャラの性格はそのまま（新しい性格は、新しく作るキャラから選べる） |

### A53 画像の表示を速くする — 中〜重（段に分ける。優先度かなり低い）
| 状態 | 追加 | 重さ | 内容 |
|---|---|---|---|
| 保留（優先度かなり低い） | 11/25 | — | **いま**: 状況に応じてプロンプトを作り、それを ComfyUI に送った時点で初めて生成が始まる（`core/engine.py` の生成の列 → `core/comfy.py` の `generate`）。ユーザーが手で取り消す仕組み（`cancel_job`・`comfy.cancel` の `/queue` の削除と `/interrupt`）はある。状況が変わったときに古い依頼を自動で取り消しているか、モデルの読み込みが毎回入っていないかは**未確認**（着手時にコードと実測で確かめる）。 |
| 保留（優先度かなり低い） | 11/25 | 中〜重 | **出発点の案**（11/25 ユーザー「次に移れるコマンドから先に画像を作っておく？ ただ昼過ぎに作っても実行が夕方だと使えず、全時間帯を作ることになりそう」）。時間帯の問題は「先に作る」だけでは解けないので、**変わりにくい部分と変わりやすい部分に分け、変わりやすい部分は後から安く直す**のを軸にする。案（効きが確実で安い順）: 0) **測る**: キュー待ち・モデルの読み込み・生成そのものの内訳を出す（`generate` の `report` の段の時刻で足りるか確かめる）。1) **古い依頼の自動取り消し**: 状況が変わって不要になった依頼を、キューから消す / interrupt する（依頼が溜まって遅く見える原因を潰す）。2) **速い生成**: 少ない step で済む LoRA / 蒸留モデル（Lightning・Hyper・LCM 系）を設定で選べるようにする（ワークフローの設定と既定の手順 `builtin_workflow`）。3) **待つあいだに見せる**: ComfyUI の生成途中のプレビュー（websocket・TAESD）を流す、または同じ鍵の過去の画像を先に出して裏で作り直す。2 段（速い設定で先に出し、通常品質で差し替える）も候補。4) **先回りの生成**: 次に選べるコマンドのうち選ばれそうな上位 2〜3 個だけを、**今の時間帯と次の時間帯だけ**、GPU が空いているときに低い優先度で作る。プロンプト（の要約）を鍵に持ち、実行時に一致すれば使い、外れたら捨てる。本番の依頼が来たら先回りを止めて本番を先にする。時間帯がずれていたら 5) で寄せる。5) **時間帯だけ安く直す**: 先回りの画像や過去の画像を元に img2img（弱いノイズ 0.3〜0.45 程度・少ない step）で時間帯のプロンプトに寄せる。軽い場面は色調の補正だけで近似する案も（窓の外や照明までは変わらない）。6) **背景と人物を分ける**（一番大きな変更）: 背景（場所 × 時間帯 × 天気）は組み合わせが有限なので作り溜め、人物だけを inpaint で描き足す。 |
| 注 | 11/25 | — | **決まっていること**: 優先度はかなり低い。全時間帯を作り溜める形にはしない（4 は今と次の時間帯だけ）。**段の切り方（案）**: 段 0（軽）測る → 段 1（軽〜中）1 と 2 → 段 2（中）3 → 段 3（中〜重）4 と 5 → 段 4（重。入れるかは段 3 のあとに聞く）6。**着手前にユーザーに聞くこと**: 実機の ComfyUI で使っているモデルと、速い生成用の LoRA を入れてよいか（画の質との引き換え）・先回りで GPU を空き時間に使ってよいか（電気代・ほかの用途との兼ね合い）・同じ場面で過去の画像を使い回してよいか（毎回新しい画にこだわるか）。**関わる所**: `core/comfy.py`（`generate`・`cancel`・`builtin_workflow`・`prepare_custom`）・`core/engine.py` の生成の列（`_worker`・`_job_entry`・`cancel_job`）と `_base_scene`（時間帯がプロンプトに入る所）・`static/app.js` の画像の表示・`tools/mock_comfy.py`（途中プレビューや img2img を試すならモックにも足す）。**テスト**: 状況が変わると古い依頼が消える・先回りが外れたら捨てられて表示に出ない・本番が先回りより先に処理される・閉じる / 開き直す / 二重に開くで先回りが二重に走らない・鍵が一致しない画像を出さない。**遡及**: しない（表示の速さだけで、セーブの値は変えない。作り溜めの画像の置き場を足すなら、いまのセーブでは空から始める）。**セリフ**: なし。 |

### A80 お酒と居酒屋 — 重（段に分ける: S86・S94・S95）
| 状態 | 追加 | 重さ | 内容 |
|---|---|---|---|
| 未着手 | 12/02 | 中〜重 | **ユーザーの言葉（12/02）**: 「酒はそれはそれで近々追加したい。居酒屋もろとも残件で」。**いまの前提（12/02 にコードで確かめた）**: 品（`core/items.py` の `CATALOG`）にお酒は無い。行き先（`core/places.py`）に居酒屋・バーは無い。店での飲食は `core/body.py` の `MENUS` と `core/dine.py`。**作るもの（案。設計で決める）**: 1) **品**: ビール・チューハイ・日本酒・ワインなど（スーパー・コンビニ・酒屋で。贈り物にもなる）。家で飲む（一人・相手と・晩酌）。2) **居酒屋**: 夜だけ開く店（17:00〜24:00 ほど・定休日あり・駅前と職場の近く）。メニューはお酒とつまみ。仕事帰りに寄る・相手と飲みに行く。3) **酔い**: 飲んだ量 × 体質（強い / 弱い / 飲めない）で酔いの段階。酔うと口が軽くなる（本音・甘え・愚痴が出やすい）・判断が雑になる・翌日の二日酔い（体調・体力）。相手の値として持つ（あなたの酔いは体力・体調の実際の効果だけで、心理の値は作らない）。4) **相手の好み**: お酒が好き / 付き合い程度 / 飲めない・嫌い を相手ごとに。飲めない相手に勧めると嫌がる。飲みすぎる相手を心配する / 酒癖が悪い相手もいる（公理: 清濁併せ呑む。酔ったから必ず仲が深まる道を作らない。`bonds.realize` を通す）。**着手前にユーザーに聞くこと**（12/04 に決まった。下の設計を見る）: キャラ・あなたの年齢の扱い（未成年がいるなら飲めない・居酒屋に入れない。キャラの年齢の持ち方をコードで確かめてから）・酔いの効き目をどこまで入れるか（本音が出る・酒癖・吐く / 介抱・終電を逃す）・酒屋を店の種類として足すか。**関わる所**: `core/items.py`・`core/body.py`（`MENUS`・`MENU_INFO`・体調）・`core/places.py`（`PLACES`・`HOURS`。定義を変えたら `python tools/build_default_history.py`）・`core/geo.py`（位置の決まり）・`core/dine.py`・`core/presence.py`（酔ったときのふるまい）・`core/stay.py`（終電を逃して泊まる）・`core/keys.py`・性格プリセット（好み・体質）。**テスト**: 閉店・年齢で入れない・飲んだ量と酔いが合う・二日酔いが翌日に出て消える・飲めない相手が飲まない・閉じる / 開き直すで酔いが二重にならない。**遡及**: 相手の体質と好みは、いまのキャラで初めて使うときに性格と暮らし方から一度だけ決める。ほかはしない（新しい品と店）。**セリフ**: 乾杯・酔った・飲めないと断る・二日酔い・介抱する / される など × 27 性格（実装のあと別コミット。着手時に行数を数えて報告） |

**設計（12/04。ユーザーと決めたこと）**
- 決まったこと: お酒の手に入れ方は 3 つ（買ってその場で飲む・店で飲む・家に置いておいて飲む）。酒屋は足さない。あなたは成人とみなす（年齢の欄は作らない）。キャラは `char["age"]` < 20 なら飲まない（`circle._minor` と同じ判定）。酔いでの判断の低下はキャラ・あなたとも入れる。ただし **コマンド A に B の応答をする・押したものと違う操作が動く（誤爆）は作らない**（不具合と区別がつかず、送金・高い買い物・別れ話など取り返しのつかない損になる）。あなたの酔いは「見え方」と「結果」に出す。**深酒は「飲んだ量の習慣」まで**。依存・離脱・断酒の流れは作らない（いまの作りは数日〜1 週間で決着する問題だけで、長く続く問題の器が無い。器なしだと、あなたが打つ手の無い重荷になる）。
- 段: 3 つに分ける。**段 1 = S86**（品・店・酔いの値・二日酔い・体質と好み・家や店で一緒に飲む・判断の低下・あなたへの効き目と画面）。**段 2 = S94**（キャラが自分で飲む・約束を忘れる・深酒と口出し・終電）。**段 3 = S95**（話題とペアリング。あなたが家で一人で飲む理由）。
- **品**（`core/items.py`）: ビール・チューハイ・ハイボール・日本酒・ワイン・焼酎・ノンアル。1 杯あたりの純アルコール g（ビール / チューハイ / 焼酎 14・ハイボール / ワイン 12・日本酒 22・ノンアル 0）と値段・回分（缶 1 つ = 1 杯、ワイン 1 本 = 4 杯、日本酒 1 本 = 6 杯）。売り場はスーパー・コンビニ（良い日本酒・ワインはモールも）。日本酒・ワインは贈り物の印も付ける。種類ごとの特別な処理は作らない（違いは g・値段・好みだけ）。好きな種類を飲むと機嫌が少し上がる（食べ物の好みと同じ扱い）。持ち物にあれば家でも外の行き先（公園・河川敷など）でも飲める。常備数（`stock`）もそのまま使える。
- **店**（`core/places.py`・`core/geo.py`）: 居酒屋（17〜24 時・定休日あり・駅前と職場の近く。メニューはお酒とつまみ）とバー（19〜翌 2 時）。行き先の定義に **`min_age`**（バーは 20。S22 で足した雀荘 `jansou` は 18）を持たせる。20 歳未満のキャラは居酒屋には入れるがソフトドリンクだけ、バーには入れない（その相手とバーへ行く約束・誘いは作らない）。**S48（賭け事の店）はこの `min_age` を使う**。レストランでも 1〜2 杯は頼める。定義を変えたら `python tools/build_default_history.py`。
- **酔いの値**: 人ごとに持つのは体内の量（純アルコール g）だけ。キャラは `st["drink"] = {g, t, peak, peak_day}`、あなたは player.json の `drink`（同じ形）。毎時、体質ぶん減る（強い 9・ふつう 7・弱い 5・飲めない 4 g/時）。段階はその都度計算して保存しない: 実効 e = g ÷ 耐性（強い 1.4・ふつう 1.0・弱い 0.6・飲めない 0.3）で、0〜10 しらふ / 10〜30 ほろ酔い / 30〜60 酔っている / 60〜90 泥酔 / 90〜 つぶれる（ふつうの人はビール 2 杯でほろ酔い、4 杯で酔っている）。params には入れず、数値も出さない。段階 1 以上は画像のプロンプトに頬の赤み、3 以上はふらつき。
- **体質と好み**（キャラごと。`st["sake"] = {tol, like, habit, fav}`）: 体質 tol（強い / ふつう / 弱い / 飲めない）、好き度 like（好き / 付き合い程度 / 飲まない）、酒癖 habit（変わらない / 陽気 / 甘える / 泣く / 絡む / 寝る）、好きな種類 fav。性格と暮らし方から初めて使うときに一度だけ決めて保存する（キャラ id で毎回同じになるくじ + 性格の傾き。間柄の近さでは片寄らせない）。
- **酔いの効き目（キャラ）**: いまの値に一時的に掛けるだけ。ほろ酔い = `shyness` を実質的に下げる（口が軽い）・`stress` が少し下がる。酔っている = 酒癖の向きに振れ幅が広がる（甘える・愚痴・絡む・泣く・寝る。酔えば仲が深まる道は作らない。`bonds.realize` を通す）。泥酔 = 具合が悪い・介抱する / される場面。つぶれる = 寝てしまい帰れない（`stay.py` の泊まりへ）。
- **判断の低下（キャラ。段 1）**: 1) 時間: `aim.decide` の長さ × (1 + 0.15 × 段階)、時刻を聞かれたときの答えに ±(段階 × 20 分) のずれ。2) お願いの受け方: 誘い・お願いを受ける見込みの慎重さ × (1 − 0.15 × 段階)。3) 噛み合わなさ: あなたが頼んだ行動を受けるときに、段階 2 で 0.1・3 で 0.3 の見込みで「空返事でやらない」「聞き違える（同じ種類の別の品。お茶 → 別の飲み物）」「途中で寝る（段階 4）」。効き目は実際にやった方に付ける（応答を取り違えはしない）。4) ゲーム: `games._skill` の `err` に + 0.06 × 段階、`nm_strength` に − 0.1 × 段階。
- **一緒に飲む（段 1）**: 家（あなたの家の在庫・相手の家は like が「好き」なら置いてあるとみなす）と店。ペースは like・体質・気分で決まり、あなたのペースに合わせる人もいる。自分で止める線（e）は、真面目 30 / ふつう 60 / 止めない 90（性格から）。20 歳未満・like「飲まない」に勧めると断る（性格しだいで注意もする。印象は下がりうる）。飲めない人はノンアルで付き合うことがある。
- **二日酔い**: 起きたときに前の夜の peak の e が 30 以上なら、`health` と `energy` を − min(20, (e − 25) ÷ 2)、`mood` − 3。あとは値の戻りに任せる（昼すぎには消える）。あなたは体力と仕事・研鑽の効率に同じ形で出す（`body.py` の `HEALTH_MULT` と同じ形の表）。
- **あなたが酔ったとき**（心理の値は作らない）: 結果 = 料理・仕事・研鑽の出来を下げる倍率表（段階ごと）、会話の腕を実質的に下げる、**衝動買いの率**を × (1, 1.3, 2, 3) に上げる（いまの「リスト以外の衝動買い」）。見え方 = 段階 2 以上で、コマンドの文字・時刻・お金の数字がにじむ・揺れる・二重に見える（CSS。`body` に段階のクラス）。ゲームは盤・札の揺れとぼかしだけ（情報は隠さない）。設定に「酔いの画面効果」（既定は入）を置き、切れるようにする。相手はあなたの段階を見て反応する（心配・呆れ・介抱・一緒に楽しむ。酔ったあなたを嫌がる人もいる）。
- **キャラが自分で飲む（段 2・S94）**: 1) 晩酌: 在宅の夜 19〜23 時に、like「好き」は週 4 日・「付き合い程度」は週 1 日ほどの見込みで 1〜3 杯。ストレス 60 以上で、やけ酒をする性格は +2 杯。同居なら、あなたの家の在庫から飲んで減らす（無ければ自分のお金で買ってくる）。あなたに見えるのは、会ったときの様子と連絡の文面だけ。2) 交友: `circle.PLAN_KINDS["drink"]` の行き先を居酒屋に移し、体質ぶん 3〜5 杯を入れる（帰ってきたら酔っている）。3) 誘い: 夜に「飲まない？」の働きかけ（`approaches`。在庫か店があるとき）。
- **約束を忘れる（段 2）**: 酔っている間にした約束（`appoint` の行）・お願いの返事・本音に `drunk: 段階` を付ける。起きたときに、段階 2 で 0.25・3 で 0.6・4 で 0.9（体質「弱い」は × 1.2）の見込みで忘れる（`forgot`）。忘れた約束には来ない。前日にあなたが念を押す（メッセージ）と思い出す（「そうだっけ……」）。
- **深酒（段 2）**: 直近 7 日の飲んだ量（`st["drink_week"] = {日付: g}`、あなたは player.json に同じ形）。多い人は体調を崩しやすく（`care` の崩しやすさ × 1.3）、お金が減る。ストレスで量が増えるのは、やけ酒をする性格だけ。同居相手・仲の近い人が気づいて口を出す（`moneytalk` と同じ形の話題）。言われて控えるか反発するかは性格しだい。あなたの深酒にも相手が口を出す（あなたの体の値は実際に悪くなる）。依存・離脱・断酒は作らない。
- **終電（段 2）**: 店で飲んでいて、帰りが `geo` のいちばん遅い出発（終電・終バス）を過ぎたら、タクシー（距離ぶんのお金）か泊まり（`stay`）。キャラが酔って時間の判断がずれていると、逃しやすい。
- **話題とペアリング（段 3・S95。12/04 ユーザーと決めた）**: あなたが家で一人で飲む理由は、体の値ではなく、話題ともてなしで作る（「少し飲むと体力の戻りが良い」は、実際には眠りの質が下がるので取り下げた。体が温まる・少量なら体に良い、も使わない）。
  - 話題（`core/topics.py`）: 一人で晩酌した・初めての種類を飲んだ、が「〇〇を飲んだ話」として話題のたくわえに入る。`TAGS` に「お酒」を足す。乗り方は相手の好き度で、好き = 乗りやすい・付き合い程度 = 並み・飲まない = つまらなそう・20 歳未満 = 気まずい（少し逆効果）。
  - 相性: 料理の系統（`body.GENRE_LABEL` の 5 つ）× お酒の種類（6 つ）の表に、本当の相性 c（−1〜+1）を持つ。あなたには見えない。相手の好きな種類なら上乗せする。
  - 見立て（あなたが知っていること。`player.json` の `pairing = {"系統|種類": {m, w}}`。m = 見立ての平均、w = 確かさ）: ご飯とお酒を同じ食事で取るたびに（一人・一緒・外食）、観測 = c + 偏り + 揺らぎ を 1 つ取り、重み 1 / σ² で平均する。σ = 0.5 ×（1.3 − 0.8 × 料理スキル / 100）× 状態（しらふ 1.0・ほろ酔い 1.2・酔っている 2.0。泥酔以上は数えない）。空腹（お腹 20 未満）は偏り +0.2（何でもおいしく感じる）、満腹（85 超）は σ × 1.3。回数で決まる固定の慣れにはしない。
  - 画面: 添えるお酒を選ぶ欄に、見立てから言葉だけを出す（合う気がする / 悪くない / いまいちな気がする / 確かさが低い間は「よく分からない」）。見立ては外れていることがある（作り置きの日持ちの言葉と同じ考え方）。
  - もてなし（`core/taste.py` の手ごたえ・`core/cookby.py`）: 手ごたえにペアリングの項を足す。効くのは本当の c（あなたの見立てではない）× 出し方。出し方 = 0.4 + 0.3 × min(1, w / 満ち) + 0.3 × 料理スキル / 100。その場の揺らぎは、いまの手ごたえの揺らぎに乗る。相手の側も、満腹か酔っている以上ならペアの項 × 0.5、泥酔なら 0。受け止め（喜ばない・気を遣う・正直に言う・低く取る）はいまのぶれをそのまま通す（合うお酒を出せば必ず心象が良くなる道にしない）。好き度「飲まない」・20 歳未満に添えると手ごたえを下げる。
  - 外食（`core/dine.py`）: 相手が料理を選んだあと、合いそうなお酒を勧められる。効き目は同じ表と同じ出し方。受けるかは好き度とそのときの酔い具合しだい。
  - 教わる: 酒好きの相手が「これには〇〇が合うよ」と言うことがある。相手の舌での観測 1 つとして見立てに入る（σ は相手の好き度で決まり、好きな人ほど小さい。相手も間違えることがある）。
  - **料理の作り慣れも同じ仕組みにする（12/04 ユーザー「料理の慣れも同じシステムにしてね」）**: いまは献立ごとの作った回数（`body.py` の `b["cooked"]`・`FAMILIAR = 3`）で決め打ち（1 回ごとに腕前 +4 を 3 回まで・初めては −8（レシピ本で半分）・初めては時間 +30%・3 回で「作り慣れた」）。これを、作るたびに重み w がたまる形に置き換える。w = (0.5 + 0.5 × 料理スキル / 100) × 状態 × 乱数 0.6〜1.4。慣れ F = 1 − exp(−Σw / 1.6)（スキル 50・しらふで、3 回でいまの「作り慣れた」と同じ 0.75 ほど。スキル 0 なら 0.6、100 なら 0.84）。
    - 状態は、ペアリングの σ と **同じ関数**（`body` に 1 つ作る。酔い・空腹・満腹・体調・体力）から取る。料理では、しらふ 1.0・ほろ酔い 0.8・酔っている 0.4・泥酔以上 0（身につかない）、満腹 × 0.85（味見が鈍る）、体調 1 以上 × 0.7、体力 20 未満 × 0.7。
    - 効き目: 実効の腕前 = スキル + 12F − 8 ×（1 − F）²（レシピ本があれば後ろの項は半分）。時間ののび = 0.3 ×（1 − F）²。どちらも、F = 0 でいまの「初めて」、F = 1 でいまの「作り慣れた」と同じになる（段差を無くして連続にするだけ）。
    - 画面の言葉: F ≥ 0.75「作り慣れた」/ F > 0「何度か作った」/ 0「初めて・調べながら」（いまの `hint` の 3 段のまま）。「〇〇は作り慣れてきた」の知らせは、F が 0.75 を越えたときに一度。`BASIC` の献立は、いまどおり初めから F = 1。
    - 作らないと鈍る（スキルの `RUST` のような減り）は入れない（頼まれていない。入れるなら別に聞く）。
    - 遡及: する。`b["cooked"]` の回数 n から、Σw = 0.75 × n で一度だけ移す（印 `b["fam_v"]` を付け、二重に移さない。回数の記録は残す）。いまの作り慣れた献立（n ≥ 3）は F ≥ 0.75 になり、言葉は変わらない。
    - 触る所: `body.py` の `_cooked`・`_skill_for`・献立の一覧（`hint`・`familiar`）・かかる時間（`COOK_FIRST`）・作ったときの記録（`b["cooked"]` を足す所）。README・`static/manual.html` の作り慣れの節。テスト: `tools/test_cook_time.py`・`test_food.py`・`test_mealstock.py`・`test_taste.py` が回数の決め打ちに頼っていれば直す（`test_food` は 11 分半あるので、関わる所だけ流す）。足すテスト: 状態ごとに w が変わる・泥酔では身につかない・遡及が一度だけで言葉が変わらない・F = 0 / 1 でいまと同じ値。
    - このまとまりは酔いの状態を使うので S86 のあと（酔いが無い間は、状態の関数のうち酔いの項を 1.0 にしておけば先にもできる）。
  - 遡及: しない（飲んだ記録が無いので、見立てはみな空から始まる）。
  - テスト: 見立てが観測の数とともに c に寄る・状態で σ が変わる・泥酔では数えない・空腹の偏り・画面の言葉が見立てから出る（c からではない）・効き目は c で決まる・飲まない相手 / 20 歳未満で下がる・相手の満腹 / 酔いで弱まる・閉じる / 開き直すで観測が二重に入らない。
  - セリフ: お酒の話への反応（好き・付き合い・飲まない・20 歳未満）・ペアを出されたとき（合う / いまいち）・外食で勧められて受ける / 断る・合うお酒を教える ≒ 8 場面 × 27 性格。
- 遡及: 体質・好き度・酒癖・好きな種類は、いまのキャラで初めて使うときに一度だけ決める（二重に決めない）。`circle` の過去の「飲みに行った」予定はそのまま（行き先を変えるのはこれから作る予定だけ）。ほかは新しい品・店・値なので遡らない。
- テストで確かめる点: 開店時刻・`min_age` で入れない / 頼めない・飲んだ量と段階が合う・時間で抜ける・二日酔いが翌朝に出て値の戻りで消える・飲めない相手は飲まない・止める線で止まる・閉じる / 開き直す / 再起動で量が二重に減らない・増えない・噛み合わなさの効き目が実際にやった方に付く・ゲームの `err` が段階で上がる・画面効果の設定で切れる・（段 2）晩酌で在庫が減る・忘れた約束に来ない / 念押しで思い出す・7 日量の口出し・終電後にタクシーか泊まり。
- セリフ（実装のあと別コミット）: 段 1 = 乾杯・ほろ酔い・酔った（酒癖 5 種）・飲めないと断る・勧めを断る（未成年）・二日酔い・介抱する / される・聞き違い / 空返事・酔ったあなたへの反応 ≒ 15 場面。段 2 = 晩酌の様子・「飲まない？」・約束を忘れていた・深酒への口出し / 言われた反応・終電を逃した ≒ 7 場面。× 27 性格。

**つながり（12/12 追記）**: NSFW モード 段 1（S101 で済。`core/intimacy.py`）は酔いを見ていない。酔いの値を作るとき、`intimacy.offer_why`（出す条件）に「ひどく酔っていれば出さない」、`intimacy.score`（受ける点）の雰囲気に「ほろ酔いは足し」を足し、`tools/test_intimacy.py` の 4（出す条件の総当たり）に酔いの軸を足す。

### A83 コマンドにつながる家電・家具を買えるようにする — 重（段に分ける: S89・S90・S91）
| 状態 | 追加 | 重さ | 内容 |
|---|---|---|---|
| 未着手 | 12/03 | 重 | **ユーザーの言葉（12/03）**: 「将来的にはコマンドに関わる家電や家具は買えるようにしたいね。テレビ、洗濯機、掃除機、スマホ、PC などなど」「回復にかかわるベッドや、同居の際に椅子を買い足すなどもありかも」「これらの家電の遡及での付与も忘れずに」→「残件に足して」。こちらから挙げて残件に含めたもの: エアコン（いちばん効く）・扇風機 / ヒーター / こたつ（安い代わり）・ゲーム機・来客用の布団・除湿機 / 衣類乾燥機・机・給湯器（備え付け）。**いまの前提（12/03 にコードで確かめた）**: 品として持っている家電は台所の 5 つだけ（`items.KITCHEN`）。故障の仕組みは S83 で済（`items.APPL_LIFE` に寿命の年数を足せば、同じ毎日のくじ・兆し `OMEN_WORD`・突然・買い替えで壊れる。備え付けは `LANDLORD` で大家が直す）。冷暖房は「どの家にも付いている」前提（`season.AC_MODES`・`home.ac_add`。電気代と室温）。テレビ・映画・ゲーム・掃除のコマンドはあるが、品は要らない（`defaults/actions.json` の `tv`・`movie`・`game`・`clean`。ゲームソフト `game` は品であるが遊ぶ機械は無い）。洗濯物は家の汚れの 1 つ（`home.PARTS` の `laundry`。雨・雪は部屋干しで片付く量が減る `season.dry_mult`）。寝ている間の体力の戻りは `stamina_recover_sleep`（`life.tick_world`・`offline`）。スマホは連絡・メッセージ・電話・カレンダーの入口。**作るもの（案。設計で決める）**: 段 1（S89）: 家具・家電の品の種類（今の `appliance` を使うか、家具 `furniture` を足すか）と、無いときにコマンドがどうなるか（テレビが無ければ「テレビを観る」は出ない・ゲーム機が無ければゲームは遊べない・エアコンが無ければ冷暖房の設定は効かず扇風機 / ヒーター / こたつで弱く・洗濯機が無ければコインランドリー（時間とお金）・掃除機が無ければ掃除が遅い・除湿機 / 乾燥機で部屋干しが早い）。給湯器は備え付け（壊れたら大家が直すまでお風呂に入れない）。段 2（S90）: ベッド / 布団（質で寝ている間の戻り）・来客用の布団（お泊りで、無ければ一つの布団かソファ。受け止めは性格しだい）・椅子 / 食卓（同居で足りなければ買い足す。足りないと相手が不便を感じることがある。必ず不機嫌にはしない）・机（研鑽・内職のはかどり。PC と）。段 3（S91）: スマホ（壊れると連絡・電話・カレンダーが使えない。買い替えまで。影響が大きいので兆しを長めにするか、設計で決める）・PC（内職・研鑽・書きもの）。**遡及（ユーザー指定「忘れずに」）**: する。足す版で、以前のセーブにも「暮らしてきた家にふつうある物」（テレビ・洗濯機・掃除機・エアコン・ベッド・スマホ など、段ごとに決めた一式）を年数つきで一度だけ配る（`items.ps` の `appl_v` を段ごとに上げる。持っていれば足さない）。新しいワールドも揃った状態から（S83 と同じ考え: 暮らしの途中から始まる）。来客用の布団・ゲーム機・除湿機などの「人によって持っていない物」は配らない（配るかは設計で決める）。**着手前にユーザーに聞くこと**: 段ごとの品の一覧と値段・はじめから持っている物の一式・無いときの扱いの強さ（出さない / 弱くなる）・スマホが壊れたときにどこまで止めるか。**関わるテスト**: `tools/test_spoil.py`（故障）・`test_mealstock`（台所の家電）・`test_season_link`（冷暖房）・`test_home` 系（洗濯・掃除）。**テスト**: 品が無い / 壊れた / 買い直した で、コマンドの出る・出ない と実際にできるかの突き合わせ（画面で押せる = 本当にできる）・遡及が一度だけ・閉じる / 開き直すで二重に配らない・壊れても損が二重にならない。**セリフ**: 相手がテレビ・椅子・布団などの不足に触れる一言を足すなら全性格ぶん（実装のあと別コミット）。**つながり**: プレイヤーの引っ越し（A81）では、家具・家電はそのまま持っていく |

**つながり（12/12 追記）**: S90（寝る・座る）で寝具を作るときは、NSFW モードの二人で過ごす場面（`core/intimacy.py`。override の activity `intim`・location「寝室」）と寝る場所の判定を合わせる。

### A106 持ち物を右の欄から外し、大きなポップに（家とカバンを左右に・種類で絞る）— 中

- 状態: 未着手・追加 12/13（ユーザー「右のフレームに情報を乗せるのではなく、『予定を組む』のようにポップして見やすく」「特に持ち物タブはひどい」「そもそも買うものリストって持ち物か？」）。まとまり S130（群 11）。
- いま（12/13 に読んだ）: 右の欄の「持ち物」タブ（`renderItems`。`static/app.js` 2509 行あたり）に、持ち物の全部の行（品・数・傷み具合・カバン −/＋・捨てる・渡す）と長い説明文と、買うものリストの全部の行（−/＋ と常備の −/＋）が縦に詰め込まれている。細い欄で 1 行が 2〜3 行に折れて読めない。
- やること:
  - 右の欄のタブから「持ち物」を外し、画面の上の帯（地図・スマホの並び）に **🎒 持ち物** と **📝 買うもの** を足す（買うものリストは持ち物から切り離す。既にある `openShopList` を使う。スマホ・離席の画面のボタン `phonePanel` はそのまま）。
  - 持ち物のポップ（`plan-dlg` と同じ大きさの `modal`。id を付けて、描き直しのスクロール位置の仕組み `scrollMarks` に乗せる）: 上に種類のチップ（`SL_GROUPS`: すべて・食材・お弁当と飲み物・お茶とおやつ・日用品と薬・本・服・小物・家電。数つき）。本体は左右 2 列（狭い画面では上下）:
    - 左「🏠 家」: 家にある物（`it.home`。乗り物・服・家電 `free_kinds` もここ）。行は「品・数・傷み具合の言葉・操作（カバンへ・捨てる・渡す）」を列で揃える。食材は `itemGroups` の分類の見出し（主食・野菜・肉…）で畳める。
    - 右「🎒 カバン」: カバンの中（`it.bag`）と読みかけの本・外で買った物。行に「出す」。カバンの空きは数字を出さない決まり（`items.BAG_CAP` の注）なので、「まだ入る / 半分くらい / ほぼいっぱい」の言葉か帯で。`Items.view` に `bag_load`・`bag_cap` を足して画面で言葉にする。
    - 外にいるときは、右が「いま持っている物（使える・渡せる）」、左が「家に置いてある物（いまは使えない）」を薄く。
  - 長い説明文（いまの `hint`）は常に出さず、📖（`helpBtn('tab_items')` → 説明書の `#items`）に寄せる。
  - 「関係性」タブに付いていた知らせの点（`renderTabs` の `dot`: 離れている人からの働きかけ）は、A108 で上の帯のボタンに移す。
- 当たる所: `static/index.html`（`#tabs` のボタンと `#tab-items`）・`showTab` の並び・`renderStateNow` の `renderItems()`（開いているときだけ描き直す）・`HELP` の `tab_items`・`giftPicker` の案内文（「持ち物タブの…」）・README と `static/manual.html` の持ち物の節。
- テスト: `tools/test_focus_keep.py` の 100 行・136 行が `showTab('items')` / `#tab-items` を見ているので、ポップを開いて欄とスクロール位置を確かめる形に直す（種類のチップを押したあと・＋ / − のあとも）。内蔵ブラウザで、家・外・カバンが空・持ち物が多い（実機の写し）・スマホ幅で重なりが無いことを数える。
- 遡及: しない（画面だけ。`view` に値を足すだけ）。

### A107 買うものリストの作り直し: 見やすい行・いまの店で買える物の絞り込み・料理から逆引き — 中

- 状態: 未着手・追加 12/13（ユーザー「買うものリストも見づらい」「店にいる場合もしくは店に向かっている場合に、そこで買えるフィルターを追加」「料理から逆引きできるように。料理からリストへの追加はできるが、買うものリストでも例えばチャーハンを指定したら必要な食材を表示してほしい」）。まとまり S131（群 11）。
- いま（12/13 に読んだ）: リストのウィンドウ `openShopList` / `drawShopList`（`static/app.js` 2552 行あたり）は「リスト / 店ごと / 種類ごと」。行 `slRow` は 品・値段・持っている数（`slHave`）・売っている店の名前の羅列・−/＋・常備 −/＋ が 1 行に詰まって折れる。献立から足りない物をリストへ入れるのは「食べる」の画面（`openMeal` の `toList`）だけ。
- やること:
  - **行を列で揃える**: 「品（値段・回分）」「持っている（家・カバン・傷み）」「リストに入れる数 −n＋」「常備 −n＋」の列を見出しつきで。売っている店は行の下に小さなチップで（いまの店で買える物は目立たせる）。持ち物（A106）と同じ部品の見た目にする。
  - **いまの店で買える物だけ**の絞り込み: 外出していてその行き先で品を売っている、または移動中でその行き先が店のときに、チップ「🏪 〇〇で買える物だけ」を出す（リスト・種類ごとに効く。店ごとはその店を選んだ状態で開く）。サーバーは `Items.view` に `shop_here: {place, moving, ids}` を足す: `app.activity.outdoor()` で、移動中は `dest`（家へ帰る途中は無し）、そうでなければ `place`。家（`places.is_home`）は除く。売っているかは支店ごとの `items.sold_at(c, place)`（支店 id `supermarket:2`・`near:cafe` も `kind_of` で引ける。`PLACES` に無い id もあるので `PLACES` で弾かない）。NSFW がオフなら `ADULT` を除く。誰かとのお出かけ（`kind: outing`）も同じ。
  - **料理から**のタブ: 献立を選ぶ（系統のチップ + 名前で探す `search-box`）→ 枠ごとに「要る食材（候補のどれか）・家とカバンの数・✓ / ✗」と、候補ごとの `slRow`（リストに入れる・常備）。要る家電（`body.kitchen_need`）も同じ形で。「足りない物をまとめてリストへ」は `openMeal` の `toList` と同じ選び方（候補のうち 1 回分あたりがいちばん安い品）を 1 つの関数にして両方から使う。献立の表は boot の `catalog` に `recipes` として載せる（`body.DISHES` から `{id, name, genre_label, slots: [[候補 id]], tools: kitchen_need(did)}` を作る関数を `core/body.py` に足し、`engine` の boot で `catalog` に入れる）。作れるかの印は、家 + カバンの数で枠ごとに判じる（同じ品を 2 枠で使う重なりは「食べる」の画面に任せ、ここでは目安と書く）。
  - A102（核 + 役割）が先に済んでいれば、枠は核・主役・脇で出す（脇は「あれば良い」として別に）。
  - **A112（店の棚）を踏まえる**（12/13 ユーザー「UI もそれを踏まえて改善」）: 行の列に「いつ買う（いつでも / 安ければ）」を足す（A112 で `shop_list` の形を広げる。先に A112 が済んでいなければ、列だけ作らずに置いて A112 で足す）。いまの店で買える物の絞り込みのとき、その店の今日の特売の品に「特売」の印（チラシで分かる分だけ。見切りは店に着いて見たあとだけ。見えないはずのものは見せない）。店ごとの表示にも、その店の今日の特売を見出しに。印の見た目は買い物の知らせ・地図の店と同じ部品にする（同じ役目は同じ見た目）。
- テスト: 新しく `tools/test_shop_here.py`（家・店にいる・店へ移動中・家へ帰る途中・お出かけ・支店で置いていない品・NSFW オフで `shop_here` が正しい / 「絞り込みで出る品 = その店で本当に買える品」を買い物の判定と突き合わせる）。逆引きは「献立の画面で足りないと出る物 = 逆引きで ✗ の物」の突き合わせを全献立で。`test_focus_keep` の買うものリストの節に、料理からのタブの検索欄・スクロール位置を足す。
- 遡及: しない（画面と `view` の値だけ）。

### A108 関係性を右の欄から外し、大きなポップに（左に人の一覧・右にその人のこと）— 中

- 状態: 未着手・追加 12/13（ユーザー「関係性もポップにすれば窮屈ではなくなる。しかも字の羅列で非常に見づらい」）。まとまり S130（群 11。A106 と同じ作業で）。
- いま（12/13 に読んだ）: `renderPeople`（`static/app.js` 5308 行あたり）が、全員ぶんを縦に並べ、一人ごとに「最後に会った・連絡・見た目の印象・誕生日・仕事・家・好きなもの・聞いた話・株の噂・知り合い・ほかの人との仲・予定・罰ゲーム・貸し借り・生活費」をラベルと値の 2 列で並べている（`person-grid`）。人が増えるほど長く、一人のことを読むのに上下を行き来する。
- やること:
  - 右の欄のタブから「関係性」を外し、上の帯に **👥 関係性** を足す（離れている人からの働きかけの点 `dot` もこのボタンへ）。
  - ポップ（`plan-dlg` の大きさ）: 左に人の一覧（顔・名前・間柄の段・そばにいる / 返信待ちの印。並びは そばにいる → 最近会った順。間柄で絞るチップ）。右に選んだ人（`S.peopleSel` に覚える。描き直しで戻らない）。
  - 右はカードで分ける: 見出し（大きめの顔・名前・間柄・📱 連絡・📜 ログ）／いま（最後に会った・連絡・見た目の印象）／プロフィール（誕生日・仕事・家・あなたの誕生日・伝えた空き時間・生活費）／好き・苦手（チップ。好きと苦手で色を分ける）／聞いた話・予定・知り合い・ほかの人との仲・株の噂（日付を左に揃えた時系列。古い・もう違うかもは薄く）／貸し借り・罰ゲーム。中身の値（`view.people`）は変えない。
  - 公理: 見えないはずのものは出さない（いまの「離れている人は？」・`showApart` の扱いはそのまま）。
- テスト: `test_focus_keep` の `people` の節をポップの形に（一覧と右の欄それぞれのスクロール位置・人を選び直したあと）。内蔵ブラウザで、知っている人が多い実機の写し・誰もいない・スマホ幅。
- 遡及: しない（画面だけ）。

### A109 留守中の報告（画面を閉じていたあいだ）を見やすく — 軽〜中

- 状態: 未着手・追加 12/13（ユーザー「オフライン中の報告をもっと見やすく。羅列されてもわからない」）。まとまり S132（群 11）。
- いま（12/13 に読んだ）: `renderOffline`（`static/app.js` 3923 行あたり）は、`offline_report.timeline` を「日時〜時刻　行動：結果の文」の 1 行ずつで全部並べ、その下にお金・体力の 1 行、出会い・メッセージ・電話。数日ぶんだと何十行の文になり、何が大事か分からない。
- やること:
  - 上に**まとめのカード**: お金の増減（給料・使った分）・体力の前後・会った人・届いたメッセージ（返事待ちの数）・かかってきた電話。返事を待たれているメッセージは一番上に出し、「📱 トークで返す」をそこに。
  - 過ごし方は**日ごとに分け**、予定の画面の帯（`drawPlan` の `.tl`）と同じ見た目で時間の帯にするか、少なくとも 1 行を「時刻・アイコン・行動・結果の要約」の列に揃える。結果の長い文は押して開く。予定どおりにいかなかった（`skipped`・`planNote` の理由）は印で。
  - 日が多いときは古い日を畳む。
- 当たる所: `core/offline.py` の報告の形（行動の種類・アイコンを `timeline` の各項目に足す必要があれば足す。日記の振り分け `offline.parse_summary` を壊さない）。
- テスト: `tools/test_offline_fallback.py` は報告の中身を見るので、形を足したら流す。内蔵ブラウザで、数日ぶんの報告（一時データで閉じていた間を作る）・メッセージあり / なし・スマホ幅。開いたまま描き直しても閉じない・スクロールが戻らない（`test_focus_keep` に足す）。
- 遡及: しない（画面と報告の形だけ。古い報告もいまの形のまま出せるようにする）。

### A110 日記に意味を持たせるか、なくす — 中

- 状態: 未着手・追加 12/13（ユーザー「日記が無意味、意味をもたせるか廃止」）。まとまり S133（群 11）。
- いま（12/13 に読んだ）: 日記は、その日のログ（全キャラ + 一人の時間）を定型（LLM が有効なら LLM）で要約して `diary.json` に置くだけ（`solo.write_diary`・`day_mine`）。読む所は日記の画面・情報タブの数・`debugdump` だけで、暮らしの判定には何も効いていない。
- **着手前にユーザーに聞く**: 残すか廃止か。残すなら、次の案から（公理: 書けば必ず何かが良くなる、にしない）:
  - 思い出す手がかり: 日記に書いた日の出来事は、あとで相手との話題（`core/topics.py`）・「この前の〇〇」の想起に出やすくなる（書かなかった日は細部を忘れていく）。
  - 文章のスキル: 書くほど伸び、メッセージの返事・内職の書き物に効く。
  - 見られる危険: 同居相手・泊まりに来た人が、置いてある日記を読んでしまうことがある（中身しだいで照れ・嫉妬・喧嘩。清濁併せ呑む）。
  - （プレイヤーの心理の値は作らない決まりなので、「気持ちが整理される」のような効き目は入れない。効かせるならスキル・体力のような実際の値だけ）
  - 廃止なら: 行動・行動パターンの `diary`・日記の画面・情報タブの数を外し、`diary.json` は消さずに残す（書き出し・ダンプは読めるまま）。
- 遡及: 決めた案しだい（廃止でもセーブは消さない）。

### A111 株を意味のあるものに — 中〜重

- 状態: 未着手・追加 12/13（ユーザー「株もほとんど意味をなしていない、改善がいる」）。まとまり S134（群 11）。
- いま（12/13 に読んだ）: `core/market.py` に、店の種類ごとの銘柄・取引時間・ニュース・積立・指値がある。値動きは季節・天気・行楽の時期で目標が数 % 寄るだけ。知り合いからの「株の噂」（関係性の `known` の `stock`）もある。暮らしとのつながりが薄く、持っていても眺めるだけになっている。
- **着手前にユーザーに聞く**: 何と結び付けるか。案:
  - 暮らしで見えるものと値動きをつなぐ: 店の混み具合・品切れ・値上げ（`items` の値段の上下・買い物の品切れ）が、その店の銘柄の業績として値に効く。あなたが通う店の様子から読める。A112（S136）が先に済めば、店の棚の記録（特売の多さ・見切りの深さ・品切れ）をそのまま業績の手がかりに使える（A112 にも書いた）。
  - 株主優待・配当: その店の割引・品（スーパーの買い物が安くなる・カフェの券）。持つ理由が日々の暮らしに出る。
  - 相手の勤め先（S84 の聞いた仕事）の銘柄: 相手の話（忙しい・ボーナスが出た・リストラの噂）が値の手がかりになる。噂は当たり外れがある。
  - 相手の受け止め: お金の価値観（`moneytalk`）で、株の話に乗る / 嫌がる。大きく損をしたときの反応。
  - 効かせないなら、お金のタブの株の欄を小さく畳む。
- 当たる所: `core/market.py`・`core/items.py`（値段・品切れ）・`core/engine.py`（株の噂）・`core/moneytalk.py`・`static/app.js`（`renderMoney` の株）。お金のタブをポップにするかは F36 で決める。
- 遡及: 決めた案しだい（持っている株・積立・指値は変えない）。

### A112 店の棚: 特売・お勤め品（見切り）・チラシ — 中

- 状態: 未着手・追加 12/13（ユーザー「むしろ特売とかお勤め品は安いとかが自然」「今のシステムでは再現できない」「UI もそれを踏まえて改善」）。まとまり S136（群 11）。
- いま（12/13）: 値段は品を 1 個買うたびに `items.shop` で `price × 店の倍率 (places.price_rate) × 0.85〜1.15` のくじ（やりくりが上がると上振れが小さい）。日・店ごとの決まった値段は無い。品切れは 12/13 に直した: 品ごとにその日一度だけ、店の欠品しやすさ `places.short_rate`（ふだん 2%・安売りの店 `super_discount` 5%）で決め、`ps["sold_out"] = {day, out: ["店|品"]}` に覚える（`items.sold_out`。`tools/test_soldout.py`）。品切れの起きやすさは品の性質（傷みやすさ）では決めず、店のやり方で決める（12/13 ユーザー「傷みやすさは店の管理であって、品の無さには必ずしも正の相関を持たない」）。
- 案（着手時に確かめて「設計」に書く。最小の形: 足すのは「店 × 日 × 品の棚の状態」という記録 1 つと、店ごとの値だけ）:
  - **棚の記録**: `ps["sold_out"]` を `ps["shelf"] = {day, "店|品": {state, rate}}` に広げる（state = ふつう / 特売 / 見切り / 品切れ。rate = その日の値段の倍率）。その日にその店で初めて見たときに一度だけ決め、同じ日は同じ値段（いまの 1 個ごとの ±15% のくじはやめ、その日の値段の揺れとして一度だけ）。日が変われば消える。
  - **特売**: 店が日ごとに数品を選んで 2〜3 割引き。店ごとに曜日の癖（「火曜は野菜」など。ワールドごとのくじで店に付ける）。特売の品は品切れも少し起きやすい（売れる。店の仕入れしだい）。
  - **お勤め品（見切り）**: 店ごとの見切り時刻を過ぎると、日持ちしない品（総菜・弁当・肉・魚・パン・豆腐など。品の側の印は「日持ち」だけで、品切れの起きやすさには使わない）に値引きシールが付く。遅いほど値引きは深く（2 割 → 半額）、残りは減る（見切りの品は店が売り切ろうとするので、時刻とともに品切れになりやすい。これは店の値の「見切りの深さ・早さ」で決める）。24 時間店・コンビニは見切りが浅い / 無い。
  - **店ごとの値**（品ではなく店のやり方。`VARIANTS` / `FIXED_BRANCHES` とくじの店 `_shop_def` に足す）: 特売の多さ・曜日の癖・見切りの時刻と深さ・仕入れの絞り方（`short`）。安売りの店は特売が多く見切りが早い、駅前の小さなスーパーは見切りが遅く浅い、など。ワールドごとのくじで散らす。
  - **見え方**（見えないはずのものは見せない）: 特売はチラシなので店に行く前に分かってよい（地図 `openMap` で店を選んだときに「今日の特売」。スマホのチラシとしてもよい）。見切り・品切れは、その日にその店へ行って見たあとだけ分かる（買い物の結果に「鮭（2 割引のシール）」「鮭は品切れだった」）。
  - **買うものリスト**: 品ごとに「いつでも / 安ければ」（`shop_list` の値を数から `{n, when}` に。前の形の数は「いつでも」と読む）。「安ければ」は特売・見切りのときだけ買う（無ければリストに残す）。画面の列は A107（S131）で作る。
  - やりくり（`budget`）: 代わりの品を選ぶ・上振れを避けるに加えて、特売の品を代わりに選びやすい（いまの `_substitute` に、同じ分類で特売の品を先に見る）。確定ではなく寄せるだけ。
  - キャラ: 一緒の買い物（お出かけ）で、相手が特売・見切りに反応する（お金の価値観 `moneytalk` の連続値で。性格で決め打ちしない）。新しいセリフは全性格ぶん（別コミット）。
- **UI**（A107 と合わせる）: 買い物の知らせの行に特売・見切りの印。地図の店に今日の特売。買うものリストの行に「いつ買う」の列と、いまの店で買える物の絞り込みのときの特売の印（A107 に書いた）。同じ役目の印は同じ部品（`kurashi` の画面部品の決まり）。
- 株（A111・S134）: 店の棚の記録（特売の多さ・見切りの深さ・品切れ）を、その店の銘柄の業績の手がかりにできる（A111 にも書いた）。
- テスト: 新しく `tools/test_shelf.py`（同じ日・同じ店は同じ値段 / 日が変われば変わる / 見切りは時刻を過ぎてから・遅いほど深い / 「安ければ」は特売・見切りのときだけ買う / 前の形の `shop_list`（数だけ）が読める）。値の割合はループを回さず式で確かめる。`test_soldout`・`test_shop`・`test_items`・`test_world_shops`。
- 遡及: `shop_list` の形だけ読み替える（数 → `{n, when: いつでも}`。一度だけ・二重にしない）。`sold_out` の記録は日が変われば消えるので移さない。値段・持ち物は動かさない。

### A113 どの自撮りにも感想を返せるように — 軽〜中

- 状態: 未着手・追加 12/16（ユーザー「自撮りに感想を言いたい。今も似たシステムあるはず」）。まとまり S142（群 5）。
- いま（12/16）: 自撮りが届く道は 3 本あり、感想を返せるのは 1 本だけ。
  - 見せたくなる場面の写メ（`showoff.send_photo`。A44 段 2）: `st["pose_offer"]`（kind `photo`）を置き、トークの「↩ 返す」から感想を選べる。返事しだいで `showoff.reacted`（good / neutral / bad / ignored）が見せたい気持ちに効き、待ちを過ぎれば ignored。
  - メッセージの返事に添えられる自撮り（`engine` の `selfie`。テンションしだいのくじ。「（📷 自撮りが添えられていた）」）: 感想を返す口が無い。
  - ねだって送ってもらった自撮り（`chat` の `ask_selfie` → `selfie_yes`）: 同じく無い。
- 作り（統一して例外を足す）: 残りの 2 本も、写メと同じ `pose_offer`（kind `photo`。`itype` は「自撮り」）を置き、同じ感想の選び方・同じ `reacted` に乗せる。道を新しく作らない。違いは例外として足すだけ:
  - ねだった自撮りは、褒めないと「頼んでおいて」の受け止めで、ふつうの写メより返事がないときの下がりが大きい（値の掛け目。日数・回数のゲートは置かない）。
  - 感想の選択肢は意図の形（「褒める」「からかう」など。いまの写メの感想と同じボタン）。同じ意味は同じボタン。
- セリフ: 自撮りの種類ごとに変える必要があるものだけ足す（ねだった自撮りを褒めた / 流した）。全性格ぶん（別コミット）。
- テスト: 3 本の道のどれでも `pose_offer` が置かれ、感想で `reacted` が呼ばれる / 待ちを過ぎると ignored。`test_chat_photo`・`test_msgreply`・`test_focus_keep`（新しい欄があれば）。
- 遡及: 無し（届いたあとの自撮りに今から感想は付けない）。

### A114 一緒にいる最中に、よその人へ連絡する（相手との間柄で重さ・メッセージより電話）— 中

- 状態: 未着手・追加 12/16（ユーザー「デート中に他の人に話したとき → プレイヤーと知り合い＜友達＜恋敵の順に不機嫌、信頼等低下 → メール返すのバレたら機嫌低下 → 電話はさらに」）。まとまり S143（群 5）。
- いま（12/16）: 一緒にいる最中に離れている人へメッセージを送る・電話をかける（相手からのメッセージに返すのも）と、`bonds.seen_msg`（S78）のくじで見られることがある。ただし効くのは嫉妬だけで、`rival_w` が 0 の相手（自覚のない人・深い仲でない人）への連絡は何も起きない。メッセージと電話の差も無い。
- 案（着手時に確かめて「設計」に書く。最小の形: `seen_msg` を 1 本の入口にして、嫉妬の線の前に「一緒にいるのに、よそ見」の線を足す）:
  - **重さ**: 連絡した相手とあなたの間柄（相手キャラの見立て）で 知り合い < 友達 < 恋敵。恋敵は今の嫉妬（`notice`）に重ねる。知り合い・友達は嫉妬ではなく「一緒にいるのに」の不満: 機嫌と、重ければ信頼を下げる。間柄は段ではなく連続値（`rival_w` と相手の見立て `rivalview` から）。
  - **気づかれ方**: メッセージは見られたときだけ（今の `seen_msg` のくじ。目ざとさ・二人きり・同居で上がる）。電話は目の前で話すので必ず分かり、重さもメッセージより大きい。
  - 同じ場で続けるほど重く（その場の連絡の数・長さで連続的に。回数の上限やゲートは置かない）。性格と個人の値（traits）で受け止めを散らす。好意が高いから必ず許す、とはしない。
  - 理由の記録（`life.add_reason`）とセリフ（その場の一言。見られたとき / 電話を終えたとき）。全性格ぶん（別コミット）。
- テスト: 知り合い < 友達 < 恋敵の順に下がりが大きい / 電話はメッセージより大きく必ず気づかれる / 一人でいるときは何も起きない。くじは式で確かめる。`test_bonds`・`test_household`・`test_phone_talk`。
- 遡及: 無し。

### A115 伝えずにほかのキャラと会ったときの重さを、会った長さと中身で変える — 軽〜中

- 状態: 未着手・追加 12/16（ユーザー「通告なしに他のキャラクターと会ったときに、時間や内容に応じて機嫌の度合いを変えてほしい。軽く立ち話とどこかへ遊びに行くとでは違うはず」）。まとまり S144（群 5）。
- いま（12/16）: 気づいたときの重さ（`bonds.notice`）は、恋敵の重さ `rival_w`・受け止めの掛け目 `know_k`・伝えてあったか（`rivalview.judge` の told 0.5 / hidden 1.5 / lie 2.0）で決まる。会った中身の段（`rivalview.met_what`: 用事 < 食事・お茶 < 遊び < 家 < 泊まり）と中身ごとの重さ `rivalview.BASE`（0.05〜1.0）はあるのに、`BASE` を使うのは「〇〇と会ってくるね」と伺う場面だけ。会った長さ（`bonds.met_mins`）は気づく見込み（`seen_rate`）にしか効かず、重さには効かない。
- 作り（最小の形: 新しい記録は作らず、ある値を重さに掛けるだけ）:
  - `judge` の掛け目に、伝えていなかった日々の**中身**（`met_what` の段 → `BASE`。友達と見ていれば `FRIEND_F` で軽く）と**長さ**（その日々に会った分。`met_mins` と同じ数え方で、伸びるほど重いが頭打ちに近づく連続の式）を掛ける。伝えてあった分は今の told の軽さのまま。
  - 平均がいまと大きくずれないよう、掛け目は「食事・お茶を 1〜2 時間」あたりで 1 になるように合わせる。立ち話や用事は軽く、遊び・家・泊まりは重い。
  - 用事より軽い**立ち話**（出先でばったり会って少し話しただけ。`core/street.py` の出会い）が `met_what` に入るかを着手時に確かめる。入っていなければ、用事より下の段として数える（長さが短いので重さはごく小さく）。
  - 日数・回数のゲートは置かない。中身と長さと性格の値（traits の嫉妬）だけで連続に決める。
- テスト: 同じ相手・同じ伝え方で、立ち話 < 用事 < 食事 < 遊び < 家 < 泊まり の順に下がりが大きい / 同じ中身なら長いほど大きい（頭打ちに近づく）/ 伝えてあれば軽い。`tools/check_jealousy.py` で、伝える / 伝えないの機嫌の時間平均の差がいまの水準から大きく外れないことを数える。`test_bonds`・`test_household`。
- 遡及: 無し（すでに気づいた分の重さはそのまま）。

### A116 言わずにほかのキャラと会ったことを、あとから打ち明ける — 軽〜中

- 状態: 未着手・追加 12/16（ユーザー「これから誰かと会うだけじゃなく、言わずに誰かと会ったことの告白も必要。ただし言わないよりマシ程度に」）。まとまり S148（群 5）。
- いま（12/16）: 伝える道は「X と〇〇してくるね」（`rivalview.tell`。`told_plan` に `{t, what}` を残す）だけ。`rivalview._told` は、会い始める 1 時間前〜24 時間後に伝えた分と、会っている最中に正直に答えた分（`now`）だけを「伝えてあった」と数える。会ったあとで打ち明ける道は無い。
- 作り（最小の形: 新しい記録は作らず、`told_plan` に「あとから」の印を付けるだけ）:
  - 行動「ほかの人と会ったと打ち明ける」（スマホ・会って・会話の中。誰と・何をしたかを選ぶ。欄は `tell_plan` と同じ部品）。`told_plan` に `{t, what, after: 会った日}` を残す。
  - 重さ: `_told` が `after` の分も拾い、`judge` の掛け目を「伝えてあった」（0.5）と「隠していた」（1.5）の間にする（言わないよりマシ程度。目安 1.1〜1.2。言ったのが中身より軽ければ、今と同じく嘘 2.0）。打ち明けた時点で相手は知るので、`notice` をその場で軽めに呼ぶ（気づかれていなかった分を、打ち明けで知らせる形）。会ってから打ち明けるまでが長いほど掛け目は「隠していた」に近づく（連続の式。日数のゲートは置かない）。
  - すでに気づかれたあとに打ち明けても、重さはほぼ戻らない（気づいた分は動かさない）。ただし、聞かれる前に言ったことは「正直さ」として少しだけ和らげる（機嫌のわずかな戻り。性格の値で散らす）。
  - A115（S144）で重さに長さと中身が入れば、打ち明けた分もその重さに掛け目を掛ける形でそのまま乗る。
- セリフ: 打ち明けられたときの受け答え（気づいていなかった / もう気づいていた / 言ったより重かった）を全性格ぶん（別コミット）。
- テスト: 同じ会い方で、伝えてあった < 打ち明けた < 隠していた の順に下がりが大きい / 打ち明けが遅いほど隠していたに近い / 軽く言って重かったら嘘。`tools/check_jealousy.py` で時間平均の差を数える。`test_bonds`・`test_household`。
- 遡及: 無し。

### A118 付き合いが長くなると慣れる（照れ・ドキドキが薄れ、好感度は動きにくく、小さなことが響き、会わないと焦る）— 重

- 状態: 未着手・追加 12/16（ユーザー「現実では何回もデートしてるうちにドキドキや照れがなくなっていくはず。好感度もそう簡単に変わらない。だけどちょっとした行動が悪印象になったりする。そのくせ会わないと悪印象、焦りにつながる感じ」「一応このアイディアの核心はデートのマンネリ防止」「好感度最大までいくと、そう簡単に下がらないはず」）。まとまり S151（群 5）。
- **核心: デートのマンネリ防止**。同じようなデート（同じ行き先・同じ過ごし方・同じ流れ）を繰り返すと、相手の反応（照れ・ドキドキ・楽しさ・機嫌の上がり）が平たくなり、行き先や過ごし方を変える・間を空ける・特別な日にすると戻る。プレイの上で「デートを工夫する理由」になるのが目的で、「会うほど損」にするのが目的ではない。下の作りは全部この目的に従わせる。
- いま（12/16 に確かめた）:
  - 照れ・ドキドキの慣れは短いものだけ（`engine.HABITUATE`: 30 分のうちに何度も揺さぶられると鈍る）。30 分で戻るので、何十回会っても初回と同じだけ照れる。
  - 新鮮さ（`core/waves.py` の `fresh`。会う・連絡が続くと下がり、間が空く・初めてのことで戻る。落ち着き先は仲が近いほど高い）は、連絡・誘いの多さ（0.8〜1.2 倍）と依存度の上がり幅（`lean_gain`）にしか効かない。照れ・ドキドキ・好感度には効かない。日〜週で戻る値で、何か月もの積み重ねは持たない。
  - 好感度の上がり方（`bonds.realize`）は、揺らぎ・機嫌・一日の上限（`gain_cap_*`）だけで、付き合いの長さを見ない。下がり方も同じ。
  - 会わないと冷める（`bonds.cool_down`）: 交流が `cool_after_days`（3 日）ないと好感度・信頼が下がり始める（依存度で速さが変わる）。区切りが一律の日数で、その人のいつもの会い方を見ていない（メタ判定の禁止にも触れる。F34 = S116 の候補にもなる）。付き合っていれば `regard` の「音沙汰がない」の印も。
- 考え方（着手時に「設計」に書く。最小の形: 新しく持つのは「なじみ」と「いつもの会い方」の 2 つだけで、あとは今の値への掛け目）:
  - **なじみ（長い慣れ）**: あなたと過ごした量の積み重ね（一緒にいた時間 `bonds.log_with` の累計。ゆっくり増え、ほとんど戻らない）。新鮮さ（日〜週の慣れ・マンネリ）とは別の時間の長さ。新鮮さは今のまま使う。
  - **デートの中身ごとの飽き（マンネリの本体）**: 行き先（店・場所）と過ごし方（デートでしたこと）ごとに、最近どれだけ繰り返したかの値を持つ（時間で薄れる。F42 = S145 のコマンドの飽きと同じ形で、時間の長さが日〜週）。同じ行き先・同じ過ごし方ほど、そのデートでの反応（照れ・ドキドキ・楽しさ・機嫌の上がり）に掛け目が掛かって平たくなる。初めての行き先・久しぶりの行き先・違う過ごし方・特別な日（記念日・誕生日・季節の行事）は掛け目が戻る。相手が「たまには違う所に行きたい」と言い出す（言うかは飽きの値と性格の連続値で）。好きな場所（相手の好み）は飽きにくい（好きな店には通う）。今の新鮮さ（初めての行き先で戻る）とつなげる。
  - **照れ・ドキドキ**: 上がり方に、なじみで下がる掛け目と、上の中身の飽きの掛け目を掛ける（0 にはしない。底は性格と個人の値で: 内気な人は長く照れる・慣れやすい人は早い。`traitvar`）。新鮮さが高いとき（久しぶり・初めての場所・特別な日・付き合い始め・同居など段階が変わったとき）は戻る（ずっとなじんだままにしない）。
  - **好感度: 上がりだけ鈍く、下がりは鈍くしない（12/16 ユーザーと決めた）**: なじむほど・好感度が高いほど、ふだんの交流での**上がり**を小さくする（デートを重ねても伸びない。好感度を稼ぐためだけのデートが成り立たない）。**下がり**は鈍くしない: 最大からでも、ちょっとしたこと・会わないことで少しずつ削れ、ふだんのデートで戻せる（満たされた状態を保つのに手間がかかる。関係が固まって何をしても動かない、を作らない）。「最大まで行けばそう簡単に下がらない」は、一回で大きく落ちない（一回の下がりの大きさを、高いほど少し抑える）程度にとどめ、積み重なれば下がる。
    - 一案として出した「好感度は貯えで、上がりも下がりも鈍い・小さなことはその場の値にだけ」は採らない（12/16 ユーザー「それだと余計固着する」）。
  - **下がり方は一律にしない**（12/16 ユーザー「一律で下がるわけではないことも留意して」）: 同じ失点でも、性格と個人の値（気にしやすさ・根に持ちやすさ。`traitvar`）、そのときの機嫌・疲れ、思われている度（`regard`。思われていると感じていれば流しやすく、揺らいでいれば重く取る）、何があったか（その人が大事にしていること）、最近のやりとりの良し悪し（良い流れの中なら軽く・悪い流れなら重く）で、下がるかどうかと大きさが変わる。下がらないこともある（くじと連続値。回数のゲートは置かない）。
  - **小さなことが響く**: なじむほど、当たり前に期待すること（返事・約束・気づかい・マナー。`manners`・`regard` の悪い印）を外したときの受け止めを少し重く（期待が当たり前になる）。効く先は機嫌・思われている度と、上の「一律にしない」下がり方での好感度。逆に、当たり前のことをしても上がりは小さい。釣り合いは時間平均で確かめ、「仲が深まるほど損」に振れすぎないようにする（新鮮さの 0.8〜1.2 倍と同じ考え）。
  - **会わないと焦る**: 一律の 3 日をやめ、その人の**いつもの会い方**（最近の会う間隔。`regard` の返信の癖 `habit` と同じく、覚えて少しずつ薄れる）より空いたぶんで、寂しさ・焦り（思われている度 `regard` の下がり）と、冷め始めを決める。よく会う仲ほど、少し空いただけで気にする。たまに会う仲なら、同じ日数でも平気。
- 確かめ: 数える道具（`tools/check_familiar.py` 新規）で、同じ会い方を何か月か続けたときの照れ・ドキドキの反応の大きさ・好感度の伸び・機嫌の時間平均を、会う頻度 × 性格 × 段階ごとに数える。初めの数回と何十回目の差が目に見えること、同じデートの繰り返しと行き先を変えたデートで反応の差が目に見えること（マンネリ防止が効いている）、好感度が最大近くでは一回の失点で大きく落ちないが、積み重なれば下がり、ふだんのデートで戻ること（固まらない）、同じ失点でも性格・機嫌・思われている度で下がり方がばらつくこと、よく会っても損に振れすぎないことを見る。
- セリフ: 慣れたことでの言い方の違い（照れなくなった・自然体）を出すかは設計で決める（出すなら全性格ぶん。決め台詞にせず地の口調で）。
- 遡及: なじみは、今ある一緒にいた記録（15 日ぶん）と、交流した日（`touch_days`）・家に上がった回数などから一度だけ見積もる（長く付き合っている今のキャラが、いきなり初対面の照れ方にならないように）。いつもの会い方も最近の記録から。

### A119 お礼と謝罪のバリエーションを充実させる（お茶を淹れてくれた・急に家を訪ねた など）— 中〜重

- 状態: 未着手・追加 12/16（ユーザー「お茶入れてくれたときのお礼とか、急に家訪ねたときの謝罪とかないのが物足りない。全体的にお礼と謝罪のバリエーションを充実させる」）。まとまり S154（群 5）。
- いま（12/16 に確かめた）:
  - お礼の心当たりは `manners.favor(st, what, t)` で記録し、理由は `msgpick.FAVORS` の 17 種（許してくれた・自撮り・電話に出てくれた・相談・話してくれた・会おうと言ってくれた・約束・約束を変えてくれた・会ってくれた・おごってくれた・お金を貸してくれた・手伝ってくれた・片付けてくれた・看病・ご飯を作ってくれた・お祝い・プレゼント）。
  - 相手からの働きかけ（`defaults/approaches.json` 78 種）でしてくれたこと（お茶 `tea`・コーヒー `coffee`・料理を作ってくれる `cook_for` / `offer_cook`・傘に入れてくれた `umbrella`・心配してくれた `worry_you` など）は、心当たりに記録されない。お礼の理由に出ない。
  - お礼の返事は、何へのお礼かで変わらない（`chat.thanks` 1 つ。お茶でも看病でも同じ返し）。謝罪の返事も、何への謝罪かでは変わらない（許し方の種類 `quick` / `half` / `deeds` … だけ）。
  - 謝る理由は、あなたのせいの悪い理由（`life.add_reason(..., "player", "bad", ...)`。約 60 か所）から選ぶ。相手が気にしていないことは「気にしてない」（`unminded`）。急に家を訪ねた（`appoint` の `visit_now` で上がった / 約束なしに訪ねた `visit`）こと自体は理由に残らないので、謝れない。その場で先に謝る（「急にごめんね」「遅くにごめん」）形も無い。
- 作り（統一して例外を足す: 心当たりの記録は今の `favor` 1 本、謝る理由は今の reasons 1 本に寄せる。新しい道は作らない）:
  - **お礼の心当たりを、定義で付ける**: 働きかけ・行動の定義（`approaches.json`・`actions.json`）に `favor: <種類>` を持たせ、受けたら（お茶を受け取った・傘に入った など）共通の所で `manners.favor` を呼ぶ。種類の表示名は `msgpick.FAVORS` に足す（お茶・飲み物を淹れてくれた / 料理を作ってくれた（今の cook と統一）/ 傘に入れてくれた / 心配してくれた / 家に上げてくれた / 泊めてくれた / 迎えに来てくれた / 待っていてくれた / 起こしてくれた / 写真を撮ってくれた / 話を聞いてくれた など。着手時に働きかけ・行動を全部見て一覧を項目に書く）。
  - **その場でお礼を言う**: 相手がしてくれた働きかけへの返し（受け取る・断る など）に「お礼を言う」を足す（意図の形のボタン。同じ意味は同じボタン）。今の `manners.thanks` を通す（あとから言うお礼と同じ判定）。
  - **謝る理由を足す**: 今は理由に残らない「相手に手間や迷惑をかけたこと」を、`add_reason` の軽い理由として残す（急に家を訪ねた・遅い時間に訪ねた・長居した・寝ているところを起こした・待たせた・予定を急に頼んだ・借りた物を返していない など。着手時に洗い出す）。重さは連続値（その人の性格・そのときの忙しさ・慣れ `home_fam`・時間帯）で、気にしない人には軽く・残らないことも（気にしていなければ今の `unminded`）。
  - **その場で先に謝る**: 訪ねたとき・遅れて着いたとき・頼みごとをするときに、「急にごめんね」を添えられる（行動に添える一言として選べる）。添えれば、上の理由がそもそも軽く残る・残らない（先に言う方が後で謝るより効く。ただし毎回言えば薄れる: F42 の飽きと同じ形）。
  - **返事を中身で変える**: お礼・謝罪の返事のセリフを、何へのお礼・謝罪か（種類の大まかなまとまり: 気づかい / 手間 / お金 / 時間 / 迷惑）で分ける。全性格ぶん（別コミット）。決め台詞にせず地の口調で（`kurashi` のキャラ付けの決まり）。
- セリフ: 多い（お礼・謝罪の返事 × まとまり × 性格。その場のお礼の返し）。セリフのサンプルは本文に引用する。
- テスト: お茶を受け取ったらお礼の理由に「お茶を淹れてくれた」が出て、お礼が効く / その場でお礼を言えば、あとで同じことにお礼すると「もう聞いた」/ 急に訪ねたことを謝れる・気にしない人には「気にしてない」/ 「急にごめんね」を添えると理由が軽い / 何へのお礼かで返事のキーが変わる。`test_manners`・`test_msgpick`・`test_memquiz`。新しい選択肢の欄があれば `test_focus_keep`。
- 遡及: 無し（これからの出来事だけ。過去のお茶などは心当たりに足さない）。

### A117 「今何してるの？」に、正直に答える / 嘘をつく（嫌いな人・恋敵と会っているなら響く）— 中

- 状態: 未着手・追加 12/16（ユーザー「まず正直に答える、嘘をつくに分ける。意義としてはそのキャラクターにとって嫌いなキャラクターや恋敵と会っているなら機嫌や好感度にデバフがかかるようにし、嘘をつくで避ける。ただバレたときが怖い」）。まとまり S149（群 5）。
- いま（12/16）:
  - メッセージの「いま何してます？」（`presence` の「話そう」が問いかけ）への「答える」（`react` の `re_answer`）は一律で、合い方（`ASK_FIT`）とノリにしか効かない。誰といるか・何をしているかを見ない。
  - 電話の「誰かいるの？」（`phonetalk._company` → `_who_answer`）は、すでに正直に言う / ごまかすに分かれている。正直なら `rivalview.honest`（伝えてあった扱い）と、恋敵なら `bonds.notice`（k 0.6）。ごまかすと見抜かれるくじ（詮索・近い仲・家で上がる）で、見抜かれたら機嫌と信頼が下がる。
  - どちらも、相手が**嫌っている**人（`relation(cid, other)` の好意が低い）と会っていることは重さに入らない。嫉妬の線（`rival_w`）だけ。
- 作り（統一して例外を足す: 電話の `_who_answer` を、メッセージの「答える」と電話の両方が通る 1 本の判定にする。新しい道は作らない）:
  - メッセージの「答える」を「正直に答える」「嘘をつく」の 2 つに分ける（意図の形のボタン。電話の「正直に言う / ごまかす」と同じ名前にそろえる）。ボタンは誰といるかにかかわらずいつも 2 つ出す（出る・出ないで中身が漏れないように）。
  - **下げる値の吟味（12/16 ユーザー「下げるべきはその 2 つか、一律で下げるべきかも吟味」）**: 「機嫌と好意」を一律に下げない。値ごとの意味で分ける:
    - 機嫌: 聞いて嫌な気持ちになる、その場の感情。正直に答えたときに動くのはこれが中心。
    - あなたへの好意: 正直に言われただけでは動かさない。付き合っていて・恋敵と・中身が重い（家・泊まり）ときだけ、その重さの連続値で少し。
    - 信頼: **正直さ**と**会っていたという事実**を分ける（12/16 ユーザー「例えば信頼も影響するかもしれない」）。正直さそのものでは下げない（中身が軽ければ「ちゃんと言ってくれる」で少し上がってもよい。性格の値で）。事実の分は正直でも下がりうる: 付き合っていて・恋敵と・中身が重い（家・泊まり）ほど「ほかに気があるのでは」と揺らぐ（連続値）。嫌いな人と会っていたなら信頼は小さく（「あんな人と付き合うんだ」と見る目が下がる性格もある。traits で）。信頼の動きは「事実の分の下がり − 正直さの分の戻り」。嘘が見つかったときは、これに嘘をつかれた分が大きく重なる。
    - 寂しさ・不安（`loneliness`）と、思われている度（`regard` の `sign`）: 恋敵と会っていると知ったときの「後回しにされている」は、好意よりこちら。
    - 会っている人への好意（`relation(cid, other)`）: 嫌いな人と会っていると聞いたら、あなたへではなく、その人への気持ちがさらに下がる。
  - **一律にしない軸**（どれも連続値。ゲートは置かない）: 会っている人への感じ方（嫌いの度合い = その人への好意の低さ / 恋敵の重さ `rival_w`。好きな人・ふつうの人なら何も起きない）、中身の段と長さ（A115 と同じ式）、あなたとの段階（付き合っていなければ責める筋合いがないので、機嫌と寂しさだけ軽く。今の A82 の考え）、性格の値（嫉妬・詮索。`traitvar` の個人差）、いまの機嫌（悪いと重く取る）、前もって伝えてあったか（`told_plan` に同じ中身があれば、新しく知ることが無いので何も起きない）、同じ人の 2 回目以降か（今の `again` と同じく軽く）。
  - **正直に答える**: いま会っている人・していることを伝えたことになる（`rivalview.honest`。あとで気づかれたときの重さは「伝えてあった」の軽さ）。その場の受け止めは上の吟味のとおり: 嫌いな人なら機嫌とその人への好意、恋敵なら機嫌・寂しさ・思われている度（付き合っていて中身が重ければ好意と信頼も、事実の分だけ）。正直さの分の戻りを信頼に差し引く。一人なら何も起きない。
  - **今の嫉妬の直し（同じ作業で）**: `bonds.notice` は、付き合っていれば信頼を `trust −6 × k` で下げ、伝えてあった（`judge` の told 0.5）ときは k を半分にするだけで、正直さと事実が混ざっている。これを上の吟味の形（事実の分の下がり − 正直さの分の戻り）に分ける（「X と会ってくるね」の `rivalview.tell` の受け止めも同じ形か確かめる）。`tools/check_jealousy.py` の伝える / 伝えないの差が、伝えた側に少し有利になる向きに動くのを数えて確かめる。
  - **嘘をつく**: その場は何も起きない（一人で・家で、などと答えたことにする）。代わりに嘘の記録を残し、あとで気づかれたら重い: 見抜かれるくじは電話と同じ式（その場の不自然さ。メッセージは声が無いぶん低め）と、あとからの気づき（今の `seen_rate`・出先で見かける・来客の跡）。気づかれたら、信頼を中心に下げる（嘘をつかれたこと自体。会っていた人が誰でも）。そのうえで、隠していた中身の分を正直のときと同じ値に、嘘の掛け目（`judge` の 2.0）で重ねる（嫌いな人なら機嫌とその人への好意、恋敵なら機嫌・寂しさ・思われている度・好意）。**何も隠すことがないのに嘘をついても**、気づかれれば信頼が少し下がる（嘘は嘘）。
  - 嘘が得にならない釣り合い: 嘘の見込みの損（気づかれる見込み × 重さ）が、正直に答えた分の下がりと同じくらいか少し重くなるよう合わせる（`tools/check_jealousy.py` で、正直 / 嘘を長く続けた機嫌・信頼の時間平均を数えて決める）。
- セリフ: メッセージの返し（正直に聞いて嫉妬 / 嫌そう / 気にしない、嘘を見抜いた）を全性格ぶん（別コミット）。電話は今の文を使い、嫌いな人の分だけ足す。
- テスト: 同じ場面で、正直なら嫌いな人・恋敵のときだけ下がる / 正直なら信頼の下がりは事実の分だけ（恋敵 × 重い中身で下がり、軽い中身なら動かないか少し上がる）/ 嫌いな人なら下がるのは機嫌とその人への好意で、あなたへの好意は動かない / 付き合っていなければ軽い / 前もって同じ中身を伝えてあれば何も起きない / 嘘ならその場は下がらない / 嘘が気づかれたら信頼が下がり、正直より重い / 一人で嘘をついて気づかれたら信頼だけ少し下がる / メッセージと電話が同じ判定を通る / 伝えてあった嫉妬の信頼の下がりが、隠していたときより小さく、事実の重さに沿う（今の `notice` の直し）。`test_phone_talk`・`test_msgreply`・`test_bonds`。
- 遡及: 無し。

### 保留
| 状態 | 追加 | 重さ | 内容 |
|---|---|---|---|
| 保留 | 〜11/02 | 中 | 優位性を、献身度・依存度から決まる値として持つ（必要になったら） |
| 保留（優先度低） | 〜11/02 | 中 | 高慢さを性格の数値にする（令嬢以外ではあまり差が出ないため） |
