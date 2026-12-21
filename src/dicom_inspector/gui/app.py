"""Minimal desktop shell; domain work remains in headless services."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QTabWidget


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("DICOM Workstation Inspector")
        self.resize(1100, 700)
        tabs = QTabWidget(self)
        pages = (
            "Dashboard",
            "Import",
            "Metadata",
            "Validation",
            "Image Preview",
            "Reports",
            "History",
            "Settings",
        )
        for title in pages:
            tabs.addTab(QLabel(f"{title} — ready"), title)
        self.setCentralWidget(tabs)


def main() -> int:
    application = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return application.exec()
