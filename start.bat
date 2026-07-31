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
timeout /t 3 /nobreak

start "RAG-Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo Backend:  http://localhost:8000/docs
echo Frontend: http://localhost:5173
echo.
echo First use: click reindex button on the left sidebar
pause
