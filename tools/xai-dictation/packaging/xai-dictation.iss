; Inno Setup — xTalk (Talk to Your Computer)
; X.com-style dark wizard: black bg + light text (readable on all pages).
; Compile after PyInstaller: ISCC tools\xai-dictation\packaging\xai-dictation.iss
;
; Optional Authenticode (scripts/build_xai_dictation.ps1 when XTALK_SIGN_* set):
;   ISCC /DSIGNING /Sxtalksign="signtool.exe sign ... $f" xai-dictation.iss
; Without SIGNING, Setup.exe is unsigned (SmartScreen "Unknown publisher" — expected).
; See docs/xai-dictation/SMARTSCREEN.md

#define MyAppName "xTalk"
#define MyAppVersion "1.0.2"
#define MyAppPublisher "Netwrx Solutions Limited"
#define MyAppExeName "xtalk.exe"
#define MyAppId "Netwrx.xTalk"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppVerName=xTalk 1.0.2 — Talk to Your Computer
DefaultDirName={localappdata}\xTalk
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
DisableWelcomePage=yes
DisableDirPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\..\dist\xai-dictation
OutputBaseFilename=xTalk-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
WizardSizePercent=100
SetupIconFile=
UninstallDisplayIcon={app}\{#MyAppExeName}
CloseApplications=yes
RestartApplications=no
ArchitecturesInstallIn64BitMode=x64compatible
#ifdef SIGNING
; Name must match /Sxtalksign=... passed by build_xai_dictation.ps1
SignTool=xtalksign
SignedUninstaller=yes
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional icons:"; Flags: unchecked
Name: "startupicon"; Description: "Start with Windows"; GroupDescription: "Startup:"; Flags: checkedonce

[Files]
Source: "..\..\..\dist\xai-dictation\app\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Comment: "Talk to Your Computer"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; Comment: "Talk to Your Computer"
Name: "{userstartup}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: startupicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\xTalk\prefs.json"

[Code]
{ X.com dark mode — Inno color literals are BGR }
const
  CBg    = $000000; { #000000 }
  CPanel = $1C1816; { #16181c }
  CText  = $EAE9E7; { #e7e9ea }
  CMuted = $7B7671; { #71767b }

procedure ApplyXDarkTheme;
begin
  WizardForm.Color := CBg;
  WizardForm.Font.Color := CText;
  WizardForm.MainPanel.Color := CBg;
  WizardForm.InnerPage.Color := CPanel;

  WizardForm.PageNameLabel.Font.Color := CText;
  WizardForm.PageDescriptionLabel.Font.Color := CMuted;
  WizardForm.WelcomeLabel1.Font.Color := CText;
  WizardForm.WelcomeLabel2.Font.Color := CMuted;
  WizardForm.FinishedLabel.Font.Color := CText;
  WizardForm.FinishedHeadingLabel.Font.Color := CText;
  WizardForm.SelectDirLabel.Font.Color := CText;
  WizardForm.DiskSpaceLabel.Font.Color := CMuted;
  WizardForm.SelectTasksLabel.Font.Color := CText;
  WizardForm.ReadyLabel.Font.Color := CText;
  WizardForm.StatusLabel.Font.Color := CText;
  WizardForm.FilenameLabel.Font.Color := CMuted;
  WizardForm.TasksList.Font.Color := CText;

  WizardForm.Bevel.Visible := False;
  WizardForm.Bevel1.Visible := False;
end;

procedure InitializeWizard();
begin
  ApplyXDarkTheme;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  ApplyXDarkTheme;
end;
