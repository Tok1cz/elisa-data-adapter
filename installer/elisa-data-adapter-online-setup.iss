; Inno Setup script for the ELISA data adapter ONLINE installer / updater.
;
; Unlike elisa-data-adapter.iss (the self-contained, offline installer that embeds one
; specific PyInstaller build), this script embeds NO payload. It is a small, version-
; independent launcher the lab keeps forever. When run it:
;   1. reads the currently installed version from the app's registry uninstall key,
;   2. queries the public GitHub Releases API for the available versions,
;   3. lets you pick a version (defaulting to the latest stable release),
;   4. skips the install if you are already on the chosen version (unless /FORCE),
;   5. downloads that release's elisa-data-adapter-setup-vX.Y.Z.exe and runs it.
;
; The real install logic (install dir, ODBC check, upgrade detection) stays entirely in
; elisa-data-adapter.iss - this script only fetches and runs that installer.
;
; Requires Inno Setup 6.1+ (uses the built-in TDownloadWizardPage / DownloadTemporaryFile).
; No third-party plugins: the GitHub API call uses the WinHttp COM object.
;
; Build:
;   & "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" installer\elisa-data-adapter-online-setup.iss
; Output: installer\elisa-data-adapter-online-setup.exe
;
; Command-line switches (all optional):
;   /VERSION=0.3.0   install this exact version instead of the latest (also works with vX.Y.Z)
;   /FORCE=1         reinstall even if the target version is already installed
; With /VERYSILENT these make an unattended update possible.

#define MyToolName "ELISA Data Adapter Updater"
#define MyToolVersion "1.0.0"

; Repository and the fixed AppId of the *installed app* (from elisa-data-adapter.iss).
; Keep these in sync with that script - the AppId is how we find the installed version.
#define RepoOwner "Tok1cz"
#define RepoName "elisa-data-adapter"
#define AppUninstallId "{63C4762B-26C5-4696-BE40-2C8D14DAC811}"

[Setup]
; A NEW GUID, distinct from the app's AppId - this launcher is not the app and must never
; be mistaken for it (never uninstalls it, never shares its upgrade identity).
AppId={{D347E249-C57C-46B4-9123-648F6DD33488}
AppName={#MyToolName}
AppVersion={#MyToolVersion}
AppPublisher=Konstantin Todte
AppSupportURL=https://github.com/Tok1cz/elisa-data-adapter/issues

; This tool installs no files of its own - it only runs code and launches the downloaded
; installer. So: no install directory, and no Add/Remove Programs entry for the updater.
CreateAppDir=no
Uninstallable=no
DisableProgramGroupPage=yes
DisableWelcomePage=no

; The downloaded app installer requires admin (it writes C:\Synch). Requesting admin here
; means the child process inherits the elevation - no second UAC prompt.
PrivilegesRequired=admin

OutputDir=.
; Unversioned on purpose: the exe resolves the version at runtime, so one build is current
; forever. The release workflow attaches it to every GitHub Release under this name.
OutputBaseFilename=elisa-data-adapter-online-setup
SetupIconFile=..\doc.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Code]
const
  ApiReleases = 'https://api.github.com/repos/{#RepoOwner}/{#RepoName}/releases';
  ApiLatest   = 'https://api.github.com/repos/{#RepoOwner}/{#RepoName}/releases/latest';
  AssetUrlFmt = 'https://github.com/{#RepoOwner}/{#RepoName}/releases/download/%s/elisa-data-adapter-setup-%s.exe';

var
  ReleaseTags: TArrayOfString;   { all release tags, e.g. 'v0.3.0', newest first }
  LatestTag: String;             { latest stable tag (default selection) }
  InstalledVersion: String;      { app version currently installed, or '' }
  TargetTag: String;             { the tag chosen to install, e.g. 'v0.3.0' }
  ForceInstall: Boolean;         { /FORCE=1 }
  ShouldInstall: Boolean;        { decided per run: do we actually run the installer? }
  OutcomeMsg: String;            { shown on the Finished page }

  VersionPage: TWizardPage;
  VersionCombo: TNewComboBox;

  DownloadPage: TDownloadWizardPage;

{ ---- helpers ---------------------------------------------------------------- }

function StripV(const Tag: String): String;
begin
  Result := Tag;
  if (Length(Result) > 0) and ((Result[1] = 'v') or (Result[1] = 'V')) then
    Result := Copy(Result, 2, Length(Result) - 1);
end;

{ Reads DisplayVersion from the app installer's Inno uninstall key. Our 32-bit setup gets
  WOW6432Node redirection automatically (matching where the 32-bit app installer wrote it);
  the HKLM64 fallback covers a hypothetical 64-bit-mode install. Returns '' if not found. }
function GetInstalledVersion(): String;
var
  SubKey: String;
begin
  Result := '';
  SubKey := 'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{#AppUninstallId}_is1';
  if not RegQueryStringValue(HKLM, SubKey, 'DisplayVersion', Result) then
    if not RegQueryStringValue(HKLM64, SubKey, 'DisplayVersion', Result) then
      Result := '';
end;

{ GET a URL with WinHttp. GitHub's API rejects requests without a User-Agent, so set one.
  Raises on transport failure or non-200; the caller reports it. }
function HttpGet(const Url: String): String;
var
  WinHttp: Variant;
begin
  WinHttp := CreateOleObject('WinHttp.WinHttpRequest.5.1');
  WinHttp.Open('GET', Url, False);
  WinHttp.SetRequestHeader('User-Agent', 'elisa-data-adapter-updater');
  WinHttp.Send();
  if WinHttp.Status <> 200 then
    RaiseException('GitHub returned HTTP ' + IntToStr(WinHttp.Status) + ' for ' + Url);
  Result := WinHttp.ResponseText;
end;

{ Pulls every "tag_name":"..." value out of a releases JSON response, in document order
  (GitHub returns newest first). No JSON library needed - Inno has none. }
procedure ExtractTags(const Json: String; var Tags: TArrayOfString);
var
  s, tag: String;
  p, n: Integer;
begin
  SetArrayLength(Tags, 0);
  s := Json;
  repeat
    p := Pos('"tag_name":"', s);
    if p = 0 then
      Break;
    s := Copy(s, p + Length('"tag_name":"'), Length(s));
    p := Pos('"', s);
    if p = 0 then
      Break;
    tag := Copy(s, 1, p - 1);
    s := Copy(s, p + 1, Length(s));
    if tag <> '' then
    begin
      n := GetArrayLength(Tags);
      SetArrayLength(Tags, n + 1);
      Tags[n] := tag;
    end;
  until False;
end;

function IndexOfTag(const Tag: String): Integer;
var
  i: Integer;
begin
  Result := -1;
  for i := 0 to GetArrayLength(ReleaseTags) - 1 do
    if CompareText(ReleaseTags[i], Tag) = 0 then
    begin
      Result := i;
      Exit;
    end;
end;

{ Normalises a /VERSION=... argument (with or without leading 'v') to the matching real
  tag, or '' if it isn't a known release. }
function ResolveParamVersion(): String;
var
  pv: String;
  i: Integer;
begin
  Result := '';
  pv := Trim(ExpandConstant('{param:VERSION|}'));
  if pv = '' then
    Exit;
  for i := 0 to GetArrayLength(ReleaseTags) - 1 do
    if CompareText(StripV(ReleaseTags[i]), StripV(pv)) = 0 then
    begin
      Result := ReleaseTags[i];
      Exit;
    end;
end;

{ ---- setup lifecycle -------------------------------------------------------- }

function InitializeSetup(): Boolean;
var
  LatestTags: TArrayOfString;
begin
  Result := False;
  ForceInstall := ExpandConstant('{param:FORCE|0}') = '1';
  InstalledVersion := GetInstalledVersion();

  try
    ExtractTags(HttpGet(ApiReleases), ReleaseTags);
  except
    MsgBox('Could not reach GitHub to check for versions.' + #13#10#13#10 +
           GetExceptionMessage + #13#10#13#10 +
           'Check your internet connection and try again.', mbCriticalError, MB_OK);
    Exit;
  end;

  if GetArrayLength(ReleaseTags) = 0 then
  begin
    MsgBox('No releases were found for this project yet.', mbCriticalError, MB_OK);
    Exit;
  end;

  { Latest stable = the /releases/latest tag (excludes prereleases). Fall back to the first
    entry of /releases if that call fails (e.g. only prereleases exist). }
  LatestTag := '';
  try
    ExtractTags(HttpGet(ApiLatest), LatestTags);
    if GetArrayLength(LatestTags) > 0 then
      LatestTag := LatestTags[0];
  except
    { ignore - handled by the fallback below }
  end;
  if LatestTag = '' then
    LatestTag := ReleaseTags[0];

  Result := True;
end;

procedure InitializeWizard();
var
  Info: TNewStaticText;
  Hint: TNewStaticText;
  i, sel: Integer;
  ParamTag, InstalledLabel: String;
begin
  DownloadPage := CreateDownloadPage(SetupMessage(msgWizardPreparing),
    SetupMessage(msgPreparingDesc), nil);

  VersionPage := CreateCustomPage(wpWelcome, 'Select version',
    'Choose which release of the ELISA Data Adapter to install.');

  if InstalledVersion <> '' then
    InstalledLabel := 'Currently installed: v' + InstalledVersion
  else
    InstalledLabel := 'The adapter is not currently installed on this computer.';

  Info := TNewStaticText.Create(VersionPage);
  Info.Parent := VersionPage.Surface;
  Info.Top := 0;
  Info.Left := 0;
  Info.AutoSize := True;
  Info.Caption := InstalledLabel;

  VersionCombo := TNewComboBox.Create(VersionPage);
  VersionCombo.Parent := VersionPage.Surface;
  VersionCombo.Style := csDropDownList;
  VersionCombo.Left := 0;
  VersionCombo.Top := Info.Top + Info.Height + ScaleY(16);
  VersionCombo.Width := VersionPage.SurfaceWidth;
  for i := 0 to GetArrayLength(ReleaseTags) - 1 do
    VersionCombo.Items.Add(ReleaseTags[i]);

  { Preselect /VERSION if given and valid, else the latest stable release. }
  ParamTag := ResolveParamVersion();
  if ParamTag <> '' then
    sel := IndexOfTag(ParamTag)
  else
    sel := IndexOfTag(LatestTag);
  if sel < 0 then
    sel := 0;
  VersionCombo.ItemIndex := sel;

  Hint := TNewStaticText.Create(VersionPage);
  Hint.Parent := VersionPage.Surface;
  Hint.Left := 0;
  Hint.Top := VersionCombo.Top + VersionCombo.Height + ScaleY(12);
  Hint.AutoSize := True;
  Hint.Caption := 'The latest version (v' + StripV(LatestTag) +
    ') is selected. Pick an older one only to roll back.';
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  { Nothing to review - the version page is the only choice, and the work happens next. }
  Result := (PageID = wpReady);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = VersionPage.ID then
  begin
    TargetTag := VersionCombo.Items[VersionCombo.ItemIndex];
    if (not ForceInstall) and (StripV(TargetTag) = InstalledVersion) then
    begin
      if MsgBox('v' + InstalledVersion + ' is already installed.' + #13#10#13#10 +
                'Reinstall it anyway?', mbConfirmation, MB_YESNO) = IDNO then
      begin
        Result := False;   { stay on the page so they can pick a different version or cancel }
        Exit;
      end;
    end;
    ShouldInstall := True;
  end;
end;

{ Downloads the chosen release's installer and runs it. Returns True on success. }
function DownloadAndRun(): Boolean;
var
  Url: String;
  ResultCode: Integer;
begin
  Result := False;
  Url := Format(AssetUrlFmt, [TargetTag, TargetTag]);

  DownloadPage.Clear;
  DownloadPage.Add(Url, 'setup.exe', '');
  if not WizardSilent then
    DownloadPage.Show;
  try
    try
      DownloadPage.Download;
    except
      OutcomeMsg := 'Download failed for ' + TargetTag + ':' + #13#10 + GetExceptionMessage;
      Exit;
    end;
  finally
    if not WizardSilent then
      DownloadPage.Hide;
  end;

  { /VERYSILENT: no wizard, just a progress bar. Deliberately NOT /SUPPRESSMSGBOXES, so the
    app installer's 64-bit Access ODBC-driver warning still surfaces when relevant. Being
    already elevated, the child inherits admin without another UAC prompt. }
  if not Exec(ExpandConstant('{tmp}\setup.exe'), '/VERYSILENT /NORESTART', '',
              SW_SHOW, ewWaitUntilTerminated, ResultCode) then
  begin
    OutcomeMsg := 'Could not start the downloaded installer:' + #13#10 +
      SysErrorMessage(ResultCode);
    Exit;
  end;

  if ResultCode = 0 then
  begin
    OutcomeMsg := 'ELISA Data Adapter ' + TargetTag + ' was installed successfully.';
    Result := True;
  end
  else
    OutcomeMsg := 'The installer exited with code ' + IntToStr(ResultCode) +
      '. The update may not have completed.';
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep <> ssInstall then
    Exit;

  { Silent runs never touch the version page, so decide the target here. }
  if WizardSilent then
  begin
    if ResolveParamVersion() <> '' then
      TargetTag := ResolveParamVersion()
    else
      TargetTag := LatestTag;
    ShouldInstall := ForceInstall or (StripV(TargetTag) <> InstalledVersion);
  end;

  if ShouldInstall then
    DownloadAndRun()
  else
    OutcomeMsg := 'You are already on v' + InstalledVersion + '. Nothing to do.';
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID = wpFinished) and (OutcomeMsg <> '') then
    WizardForm.FinishedLabel.Caption := OutcomeMsg;
end;
