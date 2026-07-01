"""Point d'entrée CLI."""

from __future__ import annotations

import argparse
import sys

from debug_agent.bootstrap import run_debug_session
from debug_agent.domain.config import AgentConfig


def _print_progress(node: str, detail: str) -> None:
    print(f"[{node}] {detail}", file=sys.stderr)


def _cli_sensitive_confirm(path: str, content: str) -> bool:
    print(f"\nLe fichier '{path}' est sensible. Contenu proposé :\n---\n{content}\n---")
    answer = input(f"Appliquer l'écriture sur '{path}' ? [o/N] ").strip().lower()
    return answer in ("o", "oui", "y", "yes")


def main() -> None:
    parser = argparse.ArgumentParser(description="Agent de debugging autonome")
    parser.add_argument("project_path", help="Racine du projet à débugger")
    parser.add_argument("bug_report", help="Description du bug / stacktrace / test qui échoue")
    parser.add_argument("--max-attempts", type=int, default=5)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    try:
        config = AgentConfig(
            project_path=args.project_path,
            max_attempts=args.max_attempts,
            dry_run=args.dry_run,
        )
        result = run_debug_session(
            config,
            args.bug_report,
            on_progress=_print_progress,
            on_sensitive_write=_cli_sensitive_confirm,
        )
    except ValueError as e:
        print(f"Erreur de configuration : {e}", file=sys.stderr)
        raise SystemExit(1) from e

    print("\n=== RESUME ===")
    print(result.get("summary") or "(aucun résumé produit)")
    print(f"Statut final : {result['status']}")


if __name__ == "__main__":
    main()
