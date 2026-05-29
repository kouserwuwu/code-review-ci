"""NL2SQL Agent — 结合 Planner + ReAct 循环的数据分析 Agent。

与 chatbot_v1 Agent 不同：
- chatbot_v1 使用纯 ReAct 循环（Thought → Action → Observation → Answer）
- NL2SQL Agent 先 Planner 生成计划，再按计划执行，必要时回退到 ReAct
"""

import re
import ast
from pathlib import Path
from openai import OpenAI

from nl2sql.config.settings import settings
from nl2sql.core.planner import Planner, PlanStep, PlanResult
from nl2sql.exceptions import ToolExecutionError, PlanExecutionError
from nl2sql.logging_config import get_logger

logger = get_logger("agent")


def _load_system_prompt(path: Path | None = None) -> str:
    path = path or settings.SYSTEM_PROMPT_PATH
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    return "你是一个智能数据分析助手，帮助用户通过自然语言查询和分析数据库。"


class NL2SQLAgent:
    """
    NL2SQL 智能数据分析 Agent。

    执行模式：
    1. **Plan 模式**（优先）：LLM 分解为多步计划 → Planner 按依赖执行
    2. **ReAct 模式**（降级）：当计划失败时，使用 Thought → Action → Observation 循环

    用法:
        agent = NL2SQLAgent(tool_registry=get_registry())
        result = agent.run("上个月的营收是多少？")
    """

    def __init__(
        self,
        tool_registry: dict[str, callable] | None = None,
        max_iterations: int | None = None,
    ):
        self.tools = tool_registry or {}
        self.max_iterations = max_iterations or settings.MAX_ITERATIONS
        self.client = OpenAI(base_url=settings.API_BASE_URL, api_key=settings.API_KEY)
        self.system_prompt = _load_system_prompt()
        self.conversation_history: list[dict] = []
        self._confirm_callback: callable | None = None

    def set_confirm_callback(self, callback: callable) -> None:
        """设置 SQL 确认回调（安全模式）。回调签名: (sql, description) -> bool。"""
        self._confirm_callback = callback

    def run(self, user_input: str) -> str:
        """
        执行数据分析任务（两阶段执行）。

        Phase 1: 强制探索 — list_tables + describe_table 获取真实 Schema
        Phase 2: 规划+执行 — 基于真实 Schema 让 LLM 生成计划并执行

        如果 Plan 模式失败或无可用工具，回退到 ReAct 模式。

        Args:
            user_input: 用户自然语言分析需求。

        Returns:
            AI 回答（可能包含图表、表格、数据洞察）。
        """
        logger.info("Agent 接收任务: %s", user_input[:100])

        # Phase 1: 强制探索，获取真实数据库 Schema
        schema_context = self._discover_schema()

        # Phase 2: 基于真实 Schema 规划并执行（传入确认回调实现人类监督）
        planner = Planner(tool_registry=self.tools, confirm_callback=self._confirm_callback)
        steps = planner.decompose(
            user_question=user_input,
            available_tools=list(self.tools.keys()),
            schema_context=schema_context,
        )

        actionable_steps = [s for s in steps if s.tool_name
                            not in ("answer", "list_tables", "describe_table")]
        answer_steps = [s for s in steps if s.tool_name == "answer"]

        if actionable_steps:
            logger.info("使用 Plan 模式执行 %d 步", len(actionable_steps))
            plan_result = planner.execute_plan(actionable_steps)

            context = self._build_result_context(plan_result)
            final_answer = self._generate_final_answer(
                user_input, context, plan_result.success
            )
            return final_answer

        if answer_steps:
            # 直接回答（无需工具时带上 schema 上下文）
            return self._generate_answer(user_input, schema_context)

        # Plan 没有可用步骤，尝试 ReAct 降级
        logger.info("计划为空，使用 ReAct 模式")
        return self._react_loop(user_input)

    def _discover_schema(self) -> str:
        """强制探索数据库，获取真实表名和结构，返回 Schema 描述文本。"""
        schema_parts = []
        try:
            if "list_tables" in self.tools:
                tables_text = self.tools["list_tables"]()
                schema_parts.append(tables_text)
                logger.info("Schema 探索: 获取表列表成功")

            if "describe_table" in self.tools:
                # 从 list_tables 输出中提取表名
                tables_output = schema_parts[0] if schema_parts else ""
                table_names = self._parse_table_names(tables_output)
                for tname in table_names[:8]:  # 最多探索8张表，避免上下文过长
                    try:
                        desc = self.tools["describe_table"](table_name=tname)
                        # 截断每张表的描述
                        if len(desc) > 600:
                            desc = desc[:600] + "..."
                        schema_parts.append(desc)
                    except Exception as e:
                        logger.warning("探索表 %s 失败: %s", tname, e)
        except Exception as e:
            logger.warning("Schema 探索失败: %s", e)

        return "\n\n".join(schema_parts)

    @staticmethod
    def _parse_table_names(tables_output: str) -> list[str]:
        """从 list_tables 的输出中提取表名列表。"""
        names = []
        for line in tables_output.split("\n"):
            line = line.strip()
            # 匹配 "  - tablename" 或 "- tablename"
            if line.startswith("- "):
                name = line[2:].strip()
                # 排除描述性文本
                if name and not name.startswith("数据库") and not name.startswith("目前"):
                    names.append(name)
        return names

    def _build_result_context(self, plan_result: PlanResult) -> str:
        """将执行结果构建为 LLM 可理解的上下文。"""
        lines = ["## 执行计划及结果\n"]
        for step in plan_result.steps:
            status_icon = "✅" if step.status == "done" else "❌"
            lines.append(f"- {status_icon} **Step {step.step_id}**: {step.description}")
            if step.step_id in plan_result.results:
                result_text = plan_result.results[step.step_id]
                # 限制每步结果长度
                if len(result_text) > 500:
                    result_text = result_text[:500] + "..."
                lines.append(f"  - 结果: {result_text}")
        return "\n".join(lines)

    def _generate_final_answer(
        self,
        user_question: str,
        context: str,
        success: bool,
    ) -> str:
        """让 LLM 基于执行结果生成最终分析回答。"""
        prompt = f"""你是一个数据分析专家。请根据以下执行结果回答用户的问题。

【用户问题】
{user_question}

【执行结果】
{context}

【要求】
1. 用自然语言解释数据分析的结论
2. 如果结果包含数据，用清晰的格式呈现（表格或要点）
3. 如果没有结果或执行失败，诚实告知并建议改进方案
4. 给出有价值的业务洞察
5. 回答要简洁、专业"""

        try:
            response = self.client.chat.completions.create(
                model=settings.MODEL_NAME,
                messages=[
                    {"role": "system", "content": "你是一个专业的数据分析助手。"},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error("生成最终回答失败: %s", e)
            return f"分析执行完成，但生成总结时出错: {e}\n\n{context}"

    def _react_loop(self, user_input: str) -> str:
        """ReAct 降级循环：Thought → Action → Observation → Answer。"""
        current_input = user_input
        history = self.conversation_history.copy()
        history.append({"role": "user", "content": user_input})  # 只添加一次

        for i in range(self.max_iterations):
            logger.debug("ReAct iteration %d/%d", i + 1, self.max_iterations)

            messages = [
                {"role": "system", "content": self.system_prompt},
            ]
            messages.extend(history)
            # 最后一轮用 current_input（工具结果），不是原始 user_input
            if i == 0:
                pass  # history 已包含 user_input
            else:
                messages.append({"role": "user", "content": current_input})

            response = self.client.chat.completions.create(
                model=settings.MODEL_NAME,
                messages=messages,
                temperature=settings.TEMPERATURE,
            )
            ai_text = response.choices[0].message.content.strip()

            # 解析 Action
            match = re.search(r"Action:\s*(\w+)\((.*?)\)", ai_text, re.DOTALL)

            if not match:
                return ai_text

            tool_name = match.group(1).strip()
            args_str = match.group(2).strip()

            if tool_name not in self.tools:
                observation = f"工具 {tool_name} 不存在，可用工具: {list(self.tools.keys())}"
                current_input = f"错误：{observation}\n请重试。"
                continue

            try:
                observation = self._execute_tool(tool_name, args_str)
            except ToolExecutionError as e:
                observation = str(e)

            history.append({"role": "assistant", "content": ai_text})

            current_input = f"【工具执行结果】\n{observation}\n\n请基于以上结果给出最终回答。"

        return f"超过最大迭代次数 ({self.max_iterations})，请简化您的问题重试。"

    def _execute_tool(self, tool_name: str, args_str: str) -> str:
        """解析并执行工具调用。"""
        tool_func = self.tools[tool_name]

        if not args_str:
            try:
                return tool_func()
            except Exception as e:
                raise ToolExecutionError(f"工具 {tool_name} 执行失败: {e}") from e

        try:
            parsed = ast.literal_eval(f"({args_str})")
        except (SyntaxError, ValueError):
            parsed = (args_str,)

        try:
            if isinstance(parsed, tuple):
                return tool_func(*parsed)
            else:
                return tool_func(parsed)
        except Exception as e:
            raise ToolExecutionError(f"工具 {tool_name} 执行失败: {e}") from e

    def _generate_answer(self, user_input: str, schema_context: str = "") -> str:
        """直接使用 LLM 回答（无需工具的场景）。"""
        prompt = user_input
        if schema_context:
            prompt = f"【数据库 Schema】\n{schema_context}\n\n【用户问题】\n{user_input}"
        try:
            response = self.client.chat.completions.create(
                model=settings.MODEL_NAME,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": prompt},
                ],
                temperature=settings.TEMPERATURE,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            return f"生成回答失败: {e}"
