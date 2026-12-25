; Inno Setup 6. Built by build.ps1, which passes Version.
; Installs for the current user only, so it never needs administrator rights.
#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppId={{6E0E7C1B-6C0D-4B52-9E4C-3E3C5D0A7F21}
AppName=Echo Desktop Agent
AppVersion={#Version}
AppVerName=Echo Desktop Agent {#Version}
AppPublisher=Echo
VersionInfoVersion={#Version}
DefaultDirName={localappdata}\Programs\Echo Desktop Agent
DefaultGroupName=Echo
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
OutputDir=..\dist
OutputBaseFilename=EchoSetup-{#Version}
SetupIconFile=echo.ico
UninstallDisplayIcon={app}\Echo.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; Held by every running Echo (main.py). Setup and the uninstaller ask you to close it first.
AppMutex=Local\EchoDesktopAgentRunning

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked

[InstallDelete]
; An update must not leave old program parts behind. Your data is in another folder.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Echo\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Echo"; Filename: "{app}\Echo.exe"; AppUserModelID: "Echo.DesktopAgent"
Name: "{group}\Echo setup"; Filename: "{app}\Echo.exe"; Parameters: "--setup"
Name: "{group}\Echo text mode"; Filename: "{app}\EchoConsole.exe"
Name: "{group}\Check what works"; Filename: "{cmd}"; Parameters: "/k """"{app}\EchoConsole.exe"" --check"""; IconFilename: "{app}\EchoConsole.exe"
Name: "{group}\Uninstall Echo"; Filename: "{uninstallexe}"
Name: "{userdesktop}\Echo"; Filename: "{app}\Echo.exe"; AppUserModelID: "Echo.DesktopAgent"; Tasks: desktopicon

[Registry]
; Echo itself writes these when you turn on "Start Echo when I sign in". Uninstalling always removes them.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "Echo Desktop Agent"; Flags: uninsdeletevalue dontcreatekey
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"; ValueType: none; ValueName: "Echo Desktop Agent"; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\Echo.exe"; Description: "Start Echo"; Flags: nowait postinstall skipifsilent

[Code]
function HasParameter(const Name: String): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), Name) = 0 then
      Result := True;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ExitCode: Integer;
  RemoveData: Boolean;
begin
  if CurUninstallStep <> usUninstall then
    Exit;
  if UninstallSilent then
    RemoveData := HasParameter('/DELETEDATA')
  else
    RemoveData := MsgBox('Also delete everything Echo saved on this laptop?' + #13#10#13#10 +
      'That is its memory, reminders, routines, settings, logs, downloaded voice files, and the saved keys and sign-ins ' +
      'for web search, Google and Spotify. This can''t be undone.' + #13#10#13#10 +
      'Choose No if you want to install Echo again later.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES;
  if RemoveData then
    if not Exec(ExpandConstant('{app}\EchoConsole.exe'), '--remove-data', '', SW_HIDE, ewWaitUntilTerminated, ExitCode)
       or (ExitCode <> 0) then
      SuppressibleMsgBox('Some of the data couldn''t be deleted. Delete this folder yourself:' + #13#10 +
        ExpandConstant('{localappdata}\Echo Desktop Agent') + #13#10#13#10 +
        'Saved sign-ins are in the Windows Credential Manager, under "Echo Desktop Agent (installed)".',
        mbError, MB_OK, IDOK);
end;
