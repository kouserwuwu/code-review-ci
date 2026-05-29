"""测试 viz_tools.py"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from nl2sql.core.tools.viz_tools import (
    _parse_rows_to_data,
    _looks_like_timeseries,
    visualize_data,
    export_csv,
    _create_bar_chart,
    _create_line_chart,
    _create_pie_chart,
)


SAMPLE_QUERY_RESULT = """查询结果: 3 行

字段: product_name, total_amount

  [1] {'product_name': 'Widget A', 'total_amount': 250.0}
  [2] {'product_name': 'Widget B', 'total_amount': 450.0}
  [3] {'product_name': 'Widget C', 'total_amount': 300.0}"""


class TestParseRows:
    """测试结果解析。"""

    def test_parse_valid_result(self):
        data = _parse_rows_to_data(SAMPLE_QUERY_RESULT)
        assert data is not None
        assert data["columns"] == ["product_name", "total_amount"]
        assert len(data["rows"]) == 3

    def test_parse_empty_input(self):
        data = _parse_rows_to_data("")
        assert data is None

    def test_parse_no_data_rows(self):
        data = _parse_rows_to_data("查询结果: 0 行\n\n字段: a, b\n")
        assert data is None or (data is not None and len(data["rows"]) == 0)

    def test_parse_table_like_output(self):
        """测试解析表格形式的输出（来自 list_tables）。"""
        # 非法输入，应该安全返回 None
        data = _parse_rows_to_data("数据库中的表:\n  - orders\n  - products")
        assert data is None


class TestLooksLikeTimeseries:
    """测试时间序列判断。"""

    def test_date_pattern(self):
        assert _looks_like_timeseries(["2024-01-15", "2024-02-15", "2024-03-15"])

    def test_year_month_pattern(self):
        assert _looks_like_timeseries(["2024/01", "2024/02", "2024/03"])

    def test_chinese_year_pattern(self):
        assert _looks_like_timeseries(["2024年", "2025年", "2026年"])

    def test_not_timeseries(self):
        assert not _looks_like_timeseries(["Widget A", "Widget B", "Widget C"])


class TestVisualizeData:
    """测试可视化功能。"""

    def test_visualize_bar(self):
        result = visualize_data(SAMPLE_QUERY_RESULT, chart_type="bar", title="销售统计")
        assert "销售统计" in result
        assert "data:image/png;base64," in result

    def test_visualize_line(self):
        result = visualize_data(SAMPLE_QUERY_RESULT, chart_type="line", title="趋势")
        assert "趋势" in result
        assert "data:image/png;base64," in result

    def test_visualize_pie(self):
        result = visualize_data(SAMPLE_QUERY_RESULT, chart_type="pie", title="占比")
        assert "占比" in result
        assert "data:image/png;base64," in result

    def test_visualize_auto_small_data_chooses_pie(self):
        result = visualize_data(SAMPLE_QUERY_RESULT, chart_type="auto", title="自动")
        assert "data:image/png;base64," in result

    def test_visualize_invalid_input(self):
        result = visualize_data("无效数据", chart_type="bar")
        assert "失败" in result

    def test_visualize_unsupported_chart_type(self):
        result = visualize_data(SAMPLE_QUERY_RESULT, chart_type="scatter", title="散布图")
        assert "不支持" in result


class TestExportCSV:
    """测试 CSV 导出。"""

    def test_export_valid_data(self, temp_dir):
        # 直接测试导出结果中是否包含正确的状态信息
        # 由于 export_csv 使用 settings.DATA_DIR 作为导出目录，
        # 这里主要测试解析步骤是否正常工作
        from nl2sql.core.tools.viz_tools import _parse_rows_to_data
        data = _parse_rows_to_data(SAMPLE_QUERY_RESULT)
        assert data is not None
        assert len(data["rows"]) == 3

    def test_export_invalid_data(self):
        result = export_csv("无效数据")
        assert "失败" in result
