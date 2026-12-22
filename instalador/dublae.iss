; Montado pelo montar.py. Instala só para a pessoa, sem pedir senha de administrador.
[Setup]
AppId={{6D0B6C1E-3B0B-4B57-9E0C-5C7D7A6B21F4}
AppName=AI Dubber
AppVersion={#Versao}
AppPublisher=AI Dubber
AppPublisherURL=https://girakk15.github.io/ai-dubber/
AppSupportURL=https://github.com/girakk15/ai-dubber/issues
AppUpdatesURL=https://github.com/girakk15/ai-dubber/releases
AppCopyright=© AI Dubber
; o que aparece em Propriedades > Detalhes do instalador
VersionInfoVersion={#Versao}
VersionInfoProductName=AI Dubber
VersionInfoCompany=AI Dubber
VersionInfoDescription=Instalador do AI Dubber
DefaultDirName={localappdata}\Programs\AI Dubber
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
LicenseFile=..\licencas\CONDICOES-DE-USO.txt
SetupIconFile=..\web\icones\dublae.ico
UninstallDisplayIcon={app}\web\icones\dublae.ico
OutputDir=saida
OutputBaseFilename=AI-Dubber-{#Versao}-instalador
Compression=lzma2/max
SolidCompression=yes
; a cara do programa: segue o tema claro/escuro do Windows, com a lateral escura das fitas e a logo no canto (desenhadas por visual\desenhar.py)
WizardStyle=modern dynamic windows11 hidebevels
WizardBackColor=#ffffff
WizardBackColorDynamicDark=#101216
WizardImageFile=visual\lateral-*.png
WizardImageFileDynamicDark=visual\lateral-*.png
WizardSmallImageFile=visual\canto-*.png
WizardSmallImageFileDynamicDark=visual\canto-*.png
DisableWelcomePage=no
CloseApplications=force
RestartApplications=no

[Languages]
Name: "br"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Messages]
WelcomeLabel1=Instalar o AI Dubber
WelcomeLabel2=Isto instala o [name/ver] só para você, sem pedir senha de administrador.%n%nAs suas dublagens ficam guardadas no seu computador.
FinishedHeadingLabel=Tudo pronto
FinishedLabelNoIcons=O AI Dubber foi instalado no seu computador.
FinishedLabel=O AI Dubber foi instalado no seu computador. Você encontra ele no menu Iniciar.

[Tasks]
Name: "atalho"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
; numa atualização, tira as peças da versão anterior. As dublagens ficam em outro lugar
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\ffmpeg"
Type: filesandordirs; Name: "{app}\web"
Type: filesandordirs; Name: "{app}\licencas"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: filesandordirs; Name: "{app}\programa"
Type: files; Name: "{app}\*.py"

[Files]
Source: "_pacote\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\AI Dubber"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\programa\app.py"""; WorkingDir: "{app}"; IconFilename: "{app}\web\icones\dublae.ico"; Comment: "Dubla vídeos do YouTube na sua língua"
Name: "{autodesktop}\AI Dubber"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\programa\app.py"""; WorkingDir: "{app}"; IconFilename: "{app}\web\icones\dublae.ico"; Comment: "Dubla vídeos do YouTube na sua língua"; Tasks: atalho

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\programa\app.py"""; WorkingDir: "{app}"; Description: "Abrir o AI Dubber"; Flags: nowait postinstall skipifsilent
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\programa\app.py"""; WorkingDir: "{app}"; Flags: nowait; Check: AbrirDepois

[UninstallDelete]
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: filesandordirs; Name: "{app}\programa\__pycache__"

[Code]
function AbrirDepois: Boolean;
begin
  Result := WizardSilent and (ExpandConstant('{param:ABRIR|0}') = '1');
end;

{ espera o programa terminar de fechar; se ele continuar aberto, pede para a pessoa fechar }
function Fechado(Silencioso: Boolean): Boolean;
var
  N: Integer;
begin
  Result := True;
  repeat
    for N := 1 to 40 do
    begin
      if not CheckForMutexes('DublaeAberto') then Exit;
      Sleep(250);
    end;
    if Silencioso then Break;
  until MsgBox('O AI Dubber ainda está aberto. Feche todas as janelas dele, espere uns segundos e clique em OK.', mbInformation, MB_OKCANCEL) = IDCANCEL;
  Result := False;
end;

function InitializeSetup: Boolean;
begin
  Result := Fechado(WizardSilent);
end;

function InitializeUninstall: Boolean;
begin
  Result := Fechado(UninstallSilent);
end;

procedure CurUninstallStepChanged(Passo: TUninstallStep);
var
  Dados: String;
begin
  Dados := ExpandConstant('{localappdata}\AI Dubber');
  if (Passo = usPostUninstall) and DirExists(Dados) and not UninstallSilent then
    if MsgBox('Apagar também as suas dublagens e as vozes baixadas?' + #13#10#13#10 + Dados, mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(Dados, True, True, True);
end;
