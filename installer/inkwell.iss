; Inkwell — Inno Setup 6 script (per-user install, no admin)
#define MyAppName "Inkwell"
#define MyAppVersion "1.15.0"
#define MyAppPublisher "Squid"

[Setup]
AppId={{B7E4C2A1-6F3D-4A8E-9C5B-2D1F8A7E6C34}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Inkwell
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=Inkwell-Setup-1.15.0
SetupIconFile=.cache\inkwell.ico
UninstallDisplayIcon={app}\icon.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "startup"; Description: "Start Inkwell when Windows starts"; GroupDescription: "Startup:"

[Files]
Source: ".cache\layout\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Inkwell"; Filename: "{app}\inkwell.cmd"; IconFilename: "{app}\icon.ico"
Name: "{autodesktop}\Inkwell"; Filename: "{app}\inkwell.cmd"; IconFilename: "{app}\icon.ico"; Tasks: desktopicon
Name: "{userstartup}\Inkwell"; Filename: "{app}\inkwell-hidden.vbs"; IconFilename: "{app}\icon.ico"; Tasks: startup

[Run]
Filename: "{app}\inkwell.cmd"; Description: "Open Inkwell"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\stop-inkwell.cmd"; Flags: runhidden waituntilterminated; RunOnceId: "StopInkwell"

[UninstallDelete]
Type: files; Name: "{app}\config.json"
Type: files; Name: "{app}\config.json.tmp"
Type: files; Name: "{app}\google-state.json"
Type: files; Name: "{app}\google-state.json.tmp"
Type: files; Name: "{app}\events.json"
Type: files; Name: "{app}\inkwell.pid"
Type: filesandordirs; Name: "{app}\__pycache__"
