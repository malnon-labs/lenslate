<p align="center">
  <img src="packaging/lenslate.svg" alt="lenslate" width="112">
</p>

<h1 align="center">lenslate</h1>

<p align="center">
  Jogue em idiomas que você não lê, no Linux e no Windows.<br>
  O lenslate lê o texto da sua tela e pinta a tradução por cima dele, no seu próprio PC.
</p>

<p align="center">
  <a href="LICENSE"><img alt="Licença: GPL-3.0-or-later" src="https://img.shields.io/github/license/malnon-labs/lenslate"></a>
  <a href="https://github.com/malnon-labs/lenslate/releases/latest"><img alt="Última versão" src="https://img.shields.io/github/v/release/malnon-labs/lenslate"></a>
  <img alt="Plataforma: Linux e Windows" src="https://img.shields.io/badge/platform-Linux%20%7C%20Windows-informational">
</p>

<p align="center">🇬🇧 <a href="README.md">English</a> · 🇨🇳 <a href="README.zh-CN.md">简体中文</a> · 🇧🇷 <b>Português (Brasil)</b> · 🇪🇸 <a href="README.es.md">Español</a> · 🇯🇵 <a href="README.ja.md">日本語</a> · 🇰🇷 <a href="README.ko.md">한국어</a> · 🇷🇺 <a href="README.ru.md">Русский</a></p>

<p align="center"><img src="screenshots/hero.png" alt="O diálogo de um jogo japonês de RPG Maker e a mesma tela com os cartões em inglês do lenslate por cima" width="900"></p>
<p align="center"><sub><a href="https://www.freem.ne.jp/win/game/35454">リゲルと3つの魔魂石</a> (um RPG gratuito só em japonês), traduzido no PC pelo PLaMo 3 Translate.</sub></p>

O lenslate é para jogos que não têm tradução no seu idioma: 🇯🇵 jogos indie e doujin só em japonês, 🇨🇳 jogos
chineses, e jogos em inglês para 🇧🇷 jogadores brasileiros e de língua portuguesa. Também funciona com mangás,
quadrinhos e capturas de tela.
Clique no jogo uma vez (ou desenhe uma caixa só em volta do texto) e o lenslate mantém tudo traduzido enquanto você joga: menus,
diálogos e descrições de itens aparecem no seu idioma, no mesmo lugar, mais ou menos como o Google Lens, só que
ao vivo.

**Feito primeiro para Linux**, agora também para Windows. O Windows já tem várias ferramentas assim. O lenslate foi feito para os desktops
Linux (por enquanto KDE Plasma no Wayland e desktops X11) e desenha seus cartões por cima de jogos em tela
cheia, inclusive no Wayland.

- **A tradução fica em cima do texto.** Sem segunda janela e sem barra de legendas. Cada trecho de texto ganha um
  cartão com a tradução, no mesmo lugar e mais ou menos do mesmo tamanho.
- **Privado, roda no seu PC.** A leitura e a tradução acontecem no seu computador, sem conta e sem internet
  depois de configurado. Tradutores online (Google, DeepL e outros) estão lá se você quiser, como tradutor
  principal ou só como reserva, e ficam desligados até você ligá-los.
- **Funciona sem placa de vídeo.** Tradutores pequenos rodam no processador. Se você tem placa de vídeo, um
  modelo de IA local deixa os diálogos mais naturais, e lê as falas anteriores para saber quem está falando.
- **Acompanha a tela sozinho.** A atualização automática lê só o que mudou, mais ou menos uma vez por segundo,
  e lembra cada linha já traduzida, então um menu que você já viu aparece na hora.
- **Corrija uma vez, vale para sempre.** Corrija uma tradução ou o nome de um personagem e o lenslate usa a sua
  versão dali em diante.
- **Imagens em páginas da web também.** Uma extensão experimental para o Firefox traduz o texto de mangás,
  quadrinhos e banners no navegador, com os mesmos tradutores locais.
  [Como instalar](docs/USAGE.md#browser-extension-experimental) (em inglês).
- **Ganchos de jogo opcionais.** Em jogos Unity, RPG Maker MV/MZ e Ren'Py, o lenslate também pode traduzir
  dentro do próprio jogo, em vez de por cima da tela.
- **Livros, quadrinhos e documentos.** Dê um arquivo (EPUB, CBZ, DOCX, legendas e outros) e receba uma cópia
  traduzida ao lado dele, ou cole um texto.
- **Seus idiomas:** 🇯🇵 🇨🇳 🇬🇧 🇰🇷 🇷🇺 🇪🇸 🇧🇷, de qualquer um para qualquer outro. Veja [Idiomas](#idiomas).

> **Status:** versão inicial. Foi testado só em poucas configurações e ainda não está polido. Espere algumas
> arestas e, por favor, [conte o que der errado](#relatando-problemas).

| | Onde |
| --- | --- |
| **Testado** com jogos de verdade | KDE Plasma 6 (Wayland) · X11 (Linux Mint 22 Cinnamon) · dois monitores e escala de tela de 125% |
| **Novo: Windows 10 / 11** | só um PC até agora (Windows 11, Radeon RX 580): três jogos japoneses traduzidos ao vivo com a versão 0.6, em janela e em tela cheia; a versão 0.7 ainda não foi testada nele, nem placas NVIDIA ou Intel, nem dois monitores |
| **Testado em parte** | niri (dentro do KDE, com uma imagem de teste) · compartilhamento de tela em outros desktops Wayland (testado só no KDE) · ganchos de jogo (RPG Maker MZ em um jogo de verdade; Unity e Ren'Py só em pastas de teste) · a extensão do navegador (só no Firefox do Fedora) · o instalador (contêineres limpos de Fedora, Debian, Ubuntu, Arch e openSUSE) |
| **Ainda não testado** | Hyprland · Sway · jogos em tela cheia exclusiva |
| **Ainda não funciona** | GNOME no Wayland (não consegue mostrar os cartões) |

## Idiomas

<table>
  <tr><td align="center"><img src="screenshots/ja-en.png" width="760" alt="Japonês para inglês"><br>🇯🇵 Japonês → 🇬🇧 Inglês<br><sub>PLaMo 3 Translate (placa de vídeo)</sub></td></tr>
  <tr><td align="center"><img src="screenshots/zh-en.png" width="760" alt="Chinês para inglês"><br>🇨🇳 Chinês → 🇬🇧 Inglês<br><sub>Gemma 4 E2B (placa de vídeo)</sub></td></tr>
  <tr><td align="center"><img src="screenshots/en-pt.png" width="760" alt="Inglês para português"><br>🇬🇧 Inglês → 🇧🇷 Português (Brasil)<br><sub>OPUS no processador, sem placa de vídeo</sub></td></tr>
</table>

| O lenslate lê | 🇯🇵 Japonês · 🇨🇳 Chinês (simplificado e tradicional) · 🇬🇧 Inglês · 🇰🇷 Coreano · 🇷🇺 Russo · 🇪🇸 Espanhol · 🇧🇷 Português; mais 14 em caráter experimental |
| --- | --- |
| **e traduz para** | 🇬🇧 Inglês · 🇨🇳 Chinês (simplificado) · 🇪🇸 Espanhol · 🇧🇷 Português (Brasil) · 🇯🇵 Japonês · 🇰🇷 Coreano · 🇷🇺 Russo; mais 55 em caráter experimental |

- **Com o modelo de IA** na placa de vídeo, ou um tradutor online, cada idioma que ele lê pode ser traduzido
  para qualquer outro. Um modelo cobre todos os pares, não um modelo por par de idiomas. O Gemma, o modelo padrão, faz
  todos; o PLaMo não tem português e é melhor em japonês ↔ inglês.
- **Sem placa de vídeo,** tradutores pequenos no processador traduzem do inglês e para o inglês nos sete idiomas principais
  (e do inglês para 20 dos experimentais); os outros pares passam pelo inglês, em dois passos. São literais e fracos com palavras soltas (os menus vêm de listas
  prontas); o modelo de IA traduz de forma mais natural.

## Todo tipo de texto

Não só diálogos: menus, telas de status, descrições de itens, quadrinhos e vídeos com legenda na imagem também
ganham seus cartões, todos traduzidos para 🇧🇷 português.

<table>
  <tr><th>Original</th><th>Com o lenslate</th></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/sts-stats-en.png" width="400" alt="Uma tela de estatísticas em inglês"></td>
    <td align="center" valign="middle"><img src="screenshots/sts-stats-en-pt.png" width="400" alt="A mesma tela com cartões em português"></td>
  </tr>
  <tr><td colspan="2" align="center">Tela de status: 🇬🇧 Inglês → 🇧🇷 Português<br><sub>Gemma 4 E2B (placa de vídeo)</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/sts-settings-en.png" width="400" alt="Um menu de configurações em inglês"></td>
    <td align="center" valign="middle"><img src="screenshots/sts-settings-en-pt.png" width="400" alt="O mesmo menu com cartões em português"></td>
  </tr>
  <tr><td colspan="2" align="center">Menu: 🇬🇧 Inglês → 🇧🇷 Português<br><sub>OPUS no processador, sem placa de vídeo</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/comic-ja.jpg" width="400" alt="Uma página de quadrinho em japonês"></td>
    <td align="center" valign="middle"><img src="screenshots/comic-ja-pt.jpg" width="400" alt="A mesma página com cartões em português"></td>
  </tr>
  <tr><td colspan="2" align="center">Quadrinho: 🇯🇵 Japonês → 🇧🇷 Português<br><sub>Gemma 4 E2B (placa de vídeo). <a href="https://www.peppercarrot.com">Pepper&amp;Carrot</a> de David Revoy, CC-BY 4.0</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/video-ja.jpg" width="400" alt="Um quadro de filme com legendas em japonês"></td>
    <td align="center" valign="middle"><img src="screenshots/video-ja-pt.jpg" width="400" alt="O mesmo quadro com cartões em português"></td>
  </tr>
  <tr><td colspan="2" align="center">Vídeo tocando: 🇯🇵 legendas em japonês → 🇧🇷 Português, cerca de 1 segundo depois<br><sub>Gemma 4 E2B (placa de vídeo). <a href="https://durian.blender.org">Sintel</a> © Blender Foundation, CC-BY 3.0</sub></td></tr>
</table>

## Baixar e instalar

**Windows 10 / 11:** rode `lenslate-<versão>-setup.exe`, da [página de versões](https://github.com/malnon-labs/lenslate/releases/latest).
Ele instala só para o seu usuário e não precisa de administrador. O arquivo não tem assinatura digital, então o Windows pode perguntar
uma vez: *Mais informações* > *Executar assim mesmo*. Ele coloca o **lenslate** no menu Iniciar e configura os atalhos de teclado;
um instalador mais novo atualiza o programa, e para remover use *Configurações > Aplicativos* do Windows.

**Linux:** baixe `lenslate-<versão>.tar.gz` na [página de versões](https://github.com/malnon-labs/lenslate/releases/latest)
(uns 6 MB) e depois:

```sh
tar xf lenslate-*.tar.gz && cd lenslate-*/
./install.sh
```

O instalador adiciona o que falta pelos pacotes da sua própria distribuição (só pede sua senha nesse caso),
coloca o **lenslate** no menu de aplicativos e, no KDE, configura os atalhos de teclado. `./install.sh --uninstall`
remove tudo de novo. Prefere git? `git clone https://github.com/malnon-labs/lenslate.git && cd lenslate && ./install.sh`.

Para conferir o download, pegue o arquivo `.sha256` na mesma versão e rode
`sha256sum -c lenslate-*.tar.gz.sha256` na pasta onde estão os dois. No Windows, compare com o resultado de
`Get-FileHash lenslate-*-setup.exe` no PowerShell.

**Sem instalar: AppImages.** A mesma página de versões tem `lenslate-<versão>-x86_64.AppImage` (cerca de 360 MB),
um arquivo que roda sem instalar, e `lenslate-<versão>-offline-x86_64.AppImage` (cerca de 1,5 GB), que já vem com os
tradutores 🇯🇵→🇬🇧, 🇨🇳→🇬🇧 e 🇬🇧→🇧🇷, para um PC sem internet. Torne o arquivo executável
(`chmod +x lenslate-*.AppImage`) e abra; a janela de configuração oferece colocá-lo no menu de aplicativos. No KDE
Wayland o AppImage precisa dos pacotes Python Qt da sua distribuição para a sobreposição (ele diz quais quando
faltam).

**Vai rodar no meu sistema?** O lenslate foi testado no **KDE Plasma 6 (Wayland)**, em **desktops X11** (Linux
Mint 22 Cinnamon) e em um PC com **Windows 11** (versão 0.6). O instalador para Linux conhece Fedora, Arch, Debian 13+, Ubuntu 25.04+, openSUSE e Linux Mint 22. O niri foi
testado em parte, Hyprland e Sway ainda não foram testados, e o GNOME no Wayland ainda não consegue mostrar a
sobreposição. O que funciona onde: [docs/CAPTURE.md](docs/CAPTURE.md) (em inglês).

## Sua primeira tradução

1. Abra o **lenslate** pelo menu de aplicativos (no Windows, o menu Iniciar). Na primeira vez, uma
   página pergunta o que você traduz, de qual idioma e para qual, e mostra o tamanho do download antes de baixar
   qualquer coisa.
2. Abra o jogo, clique no nome dele na janela do lenslate, ou em **Escolher área…** e depois no
   jogo, para traduzir tudo (as traduções acompanham a janela se ela se mover), ou desenhe uma caixa só em volta
   do texto que você quer traduzir.
3. A tradução aparece por cima. Ative **Automático** para ela continuar atualizando enquanto você joga,
   e use **Caixas** para esconder ou mostrar.

<sub>Dentro do jogo basta uma tecla: Ctrl+Alt+Z pergunta o que traduzir e depois desliga e liga a tradução. Ctrl+Alt+X lê a tela de novo. No
Windows e no KDE eles são configurados para você; para outros desktops veja [os atalhos no guia completo](docs/USAGE.md#hotkeys-and-commands) (em inglês).</sub>

## Uma olhada

<table>
  <tr>
    <td align="center"><img src="screenshots/translate-page.png" alt="A página Traduzir" width="380"><br>Tudo enquanto você joga: a linha mais nova, os idiomas e os botões</td>
    <td align="center"><img src="screenshots/books-page.png" alt="A página Livros" width="380"><br>Livros, quadrinhos, documentos e legendas de um arquivo</td>
  </tr>
  <tr>
    <td align="center"><img src="screenshots/names.png" alt="Nomes e termos" width="380"><br>Nomes de personagens, traduzidos sempre do mesmo jeito</td>
    <td align="center"><img src="screenshots/game.png" alt="Um jogo com cartões" width="380"><br>Texto da história sobre o mapa, traduzido no lugar</td>
  </tr>
</table>

A lista completa de recursos está em [docs/FEATURES.md](docs/FEATURES.md) (em inglês). As janelas do
lenslate também estão em português (ainda sem revisão de um falante nativo).

<sub>Os nomes e a arte dos jogos nas capturas pertencem aos seus donos e aparecem só para ilustrar o lenslate:
Risk of Rain 2 (Hopoo Games / Gearbox), Slay the Spire 2 (Mega Crit) e <a href="https://www.freem.ne.jp/win/game/35454">リゲルと3つの魔魂石</a>
(de Chie), cujos termos permitem capturas de tela para divulgar o jogo.
Quadrinho: Pepper&amp;Carrot de David Revoy (CC-BY 4.0). Filme: Sintel © Blender Foundation (CC-BY 3.0).</sub>

## lenslate ou um tradutor de arquivos do jogo?

Ferramentas como [RuneTranslate](https://runetranslate.itch.io/runetranslate) ou Translator++ traduzem um jogo
editando os arquivos dele: a tradução é feita uma vez, antes de jogar. Quando a engine do seu jogo é suportada,
essa é a experiência mais tranquila, porque nada a mais roda enquanto você joga.

O lenslate não mexe no jogo. Use-o quando a engine não é suportada, quando você não pode ou não quer mudar os
arquivos do jogo, ou para coisas que não são jogos. O preço é que a leitura e a tradução rodam enquanto você
joga, no processador ou na placa de vídeo.

Para algumas engines o lenslate também funciona do outro jeito: os **ganchos de jogo** opcionais traduzem
*dentro* do jogo no **Unity** (pelo XUnity.AutoTranslator), **RPG Maker MV / MZ** e **Ren'Py 7 / 8**. Jogos de
RPG Maker podem até ser traduzidos com antecedência, e cada linha aparece na hora. O programa do jogo não é alterado, e o
servidor do lenslate (`lenslate serve`) precisa estar rodando enquanto você joga: sem ele o jogo continua no idioma original. Os ganchos fazem backup
de cada arquivo que alteram, e `lenslate hook remove` devolve tudo como era. Veja [Ganchos de jogo](docs/USAGE.md#hooks-translation-inside-the-game-no-screen-reading) (em inglês).

## Bom saber

- **A primeira vez baixa coisas.** Os modelos de leitura e os tradutores são baixados uma vez (cerca de 1 GB
  por par de idiomas).
- **Letras decorativas** (logos, títulos brilhantes ou com contorno) costumam ser lidas errado. Texto normal de
  menus e diálogos é lido bem.
- **Alguns modelos de IA são só para uso pessoal.** PLaMo e Sugoi são gratuitos para uso pessoal e não
  comercial; o lenslate sempre mostra a licença de um modelo antes de baixá-lo. Todas as licenças:
  [NOTICE.md](NOTICE.md) (em inglês).
- **Novo na 0.7:** sete idiomas, de qualquer um para qualquer outro, e mais 55 experimentais; livros, quadrinhos, documentos
  e textos colados; balões de mangá lidos coluna por coluna; uma tecla para tudo; configuração inicial em uma página e uma
  janela mais simples. Veja o [changelog](CHANGELOG.md) (em inglês).

## Relatando problemas

Achou um bug? [Abra uma issue](https://github.com/malnon-labs/lenslate/issues/new/choose) e conte o que aconteceu, o que você esperava
e em qual jogo. Cole o que *Menu > Ajuda > Copiar informações de depuração* copia: a versão, o seu sistema e as principais configurações, sem
texto lido nem nomes de jogos (e a saída de `lenslate selftest`, se algo não funcionar de jeito nenhum). Uma gravação de depuração ajuda
mais que tudo: [como fazer uma](docs/USAGE.md#troubleshooting--contributing) (em inglês). Ela contém capturas
do seu jogo, então dê uma olhada antes de anexar. Veja [CONTRIBUTING.md](CONTRIBUTING.md) para mais, e
[SECURITY.md](SECURITY.md) para problemas de segurança. Pode escrever em português.

## Mais (em inglês)

- [Usando o lenslate](docs/USAGE.md): todos os comandos, configurações, tradutores, predefinições e ganchos.
- [Recursos](docs/FEATURES.md): tudo o que o lenslate faz.
- [Privacidade](docs/PRIVACY.md): o que vai para a internet e o que fica no seu PC. Sem conta, sem telemetria.
- [Captura em cada desktop](docs/CAPTURE.md): o que compartilhar e o que esperar no KDE, X11, Hyprland, Sway, GNOME.
- [Licenças do que o lenslate baixa](NOTICE.md).

## Licença

[GPL-3.0-or-later](LICENSE).

<sub>Esta é uma tradução do [README.md](README.md) e pode ter frases estranhas. Falantes nativos: melhorias são
muito bem-vindas por issue ou pull request.</sub>
