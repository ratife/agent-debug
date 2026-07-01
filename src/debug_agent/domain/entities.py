"""Entités du domaine : représentation d'une session de debugging (spec §4.1).

Aucune dépendance à un framework (pas de LangGraph/LangChain/PySide6 ici) :
ce module doit rester lisible et testable indépendamment de l'infrastructure.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class SessionStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    FIXED = "fixed"
    FAILED = "failed"
    NEEDS_HUMAN = "needs_human"


@dataclass
class Attempt:
    hypothesis: str
    patch: str
    test_result: str
    succeeded: bool


@dataclass
class DebugSession:
    bug_report: str
    project_path: str
    max_attempts: int
    relevant_files: list[str] = field(default_factory=list)
    reproduction_output: str | None = None
    hypothesis: str | None = None
    proposed_patch: str | None = None
    patch_target_files: list[str] = field(default_factory=list)
    test_result: str | None = None
    attempts: int = 0
    attempt_history: list[Attempt] = field(default_factory=list)
    status: SessionStatus = SessionStatus.IN_PROGRESS
    summary: str | None = None
