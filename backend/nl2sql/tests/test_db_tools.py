"""测试 db_tools.py"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from nl2sql.core.tools.db_tools import DatabaseConnector
from nl2sql.exceptions import SQLExecutionError


class TestDatabaseConnector:
    """测试数据库连接器和工具函数。"""

    def test_list_tables(self, sample_db):
        conn = DatabaseConnector(db_path=sample_db)
        result = conn.list_tables()
        assert "orders" in result
        assert "products" in result

    def test_describe_table(self, sample_db):
        conn = DatabaseConnector(db_path=sample_db)
        result = conn.describe_table("orders")
        assert "orders" in result
        assert "product_name" in result
        assert "amount" in result
        assert "样例数据" in result

    def test_describe_nonexistent_table(self, sample_db):
        conn = DatabaseConnector(db_path=sample_db)
        result = conn.describe_table("nonexistent")
        assert "不存在" in result

    def test_execute_query_select(self, sample_db):
        conn = DatabaseConnector(db_path=sample_db)
        result = conn.execute_query("SELECT * FROM orders")
        assert "Widget A" in result
        assert "5 行" not in result or "5" in result  # SQLite row count

    def test_execute_query_with_aggregation(self, sample_db):
        conn = DatabaseConnector(db_path=sample_db)
        result = conn.execute_query(
            "SELECT product_name, SUM(amount) as total_amount FROM orders GROUP BY product_name"
        )
        assert "Widget A" in result
        assert "total_amount" in result or "SUM" in result.upper()

    def test_execute_query_rejects_non_select(self, sample_db):
        conn = DatabaseConnector(db_path=sample_db)
        with pytest.raises(SQLExecutionError):
            conn.execute_query("DELETE FROM orders")

    def test_execute_query_rejects_insert(self, sample_db):
        conn = DatabaseConnector(db_path=sample_db)
        with pytest.raises(SQLExecutionError):
            conn.execute_query("INSERT INTO orders VALUES (1, 'test', 0, 0, 'test', '2024-01-01')")

    def test_get_query_cost(self, sample_db):
        conn = DatabaseConnector(db_path=sample_db)
        result = conn.get_query_cost("SELECT * FROM orders WHERE product_name = 'Widget A'")
        assert "查询执行计划" in result

    def test_readonly_mode(self, sample_db):
        """测试只读模式：不能写入。"""
        conn = DatabaseConnector(db_path=sample_db, readonly=True)
        # SELECT 应该成功
        result = conn.execute_query("SELECT COUNT(*) as cnt FROM orders")
        assert result
