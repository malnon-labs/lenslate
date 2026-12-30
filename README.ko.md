<p align="center">
  <img src="packaging/lenslate.svg" alt="lenslate" width="112">
</p>

<h1 align="center">lenslate</h1>

<p align="center">
  읽지 못하는 언어의 게임을 Linux와 Windows에서 즐기세요.<br>
  lenslate는 화면의 글자를 읽고 번역을 원문 바로 위에 표시합니다. 모든 작업은 내 PC에서 이루어집니다.
</p>

<p align="center">
  <a href="LICENSE"><img alt="라이선스: GPL-3.0-or-later" src="https://img.shields.io/github/license/malnon-labs/lenslate"></a>
  <a href="https://github.com/malnon-labs/lenslate/releases/latest"><img alt="최신 버전" src="https://img.shields.io/github/v/release/malnon-labs/lenslate"></a>
  <img alt="플랫폼: Linux와 Windows" src="https://img.shields.io/badge/platform-Linux%20%7C%20Windows-informational">
</p>

<p align="center">🇬🇧 <a href="README.md">English</a> · 🇨🇳 <a href="README.zh-CN.md">简体中文</a> · 🇧🇷 <a href="README.pt-BR.md">Português (Brasil)</a> · 🇪🇸 <a href="README.es.md">Español</a> · 🇯🇵 <a href="README.ja.md">日本語</a> · 🇰🇷 <b>한국어</b> · 🇷🇺 <a href="README.ru.md">Русский</a></p>

<p align="center"><img src="screenshots/hero.png" alt="일본어 RPG의 대사와, 같은 화면에 lenslate의 영어 상자를 얹은 모습" width="900"></p>
<p align="center"><sub><a href="https://www.freem.ne.jp/win/game/35454">リゲルと3つの魔魂石</a> (일본어로만 나온 무료 RPG). PC에서 PLaMo 3 Translate로 번역했습니다.</sub></p>

lenslate는 내 언어로 번역되지 않은 게임을 위한 프로그램입니다. 🇯🇵 일본어로만 나온 인디·동인 게임, 🇨🇳 중국어 게임, 🇬🇧 영어 게임, 🇷🇺 러시아어 게임을 한국어로 즐길 수 있습니다. 만화와 스크린샷에도 쓸 수 있습니다.
게임을 한 번 클릭하거나 글자 부분만 상자로 둘러싸면, 플레이하는 동안 계속 번역합니다. 메뉴, 대사, 아이템 설명이 같은 자리에 내 언어로 나타납니다. 실시간으로 움직이는 Google 렌즈와 비슷합니다.

**Linux를 먼저 생각하고 만들었으며**, 이제 Windows에서도 됩니다. Windows에는 이미 비슷한 프로그램이 여럿 있습니다. lenslate는 Linux 데스크톱(현재 Wayland의 KDE Plasma와 X11 데스크톱)을 위해 만들었고, Wayland에서도 전체 화면 게임 위에 상자를 표시합니다.

- **번역이 글자 위에 놓입니다.** 별도의 창도 자막 바도 없습니다. 글자마다 같은 자리에 비슷한 크기로 번역 상자가 생깁니다.
- **개인 정보 보호, 내 PC에서 실행.** 읽기와 번역 모두 내 컴퓨터에서 합니다. 계정이 필요 없고, 준비가 끝나면 인터넷도 필요 없습니다. 온라인 번역기(Google, DeepL 등)도 쓸 수 있지만 직접 켜기 전에는 꺼져 있습니다.
- **그래픽 카드가 없어도 됩니다.** 작은 번역기가 CPU에서 돌아갑니다. 그래픽 카드가 있으면 로컬 AI 번역 모델이 대사를 더 자연스럽게 옮기고, 앞의 대사도 읽어 누가 말하는지 파악합니다.
- **알아서 따라갑니다.** 약 1초마다 화면에서 바뀐 부분만 다시 읽습니다. 번역한 줄은 모두 기억하므로 전에 본 메뉴는 바로 나타납니다.
- **한 번 고치면 계속 유지됩니다.** 번역이나 캐릭터 이름을 고치면 그때부터 고친 표현을 씁니다.
- **책, 만화, 문서도.** 파일(EPUB, CBZ, DOCX, 자막 등)을 주면 옆에 번역된 사본이 생깁니다. 글을 붙여 넣어도 됩니다.
- **웹 페이지의 그림도.** 실험적인 Firefox 확장 기능이 만화와 배너 속 글자를 번역합니다. [설정 방법](docs/USAGE.md#browser-extension-experimental)(영어).
- **게임 플러그인(선택).** Unity, RPG Maker MV/MZ, Ren'Py 게임은 화면 위가 아니라 게임 안에서 번역할 수도 있습니다.
- **지원 언어:** 🇯🇵 🇨🇳 🇬🇧 🇰🇷 🇷🇺 🇪🇸 🇧🇷, 어느 언어에서 어느 언어로든 번역합니다. [언어](#언어)를 보세요.

> **상태:** 초기 버전입니다. 몇몇 환경에서만 시험했고 아직 다듬어지지 않았습니다. 문제가 있으면 [알려 주세요](#문제-신고). 이 페이지는 아직 원어민의 검토를 받지 않았습니다. 수정 제안을 환영합니다.

| | 환경 |
| --- | --- |
| 실제 게임으로 **시험함** | KDE Plasma 6(Wayland) · X11(Linux Mint 22 Cinnamon) · 모니터 두 대와 125% 배율 |
| **새로 추가: Windows 10 / 11** | 지금까지 PC 한 대(Windows 11, Radeon RX 580): 0.6 버전으로 일본어 게임 세 개를 창 모드와 전체 화면에서 실시간 번역했습니다. 0.7 버전은 아직 시험하지 않았고, NVIDIA·Intel 그래픽 카드와 모니터 두 대도 시험하지 않았습니다 |
| **일부 시험함** | niri(KDE 안에서 시험용 그림으로) · 다른 Wayland 데스크톱의 화면 공유(KDE에서만 시험) · 게임 플러그인(RPG Maker MZ는 실제 게임 하나, Unity와 Ren'Py는 시험용 폴더만) · 브라우저 확장 기능(Fedora의 Firefox만) · 설치 프로그램(깨끗한 Fedora, Debian, Ubuntu, Arch, openSUSE 컨테이너) |
| **아직 시험하지 않음** | Hyprland · Sway · 독점 전체 화면 게임 |
| **아직 안 됨** | Wayland의 GNOME(상자를 표시할 수 없음) |

## 언어

<table>
  <tr><td align="center"><img src="screenshots/ja-en.png" width="760" alt="일본어 → 영어"><br>🇯🇵 일본어 → 🇬🇧 영어<br><sub>PLaMo 3 Translate (그래픽 카드)</sub></td></tr>
  <tr><td align="center"><img src="screenshots/zh-en.png" width="760" alt="중국어 → 영어"><br>🇨🇳 중국어 → 🇬🇧 영어<br><sub>Gemma 4 E2B (그래픽 카드)</sub></td></tr>
  <tr><td align="center"><img src="screenshots/en-pt.png" width="760" alt="영어 → 포르투갈어(브라질)"><br>🇬🇧 영어 → 🇧🇷 포르투갈어(브라질)<br><sub>OPUS (CPU, 그래픽 카드 없음)</sub></td></tr>
</table>

| 읽는 언어 | 🇯🇵 일본어 · 🇨🇳 중국어(간체와 번체) · 🇬🇧 영어 · 🇰🇷 한국어 · 🇷🇺 러시아어 · 🇪🇸 스페인어 · 🇧🇷 포르투갈어, 그리고 실험적인 14개 언어 |
| --- | --- |
| **번역하는 언어** | 🇬🇧 영어 · 🇨🇳 중국어(간체) · 🇪🇸 스페인어 · 🇧🇷 포르투갈어(브라질) · 🇯🇵 일본어 · 🇰🇷 한국어 · 🇷🇺 러시아어, 그리고 실험적인 55개 언어 |

- **그래픽 카드의 AI 모델이나 온라인 번역기를 쓰면** 읽을 수 있는 모든 언어를 다른 모든 언어로 번역할 수 있습니다. 모델 하나가 모든 조합을 맡습니다. 기본 모델인 Gemma는 모든 언어를 지원합니다. PLaMo는 포르투갈어를 지원하지 않으며 일본어 ↔ 영어에 가장 강합니다.
- **그래픽 카드가 없으면** 작은 CPU용 번역기가 주요 일곱 언어와 영어 사이(그리고 영어에서 실험적인 20개 언어로)를 번역합니다. 다른 조합은 영어를 거쳐 두 단계로 번역합니다. 직역에 가깝고 낱말 하나만 있을 때 약합니다(메뉴 낱말은 준비된 목록에서 가져옵니다). AI 모델이 더 자연스럽습니다.

## 여러 종류의 글자

대사만이 아닙니다. 메뉴, 상태 화면, 아이템 설명, 만화, 영상 속 자막에도 상자가 생깁니다.

<table>
  <tr><th>원문</th><th>lenslate 사용</th></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/sts-stats-en.png" width="400" alt="상태 화면, 영어"></td>
    <td align="center" valign="middle"><img src="screenshots/sts-stats-en-zh.png" width="400" alt="상태 화면, 중국어"></td>
  </tr>
  <tr><td colspan="2" align="center">상태 화면: 🇬🇧 영어 → 🇨🇳 중국어<br><sub>Gemma 4 E2B (그래픽 카드)</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/sts-settings-en.png" width="400" alt="메뉴, 영어"></td>
    <td align="center" valign="middle"><img src="screenshots/sts-settings-en-pt.png" width="400" alt="메뉴, 포르투갈어(브라질)"></td>
  </tr>
  <tr><td colspan="2" align="center">메뉴: 🇬🇧 영어 → 🇧🇷 포르투갈어(브라질)<br><sub>OPUS (CPU, 그래픽 카드 없음)</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/comic-ja.jpg" width="400" alt="만화, 일본어"></td>
    <td align="center" valign="middle"><img src="screenshots/comic-ja-en.jpg" width="400" alt="만화, 영어"></td>
  </tr>
  <tr><td colspan="2" align="center">만화: 🇯🇵 일본어 → 🇬🇧 영어<br><sub>PLaMo 3 Translate (그래픽 카드). <a href="https://www.peppercarrot.com">Pepper&amp;Carrot</a>, David Revoy, CC-BY 4.0</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/video-ja.jpg" width="400" alt="재생 중인 영상의 자막, 일본어"></td>
    <td align="center" valign="middle"><img src="screenshots/video-ja-en.jpg" width="400" alt="재생 중인 영상의 자막, 영어"></td>
  </tr>
  <tr><td colspan="2" align="center">재생 중인 영상의 자막: 🇯🇵 일본어 → 🇬🇧 영어. 약 1초 뒤에 표시<br><sub>PLaMo 3 Translate (그래픽 카드). <a href="https://durian.blender.org">Sintel</a> © Blender Foundation, CC-BY 3.0</sub></td></tr>
</table>

## 내려받기와 설치

**Windows 10 / 11:** [릴리스 페이지](https://github.com/malnon-labs/lenslate/releases/latest)에서 `lenslate-<버전>-setup.exe`(약 200 MB)를 받아 실행하세요. 내 사용자 계정에만 설치되며 관리자 권한이 필요 없습니다. 코드 서명이 없어서 Windows가 한 번 물어볼 수 있습니다. *추가 정보* > *실행*을 누르세요. 시작 메뉴에 **lenslate**가 추가되고 단축키도 설정됩니다. 새 설치 파일을 실행하면 업데이트되고, 제거는 Windows의 *설정 > 앱*에서 합니다.

**Linux:** [릴리스 페이지](https://github.com/malnon-labs/lenslate/releases/latest)에서 `lenslate-<버전>.tar.gz`(약 6 MB)를 받은 다음 실행하세요.

```sh
tar xf lenslate-*.tar.gz && cd lenslate-*/
./install.sh
```

부족한 것은 배포판의 패키지에서 추가합니다(그때만 암호를 묻습니다). 앱 메뉴에 **lenslate**가 생기고, KDE에서는 단축키도 설정됩니다. `./install.sh --uninstall`로 제거합니다. git을 쓰려면: `git clone https://github.com/malnon-labs/lenslate.git && cd lenslate && ./install.sh`.

내려받은 파일을 확인하려면 같은 릴리스의 `.sha256` 파일을 같은 폴더에 두고 `sha256sum -c lenslate-*.tar.gz.sha256`을 실행하세요. Windows에서는 PowerShell의 `Get-FileHash lenslate-*-setup.exe` 결과와 비교하세요.

**설치 없이: AppImage.** 같은 페이지에 설치 없이 실행되는 `lenslate-<버전>-x86_64.AppImage`(약 360 MB)와, 🇯🇵→🇬🇧, 🇨🇳→🇬🇧, 🇬🇧→🇧🇷 번역기가 들어 있어 인터넷이 없는 PC에서도 쓸 수 있는 `lenslate-<버전>-offline-x86_64.AppImage`(약 1.5 GB)가 있습니다. 실행 권한을 주고(`chmod +x lenslate-*.AppImage`) 시작하세요. KDE Wayland에서 상자를 표시하려면 배포판의 Python Qt 패키지가 필요합니다(없으면 무엇이 필요한지 알려 줍니다).

**내 시스템에서 될까요?** **KDE Plasma 6(Wayland)**, **X11 데스크톱**(Linux Mint 22 Cinnamon), **Windows 11** PC 한 대(0.6 버전)에서 시험했습니다. Linux 설치 프로그램은 Fedora, Arch, Debian 13+, Ubuntu 25.04+, openSUSE, Linux Mint 22를 지원합니다. 데스크톱별 안내: [docs/CAPTURE.md](docs/CAPTURE.md)(영어).

## 첫 번역

1. 앱 메뉴(Windows에서는 시작 메뉴)에서 **lenslate**를 시작하세요. 처음에는 한 페이지에서 무엇을, 어떤 언어에서 어떤 언어로 번역할지 묻고, 내려받기 전에 용량을 보여 줍니다.
2. 게임을 열고 lenslate 창에서 게임 이름을 클릭하세요. 또는 **영역 고르기…** 버튼을 누른 다음 게임을 클릭하세요. 게임 전체를 번역하며, 창을 옮기면 번역도 따라갑니다. 원하는 글자 부분만 상자로 둘러싸도 됩니다.
3. 번역이 위에 나타납니다. **자동**을 켜면 플레이하는 동안 계속 갱신되고, **상자**로 숨기거나 다시 표시합니다.

<sub>게임 안에서는 키 하나면 됩니다. Ctrl+Alt+Z는 무엇을 번역할지 묻고, 그다음부터는 번역을 끄고 켭니다. Ctrl+Alt+X는 화면을 다시 읽습니다. Windows와 KDE에서는 자동으로 설정됩니다. 다른 데스크톱은 [안내서의 단축키 부분](docs/USAGE.md#hotkeys-and-commands)(영어)을 보세요.</sub>

## 둘러보기

<table>
  <tr>
    <td align="center"><img src="screenshots/translate-page.png" alt="플레이하는 동안 필요한 것: 최신 줄, 언어, 스위치" width="380"><br>플레이하는 동안 필요한 것: 최신 줄, 언어, 스위치</td>
    <td align="center"><img src="screenshots/books-page.png" alt="파일로 번역: 책, 만화, 문서, 자막" width="380"><br>파일로 번역: 책, 만화, 문서, 자막</td>
  </tr>
  <tr>
    <td align="center"><img src="screenshots/names.png" alt="캐릭터 이름을 항상 똑같이 번역" width="380"><br>캐릭터 이름을 항상 똑같이 번역</td>
    <td align="center"><img src="screenshots/game.png" alt="지도 위의 이야기 글자를 제자리에서 번역" width="380"><br>지도 위의 이야기 글자를 제자리에서 번역</td>
  </tr>
</table>

전체 기능 목록: [docs/FEATURES.md](docs/FEATURES.md)(영어). lenslate의 창은 한국어로도 볼 수 있습니다(아직 원어민의 검토를 받지 않았습니다).

<sub>스크린샷의 게임 이름과 그림은 각 소유자의 것이며 lenslate를 설명하기 위해서만 실었습니다: Risk of Rain 2(Hopoo Games / Gearbox), Slay the Spire 2(Mega Crit), <a href="https://www.freem.ne.jp/win/game/35454">リゲルと3つの魔魂石</a>(Chie 제작, 게임 소개용 스크린샷을 허용함). 만화: Pepper&amp;Carrot, David Revoy(CC-BY 4.0). 영화: Sintel © Blender Foundation(CC-BY 3.0).</sub>

## lenslate와 게임 파일 번역 도구

[RuneTranslate](https://runetranslate.itch.io/runetranslate)나 Translator++ 같은 도구는 게임 파일을 고쳐서 번역합니다. 번역은 플레이하기 전에 한 번만 합니다. 게임의 엔진이 지원된다면 플레이 중에 따로 돌아가는 것이 없으므로 그쪽이 더 편합니다.

lenslate는 게임을 건드리지 않습니다. 엔진이 지원되지 않을 때, 게임 파일을 바꿀 수 없거나 바꾸고 싶지 않을 때, 게임이 아닌 것을 번역할 때 쓰세요. 대신 플레이하는 동안 CPU나 그래픽 카드에서 읽기와 번역이 돌아갑니다.

일부 엔진에서는 반대 방법도 쓸 수 있습니다. 선택 사항인 **게임 플러그인**이 **Unity**(XUnity.AutoTranslator 이용), **RPG Maker MV / MZ**, **Ren'Py 7 / 8** 게임 *안에서* 번역합니다. RPG Maker 게임은 미리 전부 번역해 둘 수도 있어서 모든 줄이 바로 나타납니다. 게임의 실행 파일은 바뀌지 않습니다. 플레이하는 동안 lenslate의 서버(`lenslate serve`)가 실행 중이어야 하며, 그렇지 않으면 게임은 원래 언어로 나옵니다. 바꾸는 파일은 모두 백업하고 `lenslate hook remove`로 되돌립니다. [단계별 안내](docs/USAGE.md#hooks-translation-inside-the-game-no-screen-reading)(영어).

## 알아 두면 좋은 점

- **처음에는 내려받을 것이 있습니다.** 읽기 모델과 번역기는 한 번만 받습니다(언어 조합 하나에 약 1 GB).
- **장식 글자**(로고, 빛나거나 테두리가 있는 제목)는 자주 잘못 읽습니다. 일반 메뉴와 대사는 잘 읽습니다.
- **일부 AI 모델은 개인 용도로만 쓸 수 있습니다.** PLaMo와 Sugoi는 개인적·비상업적 용도로 무료입니다. 라이선스는 내려받기 화면에 나옵니다. 전체 라이선스: [NOTICE.md](NOTICE.md)(영어).
- **0.7의 새 기능:** 일곱 언어 사이의 모든 조합과 실험적인 55개 언어, 책·만화·문서·붙여 넣은 글, 말풍선을 세로줄 단위로 읽는 만화 번역, 키 하나로 모든 조작, 한 페이지 설정과 더 간단한 창. [변경 기록](CHANGELOG.md)(영어).

## 문제 신고

버그를 찾았다면 [이슈를 열고](https://github.com/malnon-labs/lenslate/issues/new/choose) 무슨 일이 있었는지, 무엇을 기대했는지, 어떤 게임인지 적어 주세요(가능하면 영어로, 한국어도 괜찮습니다). *메뉴 > 도움말 > 디버그 정보 복사*의 내용도 붙여 넣어 주세요. 버전, 시스템, 주요 설정이 들어 있고 읽은 글자나 게임 이름은 들어 있지 않습니다. 가장 도움이 되는 것은 디버그 기록입니다: [만드는 방법](docs/USAGE.md#troubleshooting--contributing)(영어). 게임 스크린샷이 들어 있으니 첨부하기 전에 살펴보세요. 전혀 작동하지 않으면 `lenslate selftest`의 출력도 붙여 주세요. 보안 문제는 [SECURITY.md](SECURITY.md)를 보세요.

## 더 보기(영어)

- [사용 안내](docs/USAGE.md): 모든 명령, 설정, 번역기, 게임 플러그인.
- [기능](docs/FEATURES.md) · [개인 정보](docs/PRIVACY.md): 무엇이 인터넷으로 나가고 무엇이 PC에 남는지. 계정도 사용 정보 수집(텔레메트리)도 없습니다.
- [데스크톱별 화면 캡처](docs/CAPTURE.md) · [내려받는 것들의 라이선스](NOTICE.md) · [기여하기](CONTRIBUTING.md)

## 라이선스

[GPL-3.0-or-later](LICENSE).
