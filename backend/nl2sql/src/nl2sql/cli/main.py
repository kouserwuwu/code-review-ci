"""NL2SQL Agent CLI 入口。"""

import sys
from pathlib import Path

from nl2sql.config.settings import settings
from nl2sql.logging_config import setup_logging, get_logger
from nl2sql.core.agent import NL2SQLAgent
from nl2sql.core.tools.db_tools import DatabaseConnector
from nl2sql.core.tools.viz_tools import visualize_data, export_csv

logger = get_logger("cli")


def _build_confirm_callback():
    """构建交互式确认回调函数（安全模式下使用）。"""

    def confirm(sql: str, description: str) -> bool:
        print(f"\n{'─' * 50}")
        print(f"  [安全审查] 即将执行 SQL:")
        print(f"  说明: {description}")
        print(f"  SQL:  {sql}")
        print(f"{'─' * 50}")
        while True:
            ans = input("  是否执行? [Y/n/s(跳过全部后续)]: ").strip().lower()
            if ans in ("", "y", "yes"):
                print("  → 已确认执行")
                return True
            elif ans == "s":
                print("  → 已跳过，后续 SQL 也将跳过")
                raise StopIteration("用户选择跳过全部后续 SQL")
            elif ans in ("n", "no"):
                print("  → 已拒绝，跳过此查询")
                return False
            else:
                print("  请输入 Y(是) / n(否) / s(全部跳过)")

    return confirm


def main():
    setup_logging(level=settings.LOG_LEVEL)
    safe_mode = settings.DB_SAFE_MODE

    print("=" * 60)
    print("  NL2SQL 智能数据分析 Agent v1.1.0")
    print("  自然语言 → SQL 生成 → 人类确认 → 执行 → 可视化")
    print("=" * 60)
    print()
    print(f"  数据库: {settings.DATABASE_PATH}")
    print(f"  安全模式: {'ON (SQL需确认后执行)' if safe_mode else 'OFF'}")
    print(f"  LLM: {settings.MODEL_NAME}")
    print()
    print("  输入 'exit' 或 'quit' 退出")
    print("  输入 'tables' 查看所有表")
    print("  输入 'csv' 将最近结果导出为 CSV")
    if safe_mode:
        print("  安全模式已开启：生成的 SQL 需要你确认后才执行")
    print("=" * 60)
    print()

    db = DatabaseConnector()
    tool_registry = {
        "list_tables": db.list_tables,
        "describe_table": db.describe_table,
        "execute_query": db.execute_query,
        "get_query_cost": db.get_query_cost,
        "visualize_data": visualize_data,
        "export_csv": export_csv,
    }

    agent = NL2SQLAgent(tool_registry=tool_registry)
    if safe_mode:
        agent.set_confirm_callback(_build_confirm_callback())

    last_result = ""

    while True:
        try:
            user_input = input("\n请输入数据分析需求 > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见！")
            break

        if not user_input:
            continue

        if user_input.lower() in ("exit", "quit"):
            print("再见！")
            break

        if user_input.lower() == "tables":
            print("\n" + db.list_tables())
            continue

        if user_input.lower() == "csv":
            if last_result:
                print("\n" + export_csv(last_result))
            else:
                print("没有可导出的查询结果，请先执行分析。")
            continue

        print("\n分析中...", end="", flush=True)
        try:
            result = agent.run(user_input)
        except StopIteration:
            result = "分析已取消（用户跳过了 SQL 执行）。"
        print(f"\n{'─' * 50}")
        print(result)
        print("-" * 50)

        last_result = result


if __name__ == "__main__":
    main()
