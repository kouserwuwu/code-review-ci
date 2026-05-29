"""NL2SQL Agent 配置管理。"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


class Settings:
    """集中管理所有配置项，支持环境变量覆盖。"""

    # ── 项目根目录 ──
    ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
    SRC_DIR = ROOT_DIR / "src"

    # ── 数据目录 ──
    DATA_DIR = Path(os.getenv("NL2SQL_DATA_DIR", ROOT_DIR / "data"))
    KNOWLEDGE_DIR = Path(os.getenv("NL2SQL_KNOWLEDGE_DIR", ROOT_DIR / "knowledge"))
    CHROMA_DIR = Path(os.getenv("NL2SQL_CHROMA_DIR", DATA_DIR / "chroma_db"))
    LOG_DIR = Path(os.getenv("NL2SQL_LOG_DIR", ROOT_DIR / "logs"))

    # ── LLM API ──
    API_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
    API_KEY = os.getenv("OLLAMA_API_KEY", "ollama")
    MODEL_NAME = os.getenv("OLLAMA_MODEL", "gemma4:31b-cloud")
    TEMPERATURE = float(os.getenv("NL2SQL_TEMPERATURE", "0.1"))  # SQL 需要低温度
    SUMMARY_TEMPERATURE = float(os.getenv("SUMMARY_TEMPERATURE", "0.3"))

    # ── 数据库连接 ──
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "nl2sql_readonly")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "analytics")
    DB_SAFE_MODE = os.getenv("DB_SAFE_MODE", "true").lower() in ("true", "1", "yes")
    DB_MAX_ROWS = int(os.getenv("DB_MAX_ROWS", "1000"))
    DB_QUERY_TIMEOUT = int(os.getenv("DB_QUERY_TIMEOUT", "30"))

    # ── 嵌入模型 ──
    EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

    # ── RAG 参数 ──
    RAG_CHUNK_SIZE = int(os.getenv("NL2SQL_CHUNK_SIZE", "500"))
    RAG_CHUNK_OVERLAP = int(os.getenv("NL2SQL_CHUNK_OVERLAP", "100"))
    RAG_TOP_K = int(os.getenv("NL2SQL_RAG_TOP_K", "3"))

    # ── Agent 参数 ──
    MAX_PLAN_STEPS = int(os.getenv("MAX_PLAN_STEPS", "5"))
    MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "10"))

    # ── 日志 ──
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

    # ── 系统提示词 ──
    SYSTEM_PROMPT_PATH = Path(os.getenv(
        "NL2SQL_SYSTEM_PROMPT_PATH",
        ROOT_DIR / "prompts" / "system_prompt.txt",
    ))

    # ── 数据库 ──
    DATABASE_PATH = Path(os.getenv(
        "NL2SQL_DATABASE_PATH",
        DATA_DIR / "nl2sql.db",
    ))


settings = Settings()
