import time
from typing import List, Optional

from config import settings
from document_loader import DocumentLoader
from docling_adapter import DoclingAdapter
from chunker import DocumentChunker
from embedder import Embedder
from milvus_store import MilvusStore
from retriever import HybridRetriever
from reranker import Reranker
from generator import Generator


class RAGPipeline:
    def __init__(self):
        self.loader = DocumentLoader(settings.knowledge_dir)
        self.docling = DoclingAdapter(
            knowledge_dir=settings.knowledge_dir,
            tokenizer_name=settings.embedding_model,
            max_tokens=int(settings.embedding_dim * 0.4),  # ~410 for 1024-dim BGE
        )
        self.chunker = DocumentChunker(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )
        self._embedder: Optional[Embedder] = None
        self._reranker: Optional[Reranker] = None
        self._generator: Optional[Generator] = None
        self._store: Optional[MilvusStore] = None

    @property
    def embedder(self) -> Embedder:
        if self._embedder is None:
            self._embedder = Embedder(
                model_name=settings.embedding_model,
                device=settings.embedding_device,
                query_prefix=settings.embedding_query_prefix,
            )
        return self._embedder

    @property
    def store(self) -> MilvusStore:
        if self._store is None:
            self._store = MilvusStore(
                host=settings.milvus_host,
                port=settings.milvus_port,
            )
            self._store.connect()
        return self._store

    @property
    def reranker(self) -> Reranker:
        if self._reranker is None:
            self._reranker = Reranker(
                model_name=settings.reranker_model,
                device=settings.reranker_device,
            )
        return self._reranker

    @property
    def generator(self) -> Generator:
        if self._generator is None:
            self._generator = Generator(
                api_key=settings.llm_api_key,
                base_url=settings.llm_base_url,
                model=settings.llm_model,
                temperature=settings.llm_temperature,
                max_tokens=settings.llm_max_tokens,
            )
        return self._generator

    @property
    def retriever(self) -> HybridRetriever:
        return HybridRetriever(
            self.store, self.embedder,
            dense_top_k=settings.dense_top_k,
            sparse_top_k=settings.sparse_top_k,
            rrf_top_k=settings.rrf_top_k,
            rrf_k=settings.rrf_k,
        )

    # ------------------------------------------------------------------
    # Ingest — Stages 1–3
    # ------------------------------------------------------------------
    def ingest(self, collection_name: str | None = None) -> int:
        t0 = time.time()

        if collection_name is None:
            collection_name = settings.milvus_collection

        print("=" * 60)
        print("阶段1: 文档解析与分块 (Docling)")
        print("=" * 60)
        chunks = self.docling.load_and_chunk()
        texts = [c.text for c in chunks]
        print(f"  平均块长度: {sum(len(t) for t in texts) / len(texts):.0f} 字符")
        print(f"  分词器: {settings.embedding_model}")
        print(f"  max_tokens: ~410 (BGE 上限 512 的 80%)")

        print(f"\n{'=' * 60}")
        print("阶段2: 向量化与入库")
        print("=" * 60)
        print("生成 Embedding 中...")
        t_emb = time.time()
        embeddings = self.embedder.encode_documents(texts)
        print(f"Embedding 完成, 耗时 {time.time() - t_emb:.1f}s")

        print("存储到 Milvus...")
        self.store.create_collection(collection_name, dim=self.embedder.dim)
        self.store.insert(chunks, embeddings)
        self.store.create_indexes()
        self.store.load()

        elapsed = time.time() - t0
        print(f"\n入库完成: {self.store.entity_count} 条记录, 总耗时 {elapsed:.1f}s")
        return self.store.entity_count

    # ------------------------------------------------------------------
    # Query — Stages 4–6
    # ------------------------------------------------------------------
    def query(self, question: str, top_n: int | None = None, use_reranker: bool = True) -> dict:
        """Standard single-query pipeline."""
        if top_n is None:
            top_n = settings.final_top_k

        self.store.ensure_loaded(settings.milvus_collection)

        t0 = time.time()
        timings = {}

        t = time.time()
        candidates = self.retriever.search(question)
        timings["retrieval"] = (time.time() - t) * 1000

        ranked_with_scores = [(c, c.rrf_score) for c in candidates[:top_n]]

        if use_reranker:
            try:
                t = time.time()
                ranked_with_scores = self.reranker.rerank_top_n(question, candidates, n=top_n)
                timings["rerank"] = (time.time() - t) * 1000
            except Exception as e:
                print(f"[WARN] Reranker skipped: {e}")
                timings["rerank"] = 0

        t = time.time()
        result = self.generator.generate(question, ranked_with_scores)
        timings["generation"] = (time.time() - t) * 1000

        total_ms = (time.time() - t0) * 1000
        timings["total"] = total_ms

        return {
            "question": question,
            "answer": result.answer,
            "sources": result.sources,
            "contexts": [
                {"text": chunk.text, "source": chunk.source_file, "score": score}
                for chunk, score in ranked_with_scores
            ],
            "usage": result.usage,
            "timings_ms": timings,
        }

    def query_decomposed(self, question: str, top_n: int | None = None,
                         sub_top_k: int = 10) -> dict:
        """Decompose compound question → parallel retrieve → merge → generate."""
        if top_n is None:
            top_n = settings.final_top_k

        self.store.ensure_loaded(settings.milvus_collection)

        t0 = time.time()
        timings = {}

        # Step 1: Decompose
        t = time.time()
        sub_questions = self.generator.decompose_query(question)
        timings["decompose"] = (time.time() - t) * 1000

        # Single question → fall back to normal flow
        if len(sub_questions) <= 1:
            return self.query(question, top_n=top_n, use_reranker=False)

        print(f"  查询分解为 {len(sub_questions)} 个子问题: {sub_questions}")

        # Step 2: Retrieve for each sub-question, collect all chunks with scores
        t = time.time()
        all_chunks: dict[int, tuple] = {}  # chunk_id → (chunk, accumulated_score)

        for sq in sub_questions:
            candidates = self.retriever.search(sq)
            # Score each candidate by its RRF rank within this sub-query
            for rank, c in enumerate(candidates, start=1):
                score = 1.0 / (settings.rrf_k + rank)
                if c.chunk_id in all_chunks:
                    prev_c, prev_score = all_chunks[c.chunk_id]
                    all_chunks[c.chunk_id] = (prev_c, prev_score + score)
                else:
                    all_chunks[c.chunk_id] = (c, score)

        # Sort by accumulated score descending, take top_n
        sorted_chunks = sorted(all_chunks.values(), key=lambda x: x[1], reverse=True)
        ranked_with_scores = [(c, score) for c, score in sorted_chunks[:top_n]]
        timings["retrieval"] = (time.time() - t) * 1000

        # Step 3: Generate
        t = time.time()
        result = self.generator.generate(question, ranked_with_scores)
        timings["generation"] = (time.time() - t) * 1000

        total_ms = (time.time() - t0) * 1000
        timings["total"] = total_ms

        return {
            "question": question,
            "answer": result.answer,
            "sources": result.sources,
            "contexts": [
                {"text": chunk.text, "source": chunk.source_file, "score": score}
                for chunk, score in ranked_with_scores
            ],
            "usage": result.usage,
            "timings_ms": timings,
            "sub_questions": sub_questions,
        }

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------
    def close(self):
        if self._store is not None:
            try:
                self._store.release()
                self._store.disconnect()
            except Exception:
                pass
        self._embedder = None
        self._reranker = None
        self._generator = None
        self._store = None


def ask(question: str, pipeline: Optional[RAGPipeline] = None,
        use_reranker: bool = True) -> dict:
    close_after = pipeline is None
    if pipeline is None:
        pipeline = RAGPipeline()

    try:
        result = pipeline.query(question, use_reranker=use_reranker)
        return result
    finally:
        if close_after:
            pipeline.close()


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "--ingest":
        pipeline = RAGPipeline()
        try:
            pipeline.ingest()
        finally:
            pipeline.close()
    else:
        question = sys.argv[1] if len(sys.argv) > 1 else "2024年公司营收目标是多少？"
        result = ask(question, use_reranker=False)
        print(f"\n问题: {result['question']}")
        print(f"答案: {result['answer']}")
        print(f"来源: {result['sources']}")
        print(f"耗时: {result['timings_ms']}")
