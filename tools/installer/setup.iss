; Bộ cài OpenGuard Kids cho máy của trẻ. Build bằng tools\installer\build.ps1
[Setup]
AppName=OpenGuard Kids
AppVersion=1.0
DefaultDirName={autopf}\OpenGuardKids
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=dist
OutputBaseFilename=OGK-Setup
Compression=lzma2
SolidCompression=yes

[Files]
Source: "build\dist\OGK-Agent\*"; DestDir: "{app}\agent"; Flags: recursesubdirs ignoreversion
Source: "build\dist\OGK-GocCuaCon\*"; DestDir: "{app}\ui"; Flags: recursesubdirs ignoreversion
Source: "configure.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "remove.ps1"; DestDir: "{app}"; Flags: ignoreversion

[UninstallRun]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\remove.ps1"""; Flags: runhidden waituntilterminated; RunOnceId: "RemoveService"

[Code]
var
  ServerPage: TInputQueryWizardPage;
  OptionPage: TInputOptionWizardPage;

procedure InitializeWizard;
begin
  ServerPage := CreateInputQueryPage(wpWelcome, 'Máy chủ OpenGuard Kids', 'Máy của trẻ sẽ kết nối tới đâu?',
    'Máy chủ ở máy khác phải dùng https://. Vân tay chứng chỉ (SHA-256) có thể để trống.');
  ServerPage.Add('Địa chỉ máy chủ:', False);
  ServerPage.Add('Vân tay chứng chỉ:', False);
  ServerPage.Values[0] := ExpandConstant('{param:server|https://}');
  ServerPage.Values[1] := ExpandConstant('{param:pin|}');

  OptionPage := CreateInputOptionPage(ServerPage.ID, 'Tùy chọn', 'Bảo vệ bộ lọc web',
    'Tài khoản Windows của trẻ không được là quản trị viên.', False, False);
  OptionPage.Add('Chặn DNS-over-HTTPS để trình duyệt không vượt bộ lọc');
end;

function ValidUrl(const Url: String): Boolean;
var
  U: String;
begin
  U := Lowercase(Url);
  Result := ((Pos('https://', U) = 1) and (Length(U) > 8)) or (Pos('http://127.0.0.1', U) = 1)
    or (Pos('http://localhost', U) = 1);
  Result := Result and (Pos(' ', U) = 0) and (Pos('"', U) = 0);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Pin: String;
begin
  Result := True;
  if CurPageID <> ServerPage.ID then exit;
  ServerPage.Values[0] := Trim(ServerPage.Values[0]);
  Pin := Lowercase(Trim(ServerPage.Values[1]));
  StringChangeEx(Pin, ':', '', True);
  ServerPage.Values[1] := Pin;
  if not ValidUrl(ServerPage.Values[0]) then
  begin
    MsgBox('Địa chỉ phải có dạng https://máy-chủ:cổng', mbError, MB_OK);
    Result := False;
  end
  else if (Pin <> '') and ((Length(Pin) <> 64) or (Pos('"', Pin) > 0) or (Pos(' ', Pin) > 0)) then
  begin
    MsgBox('Vân tay SHA-256 phải gồm 64 ký tự.', mbError, MB_OK);
    Result := False;
  end;
end;

{ Cài đè: dừng dịch vụ cũ trước khi chép tệp }
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Result := '';
  Exec('powershell.exe', '-NoProfile -Command "Stop-Service OGKAgentService -Force -ErrorAction SilentlyContinue; ' +
    'Get-Process OGK-Agent, OGK-GocCuaCon -ErrorAction SilentlyContinue | Stop-Process -Force"',
    '', SW_HIDE, ewWaitUntilTerminated, Code);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Params: String;
  Code: Integer;
begin
  if CurStep <> ssPostInstall then exit;
  Params := '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\configure.ps1') +
    '" -ServerUrl "' + ServerPage.Values[0] + '"';
  if ServerPage.Values[1] <> '' then
    Params := Params + ' -PinnedCertSha256 "' + ServerPage.Values[1] + '"';
  if OptionPage.Values[0] then
    Params := Params + ' -BlockDoh';
  if (not Exec('powershell.exe', Params, '', SW_HIDE, ewWaitUntilTerminated, Code)) or (Code <> 0) then
    MsgBox('Không khởi động được dịch vụ. Xem nhật ký ogk-setup.log trong thư mục TEMP.', mbError, MB_OK);
end;
