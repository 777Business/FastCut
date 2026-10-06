; Inno Setup Script for FastCut v1.0.0
; Compiles a professional Windows Installer: FastCut_Setup_v1.0.0.exe

#define MyAppName "FastCut"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Vassity"
#define MyAppURL "https://buymeacoffee.com/vassity"
#define MyAppExeName "FastCut.exe"

[Setup]
AppId={{C28E825F-59F6-4D66-8A61-2A62C6A03F54}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\FastCut
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=C:\ShadowGarden\Apps\FastCut\dist\installer
OutputBaseFilename=FastCut_Setup_v1.0.0
SetupIconFile=C:\ShadowGarden\Apps\FastCut\static\icon.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
ChangesAssociations=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "contextmenu"; Description: "Add 'Cut Silence with FastCut' to right-click menu"; GroupDescription: "Windows Explorer Integration:"

[Files]
Source: "C:\ShadowGarden\Apps\FastCut\dist\FastCut\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "C:\ShadowGarden\Apps\FastCut\config.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "C:\ShadowGarden\Apps\FastCut\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "C:\ShadowGarden\Apps\FastCut\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\static\icon.ico"
Name: "{autoprograms}\{#MyAppName}\Uninstall FastCut"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\static\icon.ico"; Tasks: desktopicon

[Registry]
; Context menu for video files (.mp4, .mov, .mkv, .webm)
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\video\shell\FastCut"; ValueType: string; ValueName: ""; ValueData: "Cut Silence with FastCut"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\video\shell\FastCut"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\static\icon.ico"""; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\video\shell\FastCut\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Flags: uninsdeletekey; Tasks: contextmenu

; Context menu for audio files (.mp3, .wav, .m4a, .flac)
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\audio\shell\FastCut"; ValueType: string; ValueName: ""; ValueData: "Cut Silence with FastCut"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\audio\shell\FastCut"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\static\icon.ico"""; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\audio\shell\FastCut\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Flags: uninsdeletekey; Tasks: contextmenu

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
