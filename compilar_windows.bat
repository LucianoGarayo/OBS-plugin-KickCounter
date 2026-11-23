@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo.
echo == Contador Kick: compilacion para Windows 10/11 ==
echo.

where py >nul 2>nul
if not errorlevel 1 (
    set "PY=py -3"
) else (
    set "PY=python"
)

%PY% --version >nul 2>nul
if errorlevel 1 (
    echo No se encontro Python 3.
    echo Instalalo desde https://www.python.org/downloads/windows/
    pause
    exit /b 1
)

if not exist ".venv-win\Scripts\python.exe" (
    echo Creando entorno virtual...
    %PY% -m venv .venv-win
    if errorlevel 1 goto :error
)

call ".venv-win\Scripts\activate.bat"
python -m pip install --upgrade pip
if errorlevel 1 goto :error
python -m pip install -r requirements-build.txt
if errorlevel 1 goto :error

echo.
echo Generando ContadorKick.exe...
python -m PyInstaller --noconfirm --clean app.spec
if errorlevel 1 goto :error

copy /Y "config.example.json" "dist\config.json" >nul
copy /Y "README.md" "dist\README.md" >nul
copy /Y "Manual de usuario.md" "dist\Manual de usuario.md" >nul

set "ISCC="
for %%D in (
    "%ProgramFiles(x86)%\Inno Setup 6"
    "%ProgramFiles%\Inno Setup 6"
    "%LocalAppData%\Programs\Inno Setup 6"
    "%ProgramFiles%\Inno Setup 7"
    "%LocalAppData%\Programs\Inno Setup 7"
) do (
    if exist "%%~D\ISCC.exe" if not defined ISCC set "ISCC=%%~D\ISCC.exe"
)

if not defined ISCC (
    echo.
    echo No se encontro Inno Setup.
    echo Instalalo desde https://jrsoftware.org/isdl.php y volve a ejecutar este archivo.
    pause
    exit /b 1
)

echo.
echo Generando instalador con Inno Setup...
"%ISCC%" "instalador_windows.iss"
if errorlevel 1 goto :error

echo.
echo Listo. El instalador quedo en:
echo   dist\ContadorKick-Instalador-*.exe
echo.
pause
exit /b 0

:error
echo.
echo Hubo un error. Revisa el mensaje de arriba.
pause
exit /b 1
