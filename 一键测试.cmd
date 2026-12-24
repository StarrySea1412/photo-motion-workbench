@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -B -X utf8 -m unittest discover -s tests -v
set "RC=%ERRORLEVEL%"
pause
exit /b %RC%
