@echo off
rem
setlocal
title costruisci valo-readout
cd /d "%~dp0"

set "PY=python"
where py >nul 2>&1
if not errorlevel 1 set "PY=py"

%PY% --version >nul 2>&1
if errorlevel 1 (
  echo.
  echo   Python non risulta installato.
  echo   Prendilo da https://www.python.org/downloads/ e durante
  echo   l'installazione lascia spuntato "Add Python to PATH".
  echo.
  pause
  exit /b 1
)

echo.
echo   Installo le dipendenze di build...
echo.
%PY% -m pip install --disable-pip-version-check -r requirements.txt pyinstaller
if errorlevel 1 (
  echo.
  echo   Installazione fallita.
  echo.
  pause
  exit /b 1
)

echo.
echo   Build in corso.
echo.
%PY% -m PyInstaller --onefile --noconsole --name valo-readout ^
  --icon valo-readout.ico --add-data "index.html;." --noconfirm bridge.py
if errorlevel 1 (
  echo.
  echo   Build fallita, vedi sopra.
  echo.
  pause
  exit /b 1
)

echo.
echo   ---------------------------------------------------------------
echo   Exe:  %CD%\dist\valo-readout.exe
echo   ---------------------------------------------------------------
echo.
pause
endlocal
