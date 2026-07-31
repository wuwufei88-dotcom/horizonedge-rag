"""
晖境科技 · 企业知识库 RAG 系统 — FastAPI Backend
"""
import os
import sys
import time
import json
import asyncio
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

    async def event_stream() -> AsyncGenerator[str, None]:
        t0 = time.time()
        rewrite_ms = 0.0
        hyde_ms = 0.0

        def _emit(data: dict) -> str:
            return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

        # Step 0: Rewrite ambiguous follow-up using conversation history
        original_question = req.question
        if req.history and app.state.rewriter:
            t_rewrite = time.time()
            rewritten = app.state.rewriter.rewrite(req.question, req.history)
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
        sub_questions = pipeline.generator.decompose_query(req.question)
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

        for i, sq in enumerate(sub_questions):
            yield _emit({
                "type": "progress", "stage": "retrieval", "status": "item_running",
                "message": f"检索: {sq[:50]}{'...' if len(sq) > 50 else ''}",
                "current": i + 1, "total": len(sub_questions),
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
                "current": i + 1, "total": len(sub_questions),
                "found": len(candidates),
            })

        sorted_chunks = sorted(all_chunks.values(), key=lambda x: x[1], reverse=True)
        # When decomposed, use a larger top_n to ensure each sub-question's results are represented
        effective_top = max(settings.final_top_k, len(sub_questions) * 4) if is_decomposed else settings.final_top_k
        ranked = [(c, score) for c, score in sorted_chunks[: effective_top]]
        retrieval_ms = (time.time() - t_ret) * 1000

        yield _emit({
            "type": "progress", "stage": "retrieval", "status": "done",
            "message": f"检索完成，共召回 {len(all_chunks)} 个相关片段，取 Top-{len(ranked)}",
        })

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

        total_tokens = 0
        try:
            for token in pipeline.generator.generate_stream(req.question, ranked):
                total_tokens += 1
                yield _emit({'type': 'token', 'content': token})
                await asyncio.sleep(0)
        except Exception as e:
            yield _emit({'type': 'error', 'content': str(e)})
            return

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
# 3. Debug — retrieval intermediate results
# ------------------------------------------------------------------
@app.post("/api/debug/retrieval")
async def debug_retrieval(req: QueryRequest):
    pipeline = _get_pipeline()
    candidates = pipeline.retriever.search(req.question)

    chunks = []
    for i, c in enumerate(candidates[:10]):
        chunks.append({
            "rank": i + 1,
            "text": c.text[:500],
            "source": c.source_file,
            "dense_score": round(c.dense_score, 4),
            "sparse_score": round(c.sparse_score, 4),
            "rrf_score": round(c.rrf_score, 4),
        })

    return {"query": req.question, "chunks": chunks}


# ------------------------------------------------------------------
# 4. System Status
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
