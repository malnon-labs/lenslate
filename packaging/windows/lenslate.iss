; lenslate's installer (Inno Setup 6), made by build.ps1. For the current user only: no administrator question, and
; everything is under %LOCALAPPDATA%\Programs\lenslate. Settings, translations and downloaded models are elsewhere
; (%APPDATA%\lenslate, %LOCALAPPDATA%\lenslate) and stay after an uninstall unless the user says otherwise.
#ifndef Version
  #error run build.ps1
#endif

[Setup]
AppId={{7C1B5B0E-3C0B-4B54-9E0E-6D3B6A8E7F21}
AppName=lenslate
AppVersion={#Version}
AppPublisher=malnon-labs
AppPublisherURL=https://github.com/malnon-labs/lenslate
AppSupportURL=https://github.com/malnon-labs/lenslate/issues
DefaultDirName={autopf}\lenslate
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
DisableDirPage=auto
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
OutputBaseFilename=lenslate-{#Version}-setup
SetupIconFile=..\lenslate.ico
UninstallDisplayIcon={app}\app\packaging\lenslate.ico
UninstallDisplayName=lenslate
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
LZMAUseSeparateProcess=yes
; close.py ends lenslate itself (the Restart Manager does not reach windows without a title bar)
CloseApplications=no

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "ko"; MessagesFile: "compiler:Languages\Korean.isl"
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[CustomMessages]
en.AtLogin=Start lenslate with Windows (in the tray)
pt.AtLogin=Iniciar o lenslate com o Windows (minimizado na bandeja)
ja.AtLogin=Windows の起動時に lenslate を自動起動する（トレイに常駐）
ko.AtLogin=Windows 시작 시 lenslate 자동 실행(트레이로 시작)
ru.AtLogin=Запускать lenslate при входе в Windows (свёрнутым в трей)
en.RemoveData=Also delete lenslate's settings, saved translations and downloaded models?%n%nChoose No to keep them for a later install.
pt.RemoveData=Excluir também as configurações, as traduções salvas e os modelos baixados do lenslate?%n%nEscolha Não para mantê-los para uma instalação futura.
ja.RemoveData=lenslate の設定、保存した翻訳、ダウンロードしたモデルも削除しますか？%n%n「いいえ」を選ぶと、次にインストールするときのために残しておきます。
ko.RemoveData=lenslate의 설정, 저장된 번역, 다운로드한 모델도 삭제할까요?%n%n아니요를 선택하면 나중에 다시 설치할 때를 위해 남겨 둡니다.
ru.RemoveData=Удалить также настройки lenslate, сохранённые переводы и скачанные модели?%n%nНажмите «Нет», чтобы сохранить их для следующей установки.
en.NotEmpty=This folder already has other files in "app", "python" or "hf". Please choose an empty folder.
pt.NotEmpty=Esta pasta já tem outros arquivos em "app", "python" ou "hf". Escolha uma pasta vazia.
ja.NotEmpty=このフォルダーの「app」「python」「hf」には別のファイルがあります。空のフォルダーを選んでください。
ko.NotEmpty=이 폴더의 "app", "python" 또는 "hf"에 다른 파일이 있습니다. 빈 폴더를 선택하세요.
ru.NotEmpty=В этой папке уже есть другие файлы в «app», «python» или «hf». Выберите пустую папку.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
Name: "atlogin"; Description: "{cm:AtLogin}"; Flags: unchecked

[InstallDelete]
; (only in a folder that already holds lenslate: PrepareToInstall refuses others with folders of these names)
; an update leaves no file of the old version behind
Type: filesandordirs; Name: "{app}\app"; Check: WasOurs
Type: filesandordirs; Name: "{app}\python"; Check: WasOurs
Type: filesandordirs; Name: "{app}\hf"; Check: WasOurs
Type: files; Name: "{userstartup}\lenslate.lnk"; Tasks: not atlogin

[Files]
Source: "{#From}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\lenslate"; Filename: "{app}\python\pythonw.exe"; Parameters: "-X utf8 ""{app}\app\lenslate.py"" gui"; WorkingDir: "{app}"; IconFilename: "{app}\app\packaging\lenslate.ico"; AppUserModelID: "malnon-labs.lenslate"
Name: "{autodesktop}\lenslate"; Filename: "{app}\python\pythonw.exe"; Parameters: "-X utf8 ""{app}\app\lenslate.py"" gui"; WorkingDir: "{app}"; IconFilename: "{app}\app\packaging\lenslate.ico"; AppUserModelID: "malnon-labs.lenslate"; Tasks: desktopicon
Name: "{userstartup}\lenslate"; Filename: "{app}\python\pythonw.exe"; Parameters: "-X utf8 ""{app}\app\lenslate.py"" gui --tray"; WorkingDir: "{app}"; IconFilename: "{app}\app\packaging\lenslate.ico"; AppUserModelID: "malnon-labs.lenslate"; Tasks: atlogin

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: "-X utf8 ""{app}\app\lenslate.py"" gui"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,lenslate}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; what Python compiled while running
Type: filesandordirs; Name: "{app}\app"
Type: filesandordirs; Name: "{app}\python"

[Code]
var OursBefore: Boolean;      { asked once, before anything is deleted: the first deleted folder holds the proof }

function Ours: Boolean;       { lenslate.cmd: also an update that was broken off halfway }
begin
  Result := FileExists(ExpandConstant('{app}\app\packaging\windows\close.py')) or FileExists(ExpandConstant('{app}\lenslate.cmd'));
end;

function WasOurs: Boolean;
begin
  Result := OursBefore;
end;

function Close(More: String): Boolean;
var Code: Integer;
begin
  Result := True;
  if FileExists(ExpandConstant('{app}\python\python.exe')) and FileExists(ExpandConstant('{app}\app\packaging\windows\close.py')) then
    Result := Exec(ExpandConstant('{app}\python\python.exe'),
      '-X utf8 "' + ExpandConstant('{app}\app\packaging\windows\close.py') + '"' + More, '', SW_HIDE, ewWaitUntilTerminated, Code)
      and (Code = 0);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  OursBefore := Ours;
  if not OursBefore and (DirExists(ExpandConstant('{app}\app')) or DirExists(ExpandConstant('{app}\python'))
                   or DirExists(ExpandConstant('{app}\hf'))) then
    Result := CustomMessage('NotEmpty')
  else if not Close('') then
    Result := SetupMessage(msgSetupAppRunningError);
  StringChangeEx(Result, '%1', 'lenslate', True);
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if Step = usUninstall then
    Close(' --uninstall');
  if (Step = usPostUninstall) and not UninstallSilent then
    if SuppressibleMsgBox(CustomMessage('RemoveData'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then
    begin
      DelTree(ExpandConstant('{userappdata}\lenslate'), True, True, True);
      DelTree(ExpandConstant('{localappdata}\lenslate'), True, True, True);
    end;
end;
