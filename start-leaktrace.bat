@echo off
title LeakTrace
cd /d "%~dp0"
where wsl >nul 2>nul || goto nowsl
where npm >nul 2>nul || goto built
cd web
if not exist node_modules call npm ci --no-fund --no-audit
call npm run build --silent
cd ..
:built
if not exist web\dist\index.html goto noweb
rem Opens the browser as soon as the app answers.
start "" /min powershell -NoProfile -Command "for($i=0;$i -lt 600;$i++){try{Invoke-WebRequest -UseBasicParsing http://localhost:8000/api/health | Out-Null; Start-Process http://localhost:8000; break}catch{Start-Sleep 1}}"
wsl bash scripts/env.sh bash scripts/start.sh
pause
exit /b
:nowsl
echo LeakTrace needs Ubuntu in WSL. In PowerShell run:  wsl --install
pause
exit /b 1
:noweb
echo The web app is not built. Install Node.js from nodejs.org and start again.
pause
exit /b 1
