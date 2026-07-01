"""Worker Qt exécutant la session de debugging dans un thread séparé de l'UI."""

from __future__ import annotations

import threading

from PySide6.QtCore import QThread, Signal

from debug_agent.bootstrap import run_debug_session
from debug_agent.domain.config import AgentConfig


class DebugWorker(QThread):
    progress = Signal(str, str)
    finished_ok = Signal(dict)
    failed = Signal(str)
    sensitive_write_needed = Signal(str, str)

    def __init__(self, config: AgentConfig, bug_report: str, parent=None):
        super().__init__(parent)
        self.config = config
        self.bug_report = bug_report
        self._sensitive_event = threading.Event()
        self._sensitive_result = False

    def provide_sensitive_answer(self, approved: bool) -> None:
        """Appelé depuis le thread UI une fois que l'utilisateur a répondu."""
        self._sensitive_result = approved
        self._sensitive_event.set()

    def _on_sensitive_write(self, path: str, content: str) -> bool:
        self._sensitive_event.clear()
        self.sensitive_write_needed.emit(path, content)
        self._sensitive_event.wait()  # bloque ce thread (pas l'UI) jusqu'à la réponse
        return self._sensitive_result

    def run(self) -> None:
        try:
            result = run_debug_session(
                self.config,
                self.bug_report,
                on_progress=lambda node, detail: self.progress.emit(node, detail),
                on_sensitive_write=self._on_sensitive_write,
            )
            self.finished_ok.emit(result)
        except Exception as e:  # noqa: BLE001 - remontée à l'UI pour affichage
            self.failed.emit(str(e))
