"""Implémentation de LLMPort via Claude (langchain-anthropic)."""

from __future__ import annotations

from langchain_anthropic import ChatAnthropic

from debug_agent.domain.config import AgentConfig
from debug_agent.domain.ports import FileSystemPort, TerminalPort
from debug_agent.infrastructure.llm.tool_calling_llm import ToolCallingLLM


class AnthropicLLM(ToolCallingLLM):
    def __init__(
        self,
        config: AgentConfig,
        fs: FileSystemPort,
        terminal: TerminalPort,
        system_prompt: str,
        max_tool_turns: int = 8,
    ):
        if not config.anthropic_api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY manquant. Définissez la variable d'environnement "
                "ou passez anthropic_api_key explicitement dans AgentConfig."
            )
        chat_model = ChatAnthropic(model=config.model, api_key=config.anthropic_api_key, temperature=0)
        super().__init__(chat_model, fs, terminal, system_prompt, max_tool_turns)
