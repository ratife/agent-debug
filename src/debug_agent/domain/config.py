"""Configuration de l'agent : modèle LLM, limites, sandboxing et garde-fous.

Données pures — la validation spécifique à un adaptateur (ex: présence d'une
clé API Anthropic) est de la responsabilité de cet adaptateur, pas du domaine.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

DEFAULT_MODEL = "deepseek-chat"

# Commandes dont le préfixe est autorisé en exécution terminal. Toute commande
# dont le premier mot n'apparaît pas ici est refusée avant même d'être lancée.
DEFAULT_ALLOWED_COMMANDS = (
    "python", "python3", "pytest", "uv", "pip",
    "ls", "cat", "grep", "rg", "find", "head", "tail", "wc",
    "git",
)

# Sous-commandes git interdites même si "git" est autorisé (pas de commit/push
# automatique en v1 - cf. spec §3, hors périmètre).
DEFAULT_DENIED_GIT_SUBCOMMANDS = ("commit", "push", "reset", "checkout", "clean")

# Fichiers dont la modification nécessite une confirmation humaine explicite.
DEFAULT_SENSITIVE_PATTERNS = (
    "*.env", "*secret*", "*credential*",
    "**/migrations/**", "**/settings*.py", "**/config/*.yml", "**/config/*.yaml",
    "Dockerfile", "docker-compose*.yml",
)


@dataclass
class AgentConfig:
    project_path: str
    llm_provider: str = field(default_factory=lambda: os.environ.get("DEBUG_AGENT_LLM_PROVIDER", "deepseek"))
    model: str = field(default_factory=lambda: os.environ.get("DEBUG_AGENT_MODEL", DEFAULT_MODEL))
    max_attempts: int = 5
    command_timeout_seconds: int = 60
    allowed_commands: tuple[str, ...] = DEFAULT_ALLOWED_COMMANDS
    denied_git_subcommands: tuple[str, ...] = DEFAULT_DENIED_GIT_SUBCOMMANDS
    sensitive_patterns: tuple[str, ...] = DEFAULT_SENSITIVE_PATTERNS
    dry_run: bool = False  # si True : propose les patches sans les appliquer
    require_confirmation_for_sensitive_files: bool = True
    anthropic_api_key: str | None = field(
        default_factory=lambda: os.environ.get("ANTHROPIC_API_KEY")
    )
    deepseek_api_key: str | None = field(
        default_factory=lambda: os.environ.get("DEEPSEEK_API_KEY")
    )

    def __post_init__(self) -> None:
        self.project_path = os.path.abspath(self.project_path)
        if not os.path.isdir(self.project_path):
            raise ValueError(f"project_path introuvable ou n'est pas un répertoire : {self.project_path}")
