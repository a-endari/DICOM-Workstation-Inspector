from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("DICOM_RUN_GUI_TESTS") != "1",
    reason="set DICOM_RUN_GUI_TESTS=1 for optional Qt tests",
)


@pytest.mark.gui
def test_main_window_has_planned_navigation() -> None:
    from PySide6.QtWidgets import QApplication

    from dicom_inspector.gui.app import MainWindow

    application = QApplication.instance() or QApplication([])
    window = MainWindow()
    assert window.windowTitle() == "DICOM Workstation Inspector"
    assert window.centralWidget().count() == 8
    assert application is not None
    window.close()
