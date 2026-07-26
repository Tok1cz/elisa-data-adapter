; Inno Setup script for the ELISA data adapter.
;
; Packages the PyInstaller onedir build (elisa-data-adapter.exe + _internal\) into a single
; setup.exe. Build the exe first, then compile this script:
;
;   cd src && uv run pyinstaller elisa-data-adapter.spec --noconfirm
;   & "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" /DMyAppVersion=0.3.0 installer\elisa-data-adapter.iss
;
; The release workflow does both automatically and attaches the result to the GitHub Release.

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0-dev"
#endif

#define MyAppName "ELISA Data Adapter"
#define MyAppExeName "elisa-data-adapter.exe"

[Setup]
; AppId must stay fixed forever - it is how Windows recognises an upgrade of an existing
; install rather than a second, parallel one. Never regenerate it.
AppId={{63C4762B-26C5-4696-BE40-2C8D14DAC811}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Konstantin Todte
AppSupportURL=https://github.com/Tok1cz/elisa-data-adapter/issues

; The Access VBA front end hardcodes the exe path, so the install location is fixed: hide the
; directory page and ignore any previous location (so old installs relocate here on upgrade).
; {commonpf64} is the real 64-bit Program Files (C:\Program Files) - the app and its Access
; ODBC driver are 64-bit.
DefaultDirName={commonpf64}\ELISA Data Adapter
DisableDirPage=yes
UsePreviousAppDir=no
DisableProgramGroupPage=yes

; 64-bit Windows only - {commonpf64} and the 64-bit Access ODBC driver both require it.
ArchitecturesAllowed=x64compatible

; Program Files is writable only by administrators, so installing needs elevation. The
; installed exe still runs as the normal user afterwards.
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
; Migration: pre-1.0 installs lived at C:\Synch\pdf_elisa_reader_v1. On upgrade to the new
; Program Files location, remove that stale directory. Only build output ever lived there; the
; Access database (C:\synch\Server DB.accdb) is elsewhere and untouched.
Type: filesandordirs; Name: "C:\Synch\pdf_elisa_reader_v1"

[Files]
Source: "..\src\dist\elisa-data-adapter\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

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
