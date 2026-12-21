; Inno Setup 6.7+. tools/build.ps1 supplies the version and clean build path.
#ifndef MyAppVersion
  #error Build using tools/build.ps1
#endif
#ifndef AppSource
  #define AppSource "build\release\dist\GrabIt"
#endif

[Setup]
AppId={{8F1B2A4C-6E9D-4A7E-B3C1-2D5F9A0C4E87}
AppName=GrabIt
AppVersion={#MyAppVersion}
VersionInfoVersion={#MyAppVersion}
AppPublisher=GrabIt
AppPublisherURL=https://github.com/Dineth2006/grabit
DefaultDirName={localappdata}\Programs\GrabIt
DefaultGroupName=GrabIt
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
DisableDirPage=auto
DisableReadyPage=yes
DisableFinishedPage=no
OutputDir=output\{#MyAppVersion}
OutputBaseFilename=GrabIt-Setup-{#MyAppVersion}
SetupIconFile=assets\grabit.ico
UninstallDisplayIcon={app}\GrabIt.exe
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern dynamic windows11 includetitlebar
WizardSmallImageFile=assets\grabit.png
WizardSmallImageFileDynamicDark=assets\grabit.png
WizardImageFile=assets\grabit.png
WizardImageBackColor=$F8F6F5
WizardImageBackColorDynamicDark=$231D1B
WizardSizePercent=125,120
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
SetupWindowTitle=GrabIt   -   Setup
FinishedHeadingLabel=GrabIt is ready
FinishedLabel=Your download manager and browser extension files are installed. Open the extension folder for instructions to connect Chrome or Edge.
SelectTasksLabel2=Choose how you want to access GrabIt.
ButtonInstall=&Install GrabIt
ButtonFinish=&Done

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "{#AppSource}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "extension\*"; DestDir: "{app}\extension"; Flags: ignoreversion
Source: "extension\OFL.txt"; DestDir: "{app}\_internal\app\fonts"; Flags: ignoreversion

[Icons]
Name: "{group}\GrabIt"; Filename: "{app}\GrabIt.exe"
Name: "{group}\Browser extension"; Filename: "{app}\extension"
Name: "{autodesktop}\GrabIt"; Filename: "{app}\GrabIt.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\GrabIt.exe"; Description: "Launch GrabIt"; Flags: nowait postinstall skipifsilent
Filename: "{app}\extension"; Description: "Open the browser extension folder"; Flags: shellexec postinstall skipifsilent unchecked
Filename: "{app}\GrabIt.exe"; Flags: nowait skipifnotsilent; Check: IsUpdate

[Code]
function IsUpdate: Boolean;
var I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), '/UPDATE') = 0 then Result := True;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if IsUpdate then Sleep(2500);
end;

procedure AddFeature(Page: TWizardPage; Y: Integer; Number, Heading, Detail: String);
var
  Tile: TPanel;
  Name, Description: TNewStaticText;
begin
  Tile := TPanel.Create(Page);
  Tile.Parent := Page.Surface;
  Tile.SetBounds(0, ScaleY(Y), ScaleX(42), ScaleY(42));
  Tile.BevelOuter := bvNone;
  Tile.StyleElements := [];
  Tile.Caption := Number;
  Tile.Font.Name := 'Segoe UI Semibold';
  Tile.Font.Size := 12;
  if IsDarkInstallMode then begin
    Tile.Color := $51312B;
    Tile.Font.Color := $FF9183;
  end else begin
    Tile.Color := $FFF0ED;
    Tile.Font.Color := $EF5E4B;
  end;
  Name := TNewStaticText.Create(Page);
  Name.Parent := Page.Surface;
  Name.Left := ScaleX(56);
  Name.Top := ScaleY(Y);
  Name.Font.Name := 'Segoe UI Semibold';
  Name.Font.Size := 11;
  Name.Caption := Heading;
  Description := TNewStaticText.Create(Page);
  Description.Parent := Page.Surface;
  Description.AutoSize := False;
  Description.WordWrap := True;
  Description.SetBounds(ScaleX(56), ScaleY(Y+21), Page.SurfaceWidth-ScaleX(56), ScaleY(34));
  Description.Caption := Detail;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  { Measure the current caption after Inno has assigned the page text. }
  with WizardForm.PageNameLabel do begin
    AdjustHeight;
    WizardForm.PageDescriptionLabel.Top := Top + Height + ScaleY(3);
  end;
end;

procedure InitializeWizard;
var
  Page: TWizardPage;
begin
  with WizardForm.PageNameLabel do begin
    Font.Name := 'Segoe UI Semibold';
    Font.Size := 13;
    WizardForm.PageDescriptionLabel.Left := Left;
    WizardForm.PageDescriptionLabel.Top := Top + Height + ScaleY(2);
  end;
  WizardForm.FinishedHeadingLabel.Font.Name := 'Segoe UI Semibold';
  Page := CreateCustomPage(wpWelcome, 'Welcome to GrabIt', 'Version {#MyAppVersion}   /   Windows');
  AddFeature(Page, 10, '01', 'Desktop download manager', 'Queue files, schedule transfers and follow each connection.');
  AddFeature(Page, 74, '02', 'Browser extension', 'Connect Chrome or Edge after setup. You decide which downloads to send.');
  AddFeature(Page, 138, '03', 'Updates on your terms', 'GrabIt checks for new releases and asks before downloading an update.');
end;
