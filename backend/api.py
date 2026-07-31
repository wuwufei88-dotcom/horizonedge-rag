"""
晖境科技 · 企业知识库 RAG 系统 — FastAPI Backend
"""
import os
import sys
import time
import json
import asyncio
import threading
from pathlib import Path
from typing import Optional, AsyncGenerator
from dataclasses import dataclass
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import uvicorn

# Add parent dir to path so we can import the RAG modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import settings
from pipeline import RAGPipeline
from generator import Generator
from query_rewriter import QueryRewriter
from retriever import RetrievalResult


# ------------------------------------------------------------------
# Lifecycle
# ------------------------------------------------------------------
_pipeline: Optional[RAGPipeline] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _pipeline
    _pipeline = RAGPipeline()
    # Pre-load the query rewriter so first request doesn't timeout
    try:
        from query_rewriter import QueryRewriter
        app.state.rewriter = QueryRewriter()
        app.state.rewriter._load()
        print("问题改写模型已预加载")
    except Exception as e:
        print(f"问题改写模型加载失败（追问补全不可用）: {e}")
        app.state.rewriter = None

    # Pre-load the reranker in background (first load ~15-20s, don't block startup)
    import threading

    def _load_reranker():
        try:
            _pipeline.reranker
            print("重排序模型已预加载")
        except Exception as e:
            print(f"重排序模型加载失败（重排不可用）: {e}")

    threading.Thread(target=_load_reranker, daemon=True).start()
    yield
    if _pipeline:
        _pipeline.close()


app = FastAPI(
    title="晖境科技 RAG API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ------------------------------------------------------------------
# Pydantic models
# ------------------------------------------------------------------
class QueryRequest(BaseModel):
    question: str
    use_reranker: bool = True
    history: list[str] = []  # previous user questions from this conversation
    history_answers: list[str] = []  # previous assistant answers (for generation context)
    llm_config: Optional[dict] = None  # optional per-request LLM overrides (settings panel)


class DocumentInfo(BaseModel):
    name: str
    size: int
    uploaded_at: str
    status: str  # "indexed" | "pending" | "error"


class SystemStatus(BaseModel):
    milvus_connected: bool
    llm_available: bool
    collection_count: int
    uptime_seconds: float


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------
def _get_pipeline() -> RAGPipeline:
    if _pipeline is None:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")
    return _pipeline


# ------------------------------------------------------------------
# 1. Core Q&A — streaming (with query decomposition)
# ------------------------------------------------------------------
@app.post("/api/query")
async def query(req: QueryRequest):
    pipeline = _get_pipeline()

    # Optional per-request LLM overrides from the frontend settings panel.
    # Only fields provided by the client override the backend .env defaults.
    generator = pipeline.generator
    if req.llm_config:
        cfg = req.llm_config
        generator = Generator(
            api_key=cfg.get("api_key") or settings.llm_api_key,
            base_url=cfg.get("base_url") or settings.llm_base_url,
            model=cfg.get("model") or settings.llm_model,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
        )
        print(f"  请求级 LLM 配置: model={generator.model}")

    async def event_stream() -> AsyncGenerator[str, None]:
        t0 = time.time()
        rewrite_ms = 0.0
        hyde_ms = 0.0

        def _emit(data: dict) -> str:
            return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

        # Step 0: Rewrite ambiguous follow-up using recent conversation history.
        # Gate: only follow-ups with ellipsis/coreference signals need rewriting;
        # complete questions pass through untouched (rewriting wastes ~2s and can distort).
        original_question = req.question
        if (req.history and app.state.rewriter
                and QueryRewriter._needs_rewrite(original_question)):
            t_rewrite = time.time()
            rewritten = app.state.rewriter.rewrite(req.question, req.history[-2:])
            rewrite_ms = (time.time() - t_rewrite) * 1000
            if rewritten != req.question:
                req.question = rewritten
                print(f"  追问补全[{rewrite_ms:.0f}ms]: '{original_question}' → '{rewritten}'")

        # Step 0.5: HyDE expansion for short standalone queries
        hyde_text = ""
        if not req.history and app.state.rewriter and app.state.rewriter._needs_hyde(original_question):
            t_hyde = time.time()
            hyde_text = app.state.rewriter.expand(original_question)
            hyde_ms = (time.time() - t_hyde) * 1000
            if hyde_text:
                req.question = original_question + "\n" + hyde_text
                print(f"  HyDE 扩展[{hyde_ms:.0f}ms]: '{original_question[:30]}' +{len(hyde_text)}字符")

        # ---- Step 1: Decompose ----
        yield _emit({"type": "progress", "stage": "decompose", "status": "running", "message": "正在分析问题..."})

        t_dec = time.time()
        # Quick path on the ORIGINAL question (HyDE text would make it look compound)
        if len(original_question) < 20 and original_question.count("？") <= 1:
            sub_questions = [req.question]
            decompose_ms = (time.time() - t_dec) * 1000
        else:
            sub_questions = generator.decompose_query(req.question)
            decompose_ms = (time.time() - t_dec) * 1000
        is_decomposed = len(sub_questions) > 1

        if is_decomposed:
            yield _emit({
                "type": "progress", "stage": "decompose", "status": "done",
                "message": f"分解为 {len(sub_questions)} 个子问题",
                "sub_questions": sub_questions,
            })
        else:
            yield _emit({
                "type": "progress", "stage": "decompose", "status": "done",
                "message": "单一问题，直接检索",
            })

        # ---- Step 2: Retrieve per sub-question ----
        t_ret = time.time()
        all_chunks: dict[int, tuple] = {}

        # Dual-path retrieval: only for HyDE-expanded standalone questions, where the
        # original short query is a meaningful alternative to the expanded form.
        # For rewritten follow-ups the original is a fragment ("2024年呢？") that would
        # dilute the RRF merge — skip it.
        retrieval_queries = list(sub_questions)
        if not is_decomposed and hyde_text:
            retrieval_queries.append(original_question)

        for i, sq in enumerate(retrieval_queries):
            yield _emit({
                "type": "progress", "stage": "retrieval", "status": "item_running",
                "message": f"检索: {sq[:50]}{'...' if len(sq) > 50 else ''}",
                "current": i + 1, "total": len(retrieval_queries),
            })

            candidates = pipeline.retriever.search(sq)
            for rank, c in enumerate(candidates, start=1):
                score = 1.0 / (settings.rrf_k + rank)
                if c.chunk_id in all_chunks:
                    prev_c, prev_score = all_chunks[c.chunk_id]
                    all_chunks[c.chunk_id] = (prev_c, prev_score + score)
                else:
                    all_chunks[c.chunk_id] = (c, score)

            yield _emit({
                "type": "progress", "stage": "retrieval", "status": "item_done",
                "message": f"完成: {sq[:40]}{'...' if len(sq) > 40 else ''}",
                "current": i + 1, "total": len(retrieval_queries),
                "found": len(candidates),
            })

        sorted_chunks = sorted(all_chunks.values(), key=lambda x: x[1], reverse=True)
        # Wider candidate pool before rerank: retriever already returns rrf_top_k items,
        # and the reranker (large) handles 15-27 pairs in ~1.2s with better recall.
        effective_top = max(settings.final_top_k, settings.rrf_top_k)
        ranked = [(c, score) for c, score in sorted_chunks[: effective_top]]
        retrieval_ms = (time.time() - t_ret) * 1000

        yield _emit({
            "type": "progress", "stage": "retrieval", "status": "done",
            "message": f"检索完成，共召回 {len(all_chunks)} 个相关片段，取 Top-{len(ranked)}",
        })

        # ---- Step 2.5: Adjacent-chunk expansion (keep split tables whole) ----
        # Tables frequently get cut at chunk boundaries; pull in the neighbor chunks
        # (same file, chunk_index ± 1) so the LLM sees the full table, not just its header.
        expanded_ids = {c.chunk_id for c, _ in ranked}
        neighbors = []
        for c, score in ranked:
            for nb in pipeline.store.get_neighbors(c.source_file, c.chunk_index, radius=1):
                if nb["id"] in expanded_ids:
                    continue
                expanded_ids.add(nb["id"])
                neighbors.append((
                    RetrievalResult(
                        chunk_id=nb["id"], text=nb["text"],
                        source_file=nb["source_file"], chunk_index=nb["chunk_index"],
                        dense_score=c.dense_score, sparse_score=c.sparse_score,
                        rrf_score=score * 0.95,
                    ),
                    score * 0.95,
                ))
                if len(neighbors) >= 12:
                    break
            if len(neighbors) >= 12:
                break
        if neighbors:
            ranked = ranked + neighbors
            print(f"  相邻块扩展: +{len(neighbors)} 个上下文块")

        # ---- Step 3: Rerank (optional) ----
        rerank_ms = 0
        if req.use_reranker:
            yield _emit({"type": "progress", "stage": "rerank", "status": "running", "message": "正在重排序..."})
            try:
                t_rerank = time.time()
                ranked = pipeline.reranker.rerank_top_n(req.question, [c for c, _ in ranked], n=settings.final_top_k)
                rerank_ms = (time.time() - t_rerank) * 1000
                yield _emit({"type": "progress", "stage": "rerank", "status": "done", "message": "重排序完成"})
            except Exception:
                yield _emit({"type": "progress", "stage": "rerank", "status": "skipped", "message": "重排序跳过"})

        # ---- Step 4: Stream generation ----
        yield _emit({"type": "progress", "stage": "generate", "status": "running", "message": "正在生成回答..."})

        # Recent Q&A pairs for generation context (helps follow-ups like "还有呢？")
        gen_history = []
        if req.history and req.history_answers:
            gen_history = list(zip(req.history, req.history_answers))[-3:]

        total_tokens = 0
        last_attempt_tokens = 0
        try:
            # DeepSeek 偶发返回空完成（HTTP 200 但 0 token）→ 自动重试一次
            for attempt in range(1, 3):
                attempt_tokens = 0
                for token in generator.generate_stream(req.question, ranked, history=gen_history):
                    attempt_tokens += 1
                    total_tokens += 1
                    yield _emit({'type': 'token', 'content': token})
                    await asyncio.sleep(0)
                last_attempt_tokens = attempt_tokens
                if attempt_tokens > 0:
                    break
                print(f"  生成返回空响应（第 {attempt} 次），自动重试...")
                yield _emit({"type": "notice", "content": "首次生成返回空响应，正在自动重试..."})
        except Exception as e:
            yield _emit({'type': 'error', 'content': str(e)})
            return

        if last_attempt_tokens == 0:
            yield _emit({"type": "notice", "content": "生成失败（连续两次空响应），请重试或换个问法"})

        yield _emit({"type": "progress", "stage": "generate", "status": "done", "message": "生成完成"})

        # Build metadata
        sources = list({c.source_file for c, _ in ranked})
        contexts = [
            {"text": c.text, "source": c.source_file, "score": score}
            for c, score in ranked
        ]
        gen_ms = (time.time() - t0) * 1000 - retrieval_ms - rerank_ms - decompose_ms - rewrite_ms - hyde_ms
        total_ms = (time.time() - t0) * 1000

        # Print stage timings to terminal
        print(f"  [耗时] 改写:{rewrite_ms:.0f}ms | HyDE:{hyde_ms:.0f}ms | 分解:{decompose_ms:.0f}ms | "
              f"检索:{retrieval_ms:.0f}ms | 重排:{rerank_ms:.0f}ms | 生成:{gen_ms:.0f}ms | "
              f"总:{total_ms:.0f}ms ({total_tokens} tokens)")
        print(f"  [来源] {len(sources)} 个文件: {sources[:3]}{'...' if len(sources) > 3 else ''}")

        meta = {
            'type': 'metadata',
            'sources': sources,
            'contexts': contexts,
            'timings': {
                'decompose': decompose_ms,
                'retrieval': retrieval_ms,
                'rerank': rerank_ms,
                'generation': gen_ms,
                'total': total_ms,
            },
            'tokens': total_tokens,
        }
        if is_decomposed:
            meta['sub_questions'] = sub_questions

        yield f"data: {json.dumps(meta)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ------------------------------------------------------------------
# 2. Document Management
# ------------------------------------------------------------------
# Conversation history persistence — durable backup in the project folder
# (data/conversations.json). The browser localStorage remains the primary
# store; this file survives browser cache clears and back-end restarts.
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CONVERSATIONS_FILE = DATA_DIR / "conversations.json"
_conversations_lock = threading.Lock()


@app.get("/api/conversations")
async def get_conversations():
    if not CONVERSATIONS_FILE.exists():
        return {"conversations": []}
    try:
        data = json.loads(CONVERSATIONS_FILE.read_text(encoding="utf-8"))
        return {"conversations": data.get("conversations", [])}
    except Exception as e:
        print(f"  [WARN] 读取对话历史失败: {e}")
        return {"conversations": []}


@app.put("/api/conversations")
async def put_conversations(payload: dict):
    convs = payload.get("conversations", [])
    if not isinstance(convs, list):
        raise HTTPException(status_code=400, detail="conversations must be a list")
    with _conversations_lock:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = CONVERSATIONS_FILE.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps({"conversations": convs}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp.replace(CONVERSATIONS_FILE)
    return {"status": "ok", "count": len(convs)}


@app.get("/api/documents")
async def list_documents():
    """List documents without re-parsing everything."""
    import os
    kb_dir = Path(settings.knowledge_dir)
    result = []
    allowed = {".pdf", ".docx", ".txt", ".md", ".json"}
    for fp in sorted(kb_dir.iterdir()):
        if fp.is_file() and fp.suffix.lower() in allowed:
            try:
                stat = fp.stat()
                size = stat.st_size
                mtime = time.strftime("%Y-%m-%d %H:%M", time.localtime(stat.st_mtime))
            except OSError:
                size = 0
                mtime = "unknown"
            result.append(DocumentInfo(
                name=fp.name,
                size=size,
                uploaded_at=mtime,
                status="indexed",  # assume indexed if in knowledge dir
            ).model_dump())
    return {"documents": result, "errors": 0, "total": len(result)}


@app.post("/api/documents/upload")
async def upload_document(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    allowed = {".pdf", ".docx", ".txt", ".md", ".json"}
    ext = Path(file.filename).suffix.lower()
    if ext not in allowed:
        raise HTTPException(status_code=400, detail=f"Unsupported format: {ext}")

    # Save to knowledge dir
    dest = Path(settings.knowledge_dir) / file.filename
    content = await file.read()
    dest.write_bytes(content)

    # Auto-index using Docling for single file
    pipeline = _get_pipeline()
    try:
        chunks = pipeline.docling.load_and_chunk([dest])
        texts = [c.text for c in chunks]
        if texts:
            embeddings = pipeline.embedder.encode_documents(texts)
            pipeline.store.ensure_loaded(settings.milvus_collection)
            pipeline.store.insert(chunks, embeddings)
            chunk_count = len(chunks)
        else:
            chunk_count = 0
    except Exception as e:
        return {
            "filename": file.filename,
            "size": len(content),
            "status": "uploaded",
            "chunks": 0,
            "message": f"文件已保存但索引失败: {e}",
        }

    return {
        "filename": file.filename,
        "size": len(content),
        "status": "indexed",
        "chunks": chunk_count,
        "message": f"文件已上传并索引，共 {chunk_count} 个文本块",
    }


@app.post("/api/ingest")
async def ingest_all():
    """Re-index all documents in the knowledge base (runs in background)."""
    import threading
    pipeline = _get_pipeline()

    if getattr(ingest_all, '_running', False):
        return {"status": "busy", "message": "索引已在运行中，请等待完成"}

    ingest_all._running = True

    def _run():
        try:
            pipeline.ingest()
        finally:
            ingest_all._running = False

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    return {"status": "started", "message": "全量索引已在后台启动，预计 15-20 分钟完成"}


@app.delete("/api/documents/{filename}")
async def delete_document(filename: str):
    fp = Path(settings.knowledge_dir) / filename
    if not fp.exists():
        raise HTTPException(status_code=404, detail="文件不存在")

    # 1. Remove vectors from Milvus
    pipeline = _get_pipeline()
    try:
        pipeline.store.ensure_loaded(settings.milvus_collection)
        pipeline.store.delete_by_source(filename)
    except Exception as e:
        print(f"  [WARN] Milvus vector deletion failed: {e}")

    # 2. Delete file from disk
    fp.unlink()
    return {"filename": filename, "status": "deleted", "message": "文件及向量已删除"}


@app.get("/api/documents/{filename}/content")
async def get_document_content(filename: str):
    fp = Path(settings.knowledge_dir) / filename
    if not fp.exists():
        raise HTTPException(status_code=404, detail="文件不存在")

    # Try plain text first
    try:
        content = fp.read_text(encoding="utf-8")
        return {"filename": filename, "content": content, "size": len(content)}
    except UnicodeDecodeError:
        try:
            content = fp.read_text(encoding="gbk")
            return {"filename": filename, "content": content, "size": len(content)}
        except UnicodeDecodeError:
            pass

    # Binary formats — use the document loader
    pipeline = _get_pipeline()
    doc = pipeline.loader.parse_file(fp)
    if doc.content.strip():
        return {"filename": filename, "content": doc.content, "size": len(doc.content)}

    raise HTTPException(status_code=500, detail="无法解析此文件")


# ------------------------------------------------------------------
# 3. System Status
# ------------------------------------------------------------------
_start_time = time.time()


@app.get("/api/system/status")
async def system_status():
    pipeline = _get_pipeline()

    # Check Milvus
    milvus_ok = False
    try:
        pipeline.store.connect()
        pipeline.store.ensure_loaded(settings.milvus_collection)
        milvus_ok = pipeline.store.entity_count > 0
    except Exception:
        milvus_ok = False

    # Check LLM
    llm_ok = False
    try:
        # Quick API key check
        llm_ok = bool(settings.llm_api_key and len(settings.llm_api_key) > 10)
    except Exception:
        llm_ok = False

    return SystemStatus(
        milvus_connected=milvus_ok,
        llm_available=llm_ok,
        collection_count=pipeline.store.entity_count if milvus_ok else 0,
        uptime_seconds=time.time() - _start_time,
    ).model_dump()


# ------------------------------------------------------------------
# Entry
# ------------------------------------------------------------------
if __name__ == "__main__":
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=False)
