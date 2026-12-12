#ifndef AppVersion
  #define AppVersion "0.5.0"
#endif

[Setup]
AppId={{8B58C3F4-20E7-4DB4-A09A-9B72B8B8A0F2}
AppName=FrameSense
AppVersion={#AppVersion}
AppPublisher=FrameSense
DefaultDirName={localappdata}\Programs\FrameSense
DefaultGroupName=FrameSense
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist\installer
OutputBaseFilename=FrameSense-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\assets\framesense.ico
UninstallDisplayIcon={app}\FrameSense.exe
ArchitecturesInstallIn64BitMode=x64
ArchitecturesAllowed=x64

[Files]
Source: "..\dist\FrameSense\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\FrameSense"; Filename: "{app}\FrameSense.exe"
Name: "{autodesktop}\FrameSense"; Filename: "{app}\FrameSense.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Run]
Filename: "{app}\FrameSense.exe"; Description: "Launch FrameSense"; Flags: postinstall nowait skipifsilent
