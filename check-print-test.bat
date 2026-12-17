@echo off
cd /d "%~dp0"
wsl bash scripts/env.sh python -m eval.print_test run
pause
