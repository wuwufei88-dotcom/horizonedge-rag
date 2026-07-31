@echo off
chcp 65001 >nul
title HorizonEdge RAG - 启动器
echo ==========================================
echo   HorizonEdge RAG 一键启动
echo ==========================================
echo.

REM --- 1. 检查 .env ---
if not exist .env (
    echo [警告] 未找到 .env 文件
    echo 请先执行: copy .env.example .env
    echo 然后编辑 .env 填入 DeepSeek API Key
    pause
    exit /b 1
)

REM --- 2. 环境预检 ---
echo [1/3] 运行环境预检...
python check_env.py
echo.

REM --- 3. 启动 Milvus ---
echo [2/3] 启动 Milvus (Docker)...
docker-compose up -d
echo.

REM --- 4. 打开后端 ---
echo [3/3] 启动后端与前端...
start "RAG-Backend" cmd /k "cd /d %~dp0backend && python api.py"
timeout /t 3 /nobreak >nul

REM --- 5. 打开前端 ---
start "RAG-Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo 后端: http://localhost:8000/docs
echo 前端: http://localhost:5173
echo.
echo 首次使用请点击页面左侧"全量重新索引"
pause
