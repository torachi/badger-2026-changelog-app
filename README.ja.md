# GitHub Universe 2026 バッジ用 GitHub Changelog アプリ

[GitHub Universe 2026 バッジ](https://github.com/badger/home)（Pimoroni Tufty 2350 の派生機）で [GitHub Changelog](https://github.blog/changelog/) を読むアプリです。40cm ほど離れても読める大きさで1記事ずつ表示し、サイネージのように自動でスクロールして次の記事へ進ませることもできます。Copilot のモデルに関する記事と廃止（Retired）の記事を先頭に並べ、記事ごとに GitHub の Issue ラベル風の印を付けます。QR コードを読み取れば、スマホで記事全文を開けます。

[English README](README.md)

| 記事（自動モード＝サイネージ） | 数秒後 |
| --- | --- |
| ![トップ記事としてモデル廃止を表示](docs/signage.png) | ![同じ記事の本文がスクロールした状態](docs/signage-scroll.png) |
| **記事（手動でスクロール）** | **記事一覧** |
| ![手動でスクロールした記事](docs/story.png) | ![モデル関連の記事が先頭に並んだ一覧](docs/list.png) |
| **設定** | |
| ![設定：更新、表示する記事、起動時の画面、表示時間、タイムゾーン、ラベル](docs/settings.png) | |

<sub>2026年12月21日（UTC+9）に実機で撮影した画面です。</sub>

## 主な機能

- **3つの画面**：設定、記事一覧、記事が左右に並んでいます。操作は上下左右と Select だけで行います。
- **タイムゾーンの自動設定**：バッジのグローバル IP アドレスから時差を調べます（ipwho.is、使えないときは ipapi.co）。「今日」「昨日」が現地時間になります。
- **記事とサイネージを1つに**：記事は25ピクセルの見出し、16ピクセルの本文（全文）、隅の QR コードで表示します。上下で本文をスクロールし、上か下を長押しするとサイネージ（自動モード）になります。本文は最終行が上端に届くまで自動でスクロールし、次の記事へ進みます。
- **注目記事を先頭に**：今日と昨日の記事のうち、Copilot のモデル関連（追加・変更・廃止）、次に廃止（Retired）の記事を先頭に並べます。モデル関連かどうかは、Copilot ラベルが付いていて、タイトルにモデル名（Claude、GPT、Gemini など）があるか、本文に「Model」の表があるかで判定します。
- **GitHub 風のラベル**：フィードの種類に応じて NEW（Release）、IMPROVED（Improvement）、RETIRED（Retired）を表示します。モデル関連には MODEL を付け、製品ラベル（Copilot、Actions など）も表示します。
- **Watched と All**：見たいラベルを設定画面でチェックします（最初は Copilot と Actions）。
- **直近7日分を取得**：取得する範囲は設定で選べます（今日と昨日・3日・7日・14日。最初は7日）。フィードは1ページ10件なので、範囲を満たすまで古いページを読みます。7日分は4ページ・40件で、バッジで約25秒でした（2026年12月）。上限は12ページ・120件で、範囲内が10件未満のときも最新10件は残します。
- **昨日のまとめ**：画面下に、昨日（設定したタイムゾーン基準）の追加・改善・廃止の件数とモデル関連の件数を表示します。
- **読みやすい本文**：箇条書きを残し、表は1行ずつカードにして表示します。モデル廃止の表なら「Kimi K3」の下に「Deprecation date: 2026-12-18」「Suggested alternative: Kimi K3.1 Pro」と並びます。
- **QR コード**：記事ごとにバッジ上で生成します（`image.qr`）。
- **オフラインでも表示**：最後に取得した記事を `/state` に保存しています。ダウンロード中も操作できます。フィード（1ページ約40KB、バッジで約6秒）はフレームの合間に512バイトずつ読み、届いた分から解析します。

## 必要なもの

- GitHub Universe 2026 バッジ（2026年10月版以降のファームウェア。2026-10-13ビルド、MicroPython 1.29.0-preview で動作を確認しています）
- バッジの Wi-Fi 設定（設定アプリ、または USB 経由で `secrets.py` に記入）
- `blog.github.com`、NTP サーバー、`ipwho.is` または `ipapi.co`（タイムゾーンの自動取得用。バッジのグローバル IP アドレスがこれらのサービスに送られます。設定でタイムゾーンを固定すると使いません）へのインターネット接続
- PC に `mpremote`（`python3 -m pip install mpremote`）

## インストール

バッジの `/system` はシリアル REPL からは読み取り専用なので、USB マスストレージモードでインストールします。

```bash
git clone https://github.com/torachi/badger-2026-changelog-app.git
cd badger-2026-changelog-app
python3 -m mpremote devs                    # バッジを探す（例: /dev/cu.usbmodemXXXX）
PORT=/dev/cu.usbmodemXXXX               # devs で表示されたパス
python3 -m mpremote connect "$PORT" exec "import powman; powman.reset_into_msc()"
```

コマンドは `Device not configured` で終わります。これはバッジがマスストレージモードで再起動したためです。`BADGER` ボリューム（macOS では `/Volumes/BADGER`）が現れたら、次を実行します。

```bash
cp -R changelog /Volumes/BADGER/apps/
diskutil eject /Volumes/BADGER              # そのあとバッジをリセット
```

バッジのメニューから **changelog** を開きます。

**メニューのアイコン（任意）**：2026年10月版の標準メニューは内蔵アイコンしか描かないため、このアプリは汎用アイコンで表示されます。badger/home には各アプリの `icon.png` を描くよう修正したメニューがあります。使う場合は、同じマスストレージのセッション中に [`badge/apps/menu/app.py`](https://github.com/badger/home/blob/main/badge/apps/menu/app.py) を `/Volumes/BADGER/apps/menu/app.py` にコピーしてください。元のファイルは先にバックアップしてください。

## 使い方

画面は記事一覧、記事、設定の3つです。操作は上下左右と Select だけで、Back と Menu のタッチパッドは使いません。

| ボタン | 記事一覧 | 記事 | 設定 |
| --- | --- | --- | --- |
| 上 / 下（短押し） | 移動（長押しで連続） | 本文をスクロール。自動モード中はその位置で止める | 移動 |
| 上 / 下（0.8秒長押し） | - | 自動モード（サイネージ）を開始 | - |
| 左 | 設定を開く | 記事一覧に戻る | 戻る（メイン画面では閉じる） |
| 右 | 記事を開く | - | 開く・選ぶ・切り替える |
| Select（短押し） | 記事を開く | - | 右と同じ |
| Select（1秒長押し） | スクリーンショット | スクリーンショット | スクリーンショット |
| Home | バッジのメニューに戻る | | |

設定・記事一覧・記事は左右に並んでいて、左右ボタンで行き来します。スクリーンショットは `/changelog_screen.raw` に保存し、ファイルパスを5秒間表示します。

起動時は、自動モードの記事画面か記事一覧のどちらかで始まります（設定の Start screen）。自動モード中は画面下に AUTO と、次の記事までの残り時間のバーが出ます。1記事は最短でも設定の表示時間（最初は12秒）表示し、本文が長いときは最終行が上端に届くまでスクロールしてから次へ進みます。

設定のメイン画面には、今すぐ更新（Refresh now）と、選択肢のある項目が並びます。選択肢のある項目はそれぞれサブ画面で選びます：表示する記事（Stories：Watched / All）、ウォッチするラベル（Watched labels：チェックで複数選択）、取得する範囲（Fetch：今日と昨日・3日・7日・14日）、起動時の画面（Start screen：サイネージ / 記事一覧）、1記事の最短表示時間（Story time：8・12・20・30秒）、タイムゾーン（Time zone：Auto で6時間ごとに自動取得、または UTC からの時差を固定）。

アプリは起動時と、開いている間は30分ごとにフィードを取得します。設定した範囲をカバーするのに必要なときだけ、古いページも取得します。表示は英語です。バッジのフォントで描けない文字は置き換えます。

## 開発

```bash
python3 -m unittest discover -s tests -v   # フィード解析、並び順、昨日のまとめ、日付計算
python3 tools/build_icon.py                # メニューアイコンを描き直す
```

テストは `tests/fixtures/` に保存したフィードを使います。標準ライブラリだけで動きます。

## ライセンス

[MIT](LICENSE)。フィードの内容の権利は GitHub に帰属します。
