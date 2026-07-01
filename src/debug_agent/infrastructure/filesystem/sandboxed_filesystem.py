"""Implémentation réelle de FileSystemPort, restreinte à project_path."""

from __future__ import annotations

import os
import subprocess

from debug_agent.domain.config import AgentConfig
from debug_agent.domain.guardrails import is_sensitive, resolve_within_root
from debug_agent.domain.ports import FileSystemPort, SensitiveWriteApprover


class SandboxedFileSystem(FileSystemPort):
    def __init__(self, config: AgentConfig, on_sensitive_write: SensitiveWriteApprover | None = None):
        self._config = config
        self._on_sensitive_write = on_sensitive_write

    def read_file(self, path: str) -> str:
        full = resolve_within_root(self._config.project_path, path)
        with open(full, "r", encoding="utf-8", errors="replace") as f:
            return f.read()

    def write_file(self, path: str, content: str) -> str:
        if self._config.dry_run:
            return (
                f"[dry-run] Écriture simulée dans {path} ({len(content)} caractères) - "
                "aucune modification appliquée."
            )
        if is_sensitive(path, self._config.sensitive_patterns) and self._config.require_confirmation_for_sensitive_files:
            approved = self._on_sensitive_write(path, content) if self._on_sensitive_write else False
            if not approved:
                return f"Écriture refusée : {path} est sensible et n'a pas été approuvé par l'humain."
        full = resolve_within_root(self._config.project_path, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Fichier écrit : {path}"

    def list_directory(self, path: str = ".") -> str:
        full = resolve_within_root(self._config.project_path, path)
        return "\n".join(sorted(os.listdir(full)))

    def search(self, query: str, path: str = ".") -> str:
        full = resolve_within_root(self._config.project_path, path)
        result = subprocess.run(
            ["grep", "-rn", "--include=*.py", query, full],
            capture_output=True, text=True, timeout=self._config.command_timeout_seconds,
        )
        output = result.stdout or "(aucune correspondance)"
        return output.replace(self._config.project_path + os.sep, "")

    def git_diff(self) -> str:
        result = subprocess.run(
            ["git", "-C", self._config.project_path, "diff"],
            capture_output=True, text=True, timeout=self._config.command_timeout_seconds,
        )
        if result.returncode != 0:
            return f"(pas de dépôt git ou erreur : {result.stderr.strip()})"
        return result.stdout or "(aucun changement)"
