@echo off
title Install aria2c - IDM-Style 16x Speed Booster
echo Installing aria2c for true 16-connection IDM-style download speed...
echo Yeh optional hai, lekin is se badi files aur zyada fast download hoti hain.
echo.
where winget >nul 2>nul
if errorlevel 1 goto :no_winget
winget install -e --id aria2.aria2 --accept-package-agreements --accept-source-agreements
echo.
echo Complete! Restart your downloader app - header will show "aria2c Turbo: ON".
pause
exit /b 0

:no_winget
echo [X] winget not found. Download aria2c from https://github.com/aria2/aria2/releases
echo     and place aria2c.exe inside this folder.
pause
exit /b 1
