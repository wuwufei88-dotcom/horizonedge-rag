from dataclasses import dataclass, field
from typing import List, Dict
from milvus_store import MilvusStore
from embedder import Embedder


@dataclass
class RetrievalResult:
    chunk_id: int
    text: str
    source_file: str
    chunk_index: int
    dense_score: float = 0.0
    sparse_score: float = 0.0
    rrf_score: float = 0.0


class HybridRetriever:
    def __init__(self, store: MilvusStore, embedder: Embedder,
                 dense_top_k: int = 20, sparse_top_k: int = 20,
                 rrf_top_k: int = 10, rrf_k: int = 60):
        self.store = store
        self.embedder = embedder
        self.dense_top_k = dense_top_k
        self.sparse_top_k = sparse_top_k
        self.rrf_top_k = rrf_top_k
        self.rrf_k = rrf_k

    def search(self, query: str) -> List[RetrievalResult]:
        query_vec = self.embedder.encode_query(query)

        dense_results = self.store.search_dense(query_vec, top_k=self.dense_top_k)

        sparse_results = []
        try:
            sparse_results = self.store.search_sparse(query, top_k=self.sparse_top_k)
        except Exception:
            pass

        return self.reciprocal_rank_fusion(
            dense_results, sparse_results,
            top_k=self.rrf_top_k, k=self.rrf_k,
        )

    def reciprocal_rank_fusion(self, dense_results: List[Dict],
                                sparse_results: List[Dict],
                                top_k: int = 10, k: int = 60) -> List[RetrievalResult]:
        rrf_scores: Dict[int, float] = {}
        id_to_result: Dict[int, RetrievalResult] = {}

        for rank, item in enumerate(dense_results, start=1):
            cid = item["id"]
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (k + rank)
            if cid not in id_to_result:
                id_to_result[cid] = RetrievalResult(
                    chunk_id=cid,
                    text=item["text"],
                    source_file=item["source_file"],
                    chunk_index=item["chunk_index"],
                )
            id_to_result[cid].dense_score = item["score"]

        for rank, item in enumerate(sparse_results, start=1):
            cid = item["id"]
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (k + rank)
            if cid not in id_to_result:
                id_to_result[cid] = RetrievalResult(
                    chunk_id=cid,
                    text=item["text"],
                    source_file=item["source_file"],
                    chunk_index=item["chunk_index"],
                )
            id_to_result[cid].sparse_score = item["score"]

        sorted_ids = sorted(rrf_scores, key=rrf_scores.get, reverse=True)[:top_k]
        results = []
        for cid in sorted_ids:
            r = id_to_result[cid]
            r.rrf_score = rrf_scores[cid]
            results.append(r)

        return results
