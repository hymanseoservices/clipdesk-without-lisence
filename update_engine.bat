@echo off
title Update Download Engine
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto :need_setup
echo Updating yt-dlp to latest fast version...
".venv\Scripts\python.exe" -m pip install -U yt-dlp --disable-pip-version-check
echo.
echo Updated successfully! Restart your downloader app.
pause
exit /b 0

:need_setup
echo Please run START_CLIPDESK.bat first.
pause
exit /b 1
