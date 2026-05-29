"""NL2SQL Agent FastAPI 服务。

提供 REST API 端点：
- POST /chat — 核心数据分析接口
- GET /health — 健康检查
- GET /tables — 列出数据库表
- GET /tables/{name} — 查看表结构
"""

import uuid
from pathlib import Path
from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from nl2sql.config.settings import settings
from nl2sql.exceptions import NL2SQLError
from nl2sql.logging_config import setup_logging, get_logger
from nl2sql.core.agent import NL2SQLAgent
from nl2sql.core.tools.db_tools import DatabaseConnector, get_connector
from nl2sql.core.tools.sql_tools import audit_sql
from nl2sql.core.tools.viz_tools import visualize_data, export_csv

app = FastAPI(title="NL2SQL Agent API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

logger = get_logger("server")


# ── 数据模型 ──

class ChatRequest(BaseModel):
    message: str = Field(description="用户的自然语言数据分析需求")
    safe_mode: bool | None = Field(default=None, description="是否启用安全模式（需人工确认SQL）")


class ChatResponse(BaseModel):
    answer: str = Field(description="AI 分析回答")
    sql_queries: list[str] = Field(default_factory=list, description="实际执行的 SQL 语句")
    plan_steps: list[dict] = Field(default_factory=list, description="执行计划步骤")


class TableInfo(BaseModel):
    name: str
    structure: str


# ── 全局异常处理 ──

@app.exception_handler(NL2SQLError)
async def nl2sql_error_handler(request: Request, exc: NL2SQLError):
    logger.error("[%s] %s", exc.code, exc.message)
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
            "request_id": str(uuid.uuid4())[:8],
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception")
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "服务器内部错误",
                "details": {"type": type(exc).__name__},
            },
            "request_id": str(uuid.uuid4())[:8],
        },
    )


# ── 端点 ──

@app.get("/health")
async def health_check():
    """健康检查。"""
    checks = {}
    try:
        db = get_connector()
        checks["database"] = "ok"
        checks["tables"] = db.list_tables()
    except Exception as e:
        checks["database"] = f"unavailable: {e}"
    return {"status": "ok", "checks": checks}


@app.get("/tables")
async def list_tables():
    """列出数据库中所有用户表（返回 JSON 数组）。"""
    db = get_connector()
    try:
        with db._get_connection() as conn:
            cursor = conn.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                "ORDER BY name"
            )
            tables = [row[0] for row in cursor.fetchall()]
            return {"result": tables}
    except Exception as e:
        logger.error("Failed to list tables: %s", e)
        return {"result": []}


@app.get("/tables/{table_name}")
async def describe_table(table_name: str):
    """获取指定表的结构信息（返回 JSON 数组，每列为 [cid, name, type, notnull, default, pk]）。"""
    db = get_connector()
    try:
        with db._get_connection() as conn:
            cursor = conn.execute(f"PRAGMA table_info(\"{table_name}\")")
            columns = [list(row) for row in cursor.fetchall()]
            if not columns:
                return {"table": table_name, "result": [], "error": f"表 '{table_name}' 不存在"}
            return {"table": table_name, "result": columns}
    except Exception as e:
        logger.error("Failed to describe table '%s': %s", table_name, e)
        return {"table": table_name, "result": [], "error": str(e)}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """核心数据分析接口。"""
    user_input = request.message.strip()
    if not user_input:
        raise HTTPException(status_code=400, detail="消息不能为空")

    logger.info("NL2SQL Chat: %s", user_input[:100])

    # 构建工具注册表
    db = get_connector()
    safe_mode = request.safe_mode if request.safe_mode is not None else settings.DB_SAFE_MODE

    tool_registry = {
        "list_tables": db.list_tables,
        "describe_table": db.describe_table,
        "execute_query": db.execute_query,
        "get_query_cost": db.get_query_cost,
        "visualize_data": visualize_data,
        "export_csv": export_csv,
    }

    # 安全模式：先生成计划不执行，返回 SQL 列表等待客户端确认
    if safe_mode:
        from nl2sql.core.planner import Planner
        planner = Planner(tool_registry=tool_registry)
        # Phase 1 探索 Schema
        agent = NL2SQLAgent(tool_registry=tool_registry)
        schema = agent._discover_schema()
        # Phase 2 生成计划
        steps = planner.decompose(
            user_question=user_input,
            available_tools=list(tool_registry.keys()),
            schema_context=schema,
        )
        sql_queries = []
        plan_desc = []
        for s in steps:
            if s.tool_name == "execute_query" and "sql" in s.tool_args:
                sql_queries.append(s.tool_args["sql"])
                plan_desc.append({
                    "step_id": s.step_id,
                    "description": s.description,
                    "sql": s.tool_args["sql"],
                })

        return ChatResponse(
            answer="安全模式：SQL 已生成，等待确认执行。请调用 /chat/confirm 确认后执行。",
            sql_queries=sql_queries,
            plan_steps=plan_desc,
        )

    # 正常模式：直接执行
    agent = NL2SQLAgent(tool_registry=tool_registry)
    answer = agent.run(user_input)

    return ChatResponse(
        answer=answer,
        sql_queries=[],
        plan_steps=[],
    )


@app.post("/chat/confirm")
async def confirm_and_execute(request: ChatRequest):
    """安全模式下确认 SQL 并执行。"""
    agent = NL2SQLAgent(tool_registry={
        "list_tables": get_connector().list_tables,
        "describe_table": get_connector().describe_table,
        "execute_query": get_connector().execute_query,
        "get_query_cost": get_connector().get_query_cost,
        "visualize_data": visualize_data,
        "export_csv": export_csv,
    })
    answer = agent.run(request.message)
    return ChatResponse(answer=answer, sql_queries=[], plan_steps=[])


def main():
    import uvicorn
    setup_logging(level=settings.LOG_LEVEL)
    logger.info("Starting NL2SQL server on http://0.0.0.0:8001")
    uvicorn.run(app, host="0.0.0.0", port=8001)


if __name__ == "__main__":
    main()
