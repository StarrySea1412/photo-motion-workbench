@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -B -X utf8 app/batch.py --mode push
set "RC=%ERRORLEVEL%"
pause
exit /b %RC%
