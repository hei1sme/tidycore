#ifndef MyAppVersion
  #define MyAppVersion "2.4.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\dist\TidyCore"
#endif
#ifndef OutputDir
  #define OutputDir "..\release"
#endif

[Setup]
AppId={{8E3C6F2A-7B41-4D9E-A5C2-9F1B4E8D2A10}
AppName=TidyCore
AppVersion={#MyAppVersion}
AppPublisher=TidyCore
AppPublisherURL=https://github.com/hei1sme/tidycore
AppSupportURL=https://github.com/hei1sme/tidycore/issues
AppUpdatesURL=https://github.com/hei1sme/tidycore/releases
DefaultDirName={autopf}\TidyCore
DefaultGroupName=TidyCore
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
CloseApplications=force
RestartApplications=yes
OutputDir={#OutputDir}
OutputBaseFilename=TidyCore-Setup-v{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\TidyCore.exe
#ifdef SetupIconFile
SetupIconFile={#SetupIconFile}
#endif
LicenseFile=..\LICENSE

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "startup"; Description: "Run TidyCore when I sign in to Windows"; GroupDescription: "Startup:"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\TidyCore"; Filename: "{app}\TidyCore.exe"
Name: "{autodesktop}\TidyCore"; Filename: "{app}\TidyCore.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "TidyCore"; ValueData: """{app}\TidyCore.exe"" --startup"; Tasks: startup; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"; ValueType: binary; ValueName: "TidyCore"; ValueData: "02 00 00 00 00 00 00 00 00 00 00 00"; Tasks: startup; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "TidyCore"; Flags: uninsdeletevalue dontcreatekey
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"; ValueName: "TidyCore"; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\TidyCore.exe"; Description: "{cm:LaunchProgram,TidyCore}"; Flags: nowait postinstall skipifsilent
