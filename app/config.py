"""
统一配置管理 — 基于 pydantic-settings
所有环境变量、路径、模型参数集中管理，支持 .env 文件和类型校验
"""
import os
from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from pydantic import Field
from functools import lru_cache

# 先将 .env 加载到 os.environ（HuggingFace 等底层库需要）
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

# 国内 HuggingFace 镜像
if os.environ.get("HF_ENDPOINT"):
    os.environ["HF_ENDPOINT"] = os.environ["HF_ENDPOINT"]


class Settings(BaseSettings):
    # ========== 项目路径 ==========
    PROJECT_ROOT: str = Field(
        default_factory=lambda: os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    DATA_DIR: str = ""
    CHROMA_DB_DIR: str = ""
    CHUNKS_FILE: str = ""

    # ========== 服务器 ==========
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    GRADIO_PORT: int = 7860
    RELOAD: bool = True

    # ========== LLM ==========
    DEEPSEEK_API_KEY: str = Field(alias="DEEPSEEK_API_KEY")
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com/v1"
    DEEPSEEK_MODEL: str = "deepseek-chat"
    LLM_TEMPERATURE: float = 0.2
    INTENT_TEMPERATURE: float = 0.1

    # ========== Embedding ==========
    EMBEDDING_MODEL: str = "BAAI/bge-small-zh"
    EMBEDDING_DEVICE: str = "cpu"

    # ========== 检索 ==========
    CHROMA_COLLECTION: str = "fitness_knowledge"
    DEFAULT_TOP_K: int = 3
    RETRIEVAL_K: int = 10          # 初检数量（给 Reranker 筛选）
    BM25_WEIGHT: float = 0.3       # BM25 在 RRF 融合中的权重
    SIMILARITY_THRESHOLD: float = 0.3  # 相似度低于此值的直接丢弃

    # ========== Reranker ==========
    RERANKER_MODEL: str = "BAAI/bge-reranker-v2-m3"
    RERANK_TOP_K: int = 3          # 精排后最终返回数量
    ENABLE_RERANKER: bool = True   # 是否启用 Reranker

    # ========== 网络搜索 ==========
    TAVILY_API_KEY: str = Field(default="", alias="TAVILY_API_KEY")
    SEARCH_MAX_RESULTS: int = 3

    # ========== 数据库 ==========
    DB_NAME: str = "chat.db"

    # ========== 安全 ==========
    SAFETY_KEYWORDS: list[str] = [
        "疼痛", "受伤", "腰痛", "膝盖痛", "高血压", "心脏病"
    ]

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # 派生路径
        if not self.DATA_DIR:
            self.DATA_DIR = os.path.join(self.PROJECT_ROOT, "data")
        if not self.CHROMA_DB_DIR:
            self.CHROMA_DB_DIR = os.path.join(self.DATA_DIR, "chroma_db")
        if not self.CHUNKS_FILE:
            self.CHUNKS_FILE = os.path.join(self.DATA_DIR, "chunks.json")
        if not os.path.isabs(self.DB_NAME):
            self.DB_NAME = os.path.join(self.PROJECT_ROOT, self.DB_NAME)


@lru_cache()
def get_settings() -> Settings:
    """获取全局配置单例"""
    return Settings()


# 便捷导出
settings = get_settings()
