"""Traduit les ports du domaine en tools LangChain (détail LangChain confiné
à la couche infrastructure)."""

from __future__ import annotations

from langchain_core.tools import BaseTool, tool

from debug_agent.domain.ports import FileSystemPort, TerminalPort


def build_tool_registry(fs: FileSystemPort, terminal: TerminalPort) -> dict[str, BaseTool]:
    @tool
    def read_file(path: str) -> str:
        """Lit le contenu d'un fichier texte du projet (chemin relatif à la racine)."""
        return fs.read_file(path)

    @tool
    def write_file(path: str, content: str) -> str:
        """Écrit (remplace) le contenu d'un fichier du projet (chemin relatif à la racine).

        Nécessite une confirmation humaine si le fichier correspond à un motif
        sensible (config, secrets, migrations...).
        """
        return fs.write_file(path, content)

    @tool
    def list_directory(path: str = ".") -> str:
        """Liste les fichiers et sous-répertoires d'un chemin du projet."""
        return fs.list_directory(path)

    @tool
    def search_codebase(query: str, path: str = ".") -> str:
        """Recherche une chaîne/motif dans les fichiers du projet (grep récursif)."""
        return fs.search(query, path)

    @tool
    def get_git_diff() -> str:
        """Affiche le diff git courant du projet (lecture seule, pas de commit)."""
        return fs.git_diff()

    @tool
    def run_terminal_command(command: str) -> str:
        """Exécute une commande shell dans le répertoire du projet (tests, scripts...).

        Restreinte à une liste blanche de commandes, avec timeout. Pas d'accès
        réseau non contrôlé et pas de commit/push git automatique.
        """
        return terminal.run(command)

    tools = [read_file, write_file, list_directory, search_codebase, get_git_diff, run_terminal_command]
    return {t.name: t for t in tools}
