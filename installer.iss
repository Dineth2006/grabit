; GrabIt installer — compile with Inno Setup (ISCC.exe installer.iss)
; Free: https://jrsoftware.org/isdl.php
; Run build.bat FIRST so dist\GrabIt exists.

#define MyAppName "GrabIt"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "GrabIt"
#define MyAppExeName "GrabIt.exe"
; Folder that contains the browser extension (loaded in chrome://extensions)
#define ExtFolder "extension"

[Setup]
AppId={{8F1B2A4C-6E9D-4A7E-B3C1-2D5F9A0C4E87}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=output
OutputBaseFilename=GrabIt-Setup-{#MyAppVersion}
SetupIconFile=assets\grabit.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "dist\GrabIt\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#ExtFolder}\*"; DestDir: "{app}\extension"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent
