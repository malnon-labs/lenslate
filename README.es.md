<p align="center">
  <img src="packaging/lenslate.svg" alt="lenslate" width="112">
</p>

<h1 align="center">lenslate</h1>

<p align="center">
  Juega a juegos en idiomas que no entiendes, en Linux y Windows.<br>
  lenslate lee el texto de la pantalla y pinta la traducción justo encima, en tu propio PC.
</p>

<p align="center">
  <a href="LICENSE"><img alt="Licencia: GPL-3.0-or-later" src="https://img.shields.io/github/license/malnon-labs/lenslate"></a>
  <a href="https://github.com/malnon-labs/lenslate/releases/latest"><img alt="Última versión" src="https://img.shields.io/github/v/release/malnon-labs/lenslate"></a>
  <img alt="Plataforma: Linux y Windows" src="https://img.shields.io/badge/platform-Linux%20%7C%20Windows-informational">
</p>

<p align="center">🇬🇧 <a href="README.md">English</a> · 🇨🇳 <a href="README.zh-CN.md">简体中文</a> · 🇧🇷 <a href="README.pt-BR.md">Português (Brasil)</a> · 🇪🇸 <b>Español</b> · 🇯🇵 <a href="README.ja.md">日本語</a> · 🇰🇷 <a href="README.ko.md">한국어</a> · 🇷🇺 <a href="README.ru.md">Русский</a></p>

<p align="center"><img src="screenshots/hero.png" alt="Un diálogo de un juego japonés y la misma pantalla con los recuadros en inglés de lenslate" width="900"></p>
<p align="center"><sub><a href="https://www.freem.ne.jp/win/game/35454">リゲルと3つの魔魂石</a> (un RPG gratuito que solo existe en japonés), traducido en el PC con PLaMo 3 Translate.</sub></p>

lenslate es para los juegos que no están traducidos a tu idioma: juegos independientes y doujin que solo existen en 🇯🇵 japonés, juegos
🇨🇳 chinos, 🇰🇷 coreanos, 🇷🇺 rusos o 🇬🇧 ingleses. También funciona con manga, cómics y capturas de pantalla.
Haz clic una vez en el juego (o dibuja un recuadro alrededor del texto) y lenslate lo mantiene traducido mientras juegas: los menús,
los diálogos y las descripciones aparecen en tu idioma en el mismo sitio, un poco como Google Lens, pero en vivo.

**Hecho primero para Linux**, ahora también para Windows. En Windows ya hay varias herramientas así. lenslate está pensado para los escritorios
Linux (por ahora KDE Plasma en Wayland y los escritorios X11) y dibuja sus recuadros por encima de los juegos a pantalla completa, también en Wayland.

- **La traducción va sobre el texto.** Sin segunda ventana ni barra de subtítulos. Cada texto recibe un recuadro con su traducción, en el
  mismo sitio y más o menos del mismo tamaño.
- **Privado, funciona en tu PC.** La lectura y la traducción se hacen en tu ordenador, sin cuenta y sin internet una vez configurado. Los
  traductores en línea (Google, DeepL y otros) están ahí si los quieres, y están apagados hasta que los actives.
- **Funciona sin tarjeta gráfica.** Los traductores pequeños usan el procesador. Con una tarjeta gráfica, un modelo de IA local da
  diálogos más naturales y lee las líneas anteriores para saber quién habla.
- **Se mantiene al día solo.** Más o menos una vez por segundo lee solo lo que ha cambiado, y recuerda cada línea traducida: un menú que ya
  has visto aparece al instante.
- **Corrígelo una vez y queda corregido.** Corrige una traducción o el nombre de un personaje y lenslate usará tu versión desde entonces.
- **Libros, cómics y documentos.** Dale un archivo (EPUB, CBZ, DOCX, subtítulos y más) y recibe una copia traducida a su lado, o pega un texto.
- **También imágenes de páginas web.** Una extensión experimental para Firefox traduce el texto de mangas, cómics y banners.
  [Cómo instalarla](docs/USAGE.md#browser-extension-experimental) (en inglés).
- **Plugins de juego opcionales.** En juegos de Unity, RPG Maker MV/MZ y Ren'Py, lenslate también puede traducir dentro del propio juego.
- **Tus idiomas:** 🇯🇵 🇨🇳 🇬🇧 🇰🇷 🇷🇺 🇪🇸 🇧🇷, de cualquiera a cualquier otro. Mira [Idiomas](#idiomas).

> **Estado:** versión temprana. Se ha probado en pocas configuraciones y todavía no está pulida. Cuenta con algún fallo y, por favor,
> [avisa de lo que vaya mal](#informar-de-problemas). Las ventanas de lenslate todavía no están en español: aquí los botones
> aparecen con su nombre en inglés. Esta página no la ha revisado aún un hablante nativo; las correcciones son bienvenidas.

| | Dónde |
| --- | --- |
| **Probado** con juegos reales | KDE Plasma 6 (Wayland) · X11 (Linux Mint 22 Cinnamon) · dos monitores y escala del 125 % |
| **Nuevo: Windows 10 / 11** | un solo PC por ahora (Windows 11, Radeon RX 580): tres juegos japoneses traducidos en vivo con la versión 0.6, en ventana y a pantalla completa; la versión 0.7 aún no se ha probado allí, ni tampoco tarjetas NVIDIA o Intel, ni dos monitores |
| **Probado en parte** | niri (dentro de KDE, con una imagen de prueba) · compartir pantalla en otros escritorios Wayland (solo probado en KDE) · plugins de juego (RPG Maker MZ en un juego real; Unity y Ren'Py solo en carpetas de prueba) · la extensión del navegador (solo Firefox en Fedora) · el instalador (contenedores limpios de Fedora, Debian, Ubuntu, Arch y openSUSE) |
| **Sin probar** | Hyprland · Sway · juegos a pantalla completa exclusiva |
| **Aún no funciona** | GNOME en Wayland (no puede mostrar los recuadros) |

## Idiomas

<table>
  <tr><td align="center"><img src="screenshots/ja-en.png" width="760" alt="japonés → inglés"><br>🇯🇵 japonés → 🇬🇧 inglés<br><sub>PLaMo 3 Translate (tarjeta gráfica)</sub></td></tr>
  <tr><td align="center"><img src="screenshots/zh-en.png" width="760" alt="chino → inglés"><br>🇨🇳 chino → 🇬🇧 inglés<br><sub>Gemma 4 E2B (tarjeta gráfica)</sub></td></tr>
  <tr><td align="center"><img src="screenshots/en-pt.png" width="760" alt="inglés → portugués (Brasil)"><br>🇬🇧 inglés → 🇧🇷 portugués (Brasil)<br><sub>OPUS (en el procesador, sin tarjeta gráfica)</sub></td></tr>
</table>

| lenslate lee | 🇯🇵 japonés · 🇨🇳 chino (simplificado y tradicional) · 🇬🇧 inglés · 🇰🇷 coreano · 🇷🇺 ruso · 🇪🇸 español · 🇧🇷 portugués; 14 más de forma experimental |
| --- | --- |
| **y traduce a** | 🇬🇧 inglés · 🇨🇳 chino (simplificado) · 🇪🇸 español · 🇧🇷 portugués (Brasil) · 🇯🇵 japonés · 🇰🇷 coreano · 🇷🇺 ruso; 55 más de forma experimental |

- **Con el modelo de IA** en la tarjeta gráfica, o con un traductor en línea, cada idioma que lee se puede traducir a cualquier otro. Un solo
  modelo cubre todos los pares. Gemma, el modelo predeterminado, los hace todos; PLaMo no tiene portugués y es mejor en japonés ↔ inglés.
- **Sin tarjeta gráfica,** unos traductores pequeños traducen del inglés y al inglés en los siete idiomas principales (y del inglés a 20 de los
  experimentales); los demás pares pasan por el inglés, en dos pasos. Son literales y flojos con palabras sueltas (los menús salen de
  listas preparadas); el modelo de IA suena más natural.

## Todo tipo de texto

No solo diálogos: los menús, las pantallas de estado, las descripciones, los cómics y los vídeos con subtítulos en la imagen también reciben sus recuadros.

<table>
  <tr><th>Original</th><th>Con lenslate</th></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/sts-stats-en.png" width="400" alt="Pantalla de estado, inglés"></td>
    <td align="center" valign="middle"><img src="screenshots/sts-stats-en-zh.png" width="400" alt="Pantalla de estado, chino"></td>
  </tr>
  <tr><td colspan="2" align="center">Pantalla de estado: 🇬🇧 inglés → 🇨🇳 chino<br><sub>Gemma 4 E2B (tarjeta gráfica)</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/sts-settings-en.png" width="400" alt="Menú, inglés"></td>
    <td align="center" valign="middle"><img src="screenshots/sts-settings-en-pt.png" width="400" alt="Menú, portugués (Brasil)"></td>
  </tr>
  <tr><td colspan="2" align="center">Menú: 🇬🇧 inglés → 🇧🇷 portugués (Brasil)<br><sub>OPUS (en el procesador, sin tarjeta gráfica)</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/comic-ja.jpg" width="400" alt="Cómic, japonés"></td>
    <td align="center" valign="middle"><img src="screenshots/comic-ja-en.jpg" width="400" alt="Cómic, inglés"></td>
  </tr>
  <tr><td colspan="2" align="center">Cómic: 🇯🇵 japonés → 🇬🇧 inglés<br><sub>PLaMo 3 Translate (tarjeta gráfica). <a href="https://www.peppercarrot.com">Pepper&amp;Carrot</a>, David Revoy, CC-BY 4.0</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/video-ja.jpg" width="400" alt="Vídeo en marcha, japonés"></td>
    <td align="center" valign="middle"><img src="screenshots/video-ja-en.jpg" width="400" alt="Vídeo en marcha, inglés"></td>
  </tr>
  <tr><td colspan="2" align="center">Vídeo en marcha: 🇯🇵 japonés → 🇬🇧 inglés. Alrededor de 1 segundo de retraso<br><sub>PLaMo 3 Translate (tarjeta gráfica). <a href="https://durian.blender.org">Sintel</a> © Blender Foundation, CC-BY 3.0</sub></td></tr>
</table>

## Descargar e instalar

**Windows 10 / 11:** ejecuta `lenslate-<versión>-setup.exe` (unos 200 MB) de la [página de versiones](https://github.com/malnon-labs/lenslate/releases/latest). Se instala solo para tu
usuario y no necesita administrador. El archivo no lleva firma digital, así que Windows puede preguntar una vez: *Más información* >
*Ejecutar de todas formas*. Añade **lenslate** al menú Inicio y configura sus atajos; un instalador más nuevo lo actualiza, y se quita en
*Configuración > Aplicaciones* de Windows.

**Linux:** descarga `lenslate-<versión>.tar.gz` (unos 6 MB) de la [página de versiones](https://github.com/malnon-labs/lenslate/releases/latest) y luego:

```sh
tar xf lenslate-*.tar.gz && cd lenslate-*/
./install.sh
```

El instalador añade lo que falte desde los paquetes de tu distribución (solo entonces pide tu contraseña), pone **lenslate** en el menú de
aplicaciones y, en KDE, configura los atajos de teclado. `./install.sh --uninstall` lo quita. ¿Prefieres git?
`git clone https://github.com/malnon-labs/lenslate.git && cd lenslate && ./install.sh`.

Para comprobar la descarga, baja el archivo `.sha256` de la misma versión y ejecuta `sha256sum -c lenslate-*.tar.gz.sha256` en la carpeta
que contiene los dos. En Windows, compáralo con lo que muestra `Get-FileHash lenslate-*-setup.exe` en PowerShell.

**Sin instalar: AppImage.** En la misma página están `lenslate-<versión>-x86_64.AppImage` (unos 360 MB), un solo archivo que funciona sin
instalar, y `lenslate-<versión>-offline-x86_64.AppImage` (unos 1,5 GB), que ya trae los traductores 🇯🇵→🇬🇧, 🇨🇳→🇬🇧 y 🇬🇧→🇧🇷 para un PC sin
internet. Hazlo ejecutable (`chmod +x lenslate-*.AppImage`) y ábrelo. En KDE Wayland necesita los paquetes Python Qt de tu distribución
para mostrar los recuadros (te dice cuáles faltan).

**¿Funcionará en mi sistema?** lenslate está probado en **KDE Plasma 6 (Wayland)**, en **escritorios X11** (Linux Mint 22 Cinnamon) y en un PC con
**Windows 11** (versión 0.6). El instalador de Linux es compatible con Fedora, Arch, Debian 13+, Ubuntu 25.04+, openSUSE y Linux Mint 22. Qué funciona en cada
escritorio: [docs/CAPTURE.md](docs/CAPTURE.md) (en inglés).

## Tu primera traducción

1. Abre **lenslate** desde el menú de aplicaciones (en Windows, el menú Inicio). La primera vez, una página pregunta qué traduces, de qué idioma y
   a cuál, y muestra cuánto se va a descargar antes de bajar nada.
2. Abre el juego y haz clic en su nombre en la ventana de lenslate, o pulsa **Choose area…** y luego haz clic en el juego, para traducirlo entero
   (las traducciones siguen a la ventana si se mueve). También puedes dibujar un recuadro solo alrededor del texto que quieras.
3. La traducción aparece encima. Activa **Auto** para que siga al día mientras juegas, y usa **Boxes** para ocultarla o mostrarla.

<sub>Dentro del juego basta una tecla: Ctrl+Alt+Z pregunta qué traducir y después apaga y enciende la traducción. Ctrl+Alt+X vuelve a leer la
pantalla. En Windows y KDE se configuran solas; para otros escritorios mira [los atajos en la guía](docs/USAGE.md#hotkeys-and-commands) (en inglés).</sub>

## Un vistazo

<table>
  <tr>
    <td align="center"><img src="screenshots/translate-page.png" alt="Todo lo que necesitas mientras juegas: la última línea, los idiomas y los interruptores" width="380"><br>Todo lo que necesitas mientras juegas: la última línea, los idiomas y los interruptores</td>
    <td align="center"><img src="screenshots/books-page.png" alt="Libros, cómics, documentos y subtítulos de un archivo" width="380"><br>Libros, cómics, documentos y subtítulos de un archivo</td>
  </tr>
  <tr>
    <td align="center"><img src="screenshots/names.png" alt="Nombres de personajes, traducidos siempre igual" width="380"><br>Nombres de personajes, traducidos siempre igual</td>
    <td align="center"><img src="screenshots/game.png" alt="Texto de la historia sobre el mapa, traducido en su sitio" width="380"><br>Texto de la historia sobre el mapa, traducido en su sitio</td>
  </tr>
</table>

La lista completa de funciones está en [docs/FEATURES.md](docs/FEATURES.md) (en inglés).

<sub>Los nombres y el arte de los juegos de las capturas son de sus dueños y solo se muestran para ilustrar lenslate: Risk of Rain 2 (Hopoo Games /
Gearbox), Slay the Spire 2 (Mega Crit) y <a href="https://www.freem.ne.jp/win/game/35454">リゲルと3つの魔魂石</a> (de Chie), cuyas condiciones permiten usar capturas para
presentar el juego. Cómics: Pepper&amp;Carrot de David Revoy (CC-BY 4.0). Película: Sintel © Blender Foundation (CC-BY 3.0).</sub>

## ¿lenslate o un traductor de archivos del juego?

Herramientas como [RuneTranslate](https://runetranslate.itch.io/runetranslate) o Translator++ traducen un juego editando sus archivos: la traducción se
hace una vez, antes de jugar. Si el motor de tu juego es compatible, esa es la experiencia más cómoda, porque no hay nada más en marcha mientras juegas.

lenslate no toca el juego. Úsalo cuando el motor no sea compatible, cuando no puedas o no quieras cambiar los archivos, o para cosas que no
son juegos. A cambio, la lectura y la traducción trabajan mientras juegas, en el procesador o en la tarjeta gráfica.

Con algunos motores lenslate también puede ir por el otro camino: sus **plugins de juego** opcionales traducen *dentro* del juego en **Unity** (mediante
XUnity.AutoTranslator), **RPG Maker MV / MZ** y **Ren'Py 7 / 8**. Los juegos de RPG Maker se pueden traducir incluso por adelantado, y así cada línea
aparece al momento. El programa del juego no cambia, y el servidor de lenslate (`lenslate serve`) tiene que estar en marcha mientras juegas: sin él, el juego
sigue en su idioma original. Se guarda una copia de cada archivo que se cambia, y `lenslate hook remove` lo deja como estaba.
[Paso a paso](docs/USAGE.md#hooks-translation-inside-the-game-no-screen-reading) (en inglés).

## Conviene saber

- **La primera vez descarga cosas.** Los modelos de lectura y los traductores se bajan una sola vez (alrededor de 1 GB por par de idiomas).
- **Las letras decorativas** (logotipos, títulos con brillo o contorno) se leen mal a menudo. El texto normal de menús y diálogos se lee bien.
- **Algunos modelos de IA son solo para uso personal.** PLaMo y Sugoi son gratuitos para uso personal y no comercial; la licencia se muestra en
  la descarga. Todas las licencias: [NOTICE.md](NOTICE.md) (en inglés).
- **Nuevo en 0.7:** siete idiomas, de cualquiera a cualquier otro, y 55 más experimentales; libros, cómics, documentos y texto pegado; globos de
  manga leídos columna a columna; una sola tecla para todo; configuración en una página y una ventana más sencilla. Mira el
  [registro de cambios](CHANGELOG.md) (en inglés).

## Informar de problemas

¿Has encontrado un fallo? [Abre una incidencia (issue)](https://github.com/malnon-labs/lenslate/issues/new/choose), si puede ser en inglés, y di qué ha pasado, qué esperabas y en qué juego. Añade lo que copia *Menu > Help > Copy debug
info*: la versión, tu sistema y los ajustes principales, sin texto leído ni nombres de juegos. Una grabación de depuración es lo que más ayuda:
[cómo hacerla](docs/USAGE.md#troubleshooting--contributing). Contiene capturas de tu juego, así que revísala antes de adjuntarla. Si algo no funciona en absoluto, añade también la salida de `lenslate selftest`. Problemas de seguridad: [SECURITY.md](SECURITY.md).

## Más (en inglés)

- [Usar lenslate](docs/USAGE.md): todos los comandos, ajustes, traductores y plugins de juego.
- [Funciones](docs/FEATURES.md) · [Privacidad](docs/PRIVACY.md): qué sale a internet y qué se queda en tu PC. Sin cuenta ni telemetría.
- [Captura en cada escritorio](docs/CAPTURE.md) · [Licencias de lo que se descarga](NOTICE.md) · [Colaborar](CONTRIBUTING.md)

## Licencia

[GPL-3.0-or-later](LICENSE).
