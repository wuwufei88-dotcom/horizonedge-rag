from typing import List
from FlagEmbedding import FlagModel


class Embedder:
    def __init__(self, model_name: str, device: str = "cuda",
                 query_prefix: str = "为这个句子生成表示以用于检索相关文章："):
        # FlagEmbedding handles FP16 automatically on GPU
        use_fp16 = (device == "cuda")
        self.model = FlagModel(
            model_name,
            query_instruction_for_retrieval=query_prefix,
            use_fp16=use_fp16,
            devices=[device] if device == "cuda" else None,
        )
        self._dim = self.model.model.config.hidden_size

    @property
    def dim(self) -> int:
        return self._dim

    def encode_documents(self, texts: List[str], batch_size: int = 32,
                         show_progress: bool = True) -> List[List[float]]:
        """Encode documents — no instruction prefix."""
        embeddings = self.model.encode_corpus(
            texts,
            batch_size=batch_size,
            max_length=512,
        )
        return embeddings.tolist()

    def encode_query(self, query: str) -> List[float]:
        return self.encode_queries([query])[0]

    def encode_queries(self, queries: List[str], batch_size: int = 32) -> List[List[float]]:
        """Encode queries — instruction prefix added automatically."""
        embeddings = self.model.encode_queries(
            queries,
            batch_size=batch_size,
            max_length=512,
        )
        return embeddings.tolist()
