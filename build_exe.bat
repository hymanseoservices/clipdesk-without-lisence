@echo off
title Build ClipDeskDownloader.exe - Full Standard Builder
setlocal EnableExtensions
set "APP_DIR=%~dp0"
cd /d "%APP_DIR%"

echo ============================================================
echo   Building Standalone ClipDeskDownloader.exe
echo   Full Clean Local Install - Icons - FFmpeg - Tray
echo ============================================================
echo.

if not exist "main.py" goto :missing_main

set "PY_CMD="
call :try_py py -3.12
if defined PY_CMD goto :py_ready
call :try_py py -3.11
if defined PY_CMD goto :py_ready
call :try_py py -3.13
if defined PY_CMD goto :py_ready
call :try_py py -3.10
if defined PY_CMD goto :py_ready
call :try_py python
if defined PY_CMD goto :py_ready
call :try_py py -3
if defined PY_CMD goto :py_ready
echo [X] Python 3.9+ not found. Please install Python 3.12 first.
pause
exit /b 1

:try_py
%* -c "import sys, encodings; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1
if errorlevel 1 exit /b 1
set "PY_CMD=%*"
exit /b 0

:py_ready
if exist ".venv\Scripts\python.exe" goto :check_pkgs
echo [1/4] Creating local .venv environment...
%PY_CMD% -m venv ".venv"
if not errorlevel 1 goto :check_pkgs
echo [X] Could not create .venv.
pause
exit /b 1

:check_pkgs
echo [1/4] Verifying and installing all app packages...
".venv\Scripts\python.exe" -c "import customtkinter, yt_dlp, imageio_ffmpeg, pystray, PIL, packaging, mutagen" >nul 2>&1
if not errorlevel 1 goto :install_pyi
".venv\Scripts\python.exe" -m pip install --upgrade pip --disable-pip-version-check
".venv\Scripts\python.exe" -m pip install --upgrade -r requirements.txt --disable-pip-version-check
if not errorlevel 1 goto :install_pyi
echo [X] Failed to install requirements.txt!
pause
exit /b 1

:install_pyi
echo [2/4] Installing PyInstaller...
".venv\Scripts\python.exe" -m pip install --upgrade pyinstaller --disable-pip-version-check
if errorlevel 1 goto :pyi_fail

echo [3/4] Checking app icon clipdesk.ico...
if not exist "clipdesk.ico" if exist "create_icon.py" ".venv\Scripts\python.exe" create_icon.py
set "ICON_FLAG="
if exist "clipdesk.ico" set "ICON_FLAG=--icon=clipdesk.ico"

echo [4/4] Compiling standalone ClipDeskDownloader.exe - please wait 1-3 mins...
".venv\Scripts\pyinstaller.exe" --noconfirm --onefile --windowed %ICON_FLAG% --name "ClipDeskDownloader" --add-data "clipdesk_logo.png;." --add-data "clipdesk.ico;." --collect-all customtkinter --collect-all imageio_ffmpeg --hidden-import pystray._win32 main.py
if errorlevel 1 goto :build_fail

if exist "dist\ClipDeskDownloader.exe" copy /y "dist\ClipDeskDownloader.exe" "ClipDeskDownloader.exe" >nul
echo.
echo ============================================================
echo   SUCCESS! ClipDeskDownloader.exe is ready in this folder!
echo ============================================================
pause
exit /b 0

:pyi_fail
echo [X] Failed to install PyInstaller.
pause
exit /b 1

:build_fail
echo [X] Build failed. Check the messages above.
pause
exit /b 1

:missing_main
echo [X] main.py not found in "%APP_DIR%"
pause
exit /b 1
