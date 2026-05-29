"""测试 planner.py"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from nl2sql.core.planner import Planner, PlanStep, PlanResult
from unittest.mock import MagicMock, patch


class TestPlanStep:
    """测试 PlanStep 数据类。"""

    def test_default_status_pending(self):
        step = PlanStep(step_id=1, description="测试", tool_name="test_tool", tool_args={})
        assert step.status == "pending"

    def test_depends_on_empty_by_default(self):
        step = PlanStep(step_id=1, description="测试", tool_name="test_tool", tool_args={})
        assert step.depends_on == []

    def test_with_dependencies(self):
        step = PlanStep(
            step_id=2, description="第二步",
            tool_name="test_tool", tool_args={"x": 1},
            depends_on=[1],
        )
        assert 1 in step.depends_on


class TestPlanner:
    """测试任务规划器。"""

    def make_planner(self):
        """创建一个带有模拟工具的 Planner。"""
        tools = {
            "list_tables": MagicMock(return_value="数据库中的表:\n  - orders\n  - products"),
            "describe_table": MagicMock(return_value="表: orders\nDDL: CREATE TABLE ..."),
            "execute_query": MagicMock(return_value="查询结果: 3 行\n[1] {'total': 250.0}"),
        }
        return Planner(tool_registry=tools)

    def test_topological_sort_simple(self):
        """测试简单依赖排序 (Kahn 算法)。"""
        planner = self.make_planner()
        steps = [
            PlanStep(step_id=1, description="step1", tool_name="list_tables", tool_args={}, depends_on=[]),
            PlanStep(step_id=2, description="step2", tool_name="describe_table", tool_args={"table_name": "orders"}, depends_on=[1]),
            PlanStep(step_id=3, description="step3", tool_name="execute_query", tool_args={"sql": "SELECT * FROM orders"}, depends_on=[2]),
        ]
        sorted_steps = planner._kahn_sort(steps)
        assert sorted_steps[0].step_id == 1  # 入度0，最先
        assert sorted_steps[2].step_id == 3  # 依赖2，最后

    def test_topological_sort_same_depth(self):
        """测试同深度步骤保持原顺序。"""
        planner = self.make_planner()
        steps = [
            PlanStep(step_id=1, description="a", tool_name="list_tables", tool_args={}, depends_on=[]),
            PlanStep(step_id=2, description="b", tool_name="describe_table", tool_args={"table_name": "orders"}, depends_on=[1]),
            PlanStep(step_id=3, description="c", tool_name="describe_table", tool_args={"table_name": "products"}, depends_on=[1]),
        ]
        sorted_steps = planner._kahn_sort(steps)
        assert sorted_steps[0].step_id == 1
        # step 2 和 3 入度相同，按入队顺序保留
        assert sorted_steps[1].step_id in (2, 3)
        assert sorted_steps[2].step_id in (2, 3)

    def test_kahn_detects_cycle(self):
        """测试 Kahn 算法检测循环依赖。"""
        planner = self.make_planner()
        steps = [
            PlanStep(step_id=1, description="a", tool_name="t1", tool_args={}, depends_on=[2]),
            PlanStep(step_id=2, description="b", tool_name="t2", tool_args={}, depends_on=[1]),
        ]
        with pytest.raises(ValueError, match="循环依赖"):
            planner._kahn_sort(steps)

    def test_execute_plan_success(self):
        """测试完整的执行计划。"""
        planner = self.make_planner()
        steps = [
            PlanStep(step_id=1, description="列出表", tool_name="list_tables", tool_args={}),
            PlanStep(step_id=2, description="查看 orders", tool_name="describe_table", tool_args={"table_name": "orders"}, depends_on=[1]),
        ]
        result = planner.execute_plan(steps)
        assert result.success is True
        assert 1 in result.results
        assert 2 in result.results
        assert "orders" in result.results[1]

    def test_execute_plan_with_failed_dependency(self):
        """测试依赖步骤失败时，后续步骤被跳过。"""
        tools = {
            "list_tables": MagicMock(side_effect=Exception("连接失败")),
            "describe_table": MagicMock(return_value="表结构"),
        }
        planner = Planner(tool_registry=tools)
        steps = [
            PlanStep(step_id=1, description="列出表", tool_name="list_tables", tool_args={}),
            PlanStep(step_id=2, description="查看结构", tool_name="describe_table", tool_args={"table_name": "orders"}, depends_on=[1]),
        ]
        result = planner.execute_plan(steps)
        assert result.success is False
        assert steps[0].status == "failed"
        # step 2 应该被跳过因为依赖未满足
        assert steps[1].status != "done"

    def test_execute_plan_unknown_tool(self):
        """测试执行未知工具。"""
        planner = self.make_planner()
        steps = [
            PlanStep(step_id=1, description="未知工具", tool_name="nonexistent_tool", tool_args={}),
        ]
        result = planner.execute_plan(steps)
        assert result.success is False
        assert steps[0].status == "failed"

    def test_resolve_args(self):
        """测试参数引用解析。"""
        planner = self.make_planner()
        args = {"sql": "$step_1", "extra": "fixed_value"}
        results = {1: "SELECT * FROM orders"}
        resolved = planner._resolve_args(args, results)
        assert resolved["sql"] == "SELECT * FROM orders"
        assert resolved["extra"] == "fixed_value"

    def test_resolve_step_n_result_format(self):
        """测试 step_N_result 格式的参数引用。"""
        planner = self.make_planner()
        args = {"query_result": "step_1_result"}
        results = {1: "查询结果: 5 行\n..."}
        resolved = planner._resolve_args(args, results)
        assert resolved["query_result"] == "查询结果: 5 行\n..."

    def test_build_tools_description(self):
        """测试工具描述构建。"""
        planner = self.make_planner()
        desc = planner._build_tools_description(["list_tables", "execute_query"])
        assert "list_tables" in desc
        assert "execute_query" in desc

    def test_decompose_with_mock_llm(self):
        """测试使用模拟 LLM 的任务分解。"""
        planner = self.make_planner()

        # Mock OpenAI client 的返回
        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock()
        ]
        mock_response.choices[0].message.content = '''{
          "steps": [
            {"step_id": 1, "description": "列出表", "tool_name": "list_tables", "tool_args": {}, "depends_on": []},
            {"step_id": 2, "description": "查看结构", "tool_name": "describe_table", "tool_args": {"table_name": "orders"}, "depends_on": [1]},
            {"step_id": 3, "description": "查询", "tool_name": "execute_query", "tool_args": {"sql": "SELECT * FROM orders"}, "depends_on": [2]}
          ]
        }'''

        with patch.object(planner.client.chat.completions, 'create', return_value=mock_response):
            steps = planner.decompose("查询订单数据")
            assert len(steps) == 3
            assert steps[0].tool_name == "list_tables"
            assert steps[1].tool_name == "describe_table"
            assert steps[2].tool_name == "execute_query"
            assert steps[1].depends_on == [1]
            assert steps[2].depends_on == [2]

    def test_fallback_plan(self):
        """测试降级方案。"""
        planner = self.make_planner()
        steps = planner._fallback_plan("今天天气怎么样")
        assert len(steps) == 1
        assert steps[0].tool_name == "answer"
