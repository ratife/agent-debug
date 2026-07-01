"""Règles métier de sécurité, pures (aucune I/O) : sandboxing de chemins,
détection de fichiers sensibles, validation de commandes terminal.

Utilisées par les adaptateurs d'infrastructure, qui effectuent l'I/O réelle.
"""

from __future__ import annotations

import fnmatch
import os
import shlex


class PathEscapeError(Exception):
    """Levée quand un chemin demandé sort de la racine du projet."""


class CommandRejectedError(Exception):
    """Levée quand une commande ne passe pas la liste blanche."""


def resolve_within_root(root: str, relative_path: str) -> str:
    root_abs = os.path.abspath(root)
    candidate = os.path.abspath(os.path.join(root_abs, relative_path))
    if candidate != root_abs and not candidate.startswith(root_abs + os.sep):
        raise PathEscapeError(f"Chemin hors du projet refusé : {relative_path}")
    return candidate


def is_sensitive(relative_path: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatch(relative_path, pat) for pat in patterns)


def validate_command(command: str, allowed_commands: tuple[str, ...], denied_git_subcommands: tuple[str, ...]) -> None:
    try:
        parts = shlex.split(command)
    except ValueError as e:
        raise CommandRejectedError(f"Commande illisible : {e}") from e
    if not parts:
        raise CommandRejectedError("Commande vide.")

    program = parts[0]
    if program not in allowed_commands:
        raise CommandRejectedError(
            f"Commande '{program}' non autorisée. Autorisées : {', '.join(allowed_commands)}"
        )
    if program == "git" and len(parts) > 1 and parts[1] in denied_git_subcommands:
        raise CommandRejectedError(
            f"Sous-commande git '{parts[1]}' interdite en v1 (pas de commit/push automatique)."
        )
