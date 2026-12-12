import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from framesense.main import MainWindow


def test_dashboard_pages_navigate_and_refresh():
    app = QApplication.instance() or QApplication([])
    window = MainWindow()

    assert window.pages.count() == 5
    assert len(window.nav_buttons) == 5
    assert window.findChild(type(window.gpu_note), 'sideSection') is not None
    assert window.cpu_card.findChild(type(window.gpu_note)) is not None
    window.show_page(2)
    assert window.pages.currentIndex() == 2
    window.show_page(3)
    assert window.pages.currentIndex() == 3

    window.refresh()
    assert window.hardware_details.text()
    assert window.performance_summary.text()
    assert "LAST UPDATE" in window.statusBar().currentMessage()

    window.close()
    app.processEvents()
