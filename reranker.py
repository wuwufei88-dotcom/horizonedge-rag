from typing import List, Tuple
from sentence_transformers import CrossEncoder
from retriever import RetrievalResult


class Reranker:
    def __init__(self, model_name: str = "BAAI/bge-reranker-large",
                 device: str = "cuda"):
        self.model = CrossEncoder(
            model_name,
            device=device,
            trust_remote_code=True,
        )

    def rerank(self, query: str, results: List[RetrievalResult]) -> List[Tuple[RetrievalResult, float]]:
        if not results:
            return []

        pairs = [[query, r.text] for r in results]
        # bge-reranker 是单输出(sigmoid)模型：apply_softmax 对单类输出恒为 1.0（退化），
        # 必须用原始分数——值越大越相关，跨 pair 可比。
        scores = self.model.predict(pairs, apply_softmax=False)

        # CrossEncoder with 2-class output returns (N, 2); take the "relevant" column.
        # (bge-reranker 是 1-class，scores 已是 (N,) 一维，直接可用)
        if hasattr(scores, 'ndim') and scores.ndim == 2:
            scores = scores[:, 1]
        if hasattr(scores, 'tolist'):
            scores = scores.tolist()
        if isinstance(scores, float):
            scores = [scores]

        scored = list(zip(results, scores))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored

    def rerank_top_n(self, query: str, results: List[RetrievalResult],
                     n: int = 3) -> List[Tuple[RetrievalResult, float]]:
        scored = self.rerank(query, results)
        return scored[:n]
