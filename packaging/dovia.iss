; Inno Setup script for Windows installer (build on Windows after PyInstaller).
; Requires: dist\native\dovia.exe (from packaging\dovia.spec)
#define MyAppName "DOVIA"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "DOVIA Local Edition"
[Setup]
AppId={{6E6D2F0F-5C55-4C7E-9C0E-D0A1A0000001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={localappdata}\Programs\DOVIA
DefaultGroupName=DOVIA
PrivilegesRequired=lowest
ChangesEnvironment=yes
OutputDir=..\dist\installers
OutputBaseFilename=DOVIA-{#MyAppVersion}-windows-x64-setup
SetupIconFile=..\packaging\dovia.ico
UninstallDisplayIcon={app}\dovia.exe
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
; User data lives in %USERPROFILE%\.dovia and is intentionally NOT removed by uninstaller.
[Files]
Source: "..\dist\native\dovia.exe"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\DOVIA"; Filename: "{app}\dovia.exe"; Parameters: "start"
[Registry]
Root: HKCU; Subkey: "Environment"; ValueType: expandsz; ValueName: "Path"; ValueData: "{olddata};{app}"; Check: NeedsAddPath(ExpandConstant('{app}'))
[Run]
Filename: "{app}\dovia.exe"; Parameters: "start"; Description: "Jalankan DOVIA"; Flags: postinstall nowait skipifsilent
[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
function NeedsAddPath(Param: string): Boolean;
var
  OrigPath: string;
begin
  if not RegQueryStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', OrigPath) then
  begin
    Result := True;
    exit;
  end;
  Result := Pos(';' + Uppercase(Param) + ';', ';' + Uppercase(OrigPath) + ';') = 0;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  OrigPath, NewPath, Entry, AppDir: string;
  Parts: TStringList;
  I: Integer;
begin
  if CurUninstallStep <> usPostUninstall then exit;
  AppDir := ExpandConstant('{app}');
  if not RegQueryStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', OrigPath) then exit;
  Parts := TStringList.Create;
  try
    Parts.Delimiter := ';';
    Parts.StrictDelimiter := True;
    Parts.DelimitedText := OrigPath;
    NewPath := '';
    for I := 0 to Parts.Count - 1 do
    begin
      Entry := Trim(Parts[I]);
      if (Entry = '') or (CompareText(Entry, AppDir) = 0) then continue;
      if NewPath <> '' then NewPath := NewPath + ';';
      NewPath := NewPath + Entry;
    end;
    RegWriteExpandStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', NewPath);
  finally
    Parts.Free;
  end;
end;
