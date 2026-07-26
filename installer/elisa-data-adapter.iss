; Inno Setup script for the ELISA data adapter.
;
; Packages the PyInstaller onedir build (py_elisa_reader.exe + _internal\) into a single
; setup.exe. Build the exe first, then compile this script:
;
;   cd src && uv run pyinstaller py_elisa_reader.spec --noconfirm
;   & "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" /DMyAppVersion=0.3.0 installer\elisa-data-adapter.iss
;
; The release workflow does both automatically and attaches the result to the GitHub Release.

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0-dev"
#endif

#define MyAppName "ELISA Data Adapter"
#define MyAppExeName "py_elisa_reader.exe"

[Setup]
; AppId must stay fixed forever - it is how Windows recognises an upgrade of an existing
; install rather than a second, parallel one. Never regenerate it.
AppId={{63C4762B-26C5-4696-BE40-2C8D14DAC811}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Konstantin Todte
AppSupportURL=https://github.com/Tok1cz/elisa-data-adapter/issues

; The Access VBA front end hardcodes C:\Synch\pdf_elisa_reader_v1\py_elisa_reader.exe, so the
; install location is not negotiable: hide the directory page and ignore any previous location.
DefaultDirName=C:\Synch\pdf_elisa_reader_v1
DisableDirPage=yes
UsePreviousAppDir=no
DisableProgramGroupPage=yes

; C:\Synch inherits its ACL from the drive root, where standard users only get read access.
PrivilegesRequired=admin

OutputDir=.
OutputBaseFilename=elisa-data-adapter-setup-v{#MyAppVersion}
SetupIconFile=..\doc.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[InstallDelete]
; PyInstaller's _internal\ contents change between builds (dropped DLLs, renamed extension
; modules). Overwriting in place would leave orphans behind, so wipe it first. Safe to delete
; wholesale: nothing but the build output ever lives in there.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\src\dist\py_elisa_reader\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Code]
{ The adapter talks to Server DB.accdb through the 64-bit Access ODBC driver. A missing driver
  is the most common cause of "it installed but does nothing", so check up front. Warn only -
  installing the engine afterwards is perfectly fine. }
function InitializeSetup(): Boolean;
begin
  Result := True;
  { HKLM64 forces the native registry view; Setup itself is 32-bit and would otherwise see the
    32-bit driver list under WOW6432Node. }
  if not RegKeyExists(HKLM64, 'SOFTWARE\ODBC\ODBCINST.INI\Microsoft Access Driver (*.mdb, *.accdb)') then
  begin
    if MsgBox('The 64-bit Microsoft Access ODBC driver was not found.' + #13#10#13#10 +
              'Without it (AccessDatabaseEngine_X64.exe) the adapter cannot write to' + #13#10 +
              'C:\synch\Server DB.accdb.' + #13#10#13#10 +
              'Continue with the installation anyway?',
              mbConfirmation, MB_YESNO) = IDNO then
      Result := False;
  end;
end;
