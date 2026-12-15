@echo off
title Disable Windows Auto-Start
set "STARTUP_VBS=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\ClipDeskBackground.vbs"
if not exist "%STARTUP_VBS%" goto :not_enabled
del /f /q "%STARTUP_VBS%"
echo Auto-start removed! ClipDesk will no longer start automatically with Windows.
pause
exit /b 0

:not_enabled
echo Auto-start was not enabled.
pause
exit /b 0
