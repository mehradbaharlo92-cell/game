import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from framesense.main import MainWindow


def test_dashboard_pages_navigate_and_refresh():
    app = QApplication.instance() or QApplication([])
    window = MainWindow()

    assert window.pages.count() == 5
    assert window.findChild(type(window.gpu_note), 'liveBadge').text().endswith('LIVE TELEMETRY')
    assert window.findChild(type(window.hardware_details), 'liveBadge').text().endswith('SENSOR INVENTORY')
    assert window.findChild(type(window.games_count), 'liveBadge').text().endswith('GAME LIBRARY')
    assert window.findChild(type(window.performance_summary), 'liveBadge').text().endswith('APP CONFIG')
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
    assert window.scan_games_button.isEnabled()
    assert window.games_list.count() >= 1
    if window.games_list.item(0).data(256):
        assert window.games_list.item(0).toolTip().startswith('Install location')
    assert "LAST UPDATE" in window.statusBar().currentMessage()

    window.close()
    app.processEvents()
