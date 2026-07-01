"""Implémentation de LLMPort via l'API DeepSeek (compatible OpenAI, via
langchain-openai avec un base_url personnalisé)."""

from __future__ import annotations

from langchain_openai import ChatOpenAI

from debug_agent.domain.config import AgentConfig
from debug_agent.domain.ports import FileSystemPort, TerminalPort
from debug_agent.infrastructure.llm.tool_calling_llm import ToolCallingLLM

DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"


class DeepSeekLLM(ToolCallingLLM):
    def __init__(
        self,
        config: AgentConfig,
        fs: FileSystemPort,
        terminal: TerminalPort,
        system_prompt: str,
        max_tool_turns: int = 8,
    ):
        if not config.deepseek_api_key:
            raise ValueError(
                "DEEPSEEK_API_KEY manquant. Définissez la variable d'environnement "
                "ou passez deepseek_api_key explicitement dans AgentConfig."
            )
        chat_model = ChatOpenAI(
            model=config.model,
            api_key=config.deepseek_api_key,
            base_url=DEEPSEEK_BASE_URL,
            temperature=0,
        )
        super().__init__(chat_model, fs, terminal, system_prompt, max_tool_turns)
