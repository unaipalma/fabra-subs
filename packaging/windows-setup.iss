; Instal·lador de fabra-subs per a Windows (Inno Setup 6).
;   iscc /DVersio=0.3.2 packaging\windows-setup.iss
; No demana administrador: s'instal·la a la carpeta de l'usuari i afegeix «fabra-subs» al PATH de l'usuari.

#ifndef Versio
  #define Versio "0.0.0"
#endif

[Setup]
AppId={{D62558C6-8F5D-41C9-972E-99ABD94BE532}
AppName=FABRA Subtítols
AppVersion={#Versio}
AppPublisher=Unai Palma
AppPublisherURL=https://github.com/unaipalma/fabra-subs
DefaultDirName={localappdata}\Programs\FABRA Subtitols
DefaultGroupName=FABRA Subtítols
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ChangesEnvironment=yes
OutputDir=..\dist
OutputBaseFilename=fabra-subs-windows-setup
SetupIconFile=icon\fabra-subs.ico
UninstallDisplayIcon={app}\FABRA-Subtitols.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
LicenseFile=llicencia-ca.txt

[Languages]
Name: "ca"; MessagesFile: "compiler:Languages\Catalan.isl"

[Tasks]
Name: "escriptori"; Description: "Crea una drecera a l'escriptori"; Flags: unchecked
Name: "path"; Description: "Afegeix l'ordre fabra-subs a la terminal"

[Files]
Source: "..\dist\fabra-subs\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\FABRA Subtítols"; Filename: "{app}\FABRA-Subtitols.exe"
Name: "{autodesktop}\FABRA Subtítols"; Filename: "{app}\FABRA-Subtitols.exe"; Tasks: escriptori

[Run]
Filename: "{app}\FABRA-Subtitols.exe"; Description: "Obre FABRA Subtítols"; Flags: nowait postinstall skipifsilent

[Code]
const EnvKey = 'Environment';

function SenseBarra(S: string): string;
begin
  Result := S;
  if (Length(Result) > 0) and (Result[Length(Result)] = '\') then
    Delete(Result, Length(Result), 1);
end;

function TreuDelPath(Path, Dir: string): string;
var P: Integer; Rest, Part: string;
begin
  Result := '';
  Rest := Path + ';';
  while Length(Rest) > 0 do begin
    P := Pos(';', Rest);
    Part := Copy(Rest, 1, P - 1);
    Delete(Rest, 1, P);
    if (Part <> '') and (CompareText(SenseBarra(Part), SenseBarra(Dir)) <> 0) then begin
      if Result <> '' then Result := Result + ';';
      Result := Result + Part;
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var Path, App: string;
begin
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('path') then begin
    App := ExpandConstant('{app}');
    if not RegQueryStringValue(HKCU, EnvKey, 'Path', Path) then Path := '';
    Path := TreuDelPath(Path, App);
    if Path <> '' then Path := Path + ';';
    RegWriteExpandStringValue(HKCU, EnvKey, 'Path', Path + App);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var Path: string;
begin
  if CurUninstallStep = usPostUninstall then
    if RegQueryStringValue(HKCU, EnvKey, 'Path', Path) then
      RegWriteExpandStringValue(HKCU, EnvKey, 'Path', TreuDelPath(Path, ExpandConstant('{app}')));
end;
