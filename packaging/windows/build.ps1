# Build lenslate's Windows installer. Needs Windows x64, Python 3.13 (its pip only: nothing is installed into it) and
# internet. Run from anywhere:
#
#   powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1            dist\lenslate-<version>-setup.exe
#   ... -DirOnly                                 stop before packing: build\windows\lenslate (run its lenslate.cmd)
#
# Inside: python.org's embeddable Python (its programs are signed, unlike a frozen .exe, which virus scanners often
# mistake for malware), the packages of requirements-gui.txt and requirements-engine.txt, every text-reading model,
# and the app. Every download outside PyPI is pinned and checked against a SHA-256 recorded here.
param([switch]$DirOnly, [string]$Python = "")
$ErrorActionPreference = "Stop"; $ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = "Tls12"
$Src = (Resolve-Path "$PSScriptRoot\..\..").Path
$Work = "$Src\build\windows"; $Dir = "$Work\lenslate"; $Dl = "$Src\build\downloads"

$PyUrl = "https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip"
$PySha = "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38"
# Inno Setup's compiler, unpacked from its NuGet package (nothing is installed on the build PC)
$InnoUrl = "https://api.nuget.org/v3-flatcontainer/tools.innosetup/6.7.3/tools.innosetup.6.7.3.nupkg"
$InnoSha = "f780898e402ff80612cc8d9fcb8c6e02932bd1cb4c900ffdaa31f9341cfb49f4"

function Say($t) { Write-Host "==> $t" }
function Run { $exe, $rest = $args; $eap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
  & $exe @rest 2>&1 | ForEach-Object { "$_" }; $ErrorActionPreference = $eap
  if ($LASTEXITCODE) { throw "$exe failed with $LASTEXITCODE" } }
function Fetch($url, $sha, $name) {
  New-Item -ItemType Directory -Force $Dl | Out-Null; $f = "$Dl\$name"
  if (!(Test-Path $f) -or (Get-FileHash $f).Hash -ne $sha) {
    Invoke-WebRequest $url -OutFile "$f.part" -UseBasicParsing
    if ((Get-FileHash "$f.part").Hash -ne $sha) { throw "checksum mismatch: $url" }
    Move-Item -Force "$f.part" $f }
  $f }

$Version = [regex]::Match((Get-Content "$Src\version.py" -Raw), '(?m)^VERSION = "(.*)"').Groups[1].Value
Say "lenslate $Version"
if (Test-Path $Work) { Remove-Item -Recurse -Force $Work }
New-Item -ItemType Directory -Force "$Dir\app", "$Src\dist" | Out-Null
if (!$Python) { $Python = (Get-Command py -EA 0 | ForEach-Object { & py -3.13 -c "import sys; print(sys.executable)" }) }
if (!$Python) { $Python = (Get-Command python).Source }
if ((& $Python -c "import sys; print('%d.%d' % sys.version_info[:2])") -ne "3.13") { throw "Python 3.13 is needed to fetch the packages" }

Say "Python"
Expand-Archive (Fetch $PyUrl $PySha "python-embed.zip") "$Dir\python"
$Py = "$Dir\python\python.exe"
# the only places this Python looks in: the PC's own Python packages and settings are never read
Set-Content "$Dir\python\python313._pth" "python313.zip`r`n.`r`nLib\site-packages`r`n..\app" -Encoding ascii

Say "Qt and the engine packages"
$Site = "$Dir\python\Lib\site-packages"
Run $Python -m pip install -q --disable-pip-version-check --no-compile --only-binary ":all:" --target $Site -r "$Src\requirements-gui.txt" -r "$Src\requirements-engine.txt"
Remove-Item -Recurse -Force "$Site\bin" -EA 0
# Qt's developer programs, and plugins for Qt modules that are not in this package (they could not load)
Remove-Item "$Site\PySide6\*.exe"
foreach ($d in "plugins\sqldrivers", "plugins\designer", "plugins\qmltooling", "plugins\platforminputcontexts\qtvirtualkeyboardplugin.dll",
              "plugins\imageformats\qpdf.dll", "qml\QtQuick\Scene2D", "qml\QtQuick\Scene3D", "qml\QtQuick\Pdf",
              "qml\QtQuick\VirtualKeyboard", "qml\QtQml\StateMachine") { Remove-Item -Recurse -Force "$Site\PySide6\$d" -EA 0 }
# Microsoft's C++ runtime beside python.exe: onnxruntime needs it and brings none, and a fresh Windows has none
foreach ($d in "msvcp140.dll", "msvcp140_1.dll", "vcruntime140.dll", "vcruntime140_1.dll") { Copy-Item -Force "$Site\PySide6\$d" "$Dir\python\" }

Say "the app"
foreach ($n in "requirements-engine.txt", "requirements-gui.txt", "README.md", "LICENSE", "NOTICE.md", "CHANGELOG.md",
                "seeds", "i18n", "samples", "hooks", "packaging") { Copy-Item -Recurse "$Src\$n" "$Dir\app\" }
Copy-Item "$Src\*.py", "$Src\*.qml" "$Dir\app\"
if (Test-Path "$Src\COMMIT") { Copy-Item "$Src\COMMIT" "$Dir\app\" }
elseif (Get-Command git -EA 0) { $c = cmd /c "git -C `"$Src`" rev-parse --short=12 HEAD 2>nul"; if ($c) { Set-Content "$Dir\app\COMMIT" $c -Encoding ascii } }
Set-Content "$Dir\lenslate.cmd" "@`"%~dp0python\python.exe`" -X utf8 `"%~dp0app\lenslate.py`" %*" -Encoding ascii

Say "text-reading models (inside, so nothing is fetched later)"
$env:HF_HUB_CACHE = "$Dir\hf"; $env:HF_HUB_DISABLE_SYMLINKS = "1"; $env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"
$env:LENSLATE_OCR_GPU = "off"; $env:PYTHONIOENCODING = "utf-8"
Run $Py -X utf8 "$Src\packaging\windows\warm.py" "$Dir\app\ocr_server.py" "$Work\probe.png"
Remove-Item Env:HF_HUB_CACHE, Env:LENSLATE_OCR_GPU

Say "every program library finds what it needs"
Run $Python "$Src\packaging\windows\imports.py" "$Dir\python"
Get-ChildItem $Dir -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
if ($DirOnly) { Say "ready: $Dir"; exit 0 }

Say "the installer"
Expand-Archive -Force (Copy-Item (Fetch $InnoUrl $InnoSha "innosetup.nupkg") "$Work\inno.zip" -PassThru).FullName "$Work\inno"
Run "$Work\inno\tools\ISCC.exe" /Qp "/DVersion=$Version" "/DFrom=$Dir" "/O$Src\dist" "$Src\packaging\windows\lenslate.iss"
$Out = "$Src\dist\lenslate-$Version-setup.exe"
if ((Get-Item $Out).Length -gt 2000000000) { throw "over GitHub's 2 GB per file" }
Set-Content "$Out.sha256" ("{0}  lenslate-{1}-setup.exe" -f (Get-FileHash $Out).Hash.ToLower(), $Version) -Encoding ascii
Say ("{0} ({1:n0} MB)" -f $Out, ((Get-Item $Out).Length / 1MB))
