import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel

from framesense.main import MainWindow


def test_dashboard_pages_navigate_and_refresh():
    app = QApplication.instance() or QApplication([])
    window = MainWindow()

    assert window.pages.count() == 5
    expected_badges = (
        "LIVE TELEMETRY",
        "LIVE TELEMETRY",
        "SENSOR INVENTORY",
        "GAME LIBRARY",
        "APP CONFIG",
    )
    for index, expected in enumerate(expected_badges):
        page = window.pages.widget(index)
        badge = page.findChild(QLabel, "liveBadge")
        assert badge is not None
        assert badge.text().endswith(expected)

    assert len(window.nav_buttons) == 5
    assert window.findChild(QLabel, "sideSection") is not None
    assert window.cpu_card.findChild(QLabel) is not None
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
        assert window.games_list.item(0).toolTip().startswith("Install location")
    assert "LAST UPDATE" in window.statusBar().currentMessage()

    window.close()
    app.processEvents()
