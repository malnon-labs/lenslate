<p align="center">
  <img src="packaging/lenslate.svg" alt="lenslate" width="112">
</p>

<h1 align="center">lenslate</h1>

<p align="center">
  在 Linux 和 Windows 上玩看不懂语言的游戏。<br>
  lenslate 读取屏幕上的文字，并把译文直接覆盖在原文上——全部在你自己的电脑上完成。
</p>

<p align="center">
  <a href="LICENSE"><img alt="许可证：GPL-3.0-or-later" src="https://img.shields.io/github/license/malnon-labs/lenslate"></a>
  <a href="https://github.com/malnon-labs/lenslate/releases/latest"><img alt="最新版本" src="https://img.shields.io/github/v/release/malnon-labs/lenslate"></a>
  <img alt="平台：Linux 和 Windows" src="https://img.shields.io/badge/platform-Linux%20%7C%20Windows-informational">
</p>

<p align="center">🇬🇧 <a href="README.md">English</a> · 🇨🇳 <b>简体中文</b> · 🇧🇷 <a href="README.pt-BR.md">Português (Brasil)</a> · 🇪🇸 <a href="README.es.md">Español</a> · 🇯🇵 <a href="README.ja.md">日本語</a> · 🇰🇷 <a href="README.ko.md">한국어</a> · 🇷🇺 <a href="README.ru.md">Русский</a></p>

<p align="center"><img src="screenshots/hero.png" alt="一款日文 RPG Maker 游戏的对话，以及覆盖了 lenslate 英文译文的同一画面" width="900"></p>
<p align="center"><sub><a href="https://www.freem.ne.jp/win/game/35454">リゲルと3つの魔魂石</a>（一款只有日文的免费 RPG），由 PLaMo 3 Translate 在本机翻译。</sub></p>

lenslate 适合那些还没有你的语言版本的游戏：🇯🇵 只有日文的独立游戏和同人游戏、🇨🇳 中文游戏，以及给 🇧🇷 巴西和葡语玩家的英文游戏。
它也能用于漫画和截图。只要点击一次游戏窗口（或只框选文字区域），lenslate 就会在你游玩时持续翻译：菜单、对话和物品说明都会以你的语言显示在原来的位置——有点像 Google Lens，但是实时的。

**Linux 优先**，现在也支持 Windows。Windows 上已经有不少同类工具。lenslate 是为 Linux 桌面（目前是 Wayland 下的 KDE Plasma 和 X11 桌面）打造的，即使在 Wayland 下也能把译文卡片显示在全屏游戏之上。

- **译文就在原文上。** 没有第二个窗口，也没有字幕条。每段文字都会得到一张译文卡片，位置相同、大小相近。
- **私密，在本机运行。** 识别和翻译都在你自己的电脑上进行，无需账号，设置完成后也不需要联网。如果需要，也可以使用在线翻译（Google、DeepL 等），作为主要翻译器或仅作为备用；它们默认关闭。
- **没有显卡也能用。** 小型翻译模型在 CPU 上运行。有显卡的话，本地 AI 翻译模型能给出更自然的对话译文，并会参考前几句台词，知道是谁在说话。
- **自动跟上画面。** 自动刷新约每秒一次，只重新识别变化的部分，并记住翻译过的每一行，看过的菜单会立即显示。
- **改一次，永远有效。** 修正一条译文或角色名后，lenslate 以后都会使用你的版本。
- **网页图片也能翻译。** 实验性的 Firefox 扩展可以在浏览器里翻译漫画、条漫和横幅图片中的文字，使用同样的本地翻译器。[设置方法](docs/USAGE.md#browser-extension-experimental)（英文）。
- **可选的游戏钩子。** 对于 Unity、RPG Maker MV/MZ 和 Ren'Py 游戏，lenslate 也可以直接在游戏内部翻译，而不是覆盖在屏幕上。
- **书籍、漫画和文档。** 给它一个文件（EPUB、CBZ、DOCX、字幕等），就会在旁边得到一份译本；也可以直接粘贴文字。
- **支持的语言：** 🇯🇵 🇨🇳 🇬🇧 🇰🇷 🇷🇺 🇪🇸 🇧🇷，任意两种之间互译。详见[语言](#语言)。

> **状态：** 早期版本。只在少数环境中测试过，还不够完善。可能会遇到问题，欢迎[反馈](#反馈问题)。

| | 环境 |
| --- | --- |
| **已用真实游戏测试** | KDE Plasma 6（Wayland）· X11（Linux Mint 22 Cinnamon）· 双显示器和 125% 显示缩放 |
| **新增：Windows 10 / 11** | 目前只在一台电脑上试过（Windows 11，Radeon RX 580）：用 0.6 版实时翻译了三款日文游戏，包括窗口和全屏模式；0.7 版尚未在 Windows 上试过，也未在 NVIDIA、Intel 显卡或双显示器上测试 |
| **部分测试** | niri（嵌套在 KDE 中，使用测试图片）· 其他 Wayland 桌面上的屏幕共享（只在 KDE 上试过）· 游戏钩子（RPG Maker MZ 在一款真实游戏中试过；Unity 和 Ren'Py 只用测试文件夹试过）· 浏览器扩展（只在 Fedora 的 Firefox 上试过）· 安装程序（干净的 Fedora、Debian、Ubuntu、Arch 和 openSUSE 容器） |
| **尚未尝试** | Hyprland · Sway · 独占全屏的游戏 |
| **暂不支持** | GNOME（Wayland）（无法显示卡片） |

## 语言

<table>
  <tr><td align="center"><img src="screenshots/ja-en.png" width="760" alt="日文到英文"><br>🇯🇵 日文 → 🇬🇧 英文<br><sub>PLaMo 3 Translate（显卡）</sub></td></tr>
  <tr><td align="center"><img src="screenshots/zh-en.png" width="760" alt="中文到英文"><br>🇨🇳 中文 → 🇬🇧 英文<br><sub>Gemma 4 E2B（显卡）</sub></td></tr>
  <tr><td align="center"><img src="screenshots/en-pt.png" width="760" alt="英文到葡萄牙文"><br>🇬🇧 英文 → 🇧🇷 葡萄牙文（巴西）<br><sub>OPUS，CPU 运行，无需显卡</sub></td></tr>
</table>

| lenslate 可以读取 | 🇯🇵 日文 · 🇨🇳 中文（简体和繁体）· 🇬🇧 英文 · 🇰🇷 韩文 · 🇷🇺 俄文 · 🇪🇸 西班牙文 · 🇧🇷 葡萄牙文；另有 14 种为实验性支持 |
| --- | --- |
| **并翻译成** | 🇬🇧 英文 · 🇨🇳 简体中文 · 🇪🇸 西班牙文 · 🇧🇷 葡萄牙文（巴西）· 🇯🇵 日文 · 🇰🇷 韩文 · 🇷🇺 俄文；另有 55 种为实验性支持 |

- **使用显卡上的 AI 模型或在线翻译时，** 它能读取的每种语言都可以翻译成其他任何一种。一个模型覆盖所有语言对，不是每个语言对一个模型。默认模型 Gemma 支持全部语言；PLaMo 不支持葡萄牙文，最擅长日文 ↔ 英文。
- **没有显卡时，** 七种主要语言都有小型 CPU 翻译模型与英文互译（另有 20 种实验性语言可从英文译入），其他语言对经由英文分两步翻译。它们比较直译，单独的词容易译错（菜单词来自内置词表）；AI 模型翻译得更自然。

## 各种文字

不只是对话：菜单、状态界面、物品说明、漫画和画面里带字幕的视频也会显示译文卡片，都翻译成 🇨🇳 简体中文。

<table>
  <tr><th>原文</th><th>使用 lenslate 后</th></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/sts-stats-en.png" width="400" alt="英文统计界面"></td>
    <td align="center" valign="middle"><img src="screenshots/sts-stats-en-zh.png" width="400" alt="覆盖中文卡片的同一界面"></td>
  </tr>
  <tr><td colspan="2" align="center">状态界面：🇬🇧 英文 → 🇨🇳 中文<br><sub>Gemma 4 E2B（显卡）</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/sts-settings-en.png" width="400" alt="英文设置菜单"></td>
    <td align="center" valign="middle"><img src="screenshots/sts-settings-en-zh.png" width="400" alt="覆盖中文卡片的同一菜单"></td>
  </tr>
  <tr><td colspan="2" align="center">菜单：🇬🇧 英文 → 🇨🇳 中文<br><sub>Gemma 4 E2B（显卡）</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/comic-ja.jpg" width="400" alt="日文漫画页"></td>
    <td align="center" valign="middle"><img src="screenshots/comic-ja-zh.jpg" width="400" alt="覆盖中文卡片的同一页"></td>
  </tr>
  <tr><td colspan="2" align="center">漫画：🇯🇵 日文 → 🇨🇳 中文<br><sub>Gemma 4 E2B（显卡）。<a href="https://www.peppercarrot.com">Pepper&amp;Carrot</a>，作者 David Revoy，CC-BY 4.0</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/video-ja.jpg" width="400" alt="带日文字幕的影片画面"></td>
    <td align="center" valign="middle"><img src="screenshots/video-ja-zh.jpg" width="400" alt="覆盖中文卡片的同一画面"></td>
  </tr>
  <tr><td colspan="2" align="center">播放中的视频：🇯🇵 日文字幕 → 🇨🇳 中文，约慢 1 秒<br><sub>Gemma 4 E2B（显卡）。<a href="https://durian.blender.org">Sintel</a> © Blender Foundation, CC-BY 3.0</sub></td></tr>
</table>

## 下载和安装

**Windows 10 / 11：** 从[发布页面](https://github.com/malnon-labs/lenslate/releases/latest)下载并运行 `lenslate-<版本>-setup.exe`。它只为当前用户安装，不需要管理员权限。该文件没有代码签名，Windows 可能会询问一次：点击*更多信息* > *仍要运行*。安装后 **lenslate** 会出现在“开始”菜单中，快捷键也会自动设置；运行更新版本的安装程序即可升级，卸载请用 Windows 的*设置 > 应用*。

**Linux：** 从[发布页面](https://github.com/malnon-labs/lenslate/releases/latest)下载 `lenslate-<版本>.tar.gz`（约 6 MB），然后：

```sh
tar xf lenslate-*.tar.gz && cd lenslate-*/
./install.sh
```

安装程序会从你的发行版软件源中补齐缺少的软件包（只有这时才需要输入密码），把 **lenslate** 加入应用菜单，并在 KDE 上设置快捷键。`./install.sh --uninstall` 可以卸载。
想用 git？`git clone https://github.com/malnon-labs/lenslate.git && cd lenslate && ./install.sh`。

校验下载：从同一个发布页面获取 `.sha256` 文件，在两个文件所在的文件夹中运行 `sha256sum -c lenslate-*.tar.gz.sha256`。在 Windows 上，请与 PowerShell 中 `Get-FileHash lenslate-*-setup.exe` 的结果比较。

**免安装：AppImage。** 同一个发布页面还有 `lenslate-<版本>-x86_64.AppImage`（约 360 MB），一个无需安装即可运行的文件；以及 `lenslate-<版本>-offline-x86_64.AppImage`（约 1.5 GB），内置 🇯🇵→🇬🇧、🇨🇳→🇬🇧、🇬🇧→🇧🇷 翻译器，适合没有网络的电脑。给文件加上执行权限（`chmod +x lenslate-*.AppImage`）后启动即可；设置窗口会询问是否把它加入应用菜单。在 KDE Wayland 上，AppImage 需要发行版自带的 Python Qt 软件包来显示覆盖层（缺少时会提示需要哪些）。

**能在我的系统上运行吗？** lenslate 已在 **KDE Plasma 6（Wayland）** 、**X11 桌面**（Linux Mint 22 Cinnamon）以及一台 **Windows 11** 电脑（0.6 版）上测试。Linux 安装程序支持 Fedora、Arch、Debian 13+、Ubuntu 25.04+、openSUSE 和 Linux Mint 22。niri 做过部分测试，Hyprland 和 Sway 尚未尝试，GNOME（Wayland）暂时无法显示覆盖层。详见 [docs/CAPTURE.md](docs/CAPTURE.md)（英文）。

## 第一次翻译

1. 从应用菜单（Windows 上为“开始”菜单）启动 **lenslate**。第一次启动时，会有一个页面询问你要翻译什么、从哪种语言翻译成哪种语言，并在下载任何东西之前显示下载大小。
2. 打开游戏，然后在 lenslate 窗口中点击它的名称，或点击 **选择区域…** 再点击游戏，即可翻译整个窗口（窗口移动时译文会跟随），或只框选你想翻译的文字。
3. 译文会显示在原文上方。打开**自动**让它在游戏过程中持续更新，用**文本框**隐藏或显示译文。

<sub>在游戏中只需要一个键：Ctrl+Alt+Z 先询问要翻译什么，之后关闭或重新打开翻译。Ctrl+Alt+X 重新读取画面。Windows 和 KDE 上会自动设置；其他桌面请参阅[完整指南中的快捷键部分](docs/USAGE.md#hotkeys-and-commands)（英文）。</sub>

## 界面一览

<table>
  <tr>
    <td align="center"><img src="screenshots/translate-page.png" alt="翻译页面" width="380"><br>游玩时需要的一切：最新的一行、语言和开关</td>
    <td align="center"><img src="screenshots/books-page.png" alt="书籍页面" width="380"><br>翻译文件：书籍、漫画、文档和字幕</td>
  </tr>
  <tr>
    <td align="center"><img src="screenshots/names.png" alt="名称和术语" width="380"><br>角色名每次都以同样的方式翻译</td>
    <td align="center"><img src="screenshots/game.png" alt="带译文卡片的游戏" width="380"><br>地图上的剧情文字，原地翻译</td>
  </tr>
</table>

完整功能列表见 [docs/FEATURES.md](docs/FEATURES.md)（英文）。lenslate 的界面也有中文（尚未经母语者校对）。

<sub>截图中的游戏名称和美术归其所有者所有，仅用于展示 lenslate：Risk of Rain 2（Hopoo Games / Gearbox）、Slay the Spire 2（Mega Crit）和
<a href="https://www.freem.ne.jp/win/game/35454">リゲルと3つの魔魂石</a>（作者 Chie），其使用条款允许为介绍游戏而使用截图。漫画：Pepper&amp;Carrot，作者 David Revoy（CC-BY 4.0）。影片：Sintel © Blender Foundation（CC-BY 3.0）。</sub>

## lenslate 还是游戏文件翻译工具？

[RuneTranslate](https://runetranslate.itch.io/runetranslate) 或 Translator++ 这类工具通过修改游戏文件来翻译：翻译在游玩之前一次完成。如果你的游戏引擎受支持，那样体验更流畅，因为游玩时不需要额外运行任何东西。

lenslate 完全不修改游戏。当引擎不受支持、你不能或不想修改游戏文件，或者要翻译的不是游戏时，就用 lenslate。代价是游玩时识别和翻译会占用 CPU 或显卡。

对于少数引擎，lenslate 也可以反过来工作：可选的**游戏钩子**可以在 **Unity**（通过 XUnity.AutoTranslator）、**RPG Maker MV / MZ** 和 **Ren'Py 7 / 8** 游戏*内部*翻译。RPG Maker 游戏甚至可以提前翻译，每一行都会立即显示。游戏程序本身不会被修改；游玩时必须运行 lenslate 的服务（`lenslate serve`），否则游戏仍显示原文。钩子会备份它修改的每个文件，`lenslate hook remove` 可以还原。详见[游戏钩子](docs/USAGE.md#hooks-translation-inside-the-game-no-screen-reading)（英文）。

## 须知

- **首次启动需要下载。** 识别模型和翻译器只下载一次（一个语言对约 1 GB）。
- **装饰性文字**（logo、发光或描边的标题）常常识别错误。普通的菜单和对话文字识别良好。
- **部分 AI 模型仅限个人使用。** PLaMo 和 Sugoi 可免费用于个人和非商业用途；lenslate 在下载模型前总会说明其许可证。所有许可证见 [NOTICE.md](NOTICE.md)（英文）。
- **0.7 新增：** 七种语言任意互译，另有 55 种实验性语言；书籍、漫画、文档和粘贴的文字；逐列识别漫画气泡；一个快捷键完成所有操作；单页设置和更简洁的窗口。详见[更新日志](CHANGELOG.md)（英文）。

## 反馈问题

发现了 bug？请[提交 issue](https://github.com/malnon-labs/lenslate/issues/new/choose)，写明发生了什么、你期望的结果以及是哪款游戏，并粘贴*菜单 > 帮助 > 复制调试信息*的内容：版本、系统和主要设置，不含读取的文字和游戏名称（如果完全无法运行，请附上 `lenslate selftest` 的输出）。调试录制最有帮助：[如何录制](docs/USAGE.md#troubleshooting--contributing)（英文）。录制中包含游戏截图，附上之前请先检查一遍。更多内容见 [CONTRIBUTING.md](CONTRIBUTING.md)，安全问题见 [SECURITY.md](SECURITY.md)（英文）。可以用中文提交。

## 更多（英文）

- [使用 lenslate](docs/USAGE.md)：所有命令、设置、翻译器、预设和游戏钩子。
- [功能](docs/FEATURES.md)：lenslate 的全部功能。
- [隐私](docs/PRIVACY.md)：哪些内容会联网，哪些留在你的电脑上。无账号，无遥测。
- [各桌面的屏幕捕获](docs/CAPTURE.md)：在 KDE、X11、Hyprland、Sway、GNOME 上分享什么、能期待什么。
- [lenslate 下载内容的许可证](NOTICE.md)。

## 许可证

[GPL-3.0-or-later](LICENSE)。

<sub>这是 [README.md](README.md) 的翻译，可能有不自然的地方。欢迎母语使用者通过 issue 或 pull request 改进。</sub>
