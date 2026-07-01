"""Composition root : assemble domaine, application et infrastructure.

Seul ce module (et les couches de présentation qui l'appellent) a le droit de
connaître à la fois les adaptateurs concrets (DeepSeek/Anthropic, filesystem,
terminal, LangGraph) et la configuration. C'est le point d'entrée unique
partagé par le CLI et l'interface desktop.
"""

from __future__ import annotations

import uuid
from typing import Optional

from debug_agent.application.use_cases.run_debug_session import SYSTEM_PROMPT
from debug_agent.domain.config import AgentConfig
from debug_agent.domain.ports import FileSystemPort, LLMPort, ProgressReporter, SensitiveWriteApprover, TerminalPort
from debug_agent.infrastructure.filesystem.sandboxed_filesystem import SandboxedFileSystem
from debug_agent.infrastructure.llm.anthropic_llm import AnthropicLLM
from debug_agent.infrastructure.llm.deepseek_llm import DeepSeekLLM
from debug_agent.infrastructure.orchestration.langgraph_workflow import build_graph, initial_state
from debug_agent.infrastructure.persistence.sqlite_checkpoint import sqlite_checkpointer
from debug_agent.infrastructure.terminal.subprocess_terminal import SubprocessTerminal

_LLM_PROVIDERS = {
    "deepseek": DeepSeekLLM,
    "anthropic": AnthropicLLM,
}


def _build_llm(config: AgentConfig, fs: FileSystemPort, terminal: TerminalPort) -> LLMPort:
    try:
        llm_cls = _LLM_PROVIDERS[config.llm_provider]
    except KeyError:
        raise ValueError(
            f"Fournisseur LLM inconnu : '{config.llm_provider}'. "
            f"Disponibles : {', '.join(_LLM_PROVIDERS)}"
        ) from None
    return llm_cls(config, fs, terminal, system_prompt=SYSTEM_PROMPT)


def run_debug_session(
    config: AgentConfig,
    bug_report: str,
    on_progress: Optional[ProgressReporter] = None,
    on_sensitive_write: Optional[SensitiveWriteApprover] = None,
    thread_id: Optional[str] = None,
) -> dict:
    """Exécute une session de debugging de bout en bout et renvoie l'état final."""
    thread_id = thread_id or str(uuid.uuid4())

    fs = SandboxedFileSystem(config, on_sensitive_write=on_sensitive_write)
    terminal = SubprocessTerminal(config)
    llm = _build_llm(config, fs, terminal)

    with sqlite_checkpointer() as checkpointer:
        graph = build_graph(llm, on_progress=on_progress, checkpointer=checkpointer)
        state = initial_state(bug_report, config.project_path, config.max_attempts)
        return graph.invoke(
            state,
            config={"configurable": {"thread_id": thread_id}, "recursion_limit": 100},
        )
