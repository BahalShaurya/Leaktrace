@echo off
title LeakTrace desktop
cd /d "%~dp0"
where wsl >nul 2>nul || goto nowsl
where npm >nul 2>nul || goto built
cd web
if not exist node_modules call npm ci --no-fund --no-audit
call npm run build --silent
cd ..
rem First run only: installs the pinned Electron from desktop\package-lock.json and assembles the window.
if not exist desktop\dist\LeakTrace.exe (
  call npm ci --prefix desktop --no-fund --no-audit
  call npm run build --prefix desktop
)
:built
if not exist web\dist\index.html goto noweb
if not exist desktop\dist\LeakTrace.exe goto noweb
rem The window starts the private engine in Ubuntu and stops it when closed. Same accounts and cases as the browser app.
start "" desktop\dist\LeakTrace.exe
exit /b
:nowsl
echo LeakTrace needs Ubuntu in WSL. In PowerShell run:  wsl --install
pause
exit /b 1
:noweb
echo The app is not built. Install Node.js from nodejs.org and start again.
pause
exit /b 1
