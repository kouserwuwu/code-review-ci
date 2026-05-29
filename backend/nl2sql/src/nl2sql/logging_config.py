"""日志配置模块。"""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from nl2sql.config.settings import settings


LOG_FORMAT = (
    "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
)
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def setup_logging(
    level: str | None = None,
    log_dir: Path | None = None,
    max_bytes: int = 5 * 1024 * 1024,
    backup_count: int = 3,
) -> None:
    """配置根日志记录器（幂等：重复调用不会添加重复 Handler）。"""
    level = level or settings.LOG_LEVEL
    log_dir = log_dir or settings.LOG_DIR

    log_dir.mkdir(parents=True, exist_ok=True)

    root_logger = logging.getLogger("nl2sql")
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # 幂等：避免重复添加 Handler
    if root_logger.handlers:
        return

    # 控制台输出
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter(LOG_FORMAT, DATE_FORMAT))
    root_logger.addHandler(console)

    # 文件输出（轮转）
    file_handler = RotatingFileHandler(
        log_dir / "nl2sql.log",
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT, DATE_FORMAT))
    root_logger.addHandler(file_handler)

    # 抑制第三方库噪音
    for lib in ("chromadb", "sentence_transformers", "urllib3", "httpx"):
        logging.getLogger(lib).setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """获取 nl2sql 命名空间下的 logger。"""
    return logging.getLogger(f"nl2sql.{name}")
