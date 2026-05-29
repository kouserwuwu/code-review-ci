"""NL2SQL Agent 测试 fixtures。"""
import pytest
import tempfile
import sqlite3
from pathlib import Path


class FakeLLMClient:
    """模拟 LLM 响应，用于测试。"""

    def __init__(self, responses: list[str] | None = None):
        self.responses = responses or ["这是模拟回答。"]
        self.call_count = 0
        self.history: list[dict] = []

    def get_response(self, user_input: str) -> str:
        """返回预设的模拟回复。"""
        idx = min(self.call_count, len(self.responses) - 1)
        response = self.responses[idx]
        self.call_count += 1
        self.history.append({"role": "user", "content": user_input})
        self.history.append({"role": "assistant", "content": response})
        return response


@pytest.fixture
def sample_db():
    """创建一个示例 SQLite 数据库用于测试。"""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = Path(tmpdir) / "test_analytics.db"

        conn = sqlite3.connect(str(db_path))
        conn.execute("""
            CREATE TABLE orders (
                id INTEGER PRIMARY KEY,
                product_name TEXT,
                amount REAL,
                quantity INTEGER,
                region TEXT,
                order_date TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE products (
                id INTEGER PRIMARY KEY,
                name TEXT,
                category TEXT,
                unit_price REAL
            )
        """)

        # 插入样例数据
        test_orders = [
            ("Widget A", 100.0, 5, "华东", "2024-01-15"),
            ("Widget B", 200.0, 3, "华南", "2024-01-20"),
            ("Widget A", 150.0, 8, "华东", "2024-02-10"),
            ("Widget C", 300.0, 2, "华北", "2024-02-15"),
            ("Widget B", 250.0, 4, "华南", "2024-03-01"),
        ]
        conn.executemany(
            "INSERT INTO orders (product_name, amount, quantity, region, order_date) VALUES (?, ?, ?, ?, ?)",
            test_orders,
        )

        test_products = [
            ("Widget A", "电子产品", 20.0),
            ("Widget B", "电子产品", 66.67),
            ("Widget C", "家居", 150.0),
        ]
        conn.executemany(
            "INSERT INTO products (name, category, unit_price) VALUES (?, ?, ?)",
            test_products,
        )

        conn.commit()
        conn.close()

        yield db_path


@pytest.fixture
def temp_dir():
    """临时目录。"""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        yield Path(tmpdir)
