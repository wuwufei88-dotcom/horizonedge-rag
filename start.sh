#!/usr/bin/env bash
# HorizonEdge RAG 一键启动 (Linux / macOS)
set -e
cd "$(dirname "$0")"

echo "=========================================="
echo "  HorizonEdge RAG 一键启动"
echo "=========================================="
echo

# 1. 检查 .env
if [ ! -f .env ]; then
    echo "[警告] 未找到 .env 文件"
    echo "请先执行: cp .env.example .env"
    echo "然后编辑 .env 填入 DeepSeek API Key"
    exit 1
fi

# 2. 环境预检
echo "[1/3] 运行环境预检..."
python3 check_env.py || true
echo

# 3. 启动 Milvus
echo "[2/3] 启动 Milvus (Docker)..."
docker-compose up -d
echo

# 4. 启动后端 (后台)
echo "[3/3] 启动后端..."
(cd backend && nohup python3 api.py > ../backend.log 2>&1 &)
echo "后端日志: backend.log"

# 5. 启动前端 (后台)
echo "启动前端..."
(cd frontend && nohup npm run dev > ../frontend.log 2>&1 &)
echo "前端日志: frontend.log"

echo
echo "后端: http://localhost:8000/docs"
echo "前端: http://localhost:5173"
echo
echo "首次使用请点击页面左侧\"全量重新索引\""
