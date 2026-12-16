@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
if not exist ".venv\Scripts\python.exe" (
  py -3.13 -m venv .venv 2>nul || py -3 -m venv .venv 2>nul || python -m venv .venv
  if errorlevel 1 goto fail
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import fastapi,pandas,openpyxl,uvicorn,httpx,pymysql" 2>nul || "%PY%" -m pip install -r requirements.txt || goto fail
if "%~1"=="" (
  "%PY%" -c "import json,urllib.request,webbrowser; u='http://127.0.0.1:8720/'; d=json.load(urllib.request.urlopen(u+'api/meta',timeout=1)); assert 'metrics' in d and 'definitions' in d; webbrowser.open(u)" 2>nul
  if not errorlevel 1 exit /b 0
)
set "MODEL="
if exist ".local\llama\llama-server.exe" if exist ".local\Qwen3-4B-Instruct-2507-Q4_K_M.gguf" set "MODEL=--local"
if defined BI_API_BASE set "MODEL="
if defined BI_MODEL_PORT set "MODEL="
if /i "%~1"=="rules" (
  set "BI_API_BASE="
  set "BI_MODEL_PORT="
  "%PY%" -m ledger --open
) else (
  "%PY%" -m ledger --open %MODEL% %*
)
if errorlevel 1 goto fail
exit /b 0
:fail
echo Startup failed. Check Python 3.11-3.13, or try start.cmd rules
pause
exit /b 1
