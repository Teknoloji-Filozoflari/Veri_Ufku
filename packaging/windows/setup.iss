; Compiled by scripts/build_windows_installer.py. Installs for the current user, without
; administrator rights. Projects, settings and add-ons live outside {app} and stay.
#ifndef AppVersion
  #error AppVersion is required
#endif
#ifndef ProjectRoot
  #error ProjectRoot is required
#endif

[Setup]
AppId={{41C58F3A-C542-4A56-B88E-B3AAE2F67146}
AppName=Veri_Ufku
AppVersion={#AppVersion}
AppPublisher=Teknoloji Filozofları
AppPublisherURL=https://github.com/Teknoloji-Filozoflari/Veri_Ufku
AppSupportURL=https://github.com/Teknoloji-Filozoflari/Veri_Ufku/issues
DefaultDirName={localappdata}\Programs\Veri_Ufku
DefaultGroupName=Veri_Ufku
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#ProjectRoot}
OutputBaseFilename=Veri_Ufku-Setup-x64
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\Veri_Ufku.exe
LicenseFile={#ProjectRoot}\LICENSE
Compression=lzma2
LZMAUseSeparateProcess=yes
LZMANumBlockThreads=4
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[InstallDelete]
; A newer version must not find modules that only the older one had.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#ProjectRoot}\packaging\pyinstaller\dist\Veri_Ufku\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Veri_Ufku"; Filename: "{app}\Veri_Ufku.exe"
Name: "{autodesktop}\Veri_Ufku"; Filename: "{app}\Veri_Ufku.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Veri_Ufku.exe"; Description: "{cm:LaunchProgram,Veri_Ufku}"; Flags: nowait postinstall skipifsilent
