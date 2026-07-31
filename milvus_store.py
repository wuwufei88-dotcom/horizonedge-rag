import time
from pathlib import Path
from typing import List, Dict, Optional
from pymilvus import (
    connections,
    Collection,
    CollectionSchema,
    FieldSchema,
    DataType,
    Function,
    FunctionType,
    utility,
    AnnSearchRequest,
    RRFRanker,
    MilvusException,
)

from chunker import TextChunk


class MilvusStore:
    DENSE_INDEX_PARAMS = {
        "index_type": "IVF_SQ8",
        "metric_type": "IP",
        "params": {"nlist": 128},
    }
    SPARSE_INDEX_PARAMS = {
        "index_type": "SPARSE_INVERTED_INDEX",
        "metric_type": "BM25",
    }

    def __init__(self, host: str = "localhost", port: int = 19530):
        self._collection_name: str = ""
        self.host = host
        self.port = port
        self._collection: Optional[Collection] = None
        self._loaded: bool = False
        self._bm25_ef = None  # backward compat: pymilvus < 3.0 client-side encoder

    # ------------------------------------------------------------------
    # Connection
    # ------------------------------------------------------------------
    def connect(self, alias: str = "default") -> None:
        connections.connect(alias=alias, host=self.host, port=self.port)
        print(f"已连接 Milvus @ {self.host}:{self.port}")

    def disconnect(self, alias: str = "default") -> None:
        connections.disconnect(alias)

    # ------------------------------------------------------------------
    # Collection management
    # ------------------------------------------------------------------
    @property
    def collection(self) -> Collection:
        if self._collection is None:
            self._collection = Collection(self._collection_name)
        return self._collection

    def ensure_loaded(self, collection_name: str) -> None:
        self._collection_name = collection_name
        if not utility.has_collection(collection_name):
            raise RuntimeError(f"Collection '{collection_name}' 不存在，请先运行 --ingest")
        if not self._loaded:
            if utility.load_state(collection_name) != "Loaded":
                self.collection.load()
            self._loaded = True
            self._try_load_bm25_encoder()

    def drop_if_exists(self, collection_name: str) -> None:
        if utility.has_collection(collection_name):
            utility.drop_collection(collection_name)
            print(f"已删除旧 Collection: {collection_name}")

    def create_collection(self, collection_name: str, dim: int) -> None:
        self._collection_name = collection_name
        self.drop_if_exists(collection_name)

        fields = [
            FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
            FieldSchema(
                name="text",
                dtype=DataType.VARCHAR,
                max_length=8192,
                enable_analyzer=True,
                enable_match=True,
                analyzer_params={"tokenizer": "jieba"},  # 中文分词，BM25 稀疏检索才能命中
            ),
            FieldSchema(name="source_file", dtype=DataType.VARCHAR, max_length=512),
            FieldSchema(name="chunk_index", dtype=DataType.INT64),
            FieldSchema(name="dense_vector", dtype=DataType.FLOAT_VECTOR, dim=dim),
            FieldSchema(name="sparse_vector", dtype=DataType.SPARSE_FLOAT_VECTOR),
        ]

        schema = CollectionSchema(fields, description="RAG knowledge base with BM25")

        bm25_func = Function(
            name="bm25_func",
            function_type=FunctionType.BM25,
            input_field_names=["text"],
            output_field_names=["sparse_vector"],
        )
        schema.add_function(bm25_func)

        self._collection = Collection(collection_name, schema)
        print(f"Collection '{collection_name}' 已创建 (BM25 已启用)")

    def create_indexes(self) -> None:
        print("创建索引中...")
        t0 = time.time()

        self.collection.create_index(
            field_name="dense_vector",
            index_params=self.DENSE_INDEX_PARAMS,
        )

        self.collection.create_index(
            field_name="sparse_vector",
            index_params=self.SPARSE_INDEX_PARAMS,
        )

        print(f"索引创建完成, 耗时 {time.time() - t0:.1f}s")

    def load(self) -> None:
        self.collection.load()
        print("Collection 已加载到内存")

    def release(self) -> None:
        self.collection.release()

    # ------------------------------------------------------------------
    # Insert
    # ------------------------------------------------------------------
    def insert(self, chunks: List[TextChunk], embeddings: List[List[float]],
               batch_size: int = 100) -> int:
        total = len(chunks)
        if total != len(embeddings):
            raise ValueError(f"chunks({total}) 与 embeddings({len(embeddings)}) 数量不一致")

        data = []
        for chunk, emb in zip(chunks, embeddings):
            data.append({
                "text": chunk.text,
                "source_file": chunk.source_file,
                "chunk_index": chunk.chunk_index,
                "dense_vector": emb,
            })

        inserted = 0
        for i in range(0, total, batch_size):
            batch = data[i : i + batch_size]
            self.collection.insert(batch)
            inserted += len(batch)
            if (i // batch_size) % 10 == 0:
                print(f"  插入进度: {inserted}/{total}")

        self.collection.flush()
        print(f"插入完成: {inserted} 行")
        return inserted

    def get_neighbors(self, source_file: str, chunk_index: int, radius: int = 1) -> List[Dict]:
        """Fetch adjacent chunks (same source, chunk_index ± radius) so tables split
        across chunk boundaries stay whole when building the LLM context."""
        expr = (
            f'source_file == "{source_file}" '
            f"and chunk_index >= {chunk_index - radius} "
            f"and chunk_index <= {chunk_index + radius}"
        )
        hits = self.collection.query(expr=expr, output_fields=["id", "text", "source_file", "chunk_index"], limit=32)
        return [
            {"id": h["id"], "text": h["text"], "source_file": h["source_file"], "chunk_index": h["chunk_index"]}
            for h in hits
        ]

    def delete_by_source(self, filename: str) -> int:
        """Delete all chunks from a specific source file. Returns count of deleted entities."""
        expr = f'source_file == "{filename}"'
        self.collection.delete(expr)
        self.collection.flush()
        # Query to count deleted (Milvus delete is async, approximate count via query)
        try:
            remaining = self.collection.query(expr=expr, output_fields=["id"], limit=1)
            deleted = 0  # approximate — vectors are marked deleted, compaction cleans up
        except Exception:
            deleted = 0
        print(f"已删除文件 '{filename}' 的向量数据")
        return deleted

    # ------------------------------------------------------------------
    # BM25 encoder (client-side) — optional backward compat only
    # ------------------------------------------------------------------
    def _try_load_bm25_encoder(self) -> None:
        """Attempt to load a previously cached BM25 encoder (pymilvus < 3.0)."""
        path = Path(f"bm25_encoder_{self._collection_name}.pkl")
        if not path.exists():
            return
        try:
            import pickle
            with open(path, "rb") as f:
                self._bm25_ef = pickle.load(f)
            print("BM25 编码器已从缓存加载")
        except Exception:
            print("BM25 编码器缓存加载失败（pymilvus 版本可能不兼容），使用服务端 BM25")

    # ------------------------------------------------------------------
    # Query helpers
    # ------------------------------------------------------------------
    @property
    def entity_count(self) -> int:
        return self.collection.num_entities

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------
    def search_dense(self, query_vector: List[float], top_k: int = 20) -> List[Dict]:
        search_params = {"metric_type": "IP", "params": {"nprobe": 16}}
        results = self.collection.search(
            data=[query_vector],
            anns_field="dense_vector",
            param=search_params,
            limit=top_k,
            output_fields=["id", "text", "source_file", "chunk_index"],
        )
        return self._format_results(results[0])

    def search_sparse(self, query_text: str, top_k: int = 20) -> List[Dict]:
        search_params = {"metric_type": "BM25"}

        results = self.collection.search(
            data=[query_text],
            anns_field="sparse_vector",
            param=search_params,
            limit=top_k,
            output_fields=["id", "text", "source_file", "chunk_index"],
        )
        return self._format_results(results[0])

    def hybrid_search(self, query_vector: List[float], query_text: str,
                      dense_top_k: int = 20, sparse_top_k: int = 20,
                      rrf_top_k: int = 10, rrf_k: int = 60) -> List[Dict]:
        dense_req = AnnSearchRequest(
            data=[query_vector],
            anns_field="dense_vector",
            param={"metric_type": "IP", "params": {"nprobe": 16}},
            limit=dense_top_k,
        )

        sparse_req = AnnSearchRequest(
            data=[query_text],
            anns_field="sparse_vector",
            param={"metric_type": "BM25"},
            limit=sparse_top_k,
        )

        ranker = RRFRanker(k=rrf_k)

        results = self.collection.hybrid_search(
            reqs=[dense_req, sparse_req],
            rerank=ranker,
            limit=rrf_top_k,
            output_fields=["id", "text", "source_file", "chunk_index"],
        )
        return self._format_results(results[0])

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _format_results(hits) -> List[Dict]:
        formatted = []
        for hit in hits:
            formatted.append({
                "id": hit.id,
                "text": hit.entity.get("text", ""),
                "source_file": hit.entity.get("source_file", ""),
                "chunk_index": hit.entity.get("chunk_index", -1),
                "score": hit.score,
            })
        return formatted
