[Setup]
AppName=SnowOverlay
AppVersion=1.0
DefaultDirName={autopf}\SnowOverlay
DefaultGroupName=SnowOverlay
OutputBaseFilename=SnowOverlay-Setup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\SnowOverlay.exe
PrivilegesRequired=lowest
Compression=lzma
SolidCompression=yes

[Files]
Source: "dist\SnowOverlay\*"; DestDir: "{app}"; Flags: recursesubdirs

[Icons]
Name: "{group}\SnowOverlay"; Filename: "{app}\SnowOverlay.exe"
Name: "{autodesktop}\SnowOverlay"; Filename: "{app}\SnowOverlay.exe"

[Run]
Filename: "{app}\SnowOverlay.exe"; Description: "Launch SnowOverlay"; Flags: nowait postinstall skipifsilent