"""测试 NL2SQL agent.py"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from unittest.mock import MagicMock, patch
from nl2sql.core.agent import NL2SQLAgent


class TestNL2SQLAgent:
    """测试 NL2SQL Agent。"""

    def make_agent(self, mock_tools=None):
        """创建带有模拟工具的 Agent。"""
        if mock_tools is None:
            mock_tools = {
                "list_tables": MagicMock(return_value="orders, products"),
                "describe_table": MagicMock(return_value="表: orders\n字段: id, amount"),
                "execute_query": MagicMock(return_value="查询结果: 3 行\n[1] {'total': 250.0}"),
            }
        return NL2SQLAgent(tool_registry=mock_tools)

    def test_agent_creation(self):
        agent = self.make_agent()
        assert agent.tools is not None
        assert "list_tables" in agent.tools

    def test_execute_tool_simple(self):
        agent = self.make_agent()
        result = agent._execute_tool("list_tables", "")
        assert "orders" in result

    def test_execute_tool_with_args(self):
        agent = self.make_agent()
        result = agent._execute_tool("describe_table", '"orders"')
        assert "orders" in result

    def test_execute_tool_unknown(self):
        agent = self.make_agent()
        with pytest.raises(Exception):
            agent._execute_tool("unknown_tool", "")

    def test_plan_mode_with_mock(self):
        """测试 Agent 使用 Plan 模式执行（mock LLM 响应）。"""
        agent = self.make_agent()

        # Mock decompose 返回的步骤
        mock_steps = [
            MagicMock(step_id=1, tool_name="list_tables", description="列表面",
                      tool_args={}, depends_on=[], status="pending"),
            MagicMock(step_id=2, tool_name="execute_query", description="查询",
                      tool_args={"sql": "SELECT * FROM orders"}, depends_on=[1], status="pending"),
        ]

        mock_plan_result = MagicMock()
        mock_plan_result.success = True
        mock_plan_result.steps = mock_steps
        mock_plan_result.results = {
            1: "orders, products",
            2: "查询结果: 3 行\n[1] {'total': 250.0}",
        }
        mock_plan_result.sql_queries = ["SELECT * FROM orders"]

        with patch("nl2sql.core.agent.Planner") as MockPlanner:
            mock_planner = MockPlanner.return_value
            mock_planner.decompose.return_value = mock_steps
            mock_planner.execute_plan.return_value = mock_plan_result

            # Mock LLM 的最终回答
            with patch.object(agent.client.chat.completions, "create") as mock_create:
                mock_response = MagicMock()
                mock_response.choices = [MagicMock()]
                mock_response.choices[0].message.content = "根据查询结果，总销售额为 250.0 元。"
                mock_create.return_value = mock_response

                result = agent.run("查询总销售额")
                assert "250.0" in result

    def test_react_mode_when_empty_plan(self):
        """测试当规划为空时使用 ReAct 降级。"""
        agent = self.make_agent()

        with patch("nl2sql.core.agent.Planner") as MockPlanner:
            mock_planner = MockPlanner.return_value
            # 返回空计划（仅 answer 步骤）
            from nl2sql.core.planner import PlanStep
            answer_step = PlanStep(
                step_id=1, description="回答",
                tool_name="answer", tool_args={"question": "hello"},
                depends_on=[],
            )
            mock_planner.decompose.return_value = [answer_step]

            with patch.object(agent.client.chat.completions, "create") as mock_create:
                mock_response = MagicMock()
                mock_response.choices = [MagicMock()]
                mock_response.choices[0].message.content = "你好！有什么可以帮助你的？"
                mock_create.return_value = mock_response

                result = agent.run("你好")
                assert "你好" in result

    def test_build_result_context(self):
        """测试构建结果上下文。"""
        from nl2sql.core.planner import PlanResult, PlanStep

        agent = self.make_agent()
        steps = [
            PlanStep(step_id=1, description="列出表", tool_name="list_tables", tool_args={}),
        ]
        steps[0].status = "done"
        plan_result = PlanResult(
            steps=steps,
            results={1: "orders, products"},
            sql_queries=[],
            success=True,
        )
        context = agent._build_result_context(plan_result)
        assert "Step 1" in context
        assert "orders" in context

    def test_discover_schema(self):
        """测试 Phase 1 Schema 探索。"""
        agent = self.make_agent()
        schema = agent._discover_schema()
        assert "orders" in schema or "products" in schema

    def test_parse_table_names(self):
        """测试从 list_tables 输出中提取表名。"""
        output = "数据库中的表:\n  - orders\n  - products\n  - employees"
        names = NL2SQLAgent._parse_table_names(output)
        assert "orders" in names
        assert "products" in names
        assert "employees" in names
