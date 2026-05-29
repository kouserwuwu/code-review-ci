"""SQL 生成、审计与修复工具。

安全审计规则：
- 禁止 DROP/DELETE/INSERT/UPDATE/ALTER/TRUNCATE 等写操作
- 禁止多语句（分号分隔）
- 禁止系统表访问（sqlite_master 除外，describe_table 允许）
- 安全模式下 SQL 需人工确认后才执行
"""

import sqlparse

from nl2sql.config.settings import settings
from nl2sql.logging_config import get_logger

logger = get_logger("sql_tools")

# 危险 SQL 关键词（大小写不敏感匹配）
DANGEROUS_KEYWORDS = [
    "DROP", "DELETE", "INSERT", "UPDATE", "ALTER",
    "TRUNCATE", "CREATE", "REPLACE", "MERGE", "GRANT",
    "REVOKE", "EXEC", "EXECUTE", "ATTACH", "DETACH",
]

# 允许的 SQL 关键词（白名单开头）
ALLOWED_PREFIXES = ["SELECT", "WITH", "EXPLAIN", "DESCRIBE", "PRAGMA"]


def audit_sql(sql: str) -> dict:
    """
    对 SQL 语句进行安全检查。

    检查项：
    1. 是否为只读操作（仅 SELECT/WITH）
    2. 不含多语句（分号分隔）
    3. 不含危险关键词（DROP/DELETE 等）
    4. 基本语法可解析

    Args:
        sql: 待审计的 SQL 语句。

    Returns:
        {"passed": bool, "issues": list[str], "severity": str}
        severity = "safe" | "warning" | "dangerous"
    """
    sql_clean = sql.strip().rstrip(";").strip()
    issues: list[str] = []

    # 1. 检查多语句
    statements = sqlparse.split(sql)
    if len(statements) > 1:
        issues.append(f"检测到 {len(statements)} 条 SQL 语句，禁止多语句执行")

    # 2. 检查语句前缀
    sql_upper = sql_clean.upper()
    is_allowed = any(
        sql_upper.startswith(prefix) for prefix in ALLOWED_PREFIXES
    )
    if not is_allowed:
        issues.append(
            f"SQL 语句必须以 {', '.join(ALLOWED_PREFIXES)} 开头，"
            f"当前: {sql_clean[:30]}..."
        )

    # 3. 检查危险关键词
    found_dangerous: list[str] = []
    for kw in DANGEROUS_KEYWORDS:
        # 使用词边界检测，避免误报（如 "SELECT deleted_at"）
        import re
        pattern = re.compile(r'\b' + re.escape(kw) + r'\b', re.IGNORECASE)
        if pattern.search(sql_clean):
            # 排除合理使用：SELECT 查询中字段名含 delete 是安全的
            if sql_upper.startswith("SELECT"):
                # 检查是否是子查询中的写操作
                if pattern.search(sql_upper.lstrip("SELECT")):
                    found_dangerous.append(kw)
            else:
                found_dangerous.append(kw)

    if found_dangerous:
        issues.append(
            f"检测到危险关键词: {', '.join(found_dangerous)}。"
            f"此操作可能修改数据，已被阻止。"
        )

    # 4. 解析 SQL 语法
    try:
        parsed = sqlparse.parse(sql_clean)
        if not parsed:
            issues.append("SQL 无法解析，请检查语法")
    except Exception as e:
        issues.append(f"SQL 语法解析失败: {e}")

    # 判定严重程度
    if not issues:
        return {"passed": True, "issues": [], "severity": "safe"}

    has_dangerous = any(
        kw.upper() in " ".join(found_dangerous).upper()
        for kw in ["DROP", "DELETE", "INSERT", "UPDATE", "ALTER", "TRUNCATE"]
        if found_dangerous
    )
    severity = "dangerous" if has_dangerous else "warning"

    return {"passed": False, "issues": issues, "severity": severity}


def generate_sql_prompt(
    user_question: str,
    schema_info: str,
    dialect: str = "SQLite",
) -> str:
    """
    构造 LLM SQL 生成的提示词。

    Args:
        user_question: 用户的自然语言问题。
        schema_info: 相关表的结构信息（DDL + 样例数据）。
        dialect: SQL 方言（默认 SQLite）。

    Returns:
        完整的提示词字符串。
    """
    prompt = f"""你是一个专业的 SQL 分析师。请根据以下信息生成一条只包含 SELECT 的 SQL 查询。

【数据库方言】{dialect}

【表结构】
{schema_info}

【用户问题】
{user_question}

【要求】
1. 只输出 SELECT 语句，不要有任何解释或注释
2. 禁止使用 DROP、DELETE、INSERT、UPDATE、ALTER 等写操作
3. 使用 LIMIT 限制返回行数（不超过 100 行）
4. 字段名使用双引号包裹（如果包含特殊字符）
5. 对于聚合查询，使用适当的 GROUP BY 和 ORDER BY
6. 如果用户问题涉及时间范围，使用正确的日期函数

请直接输出 SQL："""
    return prompt


def fix_sql(
    original_sql: str,
    error_message: str,
    schema_info: str | None = None,
) -> str:
    """
    构造 SQL 修复提示词。当 SQL 执行失败时，让 LLM 分析错误并修复。

    Args:
        original_sql: 原始（执行失败的）SQL。
        error_message: 数据库返回的错误信息。
        schema_info: 可选，相关表结构信息。

    Returns:
        用于 LLM 修复 SQL 的提示词。
    """
    parts = [
        "你是一个 SQL 调试专家。以下 SQL 执行时发生了错误，请分析原因并给出修复后的 SQL。",
        "",
        f"【原始 SQL】\n{original_sql}",
        "",
        f"【错误信息】\n{error_message}",
    ]
    if schema_info:
        parts.append(f"\n【相关表结构】\n{schema_info}")

    parts.extend([
        "",
        "【要求】",
        "1. 只输出修复后的 SELECT 语句，不要有任何解释",
        "2. 确保 SQL 语法正确、逻辑合理",
        "3. 检查表名、字段名是否正确",
        "",
        "修复后的 SQL：",
    ])

    return "\n".join(parts)
