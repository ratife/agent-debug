"""Fenêtre principale de l'agent de debugging."""

from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from debug_agent.domain.config import AgentConfig
from debug_agent.presentation.desktop.worker import DebugWorker

NODE_LABELS_FR = {
    "intake": "Réception du signalement",
    "explore_codebase": "Exploration du code",
    "reproduce": "Reproduction du bug",
    "analyze": "Analyse et hypothèse",
    "propose_fix": "Proposition de correctif",
    "apply_fix": "Application du correctif",
    "verify": "Vérification",
    "decide": "Décision",
    "report_success": "Rédaction du résumé",
    "escalate_to_human": "Escalade humaine",
}


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Agent de Debugging Autonome")
        self.resize(1100, 750)
        self.worker: DebugWorker | None = None

        self._build_ui()

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        root_layout = QVBoxLayout(root)

        root_layout.addLayout(self._build_form())

        splitter = QSplitter(Qt.Horizontal)
        root_layout.addWidget(splitter, 1)

        self.log_view = QPlainTextEdit(readOnly=True)
        self.patch_view = QPlainTextEdit(readOnly=True)
        self.summary_view = QPlainTextEdit(readOnly=True)

        tabs = QTabWidget()
        tabs.addTab(self.log_view, "Journal d'exécution")
        tabs.addTab(self.patch_view, "Correctif proposé")
        tabs.addTab(self.summary_view, "Résumé final")
        splitter.addWidget(tabs)

        self.status_label = QLabel("Prêt.")
        self.statusBar().addWidget(self.status_label)

    def _build_form(self) -> QVBoxLayout:
        layout = QVBoxLayout()

        path_row = QHBoxLayout()
        self.project_path_edit = QLineEdit()
        self.project_path_edit.setPlaceholderText("Chemin racine du projet à débugger")
        browse_btn = QPushButton("Parcourir…")
        browse_btn.clicked.connect(self._browse_project_path)
        path_row.addWidget(QLabel("Projet :"))
        path_row.addWidget(self.project_path_edit, 1)
        path_row.addWidget(browse_btn)
        layout.addLayout(path_row)

        self.bug_report_edit = QPlainTextEdit()
        self.bug_report_edit.setPlaceholderText(
            "Décris le bug : message d'erreur, stacktrace, comportement inattendu, "
            "ou nom du test qui échoue…"
        )
        self.bug_report_edit.setFixedHeight(90)
        layout.addWidget(self.bug_report_edit)

        options_row = QHBoxLayout()
        options_row.addWidget(QLabel("Tentatives max :"))
        self.max_attempts_spin = QSpinBox()
        self.max_attempts_spin.setRange(1, 20)
        self.max_attempts_spin.setValue(5)
        options_row.addWidget(self.max_attempts_spin)

        self.dry_run_check = QCheckBox("Mode dry-run (proposer sans appliquer)")
        options_row.addWidget(self.dry_run_check)
        options_row.addStretch(1)

        self.start_btn = QPushButton("Démarrer")
        self.start_btn.clicked.connect(self._start_session)
        options_row.addWidget(self.start_btn)
        layout.addLayout(options_row)

        return layout

    def _browse_project_path(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Choisir le projet à débugger")
        if path:
            self.project_path_edit.setText(path)

    # ------------------------------------------------------------- actions
    def _start_session(self) -> None:
        project_path = self.project_path_edit.text().strip()
        bug_report = self.bug_report_edit.toPlainText().strip()

        if not project_path or not os.path.isdir(project_path):
            QMessageBox.warning(self, "Chemin invalide", "Sélectionne un répertoire de projet valide.")
            return
        if not bug_report:
            QMessageBox.warning(self, "Rapport manquant", "Décris le bug à corriger.")
            return

        try:
            config = AgentConfig(
                project_path=project_path,
                max_attempts=self.max_attempts_spin.value(),
                dry_run=self.dry_run_check.isChecked(),
            )
        except ValueError as e:
            QMessageBox.critical(self, "Configuration invalide", str(e))
            return

        self.log_view.clear()
        self.patch_view.clear()
        self.summary_view.clear()
        self.start_btn.setEnabled(False)
        self.status_label.setText("Session en cours…")

        self.worker = DebugWorker(config, bug_report, parent=self)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished_ok.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.sensitive_write_needed.connect(self._on_sensitive_write_needed)
        self.worker.start()

    def _on_progress(self, node: str, detail: str) -> None:
        label = NODE_LABELS_FR.get(node, node)
        line = f"[{label}] {detail}" if detail else f"[{label}]"
        self.log_view.appendPlainText(line)
        self.status_label.setText(label)

    def _on_sensitive_write_needed(self, path: str, content: str) -> None:
        assert self.worker is not None
        preview = content if len(content) < 4000 else content[:4000] + "\n…(tronqué)…"
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Confirmation requise — fichier sensible")
        box.setText(
            f"L'agent souhaite modifier le fichier sensible :\n{path}\n\n"
            "Vérifie le contenu ci-dessous avant d'autoriser l'écriture."
        )
        box.setDetailedText(preview)
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        box.setDefaultButton(QMessageBox.No)
        approved = box.exec() == QMessageBox.Yes
        self.worker.provide_sensitive_answer(approved)
        self.log_view.appendPlainText(
            f"[confirmation humaine] {path} -> {'approuvé' if approved else 'refusé'}"
        )

    def _on_finished(self, result: dict) -> None:
        self.start_btn.setEnabled(True)
        status = result.get("status")
        self.status_label.setText(f"Terminé — statut : {status}")
        self.patch_view.setPlainText(result.get("proposed_patch") or "(aucun correctif proposé)")
        self.summary_view.setPlainText(result.get("summary") or "(aucun résumé)")
        if status == "needs_human":
            QMessageBox.information(
                self, "Escalade humaine",
                "L'agent n'a pas réussi à corriger le bug dans la limite de tentatives. "
                "Consulte l'onglet Résumé pour le contexte complet.",
            )

    def _on_failed(self, message: str) -> None:
        self.start_btn.setEnabled(True)
        self.status_label.setText("Erreur.")
        QMessageBox.critical(self, "Erreur de l'agent", message)
