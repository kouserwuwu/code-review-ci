"""NL2SQL 任务规划器。

核心思路：
1. 用户在自然语言中提到一个分析需求
2. LLM 将问题分解为多个可执行步骤（PlanStep）
3. 每个步骤指定调用哪个工具、传递什么参数
4. Planner 按依赖顺序执行步骤，步骤间数据通过 $step_N 引用来传递
"""

import json
import inspect
import re
from collections import deque
from dataclasses import dataclass, field
from openai import OpenAI

from nl2sql.config.settings import settings
from nl2sql.logging_config import get_logger

logger = get_logger("planner")

# 预编译正则：step_N_result 引用格式
_RE_STEP_REF = re.compile(r"^step[_\s]*(\d+)[_\s]*result$")


@dataclass
class PlanStep:
    """任务规划中的单个执行步骤。"""
    step_id: int
    description: str
    tool_name: str
    tool_args: dict
    depends_on: list[int] = field(default_factory=list)
    status: str = "pending"


@dataclass
class PlanResult:
    """规划执行结果。"""
    steps: list[PlanStep]
    results: dict[int, str]
    sql_queries: list[str]
    success: bool
    error_message: str = ""


class Planner:
    """
    任务规划器。

    使用 LLM 将用户的自然语言数据分析问题分解为有序的执行步骤。
    步骤执行遵循依赖拓扑顺序（Kahn 算法）。

    安全模式：当 confirm_callback 不为 None 时，所有 SQL 执行前会调用
    confirm_callback(sql, description) 请求确认。返回 True 才执行，False 则跳过。
    用于实现 CLI 交互式确认或 API 层的人类监督。
    """

    def __init__(
        self,
        tool_registry: dict[str, callable] | None = None,
        confirm_callback: callable | None = None,
    ):
        self.tools = tool_registry or {}
        self.client = OpenAI(base_url=settings.API_BASE_URL, api_key=settings.API_KEY)
        self.confirm_callback = confirm_callback  # (sql, description) -> bool

    # ── 公共接口 ──

    def decompose(
        self,
        user_question: str,
        available_tools: list[str] | None = None,
        schema_context: str = "",
    ) -> list[PlanStep]:
        """使用 LLM 将用户问题分解为执行计划。"""
        tools_desc = self._build_tools_description(available_tools)
        prompt = self._build_plan_prompt(user_question, tools_desc, schema_context)

        try:
            raw = self._call_llm_for_plan(prompt)
            steps = self._parse_plan_json(raw)
            logger.info("计划生成: %d 步", len(steps))
            return steps
        except json.JSONDecodeError as e:
            logger.warning("规划JSON解析失败: %s", e)
            return self._fallback_plan(user_question)
        except Exception as e:
            logger.error("规划生成失败: %s", e)
            return self._fallback_plan(user_question)

    def execute_plan(self, steps: list[PlanStep]) -> PlanResult:
        """
        按依赖顺序执行规划步骤。

        使用 Kahn 算法进行拓扑排序，确保依赖步骤先执行。
        检测循环依赖并提前报错。
        """
        results: dict[int, str] = {}
        sql_queries: list[str] = []
        executed: set[int] = set()

        # 拓扑排序 + 循环依赖检测
        try:
            sorted_steps = self._kahn_sort(steps)
        except ValueError as e:
            return PlanResult(
                steps=steps, results={}, sql_queries=[],
                success=False, error_message=str(e),
            )

        for step in sorted_steps:
            if not self._check_dependencies(step, executed, results):
                continue

            if step.tool_name not in self.tools:
                step.status = "failed"
                results[step.step_id] = f"工具 {step.tool_name} 不可用"
                continue

            self._execute_step(step, results, executed, sql_queries)

        success = all(s.status == "done" for s in steps)
        return PlanResult(
            steps=steps, results=results, sql_queries=sql_queries,
            success=success,
            error_message="" if success else "部分步骤执行失败",
        )

    # ── Plan 生成 ──

    def _build_plan_prompt(
        self,
        user_question: str,
        tools_desc: str,
        schema_context: str,
    ) -> str:
        """构建规划 prompt（分离为独立方法以控制长度）。"""
        if schema_context:
            return (
                "你是一个数据分析任务规划专家。根据数据库 Schema 生成 SQL 查询步骤。\n\n"
                f"【数据库真实 Schema — 基于此生成精确 SQL】\n{schema_context}\n\n"
                "说明：以下表名和字段名是真实的，请严格使用。不要在 SQL 中编造表名或字段名。\n\n"
                f"【可用工具】\n{tools_desc}\n\n"
                f"【用户需求】\n{user_question}\n\n"
                "【规划要求】\n"
                "1. 不要包含 list_tables 或 describe_table 步骤（Schema 已知）\n"
                "2. 直接生成 execute_query，SQL 必须使用真实表名和字段名\n"
                "3. 复杂分析拆分为多个独立查询步骤\n"
                "4. 每个步骤指定: tool_name, args(JSON), depends_on(空数组表示无依赖)\n"
                f"5. 步骤数量不超过 {settings.MAX_PLAN_STEPS} 步\n"
                "6. 聚合查询使用 GROUP BY 和聚合函数\n"
                '7. 引用前步结果用 $step_N 格式，如 "query_result": "$step_1"\n'
                "8. 跨表关联直接在当前 SQL 中写 JOIN，不要拆分\n\n"
                "请输出 JSON（只输出 JSON）:\n"
                '{"steps":[{"step_id":1,"description":"...","tool_name":"execute_query",'
                '"tool_args":{"sql":"SELECT ..."},"depends_on":[]}]}'
            )
        else:
            return (
                "你是一个数据分析任务规划专家。拆分用户需求为执行计划。\n\n"
                f"【可用工具】\n{tools_desc}\n\n"
                f"【用户需求】\n{user_question}\n\n"
                "【规划要求】\n"
                "1. 先探索（list_tables→describe_table），再查询（execute_query），最后可视化\n"
                "2. 复杂分析拆分为多个独立查询步骤\n"
                "3. 步骤间通过 $step_N 引用前面步骤的结果\n"
                "4. 每个步骤指定: tool_name, args(JSON), depends_on\n"
                f"5. 步骤数量不超过 {settings.MAX_PLAN_STEPS} 步\n"
                "6. 聚合查询使用 GROUP BY 和聚合函数\n\n"
                "请输出 JSON（只输出 JSON）:\n"
                '{"steps":[{"step_id":1,"description":"列出表","tool_name":"list_tables",'
                '"tool_args":{},"depends_on":[]}]}'
            )

    def _call_llm_for_plan(self, prompt: str) -> str:
        """调用 LLM 生成计划，返回原始文本。"""
        response = self.client.chat.completions.create(
            model=settings.MODEL_NAME,
            messages=[
                {"role": "system", "content": "你是一个专业的数据分析任务规划器，只输出 JSON。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
        )
        return response.choices[0].message.content.strip()

    def _parse_plan_json(self, raw: str) -> list[PlanStep]:
        """解析 LLM 返回的 JSON 为 PlanStep 列表。"""
        if "```json" in raw:
            raw = raw.split("```json")[1].split("```")[0].strip()
        elif "```" in raw:
            raw = raw.split("```")[1].split("```")[0].strip()

        plan_data = json.loads(raw)
        steps = []
        for s in plan_data.get("steps", []):
            steps.append(PlanStep(
                step_id=s.get("step_id", 0),
                description=s.get("description", ""),
                tool_name=s.get("tool_name", ""),
                tool_args=s.get("tool_args", {}),
                depends_on=s.get("depends_on", []),
            ))
        return steps

    # ── 步骤执行 ──

    def _check_dependencies(
        self, step: PlanStep, executed: set[int], results: dict[int, str],
    ) -> bool:
        """检查步骤依赖是否满足。不满足则标记失败。"""
        deps_ok = all(dep in executed for dep in step.depends_on)
        if not deps_ok:
            missing = [d for d in step.depends_on if d not in executed]
            logger.warning("Step %d 依赖未满足: %s", step.step_id, missing)
            step.status = "failed"
            results[step.step_id] = f"依赖未满足: {missing}"
            return False
        return True

    def _execute_step(
        self,
        step: PlanStep,
        results: dict[int, str],
        executed: set[int],
        sql_queries: list[str],
    ) -> None:
        """执行单个步骤，处理成功/失败/SQL修复。"""
        step.status = "running"
        logger.info("执行 Step %d: %s(%s)", step.step_id, step.tool_name, step.tool_args)

        try:
            resolved_args = self._resolve_args(step.tool_args, results)
            tool_func = self.tools[step.tool_name]

            # 容错：检查工具函数签名，过滤多余参数
            try:
                sig = inspect.signature(tool_func)
                valid_params = set(sig.parameters.keys())
                resolved_args = {k: v for k, v in resolved_args.items() if k in valid_params}
            except (ValueError, TypeError):
                pass

            # ── 安全模式：SQL 执行前请求人类确认 ──
            if step.tool_name == "execute_query" and self.confirm_callback is not None:
                sql_to_run = resolved_args.get("sql", "")
                approved = self.confirm_callback(sql_to_run, step.description)
                if not approved:
                    step.status = "skipped"
                    results[step.step_id] = f"SQL 执行已被用户拒绝: {sql_to_run[:100]}..."
                    logger.info("Step %d: SQL 执行被用户拒绝", step.step_id)
                    return

            result = tool_func(**resolved_args)

            results[step.step_id] = str(result)
            step.status = "done"
            executed.add(step.step_id)

            if step.tool_name == "execute_query":
                sql_queries.append(resolved_args.get("sql", ""))

            logger.info("Step %d 完成: %s", step.step_id, str(result)[:100])

        except Exception as e:
            logger.error("Step %d 执行失败: %s", step.step_id, e)
            step.status = "failed"
            results[step.step_id] = f"执行失败: {e}"

            if step.tool_name == "execute_query":
                fix_result = self._try_fix_sql(step, e, results)
                if fix_result:
                    fix_text, fix_sql = fix_result
                    results[step.step_id] = fix_text
                    step.status = "done"
                    executed.add(step.step_id)
                    sql_queries.append(fix_sql)

    # ── 拓扑排序 ──

    def _kahn_sort(self, steps: list[PlanStep]) -> list[PlanStep]:
        """使用 Kahn 算法进行拓扑排序，O(V+E)。检测循环依赖。"""
        step_map = {s.step_id: s for s in steps}
        in_degree: dict[int, int] = {s.step_id: 0 for s in steps}
        # 邻接表：step_id -> 依赖它的步骤列表
        reverse_deps: dict[int, list[int]] = {s.step_id: [] for s in steps}

        for s in steps:
            for dep_id in s.depends_on:
                if dep_id in in_degree:
                    in_degree[s.step_id] += 1
                    reverse_deps[dep_id].append(s.step_id)

        # 入度为 0 的节点入队（使用 deque 实现 O(1) popleft）
        queue: deque[PlanStep] = deque(
            s for s in steps if in_degree[s.step_id] == 0
        )
        sorted_steps: list[PlanStep] = []

        while queue:
            node = queue.popleft()
            sorted_steps.append(node)
            # 通过邻接表直接获取依赖此节点的步骤
            for dep_id in reverse_deps.get(node.step_id, []):
                in_degree[dep_id] -= 1
                if in_degree[dep_id] == 0:
                    queue.append(step_map[dep_id])

        if len(sorted_steps) != len(steps):
            remaining = [s.step_id for s in steps
                         if in_degree[s.step_id] > 0]
            raise ValueError(
                f"检测到循环依赖，涉及步骤: {remaining}"
            )

        return sorted_steps

    # ── 参数解析 ──

    def _resolve_args(self, args: dict, results: dict[int, str]) -> dict:
        """
        解析参数中的引用模式为实际执行结果。

        支持格式:
        - $step_N → step N 的结果
        - step_N_result / stepN_result → step N 的结果
        """
        resolved = {}
        for key, value in args.items():
            if not isinstance(value, str):
                resolved[key] = value
                continue

            # 格式 1: $step_N
            if value.startswith("$step_"):
                try:
                    step_id = int(value.replace("$step_", ""))
                    if step_id in results:
                        resolved[key] = results[step_id]
                    else:
                        raise ValueError(
                            f"参数 {key} 引用 $step_{step_id}，但该步骤尚未执行或不存在"
                        )
                except ValueError as e:
                    raise ValueError(f"参数解析失败: {e}") from e
                continue

            # 格式 2: step_N_result
            match = _RE_STEP_REF.match(value.lower())
            if match:
                step_id = int(match.group(1))
                if step_id in results:
                    resolved[key] = results[step_id]
                else:
                    raise ValueError(
                        f"参数 {key} 引用 step_{step_id}_result，但该步骤尚未执行或不存在"
                    )
                continue

            resolved[key] = value

        return resolved

    # ── SQL 修复 ──

    def _try_fix_sql(
        self,
        step: PlanStep,
        error: Exception | str,
        results: dict[int, str],
    ) -> tuple[str, str] | None:
        """尝试修复执行失败的 SQL。返回 (结果文本, 修复后的SQL) 或 None。"""
        if "execute_query" not in self.tools:
            return None

        error_msg = str(error)
        sql = step.tool_args.get("sql", "")
        schema_parts = []
        for dep_id in step.depends_on:
            if dep_id in results:
                schema_parts.append(results[dep_id])
        schema_context = "\n".join(schema_parts)

        prompt = (
            f"以下 SQL 执行失败:\n{sql}\n\n"
            f"错误: {error_msg}\n\n"
            f"表信息:\n{schema_context}\n\n"
            f"请直接输出修复后的 SELECT 语句，不要有其他内容:"
        )

        try:
            response = self.client.chat.completions.create(
                model=settings.MODEL_NAME,
                messages=[
                    {"role": "system", "content": "你是一个 SQL 修复专家，只输出修复后的 SQL。"},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.05,
            )
            fixed_sql = response.choices[0].message.content.strip()
            if fixed_sql.upper().startswith("SELECT"):
                logger.info("自动修复 SQL: %s", fixed_sql[:100])
                result = self.tools["execute_query"](sql=fixed_sql)
                return (result, fixed_sql)
        except Exception:
            logger.warning("SQL 修复失败", exc_info=True)

        return None

    # ── 辅助方法 ──

    def _build_tools_description(self, available_tools: list[str] | None = None) -> str:
        """构建工具描述文本。"""
        tools = available_tools or list(self.tools.keys())
        descriptions = {
            "list_tables": "列出数据库中所有表名 — 参数: 无",
            "describe_table": "查看表结构（DDL、字段、样例数据） — 参数: table_name (字符串)",
            "execute_query": "执行只读 SELECT 查询 — 参数: sql (字符串)",
            "get_query_cost": "分析 SQL 查询性能 — 参数: sql (字符串)",
            "generate_sql": "让 LLM 生成 SQL — 参数: question, schema_info (两个字符串)",
            "visualize_data": "可视化 — 参数: query_result, chart_type(bar/line/pie/auto), title",
            "export_csv": "导出 CSV — 参数: query_result, filename (可选)",
        }
        return "\n".join(
            f"- {t}: {descriptions.get(t, f'工具: {t}')}" for t in tools
        )

    def _fallback_plan(self, user_question: str) -> list[PlanStep]:
        """LLM 规划失败时的降级方案。"""
        return [PlanStep(
            step_id=1,
            description="直接回答用户问题（无需数据库查询）",
            tool_name="answer",
            tool_args={"question": user_question},
            depends_on=[],
        )]
