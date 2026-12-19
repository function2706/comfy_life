# テストの一覧

`tools/test_*.py` の 304 本。各ファイルの冒頭の説明の最初の段落を載せている（160 字を超える所は「…」で切った。詳しくはファイルの冒頭）。
この表は `python tools/make_test_index.py` で作り直す（手で直さない。テストを足したら作り直してコミットに入れる）。
流し方は [WORKFLOW.md](WORKFLOW.md) 4 章（選んで流す）・9 章（全テスト）。

## 全テストの組

全テストは `python -u tools/run_all.py --log <一時フォルダ> > <ログ>` で流す。並列 3 で、A → B → C → D の順に流れる。

| 組 | 中身 |
|---|---|
| A | ふつうのテストの半分。名前の順に並べ、重いもの（`run_all.py` の `HEAVY`）を先頭に寄せてから 1 本おきに A と B へ振る（重いものが両方に散る） |
| B | ふつうのテストの残りの半分。ブラウザで欄を確かめる `test_focus_keep` はここの先頭 |
| C | `test_state_keep`（状態を重ねても、続いていた状態が消えないか）を 6 状態ずつ `=名前,…` で分けて |
| D | `test_state_matrix`（どの状態でも、画面で押せるもの = 本当にできるもの か）を 6 状態ずつ分けて |

`test_comfy_output` `test_reuse_dress` `test_swap_after_gen` `test_promptedit` は、`run_all.py` が `tools/mock_comfy.py` を立てて `--comfy-port` を付ける。
1 本ごとの打ち切りは 1500 秒（C・D は 1 件 2400 秒）。出力は 1 本ごと `[ok …]` / `[NG …]`、5 分ごと `~~ 経過`、組の終わり `== 組 A 終わり`。

## 重さ

秒数は全テスト（並列 3）で測った時間（`tools/test_times.json`。`run_all.py` が終わるたびに書き足す）。単独で流すと、たいていこれより速い。
軽 = 60 秒未満・中 = 60〜300 秒・重 = 300 秒以上・? = まだ測っていない。服選び（`wardrobe`）が重い日は、食事・服のテストが数倍に延びる（WORKFLOW 4 章 2.6）。
いまの内訳: 軽 219 本・中 40 本・重 6 本・? 39 本。

分けて流すものの内訳: test_state_keep#1 636 秒・test_state_keep#2 361 秒・test_state_keep#3 607 秒・test_state_keep#4 570 秒・test_state_keep#5 633 秒・test_state_keep#6 276 秒。

## 一覧

| テスト | 組 | 重さ | 時間 | 確かめること |
|---|---|---|---|---|
| [test_2048](../tools/test_2048.py) | A | 軽 | 5 秒 | 内職の 2048 と, 内職の一時停止 (離席用) の確認 (一時データ). |
| [test_ac_dispute](../tools/test_ac_dispute.py) | B | 中 | 152 秒 | 同居のエアコン争い (S58. core/aircon.py・core/season.py の pref_room / ac_fuss / ac_best). |
| [test_activity](../tools/test_activity.py) | A | 軽 | 5 秒 | 「いつ・どこで・何を・誰と」の読み出し (core/activity.py. A24) の確認 (一時データ, 画像生成なし). |
| [test_add_character](../tools/test_add_character.py) | B | 軽 | 20 秒 | 既存ワールドに, 設定からキャラを追加したときの「現れるか・間柄」の確認 (一時データ, 画像生成なし). |
| [test_aim](../tools/test_aim.py) | A | 中 | 141 秒 | いられる時間のつもり (A71・S76. core/aim.py). - 画面: 来ている・相手の家・お出かけ・お泊りの期限は override_until に出ない (映画など過ごし方の残りは出る). お泊りの朝の時刻も出ない - 決め方: 一律ではない. 疲れていると短め・次の予定 (寝る・出かける) の前で止まる… |
| [test_aircon](../tools/test_aircon.py) | B | 軽 | 3 秒 | 冷暖房と光熱費 (S39. core/season.py の room / ac_yen・core/home.py の使い方と電気代・core/life.py の tick_world). |
| [test_ambience](../tools/test_ambience.py) | A | 中 | 109 秒 | 部屋の設定: 音楽・お香 / アロマ (S61. core/ambience.py). 冷暖房の反応は同じ土台 (tools/test_ac_dispute.py・test_aircon.py). |
| [test_anniv](../tools/test_anniv.py) | B | 軽 | 3 秒 | 誕生日と記念日 (core/anniv.py): 誕生日の決まり方・聞く (険悪なら教えない)・記念日 (年・月)・期待・その日の受け止め・ 遅れたおめでとう・メッセージで・相手から言ってくる・あなたの誕生日・カレンダーのメモ・予約・以前のセーブ. |
| [test_ap_reply_delay](../tools/test_ap_reply_delay.py) | A | 軽 | 54 秒 | 向こうからのメッセージへの返事に, 相手が返してくるまでの時間差 (1.6.0). 以前は, 返事を選んだ瞬間に相手の返しが届いていた (時間を置いて返しても, すぐ). - 返事を出した時点では, 相手の返しはまだ来ない (返事待ち. 既読も届いたとき) - 届く時刻が来れば届く (受け取り方と返しは, そのとき決ま… |
| [test_api_errors](../tools/test_api_errors.py) | B | 軽 | 7 秒 | API のお断りとログの確認 (一時データ). - 利用者へのお断り (ValueError: 休憩中 など) は 400 で返し, ログはトレースバックなしの 1 行 - 想定外の例外はトレースバックをログに残す. 見つからないものは 404 - 内職を始められないときは, 画面に先に理由が出る (state_vie… |
| [test_apology_scope](../tools/test_apology_scope.py) | A | 軽 | 3 秒 | 謝って消えるのは あなたのせいの理由だけ / 相談で和らぐのは出来事の理由だけ (一時データディレクトリ, 画像生成なし). |
| [test_appoint](../tools/test_appoint.py) | B | 軽 | 52 秒 | 約束 (アポ) の確認 (一時データ, 画像生成なし). - 同居していない相手とは, 約束してから会う (約束なしのお出かけ・訪問・招待はできない) - こちらから: 日時・行き先・何をするか. 返事は時間差. 相手の予定・仲・機嫌しだいで断られる - 相手から誘われる (仲が浅いうちは誘わない). 受ける / 断る… |
| [test_appoint_change](../tools/test_appoint_change.py) | A | 重 | 383 秒 | 決まった約束を, こちらから変える・取りやめる (1.6.0. core/appoint.py の change / cancel / change_reply). - 変えたいと伝えると, 返事は時間差. 返事が来るまでは, もとの約束のまま - 応じるか・受け取り方は, 相手のその時間の予定・伝えた時期 (直前ほど… |
| [test_appoint_late](../tools/test_appoint_late.py) | B | 軽 | 31 秒 | 約束に遅れると伝える (メッセージ・電話の「遅れる」. core/appoint.py の tell_late / late_reply / grace / _late_cost). - 伝えられるのは, まだ着いていない決まった約束 (3 時間前〜待ってくれる時刻まで) があるときだけ. 画面の送る欄・電話の話にもそ… |
| [test_appoint_sway](../tools/test_appoint_sway.py) | A | 軽 | 43 秒 | 約束の相手のブレ (A41・S34. core/appoint.py・core/parting.py・core/ring.py の tell). - 一月分の試算: ふつうの性格で, 遅刻・早く着く・変えたい・直前の取りやめ・切り上げの起きやすさが目安に収まる. 続けて起こしにくい - 遅れる連絡は理由で時期と文が変わ… |
| [test_appoint_thanks](../tools/test_appoint_thanks.py) | B | 軽 | 2 秒 | 応じて決まった約束へのお礼 (1.6.0). 相手が出し返した日時・相手からの誘いに, あなたが応じて約束が決まったとき, お礼の心当たりを記録していなかった (直後に「約束してくれた」とお礼を言うと「え、何がだ？」と返っていた. 11/08 の報告). - 応じて決まった約束: 「約束してくれた」が効く - 相手から… |
| [test_appoint_where](../tools/test_appoint_where.py) | A | 軽 | 33 秒 | 相手が約束に遅れる: 自分から連絡してくる / 「今どこ？」(core/appoint.py の _her_late_tell / where_target / where_reply). - 相手が 10 分以上遅れるとき, 本来出る時刻のころに「◯分くらい遅れそう」と連絡してくるかを一度だけ決める (時間にきっちり… |
| [test_approach_accept](../tools/test_approach_accept.py) | B | 軽 | 2 秒 | F19: 相手から誘ったことに「いいよ」と応じたら, 断られない (一時データ). 働きかけ (approaches.json) の accept.action をすべて回し, その行動の断る反応 (override. taken を除く) の条件を 成り立たせても, 応じたときには選ばれないこと (ふつうに選ぶときは… |
| [test_appt_meet_place](../tools/test_appt_meet_place.py) | A | 軽 | 4 秒 | 約束の場所で会ったお出かけ (1.5.0 の直し): - 会ったら二人ともその場所にいる: 家からの移動は入らない (移動中にならない・余計な運賃を払わない). 手をつなぐ・移動のコマンドもすぐできる (一時データ) |
| [test_ask_single_lover](../tools/test_ask_single_lover.py) | B | ? |  | F43: あなたと付き合っている相手には「恋人がいるか聞く」(ask_single) を出さない (一時データ). |
| [test_askhelp](../tools/test_askhelp.py) | A | 軽 | 4 秒 | あなたから手伝いを頼む (core/askhelp.py): 約束の欄の「あなたの家」に出る・頼む・返事 (受ける / 予定があれば別の日時か断り)・ 当日来てくれる・始める・最中の様子・時間が来て終わる・出方 (お金を求める → 払う / 断る, 今度おごって → 貸し, 何も求めない)・ お礼を渡す・貸しの催促とう… |
| [test_asktalk](../tools/test_asktalk.py) | B | 軽 | 17 秒 | S84 (A80): 電話で振る・会話で聞く (仕事・好きなもの・家族・暮らし向き)・聞きすぎ / 踏み込みすぎ・お金の貸し借り (両方向) (一時データ). |
| [test_attach](../tools/test_attach.py) | A | 軽 | 3 秒 | 献身度・依存度 (core/attach.py): 初めの値・動き方 (上限・帳簿・共依存)・今ある仕組みへの効き. |
| [test_attach2](../tools/test_attach2.py) | B | 軽 | 9 秒 | 献身度・依存度の新しい振る舞い (第 2 段階): 引き止め・束縛・「今どこ？」・離れたくない・距離を置く/気づかう・ 予定をずらして合わせる・自分の都合で日を動かす・しょっちゅうのおねだり. |
| [test_backgammon](../tools/test_backgammon.py) | A | ? |  | バックギャモンの決まりの芯 (core/backgammon.py) の確認. |
| [test_backup](../tools/test_backup.py) | B | 軽 | 6 秒 | データ移行の前の自動バックアップの確認 (一時データ, 画像生成なし). - まっさらな data/ や, 移行の済んだ data/ では写さない - 旧形式 (data 直下にキャラ・状態・ログ) を最初のワールドへ移す前に, data_backup/<日時>/ へ移行前の形のまま写す (画像フォルダは除き, 画像の… |
| [test_bag](../tools/test_bag.py) | A | 軽 | 4 秒 | 持ち物の家とカバン (A59 段 1. core/items.py): 家では家・カバン・外で買った物の全部, 外ではカバンと外で買った物だけ. 外で使うと買った物 → カバンの順に減る・外で買うと袋に入り家に着いたら片付く (一度だけ)・カバンの上限は家で詰めるときだけ・ カバンの出し入れは家だけ・閉じていた間の家で… |
| [test_bind](../tools/test_bind.py) | B | 軽 | 35 秒 | 嫉妬の作り直し 段 3 (A77. core/bind.py): 交友の予定を前もって言う・「行かないでほしい」/「楽しんできて」・縛りの記録と反応 (一時データ, 画像生成なし. 数秒). |
| [test_bonds](../tools/test_bonds.py) | A | 軽 | 26 秒 | あなたと各キャラの間柄 (連絡先 → 家に行ける → 同居), 外で会う・遊びに行く, 自撮り, 嫉妬の確認 (一時データ, 画像生成なし). |
| [test_branches](../tools/test_branches.py) | B | 軽 | 13 秒 | 同じ種類の店を複数 (残件 A10) の確認 (一時データ, 画像生成なし). - 1 店目は種類の id のまま, 2 店目以降は "<種類>:<番号>". 名前・営業時間・位置の決まり・値段・置いていない品・人の多さが店ごと - 種類で引く表 (品ぞろえ・メニュー・話題・業種・買い物の長さ・好きな所・勤め先の絵)… |
| [test_bring_back](../tools/test_bring_back.py) | A | 軽 | 5 秒 | 出先に置いてある自転車・車で帰る (geo._best の carry) と, 帰る行き方を選ぶ (come_back の how) (一時データ). |
| [test_busy](../tools/test_busy.py) | B | 軽 | 3 秒 | 同時にできないことの確認 (一時データ, 画像生成なし). - 一人の時間 (休む・家事・研鑽) の途中: 内職・ほかの一人の行動・誰かとすること・ミニゲームは始められない (休んでいる途中の自炊はよい) - 内職の途中: 一人の行動・誰かとすること・ミニゲーム・自炊は始められない - ミニゲームの途中: 内職・一人の… |
| [test_calendar](../tools/test_calendar.py) | A | 軽 | 6 秒 | スマホのカレンダー (core/calview.py): 約束 (全員分・状態つき)・頼まれごと (決まったもの / すり合わせ中 / 水やりの期間)・ 自分の予定・知っている相手の予定 (知らないものは出さない. 食い違えば「もう違うかも」)・以前のセーブの記録・/api/calendar (一時データ, 画像生成な… |
| [test_call_company](../tools/test_call_company.py) | B | 重 | 314 秒 | 誰かといるときの通話 (A23 段 3. core/phonetalk.py・core/ring.py・manners の who_with): あなたのそばの人 (一緒にいる形 4 × かける / 出る) と「誰かいるの？」, 正直に言う / ごまかす × 見抜かれる, そばの人の反応, 相手の側の気配 (根拠の有無… |
| [test_call_time](../tools/test_call_time.py) | A | 中 | 130 秒 | 電話の対話 (A23 段 1. core/phonetalk.py): 話している間, 切れ目ごとに返して電話が続く. 時計は実時間 (一時データ). |
| [test_cards](../tools/test_cards.py) | B | 軽 | 31 秒 | 花札・トランプゲームの確認 (一時データディレクトリで実行, 画像生成なし). |
| [test_care](../tools/test_care.py) | A | 軽 | 3 秒 | 相手の風邪と看病 (core/care.py): かかりやすさ (季節・体の弱さ)・かかっている間は家で寝ている・看病に呼ぶか (具合・仲・性格)・ 頼まれた品・来てくれた・品を渡す・看病する (治りが早まる)・断る (あなたの様子しだい)・呼ばなかったら治ったあとに理由が残る (一時データ, 画像生成なし). |
| [test_care_thanks](../tools/test_care_thanks.py) | B | ? |  | 離れて届く気づかい (寒さ・暑さ: msg_cold / msg_hot. favor のある apart の働きかけ) へのお礼 (12/19 ユーザー「寒さを労ってくれたことに関する感謝ができない」). 届いた時点でお礼の心当たり (manners.favor) に入り, 返事の前でもお礼が届く. 返事をしても心当… |
| [test_carry](../tools/test_carry.py) | A | 軽 | 8 秒 | 持ち出した服と外での着脱 (A59 段 2. engine の _carry / wear_view / _wear): 外にいる間は着てきた服と外で手に入れた服だけ. アウター・帽子・アクセサリーは頼めば脱ぐ / 着る (寒い・暑い・気分で断ることも)・脱いだ物はまた着られる・外で買ってあげた服を着る・ 店の中で暑け… |
| [test_caution_dir](../tools/test_caution_dir.py) | B | ? |  | caution の向きをそろえた (F35 = S120. 12/18 ユーザー「+ が大胆に揃えて、お金まわりは別の軸で」). 一時データ. - caution は「心の開きやすさ・大胆さ」で + が大胆: 誘いを断るとき別の日を返す (appoint.counter_chance)・誘いへの返事 (appoint.… |
| [test_charmake](../tools/test_charmake.py) | A | 軽 | 3 秒 | キャラメイキング (core/charmake.py): 質問は決める値ごとに 1 つ (聞き方はくじ・順番も混ぜる). 答えでスキル (鈍りの目安も)・貯金・ 運動・免許が決まる. 答えなかった項目はそのまま. 知らない質問・番号は弾く (一時データ). |
| [test_chat](../tools/test_chat.py) | B | 軽 | 23 秒 | メッセージアプリの確認: 種類 × 状況で変わる返信 (時間差・既読・来ないことも), トーク (自分は要約・相手は本文・時刻), 未読の数, 電話や相手からのメッセージも同じトークに, 「会おう」から会う約束 (一時データ, 画像生成なし). |
| [test_chat_photo](../tools/test_chat_photo.py) | A | 軽 | 4 秒 | 画像の見せ方 (S2): トークの自撮りのサムネイル (A18. core/chat.py の with_photos) と, ギャラリーの人ごとの絞り込み (A19). |
| [test_cheat_view](../tools/test_cheat_view.py) | B | 軽 | 2 秒 | 詳しい状態 (チート, engine.cheat_view) の確認 (一時データ, 画像生成なし). - 離れていても見える. 判定に使う値 (値と向かう先・会ってもらえるか・連絡の重みと線・電話に出る見込み・愛着・性格) がそろっている (以前は tools/test_settle.py の終わりにあった. 連絡し… |
| [test_chess](../tools/test_chess.py) | A | ? |  | チェスの決まりの芯 (core/chess.py) の確認. |
| [test_chores](../tools/test_chores.py) | B | 軽 | 23 秒 | 家事 (core/home.py の選べる家事・天気・ゴミの日) と, 同居相手との分担 (core/chores.py): 分担を話す・相手の担当・ さぼりへの出方 (見逃す・お願い・たしなめる・冗談)・あなたの担当がたまったとき・帳簿・カレンダー. |
| [test_circle](../tools/test_circle.py) | A | 軽 | 17 秒 | 相手の交友関係 (core/circle.py. A34 段 1: 人と予定). |
| [test_circle_known](../tools/test_circle_known.py) | B | 中 | 70 秒 | 相手の交友関係 段 2 (core/circle.py: あなたに知られる経路). |
| [test_circle_romance](../tools/test_circle_romance.py) | A | 軽 | 39 秒 | 相手の交友関係 段 4 (core/circle.py: 恋愛). |
| [test_circle_trouble](../tools/test_circle_trouble.py) | B | 中 | 119 秒 | 相手の交友関係 段 3 (core/circle.py: 負の出来事と人の移り). |
| [test_clean](../tools/test_clean.py) | B | 軽 | 13 秒 | 清潔さ (S67 = A62. core/clean.py・core/body.py の clean・core/care.py の sick_scene). |
| [test_closed_away](../tools/test_closed_away.py) | A | 軽 | 3 秒 | 出先で画面を閉じたとき (offline.simulate の start): 家に寄らずに, その場所から行動パターン・予定の次の場所へ向かう (すぐ始まるなら). 次が家でのことなら家へ帰る. 向かう途中で閉じたら, 着いてふだんどおりの長さを過ごしてから (outdoor.check_gap) (一時データ). |
| [test_clothes_shops](../tools/test_clothes_shops.py) | B | 軽 | 3 秒 | 服屋の多様化の確認 (一時データ, 画像生成なし). - 服屋 5 種 (ブティック・古着屋・スポーツ用品店・衣装の店・呉服屋) が行き先・営業時間・位置・買い物の時間・話題にそろっている - 既定の服の「売っている店」は実在する行き先だけ. 値段のある服は, どれも一人の外出で行ける店のどこかで買える (画面で選べる… |
| [test_come_now](../tools/test_come_now.py) | A | ? |  | スマホで「今からうちに来ない？」(A25 の逆向き. 一時データ, 画像生成なし). - 聞けるのは家に行ける仲の, 離れている相手だけ (連絡先・同居・そばにいる・返事待ち・近くに約束があると, 理由つきで押せない). トークの「今からうちに来ない？」の押せる / 押せないは, 本当に聞ける / 聞けないと同じ -… |
| [test_comfy_output](../tools/test_comfy_output.py) | B | 軽 | 5 秒 | ComfyUI の output フォルダを汚さないことの確認. |
| [test_company](../tools/test_company.py) | A | 軽 | 8 秒 | 「あなた」中心の作りの確認 (一時データ, 画像生成なし). - いまそばにいる人 (company): 同居相手は, あなたも相手も家にいるときだけ. 外出中・仕事中は離れていて, 連絡はスマホ (時間差) - 来客中は, 家にいる同居相手と二人がそばにいる. 寂しさが紛れるのは二人きりのときだけ - 「誰かと」の相… |
| [test_confess](../tools/test_confess.py) | B | ? |  | 言わずにほかのキャラと会ったことを, あとから打ち明ける (A116. core/rivalview.py の confess・judge・k_after・untold_day). |
| [test_contacts](../tools/test_contacts.py) | A | 軽 | 3 秒 | 連絡しすぎの判定 (core/bonds.py の contact_weight / tolerance / _contacts): 挨拶・スタンプは軽く, 電話は重め. 会話の返事は数えず, 返事がないのに 2 通重ねたあとは重め. 相手からよく来る相手・好かれていると多めでも平気, 嫌われていると敏感. 仕事中でも… |
| [test_cook_guest](../tools/test_cook_guest.py) | B | ? |  | 招いた相手がいるときの料理 (一時データ, 画像生成なし). 以前は, 料理を始めると誰かとすることが全部止まり, 相手からの話しかけも作業中と同じく 1/4 に減り, 応じると料理が途中でやめた扱いになっていた. |
| [test_cook_time](../tools/test_cook_time.py) | A | 軽 | 17 秒 | 料理に時間がかかる (S74 = A69) の確認 (一時データ, 画像生成なし). - 献立ごとの所要時間: 腕前・作り慣れで短く, 初めてはのびる, 二人ぶんは少しのびる - 自炊: 始めると料理中 (食材はそのとき取り出す) → 作る分がたつと出来上がって食べる (食べた時刻は出来上がり). 料理の枠はそこで終わ… |
| [test_cookby](../tools/test_cookby.py) | B | 中 | 173 秒 | ご飯を作ってもらう (S72 = A54 段 2. core/cookby.py) の確認 (一時データ, 画像生成なし). - 腕前: キャラ・性格から毎回同じ. キャラごとに散らばる (世話焼きほど高めだが, 低い世話焼きもいる). 作るたびに少し伸びる (頭打ち) - 頼む: 作れる所 (同居の家・来ている・相手… |
| [test_daifugo](../tools/test_daifugo.py) | B | 中 | 64 秒 | 大富豪 (S25 / A30. core/daifugo.py・core/games.py の卓). |
| [test_date_approach](../tools/test_date_approach.py) | A | 軽 | 35 秒 | そばで話しかけられたときの返し方と, デート中の働きかけ (1.6.0). - 家で過ごしているときのもの (お茶・ごはん・ゲーム・かまって・眠そう など) は, お出かけ中には出ない - デート中は, あれ見て・楽しいね・寒い/暑い・休憩・お腹すいた・次あそこ・そろそろ帰ろう・写真・手をつなぐ が出る. デート中は話… |
| [test_dawn](../tools/test_dawn.py) | B | 軽 | 2 秒 | 夜中・早朝の連絡の確認 (一時データ, 画像生成なし). - 予定に睡眠が一つも無いキャラは, 1:00〜7:00 は寝ていることにする (一日中起きていることにしない) - 離れている相手からのメッセージは, 起きていても夜中・早朝にはまず来ない (presence.hour_factor) - 画面を閉じていた間に… |
| [test_debt](../tools/test_debt.py) | A | 軽 | 13 秒 | 借金のあいだの暮らしの確認 (一時データ, 画像生成なし). - 借金のあいだ (借金か, 誰かに借りたお金が残っている) は, 必需品 (食材・洗剤) しか買わない. 衝動買いもしない - 借金には月はじめに少し利息がつく (知り合いに借りた分にはつかない) - お金があるときに返せる. 借りた相手に返すと, 信頼が… |
| [test_debug_dump](../tools/test_debug_dump.py) | B | 軽 | 10 秒 | 判断の記録 (core/trace.py) と, 不具合を報告するときの書き出し (core/debugdump.py・tools/debug_decode.py). |
| [test_definitions](../tools/test_definitions.py) | A | 軽 | 7 秒 | キャラクターの定義は全体で 1 つ, 各ワールドにはその個体 (顔ぶれ・状態・ログ・間柄・関係) の確認. 以前の形式 (ワールドごとの characters/, registry/characters/) からの移行, 定義の編集が全ワールドに反映されること, 削除はどこにも現れていない定義だけ, このワールドに出す… |
| [test_deliver_once](../tools/test_deliver_once.py) | B | 軽 | 4 秒 | 「今いい？」の返事は 1 つだけ (「いいわ。かけてきなさい」のあとに「用事があるので, またあとで」と続いた件): 返事のあと, ノリが下がりきっても切り上げのひとことを付けない. あわせて, 画面の更新とトーク画面の見直しが同時に来ても 同じ返事待ちを二度届けない (engine.deliver_due のロック)… |
| [test_deliver_together](../tools/test_deliver_together.py) | A | 軽 | 4 秒 | F13: 目の前にいる相手からは, スマホで返事が来ない (一時データ). デート中・家に来ている間に返事の期限が来ても届かず, 既読も付かない. 別れたら届く. 一日を越えたら消える. 別の相手からの返事は, デート中でも届く. 手伝いのお礼の催促も, 目の前にいる間は送ってこない. |
| [test_dine](../tools/test_dine.py) | B | 軽 | 5 秒 | 店での飲食 (S75 = A70) の確認 (一時データ, 画像生成なし). - 一人の外食: 店に入る → (混んでいれば待つ) → 注文 → 出てくるまで → 食べる → 会計. 入った瞬間には食べていない・払っていない - 途中で出る: 注文前は払わない / 料理を待っている間は払って食べていない / 食べている… |
| [test_dine_talk](../tools/test_dine_talk.py) | A | ? |  | F45: 外食で料理が来る前の「料理の話をする」が, 食べている場面 (meal=out) にならない (一時データ, 画像生成なし). |
| [test_doubt](../tools/test_doubt.py) | A | 中 | 84 秒 | ダウト (二人で嘘を見抜き合う) の確認: 勝ち負け・引き取り・表情の出方 (性格のポーカーフェイス)・見抜き方 (機嫌・眠気) と, ババ抜きの表情もポーカーフェイスに合わせること (一時データディレクトリ, 画像生成なし). |
| [test_dress_groups](../tools/test_dress_groups.py) | B | 軽 | 16 秒 | 一式の分け方 (S62. core/wardrobe.py): ドレス類 (dress)・コスプレ (costume)・一式 (空) の区別, 以前の一覧の補い, ドレス類の pos の小物外し・コスプレの本体と装飾 (以前の既定のままの服だけ書き換える. 自分で変えたものは触らない), 組み合わせの枠 set に重ね… |
| [test_dress_temp](../tools/test_dress_temp.py) | A | ? |  | 服装を季節・気温に合わせ, 服を買い揃える (F37・S137. core/season.py の部位ごとの防寒と core/wardrobe.py). |
| [test_earn](../tools/test_earn.py) | B | 軽 | 27 秒 | 稼ぎ方 (本業の昇給・賞与, アルバイト) の確認 (一時データ, 画像生成なし). - 本業: 月の勤務で時給が見直される (よく働けば上がることがある / 休みが多いと下がる). 6・12 月の 10 日に賞与 (勤務が少なければ出ない) - アルバイト: 応募 (面接に落ちることも), シフトの時間にだけ行ける,… |
| [test_earn2](../tools/test_earn2.py) | A | 軽 | 52 秒 | 稼ぎ方その 2 (副業・頼まれごと・文章のスキル) の確認 (一時データ, 画像生成なし). - 副業: スキルが届くと依頼が来はじめる (運と評判しだい. スキルと評判が高いほど来やすい). 取りかかって戻ると, 時間と出来ばえで報酬と評判が決まる (途中でやめると減る・すぐやめると取り消し) - 文章のスキル: 9… |
| [test_earn3](../tools/test_earn3.py) | B | 軽 | 4 秒 | 稼ぎ方その 3 (フリマ・宝くじ) の確認 (一時データ, 画像生成なし). - フリマ: 持ち物を出品 (食べ物・消耗品は出せない). 相場より安いほど早く売れる, 季節でも変わる (マフラーは冬). 売れたら手数料と送料を引いて入る. 30 日で売れなければ手元に戻る. 取り下げもできる - 宝くじ: 売り場のある… |
| [test_encounters](../tools/test_encounters.py) | A | 軽 | 38 秒 | 偶然の出会いと, 知り合った人の登録の確認 (一時データ, 画像生成なし). |
| [test_exercise](../tools/test_exercise.py) | B | 軽 | 2 秒 | あなたの運動量の確認 (一時データ, 画像生成なし). - 運動の蓄えは日ごとに減り, 体を動かすと増える (ぶらぶら歩く外出・ジョギング・誰かとのお出かけ・家事. 仕事は少しだけ) - 足りない日が続くと (運動不足) 体力の上限が下がり, 戻りにくく, 体調を崩しやすい. 動けば戻る - ジョギングは一人の行動 (… |
| [test_exhaustive_boundaries](../tools/test_exhaustive_boundaries.py) | A | ? |  | 既存機能の総当たり・境界値 (テストだけ. コードは直さない). |
| [test_face_priority](../tools/test_face_priority.py) | B | ? |  | 表情の優先 (F46. 一時データ, 画像生成なし). - 好感度が高い (べた惚れの状態の層) だけでは笑顔の語が付かない (積み上がった気持ちで, その場の顔ではない) - 反応 > 行動 > 状態: 上の層に表情の語 (組み込みの絵のプロンプト face.words) があれば, 下の層の表情の語を合成で外す (… |
| [test_face_talk](../tools/test_face_talk.py) | A | 軽 | 4 秒 | 対面の会話 (A5): 謝る・お礼を言う・相談するで, 何についてかを選ぶ. 判定はメッセージと同じ (core/msgpick.py) (一時データ). |
| [test_face_tell](../tools/test_face_tell.py) | B | ? |  | スマホで伝えられることを, 会って・会話の中でも (F44. core/facetalk.py の PITCH / engine の tell_free / core/regard.py の parse_free). |
| [test_facetalk](../tools/test_facetalk.py) | A | 軽 | 8 秒 | 対面の会話 (A23 段 4. core/facetalk.py): 会って「話したい」が弾む / ふつうのとき, 電話と同じ切れ目で話が続く. 上の空・うたた寝 (そっとしておく / 掛けてあげる / 起こす)・ほかのことを始めた・電話・離れた で終わる. 絵は様子 (表情・服・場面・状態) が変わったときだけ作り,… |
| [test_familiar](../tools/test_familiar.py) | B | ? |  | 付き合いが長くなると慣れる (A118. core/familiar.py). 一時データ. くじは見込みの式で確かめる. - なじみ: 一緒に起きて過ごした時間 (bonds.log_with) で増え, ほとんど戻らない. 寝ている間・離れている間は増えない - 遡及: 今ある記録 (一緒にいた時間・知り合ってから… |
| [test_fashion](../tools/test_fashion.py) | A | 軽 | 8 秒 | 服の好み (S36. core/wardrobe.py): 初期値 (毎回同じ・性格の系統・範囲)・移行 (一度だけ)・服のタグの補い・合う度 (fit)・ 贈ったときの反応 (love / plain / meh / fussy の割合・必ずではない・実際の反応と効き目)・本人が選ぶ / 買うの寄り方・保存の確かめ. |
| [test_favor_appoint](../tools/test_favor_appoint.py) | B | 軽 | 7 秒 | 頼まれごとを, 日時をすり合わせてから相手の家へ行く形で (core/appoint.py の favor_* と core/earn.py の favors). 引っ越し (日時決め打ち)・大掃除など (案 / 都合を聞く)・植木の水やり (留守中に自分で行く)・当日・すっぽかし (重め)・流れる・ 日がずれる /… |
| [test_favor_scene](../tools/test_favor_scene.py) | A | 軽 | 2 秒 | 頼まれごとの手伝い: 対面の記録・画像と, 早く着いたときの知らせ (一時データ, 画像生成なし). - 会えて手伝いに取りかかると, 相手の記録に「一緒に取りかかった」場面が残る (離れている扱いでない. 画像を作る対象). 相手は手伝いをして家にいる - 手伝いから戻ると, 終えた場面も相手の記録に残る - 約束の… |
| [test_favor_thanks](../tools/test_favor_thanks.py) | B | 中 | 291 秒 | 手伝いのお礼がお金になるか (earn.favor_done): 近しい仲では基本はお金のやりとりなし. 律儀な性格 (traits.repay) は近くても ときどきお金で返す (気持ち程度の額). 仲が浅いうちはお金で返しやすい (一時データ, 画像生成なし). |
| [test_feet](../tools/test_feet.py) | A | 軽 | 2 秒 | 家の中で全身が写る絵の足元 (一時データ, 画像生成なし). - 靴の指定が無いと Illustrious は靴を履かせがちなので, 家の中で全身 (full body / feet) なら: ソックス・タイツの部品 (や服の文の靴下) が無ければ barefoot を足し, 靴は neg に. 服の文に混ざった靴の語… |
| [test_focus_keep](../tools/test_focus_keep.py) | B | 重 | 397 秒 | 画面の描き直しで, 入力の途中の欄 (プルダウン・時刻・文字) のフォーカスが外れないこと (static/app.js の refresh / editingForm). |
| [test_food](../tools/test_food.py) | A | 軽 | 40 秒 | あなたの食事と栄養の確認 (一時データ, 画像生成なし). - お腹は時間で減る (寝ている間はゆっくり). 栄養 (主食・たんぱく質・野菜) は数日分の蓄えで, 食べたものの中身で戻る - 自炊: 食材 (1 個 = 何回分か) を使う. 料理スキルで作れる献立が増える. 食材がなければ作れない. 家でだけ - 外食… |
| [test_forfeit](../tools/test_forfeit.py) | A | 中 | 116 秒 | 罰ゲームと勝負の形 (残件 A12 / S14. core/forfeit.py). 一時データ. |
| [test_frames](../tools/test_frames.py) | B | 軽 | 39 秒 | 相手の手を一手ずつ見せる途中の盤面 (core/games.py の FRAME_KINDS・_snap) の整合性. |
| [test_free_learn](../tools/test_free_learn.py) | B | 軽 | 35 秒 | 相手があなたの空いている時間を覚えて, 誘う時刻を寄せる (A60). 一時データ. - 覚える前は, 誘う時刻の重みは変わらない (free_w = 1) - 誘いを受けた・断った・別の日時を返した・あなたから誘った で, 枠ごとに覚える (断るのは軽め. 別の日時は「その時間は無理, こちらは空いている」) - 覚… |
| [test_freetable](../tools/test_freetable.py) | A | 軽 | 9 秒 | 雀荘のフリー卓 (一人で. core/freetable.py) と, 賭け事への口出し (core/moneytalk.py の gamble). |
| [test_game_layout](../tools/test_game_layout.py) | B | 中 | 146 秒 | ゲームの途中は, 盤を真ん中に・相手の絵と会話欄を右の欄に入れ替える (S27 / A32. static/app.js の renderGamingMode, style.css の .layout.gaming). |
| [test_game_place](../tools/test_game_place.py) | A | 軽 | 9 秒 | ミニゲームのできる場所 (A12 の 1 行目 / S10). 道具の要るゲーム (麻雀・盤・サイコロ・花札・トランプ) は家 (あなたの家・相手の家) だけ, 脱衣 (野球拳・脱衣麻雀・脱衣ポーカー) は 二人きりの家だけ, 道具なしで罰の軽いもの (あっち向いてホイ・数当て) はどこでも. 場所 × すべてのゲーム… |
| [test_geo](../tools/test_geo.py) | B | 軽 | 22 秒 | マップの段階 1 (core/geo.py): 場所の位置・行き方 (徒歩 / 電車・バス)・移動中・着く・家へ帰る・通勤・閉じていた間の移動. |
| [test_gift_wear](../tools/test_gift_wear.py) | A | 軽 | 5 秒 | 身に着ける品 (マフラー・ヘアピン・ネックレス. items.WEARABLE) を渡すと, その人の持っている服になる. - 外で渡せば, その場で「着て」と頼める (wear_view の候補に出る・本当に着てくれる) - 持ち物から渡したとき, 何を渡したかが本文に出る - 以前に店で買って渡した分 (家計簿の「… |
| [test_greet_late](../tools/test_greet_late.py) | B | 中 | 85 秒 | ずっとあとで読んだあいさつ・一度の読みでまとめて返したときの切り上げ (manners.greet_stale / nori.after_reply の turn) (一時データ). |
| [test_guest_wait](../tools/test_guest_wait.py) | A | 軽 | 29 秒 | 留守番: 家に招いている相手 (お泊りも) を残して一人で出かけても別れない (core/home.py. 一時データ, 画像生成なし). |
| [test_habit](../tools/test_habit.py) | B | 中 | 165 秒 | あなたの癖 (core/regard.py の habit. 残件 A15 の段 2〜3): 時間帯ごとの返信の傾向を覚える・ふだんどおりなら軽く / ふだんと違えば重く・ 「何かあった？」・からかいの多さ・薄れ方・実際の操作 (時間切れ・返事・遅れて返す・既読のまま) からの記録と効き方. |
| [test_health](../tools/test_health.py) | A | 軽 | 55 秒 | あなたの体調の確認 (一時データ, 画像生成なし). - 栄養の偏り・寝不足・働きすぎ・空腹などが重なると崩しやすい (何もなければ, まれ) - 段階: 軽い不調 → 風邪 → 寝込む. 休めば治ることも, 無理をすればこじらせることも. 薬は治りやすくする. 病院で軽いところまで戻る - 体調が悪い間: 体力が戻り… |
| [test_help_anchors](../tools/test_help_anchors.py) | B | ? |  | 📖 ヘルプボタンの飛び先 (A86): static/app.js の HELP の表の飛び先が static/manual.html の id に全部あるか. 画面で使う欄 (app.js の helpBtn('…')・index.html の data-help-key) が表にあるか, 表の欄がどこかで使われてい… |
| [test_help_flow](../tools/test_help_flow.py) | A | 軽 | 6 秒 | 手伝いの中身 (相手の家の頼まれごと core/visit.py・あなたが頼んだ手伝い core/askhelp.py. 一時データ, 画像生成なし). - 最中の相手の様子は「大掃除中」(「〜の手を止め」「こちらに気づかず、〜。」に入っても, 相手の目線の言い回しにならない) - ひと休み: 相手の家では相手が, あ… |
| [test_herfridge](../tools/test_herfridge.py) | B | ? |  | 相手の家の冷蔵庫 (S99 = A89. core/cookby.py の fridge ほか) の確認 (一時データ, 画像生成なし). |
| [test_herhome](../tools/test_herhome.py) | A | 軽 | 21 秒 | 相手の家に別の人が来る (A85 / S93. core/visitmark.py の逆向き): 一時データ, 画像生成なし. |
| [test_hidden_weight](../tools/test_hidden_weight.py) | B | ? |  | 伝えずにほかのキャラと会ったときの重さを, 会った長さと中身で変える (A115. core/rivalview.py の weight・judge・brief / core/bonds.py の day_mins). |
| [test_hima](../tools/test_hima.py) | A | 中 | 150 秒 | 「話したい」(core/hima.py) と, 返し忘れ (engine._forgot) の確認 (一時データ, 画像生成なし). |
| [test_home](../tools/test_home.py) | B | 軽 | 14 秒 | 自宅の状態の確認: 暮らしているうちにたまり, 家事で片付く. 一人暮らしでは「作業する」が無い. 家に招いた相手は家の様子に (性格しだいで) 反応し, 同居相手は日々の家の様子に反応する (一時データ, 画像生成なし). |
| [test_home_outing](../tools/test_home_outing.py) | A | 軽 | 9 秒 | 家デートから二人で出かけて, 出た先からまたどちらかの家へ (一時データ, 画像生成なし). - 相手の家に来ている (visit) / 招いている (guest) ときに「移動」のコマンドで出かけたら, 家を出たので「外で会っている」(meet) になる (以前は visit / guest のまま外にいて,「家に寄… |
| [test_home_timeup](../tools/test_home_timeup.py) | B | 軽 | 5 秒 | 家にいられる時間の切れ目 (12/01 の不具合: あなたの家に来ていた相手が, 映画が終わると自分の家の「夕飯の支度」の場面になり, いられる時間が来るとコマンドを押した瞬間に黙って消えた). - 来ている間の過ごし方 (映画など) が終わったら「あなたの家に遊びに来ている」に戻る (相手の生活の型の場面にならない)… |
| [test_home_trip](../tools/test_home_trip.py) | A | 軽 | 4 秒 | 相手の家へ・あなたの家へ, 移動して着く (残件 F16・F17. 一時データ, 画像生成なし). - 外で会っていて「家に寄ってもいい？」/「うちに寄っていく？」を受けてくれたら, その家まで一緒に移動してから上がる (以前は移動なしで, その場で家にいることになっていた). 出たときは「一緒に…へ向かった」だけ.… |
| [test_homelabel](../tools/test_homelabel.py) | B | ? |  | 相手の家にいる場面の場所の呼び名 (F31): 一時データ, 画像生成なし. |
| [test_hours](../tools/test_hours.py) | A | 軽 | 5 秒 | 行き先の営業時間の確認 (一時データ, 画像生成なし). - 営業時間・定休日・季節がある行き先と, いつでも行ける行き先 (公園・河川敷・駅前・街・コンビニ・丘) - 閉まっている行き先には, 一人の外出でも誰かとのお出かけでも行けない (画面の選択肢にも「〇時から」) - いる行き先が閉まったら出される (一人なら… |
| [test_household](../tools/test_household.py) | B | 中 | 145 秒 | 暮らしのお金と, 離れている相手の過ごし方の確認 (一時データ, 画像生成なし). - 離れている相手: あなたから見れば「そばにいない」が, 本人は自分の予定どおりに過ごす (家にいれば外出中の体の動きにならない) - 時間の経過だけで冷める好感度・信頼は, ご無沙汰の下限 (cool_floor) で止まる - 生… |
| [test_hunger](../tools/test_hunger.py) | A | 軽 | 6 秒 | お腹の減り方と食事のうまみ (12/01 ユーザー「全体的に空腹にならなさすぎる」) の確認 (一時データ, 画像生成なし). - あなた: ふつうの 1 食 (自炊で 55 ほど) で 5〜7 時間ほどもつ. 寝ている間はゆっくり減る - 空腹のほどで, 体力の戻り・仕事・研鑽の効きが段々落ちる (満腹なら落ちない)… |
| [test_icon](../tools/test_icon.py) | A | 軽 | 7 秒 | 顔だけのアイコン: 一度だけ作って定義に固定する・作り直す・自動表示が切れていれば作らない. |
| [test_intim_auto](../tools/test_intim_auto.py) | B | ? |  | NSFW の行為の作り直し 段 3 (S125 = A103 段 3. core/intimscene.py の _her_offer / _offer_no / interp / _word / _her_word / _heart・ core/intimbody.py の words / solos・core/in… |
| [test_intim_pref](../tools/test_intim_pref.py) | A | ? |  | NSFW モード 段 3 (S118 = A90 段 3. core/intimacy.py の tagset / zones / role_fit / req_of / learn_tag / ask_pref・ core/intimscene.py の頼む / 相手の選び方 / 一手 / 「どういうのが好き？」・d… |
| [test_intim_scene](../tools/test_intim_scene.py) | B | ? |  | NSFW モード 段 2 (S117 = A90 段 2. core/intimscene.py・defaults/intimacy.json の acts / postures / parts / scene / tease・ defaults/prompts.json の intim.*・actions の int… |
| [test_intim_stage4](../tools/test_intim_stage4.py) | A | ? |  | NSFW モード 段 4 (S119 = A90 段 4): 道具・コスプレ・窓際・ホテル・記念日の夜 (core/intimscene.py・core/intimacy.py・ core/items.py の大人の品・core/places.py の大人の場所・defaults/intimacy.json・actio… |
| [test_intimacy](../tools/test_intimacy.py) | B | ? |  | NSFW モード 段 1 (S101 = A90 段 1. core/intimacy.py・defaults/intimacy.json・actions の intim_invite / intim_press・ approaches の intim_*). |
| [test_invite_home](../tools/test_invite_home.py) | A | 軽 | 26 秒 | 相手からの誘い (core/appoint.py): 家に行ける仲なら家での約束も (相手の家に呼ぶ / あなたの家に行きたい. 慣れているほど家になりやすい). 急な誘い (_maybe_now): 相手がいま手すきで退屈・寂しい・機嫌がいいと「これから会わない？」. 待ち合わせは 40〜60 分先. 返事がないまま… |
| [test_items](../tools/test_items.py) | B | 軽 | 7 秒 | 品物・持ち物・買うものリストの確認: 買い物でリストの品を買う (店・品切れ・お金), 家での行動が持ち物を使う, 持ち物からのプレゼントと好き・苦手 (一時データ, 画像生成なし). |
| [test_join](../tools/test_join.py) | A | 軽 | 16 秒 | 出先での合流と, 互いの家へ (一時データ, 画像生成なし). - 一人で出かけて, 連絡先の相手と立ち話をしたら, そのまま一緒に過ごす話になることがある (相手から誘われる / こちらから誘う. 受けるか・誘うかは仲・機嫌・性格しだいで, 断られることも) - 会釈だけ・誰かと一緒・誰とも知らない相手なら, その話… |
| [test_js_names](../tools/test_js_names.py) | B | 軽 | 0 秒 | 画面の JS の名前の重なりの確認: 同じページで読み込む JS (index.html の puzzles.js・minigames.js・app.js, 単独版のページ) の いちばん外の関数・定数の名前が重なっていないこと. 重なると後から読んだほうが上書きして, 別の機能が呼ばれる (以前: 買うものリストの… |
| [test_kakeibo](../tools/test_kakeibo.py) | A | 軽 | 2 秒 | 家計簿の確認 (一時データ, 画像生成なし). - お金の出入りは裏ですべて記録し (ledger.raw), 見えるのは家計簿につけた分だけ (ledger.book) - つけるのは家事の「家計簿」だけ (日記ではつけない). 前回から今までをまとめて書く. 日を空けるほどうろ覚え (その日・前の日は正確 / 2… |
| [test_late_talking](../tools/test_late_talking.py) | B | 軽 | 2 秒 | 夜中のメッセージ: 相手から少し前 (30 分以内) に届いていたら, やりとりの最中なので「こんな時間に」とは言わない. 相手からしばらく何も無ければ, これまでどおり夜中の連絡として響く (一時データ). |
| [test_life](../tools/test_life.py) | A | 軽 | 3 秒 | お金・機嫌の理由・おねだり・留守中の変化の確認 (一時データディレクトリ, 画像生成なし). |
| [test_lifetype](../tools/test_lifetype.py) | B | 重 | 478 秒 | 生活の型 (core/lifetype.py) の確認 (一時データ, 画像生成なし). - 型 × 性格 × 種の総当たり: 予定に重なりが無い・睡眠が毎晩 6〜9 時間・仕事の日数・勤め先の営業時間の中・起きてから出かけるまでの間 - 同じ life から同じ予定. 人が増えると型が分かれる. 性格の文の職の言葉が… |
| [test_llm](../tools/test_llm.py) | A | 軽 | 2 秒 | セリフ生成 (LLM. 任意・既定はオフ) の確認 (一時データ, 画像生成なし. LLM の呼び出しは差し替え, 外には繋がない). - オフなら呼ばない (定型のセリフ). オンなら定型のセリフを参考に書き直す (text_src = llm) - 呼び出しに失敗したら定型のセリフのまま続け, 失敗の理由を返す (… |
| [test_lonely](../tools/test_lonely.py) | B | 軽 | 6 秒 | 寂しさと好感度 (一時データ, 画像生成なし). - 寂しさが 85 以上でも, 連絡先の相手の好感度は時間だけでは下がらない. 家に行ける仲・同居は弱く下がる (下限で止まる) - あなたと関わらなくても, 本人の生活で寂しさ・退屈は紛れる. 一人でいて落ち着く寂しさは性格しだい - 同居していても, 関係が冷えてい… |
| [test_love](../tools/test_love.py) | A | 軽 | 14 秒 | あなたとの恋愛 (A82. core/love.py). |
| [test_love_value](../tools/test_love_value.py) | B | 軽 | 5 秒 | 恋心を値にする (A84. core/love.py の r / step / target・bonds.keep_daily・「友達に戻ろう / 戻りたい」). |
| [test_mahjong_board](../tools/test_mahjong_board.py) | B | 中 | 215 秒 | 麻雀・盤面ゲームの確認 (一時データディレクトリで実行, 画像生成なし). |
| [test_manners](../tools/test_manners.py) | A | 軽 | 31 秒 | メッセージの受け止め方 (core/manners.py): 謝罪の許し方の幅・続けて謝る・謝ったばかりなのに・お礼の心当たり・ あいさつ (時間外・2 回目・習慣の途切れ)・スタンプ・今いい？・お疲れさま・大丈夫？・今何してる？・返事まだ？ (一時データ, 画像生成なし). |
| [test_manners_oldsave](../tools/test_manners_oldsave.py) | B | 軽 | 16 秒 | 以前のセーブ (core/manners.py より前に記録された状態) でも, 新しい謝罪の判定がそのまま効くか (一時データ, 画像生成なし). |
| [test_market](../tools/test_market.py) | A | 中 | 130 秒 | 株の確認 (一時データ, 画像生成なし). - 取引時間: 平日 9:00〜11:30・12:30〜15:00 だけ (土日・祝日・年末年始は休み). 値段は取引時間のあいだだけ動く - 取引時間外のニュースは, 次の取引開始 (寄り付き) の値段に効く - 取引時間外の売買は予約の注文になり, 次の取引開始に成行で売… |
| [test_meal_parting](../tools/test_meal_parting.py) | B | ? |  | 料理待ち・食事中の扱い (S100 = F27・F28. core/body.py meal_state / core/parting.py meal_hold・meal_defer). - あなたが作るのを相手が待っている間は、予定が食事どきでも相手の場面は「料理ができるのを待っている」 (食べている語なし・busy… |
| [test_meal_talk](../tools/test_meal_talk.py) | A | ? |  | 食べながら「料理の話をする」を, 外食だけでなく一緒に食べる食事どれでも (12/14 ユーザー「自分で作った料理, あるいは作ってもらった 料理を二人で食べる際に, 外食のように料理の話できないの変」). |
| [test_mealhold](../tools/test_mealhold.py) | B | 軽 | 5 秒 | 食事中 (core/body.py の meal_begin): 食べる道はすべて body._eat を通り, そこで場所によらない 1 つの食事中が始まる. 例外は店の外食だけ (待つ・注文・食べる・会計の流れの中に食べる時間がある. core/dine.py. tools/test_dine.py). 以前は家の… |
| [test_mealstock](../tools/test_mealstock.py) | B | 軽 | 28 秒 | 作り置き (S77 = A72) の確認 (一時データ, 画像生成なし). - まとめて作る: 回数ぶん食材が減る・時間は 1 回分ごとに +2 割・出来上がりで 1 回分を食べ, 残りが作り置き (一度だけ). 向かない献立・上限を超える回数・食材が足りない回数は始められない. 始めてすぐやめれば, 残りの回数ぶんの… |
| [test_memquiz](../tools/test_memquiz.py) | A | 軽 | 8 秒 | 謝る・お礼の理由を記憶で選ぶ (A20. core/memquiz.py) の出題の整合性と, 外れ方ごとの判定 (一時データ). |
| [test_migrate_locked](../tools/test_migrate_locked.py) | B | 軽 | 8 秒 | キャラクターの移行で, 古いフォルダを改名できない (Windows で使用中) ときの確認. - 改名できなくても起動は止まらず, 「移行済み」の印を置いて次回から移行しない - 前回の移行が途中で止まっていた (定義は書けたが改名で落ちた) データを開き直しても, キャラが二重にならない |
| [test_minigame_lab](../tools/test_minigame_lab.py) | A | 軽 | 11 秒 | ミニゲームの単独版 (tools/minigame_lab.py) の確認. - どのミニゲームも, 条件・クールダウンに関係なく始められ, 何度でも続けて遊べる - 応答にセリフ・画像・ヒントを含まない (盤面と勝ち負けだけ) - 本体の data/ には書かない (使い捨ての一時フォルダだけ) - ページと本体が,… |
| [test_minigames](../tools/test_minigames.py) | A | 軽 | 10 秒 | ミニゲームの確認 (一時データディレクトリで実行, 画像生成なし). |
| [test_mj4_open](../tools/test_mj4_open.py) | B | 軽 | 2 秒 | 4 人麻雀: 荒牌流局で聴牌した相手の手が開かれる (画面に渡す _mj4_view の result.open) と, 吹き出し (画面がその人の席に「ロン」「ツモ」を出す) の元になる和了の順 (steps の {s, win}). |
| [test_mj_yaku](../tools/test_mj_yaku.py) | A | 軽 | 0 秒 | 麻雀の役と符 (core/mahjong.py の evaluate. 雀魂の段位戦の決まり. S24). |
| [test_money_reserve](../tools/test_money_reserve.py) | B | 軽 | 6 秒 | 先の支払いを見た買い物 (life.reserve / items.shop) と, 財布をマイナスにしない払い方・相手の最初の所持金 (一時データ). - 家賃が近いと, 必需品以外は見送ってリストに残す (必需品は買う). 気づくか・どこまで見越すかはやりくりのスキルしだい. - 車の月額・運賃も pay を通す… |
| [test_moneytalk](../tools/test_moneytalk.py) | A | 軽 | 27 秒 | お金のこと (core/moneytalk.py): 使い方への口出し (管理傾向・額・続け方)・出方 (説明・謝る・言い返す・聞き流す)・ どっちが出すか (性格の好みとずれると, 言わないまま冷めることも)・資格の試験の時間はふさがる. |
| [test_mood_saturate](../tools/test_mood_saturate.py) | A | 軽 | 13 秒 | 機嫌・照れ・ドキドキの上がり方 (1.5.0): - 高いほど上がりにくい (上限までの残りが少ないほど鈍る). 下がる方は鈍らない - 照れ・ドキドキは, 30 分のうちに何度も揺さぶられると慣れる (同じ +10 でも, 回を重ねるほど小さく) - 絵の頬の赤さは, いまの照れの値に合わせる (30 未満は赤くしな… |
| [test_moving](../tools/test_moving.py) | B | 軽 | 16 秒 | S47 (A51): 相手の引っ越し・家の場所を知っているか・同居の引っ越し (一時データ). |
| [test_msg_flow](../tools/test_msg_flow.py) | A | 中 | 66 秒 | 続けて送ったメッセージのつながり (1.6.0). - 返事待ちの間に重ねて送った: 読んだときに, 前のメッセージにも順に返す (以前は最新の 1 通だけ). 同じ種類は 1 つ, 3 通まで (軽いものから落とす). 切り上げのひとことは最後の返事のあとだけ. 連絡が多すぎるときは, 最新の 1 通への返し方だけ… |
| [test_msg_rate](../tools/test_msg_rate.py) | B | 軽 | 2 秒 | 離れている相手が自分から送ってくるメッセージの多さ (1.6.0. core/presence.py eagerness_apart). - あなたへの興味 (好感度) の掛け算: 好感度 30 以下なら送ってこない. 寂しくても, 嫌っている相手には送らない (以前は寂しさと好感度の足し算で下限もあったので, 好感度… |
| [test_msg_why](../tools/test_msg_why.py) | A | 軽 | 3 秒 | 向こうからの「話そう」の理由と, 返事の合い方 (1.6.0. core/msgreply.py). 以前は誘いの文に理由が無く, どの返事が効くかは画面に出ない性格の好みと揺らぎで決まって, 当てもののようになっていた. - 理由 (退屈・疲れている・いいことがあった・寂しい) は相手のいまの状態から決まり, 誘いの… |
| [test_msgpick](../tools/test_msgpick.py) | B | 軽 | 3 秒 | メッセージで「何について」を選ぶ (A1/A2. core/msgpick.py, manners.apology(pick) / thanks_pick, chat.consult_reply, スタンプ). |
| [test_msgreply](../tools/test_msgreply.py) | A | 中 | 100 秒 | 向こうから来たメッセージへの返事 (選択肢. core/msgreply.py) と, 返事をしないで放っておいたときの確認 (一時データ). |
| [test_mylog](../tools/test_mylog.py) | B | 軽 | 3 秒 | あなた一人の行動の記録の置き場所の確認 (一時データ, 画像生成なし). - その場にいない相手のログに, あなた一人の行動 (仕事から帰った・出かけた など) を書かない. あなたの記録 (mylog) に残す - 以前のデータで, 離れている相手のログに書かれていた「（仕事から帰ってきた。…）」などは, あなたの記… |
| [test_narrow](../tools/test_narrow.py) | A | 中 | 122 秒 | スマホ幅 (375px) で, 家の画面の各画面が横にはみ出さず, 押すものが画面の外に出ないこと (A91 段 1・S103). |
| [test_newface](../tools/test_newface.py) | B | 軽 | 53 秒 | 初めて見る顔の選び方の確認 (一時データ, 画像生成なし). - このワールドにまだ現れていない定義の人が n 人いれば, その一人一人と「新しく作る人」が 1/(n+1) ずつ (定義の人が残っていても, 新しい人に会うことがある). n = 0 なら必ず新しく作る - 出先のばったり (street) と, 偶然の… |
| [test_newface_pool](../tools/test_newface_pool.py) | A | ? |  | ランダムな人のくじ (core/encounters.py の pools. defaults/newface.json. 設定 → ランダムな人のくじ) の確かめ (一時データ. 数秒). |
| [test_nori](../tools/test_nori.py) | B | 中 | 112 秒 | メッセージのやりとりのノリ (core/nori.py): 始まり方・返事で上下・疲れ・切り上げ・すぐの返信と時間差・未読スルー. |
| [test_nostrip](../tools/test_nostrip.py) | A | 軽 | 25 秒 | 脱衣でない勝負で「脱ぐ」話をしない (12/06). 麻雀・野球拳・ポーカーは, 罰ゲームを「脱ぐ」以外にしても始められる. そのとき始め・勝ち負けのセリフから脱ぐ話の文だけ外す (games.unstrip). 脱衣の勝負ではそのまま. 確かめること: 1. 既定・全性格 (と data/personas) のゲーム… |
| [test_nsfw_lab](../tools/test_nsfw_lab.py) | B | ? |  | NSFW の確かめ用 (core/nsfwlab.py・tools/nsfw_lab.py・server.py の /api/lab/*・intimacy.score の内訳). |
| [test_numeron](../tools/test_numeron.py) | A | 軽 | 39 秒 | 数当て (Hit & Blow) の確認: ヒット・ブローの数え方・候補の絞り込み・勝ち負け引き分け・相手の推理の強さの幅 (性格の推理の冴え・体力・眠気・機嫌) (一時データディレクトリ, 画像生成なし). |
| [test_offline](../tools/test_offline.py) | B | 中 | 77 秒 | オフラインモードの確認: 画面を閉じている間は予定 (勤務時間) どおりに過ごし, 開いたときにまとめを一度だけ見せる. 仕事のうまくいかない・早退・残業, 職場での出会い (無難な対応), 届くメッセージと返事の遅れ (一時データ, 画像生成なし). |
| [test_offline_fallback](../tools/test_offline_fallback.py) | A | 軽 | 6 秒 | 予定を組んでいない日の, 閉じていた間の仕事 (core/offline.py の _plan_blocks / _gap_blocks) と, 日記の組み立て (core/solo.py の day_mine / _template). |
| [test_offline_reopen](../tools/test_offline_reopen.py) | B | ? |  | 画面を閉じていた間のあとで開いたとき (outdoor.check_gap → offline.simulate): - 開いた時刻がまだ勤め (仕事・アルバイトのシフト) の途中なら, 家へは帰らず職場・バイト先にいるまま (mode work). 帰りの移動・運賃は無く, 残業を開いた時刻より先まで先払いしない.… |
| [test_offline_with](../tools/test_offline_with.py) | A | 軽 | 6 秒 | 誰かと一緒にいるまま画面を閉じた (core/outdoor.py check_gap → offline.simulate の lead) と, 閉じていた間の仕事の早退 (offline._work). |
| [test_onegai](../tools/test_onegai.py) | B | 軽 | 13 秒 | 「お願い」まわり: 着替えられる場所・一緒の買い物で買ってあげる・買ったアウターをその場で着てもらう (一時データ, 画像生成なし). - 着替えは家の中 (あなたの家・相手の家) だけ. 外で会っている間・お出かけ中はできない. 画面の「できる」と本当にできるかが一致する - アウター (kind = outer)… |
| [test_out_with_solo](../tools/test_out_with_solo.py) | A | 軽 | 5 秒 | 誰かと出かけている・相手の家にいる途中は, 一人ですること (家事・研鑽・ジョギング・外出・本・映画・家計簿・作業・仕事・ 自炊・内職) はできない (1.5.0 の直し). 寝る・席を外すはできる (泊まっているとき・少し離れるだけ). 家に来てもらっている・同居相手と家にいるときは, 声をかけてから一人のことができ… |
| [test_outing_effects](../tools/test_outing_effects.py) | B | 軽 | 6 秒 | 一人の外出の, あなたへの効き目の確認 (一時データ, 画像生成なし). - 行き先の体の使い方: 山・遊園地・海・丘は, 同じ時間でも疲れて, 運動にもなる (places.effort) - 雨・雪の日に屋外で過ごすと体が冷え, その日は体調を崩しやすい (body.risk の weather). 屋内なら濡れな… |
| [test_outing_look](../tools/test_outing_look.py) | A | 軽 | 23 秒 | 一緒のお出かけで, 着いたときの記録が画面に出ること (last_auto) と, 「様子を見る」の文がいまの場面に合うこと. - 移動中は移動の区間 (歩き・電車・車 など) の文, 着いたらそこですること (食べる・お茶・買い物 など) の文. 以前は出かけている間ずっと「隣を歩きながら」で, 定食屋で食べている間… |
| [test_outing_migrate](../tools/test_outing_migrate.py) | B | 軽 | 8 秒 | お出かけ (帰宅・お出かけ着) と, 既存 data/ の既定追従の確認 (一時データディレクトリ, 画像生成なし). |
| [test_outing_move](../tools/test_outing_move.py) | A | 中 | 98 秒 | 相手と一緒にお出かけ中に, そのまま一緒に次の場所へ (engine.outing_move). - 応じるかは関係 (間柄・好感度・依存度・献身度)・機嫌・性格 (話したがり) で決まり, 疲れていれば・夜遅ければ断る - 応じれば, いまいる場所から一緒に移動して (一緒の移動), 着いたらその場所で過ごす - 移… |
| [test_outing_moving](../tools/test_outing_moving.py) | B | 軽 | 8 秒 | 相手とのお出かけの行き帰りの移動中にできること (engine.moving_ok / outing_moving): 話す・見る・連絡のほか, 手をつなぐ・頭をなでる・写真・飲み物・プレゼントはできる. 抱きしめる・料理・ゲームなどは着いてから (押せないボタンに「移動中です（着いてから）」). 着いたら何でもできる… |
| [test_outing_timeup](../tools/test_outing_timeup.py) | A | 軽 | 5 秒 | お出かけの時間切れ (core/parting.py end_live / timeup. 11/29 の不具合: 黙って解散して, 町から一人で歩き出していた). - 時間が来る END_WARN 前に一度だけ, 相手から「そろそろ帰る？」(leave_time). 早すぎる時刻・二度目は出ない - 「うん、帰ろう」… |
| [test_pair_bike](../tools/test_pair_bike.py) | B | 軽 | 18 秒 | 自転車と一緒の移動 (S20: F13 + F14). F13: 相手と一緒の移動では自転車を使わない (おまかせで選ばない・手で選べば断る・駅まで自転車の経路も無い). 自転車は置いた所に残る. 車は二人で乗れる. F14: 出先に置いてきた自転車・車を, 家から取りに行く (店が閉まっていても). 着いたらそれに乗… |
| [test_pairs](../tools/test_pairs.py) | A | 中 | 157 秒 | キャラどうしが会う・仲が動く (A78 段 1. core/pairs.py) (一時データ, 画像生成なし). |
| [test_parting](../tools/test_parting.py) | A | 軽 | 7 秒 | 別れぎわ (解散して家に帰る・相手の家から帰る・送っていく): 相手が応じるか (core/parting.py). - もっと一緒にいたいかは, 機嫌・好感度・寂しさ・依存度・会ってからの長さ・疲れ・時間帯で決まる - いたくても口に出すかは, 性格と仲. 献身的なほど飲み込む (応じて, 名残惜しそう) - 口に出… |
| [test_parts](../tools/test_parts.py) | B | 軽 | 23 秒 | 服の部品と色 (S30. core/wardrobe.py): 区分の補い・色ごとの品・文の服装の色の固定・いつもの服の部品・部品の組み合わせ (コーデ)・ 着せ替え・贈る・一緒の店で買う・本人の組み合わせ・本人が買う・画面で押せる = できる. |
| [test_patches](../tools/test_patches.py) | A | 軽 | 2 秒 | 緊急パッチ (core/patches.py) と, 更新 (core/update.py) での扱いの確かめ. |
| [test_pay_line](../tools/test_pay_line.py) | B | 軽 | 3 秒 | 費用のある行動で, 誰がいくら払ったかを本文に一行添える (黙ってお金が減ったように見せない). - その場で払う (移動なし) / 一緒に移動して着いてから払う, のどちらでも, 家計簿に付いた額と本文の一行が合う - 「買い物に行く」は行き先に着いただけでは払わない (店での買い物・プレゼントは一品ずつ払う) (一… |
| [test_peers](../tools/test_peers.py) | A | 軽 | 41 秒 | キャラどうしの仲を知る手立て (A76. core/peers.py) (一時データ, 画像生成なし). |
| [test_pending_vs_approach](../tools/test_pending_vs_approach.py) | B | 軽 | 5 秒 | あなたのメッセージに返していない相手は, 別の話 (離れている相手からのメッセージ) を送ってこない. 送ってきそうになったら, そのときスマホを手に取ったので, あなたのメッセージをいま読んで返す (返さないと決めていても, 話したい気持ちが勝つ). 以前: 謝罪の返事を待たせたまま「何してるの？」が届き, そのあと… |
| [test_people_edit](../tools/test_people_edit.py) | A | 軽 | 9 秒 | ランダムに作る人の性格 (A48) と, 出会ったまだ登録していない人の編集 (A49) の確認 (一時データ, 画像生成なし). |
| [test_person_approach](../tools/test_person_approach.py) | B | ? |  | 個人の値が主の振る舞い (traitvar.PERSONAL. F35 = S120 段 2) を, 値ごとに確かめる. 一時データ. - approach (話しかけ・連絡・誘いの多さ. 段 2 の 1 つ目) = (1 + 0.35 × (性格の値 − 1)) × 個人のくじ (対数正規) - caution (心… |
| [test_persona_text](../tools/test_persona_text.py) | A | 軽 | 8 秒 | 性格の説明文の遡及 (engine.OLD_PERSONA_TEXT): キャラにコピーされた説明文が以前の既定のままなら, 起動時に今の既定へ. 書き換えていれば触らない. 令嬢のセリフに型どおりのお嬢様言葉が残っていない (一時データ). |
| [test_personas](../tools/test_personas.py) | B | 軽 | 14 秒 | 性格プリセットの確認 (一時データディレクトリで実行, 画像生成なし). |
| [test_phone](../tools/test_phone.py) | A | 軽 | 20 秒 | スマホでの連絡の確認: 外出中・仕事中・一人の時間でも, 相手が寝ていても送れる/かけられる. 電話は出ないことも・折り返しも. 連絡しすぎ・夜中の電話・仕事中の連絡の影響 (一時データ, 画像生成なし). |
| [test_phone_entry](../tools/test_phone_entry.py) | B | 軽 | 4 秒 | スマホ用の入り口 (/phone. 外から開く画面) (A16 の 1 段目). 📱 スマホ (トーク・カレンダー・買うもの) だけを出す入り口で, 家の画面を閉じている間に外から開く. - 目印が phone- で始まる画面は排他の外: 家の画面を取らない・家の画面に止められない (読むのも送るのも) - 家の画面ど… |
| [test_phone_talk](../tools/test_phone_talk.py) | A | 軽 | 42 秒 | 電話 (A4): 話すことを選んでかける. 受け答えはメッセージと同じ判定 (理由・中身を選んだ謝罪・お礼・相談・話題). 通話の長さと相手の様子をトークに残す. 楽しかったときは, あとで相手からひとこと (一時データ). |
| [test_picross_history](../tools/test_picross_history.py) | B | 軽 | 8 秒 | ピクロスの？印と元に戻す・やり直す (static/puzzles.js の pcStartMode / pcNext / pcRecord / pcUndoSt / pcRedoSt / pcApply / pcSetMark) の確認. 画面の側の JS なので, ヘッドレスのブラウザ (Edge か Chrome… |
| [test_places](../tools/test_places.py) | A | 軽 | 35 秒 | 行き先の表の確認 (一時データ, 画像生成なし). - 表は 1 つ (core/places.py): 公共の行き先 + あなたの家 + 家に行ける仲の相手の家 - 一人の外出は「外出」1 つ. 行き先しだいで, することが決まる (歩く・買い物・お茶・見て回る・訪ねる) - 店ごとの品ぞろえ (買うものリストの品は… |
| [test_plan_bands](../tools/test_plan_bands.py) | B | 軽 | 10 秒 | 予定の画面の帯 (core/planner.py の day_rows_of) と, 時刻は「そこにいる時間」の決まり (閉じていた間の core/offline.py も同じ). |
| [test_plan_go](../tools/test_plan_go.py) | A | 軽 | 21 秒 | 予定の行き方 (core/offline.py の GO_HOW, planner の go): 外出の予定で行き方を決められる (おまかせ・歩く・自転車・車・ 電車・バス・乗り換え少なめ・タクシー). 閉じていた間はその行き方で行く. できないとき (自転車が無い など) はおまかせで. 画面の経路の下見 (geo.… |
| [test_plan_more](../tools/test_plan_more.py) | B | 軽 | 7 秒 | 予定・行動パターンに足したもの: 家事を一つだけ (洗い物・洗濯など)・ジョギング (走れる行き先)・本を読む・映画を観る・ 資格の勉強. 閉じていた間も同じに過ごし, 資格の試験の時間 (10〜13 時) はふさがる. |
| [test_planner](../tools/test_planner.py) | A | 軽 | 12 秒 | あなたの予定 (core/planner.py) と, 画面を閉じていた間の決まる順番 (core/offline.py). |
| [test_player](../tools/test_player.py) | B | 軽 | 5 秒 | 設定「あなた」(プレイヤー情報) の確認: 名前の一本化・置換文字・条件・画像のあなたの外見 (一時データ, 画像生成なし). |
| [test_posing](../tools/test_posing.py) | B | 中 | 61 秒 | ポーズ・見せて (core/posing.py): 頼んだときの受け入れ・大人だけ・相手からの行動と感想・好みの学習・持ちかけと対価・一覧の既定の追従. |
| [test_prefs](../tools/test_prefs.py) | A | 軽 | 24 秒 | あなたの好みの記憶と, 相手からの働きかけ (A44 段 1. core/prefs.py・core/presence.py・engine.learn_request / movie_genre). |
| [test_presence](../tools/test_presence.py) | B | 軽 | 59 秒 | 在席状態・キャラからの働きかけ・スキル・内職・投資・お出かけ中のコマンドの確認 (一時データ, 画像生成なし). |
| [test_promptedit](../tools/test_promptedit.py) | B | 軽 | 7 秒 | 🧩 プロンプトの層ごとの編集・試し描き・ギャラリーのまとめて削除 (一時データ. 数秒). |
| [test_pull_edits](../tools/test_pull_edits.py) | A | 軽 | 21 秒 | 直した既定の書き出しと取り込み・既定への追従 (S70. 一時データ・一時の既定. 1 分ほど). |
| [test_purse](../tools/test_purse.py) | B | 中 | 135 秒 | キャラクターの所持金の収支 (core/purse.py. 残件 A17 の段 3) の確認 (一時データディレクトリ, 画像生成なし). |
| [test_push](../tools/test_push.py) | A | 軽 | 4 秒 | スマホへの通知 (Web Push. A16 の 3 段目. core/push.py). - 署名 (P-256 の ECDSA + SHA-256. 標準ライブラリだけ): RFC 6979 A.2.5 の例 (公開鍵・乱数 k・署名) と一致. 自前の検証も通る - openssl があれば, 送り主の印 (JW… |
| [test_puzzle_lab](../tools/test_puzzle_lab.py) | B | 軽 | 1 秒 | 内職のパズルの単独版 (tools/puzzle_lab.py) の確認. - 盤面を返す (同じ seed なら同じ盤面), 答え合わせができる, 答えを表示できる, 終えたら本体ならいくらかの試算 - ゲームのデータ (data/) には何も書かない. 何度でも続けて遊べる (休憩・体力は無い) - ページと共通の… |
| [test_puzzles](../tools/test_puzzles.py) | A | 軽 | 28 秒 | 内職のパズルの確認 (一時データ, 画像生成なし). - 盤面の生成: 数独とピクロスは解が一つだけ, マインスイーパは最初に開けたマスの周りに地雷が無い, 15 パズルは崩れている - 答え合わせはサーバ: 爆発・誤入力・誤りマスはミス, 正しい手だけが入る, できあがりの判定 - 稼ぎ: 難しさ・速さ・ミス・仕事ス… |
| [test_qr](../tools/test_qr.py) | B | 軽 | 2 秒 | QR コード (core/qr.py. スマホで開くアドレスをカメラで読めるように. 追加パッケージなし). - 形式情報 (BCH): 誤り訂正 L・マスク 0 は 111011111000100 - リード・ソロモン符号: よく知られた例 (「HELLO WORLD」の型番 1-M のデータ 16 語 → 誤り訂正… |
| [test_quals](../tools/test_quals.py) | A | 軽 | 2 秒 | 資格 (core/quals.py): 試験日と締め切り・申し込み (受験料)・勉強・受かりやすさ・試験の日 (欠席)・合否 (2 週間後)・ 本業 (手当・見直し・上限)・アルバイト・副業・家計簿・カレンダー・話題. |
| [test_quarrel](../tools/test_quarrel.py) | B | 軽 | 22 秒 | 意見が割れる・言い争い・仲直り (core/quarrel.py): 行き先で言い返される・押す / 譲る / 折衷案 / そらす・言い争いの間の 素っ気なさ・謝罪で収まる・時間で収まる・家事で反発されたら言い争いに・相手から謝る (許す / まだ許さない). |
| [test_react](../tools/test_react.py) | A | 中 | 84 秒 | 相手のメッセージへの返し (1.6.0. core/react.py) と, 返さないことの重さ. - 相手の最後のメッセージに返していないときだけ「返す」が出る (「答える」は問いかけのときだけ) - 何の話か (向き) と返し方の合い方: うれしい話に「よかったね」, 沈んだ話に「大変だったね」, 問いかけに「答え… |
| [test_readignore](../tools/test_readignore.py) | B | 軽 | 18 秒 | 既読スルーまわりの確認 (一時データ, 画像生成なし): 1. 返事待ちのメッセージがあるときに相手が話したくなったら, 送ってこずにいま読んで返す (返さないと決めていても) 2. 既読のまま返さなかったあとしばらくは, 相手から気軽な話 (話そう・今日こんなことが) は来ない (とても寂しい「会いたい」は別) 3.… |
| [test_reading](../tools/test_reading.py) | A | 軽 | 3 秒 | 読書と映画 (A3): ジャンルを選ぶ・技能の本は研鑽・ジャンルの好みが本人の口から分かる・移動中に読む / 観る (一時データ). |
| [test_realism](../tools/test_realism.py) | B | 軽 | 28 秒 | 現実的な深まり方の確認: 揺らぎ・鈍り・繰り返しの逆効果, ご無沙汰で冷める, 提案は断られうる, 贈り物は性格と仲しだい, 偶然の出会いに偏りがない (一時データ, 画像生成なし). |
| [test_redirect](../tools/test_redirect.py) | A | 軽 | 6 秒 | 移動の途中で行き先を変える (core/geo.py の phase・midway・cut / core/solo.py の move) と, 仕事から寄り道. |
| [test_refuse_image](../tools/test_refuse_image.py) | B | 軽 | 8 秒 | F14: 断られたのに, 画像では受け取って飲み食いしている・お金を持っている, をなくす (一時データ). actions.json の全行動 × 全反応を回し, 断る反応 (override. taken = 受け取りはした, を除く) では行動の絵 (pos) が入らず, 受け取った反応では今までどおり入ること… |
| [test_regard](../tools/test_regard.py) | A | 中 | 84 秒 | 相手の中の「あなたの見立て」(core/regard.py): 初めの値・印の向きと強さ・読み違え・確かさ・実際の操作からの印・効き方. |
| [test_regard_test](../tools/test_regard_test.py) | B | 軽 | 2 秒 | あなたの見立て 段 5: 試す・甘えの控え (残件 A15. core/regard.py の near_factor / test_delay / pull_at, presence の近くの働きかけ, engine.reply_delay, appoint の誘いを引っ込める withdrawn). |
| [test_relife](../tools/test_relife.py) | A | 軽 | 5 秒 | 生活の型の割り当て (予定の作り直し) のあとの, 決まっている約束の点検と打診の確認 (一時データ, 画像生成なし). - 状態 (asked / offered / set / waiting / 頼まれごと / 日時の決まった頼まれごと / 看病 / 手伝い) × 都合 (つく / つかない / 空きが無い) ×… |
| [test_remote_live](../tools/test_remote_live.py) | B | 軽 | 3 秒 | 家の画面を閉じている間も, 相手の側を時間どおりに進める (A16 の 2 段目. core/remote.py). 設定 (settings.remote.live) がオンのとき, サーバが 1 分おきに Remote.step を呼ぶ. - 設定がオフなら何もしない (今までどおり) - 家の画面が開いている (… |
| [test_remote_rest](../tools/test_remote_rest.py) | A | 軽 | 4 秒 | 外出先から操作する (A16) の残り 2 つ: 家の画面を閉じている間の, 同居相手との連絡と, 相手からの約束の連絡. |
| [test_reply_catchup](../tools/test_reply_catchup.py) | B | 中 | 124 秒 | 画面を閉じていた間に読めたはずの返事待ちは, その時刻にさかのぼって届く (F17. engine._due_time / _deliver_due). |
| [test_reply_context](../tools/test_reply_context.py) | A | 軽 | 3 秒 | 前のやりとりを踏まえた返事 (一時データ, 画像生成なし). - 相手がしてくれたこと (誘い・約束を受けた・片付けた・祝ってくれた) は, お礼の心当たりになる - 約束をすっぽかしたのを相手が謝ってきたら, 許すか まだ許さないかで答える - 許してもらったお礼を言ったあとでも, まだお礼していない心当たりへのお礼… |
| [test_reply_match](../tools/test_reply_match.py) | B | 軽 | 8 秒 | 返信の速さを, あなたに合わせる (残件 A15 の段 4. core/regard.py の match_shift・engine.reply_delay): 覚えたあなたのふだんの返す速さに, 性格しだいで相手の待ちを寄せる. |
| [test_reply_speed](../tools/test_reply_speed.py) | A | 軽 | 9 秒 | メッセージの返信の早さ (core/replyspeed.py): 性格の早さ・場面・依存度・機嫌・言い争いで, すぐ返る割合と待ちが変わる. 最初の 1 通でもすぐ返ることがある. 近い仲でもときどき後回し (一様に早くならない). 実際の送信で返信の予定が入る (一時データ). |
| [test_rest_out](../tools/test_rest_out.py) | B | 軽 | 14 秒 | 出先で疲れた相手を休ませる・気づかう (S41 / A43). - 「ひと休みする」: 30 分その場で休む. 相手の体力が戻り, あなたは疲れない. 移動中・休んでいる最中はできない (画面でも押せない) 疲れているときに言えば喜ばれることがあり, 元気なのに続けて休もうとすると「さっき休んだばかり」 - 疲れている… |
| [test_reuse_dress](../tools/test_reuse_dress.py) | A | 軽 | 11 秒 | 画像の再利用と着せ替えの確認 (一時データディレクトリで実行). |
| [test_rhythm](../tools/test_rhythm.py) | B | 軽 | 1 秒 | 生活リズムの揺らぎ (一時データ, 画像生成なし). - 寝坊 (起きる時刻を過ぎてもまだ寝ている) / 早起き / 早寝 / 夜ふかし (日付をまたいでも起きている) / 徹夜 (翌朝まで起きている) / 残業 - その日のずれは一度決めたら変わらない. 入れる前の日 (rhythm_since より前) は揺らさな… |
| [test_ring](../tools/test_ring.py) | A | 軽 | 30 秒 | 相手からかかってくる電話 (A23 段 2. core/ring.py): 流れ 3 つ (急に / 電話していい？ / またかけるね) × 出る / 出ない / 鳴っている間に閉じる, 頼みごと (急な誘い・看病・頼まれごと) × 受ける / 保留 / 断る / 出ない, 出る時間帯の癖での受け取り方, 閉じている間… |
| [test_rivalview](../tools/test_rivalview.py) | B | 軽 | 33 秒 | 嫉妬の作り直し 段 2 (A75. core/rivalview.py): 間柄の見立て・事前のお伺い (中身で吟味)・伝えてあった / 隠していた / 嘘 の掛け目 (一時データ, 画像生成なし). - 📱 で伝えるのは, 画面と同じサーバーの /api/chat/send を通す (以前は誰と・何をしにを落として「… |
| [test_routine](../tools/test_routine.py) | A | 軽 | 4 秒 | 行動パターン (曜日ごとの 1 日の流れ) の確認: 画面を閉じている間はこの流れに沿って過ごす. 仕事・買い物 (買うものリスト)・ 家事・研鑽・散歩, 予定どおりにいかないこと (雨で散歩をやめる・疲れて家事を飛ばす), 時系列のまとめ (一時データ, 画像生成なし). |
| [test_rumor](../tools/test_rumor.py) | B | 中 | 101 秒 | 株の噂の確認 (一時データ, 画像生成なし). - 会話・気配りのスキルが高いほど, 噂を聞ける頻度が上がり, 話の確かさ (実際に起きる向きと合う割合) が上がる. 上限 85% (確定しない) - その業種の店で働いている人の話は少し確か - 噂の出来事は, 後日の取引時間に公開のニュースとして表に出て, 本当の向… |
| [test_rust](../tools/test_rust.py) | A | 軽 | 1 秒 | あなたのスキルの鈍りの確認 (一時データ, 画像生成なし). - しばらく (RUST_AFTER_DAYS) 使わないスキルは少しずつ下がる. 下がるのはこれまでの最高値の半分くらいまで - 鈍ったあと, 元の高さ (最高値) までは戻りやすい. 使っているスキルは下がらない |
| [test_saveedit](../tools/test_saveedit.py) | B | 軽 | 3 秒 | セーブエディタ (core/saveedit.py): 入れ物の一覧・読む・書き換える・消す. 書いたものは保存され, 起動し直しても残る. 無い場所・いちばん上そのものは書けない (一時データ). |
| [test_schedknow](../tools/test_schedknow.py) | A | 軽 | 4 秒 | 相手の予定の知り方の確認 (一時データ, 画像生成なし). - 遊んでいる画面 (関係性) には, 聞いた・見かけた予定だけが出る (最初は何も知らない) - 話のついでに聞ける (必ずではない. 会話・気配りのスキルが高いほど聞きやすい) - 人づて: 話している相手が知っている人の予定を聞くことがある - 職場で:… |
| [test_season](../tools/test_season.py) | B | 軽 | 35 秒 | 季節と気温 (S38. core/season.py): 一年の気温の並び・季節の表が 1 つ・服の部位ごとの暖かさ (F37)・気温 × 暑がり寒がり × 本人の選ぶ服・ アウターを羽織る割合・着せ替えの寒い断り・外出の気分 (効きすぎていない)・誘いの返事・体調の内訳. 気温は本物を使う (testclock の… |
| [test_season_link](../tools/test_season_link.py) | A | 軽 | 8 秒 | 季節と気温のつながり (S39. core/season.py の「つながり」): 行き先の季節の向き不向き (誘いの乗り気・相手が誘う所・そこでの機嫌)・ 移動と力仕事の疲れ (猛暑・極寒)・雪の遅れ・熱帯夜 (あなたの眠りと体力の戻り・相手の寝起き)・冬の日の短さで沈みやすい性格・ 贈り物の冷たいもの / 温かいも… |
| [test_season_touch](../tools/test_season_touch.py) | B | 中 | 65 秒 | 寒い日の寄り添い・相合傘・季節の話題と気遣い (S59. core/season.py の feel / day_feel・core/presence.py の feel_weight・ core/engine.py の act (ふれあいの反応)・core/topics.py の from_weather・core/… |
| [test_seen_tags](../tools/test_seen_tags.py) | A | 軽 | 0 秒 | 見えないはずの値を画面に出さない (相手の様子のタグに「べた惚れ」が出ていた). |
| [test_selfie_react](../tools/test_selfie_react.py) | B | ? |  | どの自撮りにも感想を返せる (A113. core/showoff.py の selfie_sent・ignored / core/posing.py の answer・pending_view). |
| [test_shelf](../tools/test_shelf.py) | A | ? |  | 店の棚: 特売・お勤め品 (見切り)・その日の値段・「安ければ」(A112・S136. 一時データ, 画像生成なし. 数秒). - 同じ日・同じ店・同じ品は同じ値段 (作り直した App でも. セーブに残さないくじ) / 日が変われば変わる / ワールドが違えば特売も違う - 特売は店ごとの数だけ, その店で売ってい… |
| [test_shoesin](../tools/test_shoesin.py) | B | 軽 | 3 秒 | 家の中で靴を履いてもらう (S68 = A64. core/shoesin.py). |
| [test_shogi](../tools/test_shogi.py) | A | ? |  | 将棋の決まりの芯 (core/shogi.py) の確認. |
| [test_shop](../tools/test_shop.py) | B | 軽 | 4 秒 | 店での買い物の確認 (一時データ, 画像生成なし). - 店に出かけて, 品を選び終える時間がたつと, その場で買い物が済む (知らせ). 済んだあともその場にいてよい. 帰ったときに買い直さない - 済む前に店を出れば「まだ買い物の途中だった」(何も買わない) - 出かけている先から, ほかの店へ (いまの外出の結果… |
| [test_shop_here](../tools/test_shop_here.py) | A | ? |  | 買うものリストの絞り込み (いまいる店・向かっている店で買える物) と「料理から」の逆引き (A107・S131. 一時データ, 画像生成なし. 数秒). - shop_here: 家では無し / 店にいる (支店 supermarket:2 は置いていない品を除く) / 店へ移動中 / 家へ帰る途中は無し / 誰かと… |
| [test_shopwant](../tools/test_shopwant.py) | B | 軽 | 31 秒 | 一緒にいる店でのやりとり (core/shopwant.py): 「何か欲しい？」と聞く / 相手から買ってくれる / 買う前に断る (一時データ, 画像生成なし). - 画面で聞ける (shopgift がある) = 本当に聞ける. 店にいなければ聞けない - 言うのは, その店で売っていて苦手でない品だけ. 何もい… |
| [test_showoff](../tools/test_showoff.py) | A | 中 | 77 秒 | 見せたくなる場面 (A44 段 2. core/showoff.py・core/posing.py の live / dress_show / answer). |
| [test_side_job_tire](../tools/test_side_job_tire.py) | A | 軽 | 5 秒 | 内職の疲れ (一時データ, 画像生成なし). - 休憩の縛りはない: 終えてすぐ次を始められる. 体力が足りなければ始められない - 体力は手を動かした時間ぶん (1 時間で 12 ほど). 一時停止していた間は数えない - 続けるほど減りが速い (続けて 1 時間で 2 倍). ほかのことをして休むと, 続けている疲… |
| [test_skills4](../tools/test_skills4.py) | B | 中 | 129 秒 | 家事・気配り・身だしなみ・やりくりのスキルの確認 (一時データ, 画像生成なし). - 既存のスキルと同じ伸び方・鈍り・得意不得意. 以前のデータには初期値で補う. 研鑽にも 4 つ (本は持ち物と連動) - 効き目は控えめ (スキルが高くても確定的な結果にしない): 家事 = 片付けのはかどり / 気配り = 何かあ… |
| [test_slither_history](../tools/test_slither_history.py) | A | 軽 | 7 秒 | スリザーリンクの元に戻す・やり直す・仮置き (static/puzzles.js の slState / slSetSt / slRecord / slUndoSt / slRedoSt / slTrialBegin / slTrialEndSt / slTrialDepth) の確認. 画面の側の JS なので, ヘ… |
| [test_soldout](../tools/test_soldout.py) | B | ? |  | 品切れの確認 (一時データ, 画像生成なし. 数秒). - 品切れは品ごとに一度だけ引く (個数ぶん引かない). 起きやすさは店のやり方 (places.short_rate): ふだん 2%, 安売りの店は高め - 切れた品は, その日のうちは同じ店で買い足しても切れたまま. 別の店・次の日は別 - 代わりの品は,… |
| [test_solitaire](../tools/test_solitaire.py) | A | 中 | 61 秒 | 内職のトランプの一人遊び (core/solitaire.py): 配りが解けること・手の正誤・行き先の自動選択・元に戻す・詰みの知らせ・稼ぎ. |
| [test_solo](../tools/test_solo.py) | B | 軽 | 14 秒 | 一人の時間 (休む・家事・研鑽・散歩・買い物・日記) の確認 (一時データ, 画像生成なし). |
| [test_sounds](../tools/test_sounds.py) | A | 中 | 139 秒 | 知らせの音 (A33. static/app.js の SOUND_KINDS / playSound / soundTable) を, ヘッドレスのブラウザで確かめる. |
| [test_speed](../tools/test_speed.py) | B | 軽 | 2 秒 | スピード (二人で同時に出す) の確認: 出せる札 (1 つ違い, A と K もつながる)・場札の補充・どちらも出せないときの「スピード！」・ 勝ち負け・キャラの速さの幅 (体力・眠気・機嫌)・「せーの」まで出せない・問い合わせで何も起きなければ書き込まない (一時データディレクトリ, 画像生成なし). |
| [test_spoil](../tools/test_spoil.py) | A | 軽 | 11 秒 | 食材の日持ち (S83 = A79) と家電の故障 の確認 (一時データ, 画像生成なし. 1 分かからない). - 家電: 新しいワールドも台所の家電が揃っていて, 年数 (2〜12 年) が付く. ガスコンロだけで始めた以前のセーブにも一度だけ配る. 古いほど壊れやすい (くじ). 兆しの言葉 → 壊れる / 突然… |
| [test_stage_remote](../tools/test_stage_remote.py) | B | 軽 | 0 秒 | 離れている人の画像を舞台 (メインの画面) に出さない (F: デート中に別の人から届いた自撮りが舞台に出た). |
| [test_stamina_with](../tools/test_stamina_with.py) | A | 軽 | 19 秒 | 誰かと一緒にいる間の, あなたの体力 (1.6.0). 以前はデート中も「相手のそばにいる」扱いで, 家でくつろいでいるのと同じく 1 時間に 5 ずつ回復していた. - 一緒に出かけた先で過ごしている間は回復せず, 一人で同じところにいるのと同じだけ疲れる (散歩・見て回る 2 × 場所の疲れやすさ / 買い物 2… |
| [test_stance](../tools/test_stance.py) | B | 軽 | 33 秒 | 相手の言い分に, 肯定・否定で返す (A21. core/stance.py). - 言い分 (好き・苦手・意見・相談への答え) のあるメッセージ / 電話・対面の切れ目にだけ「そうだね」「それはちょっと」が並ぶ. 言い分の無い話・以前のトーク (印が無い) には並ばない. 画面で押せる = 本当に返せる, 押せないも… |
| [test_starter_fill](../tools/test_starter_fill.py) | A | ? |  | F47: 最初の服 (wardrobe.STARTER の部品) を持っていない人に, 起動時に一度だけ足す (一時データ). |
| [test_state_keep](../tools/test_state_keep.py) | C | 重 | 3083 秒 | 状態の重ねがけ (整合性): いろいろな状態で押せるものを 1 つずつ押し, 前から続いていた状態が, 押したことで消えていないかを見る. test_state_matrix の状態と押すもの (誰かと・一人で・ゲーム・地図・電話) をそのまま使い, 状態をいくつか足す. 続いている状態: 泊まる約束・「今日はもう聞い… |
| [test_state_matrix](../tools/test_state_matrix.py) | D | 重 | 2625 秒 | 状態 × 行動の突き合わせ (整合性): いろいろな状態で, 押せるものを 1 つずつ押して, 画面で押せるものは本当にでき, 押せないものは本当にできない (ValueError) ことを確かめる. - 「誰かと」のコマンド (available の ok. 一緒にお出かけ中の移動のコマンドは, 画面と同じく /ap… |
| [test_stay](../tools/test_stay.py) | B | 軽 | 13 秒 | お泊り (core/stay.py): 夜に聞く・受けるかは仲と性格しだい・相手から言い出す・泊まると朝まで一緒・寝ても別れない・ 相手も寝る時間には寝ている・添い寝は泊まっていて親密なときだけ・あなたの家に泊める・朝になれば別れる (一時データ, 画像生成なし). |
| [test_stay_bath](../tools/test_stay_bath.py) | A | 軽 | 9 秒 | お泊りの夜 (12/06): お風呂を借りる・相手から勧める・相手もいつもの時間にお風呂へ行く・泊まった朝は起こせる・寝床の声かけ. core/stay.py の「お風呂」「相手のお風呂」の節. 一時データ, 画像生成なし. 数秒. |
| [test_stay_out](../tools/test_stay_out.py) | B | 軽 | 21 秒 | お泊り中に一人で外出 (12/06. core/stay.py の「一人で外出」). 一時データ, 画像生成なし. 数秒. |
| [test_stay_outing](../tools/test_stay_outing.py) | A | 軽 | 9 秒 | 家での約束ごとは, 二人で出かけても続く (一時データ, 画像生成なし). 以前は, 相手の家 / あなたの家から二人で出かけると「一緒にいる記録」を作り直していて, その家での約束ごとが消えていた: 泊まるのを受けてもらってから一緒に外へ出て戻ると泊まる話が無かったことになり, 頼まれた手伝いは出かけた途端に「手伝わ… |
| [test_stock](../tools/test_stock.py) | B | 軽 | 6 秒 | 常備数: 使って減って下回ると, 足りない分 (買う単位に切り上げ) が買うものリストに戻る (core/items.py の stock / restock). |
| [test_store_locked](../tools/test_store_locked.py) | A | 軽 | 3 秒 | ほかのプロセス (BOX などの同期ソフト・ウイルス対策ソフト) がファイルを一瞬つかんでいるときの読み書き. - 読み込み: 共有なしで開かれている間は待ち, 放されたら読める (以前は PermissionError で画面の取得が落ちた) - ずっと放されなければ, 待ちすぎずに PermissionError… |
| [test_street](../tools/test_street.py) | B | 軽 | 23 秒 | 出先でのばったりの確認: 顔なじみ (よく行く場所と時間帯), 段階的に知り合う, 声をかけられたときの反応と時間切れの無難な対応, 仕事中は同僚だけ (一時データ, 画像生成なし). |
| [test_street_icon](../tools/test_street_icon.py) | A | 軽 | 9 秒 | 出先で会った人の顔のアイコン: 登録キャラ (まだ無ければ作る)・登録していない人 (一度だけ作って people.json に固定し, 登録したら定義に引き継ぐ)・出先のカードの顔・画像の自動表示が切れていれば作らない. |
| [test_stress](../tools/test_stress.py) | B | 軽 | 31 秒 | ストレスを個性に合わせて効く (A61): たまる元 (時期)・ストレス耐性 (性格 × いまの状態)・外出が逆にストレスになる人 (外好き × 人の多さ × 長さ). 1 週間の推移そのものは tools/check_stress.py で数える. |
| [test_swap_after_gen](../tools/test_swap_after_gen.py) | A | 軽 | 14 秒 | 「裏で描いた画像に切り替える」(images.swap_after_gen) が, 画像を出すどの経路でも効くかの確認 (F23). |
| [test_table](../tools/test_table.py) | B | 軽 | 41 秒 | 卓 (3 人以上のゲームの土台. S22 / A27・A28) と 4 人麻雀 (雀魂の段位戦の決まり. S23・S24 / A29). |
| [test_tailnet](../tools/test_tailnet.py) | B | 軽 | 2 秒 | Tailscale で外から開けるようにする (設定のスイッチ. core/tailnet.py). 本物の tailscale は呼ばない (コマンドの呼び出しを差し替えて, 出力の読み方と呼ぶ引数を確かめる). - 入っていない / サインインしていない / 止まっている / HTTPS が有効でない: それぞれ理… |
| [test_talk_once](../tools/test_talk_once.py) | A | ? |  | 会話の中で振ったとき, 相手の答えが画面に 1 回だけ, 考える間のあとに出ること (F29): ヘッドレスのブラウザで画面を動かす. |
| [test_talk_pitch](../tools/test_talk_pitch.py) | B | 軽 | 10 秒 | 会話モードの S56 (A55 + A56): 答えるまでの間・相手の様子・自動の返し (生返事)・沈んだ話への励ます / 共感する・ 会話の中で振る (外の「話しかける」と同じ判定で, 話は続く)・話がかぶったとき・相手から話しかけてきて会話になる (一時データ). |
| [test_task_marks](../tools/test_task_marks.py) | A | 軽 | 3 秒 | 内職の印 (一時データ, 画像生成なし). - 画面の側の印 (ピクロスの×・？・旗・数独のメモ) は, やりかけと一緒に残り, 再起動・読み込み直しのあとも戻る |
| [test_task_pause](../tools/test_task_pause.py) | B | 軽 | 5 秒 | 内職の一時停止: 一時停止のあいだは家でのこと (家事・研鑽など) ができ, 出かける・仕事に行くのは内職を終えてから. ほかのことの途中・家にいないときは再開できない. 開くだけなら一時停止のまま. |
| [test_taste](../tools/test_taste.py) | B | 中 | 111 秒 | ご飯を作ってあげる (S55 = A54 段 1 + A66) と, レシピの目安の時間 (A73) の確認 (一時データ, 画像生成なし). - 好み: キャラ id・性格から毎回同じ. キャラごとに違う. 好物 2・苦手 0〜2 (重ならない). 味付けは濃さ・辛さの 2 軸 - 献立の欄: 二人ぶんの食材が無いと… |
| [test_thanks_vary](../tools/test_thanks_vary.py) | A | ? |  | お礼と謝罪のバリエーション (A119). - 働きかけでしてくれたこと (お茶 tea → 飲み物を淹れてくれた・気づかい msg_cold → 気づかってくれた) を受けると, お礼の心当たりになる. 「あとで」なら心当たりにならない - 家に上げてくれた (bonds.start の visit)・泊めてくれた… |
| [test_together](../tools/test_together.py) | B | ? |  | 一緒にお風呂・一緒に寝る (A101): 泊まっている夜 (相手の家・あなたの家) と同居の家で, 誘う / 誘われる. core/stay.py の together_why・together_done・allows (添い寝), clean.bathed, presence の willing, intimscen… |
| [test_told_thanks](../tools/test_told_thanks.py) | A | 軽 | 5 秒 | お礼「話してくれた」の心当たり (残件 F8). 以前は, 心当たりを残すのが誕生日を教えてもらったときだけで, 近況や出来事を話してもらった直後にお礼を言っても 「何のお礼？ 覚えがない」と返っていた. - 「最近どう？」に出来事を話してくれた → 心当たりが残る. 特に変わりないとき (話していない) は残らない… |
| [test_topics](../tools/test_topics.py) | B | 軽 | 3 秒 | 話題のたくわえ (core/topics.py): 話題の元・相手が乗るか (好み・隠れた好み・飽き・前も聞いた・知ってる・思い出話)・ 会って / メッセージで振る・以前のセーブから拾う・古い話題は消える. |
| [test_touch](../tools/test_touch.py) | A | 中 | 122 秒 | ふれあい方を増やす (S57. defaults/actions.json の touch を持つ行動・core/engine.py の touch_feel / touch_ng・ core/wardrobe.py の accept の bonus・defaults/approaches.json の arm_lin… |
| [test_traitvar](../tools/test_traitvar.py) | B | 軽 | 4 秒 | 性格の値の個体差 (A60. core/traitvar.py・engine.App.traits). |
| [test_transfer](../tools/test_transfer.py) | A | 軽 | 12 秒 | セーブの書き出し・読み込み (core/transfer.py) の確認 (一時データ, 画像生成なし). |
| [test_transit](../tools/test_transit.py) | B | 軽 | 48 秒 | 路線と時刻表・経路探索 (A8. core/transit.py と geo.routes). |
| [test_travel_stop](../tools/test_travel_stop.py) | A | ? |  | 移動を着く前にやめたときの, 乗り物の置き場所と運賃 (core/presence.py _stop_travel・core/geo.py ride_home. 12/18 の不具合) (一時データ). |
| [test_tv](../tools/test_tv.py) | B | 軽 | 4 秒 | テレビ (S61 段 2. core/tv.py): 時間帯の番組表・連続ドラマ・一人で観る・一緒に観る・相手が観た番組の話. |
| [test_typing](../tools/test_typing.py) | A | 軽 | 2 秒 | 内職のタイピング (データ入力): ローマ字の打ち方の揺れ (core/romaji.py)・辞書・出題・当て直し・稼ぎ・設定で足す語・文 (一時データ). |
| [test_units](../tools/test_units.py) | B | 軽 | 6 秒 | 回分の品の確認 (12/04): 1 回で丸ごと使っていた洗剤・お茶っ葉・コーヒー豆・風邪薬・クッキーを回分にした. |
| [test_visit](../tools/test_visit.py) | A | 軽 | 4 秒 | 相手の家にいるとき (core/visit.py): お客の立場でできること・頼まれごとの手伝い (一時データ, 画像生成なし). - 台所・お風呂・寝かしつけなど家主のすることはできない. 話す・ふれあう・一緒に遊ぶ・帰るはできる - 頼まれごとの約束で着いても, すぐには始まらない. 「始める」で取りかかる - 手… |
| [test_visit_fam](../tools/test_visit_fam.py) | B | 中 | 134 秒 | 家に上がる慣れ (core/visit.py の home_fam): 上がるたびに増え (増えるほど増えにくい), 間が空くと薄れ, 断られると減る. 慣れているほど約束なしに訪ねても迎えてもらいやすい. 一度も上がったことがなければ, かなり迎えてもらいにくい. 慣れていても断られることは残る. 以前のセーブは一度… |
| [test_visit_now](../tools/test_visit_now.py) | A | 中 | 81 秒 | スマホで「今から家に行っていい？」(残件 A25. 一時データ, 画像生成なし). - 聞けるのは家に行ける仲の, 離れている相手だけ (連絡先・同居・そばにいる・返事待ち・近くに約束があると, 理由つきで押せない) - 返事はいつものメッセージの時間差. 受けるかは, 読んだときの相手の都合・時間帯・機嫌・仲で決まる… |
| [test_visitmark](../tools/test_visitmark.py) | B | 軽 | 6 秒 | 来客の跡 (A68. core/visitmark.py): あなたの家に別の人が来た跡に, あとから来た人・同居相手が気づく (一時データ, 画像生成なし). |
| [test_wardrobe](../tools/test_wardrobe.py) | A | 軽 | 25 秒 | 服の一覧と持っている服 (core/wardrobe.py): 移行・着せ替えの一覧・大胆な服の受け入れ・服のプレゼント・本人の服選び・ 本人が服を買う・サンプル画像. |
| [test_waves](../tools/test_waves.py) | B | 軽 | 13 秒 | 相手の関心の揺らぎ (core/waves.py): 時期 (生活の波) と新鮮さ, 今ある仕組みへの効き. |
| [test_weather_lines](../tools/test_weather_lines.py) | A | 軽 | 7 秒 | 天気を口にするセリフと, その時の天気の突き合わせ (一時データ). |
| [test_world_shops](../tools/test_world_shops.py) | B | 軽 | 11 秒 | 町のくじの店 (ワールドごとに店の数と場所が変わる) の確認 (一時データ, 画像生成なし). - くじ: ワールドごとに一度だけ引いて geo.json の shops に残す. 開き直し・再起動・切り替えで引き直さない. 以前のワールドは次に開いたときに一度だけ - 表: いまのワールドの店だけが行き先の表・一覧… |
| [test_worlds](../tools/test_worlds.py) | A | 軽 | 5 秒 | ワールド別セーブとキャラ同士の関係の確認 (一時データ, 画像生成なし). |
| [test_yn_late_sorry](../tools/test_yn_late_sorry.py) | B | 軽 | 15 秒 | はい・いいえで答える返し (「肯定する」「否定する」. core/react.py) と, 遅れて来た相手の謝り (許す / まだ許さない. core/quarrel.py). - 「観た？」「何かあった？ 返事がいつもと違うから……」(文の途中の問いも) には「肯定する」「否定する」が並ぶ (相手の言い分が無くても)… |
