"""NL2SQL Agent 异常体系。"""


class NL2SQLError(Exception):
    """NL2SQL Agent 基础异常，所有业务异常继承此类。"""
    code: str = "NL2SQL_ERROR"

    def __init__(self, message: str = "", details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class DBConnectionError(NL2SQLError):
    """数据库连接失败。"""
    code = "DB_CONNECTION_ERROR"


class SQLExecutionError(NL2SQLError):
    """SQL 执行失败。"""
    code = "SQL_EXECUTION_ERROR"


class SQLAuditError(NL2SQLError):
    """SQL 安全审计未通过。"""
    code = "SQL_AUDIT_ERROR"


class PlanExecutionError(NL2SQLError):
    """任务规划执行失败。"""
    code = "PLAN_EXECUTION_ERROR"


class KnowledgeNotFoundError(NL2SQLError):
    """知识库中未找到相关表结构信息。"""
    code = "KNOWLEDGE_NOT_FOUND"


class ToolExecutionError(NL2SQLError):
    """工具执行失败。"""
    code = "TOOL_EXECUTION_ERROR"
