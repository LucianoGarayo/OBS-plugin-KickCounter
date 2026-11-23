; Instalador de Contador Kick para Windows 10 y 11.
;
; Se compila con Inno Setup 6 o 7 (ISCC.exe). El script
; compilar_windows.bat genera primero el .exe y luego este instalador.
;
; El instalador pregunta en qué carpeta instalar y usa por defecto una
; carpeta del usuario (no requiere permisos de administrador). El programa
; guarda contador.txt, perfiles.json, contador.log y copias/ junto al .exe,
; así que la carpeta elegida tiene que ser escribible por el usuario.

#define MiAppNombre "Contador Kick"
#define MiAppVersion "1.0.0"
#define MiAppEditor "Luciano Garayo"
#define MiExe "ContadorKick.exe"
#define MiIdApp "{{7F3B2C1A-9D4E-4A6B-8C2D-5E1F0A3B6C7D}"

[Setup]
AppId={#MiIdApp}
AppName={#MiAppNombre}
AppVersion={#MiAppVersion}
AppVerName={#MiAppNombre} {#MiAppVersion}
AppPublisher={#MiAppEditor}
AppComments=Contador para el chat de Kick con overlay para OBS
DefaultDirName={localappdata}\Programs\{#MiAppNombre}
DefaultGroupName={#MiAppNombre}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=ContadorKick-Instalador-{#MiAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=icono.ico
UninstallDisplayName={#MiAppNombre}
UninstallDisplayIcon={app}\{#MiExe}
VersionInfoVersion={#MiAppVersion}
VersionInfoCompany={#MiAppEditor}
VersionInfoDescription=Instalador de {#MiAppNombre}
VersionInfoProductName={#MiAppNombre}
VersionInfoProductVersion={#MiAppVersion}
MinVersion=10.0
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UsePreviousAppDir=yes
CloseApplications=yes

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Messages]
SelectDirDesc=Elegí dónde instalar Contador Kick. El programa guarda el contador, los perfiles y las copias en esta misma carpeta, así que elegí una carpeta donde tu usuario pueda escribir.

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el escritorio"; GroupDescription: "Accesos directos:"
Name: "inicio"; Description: "Iniciar Contador Kick al encender la computadora"; GroupDescription: "Inicio automático:"

[Files]
Source: "dist\{#MiExe}"; DestDir: "{app}"; Flags: ignoreversion
; Configuración genérica del repositorio, sin datos del autor ni credenciales.
Source: "config.example.json"; DestName: "config.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "dist\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\Manual de usuario.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MiAppNombre}"; Filename: "{app}\{#MiExe}"
Name: "{group}\Manual de usuario"; Filename: "{sys}\notepad.exe"; Parameters: """{app}\Manual de usuario.md"""
Name: "{group}\Desinstalar {#MiAppNombre}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MiAppNombre}"; Filename: "{app}\{#MiExe}"; Tasks: desktopicon
Name: "{userstartup}\{#MiAppNombre}"; Filename: "{app}\{#MiExe}"; Tasks: inicio

[Run]
Filename: "{app}\{#MiExe}"; Description: "Ejecutar {#MiAppNombre}"; Flags: nowait postinstall skipifsilent

[Code]
function RutaProtegida(const Ruta: string): Boolean;
var
  Elegida: string;
  Sistema: string;
begin
  Result := False;
  Elegida := AddBackslash(Lowercase(Ruta));

  Sistema := AddBackslash(Lowercase(ExpandConstant('{commonpf}')));
  if Pos(Sistema, Elegida) = 1 then Result := True;

  Sistema := AddBackslash(Lowercase(ExpandConstant('{commonpf32}')));
  if Pos(Sistema, Elegida) = 1 then Result := True;

  Sistema := AddBackslash(Lowercase(ExpandConstant('{commonpf64}')));
  if Pos(Sistema, Elegida) = 1 then Result := True;

  Sistema := AddBackslash(Lowercase(ExpandConstant('{win}')));
  if Pos(Sistema, Elegida) = 1 then Result := True;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;

  if CurPageID = wpSelectDir then
  begin
    if RutaProtegida(WizardDirValue) then
    begin
      MsgBox(
        'Elegí una carpeta donde tu usuario pueda escribir.' + #13#10 +
        'El programa guarda el contador, los perfiles y las copias junto al ejecutable.' + #13#10 + #13#10 +
        'Por ejemplo: ' + ExpandConstant('{localappdata}') + '\Programs\{#MiAppNombre}',
        mbError, MB_OK
      );
      Result := False;
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and (not UninstallSilent) then
  begin
    MsgBox(
      'Contador Kick se desinstaló.' + #13#10 + #13#10 +
      'Tus datos (contador.txt, perfiles.json, contador.log y la carpeta copias) ' +
      'se conservaron en:' + #13#10 + ExpandConstant('{app}'),
      mbInformation, MB_OK
    );
  end;
end;
