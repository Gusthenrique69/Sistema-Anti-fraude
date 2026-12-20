@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=%~dp0.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo Ambiente virtual nao encontrado. Crie .venv e instale requirements.txt.
    pause
    exit /b 1
)

powershell -NoProfile -Command "$url='http://127.0.0.1:8001'; try { Invoke-RestMethod -Uri ($url+'/health') -TimeoutSec 2 | Out-Null; Start-Process $url; exit 0 } catch { exit 1 }"
if not errorlevel 1 exit /b 0

start "GH Bank API" "%PYTHON%" -m uvicorn api:app --host 127.0.0.1 --port 8001
powershell -NoProfile -Command "$url='http://127.0.0.1:8001'; for($i=0; $i -lt 60; $i++){ try { Invoke-RestMethod -Uri ($url+'/health') -TimeoutSec 2 | Out-Null; Start-Process $url; exit 0 } catch { Start-Sleep -Seconds 1 } }; exit 1"
if errorlevel 1 (
    echo A API nao iniciou. Verifique o MySQL e as credenciais no arquivo .env.
    pause
    exit /b 1
)
