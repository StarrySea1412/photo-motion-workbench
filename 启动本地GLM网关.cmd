@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PY=outputs\微动工坊\runtime\python.exe"
if exist "%PY%" goto launch
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto launch
set "PY="
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if not defined PY set "PY=python"
:launch
if not exist ".env.relay" (
  echo 缺少 .env.relay
  echo 请先复制 .env.relay.example 为 .env.relay，并填写 GLM_API_KEY 与 GLM_RELAY_TOKEN。
  pause
  exit /b 2
)
%PY% -B -X utf8 app\glm_relay.py --env .env.relay
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" pause
exit /b %RC%
