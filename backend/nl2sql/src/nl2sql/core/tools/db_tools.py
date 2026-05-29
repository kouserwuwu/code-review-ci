"""数据库操作工具：连接、查询、表结构发现。

安全设计：
- 所有查询使用只读连接（READ ONLY transaction）
- execute_query 仅允许 SELECT 语句
- 返回行数有上限（DB_MAX_ROWS）
- 查询超时保护（DB_QUERY_TIMEOUT）
"""

import sqlite3
from pathlib import Path

from nl2sql.config.settings import settings
from nl2sql.exceptions import DBConnectionError, SQLExecutionError
from nl2sql.logging_config import get_logger

logger = get_logger("db_tools")


class DatabaseConnector:
    """
    数据库连接器（抽象层，当前实现为 SQLite，可替换为 MySQL/PostgreSQL）。

    设计为上下文管理器，确保连接在使用后正确关闭。
    支持只读模式，防止误操作修改生产数据。
    """

    def __init__(
        self,
        db_path: str | Path | None = None,
        readonly: bool | None = None,
        max_rows: int | None = None,
        timeout: int | None = None,
    ):
        self.db_path = str(db_path or settings.DATABASE_PATH)
        self.readonly = readonly if readonly is not None else settings.DB_SAFE_MODE
        self.max_rows = max_rows or settings.DB_MAX_ROWS
        self.timeout = timeout or settings.DB_QUERY_TIMEOUT

    def _get_connection(self) -> sqlite3.Connection:
        """获取数据库连接（只读模式 + 超时保护）。"""
        try:
            conn = sqlite3.connect(
                self.db_path,
                timeout=self.timeout,
                isolation_level="IMMEDIATE" if self.readonly else None,
            )
            conn.row_factory = sqlite3.Row
            if self.readonly:
                conn.execute("PRAGMA query_only = ON")
            return conn
        except sqlite3.Error as e:
            raise DBConnectionError(f"连接数据库失败: {e}") from e

    def list_tables(self) -> str:
        """列出数据库中所有用户表（排除系统表）。"""
        try:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                    "ORDER BY name"
                )
                tables = [row[0] for row in cursor.fetchall()]
                if not tables:
                    return "数据库中没有找到用户表"
                return "数据库中的表:\n" + "\n".join(f"  - {t}" for t in tables)
        except DBConnectionError:
            raise
        except Exception as e:
            raise DBConnectionError(f"列出表失败: {e}") from e

    def describe_table(self, table_name: str) -> str:
        """获取指定表的 DDL 建表语句和字段信息。

        Args:
            table_name: 表名。

        Returns:
            表的 CREATE TABLE 语句或字段描述。
        """
        try:
            with self._get_connection() as conn:
                # 获取建表 DDL
                cursor = conn.execute(
                    "SELECT sql FROM sqlite_master "
                    "WHERE type='table' AND name = ?",
                    (table_name,),
                )
                row = cursor.fetchone()
                if row is None:
                    return f"表 {table_name} 不存在"

                ddl = row[0]

                # 获取表数据行数
                count_cursor = conn.execute(
                    f"SELECT COUNT(*) FROM \"{table_name}\""
                )
                row_count = count_cursor.fetchone()[0]

                # 获取样例数据（前3行）
                try:
                    sample = conn.execute(
                        f"SELECT * FROM \"{table_name}\" LIMIT 3"
                    )
                    columns = [d[0] for d in sample.description]
                    rows = [dict(row) for row in sample.fetchall()]
                except sqlite3.Error:
                    columns, rows = [], []

                parts = [f"表: {table_name} (共 {row_count} 行)\n\nDDL:\n{ddl}"]

                if columns:
                    parts.append(f"\n字段: {', '.join(columns)}")
                if rows:
                    parts.append(f"\n样例数据 ({min(3, len(rows))} 行):")
                    for i, row in enumerate(rows, 1):
                        parts.append(f"  [{i}] {row}")

                return "\n".join(parts)
        except DBConnectionError:
            raise
        except Exception as e:
            raise SQLExecutionError(f"描述表失败: {e}") from e

    def execute_query(self, sql: str) -> str:
        """执行只读 SQL 查询并返回格式化结果。

        安全限制：
        - 仅允许 SELECT 语句
        - 返回行数受 DB_MAX_ROWS 限制
        - 使用只读连接

        Args:
            sql: 待执行的 SELECT 语句。

        Returns:
            格式化的查询结果字符串。
        """
        sql_clean = sql.strip().rstrip(";").strip()
        if not sql_clean.upper().startswith("SELECT"):
            raise SQLExecutionError(
                f"仅允许 SELECT 查询，收到: {sql_clean[:50]}..."
            )

        # 追加 LIMIT 限制行数（如果 SQL 中未指定 LIMIT）
        if "LIMIT" not in sql_clean.upper():
            sql_clean = f"{sql_clean} LIMIT {self.max_rows}"

        try:
            with self._get_connection() as conn:
                cursor = conn.execute(sql_clean)
                columns = [d[0] for d in cursor.description]
                rows = [dict(row) for row in cursor.fetchall()]

                if not rows:
                    return f"查询执行成功，但未返回任何数据。\nSQL: {sql_clean}"

                result_parts = [
                    f"查询结果: {len(rows)} 行\n",
                    f"字段: {', '.join(columns)}\n",
                ]

                # 限制输出行数，避免上下文过长
                display_rows = rows[:50]
                for i, row in enumerate(display_rows, 1):
                    result_parts.append(f"  [{i}] {row}")

                if len(rows) > 50:
                    result_parts.append(
                        f"  ... (共 {len(rows)} 行，仅显示前 50 行)"
                    )

                return "\n".join(result_parts)
        except DBConnectionError:
            raise
        except SQLExecutionError:
            raise
        except Exception as e:
            raise SQLExecutionError(f"查询执行失败: {e}") from e

    def get_query_cost(self, sql: str) -> str:
        """使用 EXPLAIN QUERY PLAN 估算查询开销。

        Args:
            sql: 待分析的 SELECT 语句。

        Returns:
            EXPLAIN 输出，包含扫描方式、索引使用情况。
        """
        sql_clean = sql.strip().rstrip(";").strip()
        if not sql_clean.upper().startswith("SELECT"):
            return "仅支持分析 SELECT 查询"

        try:
            with self._get_connection() as conn:
                cursor = conn.execute(f"EXPLAIN QUERY PLAN {sql_clean}")
                rows = cursor.fetchall()
                if not rows:
                    return "无法获取查询计划"
                lines = ["查询执行计划:"]
                for row in rows:
                    lines.append(
                        f"  - {row[0]}|{row[1]}|{row[2] if len(row) > 2 else ''}"
                    )
                return "\n".join(lines)
        except Exception as e:
            return f"获取查询计划失败: {e}"


# 默认连接器实例（CLI 场景）
_default_connector: DatabaseConnector | None = None


def get_connector(
    db_path: str | Path | None = None,
) -> DatabaseConnector:
    """获取数据库连接器（延迟创建）。"""
    global _default_connector
    if _default_connector is None:
        _default_connector = DatabaseConnector(db_path=db_path)
    return _default_connector
