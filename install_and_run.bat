@echo off
title ClipDesk Pro v3.5 - Setup and Launcher
setlocal EnableExtensions
set "APP_DIR=%~dp0"
cd /d "%APP_DIR%"

echo ============================================================
echo   ClipDesk Pro v3.5 - Full Setup and Launcher
echo ============================================================
echo.

if not exist "main.py" goto :missing_main

REM 1. Cleanly close any previous ClipDesk processes
taskkill /F /IM ClipDeskDownloader.exe >nul 2>&1
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'pythonw?\.exe' -and $_.CommandLine -like '*main.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>&1

REM 2. Pick stable Python 3 - prefer 3.12 / 3.11 / 3.13 / 3.10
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
goto :no_python

:try_py
%* -c "import sys, encodings; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1
if errorlevel 1 exit /b 1
set "PY_CMD=%*"
exit /b 0

:no_python
echo [!] Python 3.9+ not found. Trying to install Python 3.12 via winget...
where winget >nul 2>&1
if errorlevel 1 goto :no_winget
winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
echo.
echo Python 3.12 installed! Close this window and double-click START_CLIPDESK.bat again.
pause
exit /b 0

:no_winget
echo [X] Please install Python 3.12 from https://www.python.org/downloads/
echo     IMPORTANT: Tick "Add Python to PATH" during installation.
pause
exit /b 1

:py_ready
echo [1/4] Python OK using %PY_CMD%

REM 3. Create or repair local .venv inside THIS folder
if not exist ".venv\Scripts\python.exe" goto :create_venv
".venv\Scripts\python.exe" -c "import sys, encodings" >nul 2>&1
if not errorlevel 1 goto :check_pip
echo [!] Repairing damaged .venv folder...
rmdir /s /q ".venv" >nul 2>&1

:create_venv
echo [1/4] Creating local .venv environment - please wait...
%PY_CMD% -m venv ".venv"
if not errorlevel 1 goto :check_pip
echo [X] Could not create local .venv environment.
echo     Try reinstalling Python 3.12 from https://www.python.org/downloads/
pause
exit /b 1

:check_pip
".venv\Scripts\python.exe" -m pip --version >nul 2>&1
if not errorlevel 1 goto :check_pkgs
echo [2/4] Bootstrapping pip...
".venv\Scripts\python.exe" -m ensurepip --upgrade

:check_pkgs
".venv\Scripts\python.exe" -c "import customtkinter, yt_dlp, imageio_ffmpeg, pystray, PIL, packaging, mutagen" >nul 2>&1
if not errorlevel 1 goto :pkgs_ok

echo [2/4] Installing all required packages - please wait 30-90 seconds...
".venv\Scripts\python.exe" -m pip install --upgrade pip --disable-pip-version-check
".venv\Scripts\python.exe" -m pip install --upgrade -r requirements.txt --disable-pip-version-check
if not errorlevel 1 goto :verify_pkgs_after_install

echo.
echo [!] Retrying core packages individually...
".venv\Scripts\python.exe" -m pip install --upgrade customtkinter yt-dlp imageio-ffmpeg packaging pystray pillow mutagen --disable-pip-version-check

:verify_pkgs_after_install
".venv\Scripts\python.exe" -c "import customtkinter, yt_dlp, imageio_ffmpeg, pystray, PIL, packaging, mutagen" >nul 2>&1
if not errorlevel 1 goto :pkgs_ok
echo.
echo [X] Package install failed! Look at the red errors above.
echo     Recommended Python version: 3.12 from https://www.python.org/downloads/
pause
exit /b 1

:pkgs_ok
echo [2/4] All packages verified and ready.

REM 4. Ensure app icon exists
if not exist "clipdesk.ico" if exist "create_icon.py" ".venv\Scripts\python.exe" create_icon.py >nul 2>&1

REM 5. Set up Desktop Shortcut and Windows Background Startup safely
echo [3/4] Setting up Desktop Shortcut and Startup...
if exist "setup_shortcuts.py" ".venv\Scripts\python.exe" setup_shortcuts.py >nul 2>&1

REM 6. Launch ClipDesk Pro and verify
echo [4/4] Starting ClipDesk Pro v3.5...
if exist ".venv\Scripts\pythonw.exe" goto :launch_gui
start "" ".venv\Scripts\python.exe" "%APP_DIR%main.py"
goto :wait_health

:launch_gui
start "" ".venv\Scripts\pythonw.exe" "%APP_DIR%main.py"

:wait_health
set /a _TRIES=0
:health_loop
set /a _TRIES+=1
timeout /t 1 /nobreak >nul
".venv\Scripts\python.exe" -c "import sys, urllib.request; r=urllib.request.urlopen('http://127.0.0.1:47821/health', timeout=1); sys.exit(0 if r.status==200 else 1)" >nul 2>&1
if not errorlevel 1 goto :launch_ok
if %_TRIES% lss 7 goto :health_loop

REM Check if process is still open on screen e.g. License Activation dialog
powershell -NoProfile -Command "if (Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'pythonw?\.exe' -and $_.CommandLine -like '*main.py*' }) { exit 0 } else { exit 1 }" >nul 2>&1
if not errorlevel 1 goto :window_open

echo.
echo [!] Launching with visible console so you can see any error or status...
".venv\Scripts\python.exe" "%APP_DIR%main.py"
if errorlevel 1 goto :launch_err
exit /b 0

:window_open
echo.
echo ClipDesk Pro v3.5 is open on your screen!
echo Complete activation if prompted, or check your taskbar.
timeout /t 3 /nobreak >nul
exit /b 0

:launch_ok
echo.
echo SUCCESS! ClipDesk Pro v3.5 is running and connected!
timeout /t 2 /nobreak >nul
exit /b 0

:launch_err
echo.
echo [X] App closed with an error above. Please screenshot this window.
pause
exit /b 1

:missing_main
echo [X] main.py not found in "%APP_DIR%"
echo     Make sure you extracted the entire ZIP archive before running START_CLIPDESK.bat.
pause
exit /b 1
