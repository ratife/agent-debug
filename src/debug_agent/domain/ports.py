"""Ports (interfaces) que l'infrastructure doit implémenter.

La couche application ne dépend que de ces abstractions, jamais des
frameworks concrets (LangChain, subprocess, PySide6...) qui les implémentent.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Callable

# Rapporte la progression d'un nœud à l'appelant (ex: UI) : (nom_du_noeud, détail)
ProgressReporter = Callable[[str, str], None]

# Demande une confirmation humaine avant d'écrire un fichier sensible :
# (chemin_relatif, contenu_proposé) -> approuvé ?
SensitiveWriteApprover = Callable[[str, str], bool]


class FileSystemPort(ABC):
    """Accès fichiers restreint à la racine d'un projet."""

    @abstractmethod
    def read_file(self, path: str) -> str: ...

    @abstractmethod
    def write_file(self, path: str, content: str) -> str: ...

    @abstractmethod
    def list_directory(self, path: str = ".") -> str: ...

    @abstractmethod
    def search(self, query: str, path: str = ".") -> str: ...

    @abstractmethod
    def git_diff(self) -> str: ...


class TerminalPort(ABC):
    """Exécution de commandes restreinte à la racine d'un projet."""

    @abstractmethod
    def run(self, command: str) -> str: ...


class LLMPort(ABC):
    """Exécute une tâche agentique (LLM + boucle d'appel d'outils) et renvoie
    le texte final produit par le modèle. `tool_names` restreint les outils
    accessibles à cette étape (moindre privilège par nœud)."""

    @abstractmethod
    def run_agentic_task(self, *, instruction: str, tool_names: list[str]) -> str: ...
