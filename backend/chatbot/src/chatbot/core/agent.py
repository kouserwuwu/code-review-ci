import re
import ast
from dataclasses import dataclass, field

from chatbot.config.settings import settings
from chatbot.core.llm_client import LLMClient
from chatbot.exceptions import ToolExecutionError
from chatbot.logging_config import get_logger


@dataclass
class AgentStep:
    """ReAct 循环中单步执行记录。"""
    iteration: int
    thought: str
    tool_name: str | None = None
    tool_args: str | None = None
    observation: str | None = None
    final_answer: str | None = None


@dataclass
class AgentResult:
    """Agent 执行结果。"""
    answer: str
    steps: list[AgentStep] = field(default_factory=list)
    iterations: int = 0


class Agent:
    """
    ReAct Agent，驱动 Thought → Action → Observation → Answer 循环。

    每个 Agent 实例持有独立的 LLMClient 和工具注册表，确保多用户隔离。

    用法:
        llm = LLMClient()
        agent = Agent(llm_client=llm, tool_registry=my_tools)
        result = agent.run("帮我算一下 2 的 10 次方")
    """

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        tool_registry: dict[str, callable] | None = None,
        max_iterations: int | None = None,
    ):
        self.llm_client = llm_client or LLMClient()
        self.tools = tool_registry or {}
        self.max_iterations = max_iterations or settings.MAX_ITERATIONS
        self.logger = get_logger("agent")

    def run(self, user_input: str) -> AgentResult:
        """
        执行完整的 ReAct 循环。

        Args:
            user_input: 用户输入文本。

        Returns:
            AgentResult，包含最终回答和所有执行步骤。
        """
        steps: list[AgentStep] = []
        current_input = user_input

        for i in range(self.max_iterations):
            self.logger.debug("ReAct iteration %d/%d", i + 1, self.max_iterations)

            response = self.llm_client.get_response(current_input)

            # 解析 Action 行
            match = re.search(r"Action:\s*(\w+)\((.*?)\)", response, re.DOTALL)

            if not match:
                step = AgentStep(
                    iteration=i,
                    thought=response,
                    final_answer=response,
                )
                steps.append(step)
                return AgentResult(answer=response, steps=steps, iterations=i + 1)

            tool_name = match.group(1).strip()
            args_str = match.group(2).strip()

            if tool_name not in self.tools:
                step = AgentStep(
                    iteration=i,
                    thought=response,
                    tool_name=tool_name,
                    tool_args=args_str,
                    observation=f"工具 {tool_name} 不存在",
                )
                steps.append(step)
                current_input = f"错误：工具 {tool_name} 不存在。请尝试使用可用工具或直接回答。"
                continue

            try:
                observation = self._execute_tool(tool_name, args_str)
            except ToolExecutionError as e:
                observation = str(e)

            self.logger.info("Tool %s(%s) -> %s", tool_name, args_str, observation[:100])

            step = AgentStep(
                iteration=i,
                thought=response,
                tool_name=tool_name,
                tool_args=args_str,
                observation=observation,
            )
            steps.append(step)

            current_input = f"【工具执行结果】：\n{observation}\n\n请基于以上结果给出最终回答。"

        return AgentResult(
            answer=f"(Agent 迭代上限已达，无法得出最终结论) {response}",
            steps=steps,
            iterations=self.max_iterations,
        )

    def _execute_tool(self, tool_name: str, args_str: str) -> str:
        """安全解析参数并执行工具函数。"""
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
