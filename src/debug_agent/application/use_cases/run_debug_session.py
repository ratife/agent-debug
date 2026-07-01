"""Cas d'usage : logique métier de chaque étape du cycle de debugging
(spec §4.2). Fonctions pures — aucune dépendance à LangChain/LangGraph/
Anthropic/PySide6. Elles décrivent QUOI demander au LLM et COMMENT interpréter
sa réponse ; QUI exécute la tâche agentique (infra) leur est indifférent.
"""

from __future__ import annotations

from debug_agent.domain.entities import Attempt, SessionStatus

SYSTEM_PROMPT = """Tu es un agent de debugging autonome. Tu diagnostiques et corriges des bugs
dans un projet de code en utilisant les outils fournis (lecture/écriture de fichiers,
recherche, exécution de commandes terminal). Sois méthodique : explore avant de conclure,
formule une hypothèse claire avant de patcher, et vérifie toujours ton correctif en
relançant les tests. Ne fais aucun changement hors du périmètre du bug signalé."""


def intake_instruction(bug_report: str) -> str:
    return f"Bug signalé :\n{bug_report}"


def explore_instruction() -> str:
    return (
        "Explore la structure du projet et identifie les fichiers pertinents pour "
        "comprendre le bug décrit. Utilise list_directory et search_codebase. "
        "Termine par une liste des chemins de fichiers pertinents, un par ligne."
    )


def parse_relevant_files(text: str) -> list[str]:
    return [line.strip("- ").strip() for line in text.splitlines() if line.strip()][:20]


def reproduce_instruction() -> str:
    return (
        "Reproduis le bug en exécutant la commande/le test pertinent avec "
        "run_terminal_command. Rapporte la sortie complète (stdout/stderr)."
    )


def analyze_instruction(attempt_history: list[Attempt]) -> str:
    prior = "\n".join(
        f"- Tentative {i + 1} : hypothèse=\"{a.hypothesis}\" -> échec (test: {a.test_result})"
        for i, a in enumerate(attempt_history)
    )
    return (
        "Analyse la sortie de reproduction et le code source pour formuler une hypothèse "
        "précise sur la cause du bug (fichier + ligne si possible). "
        + (f"Tentatives précédentes échouées à éviter :\n{prior}\n" if prior else "")
        + "Termine ta réponse par une seule phrase commençant par 'HYPOTHESE:'."
    )


def parse_hypothesis(text: str) -> str:
    return next(
        (line for line in text.splitlines() if line.strip().upper().startswith("HYPOTHESE:")),
        text,
    )


def propose_fix_instruction(hypothesis: str) -> str:
    return (
        f"En te basant sur cette hypothèse : {hypothesis}\n"
        "Propose un correctif minimal et ciblé. Décris précisément quel(s) fichier(s) "
        "modifier et le contenu final attendu. Ne fais PAS l'écriture toi-même ici, "
        "décris seulement le patch. Termine par une ligne 'FICHIERS: a.py, b.py'."
    )


def parse_patch_target_files(text: str) -> list[str]:
    files_line = next(
        (line for line in text.splitlines() if line.strip().upper().startswith("FICHIERS:")),
        "",
    )
    return [f.strip() for f in files_line.split(":", 1)[-1].split(",") if f.strip()]


def apply_fix_instruction(proposed_patch: str) -> str:
    return (
        "Applique maintenant le correctif suivant en utilisant l'outil write_file sur "
        f"le(s) fichier(s) concerné(s) :\n{proposed_patch}"
    )


def verify_instruction() -> str:
    return (
        "Relance la commande/le test de reproduction initial avec run_terminal_command "
        "pour vérifier si le correctif résout le problème. Termine par 'RESULTAT: SUCCES' "
        "ou 'RESULTAT: ECHEC' selon le cas."
    )


def parse_verify_success(text: str) -> bool:
    return "RESULTAT: SUCCES" in text.upper().replace("É", "E")


def build_attempt(hypothesis: str | None, proposed_patch: str | None, test_result: str, succeeded: bool) -> Attempt:
    return Attempt(
        hypothesis=hypothesis or "",
        patch=proposed_patch or "",
        test_result=test_result,
        succeeded=succeeded,
    )


def next_status(attempts: int, max_attempts: int, succeeded: bool) -> SessionStatus:
    if succeeded:
        return SessionStatus.FIXED
    if attempts >= max_attempts:
        return SessionStatus.NEEDS_HUMAN
    return SessionStatus.IN_PROGRESS


def summary_instruction() -> str:
    return (
        "Rédige un résumé final clair et concis (en français) : cause du bug, correctif "
        "appliqué, fichiers modifiés, tests exécutés et leur résultat."
    )


def escalation_summary(attempts: int, max_attempts: int, hypothesis: str | None, test_result: str | None) -> str:
    return (
        f"Échec après {attempts} tentative(s) sur {max_attempts}.\n"
        f"Dernière hypothèse : {hypothesis}\n"
        f"Dernier résultat de test :\n{test_result}\n"
        "Intervention humaine requise."
    )
