"""数据可视化工具：将查询结果转为图表。

注意：matplotlib 在无 GUI 环境需要使用 'Agg' 后端。
"""

import os
import io
import base64
from pathlib import Path

# 必须在 import matplotlib.pyplot 之前设置
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.dates as mdates

from nl2sql.config.settings import settings
from nl2sql.logging_config import get_logger

logger = get_logger("viz_tools")

# 中文字体配置（Windows 使用 SimHei，Linux 使用指定字体）
_FONT_NAMES = ["SimHei", "Microsoft YaHei", "WenQuanYi Micro Hei", "Noto Sans CJK SC", "DejaVu Sans"]
for _font in _FONT_NAMES:
    try:
        matplotlib.font_manager.findfont(_font, fallback_to_default=False)
        plt.rcParams["font.sans-serif"] = [_font]
        break
    except Exception:
        continue
plt.rcParams["axes.unicode_minus"] = False  # 解决负号显示问题


def _parse_rows_to_data(result_text: str) -> dict | None:
    """从 execute_query 的输出文本中解析结构化数据。

    返回 {"columns": [...], "rows": [...]} 或 None。
    """
    try:
        lines = result_text.strip().split("\n")
        columns = []
        rows = []

        in_fields = False
        in_data = False

        for line in lines:
            line = line.strip()
            if line.startswith("字段: "):
                columns = [c.strip() for c in line[4:].split(",")]
                in_fields = True
                continue
            if in_fields and line.startswith("["):
                # 样例数据行: [1] {'col1': val1, 'col2': val2}
                import ast
                try:
                    # 提取 {} 部分
                    dict_str = line[line.index("{"): line.rindex("}") + 1]
                    row = ast.literal_eval(dict_str)
                    rows.append(row)
                    in_data = True
                except (ValueError, SyntaxError):
                    continue

        if columns and rows:
            return {"columns": columns, "rows": rows}
        return None
    except Exception as e:
        logger.warning("解析查询结果失败: %s", e)
        return None


def _create_bar_chart(data: dict, title: str) -> str:
    """创建柱状图并返回 base64 编码。"""
    columns = data["columns"]
    rows = data["rows"]

    if len(columns) < 2:
        return "柱状图需要至少2列（X轴标签 + 数值）"

    x_col = columns[0]
    y_col = columns[1]

    labels = [str(row.get(x_col, "")) for row in rows]
    values = [float(row.get(y_col, 0)) for row in rows]

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.bar(labels, values, color="steelblue", edgecolor="white")
    ax.set_xlabel(x_col)
    ax.set_ylabel(y_col)
    ax.set_title(title)
    ax.tick_params(axis="x", rotation=45)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100, bbox_inches="tight")
    buf.seek(0)
    img_base64 = base64.b64encode(buf.read()).decode("utf-8")
    plt.close(fig)

    result = f"![{title}](data:image/png;base64,{img_base64})"
    return result


def _create_line_chart(data: dict, title: str) -> str:
    """创建折线图。"""
    columns = data["columns"]
    rows = data["rows"]

    if len(columns) < 2:
        return "折线图需要至少2列（X轴 + 数值）"

    x_col = columns[0]
    y_col = columns[1]

    labels = [str(row.get(x_col, "")) for row in rows]
    values = [float(row.get(y_col, 0)) for row in rows]

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(labels, values, marker="o", color="steelblue", linewidth=2)
    ax.set_xlabel(x_col)
    ax.set_ylabel(y_col)
    ax.set_title(title)
    ax.tick_params(axis="x", rotation=45)
    ax.grid(True, alpha=0.3)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100, bbox_inches="tight")
    buf.seek(0)
    img_base64 = base64.b64encode(buf.read()).decode("utf-8")
    plt.close(fig)

    result = f"![{title}](data:image/png;base64,{img_base64})"
    return result


def _create_pie_chart(data: dict, title: str) -> str:
    """创建饼图。"""
    columns = data["columns"]
    rows = data["rows"]

    if len(columns) < 2:
        return "饼图需要至少2列（标签 + 数值）"

    x_col = columns[0]
    y_col = columns[1]

    labels = [str(row.get(x_col, "")) for row in rows]
    values = [float(row.get(y_col, 0)) for row in rows]

    fig, ax = plt.subplots(figsize=(8, 8))
    ax.pie(values, labels=labels, autopct="%1.1f%%", startangle=90,
           colors=plt.cm.Set3.colors)
    ax.set_title(title)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100, bbox_inches="tight")
    buf.seek(0)
    img_base64 = base64.b64encode(buf.read()).decode("utf-8")
    plt.close(fig)

    result = f"![{title}](data:image/png;base64,{img_base64})"
    return result


def visualize_data(
    query_result: str,
    chart_type: str = "auto",
    title: str = "数据分析图表",
) -> str:
    """
    将 SQL 查询结果可视化为图表。

    Args:
        query_result: execute_query 返回的格式化文本。
        chart_type: 图表类型 - "bar" | "line" | "pie" | "auto"。
        title: 图表标题。

    Returns:
        图表的 markdown 图片标记（base64内嵌）或错误信息。
    """
    data = _parse_rows_to_data(query_result)
    if data is None:
        return "无法解析查询结果，可视化失败"

    rows = data["rows"]
    columns = data["columns"]

    if len(rows) == 0:
        return "查询结果为空，无法生成图表"

    if len(columns) < 2:
        return f"仅 {len(columns)} 列数据，无法确定 X/Y 轴"

    # 自动选择图表类型
    if chart_type == "auto":
        if len(rows) <= 5:
            chart_type = "pie"
        elif _looks_like_timeseries(labels := [
            str(row.get(columns[0], "")) for row in rows
        ]):
            chart_type = "line"
        else:
            chart_type = "bar"

    try:
        if chart_type == "bar":
            return _create_bar_chart(data, title)
        elif chart_type == "line":
            return _create_line_chart(data, title)
        elif chart_type == "pie":
            return _create_pie_chart(data, title)
        else:
            return f"不支持的图表类型: {chart_type}，支持: bar, line, pie, auto"
    except Exception as e:
        logger.error("生成图表失败: %s", e)
        return f"图表生成失败: {e}"


def _looks_like_timeseries(labels: list[str]) -> bool:
    """试探判断标签是否像时间序列（含日期/年份模式）。"""
    import re
    date_patterns = [
        r"\d{4}-\d{2}-\d{2}",   # 2024-01-15
        r"\d{4}/\d{2}",         # 2024/01
        r"\d{4}年",             # 2024年
        r"\d{2}:\d{2}",         # 14:30
    ]
    match_count = 0
    for label in labels:
        for pat in date_patterns:
            if re.search(pat, label):
                match_count += 1
                break
    return match_count >= len(labels) * 0.5  # 超过半数认为是时间序列


def export_csv(query_result: str, filename: str | None = None) -> str:
    """将查询结果导出为 CSV 文件。

    Args:
        query_result: execute_query 返回的格式化文本。
        filename: 输出文件名（不含路径），默认使用时间戳。

    Returns:
        导出文件路径或错误信息。
    """
    import csv
    import datetime

    data = _parse_rows_to_data(query_result)
    if data is None:
        return "无法解析查询结果，导出失败"

    if filename is None:
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"query_result_{timestamp}.csv"

    export_dir = settings.DATA_DIR / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    filepath = export_dir / filename

    try:
        with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=data["columns"])
            writer.writeheader()
            writer.writerows(data["rows"])
        return f"查询结果已导出到: {filepath} (共 {len(data['rows'])} 行)"
    except Exception as e:
        return f"导出失败: {e}"
