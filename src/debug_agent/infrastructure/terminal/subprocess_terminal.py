"""Implémentation réelle de TerminalPort : subprocess sandboxé (cwd + liste
blanche de commandes + timeout)."""

from __future__ import annotations

import subprocess

from debug_agent.domain.config import AgentConfig
from debug_agent.domain.guardrails import CommandRejectedError, validate_command
from debug_agent.domain.ports import TerminalPort


class SubprocessTerminal(TerminalPort):
    def __init__(self, config: AgentConfig):
        self._config = config

    def run(self, command: str) -> str:
        try:
            validate_command(command, self._config.allowed_commands, self._config.denied_git_subcommands)
        except CommandRejectedError as e:
            return f"REFUSÉ : {e}"

        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=self._config.project_path,
                capture_output=True,
                text=True,
                timeout=self._config.command_timeout_seconds,
            )
        except subprocess.TimeoutExpired:
            return f"TIMEOUT après {self._config.command_timeout_seconds}s : {command}"

        return (
            f"exit_code={result.returncode}\n"
            f"--- stdout ---\n{result.stdout}\n"
            f"--- stderr ---\n{result.stderr}"
        )
