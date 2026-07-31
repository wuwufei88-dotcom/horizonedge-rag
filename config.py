import os
from dataclasses import dataclass, field
from typing import get_origin
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    # Milvus
    milvus_host: str = "localhost"
    milvus_port: int = 19530
    milvus_collection: str = "knowledge_rag"

    # Embedding
    embedding_model: str = "BAAI/bge-large-zh-v1.5"
    embedding_dim: int = 1024
    embedding_device: str = "cuda"
    embedding_query_prefix: str = "为这个句子生成表示以用于检索相关文章："

    # Chunking
    chunk_size: int = 512
    chunk_overlap: int = 50
    chunk_separators: list = field(default_factory=lambda: ["\n\n", "\n", "。", "！", "？", "；", " ", ""])

    # Hybrid Search
    dense_top_k: int = 40
    sparse_top_k: int = 40
    rrf_top_k: int = 15
    rrf_k: int = 60
    final_top_k: int = 10

    # LLM (DeepSeek via OpenAI-compatible API)
    llm_api_key: str = ""
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_model: str = "deepseek-v4-flash"
    llm_temperature: float = 0.0
    llm_max_tokens: int = 8192

    # Reranker
    reranker_model: str = "BAAI/bge-reranker-large"
    reranker_device: str = "cuda"

    # Evaluation
    eval_sample_size: int = 50
    eval_max_pairs: int = 100

    def __post_init__(self):
        env_key_map = {
            "llm_api_key": ["LLM_API_KEY", "OPENAI_API_KEY"],
            "llm_base_url": ["LLM_BASE_URL", "OPENAI_BASE_URL"],
            "llm_model": ["LLM_MODEL", "OPENAI_MODEL"],
        }

        for key in self.__annotations__:
            if key in env_key_map:
                for env_name in env_key_map[key]:
                    env_val = os.getenv(env_name)
                    if env_val is not None:
                        break
            else:
                env_val = os.getenv(key.upper())

            if env_val is not None:
                field_type = self.__annotations__[key]
                origin = get_origin(field_type)
                actual_type = origin if origin is not None else field_type
                if actual_type == bool:
                    setattr(self, key, env_val.lower() in ("true", "1", "yes"))
                elif actual_type == int:
                    setattr(self, key, int(env_val))
                elif actual_type == float:
                    setattr(self, key, float(env_val))
                elif actual_type == list:
                    setattr(self, key, [s.strip() for s in env_val.split(",")])
                else:
                    setattr(self, key, env_val)

    @property
    def knowledge_dir(self) -> str:
        from pathlib import Path
        return str(Path(__file__).parent / "knowledge")


settings = Settings()
