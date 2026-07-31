@echo off
title HorizonEdge RAG Launcher
echo ==========================================
echo   HorizonEdge RAG One-Click Start
echo ==========================================
echo.

if not exist .env (
    echo [WARN] .env not found
    echo Run: copy .env.example .env
    echo Then edit .env and fill in DeepSeek API Key
    pause
    exit /b 1
)

REM --- detect Anaconda Python (causes path mixing) ---
python -c "import sys; raise SystemExit(1 if 'anaconda' in sys.executable.lower() else 0)"
if errorlevel 1 (
    echo [ERROR] Anaconda Python detected in PATH.
    echo Please run conda deactivate first, then start this script again.
    pause
    exit /b 1
)

echo [1/3] Running env pre-check...
python check_env.py
echo.

echo [2/3] Starting Milvus (Docker)...
docker-compose up -d
echo.

echo [3/3] Starting backend and frontend...
start "RAG-Backend" cmd /k "cd /d %~dp0backend && python api.py"

REM --- wait for backend to be ready (max 90s) ---
echo Waiting for backend on port 8000...
set /a tries=0
:waitloop
timeout /t 2 /nobreak
powershell -Command "try { (Invoke-WebRequest -Uri http://localhost:8000/api/system/status -UseBasicParsing -TimeoutSec 2).StatusCode } catch { 0 }" > %TEMP%ag_backend_check.txt
set /p bcode=<%TEMP%ag_backend_check.txt
if "%bcode%"=="200" goto backend_ready
set /a tries+=1
if %tries% GEQ 45 (
    echo [ERROR] Backend did not start within 90s. Check backend window.
    pause
    exit /b 1
)
goto waitloop

:backend_ready
echo Backend is ready.
start "RAG-Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo Backend:  http://localhost:8000/docs
echo Frontend: http://localhost:5173
echo.
echo First use: click reindex button on the left sidebar
pause
