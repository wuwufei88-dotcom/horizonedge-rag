"""
环境预检脚本 — 首次部署前运行，检查所有依赖是否就绪。
用法: python check_env.py
"""
import os
import sys
import shutil
from pathlib import Path


def check(label: str, ok: bool, hint: str = ""):
    mark = "OK" if ok else "XX"
    print(f"  [{mark}] {label}")
    if not ok and hint:
        print(f"       -> {hint}")


def main():
    print("=" * 56)
    print("  HorizonEdge RAG 环境预检")
    print("=" * 56)

    # 1. Python 版本
    print("\n[1/7] Python 环境")
    py_ok = sys.version_info >= (3, 10)
    check(f"Python {sys.version.split()[0]} (需要 >=3.10)", py_ok, "请安装 Python 3.10+")

    # 2. 核心依赖
    print("\n[2/7] 核心依赖")
    required = [
        ("fastapi", "FastAPI"),
        ("uvicorn", "Uvicorn"),
        ("pymilvus", "PyMilvus"),
        ("FlagEmbedding", "FlagEmbedding"),
        ("docling", "Docling"),
        ("langchain_docling", "LangChain-Docling"),
        ("transformers", "Transformers"),
        ("torch", "PyTorch"),
        ("modelscope", "ModelScope"),
        ("openai", "OpenAI"),
    ]
    for module, name in required:
        try:
            __import__(module)
            check(f"{name}", True)
        except ImportError:
            check(f"{name}", False, f"pip install {module}")

    # 3. .env 配置
    print("\n[3/7] 环境变量")
    env_path = Path(".env")
    if not env_path.exists():
        check("存在 .env 文件", False, "复制 .env.example 为 .env 并填入 DeepSeek API Key")
        api_key = ""
    else:
        check("存在 .env 文件", True)
        api_key = ""
        try:
            from dotenv import load_dotenv
            load_dotenv()
            api_key = os.getenv("OPENAI_API_KEY", "")
        except ImportError:
            pass

    key_ok = bool(api_key) and api_key != "sk-your-key-here"
    check("DeepSeek API Key 已配置", key_ok, "在 .env 中填入 OPENAI_API_KEY")

    # 4. Docker / Milvus
    print("\n[4/7] Milvus 向量库")
    docker = shutil.which("docker")
    check("Docker 已安装", docker is not None, "安装 Docker Desktop")
    if docker:
        try:
            result = os.popen("docker ps --filter name=milvus --format '{{.Names}}' 2>nul").read().strip()
            check("Milvus 容器运行中", bool(result), "运行: docker-compose up -d")
        except Exception:
            check("Milvus 容器运行中", False, "运行: docker-compose up -d")

    # 5. Node / 前端
    print("\n[5/7] 前端环境")
    node = shutil.which("node")
    check("Node.js 已安装", node is not None, "安装 Node.js 18+")
    node_modules = Path("frontend/node_modules")
    check("前端依赖已安装", node_modules.exists(), "cd frontend && npm install")

    # 6. 模型缓存
    print("\n[6/7] 模型缓存")
    hf_hub = Path.home() / ".cache" / "huggingface" / "hub"
    ms_cache = Path.home() / ".cache" / "modelscope" / "models"
    check("BGE Embedding 模型", any(hf_hub.glob("models--BAAI--bge-large-zh*")) if hf_hub.exists() else False,
          "首次运行自动下载（约1.3GB）")
    check("BGE Reranker 模型", any(hf_hub.glob("models--BAAI--bge-reranker*")) if hf_hub.exists() else False,
          "首次运行自动下载（约1GB）")
    check("Qwen 改写模型", any(ms_cache.glob("**/Qwen*1.5B*")) if ms_cache.exists() else False,
          "首次启动后端自动下载（约3GB，ModelScope 国内加速）")

    # 7. 汇总
    print("\n[7/7] 汇总")
    print("=" * 56)
    print("全部通过 -> 按 README 快速开始启动")
    print("有 XX 项  -> 按提示修复后重新运行本脚本")
    print("=" * 56)


if __name__ == "__main__":
    main()
