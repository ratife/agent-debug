"""Point d'entrée de l'interface desktop."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from debug_agent.presentation.desktop.main_window import MainWindow


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("Agent de Debugging Autonome")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
