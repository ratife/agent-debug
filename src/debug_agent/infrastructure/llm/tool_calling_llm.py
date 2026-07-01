"""Boucle d'appel d'outils générique pour tout ChatModel LangChain (bind_tools +
messages) — détail LangChain confiné à ce module. Les adaptateurs par
fournisseur (Anthropic, DeepSeek...) n'ont qu'à construire le ChatModel
concret ; cette classe fait le travail commun."""

from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from debug_agent.domain.ports import FileSystemPort, LLMPort, TerminalPort
from debug_agent.infrastructure.llm.tool_registry import build_tool_registry


class ToolCallingLLM(LLMPort):
    """Une instance = une session de debugging : l'historique de conversation
    est accumulé en interne pour donner au modèle le contexte des étapes
    précédentes, sans que ce détail ne remonte au domaine/à l'application."""

    def __init__(
        self,
        chat_model: BaseChatModel,
        fs: FileSystemPort,
        terminal: TerminalPort,
        system_prompt: str,
        max_tool_turns: int = 8,
    ):
        self._llm = chat_model
        self._tools_by_name = build_tool_registry(fs, terminal)
        self._system_prompt = system_prompt
        self._max_tool_turns = max_tool_turns
        self._history: list = []

    def run_agentic_task(self, *, instruction: str, tool_names: list[str]) -> str:
        tools = [self._tools_by_name[name] for name in tool_names]
        llm_with_tools = self._llm.bind_tools(tools) if tools else self._llm
        tools_by_name = {t.name: t for t in tools}

        self._history.append(HumanMessage(content=instruction))

        for _ in range(self._max_tool_turns):
            response: AIMessage = llm_with_tools.invoke(
                [SystemMessage(content=self._system_prompt), *self._history]
            )
            self._history.append(response)

            if not response.tool_calls:
                return response.content if isinstance(response.content, str) else str(response.content)

            for call in response.tool_calls:
                tool_fn = tools_by_name[call["name"]]
                try:
                    result = tool_fn.invoke(call["args"])
                except Exception as e:  # noqa: BLE001 - on renvoie l'erreur au modèle
                    result = f"Erreur lors de l'exécution de l'outil : {e}"
                self._history.append(ToolMessage(content=str(result), tool_call_id=call["id"]))

        return "Nombre maximal d'itérations d'outils atteint sans conclusion."
