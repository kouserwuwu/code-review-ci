"""测试 sql_tools.py"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from nl2sql.core.tools.sql_tools import audit_sql, generate_sql_prompt, fix_sql


class TestAuditSQL:
    """测试 SQL 安全审计。"""

    def test_audit_passes_safe_select(self):
        result = audit_sql("SELECT * FROM orders")
        assert result["passed"] is True
        assert result["severity"] == "safe"

    def test_audit_passes_select_with_join(self):
        result = audit_sql(
            "SELECT o.*, p.category FROM orders o JOIN products p ON o.product_name = p.name"
        )
        assert result["passed"] is True

    def test_audit_rejects_drop(self):
        result = audit_sql("DROP TABLE orders")
        assert result["passed"] is False
        assert result["severity"] == "dangerous"

    def test_audit_rejects_delete(self):
        result = audit_sql("DELETE FROM orders WHERE id = 1")
        assert result["passed"] is False
        assert result["severity"] == "dangerous"

    def test_audit_rejects_insert(self):
        result = audit_sql("INSERT INTO orders VALUES (1, 'x', 1, 1, 'x', '2024-01-01')")
        assert result["passed"] is False

    def test_audit_rejects_update(self):
        result = audit_sql("UPDATE orders SET amount = 0")
        assert result["passed"] is False

    def test_audit_rejects_non_select_prefix(self):
        result = audit_sql("SHOW TABLES")
        assert result["passed"] is False

    def test_audit_rejects_multiple_statements(self):
        result = audit_sql("SELECT * FROM orders; DROP TABLE orders")
        assert result["passed"] is False

    def test_audit_handles_complex_cte(self):
        result = audit_sql(
            "WITH monthly AS (SELECT strftime('%Y-%m', order_date) as month, SUM(amount) as total "
            "FROM orders GROUP BY month) SELECT * FROM monthly ORDER BY month"
        )
        assert result["passed"] is True


class TestGenerateSQLPrompt:
    """测试 SQL 生成提示词构造。"""

    def test_generate_prompt_includes_question(self):
        prompt = generate_sql_prompt("各区域销售额", "orders 表包含 region, amount 字段", "SQLite")
        assert "各区域销售额" in prompt
        assert "region" in prompt
        assert "SQLite" in prompt

    def test_generate_prompt_includes_requirements(self):
        prompt = generate_sql_prompt("test", "schema", "SQLite")
        assert "SELECT" in prompt
        assert "LIMIT" in prompt
        assert "GROUP BY" in prompt


class TestFixSQL:
    """测试 SQL 修复提示词。"""

    def test_fix_sql_includes_error(self):
        prompt = fix_sql("SELECT * FROM nonexistent", "no such table: nonexistent")
        assert "nonexistent" in prompt
        assert "no such table" in prompt

    def test_fix_sql_includes_schema(self):
        prompt = fix_sql(
            "SELECT bad_field FROM orders",
            "no such column: bad_field",
            "orders 表字段: id, product_name, amount",
        )
        assert "product_name" in prompt
        assert "bad_field" in prompt
