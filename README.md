# 晖境科技 · 企业知识库 RAG 系统

<div align="center">

**基于 Milvus + BGE + DeepSeek 的七阶段企业级 RAG 系统**

> 当前版本：**v2.0.0-beta**（预览版，功能持续调整中）

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.139-green)
![React](https://img.shields.io/badge/React-18-blue)
![Milvus](https://img.shields.io/badge/Milvus-2.5-orange)
![License](https://img.shields.io/badge/License-MIT-yellow)

</div>

---

## 📖 项目简介

一个完整的企业级 RAG（Retrieval-Augmented Generation）问答系统，将公司内部文档（财务报告、战略规划、产品规格、会议纪要等）转换为可查询的知识库，支持自然语言问答、多轮对话、来源追溯。

**核心特性：**

- 🚀 **七阶段流水线**：文档解析 → 智能分块 → 向量化 → 混合检索 → 重排序 → 生成 → 评估
- 🔍 **混合检索**：Dense（BGE 语义向量）+ Sparse（BM25 词频）双路召回，RRF 融合
- 🧠 **查询理解**：复合问题自动分解 + 多轮追问补全（Qwen2.5-1.5B）+ HyDE 短查询扩展
- 📊 **智能分块**：IBM Docling 高精度表格解析，Markdown 表格原样保留
- ⚡ **GPU 加速**：FlagEmbedding FP16 推理，2000 条文档全量入库仅需数秒
- 🎨 **现代化前端**：React + TypeScript + GSAP 动画，流式输出 + 引用标注
- 💾 **对话历史本地持久化**：刷新/关闭页面不丢失，最多保留 50 个会话
- ⚙️ **设置面板**：页面内直接配置 API Key / 模型 / 厂商 / Base URL（可选，默认读后端 .env）
- 🔗 **来源可追溯**：每个回答标注参考文档与相关度，点击可预览原文

---

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                        前端 (React)                          │
│        问答界面 · 文档管理 · 设置面板 · 状态监控              │
└──────────────────────────┬──────────────────────────────────┘
                           │ SSE 流式
┌──────────────────────────▼──────────────────────────────────┐
│                     后端 (FastAPI)                           │
│                                                             │
│  1. 查询理解         2. 混合检索          3. 重排序          │
│  ├ 追问补全(Qwen)    ├ Dense: BGE向量     ├ BGE-Reranker    │
│  ├ 问题分解(LLM)     ├ Sparse: BM25       └ Top-N 精选      │
│  └ HyDE 扩展         └ RRF 融合                              │
│                                                             │
│  4. 生成回答         5. 文档管理                              │
│  └ DeepSeek API      └ 上传即索引 / 精确删除                 │
└──────────────┬───────────────────────────┬──────────────────┘
               │                           │
        ┌──────▼──────┐            ┌───────▼───────┐
        │   Milvus    │            │  知识库文档    │
        │ 向量数据库   │            │  md/docx/pdf  │
        └─────────────┘            └───────────────┘
```

---

## ✨ 核心能力

### 1. 多轮对话与追问补全

用户连续提问时，系统使用 **Qwen2.5-1.5B** 本地模型根据整个对话历史补全指代不明的追问：

```
Q: 2025年经营活动现金流入是多少？
A: 56.50亿元
Q: 2026年呢？          ← 自动补全为 "2026年经营活动现金流入是多少？"
Q: 那净利润呢？        ← 自动补全为 "2025年净利润是多少？"
```

### 2. 复合问题自动分解

一个包含多个子问题的查询会被自动拆解，每个子问题独立检索后合并：

```
Q: 第一轮融资什么时候？IPO什么时候？2025年手机收入多少？
   ↓ LLM 分解
[Q1: 第一轮融资什么时候？Q2: IPO计划？Q3: 2025年智能手机收入？]
   ↓ 并行检索 → 合并 → 生成
```

### 3. HyDE 短查询扩展

短查询（"公司高管有谁？"）向量过于稀疏，系统会先生成假设文档片段再检索：

```
"公司高管有谁？" → "晖境科技管理团队包括CEO沈晖、CFO陈丽华、CTO林浩宇..."
```

### 4. 矛盾数据智能处理

当不同文档对同一问题给出矛盾数据时，系统会列出所有版本并说明差异原因，而不是武断选择。

### 5. 对话历史本地持久化

所有会话（含消息、引用、耗时）**双保险存储**：浏览器 localStorage（主）+ 项目文件夹 `data/conversations.json`（备份）。刷新页面、关闭浏览器、**重启后端**都不会丢失；即使清空浏览器缓存，重启应用后也会从项目文件恢复。最多保留 50 个会话，超出自动清理最旧会话。

### 6. 设置面板（可选 LLM 配置）

无需改后端即可切换模型：点击顶栏 **设置**，可选 DeepSeek / OpenAI / Moonshot / 通义千问 / Ollama 预设，或自定义 **API Key / Base URL / 模型名**。留空则使用后端  配置；配置仅对当前页面生效。

---

## 🛠️ 技术栈

| 层 | 技术 | 说明 |
|----|------|------|
| 文档解析 | **IBM Docling** | PDF/DOCX/PPTX/MD 统一转 Markdown，表格结构保留 |
| 分块 | RecursiveCharacterTextSplitter | Markdown 感知，`1024` 字符，`80` 重叠 |
| Embedding | **FlagEmbedding** (BGE-large-zh-v1.5) | 1024 维，GPU FP16，速度提升 400 倍 |
| 向量库 | **Milvus 2.5** | 双字段索引：IVF_SQ8 (dense) + SPARSE_INVERTED_INDEX (BM25) |
| 混合检索 | Dense Top-40 + Sparse Top-40 → RRF (k=60) | 召回 → 融合 |
| 重排序 | **BGE-Reranker-large** (GPU) | CrossEncoder 精细打分 |
| 查询理解 | **Qwen2.5-1.5B-Instruct** (本地) | 追问补全 + HyDE 扩展 |
| 生成 | **DeepSeek API** (OpenAI 兼容) | 流式输出 |
| 后端 | **FastAPI** | SSE 流式接口 |
| 前端 | **React 18 + TypeScript + GSAP** | 打字机效果 + 引用标注 |
| 评估 | **Ragas** | 忠实度 / 召回率 / 精确度 |

---

## 📦 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+
- Docker（Milvus）
- NVIDIA GPU（可选，加速 Embedding/Rerank）

### 一键启动（推荐）

```bash
# 1. 配置环境变量
cp .env.example .env
# 编辑 .env，填入 DeepSeek API Key

# 2. 安装依赖
pip install -r requirements.txt
cd frontend && npm install && cd ..

# 3. 环境预检（检查所有依赖/模型/服务）
python check_env.py

# 4. 一键启动（Milvus + 后端 + 前端）
# Windows:
start.bat
# Linux / macOS:
bash start.sh
```

打开 http://localhost:5173

### 手动启动（分步）

#### 1. 启动 Milvus

```bash
docker-compose up -d
```

#### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入 DeepSeek API Key
```

#### 3. 安装后端依赖

```bash
pip install -r requirements.txt
```

#### 4. 安装前端依赖

```bash
cd frontend
npm install
```

#### 5. 启动后端

```bash
cd backend
python api.py
# 首次启动会自动下载 Qwen2.5-1.5B（约 3GB，通过 ModelScope 国内加速）
```

#### 6. 启动前端

```bash
cd frontend
npm run dev
```

打开 http://localhost:5173

#### 7. 首次索引

在页面左侧点击 **"全量重新索引"**，将 `knowledge/` 目录下所有文档解析入库。

---

## 📁 项目结构

```
horizonedge-rag/
├── backend/
│   ├── api.py              # FastAPI 后端（SSE 流式 + 文档管理）
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── components/     # React 组件
│       ├── hooks/          # Zustand 状态 + API 调用
│       ├── animations/     # GSAP 动画
│       └── types/          # TypeScript 类型
├── knowledge/              # 知识库文档（示例数据）
├── config.py               # 配置中心（读取 .env）
├── pipeline.py             # RAG 流水线编排
├── docling_adapter.py      # Docling 文档加载
├── query_rewriter.py       # Qwen 追问补全 + HyDE
├── embedder.py             # FlagEmbedding 封装
├── milvus_store.py         # Milvus 存储层
├── retriever.py            # 混合检索 + RRF
├── reranker.py             # BGE-Reranker
├── generator.py            # DeepSeek 生成
├── evaluator.py            # Ragas 评估
├── docker-compose.yml      # Milvus 容器编排
├── requirements.txt
└── .env.example            # 环境变量模板
```

---

## 🧪 性能表现

| 指标 | 数据 |
|------|------|
| 全量索引（2000 chunks） | **~10 秒**（GPU） |
| 单次查询检索 | **~400ms** |
| Rerank（15 对） | **~1.2s**（GPU, BGE-Reranker-large） |
| 端到端问答 | **~3-8 秒** |
| 支持文档格式 | PDF / DOCX / PPTX / MD / TXT / JSON |

---

## 📝 License

[MIT](LICENSE) © wuwufei88-dotcom
