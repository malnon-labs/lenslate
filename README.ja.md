<p align="center">
  <img src="packaging/lenslate.svg" alt="lenslate" width="112">
</p>

<h1 align="center">lenslate</h1>

<p align="center">
  読めない言語のゲームを、Linux と Windows で遊ぶ。<br>
  lenslate は画面の文字を読み取り、訳文をそのまま原文の上に重ねて表示します。処理はすべて自分の PC の中です。
</p>

<p align="center">
  <a href="LICENSE"><img alt="ライセンス: GPL-3.0-or-later" src="https://img.shields.io/github/license/malnon-labs/lenslate"></a>
  <a href="https://github.com/malnon-labs/lenslate/releases/latest"><img alt="最新版" src="https://img.shields.io/github/v/release/malnon-labs/lenslate"></a>
  <img alt="対応環境：Linux と Windows" src="https://img.shields.io/badge/platform-Linux%20%7C%20Windows-informational">
</p>

<p align="center">🇬🇧 <a href="README.md">English</a> · 🇨🇳 <a href="README.zh-CN.md">简体中文</a> · 🇧🇷 <a href="README.pt-BR.md">Português (Brasil)</a> · 🇪🇸 <a href="README.es.md">Español</a> · 🇯🇵 <b>日本語</b> · 🇰🇷 <a href="README.ko.md">한국어</a> · 🇷🇺 <a href="README.ru.md">Русский</a></p>

<p align="center"><img src="screenshots/hero.png" alt="日本語の RPG の会話と、同じ画面に lenslate の英語ボックスを重ねたもの" width="900"></p>
<p align="center"><sub><a href="https://www.freem.ne.jp/win/game/35454">リゲルと3つの魔魂石</a> （日本語のみのフリー RPG）。PC 上の PLaMo 3 Translate で翻訳。</sub></p>

lenslate は、日本語に翻訳されていないゲームのためのツールです。🇬🇧 英語、🇨🇳 中国語、🇰🇷 韓国語、🇷🇺 ロシア語などのゲームを日本語で、また 🇯🇵 日本語だけのゲームをほかの言語で遊べます。漫画、コミック、スクリーンショットにも使えます。
ゲームを一度クリックする（または文字の部分だけを囲む）と、遊んでいる間ずっと翻訳し続けます。メニュー、会話、アイテムの説明が、同じ場所にあなたの言語で表示されます。Google レンズのリアルタイム版のようなものです。

**まず Linux のために作られ**、今は Windows でも動きます。Windows には似たツールがすでにいくつもあります。lenslate は Linux デスクトップ（現在は Wayland の KDE Plasma と X11 デスクトップ）向けに作られていて、Wayland でもフルスクリーンのゲームの上にボックスを表示します。

- **訳文は原文の上に。** 別ウィンドウも字幕バーもありません。それぞれの文字に、同じ場所・ほぼ同じ大きさで訳文のボックスが付きます。
- **プライベート。自分の PC で動作。** 読み取りも翻訳も自分の PC で行います。アカウントは不要で、準備が済めばインターネットも不要です。オンライン翻訳（Google、DeepL など）も使えますが、自分でオンにするまではオフです。
- **グラフィックボードがなくても使えます。** 小さな翻訳モデルが CPU で動きます。グラフィックボードがあれば、ローカルの AI 翻訳モデルがより自然な会話に訳し、前のセリフも読んで話し手を判断します。
- **自動で追従。** 約 1 秒ごとに、画面の変わった部分だけを読み直します。一度訳した行は覚えているので、前に見たメニューはすぐに表示されます。
- **一度直せば、ずっとそのまま。** 訳文やキャラクター名を直すと、それ以降はあなたの訳が使われます。
- **本、コミック、文書も。** ファイル（EPUB、CBZ、DOCX、字幕など）を渡すと、隣に翻訳済みのコピーができます。テキストの貼り付けもできます。
- **Web ページの画像も。** 試験的な Firefox 拡張機能が、漫画やバナーの中の文字を翻訳します。[設定方法](docs/USAGE.md#browser-extension-experimental)（英語）。
- **ゲームプラグイン（任意）。** Unity、RPG ツクール MV/MZ、Ren'Py のゲームでは、画面の上ではなくゲームの中で翻訳することもできます。
- **対応言語：** 🇯🇵 🇨🇳 🇬🇧 🇰🇷 🇷🇺 🇪🇸 🇧🇷。どの言語からどの言語へも翻訳できます。[言語](#言語)をご覧ください。

> **現状：** 初期のバージョンです。試した環境はまだ少なく、荒削りなところがあります。うまくいかないことがあれば[お知らせください](#問題の報告)。このページはネイティブスピーカーによる確認をまだ受けていません。修正を歓迎します。

| | 環境 |
| --- | --- |
| **実際のゲームで確認済み** | KDE Plasma 6（Wayland）· X11（Linux Mint 22 Cinnamon）· 2 画面と 125% 表示 |
| **新規：Windows 10 / 11** | 今のところ 1 台のみ（Windows 11、Radeon RX 580）。バージョン 0.6 で日本語のゲーム 3 本をウィンドウとフルスクリーンで翻訳。バージョン 0.7 はまだ試していません。NVIDIA・Intel のグラフィックボードと 2 画面も未確認です |
| **一部確認済み** | niri（KDE の中で、テスト画像のみ）· ほかの Wayland デスクトップでの画面共有（KDE でのみ確認）· ゲームプラグイン（RPG ツクール MZ は実際のゲーム 1 本、Unity と Ren'Py はテスト用フォルダーのみ）· ブラウザー拡張機能（Fedora の Firefox のみ）· インストーラー（Fedora、Debian、Ubuntu、Arch、openSUSE のコンテナ） |
| **未確認** | Hyprland · Sway · 排他的フルスクリーンのゲーム |
| **まだ使えません** | Wayland の GNOME（ボックスを表示できません） |

## 言語

<table>
  <tr><td align="center"><img src="screenshots/ja-en.png" width="760" alt="日本語 → 英語"><br>🇯🇵 日本語 → 🇬🇧 英語<br><sub>PLaMo 3 Translate (グラフィックボード)</sub></td></tr>
  <tr><td align="center"><img src="screenshots/zh-en.png" width="760" alt="中国語 → 英語"><br>🇨🇳 中国語 → 🇬🇧 英語<br><sub>Gemma 4 E2B (グラフィックボード)</sub></td></tr>
  <tr><td align="center"><img src="screenshots/en-pt.png" width="760" alt="英語 → ポルトガル語（ブラジル）"><br>🇬🇧 英語 → 🇧🇷 ポルトガル語（ブラジル）<br><sub>OPUS (CPU、グラフィックボードなし)</sub></td></tr>
</table>

| 読み取れる言語 | 🇯🇵 日本語 · 🇨🇳 中国語（簡体字・繁体字）· 🇬🇧 英語 · 🇰🇷 韓国語 · 🇷🇺 ロシア語 · 🇪🇸 スペイン語 · 🇧🇷 ポルトガル語。ほかに試験的な 14 言語 |
| --- | --- |
| **翻訳先の言語** | 🇬🇧 英語 · 🇨🇳 中国語（簡体字）· 🇪🇸 スペイン語 · 🇧🇷 ポルトガル語（ブラジル）· 🇯🇵 日本語 · 🇰🇷 韓国語 · 🇷🇺 ロシア語。ほかに試験的な 55 言語 |

- **グラフィックボードの AI モデル、またはオンライン翻訳なら、** 読み取れるどの言語からもほかのどの言語へも翻訳できます。1 つのモデルですべての組み合わせに対応します。標準の Gemma は全言語に対応。PLaMo はポルトガル語に対応せず、日本語 ↔ 英語が最も得意です。
- **グラフィックボードがない場合は、** 小さな CPU 用モデルが主要 7 言語と英語の間（および英語から試験的な 20 言語へ）を翻訳します。ほかの組み合わせは英語を経由して 2 段階で訳します。直訳調で、単語だけの文字は苦手です（メニューの言葉は用意済みの一覧から取ります）。AI モデルのほうが自然です。

## いろいろな文字

会話だけではありません。メニュー、ステータス画面、アイテムの説明、コミック、映像に焼き込まれた字幕にもボックスが付きます。

<table>
  <tr><th>原文</th><th>lenslate を使うと</th></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/sts-stats-en.png" width="400" alt="ステータス画面, 英語"></td>
    <td align="center" valign="middle"><img src="screenshots/sts-stats-en-zh.png" width="400" alt="ステータス画面, 中国語"></td>
  </tr>
  <tr><td colspan="2" align="center">ステータス画面: 🇬🇧 英語 → 🇨🇳 中国語<br><sub>Gemma 4 E2B (グラフィックボード)</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/sts-settings-en.png" width="400" alt="メニュー, 英語"></td>
    <td align="center" valign="middle"><img src="screenshots/sts-settings-en-pt.png" width="400" alt="メニュー, ポルトガル語（ブラジル）"></td>
  </tr>
  <tr><td colspan="2" align="center">メニュー: 🇬🇧 英語 → 🇧🇷 ポルトガル語（ブラジル）<br><sub>OPUS (CPU、グラフィックボードなし)</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/comic-ja.jpg" width="400" alt="コミック, 日本語"></td>
    <td align="center" valign="middle"><img src="screenshots/comic-ja-en.jpg" width="400" alt="コミック, 英語"></td>
  </tr>
  <tr><td colspan="2" align="center">コミック: 🇯🇵 日本語 → 🇬🇧 英語<br><sub>PLaMo 3 Translate （グラフィックボード）。<a href="https://www.peppercarrot.com">Pepper&amp;Carrot</a>, David Revoy, CC-BY 4.0</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/video-ja.jpg" width="400" alt="再生中の動画の字幕, 日本語"></td>
    <td align="center" valign="middle"><img src="screenshots/video-ja-en.jpg" width="400" alt="再生中の動画の字幕, 英語"></td>
  </tr>
  <tr><td colspan="2" align="center">再生中の動画の字幕: 🇯🇵 日本語 → 🇬🇧 英語。約 1 秒遅れで表示<br><sub>PLaMo 3 Translate （グラフィックボード）。<a href="https://durian.blender.org">Sintel</a> © Blender Foundation, CC-BY 3.0</sub></td></tr>
</table>

## ダウンロードとインストール

**Windows 10 / 11：** [リリースページ](https://github.com/malnon-labs/lenslate/releases/latest)の `lenslate-<バージョン>-setup.exe`（約 200 MB）を実行します。自分のユーザーにだけインストールされ、管理者権限は不要です。コード署名がないため、Windows が一度確認することがあります。*詳細情報* > *実行* を選んでください。スタートメニューに **lenslate** が追加され、ショートカットキーも設定されます。新しいインストーラーを実行すると更新され、削除は Windows の *設定 > アプリ* から行えます。

**Linux：** [リリースページ](https://github.com/malnon-labs/lenslate/releases/latest)から `lenslate-<バージョン>.tar.gz`（約 6 MB）をダウンロードし、次を実行します。

```sh
tar xf lenslate-*.tar.gz && cd lenslate-*/
./install.sh
```

足りないものはディストリビューションのパッケージから追加されます（パスワードを求めるのはその時だけです）。アプリメニューに **lenslate** が入り、KDE ではショートカットキーも設定されます。`./install.sh --uninstall` で削除できます。git を使う場合：`git clone https://github.com/malnon-labs/lenslate.git && cd lenslate && ./install.sh`。

ダウンロードを確認するには、同じリリースの `.sha256` ファイルを同じフォルダーに置き、`sha256sum -c lenslate-*.tar.gz.sha256` を実行します。Windows では PowerShell の `Get-FileHash lenslate-*-setup.exe` の結果と比べてください。

**インストール不要：AppImage。** 同じページに、そのまま動く `lenslate-<バージョン>-x86_64.AppImage`（約 360 MB）と、🇯🇵→🇬🇧、🇨🇳→🇬🇧、🇬🇧→🇧🇷 の翻訳モデル入りでインターネットのない PC でも使える `lenslate-<バージョン>-offline-x86_64.AppImage`（約 1.5 GB）があります。実行権限を付けて（`chmod +x lenslate-*.AppImage`）起動します。KDE の Wayland では、ボックスの表示にディストリビューションの Python Qt パッケージが必要です（足りないものは表示されます）。

**自分の環境で動く？** **KDE Plasma 6（Wayland）**、**X11 デスクトップ**（Linux Mint 22 Cinnamon）、**Windows 11** の PC 1 台（バージョン 0.6）で確認しています。Linux 用インストーラーは Fedora、Arch、Debian 13+、Ubuntu 25.04+、openSUSE、Linux Mint 22 に対応しています。デスクトップごとの詳細：[docs/CAPTURE.md](docs/CAPTURE.md)（英語）。

## はじめての翻訳

1. アプリメニュー（Windows ではスタートメニュー）から **lenslate** を起動します。初回は 1 ページだけの設定画面で、何を翻訳するか、どの言語からどの言語へかを選びます。ダウンロードの大きさは、始める前に表示されます。
2. ゲームを開き、lenslate のウィンドウでゲームの名前をクリックします。または **範囲を選ぶ…** を押してからゲームをクリックします。ゲーム全体が翻訳され、ウィンドウを動かしても訳文がついていきます。必要な文字の部分だけを囲むこともできます。
3. 訳文が上に表示されます。**自動** をオンにすると遊んでいる間ずっと更新され、**ボックス** で表示・非表示を切り替えられます。

<sub>ゲーム中はキー 1 つで足ります。Ctrl+Alt+Z を押すと何を翻訳するかを尋ね、その後は翻訳のオフとオンを切り替えます。Ctrl+Alt+X は画面を読み直します。Windows と KDE では自動で設定されます。ほかのデスクトップは[ガイドのショートカットの項目](docs/USAGE.md#hotkeys-and-commands)（英語）をご覧ください。</sub>

## 画面の紹介

<table>
  <tr>
    <td align="center"><img src="screenshots/translate-page.png" alt="遊ぶときに必要なもの：最新の行、言語、スイッチ" width="380"><br>遊ぶときに必要なもの：最新の行、言語、スイッチ</td>
    <td align="center"><img src="screenshots/books-page.png" alt="ファイルから：本、コミック、文書、字幕" width="380"><br>ファイルから：本、コミック、文書、字幕</td>
  </tr>
  <tr>
    <td align="center"><img src="screenshots/names.png" alt="キャラクター名をいつも同じ訳に" width="380"><br>キャラクター名をいつも同じ訳に</td>
    <td align="center"><img src="screenshots/game.png" alt="マップ上の物語の文字をその場で翻訳" width="380"><br>マップ上の物語の文字をその場で翻訳</td>
  </tr>
</table>

すべての機能：[docs/FEATURES.md](docs/FEATURES.md)（英語）。lenslate のウィンドウは日本語でも表示できます（ネイティブスピーカーによる確認はまだです）。

<sub>スクリーンショットのゲーム名とアートはそれぞれの権利者のもので、lenslate の説明のためだけに掲載しています：Risk of Rain 2（Hopoo Games / Gearbox）、Slay the Spire 2（Mega Crit）、<a href="https://www.freem.ne.jp/win/game/35454">リゲルと3つの魔魂石</a>（Chie 氏作。紹介のためのスクリーンショットは規約で認められています）。コミック：Pepper&amp;Carrot、David Revoy（CC-BY 4.0）。映画：Sintel © Blender Foundation（CC-BY 3.0）。</sub>

## lenslate と、ゲームファイルを翻訳するツールの違い

[RuneTranslate](https://runetranslate.itch.io/runetranslate) や Translator++ のようなツールは、ゲームのファイルを書き換えて翻訳します。翻訳は遊ぶ前に一度だけです。ゲームのエンジンが対応していれば、遊んでいる間に余分なものが動かないので、そちらのほうが快適です。

lenslate はゲームに手を加えません。エンジンが対応していないとき、ファイルを変えられない・変えたくないとき、ゲーム以外のものを翻訳したいときに使ってください。その代わり、遊んでいる間に CPU かグラフィックボードで読み取りと翻訳が動きます。

一部のエンジンでは逆の方法も使えます。任意の**ゲームプラグイン**が、**Unity**（XUnity.AutoTranslator 経由）、**RPG ツクール MV / MZ**、**Ren'Py 7 / 8** のゲームの*中*で翻訳します。RPG ツクールのゲームは前もって全文を翻訳しておくこともでき、どの行もすぐに表示されます。ゲームのプログラム自体は変更されません。遊んでいる間は lenslate のサーバー（`lenslate serve`）を動かしておく必要があり、動いていないとゲームは元の言語のままです。変更したファイルはすべてバックアップされ、`lenslate hook remove` で元に戻せます。[手順](docs/USAGE.md#hooks-translation-inside-the-game-no-screen-reading)（英語）。

## 知っておくとよいこと

- **初回はダウンロードがあります。** 読み取りモデルと翻訳モデルは一度だけ取得します（1 つの言語の組み合わせで約 1 GB）。
- **飾り文字**（ロゴ、光る文字、縁取りのあるタイトル）はよく読み間違えます。普通のメニューや会話はよく読めます。
- **一部の AI モデルは個人利用のみです。** PLaMo と Sugoi は個人・非商用なら無料です。ライセンスはダウンロードの画面に表示されます。一覧：[NOTICE.md](NOTICE.md)（英語）。
- **0.7 の新機能：** 7 言語の間でどの組み合わせも翻訳でき、試験的な 55 言語も追加。本、コミック、文書、貼り付けたテキスト。漫画の吹き出しを列ごとに読み取り。1 つのキーですべて操作。1 ページの初期設定と、よりシンプルなウィンドウ。[変更履歴](CHANGELOG.md)（英語）。

## 問題の報告

不具合を見つけたら [issue を作成](https://github.com/malnon-labs/lenslate/issues/new/choose)し、何が起きたか、どうなるはずだったか、どのゲームかを書いてください（できれば英語で。日本語でもかまいません）。*メニュー > ヘルプ > デバッグ情報をコピー* の内容も貼り付けてください。バージョン、環境、主な設定が入っていて、読み取った文字やゲーム名は含まれません。いちばん役に立つのはデバッグ記録です：[作り方](docs/USAGE.md#troubleshooting--contributing)（英語）。ゲームのスクリーンショットが入っているので、添付する前に中身を確認してください。まったく動かない場合は `lenslate selftest` の出力も付けてください。セキュリティの問題は [SECURITY.md](SECURITY.md) をご覧ください。

## もっと詳しく（英語）

- [使い方](docs/USAGE.md)：すべてのコマンド、設定、翻訳モデル、ゲームプラグイン。
- [機能](docs/FEATURES.md) · [プライバシー](docs/PRIVACY.md)：何がインターネットに出て、何が PC に残るか。アカウントもテレメトリーもありません。
- [デスクトップごとの画面の取り込み](docs/CAPTURE.md) · [ダウンロードするもののライセンス](NOTICE.md) · [協力する](CONTRIBUTING.md)

## ライセンス

[GPL-3.0-or-later](LICENSE).
